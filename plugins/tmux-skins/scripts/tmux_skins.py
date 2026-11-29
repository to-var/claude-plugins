#!/usr/bin/env python3
"""tmux-skins: writes your tmux config and menu, styled by a skin. Use the /tmux-skins:tmux skill.

Your own ~/.tmux.conf is saved twice before it is replaced: in the data folder and next to it, as
~/.tmux.conf.before-tmux-skins. The record in state.json says whether there was one:
  original  true: there was, false: there was none, null: not known
'off' removes a config without restoring one only when the record says there was none.
"""
import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
MARKER = "# tmux-skins tmux config"
# The header and the data folder of the plugin's earlier name.
OLD_MARKER = "# tovar-shell tmux config"
OLD_DATA = "tovar-shell-tovar"
COLOR_KEYS = ("bg", "text", "dim", "accent", "accent2", "ink", "select_bg", "select_fg", "head")
LAYOUTS = ("buttons", "list")
BORDERS = ("single", "double", "rounded", "heavy")
PANE_LINES = ("single", "double", "heavy")
TMUX_ACTIONS = ("list", "status", "apply", "off", "show", "create")
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class SkinsError(Exception):
    pass


# ---------- where things live ----------

def data_dir():
    raw = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not raw:
        raise SkinsError("CLAUDE_PLUGIN_DATA is not set. Run the command with --data <folder>.")
    return Path(raw)


def tmux_home():
    return Path.home() / ".config" / "tmux"


def install_dir():
    return tmux_home() / "tmux-skins"


def old_install_dir():
    """Where the earlier name installed. A config of that time still uses it, so only 'off' removes it."""
    return tmux_home() / "tovar"


def tools_file():
    """Your own tools for the menu, as menu.py reads them: (the file in use, the file to write)."""
    new, old = tmux_home() / "tmux-skins-tools.json", tmux_home() / "tovar-tools.json"
    return (old if not new.exists() and old.exists() else new), new


def tmux_conf():
    return Path.home() / ".tmux.conf"


def saved_conf():
    """The second copy of your config, outside the data folder."""
    return Path.home() / ".tmux.conf.before-tmux-skins"


def example_skins():
    return PLUGIN / "tmux" / "skins"


def own_skins():
    return data_dir() / "skins"


def config_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


# ---------- small file helpers ----------

def read(path):
    path = Path(path)
    return path.read_text(encoding="utf-8") if path.is_file() else None


def read_bytes(path):
    path = Path(path)
    return path.read_bytes() if path.is_file() else None


def write_bytes(path, data, mode=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data)
    if mode is not None:
        tmp.chmod(mode)
    os.replace(tmp, path)


def write(path, text, mode=None):
    write_bytes(path, text.encode("utf-8"), mode)


def read_json(path, what):
    try:
        text = read(path)
        return None if text is None else json.loads(text)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise SkinsError(f"{what} is not valid JSON, so nothing was changed.\n  {e}")


def state_path():
    return data_dir() / "state.json"


def load_state():
    data = read_json(state_path(), "state.json")
    return data if isinstance(data, dict) else {}


def save_state(state):
    write(state_path(), json.dumps(state, indent=2) + "\n")


def record_of(state):
    """The tmux record as a dict, {} when there is none."""
    info = state.get("tmux")
    return info if isinstance(info, dict) else {}


# ---------- the files of the earlier name ----------

