"""Safe file writes: backups, atomic swaps, dry runs and restore.

A backup is a folder in <home>/backups with a manifest.json: {"format": 1, "entries": [...]}.
Each entry is a slice of one file, holding what was there before the change:
  file   the whole file, copied beside the manifest ("saved" is null when it did not exist)
  keys   some top level keys of a JSON object (a key is null when it was absent)
  block  one marked block of text ("block" is null when it was absent). "also" lists other marker
         pairs the same block may be under, for example the ones earlier versions wrote
Restore puts the slices back as saved and leaves everything outside them alone.
Backups of earlier versions (no format number, whole files) are copied to backups/legacy by the
move, and are still listed and restored.
"""
import difflib
import json
import os
import re
import shutil
import tempfile
import time
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

from . import CustomizeError, formats, lock, paths

STAMP = re.compile(r"(\d{8}-\d{6})(?:-(\d+))?")


@dataclass(frozen=True)
class Keys:
    """The slice of a JSON file made of these top level keys."""
    names: tuple


@dataclass(frozen=True)
class Block:
    """The slice of a text file from the start marker to the end marker, both included."""
    start: str
    end: str
    also: tuple = ()        # other (start, end) pairs this block may be under, never two at once


@dataclass
class Change:
    path: Path
    text: "str | None"      # None deletes the file
    backup: bool = True     # save the old file (and note new ones) so restore can undo
    slices: tuple = ()      # the Keys and Block parts this change owns; none means the whole file


def read_text(path):
    path = Path(path)
    if not path.is_file():
        return None
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def read_json_file(path):
    text = read_text(path)
    if text is None:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise CustomizeError(f"{path} is not valid JSON, so nothing was changed.\n  {e}")


def dump_json(data, indent=2):
    return json.dumps(data, ensure_ascii=False, indent=indent) + "\n"


def atomic_write(path, text):
    # Write a temp file beside the real one, then swap it in, so a crash never leaves
    # a half-written file. Resolve first to keep a symlink intact.
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target = target.resolve()
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        if target.exists():
            shutil.copymode(target, tmp)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def backup_roots():
    """(folder, tag) for each place with backups, new ones first. The tag tells equal names apart."""
    new = paths.home() / "backups"
    return ((new, ""), (new / "legacy", "~legacy"))


def _age(name):
    """Sort key of a backup name: its time, then its number within that second."""
    found = STAMP.fullmatch(name.split("~")[0])
    return (found[1], int(found[2] or 1)) if found else ("", 0)


def new_backup_dir():
    """A new folder, numbered after every backup of this second, legacy ones included."""
    stamp = time.strftime("%Y%m%d-%H%M%S")
    used = [_age(folder.name)[1] for root, _ in backup_roots() if root.is_dir()
            for folder in root.iterdir() if _age(folder.name)[0] == stamp]
    folder = backup_roots()[0][0] / (f"{stamp}-{max(used) + 1}" if used else stamp)
    folder.mkdir(parents=True)
    return folder


def diff_lines(path, before, after, limit=80):
    diff = list(difflib.unified_diff(
        (before or "").splitlines(), (after or "").splitlines(),
        fromfile=f"{path} (now)", tofile=f"{path} (after)" if after is not None else "(deleted)",
        lineterm="",
    ))
    if limit and len(diff) > limit:
        diff = diff[:limit] + [f"... {len(diff) - limit} more lines"]
    return diff


def _json_object(text, path):
    if text is None or not text.strip():
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise CustomizeError(f"{path} is not valid JSON, so nothing was changed.\n  {e}")
    if not isinstance(data, dict):
        raise CustomizeError(f"{path} is not a JSON object, so nothing was changed.")
    return data


def _span(text, start, end, path):
    """Where the marked block is, as (from, to), or None. Broken markers stop the command."""
    starts, ends = text.count(start), text.count(end)
    if not starts and not ends:
        return None
    first, last = text.find(start), text.find(end)
    if starts != 1 or ends != 1 or last < first + len(start):
        raise CustomizeError(f"{path} has a broken block (a missing, repeated or misordered {start} or {end} "
                         "marker), so nothing was changed.")
    return first, last + len(end)


def _find(text, pairs, path):
    """Where the one block is under any of these marker pairs, or None. Two blocks stop the command."""
    found = [span for span in (_span(text, start, end, path) for start, end in pairs) if span]
    if len(found) > 1:
        raise CustomizeError(f"{path} has a broken block (two blocks, only one may be there), "
                         "so nothing was changed.")
    return found[0] if found else None


def _record(piece, path, before):
    """The manifest entry for one slice of a file, as it is before the change."""
    entry = {"type": "keys" if isinstance(piece, Keys) else "block", "path": os.path.abspath(path),
             "existed": before is not None,
             "blank": before if before is not None and not before.strip() else None}
    if isinstance(piece, Keys):
        data = _json_object(before, path)
        entry["keys"] = {n: {"value": data[n]} if n in data else None for n in piece.names}
    else:
        span = _find(before or "", ((piece.start, piece.end), *piece.also), path)
        entry.update(start=piece.start, end=piece.end,
                     block=before[span[0]:span[1]] if span else None)
        if piece.also:
            entry["also"] = [list(pair) for pair in piece.also]
    return entry


