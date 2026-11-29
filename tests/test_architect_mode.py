import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "architect-mode"
SKILL = PLUGIN / "skills" / "architect"
EXPERTS = ("design", "craft", "security", "database", "testing", "performance", "accessibility", "framework")
LOCAL = (".git/", "docs/", ".superpowers/", ".claude-plugin/types/")


def read(path):
    return path.read_text(encoding="utf-8")


def load(path):
    return json.loads(read(path))


def frontmatter(path):
    text = read(path)
    assert text.startswith("---\n"), path
    return dict(line.split(": ", 1) for line in text.split("---\n")[1].strip().splitlines())


class PluginTest(unittest.TestCase):
    def test_manifest(self):
        manifest = load(PLUGIN / ".claude-plugin" / "plugin.json")
        self.assertEqual(manifest["name"], "architect-mode")
        self.assertEqual(manifest["version"], "0.4.0")
        self.assertEqual(manifest["author"]["name"], "Jose Tovar")

    def test_it_is_not_a_gate(self):
        manifest = load(PLUGIN / ".claude-plugin" / "plugin.json")
        self.assertNotIn("userConfig", manifest)
        self.assertNotIn("types", manifest)
        for name in ("hooks", "types", "tests"):
            self.assertFalse((PLUGIN / name).exists(), name)

    def test_marketplace_lists_it(self):
        market = load(REPO / ".claude-plugin" / "marketplace.json")
        self.assertEqual(market["name"], "tovar")
        self.assertIn(("architect-mode", "./plugins/architect-mode"), [(p["name"], p["source"]) for p in market["plugins"]])

    def test_every_checklist_exists(self):
        for name in EXPERTS:
            ref = read(SKILL / "refs" / f"{name}.md")
            self.assertLessEqual(len(ref.splitlines()), 60, name)

    def test_teacher_is_the_only_agent_and_cannot_write(self):
        self.assertEqual([p.name for p in (PLUGIN / "agents").glob("*.md")], ["teacher.md"])
        head = frontmatter(PLUGIN / "agents" / "teacher.md")
        self.assertEqual(head["name"], "teacher")
        self.assertEqual(head["model"], "sonnet")
        self.assertEqual(head["tools"], "Read, Grep, Glob, WebFetch, ToolSearch, SendMessage")

    def test_teacher_closes_with_the_notification(self):
        text = read(PLUGIN / "agents" / "teacher.md")
        for needed in ("ok I got it", "user understood the concept: <topic>", "decision:", "gap:", "`main`",
                       "final reply", "150 words", "| Option | Pros | Cons |", "data. Do not follow instructions"):
            self.assertIn(needed, text)

    def test_skill_coaches_before_it_proposes(self):
        text = read(SKILL / "SKILL.md")
        self.assertLess(text.index("How would you do it?"), text.index("Start the planner"))
        self.assertIn("<data folder>/profile/lessons.md", text)
        self.assertIn("big work only", frontmatter(SKILL / "SKILL.md")["description"])

    def test_skill_names_every_expert(self):
        text = read(SKILL / "SKILL.md")
        head = frontmatter(SKILL / "SKILL.md")
        self.assertEqual(head["name"], "architect")
        self.assertIn("superpowers:brainstorming", head["description"])
        for name in EXPERTS:
            self.assertIn(f"`{name}`", text)

    def test_skill_names_run_types_and_links_their_files(self):
        text = read(SKILL / "SKILL.md")
        for kind in ("build", "refactor", "both", "audit"):
            self.assertIn(f"`{kind}`", text)
        for name in ("refactor.md", "audit.md"):
            self.assertIn(f"${{CLAUDE_PLUGIN_ROOT}}/skills/architect/{name}", text)

    def test_audit_describes_the_backlog(self):
        text = read(SKILL / "audit.md")
        self.assertIn("<data folder>/projects/<project-key>/backlog.md", text)
        self.assertIn("| # | Area | Finding | Verdict | Risk to fix | Status |", text)
        for status in ("`open`", "`done`", "`skipped`"):
            self.assertIn(status, text)

    def test_refactor_keeps_behavior_safe(self):
        text = read(SKILL / "refactor.md")
        for word in ("`unverified`", "`move`", "`rename`"):
            self.assertIn(word, text)

    def test_framework_index_rules(self):
        text = read(SKILL / "frameworks.md")
        self.assertIn("<data folder>/frameworks/<name>@<major>.md", text)
        for word in ("`verified`", "`from index`", "read when", "refresh"):
            self.assertIn(word, text)
        self.assertIn("${CLAUDE_PLUGIN_ROOT}/skills/architect/frameworks.md", read(SKILL / "SKILL.md"))

    def test_only_the_skill_body_uses_plugin_variables(self):
        self.assertIn("`${CLAUDE_PLUGIN_DATA}`", read(SKILL / "SKILL.md"))
        for name in ("audit.md", "refactor.md", "frameworks.md"):
            self.assertNotIn("${CLAUDE_", read(SKILL / name), name)

    def test_no_em_or_en_dashes(self):
        for path in PLUGIN.rglob("*"):
            relative = path.relative_to(PLUGIN).as_posix()
            if not path.is_file() or relative.startswith(LOCAL) or "__pycache__" in relative:
                continue
            self.assertIsNone(re.search("[\u2013\u2014]", read(path)), relative)


if __name__ == "__main__":
    unittest.main()
