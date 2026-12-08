import os
import unittest
import zipfile

from kktools.mods_index import build_index
from kktools.unpack import detect, unpack

from .fixtures import TempDirTestCase, make_zipmod


class UnpackTests(TempDirTestCase):
    def test_detect(self):
        self.assertEqual(detect("a.zip"), "zip")
        self.assertEqual(detect("a.zipmod"), "zip")
        self.assertEqual(detect("a.pack"), "zip")
        self.assertEqual(detect("a.rar"), "rar")
        self.assertEqual(detect("a.7z"), "7z")
        self.assertEqual(detect("a.png"), "unknown")

    def test_unzip(self):
        archive = os.path.join(self.tmp, "pack.zip")
        with zipfile.ZipFile(archive, "w") as handle:
            handle.writestr("dir/file.txt", "hello")
        dest = os.path.join(self.tmp, "out")
        files = unpack(archive, dest)
        self.assertIn("dir/file.txt", files)
        with open(os.path.join(dest, "dir", "file.txt"), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "hello")

    def test_unsupported_raises(self):
        with self.assertRaises(RuntimeError):
            unpack(os.path.join(self.tmp, "a.png"), os.path.join(self.tmp, "out"))


class ModsIndexTests(TempDirTestCase):
    def test_index_scans_and_caches(self):
        make_zipmod(self.tmp, "A.B.zipmod", "A.B", author="Tester")
        make_zipmod(self.tmp, "C.D.zipmod", "C.D", author="Other")
        cache = os.path.join(self.tmp, "cache.json")
        index, scanned = build_index(self.tmp, cache, use_cache=False)
        self.assertEqual(scanned, 2)
        self.assertEqual(set(index), {"A.B", "C.D"})
        self.assertEqual(index["A.B"]["author"], "Tester")
        again, rescanned = build_index(self.tmp, cache, use_cache=True)
        self.assertEqual(rescanned, 0)
        self.assertEqual(set(again), {"A.B", "C.D"})


if __name__ == "__main__":
    unittest.main()
