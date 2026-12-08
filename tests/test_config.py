"""Tests for the user-level config file."""

import os
import tempfile
import unittest

from kktools import config


class ConfigTests(unittest.TestCase):
    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            config.save_config({"game_root": "D:\\Games\\KKS"}, path)
            self.assertEqual(config.load_config(path), {"game_root": "D:\\Games\\KKS"})

    def test_load_missing_file_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(config.load_config(os.path.join(tmp, "none.json")), {})

    def test_load_invalid_json_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "config.json")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("{broken")
            self.assertEqual(config.load_config(path), {})

    def test_save_creates_missing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "nested", "deep", "config.json")
            config.save_config({"game_root": "X"}, path)
            self.assertTrue(os.path.exists(path))
