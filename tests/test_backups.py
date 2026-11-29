"""Backups in <home>/backups: slices, restore, the old backups, path checks and the lock."""
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from helpers import Case

from engine import CustomizeError, files, formats, lock, paths
from engine.files import Block, Change, Keys

START, END = "<!-- x:start -->", "<!-- x:end -->"
SLICE = Block(START, END)


def block(body):
    return f"{START}\n{body}\n{END}"


class BackupCase(Case):
    def setUp(self):
        super().setUp()
        self.new = self.config / "customize" / "backups"
        self.old = self.data / "backups"            # of earlier versions, only read by the move
        self.legacy = self.new / "legacy"
        self.settings_file = self.config / "settings.json"
        self.notes = self.config / "CLAUDE.md"

    def put(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def text(self, path):
        return path.read_bytes().decode("utf-8")

    def change(self, path, text, *slices):
        stamp, _ = files.apply_changes([Change(path, text, slices=slices)])
        return stamp

    def manifest(self, stamp):
        return self.read_json(self.new / stamp / "manifest.json")

    def old_backup(self, root, name, target, content):
        """A backup as the earlier versions wrote it. content None: the change created the file."""
        files_map, created = ({}, [str(target)]) if content is None else ({"1-saved": str(target)}, [])
        if content is not None:
            self.put(root / name / "1-saved", content)
        self.put(root / name / "manifest.json", json.dumps({"files": files_map, "created": created}))

    def forged(self, manifest, name="20260101-000000"):
        self.put(self.new / name / "manifest.json", json.dumps(manifest))
        return name

    def names(self):
        return [b["name"] for b in files.list_backups()]

    def tree(self):
        return {str(p): p.read_bytes() for p in self.tmp.rglob("*") if p.is_file() and p.name != ".lock"}

    def assert_refused(self, name, message="nothing was changed"):
        before = self.tree()
        for dry_run in (True, False):
            with self.assertRaisesRegex(CustomizeError, message):
                files.restore(name, dry_run)
        self.assertEqual(self.tree(), before)


class WholeFileTest(BackupCase):
    def test_a_backup_goes_to_home_with_the_format_number(self):
        self.put(self.settings_file, "old")
        new_file = self.config / "new.txt"
        stamp, _ = files.apply_changes([Change(self.settings_file, "new"), Change(new_file, "hi")])
        self.assertEqual(self.manifest(stamp), {"format": formats.BACKUP_FORMAT, "entries": [
            {"type": "file", "path": str(self.settings_file), "saved": "1-settings.json"},
            {"type": "file", "path": str(new_file), "saved": None}]})
        self.assertEqual(self.text(self.new / stamp / "1-settings.json"), "old")
        self.assertFalse(self.old.exists())
        self.assertEqual(files.list_backups(),
                         [{"name": stamp, "files": [str(self.settings_file), str(new_file)]}])

    def test_a_relative_path_is_saved_as_an_absolute_one(self):
        self.addCleanup(os.chdir, os.getcwd())  # runs before the temp folder is removed
        os.chdir(self.config)
        stamp = self.change(Path("relative.txt"), "x")
        self.assertEqual(self.manifest(stamp)["entries"][0]["path"], os.path.abspath("relative.txt"))
        os.chdir(self.tmp)
        files.restore(stamp)
        self.assertFalse((self.config / "relative.txt").exists())


class KeysSliceTest(BackupCase):
    def test_the_backup_records_each_key_and_which_were_absent(self):
        self.put(self.settings_file, '{"a": 1, "n": null, "keep": 2}')
        stamp = self.change(self.settings_file, '{"a": 9, "b": 9, "keep": 2}', Keys(("a", "b", "n")))
        self.assertEqual(self.manifest(stamp)["entries"], [
            {"type": "keys", "path": str(self.settings_file), "existed": True, "blank": None,
             "keys": {"a": {"value": 1}, "b": None, "n": {"value": None}}}])
        self.assertEqual([p.name for p in (self.new / stamp).iterdir()], ["manifest.json"])

    def test_restore_puts_the_keys_back_and_keeps_later_edits(self):
        self.put(self.settings_file, '{"a": 1, "n": null}')
        stamp = self.change(self.settings_file, '{"a": 9, "b": 9}', Keys(("a", "b", "n")))
        self.put(self.settings_file, '{"a": 7, "b": 9, "later": "mine"}')
        files.restore(stamp)
        self.assertEqual(self.settings(), {"a": 1, "later": "mine", "n": None})

    def test_a_value_that_only_looks_equal_is_still_restored(self):
        self.put(self.settings_file, '{"a": 1}')
        stamp = self.change(self.settings_file, '{"a": true}', Keys(("a",)))
        files.restore(stamp)
        self.assertIs(type(self.settings()["a"]), int)

    def test_restore_with_nothing_to_change_leaves_the_formatting_alone(self):
        self.put(self.settings_file, '{"a": 1}')
        stamp = self.change(self.settings_file, '{"a": 2}', Keys(("a",)))
        self.put(self.settings_file, '{"a":1,     "mine": 3}')
        self.assertEqual(files.restore(stamp), (None, []))
        self.assertEqual(self.text(self.settings_file), '{"a":1,     "mine": 3}')

    def test_a_crlf_file_stays_crlf(self):
        self.put(self.settings_file, '{"a": 1}')
        stamp = self.change(self.settings_file, '{"a": 2}', Keys(("a",)))
        self.put(self.settings_file, '{\r\n  "a": 2\r\n}\r\n')
        files.restore(stamp)
        self.assertEqual(self.text(self.settings_file), '{\r\n  "a": 1\r\n}\r\n')

    def test_a_file_the_change_created_is_deleted_unless_you_added_to_it(self):
        stamp = self.change(self.settings_file, '{"a": 1}', Keys(("a",)))
        self.put(self.settings_file, '{"a": 1, "mine": 2}')
        files.restore(stamp)
        self.assertEqual(self.settings(), {"mine": 2})
        self.put(self.settings_file, '{"a": 1}')
        files.restore(stamp)
        self.assertFalse(self.settings_file.exists())

    def test_a_blank_file_comes_back_blank(self):
        self.put(self.settings_file, "\n")
        stamp = self.change(self.settings_file, '{"a": 1}', Keys(("a",)))
        files.restore(stamp)
        self.assertEqual(self.text(self.settings_file), "\n")

    def test_a_file_deleted_later_is_made_again(self):
        self.put(self.settings_file, '{"a": 1, "other": 2}')
        stamp = self.change(self.settings_file, '{"other": 2}', Keys(("a",)))
        self.settings_file.unlink()
        files.restore(stamp)
        self.assertEqual(self.settings(), {"a": 1})

    def test_a_broken_file_stops_the_change_before_anything_is_written(self):
        for text in ("{oops", "[]"):
            with self.subTest(text=text):
                self.put(self.settings_file, text)
                with self.assertRaisesRegex(CustomizeError, "nothing was changed"):
                    files.apply_changes([Change(self.notes, "x"),
                                         Change(self.settings_file, "{}", slices=(Keys(("a",)),))])
                self.assertEqual(self.text(self.settings_file), text)
                self.assertFalse(self.notes.exists())
                self.assertFalse(self.new.exists())

    def test_a_broken_file_stops_the_whole_restore(self):
        self.put(self.settings_file, '{"a": 1}')
        self.put(self.notes, "old")
        stamp, _ = files.apply_changes([Change(self.notes, "new"),
                                        Change(self.settings_file, '{"a": 2}', slices=(Keys(("a",)),))])
        self.put(self.settings_file, "{oops")
        self.assert_refused(stamp)


class BlockSliceTest(BackupCase):
    def test_the_backup_records_the_block_only(self):
        self.put(self.notes, f"mine\n\n{block('one')}\n")
        stamp = self.change(self.notes, f"mine\n\n{block('two')}\n", SLICE)
        self.assertEqual(self.manifest(stamp)["entries"], [
            {"type": "block", "path": str(self.notes), "existed": True, "blank": None,
             "start": START, "end": END, "block": block("one")}])

    def test_restore_replaces_the_block_and_keeps_later_edits(self):
        self.put(self.notes, f"top\n\n{block('one')}\n\nbottom\n")
        stamp = self.change(self.notes, f"top\n\n{block('two')}\n\nbottom\n", SLICE)
        self.put(self.notes, f"new top\n\n{block('three')}\n\nnew bottom\n")
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), f"new top\n\n{block('one')}\n\nnew bottom\n")

    def test_a_block_that_was_absent_is_removed(self):
        self.put(self.notes, "mine\n")
        stamp = self.change(self.notes, f"mine\n\n{block('one')}\n", SLICE)
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), "mine\n")

    def test_removing_the_block_keeps_text_added_around_it(self):
        self.put(self.notes, "mine\n")
        stamp = self.change(self.notes, f"mine\n\n{block('one')}\n", SLICE)
        self.put(self.notes, f"mine\n\n{block('one')}\n\nlater\n")
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), "mine\n\nlater\n")

    def test_a_removed_block_comes_back_after_later_text(self):
        self.put(self.notes, f"{block('one')}\n")
        stamp = self.change(self.notes, "", SLICE)
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), f"{block('one')}\n")
        self.put(self.notes, "later\r\n")
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), f"later\r\n\r\n{block('one')}\r\n")

    def test_a_file_the_change_created_is_deleted_unless_you_added_to_it(self):
        stamp = self.change(self.notes, f"{block('one')}\n", SLICE)
        self.put(self.notes, f"{block('one')}\n\nmine\n")
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), "mine\n")
        self.put(self.notes, f"{block('one')}\n")
        files.restore(stamp)
        self.assertFalse(self.notes.exists())

    def test_a_blank_file_comes_back_blank(self):
        self.put(self.notes, "")
        stamp = self.change(self.notes, f"{block('one')}\n", SLICE)
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), "")

    def test_broken_markers_stop_the_change_and_the_restore(self):
        self.put(self.notes, "mine\n")
        stamp = self.change(self.notes, f"mine\n\n{block('one')}\n", SLICE)
        for text in (START, END, f"{END}\n{START}", f"{block('a')}\n{block('b')}"):
            with self.subTest(text=text):
                self.put(self.notes, text)
                self.assert_refused(stamp)
                with self.assertRaisesRegex(CustomizeError, "nothing was changed"):
                    self.change(self.notes, "x", SLICE)
                self.assertEqual(self.text(self.notes), text)


