"""Theme area: applying a saved set to settings.json, turning it off and reading the active one."""
from pathlib import Path

from . import TovarError, claude_settings, files, items, paths, sets, state
from .files import Change, dump_json
from .result import Result

SETTINGS_KEYS = ("spinnerVerbs", "companyAnnouncements", "spinnerTipsOverride")


def active_root():
    return paths.data_dir() / "active" / "theme"


def active_name():
    """The active theme, read from the real settings file: the tips file path names it.

    A restore or a hand edit changes the settings file, so this never trusts state.json.
    """
    tips_file = claude_settings.as_dict(claude_settings.load().get("spinnerTipsOverride")).get("tipsFile")
    if not isinstance(tips_file, str):
        return None
    where = Path(tips_file)
    if where.name == "tips.json" and where.parent.parent == active_root():
        return where.parent.name
    return None


def texts(value):
    return [v for v in value if isinstance(v, str) and v.strip()] if isinstance(value, list) else []


def active_snapshot():
    """The active theme, read from settings.json and the active folder its tips file names.

    It needs no data folder, so a mod can call it. Anything not from a tovar active folder counts as none.
    """
    settings = claude_settings.load()
    tips_file = claude_settings.as_dict(settings.get("spinnerTipsOverride")).get("tipsFile")
    where = Path(tips_file) if isinstance(tips_file, str) else None
    if (where is None or where.name != "tips.json"
            or where.parent.parent.name != "theme" or where.parent.parent.parent.name != "active"):
        raise TovarError("No tovar theme is active.")
    label = claude_settings.as_dict(settings.get("spinnerTipsOverride")).get("label")
    return {
        "name": where.parent.name,
        "label": label if isinstance(label, str) else "",
        "verbs": texts(claude_settings.as_dict(settings.get("spinnerVerbs")).get("verbs")),
        "announcements": texts(settings.get("companyAnnouncements")),
        "names": texts(files.read_json_file(where.parent / "names.json")),
    }


def apply(name, dry_run):
    entry = sets.SETS.resolve(name)
    chosen = sets.read_item(entry.path)
    bad = sets.problems(chosen)
    if bad:
        raise TovarError(f"'{name}' has problems, so nothing was changed:\n"
                         + "\n".join(f"  - {b}" for b in bad))
    folder = active_root() / name
    tips_file = folder / "tips.json"
    settings = claude_settings.load()
    settings["spinnerVerbs"] = {"mode": "replace", "verbs": chosen["verbs"]}
    settings["companyAnnouncements"] = chosen["announcements"]
    settings["spinnerTipsOverride"] = {"tipsFile": str(tips_file), "label": chosen["tipsLabel"]}
    changes = [
        Change(tips_file, dump_json(chosen["tips"], indent=1), backup=False),
        Change(folder / "names.json", dump_json(chosen["names"], indent=1), backup=False),
        Change(paths.settings_path(), dump_json(settings)),
    ]
    stamp, lines = files.apply_changes(changes, dry_run)
    if not dry_run:
        st = state.load()
        st["theme"] = name
        state.save(st)
    return items.write_result(f"Applied theme '{name}'. Restart Claude Code to see it.", stamp, lines, dry_run)


def off(dry_run):
    name = active_name()
    if name is None:
        return Result("No tovar theme is active. Nothing changed.")
    settings = claude_settings.load()
    for key in SETTINGS_KEYS:
        settings.pop(key, None)
    folder = active_root() / name
    changes = [
        Change(paths.settings_path(), dump_json(settings)),
        Change(folder / "tips.json", None, backup=False),
        Change(folder / "names.json", None, backup=False),
    ]
    stamp, lines = files.apply_changes(changes, dry_run)
    if not dry_run:
        st = state.load()
        st["theme"] = None
        state.save(st)
    return items.write_result("Off: the tovar theme was removed. Restart Claude Code.", stamp, lines, dry_run)


def run(args):
    action = args.action
    if action == "apply":
        return apply(items.one_name(action, args.names), args.dry_run)
    if action == "off":
        return off(args.dry_run)
    if action == "active":
        data = active_snapshot()
        return Result(f"Active tovar theme: {data['name']}.", [], data)
    return sets.run(args, active_name)
