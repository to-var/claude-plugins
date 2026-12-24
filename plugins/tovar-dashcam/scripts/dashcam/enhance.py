"""Color, light and size changes. Always a new file, the original stays as it is."""
import json
import tempfile
from pathlib import Path

from . import media

# Every value a look may set, with its limits. 0 changes nothing.
LIMITS = {
    "denoise": (0, 10), "light": (-1, 1), "shadows": (0, 1), "highlights": (0, 1), "haze": (0, 1),
    "contrast": (-1, 1), "saturation": (-1, 1), "vibrance": (-1, 1), "warmth": (-1, 1), "tint": (-1, 1),
    "sharpen": (0, 1),
}
LOOKS = {
    "night": {"denoise": 6, "light": .7, "haze": .5, "shadows": .3, "highlights": .6, "contrast": .2, "saturation": .1, "sharpen": .15},
    "vivid": {"denoise": 1.5, "haze": .35, "contrast": .15, "vibrance": .45, "saturation": .08, "shadows": .15,
              "highlights": .25, "sharpen": .35},
    "golden-hour": {"denoise": 1.5, "haze": .2, "contrast": .12, "vibrance": .35, "warmth": .4, "shadows": .2,
                    "highlights": .35, "sharpen": .3},
    "clean": {"denoise": 2, "haze": .25, "contrast": .08, "vibrance": .15, "sharpen": .3},
}
DEFAULT = {"night": "night", "scenic": "vivid"}