def writing(dry_run=False):
    """Hold the lock around reading files and writing them back. A dry run writes nothing, so it
    does not wait. The lock is not reentrant: inside, write with apply_changes_held."""
    return nullcontext() if dry_run else lock.locked()


def apply_changes(changes, dry_run=False, full_diff=False):
    """Write every change under the lock. Returns (backup name or None, report lines)."""
    with writing(dry_run):
        return apply_changes_held(changes, dry_run, full_diff)


def apply_changes_held(changes, dry_run=False, full_diff=False):
    """apply_changes for a caller that already holds writing()."""
    todo = []
    for change in changes:
        before = read_text(change.path)
        if before != change.text:
            todo.append((change, before))

    if dry_run:
        lines = []
        for change, before in todo:
            lines += diff_lines(change.path, before, change.text, limit=None if full_diff else 80)
        return None, lines

    # Read every slice first, so a broken file stops the command before anything is written.
    kept = [(change, before, [_record(piece, change.path, before) for piece in change.slices])
            for change, before in todo if change.backup]
    folder = None
    if kept:
        folder, entries, copies = new_backup_dir(), [], 0
        for change, before, sliced in kept:
            if sliced:
                entries += sliced
                continue
            name = None
            if before is not None:
                copies += 1
                name = f"{copies}-{Path(change.path).name}"
                shutil.copyfile(change.path, folder / name)
            entries.append({"type": "file", "path": os.path.abspath(change.path), "saved": name})
        atomic_write(folder / "manifest.json",
                     dump_json({"format": formats.BACKUP_FORMAT, "entries": entries}))

    lines = []
    for change, _ in todo:
        if change.text is None:
            Path(change.path).unlink(missing_ok=True)
            lines.append(f"Deleted {change.path}")
        else:
            atomic_write(change.path, change.text)
            lines.append(f"Wrote {change.path}")
    return (folder.name if folder else None), lines


def _folders():
    """Listed name -> folder of every backup. A name already in use gets its place's tag."""
    found = {}
    for root, tag in backup_roots():
        if not root.is_dir():
            continue
        for folder in sorted(root.iterdir()):
            if (folder / "manifest.json").is_file():
                found[folder.name + tag if folder.name in found else folder.name] = folder
    return found


def _newer(manifest):
    number = manifest.get("format") if isinstance(manifest, dict) else None
    return type(number) is int and number > formats.BACKUP_FORMAT


def _saved_name(name):
    """A plain file name inside the backup folder, never the manifest."""
    return (isinstance(name, str) and name not in ("", ".", "..") and Path(name).name == name
            and name.lower() != "manifest.json")


def _valid_entry(entry):
    if not isinstance(entry, dict):
        return False
    path = entry.get("path")
    if not isinstance(path, str) or not Path(path).is_absolute() or ".." in Path(path).parts:
        return False
    kind = entry.get("type")
    if kind == "file":
        return "saved" in entry and (entry["saved"] is None or _saved_name(entry["saved"]))
    blank = entry.get("blank")
    if not isinstance(entry.get("existed"), bool) or "blank" not in entry or not (
            blank is None or isinstance(blank, str) and not blank.strip()):
        return False
    if kind == "keys":
        keys = entry.get("keys")
        return isinstance(keys, dict) and all(
            v is None or isinstance(v, dict) and set(v) == {"value"} for v in keys.values())
    if kind == "block":
        also = entry.get("also", [])
        if not isinstance(also, list) or not all(isinstance(p, list) and len(p) == 2 for p in also):
            return False
        pairs = [(entry.get("start"), entry.get("end")), *also]
        if not all(isinstance(a, str) and a and isinstance(b, str) and b and a != b
                   for a, b in pairs) or "block" not in entry:
            return False
        block = entry["block"]
        return block is None or isinstance(block, str) and any(
            block.startswith(a) and block.endswith(b) and block.count(a) == 1 and block.count(b) == 1
            for a, b in pairs)
    return False


def _entries(folder, manifest):
    """The checked entries of a manifest. An old manifest becomes whole file entries."""
    broken = CustomizeError(f"{folder / 'manifest.json'} is not a valid backup, so nothing was changed.")
    if not isinstance(manifest, dict):
        raise broken
    if "format" not in manifest:
        saved, created = manifest.get("files"), manifest.get("created")
        if not (isinstance(saved, dict) and isinstance(created, list)
                and all(_saved_name(name) for name in saved)
                and all(isinstance(p, str) and p for p in [*saved.values(), *created])):
            raise broken
        return ([{"type": "file", "path": path, "saved": name} for name, path in saved.items()]
                + [{"type": "file", "path": path, "saved": None} for path in created])
    if _newer(manifest):
        raise CustomizeError(f"{folder.name} was made by a newer version, so nothing was changed. "
                         "First update all customize plugins.")
    number, entries = manifest["format"], manifest.get("entries")
    if (type(number) is not int or number < 1 or not isinstance(entries, list)
            or not all(_valid_entry(e) for e in entries)):
        raise broken
    return entries


