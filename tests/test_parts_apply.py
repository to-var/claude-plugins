"""Applying a whole set to settings.json and turning it off."""
import json
import unittest

from tovar_helpers import TovarCase, run_part, run_set, sample_theme
from engine import TovarError, files, parts, sets


class ApplyTest(TovarCase):
    def setUp(self):
        super().setUp()
        run_set("create", "one", file=str(self.draft(sample_theme("One"))))
        run_set("create", "two", file=str(self.draft(sample_theme("Two"), name="two.json")))

    def apply(self, name="one", **options):
        return run_part("all", "apply", name, **options)

    def off(self):
        return run_part("all", "off")

    def test_apply_writes_the_three_keys_the_tips_and_names(self):
        result = self.apply()
        settings = self.settings()
        self.assertEqual(settings["spinnerVerbs"], {"mode": "replace", "verbs": [f"Verb {i}" for i in range(40)]})
        self.assertEqual(len(settings["companyAnnouncements"]), 20)
        self.assertEqual(settings["spinnerTipsOverride"], {"tipsFile": str(self.tips_file), "label": "Holocron"})
        self.assertEqual(len(self.read_json(self.tips_file)), 20)
        self.assertEqual(self.read_json(self.names_file)[0], "Name 0")
        self.assertEqual(self.master()["spinner"]["set"], "one")
        self.assertIn("Restart", result.message)

    def test_apply_keeps_its_files_in_the_customize_folder(self):
        self.apply()
        self.assertFalse((self.data / "active").exists())
        self.assertFalse((self.data / "state.json").exists())
        self.assertEqual(sorted(p.name for p in (self.home / "active").iterdir()),
                         ["agent-names.json", "tips.json"])

    def test_apply_keeps_other_settings_and_key_order(self):
        (self.config / "settings.json").write_text(
            '{\n  "zeta": 1,\n  "model": "opus",\n  "spinnerVerbs": {"mode": "append", "verbs": ["x"]},\n  "alpha": 2\n}\n',
            encoding="utf-8")
        self.apply()
        settings = self.settings()
        self.assertEqual(list(settings)[:4], ["zeta", "model", "spinnerVerbs", "alpha"])
        self.assertEqual((settings["zeta"], settings["model"], settings["alpha"]), (1, "opus", 2))

    def test_apply_backs_up_the_settings_file(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        result = self.apply()
        self.assertIn("Backup:", result.lines[-1])
        files.restore(files.list_backups()[0]["name"])
        self.assertEqual(self.settings(), {"model": "opus"})
        self.assertFalse(self.tips_file.exists())
        self.assertFalse(self.names_file.exists())

    def test_apply_dry_run_changes_nothing(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        result = self.apply(dry_run=True)
        self.assertIn("Dry run", result.message)
        self.assertEqual(self.settings(), {"model": "opus"})
        self.assertFalse(self.home.joinpath("active").exists())
        self.assertFalse((self.home / "settings.json").exists())

    def test_apply_with_invalid_settings_stops_and_changes_nothing(self):
        (self.config / "settings.json").write_text("{oops", encoding="utf-8")
        with self.assertRaises(TovarError):
            self.apply()
        self.assertEqual((self.config / "settings.json").read_text(encoding="utf-8"), "{oops")
        self.assertFalse((self.home / "active").exists())
        self.assertFalse((self.home / "settings.json").exists())

    def test_apply_creates_the_settings_file_when_missing(self):
        self.apply()
        self.assertIn("spinnerVerbs", self.settings())

    def test_apply_twice_changes_nothing_the_second_time(self):
        self.apply()
        before = (self.config / "settings.json").read_bytes()
        result = self.apply()
        self.assertEqual((self.config / "settings.json").read_bytes(), before)
        self.assertEqual(result.lines, [])

    def test_switching_sets_replaces_the_values(self):
        self.apply("one")
        self.apply("two")
        self.assertEqual(parts.users("two"), ["spinner", "tips", "startup", "agentNames"])
        self.assertEqual(parts.users("one"), [])
        self.assertEqual(len(self.read_json(self.tips_file)), 20)
        self.assertIn("Subagents get Two names.", self.read_json(self.tips_file)[4])

    def test_off_removes_only_the_three_keys(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        self.apply()
        result = self.off()
        self.assertEqual(self.settings(), {"model": "opus"})
        self.assertIsNone(self.master()["spinner"]["set"])
        self.assertFalse(self.names_file.exists())
        self.assertIn("Off", result.message)

    def test_off_when_nothing_is_active_changes_nothing(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        result = self.off()
        self.assertIn("Nothing changed", result.message)
        self.assertFalse((self.config / "customize" / "backups").exists())

    def test_off_leaves_values_that_customize_did_not_write(self):
        other = {"spinnerVerbs": {"mode": "replace", "verbs": ["x"]},
                 "spinnerTipsOverride": {"tipsFile": "/elsewhere/tips.json", "label": "Other"}}
        (self.config / "settings.json").write_text(json.dumps(other), encoding="utf-8")
        result = self.off()
        self.assertIn("Nothing changed", result.message)
        self.assertEqual(self.settings(), other)

    def test_the_sets_in_use_follow_a_restore(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        self.apply()
        files.restore(files.list_backups()[0]["name"])
        self.assertEqual(parts.users("one"), [])
        self.assertFalse(any(r["active"] for r in run_set("list").data))
        self.assertIn("Nothing changed", self.off().message)

    def test_apply_an_unknown_set_is_a_clear_error(self):
        with self.assertRaises(TovarError):
            self.apply("nope")

    def test_restore_to_a_different_set_brings_its_files_back(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        self.apply("one")
        self.apply("two")
        files.restore(files.list_backups()[0]["name"])        # the backup taken just before "two"
        self.assertEqual([r["name"] for r in run_set("list").data if r["active"]], ["one"])
        self.assertIn("Subagents get One names.", self.read_json(self.tips_file)[4])
        self.off()
        self.assertEqual(self.settings(), {"model": "opus"})

    def test_a_settings_file_that_points_at_another_folder_is_not_ours(self):
        other = {"spinnerTipsOverride": {"tipsFile": str(self.data / "active" / "theme" / "tips.json")}}
        (self.config / "settings.json").write_text(json.dumps(other), encoding="utf-8")
        self.assertIn("Nothing changed", self.off().message)
        self.assertEqual(self.settings(), other)

    def test_the_plugin_tips_speak_of_sets(self):
        self.apply()
        tips = self.read_json(self.tips_file)[:5]
        self.assertEqual(tips, sets.plugin_tips("One"))
        text = " ".join(tips).lower()
        self.assertNotIn("theme", text)
        self.assertNotIn("data folder", text)
        self.assertTrue(all(sets.PLUGIN_TIP.match(t) for t in tips))
        self.assertTrue(all(len(t) <= 90 for t in sets.plugin_tips("a" * 40)[:4]))

    def test_the_five_plugin_tips(self):
        tips = sets.plugin_tips("Star Wars")
        self.assertEqual(tips, [
            "Run /customize:undo to put your settings back the way they were.",
            "customize keeps your sets in one folder, not scattered in settings.json.",
            "Applying a set backs up your settings first.",
            "You can mix sets: spinner, tips, startup and agent names each take one.",
            "Subagents get Star Wars names. Check the task list.",
        ])
        self.assertTrue(all(sets.PLUGIN_TIP.match(t) for t in tips))

    def test_the_plugin_tips_of_earlier_versions_are_still_recognised(self):
        for tip in ("Run /tovar-core:undo to put your settings back the way they were.",
                    "customize keeps every set in its own folder, not scattered in settings.json.",
                    "Applying a set backs up your settings before it changes anything.",
                    "Run /tovar-themes-movies:off to put these settings back the way they were.",
                    "Every theme setting lives in its plugin folder, not scattered in settings.json.",
                    "/tovar-themes-movies:on backs up your settings before it changes anything.",
                    "Turning on another theme turns this one off.",
                    "tovar keeps every theme in its own data folder, not scattered in settings.json.",
                    "Applying a tovar theme backs up your settings before it changes anything.",
                    "Only one tovar theme is active at a time."):
            self.assertTrue(sets.PLUGIN_TIP.match(tip), tip)


if __name__ == "__main__":
    unittest.main()