def migrate():
    """Copy the skins, backups and record of the earlier name into the data folder, once.

    The old folder is only read and nothing is overwritten. migrated.json is written last, so a
    copy that failed or was interrupted runs again.
    """
    if not os.environ.get("CLAUDE_PLUGIN_DATA"):
        return
    data, old = data_dir(), config_dir() / "plugins" / "data" / OLD_DATA
    marker = data / "migrated.json"
    if marker.exists() or not old.is_dir() or old.resolve() == data.resolve():
        return
    try:
        found = sorted(old.glob("skins/*.json")) + sorted(old.glob("backups/**/*"))
        # The record comes last: it names a backup, which must be there by then.
        for source in [p for p in found + [old / "state.json"] if p.is_file()]:
            target = data / source.relative_to(old)
            if not os.path.lexists(target):
                write_bytes(target, source.read_bytes())
        write(marker, json.dumps({"from": str(old)}, indent=2) + "\n")
    except OSError as e:
        raise SkinsError("Your earlier files could not be copied, so the command stopped before it "
                         f"touched your tmux files. The next command tries again.\n  {e}")
    print(f"tmux-skins: Copied your earlier skins, backups and record into {data}. The old data folder "
          "was not changed.", file=sys.stderr)


# ---------- skins ----------

def problems(skin):
    found = []
    colors = skin.get("colors") if isinstance(skin.get("colors"), dict) else {}
    menu = skin.get("menu") if isinstance(skin.get("menu"), dict) else {}
    tmux = skin.get("tmux") if isinstance(skin.get("tmux"), dict) else {}
    if not isinstance(skin.get("display"), str) or not skin["display"].strip():
        found.append("display is empty")
    for key in COLOR_KEYS + ("status_bg",):
        value = colors.get(key)
        if value is None and key == "status_bg":
            continue
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
            found.append(f"colors.{key}: needs a 256-color number from 0 to 255")
    if menu.get("layout") not in LAYOUTS:
        found.append(f"menu.layout: one of {', '.join(LAYOUTS)}")
    for key in ("border", "border_selected"):
        if menu.get(key) not in BORDERS:
            found.append(f"menu.{key}: one of {', '.join(BORDERS)}")
    cursor = menu.get("cursor")
    if not isinstance(cursor, str) or not 1 <= len(cursor) <= 2:
        found.append("menu.cursor: 1 or 2 characters")
    rule = menu.get("rule")
    if not isinstance(rule, str) or len(rule) != 1:
        found.append("menu.rule: exactly 1 character")
    title = menu.get("title")
    if not isinstance(title, str) or not title.strip() or len(title) > 20:
        found.append("menu.title: text of at most 20 characters")
    if not isinstance(menu.get("title_format"), str) or "{}" not in menu["title_format"]:
        found.append("menu.title_format: text that contains {}")
    for key in ("spaced", "upper"):
        if not isinstance(menu.get(key), bool):
            found.append(f"menu.{key}: true or false")
    if tmux.get("pane_lines") not in PANE_LINES:
        found.append(f"tmux.pane_lines: one of {', '.join(PANE_LINES)}")
    return found


def skin_files():
    """name -> (kind, path). Your own skins hide an example with the same name."""
    found = {}
    for kind, folder in (("example", example_skins()), ("yours", own_skins() if os.environ.get("CLAUDE_PLUGIN_DATA") else None)):
        if folder and folder.is_dir():
            for path in sorted(folder.glob("*.json")):
                found[path.stem] = (kind, path)
    return found


def load_skin(name):
    files = skin_files()
    if name not in files:
        raise SkinsError(f"No skin named '{name}'. Run: tmux_skins.py tmux list")
    skin = read_json(files[name][1], f"skin {name}")
    issues = problems(skin if isinstance(skin, dict) else {})
    if issues:
        raise SkinsError(f"Skin '{name}' has problems:\n  " + "\n  ".join(issues))
    return skin


def legacy_set():
    """The oldest plugins point settings.json at ~/.claude/tovar-themes/<name>/."""
    try:
        settings = read_json(config_dir() / "settings.json", "settings.json")
    except SkinsError:
        return None
    tips = (settings or {}).get("spinnerTipsOverride") if isinstance(settings, dict) else None
    found = re.search(r"/tovar-themes/([a-z0-9-]+)/", str((tips or {}).get("tipsFile", "")))
    return found.group(1) if found else None


