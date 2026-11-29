"""The one time move of what earlier versions saved into <config>/customize.

The old data folder is only read: its sets, styles, snippets and backups are copied, never over an
existing file. Then the master is built from the real files, and the files that still use the old
names are rewritten, all in one backup.

<home>/migrated.json is written last, so an interrupted move runs again from the start. It lists
  skipped  what could not be moved, each tried again by the next commands
  kept     old items not copied because yours of the same name differs
An item is an old file or folder ("themes/<name>") or a kind of rewrite ("parts", "style", "memory").
"""
import copy
import os
import shutil
from pathlib import Path

from . import CustomizeError, claude_settings, drift, files, lock, master, memory, parts, paths, sets, style
from .files import Block, Change, Keys, dump_json

AREAS = ("parts", "style", "memory")
MARKER_FORMAT = 1  # <home>/migrated.json
PROBLEMS = (CustomizeError, OSError, ValueError, TypeError)
WAIT = 60  # seconds to wait for another command that is moving the files


def marker_path():
    return paths.home() / "migrated.json"


def _record():
    """The marker as a dict. {} when it is missing or unreadable."""
    try:
        data = files.read_json_file(marker_path())
    except (CustomizeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _listed(record, key):
    found = record.get(key)
    return [e for e in found if isinstance(e, dict) and isinstance(e.get("item"), str)
            and isinstance(e.get("why"), str)] if isinstance(found, list) else []


def skipped():
    """What is still to be moved: [{"item", "why"}]."""
    return _listed(_record(), "skipped")


# ---------- copying the old items ----------

def _old_items():
    old = paths.old_data_dir()
    found = []
    for kind, pattern in (("themes", "*"), ("styles", "*.md"), ("memory", "*.md"), ("backups", "*")):
        for path in sorted((old / kind).glob(pattern)):
            if kind in ("styles", "memory") or (path.is_dir() and any(path.iterdir())):
                found.append(f"{kind}/{path.name}")
    return found


def _put_new(target, text):
    """Write a copy unless the name is taken. "copied", "same" or "kept"."""
    if target.exists():
        return "same" if files.read_text(target) == text else "kept"
    files.atomic_write(target, text)
    return "copied"


def _copy_set(source, name):
    # Earlier versions always wrote all three files, so a missing one means lost content.
    for file in sets.OLD_FILES:
        if files.read_json_file(source / file) is None:
            raise CustomizeError(f"{source / file} is missing")
    return _put_new(paths.home() / "sets" / name / sets.SET_FILE, sets.set_text(sets.read_item(source)))


def _copy_text(source, target):
    text = files.read_text(source)
    if text is None:
        raise CustomizeError(f"{source} is not a file")
    return _put_new(target, text)


def _copy_backup(source, name):
    """Copy a backup folder to legacy in one step: to a temporary folder first, then renamed."""
    target = paths.home() / "backups" / "legacy" / name
    if target.exists():
        return "same"
    files.check_backup(source)
    temp = paths.home() / ".migrating" / name
    shutil.rmtree(temp, ignore_errors=True)  # left by an interrupted run
    temp.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, temp, symlinks=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(temp, target)
    return "copied"


def _copy(item):
    kind, name = item.split("/", 1)
    source = paths.old_data_dir() / kind / name
    if Path(name).name != name or not source.exists():
        return "gone"
    if kind == "themes":
        return _copy_set(source, name)
    if kind == "backups":
        return _copy_backup(source, name)
    return _copy_text(source, paths.home() / kind / name)


# ---------- rewriting the real files ----------

def _relevant():
    """False for someone who never used an earlier version: their files are not even checked."""
    if paths.old_data_dir().exists():
        return True
    for path, word in ((paths.settings_path(), b"tovar"), (paths.claude_md_path(), b"<!-- tovar:"),
                       (master.path(), b'"legacy"')):
        if path.is_file() and word in path.read_bytes():
            return True
    return False


class Rewrite:
    """The changes of the three areas, written together. Their order lets an interrupted run be
    repeated: new files first, then the master, then the files that still point at the old ones."""

    def __init__(self):
        self.new_files, self.settings_change, self.notes_change, self.deletes = [], [], [], []
        self.stored = self.data = None
        self.areas = []                 # the areas that have something to write

    def master(self):
        if self.data is None:
            self.stored = master.for_writing()
            self.data = copy.deepcopy(self.stored)
        return self.data

    def apply(self):
        sections = tuple(k for k in self.data or () if self.data[k] != self.stored.get(k))
        changes = list(self.new_files)
        if sections:
            changes.append(Change(master.path(), master.text(self.data), slices=(Keys(sections),)))
        changes += self.settings_change + self.notes_change + self.deletes
        stamp, _ = files.apply_changes_held(changes)
        return stamp


def _old_texts(path):
    """The text entries of an old active file, or None when it cannot be read."""
    try:
        data = files.read_json_file(path)
    except (CustomizeError, OSError, ValueError):
        return None
    return parts.texts(data) if isinstance(data, list) else None


def _from_set(name, key):
    try:
        return parts.read_chosen(name)[key] or None
    except PROBLEMS:
        return None


def _parts(plan):
    """Every part that shows an earlier set gets it as its set, and tips.json and agent-names.json
    are written. Returns what could not be done."""
    settings = claude_settings.load()
    data = plan.master()
    old = parts.old_folder(settings)
    new_settings = dict(settings)
    adopted, missing = [], []
    for part in parts.PARTS:
        section = data[part]
        marked = copy.deepcopy(section)
        folder = None if parts.is_on(section) else parts.old_of(section, old)
        section.pop("legacy", None)
        if not folder or (part == "tips" and old is None):
            continue
        folder = Path(folder)
        content = None
        if part == "agentNames":
            content = _old_texts(folder / "names.json") or _from_set(folder.name, "names")
            if not content:
                missing.append(f"the agent names of '{folder.name}' were not found")
                data[part] = marked  # tried again later
                continue
            plan.new_files.append(Change(parts.names_path(), dump_json(content, indent=1)))
        section.update(set=folder.name, custom=None)
        if part in parts.SETTING:
            section["before"] = None
        if part == "tips":
            section["label"] = None
        adopted.append((part, content))

    # The tips file moves. Also finishes an interrupted run, where the part is already on.
    tips = data["tips"]
    tips_content = None
    if old is not None and tips.get("set") == old.name and tips.get("custom") is None:
        facts = _old_texts(old / "tips.json")
        if facts is None:
            facts = _from_set(old.name, "tips")
        display = _from_set(old.name, "display")
        why = None
        if facts is None:
            why = f"the tips of '{old.name}' were not found"
        elif not isinstance(display, str) and not sets.SETS.root("example").is_dir():
            # It may be an example set, and this plugin ships none, so customize moves the tips.
            why = f"the set '{old.name}' can only be read by the customize plugin"
        if why:
            missing.append(why)
            data["tips"] = copy.deepcopy(plan.stored["tips"])
            adopted = [(p, c) for p, c in adopted if p != "tips"]
        else:
            tips_content = (sets.plugin_tips(display if isinstance(display, str) else old.name)
                            + [t for t in facts if not sets.PLUGIN_TIP.match(t)])
            override = {**settings["spinnerTipsOverride"], "tipsFile": str(parts.tips_path())}
            new_settings["spinnerTipsOverride"] = override
            data["tips"]["written"] = drift.mark([override, tips_content])
            plan.new_files.append(Change(parts.tips_path(), dump_json(tips_content, indent=1)))
            plan.settings_change.append(Change(paths.settings_path(), dump_json(new_settings),
                                               slices=(Keys(("spinnerTipsOverride",)),)))

    for part, content in adopted:
        if part != "tips":
            value = settings.get(parts.SETTING[part]) if part in parts.SETTING else None
            data[part]["written"] = drift.mark([value, content])
    if adopted or tips_content is not None or data != plan.stored:
        plan.areas.append("parts")
    return "; ".join(missing)


def _style(plan):
    """The applied tovar-<name>.md becomes customize-<name>.md."""
    settings = claude_settings.load()
    current = settings.get(style.OUTPUT_STYLE_KEY)
    if not isinstance(current, str) or not paths.styles_dir().is_dir():
        return
    for path in sorted(paths.styles_dir().glob(f"{style.OLD_PREFIX}*.md")):
        text = files.read_text(path)
        if style.parse_frontmatter(text or "")[0].get("name") != current:
            continue
        name = path.stem[len(style.OLD_PREFIX):]
        target = style.target(name)
        kept = files.read_text(target)
        if kept is None:
            plan.new_files.append(Change(target, text))
            kept = text
        data = plan.master()
        data["style"] = {**data["style"], "name": name, "written": drift.mark([current, kept])}
        plan.deletes.append(Change(path, None))
        plan.areas.append("style")
        return


def _memory(plan):
    """A block with tovar markers becomes memory.md, and gets the customize markers."""
    text = files.read_text(paths.claude_md_path())
    if text is None or memory.OLD_START not in text and memory.OLD_END not in text:
        return
    start, end = memory.find(text)
    block = text[start:end].replace("<!-- tovar:", "<!-- customize:")
    inside = block.replace("\r\n", "\n")[len(memory.START):-len(memory.END)].strip("\n")
    body = inside + "\n" if inside else ""
    current = files.read_text(paths.memory_path())
    if current is not None and current != body:
        raise CustomizeError(f"{paths.memory_path()} already holds other snippets, so CLAUDE.md was left as it is")
    plan.new_files.append(Change(paths.memory_path(), body))
    plan.notes_change.append(Change(paths.claude_md_path(), text[:start] + block + text[end:],
                                    slices=(Block(memory.START, memory.END,
                                                  also=((memory.OLD_START, memory.OLD_END),)),)))
    plan.areas.append("memory")


REWRITES = {"parts": _parts, "style": _style, "memory": _memory}


# ---------- the move ----------

def _move(todo):
    """Move each item. Returns (skipped, kept, backup name, the items that moved)."""
    failed, kept, moved = [], [], []
    for item in (i for i in todo if "/" in i):
        try:
            outcome = _copy(item)
        except PROBLEMS as e:
            failed.append({"item": item, "why": str(e)})
            continue
        if outcome == "copied":
            moved.append(item)
        if outcome == "kept":
            kept.append({"item": item, "why": "yours of the same name differs, so it was kept"})

    plan = Rewrite()
    areas = [a for a in AREAS if a in todo]
    if areas and _relevant():
        for area in areas:
            before = None if plan.data is None else copy.deepcopy(plan.data)
            lengths = [len(c) for c in (plan.new_files, plan.settings_change, plan.notes_change, plan.deletes)]
            try:
                problem = REWRITES[area](plan)
            except PROBLEMS as e:
                problem = str(e)
                # Drop whatever the failed area had prepared.
                for changes, length in zip((plan.new_files, plan.settings_change,
                                            plan.notes_change, plan.deletes), lengths):
                    del changes[length:]
                if before is not None:
                    plan.data = before
                elif plan.data is not None:
                    plan.data = copy.deepcopy(plan.stored)
            if problem:
                failed.append({"item": area, "why": problem})
    stamp = None
    try:
        stamp = plan.apply()
        moved += plan.areas
    except PROBLEMS as e:
        reported = {f["item"] for f in failed}
        failed += [{"item": a, "why": str(e)} for a in plan.areas if a not in reported]
    return failed, kept, stamp, moved


def ensure_migrated():
    """Move what is left to move. Takes the lock and releases it. Returns lines to tell the user."""
    if marker_path().exists() and not skipped():
        return []
    if master.is_newer():
        return []  # a newer version owns these files now
    with lock.locked(WAIT):
        first = not marker_path().exists()
        record = {} if first else _record()
        before = _listed(record, "skipped")
        todo = _old_items() + list(AREAS) if first else [e["item"] for e in before]
        if not todo:
            return []
        failed, kept, stamp, moved = _move(todo)
        shutil.rmtree(paths.home() / ".migrating", ignore_errors=True)
        new = {"format": MARKER_FORMAT, "skipped": failed,
               "kept": _listed(record, "kept") + kept}
        if first or new != record:
            files.atomic_write(marker_path(), dump_json(new))

    lines = []
    if moved:
        lines.append(f"Moved your earlier files into {paths.home()}. The old data folder was not changed.")
    waited = {e["item"] for e in before}
    lines += [f"Moved now: {item}." for item in moved if item in waited]
    if stamp:
        lines.append(f"Backup: {stamp} (undo with: customize.py restore {stamp})")
    lines += [f"Kept: {e['item']}: {e['why']}." for e in kept]
    lines += [f"Not moved yet: {e['item']}: {e['why']}. The next command tries again."
              for e in failed if e not in before]
    return lines
