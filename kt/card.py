"""Reader for Koikatsu / Koikatsu Sunshine character and coordinate cards.

A card is a PNG file whose pixel data is followed by a preview PNG and a
MessagePack payload::

    PNG (IHDR ... IEND) | preview PNG (IEND) | 4-byte length | msgpack root | blocks

The root map carries ``lstInfo``: one entry per data block with ``name``,
``version``, ``pos`` and ``size``.  Block data starts at ``root_end + pos``.

Mod dependencies are registered by the Sideloader AutoResolver plugin under
``KKEx.com.bepis.sideloader.universalautoresolver`` as a list of msgpack
blobs, each with a ``ModID`` key.
"""

import struct

from .msgpack_ext import DecodeError, Unpacker

CARD_MAGIC = b"\x89PNG\r\n\x1a\n"
COORDINATE_MARKER = b"KoiKatuClothes"
AUTORESOLVER_KEY = "com.bepis.sideloader.universalautoresolver"


class CardError(ValueError):
    """Raised when the file is not a readable Koikatsu card."""


def locate_root(data):
    """Return (root_map, root_end) for the embedded MessagePack payload."""
    marker = data.find(b"lstInfo")
    if marker < 0:
        raise CardError("no msgpack payload (lstInfo marker missing)")
    for start in range(max(0, marker - 256), marker):
        try:
            unpacker = Unpacker(data, start)
            root = unpacker.unpack()
        except (DecodeError, IndexError, TypeError):
            continue
        if isinstance(root, dict) and "lstInfo" in root:
            return root, unpacker.pos
    raise CardError("msgpack root with lstInfo not found")


def first_block_dict(data, base, item, wanted_key):
    """Decode the first dict at a block start (blocks carry a short header)."""
    start = base + item.get("pos", 0)
    limit = min(item.get("size", 64), 256)
    for offset in range(limit):
        try:
            unpacker = Unpacker(data, start + offset)
            value = unpacker.unpack()
        except (DecodeError, IndexError, TypeError):
            continue
        if isinstance(value, dict) and wanted_key in value:
            return value
    return None


def extract_mod_ids(data, root, base):
    """Return the ordered, de-duplicated ModID list registered in KKEx."""
    for item in root.get("lstInfo", []):
        if item.get("name") != "KKEx":
            continue
        block = first_block_dict(data, base, item, AUTORESOLVER_KEY)
        if not block:
            return []
        value = block.get(AUTORESOLVER_KEY)
        if not (isinstance(value, (list, tuple)) and len(value) > 1 and isinstance(value[1], dict)):
            return []
        mod_ids = []
        for blob in value[1].get("info") or []:
            if not isinstance(blob, (bytes, bytearray)):
                continue
            try:
                entry = Unpacker(bytes(blob)).unpack()
            except (DecodeError, IndexError):
                continue
            if isinstance(entry, dict) and isinstance(entry.get("ModID"), str):
                mod_ids.append(entry["ModID"])
        return list(dict.fromkeys(mod_ids))
    return []


def extract_preview(data):
    """Return the embedded preview PNG bytes (up to the first IEND)."""
    end = data.find(b"IEND")
    if end < 0:
        return None
    return data[: end + 8]


def read_card(path, with_payload=False):
    """Parse a card file.

    Returns a dict with: path, size, is_card, is_coordinate, blocks, mod_ids,
    preview (bytes, optional).
    """
    with open(path, "rb") as handle:
        data = handle.read()
    info = {
        "path": path,
        "size": len(data),
        "is_card": data.startswith(CARD_MAGIC) and COORDINATE_MARKER not in data,
        "is_coordinate": COORDINATE_MARKER in data,
        "blocks": [],
        "mod_ids": [],
        "preview": None,
    }
    if not data.startswith(CARD_MAGIC):
        raise CardError("not a PNG file: %s" % path)
    if with_payload:
        info["preview"] = extract_preview(data)
    try:
        root, root_end = locate_root(data)
    except CardError:
        if not info["is_coordinate"]:
            raise
        return info
    info["blocks"] = [
        {
            "name": item.get("name"),
            "version": item.get("version"),
            "pos": item.get("pos"),
            "size": item.get("size"),
        }
        for item in root.get("lstInfo", [])
    ]
    info["mod_ids"] = extract_mod_ids(data, root, root_end)
    if with_payload:
        payload = {}
        for item in root.get("lstInfo", []):
            start = root_end + item.get("pos", 0)
            payload[item.get("name")] = data[start:start + item.get("size", 0)]
        info["payload"] = payload
    return info
