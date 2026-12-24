"""tovar-dashcam: the skills, the drives, the repair, the looks and the plate vote."""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "tovar-dashcam"
SCRIPT = PLUGIN / "scripts" / "dashcam.py"
SKILLS = ("sessions", "enhance")
sys.path.insert(0, str(PLUGIN / "scripts"))

from dashcam import enhance, media, repair, sessions  # noqa: E402
from dashcam.job import Job  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
T0 = 1_790_000_000


def touch(folder, name, when, data=b"x"):
    path = Path(folder) / name
    path.write_bytes(data)
    os.utime(path, (when, when))
    return path


class Temp(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.dir / "config"), "CLAUDE_CODE_SESSION_ID": "s1"}))


class SkillTest(unittest.TestCase):
    def test_the_skills(self):
        self.assertEqual(sorted(p.name for p in (PLUGIN / "skills").iterdir()), sorted(SKILLS))
        for name in SKILLS:
            text = (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            head = text.split("---\n")[1]
            self.assertRegex(head, rf"(?m)^name: {name}$")
            self.assertRegex(head, r"(?m)^description: Use when ")
            self.assertLessEqual(len(head), 1024)
            self.assertLessEqual(len(text.splitlines()), 120)
            for other in set(SKILLS) - {name}:
                self.assertIn(f"/tovar-dashcam:{other}", head)

    def test_every_command_look_and_setting_in_the_docs_is_real(self):
        real = {"preview", "join", "cleanup", "frames", "compare", "render", "plates"}
        used = set()
        for name in SKILLS:
            used |= set(re.findall(r'scripts/dashcam\.py" (\w+)', (PLUGIN / "skills" / name / "SKILL.md").read_text(encoding="utf-8")))
        self.assertEqual(used, real)
        text = (PLUGIN / "skills" / "enhance" / "SKILL.md").read_text(encoding="utf-8")
        for word in (*enhance.LOOKS, *enhance.LIMITS):
            self.assertIn(f"`{word}`", text)

    def test_no_long_dashes(self):
        for path in PLUGIN.rglob("*"):
            if path.suffix in (".md", ".py", ".ts", ".tsx", ".json") and ".claude-plugin/types" not in path.as_posix():
                self.assertNotRegex(path.read_text(encoding="utf-8"), "[\u2013\u2014]", path.name)


class GroupTest(Temp):
    def test_a_long_gap_starts_a_drive_and_midnight_does_not(self):
        midnight = time.mktime((2026, 12, 24, 0, 0, 0, 0, 0, -1))
        for n, minute in enumerate((-2, -1, 1, 17)):
            touch(self.dir, f"GRMN{n:04}.MP4", midnight + minute * 60)
        found = sessions.find(self.dir)
        self.assertEqual([(s.name, len(s.clips)) for s in found], [("2026-12-23_2358-0001", 3), ("2026-12-24_0017-0017", 1)])
        self.assertEqual(len(sessions.find(self.dir, gap_minutes=20)), 1)
        self.assertEqual(len(sessions.find(self.dir, dates=["2026-12-24"])), 2)
        self.assertEqual(len(sessions.find(self.dir, dates=["2026-12-23"])), 1)

    def test_two_drives_in_one_minute_get_two_names(self):
        touch(self.dir, "GRMN0001.MP4", T0)
        touch(self.dir, "GRMN0002.MP4", T0 + 30)
        names = [s.name for s in sessions.find(self.dir, gap_minutes=.1)]
        self.assertEqual(len(set(names)), 2)

    def test_other_files_and_wrong_names_are_refused(self):
        touch(self.dir, "movie.mp4", T0)
        with self.assertRaisesRegex(media.MediaError, "no GRMN"):
            sessions.find(self.dir)
        touch(self.dir, "grmn0001.mp4", T0)
        self.assertEqual(len(sessions.find(self.dir)), 1)
        with self.assertRaisesRegex(media.MediaError, "no such session"):
            sessions.find(self.dir, names=["nope"])

    def test_a_full_disk_and_a_fat32_disk_stop_the_run(self):
        touch(self.dir, "GRMN0001.MP4", T0)
        found = sessions.find(self.dir)
        found[0].clips[0].size = 5 * 1024 ** 3
        room = types.SimpleNamespace(free=10 ** 9)
        with mock.patch.object(sessions.shutil, "disk_usage", return_value=room), self.assertRaisesRegex(media.MediaError, "GB free"):
            sessions.check_room(found, self.dir)
        room.free = 10 ** 12
        with mock.patch.object(sessions.shutil, "disk_usage", return_value=room), \
                mock.patch.object(sessions, "file_system", return_value="FAT32"), self.assertRaisesRegex(media.MediaError, "FAT32"):
            sessions.check_room(found, self.dir)


class JobTest(Temp):
    def test_the_file_the_pane_reads(self):
        with Job("sessions", "Join") as job:
            job.step("one").update(.5, "half")
            path = job.folder / f"{job.data['id']}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual((data["v"], data["session"], data["state"]), (1, "s1", "done"))
        self.assertEqual(data["steps"], [{"label": "one", "value": .5, "state": "running", "detail": "half"}])
        with self.assertRaises(ValueError), Job("x", "x") as job:
            raise ValueError("no room")
        data = json.loads((job.folder / f"{job.data['id']}.json").read_text(encoding="utf-8"))
        self.assertEqual((data["state"], data["message"]), ("failed", "no room"))


class LookTest(Temp):
    def test_a_look_is_checked(self):
        self.assertEqual(enhance.read_looks(None, "scenic")[0][2]["vibrance"], enhance.LOOKS["vivid"]["vibrance"])
        self.assertEqual(enhance.read_looks('{"warmth": 0.2}', "scenic")[0][2]["warmth"], .2)
        for bad in ('{"glow": 1}', '{"warmth": 9}', '{"warmth": "0.2;"}', '{"warmth": true}', "nope", "{", "[]", "[1]",
                    '[{"from": 0, "to": 9}, {"from": 5}]', '[{"from": 0}, {"from": 5}]'):
            with self.assertRaises(media.MediaError, msg=bad):
                enhance.read_looks(bad, "scenic")

    def test_scenes_keep_the_times_of_the_original_video(self):
        scenes = enhance.read_looks('[{"from": 0, "to": 60, "preset": "vivid"}, {"from": 60, "preset": "night"}]', "scenic")
        text = enhance.graph(scenes, start=50, length=20)
        self.assertIn("lt(t,10)", text)
        self.assertIn("gte(t,10)", text)
        self.assertNotIn("lt(t,", enhance.graph(scenes, start=70, length=5))

    def test_a_new_file_never_replaces_another(self):
        video = touch(self.dir, "a.mp4", T0)
        first = enhance.target_for(video, "scenic", 0, 0)
        self.assertEqual(first.name, "a.scenic.mp4")
        first.touch()
        self.assertEqual(enhance.target_for(video, "scenic", 0, 0).name, "a.scenic-2.mp4")
        with self.assertRaisesRegex(media.MediaError, "already exists"):
            enhance.target_for(video, "scenic", 0, 0, first)


def load_plates():
    """plates.py without its packages: only the text rules are tested here."""
    try:
        import numpy  # noqa: F401
    except ImportError:
        return None
    spec = importlib.util.spec_from_file_location("plates", PLUGIN / "scripts" / "plates.py")
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, {"cv2": mock.MagicMock()}):
        spec.loader.exec_module(module)
    return module


