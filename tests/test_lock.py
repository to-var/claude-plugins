"""The one lock in <home>/.lock: shared by every plugin copy and process, never broken while held."""
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from helpers import SCRIPTS, Case

from engine import CustomizeError, lock, paths

# The children use the shipped copy and this process the source, like two plugins side by side.
CHILD = f"import sys, time\nsys.path.insert(0, {str(SCRIPTS)!r})\nfrom engine import lock\n"
HOLD = CHILD + "with lock.locked():\n    print('ready', flush=True)\n    sys.stdin.read()\n"
# Read, pause, write: two holders at once would lose a count.
COUNT = CHILD + """from pathlib import Path
counter = Path(sys.argv[1])
print('ready', flush=True)
for _ in range(int(sys.argv[2])):
    with lock.locked(timeout=60):
        n = int(counter.read_text())
        time.sleep(0.002)
        counter.write_text(str(n + 1))
"""


class HomeTest(Case):
    def test_home_follows_the_config_folder(self):
        self.assertEqual(paths.home(), self.config / "tovar-customize")

    def test_home_defaults_to_dot_claude(self):
        user = str(self.tmp / "user")
        with mock.patch.dict(os.environ, {"HOME": user, "USERPROFILE": user}):
            os.environ.pop("CLAUDE_CONFIG_DIR")
            self.assertEqual(paths.home(), Path(user) / ".claude" / "tovar-customize")


class LockTest(Case):
    def child(self, code, *args):
        process = subprocess.Popen([sys.executable, "-c", code, *args], stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            if process.poll() is None:
                process.kill()
            process.communicate()

        self.addCleanup(stop)
        self.assertEqual(process.stdout.readline(), "ready\n")
        return process

    def finish(self, process):
        _, errors = process.communicate(timeout=90)
        self.assertEqual(process.returncode, 0, errors)

    def acquire(self, timeout=10):
        with lock.locked(timeout=timeout):
            return True

    def test_the_lock_file_is_made_in_a_missing_home(self):
        self.assertFalse(paths.home().exists())
        with lock.locked():
            self.assertTrue((paths.home() / ".lock").is_file())

    def test_a_second_holder_waits_then_gets_a_clear_error(self):
        with lock.locked():
            with self.assertRaisesRegex(CustomizeError, r"Another customize command.*\.lock"):
                self.acquire(timeout=0.2)

    def test_the_lock_is_free_again_after_an_error_inside_it(self):
        with self.assertRaises(ValueError):
            with lock.locked():
                raise ValueError("boom")
        self.assertTrue(self.acquire(timeout=0))

    def test_a_leftover_lock_file_does_not_block(self):
        paths.home().mkdir()
        (paths.home() / ".lock").write_text("12345 left behind", encoding="utf-8")
        self.assertTrue(self.acquire(timeout=0))

    def test_a_live_holder_in_another_process_is_never_broken(self):
        holder = self.child(HOLD)
        old = 1_000_000_000  # an old lock file must not look stale while its holder lives
        os.utime(paths.home() / ".lock", (old, old))
        for _ in range(2):
            with self.assertRaises(CustomizeError):
                self.acquire(timeout=0.2)
        self.assertIsNone(holder.poll())

    def test_the_lock_of_a_killed_process_is_taken_over(self):
        holder = self.child(HOLD)
        holder.kill()
        holder.wait()
        self.assertTrue(self.acquire())

    def test_processes_contending_never_hold_it_together(self):
        counter = self.tmp / "counter"
        counter.write_text("0")
        workers = [self.child(COUNT, str(counter), "25") for _ in range(4)]
        for worker in workers:
            self.finish(worker)
        self.assertEqual(counter.read_text(), "100")

    def test_waiters_on_a_dead_holder_do_not_both_take_over(self):
        counter = self.tmp / "counter"
        counter.write_text("0")
        holder = self.child(HOLD)
        waiters = [self.child(COUNT, str(counter), "25") for _ in range(2)]
        self.assertEqual(counter.read_text(), "0")
        holder.kill()
        holder.wait()
        for waiter in waiters:
            self.finish(waiter)
        self.assertEqual(counter.read_text(), "50")


if __name__ == "__main__":
    unittest.main()
