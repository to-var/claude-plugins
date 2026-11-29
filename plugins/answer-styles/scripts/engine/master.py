"""<home>/settings.json: what the customize plugins last chose, one section per writer.

"set" names a saved set (spinner verbs, tips, startup lines and agent names kept together).
Keys this version does not know are kept. A file with a higher format is never written.
"""
from . import CustomizeError, files, formats, lock, paths


def defaults():
    return {
        "format": formats.MASTER_FORMAT,
        "spinner": {"set": None, "custom": None},
        "tips": {"set": None, "label": None, "custom": None},
        "startup": {"set": None, "custom": None},
        "agentNames": {"set": None, "custom": None},
        "style": {"name": None},
    }


def path():
    return paths.home() / "settings.json"


def _broken(why):
    return CustomizeError(f"{path()} {why}, so nothing was changed.")


def load():
    """The whole file with missing parts filled in. None when a newer plugin wrote a higher format."""
    try:
        stored = files.read_json_file(path())
    except UnicodeDecodeError:
        raise _broken("is not UTF-8 text")
    data = defaults()
    if stored is None and not path().exists():
        return data
    number = stored.get("format") if isinstance(stored, dict) else None
    if type(number) is not int or number < 1:
        raise _broken("is not a customize settings file (it needs a format number)")
    if number > formats.MASTER_FORMAT:
        return None
    for key, value in stored.items():
        if not isinstance(data.get(key), dict):
            data[key] = value
        elif isinstance(value, dict):
            data[key].update(value)
        else:
            raise _broken(f"has a '{key}' section that is not an object")
    return data


def is_newer():
    """True when a newer plugin wrote the file. A broken file is not newer."""
    try:
        return load() is None
    except CustomizeError:
        return False


def for_writing():
    """load() for a command that may write: a file of a newer version stops it."""
    data = load()
    if data is None:
        raise CustomizeError(f"{path()} was written by a newer version, so nothing was changed. "
                         "First update all customize plugins.")
    return data


def text(data):
    return files.dump_json(data)


def write_section(name, values, timeout=lock.TIMEOUT):
    """Set the given keys of one section. The file is read and written under the lock."""
    if not isinstance(defaults().get(name), dict):
        raise CustomizeError(f"No section named '{name}' in {path().name}.")
    with lock.locked(timeout):
        data = for_writing()
        data[name].update(values)
        files.atomic_write(path(), text(data))