def check_backup(folder):
    """A CustomizeError when the folder is not a backup that can be listed."""
    manifest = read_json_file(Path(folder) / "manifest.json")
    if manifest is None:
        raise CustomizeError(f"{folder} has no manifest.json")
    _entries(Path(folder), manifest)


def list_backups():
    """Every backup, newest first."""
    folders = _folders()
    found = []
    for name in sorted(folders, key=_age, reverse=True):  # equal times keep the order of the places
        manifest = read_json_file(folders[name] / "manifest.json")
        if not manifest:
            continue
        if _newer(manifest):
            found.append({"name": name, "files": [], "newer": True})
        else:
            paths_in_it = [e["path"] for e in _entries(folders[name], manifest)]
            found.append({"name": name, "files": list(dict.fromkeys(paths_in_it))})
    return found


def _load(name):
    """(folder, checked entries) of the backup with this listed name."""
    if name in ("", ".", "..") or Path(name).name != name:
        raise CustomizeError(f"'{name}' is not a backup name.")
    folder = _folders().get(name)
    manifest = read_json_file(folder / "manifest.json") if folder else None
    if manifest is None:
        raise CustomizeError(f"No backup named '{name}'. Run: customize.py restore")
    return folder, _entries(folder, manifest)


def restore_scope(name):
    """(files the backup replaces whole, whether it also holds slices of other files)."""
    _, entries = _load(name)
    whole = list(dict.fromkeys(e["path"] for e in entries if e["type"] == "file"))
    return whole, any(e["path"] not in whole for e in entries)


def _saved_text(folder, name):
    if name is None:
        return None
    saved = folder / name
    if saved.is_symlink() or not saved.is_file():
        raise CustomizeError(f"{saved} is missing from the backup, so nothing was changed.")
    return read_text(saved)


def _as_current(new, current):
    """new, with the line endings of the current text."""
    return new.replace("\n", "\r\n") if "\r\n" in (current or "") else new


def _put_keys(text, entry):
    """text with the saved keys put back, or None for no file."""
    data = _json_object(text, entry["path"])
    new = dict(data)
    for name, saved in entry["keys"].items():
        if saved is None:
            new.pop(name, None)
        else:
            new[name] = saved["value"]
    if not new and not entry["existed"]:
        return None
    if not new and entry["blank"] is not None:
        return entry["blank"]
    # Compared as JSON, because 1, 1.0 and true are equal in Python.
    if text is not None and json.dumps(new, sort_keys=True) == json.dumps(data, sort_keys=True):
        return text
    return _as_current(dump_json(new), text)


def _put_block(text, entry):
    """text with the saved block put back (or taken out), or None for no file."""
    current = text or ""
    pairs = ((entry["start"], entry["end"]), *entry.get("also", []))
    span = _find(current, pairs, entry["path"])
    block = entry["block"]
    nl = "\r\n" if "\r\n" in current else "\n"
    if block is not None:
        if span:
            return current[:span[0]] + block + current[span[1]:]
        if not current.strip():
            return block + _as_current("\n", block)
        return current.rstrip("\r\n") + nl * 2 + block + nl
    if not span:
        return text
    before, after = current[:span[0]].rstrip("\r\n"), current[span[1]:].lstrip("\r\n")
    rest = before + (nl * 2 if before and after else "") + after
    if rest.strip():
        return rest.rstrip("\r\n") + nl
    return (entry["blank"] or "") if entry["existed"] else None


def _keep_newer_master(entries):
    """Refuse a restore that would write over a master of a newer version."""
    from . import master  # master reads files, so it is imported when needed

    def same(path):
        return os.path.normcase(os.path.abspath(path))

    if any(same(e["path"]) == same(master.path()) for e in entries) and master.is_newer():
        raise CustomizeError(f"{master.path()} was written by a newer version, so nothing was changed. "
                         "First update all customize plugins.")


def restore(name, dry_run=False):
    """Put every slice of a backup back as saved, after backing up what is there now."""
    with writing(dry_run):
        folder, entries = _load(name)
        _keep_newer_master(entries)
        texts, slices, whole = {}, {}, set()
        for entry in entries:
            path = entry["path"]
            if path not in texts:
                texts[path], slices[path] = read_text(path), []
            if entry["type"] == "file":
                texts[path] = _saved_text(folder, entry["saved"])
                whole.add(path)
            elif entry["type"] == "keys":
                texts[path] = _put_keys(texts[path], entry)
                slices[path].append(Keys(tuple(entry["keys"])))
            else:
                texts[path] = _put_block(texts[path], entry)
                also = tuple(tuple(pair) for pair in entry.get("also", []))
                slices[path].append(Block(entry["start"], entry["end"], also))
        changes = [Change(Path(p), text, slices=() if p in whole else tuple(slices[p]))
                   for p, text in texts.items()]
        return apply_changes_held(changes, dry_run, full_diff=True)
