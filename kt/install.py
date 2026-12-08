"""Install cards and zipmods into a Koikatsu directory tree.

All helpers are pure filesystem operations so they can be tested against a
temporary directory.  Paths:

    GameRoot/UserData/chara/female      character cards
    GameRoot/UserData/coordinate        coordinate (outfit) cards
    GameRoot/mods/Sideloader Modpack    zipmods, one folder per author/guid
"""

import hashlib
import os
import re
import shutil

from .card import COORDINATE_MARKER
from .verify import sha256
from .mods_index import scan_zipmod

UNSAFE = re.compile(r'[\\/:*?"<>|]')


def safe_name(value, fallback):
    cleaned = UNSAFE.sub("_", (value or "").strip())
    return cleaned or fallback


def is_coordinate_card(path):
    with open(path, "rb") as handle:
        return COORDINATE_MARKER in handle.read()


def plan_card(path, female_dir, coordinate_dir, policy="skip"):
    """Decide where a card goes and whether it replaces an existing file."""
    with open(path, "rb") as handle:
        source = handle.read()
    coordinate = COORDINATE_MARKER in source
    target_dir = coordinate_dir if coordinate else female_dir
    target = os.path.join(target_dir, os.path.basename(path))
    source_sha = hashlib.sha256(source).hexdigest()
    action = "install"
    if os.path.exists(target):
        with open(target, "rb") as handle:
            target_sha = hashlib.sha256(handle.read()).hexdigest()
        if target_sha == source_sha:
            action = "already-installed"
        elif policy == "overwrite":
            action = "overwrite"
        elif policy == "keep-both":
            stem, ext = os.path.splitext(target)
            target = "%s__dup%s" % (stem, ext)
            action = "install-renamed"
        else:
            action = "skip-conflict"
    return {"source": path, "target": target, "coordinate": coordinate, "action": action}


def install_card(plan, dry_run=False):
    if plan["action"] in ("already-installed", "skip-conflict"):
        return plan
    if dry_run:
        return plan
    os.makedirs(os.path.dirname(plan["target"]), exist_ok=True)
    shutil.copy2(plan["source"], plan["target"])
    plan["sha256"] = sha256(plan["target"])
    return plan


def plan_zipmod(path, sideload_dir, index=None, policy="skip"):
    """Decide the target folder for a zipmod: one folder per author or guid."""
    manifest = scan_zipmod(path)
    guid = manifest.get("guid") or os.path.splitext(os.path.basename(path))[0]
    author = manifest.get("author") or guid
    folder = safe_name(author, guid)
    target = os.path.join(sideload_dir, folder, os.path.basename(path))
    action = "install"
    if os.path.exists(target):
        if sha256(target) == sha256(path):
            action = "already-installed"
        elif policy == "overwrite":
            action = "overwrite"
        else:
            action = "skip-conflict"
    if index and guid in index and os.path.abspath(index[guid]["path"]) != os.path.abspath(target):
        action = action if action != "install" else "replace-other-version"
    return {
        "source": path,
        "target": target,
        "guid": guid,
        "name": manifest.get("name"),
        "version": manifest.get("version"),
        "author": manifest.get("author"),
        "action": action,
    }


def install_zipmod(plan, dry_run=False):
    if plan["action"] in ("already-installed", "skip-conflict"):
        return plan
    if dry_run:
        return plan
    os.makedirs(os.path.dirname(plan["target"]), exist_ok=True)
    shutil.copy2(plan["source"], plan["target"])
    plan["sha256"] = sha256(plan["target"])
    return plan


def plan_install(cards, zipmods, game_root, index=None, policy="skip"):
    female_dir = os.path.join(game_root, "UserData", "chara", "female")
    coordinate_dir = os.path.join(game_root, "UserData", "coordinate")
    sideload_dir = os.path.join(game_root, "mods", "Sideloader Modpack")
    return {
        "cards": [plan_card(path, female_dir, coordinate_dir, policy) for path in cards],
        "zipmods": [plan_zipmod(path, sideload_dir, index, policy) for path in zipmods],
    }
