"""Actions on saved sets: create, update, delete, read, show, check, export and list."""
import json
import unittest

from helpers import Case, ns, run_part, sample_theme, write_old_theme
from engine import CustomizeError, sets


def add_example(case, name, display="Example Theme"):
    """Put a saved set into the examples folder, the way a shipped example looks."""
    path = case.examples / "sets" / name / "set.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(sets.set_text(sample_theme(display)), encoding="utf-8")


def saved(case, name=""):
    """The folder of your saved set, or of all of them."""
    return case.config / "customize" / "sets" / name


class RulesTest(Case):
    def test_a_valid_draft_has_no_problems_once_normalized(self):
        self.assertEqual(sets.problems(sets.normalize(sample_theme())), [])

    def test_normalize_adds_five_plugin_tips_first_and_keeps_facts(self):
        tips = sets.normalize(sample_theme())["tips"]
        self.assertEqual(len(tips), 20)
        self.assertEqual(tips[:5], sets.plugin_tips("Star Wars"))
        self.assertEqual(tips[5:], [f"Fact {i}" for i in range(15)])
        self.assertTrue(all(len(t) <= 90 for t in tips))

    def test_normalize_swaps_old_plugin_tips_for_fresh_ones(self):
        old = ["Subagents get Movies names. Check the task list.",
               "Run /tovar-themes-movies:off to put these settings back the way they were.",
               "Every theme setting lives in its plugin folder, not scattered in settings.json.",
               "/tovar-themes-movies:on backs up your settings before it changes anything.",
               "Turning on another theme turns this one off."]
        draft = sample_theme("Star Wars", tips=old + [f"Fact {i}" for i in range(15)])
        tips = sets.normalize(draft)["tips"]
        self.assertEqual(tips[:5], sets.plugin_tips("Star Wars"))
        self.assertEqual(len(tips), 20)

    def test_problems_lists_every_broken_rule(self):
        broken = sets.normalize(sample_theme(
            tipsLabel=" ", verbs=["a" * 31] + ["v"] * 38, names=["Neo", "Neo"], announcements=[""] * 20))
        text = "\n".join(sets.problems(broken))
        self.assertIn("tipsLabel is empty", text)
        self.assertIn("verbs: needs 40, has 39", text)
        self.assertIn("verbs: longer than 30", text)
        self.assertIn("verbs: repeated: v", text)
        self.assertIn("names: needs at least 100, has 2", text)
        self.assertIn("names: repeated: Neo", text)
        self.assertIn("announcements: every item must be non-empty text", text)


class CreateTest(Case):
    def create(self, name="star-wars", **options):
        return sets.run(ns("create", name, file=str(self.draft()), **options))

    def test_create_saves_one_set_file_and_reading_adds_plugin_tips(self):
        result = self.create()
        folder = saved(self, "star-wars")
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["set.json"])
        read = sets.read_item(folder)
        self.assertEqual(read["display"], "Star Wars")
        self.assertEqual(len(read["tips"]), 20)
        data = self.read_json(folder / "set.json")
        self.assertEqual(data["tips"], {"label": "Holocron", "items": [f"Fact {i}" for i in range(15)]})
        self.assertEqual(data["spinner"], [f"Verb {i}" for i in range(40)])
        self.assertIn("Saved set 'star-wars'", result.message)

    def test_create_refuses_a_taken_name_and_bad_names(self):
        self.create()
        with self.assertRaises(CustomizeError):
            self.create()
        with self.assertRaises(CustomizeError):
            self.create("Bad Name")

    def test_create_with_problems_saves_nothing_and_lists_them(self):
        path = self.draft(sample_theme(names=["Neo"]), name="short.json")
        with self.assertRaises(CustomizeError) as caught:
            sets.run(ns("create", "thin", file=str(path)))
        self.assertIn("names: needs at least 100, has 1", str(caught.exception))
        self.assertFalse(saved(self, "thin").exists())

    def test_create_needs_a_source_and_refuses_two(self):
        with self.assertRaises(CustomizeError):
            sets.run(ns("create", "x"))
        with self.assertRaises(CustomizeError):
            sets.run(ns("create", "x", file=str(self.draft()), from_="star-wars"))

    def test_create_from_an_example_copies_it(self):
        add_example(self, "movies", "Movies")
        sets.run(ns("create", "my-movies", from_="movies"))
        self.assertEqual(sets.read_item(saved(self, "my-movies"))["display"], "Movies")

    def test_create_dry_run_writes_nothing(self):
        result = self.create(dry_run=True)
        self.assertIn("Dry run", result.message)
        self.assertFalse(saved(self).exists())

    def test_create_takes_a_theme_folder_a_settings_file_and_a_theme_json(self):
        self.create()
        old = self.tmp / "old"
        write_old_theme(old, sets.normalize(sample_theme()))
        sets.run(ns("create", "from-set", file=str(saved(self, "star-wars"))))
        sets.run(ns("create", "from-folder", file=str(old)))
        sets.run(ns("create", "from-settings", file=str(old / "settings.json")))
        as_json = self.tmp / "theme.json"
        as_json.write_text(json.dumps(sample_theme("Loose")), encoding="utf-8")
        sets.run(ns("create", "from-json", file=str(as_json)))
        for name in ("from-set", "from-folder", "from-settings"):
            self.assertEqual(sets.read_item(saved(self, name))["names"][0], "Name 0")
        self.assertEqual(sets.read_item(saved(self, "from-json"))["display"], "Loose")

    def test_a_settings_file_without_names_is_reported_not_half_saved(self):
        lone = self.tmp / "lone"
        write_old_theme(lone, sets.normalize(sample_theme()))
        (lone / "extras.json").unlink()
        with self.assertRaises(CustomizeError) as caught:
            sets.run(ns("create", "no-names", file=str(lone)))
        self.assertIn("names: needs at least 100, has 0", str(caught.exception))
        self.assertFalse(saved(self, "no-names").exists())

    def test_accents_survive_create_read_and_export(self):
        names = [f"Pokémon {i}" for i in range(100)]
        path = self.draft(sample_theme("Pokémon", names=names), name="poke.json")
        sets.run(ns("create", "poke", file=str(path)))
        self.assertEqual(sets.read_item(saved(self, "poke"))["names"][0], "Pokémon 0")
        sets.run(ns("export", "poke", to=str(self.tmp / "out")))
        self.assertIn("Pokémon", (self.tmp / "out" / "set.json").read_text(encoding="utf-8"))


