import unittest

from kktools.card import CardError, read_card
from kktools.verify import card_is_complete, png_is_complete, verify_card

from .fixtures import PNG_STUB, TempDirTestCase, write_card, make_card


class CardParseTests(TempDirTestCase):
    def test_reads_blocks_and_mod_ids(self):
        path = write_card(self.tmp, "card.png", ["A.B", "C.D", "A.B"])
        card = read_card(path)
        self.assertTrue(card["is_card"])
        self.assertFalse(card["is_coordinate"])
        self.assertEqual(card["blocks"][0]["name"], "KKEx")
        self.assertEqual(card["mod_ids"], ["A.B", "C.D"])

    def test_detects_coordinate_card(self):
        path = write_card(self.tmp, "coord.png", [], coordinate=True)
        card = read_card(path)
        self.assertTrue(card["is_coordinate"])
        self.assertFalse(card["is_card"])

    def test_rejects_non_png(self):
        path = self.tmp + "/bad.png"
        with open(path, "wb") as handle:
            handle.write(b"not a png")
        with self.assertRaises(CardError):
            read_card(path)


class CardVerifyTests(TempDirTestCase):
    def test_plain_png_is_complete(self):
        self.assertTrue(png_is_complete(PNG_STUB))

    def test_truncated_png_is_incomplete(self):
        self.assertFalse(png_is_complete(PNG_STUB[:-4]))

    def test_card_payload_is_detected(self):
        data = make_card(["X.Y"])
        self.assertTrue(card_is_complete(data))
        self.assertFalse(png_is_complete(data))

    def test_verify_card_report(self):
        path = write_card(self.tmp, "card.png", ["X.Y"])
        report = verify_card(path)
        self.assertTrue(report["card_complete"])
        self.assertFalse(report["png_complete"])
        self.assertEqual(len(report["sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
