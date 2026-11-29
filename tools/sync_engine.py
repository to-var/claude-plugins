#!/usr/bin/env python3
"""Copy the engine from tools/engine into each plugin that ships it.

Edit the engine in tools/engine only, then run this. Never edit a copy.

  sync_engine.py            write the copies
  sync_engine.py --check    write nothing, exit 1 if a copy differs, is missing or has an extra file

Line endings are not compared, so a CRLF checkout on Windows is not a difference.
An extra .py file in a copy is reported, never deleted.
"""
import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "tools" / "engine"
TARGETS = tuple(ROOT / "plugins" / plugin / "scripts" / "engine"
                for plugin in ("customize", "answer-styles", "memory-snippets"))


def python_files(folder):
    """Relative path -> file, for every .py file outside __pycache__."""
    found = {path.relative_to(folder): path for path in folder.rglob("*.py")}
    return {rel: path for rel, path in found.items() if "__pycache__" not in rel.parts}


def content(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def problems(source, target):
    """What keeps target from being a copy of source, one line per file."""
    wanted, have = python_files(source), python_files(target)
    found = []
    for rel in sorted(wanted.keys() | have.keys()):
        if rel not in have:
            kind = "missing"
        elif rel not in wanted:
            kind = "extra"
        elif content(wanted[rel]) != content(have[rel]):
            kind = "differs"
        else:
            continue
        found.append(f"{kind}: {(target / rel).relative_to(ROOT).as_posix()}")
    return found


def sync(source, target):
    for rel, path in python_files(source).items():
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target / rel)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sync_engine.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="write nothing, only compare")
    args = parser.parse_args(argv)
    if not python_files(SOURCE):
        print("no .py files in tools/engine")
        return 1
    found = []
    for target in TARGETS:
        if not args.check:
            sync(SOURCE, target)
        found += problems(SOURCE, target)
    for line in found:
        print(line)
    if found:
        return 1
    print("The engine copies match tools/engine." if args.check else "Copied tools/engine into each plugin.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
