import re
import unittest

from tovar_helpers import REPO
from engine import items

SKILLS = REPO / "plugins" / "customize" / "skills"
PART_SKILLS = ("spinner", "tips", "startup", "agent-names")
NAMES = PART_SKILLS + ("all", "styles", "memory", "undo")
# Which skill teaches each area of the command line. Saved sets belong to /customize:all.
SKILL_OF = {**{part: part for part in PART_SKILLS}, "set": "all", "all": "all",
            "style": "styles", "memory": "memory"}
# The area follows the script path, so words in the surrounding text never count.
COMMAND = re.compile(r'customize\.py"\s+(set|spinner|tips|startup|agent-names|all|style|memory)\s+([a-z-]+)')
VERBS = "${CLAUDE_PLUGIN_ROOT}/skills/spinner/verbs.md"


def read(name):
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def command_lines(text, area, action):
    return [line for line in text.splitlines() if re.search(rf'customize\.py" {area} {action}\b', line)]


class SkillsTest(unittest.TestCase):
    def test_these_are_the_skills(self):
        self.assertEqual(sorted(p.name for p in SKILLS.iterdir() if p.is_dir()), sorted(NAMES))
        for name in NAMES:
            self.assertTrue((SKILLS / name / "SKILL.md").is_file(), name)

    def test_every_skill_has_a_name_and_description(self):
        for name in NAMES:
            text = read(name)
            self.assertTrue(text.startswith("---\n"), name)
            head = text.split("---")[1]
            self.assertRegex(head, rf"(?m)^name: {name}$")
            self.assertRegex(head, r"(?m)^description: \S")

    def test_every_command_in_a_skill_is_a_real_action(self):
        for name in NAMES:
            for area, action in COMMAND.findall(read(name)):
                self.assertIn(action, items.ACTIONS[area], f"{name}: {area} {action}")

    def test_each_area_skill_mentions_every_action_of_its_area(self):
        self.assertEqual(sorted(SKILL_OF), sorted(items.ACTIONS))
        for area in items.ACTIONS:
            text = read(SKILL_OF[area])
            for action in items.ACTIONS[area]:
                self.assertTrue(command_lines(text, area, action), f"{SKILL_OF[area]} lacks '{area} {action}'")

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
        self.assertIn("/customize:all", text)

    def test_no_command_passes_a_data_folder(self):
        for name in NAMES:
            self.assertNotIn("--data", read(name), name)
            self.assertNotIn("CLAUDE_PLUGIN_DATA", read(name), name)

    def test_skills_never_tell_claude_to_edit_the_files_by_hand(self):
        for name in NAMES:
            self.assertIn("never edit", read(name).lower())

    def test_no_text_says_theme(self):
        extra = [REPO / ".claude" / "skills" / name / "SKILL.md" for name in ("new-bar", "new-pack")]
        for path in [*SKILLS.rglob("*.md"), *extra, REPO / "README.md"]:
            self.assertNotIn("theme", path.read_text(encoding="utf-8").lower(), path.relative_to(REPO))

    def test_no_text_names_an_old_plugin_skill_or_command(self):
        extra = [REPO / ".claude" / "skills" / name / "SKILL.md" for name in ("new-bar", "new-pack")]
        for path in [*SKILLS.rglob("*.md"), *extra]:
            text = path.read_text(encoding="utf-8")
            for old in ("tovar-core:", "tovar.py", "customize:themes"):
                self.assertNotIn(old, text, path.relative_to(REPO))

    def test_no_em_or_en_dashes(self):
        for path in list(SKILLS.rglob("*.md")):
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
