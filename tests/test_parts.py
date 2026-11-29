"""The four parts (spinner, tips, startup, agent names): mixing sets, off, undo and old users."""
import json
import os
import unittest
from unittest import mock

from tovar_helpers import TovarCase, run_part, run_set, sample_theme

from engine import TovarError, files, lock, parts, sets

PARTS = ("spinner", "tips", "startup", "agentNames")
MINE = {"model": "opus",
        "spinnerVerbs": {"mode": "append", "verbs": ["Mine"]},
        "companyAnnouncements": ["My line"],
        "spinnerTipsOverride": {"tips": ["My tip"]}}


def verbs(prefix):
    return [f"{prefix} {i}" for i in range(40)]


class PartsCase(TovarCase):
    def setUp(self):
        super().setUp()
        run_set("create", "one", file=str(self.draft(sample_theme("One"))))
        two = sample_theme("Two", tipsLabel="Second", verbs=verbs("Other"),
                           announcements=[f"Second line {i}" for i in range(20)],
                           tips=[f"Second fact {i}" for i in range(15)],
                           names=[f"Second name {i}" for i in range(100)])
        run_set("create", "two", file=str(self.draft(two, name="two.json")))
        self.path = self.config / "settings.json"

    def put_settings(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def undo(self):
        return files.restore(files.list_backups()[0]["name"])


class MixTest(PartsCase):
    def test_each_part_can_come_from_a_different_set(self):
        run_part("spinner", "use", "one")
        run_part("tips", "use", "two")
        run_part("startup", "use", "one")
        run_part("agent-names", "use", "two")
        settings = self.settings()
        self.assertEqual(settings["spinnerVerbs"], {"mode": "replace", "verbs": verbs("Verb")})
        self.assertEqual(settings["spinnerTipsOverride"], {"tipsFile": str(self.tips_file), "label": "Second"})
        self.assertEqual(settings["companyAnnouncements"][0], "Line 0")
        self.assertEqual(self.read_json(self.tips_file)[5:], [f"Second fact {i}" for i in range(15)])
        self.assertEqual(self.read_json(self.names_file)[0], "Second name 0")
        master = self.master()
        self.assertEqual([master[p]["set"] for p in PARTS], ["one", "two", "one", "two"])

    def test_a_part_writes_only_its_own_key(self):
        run_part("spinner", "use", "one")
        self.assertEqual(list(self.settings()), ["spinnerVerbs"])
        self.assertFalse((self.home / "active").exists())

    def test_agent_names_write_no_settings_file(self):
        run_part("agent-names", "use", "one")
        self.assertFalse(self.path.exists())
        self.assertEqual(self.read_json(self.names_file)[0], "Name 0")

    def test_the_plugin_tips_name_the_agent_names_set_else_the_tips_set(self):
        run_part("tips", "use", "one")
        self.assertEqual(self.read_json(self.tips_file)[:5], sets.plugin_tips("One"))
        run_part("agent-names", "use", "two")
        self.assertEqual(self.read_json(self.tips_file)[:5], sets.plugin_tips("Two"))
        run_part("agent-names", "off")
        self.assertEqual(self.read_json(self.tips_file)[:5], sets.plugin_tips("One"))

    def test_use_of_a_broken_part_is_refused_and_other_parts_are_not_checked(self):
        path = self.home / "sets" / "one" / "set.json"
        path.write_text(json.dumps({**self.read_json(path), "agentNames": []}), encoding="utf-8")
        with self.assertRaisesRegex(TovarError, "names: needs at least 100"):
            run_part("agent-names", "use", "one")
        run_part("spinner", "use", "one")
        with self.assertRaisesRegex(TovarError, "names: needs at least 100"):
            run_part("all", "apply", "one")
        self.assertEqual(list(self.settings()), ["spinnerVerbs"])

    def test_unknown_set_action_and_missing_name_are_clear_errors(self):
        for args, message in ((("spinner", "use", "nope"), "No set named 'nope'"),
                              (("spinner", "use"), "exactly one name"),
                              (("spinner", "apply", "one"), "Unknown spinner action"),
                              (("all", "use", "one"), "Unknown all action"),
                              (("tips", "active"), "Unknown tips action")):
            with self.subTest(args=args):
                with self.assertRaisesRegex(TovarError, message):
                    run_part(*args)
        self.assertFalse(self.path.exists())


class AllTest(PartsCase):
    def test_apply_writes_all_four_parts_with_one_backup_and_clears_customs(self):
        self.put_settings({"model": "opus"})
        run_part("spinner", "custom", file=str(self.draft(["Mine"], name="c.json")))
        before = len(files.list_backups())
        result = run_part("all", "apply", "two")
        self.assertEqual(len(files.list_backups()), before + 1)
        self.assertEqual(self.settings()["spinnerVerbs"]["verbs"], verbs("Other"))
        self.assertEqual(self.read_json(self.names_file)[0], "Second name 0")
        self.assertEqual([(self.master()[p]["set"], self.master()[p]["custom"]) for p in PARTS],
                         [("two", None)] * 4)
        self.assertIn("Restart", result.message)

    def test_the_lock_is_taken_once_per_command(self):
        real, taken = lock.locked, []

        def counted(*args, **kwargs):
            taken.append(1)
            return real(*args, **kwargs)

        with mock.patch.object(lock, "locked", counted):
            run_part("all", "apply", "one")
            self.assertEqual(len(taken), 1)
            run_part("all", "off")
            self.assertEqual(len(taken), 2)
            run_part("all", "apply", "one", dry_run=True)
            self.assertEqual(len(taken), 2)

    def test_a_command_waits_for_the_lock(self):
        real = lock.locked
        with real():
            with mock.patch.object(lock, "locked", lambda: real(timeout=0.1)):
                with self.assertRaisesRegex(TovarError, "Another customize command"):
                    run_part("all", "apply", "one")
        self.assertFalse(self.path.exists())

    def test_off_turns_all_four_off_and_removes_the_active_files(self):
        self.put_settings({"model": "opus"})
        run_part("all", "apply", "one")
        run_part("all", "off")
        self.assertEqual(self.settings(), {"model": "opus"})
        self.assertFalse(self.tips_file.exists())
        self.assertFalse(self.names_file.exists())
        for part in PARTS:
            section = self.master()[part]
            self.assertEqual((section["set"], section["custom"]), (None, None), part)
            self.assertNotIn("before", section)
            self.assertNotIn("written", section)


class BaselineTest(PartsCase):
    def test_off_puts_your_own_earlier_values_back(self):
        self.put_settings(MINE)
        run_part("all", "apply", "one")
        run_part("all", "apply", "two")      # the first values stay recorded
        run_part("all", "off")
        self.assertEqual(self.settings(), MINE)

    def test_one_part_off_restores_only_its_key(self):
        self.put_settings(MINE)
        run_part("all", "apply", "one")
        run_part("startup", "off")
        self.assertEqual(self.settings()["companyAnnouncements"], ["My line"])
        self.assertEqual(self.settings()["spinnerVerbs"]["verbs"], verbs("Verb"))

    def test_the_values_are_recorded_again_after_off(self):
        self.put_settings(MINE)
        run_part("startup", "use", "one")
        run_part("startup", "off")
        self.put_settings({**MINE, "companyAnnouncements": ["Newer line"]})
        run_part("startup", "use", "one")
        run_part("startup", "off")
        self.assertEqual(self.settings()["companyAnnouncements"], ["Newer line"])

    def test_off_of_a_part_that_was_never_on_leaves_your_values(self):
        self.put_settings(MINE)
        for area in ("spinner", "tips", "startup", "agent-names", "all"):
            result = run_part(area, "off")
            self.assertIn("Nothing changed", result.message)
        self.assertEqual(self.settings(), MINE)
        self.assertEqual(files.list_backups(), [])
        self.assertFalse((self.home / "settings.json").exists())

    def test_our_own_tips_file_is_never_recorded_as_your_value(self):
        self.put_settings({"spinnerTipsOverride": {"tipsFile": str(self.tips_file), "label": "x"}})
        run_part("tips", "use", "one")
        run_part("tips", "off")
        self.assertEqual(self.settings(), {})


class UndoTest(PartsCase):
    def test_undo_keeps_later_edits_outside_the_written_keys(self):
        self.put_settings(MINE)
        run_part("spinner", "use", "one")
        self.put_settings({**self.settings(), "model": "sonnet", "companyAnnouncements": ["Later"]})
        self.undo()
        self.assertEqual(self.settings(), {**MINE, "model": "sonnet", "companyAnnouncements": ["Later"]})

    def test_undo_restores_the_master_section_and_keeps_the_others(self):
        run_part("spinner", "use", "one")
        run_part("startup", "use", "two")
        stamp = files.list_backups()[0]["name"]
        run_part("tips", "use", "two")
        files.restore(stamp)
        master = self.master()
        self.assertEqual((master["spinner"]["set"], master["tips"]["set"]), ("one", "two"))
        self.assertIsNone(master["startup"]["set"])
        self.assertNotIn("companyAnnouncements", self.settings())

    def test_undo_of_a_switch_brings_the_old_files_back(self):
        run_part("all", "apply", "one")
        run_part("all", "apply", "two")
        self.undo()
        self.assertEqual(self.read_json(self.names_file)[0], "Name 0")
        self.assertEqual(self.read_json(self.tips_file)[:5], sets.plugin_tips("One"))
        self.assertEqual(self.master()["spinner"]["set"], "one")


class ActiveNamesTest(PartsCase):
    def active(self):
        return run_part("agent-names", "active").data

    def test_it_returns_the_set_and_the_names(self):
        run_part("agent-names", "use", "one")
        self.assertEqual(self.active(), {"set": "one", "names": [f"Name {i}" for i in range(100)]})

    def test_custom_names_have_no_set(self):
        run_part("agent-names", "use", "one")
        run_part("agent-names", "custom", file=str(self.draft(["Ann"], name="c.json")))
        self.assertEqual(self.active(), {"set": None, "names": ["Ann"]})

    def test_it_needs_no_data_folder(self):
        run_part("agent-names", "use", "one")
        del os.environ["CLAUDE_PLUGIN_DATA"]
        self.assertEqual(self.active()["set"], "one")

    def test_nothing_active_is_an_error(self):
        with self.assertRaisesRegex(TovarError, "No agent names are active"):
            self.active()
        run_part("agent-names", "use", "one")
        run_part("agent-names", "off")
        with self.assertRaisesRegex(TovarError, "No agent names are active"):
            self.active()

    def test_junk_entries_are_dropped(self):
        run_part("agent-names", "use", "one")
        self.names_file.write_text(json.dumps(["Ann", 5, "", None, "Bo"]), encoding="utf-8")
        self.assertEqual(self.active()["names"], ["Ann", "Bo"])

    def test_cli_prints_json_and_fails_cleanly_when_none(self):
        done = self.run_cli("agent-names", "active", "--json")
        self.assertEqual(done.returncode, 1)
        self.assertIn("No agent names are active", done.stderr)
        run_part("agent-names", "use", "one")
        done = self.run_cli("agent-names", "active", "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout)["data"]["set"], "one")


class OldThemeUserTest(PartsCase):
    """A theme applied by an earlier version keeps working until it is moved to the master."""

    def setUp(self):
        super().setUp()
        self.folder = self.old_theme_active("old", model="opus")

    def active(self):
        return run_part("agent-names", "active").data

    def test_the_names_still_work(self):
        self.assertEqual(self.active(), {"set": "old", "names": ["Ann", "Bo"]})

    def test_all_off_removes_the_three_keys_and_keeps_the_old_files(self):
        run_part("all", "off")
        self.assertEqual(self.settings(), {"model": "opus"})
        self.assertTrue((self.folder / "names.json").is_file())
        with self.assertRaises(TovarError):
            self.active()

    def test_changing_tips_keeps_the_other_old_parts_working(self):
        run_part("tips", "use", "one")
        self.assertEqual(self.active()["names"], ["Ann", "Bo"])
        run_part("spinner", "off")
        self.assertNotIn("spinnerVerbs", self.settings())
        self.assertEqual(self.settings()["companyAnnouncements"], ["Old line"])
        run_part("all", "off")
        self.assertEqual(self.settings(), {"model": "opus"})
        with self.assertRaises(TovarError):
            self.active()

    def test_old_values_are_never_recorded_as_your_own(self):
        run_part("tips", "use", "one")
        run_part("spinner", "use", "one")
        run_part("spinner", "off")
        run_part("tips", "off")
        self.assertNotIn("spinnerVerbs", self.settings())
        self.assertNotIn("spinnerTipsOverride", self.settings())

    def test_names_off_stays_off_while_the_old_tips_file_is_still_there(self):
        run_part("agent-names", "off")
        with self.assertRaises(TovarError):
            self.active()
        self.assertEqual(self.settings()["spinnerVerbs"]["verbs"], ["Old verb"])

    def test_undo_brings_the_old_state_back(self):
        run_part("all", "off")
        self.undo()
        self.assertEqual(self.active()["set"], "old")
        self.assertEqual(self.settings()["spinnerVerbs"]["verbs"], ["Old verb"])

    def test_the_old_set_counts_as_in_use(self):
        run_set("create", "old", from_="one")
        self.assertEqual(parts.users("old"), list(PARTS))
        with self.assertRaisesRegex(TovarError, "in use"):
            run_set("delete", "old")
        run_part("all", "off")
        run_set("delete", "old")


class NewerMasterTest(PartsCase):
    def test_a_newer_master_stops_every_write(self):
        self.home.mkdir(exist_ok=True)
        (self.home / "settings.json").write_text('{"format": 2}', encoding="utf-8")
        for args in (("all", "apply", "one"), ("spinner", "off"), ("agent-names", "active")):
            with self.assertRaisesRegex(TovarError, "update all customize plugins"):
                run_part(*args)
        self.assertFalse(self.path.exists())
        with self.assertRaisesRegex(TovarError, "update all customize plugins"):
            run_set("delete", "one")
        self.assertTrue((self.home / "sets" / "one" / "set.json").is_file())
        done = self.run_cli("status")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("spinner: unknown", done.stdout)


if __name__ == "__main__":
    unittest.main()
