import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tovar_helpers import REPO

SHELL = REPO / "plugins" / "tovar-shell"
sys.path.insert(0, str(SHELL / "scripts"))
import tovar_shell  # noqa: E402

SKILL = (SHELL / "skills" / "tmux" / "SKILL.md").read_text(encoding="utf-8")
EXAMPLE_THEMES = [p.name for p in (REPO / "plugins" / "tovar-core" / "examples" / "sets").iterdir()]


class ShellCase(unittest.TestCase):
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
        os.environ.pop("TOVAR_STATE", None)

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SHELL / "scripts" / "tovar_shell.py"), *args],
                              capture_output=True, text=True, env=os.environ)

    def set_theme(self, name):
        folder = self.config / "plugins" / "data" / "tovar-core-tovar"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "state.json").write_text(json.dumps({"theme": name}), encoding="utf-8")

    def set_master(self, text):
        folder = self.config / "customize"
        folder.mkdir(exist_ok=True)
        (folder / "settings.json").write_text(text, encoding="utf-8")

    def skin(self, **changes):
        data = json.loads((SHELL / "tmux" / "skins" / "default.json").read_text(encoding="utf-8"))
        for key, value in changes.items():
            part, _, field = key.partition("__")
            if field:
                data[part][field] = value
            else:
                data[part] = value
        return data


class SkinFilesTest(ShellCase):
    def test_every_shipped_skin_is_valid(self):
        for path in sorted((SHELL / "tmux" / "skins").glob("*.json")):
            skin = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(tovar_shell.problems(skin), [], path.name)

    def test_every_example_theme_has_a_skin_and_default_exists(self):
        names = {p.stem for p in (SHELL / "tmux" / "skins").glob("*.json")}
        self.assertIn("default", names)
        for theme in EXAMPLE_THEMES:
            self.assertIn(theme, names)

    def test_skin_problems_are_reported(self):
        self.assertIn("menu.layout: one of buttons, list", tovar_shell.problems(self.skin(menu__layout="grid")))
        self.assertTrue(any("colors.bg" in p for p in tovar_shell.problems(self.skin(colors__bg=999))))
        self.assertTrue(any("title_format" in p for p in tovar_shell.problems(self.skin(menu__title_format="no braces"))))
        self.assertTrue(any("rule" in p for p in tovar_shell.problems(self.skin(menu__rule="=="))))


class ApplyTest(ShellCase):
    def test_apply_writes_config_menu_and_skin(self):
        done = self.run_cli("tmux", "apply", "pokemon")
        self.assertEqual(done.returncode, 0, done.stderr)
        conf = (self.home / ".tmux.conf").read_text(encoding="utf-8")
        self.assertTrue(conf.startswith(tovar_shell.MARKER))
        self.assertNotIn("{{", conf)
        folder = self.home / ".config" / "tmux" / "tovar"
        self.assertIn(str(folder), conf)
        for name in ("open.sh", "menu.py", "skin.json"):
            self.assertTrue((folder / name).is_file(), name)
        self.assertTrue(os.access(folder / "open.sh", os.X_OK))
        self.assertNotIn("{{", (folder / "open.sh").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((self.data / "state.json").read_text())["tmux"]["skin"], "pokemon")

    def test_dry_run_writes_nothing(self):
        done = self.run_cli("tmux", "apply", "zelda", "--dry-run")
        self.assertEqual(done.returncode, 0)
        self.assertIn("Would write", done.stdout)
        self.assertFalse((self.home / ".tmux.conf").exists())
        self.assertFalse((self.data / "state.json").exists())

    def test_apply_without_a_name_follows_the_active_theme(self):
        self.set_theme("smash-bros")
        self.run_cli("tmux", "apply")
        self.assertEqual(json.loads((self.data / "state.json").read_text())["tmux"]["skin"], "smash-bros")

    def test_an_older_tovar_themes_plugin_is_found_in_settings(self):
        (self.config / "settings.json").write_text(json.dumps({"spinnerTipsOverride": {
            "tipsFile": "/home/x/.claude/tovar-themes/pokemon/tips.json"}}), encoding="utf-8")
        self.assertIn("Skin: pokemon", self.run_cli("tmux", "apply", "--dry-run").stdout)

    def test_a_theme_without_a_skin_gets_default(self):
        self.set_theme("star-wars")
        done = self.run_cli("tmux", "apply", "--dry-run")
        self.assertIn("Skin: default", done.stdout)
        self.assertIn("star-wars", done.stdout)

    def test_no_theme_gets_default(self):
        self.assertIn("Skin: default", self.run_cli("tmux", "apply", "--dry-run").stdout)

    def test_unknown_skin_is_an_error(self):
        done = self.run_cli("tmux", "apply", "nope")
        self.assertEqual(done.returncode, 1)
        self.assertIn("No skin named 'nope'", done.stderr)

    def test_your_own_skin_hides_an_example(self):
        (self.data / "skins").mkdir()
        (self.data / "skins" / "pokemon.json").write_text(
            json.dumps(self.skin(display="My Pokemon")), encoding="utf-8")
        self.run_cli("tmux", "apply", "pokemon")
        skin = json.loads((self.home / ".config/tmux/tovar/skin.json").read_text(encoding="utf-8"))
        self.assertEqual(skin["display"], "My Pokemon")

    def test_every_skin_renders_a_config_tmux_accepts(self):
        if not shutil.which("tmux"):
            self.skipTest("tmux is not installed")
        for path in sorted((SHELL / "tmux" / "skins").glob("*.json")):
            with self.subTest(skin=path.stem):
                self.run_cli("tmux", "apply", path.stem)
                sock = f"tovar-test-{os.getpid()}"
                done = subprocess.run(
                    ["tmux", "-L", sock, "-f", str(self.home / ".tmux.conf"), "start-server", ";",
                     "show", "-g", "prefix"], capture_output=True, text=True,
                    env={**os.environ, "HOME": str(self.home)})
                subprocess.run(["tmux", "-L", sock, "kill-server"], capture_output=True)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(done.stderr, "")


