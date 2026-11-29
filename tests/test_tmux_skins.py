import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from tovar_helpers import REPO

PLUGIN = REPO / "plugins" / "tmux-skins"
sys.path.insert(0, str(PLUGIN / "scripts"))
import tmux_skins  # noqa: E402

SKILL = (PLUGIN / "skills" / "tmux" / "SKILL.md").read_text(encoding="utf-8")
EXAMPLE_SETS = [p.name for p in (REPO / "plugins" / "customize" / "examples" / "sets").iterdir()]
ORIGINAL = b"# my own config\r\nset -g mouse off\r\n# caf\xe9\r\n"  # CRLF and not UTF-8
OLD_MANAGED = b"# tovar-shell tmux config (skin: pokemon). Written by tovar-shell.\nset -g mouse on\n"


class SkinsCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)
        self.home, self.data, self.config = self.tmp / "home", self.tmp / "data", self.tmp / "config"
        for folder in (self.home, self.data, self.config):
            folder.mkdir()
        patch = mock.patch.dict(os.environ, {
            "HOME": str(self.home), "USERPROFILE": str(self.home),  # Windows reads USERPROFILE
            "CLAUDE_PLUGIN_DATA": str(self.data),
            "CLAUDE_CONFIG_DIR": str(self.config)})
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("TMUX_SKINS_STATE", None)
        self.conf = self.home / ".tmux.conf"
        self.saved = self.home / ".tmux.conf.before-tmux-skins"
        self.tmux = self.home / ".config" / "tmux"
        self.folder = self.tmux / "tmux-skins"
        self.old_folder = self.tmux / "tovar"
        self.old_data = self.config / "plugins" / "data" / "tovar-shell-tovar"

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(PLUGIN / "scripts" / "tmux_skins.py"), *args],
                              capture_output=True, text=True, encoding="utf-8", env=os.environ)

    def ok(self, *args):
        done = self.run_cli(*args)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done

    def put(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    def record(self, data=None):
        return json.loads(((data or self.data) / "state.json").read_text(encoding="utf-8")).get("tmux")

    def set_record(self, record):
        self.put(self.data / "state.json", json.dumps({"tmux": record}))

    def backups(self):
        return sorted((self.data / "backups").glob("*/tmux.conf"))

    def snapshot(self, folder):
        return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

    def set_old_state(self, name):
        self.put(self.config / "plugins" / "data" / "tovar-core-tovar" / "state.json", json.dumps({"theme": name}))

    def set_master(self, text):
        self.put(self.config / "customize" / "settings.json", text)

    def skin(self, **changes):
        data = json.loads((PLUGIN / "tmux" / "skins" / "default.json").read_text(encoding="utf-8"))
        for key, value in changes.items():
            part, _, field = key.partition("__")
            if field:
                data[part][field] = value
            else:
                data[part] = value
        return data


class SkinFilesTest(SkinsCase):
    def test_every_shipped_skin_is_valid(self):
        for path in sorted((PLUGIN / "tmux" / "skins").glob("*.json")):
            skin = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(tmux_skins.problems(skin), [], path.name)

    def test_every_example_set_has_a_skin_and_default_exists(self):
        names = {p.stem for p in (PLUGIN / "tmux" / "skins").glob("*.json")}
        self.assertIn("default", names)
        for name in EXAMPLE_SETS:
            self.assertIn(name, names)

    def test_skin_problems_are_reported(self):
        self.assertIn("menu.layout: one of buttons, list", tmux_skins.problems(self.skin(menu__layout="grid")))
        self.assertTrue(any("colors.bg" in p for p in tmux_skins.problems(self.skin(colors__bg=999))))
        self.assertTrue(any("title_format" in p for p in tmux_skins.problems(self.skin(menu__title_format="no braces"))))
        self.assertTrue(any("rule" in p for p in tmux_skins.problems(self.skin(menu__rule="=="))))


class ApplyTest(SkinsCase):
    def test_apply_writes_config_menu_and_skin(self):
        self.ok("tmux", "apply", "pokemon")
        conf = self.conf.read_text(encoding="utf-8")
        self.assertTrue(conf.startswith("# tmux-skins tmux config"))
        self.assertNotIn("{{", conf)
        self.assertIn(str(self.folder), conf)
        for name in ("open.sh", "menu.py", "skin.json"):
            self.assertTrue((self.folder / name).is_file(), name)
        self.assertTrue(os.access(self.folder / "open.sh", os.X_OK))
        self.assertNotIn("{{", (self.folder / "open.sh").read_text(encoding="utf-8"))
        self.assertEqual(self.record()["skin"], "pokemon")

    def test_dry_run_writes_nothing(self):
        done = self.ok("tmux", "apply", "zelda", "--dry-run")
        self.assertIn("Would write", done.stdout)
        self.assertFalse(self.conf.exists())
        self.assertEqual(list(self.data.iterdir()), [])

    def test_dry_run_over_your_config_saves_nothing(self):
        self.put(self.conf, ORIGINAL)
        done = self.ok("tmux", "apply", "zelda", "--dry-run")
        self.assertIn(str(self.saved), done.stdout)
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)
        self.assertFalse(self.saved.exists())
        self.assertEqual(list(self.data.iterdir()), [])

    def test_apply_without_a_name_follows_the_active_set(self):
        self.set_old_state("smash-bros")
        self.ok("tmux", "apply")
        self.assertEqual(self.record()["skin"], "smash-bros")

    def test_a_set_of_the_oldest_plugins_is_found_in_settings(self):
        self.put(self.config / "settings.json", json.dumps({"spinnerTipsOverride": {
            "tipsFile": "/home/x/.claude/tovar-themes/pokemon/tips.json"}}))
        self.assertIn("Skin: pokemon", self.ok("tmux", "apply", "--dry-run").stdout)

    def test_a_set_without_a_skin_gets_default(self):
        self.set_old_state("star-wars")
        done = self.ok("tmux", "apply", "--dry-run")
        self.assertIn("Skin: default", done.stdout)
        self.assertIn("star-wars", done.stdout)

    def test_no_active_set_gets_default(self):
        self.assertIn("Skin: default", self.ok("tmux", "apply", "--dry-run").stdout)

    def test_unknown_skin_is_an_error(self):
        done = self.run_cli("tmux", "apply", "nope")
        self.assertEqual(done.returncode, 1)
        self.assertIn("No skin named 'nope'", done.stderr)

    def test_your_own_skin_hides_an_example(self):
        self.put(self.data / "skins" / "pokemon.json", json.dumps(self.skin(display="My Pokemon")))
        self.ok("tmux", "apply", "pokemon")
        skin = json.loads((self.folder / "skin.json").read_text(encoding="utf-8"))
        self.assertEqual(skin["display"], "My Pokemon")

    def test_every_skin_renders_a_config_tmux_accepts(self):
        if not shutil.which("tmux"):
            self.skipTest("tmux is not installed")
        for path in sorted((PLUGIN / "tmux" / "skins").glob("*.json")):
            with self.subTest(skin=path.stem):
                self.run_cli("tmux", "apply", path.stem)
                sock = f"tmux-skins-test-{os.getpid()}"
                done = subprocess.run(
                    ["tmux", "-L", sock, "-f", str(self.conf), "start-server", ";",
                     "show", "-g", "prefix"], capture_output=True, text=True,
                    env={**os.environ, "HOME": str(self.home)})
                subprocess.run(["tmux", "-L", sock, "kill-server"], capture_output=True)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(done.stderr, "")


