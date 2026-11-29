import re
import unittest

from tovar_helpers import REPO
from engine import items

PLUGINS = REPO / "plugins"
SKILLS = PLUGINS / "customize" / "skills"
PART_SKILLS = ("spinner", "tips", "startup", "agent-names")
NAMES = PART_SKILLS + ("all", "undo")
# Each manage skill: the plugin that holds it -> (its script, its area).
MANAGE = {"answer-styles": ("answer_styles.py", "style"),
          "memory-snippets": ("memory_snippets.py", "memory")}
MANAGE_NAMES = tuple(f"{plugin}:manage" for plugin in MANAGE)
EVERY = NAMES + MANAGE_NAMES
# Which skill teaches each area of the command line. Saved sets belong to /customize:all.
SKILL_OF = {**{part: part for part in PART_SKILLS}, "set": "all", "all": "all",
            "style": "answer-styles:manage", "memory": "memory-snippets:manage"}
# The area follows the script path, so words in the surrounding text never count.
COMMAND = re.compile(r'(?:customize|answer_styles|memory_snippets)\.py"\s+'
                     r'(set|spinner|tips|startup|agent-names|all|style|memory)\s+([a-z-]+)')
VERBS = "${CLAUDE_PLUGIN_ROOT}/skills/spinner/verbs.md"


def path_of(name):
    """"<skill>" is a customize skill, "<plugin>:<skill>" one of another plugin."""
    plugin, _, skill = name.rpartition(":")
    return PLUGINS / (plugin or "customize") / "skills" / skill / "SKILL.md"


def skill_files():
    return [path for plugin in ("customize", *MANAGE) for path in (PLUGINS / plugin / "skills").rglob("*.md")]


def read(name):
    return path_of(name).read_text(encoding="utf-8")


def script_of(area):
    return next((script for script, own in MANAGE.values() if own == area), "customize.py")


def command_lines(text, area, action):
    command = re.escape(f'{script_of(area)}" {area} {action}')
    return [line for line in text.splitlines() if re.search(rf"{command}\b", line)]


class SkillsTest(unittest.TestCase):
    def test_these_are_the_skills(self):
        for plugin, names in (("customize", NAMES), *((p, ("manage",)) for p in MANAGE)):
            folder = PLUGINS / plugin / "skills"
            self.assertEqual(sorted(p.name for p in folder.iterdir() if p.is_dir()), sorted(names), plugin)
        for name in EVERY:
            self.assertTrue(path_of(name).is_file(), name)

    def test_every_skill_has_a_name_and_description(self):
        for name in EVERY:
            text = read(name)
            self.assertTrue(text.startswith("---\n"), name)
            head = text.split("---")[1]
            self.assertRegex(head, rf"(?m)^name: {name.rpartition(':')[2]}$")
            self.assertRegex(head, r"(?m)^description: \S")

    def test_every_command_in_a_skill_is_a_real_action(self):
        for name in EVERY:
            for area, action in COMMAND.findall(read(name)):
                self.assertIn(action, items.ACTIONS[area], f"{name}: {area} {action}")

    def test_every_command_in_a_skill_runs_the_script_of_its_own_plugin(self):
        for name in EVERY:
            plugin = name.rpartition(":")[0]
            script = MANAGE[plugin][0] if plugin else "customize.py"
            found = re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/scripts/([a-z_]+\.py)", read(name))
            self.assertEqual(set(found), {script}, name)
            self.assertTrue((PLUGINS / (plugin or "customize") / "scripts" / script).is_file(), name)
            if plugin:
                self.assertEqual({area for area, _ in COMMAND.findall(read(name))}, {MANAGE[plugin][1]})

    def test_each_area_skill_mentions_every_action_of_its_area(self):
        self.assertEqual(sorted(SKILL_OF), sorted(items.ACTIONS))
        for area in items.ACTIONS:
            text = read(SKILL_OF[area])
            for action in items.ACTIONS[area]:
                self.assertTrue(command_lines(text, area, action), f"{SKILL_OF[area]} lacks '{area} {action}'")

    def test_the_manage_skills_preview_changes_and_send_undo_to_customize(self):
        changing = {"apply", "off", "enable", "delete"}
        for name in MANAGE_NAMES:
            text = read(name)
            self.assertIn("/customize:undo", text, name)
            for area, action in set(COMMAND.findall(text)):
                if action in changing:
                    lines = command_lines(text, area, action)
                    self.assertTrue(any("--dry-run" in line for line in lines), f"{name}: {area} {action}")

    def test_every_change_to_what_is_shown_is_previewed_first(self):
        changing = {"use", "custom", "clear", "off", "apply", "delete"}
        for name in PART_SKILLS + ("all",):
            for area, action in set(COMMAND.findall(read(name))):
                if action in changing:
                    lines = command_lines(read(name), area, action)
                    self.assertTrue(any("--dry-run" in line for line in lines), f"{name}: {area} {action}")

    def test_undo_covers_status_and_restore(self):
        text = read("undo")
        self.assertRegex(text, r"customize\.py.*\bstatus\b")
        self.assertRegex(text, r"customize\.py.*\brestore\b")
        for command in ("/customize:all", "/answer-styles:manage", "/memory-snippets:manage"):
            self.assertIn(command, text)

    def test_no_command_passes_a_data_folder(self):
        for name in EVERY:
            self.assertNotIn("--data", read(name), name)
            self.assertNotIn("CLAUDE_PLUGIN_DATA", read(name), name)

    def test_skills_never_tell_claude_to_edit_the_files_by_hand(self):
        for name in EVERY:
            self.assertIn("never edit", read(name).lower())

    def test_no_text_says_theme(self):
        extra = [REPO / ".claude" / "skills" / name / "SKILL.md" for name in ("new-bar", "new-pack")]
        for path in [*skill_files(), *extra, REPO / "README.md"]:
            self.assertNotIn("theme", path.read_text(encoding="utf-8").lower(), path.relative_to(REPO))

    def test_no_text_names_an_old_plugin_skill_or_command(self):
        extra = [REPO / ".claude" / "skills" / name / "SKILL.md" for name in ("new-bar", "new-pack")]
        for path in [*skill_files(), *extra, REPO / "README.md"]:
            text = path.read_text(encoding="utf-8")
            for old in ("tovar-core:", "tovar.py", "customize:themes", "customize:styles", "customize:memory"):
                self.assertNotIn(old, text, path.relative_to(REPO))

    def test_the_memory_skill_previews_apply_with_a_command(self):
        self.assertIn('memory_snippets.py" memory apply --dry-run', read("memory-snippets:manage"))

    def test_no_em_or_en_dashes(self):
        for path in skill_files():
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, path)
            self.assertNotIn("\u2013", text, path)


