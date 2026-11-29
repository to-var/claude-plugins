"""The four parts of the wording Claude Code shows: spinner, tips, startup and agent names.

A part shows its custom content when it has some, else its set. With neither it is off. The master
keeps the choice, and this writes only these:
  settings.json            spinnerVerbs, spinnerTipsOverride, companyAnnouncements
  <home>/active            tips.json and agent-names.json

Extra keys of a master section:
  before   your own value of the settings key, taken when the part was turned on: {"value": ...},
           or null when there was none. Turning the part off puts it back.
  written  the mark of what was written last, to tell an edit made outside customize.
  legacy   the active folder of a set applied by an earlier version, which the part still shows.
           null: the part was turned off while settings.json still names that folder.
"""
import copy
import json
from pathlib import Path

from . import CustomizeError, claude_settings, custom, drift, files, items, master, paths, sets
from .files import Change, Keys, dump_json
from .result import Result

PARTS = ("spinner", "tips", "startup", "agentNames")
AREAS = {"spinner": "spinner", "tips": "tips", "startup": "startup", "agent-names": "agentNames"}
LABELS = {"spinner": "spinner", "tips": "tips", "startup": "startup", "agentNames": "agent names"}
SETTING = {"spinner": "spinnerVerbs", "tips": "spinnerTipsOverride", "startup": "companyAnnouncements"}
SET_KEY = {"spinner": "verbs", "startup": "announcements", "agentNames": "names"}
DEFAULT_LABEL = "Tip"
DEFAULT_DISPLAY = "custom"
RESTART = " Restart Claude Code to see it."


def tips_path():
    return paths.active_dir() / "tips.json"


def names_path():
    return paths.active_dir() / "agent-names.json"


FILES = {"tips": tips_path, "agentNames": names_path}


def is_on(section):
    return section.get("set") is not None or section.get("custom") is not None


def old_folder(settings):
    """The active folder of a set applied by an earlier version, named by the tips file, or None."""
    tips_file = claude_settings.as_dict(settings.get("spinnerTipsOverride")).get("tipsFile")
    if not isinstance(tips_file, str):
        return None
    where = Path(tips_file)
    if (where.name != "tips.json" or where.parent.parent.name != "theme"
            or where.parent.parent.parent.name != "active"):
        return None
    return where.parent


def old_of(section, old):
    """The old active folder this part still shows, as text, or None."""
    if "legacy" in section:
        return section["legacy"]
    return str(old) if old else None


def in_use():
    """Set name -> the parts that point at it."""
    data = master.load() or master.defaults()
    old = old_folder(claude_settings.load())
    found = {}
    for part in PARTS:
        section = data[part]
        folder = None if is_on(section) else old_of(section, old)
        name = Path(folder).name if folder else section.get("set")
        if isinstance(name, str):
            found.setdefault(name, []).append(part)
    return found


def users(name):
    return in_use().get(name, [])


# ---------- what a part should hold ----------

def read_chosen(name):
    return sets.read_item(sets.SETS.resolve(name).path)


def checked_set(name, part):
    chosen = read_chosen(name)
    bad = sets.part_problems(chosen, part)
    if bad:
        raise CustomizeError(f"'{name}' has problems, so nothing was changed:\n"
                         + "\n".join(f"  - {b}" for b in bad))
    return chosen


def _text_of(name, key):
    """A text value of a set, or None when the set cannot be read or has none."""
    if name is None:
        return None
    try:
        value = read_chosen(name)[key]
    except CustomizeError:
        return None
    return value if isinstance(value, str) and value.strip() else None


def display_name(data):
    """The name in the plugin tips: the agent names set, else the tips set."""
    for part in ("agentNames", "tips"):
        found = _text_of(data[part].get("set"), "display")
        if found:
            return found
    return DEFAULT_DISPLAY


def render(part, data):
    """(settings value or None, active file content or None) of a part that is on."""
    section = data[part]
    content = section.get("custom")
    if part == "tips":
        if content is None:
            chosen = checked_set(section["set"], part)
            content = [t for t in chosen["tips"] if not sets.PLUGIN_TIP.match(t)]
        label = section.get("label") or _text_of(section.get("set"), "tipsLabel") or DEFAULT_LABEL
        return ({"tipsFile": str(tips_path()), "label": label},
                sets.plugin_tips(display_name(data)) + content)
    if content is None:
        content = checked_set(section["set"], part)[SET_KEY[part]]
    if part == "agentNames":
        return None, content
    return ({"mode": "replace", "verbs": content} if part == "spinner" else content), None


