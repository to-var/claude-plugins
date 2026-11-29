import json
import os
import subprocess
import sys
import unittest

from helpers import ANSWER_STYLES, Case, ns
from engine import CustomizeError, files, style

GOOD = "---\nname: Plain\ndescription: short and plain\nkeep-coding-instructions: true\n---\n\nWrite in plain words.\n"


class RulesTest(Case):
    def test_frontmatter_parses(self):
        fm, body = style.parse_frontmatter(GOOD)
        self.assertEqual(fm["name"], "Plain")
        self.assertEqual(fm["keep-coding-instructions"], "true")
        self.assertIn("plain words", body)
        self.assertEqual(style.parse_frontmatter("no frontmatter"), ({}, "no frontmatter"))

    def test_problems(self):
        self.assertEqual(style.problems(GOOD), [])
        text = "\n".join(style.problems("---\nname: X\n---\n"))
        self.assertIn("description is missing", text)
        self.assertIn("no instructions", text)
        self.assertIn("name is missing", "\n".join(style.problems("just text")))


class StyleTest(Case):
    def draft_md(self, text=GOOD, name="draft.md"):
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def setUp(self):
        super().setUp()
        style.run(ns("create", "plain", file=self.draft_md()))

    def test_create_saves_the_file_and_refuses_bad_ones(self):
        self.assertEqual((self.home / "styles" / "plain.md").read_text(encoding="utf-8"), GOOD)
        with self.assertRaises(CustomizeError):
            style.run(ns("create", "plain", file=self.draft_md()))
        with self.assertRaises(CustomizeError):
            style.run(ns("create", "bad", file=self.draft_md("nothing here", "bad.md")))
        self.assertFalse((self.home / "styles" / "bad.md").exists())

    def test_create_from_an_example(self):
        (self.examples / "styles").mkdir()
        (self.examples / "styles" / "eli5.md").write_text(GOOD, encoding="utf-8")
        style.run(ns("create", "mine", from_="eli5"))
        self.assertEqual((self.home / "styles" / "mine.md").read_text(encoding="utf-8"), GOOD)

    def test_apply_writes_the_style_file_and_the_setting(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        result = style.run(ns("apply", "plain"))
        self.assertEqual((self.config / "output-styles" / "customize-plain.md").read_text(encoding="utf-8"), GOOD)
        self.assertEqual(self.settings(), {"model": "opus", "outputStyle": "Plain"})
        self.assertEqual(self.master()["style"]["name"], "plain")
        self.assertIn("Restart", result.message)

    def test_apply_dry_run_and_invalid_settings_change_nothing(self):
        style.run(ns("apply", "plain", dry_run=True))
        self.assertFalse((self.config / "output-styles").exists())
        (self.config / "settings.json").write_text("{oops", encoding="utf-8")
        with self.assertRaises(CustomizeError):
            style.run(ns("apply", "plain"))
        self.assertFalse((self.config / "output-styles").exists())

    def test_apply_twice_changes_nothing_and_switching_removes_the_old_file(self):
        style.run(ns("apply", "plain"))
        self.assertEqual(style.run(ns("apply", "plain")).lines, [])
        style.run(ns("create", "other", file=self.draft_md(GOOD.replace("Plain", "Other"), "o.md")))
        style.run(ns("apply", "other"))
        self.assertFalse((self.config / "output-styles" / "customize-plain.md").exists())
        self.assertEqual(self.settings()["outputStyle"], "Other")

    def test_off_removes_the_file_and_the_setting_only_if_tovar_owns_it(self):
        style.run(ns("apply", "plain"))
        style.run(ns("off"))
        self.assertFalse((self.config / "output-styles" / "customize-plain.md").exists())
        self.assertNotIn("outputStyle", self.settings())
        self.assertIsNone(style.active_name())

    def test_off_leaves_a_style_the_user_picked_later(self):
        style.run(ns("apply", "plain"))
        settings = self.settings()
        settings["outputStyle"] = "Something else"
        (self.config / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        result = style.run(ns("off"))
        self.assertIn("Nothing changed", result.message)
        self.assertEqual(self.settings()["outputStyle"], "Something else")

    def test_active_name_follows_a_restore(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        style.run(ns("apply", "plain"))
        self.assertEqual(style.active_name(), "plain")
        files.restore(files.list_backups()[0]["name"])
        self.assertIsNone(style.active_name())

    def test_restore_to_the_previous_style_makes_it_active_again(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        style.run(ns("apply", "plain"))
        style.run(ns("create", "other", file=self.draft_md(GOOD.replace("Plain", "Other"), "o.md")))
        style.run(ns("apply", "other"))
        files.restore(files.list_backups()[0]["name"])
        self.assertEqual(style.active_name(), "plain")
        self.assertTrue((self.config / "output-styles" / "customize-plain.md").exists())
        style.run(ns("off"))
        self.assertFalse((self.config / "output-styles" / "customize-plain.md").exists())
        self.assertNotIn("outputStyle", self.settings())

    def old_style_active(self, name="plain"):
        """The file and setting as an earlier version left them."""
        out = self.config / "output-styles"
        out.mkdir(exist_ok=True)
        (out / f"tovar-{name}.md").write_text(GOOD, encoding="utf-8")
        (self.config / "settings.json").write_text('{"outputStyle": "Plain"}', encoding="utf-8")
        return out / f"tovar-{name}.md"

    def test_a_style_file_of_an_earlier_version_is_active_and_off_removes_it(self):
        old = self.old_style_active()
        self.assertEqual(style.active_name(), "plain")
        style.run(ns("off"))
        self.assertFalse(old.exists())
        self.assertNotIn("outputStyle", self.settings())

    def test_apply_replaces_the_file_of_an_earlier_version_and_undo_brings_it_back(self):
        old = self.old_style_active()
        style.run(ns("apply", "plain"))
        self.assertFalse(old.exists())
        self.assertTrue((old.parent / "customize-plain.md").is_file())
        files.restore(files.list_backups()[0]["name"])
        self.assertTrue(old.is_file())
        self.assertFalse((old.parent / "customize-plain.md").exists())
        self.assertEqual(style.active_name(), "plain")

    def test_switching_from_an_earlier_style_removes_its_file(self):
        old = self.old_style_active()
        style.run(ns("create", "other", file=self.draft_md(GOOD.replace("Plain", "Other"), "o.md")))
        style.run(ns("apply", "other"))
        self.assertFalse(old.exists())

    def test_undo_keeps_later_settings_edits(self):
        (self.config / "settings.json").write_text('{"model": "opus"}\n', encoding="utf-8")
        style.run(ns("apply", "plain"))
        settings = {**self.settings(), "model": "sonnet"}
        (self.config / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        files.restore(files.list_backups()[0]["name"])
        self.assertEqual(self.settings(), {"model": "sonnet"})

    def test_update_and_delete_rules(self):
        style.run(ns("update", "plain", file=self.draft_md(GOOD.replace("plain words", "small words"), "n.md")))
        self.assertIn("small words", (self.home / "styles" / "plain.md").read_text(encoding="utf-8"))
        style.run(ns("apply", "plain"))
        self.assertIn("apply", style.run(ns("update", "plain", file=self.draft_md(GOOD, "n2.md"))).message)
        with self.assertRaises(CustomizeError) as caught:
            style.run(ns("delete", "plain"))
        self.assertIn("turn it off", str(caught.exception))
        style.run(ns("off"))
        style.run(ns("delete", "plain"))
        self.assertFalse((self.home / "styles" / "plain.md").exists())

    def test_examples_cannot_be_updated_or_deleted(self):
        (self.examples / "styles").mkdir()
        (self.examples / "styles" / "eli5.md").write_text(GOOD, encoding="utf-8")
        for action in ("update", "delete"):
            with self.assertRaises(CustomizeError):
                style.run(ns(action, "eli5", file=self.draft_md()))

    def test_show_check_list(self):
        self.assertIn("Write in plain words", "\n".join(style.run(ns("show", "plain")).lines))
        self.assertTrue(style.run(ns("check")).ok)
        (self.home / "styles" / "plain.md").write_text("broken", encoding="utf-8")
        self.assertFalse(style.run(ns("check", "plain")).ok)
        self.assertEqual(style.run(ns("list")).data[0]["name"], "plain")

    def test_unknown_action(self):
        with self.assertRaises(CustomizeError):
            style.run(ns("explode", "x"))


class ShippedStyleTest(Case):
    def test_the_command_reads_the_examples_of_its_own_plugin(self):
        env = {k: v for k, v in os.environ.items() if k != "CUSTOMIZE_EXAMPLES"}

        def run(*args):
            done = subprocess.run([sys.executable, str(ANSWER_STYLES), "style", *args], env=env,
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            return done.stdout

        self.assertEqual({r["name"] for r in json.loads(run("list", "--json"))["data"]}, {"eli5"})
        self.assertIn("eli5: OK", run("check"))
        run("apply", "eli5")
        self.assertEqual(self.settings(), {"outputStyle": "ELI5"})


if __name__ == "__main__":
    unittest.main()
