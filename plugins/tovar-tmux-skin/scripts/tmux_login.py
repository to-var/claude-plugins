#!/usr/bin/env python3
"""A tmux menu in every new terminal (SSH, console or window), and sessions that survive a reboot. Use the /tovar-tmux-skin:login skill.

It is separate from the skins: 'tmux apply' and 'tmux off' never touch it. 'on' adds one marked block to
the top of your shell startup file, 'off' takes out exactly that block.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import tmux_skin as skin
from tmux_skin import SkinsError

SOURCE = skin.PLUGIN / "login"
BEGIN = b"# >>> tovar-tmux-skin login >>>"
END = b"# <<< tovar-tmux-skin login <<<"
TIMER = "tmux-state.timer"
SHELLS = {"zsh": ".zshrc", "bash": ".bashrc"}
BLOCK = BEGIN + b"""
# New terminal (SSH, console or window): ask which tmux session to resume or open.
# Detaching closes the terminal. Not for editor terminals, or a shell that runs one command.
# Skip it over SSH with: ssh -t HOST NO_TMUX=1 zsh -l   (or bash -l)
case $- in *i*)
  if [ -t 0 ] && [ -t 1 ] && [ -z "$TMUX$NO_TMUX$TMUX_LOGIN_ASKED$ZSH_EXECUTION_STRING$BASH_EXECUTION_STRING" ] &&
     [ "$TERM_PROGRAM" != vscode ] && [ "$TERMINAL_EMULATOR" != JetBrains-JediTerm ] &&
     [ -x "$HOME/.config/tmux/tmux-login/menu.sh" ]; then
    export TMUX_LOGIN_ASKED=1
    "$HOME/.config/tmux/tmux-login/menu.sh" && exit
  fi ;;
esac
""" + END + b"\n"
SERVICE = """[Unit]
Description=Save tmux sessions

[Service]
Type=oneshot
ExecStart=%h/.config/tmux/tmux-login/state.sh save
"""
TIMER_UNIT = """[Unit]
Description=Save tmux sessions every 5 minutes