PLATES = load_plates()


@unittest.skipUnless(PLATES, "needs numpy")
class PlateTextTest(unittest.TestCase):
    def test_a_text_that_fits_a_format_is_never_changed(self):
        shapes = ["LLLDDD", "LLLDDL"]
        self.assertEqual(PLATES.fit("ABC35G", shapes), "ABC35G")
        self.assertEqual(PLATES.fit("ABC356", shapes), "ABC356")

    def test_a_look_alike_is_swapped_only_when_one_plate_is_possible(self):
        self.assertEqual(PLATES.fit("X0Z548", ["LLLDDD"]), "XOZ548")
        self.assertEqual(PLATES.fit("X0Z54B", ["LLLDDD", "LLLDDL"]), "X0Z54B")
        self.assertEqual(PLATES.fit("ABCDEF", ["LLLDDD"]), "ABCDEF")

    def test_letters_without_agreement_become_a_question_mark(self):
        sure = [1] * 6
        self.assertEqual(PLATES.vote([("ABC123", sure, 1)] * 3)[0], "ABC123")
        text, share = PLATES.vote([("ABC123", sure, 1), ("ABC128", sure, 1)])
        self.assertEqual(text, "ABC12?")
        self.assertLess(share, 1)
        self.assertEqual(PLATES.vote([]), ("", 0.0))


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class VideoTest(Temp):
    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory()
        cls.clip = Path(cls.shared.name) / "clip.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=3", "-f", "lavfi", "-i",
                        "sine=r=48000:d=3", "-c:v", "libx264", "-bf", "0", "-g", "30", "-pix_fmt", "yuv420p", "-x264-params", "aud=1",
                        "-c:a", "aac", "-ac", "1", "-b:a", "128k", str(cls.clip)], check=True)
        cls.good = cls.clip.read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.shared.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8")

    def card(self, broken=False):
        card = self.dir / "card"
        card.mkdir()
        for n in (1, 2):
            touch(card, f"GRMN000{n}.MP4", T0 + n * 60, self.good)
            touch(card, f"GRMN000{n}.GLV", T0 + n * 60)
        if broken:  # Power lost: no index, a half frame, then old video of another day.
            old = self.good.find(b"mdat") + 8
            cut = old + (self.good.find(b"moov") - old) // 2
            touch(card, "GRMN0003.MP4", T0 + 180, self.good[:cut] + b"\xff" * 20_000 + self.good[old:cut])
        return card

    def test_join_then_cleanup(self):
        card, out = self.card(), self.dir / "it's out"
        self.assertIn("2 clips  0:06", self.run_cli("preview", card).stdout)
        done = self.run_cli("join", card, "--out", out)
        self.assertEqual(done.returncode, 0, done.stderr)
        video, = out.iterdir()
        self.assertAlmostEqual(media.seconds(media.probe(video)), 6, delta=.2)
        self.assertEqual(len(list(card.iterdir())), 4)
        self.assertIn("exists", self.run_cli("join", card, "--out", out).stdout)
        self.assertIn("Nothing deleted", self.run_cli("cleanup", card, "--out", out).stdout)
        self.assertEqual(len(list(card.iterdir())), 4)
        self.assertIn("Deleted 4 files", self.run_cli("cleanup", card, "--out", out, "--yes").stdout)
        self.assertEqual(list(card.iterdir()), [])

    def test_cleanup_keeps_a_drive_with_another_length(self):
        card, out = self.card(), self.dir / "out"
        out.mkdir()
        shutil.copy(self.clip, out / f"{sessions.find(card)[0].name}.mp4")
        self.assertIn("KEEP: the joined video has another length", self.run_cli("cleanup", card, "--out", out, "--yes").stdout)
        self.assertEqual(len(list(card.iterdir())), 4)

    def test_a_broken_clip_is_repaired_without_the_old_video(self):
        card, out = self.card(broken=True), self.dir / "out"
        done = self.run_cli("join", card, "--out", out)
        self.assertRegex(done.stdout, r"(?m)  repaired$", done.stdout + done.stderr)
        length = media.seconds(media.probe(next(out.iterdir())))
        self.assertGreater(length, 6.5)
        self.assertLess(length, 8)
        self.assertIn("KEEP: has a broken clip", self.run_cli("cleanup", card, "--out", out, "--yes").stdout)
        self.assertEqual(len(list(card.iterdir())), 5)

    def test_a_clip_of_garbage_is_left_out_and_reported(self):
        card, out = self.card(), self.dir / "out"
        touch(card, "GRMN0003.MP4", T0 + 180, b"\0" * 5000)
        done = self.run_cli("join", card, "--out", out)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("could not be repaired", done.stdout)
        self.assertIn("incomplete", done.stdout)

    def test_every_look_renders(self):
        for name in enhance.LOOKS:
            enhance.sheet(self.clip, [1], self.dir / f"{name}.png", enhance.read_looks(name, "scenic"))
            self.assertTrue((self.dir / f"{name}.png").exists())
        extremes = json.dumps({k: v[1] for k, v in enhance.LIMITS.items()})
        lows = json.dumps({k: v[0] for k, v in enhance.LIMITS.items()})
        for n, look in enumerate((extremes, lows)):
            enhance.sheet(self.clip, [1], self.dir / f"edge{n}.png", enhance.read_looks(look, "scenic"))

    def test_render_a_part_with_two_scenes(self):
        out = self.dir / "new.mp4"
        look = '[{"from": 0, "to": 1.5, "preset": "vivid"}, {"from": 1.5, "preset": "night"}]'
        done = self.run_cli("render", self.clip, "--mode", "scenic", "--look", look, "--start", "0:01", "--end", 3, "--out", out)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertAlmostEqual(media.seconds(media.probe(out)), 2, delta=.2)
        self.assertEqual(self.clip.read_bytes(), self.good)
        self.assertIn("not inside the video", self.run_cli("render", self.clip, "--mode", "night", "--start", 50).stderr)


if __name__ == "__main__":
    unittest.main()