class EitherBlockTest(BackupCase):
    """A block that may be under earlier markers: one slice, put back where it is."""
    EITHER = Block(START, END, also=(("<!-- y:start -->", "<!-- y:end -->"),))
    OLD = "<!-- y:start -->\nA\n<!-- y:end -->"

    def test_a_renamed_block_comes_back_in_place(self):
        self.put(self.notes, f"top\n\n{self.OLD}\n\nbottom\n")
        stamp = self.change(self.notes, f"top\n\n{block('new')}\n\nbottom\n", self.EITHER)
        entry = self.manifest(stamp)["entries"][0]
        self.assertEqual((entry["block"], entry["start"]), (self.OLD, START))
        newer, _ = files.restore(stamp)
        self.assertEqual(self.text(self.notes), f"top\n\n{self.OLD}\n\nbottom\n")
        files.restore(newer)
        self.assertEqual(self.text(self.notes), f"top\n\n{block('new')}\n\nbottom\n")

    def test_two_blocks_stop_the_change_and_the_restore(self):
        self.put(self.notes, "mine\n")
        stamp = self.change(self.notes, f"mine\n\n{block('one')}\n", self.EITHER)
        self.put(self.notes, f"{block('one')}\n{self.OLD}\n")
        self.assert_refused(stamp, "broken block")
        with self.assertRaisesRegex(CustomizeError, "broken block"):
            self.change(self.notes, "x", self.EITHER)


