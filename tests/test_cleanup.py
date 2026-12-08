"""Tests for the kt/cleanup module."""

import tempfile
import unittest
from pathlib import Path

from kt import cleanup


class CleanupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dl = Path(self.tmp.name) / "downloads"
        self.dl.mkdir()
        self.bench = Path(self.tmp.name) / "benchmarks"
        self.bench.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, path, size=10):
        path.write_bytes(b"x" * size)
        return path

    def test_scan_empty(self):
        self.assertEqual(cleanup.scan(self.dl), [])

    def test_scan_lists_files(self):
        first = self._write(self.dl / "a.zipmod", 5)
        second = self._write(self.dl / "b.png", 7)
        self.assertEqual(set(cleanup.scan(self.dl)), {first, second})

    def test_dry_run_keeps_files(self):
        first = self._write(self.dl / "a.zipmod", 5)
        result = cleanup.run(self.dl, dry_run=True)
        self.assertEqual(result["total_bytes"], 5)
        self.assertFalse(result["deleted"])
        self.assertTrue(first.exists())

    def test_delete_removes_files(self):
        first = self._write(self.dl / "a.zipmod", 5)
        result = cleanup.run(self.dl, dry_run=False)
        self.assertTrue(result["deleted"])
        self.assertFalse(first.exists())

    def test_benchmark_products_included_when_asked(self):
        markdown = self._write(self.bench / "results.md", 3)
        cleanup.run(self.dl, self.bench, include_benchmarks=True, dry_run=False)
        self.assertFalse(markdown.exists())

    def test_benchmark_products_kept_by_default(self):
        markdown = self._write(self.bench / "results.md", 3)
        cleanup.run(self.dl, self.bench, include_benchmarks=False, dry_run=False)
        self.assertTrue(markdown.exists())

    def test_missing_dir_is_empty(self):
        result = cleanup.run(Path(self.tmp.name) / "nope")
        self.assertEqual(result["files"], [])
        self.assertEqual(result["total_bytes"], 0)


if __name__ == "__main__":
    unittest.main()