class PartSkillTest(unittest.TestCase):
    def test_each_part_skill_shows_what_is_on_and_picks_a_set(self):
        for name in PART_SKILLS:
            text = read(name)
            self.assertRegex(text, r'customize\.py" status\b', name)
            self.assertRegex(text, r'customize\.py" set list\b', name)

    def test_each_part_skill_asks_with_the_recommended_option_first_and_reminds_to_restart(self):
        for name in PART_SKILLS + ("all",):
            text = read(name)
            for phrase in ("AskUserQuestion", "(Recommended)", "--dry-run", "restart Claude Code",
                           "changed outside customize", "/customize:undo"):
                self.assertIn(phrase, text, f"{name}: {phrase}")

    def test_a_part_skill_changes_only_its_own_part(self):
        for name in PART_SKILLS:
            areas = {area for area, action in COMMAND.findall(read(name)) if area != "set"}
            self.assertEqual(areas, {name})


class AllSkillTest(unittest.TestCase):
    def setUp(self):
        self.text = read("all")

    def test_one_apply_is_one_backup_and_one_undo(self):
        self.assertIn("one backup", self.text)
        self.assertIn("one undo", self.text)
        for part in PART_SKILLS:
            self.assertEqual([c for c in COMMAND.findall(self.text) if c[0] == part], [], part)

    def test_the_verb_directions_come_from_the_spinner_folder(self):
        for name in ("all", "spinner"):
            self.assertIn(VERBS, read(name), name)
        self.assertTrue((SKILLS / "spinner" / "verbs.md").is_file())

    def test_the_tmux_skill_is_only_suggested_by_its_name(self):
        for phrase in ("command -v tmux", "tmux-skins:tmux", "claude plugin install tmux-skins@tovar"):
            self.assertIn(phrase, self.text)
        self.assertNotIn("tovar-shell", self.text)
        self.assertRegex(self.text, r"(?i)never read another plugin's files")

    def test_the_content_rules_of_a_set_are_there(self):
        for key in ("display", "tipsLabel", "verbs", "announcements", "tips", "names"):
            self.assertIn(f"| `{key}` |", self.text)


if __name__ == "__main__":
    unittest.main()