class BackupAndOffTest(SkinsCase):
    def test_apply_saves_your_config_twice_and_off_restores_it_byte_for_byte(self):
        self.put(self.conf, ORIGINAL)
        self.ok("tmux", "apply", "pokemon")
        self.assertEqual(self.saved.read_bytes(), ORIGINAL)
        self.assertEqual([p.read_bytes() for p in self.backups()], [ORIGINAL])
        self.assertIs(self.record()["original"], True)
        self.ok("tmux", "apply", "zelda")  # a second apply must not overwrite what was saved
        self.assertEqual(self.saved.read_bytes(), ORIGINAL)
        self.assertEqual([p.read_bytes() for p in self.backups()], [ORIGINAL])
        self.ok("tmux", "off")
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)
        self.assertEqual(self.saved.read_bytes(), ORIGINAL)  # kept after off
        self.assertFalse(self.folder.exists())
        self.assertIsNone(self.record())

    def test_an_empty_config_of_yours_comes_back(self):
        self.put(self.conf, b"")
        self.ok("tmux", "apply", "pokemon")
        self.ok("tmux", "off")
        self.assertEqual(self.conf.read_bytes(), b"")

    def test_a_newer_original_keeps_the_older_saved_file_too(self):
        for text in (b"first\n", b"second\n", b"third\n"):
            self.put(self.conf, text)
            self.ok("tmux", "apply", "pokemon")
            self.assertEqual(self.saved.read_bytes(), text)
            self.ok("tmux", "off")
        self.assertEqual(Path(f"{self.saved}.1").read_bytes(), b"first\n")
        self.assertEqual(Path(f"{self.saved}.2").read_bytes(), b"second\n")

    def test_off_without_a_previous_config_removes_the_managed_one(self):
        self.ok("tmux", "apply", "pokemon")
        self.ok("tmux", "apply", "zelda")
        self.assertIs(self.record()["original"], False)
        self.ok("tmux", "off")
        self.assertFalse(self.conf.exists())
        self.assertFalse(self.saved.exists())
        self.assertFalse(self.folder.exists())

    def test_no_previous_config_wins_over_a_saved_file_of_an_earlier_round(self):
        self.put(self.saved, b"earlier\n")
        self.ok("tmux", "apply", "pokemon")
        done = self.ok("tmux", "off")
        self.assertFalse(self.conf.exists())
        self.assertEqual(self.saved.read_bytes(), b"earlier\n")
        self.assertIn(str(self.saved), done.stdout)

    def test_off_leaves_a_config_that_is_not_ours(self):
        self.put(self.conf, "set -g mouse off\n")
        done = self.ok("tmux", "off")
        self.assertIn("not managed by tmux-skins", done.stdout)
        self.assertEqual(self.conf.read_bytes(), b"set -g mouse off\n")

    def test_deleting_the_managed_config_before_a_new_apply_keeps_your_original(self):
        self.put(self.conf, ORIGINAL)
        self.ok("tmux", "apply", "pokemon")
        self.conf.unlink()
        self.ok("tmux", "apply", "zelda")
        self.assertIs(self.record()["original"], True)
        self.ok("tmux", "off")
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)

    def test_off_dry_run_changes_nothing(self):
        self.put(self.conf, ORIGINAL)
        self.ok("tmux", "apply", "pokemon")
        before = (self.snapshot(self.home), self.snapshot(self.data))
        done = self.ok("tmux", "off", "--dry-run")
        self.assertIn("Would restore", done.stdout)
        self.assertEqual((self.snapshot(self.home), self.snapshot(self.data)), before)


