"""The master file is read by the engine of three plugins and by tovar-tmux-skin, which update apart.

tests/fixtures/master-v1.json is a master of format 1. Never change it to make a test pass: a reader
that no longer understands it breaks the files of real users.
"""
import json
import sys
import unittest

from helpers import REPO, Case

from engine import CustomizeError, formats, master

sys.path.insert(0, str(REPO / "plugins" / "tovar-tmux-skin" / "scripts"))
import tmux_skin  # noqa: E402

FIXTURE = REPO / "tests" / "fixtures" / "master-v1.json"


class MasterContractTest(Case):
    def setUp(self):
        super().setUp()
        self.data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.put(self.data)

    def put(self, data):
        self.home.mkdir(exist_ok=True)
        (self.home / "settings.json").write_text(json.dumps(data), encoding="utf-8")

    def newer(self):
        self.put({**self.data, "format": formats.MASTER_FORMAT + 1})

    def test_the_engine_reads_every_value(self):
        loaded = master.load()
        for key, value in self.data.items():
            self.assertEqual(loaded[key], value, key)

    def test_the_engine_ignores_unknown_keys_and_keeps_them_when_it_writes(self):
        master.write_section("style", {"name": "other"})
        stored = self.master()
        self.assertEqual(stored, {**self.data, "style": {"name": "other"}})

    def test_the_engine_never_writes_a_higher_format(self):
        self.newer()
        before = (self.home / "settings.json").read_bytes()
        self.assertIsNone(master.load())
        with self.assertRaises(CustomizeError):
            master.write_section("style", {"name": "other"})
        self.assertEqual((self.home / "settings.json").read_bytes(), before)

    def test_tmux_skins_follows_the_spinner_set(self):
        self.assertEqual(tmux_skin.active_set(), "pokemon")
        self.assertEqual(tmux_skin.pick_skin(None)[0], "pokemon")

    def test_tmux_skins_uses_the_default_skin_for_a_higher_format(self):
        self.newer()
        self.assertIsNone(tmux_skin.active_set())
        self.assertEqual(tmux_skin.pick_skin(None)[0], "default")


if __name__ == "__main__":
    unittest.main()