class RestoreTest(BackupCase):
    def test_two_slices_of_one_file(self):
        both = (Block(START, END), Block("<!-- y:start -->", "<!-- y:end -->"))
        old = f"{block('one')}\n\n<!-- y:start -->\nA\n<!-- y:end -->\n"
        self.put(self.notes, old)
        stamp = self.change(self.notes, old.replace("one", "two").replace("A", "B"), *both)
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), old)

    def test_restore_makes_its_own_slice_backup_so_it_can_be_undone(self):
        self.put(self.settings_file, '{"a": 1}')
        stamp = self.change(self.settings_file, '{"a": 2}', Keys(("a",)))
        newer, _ = files.restore(stamp)
        self.assertEqual([e["type"] for e in self.manifest(newer)["entries"]], ["keys"])
        self.assertEqual(self.names(), [newer, stamp])
        self.put(self.settings_file, '{"a": 1, "later": true}')
        files.restore(newer)
        self.assertEqual(self.settings(), {"a": 2, "later": True})

    def test_a_dry_run_shows_the_diff_and_writes_nothing(self):
        self.put(self.settings_file, '{"a": 1}')
        stamp = self.change(self.settings_file, '{"a": 2}', Keys(("a",)))
        before = self.tree()
        newer, lines = files.restore(stamp, dry_run=True)
        self.assertIsNone(newer)
        self.assertTrue(any('"a": 1' in line for line in lines))
        self.assertEqual(self.tree(), before)