def _read_active(path):
    """An active file as JSON, as text when it is not JSON, or None when missing."""
    try:
        text = files.read_text(path)
        return None if text is None else json.loads(text)
    except UnicodeDecodeError:
        return path.read_bytes().hex()
    except json.JSONDecodeError:
        return text


def real(part, settings):
    """[settings value, active file content] of a part, as they are now."""
    return [settings.get(SETTING[part]) if part in SETTING else None,
            _read_active(FILES[part]()) if part in FILES else None]


def _shown(part, pair):
    value, content = pair
    shown = {}
    if part in SETTING:
        shown[SETTING[part]] = value
    if part in FILES:
        shown[FILES[part]().name] = content
    return shown


# ---------- writing ----------

def _turn_on(part, data, section, settings, new_settings, old):
    value, content = render(part, data)
    if part in SETTING:
        key = SETTING[part]
        if "before" not in section:
            ours = old is not None or (part == "tips" and claude_settings.as_dict(
                settings.get(key)).get("tipsFile") == str(tips_path()))
            section["before"] = None if ours or key not in settings else {"value": settings[key]}
        new_settings[key] = value
    return value, content


def _turn_off(part, section, new_settings):
    if part in SETTING:
        before = section.get("before")
        if isinstance(before, dict) and "value" in before:
            new_settings[SETTING[part]] = before["value"]
        else:
            new_settings.pop(SETTING[part], None)
    section.pop("before", None)
    section.pop("written", None)


def write(targets, edit, dry_run, done, nothing):
    """Edit the master sections of targets and write what follows from them, with one backup.

    edit(part, section) changes the choice and returns False when there is nothing to do.
    Everything is read and written under one lock.
    """
    with files.writing(dry_run):
        settings = claude_settings.load()
        stored = master.for_writing()
        data, new_settings = copy.deepcopy(stored), dict(settings)
        old = old_folder(settings)
        touched = []
        for part in targets:
            owned = is_on(stored[part]) or old_of(stored[part], old) is not None
            if edit(part, data[part]) is False or not (owned or is_on(data[part])):
                data[part] = copy.deepcopy(stored[part])
                continue
            touched.append(part)
        if not touched:
            return Result(nothing)
        # The plugin tips carry a set's display name, which the agent names decide first.
        if ("agentNames" in touched and "tips" not in targets and is_on(data["tips"])
                and display_name(stored) != display_name(data)):
            touched.append("tips")

        changes, report = [], []
        for part in touched:
            section = data[part]
            was_on = is_on(stored[part])
            mine = old_of(stored[part], old)
            value = content = None
            if is_on(section):
                value, content = _turn_on(part, data, section, settings, new_settings,
                                          None if was_on else mine)
                section["written"] = drift.mark([value, content])
                section.pop("legacy", None)
            else:
                _turn_off(part, section, new_settings)
                if old:
                    section["legacy"] = None
                else:
                    section.pop("legacy", None)
            now = real(part, settings)
            if was_on and drift.changed(stored[part], now):
                after = [new_settings.get(SETTING[part]) if part in SETTING else None, content]
                report += drift.report(LABELS[part], _shown(part, now), _shown(part, after), dry_run)
            if part in FILES:
                text = None if content is None else dump_json(content, indent=1)
                changes.append(Change(FILES[part](), text))

        # The other old parts must keep working once settings.json no longer names their folder.
        if old:
            for part in PARTS:
                if part not in touched and not is_on(data[part]):
                    data[part].setdefault("legacy", str(old))

        keys = tuple(k for k in SETTING.values()
                     if dump_json({k: settings[k]} if k in settings else {})
                     != dump_json({k: new_settings[k]} if k in new_settings else {}))
        if keys:
            changes.append(Change(paths.settings_path(), dump_json(new_settings), slices=(Keys(keys),)))
        sections = tuple(k for k in data if data[k] != stored.get(k))
        if sections:
            changes.append(Change(master.path(), master.text(data), slices=(Keys(sections),)))
        stamp, lines = files.apply_changes_held(changes, dry_run)
    return items.write_result(done, stamp, report + lines, dry_run)