def master_set():
    """The spinner set named in <config>/customize/settings.json, or None. Never an error:
    an unreadable or newer file just does not name one."""
    try:
        data = read_json(config_dir() / "customize" / "settings.json", "settings.json")
    except SkinsError:
        return None
    if not isinstance(data, dict) or data.get("format") != 1:
        return None
    spinner = data.get("spinner")
    name = spinner.get("set") if isinstance(spinner, dict) else None
    return name if isinstance(name, str) and name else None


def active_set():
    """The set that is active now, or None. The customize master comes first. Without a master,
    the state of earlier versions. Then the oldest plugins."""
    if (config_dir() / "customize" / "settings.json").exists():
        return master_set() or legacy_set()  # the old state is out of date by now
    override = os.environ.get("TMUX_SKINS_STATE")
    paths = [Path(override)] if override else sorted((config_dir() / "plugins" / "data").glob("tovar-core*/state.json"))
    for path in paths:
        data = read_json(path, str(path))
        if isinstance(data, dict) and isinstance(data.get("theme"), str):
            return data["theme"]
    return legacy_set()


def pick_skin(requested):
    """(skin name, why). A skin is picked by name, else by the active set, else default."""
    files = skin_files()
    if requested:
        return requested, "chosen by you"
    current = active_set()
    if current and current in files:
        return current, f"matches the active set '{current}'"
    if current:
        return "default", f"the active set '{current}' has no skin yet"
    return "default", "no set is active"


# ---------- rendering ----------

def fill(text, values):
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", str(value))
    return text


def render(name):
    """Every file a skin needs: path -> (text, mode). The config comes last, as it uses the others."""
    skin = load_skin(name)
    colors, menu, tmux = skin["colors"], skin["menu"], skin["tmux"]
    folder = install_dir()
    values = {**colors, "status_bg": colors.get("status_bg", colors["bg"]),
              "skin": name, "dir": folder, "pane_lines": tmux["pane_lines"],
              "popup_border": menu["border"]}
    src = PLUGIN / "tmux"
    return {
        folder / "open.sh": (fill(read(src / "open.sh.tmpl"), values), 0o755),
        folder / "menu.py": (read(src / "menu.py"), 0o755),
        folder / "skin.json": (json.dumps(skin, ensure_ascii=False, indent=2) + "\n", None),
        tmux_conf(): (fill(read(src / "tmux.conf.tmpl"), values), None),
    }


# ---------- your own config ----------

def is_managed(data):
    """True for the bytes of a config this plugin wrote, under this name or the earlier one."""
    return data is not None and data.startswith((MARKER.encode(), OLD_MARKER.encode()))


def had_original(info):
    """What a record says about your own config: True, False (there was none) or None (not known).

    Records of earlier versions have only "backup", which is null when there was none.
    """
    if not isinstance(info, dict):
        return None
    backup = info.get("backup")
    if info.get("original") is True or (isinstance(backup, str) and backup):
        return True
    if "backup" in info and backup is None and info.get("original", False) is False:
        return False
    return None


def user_file(path):
    """The bytes of a saved config of yours, or None when it cannot be used."""
    try:
        data = read_bytes(path)
    except OSError:
        return None
    return None if is_managed(data) else data


def backup_file(info):
    """The backup a record names, or None."""
    name = info.get("backup")
    if not isinstance(name, str) or name in ("", ".", "..") or Path(name).name != name:
        return None
    return data_dir() / "backups" / name / "tmux.conf"


def find_original(info):
    """(bytes, file) of your own config: the backup first, else the second copy. Or (None, None)."""
    for path in (backup_file(info), saved_conf()):
        data = None if path is None else user_file(path)
        if data is not None:
            return data, path
    return None, None


def keep_saved(data):
    """Put your config into the second copy. A different earlier copy is moved to a numbered file."""
    target = saved_conf()
    if os.path.lexists(target) and not target.is_file():
        raise SkinsError(f"{target} is not a file, so nothing was changed. Move it away, then try again.")
    earlier = read_bytes(target)
    if earlier == data:
        return
    if earlier is not None:
        n = 1
        while os.path.lexists(f"{target}.{n}"):
            n += 1
        write_bytes(f"{target}.{n}", earlier)
    write_bytes(target, data)


