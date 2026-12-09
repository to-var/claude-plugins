"""<home>/settings.json: the master file the customize plugins share, one section per writer."""
import json
import subprocess
import sys
import unittest

from helpers import SCRIPTS, Case

from engine import CustomizeError, formats, lock, master, paths

DEFAULTS = {
    "format": 1,
    "spinner": {"set": None, "custom": None},
    "tips": {"set": None, "label": None, "custom": None},
    "startup": {"set": None, "custom": None},
    "agentNames": {"set": None, "custom": None},
    "style": {"name": None},
}

WRITER = f"""import sys
sys.path.insert(0, {str(SCRIPTS)!r})
from engine import master
for i in range(25):
    master.write_section(sys.argv[1], {{sys.argv[2]: f"value {{i}}"}}, timeout=60)
"""


class MasterTest(Case):
    def file(self):
        return self.config / "tovar-customize" / "settings.json"

    def put(self, text):
        self.file().parent.mkdir(exist_ok=True)
        self.file().write_bytes(text.encode("utf-8"))

    def stored(self):
        return self.read_json(self.file())

    def assert_refused(self, text, message):
        """Both reading and writing stop with the message, and the file keeps its bytes."""
        self.put(text)
        with self.assertRaisesRegex(CustomizeError, message):
            master.load()
        with self.assertRaisesRegex(CustomizeError, message):
            master.write_section("style", {"name": "eli5"})
        self.assertEqual(self.file().read_bytes(), text.encode("utf-8"))

    def test_the_formats_start_at_one(self):
        self.assertEqual((formats.MASTER_FORMAT, formats.BACKUP_FORMAT), (1, 1))

    def test_the_file_is_in_home(self):
        self.assertEqual(master.path(), paths.home() / "settings.json")
        self.assertEqual(master.path(), self.file())

    def test_a_missing_file_loads_as_the_defaults_and_is_not_created(self):
        self.assertEqual(master.load(), DEFAULTS)
        self.assertFalse(paths.home().exists())

    def test_changing_loaded_defaults_does_not_leak(self):
        master.load()["spinner"]["set"] = "changed"
        self.assertEqual(master.load(), DEFAULTS)

    def test_a_first_write_saves_the_whole_format_with_one_section_set(self):
        master.write_section("spinner", {"set": "star-wars"})
        self.assertEqual(self.stored(), {**DEFAULTS, "spinner": {"set": "star-wars", "custom": None}})

    def test_a_write_changes_only_its_own_section_and_keys(self):
        master.write_section("tips", {"set": "movies", "label": "Trivia"})
        master.write_section("style", {"name": "eli5"})
        master.write_section("tips", {"label": "Fact"})
        self.assertEqual(self.stored(), {**DEFAULTS, "style": {"name": "eli5"},
                                         "tips": {"set": "movies", "label": "Fact", "custom": None}})

    def test_unknown_keys_are_kept(self):
        self.put(json.dumps({"format": 1, "later": [1], "spinner": {"set": "memes", "speed": 2},
                             "style": {"name": None, "more": "x"}}))
        master.write_section("spinner", {"set": "movies"})
        data = self.stored()
        self.assertEqual(data["later"], [1])
        self.assertEqual(data["spinner"], {"set": "movies", "custom": None, "speed": 2})
        self.assertEqual(data["style"], {"name": None, "more": "x"})

    def test_a_partial_file_loads_with_the_missing_parts_filled(self):
        self.put(json.dumps({"format": 1, "tips": {"set": "movies"}}))
        self.assertEqual(master.load(), {**DEFAULTS, "tips": {"set": "movies", "label": None, "custom": None}})

    def test_accents_survive_a_write(self):
        master.write_section("tips", {"label": "Pokédex"})
        self.assertEqual(master.load()["tips"]["label"], "Pokédex")

    def test_a_higher_format_is_unknown_to_readers(self):
        self.put(json.dumps({"format": 2, "spinner": "a new shape"}))
        self.assertIsNone(master.load())

    def test_a_higher_format_refuses_a_write(self):
        text = json.dumps({"format": 2, "spinner": "a new shape"})
        self.put(text)
        with self.assertRaisesRegex(CustomizeError, "update all customize plugins"):
            master.write_section("style", {"name": "eli5"})
        self.assertEqual(self.file().read_text(encoding="utf-8"), text)

    def test_invalid_json_stops_and_changes_nothing(self):
        self.assert_refused("{not json", "not valid JSON, so nothing was changed")

    def test_an_empty_file_stops_and_changes_nothing(self):
        self.assert_refused("", "not valid JSON")

    def test_bytes_that_are_not_utf8_stop_and_change_nothing(self):
        self.file().parent.mkdir()
        self.file().write_bytes(b"\xff\xfe{}")
        with self.assertRaisesRegex(CustomizeError, "nothing was changed"):
            master.write_section("style", {"name": "eli5"})
        self.assertEqual(self.file().read_bytes(), b"\xff\xfe{}")

    def test_a_wrong_shape_stops_and_changes_nothing(self):
        for text in ("[]", "{}", '{"format": "1"}', '{"format": true}', '{"format": 0}',
                     '{"format": 1, "style": "eli5"}'):
            with self.subTest(text=text):
                self.assert_refused(text, "nothing was changed")

    def test_an_unknown_section_is_refused(self):
        for name in ("theme", "format"):
            with self.assertRaisesRegex(CustomizeError, "No section"):
                master.write_section(name, {"set": "x"})
        self.assertFalse(self.file().exists())

    def test_a_write_waits_for_the_lock(self):
        with lock.locked():
            with self.assertRaisesRegex(CustomizeError, "Another customize command"):
                master.write_section("style", {"name": "eli5"}, timeout=0.2)
        self.assertFalse(self.file().exists())

    def test_two_processes_writing_their_own_sections_keep_both(self):
        writers = [subprocess.Popen([sys.executable, "-c", WRITER, section, key],
                                    stderr=subprocess.PIPE, text=True)
                   for section, key in (("spinner", "set"), ("style", "name"), ("tips", "label"))]
        for writer in writers:
            _, errors = writer.communicate(timeout=90)
            self.assertEqual(writer.returncode, 0, errors)
        data = master.load()
        self.assertEqual((data["spinner"]["set"], data["style"]["name"], data["tips"]["label"]),
                         ("value 24",) * 3)


if __name__ == "__main__":
    unittest.main()
