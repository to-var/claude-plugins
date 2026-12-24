"""Group clips into drives and join each drive into one video. The source is only read."""
import datetime as dt
import fnmatch
import os
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import media, repair

PATTERN = "GRMN*.MP4"
TOLERANCE = 2.0  # seconds
FAT32_MAX = 4 * 1024 ** 3 - 1


class Clip:
    def __init__(self, path):
        stat = path.stat()
        self.path, self.size, self.time = path, stat.st_size, stat.st_mtime
        self.info = None

    @property
    def when(self):
        return dt.datetime.fromtimestamp(self.time)

    @property
    def seconds(self):
        return media.seconds(self.info) if self.info else 0.0


class Session:
    def __init__(self, clips):
        self.clips = clips
        first, last = clips[0].when, clips[-1].when
        self.name = f"{first:%Y-%m-%d_%H%M}-{last:%H%M}"

    size = property(lambda self: sum(c.size for c in self.clips))
    seconds = property(lambda self: sum(c.seconds for c in self.clips))
    broken = property(lambda self: [c for c in self.clips if not c.seconds])


def find(folder, gap_minutes=15, dates=(), names=()):
    folder = Path(folder)
    if not folder.is_dir():
        raise media.MediaError(f"folder not found: {folder}")
    clips = sorted((Clip(p) for p in folder.iterdir() if p.is_file() and fnmatch.fnmatch(p.name.upper(), PATTERN)),
                   key=lambda c: (c.time, c.path.name))
    if not clips:
        raise media.MediaError(f"no {PATTERN} clips directly in {folder}")
    groups = []
    for clip in clips:
        if groups and clip.time - groups[-1][-1].time <= gap_minutes * 60:
            groups[-1].append(clip)
        else:
            groups.append([clip])
    found, seen = [], {}
    for group in groups:
        session = Session(group)
        seen[session.name] = seen.get(session.name, 0) + 1
        if seen[session.name] > 1:
            session.name += f"-{seen[session.name]}"
        found.append(session)
    unknown = set(names) - {s.name for s in found}
    if unknown:
        raise media.MediaError(f"no such session: {', '.join(sorted(unknown))}")
    # A drive belongs to a date when any of its clips does, so a drive over midnight is found by both days.
    return [s for s in found if (not dates or any(f"{c.when:%Y-%m-%d}" in dates for c in s.clips))
            and (not names or s.name in names)]


def read_clips(sessions, on_progress=None):
    clips = [c for s in sessions for c in s.clips]
    with ThreadPoolExecutor(8) as pool:
        for n, (clip, info) in enumerate(zip(clips, pool.map(lambda c: media.probe(c.path), clips)), 1):
            clip.info = info
            if on_progress:
                on_progress(n, len(clips))


def file_system(folder):
    """The file system name on Windows, else an empty string."""
    if os.name != "nt":
        return ""
    import ctypes
    name = ctypes.create_unicode_buffer(64)
    root = Path(folder).resolve().anchor
    ok = ctypes.windll.kernel32.GetVolumeInformationW(root, None, 0, None, None, None, name, 64)
    return name.value if ok else ""


def check_room(sessions, out):
    need, free = sum(s.size for s in sessions), shutil.disk_usage(out).free
    if need * 1.02 > free:
        raise media.MediaError(f"{out} has {free / 1e9:.1f} GB free, the videos need about {need / 1e9:.1f} GB")
    big = [s.name for s in sessions if s.size > FAT32_MAX]
    if big and file_system(out).upper() == "FAT32":
        raise media.MediaError(f"{out} is FAT32, which allows 4 GB per file. Too big: {', '.join(big)}")


def quoted(path):
    return "file '" + Path(path).as_posix().replace("'", "'\\''") + "'"


