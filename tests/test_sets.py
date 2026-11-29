"""Saved sets in <home>/sets, the old theme folders still read from the data folder, and the examples."""
import json
import unittest

from tovar_helpers import REPO, TovarCase, ns, run_part, sample_theme, write_old_theme

from engine import TovarError, files, formats, parts, sets

EXAMPLES = REPO / "plugins" / "tovar-core" / "examples"
NAMES = ["memes", "movies", "pokemon", "pop-culture", "smash-bros", "videogames"]
OLD_FILES = ["extras.json", "settings.json", "tips.json"]
FACTS = [f"Fact {i}" for i in range(15)]


def set_file(display="Example", **override):
    """The text of a set.json."""
    data = {"format": 1, "display": display, "spinner": [f"Verb {i}" for i in range(40)],
            "tips": {"label": "Holocron", "items": FACTS}, "startup": [f"Line {i}" for i in range(20)],
            "agentNames": [f"Name {i}" for i in range(100)]}
    data.update(override)
    return json.dumps(data, ensure_ascii=False)


class SetsCase(TovarCase):
    def setUp(self):
        super().setUp()
        self.new = self.config / "customize" / "sets"
        self.old = self.data / "themes"

    def put(self, folder, text):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "set.json").write_text(text, encoding="utf-8")

    def put_old(self, name, display="Old", **override):
        write_old_theme(self.old / name, sets.normalize(sample_theme(display, **override)))

    def put_example(self, name, display="Example"):
        self.put(self.examples / "sets" / name, set_file(display))

    def run_action(self, *args, **options):
        if args[0] == "apply":
            return run_part("all", *args, **options)
        return sets.run(ns(*args, **options))

    def rows(self):
        return {r["name"]: r["source"] for r in self.run_action("list").data}

    def display(self, name):
        return self.run_action("show", name).data["display"]


class FormatTest(SetsCase):
    def test_create_writes_one_set_file_without_the_plugin_tips(self):
        old_tip = "Turning on another theme turns this one off."
        draft = sample_theme("Star Wars", tips=[old_tip, *sets.plugin_tips("Star Wars"), *FACTS])
        self.run_action("create", "star-wars", file=str(self.draft(draft)))
        folder = self.new / "star-wars"
        self.assertEqual([p.name for p in folder.iterdir()], ["set.json"])
        self.assertEqual(self.read_json(folder / "set.json"), json.loads(set_file("Star Wars")))
        self.assertEqual(list(self.read_json(folder / "set.json")),
                         ["format", "display", "spinner", "tips", "startup", "agentNames"])
        self.assertEqual(formats.SET_FORMAT, 1)
        self.assertFalse(self.old.exists())

    def test_the_plugin_tips_come_back_on_read_for_this_display_name(self):
        self.put(self.new / "mine", set_file("Renamed"))
        shown = self.run_action("show", "mine").data
        self.assertEqual(shown, sets.normalize(sample_theme("Renamed")))
        self.assertEqual(shown["tips"], sets.plugin_tips("Renamed") + FACTS)
        self.run_action("apply", "mine")
        self.assertEqual(self.read_json(self.tips_file), shown["tips"])

    def test_each_part_is_checked_with_todays_limits(self):
        good = sets.normalize(sample_theme())
        for part in sets.PARTS:
            self.assertEqual(sets.part_problems(good, part), [], part)
        broken = {"spinner": ({"verbs": ["v"]}, "verbs: needs 40, has 1"),
                  "tips": ({"tipsLabel": " "}, "tipsLabel is empty"),
                  "startup": ({"announcements": []}, "announcements: needs 20, has 0"),
                  "agentNames": ({"names": ["Neo"]}, "names: needs at least 100, has 1")}
        for part, (change, message) in broken.items():
            bad = {**good, **change}
            self.assertIn(message, sets.part_problems(bad, part))
            self.assertIn(message, sets.problems(bad))
            for other in set(sets.PARTS) - {part}:
                self.assertEqual(sets.part_problems(bad, other), [], other)

    def test_check_reports_a_broken_set(self):
        self.put(self.new / "bad", set_file(tips="no object", spinner="no list"))
        text = "\n".join(self.run_action("check", "bad").lines)
        self.assertIn("verbs: needs 40, has 0", text)
        self.assertIn("tips: needs 20, has 5", text)

    def test_a_newer_set_is_listed_but_never_read_or_overwritten(self):
        text = '{"format": 2, "display": "Later"}'
        self.put(self.new / "later", text)
        self.assertEqual(self.rows(), {"later": "yours"})
        draft = str(self.draft())
        for action, options in (("show", {}), ("apply", {}), ("check", {}), ("update", {"file": draft}),
                                ("create", {"from_": "later"})):
            with self.subTest(action=action):
                name = "copy" if action == "create" else "later"
                with self.assertRaisesRegex(TovarError, "update all customize plugins"):
                    self.run_action(action, name, **options)
        self.assertEqual((self.new / "later" / "set.json").read_text(encoding="utf-8"), text)
        self.assertFalse((self.config / "settings.json").exists())

    def test_a_file_that_is_not_a_set_stops_with_a_clear_error(self):
        for text in ("{oops", "[]", "{}", '{"format": "1"}', '{"format": 0}'):
            with self.subTest(text=text):
                self.put(self.new / "bad", text)
                with self.assertRaisesRegex(TovarError, "set.json"):
                    self.run_action("show", "bad")


