"""Tests for CLI wiring: install should refresh the guid index immediately."""

import contextlib
import io
import json
import os
import unittest

from kt import cli
from tests.fixtures import TempDirTestCase, make_zipmod


class InstallRefreshTests(TempDirTestCase):
    def _run(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(argv)
        return code, out.getvalue()

    def test_install_zipmod_refreshes_index(self):
        game = self.tmp
        os.makedirs(os.path.join(game, "mods"))
        pool = os.path.join(self.tmp, "pool")
        os.makedirs(pool)
        zipmod = make_zipmod(pool, "a.zipmod", "tester.mod.a")
        index_path = os.path.join(self.tmp, "index.json")
        code, out = self._run(["install", "--zipmods", zipmod, "--game", game, "--read-index", index_path])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["zipmods"][0]["guid"], "tester.mod.a")
        self.assertIn("index_refreshed", payload)
        with open(index_path, encoding="utf-8") as handle:
            index = json.load(handle)
        self.assertIn("tester.mod.a", index)

    def test_dry_run_does_not_refresh(self):
        game = self.tmp
        os.makedirs(os.path.join(game, "mods"))
        pool = os.path.join(self.tmp, "pool")
        os.makedirs(pool)
        zipmod = make_zipmod(pool, "a.zipmod", "tester.mod.a")
        index_path = os.path.join(self.tmp, "index.json")
        code, out = self._run(
            ["install", "--zipmods", zipmod, "--game", game, "--read-index", index_path, "--dry-run"]
        )
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertNotIn("index_refreshed", payload)
        self.assertFalse(os.path.exists(index_path))


if __name__ == "__main__":
    unittest.main()
