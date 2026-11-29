import re
import unittest

from tovar_helpers import REPO
from engine import items

SKILLS = REPO / "plugins" / "customize" / "skills"
SKILL_OF = {"set": "themes", "spinner": "themes", "tips": "themes", "startup": "themes",
            "agent-names": "themes", "all": "themes", "style": "styles", "memory": "memory"}
# The area follows the script path, so words in the surrounding text never count.
COMMAND = re.compile(r'customize\.py"\s+(set|spinner|tips|startup|agent-names|all|style|memory)\s+([a-z-]+)')


def read(name):
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


class SkillsTest(unittest.TestCase):
    def test_every_skill_has_a_name_and_description(self):
        for name in ("themes", "styles", "memory", "undo"):
            text = read(name)
            self.assertTrue(text.startswith("---\n"), name)
            head = text.split("---")[1]
            self.assertIn(f"name: {name}", head)
            self.assertIn("description:", head)

    def test_every_command_in_a_skill_is_a_real_action(self):
        for name in ("themes", "styles", "memory", "undo"):
            for area, action in COMMAND.findall(read(name)):
                self.assertIn(action, items.ACTIONS[area], f"{name}: {area} {action}")

    def test_each_area_skill_mentions_every_action_of_its_area(self):
        self.assertEqual(sorted(SKILL_OF), sorted(items.ACTIONS))
        for area in items.ACTIONS:
            text = read(SKILL_OF[area])
            for action in items.ACTIONS[area]:
                self.assertRegex(text, rf'customize\.py" {area} {action}\b', f"{area} skill lacks '{action}'")

    def test_undo_covers_status_and_restore(self):
        text = read("undo")
        self.assertRegex(text, r"customize\.py.*\bstatus\b")
        self.assertRegex(text, r"customize\.py.*\brestore\b")

    def test_no_command_passes_a_data_folder(self):
        for name in ("themes", "styles", "memory", "undo"):
            self.assertNotIn("--data", read(name), name)
            self.assertNotIn("CLAUDE_PLUGIN_DATA", read(name), name)

    def test_skills_never_tell_claude_to_edit_the_files_by_hand(self):
        for name in ("themes", "styles", "memory", "undo"):
            self.assertIn("never edit", read(name).lower())

    def test_no_skill_runs_the_removed_theme_area(self):
        for name in ("themes", "styles", "memory", "undo"):
            self.assertNotRegex(read(name), r'customize\.py" theme\b', name)

    def test_no_skill_names_the_old_plugin_or_command(self):
        for path in SKILLS.rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            for old in ("tovar-core", "tovar.py"):
                self.assertNotIn(old, text, path.name)
        self.assertIn("/customize:undo", read("themes"))

    def test_no_em_or_en_dashes(self):
        for path in list(SKILLS.rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, path)
            self.assertNotIn("\u2013", text, path)


if __name__ == "__main__":
    unittest.main()
