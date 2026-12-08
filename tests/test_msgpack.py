import unittest

from kktools.msgpack_ext import DecodeError, dumps, loads


class MsgpackRoundTripTests(unittest.TestCase):
    def test_scalars(self):
        for value in (0, 1, 127, 128, 65535, 70000, -1, -32, -33, True, False, None, 1.5):
            self.assertEqual(loads(dumps(value)), value)

    def test_strings(self):
        for value in ("", "a", "x" * 40, "中文名称"):
            self.assertEqual(loads(dumps(value)), value)

    def test_containers(self):
        value = {"a": [1, 2, {"b": "c"}], "d": b"\x00\x01"}
        self.assertEqual(loads(dumps(value)), value)

    def test_bad_tag_raises(self):
        with self.assertRaises(DecodeError):
            loads(b"\xc1")

    def test_negative_fixint(self):
        self.assertEqual(loads(b"\xff"), -1)
        self.assertEqual(loads(b"\xe0"), -32)


if __name__ == "__main__":
    unittest.main()