class OldFolderTest(SetsCase):
    def setUp(self):
        super().setUp()
        self.put_old("mine", "Mine")

    def test_it_is_listed_shown_checked_and_applied(self):
        self.assertEqual(self.rows(), {"mine": "yours"})
        self.assertEqual(self.display("mine"), "Mine")
        self.assertTrue(self.run_action("check").ok)
        self.run_action("apply", "mine")
        self.assertEqual(parts.users("mine"), ["spinner", "tips", "startup", "agentNames"])
        self.assertEqual(self.settings()["spinnerTipsOverride"]["label"], "Holocron")
        self.assertTrue(self.run_action("list").data[0]["active"])

    def test_it_is_copied_to_a_new_set(self):
        self.run_action("create", "copy", from_="mine")
        self.assertEqual(self.read_json(self.new / "copy" / "set.json")["display"], "Mine")
        self.assertEqual(sorted(p.name for p in (self.old / "mine").iterdir()), OLD_FILES)

    def test_it_is_exported(self):
        self.run_action("export", "mine", to=str(self.tmp / "out"))
        self.assertEqual(self.read_json(self.tmp / "out" / "set.json")["display"], "Mine")

    def test_a_taken_old_name_cannot_be_created(self):
        with self.assertRaisesRegex(TovarError, "already have"):
            self.run_action("create", "mine", file=str(self.draft()))
        self.assertFalse(self.new.exists())

    def test_update_moves_it_to_a_set_and_restore_brings_it_back(self):
        before = {n: (self.old / "mine" / n).read_bytes() for n in OLD_FILES}
        result = self.run_action("update", "mine", file=str(self.draft(sample_theme("Newer"))))
        self.assertEqual(self.read_json(self.new / "mine" / "set.json")["display"], "Newer")
        self.assertFalse((self.old / "mine").exists())
        self.assertEqual(self.rows(), {"mine": "yours"})
        self.assertIn("Backup:", result.lines[-1])
        files.restore(files.list_backups()[0]["name"])
        self.assertEqual({n: (self.old / "mine" / n).read_bytes() for n in OLD_FILES}, before)
        self.assertFalse((self.new / "mine" / "set.json").exists())
        self.assertEqual(self.display("mine"), "Mine")
        # The restore leaves an empty folder in sets, which must not take the name.
        self.run_action("delete", "mine")
        self.run_action("create", "mine", file=str(self.draft()))
        self.assertEqual(self.display("mine"), "Star Wars")

    def test_update_dry_run_writes_nothing(self):
        self.run_action("update", "mine", file=str(self.draft()), dry_run=True)
        self.assertFalse(self.new.exists())
        self.assertEqual(sorted(p.name for p in (self.old / "mine").iterdir()), OLD_FILES)

    def test_update_keeps_a_file_of_yours_in_the_old_folder(self):
        (self.old / "mine" / "notes.txt").write_text("mine", encoding="utf-8")
        self.run_action("update", "mine", file=str(self.draft()))
        self.assertEqual([p.name for p in (self.old / "mine").iterdir()], ["notes.txt"])

    def test_delete_removes_it_with_a_backup(self):
        self.run_action("delete", "mine")
        self.assertFalse((self.old / "mine").exists())
        self.assertEqual(self.rows(), {})
        files.restore(files.list_backups()[0]["name"])
        self.assertEqual(self.display("mine"), "Mine")