class LostOriginalTest(SkinsCase):
    """Whatever goes missing, off never deletes a config unless nothing of yours was there."""

    def apply_over_original(self):
        self.put(self.conf, ORIGINAL)
        self.ok("tmux", "apply", "pokemon")

    def assert_refused(self):
        before = (self.snapshot(self.home), self.snapshot(self.data))
        for extra in (("--dry-run",), ()):
            done = self.run_cli("tmux", "off", *extra)
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertIn("Nothing was changed", done.stderr)
            self.assertIn(str(self.saved), done.stderr)
            self.assertNotIn("Traceback", done.stderr)
        self.assertEqual((self.snapshot(self.home), self.snapshot(self.data)), before)
        self.assertTrue(self.conf.is_file())
        self.assertTrue(self.folder.is_dir())

    def assert_restored(self):
        done = self.ok("tmux", "off")
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)
        return done

    def test_a_deleted_backup_restores_from_the_saved_file(self):
        self.apply_over_original()
        self.backups()[0].unlink()
        self.assertIn(str(self.saved), self.assert_restored().stdout)

    def test_a_deleted_saved_file_restores_from_the_backup(self):
        self.apply_over_original()
        self.saved.unlink()
        self.assert_restored()

    def test_lost_data_restores_from_the_saved_file(self):
        self.apply_over_original()
        shutil.rmtree(self.data)
        self.assert_restored()

    def test_backup_and_saved_file_both_gone_is_refused(self):
        self.apply_over_original()
        self.backups()[0].unlink()
        self.saved.unlink()
        self.assert_refused()

    def test_after_a_refusal_your_file_put_in_place_is_restored(self):
        self.apply_over_original()
        self.backups()[0].unlink()
        self.saved.unlink()
        self.assert_refused()
        self.put(self.saved, ORIGINAL)
        self.assert_restored()

    def test_lost_data_without_a_saved_file_is_refused_even_after_a_new_apply(self):
        self.apply_over_original()
        shutil.rmtree(self.data)
        self.saved.unlink()
        self.data.mkdir()
        self.assert_refused()
        self.ok("tmux", "apply", "zelda")
        self.assertIsNone(self.record()["original"])
        self.assertFalse(self.saved.exists())  # a managed config is never saved as yours
        self.assert_refused()
        self.conf.unlink()
        self.ok("tmux", "apply", "zelda")  # the unknown record stays unknown
        self.assert_refused()

    def test_a_managed_file_in_the_saved_place_is_not_used(self):
        self.apply_over_original()
        self.backups()[0].unlink()
        self.saved.write_bytes(self.conf.read_bytes())
        self.assert_refused()

    def test_a_record_that_does_not_make_sense_is_refused(self):
        self.ok("tmux", "apply", "pokemon")
        for record in (None, "x", {}, {"skin": "pokemon"}, {"backup": 5}, {"backup": None, "original": None},
                       {"backup": None, "original": "no"}, {"backup": "../..", "original": True},
                       {"backup": "20000101-000000"}, {"backup": None, "original": True}):
            with self.subTest(record=record):
                self.set_record(record)
                self.assert_refused()

    def test_a_broken_state_file_stops_apply_and_off(self):
        self.apply_over_original()
        for broken in (b"{oops", b"\xff\xfe"):
            self.put(self.data / "state.json", broken)
            before = (self.snapshot(self.home), self.snapshot(self.data))
            for action in (("off",), ("apply", "zelda")):
                done = self.run_cli("tmux", *action)
                self.assertEqual(done.returncode, 1, done.stdout)
                self.assertIn("state.json", done.stderr)
                self.assertNotIn("Traceback", done.stderr)
            self.assertEqual((self.snapshot(self.home), self.snapshot(self.data)), before)

    def test_a_record_of_an_earlier_version_without_an_original_is_trusted(self):
        self.put(self.conf, OLD_MANAGED)
        self.set_record({"skin": "pokemon", "backup": None})
        self.ok("tmux", "off")
        self.assertFalse(self.conf.exists())

    def test_apply_over_an_earlier_managed_config_also_saves_your_original(self):
        self.put(self.conf, OLD_MANAGED)
        self.put(self.data / "backups" / "20261102-090000" / "tmux.conf", ORIGINAL)
        self.set_record({"skin": "pokemon", "backup": "20261102-090000"})
        self.ok("tmux", "apply", "zelda")
        self.assertEqual(self.saved.read_bytes(), ORIGINAL)
        self.assertEqual(len(self.backups()), 1)
        shutil.rmtree(self.data)
        self.assert_restored()

    def failing_apply(self, broken):
        """Run apply in this process while writing any path that broken() picks fails."""
        real = tmux_skins.write_bytes

        def fail(path, data, mode=None):
            if broken(Path(path)):
                raise PermissionError("locked")
            real(path, data, mode)

        with mock.patch.object(tmux_skins, "write_bytes", fail):
            with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
                code = tmux_skins.main(["tmux", "apply", "pokemon"])
        self.assertEqual(code, 1)
        self.assertIn("locked", err.getvalue())

    def test_your_config_is_untouched_when_any_earlier_write_fails(self):
        self.put(self.conf, ORIGINAL)
        for name, broken in (("backup", lambda p: p.parent.parent.name == "backups"),
                             ("saved file", lambda p: p == self.saved),
                             ("record", lambda p: p.name == "state.json"),
                             ("menu", lambda p: p.name == "menu.py"),
                             ("config", lambda p: p == self.conf)):
            with self.subTest(failing=name):
                self.saved.unlink(missing_ok=True)  # so each round has to write it again
                self.failing_apply(broken)
                self.assertEqual(self.conf.read_bytes(), ORIGINAL)
        self.ok("tmux", "apply", "pokemon")
        self.assert_restored()

    def test_a_failed_restore_deletes_nothing(self):
        self.apply_over_original()
        with mock.patch.object(tmux_skins, "write_bytes", side_effect=PermissionError("locked")):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(tmux_skins.main(["tmux", "off"]), 1)
        self.assertTrue(self.folder.is_dir())
        self.assertIs(self.record()["original"], True)
        self.assert_restored()

    def assert_apply_refused(self):
        done = self.run_cli("tmux", "apply", "pokemon")
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("nothing was changed", done.stderr.lower())
        self.assertNotIn("Traceback", done.stderr)
        self.assertFalse(self.folder.exists())

    def test_a_config_that_is_a_folder_is_refused(self):
        self.conf.mkdir()
        self.assert_apply_refused()

    def test_a_config_that_links_to_a_missing_file_is_refused(self):
        try:
            self.conf.symlink_to(self.tmp / "dotfiles" / "tmux.conf")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not allowed here")
        self.assert_apply_refused()
        self.assertTrue(self.conf.is_symlink())

    def test_a_saved_place_that_is_a_folder_stops_apply(self):
        self.put(self.conf, ORIGINAL)
        self.saved.mkdir()
        self.assert_apply_refused()
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)


