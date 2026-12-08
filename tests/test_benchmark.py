import csv
import os
import tempfile
import unittest
import unittest.mock

from kktools.benchmark import score_rows, write_csv, write_markdown


def make_row(name, size_mb, total_ms):
    return {"card": name, "category": "character", "size_mb": size_mb, "total_ms": total_ms}


class ScoreRowsTest(unittest.TestCase):
    def setUp(self):
        self.rows = [
            make_row("big.png", 100.0, 10000.0),    # 100 ms/MB
            make_row("mid.png", 10.0, 2000.0),      # 200 ms/MB
            make_row("small.png", 1.0, 1000.0),     # 1000 ms/MB
        ]

    def test_score_is_based_on_ms_per_mb(self):
        rows = score_rows(self.rows, "score", "asc")
        by_name = {row["card"]: row for row in rows}
        self.assertAlmostEqual(by_name["big.png"]["ms_per_mb"], 100.0)
        self.assertAlmostEqual(by_name["big.png"]["score"], 100.0)
        self.assertAlmostEqual(by_name["small.png"]["score"], 0.0)
        self.assertAlmostEqual(by_name["mid.png"]["score"], 100.0 * (1000.0 - 200.0) / 900.0, places=1)

    def test_default_order_puts_worst_first(self):
        rows = score_rows(self.rows, "score", "asc")
        self.assertEqual([row["card"] for row in rows], ["small.png", "mid.png", "big.png"])

    def test_desc_puts_best_first(self):
        rows = score_rows(self.rows, "score", "desc")
        self.assertEqual([row["card"] for row in rows], ["big.png", "mid.png", "small.png"])

    def test_sort_by_total_ignores_size(self):
        rows = score_rows(self.rows, "total", "asc")
        self.assertEqual([row["card"] for row in rows], ["small.png", "mid.png", "big.png"])

    def test_unknown_sort_key_raises(self):
        with self.assertRaises(ValueError):
            score_rows(self.rows, "nope")

    def test_unknown_order_raises(self):
        with self.assertRaises(ValueError):
            score_rows(self.rows, "score", "sideways")

    def test_equal_ratios_do_not_crash(self):
        rows = score_rows([make_row("a.png", 10.0, 1000.0), make_row("b.png", 20.0, 2000.0)])
        self.assertEqual({row["score"] for row in rows}, {0.0})


class WritersTest(unittest.TestCase):
    def test_write_csv_and_markdown(self):
        rows = score_rows(
            [
                {**make_row("a.png", 10.0, 1000.0), "category": "character"},
                {**make_row("b.png", 5.0, 500.0), "category": "coordinate"},
            ]
        )
        meta = {
            "game": "E:\\KKS",
            "total_s": 1.23,
            "repeat": 1,
            "n_character": 1,
            "n_coordinate": 1,
            "sort": "score",
            "order": "asc",
            "mods_index": {"cold_s": 1.0, "warm_s": 0.1},
            "unpack": {"sample": "x.zipmod", "seconds": 0.01},
        }
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "results.csv")
            md_path = os.path.join(tmp, "results.md")
            write_csv(rows, csv_path)
            write_markdown(rows, meta, md_path)
            with open(csv_path, encoding="utf-8-sig") as handle:
                header = next(csv.reader(handle))
            self.assertIn("ms_per_mb", header)
            self.assertIn("score", header)
            with open(md_path, encoding="utf-8") as handle:
                text = handle.read()
            self.assertIn("Score", text)
            self.assertIn("1.23 s", text)
            self.assertIn("a.png", text)
            self.assertIn("b.png", text)


class DefaultGameTest(unittest.TestCase):
    def test_env_variable_wins(self):
        from kktools import benchmark

        with unittest.mock.patch.dict(os.environ, {"KKTOOLS_GAME": r"E:\KKS"}):
            self.assertEqual(benchmark.default_game(), r"E:\KKS")

    def test_falls_back_to_builtin(self):
        from kktools import benchmark

        with unittest.mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(benchmark.default_game(), benchmark.DEFAULT_GAME)


if __name__ == "__main__":
    unittest.main()
