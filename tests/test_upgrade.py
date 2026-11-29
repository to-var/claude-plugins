"""An existing user's files keep working. These tests pin today's behaviour before any rename.

tests/fixtures/old_user holds the config folder and home of a user who applied a theme, a style,
two memory snippets and a tmux skin. {CONFIG} and {HOME} are placeholders for absolute paths.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tovar_helpers import REPO, SCRIPTS, old_theme_files

from engine import files, memory, sets

FIXTURE = REPO / "tests" / "fixtures" / "old_user"
SHELL_SCRIPT = REPO / "plugins" / "tovar-shell" / "scripts" / "tovar_shell.py"
sys.path.insert(0, str(SHELL_SCRIPT.parent))
import tovar_shell  # noqa: E402

EXAMPLES = ["memes", "movies", "pokemon", "pop-culture", "smash-bros", "videogames"]


def copy_fixture(root):
    """Copy the old user into root/config and root/home, with the placeholders filled in.

    Line endings become LF, as the programs wrote them, even if git checked out CRLF.
    """
    paths = {"{CONFIG}": root / "config", "{HOME}": root / "home"}
    for source in FIXTURE.rglob("*"):
        if not source.is_file():
            continue
        text = source.read_bytes().decode("utf-8").replace("\r\n", "\n")
        for mark, path in paths.items():
            value = str(path)
            if source.suffix == ".json":
                value = json.dumps(value)[1:-1]
            text = text.replace(mark, value)
        target = root / source.relative_to(FIXTURE)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))


class OldUserCase(unittest.TestCase):
    """Runs against a temp copy of the old user. Never touches the real home folder."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)
        copy_fixture(self.tmp)
        self.config, self.home = self.tmp / "config", self.tmp / "home"
        self.core = self.config / "plugins" / "data" / "tovar-core-tovar"
        self.shell = self.config / "plugins" / "data" / "tovar-shell-tovar"
        patch = mock.patch.dict(os.environ, {
            "HOME": str(self.home), "USERPROFILE": str(self.home),  # Windows reads USERPROFILE
            "CLAUDE_CONFIG_DIR": str(self.config)})
        patch.start()
        self.addCleanup(patch.stop)
        for key in ("CLAUDE_PLUGIN_DATA", "TOVAR_EXAMPLES", "TOVAR_STATE"):
            os.environ.pop(key, None)

    def run_script(self, script, data, *args):
        done = subprocess.run([sys.executable, str(script), "--data", str(data), *args],
                              capture_output=True, text=True, encoding="utf-8", env=os.environ)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def core_json(self, *args):
        return json.loads(self.run_script(SCRIPTS / "tovar.py", self.core, *args, "--json"))["data"]

    def core_run(self, *args):
        return self.run_script(SCRIPTS / "tovar.py", self.core, *args)

    def shell_run(self, *args):
        # --data comes after the area and action, and no --reload, so tmux is never called.
        done = subprocess.run([sys.executable, str(SHELL_SCRIPT), *args, "--data", str(self.shell)],
                              capture_output=True, text=True, encoding="utf-8", env=os.environ)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def settings(self):
        return json.loads((self.config / "settings.json").read_text(encoding="utf-8"))


class FixtureTest(OldUserCase):
    def test_the_saved_theme_is_in_the_format_earlier_versions_wrote(self):
        folder = self.core / "themes" / "star-wars"
        saved = sets.read_item(folder)
        self.assertEqual(sets.problems(saved), [])
        for name, text in old_theme_files(saved).items():
            self.assertEqual(files.read_text(folder / name), text, name)

    def test_the_memory_block_is_in_the_format_the_engine_writes(self):
        own = files.read_text(self.core / "memory" / "commits.md")
        example = files.read_text(REPO / "plugins" / "tovar-core" / "examples" / "memory" / "plain-writing.md")
        text = files.read_text(self.config / "CLAUDE.md")
        block = memory.render([("commits", own), ("plain-writing", example)])
        self.assertEqual(memory.merge(text, block), text)

    def test_the_tmux_config_has_the_managed_header(self):
        self.assertTrue(tovar_shell.is_managed(files.read_text(self.home / ".tmux.conf")))


