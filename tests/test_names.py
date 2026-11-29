"""Repo-wide rules: no long dashes, and each plugin is listed under its own name."""
import json
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", "docs", "node_modules", ".superpowers"}


def checked(path):
    rel = path.relative_to(REPO)
    generated = ".claude-plugin" in rel.parts and "types" in rel.parts  # written by the engine
    return not SKIP_DIRS & set(rel.parts) and not generated


def tracked():
    """Every file git tracks or would track (untracked but not ignored)."""
    out = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=REPO, check=True, capture_output=True,
    ).stdout.decode("utf-8")
    return [REPO / rel for rel in out.split("\0") if rel]


def files():
    """Every tracked text file: anything that decodes as UTF-8, binaries skipped."""
    for path in tracked():
        if not path.is_file() or not checked(path):
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        yield path.relative_to(REPO), text


def listed_plugins():
    market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    return market["plugins"]


class NamesTest(unittest.TestCase):
    def test_no_long_dashes(self):
        for rel, text in files():
            self.assertNotIn("\u2014", text, rel)
            self.assertNotIn("\u2013", text, rel)
    def test_each_plugin_is_listed_under_its_own_name(self):
        for entry in listed_plugins():
            manifest = REPO / entry["source"] / ".claude-plugin" / "plugin.json"
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["name"], entry["name"])


if __name__ == "__main__":
    unittest.main()