class NewerAndBrokenManifestTest(BackupCase):
    def test_a_newer_format_is_listed_but_not_restored(self):
        name = self.forged({"format": 2, "slices": "a new shape"})
        self.assertEqual(files.list_backups(), [{"name": name, "files": [], "newer": True}])
        self.assert_refused(name, "update all customize plugins")
        listing = self.run_cli("restore")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        self.assertIn(f"{name}: made by a newer version, update all customize plugins", listing.stdout)

    def test_bad_manifests_are_refused(self):
        target = str(self.settings_file)
        self.put(self.settings_file, "{}")
        keys = {"type": "keys", "path": target, "existed": True, "blank": None, "keys": {"a": None}}
        piece = {"type": "block", "path": target, "existed": True, "blank": None,
                 "start": START, "end": END, "block": None}
        whole = {"type": "file", "path": target, "saved": None}
        bad_entries = [
            "text", {**whole, "type": "other"}, {**whole, "path": 3}, {**whole, "path": ""},
            {**whole, "path": "settings.json"}, {**whole, "path": str(self.config / "x" / ".." / "settings.json")},
            {"type": "file", "path": target}, {**whole, "saved": 3},
            {**keys, "keys": ["a"]}, {**keys, "keys": {"a": 1}}, {**keys, "existed": "yes"},
            {**keys, "blank": "not blank"}, {**piece, "start": ""}, {**piece, "block": "no markers"},
            {**piece, "end": START},
        ]
        manifests = [[1], {"format": "1", "entries": []}, {"format": 0, "entries": []},
                     {"format": 1}, {"format": 1, "entries": {}}, {"files": [], "created": []},
                     {"files": {}, "created": [3]}]
        manifests += [{"format": 1, "entries": [whole, e]} for e in bad_entries]
        for manifest in manifests:
            with self.subTest(manifest=manifest):
                self.assert_refused(self.forged(manifest))

    def test_saved_file_names_cannot_leave_the_backup(self):
        secret = self.tmp / "secret"
        self.put(secret, "secret")
        self.put(self.settings_file, "{}")
        for saved in ("../../../../secret", str(secret), "..", ".", "", "manifest.json", "sub/x", "gone"):
            for manifest in ({"files": {saved: str(self.settings_file)}, "created": []},
                             {"format": 1, "entries": [
                                 {"type": "file", "path": str(self.settings_file), "saved": saved}]}):
                with self.subTest(manifest=manifest):
                    self.assert_refused(self.forged(manifest))

    def test_names_that_are_paths_are_refused(self):
        self.put(self.new.parent / "manifest.json", '{"files": {}, "created": []}')
        for name in ("..", ".", "../x", "x/y", str(self.tmp)):
            with self.subTest(name=name):
                with self.assertRaisesRegex(CustomizeError, "is not a backup name"):
                    files.restore(name)
        for name in ("legacy", "20200101-000000"):
            with self.assertRaisesRegex(CustomizeError, "No backup named"):
                files.restore(name)


class NewerMasterRestoreTest(BackupCase):
    def test_a_restore_never_writes_over_a_newer_master(self):
        target = self.config / "customize" / "settings.json"
        for slices in ((), (Keys(("style",)),)):
            with self.subTest(slices=slices):
                self.put(target, '{"format": 1, "style": {"name": "a"}}')
                stamp = self.change(target, '{"format": 1, "style": {"name": "b"}}', *slices)
                self.put(target, '{"format": 2, "style": "a new shape"}')
                self.assert_refused(stamp, "update all customize plugins")

    def test_a_restore_that_leaves_the_master_alone_still_works(self):
        self.put(self.notes, "old")
        stamp = self.change(self.notes, "new")
        self.put(self.config / "customize" / "settings.json", '{"format": 2}')
        files.restore(stamp)
        self.assertEqual(self.text(self.notes), "old")

    def test_a_broken_master_can_be_restored(self):
        target = self.config / "customize" / "settings.json"
        self.put(target, '{"format": 1}')
        stamp = self.change(target, '{"format": 1, "later": 1}')
        self.put(target, "{oops")
        files.restore(stamp)
        self.assertEqual(self.read_json(target), {"format": 1})


