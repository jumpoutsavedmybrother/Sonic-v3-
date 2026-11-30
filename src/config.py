"""App constants, resource paths and the settings file (%APPDATA%\\Sonic\\config.json)."""
import os
import sys
import json

APP_NAME = "Sonic"
DEFAULT_HOTKEY = "<ctrl>+<shift>+m"


def resource_path(relative_path):
    """Path to a bundled file (e.g. the icon): next to this code when run from source, or inside the
    PyInstaller bundle. It never depends on which folder the program was started from."""
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, relative_path)


def config_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = os.path.join(base, APP_NAME)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "config.json")


def load_config():
    try:
        with open(config_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(data):
    """Write to a temp file then swap it in, so a crash can't leave a half-written config."""
    try:
        path = config_path()
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
    except Exception as e:
        print(f"Could not save settings: {e}")


def as_number(value, default, lo, hi):
    """A number from the settings file, clamped to [lo, hi]; the default if it isn't a number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return min(hi, max(lo, float(value)))


def as_str_list(value, default):
    """A list of lower-case strings from the settings file; the default if it isn't a list of strings."""
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return [v.lower() for v in value]
    return list(default)