def new_backup():
    root = data_dir() / "backups"
    stamp = time.strftime("%Y%m%d-%H%M%S")
    folder, n = root / stamp, 1
    while folder.exists():
        n += 1
        folder = root / f"{stamp}-{n}"
    folder.mkdir(parents=True)
    return folder


def short_diff(path, before, after, limit=40):
    diff = list(difflib.unified_diff((before or "").splitlines(), (after or "").splitlines(),
                                     fromfile=f"{path} (now)", tofile=f"{path} (after)", lineterm=""))
    return diff[:limit] + ([f"... {len(diff) - limit} more lines"] if len(diff) > limit else [])


def reload_tmux():
    try:
        done = subprocess.run(["tmux", "source-file", str(tmux_conf())], capture_output=True, text=True)
    except OSError:
        return "tmux is not installed, nothing to reload."
    return "Reloaded tmux." if done.returncode == 0 else "No running tmux to reload. It loads on the next start."


# ---------- actions ----------

def do_list(args):
    files = skin_files()
    current, applied = active_set(), record_of(load_state()).get("skin")
    rows = []
    for name, (kind, path) in sorted(files.items()):
        skin = read_json(path, name) or {}
        marks = ("*" if name == applied else " ") + ("~" if name == current else " ")
        rows.append({"name": name, "kind": kind, "display": skin.get("display", name),
                     "applied": name == applied, "matches_set": name == current})
        if not args.json:
            print(f"{marks} {name} ({kind}): {skin.get('display', name)}")
    if args.json:
        print(json.dumps({"active_set": current, "skins": rows}, ensure_ascii=False, indent=2))
    else:
        print("* applied now, ~ matches the active set")
    return 0


def do_status(args):
    applied = record_of(load_state()).get("skin")
    current = active_set()
    skin, why = pick_skin(None)
    in_use, to_write = tools_file()
    info = {"applied_skin": applied, "managed": is_managed(read_bytes(tmux_conf())), "active_set": current,
            "suggested_skin": skin, "suggested_because": why, "install_dir": str(install_dir()),
            "tools_file": str(in_use), "tools_file_to_write": str(to_write)}
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0
    print(f"applied skin: {info['applied_skin'] or 'none'}")
    print(f"tmux config managed by tmux-skins: {'yes' if info['managed'] else 'no'}")
    print(f"active set: {current or 'none'}")
    print(f"suggested skin: {skin} ({why})")
    return 0


def do_apply(args):
    name, why = pick_skin(args.name)
    out = render(name)
    conf = tmux_conf()
    if os.path.lexists(conf) and not conf.is_file():
        raise SkinsError(f"{conf} is a folder or a link to a missing file, so nothing was changed. "
                         "Move it away or fix the link, then try again.")
    old = read_bytes(conf)
    state = load_state()
    yours = old is not None and not is_managed(old)
    lines = [f"Skin: {name} ({why})."]
    for path, (text, _) in out.items():
        if read_bytes(path) != text.encode("utf-8"):
            lines.append(f"{'Would write' if args.dry_run else 'Wrote'} {path}")
    if yours:
        lines.append(f"Your current {conf} is saved first, also as {saved_conf()}, so 'off' can put it back.")
    if args.dry_run:
        before = None if old is None else old.decode("utf-8", "replace")
        lines += short_diff(conf, before, out[conf][0])
        print("\n".join(lines))
        return 0

    # Everything that protects your config is written before the config itself.
    info = record_of(state)
    if yours:
        keep_saved(old)
        folder = new_backup()
        write_bytes(folder / "tmux.conf", old)
        backup, original = folder.name, True
    elif state.get("tmux") is None and old is None:
        backup, original = None, False
    else:
        backup, original = info.get("backup"), had_original(info)
        if original and not os.path.lexists(saved_conf()):
            data, _ = find_original(info)
            if data is not None:
                keep_saved(data)
    state["tmux"] = {"skin": name, "backup": backup, "original": original}
    save_state(state)
    for path, (text, mode) in out.items():
        write(path, text, mode)
    if args.reload:
        lines.append(reload_tmux())
    print("\n".join(lines))
    return 0


