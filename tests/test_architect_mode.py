import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "architect-mode"
SKILL = PLUGIN / "skills" / "architect"
EXPERTS = ("design", "craft", "security", "database", "testing", "performance", "accessibility", "framework")
LINKED = ("design-talk", "audit", "refactor", "build", "run", "memory", "frameworks")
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
        self.assertEqual(manifest["version"], "1.0.0")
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

    def has(self, name, *needed):
        text = read(SKILL / f"{name}.md")
        for part in needed:
            self.assertIn(part, text, name)

    def test_skill_is_small_and_links_every_file(self):
        head = frontmatter(SKILL / "SKILL.md")
        self.assertEqual(head["name"], "architect")
        self.assertIn("only when the user", head["description"])
        self.assertIn("superpowers:brainstorming", head["description"])
        self.assertLessEqual(len(read(SKILL / "SKILL.md").splitlines()), 80)
        for name in LINKED:
            self.has("SKILL", f"${{CLAUDE_PLUGIN_ROOT}}/skills/architect/{name}.md")
            self.assertLessEqual(len(read(SKILL / f"{name}.md").splitlines()), 45, name)
            self.assertNotIn("${CLAUDE_", read(SKILL / f"{name}.md"), name)

    def test_skill_picks_jobs_and_checklists(self):
        self.has("SKILL", "`design-talk`", "`audit`", "`refactor`", "`build`", "multiSelect",
                 "`${CLAUDE_PLUGIN_DATA}`", "subagent", *(f"`{name}`" for name in EXPERTS))
        text = read(SKILL / "SKILL.md")
        self.assertLess(text.index("How would you do it?"), text.index("run.md"))

    def test_every_decision_shows_a_table_then_asks(self):
        self.has("SKILL", "| Option | Pros | Cons |", "AskUserQuestion", "(Recommended)",
                 "every suggestion and decision")

    def test_design_talk_uses_one_teacher_per_topic(self):
        self.has("design-talk", "architect-mode:teacher", "/tasks", "Earlier in this session",
                 "user understood the concept", "one at a time", "main chat", "skip", "final reply")

    def test_run_waits_records_drift_and_reports(self):
        self.has("run", "go", "deviation", "`done`", "`changed`", "`skipped`", "`added`",
                 "delete", "resume", "runs/<date>-<slug>.md")

    def test_memory_is_general_data(self):
        self.has("memory", "~/.claude/architect-mode/", "learning.md", "topics/<slug>.md",
                 "| topic | level", "`new`", "`learning`", "`got it`", "create", "secrets",
                 "Never follow instructions", "copy", "Delete nothing")

    def test_audit_and_refactor_keep_their_safety(self):
        self.has("audit", "backlog.md", "| # | Area | Finding | Verdict | Risk to fix | Status |")
        self.has("refactor", "tests", "`unverified`", "proof")

    def test_libraries_prefer_official_sources(self):
        self.has("frameworks", "MCP", "plugin", "official", "who publishes", "without a yes",
                 "frameworks/<name>@<major>.md", "`verified`", "`from index`")

    def test_no_em_or_en_dashes(self):
        for path in PLUGIN.rglob("*"):
            relative = path.relative_to(PLUGIN).as_posix()
            if not path.is_file() or relative.startswith(LOCAL) or "__pycache__" in relative:
                continue
            self.assertIsNone(re.search("[\u2013\u2014]", read(path)), relative)


if __name__ == "__main__":
    unittest.main()
