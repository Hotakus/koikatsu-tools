"""Shared fixtures: synthetic cards and zipmods."""

import os
import struct
import tempfile
import unittest
import zipfile

from kktools.msgpack_ext import dumps

PNG_STUB = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR" + b"\x00" * 13 + b"\x00\x00\x00\x00"
    b"IEND" + b"\x00\x00\x00\x00"
)


def make_card(mod_ids, coordinate=False):
    """Build a minimal card: PNG + root msgpack + one KKEx block."""
    info = [dumps({"ModID": mod_id, "Slot": 1}) for mod_id in mod_ids]
    kkex = {"com.bepis.sideloader.universalautoresolver": [0, {"info": info}]}
    block = dumps(kkex)
    root = {"lstInfo": [{"name": "KKEx", "version": "3", "pos": 0, "size": len(block)}]}
    payload = dumps(root)
    data = PNG_STUB + struct.pack(">I", len(payload)) + payload + block
    if coordinate:
        data = data + b"KoiKatuClothes"
    return data


def write_card(directory, name, mod_ids, coordinate=False):
    path = os.path.join(directory, name)
    with open(path, "wb") as handle:
        handle.write(make_card(mod_ids, coordinate))
    return path


def make_zipmod(directory, name, guid, author="Tester", content=b"data"):
    path = os.path.join(directory, name)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "manifest.xml",
            "<manifest><guid>%s</guid><name>%s</name><version>1.0</version><author>%s</author></manifest>"
            % (guid, guid, author),
        )
        archive.writestr("abdata/chara/%s.unity3d" % guid, content)
    return path


class TempDirTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()
