#!/usr/bin/env python3
"""Dashcam clips to one video per drive, and optional enhancement of any video."""
import argparse
import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path

from dashcam import enhance, media, sessions
from dashcam.job import Job


def day(text):
    return dt.date.fromisoformat(text).isoformat()


def moment(text):
    """Seconds from "90", "1:30" or "1:02:03"."""
    value = 0.0
    for part in text.split(":"):
        value = value * 60 + float(part)
    if not 0 <= value < float("inf"):
        raise ValueError(text)
    return value


def plate_format(text):
    if not text or set(text.upper()) - set("LD"):
        raise ValueError(text)
    return text.upper()


def table(found):
    for s in found:
        note = f"  broken: {', '.join(c.path.name for c in s.broken)}" if s.broken else ""
        print(f"{s.name}  {len(s.clips)} clips  {sessions.clock(s.seconds)}  {s.size / 1e9:.2f} GB{note}")


def find(args):
    return sessions.find(args.source, args.gap, args.date, args.session)


def preview(args):
    found = find(args)
    sessions.read_clips(found)
    table(found)
    print(f"Total: {len(found)} sessions, {sum(s.size for s in found) / 1e9:.2f} GB")


def join(args):
    found, everyone = find(args), sessions.find(args.source, args.gap)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with Job("sessions", f"Join {len(found)} drive{'s' if len(found) != 1 else ''}") as job:
        reading = job.step("Read clips")
        steps = [job.step(s.name, f"{len(s.clips)} clips") for s in found]
        sessions.read_clips(found, lambda n, total: reading.update(n / total, f"{n} of {total}"))
        reading.done()
        if any(s.broken for s in found):  # A repair needs good clips to compare with, also from other drives.
            sessions.read_clips([s for s in everyone if s.name not in {f.name for f in found}][-3:])
        sessions.check_room([s for s in found if not (out / f"{s.name}.mp4").exists()], out)
        states = []
        clips = [c for s in found for c in s.clips] + [c for s in everyone for c in s.clips if c.info]
        for session, step in zip(found, steps):
            try:
                states.append(sessions.join(session, clips, out, job, step, not args.no_repair))
            except media.MediaError as error:
                step.done("failed", "failed")
                job.warn(str(error))
                states.append("failed")
            print(f"{session.name}  {states[-1]}", flush=True)
        if "failed" in states:
            raise media.MediaError("some drives failed")
        job.data["message"] = f"Saved in {out}"


def cleanup(args):
    found = find(args)
    sessions.read_clips(found)
    plan = sessions.cleanup_plan(found, args.out)
    for session, reason in plan:
        print(f"{session.name}  {len(session.clips)} clips  " + (f"KEEP: {reason}" if reason else "safe to delete"))
    ready = [s for s, reason in plan if not reason]
    if not args.yes:
        print(f"Nothing deleted. Add --yes to delete the clips of {len(ready)} sessions.")
        return
    print(f"Deleted {sum(sessions.delete_clips(s) for s in ready)} files.")


def frames(args):
    info = enhance.open_video(args.video)
    enhance.span(info, args.start, args.end)
    times = args.at or enhance.pick_times(media.seconds(info), args.count, args.start, args.end)
    enhance.sheet(args.video, times, args.out)
    print(f"{args.out}\nTimes in reading order (seconds): {', '.join(f'{t:g}' for t in times)}")


def compare(args):
    info = enhance.open_video(args.video)
    enhance.span(info, args.start, args.end)
    scenes = enhance.read_looks(args.look, args.mode)
    times = args.at or enhance.pick_times(media.seconds(info), 3, args.start, args.end)
    with Job(args.mode, f"Preview {Path(args.video).name}") as job:
        enhance.sheet(args.video, times, job.preview_path(), scenes)
        job.preview()
        job.data["message"] = "Left: before. Right: after."
        print(f"{job.preview_path()}\nEach row is one time, before then after (seconds): {', '.join(f'{t:g}' for t in times)}")


def render(args):
    info = enhance.open_video(args.video)
    length = enhance.span(info, args.start, args.end)
    scenes = enhance.read_looks(args.look, args.mode)
    target = enhance.target_for(args.video, args.mode, args.start, args.end, args.out)
    with Job(args.mode, f"{args.mode.capitalize()}: {Path(args.video).name}") as job:
        step = job.step(target.name)
        step.update(0, "starting")
        enhance.render(args.video, scenes, target, args.start, length, step)
        step.done(f"{sessions.clock(length)}, {target.stat().st_size / 1e9:.2f} GB")
        job.output(target.name, target)
        enhance.sheet(args.video, enhance.pick_times(media.seconds(info), 1, args.start, args.end), job.preview_path(), scenes)
        job.preview()
        print(target)


def plates(args):
    if not shutil.which("uv"):
        raise media.MediaError("the plates mode needs uv. Install it from https://docs.astral.sh/uv/ first")
    script = Path(__file__).with_name("plates.py")
    info = enhance.open_video(args.video)
    enhance.span(info, args.start, args.end)
    cmd = ["uv", "run", "--quiet", "--script", script, args.video, "--start", args.start, "--end", args.end or media.seconds(info),
           "--every", args.every]
    cmd += ["--out", args.out] if args.out else []
    for shape in args.format:
        cmd += ["--format", shape]
    sys.exit(subprocess.run([*map(str, cmd)]).returncode)


def parser():
    top = argparse.ArgumentParser(description=__doc__)
    sub = top.add_subparsers(dest="command", required=True)
    for name, action, words in (("preview", preview, "list the drives in a folder of clips"),
                                ("join", join, "join each drive into one video"),
                                ("cleanup", cleanup, "delete the clips of drives that are safely joined")):
        p = sub.add_parser(name, help=words)
        p.set_defaults(action=action)
        p.add_argument("source")
        p.add_argument("--gap", type=float, default=15, help="minutes without clips that start a new drive")
        p.add_argument("--date", type=day, action="append", default=[], help="only this day, YYYY-MM-DD")
        p.add_argument("--session", action="append", default=[], help="only the drive with this name")
        if name != "preview":
            p.add_argument("--out", required=True, help="folder of the joined videos")
        if name == "join":
            p.add_argument("--no-repair", action="store_true")
        if name == "cleanup":
            p.add_argument("--yes", action="store_true")
    for name, action, words in (("frames", frames, "a picture with frames of a video"),
                                ("compare", compare, "a before and after picture"),
                                ("render", render, "write the enhanced video"),
                                ("plates", plates, "find and read license plates")):
        p = sub.add_parser(name, help=words)
        p.set_defaults(action=action)
        p.add_argument("video")
        p.add_argument("--start", type=moment, default=0)
        p.add_argument("--end", type=moment, default=0)
        p.add_argument("--out", required=name == "frames")
        if name in ("frames", "compare"):
            p.add_argument("--at", type=moment, nargs="+", help="exact times")
        if name == "frames":
            p.add_argument("--count", type=int, default=9)
        if name in ("compare", "render"):
            p.add_argument("--mode", choices=sorted(enhance.DEFAULT), required=True)
            p.add_argument("--look", help="a preset, JSON or a JSON file")
        if name == "plates":
            p.add_argument("--every", type=int, default=2, help="look at one frame of this many")
            p.add_argument("--format", type=plate_format, action="append", default=[],
                           help="plate format of the country, L for a letter and D for a digit, such as LLLDDD")
    return top


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args()
    try:
        media.need_tools()
        args.action(args)
    except (media.MediaError, OSError) as error:
        sys.exit(f"ERROR: {error}")


if __name__ == "__main__":
    main()
