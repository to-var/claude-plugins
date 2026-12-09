"""Moving the data folder from <config>/customize to <config>/tovar-customize."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (puts tools/ on the path)
from engine import move


class MoveOldData(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = Path(self.tmp.name)
        self.old = self.config / "customize"
        self.new = self.config / "tovar-customize"

    def tearDown(self):
        self.tmp.cleanup()

    def test_old_folder_moves_with_backup(self):
        (self.old / "active").mkdir(parents=True)
        (self.old / "active" / "tips.json").write_text("[]", encoding="utf-8")
        report = move.move_old_data(self.config)
        self.assertTrue((self.new / "active" / "tips.json").is_file())
        self.assertFalse(self.old.exists())
        backups = list((self.new / "backups").glob("before-rename-*"))
        self.assertEqual(len(backups), 1)
        self.assertTrue((backups[0] / "active" / "tips.json").is_file())
        self.assertIn("tovar-customize", report)

    def test_nothing_to_move(self):
        self.assertIsNone(move.move_old_data(self.config))

    def test_both_exist_moves_nothing(self):
        self.old.mkdir()
        (self.old / "a.txt").write_text("old", encoding="utf-8")
        self.new.mkdir()
        report = move.move_old_data(self.config)
        self.assertTrue((self.old / "a.txt").is_file())
        self.assertFalse((self.new / "a.txt").exists())
        self.assertIn("Both", report)

    def test_tips_file_rewritten_only_when_it_points_inside(self):
        self.old.mkdir()
        inside = str(self.old / "active" / "tips.json")
        settings = {"spinnerTipsOverride": {"tipsFile": inside, "label": "x"},
                    "other": {"tipsFile": "C:/elsewhere/tips.json"}}
        (self.config / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        move.move_old_data(self.config)
        after = json.loads((self.config / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(after["spinnerTipsOverride"]["tipsFile"],
                         str(self.new / "active" / "tips.json"))
        self.assertEqual(after["other"]["tipsFile"], "C:/elsewhere/tips.json")

    def test_failed_move_keeps_old_folder(self):
        self.old.mkdir()
        (self.old / "a.txt").write_text("old", encoding="utf-8")
        with mock.patch.object(move.os, "replace", side_effect=OSError("locked")):
            report = move.move_old_data(self.config)
        self.assertTrue((self.old / "a.txt").is_file())
        self.assertIn("locked", report)


    def test_a_leftover_staging_folder_with_the_same_name_does_not_block_the_move(self):
        self.old.mkdir()
        (self.old / "a.txt").write_text("old", encoding="utf-8")
        with mock.patch.object(move.time, "strftime", return_value="20260101-000000"):
            (self.config / ".tovar-customize-backup-20260101-000000").mkdir()
            report = move.move_old_data(self.config)
        self.assertTrue((self.new / "a.txt").is_file(), report)

    def test_settings_keep_their_own_formatting_and_get_a_backup(self):
        self.old.mkdir()
        inside = str(self.old / "active" / "tips.json")
        text = '{"spinnerTipsOverride":{"tipsFile":' + json.dumps(inside) + ',"label":"x"},  "theme":"dark"}'
        (self.config / "settings.json").write_text(text, encoding="utf-8")
        move.move_old_data(self.config)
        after = (self.config / "settings.json").read_text(encoding="utf-8")
        self.assertEqual(after, text.replace(json.dumps(inside), json.dumps(str(self.new / "active" / "tips.json"))))
        saved = list((self.new / "backups").glob("before-rename-*/settings.json"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].read_text(encoding="utf-8"), text)


if __name__ == "__main__":
    unittest.main()