def fix_broken(session, everyone, work, job):
    """Try to rebuild each broken clip. Returns {clip: (path, seconds)}."""
    fixed = {}
    readable = [c for c in everyone if c.seconds]
    for n, clip in enumerate(session.broken):
        name = clip.path.name
        if not readable:
            job.warn(f"{name} is broken and there is no good clip to repair it with. Left out.")
            continue
        nearest = min(readable, key=lambda c: abs(c.time - clip.time))
        out = Path(work) / f"fixed-{n}.mp4"
        try:
            length, with_sound = repair.repair(clip.path, nearest.path, out, work)
            fixed[clip] = (out, length)
            job.warn(f"{name} was broken. Recovered {length:.1f} s of it{'' if with_sound else ', without sound'}.")
        except (media.MediaError, OSError, ValueError) as error:
            job.warn(f"{name} is broken and could not be repaired ({error}). Left out.")
    return fixed


def join(session, everyone, out, job, step, try_repair=True):
    """Join one session. Returns 'ok', 'repaired', 'incomplete' or 'exists'."""
    target = Path(out) / f"{session.name}.mp4"
    if target.exists():
        length = media.seconds(media.probe(target))
        if length + TOLERANCE < session.seconds:
            raise media.MediaError(f"{target} exists but is shorter than its clips. Move or delete it first.")
        step.done("already there")
        job.output(session.name, target)
        return "exists"
    with tempfile.TemporaryDirectory(prefix="dashcam-") as work:
        fixed = fix_broken(session, everyone, work, job) if try_repair and session.broken else {}
        if session.broken and not try_repair:
            job.warn(f"{session.name}: broken clips left out: {', '.join(c.path.name for c in session.broken)}")
        parts = [(c.path, c.seconds) if c.seconds else fixed.get(c) for c in session.clips]
        parts = [p for p in parts if p]
        if not parts:
            step.done("no readable clips", "failed")
            return "incomplete"
        total = sum(length for _, length in parts)
        listing = Path(work) / "clips.txt"
        listing.write_text("\n".join(quoted(p) for p, _ in parts) + "\n", encoding="utf-8")
        partial = target.with_suffix(".partial.mp4")

        def progress(value, speed):
            done, index = 0.0, 0
            while index < len(parts) - 1 and done + parts[index][1] < value * total:
                done += parts[index][1]
                index += 1
            step.update(value, f"{parts[index][0].name} ({index + 1} of {len(parts)})")

        try:
            step.update(0, "starting")
            errors = media.run(["-f", "concat", "-safe", "0", "-i", listing, "-map", "0:v:0", "-map", "0:a:0?",
                                "-c", "copy", partial], total, progress)
            length = media.seconds(media.probe(partial))
            if abs(length - total) > TOLERANCE:
                raise media.MediaError(f"{session.name}: the video is {length:.1f} s but its clips are {total:.1f} s. {errors}")
            os.replace(partial, target)
        finally:
            partial.unlink(missing_ok=True)
    os.utime(target, (session.clips[-1].time,) * 2)
    lost = len(session.broken) - len(fixed)
    state = "incomplete" if lost else "repaired" if fixed else "ok"
    step.done(f"{clock(length)}, {target.stat().st_size / 1e9:.2f} GB" + (", incomplete" if lost else ""),
              "warning" if lost else "done")
    job.output(session.name, target)
    return state


def clock(value):
    value = round(value)
    return f"{value // 3600}:{value // 60 % 60:02}:{value % 60:02}" if value >= 3600 else f"{value // 60}:{value % 60:02}"


def cleanup_plan(sessions, out):
    """Which sessions are safe to delete from the source: (session, reason to keep it or None)."""
    plan = []
    for session in sessions:
        target = Path(out) / f"{session.name}.mp4"
        if session.broken:
            reason = "has a broken clip"
        elif not target.is_file():
            reason = "no joined video"
        elif abs(media.seconds(media.probe(target)) - session.seconds) > TOLERANCE:
            reason = "the joined video has another length"
        else:
            reason = None
        plan.append((session, reason))
    return plan


def delete_clips(session):
    count = 0
    for clip in session.clips:
        for path in (clip.path, clip.path.with_suffix(".GLV")):
            if path.exists():
                path.unlink()
                count += 1
    return count
