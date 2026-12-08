import os
import unittest

from kktools.install import install_card, install_zipmod, plan_card, plan_zipmod
from kktools.mods_index import build_index
from kktools.verify import sha256

from .fixtures import TempDirTestCase, make_zipmod, write_card


class CardInstallTests(TempDirTestCase):
    def setUp(self):
        super().setUp()
        self.game = os.path.join(self.tmp, "Game")
        self.female = os.path.join(self.game, "UserData", "chara", "female")
        self.coordinate = os.path.join(self.game, "UserData", "coordinate")
        os.makedirs(self.female)
        os.makedirs(self.coordinate)

    def test_installs_character_card(self):
        card = write_card(self.tmp, "hero.png", ["A.B"])
        plan = plan_card(card, self.female, self.coordinate)
        self.assertEqual(plan["action"], "install")
        install_card(plan)
        self.assertTrue(os.path.exists(os.path.join(self.female, "hero.png")))
        self.assertEqual(sha256(os.path.join(self.female, "hero.png")), sha256(card))

    def test_second_install_is_idempotent(self):
        card = write_card(self.tmp, "hero.png", ["A.B"])
        install_card(plan_card(card, self.female, self.coordinate))
        plan = plan_card(card, self.female, self.coordinate)
        self.assertEqual(plan["action"], "already-installed")

    def test_coordinate_card_goes_to_coordinate_dir(self):
        card = write_card(self.tmp, "outfit.png", [], coordinate=True)
        plan = plan_card(card, self.female, self.coordinate)
        self.assertTrue(plan["coordinate"])
        self.assertEqual(os.path.dirname(plan["target"]), self.coordinate)

    def test_conflict_policy(self):
        card = write_card(self.tmp, "hero.png", ["A.B"])
        self.female_file = os.path.join(self.female, "hero.png")
        with open(self.female_file, "wb") as handle:
            handle.write(b"old")
        self.assertEqual(plan_card(card, self.female, self.coordinate, "skip")["action"], "skip-conflict")
        self.assertEqual(plan_card(card, self.female, self.coordinate, "overwrite")["action"], "overwrite")
        self.assertEqual(plan_card(card, self.female, self.coordinate, "keep-both")["action"], "install-renamed")

    def test_dry_run_does_not_copy(self):
        card = write_card(self.tmp, "hero.png", ["A.B"])
        plan = plan_card(card, self.female, self.coordinate)
        install_card(plan, dry_run=True)
        self.assertFalse(os.path.exists(plan["target"]))


class ZipmodInstallTests(TempDirTestCase):
    def setUp(self):
        super().setUp()
        self.sideload = os.path.join(self.tmp, "mods", "Sideloader Modpack")
        os.makedirs(self.sideload)

    def test_plan_uses_author_folder(self):
        zipmod = make_zipmod(self.tmp, "A.B.zipmod", "A.B", author="Tester")
        plan = plan_zipmod(zipmod, self.sideload)
        self.assertEqual(plan["guid"], "A.B")
        self.assertEqual(os.path.dirname(plan["target"]), os.path.join(self.sideload, "Tester"))

    def test_install_and_reindex(self):
        zipmod = make_zipmod(self.tmp, "A.B.zipmod", "A.B", author="Tester")
        install_zipmod(plan_zipmod(zipmod, self.sideload))
        index, _ = build_index(os.path.join(self.tmp, "mods"), os.path.join(self.tmp, "idx.json"), use_cache=False)
        self.assertIn("A.B", index)

    def test_second_install_is_idempotent(self):
        zipmod = make_zipmod(self.tmp, "A.B.zipmod", "A.B", author="Tester")
        first = plan_zipmod(zipmod, self.sideload)
        install_zipmod(first)
        second = plan_zipmod(zipmod, self.sideload)
        self.assertEqual(second["action"], "already-installed")

    def test_same_guid_from_other_path_is_flagged(self):
        zipmod = make_zipmod(self.tmp, "A.B.zipmod", "A.B", author="Tester")
        other = os.path.join(self.tmp, "other")
        os.makedirs(other)
        index = {"A.B": {"guid": "A.B", "path": os.path.join(other, "A.B.zipmod")}}
        plan = plan_zipmod(zipmod, self.sideload, index)
        self.assertEqual(plan["action"], "replace-other-version")


if __name__ == "__main__":
    unittest.main()