class EarlierInstallTest(SkinsCase):
    """A config of tovar-shell, its install folder and its data folder."""

    def setUp(self):
        super().setUp()
        self.put(self.conf, OLD_MANAGED)
        self.put(self.old_folder / "open.sh", "old menu\n")
        self.put(self.old_data / "state.json",
                 json.dumps({"tmux": {"skin": "my-skin", "backup": "20261102-090000"}}))
        self.put(self.old_data / "backups" / "20261102-090000" / "tmux.conf", ORIGINAL)
        self.put(self.old_data / "skins" / "my-skin.json", json.dumps(self.skin(display="My Skin")))
        self.before = self.snapshot(self.old_data)

    def marker(self):
        return self.data / "migrated.json"

    def test_the_first_command_copies_skins_backups_and_state(self):
        done = self.ok("tmux", "status")
        self.assertIn("Copied", done.stderr)
        copied = self.snapshot(self.data)
        del copied["migrated.json"]
        self.assertEqual(copied, self.before)
        self.assertEqual(self.snapshot(self.old_data), self.before)
        self.assertEqual(self.conf.read_bytes(), OLD_MANAGED)
        self.assertEqual(self.ok("tmux", "status").stderr, "")

    def test_the_old_header_is_managed(self):
        info = json.loads(self.ok("tmux", "status", "--json").stdout)
        self.assertEqual((info["managed"], info["applied_skin"]), (True, "my-skin"))

    def test_off_right_after_the_move_restores_the_original_and_removes_the_old_folder(self):
        self.ok("tmux", "off")
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)
        self.assertFalse(self.old_folder.exists())
        self.assertEqual(self.snapshot(self.old_data), self.before)

    def test_apply_keeps_the_old_folder_and_off_removes_both(self):
        self.ok("tmux", "apply", "my-skin")
        self.assertEqual((self.old_folder / "open.sh").read_bytes(), b"old menu\n")
        self.assertTrue(self.conf.read_bytes().startswith(b"# tmux-skins tmux config"))
        self.assertEqual(self.saved.read_bytes(), ORIGINAL)
        self.ok("tmux", "off")
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)
        self.assertFalse(self.old_folder.exists())
        self.assertFalse(self.folder.exists())

    def test_nothing_of_yours_is_overwritten(self):
        self.put(self.data / "skins" / "my-skin.json", "mine")
        self.put(self.data / "state.json", json.dumps({"tmux": {"skin": "new", "backup": None, "original": False}}))
        self.ok("tmux", "status")
        self.assertEqual((self.data / "skins" / "my-skin.json").read_bytes(), b"mine")
        self.assertEqual(self.record()["skin"], "new")

    def test_the_marker_stops_a_second_copy(self):
        self.ok("tmux", "off")
        self.ok("tmux", "status")
        self.assertIsNone(self.record())

    def test_a_failed_copy_stops_the_command_and_is_tried_again(self):
        real = tmux_skins.write_bytes

        def fail(path, data, mode=None):
            if Path(path).name == "state.json":
                raise PermissionError("locked")
            real(path, data, mode)

        with mock.patch.object(tmux_skins, "write_bytes", fail):
            with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(tmux_skins.main(["tmux", "off"]), 1)
        self.assertIn("locked", err.getvalue())
        self.assertFalse(self.marker().exists())
        self.assertEqual(self.conf.read_bytes(), OLD_MANAGED)
        self.assertTrue(self.old_folder.is_dir())
        self.ok("tmux", "off")
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)

    def test_without_the_old_data_off_is_refused(self):
        shutil.rmtree(self.old_data)
        for _ in range(2):
            done = self.run_cli("tmux", "off")
            self.assertEqual(done.returncode, 1, done.stdout)
            self.assertEqual(self.conf.read_bytes(), OLD_MANAGED)
            self.assertTrue(self.old_folder.is_dir())
            self.ok("tmux", "apply", "default")
            self.conf.write_bytes(OLD_MANAGED)
        self.assertFalse(self.saved.exists())

    def test_a_new_user_gets_no_marker(self):
        shutil.rmtree(self.old_data)
        self.ok("tmux", "status")
        self.assertFalse(self.marker().exists())

    def test_the_data_folder_may_be_the_old_one(self):
        self.ok("tmux", "off", "--data", str(self.old_data))
        self.assertEqual(self.conf.read_bytes(), ORIGINAL)