class PrecedenceTest(SetsCase):
    def test_a_new_set_hides_an_old_folder_which_hides_an_example(self):
        self.put_example("same", "Example")
        self.assertEqual((self.rows(), self.display("same")), ({"same": "example"}, "Example"))
        self.put_old("same", "Old")
        self.assertEqual((self.rows(), self.display("same")), ({"same": "yours"}, "Old"))
        self.put(self.new / "same", set_file("New"))
        self.assertEqual((self.rows(), self.display("same")), ({"same": "yours"}, "New"))

    def test_update_of_a_new_set_leaves_a_hidden_old_folder_alone(self):
        self.put_old("same", "Old")
        self.put(self.new / "same", set_file("New"))
        self.run_action("update", "same", file=str(self.draft(sample_theme("Newer"))))
        self.assertEqual(self.display("same"), "Newer")
        self.assertEqual(sorted(p.name for p in (self.old / "same").iterdir()), OLD_FILES)

    def test_delete_removes_both_of_yours_so_the_old_one_does_not_come_back(self):
        self.put_example("same", "Example")
        self.put_old("same", "Old")
        self.put(self.new / "same", set_file("New"))
        self.run_action("delete", "same")
        self.assertEqual((self.rows(), self.display("same")), ({"same": "example"}, "Example"))
        self.assertFalse((self.old / "same").exists())
        self.assertFalse((self.new / "same").exists())
        files.restore(files.list_backups()[0]["name"])
        self.assertEqual(self.display("same"), "New")
        self.assertTrue((self.old / "same" / "settings.json").is_file())


class ImportExportTest(SetsCase):
    def setUp(self):
        super().setUp()
        self.run_action("create", "mine", file=str(self.draft()))

    def test_an_export_can_be_imported_again_from_the_folder_or_the_file(self):
        out = self.tmp / "out"
        self.run_action("export", "mine", to=str(out))
        self.assertEqual([p.name for p in out.iterdir()], ["set.json"])
        renamed = self.tmp / "shared.json"
        renamed.write_bytes((out / "set.json").read_bytes())
        for name, source in (("folder", out), ("file", out / "set.json"), ("renamed", renamed)):
            self.run_action("create", name, file=str(source))
            self.assertEqual((self.new / name / "set.json").read_bytes(), (out / "set.json").read_bytes())
            self.assertEqual(self.run_action("read", str(source)).data, self.run_action("show", "mine").data)

    def test_an_old_folder_and_its_settings_file_can_be_imported(self):
        write_old_theme(self.tmp / "old", sample_theme("Imported"))
        for name, source in (("a", self.tmp / "old"), ("b", self.tmp / "old" / "settings.json")):
            self.run_action("create", name, file=str(source))
            self.assertEqual(self.display(name), "Imported")


class ShippedExamplesTest(unittest.TestCase):
    def test_the_six_examples_are_sets_with_fifteen_facts_each(self):
        self.assertEqual(sorted(p.name for p in (EXAMPLES / "sets").iterdir()), NAMES)
        self.assertFalse((EXAMPLES / "themes").exists())
        for name in NAMES:
            folder = EXAMPLES / "sets" / name
            self.assertEqual([p.name for p in folder.iterdir()], ["set.json"])
            data = json.loads((folder / "set.json").read_text(encoding="utf-8"))
            self.assertEqual(data["format"], 1)
            self.assertEqual(len(data["tips"]["items"]), 15, name)
            self.assertEqual(sets.problems(sets.read_set(folder / "set.json")), [], name)


if __name__ == "__main__":
    unittest.main()
