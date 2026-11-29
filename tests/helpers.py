"""Shared setup for the tovar tests: temp data, config and examples folders."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "plugins" / "customize" / "scripts"  # the shipped copy, run as a command
# The shipped command of each plugin. ENTRY holds the areas that customize.py does not run.
CUSTOMIZE = SCRIPTS / "customize.py"
ANSWER_STYLES = REPO / "plugins" / "answer-styles" / "scripts" / "answer_styles.py"
MEMORY_SNIPPETS = REPO / "plugins" / "memory-snippets" / "scripts" / "memory_snippets.py"
ENTRY = {"style": ANSWER_STYLES, "memory": MEMORY_SNIPPETS}


def entry_script(args):
    """The command that runs these arguments."""
    return ENTRY.get(args[0] if args else None, CUSTOMIZE)


# Tests that import the engine use its one source. There paths.PLUGIN is not the plugin,
# so a test that needs real examples sets CUSTOMIZE_EXAMPLES or runs the shipped command.
TOOLS = REPO / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


def ns(action=None, *names, **options):
    """Build the arguments the CLI would hand to an area's run()."""
    values = dict(area=None, action=action, names=list(names), file=None, from_=None,
                  to=None, dry_run=False, json=False, data=None)
    values.update(options)
    return argparse.Namespace(**values)


def run_part(area, action=None, *names, **options):
    """Run spinner, tips, startup, agent-names or all, as the command line would."""
    from engine import parts
    return parts.run(ns(action, *names, area=area, **options))


def run_set(action=None, *names, **options):
    """Run an action on saved sets, as the command line would."""
    from engine import sets
    return sets.run(ns(action, *names, area="set", **options))


def sample_theme(display="Star Wars", **override):
    """A valid theme draft: 15 facts (the engine adds the 5 plugin tips)."""
    theme = {
        "display": display,
        "tipsLabel": "Holocron",
        "verbs": [f"Verb {i}" for i in range(40)],
        "announcements": [f"Line {i}" for i in range(20)],
        "tips": [f"Fact {i}" for i in range(15)],
        "names": [f"Name {i}" for i in range(100)],
    }
    theme.update(override)
    return theme


class Case(unittest.TestCase):
    """Runs every test against fresh temp folders. Never touches real files."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)
        self.config = self.tmp / "config"
        self.examples = self.tmp / "examples"
        self.user = self.tmp / "user"
        self.home = self.config / "customize"
        self.tips_file = self.home / "active" / "tips.json"
        self.names_file = self.home / "active" / "agent-names.json"
        for folder in (self.config, self.examples, self.user):
            folder.mkdir()
        patch = mock.patch.dict(os.environ, {
            "HOME": str(self.user), "USERPROFILE": str(self.user),  # Windows reads USERPROFILE
            "CLAUDE_CONFIG_DIR": str(self.config),
            "CUSTOMIZE_EXAMPLES": str(self.examples),
        })
        patch.start()
        self.addCleanup(patch.stop)

    def draft(self, theme=None, name="draft.json"):
        path = self.tmp / name
        content = sample_theme() if theme is None else theme
        path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        return path

    def read_json(self, path):
        return json.loads(Path(path).read_text(encoding="utf-8"))

    def settings(self):
        return self.read_json(self.config / "settings.json")

    def master(self):
        return self.read_json(self.home / "settings.json")

    def run_cli(self, *args, stdin=""):
        return subprocess.run(
            [sys.executable, str(entry_script(args)), *args],
            input=stdin, capture_output=True, text=True, encoding="utf-8",
        )
