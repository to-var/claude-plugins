import contextlib
import io
import json
import subprocess
import sys
import unittest
from unittest import mock

from tovar_helpers import CUSTOMIZE, ENTRY, TovarCase, sample_theme


class CliTest(TovarCase):
    def test_create_apply_status_off_through_the_command_line(self):
        draft = self.draft()
        r = self.run_cli("set", "create", "star-wars", "--file", str(draft))
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_cli("all", "apply", "star-wars", "--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Dry run", r.stdout)
        self.assertFalse((self.config / "settings.json").exists())
        r = self.run_cli("all", "apply", "star-wars")
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.run_cli("status")
        for label in ("spinner", "tips", "startup", "agent names"):
            self.assertIn(f"{label}: star-wars", r.stdout)
        r = self.run_cli("spinner", "off")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("spinner: none", self.run_cli("status").stdout)
        r = self.run_cli("all", "off")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("tips: none", self.run_cli("status").stdout)

    def test_there_is_no_theme_area_and_an_allow_list_limits_the_areas(self):
        r = self.run_cli("theme", "list")
        self.assertEqual((r.returncode, "invalid choice" in r.stderr), (2, True))
        from engine import cli
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["set", "list"], areas=("set",)), 0)
        self.assertIn("(none)", out.getvalue())
        with contextlib.redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as caught:
                cli.main(["style", "list"], areas=("set",))
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("invalid choice", err.getvalue())

    def run_script(self, script, *args):
        return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True,
                              encoding="utf-8")

    def test_each_plugin_command_runs_only_its_own_areas(self):
        areas = ("set", "spinner", "tips", "startup", "agent-names", "all", "style", "memory",
                 "status", "restore")
        owned = {CUSTOMIZE: set(areas) - {"style", "memory"}, ENTRY["style"]: {"style"},
                 ENTRY["memory"]: {"memory"}}
        for script, own in owned.items():
            for area in areas:
                with self.subTest(script=script.name, area=area):
                    # An unknown action never writes, whatever the area.
                    r = self.run_script(script, area, "explode")
                    self.assertEqual("invalid choice" in r.stderr, area not in own, r.stderr)
                    self.assertNotIn("Traceback", r.stderr)

    def test_hints_of_a_style_and_a_snippet_name_their_own_command(self):
        style = self.tmp / "style.md"
        style.write_text("---\nname: X\ndescription: x\n---\n\nShort.\n", encoding="utf-8")
        for area, script, hold, undo in (("style", "answer_styles.py", "apply", "style off"),
                                         ("memory", "memory_snippets.py", "enable", "memory disable x")):
            with self.subTest(area=area):
                self.assertIn(f"usage: {script}", self.run_cli(area, "--help").stdout)
                self.assertIn(f"Run: {script} {area} list", self.run_cli(area, "show", "nope").stderr)
                draft = style if area == "style" else self.draft()
                self.assertEqual(self.run_cli(area, "create", "x", "--file", str(draft)).returncode, 0)
                applied = self.run_cli(area, hold, "x")
                self.assertIn("customize.py restore", applied.stdout, applied.stderr)
                self.assertIn(f"{script} {undo}", self.run_cli(area, "delete", "x").stderr)

    def test_a_copy_of_an_example_is_hinted_with_the_owning_command(self):
        (self.examples / "styles").mkdir()
        (self.examples / "styles" / "eli5.md").write_text("x\n", encoding="utf-8")
        r = self.run_cli("style", "delete", "eli5")
        self.assertIn("answer_styles.py style create <new-name> --from eli5", r.stderr)

    def test_hints_name_the_new_command(self):
        r = self.run_cli("--help")
        self.assertIn("usage: customize.py", r.stdout)
        self.run_cli("set", "create", "star-wars", "--file", str(self.draft()))
        runs = [("--help",), ("status",), ("restore",), ("set", "show", "nope"), ("restore", "20200101-000000"),
                ("all", "apply", "star-wars"), ("set", "delete", "star-wars"), ("spinner",)]
        for args in runs:
            r = self.run_cli(*args)
            text = (r.stdout + r.stderr).replace(str(self.tmp), "")
            self.assertNotIn("tovar", text.lower(), args)

    def test_no_message_says_theme(self):
        self.run_cli("set", "create", "star-wars", "--file", str(self.draft()))
        runs = [("--help",), ("status",), ("set", "list"), ("set", "show", "star-wars"), ("set", "check"),
                ("set", "show", "nope"), ("set", "explode"), ("all", "apply", "star-wars"),
                ("set", "delete", "star-wars"), ("all", "off"), ("agent-names", "active")]
        for args in runs:
            r = self.run_cli(*args)
            text = (r.stdout + r.stderr).replace(str(self.tmp), "")
            self.assertNotIn("theme", text.lower(), args)

    def test_json_output_is_machine_readable(self):
        self.run_cli("set", "create", "star-wars", "--file", str(self.draft()))
        r = self.run_cli("set", "list", "--json")
        payload = json.loads(r.stdout)
        self.assertEqual(payload["data"][0]["name"], "star-wars")

    def test_errors_go_to_stderr_with_exit_code_one(self):
        r = self.run_cli("set", "show", "nope")
        self.assertEqual(r.returncode, 1)
        self.assertIn("customize:", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_unknown_action_and_missing_name_are_clear_errors(self):
        r = self.run_cli("set", "explode")
        self.assertEqual((r.returncode, "Unknown set action" in r.stderr), (1, True))
        r = self.run_cli("set", "show")
        self.assertEqual((r.returncode, "exactly one name" in r.stderr), (1, True))

    def test_failed_check_exits_one_and_still_prints(self):
        self.run_cli("set", "create", "star-wars", "--file", str(self.draft()))
        path = self.config / "customize" / "sets" / "star-wars" / "set.json"
        path.write_text(json.dumps({**self.read_json(path), "agentNames": []}), encoding="utf-8")
        r = self.run_cli("set", "check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("names: needs at least 100", r.stdout)

    def test_items_are_saved_in_the_customize_folder_and_there_is_no_data_flag(self):
        style = self.tmp / "style.md"
        style.write_text("---\nname: X\ndescription: x\n---\n\nShort.\n", encoding="utf-8")
        r = self.run_cli("style", "create", "x", "--file", str(style))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.home / "styles" / "x.md").is_file())
        r = self.run_cli("style", "list", "--data", str(self.tmp))
        self.assertEqual((r.returncode, "--data" in r.stderr), (2, True))

    def test_restore_lists_and_restores(self):
        self.run_cli("set", "create", "star-wars", "--file", str(self.draft()))
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        self.run_cli("all", "apply", "star-wars")
        listing = self.run_cli("restore")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        name = json.loads(self.run_cli("restore", "--json").stdout)["data"][0]["name"]
        r = self.run_cli("restore", name)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.settings(), {"model": "opus"})
        self.assertIn("spinner: none", self.run_cli("status").stdout)

    def test_a_file_error_is_reported_not_a_traceback(self):
        from engine import cli, files
        draft = self.draft()
        with mock.patch.object(files, "atomic_write", side_effect=PermissionError("locked")):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                code = cli.main(["set", "create", "x", "--file", str(draft)])
        self.assertEqual(code, 1)
        self.assertIn("customize:", err.getvalue())
        self.assertIn("locked", err.getvalue())

    def test_restore_warns_that_whole_files_are_replaced(self):
        self.run_cli("set", "create", "star-wars", "--file", str(self.draft()))
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        self.run_cli("all", "apply", "star-wars")
        name = json.loads(self.run_cli("restore", "--json").stdout)["data"][0]["name"]
        r = self.run_cli("restore", name, "--dry-run")
        self.assertIn("whole file", r.stdout)

    def test_accents_print_without_crashing(self):
        names = [f"Pokémon {i}" for i in range(100)]
        self.run_cli("set", "create", "poke", "--file", str(self.draft(sample_theme("Pokémon", names=names))))
        r = self.run_cli("set", "show", "poke")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Pokémon", r.stdout)


if __name__ == "__main__":
    unittest.main()
