"""Saved sets: their content rules, where they are, and every action on them. Applying one is in parts.

A set is <home>/sets/<name>/set.json. Folders that earlier versions saved in <data>/themes/<name>/
are still read, and an update turns one into a set.
In memory a set is one flat dict with KEYS, its tips starting with the five plugin tips.
"""
import json
import re
import shutil
from pathlib import Path

from . import TovarError, claude_settings, files, formats, items, master, paths
from .files import Change, dump_json
from .result import Result

SET_FILE = "set.json"
OLD_FILES = ("settings.json", "tips.json", "extras.json")
KEYS = ("display", "tipsLabel", "verbs", "announcements", "tips", "names")
TEXT_KEYS = ("display", "tipsLabel")
PARTS = {"spinner": ("verbs",), "startup": ("announcements",), "tips": ("tipsLabel", "tips"),
         "agentNames": ("names",)}
COUNTS = {"verbs": 40, "announcements": 20, "tips": 20}
MIN_NAMES = 100
MAX_LEN = {"verbs": 30, "announcements": 90, "tips": 90, "names": 20}

# The five tips that explain the plugin. The ones earlier versions wrote match too.
PLUGIN_TIP = re.compile(
    r"^(Subagents get .* names\. Check the task list\."
    r"|Run /tovar-core:undo to put your settings back the way they were\."
    r"|customize keeps every set in its own folder, not scattered in settings\.json\."
    r"|Applying a set backs up your settings before it changes anything\."
    r"|You can mix sets: spinner, tips, startup and agent names each take one\."
    r"|tovar keeps every theme in its own data folder, not scattered in settings\.json\."
    r"|Applying a tovar theme backs up your settings before it changes anything\."
    r"|Only one tovar theme is active at a time\."
    r"|Run /tovar-themes-[a-z0-9-]+:off to put these settings back the way they were\."
    r"|Every theme setting lives in its plugin folder, not scattered in settings\.json\."
    r"|/tovar-themes-[a-z0-9-]+:on backs up your settings before it changes anything\."
    r"|Turning on another theme turns this one off\.)$"
)


def plugin_tips(display):
    return [
        f"Subagents get {display} names. Check the task list.",
        "Run /tovar-core:undo to put your settings back the way they were.",
        "customize keeps every set in its own folder, not scattered in settings.json.",
        "Applying a set backs up your settings before it changes anything.",
        "You can mix sets: spinner, tips, startup and agent names each take one.",
    ]


def normalize(theme):
    """Keep only the known keys. The 5 plugin tips always come first, fresh for this display name."""
    clean = {k: theme.get(k, "" if k in TEXT_KEYS else []) for k in KEYS}
    tips = clean["tips"] if isinstance(clean["tips"], list) else []
    facts = [t for t in tips if not (isinstance(t, str) and PLUGIN_TIP.match(t))]
    display = clean["display"] if isinstance(clean["display"], str) else ""
    clean["tips"] = plugin_tips(display) + facts
    return clean


def _key_problems(theme, key):
    if key in TEXT_KEYS:
        value = theme.get(key)
        return [] if isinstance(value, str) and value.strip() else [f"{key} is empty"]
    found = []
    value = theme.get(key)
    entries = value if isinstance(value, list) else []
    if key in COUNTS and len(entries) != COUNTS[key]:
        found.append(f"{key}: needs {COUNTS[key]}, has {len(entries)}")
    if key == "names" and len(entries) < MIN_NAMES:
        found.append(f"names: needs at least {MIN_NAMES}, has {len(entries)}")
    return found + entry_problems(key, entries, MAX_LEN[key])


def entry_problems(label, entries, longest):
    """What is wrong with the items of a list, whatever their number."""
    found = []
    text = [e for e in entries if isinstance(e, str) and e.strip()]
    if len(text) != len(entries):
        found.append(f"{label}: every item must be non-empty text")
    too_long = [e for e in text if len(e) > longest]
    if too_long:
        found.append(f"{label}: longer than {longest} characters: {', '.join(too_long[:3])}")
    repeated = sorted({e for e in text if text.count(e) > 1})
    if repeated:
        found.append(f"{label}: repeated: {', '.join(repeated)}")
    return found


def part_problems(theme, part):
    return [problem for key in PARTS[part] for problem in _key_problems(theme, key)]


def problems(theme):
    found = _key_problems(theme, "display")
    for part in PARTS:
        found += part_problems(theme, part)
    return found


def set_text(theme):
    """The set.json of a theme dict. The plugin tips are left out, reading adds them."""
    clean = normalize(theme)
    return dump_json({
        "format": formats.SET_FORMAT,
        "display": clean["display"],
        "spinner": clean["verbs"],
        "tips": {"label": clean["tipsLabel"],
                 "items": [t for t in clean["tips"] if not (isinstance(t, str) and PLUGIN_TIP.match(t))]},
        "startup": clean["announcements"],
        "agentNames": clean["names"],
    })