class BackupAndOffTest(ShellCase):
    def test_existing_config_is_saved_and_off_restores_it(self):
        (self.home / ".tmux.conf").write_text("set -g mouse off\n", encoding="utf-8")
        self.run_cli("tmux", "apply", "pokemon")
        self.assertTrue(read_backup(self.data).startswith("set -g mouse off"))
        self.run_cli("tmux", "apply", "zelda")  # a second apply must not overwrite the backup
        self.assertTrue(read_backup(self.data).startswith("set -g mouse off"))
        done = self.run_cli("tmux", "off")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.home / ".tmux.conf").read_text(encoding="utf-8"), "set -g mouse off\n")
        self.assertFalse((self.home / ".config" / "tmux" / "tovar").exists())
        self.assertNotIn("tmux", json.loads((self.data / "state.json").read_text()))

    def test_off_without_a_previous_config_removes_the_managed_one(self):
        self.run_cli("tmux", "apply", "pokemon")
        self.run_cli("tmux", "off")
        self.assertFalse((self.home / ".tmux.conf").exists())

    def test_off_leaves_a_config_that_is_not_ours(self):
        (self.home / ".tmux.conf").write_text("set -g mouse off\n", encoding="utf-8")
        done = self.run_cli("tmux", "off")
        self.assertIn("not managed by tovar-shell", done.stdout)
        self.assertEqual((self.home / ".tmux.conf").read_text(encoding="utf-8"), "set -g mouse off\n")


def read_backup(data):
    found = sorted((data / "backups").glob("*/tmux.conf"))
    return found[0].read_text(encoding="utf-8")


class ActiveSetTest(ShellCase):
    """The active set: the master's spinner set once there is a master, else the state of an earlier
    version, else the oldest plugins."""

    def master(self, name):
        self.set_master(json.dumps({"format": 1, "spinner": {"set": name, "custom": None}}))

    def test_the_master_spinner_set_wins_over_the_old_state(self):
        self.set_theme("movies")
        self.master("zelda")
        self.assertEqual(tovar_shell.active_theme(), "zelda")

    def test_the_old_state_is_used_only_while_there_is_no_master(self):
        self.set_theme("movies")
        self.assertEqual(tovar_shell.active_theme(), "movies")
        for text in ('{"format": 1, "spinner": {"set": null}}', '{"format": 1}',
                     '{"format": 2, "spinner": {"set": "zelda"}}', '{"format": 1, "spinner": "x"}', "{oops", "[]"):
            with self.subTest(text=text):
                self.set_master(text)
                self.assertIsNone(tovar_shell.active_theme())

    def test_the_oldest_plugins_come_last(self):
        (self.config / "settings.json").write_text(json.dumps({"spinnerTipsOverride": {
            "tipsFile": "/home/x/.claude/tovar-themes/pokemon/tips.json"}}), encoding="utf-8")
        self.master(None)
        self.assertEqual(tovar_shell.active_theme(), "pokemon")