class ActiveSetTest(SkinsCase):
    """The active set: the master's spinner set once there is a master, else the state of an earlier
    version, else the oldest plugins."""

    def master(self, name):
        self.set_master(json.dumps({"format": 1, "spinner": {"set": name, "custom": None}}))

    def test_the_master_spinner_set_wins_over_the_old_state(self):
        self.set_old_state("movies")
        self.master("zelda")
        self.assertEqual(tmux_skins.active_set(), "zelda")

    def test_the_old_state_is_used_only_while_there_is_no_master(self):
        self.set_old_state("movies")
        self.assertEqual(tmux_skins.active_set(), "movies")
        for text in ('{"format": 1, "spinner": {"set": null}}', '{"format": 1}',
                     '{"format": 2, "spinner": {"set": "zelda"}}', '{"format": 1, "spinner": "x"}', "{oops", "[]"):
            with self.subTest(text=text):
                self.set_master(text)
                self.assertIsNone(tmux_skins.active_set())

    def test_the_oldest_plugins_come_last(self):
        self.put(self.config / "settings.json", json.dumps({"spinnerTipsOverride": {
            "tipsFile": "/home/x/.claude/tovar-themes/pokemon/tips.json"}}))
        self.master(None)
        self.assertEqual(tmux_skins.active_set(), "pokemon")

    def test_the_old_state_file_can_be_named_by_the_environment(self):
        other = self.tmp / "other.json"
        self.put(other, '{"theme": "memes"}')
        with mock.patch.dict(os.environ, {"TMUX_SKINS_STATE": str(other)}):
            self.assertEqual(tmux_skins.active_set(), "memes")