def _format_of(data):
    number = data.get("format") if isinstance(data, dict) else None
    return number if type(number) is int and number >= 1 else None


def _newer(path):
    return TovarError(f"{path} was made by a newer version, so nothing was changed. "
                      "First update all customize plugins.")


def read_set(path):
    data = files.read_json_file(path)
    number = _format_of(data)
    if number is None:
        raise TovarError(f"{path}: not a saved set.")
    if number > formats.SET_FORMAT:
        raise _newer(path)
    tips = claude_settings.as_dict(data.get("tips"))
    return normalize({
        "display": data.get("display", ""),
        "tipsLabel": tips.get("label", ""),
        "verbs": data.get("spinner", []),
        "announcements": data.get("startup", []),
        "tips": tips.get("items", []),
        "names": data.get("agentNames", []),
    })


def theme_from_settings(path):
    """Read a Claude settings file (or an old theme folder's settings.json) as a theme."""
    path = Path(path)
    settings = files.read_json_file(path)
    if not isinstance(settings, dict):
        raise TovarError(f"{path}: not a settings file.")
    override = claude_settings.as_dict(settings.get("spinnerTipsOverride"))
    tips = override.get("tips", [])
    if override.get("tipsFile"):
        tips_path = Path(override["tipsFile"])
        if not tips_path.is_absolute():
            tips_path = path.parent / tips_path
        loaded = files.read_json_file(tips_path)
        if isinstance(loaded, list):
            tips = loaded
    extras = claude_settings.as_dict(files.read_json_file(path.parent / "extras.json"))
    return {
        "display": extras.get("display", ""),
        "tipsLabel": override.get("label", ""),
        "verbs": claude_settings.as_dict(settings.get("spinnerVerbs")).get("verbs", []),
        "announcements": settings.get("companyAnnouncements", []),
        "tips": tips,
        "names": extras.get("names", []),
    }


def read_item(folder):
    """A saved item folder: a set, or an old theme folder."""
    folder = Path(folder)
    if (folder / SET_FILE).is_file():
        return read_set(folder / SET_FILE)
    return theme_from_settings(folder / "settings.json")


def read_source(source):
    """A set folder (old ones too), a set file, a settings file or a draft, as a set dict."""
    src = Path(source)
    if src.is_dir():
        src = src / SET_FILE if (src / SET_FILE).is_file() else src / "settings.json"
    if not src.is_file():
        raise TovarError(f"{src}: not found.")
    if src.name == SET_FILE:
        return read_set(src)
    if src.name == "settings.json" or src.name.endswith(".settings.json"):
        return theme_from_settings(src)
    data = files.read_json_file(src)
    if isinstance(data, dict) and "format" in data and "spinner" in data:
        return read_set(src)
    if not isinstance(data, dict) or "verbs" not in data:
        raise TovarError(f"{src}: not a settings file, a set file, a set folder or a set draft.")
    return {k: data.get(k, "" if k in TEXT_KEYS else []) for k in KEYS}


class SetArea(items.Area):
    """Yours are in <home>/sets and in the old data folder, a set hiding an old folder of its name."""

    def root(self, source):
        return (paths.home() if source == "yours" else paths.examples_dir()) / "sets"

    def old_root(self):
        return paths.data_dir() / "themes"

    def your_folders(self, name):
        """Every folder of yours that holds this name, the one in use first."""
        places = ((self.root("yours") / name, SET_FILE), (self.old_root() / name, "settings.json"))
        return [folder for folder, marker in places if (folder / marker).is_file()]

    def entries(self):
        found = {n: items.Entry(n, "example", self.path_for("example", n)) for n in self._names("example")}
        old = self.old_root()
        if old.is_dir():
            found.update({p.name: items.Entry(p.name, "yours", p) for p in old.iterdir()
                          if (p / "settings.json").is_file()})
        found.update({n: items.Entry(n, "yours", self.path_for("yours", n)) for n in self._names("yours")})
        return [found[n] for n in sorted(found)]

    def check_new_name(self, name):
        if not items.NAME.match(name):
            raise TovarError(f"'{name}' is not a valid name. Use lowercase letters, digits and hyphens.")
        # An empty folder, left by a restore, does not take the name.
        for folder in (self.path_for("yours", name), self.old_root() / name):
            if folder.is_dir() and any(folder.iterdir()):
                raise TovarError(f"You already have an item named '{name}' in {self.key}.")


SETS = SetArea("sets", folder=True, marker=SET_FILE, command="set")


def load_draft(args):
    if args.file and args.from_:
        raise TovarError("Use --file or --from, not both.")
    if args.from_:
        return read_item(SETS.resolve(args.from_).path)
    if args.file:
        return read_source(args.file)
    raise TovarError("Give a draft with --file <path>, or copy one with --from <name>.")


