"""Drift: a file changed outside customize is reported, written again from the master and kept in a backup."""
import json
import unittest

from tovar_helpers import TovarCase, ns, run_part, run_set, sample_theme

from engine import files, memory, style

OUTSIDE = "changed outside customize"
STYLE = "---\nname: Plain\ndescription: short and plain\n---\n\nWrite in plain words.\n"


class DriftCase(TovarCase):
    def setUp(self):
        super().setUp()
        run_set("create", "one", file=str(self.draft(sample_theme("One"))))
        self.path = self.config / "settings.json"

    def edit(self, key, value):
        data = self.settings()
        data[key] = value
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def status(self):
        done = self.run_cli("status", "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def outside(self, result):
        return [line for line in result.lines if OUTSIDE in line]


class PartDriftTest(DriftCase):
    def setUp(self):
        super().setUp()
        run_part("all", "apply", "one")

    def test_nothing_changed_means_no_drift(self):
        self.assertEqual(self.status()["data"]["changed"], [])
        self.assertEqual(run_part("all", "apply", "one", dry_run=True).lines, [])

    def test_reformatting_the_settings_file_is_not_drift(self):
        self.path.write_text(json.dumps(self.settings()), encoding="utf-8")
        self.assertEqual(self.status()["data"]["changed"], [])

    def test_status_lists_the_drift_of_each_part(self):
        self.edit("spinnerVerbs", {"mode": "replace", "verbs": ["Hand"]})
        self.names_file.write_text('["Hand"]', encoding="utf-8")
        payload = self.status()
        self.assertEqual(payload["data"]["changed"], ["spinner", "agentNames"])
        self.assertTrue(payload["data"]["spinner"]["changed"])
        self.assertFalse(payload["data"]["tips"]["changed"])
        lines = [line for line in payload["lines"] if OUTSIDE in line]
        self.assertEqual([line.split(":")[0] for line in lines], ["spinner", "agent names"])

    def test_each_part_sees_its_own_drift(self):
        for part, change in (("spinner", lambda: self.edit("spinnerVerbs", None)),
                             ("tips", lambda: self.tips_file.write_text("[]", encoding="utf-8")),
                             ("startup", lambda: self.edit("companyAnnouncements", ["Hand"])),
                             ("agentNames", lambda: self.names_file.unlink())):
            with self.subTest(part=part):
                run_part("all", "apply", "one")
                change()
                self.assertEqual(self.status()["data"]["changed"], [part])

    def test_dry_run_says_so_with_a_diff_and_writes_nothing(self):
        self.edit("spinnerVerbs", {"mode": "replace", "verbs": ["Hand edit"]})
        before = self.path.read_bytes()
        result = run_part("spinner", "use", "one", dry_run=True)
        self.assertEqual(len(self.outside(result)), 1)
        self.assertTrue(self.outside(result)[0].startswith("spinner:"))
        self.assertTrue(any(line.startswith("-") and "Hand edit" in line for line in result.lines))
        self.assertTrue(any(line.startswith("+") and "Verb 0" in line for line in result.lines))
        self.assertEqual(self.path.read_bytes(), before)

    def test_a_real_run_writes_from_the_master_and_the_backup_keeps_the_edit(self):
        hand = {"mode": "replace", "verbs": ["Hand edit"]}
        self.edit("spinnerVerbs", hand)
        result = run_part("spinner", "use", "one")
        self.assertEqual(self.settings()["spinnerVerbs"]["verbs"][0], "Verb 0")
        self.assertEqual(len(self.outside(result)), 1)
        self.assertEqual(self.status()["data"]["changed"], [])
        files.restore(files.list_backups()[0]["name"])
        self.assertEqual(self.settings()["spinnerVerbs"], hand)
        self.assertEqual(self.status()["data"]["changed"], ["spinner"])

    def test_off_reports_drift_too(self):
        self.edit("companyAnnouncements", ["Hand"])
        result = run_part("all", "off", dry_run=True)
        self.assertEqual([line.split(":")[0] for line in self.outside(result)], ["startup"])

    def test_a_command_leaves_the_drift_of_other_parts_alone(self):
        self.edit("companyAnnouncements", ["Hand"])
        result = run_part("spinner", "use", "one")
        self.assertEqual(self.outside(result), [])
        self.assertEqual(self.settings()["companyAnnouncements"], ["Hand"])

    def test_an_updated_set_is_not_drift(self):
        newer = sample_theme("One", verbs=[f"New {i}" for i in range(40)])
        run_set("update", "one", file=str(self.draft(newer, name="n.json")))
        self.assertEqual(self.status()["data"]["changed"], [])
        self.assertEqual(self.outside(run_part("spinner", "use", "one", dry_run=True)), [])


class StyleDriftTest(DriftCase):
    def setUp(self):
        super().setUp()
        draft = self.tmp / "plain.md"
        draft.write_text(STYLE, encoding="utf-8")
        style.run(ns("create", "plain", file=str(draft)))
        style.run(ns("apply", "plain"))
        self.file = self.config / "output-styles" / "customize-plain.md"

    def test_an_edited_style_file_is_drift(self):
        self.assertEqual(self.status()["data"]["changed"], [])
        self.file.write_text(STYLE + "Hand edit.\n", encoding="utf-8")
        self.assertEqual(self.status()["data"]["changed"], ["style"])
        result = style.run(ns("apply", "plain", dry_run=True))
        self.assertEqual(len(self.outside(result)), 1)
        self.assertTrue(any(line.startswith("-") and "Hand edit" in line for line in result.lines))
        style.run(ns("apply", "plain"))
        self.assertEqual(self.file.read_text(encoding="utf-8"), STYLE)
        files.restore(files.list_backups()[0]["name"])
        self.assertIn("Hand edit", self.file.read_text(encoding="utf-8"))

    def test_another_style_picked_by_hand_is_drift_and_off_forgets_it(self):
        self.edit("outputStyle", "Something else")
        self.assertEqual(self.status()["data"]["changed"], ["style"])
        result = style.run(ns("off"))
        self.assertIn("Nothing changed", result.message)
        self.assertEqual(self.settings()["outputStyle"], "Something else")
        self.assertIsNone(self.master()["style"]["name"])
        self.assertEqual(self.status()["data"]["changed"], [])


class MemoryDriftTest(DriftCase):
    def setUp(self):
        super().setUp()
        draft = self.tmp / "a.md"
        draft.write_text("Rule A\n", encoding="utf-8")
        memory.run(ns("create", "a", file=str(draft)))
        self.md = self.config / "CLAUDE.md"
        self.md.write_text("mine\n", encoding="utf-8")
        memory.run(ns("enable", "a"))

    def edit_block(self):
        self.md.write_text(self.md.read_text(encoding="utf-8").replace("Rule A", "Hand rule"), encoding="utf-8")

    def test_an_edit_inside_the_block_is_drift_and_one_outside_is_not(self):
        self.md.write_text(self.md.read_text(encoding="utf-8") + "\nlater\n", encoding="utf-8")
        self.assertEqual(self.status()["data"]["changed"], [])
        self.edit_block()
        self.assertEqual(self.status()["data"]["changed"], ["memory"])

    def test_apply_reports_it_writes_from_the_master_and_undo_brings_it_back(self):
        self.edit_block()
        result = memory.run(ns("apply", dry_run=True))
        self.assertEqual(len(self.outside(result)), 1)
        self.assertTrue(any(line.startswith("-Hand rule") for line in result.lines))
        memory.run(ns("apply"))
        self.assertIn("Rule A", self.md.read_text(encoding="utf-8"))
        files.restore(files.list_backups()[0]["name"])
        self.assertIn("Hand rule", self.md.read_text(encoding="utf-8"))

    def test_a_removed_block_is_drift_and_apply_writes_it_again(self):
        self.md.write_text("mine\n", encoding="utf-8")
        self.assertEqual(memory.enabled(), ["a"])
        self.assertEqual(self.status()["data"]["changed"], ["memory"])
        memory.run(ns("apply"))
        self.assertIn("Rule A", self.md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