class ListStatusCreateTest(SkinsCase):
    def test_list_marks_applied_and_set_match(self):
        self.set_old_state("zelda")
        self.ok("tmux", "apply", "pokemon")
        data = json.loads(self.ok("tmux", "list", "--json").stdout)
        rows = {r["name"]: r for r in data["skins"]}
        self.assertTrue(rows["pokemon"]["applied"])
        self.assertTrue(rows["zelda"]["matches_set"])
        self.assertEqual(data["active_set"], "zelda")

    def test_status_suggests_the_skin_for_the_set(self):
        self.set_old_state("movies")
        info = json.loads(self.ok("tmux", "status", "--json").stdout)
        self.assertEqual(info["suggested_skin"], "movies")
        self.assertFalse(info["managed"])

    def test_create_saves_a_valid_draft_and_rejects_a_bad_one(self):
        good = self.tmp / "good.json"
        good.write_text(json.dumps(self.skin(display="Star Wars")), encoding="utf-8")
        self.ok("tmux", "create", "star-wars", "--file", str(good))
        self.assertTrue((self.data / "skins" / "star-wars.json").is_file())
        self.assertIn("star-wars", self.ok("tmux", "list").stdout)
        bad = self.tmp / "bad.json"
        bad.write_text(json.dumps(self.skin(menu__layout="grid")), encoding="utf-8")
        done = self.run_cli("tmux", "create", "bad-one", "--file", str(bad))
        self.assertEqual(done.returncode, 1)
        self.assertFalse((self.data / "skins" / "bad-one.json").exists())

    def test_create_needs_a_clean_name(self):
        draft = self.tmp / "d.json"
        draft.write_text(json.dumps(self.skin()), encoding="utf-8")
        self.assertEqual(self.run_cli("tmux", "create", "Bad Name", "--file", str(draft)).returncode, 1)

    def test_status_names_the_tools_file_in_use_and_the_one_to_write(self):
        def tools():
            info = json.loads(self.ok("tmux", "status", "--json").stdout)
            return info["tools_file"], info["tools_file_to_write"]

        new, old = self.tmux / "tmux-skins-tools.json", self.tmux / "tovar-tools.json"
        self.assertEqual(tools(), (str(new), str(new)))
        self.put(old, "[]")
        self.assertEqual(tools(), (str(old), str(new)))
        self.put(new, "[]")
        self.assertEqual(tools(), (str(new), str(new)))

    def test_no_message_or_written_file_says_theme_or_the_old_name(self):
        draft = self.tmp / "d.json"
        draft.write_text(json.dumps(self.skin()), encoding="utf-8")
        self.put(self.conf, "mine\n")
        runs = [("--help",), ("tmux", "list"), ("tmux", "status"), ("tmux", "status", "--json"),
                ("tmux", "list", "--json"), ("tmux", "apply", "--dry-run"), ("tmux", "apply", "zelda"),
                ("tmux", "off", "--dry-run"), ("tmux", "show", "nope"), ("tmux", "create", "x", "--file", str(draft)),
                ("tmux", "off"), ("tmux", "off")]
        texts = []
        for args in runs:
            done = self.run_cli(*args)
            texts.append((args, done.stdout + done.stderr))
        self.ok("tmux", "apply", "zelda")
        texts += [(p.name, p.read_text(encoding="utf-8")) for p in (self.conf, self.folder / "open.sh")]
        for what, text in texts:
            text = text.replace(str(self.tmp), "").replace(json.dumps(str(self.tmp))[1:-1], "").lower()
            self.assertNotIn("theme", text, what)
            self.assertNotIn("tovar", text, what)


