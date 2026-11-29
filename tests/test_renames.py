"""Renamed plugins. An install under an old name must always find its plugin through the marketplace."""
import json
import unittest

from helpers import REPO

# Every rename users may still need. Add to this list, never change or remove an entry.
FROZEN = {"tovar-mods": "sidekick-summary", "tovar-core": "customize", "tovar-shell": "tmux-skins"}


class RenamesTest(unittest.TestCase):
    def setUp(self):
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.renames = market["renames"]
        self.listed = {p["name"] for p in market["plugins"]}

    def target(self, name):
        """Where a name leads, following later renames."""
        seen = [name]
        while name in self.renames:
            name = self.renames[name]
            self.assertNotIn(name, seen, f"the renames go in a circle: {seen}")
            seen.append(name)
        return name

    def test_the_frozen_renames_are_all_still_there(self):
        for old, new in FROZEN.items():
            self.assertEqual(self.renames.get(old), new, old)

    def test_every_old_name_leads_to_a_listed_plugin(self):
        for old in {*FROZEN, *self.renames}:
            self.assertIn(self.target(old), self.listed, old)

    def test_no_old_name_is_listed_again(self):
        self.assertFalse({*FROZEN, *self.renames} & self.listed)


if __name__ == "__main__":
    unittest.main()
