import os
import unittest

from kktools.deps import check_card, check_cards, check_mod_ids


class DependencyTests(unittest.TestCase):
    INDEX = {"A.B": {"guid": "A.B", "path": "x"}, "C.D": {"guid": "C.D", "path": "y"}}

    def test_all_present(self):
        result = check_mod_ids(["A.B", "C.D"], self.INDEX)
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["present"], ["A.B", "C.D"])

    def test_missing_reported(self):
        result = check_mod_ids(["A.B", "E.F"], self.INDEX)
        self.assertEqual(result["missing"], ["E.F"])

    def test_empty(self):
        self.assertEqual(check_mod_ids([], self.INDEX), {"present": [], "missing": []})


class CardDependencyTests(unittest.TestCase):
    def test_card_with_missing_mod(self):
        from .fixtures import write_card

        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = write_card(tmp, "c.png", ["A.B", "Z.Z"])
            report = check_card(path, {"A.B": {}})
            self.assertEqual(report["missing"], ["Z.Z"])
            self.assertEqual(report["total"], 2)
            self.assertFalse(report["present"] == [])
            self.assertEqual(report["present"], ["A.B"])

    def test_check_cards_ok_flag(self):
        from .fixtures import write_card

        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            good = write_card(tmp, "a.png", ["A.B"])
            bad = write_card(tmp, "b.png", ["Q.Q"])
            index = {"A.B": {}}
            result = check_cards([good, bad], index)
            self.assertFalse(result["ok"])
            self.assertEqual(result["cards"][1]["missing"], ["Q.Q"])


if __name__ == "__main__":
    unittest.main()