class ChangeTest(Case):
    def setUp(self):
        super().setUp()
        sets.run(ns("create", "mine", file=str(self.draft())))
        add_example(self, "movies", "Movies")

    def test_update_replaces_your_theme_and_backs_up(self):
        newer = self.draft(sample_theme("Renamed"), name="new.json")
        result = sets.run(ns("update", "mine", file=str(newer)))
        self.assertEqual(sets.read_item(saved(self, "mine"))["display"], "Renamed")
        self.assertIn("Backup:", result.lines[-1])

    def test_update_refuses_examples(self):
        with self.assertRaises(CustomizeError):
            sets.run(ns("update", "movies", file=str(self.draft())))

    def test_update_of_a_set_in_use_says_to_use_it_again(self):
        run_part("spinner", "use", "mine")
        result = sets.run(ns("update", "mine", file=str(self.draft(sample_theme("Again"), name="a.json"))))
        self.assertIn("use it again", result.message)

    def test_delete_removes_yours_and_refuses_examples(self):
        sets.run(ns("delete", "mine"))
        self.assertFalse(saved(self, "mine").exists())
        with self.assertRaises(CustomizeError):
            sets.run(ns("delete", "movies"))

    def test_delete_of_a_set_in_use_is_refused(self):
        run_part("startup", "use", "mine")
        with self.assertRaises(CustomizeError) as caught:
            sets.run(ns("delete", "mine"))
        self.assertIn("in use (startup)", str(caught.exception))
        self.assertIn("turn it off", str(caught.exception))
        self.assertTrue(saved(self, "mine").exists())
        run_part("startup", "off")
        sets.run(ns("delete", "mine"))
        self.assertFalse(saved(self, "mine").exists())

    def test_delete_of_a_set_behind_custom_content_is_refused(self):
        run_part("startup", "use", "mine")
        run_part("startup", "custom", file=str(self.draft(["Hello"], name="c.json")))
        with self.assertRaisesRegex(CustomizeError, "in use"):
            sets.run(ns("delete", "mine"))


class ReadShowCheckExportTest(Case):
    def setUp(self):
        super().setUp()
        sets.run(ns("create", "mine", file=str(self.draft())))

    def test_read_prints_any_source_as_json_and_writes_nothing(self):
        result = sets.run(ns("read", str(saved(self, "mine"))))
        self.assertEqual(result.data["display"], "Star Wars")
        self.assertEqual(json.loads(result.lines[0])["tipsLabel"], "Holocron")

    def test_read_of_a_bad_source_explains(self):
        with self.assertRaises(CustomizeError):
            sets.run(ns("read", str(self.tmp / "missing")))
        junk = self.tmp / "junk.json"
        junk.write_text('{"a": 1}', encoding="utf-8")
        with self.assertRaises(CustomizeError):
            sets.run(ns("read", str(junk)))

    def test_show_summarises(self):
        result = sets.run(ns("show", "mine"))
        self.assertIn("Star Wars", result.message)
        self.assertTrue(any(l.startswith("verbs: 40") for l in result.lines))

    def test_check_passes_and_fails(self):
        self.assertTrue(sets.run(ns("check")).ok)
        path = saved(self, "mine") / "set.json"
        path.write_text(json.dumps({**self.read_json(path), "display": "X", "agentNames": ["a"]}),
                        encoding="utf-8")
        result = sets.run(ns("check", "mine"))
        self.assertFalse(result.ok)
        self.assertIn("names: needs at least 100, has 1", "\n".join(result.lines))

    def test_export_writes_a_portable_folder_and_refuses_a_full_one(self):
        sets.run(ns("export", "mine", to=str(self.tmp / "out")))
        self.assertEqual(sets.read_item(self.tmp / "out")["display"], "Star Wars")
        with self.assertRaises(CustomizeError):
            sets.run(ns("export", "mine", to=str(self.tmp / "out")))
        with self.assertRaises(CustomizeError):
            sets.run(ns("export", "mine"))

    def test_list_marks_yours_and_examples(self):
        add_example(self, "movies", "Movies")
        result = sets.run(ns("list"))
        self.assertEqual({r["name"]: r["source"] for r in result.data}, {"mine": "yours", "movies": "example"})
        run_part("tips", "use", "movies")
        rows = sets.run(ns("list")).data
        self.assertEqual([r["name"] for r in rows if r["active"]], ["movies"])

    def test_unknown_action_is_a_clear_error(self):
        with self.assertRaises(CustomizeError) as caught:
            sets.run(ns("explode", "x"))
        self.assertIn("Unknown set action", str(caught.exception))
        with self.assertRaisesRegex(CustomizeError, "Unknown set action"):
            sets.run(ns("apply", "mine"))


if __name__ == "__main__":
    unittest.main()
