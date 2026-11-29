"""An existing user's files keep working, with the files earlier versions wrote.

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

from tovar_helpers import (ANSWER_STYLES, CUSTOMIZE, MEMORY_SNIPPETS, REPO, copy_fixture, entry_script,
                           old_theme_files)

from engine import files, memory, sets

SKINS_SCRIPT = REPO / "plugins" / "tmux-skins" / "scripts" / "tmux_skins.py"
sys.path.insert(0, str(SKINS_SCRIPT.parent))
import tmux_skins  # noqa: E402

EXAMPLES = ["memes", "movies", "pokemon", "pop-culture", "smash-bros", "videogames"]


class OldUserCase(unittest.TestCase):
    """Runs against a temp copy of the old user. Never touches the real home folder."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)
        copy_fixture(self.tmp)
        self.config, self.home = self.tmp / "config", self.tmp / "home"
        self.core = self.config / "plugins" / "data" / "tovar-core-tovar"
        self.shell = self.config / "plugins" / "data" / "tovar-shell-tovar"  # of the earlier name
        self.skins = self.config / "plugins" / "data" / "tmux-skins-tovar"
        patch = mock.patch.dict(os.environ, {
            "HOME": str(self.home), "USERPROFILE": str(self.home),  # Windows reads USERPROFILE
            "CLAUDE_CONFIG_DIR": str(self.config)})
        patch.start()
        self.addCleanup(patch.stop)
        for key in ("CLAUDE_PLUGIN_DATA", "TOVAR_EXAMPLES", "TMUX_SKINS_STATE"):
            os.environ.pop(key, None)

    def run_script(self, script, *args):
        done = subprocess.run([sys.executable, str(script), *args],
                              capture_output=True, text=True, encoding="utf-8", env=os.environ)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done

    def core_run(self, *args):
        """Run the command of the plugin that owns the area."""
        return self.run_script(entry_script(args), *args).stdout

    def core_json(self, *args):
        return json.loads(self.core_run(*args, "--json"))["data"]

    def shell_run(self, *args):
        # --data comes after the area and action, and no --reload, so tmux is never called.
        done = subprocess.run([sys.executable, str(SKINS_SCRIPT), *args, "--data", str(self.skins)],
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
        example = files.read_text(REPO / "plugins" / "memory-snippets" / "examples" / "memory" / "plain-writing.md")
        text = files.read_text(self.config / "CLAUDE.md")
        block = memory.render([("commits", own), ("plain-writing", example)])
        self.assertEqual(memory.merge(text, block), text.replace("<!-- tovar:", "<!-- customize:"))

    def test_the_tmux_config_has_the_managed_header(self):
        self.assertTrue(tmux_skins.is_managed((self.home / ".tmux.conf").read_bytes()))


class SetUpgradeTest(OldUserCase):
    def test_list_shows_the_examples_and_the_saved_set_as_active(self):
        rows = self.core_json("set", "list")
        self.assertEqual({r["name"]: (r["source"], r["active"]) for r in rows},
                         {**{n: ("example", False) for n in EXAMPLES}, "star-wars": ("yours", True)})

    def test_the_sub_agent_names_still_work(self):
        data = self.core_json("agent-names", "active")
        self.assertEqual((data["set"], len(data["names"])), ("star-wars", 100))

    def test_status_shows_the_applied_set_for_every_part(self):
        data = self.core_json("status")
        for part in ("spinner", "tips", "startup", "agentNames"):
            self.assertEqual(data[part], {"set": "star-wars", "custom": False, "changed": False}, part)
        self.assertEqual(data["changed"], [])

    def test_the_saved_set_checks_ok(self):
        self.assertIn("star-wars: OK", self.core_run("set", "check", "star-wars"))

    def test_apply_writes_the_new_plugin_tips_into_the_customize_folder(self):
        self.core_run("all", "apply", "star-wars")
        active = self.config / "customize" / "active" / "tips.json"
        self.assertEqual(json.loads(active.read_text(encoding="utf-8")),
                         sets.plugin_tips("Star Wars") + [f"Holocron fact {i:02}." for i in range(1, 16)])
        self.assertEqual(self.settings()["spinnerTipsOverride"]["tipsFile"], str(active))

    def test_off_removes_the_three_keys_and_keeps_the_rest(self):
        self.core_run("all", "off")
        self.assertEqual(self.settings(), {"includeCoAuthoredBy": False, "outputStyle": "ELI5"})
        self.assertTrue((self.core / "active" / "theme" / "star-wars" / "names.json").is_file())
        self.assertTrue((self.core / "themes" / "star-wars" / "tips.json").is_file())

    def test_off_after_a_new_apply_does_not_bring_the_old_values_back(self):
        self.core_run("all", "apply", "pokemon")
        self.core_run("all", "off")
        self.assertEqual(self.settings(), {"includeCoAuthoredBy": False, "outputStyle": "ELI5"})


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

    def test_apply_writes_the_style_file_under_its_new_name(self):
        self.core_run("style", "apply", "eli5")
        self.assertEqual(sorted(p.name for p in (self.config / "output-styles").iterdir()), ["customize-eli5.md"])
        self.assertEqual(self.settings()["outputStyle"], "ELI5")


class MemoryUpgradeTest(OldUserCase):
    def test_both_snippets_are_enabled(self):
        rows = {r["name"]: (r["source"], r["active"]) for r in self.core_json("memory", "list")}
        self.assertEqual(rows, {"commits": ("yours", True), "plain-writing": ("example", True)})
        self.assertEqual(self.core_json("status")["memory"], ["commits", "plain-writing"])

    def test_apply_changes_only_the_markers(self):
        before = (self.config / "CLAUDE.md").read_text(encoding="utf-8")
        self.core_run("memory", "apply")
        self.assertEqual((self.config / "CLAUDE.md").read_text(encoding="utf-8"),
                         before.replace("<!-- tovar:", "<!-- customize:"))
        self.assertEqual(self.core_json("status")["changed"], [])

    def test_disabling_everything_keeps_the_user_text(self):
        self.core_run("memory", "disable", "commits")
        self.core_run("memory", "disable", "plain-writing")
        self.assertEqual((self.config / "CLAUDE.md").read_text(encoding="utf-8"),
                         "# My notes\n\nAlways run the tests before you say you are done.\n")


class RestoreUpgradeTest(OldUserCase):
    def test_the_old_backup_is_listed_once_after_the_backup_of_the_move(self):
        listed = self.core_json("restore")
        self.assertEqual(len(listed), 2)
        self.assertEqual(listed[-1], {"name": "20261101-120000", "files": [f"{self.config}/settings.json"]})

    def test_restore_puts_the_old_settings_back(self):
        self.core_run("restore", "20261101-120000")
        self.assertEqual(self.settings(), {"includeCoAuthoredBy": False})


FIRST_COMMANDS = ((CUSTOMIZE, "status"), (ANSWER_STYLES, "style", "list"),
                  (MEMORY_SNIPPETS, "memory", "list"))


class FirstCommandUpgradeTest(OldUserCase):
    """The one time move runs from whichever plugin is used first."""

    def assert_everything_moved(self):
        marker = json.loads((self.config / "customize" / "migrated.json").read_text(encoding="utf-8"))
        self.assertEqual((marker["skipped"], marker["kept"]), ([], []))
        data = self.core_json("status")
        for part in ("spinner", "tips", "startup", "agentNames"):
            self.assertEqual(data[part], {"set": "star-wars", "custom": False, "changed": False}, part)
        self.assertEqual((data["style"], data["memory"], data["changed"], data["skipped"]),
                         ("eli5", ["commits", "plain-writing"], [], []))

    def test_every_plugin_command_can_run_the_move(self):
        for script, *args in FIRST_COMMANDS:
            with self.subTest(script=script.name):
                self.setUp()
                done = self.run_script(script, *args)
                self.assertIn("customize: Moved", done.stderr)
                self.assert_everything_moved()

    def apply_an_example_set(self):
        """The user had applied the pokemon example, which only the customize plugin holds."""
        active = self.core / "active" / "theme"
        (active / "star-wars").rename(active / "pokemon")
        path = self.config / "settings.json"
        path.write_text(path.read_text(encoding="utf-8").replace("star-wars", "pokemon"), encoding="utf-8")

    def tips(self):
        return json.loads((self.config / "customize" / "active" / "tips.json").read_text(encoding="utf-8"))

    def test_an_example_set_is_named_right_whichever_plugin_moves_first(self):
        for script, *args in FIRST_COMMANDS[1:]:
            with self.subTest(script=script.name):
                self.setUp()
                self.apply_an_example_set()
                done = self.run_script(script, *args)
                self.assertIn("Not moved yet: parts", done.stderr)
                self.assertEqual(self.run_script(script, *args).stderr, "")
                self.assertFalse((self.config / "customize" / "active" / "tips.json").exists())
                data = self.core_json("status")
                self.assertEqual(data["skipped"], [])
                self.assertEqual(data["tips"], {"set": "pokemon", "custom": False, "changed": False})
                self.assertEqual(self.tips()[:5], sets.plugin_tips("Pokémon"))

    def test_status_reports_style_and_memory_from_their_files_without_their_examples(self):
        data = self.core_json("status")
        self.assertEqual((data["style"], data["memory"]), ("eli5", ["commits", "plain-writing"]))
        path = self.config / "CLAUDE.md"
        path.write_text(path.read_text(encoding="utf-8").replace("<!-- customize:commits -->",
                                                                 "<!-- customize:commits -->\nedit"),
                        encoding="utf-8")
        self.assertEqual(self.core_json("status")["changed"], ["memory"])

    def test_restore_from_customize_undoes_what_the_other_plugins_wrote(self):
        self.core_run("status")
        notes = (self.config / "CLAUDE.md").read_bytes()
        settings = self.settings()
        for args in (("style", "off"), ("memory", "disable", "commits")):
            before = {b["name"] for b in self.core_json("restore")}
            self.core_run(*args)
            made = [b["name"] for b in self.core_json("restore") if b["name"] not in before]
            self.assertEqual(len(made), 1, args)
            self.core_run("restore", made[0])
        self.assertEqual((self.config / "CLAUDE.md").read_bytes(), notes)
        self.assertEqual(self.settings(), settings)
        self.assertEqual(self.core_json("status")["changed"], [])


class TmuxUpgradeTest(OldUserCase):
    def active_set(self):
        return json.loads(self.shell_run("tmux", "status", "--json"))["active_set"]

    def test_after_the_move_the_master_decides_and_the_old_state_is_ignored(self):
        self.core_run("status")
        self.assertEqual(self.active_set(), "star-wars")
        self.core_run("all", "off")
        self.assertTrue((self.core / "state.json").is_file())
        self.assertIsNone(self.active_set())

    def test_status_knows_the_applied_skin_and_the_active_theme(self):
        info = json.loads(self.shell_run("tmux", "status", "--json"))
        self.assertEqual((info["applied_skin"], info["managed"], info["active_set"]),
                         ("my-skin", True, "star-wars"))

    def old_files(self):
        return {p.relative_to(self.shell).as_posix(): p.read_bytes() for p in self.shell.rglob("*") if p.is_file()}

    def test_off_restores_the_original_config_and_keeps_your_files(self):
        before = self.old_files()
        self.shell_run("tmux", "off")
        self.assertEqual((self.home / ".tmux.conf").read_text(encoding="utf-8"),
                         "# my own tmux config\nset -g mouse off\nset -g prefix C-a\n")
        self.assertFalse((self.home / ".config" / "tmux" / "tovar").exists())
        self.assertTrue((self.home / ".config" / "tmux" / "tovar-tools.json").is_file())
        self.assertTrue((self.skins / "skins" / "my-skin.json").is_file())
        self.assertNotIn("tmux", json.loads((self.skins / "state.json").read_text(encoding="utf-8")))
        self.assertEqual(self.old_files(), before)


if __name__ == "__main__":
    unittest.main()
