"""Project-level configuration (default game root)."""

import json
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")


def load_config(path=None):
    """Return the stored configuration, or an empty dict."""
    target = path or CONFIG_PATH
    try:
        with open(target, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_config(data, path=None):
    """Write the configuration file."""
    target = path or CONFIG_PATH
    folder = os.path.dirname(os.path.abspath(target))
    os.makedirs(folder, exist_ok=True)
    with open(target, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)


def game_root():
    """Return the configured default game root, or None."""
    return load_config().get("game_root")
