"""The one time move of an earlier version's files into <config>/customize.

The old data folder is only ever read. Everything runs on a temp copy of the old user.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tovar_helpers import SCRIPTS, copy_fixture, write_old_theme, sample_theme

from engine import files, memory, migrate, parts, sets, style

PARTS = ("spinner", "tips", "startup", "agentNames")


def snapshot(folder, skip=()):
    """Relative path -> bytes of every file under folder."""
    found = {}
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(folder).as_posix()
        if path.is_file() and not any(rel == s or rel.startswith(s + "/") for s in skip):
            found[rel] = path.read_bytes()
    return found


class MigrateCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.root = Path(holder.name)
        self.use(self.root / "one")
        patch = mock.patch.dict(os.environ)
        patch.start()
        self.addCleanup(patch.stop)
        self.point_at(self.root / "one")

    def use(self, root):
        copy_fixture(root)
        self.config, self.user = root / "config", root / "home"
        self.old = self.config / "plugins" / "data" / "tovar-core-tovar"
        self.home = self.config / "customize"
        self.before = snapshot(self.old)

    def point_at(self, root):
        os.environ.update({"HOME": str(root / "home"), "USERPROFILE": str(root / "home"),
                           "CLAUDE_CONFIG_DIR": str(root / "config"),
                           "TOVAR_EXAMPLES": str(SCRIPTS.parent / "examples")})
        for key in ("CLAUDE_PLUGIN_DATA", "TOVAR_STATE"):
            os.environ.pop(key, None)

    def fresh_user(self):
        """No old data and no old markers."""
        shutil.rmtree(self.config)
        self.config.mkdir()
        self.before = {}

    def text(self, path):
        return path.read_bytes().decode("utf-8")

    def json(self, path):
        return json.loads(self.text(path))

    def put(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def settings(self):
        return self.json(self.config / "settings.json")

    def master(self):
        return self.json(self.home / "settings.json")

    def marker(self):
        return self.json(self.home / "migrated.json")

    def new_backups(self):
        return [b["name"] for b in files.list_backups() if b["name"] != "20261101-120000"]

    def skipped(self):
        return sorted(s["item"] for s in self.marker()["skipped"])

    def assert_old_untouched(self):
        self.assertEqual(snapshot(self.old), self.before)


class FreshUserTest(MigrateCase):
    def test_only_the_marker_is_written(self):
        self.fresh_user()
        self.put(self.config / "settings.json", '{"model": "opus",  "outputStyle": "Mine"}')
        self.put(self.config / "CLAUDE.md", "mine\n")
        self.put(self.config / "output-styles" / "mine.md", "---\nname: Mine\n---\nx\n")
        before = snapshot(self.config)
        self.assertEqual(migrate.ensure_migrated(), [])
        self.assertEqual(snapshot(self.config, skip=("customize",)), before)
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), [".lock", "migrated.json"])
        self.assertEqual((self.marker()["skipped"], self.marker()["kept"]), ([], []))

    def test_broken_files_of_your_own_are_left_alone_and_not_reported(self):
        self.fresh_user()
        self.put(self.config / "settings.json", "{oops")
        self.put(self.config / "CLAUDE.md", "<!-- customize:start -->\n")
        self.assertEqual(migrate.ensure_migrated(), [])
        self.assertEqual(self.marker()["skipped"], [])

    def test_a_current_master_and_block_are_not_touched(self):
        self.fresh_user()
        self.put(self.home / "settings.json", '{"format": 1, "spinner": {"set": "pokemon", "custom": null}}')
        self.put(self.config / "CLAUDE.md", "<!-- customize:start -->\n<!-- customize:a -->\nA\n<!-- customize:end -->\n")
        before = snapshot(self.config)
        migrate.ensure_migrated()
        self.assertEqual(snapshot(self.config, skip=("customize/migrated.json", "customize/.lock")), before)


class OldUserTest(MigrateCase):
    def migrate(self):
        return migrate.ensure_migrated()

    def test_the_old_folder_stays_byte_identical(self):
        self.migrate()
        self.assert_old_untouched()

    def test_sets_styles_and_memory_are_copied(self):
        self.migrate()
        saved = sets.read_set(self.home / "sets" / "star-wars" / "set.json")
        self.assertEqual(saved, sets.normalize(sets.read_item(self.old / "themes" / "star-wars")))
        self.assertEqual(sets.problems(saved), [])
        self.assertEqual((self.home / "styles" / "terse.md").read_bytes(), self.before["styles/terse.md"])
        self.assertEqual((self.home / "memory" / "commits.md").read_bytes(), self.before["memory/commits.md"])

    def test_old_backups_are_copied_listed_once_and_restorable(self):
        self.migrate()
        legacy = self.home / "backups" / "legacy" / "20261101-120000"
        self.assertEqual(snapshot(legacy), snapshot(self.old / "backups" / "20261101-120000"))
        names = [b["name"] for b in files.list_backups()]
        self.assertEqual(len(names), 2)
        self.assertEqual(names[-1], "20261101-120000")
        files.restore("20261101-120000")
        self.assertEqual(self.settings(), {"includeCoAuthoredBy": False})
        self.assert_old_untouched()

    def test_the_master_is_built_from_the_real_files(self):
        self.migrate()
        master = self.master()
        for part in PARTS:
            self.assertEqual((master[part]["set"], master[part]["custom"]), ("star-wars", None), part)
            self.assertNotIn("legacy", master[part])
        for part in ("spinner", "tips", "startup"):
            self.assertIsNone(master[part]["before"], part)
        self.assertEqual(master["style"]["name"], "eli5")
        found, _ = parts.status()
        self.assertFalse(any(info["changed"] for info in found.values()))
        self.assertEqual(style.status(), ("eli5", False))
        self.assertFalse(memory.drifted())

    def test_the_rewrites(self):
        old_settings = self.settings()
        old_style = (self.config / "output-styles" / "tovar-eli5.md").read_bytes()
        old_notes = self.text(self.config / "CLAUDE.md")
        self.migrate()
        tips = self.home / "active" / "tips.json"
        expected = {**old_settings, "spinnerTipsOverride": {"tipsFile": str(tips), "label": "Holocron"}}
        self.assertEqual(self.settings(), expected)
        self.assertEqual(self.json(tips),
                         sets.plugin_tips("Star Wars") + [f"Holocron fact {i:02}." for i in range(1, 16)])
        self.assertEqual(self.json(self.home / "active" / "agent-names.json"),
                         self.json(self.old / "active" / "theme" / "star-wars" / "names.json"))
        self.assertEqual(sorted(p.name for p in (self.config / "output-styles").iterdir()), ["customize-eli5.md"])
        self.assertEqual((self.config / "output-styles" / "customize-eli5.md").read_bytes(), old_style)
        notes = self.text(self.config / "CLAUDE.md")
        self.assertEqual(notes, old_notes.replace("<!-- tovar:", "<!-- customize:"))
        self.assertEqual(memory.enabled(), ["commits", "plain-writing"])
        self.assertEqual(memory.master_block(self.text(self.home / "memory.md")), memory.real_block(notes))

    def test_one_backup_holds_the_rewrites_and_undoes_them_all(self):
        real = ("settings.json", "CLAUDE.md", "output-styles")
        before = {k: v for k, v in snapshot(self.config).items() if k.split("/")[0] in real}
        notes = self.migrate()
        self.assertEqual(len(self.new_backups()), 1)
        self.assertTrue(any(self.new_backups()[0] in line for line in notes))
        files.restore(self.new_backups()[0])
        after = {k: v for k, v in snapshot(self.config).items() if k.split("/")[0] in real}
        self.assertEqual(json.loads(after.pop("settings.json")), json.loads(before.pop("settings.json")))
        self.assertEqual(after, before)
        self.assertFalse((self.home / "memory.md").exists())
        self.assertFalse((self.home / "active" / "tips.json").exists())
        # The earlier state is understood, and the move does not run a second time.
        self.assertEqual(parts.users("star-wars"), list(PARTS))
        self.assertEqual(style.active_name(), "eli5")
        self.assertEqual(migrate.ensure_migrated(), [])

    def test_it_runs_once(self):
        self.assertTrue(self.migrate())
        shutil.rmtree(self.home / "sets" / "star-wars")
        (self.home / "styles" / "terse.md").unlink()
        before = snapshot(self.config)
        self.assertEqual(self.migrate(), [])
        self.assertEqual(snapshot(self.config), before)

    def test_nothing_of_yours_is_overwritten(self):
        mine = {self.home / "styles" / "terse.md": "mine style\n",
                self.home / "memory" / "commits.md": "mine snippet\n",
                self.home / "sets" / "star-wars" / "set.json": sets.set_text(sample_theme("Mine"))}
        for path, text in mine.items():
            self.put(path, text)
        notes = "\n".join(self.migrate())
        for path, text in mine.items():
            self.assertEqual(self.text(path), text)
        self.assertEqual(sorted(k["item"] for k in self.marker()["kept"]),
                         ["memory/commits.md", "styles/terse.md", "themes/star-wars"])
        self.assertIn("themes/star-wars", notes)
        self.assertEqual(self.skipped(), [])
        self.assert_old_untouched()

    def test_a_newer_master_stops_the_move_without_a_marker(self):
        self.put(self.home / "settings.json", '{"format": 2}')
        before = snapshot(self.config)
        self.assertEqual(self.migrate(), [])
        self.assertEqual(snapshot(self.config), before)

    def test_the_legacy_markers_of_the_part_commands_are_cleared(self):
        folder = str(self.old / "active" / "theme" / "star-wars")
        self.put(self.config / "settings.json", json.dumps({
            "spinnerVerbs": {"mode": "replace", "verbs": ["New"]},
            "companyAnnouncements": ["Old line"],
            "spinnerTipsOverride": {"tipsFile": str(self.home / "active" / "tips.json"), "label": "x"}}))
        self.put(self.home / "settings.json", json.dumps({
            "format": 1,
            "spinner": {"set": "pokemon", "custom": None, "before": None},
            "tips": {"set": "pokemon", "custom": None, "label": None, "before": None},
            "startup": {"set": None, "custom": None, "legacy": folder},
            "agentNames": {"set": None, "custom": None, "legacy": None}}))
        self.migrate()
        master = self.master()
        self.assertEqual([master[p]["set"] for p in PARTS], ["pokemon", "pokemon", "star-wars", None])
        self.assertFalse(any("legacy" in master[p] for p in PARTS))
        self.assertIsNone(master["startup"]["before"])
        self.assertEqual(self.settings()["companyAnnouncements"], ["Old line"])
        self.assertFalse((self.home / "active" / "agent-names.json").exists())

    def test_the_old_state_is_handled_when_the_old_folder_is_gone(self):
        shutil.rmtree(self.old)
        old_settings = self.settings()
        notes = "\n".join(self.migrate())
        master = self.master()
        self.assertEqual((master["spinner"]["set"], master["startup"]["set"]), ("star-wars", "star-wars"))
        self.assertEqual((master["tips"]["set"], master["agentNames"]["set"]), (None, None))
        self.assertEqual(self.settings(), old_settings)
        self.assertEqual(self.skipped(), ["parts"])
        self.assertIn("tips", notes)
        self.assertEqual(memory.enabled(), ["commits", "plain-writing"])


class MissingContentTest(MigrateCase):
    def test_a_part_that_cannot_be_adopted_keeps_its_marker_for_later(self):
        folder = self.old / "active" / "theme" / "gone"
        self.put(self.config / "settings.json", "{}")
        self.put(self.home / "settings.json", json.dumps(
            {"format": 1, "agentNames": {"set": None, "custom": None, "legacy": str(folder)}}))
        migrate.ensure_migrated()
        self.assertEqual(self.skipped(), ["parts"])
        self.assertEqual(self.master()["agentNames"]["legacy"], str(folder))
        backups = self.new_backups()
        self.assertEqual(migrate.ensure_migrated(), [])
        self.assertEqual(self.new_backups(), backups)
        self.put(folder / "names.json", '["Ann"]')
        migrate.ensure_migrated()
        self.assertEqual(self.skipped(), [])
        self.assertEqual(self.master()["agentNames"]["set"], "gone")
        self.assertNotIn("legacy", self.master()["agentNames"])


class BrokenItemTest(MigrateCase):
    def break_items(self):
        write_old_theme(self.old / "themes" / "broken", sample_theme("Broken"))
        (self.old / "themes" / "broken" / "tips.json").write_text("{oops", encoding="utf-8")
        write_old_theme(self.old / "themes" / "partial", sample_theme("Partial"))
        (self.old / "themes" / "partial" / "extras.json").unlink()
        (self.old / "memory" / "latin.md").write_bytes(b"caf\xe9\n")
        self.put(self.old / "backups" / "20250101-000000" / "manifest.json", "{oops")
        self.before = snapshot(self.old)

    def test_the_rest_is_moved_and_the_broken_ones_are_reported(self):
        self.break_items()
        notes = "\n".join(migrate.ensure_migrated())
        bad = ["backups/20250101-000000", "memory/latin.md", "themes/broken", "themes/partial"]
        self.assertEqual(self.skipped(), bad)
        for item in bad:
            self.assertIn(item, notes)
        self.assertTrue((self.home / "sets" / "star-wars" / "set.json").is_file())
        self.assertTrue((self.home / "memory" / "commits.md").is_file())
        self.assertFalse((self.home / "sets" / "broken").exists())
        self.assertFalse((self.home / "memory" / "latin.md").exists())
        self.assertEqual(len(files.list_backups()), 2)
        self.assertEqual(self.master()["spinner"]["set"], "star-wars")
        self.assert_old_untouched()

    def test_a_fixed_item_is_moved_by_the_next_command_and_nothing_else_again(self):
        self.break_items()
        migrate.ensure_migrated()
        self.assertEqual(migrate.ensure_migrated(), [])      # still broken, said once
        shutil.rmtree(self.home / "sets" / "star-wars")
        (self.old / "memory" / "latin.md").write_text("café\n", encoding="utf-8")
        notes = "\n".join(migrate.ensure_migrated())
        self.assertIn("memory/latin.md", notes)
        self.assertEqual((self.home / "memory" / "latin.md").read_text(encoding="utf-8"), "café\n")
        self.assertFalse((self.home / "sets" / "star-wars").exists())
        self.assertNotIn("memory/latin.md", self.skipped())
        self.assertEqual(len(self.skipped()), 3)

    def test_a_broken_item_you_removed_is_dropped_without_saying_it_moved(self):
        self.break_items()
        migrate.ensure_migrated()
        (self.old / "memory" / "latin.md").unlink()
        self.assertNotIn("latin", "\n".join(migrate.ensure_migrated()))
        self.assertNotIn("memory/latin.md", self.skipped())

    def test_a_broken_claude_md_block_waits_and_the_rest_is_done(self):
        notes = self.config / "CLAUDE.md"
        good = self.text(notes)
        self.put(notes, good.replace("<!-- tovar:end -->", ""))
        migrate.ensure_migrated()
        self.assertEqual(self.skipped(), ["memory"])
        self.assertFalse((self.home / "memory.md").exists())
        self.assertEqual(self.master()["spinner"]["set"], "star-wars")
        self.put(notes, good)
        migrate.ensure_migrated()
        self.assertEqual(self.skipped(), [])
        self.assertEqual(self.text(notes), good.replace("<!-- tovar:", "<!-- customize:"))

    def test_a_broken_settings_file_waits_and_the_rest_is_done(self):
        path = self.config / "settings.json"
        good = self.text(path)
        self.put(path, good + "oops")
        migrate.ensure_migrated()
        self.assertEqual(self.skipped(), ["parts", "style"])
        self.assertEqual(self.text(path), good + "oops")
        self.assertEqual(memory.enabled(), ["commits", "plain-writing"])
        self.put(path, good)
        migrate.ensure_migrated()
        self.assertEqual(self.skipped(), [])
        self.assertEqual((self.master()["spinner"]["set"], self.master()["style"]["name"]), ("star-wars", "eli5"))


class Stop(BaseException):
    """Stands for a process that is killed: nothing catches it."""


class InterruptionTest(MigrateCase):
    VOLATILE = ("customize/backups", "customize/migrated.json", "customize/.lock", "customize/.migrating")

    def result(self):
        return {k: v for k, v in snapshot(self.config, skip=self.VOLATILE).items()
                if not k.startswith("plugins/")}

    def start_over(self):
        """A new old user in the same folder, so the paths written into the files are the same."""
        root = self.root / "cut"
        shutil.rmtree(root, ignore_errors=True)
        self.use(root)
        self.point_at(root)

    def stop_after(self, count):
        """Patch every way of changing a file so the run dies before change number count + 1."""
        done = [0]

        def counted(real):
            def call(*args, **kwargs):
                if done[0] >= count:
                    raise Stop()
                done[0] += 1
                return real(*args, **kwargs)
            return call

        return (mock.patch.object(files, "atomic_write", counted(files.atomic_write)),
                mock.patch.object(shutil, "copytree", counted(shutil.copytree)),
                mock.patch.object(Path, "unlink", counted(Path.unlink)))

    def test_a_run_after_an_interruption_ends_like_a_clean_one(self):
        self.start_over()
        migrate.ensure_migrated()
        clean = self.result()
        for count in range(60):
            self.start_over()
            first, second, third = self.stop_after(count)
            try:
                with first, second, third:
                    migrate.ensure_migrated()
                finished = True
            except Stop:
                finished = False
                self.assertFalse((self.home / "migrated.json").exists(), count)
                migrate.ensure_migrated()
            with self.subTest(count=count):
                self.assertEqual(self.result(), clean)
                self.assertEqual((self.marker()["skipped"], self.marker()["kept"]), ([], []))
                self.assertTrue((self.home / "backups" / "legacy" / "20261101-120000").is_dir())
                self.assert_old_untouched()
            if finished:
                break
        else:
            self.fail("the move never finished")
        self.assertGreater(count, 8)


class CommandLineTest(MigrateCase):
    def start(self, *args):
        return subprocess.Popen([sys.executable, str(SCRIPTS / "customize.py"), *args], env=os.environ,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")

    def run_cli(self, *args):
        process = self.start(*args)
        out, errors = process.communicate(timeout=90)
        return process.returncode, out, errors

    def test_the_session_start_call_moves_everything_and_keeps_stdout_clean(self):
        code, out, errors = self.run_cli("agent-names", "active", "--json")
        self.assertEqual(code, 0, errors)
        self.assertEqual(json.loads(out)["data"]["set"], "star-wars")
        self.assertIn("customize: Moved", errors)
        self.assertTrue((self.home / "migrated.json").is_file())
        self.assertEqual(self.run_cli("agent-names", "active", "--json")[2], "")

    def test_status_lists_what_could_not_be_moved(self):
        (self.old / "memory" / "latin.md").write_bytes(b"caf\xe9\n")
        self.run_cli("set", "list")
        code, out, errors = self.run_cli("status")
        self.assertEqual(code, 0, errors)
        self.assertIn("not moved yet: memory/latin.md", out)

    def test_processes_started_at_once_move_everything_once(self):
        running = [self.start("status", "--json") for _ in range(4)]
        results = [(p.communicate(timeout=90), p.returncode) for p in running]
        for (out, errors), code in results:
            self.assertEqual(code, 0, errors)
            self.assertEqual(json.loads(out)["data"]["spinner"]["set"], "star-wars")
        self.assertEqual(sum("Moved" in errors for (_, errors), _ in results), 1)
        self.assertEqual(len(self.new_backups()), 1)
        self.assertEqual((self.marker()["skipped"], self.marker()["kept"]), ([], []))
        self.assert_old_untouched()


if __name__ == "__main__":
    unittest.main()