class ListStatusCreateTest(ShellCase):
    def test_list_marks_applied_and_theme_match(self):
        self.set_theme("zelda")
        self.run_cli("tmux", "apply", "pokemon")
        data = json.loads(self.run_cli("tmux", "list", "--json").stdout)
        rows = {r["name"]: r for r in data["skins"]}
        self.assertTrue(rows["pokemon"]["applied"])
        self.assertTrue(rows["zelda"]["matches_theme"])
        self.assertEqual(data["active_theme"], "zelda")

    def test_status_suggests_the_skin_for_the_theme(self):
        self.set_theme("movies")
        info = json.loads(self.run_cli("tmux", "status", "--json").stdout)
        self.assertEqual(info["suggested_skin"], "movies")
        self.assertFalse(info["managed"])

    def test_create_saves_a_valid_draft_and_rejects_a_bad_one(self):
        good = self.tmp / "good.json"
        good.write_text(json.dumps(self.skin(display="Star Wars")), encoding="utf-8")
        done = self.run_cli("tmux", "create", "star-wars", "--file", str(good))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((self.data / "skins" / "star-wars.json").is_file())
        self.assertIn("star-wars", self.run_cli("tmux", "list").stdout)
        bad = self.tmp / "bad.json"
        bad.write_text(json.dumps(self.skin(menu__layout="grid")), encoding="utf-8")
        done = self.run_cli("tmux", "create", "bad-one", "--file", str(bad))
        self.assertEqual(done.returncode, 1)
        self.assertFalse((self.data / "skins" / "bad-one.json").exists())

    def test_create_needs_a_clean_name(self):
        draft = self.tmp / "d.json"
        draft.write_text(json.dumps(self.skin()), encoding="utf-8")
        self.assertEqual(self.run_cli("tmux", "create", "Bad Name", "--file", str(draft)).returncode, 1)


def load_menu():
    spec = importlib.util.spec_from_file_location("menu_under_test", SHELL / "tmux" / "menu.py")
    module = importlib.util.module_from_spec(spec)
    with mock.patch.object(sys, "argv", ["menu.py", "%0", "@0", "$0", "/dev/pts/0"]):
        spec.loader.exec_module(module)
    return module


# menu.py imports curses, which needs the _curses module (not part of Python on Windows).
needs_curses = unittest.skipUnless(importlib.util.find_spec("_curses"), "_curses is not importable")


class MenuTest(ShellCase):
    def test_menu_script_compiles(self):
        subprocess.run([sys.executable, "-m", "py_compile", str(SHELL / "tmux" / "menu.py")], check=True)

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

    @needs_curses
    def test_tools_include_the_built_ins_and_your_own(self):
        menu = load_menu()
        own = self.tmp / "tools.json"
        own.write_text(json.dumps([{"name": "Media space", "command": "du -sh /srv/media/*", "pause": True},
                                   {"name": 5}, {"command": "no name"}]), encoding="utf-8")
        with mock.patch.object(menu, "TOOLS_FILE", str(own)):
            tools = {name: (command, pause) for name, command, pause in menu.tool_list()}
        self.assertIn("Scratch terminal", tools)
        self.assertIn("Disk space", tools)
        self.assertEqual(tools["Media space"], ("du -sh /srv/media/*", True))
        self.assertNotIn(5, tools)

    @needs_curses
    def test_a_broken_tools_file_is_ignored(self):
        menu = load_menu()
        own = self.tmp / "tools.json"
        own.write_text("not json", encoding="utf-8")
        with mock.patch.object(menu, "TOOLS_FILE", str(own)):
            self.assertIn("Scratch terminal", [name for name, _, _ in menu.tool_list()])

    def test_the_popup_script_hands_the_client_to_the_menu(self):
        self.run_cli("tmux", "apply", "videogames")
        text = (self.home / ".config" / "tmux" / "tovar" / "open.sh").read_text(encoding="utf-8")
        self.assertIn('menu.py" "$1" "$2" "$3" "$4"', text)

    def test_apply_and_off_leave_your_tools_file_alone(self):
        tools = self.home / ".config" / "tmux" / "tovar-tools.json"
        tools.parent.mkdir(parents=True)
        tools.write_text("[]", encoding="utf-8")
        self.run_cli("tmux", "apply", "videogames")
        self.run_cli("tmux", "off")
        self.assertEqual(tools.read_text(encoding="utf-8"), "[]")

    def test_closing_a_session_moves_you_to_another_one(self):
        self.run_cli("tmux", "apply", "videogames")
        conf = (self.home / ".tmux.conf").read_text(encoding="utf-8")
        self.assertIn("detach-on-destroy off", conf)


class SkillTest(unittest.TestCase):
    def test_skill_has_a_name_and_description(self):
        head = SKILL.split("---")[1]
        self.assertIn("name: tmux", head)
        self.assertIn("description:", head)

    def test_every_command_in_the_skill_is_a_real_action(self):
        import re
        actions = re.findall(r"tovar_shell\.py\"[^\n]*?\btmux ([a-z]+)", SKILL)
        self.assertTrue(actions)
        for action in actions:
            self.assertIn(action, tovar_shell.TMUX_ACTIONS)

    def test_skill_covers_every_action(self):
        for action in tovar_shell.TMUX_ACTIONS:
            self.assertRegex(SKILL, rf"tovar_shell\.py\"[^\n]*\btmux {action}\b", action)


if __name__ == "__main__":
    unittest.main()
