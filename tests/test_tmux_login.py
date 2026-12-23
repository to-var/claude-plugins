import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from helpers import REPO

PLUGIN = REPO / "plugins" / "tovar-tmux-skin"
sys.path.insert(0, str(PLUGIN / "scripts"))
import tmux_login  # noqa: E402

CLI = PLUGIN / "scripts" / "tmux_login.py"
MINE = b"# my shell\nexport A=caf\xe9\n"  # not UTF-8
LINUX_TMUX = sys.platform == "linux" and all(map(shutil.which, ("tmux", "flock", "bash")))


class LoginCase(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.tmp = Path(holder.name)
        self.home, self.data, bin_dir = self.tmp / "home", self.tmp / "data", self.tmp / "bin"
        for folder in (self.home, self.data, bin_dir):
            folder.mkdir()
        # Never the real systemctl: it would change the services of whoever runs the tests.
        self.calls = self.tmp / "calls"
        for name in ("systemctl", "loginctl"):
            fake = bin_dir / name
            fake.write_text(f'#!/bin/sh\necho "{name} $*" >>"{self.calls}"\n[ ! -e "{self.tmp}/no-systemd" ]\n')
            fake.chmod(0o755)
        env = {k: v for k, v in os.environ.items()
               if k not in ("TMUX", "TMUX_PANE", "ZDOTDIR", "XDG_DATA_HOME", "TERM_PROGRAM", "NO_TMUX", "TMUX_LOGIN_ASKED")}
        env.update(HOME=str(self.home), CLAUDE_PLUGIN_DATA=str(self.data), SHELL="/bin/bash",
                   PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}", TMUX_TMPDIR=str(self.tmp))
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.rc = self.home / ".bashrc"
        self.folder = self.home / ".config" / "tmux" / "tmux-login"
        self.units = self.home / ".config" / "systemd" / "user"

    def cli(self, *args, code=0):
        done = subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr


@unittest.skipUnless(shutil.which("tmux") and shutil.which("bash"), "needs tmux and bash")
class OnOffTest(LoginCase):
    def test_on_then_off_gives_your_file_back_byte_for_byte(self):
        self.rc.write_bytes(MINE)
        self.rc.chmod(0o600)
        self.cli("on")
        self.assertEqual(self.rc.read_bytes(), tmux_login.BLOCK + MINE)
        self.assertEqual(self.rc.stat().st_mode & 0o777, 0o600)
        self.assertTrue(os.access(self.folder / "menu.sh", os.X_OK))
        self.assertEqual([p.read_bytes() for p in self.data.glob("backups/*/.bashrc")], [MINE])
        self.assertTrue(json.loads(self.cli("status", "--json"))["on"])
        self.cli("off")
        self.assertEqual(self.rc.read_bytes(), MINE)
        self.assertFalse(self.folder.exists())
        self.assertFalse(json.loads(self.cli("status", "--json"))["on"])

    def test_on_twice_keeps_one_block(self):
        self.rc.write_bytes(MINE)
        self.cli("on")
        self.cli("on")
        self.assertEqual(self.rc.read_bytes().count(tmux_login.BEGIN), 1)

    def test_a_file_made_by_on_is_removed_by_off(self):
        self.cli("on")
        self.cli("on")
        self.cli("off")
        self.assertFalse(self.rc.exists())

    def test_dry_runs_write_nothing(self):
        self.rc.write_bytes(MINE)
        self.cli("on", "--dry-run")
        self.assertEqual(self.rc.read_bytes(), MINE)
        self.assertFalse(self.folder.exists() or self.units.exists() or any(self.data.iterdir()))
        self.cli("on")
        before = self.rc.read_bytes()
        self.cli("off", "--dry-run")
        self.assertEqual(self.rc.read_bytes(), before)
        self.assertTrue(self.folder.exists())

    def test_a_linked_file_stays_a_link(self):
        real = self.tmp / "dotfiles-bashrc"
        real.write_bytes(MINE)
        self.rc.symlink_to(real)
        self.cli("on")
        self.assertTrue(self.rc.is_symlink())
        self.assertIn(tmux_login.BEGIN, real.read_bytes())

    def test_a_damaged_block_is_refused(self):
        broken = tmux_login.BEGIN + b"\n" + MINE
        self.rc.write_bytes(broken)
        self.assertIn("damaged", self.cli("on", code=1))
        self.assertEqual(self.rc.read_bytes(), broken)

    def test_an_unknown_shell_is_refused_and_can_be_named(self):
        os.environ["SHELL"] = "/usr/bin/fish"
        self.assertIn("--shell", self.cli("on", code=1))
        self.cli("on", "--shell", "zsh")
        self.assertTrue((self.home / ".zshrc").exists())

    def test_the_skin_commands_leave_the_login_alone(self):
        self.cli("on")
        for args in (["apply", "default"], ["off"]):
            subprocess.run([sys.executable, str(PLUGIN / "scripts" / "tmux_skin.py"), "tmux", *args],
                           check=True, capture_output=True)
        self.assertTrue((self.folder / "menu.sh").exists())
        self.assertTrue(json.loads(self.cli("status", "--json"))["on"])

    @unittest.skipUnless(LINUX_TMUX, "needs Linux and flock")
    def test_the_timer_is_started_and_stopped(self):
        self.cli("on")
        self.assertIn("enable --now tmux-state.timer", self.calls.read_text())
        self.assertTrue((self.units / "tmux-state.timer").exists())
        self.cli("off")
        self.assertIn("disable --now tmux-state.timer", self.calls.read_text())
        self.assertFalse(any(self.units.iterdir()))

    def test_without_systemd_there_is_only_the_menu(self):
        (self.tmp / "no-systemd").touch()
        self.assertIn("do not survive a reboot", self.cli("on"))
        self.assertFalse(self.units.exists())
        self.assertTrue((self.folder / "menu.sh").exists())


@unittest.skipUnless(LINUX_TMUX, "needs Linux, tmux and flock")
class RealTmuxTest(LoginCase):
    """The server under test uses TMUX_TMPDIR. A second one plays the terminal."""

    def setUp(self):
        super().setUp()
        self.addCleanup(self.tmux, "kill-server", check=False)
        self.addCleanup(self.screen, "kill-server", check=False)

    def tmux(self, *args, check=True):
        return subprocess.run(["tmux", *args], check=check, capture_output=True, text=True).stdout

    def screen(self, *args, check=True):
        return self.tmux("-L", "screen", "-f", "/dev/null", *args, check=check)

    def login(self, shell="bash", extra="", args="-i"):
        self.screen("new-session", "-d", "-s", "keep")
        self.screen("new-session", "-d", "-s", "ssh", "-x", "100", "-y", "24",
                    f"env -u TMUX -u TMUX_PANE -u TERM_PROGRAM -u SSH_TTY {extra} {shell} {args}")

    def until(self, test, what):
        end = time.monotonic() + 10
        while time.monotonic() < end:
            if test():
                return
            time.sleep(0.1)
        self.fail(f"{what}\n{self.screen('capture-pane', '-p', '-t', 'ssh', check=False)}")

    def shows(self, text):
        self.until(lambda: text in self.screen("capture-pane", "-p", "-t", "ssh", check=False), f"never showed {text}")

    def attached(self):
        return self.tmux("list-clients", "-F", "#{session_name}", check=False).split()

    def panes(self):
        return self.tmux("list-panes", "-a", "-F", "#{session_name}:#{window_index}.#{pane_index} "
                         "#{window_active}#{pane_active} #{pane_current_path}")

    def resume_and_detach(self, shell):
        self.cli("on", "--shell", shell)
        self.tmux("new-session", "-d", "-s", "work")
        self.login(shell)
        self.shows("Resume")
        self.screen("send-keys", "-t", "ssh", "Enter")
        self.until(lambda: self.attached() == ["work"], "not attached")
        self.tmux("detach-client", "-s", "work")
        self.until(lambda: "ssh" not in self.screen("list-sessions", "-F", "#S").split(), "login still open")
        self.assertIn("work", self.tmux("list-sessions"))

    def test_bash_login_resumes_and_detaching_ends_it(self):
        self.resume_and_detach("bash")

    @unittest.skipUnless(shutil.which("zsh"), "needs zsh")
    def test_zsh_login_resumes_and_detaching_ends_it(self):
        self.resume_and_detach("zsh")

    def test_the_numbered_menu_without_fzf(self):
        tools = self.tmp / "tools"
        tools.mkdir()
        for name in ("bash", "tmux", "sort", "cut", "sed", "wc", "dirname", "cat", "env"):
            (tools / name).symlink_to(shutil.which(name))
        self.cli("on")
        self.tmux("new-session", "-d", "-s", "work")
        self.login(extra=f"PATH={tools}")
        self.shows("2) New window")
        self.screen("send-keys", "-t", "ssh", "2", "Enter")
        self.until(lambda: self.attached() == ["work"], "not attached")
        self.assertEqual(len(self.tmux("list-windows", "-t", "work").splitlines()), 2)

    def test_an_ssh_login_gets_the_menu_too(self):
        self.cli("on")
        self.tmux("new-session", "-d", "-s", "work")
        self.login(extra="SSH_TTY=/dev/x")
        self.shows("Resume")

    def test_these_terminals_get_no_menu(self):
        self.cli("on")
        self.tmux("new-session", "-d", "-s", "work")
        for extra in ("NO_TMUX=1", "TERM_PROGRAM=vscode", "TERMINAL_EMULATOR=JetBrains-JediTerm", "TMUX_LOGIN_ASKED=1"):
            with self.subTest(extra):
                self.login(extra=extra)
                self.screen("send-keys", "-t", "ssh", "echo plain$((40+2))", "Enter")
                self.shows("plain42")
                self.screen("kill-server")

    def test_a_shell_that_runs_one_command_gets_no_menu(self):
        self.tmux("new-session", "-d", "-s", "work")
        for shell in filter(shutil.which, ("bash", "zsh")):
            with self.subTest(shell):
                self.cli("on", "--shell", shell)
                self.login(shell, args="-ic 'echo one$((40+2)); sleep 20'")
                self.shows("one42")
                self.screen("kill-server")
                self.cli("off")

    def test_sessions_come_back_after_a_reboot_only(self):
        self.cli("on")
        state = self.folder / "state.sh"
        spaced = self.tmp / "my dir"
        spaced.mkdir()
        self.tmux("new-session", "-d", "-s", "2", "-c", "/usr")
        self.tmux("new-window", "-t", "2:", "-c", str(spaced))
        self.tmux("select-window", "-t", "2:0")
        self.tmux("new-session", "-d", "-s", "22", "-c", "/etc")
        self.tmux("split-window", "-t", "22:", "-c", "/")
        self.tmux("select-pane", "-t", "22:0.0")
        self.until(lambda: "my dir" in self.panes(), "no pane in the folder")
        before = self.panes()
        subprocess.run([state, "save"], check=True, env={**os.environ, "LC_ALL": "C"})
        self.tmux("kill-server")
        self.assertNotEqual(subprocess.run([state, "restore"]).returncode, 0, "restored without a reboot")
        (self.home / ".local/share/tmux/resurrect/boot_id").write_text("another boot\n")
        subprocess.run([state, "restore"], check=True)
        self.until(lambda: self.panes() == before, f"wanted:\n{before}\ngot:\n{self.panes()}")


class SkillTest(unittest.TestCase):
    def test_the_skill_shows_every_action_with_a_dry_run_first(self):
        text = (PLUGIN / "skills" / "login" / "SKILL.md").read_text(encoding="utf-8")
        for command in ("status", "on --dry-run", "off --dry-run"):
            self.assertIn(f'scripts/tmux_login.py" --data "${{CLAUDE_PLUGIN_DATA}}" {command}\n', text)


if __name__ == "__main__":
    unittest.main()
