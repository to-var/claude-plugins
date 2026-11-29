"""Custom content for one part: it wins over the part's set until it is cleared."""
import json
import unittest

from helpers import Case, run_part, run_set, sample_theme

from engine import CustomizeError, sets


class CustomCase(Case):
    def setUp(self):
        super().setUp()
        run_set("create", "one", file=str(self.draft(sample_theme("One"))))

    def custom(self, area, data, **options):
        return run_part(area, "custom", file=str(self.draft(data, name="custom.json")), **options)


class CustomTest(CustomCase):
    def test_custom_wins_over_the_set_and_clear_goes_back(self):
        run_part("spinner", "use", "one")
        self.custom("spinner", ["Brewing", "Stirring"])
        self.assertEqual(self.settings()["spinnerVerbs"], {"mode": "replace", "verbs": ["Brewing", "Stirring"]})
        section = self.master()["spinner"]
        self.assertEqual((section["set"], section["custom"]), ("one", ["Brewing", "Stirring"]))
        run_part("spinner", "clear")
        self.assertEqual(self.settings()["spinnerVerbs"]["verbs"][0], "Verb 0")
        self.assertIsNone(self.master()["spinner"]["custom"])

    def test_use_clears_the_custom_content(self):
        self.custom("startup", ["Hello"])
        run_part("startup", "use", "one")
        self.assertEqual(self.settings()["companyAnnouncements"][0], "Line 0")
        self.assertIsNone(self.master()["startup"]["custom"])

    def test_custom_without_a_set_and_clear_turns_the_part_off(self):
        (self.config / "settings.json").write_text('{"companyAnnouncements": ["Mine"]}', encoding="utf-8")
        self.custom("startup", ["Hello"])
        self.assertEqual(self.settings()["companyAnnouncements"], ["Hello"])
        run_part("startup", "clear")
        self.assertEqual(self.settings()["companyAnnouncements"], ["Mine"])

    def test_off_drops_both_the_set_and_the_custom_content(self):
        run_part("spinner", "use", "one")
        self.custom("spinner", ["Brewing"])
        run_part("spinner", "off")
        section = self.master()["spinner"]
        self.assertEqual((section["set"], section["custom"]), (None, None))
        self.assertNotIn("spinnerVerbs", self.settings())

    def test_clear_with_nothing_custom_changes_nothing(self):
        run_part("spinner", "use", "one")
        result = run_part("spinner", "clear")
        self.assertIn("Nothing changed", result.message)
        self.assertEqual(self.master()["spinner"]["set"], "one")

    def test_custom_tips_get_the_plugin_tips_and_their_own_label(self):
        run_part("tips", "use", "one")
        self.custom("tips", {"label": "Mine", "items": ["A fact", sets.plugin_tips("Old")[1]]})
        self.assertEqual(self.read_json(self.tips_file), sets.plugin_tips("One") + ["A fact"])
        self.assertEqual(self.settings()["spinnerTipsOverride"]["label"], "Mine")
        run_part("tips", "clear")
        self.assertEqual(self.settings()["spinnerTipsOverride"]["label"], "Holocron")
        self.assertIsNone(self.master()["tips"]["label"])

    def test_custom_tips_without_a_label_keep_the_label_of_the_set(self):
        run_part("tips", "use", "one")
        self.custom("tips", ["A fact"])
        self.assertEqual(self.settings()["spinnerTipsOverride"]["label"], "Holocron")

    def test_custom_tips_with_no_set_at_all(self):
        self.custom("tips", ["A fact"])
        tips = self.read_json(self.tips_file)
        self.assertEqual(tips, sets.plugin_tips("custom") + ["A fact"])
        self.assertEqual(self.settings()["spinnerTipsOverride"]["label"], "Tip")

    def test_custom_agent_names(self):
        self.custom("agent-names", ["Ann", "Pokémon"])
        self.assertEqual(self.read_json(self.names_file), ["Ann", "Pokémon"])

    def test_dry_run_writes_nothing(self):
        result = self.custom("spinner", ["Brewing"], dry_run=True)
        self.assertIn("Dry run", result.message)
        self.assertTrue(any("Brewing" in line for line in result.lines))
        self.assertFalse((self.config / "settings.json").exists())
        self.assertFalse((self.home / "settings.json").exists())

    def test_the_command_line_takes_custom_content(self):
        done = self.run_cli("spinner", "custom", "--file", str(self.draft(["Brewing"], name="c.json")))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.settings()["spinnerVerbs"]["verbs"], ["Brewing"])


class CustomRulesTest(CustomCase):
    def assert_refused(self, area, data, message):
        with self.assertRaisesRegex(CustomizeError, message):
            self.custom(area, data)
        self.assertFalse((self.config / "settings.json").exists())
        self.assertFalse((self.home / "settings.json").exists())

    def test_bad_content_is_refused_with_the_reason(self):
        for area, data, message in (
                ("spinner", [], "at least 1"),
                ("spinner", "Brewing", "needs a list"),
                ("spinner", {"label": "x"}, "needs a list"),
                ("spinner", ["a" * 31], "longer than 30"),
                ("spinner", ["a", "a"], "repeated"),
                ("startup", [""], "non-empty text"),
                ("startup", ["a" * 91], "longer than 90"),
                ("tips", ["a" * 91], "longer than 90"),
                ("tips", {"label": " ", "items": ["a"]}, "label"),
                ("tips", {"label": "x"}, "needs a list"),
                ("tips", {"items": ["a"], "extra": 1}, "extra"),
                ("agent-names", ["a" * 21], "longer than 20"),
                ("agent-names", [sets.plugin_tips("x")[0], 3], "non-empty text")):
            with self.subTest(area=area, data=data):
                self.assert_refused(area, data, message)

    def test_it_needs_a_file(self):
        with self.assertRaisesRegex(CustomizeError, "--file"):
            run_part("spinner", "custom")
        with self.assertRaisesRegex(CustomizeError, "not found"):
            run_part("spinner", "custom", file=str(self.tmp / "missing.json"))
        path = self.tmp / "bad.json"
        path.write_text("{oops", encoding="utf-8")
        with self.assertRaisesRegex(CustomizeError, "not valid JSON"):
            run_part("spinner", "custom", file=str(path))

    def test_all_has_no_custom_action(self):
        with self.assertRaisesRegex(CustomizeError, "Unknown all action"):
            run_part("all", "custom", file=str(self.draft(["a"], name="c.json")))


if __name__ == "__main__":
    unittest.main()
