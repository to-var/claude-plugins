"""The one-time move of the data folder from <config>/customize to <config>/tovar-customize."""
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

OLD = "customize"
NEW = "tovar-customize"


def _rewrite_tips_file(config, old, new, backup):
    """Points tipsFile at the new folder, only where it pointed inside the old one.

    Only the path text changes, so the file keeps its own formatting. A copy goes to the backup first."""
    path = config / "settings.json"
    try:
        text = path.read_text(encoding="utf-8")
        settings = json.loads(text)
    except (OSError, ValueError):
        return
    if not isinstance(settings, dict):
        return
    for value in settings.values():
        tips = value.get("tipsFile") if isinstance(value, dict) else None
        if isinstance(tips, str) and Path(tips).is_relative_to(old):
            moved = str(new / Path(tips).relative_to(old))
            text = text.replace(json.dumps(tips, ensure_ascii=False), json.dumps(moved, ensure_ascii=False))
    if text == path.read_text(encoding="utf-8"):
        return
    if backup is not None:
        shutil.copy2(path, backup / "settings.json")
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)


def move_old_data(config):
    """Moves the old folder once, after a backup copy. Returns a one-line report, or None."""
    config = Path(config)
    old, new = config / OLD, config / NEW
    if not old.is_dir():
        return None
    if new.exists():
        return f"Both {old} and {new} exist, so nothing was moved. {new} is the one in use."
    staging = Path(tempfile.mkdtemp(prefix=f".{NEW}-backup-", dir=config))
    try:
        shutil.copytree(old, staging, dirs_exist_ok=True)
        os.replace(old, new)
    except OSError as e:
        # The old folder is untouched, so it is its own backup.
        shutil.rmtree(staging, ignore_errors=True)
        return f"Could not move {old} to {new} ({e}). Nothing was changed."
    backup = new / "backups" / f"before-rename-{time.strftime('%Y%m%d-%H%M%S')}"
    try:
        backup.parent.mkdir(exist_ok=True)
        os.replace(staging, backup)
    except OSError:
        backup = staging  # The move worked; the copy stays where it was made.
    _rewrite_tips_file(config, old, new, backup)
    return f"Moved your data from {old} to {new}. A copy is in {backup}."
