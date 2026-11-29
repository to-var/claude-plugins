"""Memory area: CLAUDE.md snippets kept in one marked block.

<home>/memory.md is the memory master: the inside of the block, one label before each snippet.
CLAUDE.md gets it between the customize markers. A block with the tovar markers of earlier versions
is still read, and the next write replaces it where it is.
"""
import re

from . import CustomizeError, drift, files, items, paths
from .files import Block, Change
from .result import Result

MEMORY = items.Area("memory", folder=False)
START = "<!-- customize:start -->"
END = "<!-- customize:end -->"
OLD_START = "<!-- tovar:start -->"
OLD_END = "<!-- tovar:end -->"
PAIRS = ((START, END), (OLD_START, OLD_END))
MARKERS = ("<!-- customize:", "<!-- tovar:")
LABEL = re.compile(r"<!-- (?:customize|tovar):([a-z0-9-]+) -->")
RESERVED = ("start", "end")
BROKEN = ("Your CLAUDE.md has a broken block (a missing, repeated or misordered marker, or two blocks), "
          "so nothing was changed. Fix or remove the <!-- customize:... --> and <!-- tovar:... --> lines "
          "by hand, then try again.")


def problems(text):
    found = []
    if not text.strip():
        found.append("the snippet is empty")
    for marker in MARKERS:
        if marker in text:
            found.append(f"the snippet must not contain {marker} markers")
    return found


def render(snippets):
    """The block for (name, text) pairs, or None when there are none."""
    if not snippets:
        return None
    lines = [START]
    for name, text in snippets:
        lines += [f"<!-- customize:{name} -->", text.replace("\r\n", "\n").strip("\n"), ""]
    lines[-1] = END
    return "\n".join(lines)


def find(text):
    """Where the one block is, as (from, to), or None. Broken markers stop the command."""
    found = []
    for start, end in PAIRS:
        starts, ends = text.count(start), text.count(end)
        if starts != ends or starts > 1 or (starts == 1 and text.find(end) < text.find(start)):
            raise CustomizeError(BROKEN)
        if starts:
            found.append((text.find(start), text.find(end) + len(end)))
    if len(found) > 1:
        raise CustomizeError(BROKEN)
    return found[0] if found else None


def merge(existing, block):
    """New CLAUDE.md text with the block set (or removed when block is None). Outside text is kept."""
    text = existing or ""
    span = find(text)
    nl = "\r\n" if "\r\n" in text else "\n"
    if block is not None:
        block = block.replace("\n", nl)
    if span:
        s, e = span
        if block is not None:
            return text[:s] + block + text[e:]
        before, after = text[:s].rstrip("\r\n"), text[e:].lstrip("\r\n")
        rest = before + (nl * 2 if before and after else "") + after
        return rest.rstrip("\r\n") + nl if rest.strip() else ""
    if block is None:
        return existing
    if not text.strip():
        return block + nl
    return text.rstrip("\r\n") + nl * 2 + block + nl


def block_names(text):
    """Snippet names inside the block, in order, read from the labels that render() writes."""
    for start, end in PAIRS:
        first, last = (text or "").find(start), (text or "").find(end)
        if first != -1 and last > first:
            return LABEL.findall(text[first + len(start):last])
    return []


def enabled():
    """The enabled snippets: those of the memory master, else those of a block in CLAUDE.md."""
    body = files.read_text(paths.memory_path())
    if body is not None:
        return LABEL.findall(body)
    return block_names(files.read_text(paths.claude_md_path()))


def master_block(body):
    """The block the memory master stands for, or None when it is empty."""
    inside = body.replace("\r\n", "\n").strip("\n")
    return f"{START}\n{inside}\n{END}" if inside.strip() else None


def real_block(text):
    """The block in CLAUDE.md with plain line endings, or None."""
    span = find(text or "")
    return text[span[0]:span[1]].replace("\r\n", "\n") if span else None


def drifted():
    """True when the block in CLAUDE.md is not what the memory master holds."""
    body = files.read_text(paths.memory_path())
    if body is None:
        return False
    try:
        return real_block(files.read_text(paths.claude_md_path())) != master_block(body)
    except CustomizeError:
        return True


