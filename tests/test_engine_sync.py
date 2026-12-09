"""tools/engine is the one engine source. Each plugin ships a copy made by tools/sync_engine.py."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import REPO

TOOL = REPO / "tools" / "sync_engine.py"


def run(tool, *args):
    return subprocess.run([sys.executable, str(tool), *args], capture_output=True, text=True, encoding="utf-8")


SHIPPING = ("tovar-customize", "tovar-styles")  # the plugins with an engine copy


class RepoCopiesTest(unittest.TestCase):
    def test_the_committed_copies_match_the_source(self):
        done = run(TOOL, "--check")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_each_plugin_ships_every_engine_file(self):
        wanted = sorted(p.name for p in (REPO / "tools" / "engine").glob("*.py"))
        for plugin in SHIPPING:
            copy = REPO / "plugins" / plugin / "scripts" / "engine"
            self.assertEqual(sorted(p.name for p in copy.glob("*.py")), wanted, plugin)


class SyncTest(unittest.TestCase):
    """Runs a copy of the tool in a temp repo, so no real file is written."""

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        self.source = root / "tools" / "engine"
        self.source.mkdir(parents=True)
        self.tool = root / "tools" / "sync_engine.py"
        shutil.copyfile(TOOL, self.tool)
        (self.source / "__init__.py").write_bytes(b"A = 1\n")
        (self.source / "paths.py").write_bytes(b"B = 2\nC = 3\n")
        self.target = root / "plugins" / "tovar-customize" / "scripts" / "engine"

    def synced(self):
        done = run(self.tool)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def assert_check_fails(self, message):
        done = run(self.tool, "--check")
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn(message, done.stdout)

    def test_sync_copies_every_source_file_byte_for_byte(self):
        self.synced()
        self.assertEqual({p.name: p.read_bytes() for p in self.target.iterdir()},
                         {p.name: p.read_bytes() for p in self.source.iterdir()})
        self.assertEqual(run(self.tool, "--check").returncode, 0)

    def test_sync_overwrites_a_changed_copy(self):
        self.synced()
        (self.target / "paths.py").write_bytes(b"B = 9\n")
        self.synced()
        self.assertEqual((self.target / "paths.py").read_bytes(), b"B = 2\nC = 3\n")

    def test_sync_writes_and_checks_a_copy_in_every_plugin(self):
        self.synced()
        copies = [self.target.parents[2] / plugin / "scripts" / "engine" for plugin in SHIPPING]
        for copy in copies:
            self.assertTrue((copy / "paths.py").is_file(), copy)
        (copies[-1] / "paths.py").write_bytes(b"B = 9\n")
        self.assert_check_fails("differs: plugins/tovar-styles/scripts/engine/paths.py")

    def test_check_writes_nothing(self):
        self.assert_check_fails("missing")
        self.assertFalse(self.target.exists())

    def test_check_flags_a_one_byte_difference(self):
        self.synced()
        (self.target / "paths.py").write_bytes(b"B = 2\nC = 4\n")
        self.assert_check_fails("differs: plugins/tovar-customize/scripts/engine/paths.py")

    def test_check_flags_a_missing_file(self):
        self.synced()
        (self.target / "paths.py").unlink()
        self.assert_check_fails("missing: plugins/tovar-customize/scripts/engine/paths.py")

    def test_check_flags_an_extra_file(self):
        self.synced()
        (self.target / "old.py").write_bytes(b"D = 4\n")
        self.assert_check_fails("extra: plugins/tovar-customize/scripts/engine/old.py")

    def test_sync_keeps_an_extra_file_and_says_so(self):
        self.synced()
        (self.target / "old.py").write_bytes(b"D = 4\n")
        done = run(self.tool)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("extra: plugins/tovar-customize/scripts/engine/old.py", done.stdout)
        self.assertTrue((self.target / "old.py").is_file())

    def test_check_ignores_pycache(self):
        self.synced()
        for folder in (self.source, self.target):
            (folder / "__pycache__").mkdir()
            (folder / "__pycache__" / f"{folder.parent.name}.py").write_bytes(b"x")
        done = run(self.tool, "--check")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_check_ignores_windows_line_endings(self):
        self.synced()
        (self.target / "paths.py").write_bytes(b"B = 2\r\nC = 3\r\n")
        done = run(self.tool, "--check")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_an_empty_source_is_an_error(self):
        for path in self.source.glob("*.py"):
            path.unlink()
        self.assert_check_fails("no .py files in tools/engine")

    def test_an_unknown_argument_is_an_error_and_writes_nothing(self):
        done = run(self.tool, "--chek")
        self.assertNotEqual(done.returncode, 0)
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
