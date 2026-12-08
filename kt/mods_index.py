"""Index of installed zipmods (guid -> file), with an on-disk cache."""

import json
import os
import re
import zipfile


def read_manifest(archive):
    """Return the manifest fields of an open zipmod archive."""
    text = archive.read("manifest.xml").decode("utf-8", "replace")
    fields = {}
    for tag in ("guid", "name", "version", "author"):
        match = re.search(r"<%s>([^<]*)</%s>" % (tag, tag), text)
        fields[tag] = match.group(1) if match else None
    return fields


def scan_zipmod(path):
    with zipfile.ZipFile(path) as archive:
        if "manifest.xml" not in archive.namelist():
            return None
        return read_manifest(archive)


def build_index(mods_dir, cache_path=None, use_cache=True):
    """Scan ``mods_dir`` recursively for zipmods and return a guid index.

    The cache stores the previous index keyed by (path, size, mtime) so a
    rescan only revisits changed files.
    """
    cache_entries = {}
    if cache_path and use_cache and os.path.exists(cache_path):
        try:
            with open(cache_path, encoding="utf-8") as handle:
                cache_entries = json.load(handle).get("entries", {})
        except (OSError, json.JSONDecodeError, AttributeError):
            cache_entries = {}
    index = {}
    new_entries = {}
    scanned = 0
    for root, _dirs, files in os.walk(mods_dir):
        for name in files:
            if not name.lower().endswith(".zipmod"):
                continue
            full = os.path.join(root, name)
            try:
                stat = os.stat(full)
            except OSError:
                continue
            key = "%s|%d|%d" % (full, stat.st_size, int(stat.st_mtime))
            cached = cache_entries.get(key)
            if cached:
                index[cached["guid"]] = cached
                new_entries[key] = cached
                continue
            try:
                manifest = scan_zipmod(full)
            except (zipfile.BadZipFile, OSError):
                manifest = None
            if not manifest or not manifest.get("guid"):
                continue
            scanned += 1
            entry = {
                "guid": manifest["guid"],
                "name": manifest["name"],
                "version": manifest["version"],
                "author": manifest["author"],
                "path": full,
            }
            index[manifest["guid"]] = entry
            new_entries[key] = entry
    if cache_path:
        os.makedirs(os.path.dirname(os.path.abspath(cache_path)), exist_ok=True)
        with open(cache_path, "w", encoding="utf-8") as handle:
            json.dump({"version": 1, "entries": new_entries}, handle, ensure_ascii=False, indent=1, sort_keys=True)
    return index, scanned
