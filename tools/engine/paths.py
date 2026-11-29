"""Where tovar reads and writes."""
import os
from pathlib import Path

from . import TovarError

PLUGIN = Path(__file__).resolve().parents[2]


def config_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def home():
    """The folder the customize plugins share."""
    return config_dir() / "customize"


def data_dir():
    raw = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not raw:
        raise TovarError("CLAUDE_PLUGIN_DATA is not set. Run the command with --data <folder>.")
    return Path(raw)


def active_dir():
    """The files customize writes for what is on now."""
    return home() / "active"


def memory_path():
    """The memory master: what the block in CLAUDE.md should hold."""
    return home() / "memory.md"


def examples_dir():
    return Path(os.environ.get("TOVAR_EXAMPLES") or PLUGIN / "examples")


def settings_path():
    return config_dir() / "settings.json"


def claude_md_path():
    return config_dir() / "CLAUDE.md"


def styles_dir():
    return config_dir() / "output-styles"
