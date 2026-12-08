"""Integrity checks for cards, zipmods and generic archives."""

import hashlib
import re
import zipfile

CARD_MAGIC = b"\x89PNG\r\n\x1a\n"


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256(path, chunk_size=1 << 20):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def png_is_complete(data):
    """A complete PNG starts with the magic and ends right after an IEND chunk."""
    if not data.startswith(CARD_MAGIC):
        return False
    end = data.rfind(b"IEND")
    if end < 0:
        return False
    tail = len(data) - (end + 8)
    return 0 <= tail <= 4


def card_is_complete(data):
    """A card PNG has its IEND in the middle and a msgpack payload behind it."""
    if not data.startswith(CARD_MAGIC):
        return False
    end = data.find(b"IEND")
    if end < 0:
        return False
    tail = data[end + 8:]
    return len(tail) > 8 and b"lstInfo" in tail


def verify_card(path):
    with open(path, "rb") as handle:
        data = handle.read()
    return {
        "path": path,
        "size": len(data),
        "png_complete": png_is_complete(data),
        "card_complete": card_is_complete(data),
        "sha256": sha256_bytes(data),
    }


def verify_zipmod(path):
    result = {"path": path, "size": None, "zip_ok": False, "manifest": {}, "sha256": None}
    try:
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            result["zip_ok"] = bad is None
            if "manifest.xml" in archive.namelist():
                text = archive.read("manifest.xml").decode("utf-8", "replace")
                for tag in ("guid", "name", "version", "author"):
                    match = re.search(r"<%s>([^<]*)</%s>" % (tag, tag), text)
                    result["manifest"][tag] = match.group(1) if match else None
        import os
        result["size"] = os.path.getsize(path)
        result["sha256"] = sha256(path)
    except (OSError, zipfile.BadZipFile) as error:
        result["error"] = str(error)
    return result
