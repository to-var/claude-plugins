"""Areas hold items in two places: yours and examples (plugin folder)."""
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from . import CustomizeError, files, paths
from .files import Change
from .result import Result

NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

# The command of each area that another plugin ships. customize.py runs the rest.
SCRIPTS = {"style": "answer_styles.py", "memory": "memory_snippets.py"}


def script(area):
    return SCRIPTS.get(area, "customize.py")


def command(area):
    """The start of a command line of an area, for hints."""
    return f"{script(area)} {area}"


PART_ACTIONS = ("use", "custom", "clear", "off")
ACTIONS = {
    "set": ("list", "show", "check", "read", "create", "update", "delete", "export"),
    "spinner": PART_ACTIONS,
    "tips": PART_ACTIONS,
    "startup": PART_ACTIONS,
    "agent-names": PART_ACTIONS + ("active",),
    "all": ("apply", "off"),
    "style": ("list", "show", "check", "create", "update", "delete", "apply", "off"),
    "memory": ("list", "show", "check", "create", "update", "delete", "enable", "disable", "order", "apply"),
}


@dataclass
class Entry:
    name: str
    source: str        # "yours" or "example"
    path: Path


class Area:
    """One kind of item. folder=True: a folder holding `marker`. Otherwise `<name>.md`."""

    def __init__(self, key, folder, marker="settings.json", command=None):
        self.key, self.folder, self.marker = key, folder, marker
        self.command = command or key  # the area word of the command line

    def root(self, source):
        base = paths.home() if source == "yours" else paths.examples_dir()
        return base / self.key

    def path_for(self, source, name):
        root = self.root(source)
        return root / name if self.folder else root / f"{name}.md"

    def _names(self, source):
        root = self.root(source)
        if not root.is_dir():
            return []
        if self.folder:
            return sorted(p.name for p in root.iterdir() if (p / self.marker).is_file())
        return sorted(p.stem for p in root.glob("*.md"))

    def entries(self):
        found = {n: Entry(n, "example", self.path_for("example", n)) for n in self._names("example")}
        found.update({n: Entry(n, "yours", self.path_for("yours", n)) for n in self._names("yours")})
        return [found[n] for n in sorted(found)]

    def resolve(self, name):
        for entry in self.entries():
            if entry.name == name:
                return entry
        what = "set" if self.command == "set" else f"{self.key} item"
        raise CustomizeError(f"No {what} named '{name}'. Run: {command(self.command)} list")

    def check_new_name(self, name):
        if not NAME.match(name):
            raise CustomizeError(f"'{name}' is not a valid name. Use lowercase letters, digits and hyphens.")
        if self.path_for("yours", name).exists():
            raise CustomizeError(f"You already have an item named '{name}' in {self.key}.")

    def require_yours(self, name):
        entry = self.resolve(name)
        if entry.source != "yours":
            raise CustomizeError(
                f"'{name}' is an example and cannot be changed. "
                f"Copy it first: {command(self.command)} create <new-name> --from {name}"
            )
        return entry

    def copy(self, entry, name):
        dest = self.path_for("yours", name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if self.folder:
            shutil.copytree(entry.path, dest)
        else:
            shutil.copyfile(entry.path, dest)

    def delete(self, name, dry_run):
        entry = self.require_yours(name)
        targets = [p for p in sorted(entry.path.rglob("*")) if p.is_file()] if self.folder else [entry.path]
        stamp, lines = files.apply_changes([Change(p, None) for p in targets], dry_run)
        if not dry_run and self.folder:
            shutil.rmtree(entry.path, ignore_errors=True)
        return stamp, lines


def list_result(area, is_active):
    rows = [{"name": e.name, "source": e.source, "active": bool(is_active(e.name))}
            for e in area.entries()]
    lines = [f"{'*' if r['active'] else ' '} {r['name']}  ({r['source']})" for r in rows] or ["(none)"]
    return Result(f"{len(rows)} in {area.key}. * marks the active one.", lines, rows)


def one_name(action, names):
    if len(names) != 1:
        raise CustomizeError(f"'{action}' needs exactly one name.")
    return names[0]


def write_result(message, stamp, lines, dry_run):
    if dry_run:
        head = "Dry run. Nothing was written. This would change:" if lines else "Dry run. Nothing would change."
        return Result(head, lines)
    extra = [f"Backup: {stamp} (undo with: customize.py restore {stamp})"] if stamp else []
    return Result(message, lines + extra)


def unknown_action(area, action):
    return f"Unknown {area} action '{action}'. Use one of: {', '.join(ACTIONS[area])}."
