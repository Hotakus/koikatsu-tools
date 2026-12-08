import base64
import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from kt import kkget


def _bepis_handlers(file_bytes):
    card_hash = base64.b64encode(hashlib.sha256(file_bytes).digest()).decode()

    def fake_http(url, data=None, headers=None, timeout=90):
        if "/api/frontend/card" in url:
            return json.dumps({"data": {"sha256CardHash": card_hash}}).encode(), {}
        if "/card/full/" in url:
            return file_bytes, {}
        raise AssertionError("unexpected url: " + url)

    return fake_http


class DownloadTests(unittest.TestCase):
    def test_rejects_unknown_host(self):
        with self.assertRaises(ValueError):
            kkget.download("https://example.com/a.png")

    def test_rejects_unrecognised_url(self):
        with self.assertRaises(ValueError):
            kkget.download("https://t.me/KKDOC")

    def test_telegram_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(kkget, "_tg_download", return_value=(b"data", "a.png")):
            result = kkget.download("https://t.me/KKDOC/3249", out_dir=tmp)
        self.assertEqual(result["bytes"], 4)
        self.assertEqual(result["mirror"], "telegramdownload.org")
        self.assertTrue(os.path.basename(result["path"]) == "a.png")

    def test_telegram_mirror_fallback(self):
        side = [kkget.MirrorError("busy"), (b"ok", "b.bin")]
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(kkget, "_tg_download", side_effect=side):
            result = kkget.download("https://t.me/KKDOC/3249", out_dir=tmp)
        self.assertEqual(result["mirror"], "tg.i-c-a.su")
        self.assertFalse(result["verified"])

    def test_all_mirrors_fail(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(kkget, "_tg_download", side_effect=kkget.MirrorError("down")):
            with self.assertRaises(ValueError):
                kkget.download("https://t.me/KKDOC/3249", out_dir=tmp)

    def test_bepis_dispatch_verifies_hash(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(kkget, "_http", side_effect=_bepis_handlers(b"PNGDATA")):
            result = kkget.download("https://db.bepis.moe/koikatsu/view/402685", out_dir=tmp)
        self.assertTrue(result["verified"])
        self.assertTrue(result["path"].endswith("KK_402685.png"))

    def test_bepis_hash_mismatch_is_unverified(self):
        def fake_http(url, data=None, headers=None, timeout=90):
            if "/api/frontend/card" in url:
                return json.dumps({"data": {"sha256CardHash": "AAAA"}}).encode(), {}
            return b"PNGDATA", {}

        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(kkget, "_http", side_effect=fake_http):
            result = kkget.download("https://db.bepis.moe/koikatsu/view/402685", out_dir=tmp)
        self.assertFalse(result["verified"])

    def test_kkarchive_follows_tg_link(self):
        page = '<a href="https://t.me/KK_archive_modlibrary/8983">下载</a>'
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(kkget.net, "fetch_text", return_value=page), \
                patch.object(kkget, "_tg_download", return_value=(b"zip", "x.zipmod")):
            result = kkget.download("https://koikatsucards.com/mod_library/8156-x", out_dir=tmp)
        self.assertTrue(result["path"].endswith("x.zipmod"))

    def test_existing_file_needs_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(kkget, "_tg_download", return_value=(b"one", "a.bin")):
            kkget.download("https://t.me/KKDOC/3249", out_dir=tmp)
            with self.assertRaises(ValueError):
                kkget.download("https://t.me/KKDOC/3249", out_dir=tmp)
            result = kkget.download("https://t.me/KKDOC/3249", out_dir=tmp, overwrite=True)
        self.assertEqual(result["bytes"], 3)

    def test_unknown_mirror_rejected(self):
        with self.assertRaises(ValueError):
            kkget.download("https://t.me/KKDOC/3249", mirror="mirror.example")


if __name__ == "__main__":
    unittest.main()