def load_menu():
    spec = importlib.util.spec_from_file_location("menu_under_test", PLUGIN / "tmux" / "menu.py")
    module = importlib.util.module_from_spec(spec)
    with mock.patch.object(sys, "argv", ["menu.py", "%0", "@0", "$0", "/dev/pts/0"]):
        spec.loader.exec_module(module)
    return module


# menu.py imports curses, which needs the _curses module (not part of Python on Windows).
needs_curses = unittest.skipUnless(importlib.util.find_spec("_curses"), "_curses is not importable")


class ToolsFileTest(SkinsCase):
    """Which tools file the menu reads. Nothing here draws, so an empty curses module is enough."""

    def setUp(self):
        super().setUp()
        self.new, self.old = self.tmux / "tmux-skins-tools.json", self.tmux / "tovar-tools.json"
        with mock.patch.dict(sys.modules, {"curses": types.ModuleType("curses")}):
            self.menu = load_menu()

    def tools(self):
        return {name: (command, pause) for name, command, pause in self.menu.tool_list()}

    def own(self, path, name):
        self.put(path, json.dumps([{"name": name, "command": "true"}]))

    def test_tools_include_the_built_ins_and_your_own(self):
        self.put(self.new, json.dumps([{"name": "Media space", "command": "du -sh /srv/media/*", "pause": True},
                                       {"name": 5}, {"command": "no name"}]))
        tools = self.tools()
        self.assertIn("Scratch terminal", tools)
        self.assertIn("Disk space", tools)
        self.assertEqual(tools["Media space"], ("du -sh /srv/media/*", True))
        self.assertNotIn(5, tools)

    def test_a_broken_tools_file_is_ignored(self):
        self.own(self.old, "Old")
        self.put(self.new, "not json")
        self.assertIn("Scratch terminal", self.tools())
        self.assertNotIn("Old", self.tools())

    def test_the_old_file_is_read_only_while_the_new_one_is_missing(self):
        self.own(self.old, "Old")
        self.assertIn("Old", self.tools())
        self.own(self.new, "New")
        self.assertIn("New", self.tools())
        self.assertNotIn("Old", self.tools())

    def test_apply_and_off_leave_your_tools_files_alone(self):
        self.put(self.new, "[]")
        self.put(self.old, "[ ]")
        self.ok("tmux", "apply", "videogames")
        self.ok("tmux", "off")
        self.assertEqual((self.new.read_bytes(), self.old.read_bytes()), (b"[]", b"[ ]"))