def _choose(name):
    def edit(part, section):
        section.update(set=name, custom=None)
        if part == "tips":
            section["label"] = None
    return edit


def _clear_all(part, section):
    _choose(None)(part, section)


def use(part, name, dry_run):
    label = LABELS[part]
    return write((part,), _choose(name), dry_run, f"Set '{name}' is now used for {label}." + RESTART, "")


def set_custom(part, path, dry_run):
    content, tips_label = custom.read(part, LABELS[part], path)

    def edit(_, section):
        section["custom"] = content
        if part == "tips":
            section["label"] = tips_label

    return write((part,), edit, dry_run, f"Custom content is now used for {LABELS[part]}." + RESTART, "")


def clear(part, dry_run):
    def edit(_, section):
        if section.get("custom") is None and section.get("label") is None:
            return False
        section["custom"] = None
        if part == "tips":
            section["label"] = None

    return write((part,), edit, dry_run, f"Dropped the custom content of {LABELS[part]}." + RESTART,
                 f"There is no custom content for {LABELS[part]}. Nothing changed.")


def off(part, dry_run):
    return write((part,), _clear_all, dry_run, f"Off: {LABELS[part]} was turned off. Restart Claude Code.",
                 f"Customize has nothing on for {LABELS[part]}. Nothing changed.")


def apply_all(name, dry_run):
    bad = sets.problems(read_chosen(name))
    if bad:
        raise CustomizeError(f"'{name}' has problems, so nothing was changed:\n"
                         + "\n".join(f"  - {b}" for b in bad))
    return write(PARTS, _choose(name), dry_run, f"Applied set '{name}' to all four parts." + RESTART, "")


def all_off(dry_run):
    return write(PARTS, _clear_all, dry_run, "Off: all four parts were turned off. Restart Claude Code.",
                 "Customize has no set on. Nothing changed.")


# ---------- reading ----------

def texts(value):
    return [v for v in value if isinstance(v, str) and v.strip()] if isinstance(value, list) else []


def active_names():
    """The agent names in use, as {"set", "names"}. It needs no data folder, so a mod can call it."""
    section = master.for_writing()["agentNames"]
    name, path = None, None
    if is_on(section):
        path = names_path()
        if section.get("custom") is None:
            name = section.get("set")
    else:
        folder = old_of(section, None if "legacy" in section else old_folder(claude_settings.load()))
        if folder:
            name, path = Path(folder).name, Path(folder) / "names.json"
    names = texts(files.read_json_file(path)) if path else []
    if not names:
        raise CustomizeError("No agent names are active.")
    return {"set": name, "names": names}


def status():
    """(part -> {set, custom, changed} or None when unreadable, report lines)."""
    data = master.load()
    settings = claude_settings.load()
    old = old_folder(settings)
    found, lines = {}, []
    for part in PARTS:
        if data is None:
            found[part] = None
            lines.append(f"{LABELS[part]}: unknown, a newer version wrote {master.path()}")
            continue
        section = data[part]
        info = {"set": section.get("set"), "custom": section.get("custom") is not None, "changed": False}
        note = ""
        if is_on(section):
            info["changed"] = drift.changed(section, real(part, settings))
        else:
            folder = old_of(section, old)
            if folder:
                info["set"], note = Path(folder).name, " (applied by an earlier version)"
        shown = "custom" if info["custom"] else info["set"] or "none"
        if info["changed"]:
            note += f" ({drift.NOTE})"
        found[part] = info
        lines.append(f"{LABELS[part]}: {shown}{note}")
    return found, lines


def run(args):
    """spinner, tips, startup, agent-names and all."""
    area, action, names = args.area, args.action, args.names
    if action not in items.ACTIONS[area]:
        raise CustomizeError(items.unknown_action(area, action))
    if area == "all":
        if action == "apply":
            return apply_all(items.one_name(action, names), args.dry_run)
        return all_off(args.dry_run)
    part = AREAS[area]
    if action == "use":
        return use(part, items.one_name(action, names), args.dry_run)
    if action == "custom":
        return set_custom(part, args.file, args.dry_run)
    if action == "clear":
        return clear(part, args.dry_run)
    if action == "off":
        return off(part, args.dry_run)
    data = active_names()
    return Result(f"Active agent names: {data['set'] or 'custom'}.", [], data)