class ThemeUpgradeTest(OldUserCase):
    def test_list_shows_the_examples_and_the_saved_theme_as_active(self):
        rows = self.core_json("theme", "list")
        self.assertEqual({r["name"]: (r["source"], r["active"]) for r in rows},
                         {**{n: ("example", False) for n in EXAMPLES}, "star-wars": ("yours", True)})

    def test_the_active_snapshot_reads_the_old_files(self):
        data = self.core_json("theme", "active")
        self.assertEqual((data["name"], data["label"]), ("star-wars", "Holocron"))
        self.assertEqual((len(data["verbs"]), len(data["announcements"]), len(data["names"])), (40, 20, 100))

    def test_the_saved_theme_checks_ok(self):
        self.assertIn("star-wars: OK", self.core_run("theme", "check", "star-wars"))

    def test_apply_replaces_the_old_plugin_tips_only_after_an_update(self):
        self.core_run("theme", "apply", "star-wars")
        active = self.core / "active" / "theme" / "star-wars" / "tips.json"
        self.assertIn("Turning on another theme turns this one off.",
                      json.loads(active.read_text(encoding="utf-8")))
        draft = self.core / "themes" / "star-wars"
        self.core_run("theme", "update", "star-wars", "--file", str(draft))
        self.core_run("theme", "apply", "star-wars")
        self.assertEqual(json.loads(active.read_text(encoding="utf-8")),
                         sets.plugin_tips("Star Wars") + [f"Holocron fact {i:02}." for i in range(1, 16)])

    def test_off_removes_the_theme_keys_and_keeps_the_rest(self):
        self.core_run("theme", "off")
        self.assertEqual(self.settings(), {"includeCoAuthoredBy": False, "outputStyle": "ELI5"})
        self.assertFalse((self.core / "active" / "theme" / "star-wars" / "tips.json").exists())
        self.assertTrue((self.core / "themes" / "star-wars" / "tips.json").is_file())


class StyleUpgradeTest(OldUserCase):
    def test_the_applied_style_is_active(self):
        rows = {r["name"]: (r["source"], r["active"]) for r in self.core_json("style", "list")}
        self.assertEqual(rows["eli5"], ("example", True))
        self.assertEqual(rows["terse"], ("yours", False))

    def test_off_removes_the_style_file_and_setting(self):
        self.core_run("style", "off")
        self.assertNotIn("outputStyle", self.settings())
        self.assertIn("spinnerVerbs", self.settings())
        self.assertFalse((self.config / "output-styles" / "tovar-eli5.md").exists())


class MemoryUpgradeTest(OldUserCase):
    def test_both_snippets_are_enabled(self):
        rows = {r["name"]: (r["source"], r["active"]) for r in self.core_json("memory", "list")}
        self.assertEqual(rows, {"commits": ("yours", True), "plain-writing": ("example", True)})
        self.assertEqual(self.core_json("status")["memory"], ["commits", "plain-writing"])

    def test_apply_leaves_claude_md_as_it_is(self):
        before = (self.config / "CLAUDE.md").read_bytes()
        self.core_run("memory", "apply")
        self.assertEqual((self.config / "CLAUDE.md").read_bytes(), before)

    def test_disabling_everything_keeps_the_user_text(self):
        self.core_run("memory", "disable", "commits")
        self.core_run("memory", "disable", "plain-writing")
        self.assertEqual((self.config / "CLAUDE.md").read_text(encoding="utf-8"),
                         "# My notes\n\nAlways run the tests before you say you are done.\n")


class RestoreUpgradeTest(OldUserCase):
    def test_the_old_backup_is_listed(self):
        self.assertEqual(self.core_json("restore"),
                         [{"name": "20261101-120000", "files": [f"{self.config}/settings.json"]}])

    def test_restore_puts_the_old_settings_back(self):
        self.core_run("restore", "20261101-120000")
        self.assertEqual(self.settings(), {"includeCoAuthoredBy": False})


class TmuxUpgradeTest(OldUserCase):
    def test_status_knows_the_applied_skin_and_the_active_theme(self):
        info = json.loads(self.shell_run("tmux", "status", "--json"))
        self.assertEqual((info["applied_skin"], info["managed"], info["active_theme"]),
                         ("my-skin", True, "star-wars"))

    def test_off_restores_the_original_config_and_keeps_your_files(self):
        self.shell_run("tmux", "off")
        self.assertEqual((self.home / ".tmux.conf").read_text(encoding="utf-8"),
                         "# my own tmux config\nset -g mouse off\nset -g prefix C-a\n")
        self.assertFalse((self.home / ".config" / "tmux" / "tovar").exists())
        self.assertTrue((self.home / ".config" / "tmux" / "tovar-tools.json").is_file())
        self.assertTrue((self.shell / "skins" / "my-skin.json").is_file())
        self.assertNotIn("tmux", json.loads((self.shell / "state.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