class OldBackupTest(BackupCase):
    def test_legacy_backups_are_listed_and_restored_whole(self):
        self.old_backup(self.legacy, "20260101-000000", self.settings_file, '{"from": "old"}')
        self.old_backup(self.legacy, "20260102-000000", self.notes, "from legacy")
        self.old_backup(self.legacy, "20260103-000000", self.config / "made.txt", None)
        for path in (self.settings_file, self.notes, self.config / "made.txt"):
            self.put(path, "{}")
        self.assertEqual(self.names(), ["20260103-000000", "20260102-000000", "20260101-000000"])
        for name in self.names():
            newer, _ = files.restore(name)
            self.assertIn(newer, self.names())
        self.assertEqual(self.text(self.settings_file), '{"from": "old"}')
        self.assertEqual(self.text(self.notes), "from legacy")
        self.assertFalse((self.config / "made.txt").exists())

    def test_the_old_data_folder_is_not_listed(self):
        self.old_backup(self.old, "20260101-000000", self.notes, "old")
        self.assertEqual(self.names(), [])
        with self.assertRaisesRegex(CustomizeError, "No backup named"):
            files.restore("20260101-000000")

    def test_a_new_backup_with_the_same_name_keeps_the_legacy_one(self):
        name = "20260101-000000"
        self.forged({"format": 1, "entries": [{"type": "file", "path": str(self.notes), "saved": None}]}, name)
        self.old_backup(self.legacy, name, self.notes, "legacy")
        self.assertEqual(self.names(), [name, f"{name}~legacy"])
        files.restore(f"{name}~legacy")
        self.assertEqual(self.text(self.notes), "legacy")

    def test_a_new_backup_never_takes_a_name_in_use_and_is_listed_first(self):
        stamp = "20260101-000000"
        self.old_backup(self.legacy, stamp, self.notes, "old")
        self.old_backup(self.legacy, f"{stamp}-9", self.notes, "legacy")
        with mock.patch.object(files.time, "strftime", return_value=stamp):
            first = self.change(self.notes, "one")
            second = self.change(self.notes, "two")
        self.assertEqual((first, second), (f"{stamp}-10", f"{stamp}-11"))
        self.assertEqual(self.names(), [second, first, f"{stamp}-9", stamp])


class LockedWritesTest(BackupCase):
    def test_writes_and_restores_wait_for_the_lock_but_dry_runs_do_not(self):
        self.put(self.notes, "old")
        stamp = self.change(self.notes, "new")
        real = lock.locked
        with real():
            before = self.tree()
            with mock.patch.object(lock, "locked", lambda: real(timeout=0.1)):
                for write in (lambda: files.apply_changes([Change(self.notes, "other")]),
                              lambda: files.restore(stamp)):
                    with self.assertRaisesRegex(CustomizeError, "Another customize command"):
                        write()
                files.apply_changes([Change(self.notes, "other")], dry_run=True)
                files.restore(stamp, dry_run=True)
            self.assertEqual(self.tree(), before)


class CliWarningTest(BackupCase):
    def dry_run(self, stamp):
        done = self.run_cli("restore", stamp, "--dry-run")
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_no_whole_file_warning_for_slices(self):
        self.put(self.settings_file, '{"a": 1}')
        stamp = self.change(self.settings_file, '{"a": 2}', Keys(("a",)))
        self.assertNotIn("whole file", self.dry_run(stamp))
        self.assertNotIn("whole file", self.run_cli("restore", stamp).stdout)
        self.assertEqual(self.settings(), {"a": 1})

    def test_a_mixed_backup_warns_about_the_whole_files_only(self):
        self.put(self.settings_file, '{"a": 1}')
        self.put(self.notes, "old")
        stamp, _ = files.apply_changes([Change(self.notes, "new"),
                                        Change(self.settings_file, '{"a": 2}', slices=(Keys(("a",)),))])
        warning = next(line for line in self.dry_run(stamp).splitlines() if "whole file" in line)
        self.assertIn(str(self.notes), warning)
        self.assertNotIn(str(self.settings_file), warning)


if __name__ == "__main__":
    unittest.main()
