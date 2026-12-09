import re
import unittest

from helpers import REPO
from engine import items

PLUGINS = REPO / "plugins"
CUSTOMIZE = "tovar-customize"
SKILLS = PLUGINS / CUSTOMIZE / "skills"
# Each part area of the command line -> the tovar-customize skill that changes it.
PART_SKILL = {"spinner": "spinner", "tips": "tips", "startup": "startup", "agent-names": "agents"}
PART_SKILLS = tuple(PART_SKILL.values())
NAMES = PART_SKILLS + ("all", "undo", "global-claudemd")
STYLE_SKILLS = ("tovar-styles:add", "tovar-styles:change", "tovar-styles:off")
# Skills of an area of their own: skill -> (the plugin, its script, its area).
OWN = {"global-claudemd": (CUSTOMIZE, "global_claudemd.py", "memory"),
       **{name: ("tovar-styles", "styles.py", "style") for name in STYLE_SKILLS}}
MANAGE_NAMES = tuple(OWN)
EVERY = tuple(n for n in NAMES if n != "global-claudemd") + MANAGE_NAMES
# Which skills teach each area of the command line. Saved sets belong to /tovar-customize:all.
SKILL_OF = {**{area: (skill,) for area, skill in PART_SKILL.items()}, "set": ("all",), "all": ("all",),
            "style": STYLE_SKILLS, "memory": ("global-claudemd",)}
# The area follows the script path, so words in the surrounding text never count.
COMMAND = re.compile(r'(?:customize|styles|global_claudemd)\.py"\s+'
                     r'(set|spinner|tips|startup|agent-names|all|style|memory)\s+([a-z-]+)')
VERBS = "${CLAUDE_PLUGIN_ROOT}/skills/spinner/verbs.md"


def path_of(name):
    """"<skill>" is a tovar-customize skill, "<plugin>:<skill>" one of another plugin."""
    plugin, _, skill = name.rpartition(":")
    return PLUGINS / (plugin or CUSTOMIZE) / "skills" / skill / "SKILL.md"


def skill_files():
    return [path for plugin in (CUSTOMIZE, "tovar-styles") for path in (PLUGINS / plugin / "skills").rglob("*.md")]


def read(name):
    return path_of(name).read_text(encoding="utf-8")


def script_of(area):
    return next((script for _, script, own in OWN.values() if own == area), "customize.py")


def command_lines(text, area, action):
    command = re.escape(f'{script_of(area)}" {area} {action}')
    return [line for line in text.splitlines() if re.search(rf"{command}\b", line)]


class SkillsTest(unittest.TestCase):
    def test_these_are_the_skills(self):
        for plugin, names in ((CUSTOMIZE, NAMES), ("tovar-styles", ("add", "change", "off"))):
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
            plugin, script, area = OWN.get(name, (CUSTOMIZE, "customize.py", None))
            found = re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/scripts/([a-z_]+\.py)", read(name))
            self.assertEqual(set(found), {script}, name)
            self.assertTrue((PLUGINS / plugin / "scripts" / script).is_file(), name)
            if area:
                self.assertEqual({a for a, _ in COMMAND.findall(read(name))}, {area}, name)

    def test_each_area_skill_mentions_every_action_of_its_area(self):
        self.assertEqual(sorted(SKILL_OF), sorted(items.ACTIONS))
        for area in items.ACTIONS:
            text = "\n".join(read(name) for name in SKILL_OF[area])
            for action in items.ACTIONS[area]:
                self.assertTrue(command_lines(text, area, action), f"{SKILL_OF[area]} lack '{area} {action}'")

    def test_the_manage_skills_preview_changes_and_send_undo_to_customize(self):
        changing = {"apply", "off", "enable", "delete"}
        for name in MANAGE_NAMES:
            text = read(name)
            self.assertIn("/tovar-customize:undo", text, name)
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
        for command in ("/tovar-customize:all", "/tovar-styles:change", "/tovar-customize:global-claudemd"):
            self.assertIn(command, text)

    def test_no_command_passes_a_data_folder(self):
        for name in EVERY:
            self.assertNotIn("--data", read(name), name)
            self.assertNotIn("CLAUDE_PLUGIN_DATA", read(name), name)

    def test_skills_never_tell_claude_to_edit_the_files_by_hand(self):
        for name in EVERY:
            self.assertIn("never edit", read(name).lower())

    def test_the_memory_skill_previews_apply_with_a_command(self):
        self.assertIn('global_claudemd.py" memory apply --dry-run', read("global-claudemd"))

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
                           "changed outside tovar-customize", "/tovar-customize:undo"):
                self.assertIn(phrase, text, f"{name}: {phrase}")

    def test_a_part_skill_changes_only_its_own_part(self):
        for area, name in PART_SKILL.items():
            areas = {a for a, action in COMMAND.findall(read(name)) if a != "set"}
            self.assertEqual(areas, {area})


class AllSkillTest(unittest.TestCase):
    def setUp(self):
        self.text = read("all")

    def test_one_apply_is_one_backup_and_one_undo(self):
        self.assertIn("one backup", self.text)
        self.assertIn("one undo", self.text)
        for part in PART_SKILL:
            self.assertEqual([c for c in COMMAND.findall(self.text) if c[0] == part], [], part)

    def test_the_verb_directions_come_from_the_spinner_folder(self):
        for name in ("all", "spinner"):
            self.assertIn(VERBS, read(name), name)
        self.assertTrue((SKILLS / "spinner" / "verbs.md").is_file())

    def test_the_tmux_skill_is_only_suggested_by_its_name(self):
        for phrase in ("command -v tmux", "tovar-tmux-skin:add", "claude plugin install tovar-tmux-skin@tovar"):
            self.assertIn(phrase, self.text)
        self.assertRegex(self.text, r"(?i)never read another plugin's files")

    def test_the_content_rules_of_a_set_are_there(self):
        for key in ("display", "tipsLabel", "verbs", "announcements", "tips", "names"):
            self.assertIn(f"| `{key}` |", self.text)


if __name__ == "__main__":
    unittest.main()