def do_off(args):
    state = load_state()
    info = record_of(state)
    conf = tmux_conf()
    if not is_managed(read_bytes(conf)):
        print("Your tmux config is not managed by tmux-skins, so nothing was changed.")
        return 0
    original = source = None
    if had_original(info) is not False:
        original, source = find_original(info)
        if original is None:
            why = ("your earlier config cannot be found" if had_original(info)
                   else "there is no record of whether you had a config before")
            raise SkinsError(
                f"Nothing was changed. {conf} was written by tmux-skins, but {why}, and there is no usable "
                f"copy in the data folder or at {saved_conf()}. Removing it could lose your setup.\n"
                f"If you have your earlier config, copy it to {saved_conf()} and run off again.\n"
                f"If you had none, delete {conf} yourself.")
    folders = [f for f in (install_dir(), old_install_dir()) if f.is_dir()]
    action = f"restore your previous {conf} from {source}" if source else f"remove {conf}"
    gone = f" and delete {' and '.join(map(str, folders))}" if folders else ""
    if args.dry_run:
        print(f"Would {action}{gone}.")
        return 0
    if original is not None:
        write_bytes(conf, original)
    else:
        conf.unlink(missing_ok=True)
    for folder in folders:
        shutil.rmtree(folder, ignore_errors=True)
    state.pop("tmux", None)
    save_state(state)
    print(f"Done: {action}{gone}. Restart tmux (or run: tmux kill-server) to drop the old look.")
    if original is None and saved_conf().is_file():
        print(f"There was no config before this apply. An older copy is still at {saved_conf()}.")
    return 0


def do_show(args):
    if not args.name:
        raise SkinsError("Say which skin: tmux_skins.py tmux show <name>")
    print(json.dumps(load_skin(args.name), ensure_ascii=False, indent=2))
    return 0


def do_create(args):
    if not args.name or not NAME.match(args.name):
        raise SkinsError("Give the skin a name: lowercase letters, digits and hyphens, for example star-wars.")
    if not args.file:
        raise SkinsError("Pass the skin draft with --file <draft.json>. Copy one with: tmux_skins.py tmux show <skin>")
    skin = read_json(args.file, args.file)
    issues = problems(skin if isinstance(skin, dict) else {})
    if issues:
        print("The skin has problems:\n  " + "\n  ".join(issues), file=sys.stderr)
        return 1
    target = own_skins() / f"{args.name}.json"
    if args.dry_run:
        print(f"Would write {target}")
        return 0
    write(target, json.dumps(skin, ensure_ascii=False, indent=2) + "\n")
    print(f"Saved skin '{args.name}' to {target}. Apply it with: tmux_skins.py tmux apply {args.name}")
    return 0


ACTIONS = {"list": do_list, "status": do_status, "apply": do_apply, "off": do_off,
           "show": do_show, "create": do_create}


def build_parser():
    p = argparse.ArgumentParser(prog="tmux_skins.py", description="tmux-skins: tmux looks that follow your active set.")
    p.add_argument("area", choices=["tmux"])
    p.add_argument("action", choices=TMUX_ACTIONS)
    p.add_argument("name", nargs="?", help="a skin name")
    p.add_argument("--file", help="skin draft for create")
    p.add_argument("--dry-run", action="store_true", help="show the change, write nothing")
    p.add_argument("--reload", action="store_true", help="reload a running tmux after the change")
    p.add_argument("--json", action="store_true", help="print machine readable output")
    p.add_argument("--data", help="the tmux-skins data folder (default: $CLAUDE_PLUGIN_DATA)")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.data:
        os.environ["CLAUDE_PLUGIN_DATA"] = args.data
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        migrate()
        return ACTIONS[args.action](args)
    except (SkinsError, OSError) as e:
        print(f"tmux-skins: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
