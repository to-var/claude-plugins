"""Style area: output styles customize writes into the config folder, as customize-<name>.md.

Files named tovar-<name>.md, from earlier versions, are still read and are removed when replaced.
"""
from . import CustomizeError, claude_settings, drift, files, items, master, paths
from .files import Change, Keys, dump_json
from .result import Result

STYLES = items.Area("styles", folder=False, command="style")
PREFIX, OLD_PREFIX = "customize-", "tovar-"
OUTPUT_STYLE_KEY = "outputStyle"     # confirmed in the Task 1 notes


def parse_frontmatter(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            meta = {}
            for line in lines[1:end]:
                if ":" in line:
                    key, value = line.split(":", 1)
                    meta[key.strip()] = value.strip().strip("\"'")
            return meta, "\n".join(lines[end + 1:])
    return {}, text


def problems(text):
    meta, body = parse_frontmatter(text)
    found = [f"frontmatter {key} is missing" for key in ("name", "description") if not meta.get(key)]
    if not body.strip():
        found.append("the style has no instructions")
    return found


def target(name):
    return paths.styles_dir() / f"{PREFIX}{name}.md"


def old_target(name):
    return paths.styles_dir() / f"{OLD_PREFIX}{name}.md"


def active():
    """(name, file) of the active style: the managed file whose frontmatter name is the current
    outputStyle, or (None, None)."""
    current = claude_settings.load().get(OUTPUT_STYLE_KEY)
    if isinstance(current, str) and paths.styles_dir().is_dir():
        for prefix in (PREFIX, OLD_PREFIX):
            for path in sorted(paths.styles_dir().glob(f"{prefix}*.md")):
                if parse_frontmatter(files.read_text(path) or "")[0].get("name") == current:
                    return path.stem[len(prefix):], path
    return None, None


def active_name():
    return active()[0]


def real(name, settings):
    """[the outputStyle setting, the text of the style file] as they are now."""
    return [settings.get(OUTPUT_STYLE_KEY), files.read_text(target(name))]


def drifted(section, settings):
    name = section.get("name")
    return isinstance(name, str) and drift.changed(section, real(name, settings))


def status():
    """(active style name or None, True when the files no longer hold what was written)."""
    data = master.load()
    settings = claude_settings.load()
    return active_name(), data is not None and drifted(data["style"], settings)


def _changes(deletes, writes, settings, new_settings, stored, section):
    """The changes of one style command: files, settings.json and the master."""
    changes = [Change(path, None) for path in deletes if path.is_file()] + writes
    if new_settings != settings:
        changes.append(Change(paths.settings_path(), dump_json(new_settings),
                              slices=(Keys((OUTPUT_STYLE_KEY,)),)))
    if section != stored["style"]:
        changes.append(Change(master.path(), master.text({**stored, "style": section}),
                              slices=(Keys(("style",)),)))
    return changes


def _report(stored, settings, after, dry_run):
    section = stored["style"]
    if not drifted(section, settings):
        return []
    now = real(section["name"], settings)
    keys = (OUTPUT_STYLE_KEY, "style file")
    return drift.report("style", dict(zip(keys, now)), dict(zip(keys, after)), dry_run)


def read_draft(args):
    if args.file and args.from_:
        raise CustomizeError("Use --file or --from, not both.")
    if args.from_:
        return files.read_text(STYLES.resolve(args.from_).path)
    if args.file:
        text = files.read_text(args.file)
        if text is None:
            raise CustomizeError(f"{args.file}: not found.")
        return text
    raise CustomizeError("Give a draft with --file <path>, or copy one with --from <name>.")


def checked(text):
    bad = problems(text)
    if bad:
        raise CustomizeError("The style has problems, so nothing was saved:\n"
                         + "\n".join(f"  - {b}" for b in bad))
    return text


def create(name, args):
    STYLES.check_new_name(name)
    text = checked(read_draft(args))
    stamp, lines = files.apply_changes([Change(STYLES.path_for("yours", name), text, backup=False)], args.dry_run)
    return items.write_result(f"Saved style '{name}'.", stamp, lines, args.dry_run)


def update(name, args):
    entry = STYLES.require_yours(name)
    if args.from_:
        raise CustomizeError("update takes --file only.")
    text = checked(read_draft(args))
    stamp, lines = files.apply_changes([Change(entry.path, text)], args.dry_run)
    message = f"Updated style '{name}'."
    if active_name() == name:
        message += " It is active: run apply again to use the changes."
    return items.write_result(message, stamp, lines, args.dry_run)


def delete(name, dry_run):
    if active_name() == name:
        raise CustomizeError(f"'{name}' is the active style, so turn it off first: {items.command('style')} off")
    stamp, lines = STYLES.delete(name, dry_run)
    return items.write_result(f"Deleted style '{name}'.", stamp, lines, dry_run)


def show(name):
    entry = STYLES.resolve(name)
    text = files.read_text(entry.path)
    meta, _ = parse_frontmatter(text)
    return Result(f"{meta.get('name', name)} ({entry.source}): {meta.get('description', '')}",
                  text.splitlines(), text)


def check(names):
    targets = names or [e.name for e in STYLES.entries()]
    lines, ok = [], True
    for name in targets:
        found = problems(files.read_text(STYLES.resolve(name).path))
        if found:
            ok = False
            lines.append(f"{name}:")
            lines += [f"  - {p}" for p in found]
        else:
            lines.append(f"{name}: OK")
    return Result("Checked styles.", lines, ok=ok)


def apply(name, dry_run):
    with files.writing(dry_run):
        entry = STYLES.resolve(name)
        text = files.read_text(entry.path)
        bad = problems(text)
        if bad:
            raise CustomizeError(f"'{name}' has problems, so nothing was changed:\n"
                             + "\n".join(f"  - {b}" for b in bad))
        setting = parse_frontmatter(text)[0]["name"]
        settings = claude_settings.load()
        stored = master.for_writing()
        new_settings = {**settings, OUTPUT_STYLE_KEY: setting}
        stale = {active()[1], old_target(name)}
        if isinstance(stored["style"].get("name"), str):
            stale.add(target(stored["style"]["name"]))
        stale = sorted(p for p in stale if p and p != target(name))
        section = {**stored["style"], "name": name, "written": drift.mark([setting, text])}
        report = _report(stored, settings, [setting, text], dry_run)
        changes = _changes(stale, [Change(target(name), text)], settings, new_settings, stored, section)
        stamp, lines = files.apply_changes_held(changes, dry_run)
    return items.write_result(f"Applied style '{name}'. Restart Claude Code to use it.", stamp,
                              report + lines, dry_run)


def off(dry_run):
    with files.writing(dry_run):
        name, path = active()
        stored = master.for_writing()
        chosen = stored["style"].get("name")
        if name is None and chosen is None:
            return Result("No style is active. Nothing changed.")
        settings = claude_settings.load()
        new_settings = dict(settings)
        message = ("Nothing changed in settings.json, the saved style is not selected there. "
                   "The saved style choice was removed.")
        stale = {path}
        if name is not None:
            new_settings.pop(OUTPUT_STYLE_KEY, None)
            message = "Off: the style was removed. Restart Claude Code."
        if isinstance(chosen, str):
            stale.add(target(chosen))
        section = {k: v for k, v in stored["style"].items() if k != "written"}
        section["name"] = None
        report = _report(stored, settings, [new_settings.get(OUTPUT_STYLE_KEY), None], dry_run)
        changes = _changes(sorted(p for p in stale if p), [], settings, new_settings, stored, section)
        stamp, lines = files.apply_changes_held(changes, dry_run)
    return items.write_result(message, stamp, report + lines, dry_run)


def run(args):
    action, names = args.action, args.names
    if action == "list":
        return items.list_result(STYLES, lambda n: n == active_name())
    if action == "show":
        return show(items.one_name(action, names))
    if action == "check":
        return check(names)
    if action == "create":
        return create(items.one_name(action, names), args)
    if action == "update":
        return update(items.one_name(action, names), args)
    if action == "delete":
        return delete(items.one_name(action, names), args.dry_run)
    if action == "apply":
        return apply(items.one_name(action, names), args.dry_run)
    if action == "off":
        return off(args.dry_run)
    raise CustomizeError(items.unknown_action("style", action))