def checked(theme):
    theme = normalize(theme)
    bad = problems(theme)
    if bad:
        raise TovarError("The set has problems, so nothing was saved:\n"
                         + "\n".join(f"  - {b}" for b in bad))
    return theme


def create(name, args):
    SETS.check_new_name(name)
    saved = checked(load_draft(args))
    change = Change(SETS.path_for("yours", name) / SET_FILE, set_text(saved), backup=False)
    stamp, lines = files.apply_changes([change], args.dry_run)
    return items.write_result(f"Saved set '{name}'.", stamp, lines, args.dry_run)


def _area(part):
    """The command line word of a part."""
    return "agent-names" if part == "agentNames" else part


def update(name, args, users):
    entry = SETS.require_yours(name)
    if args.from_:
        raise TovarError("update takes --file only.")
    target = SETS.path_for("yours", name) / SET_FILE
    if target.is_file():
        number = _format_of(files.read_json_file(target))
        if number is not None and number > formats.SET_FORMAT:
            raise _newer(target)
    saved = checked(load_draft(args))
    old = entry.path if entry.path.parent == SETS.old_root() else None
    changes = [Change(target, set_text(saved))]
    if old:
        changes += [Change(old / file, None) for file in OLD_FILES]
    stamp, lines = files.apply_changes(changes, args.dry_run)
    if old and not args.dry_run and not any(old.iterdir()):
        old.rmdir()
    message = f"Updated set '{name}'."
    if users(name):
        part = _area(users(name)[0])
        message += f" It is in use: use it again to see the changes, for example: tovar.py {part} use {name}"
    return items.write_result(message, stamp, lines, args.dry_run)


def delete(name, dry_run, users):
    master.for_writing()  # a newer master may point at this set in a way this version cannot read
    parts = users(name)
    if parts:
        raise TovarError(f"'{name}' is in use ({', '.join(parts)}), so turn it off first or give the part "
                         f"another set: tovar.py {_area(parts[0])} off")
    SETS.require_yours(name)
    folders = SETS.your_folders(name)  # all of them, so a hidden old folder does not come back
    changes = [Change(p, None) for folder in folders for p in sorted(folder.rglob("*")) if p.is_file()]
    stamp, lines = files.apply_changes(changes, dry_run)
    if not dry_run:
        for folder in folders:
            shutil.rmtree(folder, ignore_errors=True)
    return items.write_result(f"Deleted set '{name}'.", stamp, lines, dry_run)


def show(name):
    entry = SETS.resolve(name)
    saved = read_item(entry.path)
    lines = [f"{key}: {len(saved[key])}, for example: {', '.join(map(str, saved[key][:3]))}"
             for key in ("verbs", "announcements", "tips", "names")]
    return Result(f"{saved['display']} ({entry.source}), tips label: {saved['tipsLabel']}", lines, saved)


def check(names):
    targets = names or [e.name for e in SETS.entries()]
    lines, ok = [], True
    for name in targets:
        found = problems(read_item(SETS.resolve(name).path))
        if found:
            ok = False
            lines.append(f"{name}:")
            lines += [f"  - {p}" for p in found]
        else:
            lines.append(f"{name}: OK")
    return Result("Checked sets.", lines, ok=ok)


def read(source):
    saved = read_source(source)
    return Result(f"Read {source}.", [json.dumps(saved, ensure_ascii=False, indent=2)], saved)


def export(name, args):
    entry = SETS.resolve(name)
    if not args.to:
        raise TovarError("Give a target folder with --to <folder>.")
    target = Path(args.to)
    if target.exists() and any(target.iterdir()):
        raise TovarError(f"{target} is not empty.")
    change = Change(target / SET_FILE, set_text(read_item(entry.path)), backup=False)
    stamp, lines = files.apply_changes([change], args.dry_run)
    return items.write_result(f"Exported '{name}' to {target}.", stamp, lines, args.dry_run)


def run(args):
    """The actions on saved sets."""
    from . import parts  # parts reads sets, so it is imported when needed

    action, names = args.action, args.names
    if action == "list":
        used = parts.in_use()
        return items.list_result(SETS, lambda n: n in used)
    if action == "show":
        return show(items.one_name(action, names))
    if action == "check":
        return check(names)
    if action == "read":
        return read(items.one_name(action, names))
    if action == "create":
        return create(items.one_name(action, names), args)
    if action == "update":
        return update(items.one_name(action, names), args, parts.users)
    if action == "delete":
        return delete(items.one_name(action, names), args.dry_run, parts.users)
    if action == "export":
        return export(items.one_name(action, names), args)
    raise TovarError(items.unknown_action("set", action))
