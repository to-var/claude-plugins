"""ffmpeg and ffprobe calls."""
import collections
import json
import shutil
import subprocess
import threading


class MediaError(Exception):
    pass


def need_tools():
    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        raise MediaError(f"{' and '.join(missing)} not found. Install ffmpeg first.")


def probe(path):
    """Format and streams of a file, or None when it cannot be read."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        info = json.loads(out.stdout)
    except ValueError:
        return None
    return info if out.returncode == 0 and info.get("streams") else None


def seconds(info):
    try:
        return float(info["format"]["duration"])
    except (TypeError, KeyError, ValueError):
        return 0.0


def stream(info, kind):
    return next((s for s in info["streams"] if s.get("codec_type") == kind), None)


def run(args, total=0, on_progress=None):
    """Run ffmpeg and report the part done, from 0 to 1. Raises MediaError with ffmpeg's words."""
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-progress", "pipe:1", "-nostats", *map(str, args)]
    child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8", errors="replace")
    tail = collections.deque(maxlen=20)
    reader = threading.Thread(target=lambda: tail.extend(child.stderr), daemon=True)
    reader.start()
    speed = ""
    try:
        for line in child.stdout:
            key, _, value = line.strip().partition("=")
            if key == "speed":
                speed = value.strip()
            if key == "out_time_us" and value.isdigit() and total and on_progress:
                on_progress(min(1.0, int(value) / 1e6 / total), speed)
        child.wait()
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
        reader.join(5)
        child.stdout.close()
        child.stderr.close()
    errors = "".join(tail).strip()
    if child.returncode:
        raise MediaError(errors or f"ffmpeg stopped with code {child.returncode}")
    return errors


def video_encoder():
    """Arguments for the fastest H.264 encoder that works on this computer."""
    test = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=640x360:d=0.1", "-c:v", "h264_nvenc", "-f", "null", "-"]
    if subprocess.run(test, capture_output=True).returncode == 0:
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0"]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "18"]