[Timer]
OnActiveSec=1min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
"""


def install_dir():
    return skin.tmux_home() / "tmux-login"


def units():
    folder = Path.home() / ".config" / "systemd" / "user"
    return {folder / "tmux-state.service": SERVICE, folder / TIMER: TIMER_UNIT}


def startup_file(shell):
    name = shell or Path(os.environ.get("SHELL") or "").name
    if name not in SHELLS:
        raise SkinsError(f"The login menu supports zsh and bash, not '{name or 'unknown'}'. Pass --shell zsh or --shell bash.")
    folder = os.environ.get("ZDOTDIR") if name == "zsh" else None
    return Path(folder or Path.home()) / SHELLS[name]


def without_block(data, path):
    """The file without our block. A block that was cut in half is refused, as its end is not known."""
    if BEGIN not in data and END not in data:
        return data
    start, end = data.find(BEGIN), data.find(END)
    if data.count(BEGIN) != 1 or data.count(END) != 1 or end < start:
        raise SkinsError(f"The login block in {path} is damaged, so nothing was changed. "
                         f"Delete the lines around '{BEGIN.decode()}' by hand, then try again.")
    end += len(END)
    return data[:start] + data[end + (data[end:end + 1] == b"\n"):]


def write_startup(path, data):
    """Keeps the permissions, and writes through a link (a dotfiles repo)."""
    real = Path(os.path.realpath(path))
    skin.write_bytes(real, data, real.stat().st_mode & 0o7777 if real.exists() else None)


def systemctl(*args):
    try:
        return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True).returncode == 0
    except OSError:
        return False


def can_save():
    return sys.platform == "linux" and bool(shutil.which("flock")) and systemctl("show-environment")


def lingers():
    """False only when systemd says that your services stop at logout."""
    try:
        done = subprocess.run(["loginctl", "show-user", str(os.getuid()), "-p", "Linger", "--value"],
                              capture_output=True, text=True)
    except (OSError, AttributeError):
        return True
    return done.stdout.strip() != "no"


def login_record(state):
    info = state.get("login")
    return info if isinstance(info, dict) else {}


def do_on(args):
    if not shutil.which("tmux") or not shutil.which("bash"):
        raise SkinsError("The login menu needs tmux and bash. Install them first.")
    path = startup_file(args.shell)
    state = skin.load_state()
    info = login_record(state)
    if info.get("file") and info["file"] != str(path):
        raise SkinsError(f"The login menu is already on in {info['file']}. Run off first, then on again.")
    old = skin.read_bytes(path)
    new = BLOCK + without_block(old or b"", path)
    saves = can_save()
    lines = [f"{'Would put' if args.dry_run else 'Put'} the login menu at the top of {path}.",
             f"{'Would write' if args.dry_run else 'Wrote'} the menu files to {install_dir()}."]
    if saves:
        lines.append("Sessions are saved every 5 minutes, and come back in the first terminal you open after a reboot.")
        if not lingers():
            lines.append("Your services stop when you log out, so saving stops then too. To keep it going: sudo loginctl enable-linger $USER")
    else:
        lines.append("No systemd user services or no flock here, so sessions are not saved and do not survive a reboot.")
    if not shutil.which("fzf"):
        lines.append("fzf is not installed, so the menu is a numbered list. With fzf it has arrow keys.")
    if args.dry_run:
        print("\n".join(lines))
        return 0

    if old is not None and new != old:
        folder = skin.new_backup()
        skin.write_bytes(folder / path.name, old)
        lines.append(f"A copy of your earlier {path.name} is in {folder}.")
    state["login"] = {"file": str(path), "created": info.get("created", old is None)}
    skin.save_state(state)
    shutil.copytree(SOURCE, install_dir(), dirs_exist_ok=True)
    if saves:
        for unit, text in units().items():
            skin.write(unit, text)
        if not (systemctl("daemon-reload") and systemctl("enable", "--now", TIMER)):
            lines.append(f"The save timer did not start. Check it with: systemctl --user status {TIMER}")
    write_startup(path, new)  # Last, as it uses the others.
    print("\n".join(lines))
    print("Keep this terminal open, and try the menu from a second one.")
    return 0


def do_off(args):
    state = skin.load_state()
    info = login_record(state)
    path = Path(info["file"]) if info.get("file") else startup_file(args.shell)
    old = skin.read_bytes(path)
    new = None if old is None else without_block(old, path)
    if new == old and not install_dir().is_dir():
        print("The login menu is not on, so nothing was changed.")
        return 0
    text = f"remove the login menu from {path}, stop saving sessions and delete {install_dir()}"
    if args.dry_run:
        print(f"Would {text}.")
        return 0
    if new != old:
        if new == b"" and info.get("created"):
            path.unlink()
        else:
            write_startup(path, new)
    if any(unit.exists() for unit in units()):
        systemctl("disable", "--now", TIMER)
        for unit in units():
            unit.unlink(missing_ok=True)
        systemctl("daemon-reload")
    shutil.rmtree(install_dir(), ignore_errors=True)
    state.pop("login", None)
    skin.save_state(state)
    print(f"Done: {text}. Running sessions and saved snapshots are left alone.")
    return 0


def do_status(args):
    file = login_record(skin.load_state()).get("file")
    data = skin.read_bytes(file) if file else None
    on = bool(data and BEGIN in data and (install_dir() / "menu.sh").is_file())
    info = {"on": on, "file": file, "saving": on and systemctl("is-active", TIMER),
            "fzf": bool(shutil.which("fzf"))}
    if args.json:
        print(json.dumps(info, indent=2))
        return 0
    print(f"login menu: {'on, in ' + file if on else 'off'}")
    print(f"saving sessions: {'yes' if info['saving'] else 'no'}")
    return 0


ACTIONS = {"on": do_on, "off": do_off, "status": do_status}


def main(argv=None):
    p = argparse.ArgumentParser(prog="tmux_login.py", description="A tmux menu in every new terminal.")
    p.add_argument("action", choices=ACTIONS)
    p.add_argument("--shell", choices=SHELLS, help="default: your login shell")
    p.add_argument("--dry-run", action="store_true", help="show the change, write nothing")
    p.add_argument("--json", action="store_true", help="print machine readable output (status)")
    p.add_argument("--data", help="the plugin data folder (default: $CLAUDE_PLUGIN_DATA)")
    args = p.parse_args(argv)
    if args.data:
        os.environ["CLAUDE_PLUGIN_DATA"] = args.data
    try:
        return ACTIONS[args.action](args)
    except (SkinsError, OSError) as e:
        print(f"tmux-login: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
