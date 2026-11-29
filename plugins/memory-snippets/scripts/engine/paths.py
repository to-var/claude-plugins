"""Where tovar reads and writes."""
import os
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2]
# The data folder earlier versions saved in, named after the plugin and marketplace of that time.
# It is fixed here, so it is still found after the plugin is renamed.
OLD_DATA = "tovar-core-tovar"


def config_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def home():
    """The folder the customize plugins share."""
    return config_dir() / "customize"


def old_data_dir():
    """Where earlier versions saved. Only the move into home reads it, nothing writes it."""
    return config_dir() / "plugins" / "data" / OLD_DATA


def active_dir():
    """The files customize writes for what is on now."""
    return home() / "active"


def memory_path():
    """The memory master: what the block in CLAUDE.md should hold."""
    return home() / "memory.md"


def examples_dir():
    return Path(os.environ.get("CUSTOMIZE_EXAMPLES") or PLUGIN / "examples")


def settings_path():
    return config_dir() / "settings.json"


def claude_md_path():
    return config_dir() / "CLAUDE.md"


def styles_dir():
    return config_dir() / "output-styles"
