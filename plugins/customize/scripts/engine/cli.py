"""Command line for the customize engine."""
import argparse
import json
import sys

from . import CustomizeError, drift, files, items, memory, migrate, parts, paths, sets, style
from .result import Result

RESTORE_WARNING = ("Restore replaces the whole file(s) below, so edits made to them after the backup "
                   "are undone too.")
# For a backup that also holds slices, so only some of its files are replaced.
MIXED_WARNING = ("Restore replaces each of these as a whole file, so edits made to them after the backup "
                 "are undone too: ")

RUNNERS = {"set": sets.run, **dict.fromkeys((*parts.AREAS, "all"), parts.run),
           "style": style.run, "memory": memory.run}
AREAS = (*RUNNERS, "status", "restore")


def build_parser(areas=AREAS):
    p = argparse.ArgumentParser(
        prog=items.script(areas[0]),  # each plugin's allow-list starts with an area of its own
        description=f"customize: the only writer of your customize files. Areas: {', '.join(areas)}.")
    p.add_argument("area", choices=list(areas))
    p.add_argument("action", nargs="?")
    p.add_argument("names", nargs="*")
    p.add_argument("--file", help="draft file, set folder, settings file or custom content")
    p.add_argument("--from", dest="from_", help="copy an existing item")
    p.add_argument("--to", help="target folder for export")
    p.add_argument("--dry-run", action="store_true", help="show the change, write nothing")
    p.add_argument("--json", action="store_true", help="print machine readable output")
    return p


def status():
    found, lines = parts.status()
    style_name, style_changed = style.status()
    snippets, memory_changed = memory.enabled(), memory.drifted()
    changed = [part for part, info in found.items() if info and info["changed"]]
    changed += [area for area, moved in (("style", style_changed), ("memory", memory_changed)) if moved]

    def note(area):
        return f" ({drift.NOTE})" if area in changed else ""

    lines += [
        f"style: {style_name or 'none'}{note('style')}",
        f"memory: {', '.join(snippets) or 'none'}{note('memory')}",
        f"customize folder: {paths.home()}",
        f"config folder: {paths.config_dir()}",
    ]
    waiting = migrate.skipped()
    lines += [f"not moved yet: {e['item']}: {e['why']}" for e in waiting]
    return Result("customize status.", lines, {**found, "style": style_name, "memory": snippets,
                                           "changed": changed, "skipped": waiting})


def restore_command(args):
    if not args.action:
        backups = files.list_backups()
        newer = "made by a newer version, update all customize plugins"
        lines = [f"{b['name']}: {newer if b.get('newer') else ', '.join(b['files'])}"
                 for b in backups] or ["(no backups yet)"]
        return Result("Backups, newest first. Restore one with: customize.py restore <name>", lines, backups)
    whole, sliced = files.restore_scope(args.action)
    stamp, lines = files.restore(args.action, args.dry_run)
    if whole:
        lines = [MIXED_WARNING + ", ".join(whole) if sliced else RESTORE_WARNING] + lines
    return items.write_result(f"Restored backup {args.action}.", stamp, lines, args.dry_run)


def dispatch(args):
    if args.area == "status":
        return status()
    if args.area == "restore":
        return restore_command(args)
    if not args.action:
        raise CustomizeError(f"Say what to do with {args.area}. Use one of: {', '.join(items.ACTIONS[args.area])}.")
    return RUNNERS[args.area](args)


def emit(result, as_json):
    if as_json:
        print(json.dumps({"message": result.message, "lines": result.lines, "data": result.data,
                          "ok": result.ok}, ensure_ascii=False, indent=2))
        return
    if result.message:
        print(result.message)
    for line in result.lines:
        print(line)


def main(argv=None, areas=AREAS):
    """Run one command. areas is the allow-list of the plugin that calls: others are refused."""
    args = build_parser(areas).parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    try:
        for line in migrate.ensure_migrated():
            print(f"customize: {line}", file=sys.stderr)  # stdout stays clean for --json
        result = dispatch(args)
    except (CustomizeError, OSError) as e:
        print(f"customize: {e}", file=sys.stderr)
        return 1
    emit(result, args.json)
    return 0 if result.ok else 1
