"""Custom content for one part, read from a JSON file and checked.

spinner, startup and agent names take a list of text. tips takes a list of facts, or
{"label": "...", "items": [...]}. The lengths are those of a set, but any number from 1 is fine.
"""
from pathlib import Path

from . import CustomizeError, files, sets

LIMITS = {"spinner": "verbs", "tips": "tips", "startup": "announcements", "agentNames": "names"}


def read(part, label_of_part, path):
    """(content, tips label or None) from the file, or a CustomizeError naming every problem."""
    if not path:
        raise CustomizeError("Give the custom content with --file <file.json>.")
    if not Path(path).is_file():
        raise CustomizeError(f"{path}: not found.")
    data, label, found = files.read_json_file(path), None, []
    if part == "tips" and isinstance(data, dict):
        extra = sorted(set(data) - {"label", "items"})
        if extra:
            found.append(f"unknown keys: {', '.join(extra)}")
        if "label" in data:
            label = data["label"]
            if not isinstance(label, str) or not label.strip():
                found.append("label is empty")
        data = data.get("items")
    if not isinstance(data, list):
        found.append(f"{label_of_part}: needs a list of text")
    else:
        if part == "tips":  # the plugin tips are added when the file is written
            data = [t for t in data if not (isinstance(t, str) and sets.PLUGIN_TIP.match(t))]
        if not data:
            found.append(f"{label_of_part}: needs at least 1 item")
        found += sets.entry_problems(label_of_part, data, sets.MAX_LEN[LIMITS[part]])
    if found:
        raise CustomizeError("The custom content has problems, so nothing was changed:\n"
                         + "\n".join(f"  - {p}" for p in found))
    return data, label
