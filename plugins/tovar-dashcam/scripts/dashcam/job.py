"""The status file of one run. The pane in Claude Code reads it to draw the progress."""
import json
import os
import subprocess
import threading
import time
from pathlib import Path

KEEP = 20
HEARTBEAT = 5
PICTURE_MAX = 1_900_000


def jobs_dir():
    base = os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude"
    return Path(base) / "tovar-dashcam" / "jobs"


class Job:
    """Use as a context manager. An error inside marks the job failed."""

    def __init__(self, kind, title):
        now = int(time.time() * 1000)
        self.folder = jobs_dir()
        self.data = {
            "v": 1, "id": f"{now}-{os.getpid()}", "session": os.environ.get("CLAUDE_CODE_SESSION_ID", ""),
            "kind": kind, "title": title, "state": "running", "startedAt": now, "updatedAt": now,
            "steps": [], "warnings": [], "outputs": [], "preview": None, "message": "",
        }
        self._lock = threading.RLock()
        self._last = 0.0
        self._stop = threading.Event()

    def __enter__(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        self._prune()
        self.save(force=True)
        threading.Thread(target=self._beat, daemon=True).start()
        return self

    def __exit__(self, kind, error, _):
        self._stop.set()
        if kind is not None:
            self.data["message"] = str(error) or kind.__name__
        self.data["state"] = "failed" if kind is not None else "done"
        self.save(force=True)
        return False

    def _beat(self):
        while not self._stop.wait(HEARTBEAT):
            self.save(force=True)

    def _prune(self):
        for old in sorted(self.folder.glob("*.json"))[:-KEEP]:
            for path in (old, old.with_suffix(".png")):
                path.unlink(missing_ok=True)

    def save(self, force=False):
        with self._lock:
            if not force and time.monotonic() - self._last < 0.4:
                return
            self._last = time.monotonic()
            self.data["updatedAt"] = int(time.time() * 1000)
            path = self.folder / f"{self.data['id']}.json"
            part = path.with_suffix(".part")
            part.write_text(json.dumps(self.data), encoding="utf-8")
            for _ in range(20):
                try:
                    os.replace(part, path)
                    return
                except PermissionError:  # Windows: the pane is reading it right now.
                    time.sleep(0.02)

    def step(self, label, detail=""):
        with self._lock:
            self.data["steps"].append({"label": label, "value": 0, "state": "waiting", "detail": detail})
            index = len(self.data["steps"]) - 1
        self.save()
        return Step(self, index)

    def warn(self, text):
        self.data["warnings"].append(text)
        print(f"WARNING: {text}", flush=True)
        self.save(force=True)

    def output(self, label, path):
        self.data["outputs"].append({"label": label, "path": str(path)})
        self.save(force=True)

    def preview_path(self):
        return self.folder / f"{self.data['id']}.png"

    def preview(self):
        """Show the picture at preview_path() in the pane, which takes pictures up to 2 MiB."""
        path, small = self.preview_path(), self.preview_path().with_suffix(".small.png")
        for _ in range(6):
            if path.stat().st_size <= PICTURE_MAX:
                break
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vf", "scale=trunc(iw*.8):-1", str(small)], check=False)
            if small.exists():
                os.replace(small, path)
        self.data["preview"] = str(self.preview_path())
        self.save(force=True)


class Step:
    def __init__(self, job, index):
        self.job, self.index = job, index

    def update(self, value=None, detail=None, state="running"):
        step = self.job.data["steps"][self.index]
        changed = step["state"] != state
        step["state"] = state
        if value is not None:
            step["value"] = round(max(0.0, min(1.0, value)), 4)
        if detail is not None:
            step["detail"] = detail
        self.job.save(force=changed)

    def done(self, detail=None, state="done"):
        self.update(1, detail, state)