def sync(pick, dry_run, message):
    """Write the snippets pick(enabled now) returns into the memory master and CLAUDE.md.

    pick may return a Result instead, when there is nothing to do.
    """
    with files.writing(dry_run):
        names = pick(enabled())
        if isinstance(names, Result):
            return names
        snippets = []
        for name in names:
            text = files.read_text(MEMORY.resolve(name).path)
            bad = problems(text)
            if bad:
                raise CustomizeError(f"'{name}' has problems, so nothing was changed:\n"
                                 + "\n".join(f"  - {b}" for b in bad))
            snippets.append((name, text))
        current = files.read_text(paths.claude_md_path())
        block = render(snippets)
        merged = merge(current, block)
        report = []
        if drifted():
            report = drift.report("memory", real_block(current), block, dry_run)
        changes = []
        if snippets or files.read_text(paths.memory_path()) is not None:
            body = "" if block is None else block[len(START) + 1:-len(END) - 1] + "\n"
            changes.append(Change(paths.memory_path(), body))
        changes.append(Change(paths.claude_md_path(), merged,
                              slices=(Block(START, END, also=((OLD_START, OLD_END),)),)))
        stamp, lines = files.apply_changes_held(changes, dry_run)
    return items.write_result(message, stamp, report + lines, dry_run)


def read_draft(args):
    if args.file and args.from_:
        raise CustomizeError("Use --file or --from, not both.")
    if args.from_:
        return files.read_text(MEMORY.resolve(args.from_).path)
    if args.file:
        text = files.read_text(args.file)
        if text is None:
            raise CustomizeError(f"{args.file}: not found.")
        return text
    raise CustomizeError("Give a draft with --file <path>, or copy one with --from <name>.")


def checked(text):
    bad = problems(text)
    if bad:
        raise CustomizeError("The snippet has problems, so nothing was saved:\n"
                         + "\n".join(f"  - {b}" for b in bad))
    return text


def create(name, args):
    if name in RESERVED:
        raise CustomizeError(f"'{name}' is reserved (it clashes with the block markers). Pick another name.")
    MEMORY.check_new_name(name)
    text = checked(read_draft(args))
    stamp, lines = files.apply_changes([Change(MEMORY.path_for("yours", name), text, backup=False)], args.dry_run)
    return items.write_result(f"Saved snippet '{name}'.", stamp, lines, args.dry_run)


def update(name, args):
    entry = MEMORY.require_yours(name)
    if args.from_:
        raise CustomizeError("update takes --file only.")
    text = checked(read_draft(args))
    stamp, lines = files.apply_changes([Change(entry.path, text)], args.dry_run)
    message = f"Updated snippet '{name}'."
    if name in enabled():
        message += " It is enabled: run apply to write the change into CLAUDE.md."
    return items.write_result(message, stamp, lines, args.dry_run)


def delete(name, dry_run):
    if name in enabled():
        raise CustomizeError(f"'{name}' is enabled, so disable it first: {items.command('memory')} disable {name}")
    stamp, lines = MEMORY.delete(name, dry_run)
    return items.write_result(f"Deleted snippet '{name}'.", stamp, lines, dry_run)


def show(name):
    entry = MEMORY.resolve(name)
    text = files.read_text(entry.path)
    return Result(f"{name} ({entry.source})", text.splitlines(), text)


def check(names):
    targets = names or [e.name for e in MEMORY.entries()]
    lines, ok = [], True
    for name in targets:
        found = problems(files.read_text(MEMORY.resolve(name).path))
        if found:
            ok = False
            lines.append(f"{name}:")
            lines += [f"  - {p}" for p in found]
        else:
            lines.append(f"{name}: OK")
    return Result("Checked snippets.", lines, ok=ok)


def enable(name, dry_run):
    MEMORY.resolve(name)

    def pick(now):
        if name in now:
            return Result(f"'{name}' is already enabled. Nothing changed.")
        return now + [name]

    return sync(pick, dry_run, f"Enabled '{name}' in CLAUDE.md.")


def disable(name, dry_run):
    def pick(now):
        if name not in now:
            return Result(f"'{name}' is not enabled. Nothing changed.")
        return [n for n in now if n != name]

    return sync(pick, dry_run, f"Disabled '{name}' in CLAUDE.md.")


def order(names, dry_run):
    def pick(now):
        if sorted(names) != sorted(now):
            raise CustomizeError("List exactly the enabled snippets, each once. Enabled now: "
                             + (", ".join(now) or "none"))
        return names

    return sync(pick, dry_run, "Reordered the snippets in CLAUDE.md.")


def run(args):
    action, names = args.action, args.names
    if action == "list":
        return items.list_result(MEMORY, lambda n: n in enabled())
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
    if action == "enable":
        return enable(items.one_name(action, names), args.dry_run)
    if action == "disable":
        return disable(items.one_name(action, names), args.dry_run)
    if action == "order":
        return order(names, args.dry_run)
    if action == "apply":
        return sync(lambda now: now, args.dry_run, "Wrote the enabled snippets into CLAUDE.md.")
    raise CustomizeError(items.unknown_action("memory", action))