def check_look(raw, default):
    """A full look from a preset name or a dict of values on top of a preset."""
    raw = {"preset": raw} if isinstance(raw, str) else dict(raw)
    preset = raw.pop("preset", default)
    if preset not in LOOKS:
        raise media.MediaError(f"unknown look '{preset}'. Looks: {', '.join(LOOKS)}")
    look = {**dict.fromkeys(LIMITS, 0), **LOOKS[preset]}
    for key, value in raw.items():
        if key not in LIMITS:
            raise media.MediaError(f"unknown setting '{key}'. Settings: {', '.join(LIMITS)}")
        low, high = LIMITS[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            raise media.MediaError(f"{key} must be a number from {low} to {high}")
        look[key] = value
    return look


def read_looks(text, mode):
    """[(from, to or None, look)] from a preset name, JSON text or a JSON file.

    A JSON list holds one look per scene: [{"from": 0, "to": 90, "preset": "vivid", "warmth": 0.2}, ...]
    """
    default = DEFAULT[mode]
    if not text:
        return [(0, None, check_look(default, default))]
    if text in LOOKS:
        return [(0, None, check_look(text, default))]
    if not text.lstrip().startswith(("{", "[")):
        path = Path(text)
        if not path.is_file():
            raise media.MediaError(f"'{text}' is not a look or a file. Looks: {', '.join(LOOKS)}")
        text = path.read_text(encoding="utf-8-sig")
    try:
        raw = json.loads(text)
    except ValueError as error:
        raise media.MediaError(f"the look is not valid JSON: {error}")
    scenes, end = [], 0
    for item in raw if isinstance(raw, list) else [raw]:
        if not isinstance(item, dict):
            raise media.MediaError("each scene must be an object")
        item = dict(item)
        first, last = item.pop("from", 0), item.pop("to", None)
        if first < end or (last is not None and last <= first):
            raise media.MediaError("scenes must be in order and must not overlap")
        end = float("inf") if last is None else last
        scenes.append((first, last, check_look(item, default)))
    if not scenes:
        raise media.MediaError("the look has no scenes")
    return scenes


def filters(look):
    """The ffmpeg filters of one look, as (name, options)."""
    chain = []
    if look["denoise"]:
        d = look["denoise"]
        chain.append(("hqdn3d", f"{d * .6:.2f}:{d * .6:.2f}:{d * 1.2:.2f}:{d * 1.2:.2f}"))
    if look["light"] or look["contrast"] or look["saturation"]:
        chain.append(("eq", f"gamma={2 ** look['light']:.3f}:contrast={1 + look['contrast'] * .5:.3f}"
                            f":saturation={1 + look['saturation']:.3f}"))
    black = look["haze"] * .12
    low, high = .25 + look["shadows"] * .12 - look["haze"] * .04, .75 - look["highlights"] * .04
    if look["haze"] or look["shadows"] or look["highlights"]:
        lift = look["shadows"] * .02
        floor = f"0/0 {black:.3f}/{lift:.3f}" if black > .01 else f"0/{lift:.3f}"
        chain.append(("curves", f"all='{floor} .25/{low:.3f} .75/{high:.3f} 1/{1 - look['highlights'] * .03:.3f}'"))
    if look["warmth"]:
        warm = look["warmth"]
        chain.append(("colortemperature", f"temperature={6500 - warm * (2000 if warm > 0 else 4000):.0f}:pl=1"))
    if look["tint"]:  # Below 0 is greener, above 0 is more magenta.
        chain.append(("colorbalance", f"gm={-look['tint'] * .3:.3f}"))
    if look["vibrance"]:
        chain.append(("vibrance", f"intensity={look['vibrance']:.3f}"))
    if look["sharpen"]:
        chain.append(("cas", f"{look['sharpen']:.3f}"))
    return chain


def graph(scenes, start=0, length=None):
    """One filter chain. Each scene switches its own filters on for its own time."""
    parts = []
    for first, last, look in scenes:
        a, b = first - start, None if last is None else last - start
        if (b is not None and b <= 0) or (length is not None and a >= length):
            continue
        rules = ([f"gte(t,{a:g})"] if a > 0 else []) + ([f"lt(t,{b:g})"] if b is not None else [])
        when = f":enable='{'*'.join(rules)}'" if rules else ""
        parts += [f"{name}={options}{when}" for name, options in filters(look)]
    return ",".join([*parts, "format=yuv420p"])


def look_at(scenes, second):
    return next((look for a, b, look in scenes if a <= second and (b is None or second < b)), None)


def open_video(path):
    info = media.probe(path)
    if not info or not media.stream(info, "video"):
        raise media.MediaError(f"cannot read the video {path}")
    return info


def pick_times(length, count, start=0, end=None):
    end = min(length, end or length)
    return [round(start + (end - start) * (n + .5) / count, 2) for n in range(count)]


def sheet(video, times, out, scenes=None, width=640, columns=3):
    """A picture of frames in reading order. With `scenes`, each row is one time: before, after."""
    with tempfile.TemporaryDirectory(prefix="dashcam-") as work:
        cells = []
        for n, second in enumerate(times):
            looks = [None] if scenes is None else [None, look_at(scenes, second) or {}]
            for look in looks:
                cell = Path(work) / f"{len(cells):03}.png"
                chain = [f"{a}={b}" for a, b in filters(look)] if look else []
                media.run(["-ss", second, "-i", video, "-frames:v", "1", "-vf",
                           ",".join([*chain, f"scale={width}:-2"]), cell])
                if not cell.exists():
                    raise media.MediaError(f"no picture at {second} s")
                cells.append(cell)
        columns = 2 if scenes is not None else min(columns, len(cells))
        rows = -(-len(cells) // columns)
        media.run(["-framerate", "1", "-i", Path(work) / "%03d.png",
                   "-vf", f"tile={columns}x{rows}:padding=6", "-frames:v", "1", out])


def free_name(path):
    n, new = 2, path
    while new.exists():
        new = path.with_name(f"{path.stem}-{n}{path.suffix}")
        n += 1
    return new


def target_for(video, mode, start, end, out=None):
    if out:
        target = Path(out)
        if target.exists():
            raise media.MediaError(f"{target} already exists")
        return target
    part = f".{start:g}s-{end:g}s" if start or end else ""
    return free_name(Path(video).with_name(f"{Path(video).stem}{part}.{mode}.mp4"))


def span(info, start, end):
    total = media.seconds(info)
    end = min(end or total, total)
    if not 0 <= start < end:
        raise media.MediaError(f"the time range is not inside the video (0 to {total:.0f} s)")
    return end - start


def render(video, scenes, target, start, length, step):
    partial = target.with_name(target.stem + ".partial.mp4")
    try:
        media.run(["-ss", start, "-t", length, "-i", video, "-map", "0:v:0", "-map", "0:a:0?",
                   "-vf", graph(scenes, start, length), *media.video_encoder(), "-c:a", "copy", "-movflags", "+faststart", partial],
                  length, lambda value, speed: step.update(value, f"speed {speed}"))
        made = media.seconds(media.probe(partial))
        if abs(made - length) > 2:
            raise media.MediaError(f"the new video is {made:.1f} s, expected {length:.1f} s")
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
