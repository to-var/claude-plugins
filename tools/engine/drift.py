"""Drift: a file that no longer holds what customize last wrote there.

The master keeps a mark (a hash) of each value it wrote, so a set that changed afterwards is not
mistaken for an edit. A command that writes such a value again says so, and its backup keeps the edit.
"""
import hashlib
import json

from . import files

NOTE = "changed outside tovar-customize"


def mark(value):
    """A short stable fingerprint of a JSON value."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def changed(section, real):
    """True when the master section marked what it wrote and the real value is no longer that."""
    written = section.get("written")
    return written is not None and mark(real) != written


def _shown(value):
    if value is None or isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, indent=2)


def report(label, before, after, dry_run):
    """The lines about one drifted value. before is what is there now, after what gets written."""
    if not dry_run:
        return [f"{label}: {NOTE}, so it was replaced. The backup keeps your edit."]
    return ([f"{label}: {NOTE}. This replaces it:"]
            + files.diff_lines(label, _shown(before), _shown(after)))