class MenuTest(SkinsCase):
    def test_menu_script_compiles(self):
        source = (PLUGIN / "tmux" / "menu.py").read_text(encoding="utf-8")
        compile(source, "menu.py", "exec")

    @needs_curses
    def test_every_layout_sketch_has_one_pane_each_and_stays_inside_the_window(self):
        menu = load_menu()
        for name, _ in menu.LAYOUTS:
            for n in range(2, 7):
                panes = menu.sketch(name, n)
                self.assertEqual(len(panes), n, (name, n))
                for p in panes:
                    self.assertGreater(p["w"], 0, (name, n))
                    self.assertGreater(p["h"], 0, (name, n))
                    self.assertLessEqual(p["l"] + p["w"], 100, (name, n))
                    self.assertLessEqual(p["t"] + p["h"], 30, (name, n))

    @needs_curses
    def test_layout_sketch_panes_do_not_overlap(self):
        menu = load_menu()
        for name, _ in menu.LAYOUTS:
            for n in range(2, 7):
                panes = menu.sketch(name, n)
                for i, a in enumerate(panes):
                    for b in panes[i + 1:]:
                        apart = (a["l"] + a["w"] <= b["l"] or b["l"] + b["w"] <= a["l"]
                                 or a["t"] + a["h"] <= b["t"] or b["t"] + b["h"] <= a["t"])
                        self.assertTrue(apart, (name, n, a, b))

    @needs_curses
    def test_every_layout_is_a_real_tmux_layout(self):
        names = {name for name, _ in load_menu().LAYOUTS}
        self.assertEqual(names, {"even-horizontal", "even-vertical", "main-vertical",
                                 "main-horizontal", "tiled"})

    def test_the_popup_script_hands_the_client_to_the_menu(self):
        self.ok("tmux", "apply", "videogames")
        text = (self.folder / "open.sh").read_text(encoding="utf-8")
        self.assertIn('menu.py" "$1" "$2" "$3" "$4"', text)

    def test_closing_a_session_moves_you_to_another_one(self):
        self.ok("tmux", "apply", "videogames")
        self.assertIn("detach-on-destroy off", self.conf.read_text(encoding="utf-8"))


class SkillTest(unittest.TestCase):
    def test_skill_has_a_name_and_description(self):
        head = SKILL.split("---")[1]
        self.assertIn("name: tmux", head)
        self.assertIn("description:", head)

    def test_every_command_in_the_skill_is_a_real_action(self):
        actions = re.findall(r"tmux_skins\.py\"[^\n]*?\btmux ([a-z]+)", SKILL)
        self.assertTrue(actions)
        for action in actions:
            self.assertIn(action, tmux_skins.TMUX_ACTIONS)

    def test_skill_covers_every_action(self):
        for action in tmux_skins.TMUX_ACTIONS:
            self.assertRegex(SKILL, rf"tmux_skins\.py\"[^\n]*\btmux {action}\b", action)

    def test_the_skill_explains_the_saved_file_and_the_refusal(self):
        for phrase in ("~/.tmux.conf.before-tmux-skins", "Nothing was changed", "tools_file_to_write",
                       "~/.config/tmux/tmux-skins-tools.json"):
            self.assertIn(phrase, SKILL)

    def test_neither_the_skill_nor_the_manifest_says_theme_or_the_old_name(self):
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual((manifest["name"], manifest["version"]), ("tmux-skins", "2.0.0"))
        shown = SKILL + manifest["description"] + " ".join(manifest["keywords"])
        for word in ("theme", "tovar"):
            self.assertNotIn(word, shown.lower())


if __name__ == "__main__":
    unittest.main()
