# /// script
# requires-python = ">=3.10,<3.15"
# dependencies = [
#   "open-image-models==0.6.0",
#   "fast-plate-ocr>=1.1.0,<2",
#   "opencv-python-headless>=4.9",
#   "numpy",
#   "onnxruntime-directml>=1.19.2; sys_platform == 'win32'",
#   "onnxruntime>=1.19.2; sys_platform != 'win32'",
# ]
# ///
"""Find license plates in a video, merge the frames of each plate and read it.

Only real pixels are combined. A letter that the frames do not agree on is shown as "?".
"""
import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from dashcam.job import Job
from dashcam.sessions import clock

SIZE = (384, 192)      # every plate crop is brought to this size before the merge
MIN_WIDTH = 22         # pixels, a smaller plate has no readable letters
MIN_SEEN = 3
MERGE = 15             # frames in one merged picture
GROUPS = 3             # merged pictures made from separate frames, as separate votes
SURE = .7              # share of the vote a letter needs


def brighten(frame):
    level = frame[::8, ::8].mean()
    if level >= 70:
        return frame
    gamma = max(.45, np.log(90 / 255) / np.log(max(level, 5) / 255))
    return cv2.LUT(frame, (np.linspace(0, 1, 256) ** gamma * 255).astype(np.uint8))


def tiles(width, height):
    """Squares over the frame, so far plates are not shrunk too much."""
    side = min(width, height)
    count = 1 if width <= side * 1.1 else -(-(width - side // 5) // (side - side // 5))
    return [(round(i * (width - side) / max(1, count - 1)), side) for i in range(count)]


def detect(detector, frame):
    boxes = []
    for x, side in tiles(frame.shape[1], frame.shape[0]):
        for hit in detector.predict(frame[:side, x:x + side]):
            b = hit.bounding_box
            boxes.append((float(hit.confidence), (b.x1 + x, b.y1, b.x2 + x, b.y2)))
    kept = []
    for score, box in sorted(boxes, reverse=True):
        if box[2] - box[0] >= MIN_WIDTH and all(overlap(box, other) < .3 for _, other in kept):
            kept.append((score, box))
    return kept


def overlap(a, b):
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0
    area = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    return w * h / min(area(a), area(b))


class Track:
    def __init__(self, n, second, box, crop):
        self.last, self.box, self.speed = n, box, (0, 0)
        self.first_time = self.last_time = second
        self.crops, self.seen = [crop], 1

    def lost(self, second):
        """A plate that stands still may hide for longer than one that moves."""
        still = np.hypot(*self.speed) < .01 * (self.box[2] - self.box[0])
        return second - self.last_time > (8 if still and self.seen >= MIN_SEEN else .7)

    def distance(self, n, box):
        """How far a box is from where this plate should be now, in plate widths."""
        steps = n - self.last
        size = max(self.box[2] - self.box[0], box[2] - box[0])
        ratio = (box[2] - box[0]) / (self.box[2] - self.box[0])
        dx = (box[0] + box[2] - self.box[0] - self.box[2]) / 2 - self.speed[0] * steps
        dy = (box[1] + box[3] - self.box[1] - self.box[3]) / 2 - self.speed[1] * steps
        return np.hypot(dx, dy) / size if .6 < ratio < 1.7 else np.inf

    def add(self, n, second, box, crop):
        steps = n - self.last
        now = tuple(((box[i] + box[i + 2]) - (self.box[i] + self.box[i + 2])) / 2 / steps for i in (0, 1))
        self.speed = tuple(.5 * a + .5 * b for a, b in zip(self.speed, now))
        self.last, self.box, self.last_time = n, box, second
        self.seen += 1
        self.crops.append(crop)
        self.crops = sorted(self.crops, key=lambda c: -c["quality"])[:MERGE * GROUPS]


def cut(frame, box, second):
    """The plate with a small margin, and how useful it is: large and sharp is best."""
    x1, y1, x2, y2 = box
    mx, my = (x2 - x1) * .08, (y2 - y1) * .12
    x1, y1 = max(0, int(x1 - mx)), max(0, int(y1 - my))
    part = frame[y1:int(y2 + my) + 1, x1:int(x2 + mx) + 1].copy()
    gray = cv2.cvtColor(part, cv2.COLOR_BGR2GRAY)
    sharp = cv2.Laplacian(cv2.resize(gray, (128, 64), interpolation=cv2.INTER_AREA if gray.shape[1] > 128 else cv2.INTER_CUBIC),
                          cv2.CV_32F).std() / (gray.std() + 8)
    return {"image": part, "quality": float(part.shape[1] * (.3 + sharp)), "time": second}


def merge(crops):
    """Line the frames up with the best one and average them. Noise fades, real strokes stay."""
    big = [cv2.resize(c["image"], SIZE, interpolation=cv2.INTER_CUBIC) for c in crops[:MERGE]]
    grays = [cv2.GaussianBlur(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), (0, 0), 2).astype(np.float32) for b in big]
    total, weight, used = big[0].astype(np.float32) * crops[0]["quality"], crops[0]["quality"], 1
    for crop, image, gray in zip(crops[1:], big[1:], grays[1:]):
        try:
            score, warp = cv2.findTransformECC(grays[0], gray, np.eye(2, 3, dtype=np.float32), cv2.MOTION_AFFINE,
                                               (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-4), None, 5)
        except cv2.error:
            continue
        if score < .8:
            continue
        moved = cv2.warpAffine(image, warp, SIZE, flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        share = crop["quality"] * score ** 4
        total, weight, used = total + moved.astype(np.float32) * share, weight + share, used + 1
    mean = total / weight
    crisp = mean + 1.0 * (mean - cv2.GaussianBlur(mean, (0, 0), 3))
    low, high = np.percentile(crisp, (1, 99))
    return np.clip((crisp - low) * 255 / max(1, high - low), 0, 255).astype(np.uint8), used


def vote(readings):
    """[(text, letter confidences, weight)] to (text with "?", confidence from 0 to 1)."""
    readings = [r for r in readings if r[0]]
    if not readings:
        return "", 0.0
    lengths = defaultdict(float)
    for text, sure, weight in readings:
        lengths[len(text)] += weight * float(np.mean(sure[:len(text)]))
    size = max(lengths, key=lengths.get)
    text, shares = "", []
    for i in range(size):
        letters, total = defaultdict(float), 0.0
        for word, sure, weight in readings:
            if len(word) == size:
                letters[word[i]] += weight * float(sure[i])
                total += weight
        best = max(letters, key=letters.get)
        share = letters[best] / total
        shares.append(share)
        text += best if share >= SURE else "?"
    return text, float(np.mean(shares)) * lengths[size] / sum(lengths.values())


LIKE_DIGIT = dict(zip("OQDIZSBGA", "000125864"))
LIKE_LETTER = dict(zip("0125846", "OIZSBAG"))


def fits(text, shape):
    return len(text) == len(shape) and all(c.isdigit() == (s == "D") for c, s in zip(text, shape))


def fit(text, formats):
    """Swap look-alikes (0 and O, 8 and B) when that gives the only possible plate of a known format.

    A text that already fits a format is never changed: ABC35G and ABC356 are both real plates.
    """
    if any(fits(text, shape) for shape in formats):
        return text
    options = {"".join((LIKE_DIGIT if s == "D" else LIKE_LETTER).get(c, c) for c, s in zip(text, shape))
               for shape in formats if len(shape) == len(text)}
    options = {o for o in options if any(fits(o, shape) for shape in formats)}
    return options.pop() if len(options) == 1 else text


def read(readers, track, formats=()):
    crops = track.crops
    merged, used = merge(crops)
    count = min(GROUPS, len(crops) // 4)
    pictures = [(merged, 3)] + [(merge(crops[i::count])[0], 2) for i in range(count) if count > 1]
    pictures += [(cv2.GaussianBlur(image, (0, 0), 1.5), weight) for image, weight in pictures]
    pictures += [(c["image"], .3) for c in crops[:5]]
    ready = [cv2.cvtColor(image, cv2.COLOR_BGR2RGB) for image, _ in pictures]
    votes = [(fit(p.plate, formats), p.char_probs, weight)
             for reader in readers for p, (_, weight) in zip(reader.run(ready, return_confidence=True), pictures)]
    text, sure = vote(votes)
    return {"text": text, "sure": sure, "merged": merged, "best": crops[0], "used": used, "seen": track.seen,
            "start": track.first_time, "end": track.last_time, "width": crops[0]["image"].shape[1]}


def readable(item):
    return item["sure"] >= .4 and sum(c != "?" for c in item["text"]) >= 3


def same_plate(a, b):
    return len(a) == len(b) >= 5 and sum(x == y or "?" in (x, y) for x, y in zip(a, b)) == len(a) \
        and a.count("?") + b.count("?") <= 1


def together(found):
    """Join sightings of one plate that was hidden for a moment."""
    result = []
    for item in found:
        old = next((r for r in result if item["start"] - r["end"] < 30 and same_plate(r["text"], item["text"])), None)
        if old is None:
            result.append(item)
            continue
        first, seen = old["start"], old["seen"] + item["seen"]
        if item["sure"] > old["sure"]:
            old.update(item)
        old.update(start=first, end=max(old["end"], item["end"]), seen=seen)
    return result


def picture(item):
    """Left: the best single frame. Right: the merged plate."""
    best = cv2.resize(item["best"]["image"], SIZE, interpolation=cv2.INTER_CUBIC)
    return np.hstack([best, np.full((SIZE[1], 8, 3), 40, np.uint8), item["merged"]])


def write(folder, video, found, job):
    folder.mkdir(parents=True)
    found = sorted(found, key=lambda i: not readable(i))  # Stable, so each part stays in time order.
    first_unread = sum(map(readable, found)) + 1
    lines = [f"# Plates in {video.name}", "", "`?` is a letter the frames do not agree on. The text is a suggestion: check it against the original video.",
             "Pictures: best single frame on the left, merged frames on the right.", "",
             "| Time | Text | Confidence | Frames | Picture |", "|---|---|---|---|---|"]
    with (folder / "plates.csv").open("w", newline="", encoding="utf-8") as handle:
        table = csv.writer(handle)
        table.writerow(["start_s", "end_s", "text", "confidence", "frames_seen", "frames_merged", "width_px", "picture"])
        for n, item in enumerate(found, 1):
            name = f"plate-{n:03}.png"
            cv2.imencode(".png", picture(item))[1].tofile(folder / name)
            table.writerow([f"{item['start']:.2f}", f"{item['end']:.2f}", item["text"], f"{item['sure']:.2f}", item["seen"],
                            item["used"], item["width"], name])
            if n == first_unread:
                lines += ["", "## Not readable", "", "| Time | Text | Confidence | Frames | Picture |", "|---|---|---|---|---|"]
            lines.append(f"| {clock(item['start'])} | {item['text'] or '?'} | {item['sure']:.0%} | {item['seen']} | ![]({name}) |")
    (folder / "plates.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    top = sorted(found, key=lambda i: -i["sure"])[:6]
    if top:
        cv2.imencode(".png", cv2.resize(np.vstack([picture(i) for i in top]), None, fx=.6, fy=.6, interpolation=cv2.INTER_AREA))[1].tofile(job.preview_path())
        job.preview()
    job.output("Plate report", folder / "plates.md")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--end", type=float, required=True)
    p.add_argument("--every", type=int, default=2)
    p.add_argument("--out", type=Path)
    p.add_argument("--format", action="append", default=[], help="plate format, L for a letter and D for a digit")
    a = p.parse_args()
    folder = a.out or a.video.with_name(f"{a.video.stem}.plates")
    n = 2
    while folder.exists():
        if a.out:
            sys.exit(f"ERROR: {folder} already exists")
        folder = a.video.with_name(f"{a.video.stem}.plates-{n}")
        n += 1
    with Job("plates", f"Plates: {a.video.name}") as job:
        loading, finding, reading = job.step("Load the models"), job.step("Find plates"), job.step("Merge and read")
        loading.update(0, "the first run downloads them")
        import onnxruntime
        from fast_plate_ocr import LicensePlateRecognizer
        from open_image_models import create_detector
        providers = [x for x in ("DmlExecutionProvider", "CPUExecutionProvider") if x in onnxruntime.get_available_providers()]
        detector = create_detector("yolo-v9-s-608-license-plate-end2end", conf_thresh=.35, providers=providers)
        readers = [LicensePlateRecognizer(m, providers=["CPUExecutionProvider"]) for m in ("cct-s-v2-global-model", "cct-xs-v2-global-model")]
        loading.done()

        source = cv2.VideoCapture(str(a.video))
        source.set(cv2.CAP_PROP_POS_MSEC, a.start * 1000)
        live, ended, n = [], [], 0
        while source.grab():
            second = source.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if second > a.end:
                break
            n += 1
            if n % a.every:
                continue
            ok, frame = source.retrieve()
            if not ok:
                continue
            frame = brighten(frame)
            waiting = list(live)
            for _, box in detect(detector, frame):
                near = min(waiting, key=lambda t: t.distance(n, box), default=None)
                crop = cut(frame, box, second)
                if near is not None and near.distance(n, box) < .8:
                    near.add(n, second, box, crop)
                    waiting.remove(near)
                else:
                    live.append(Track(n, second, box, crop))
            ended += [t for t in live if t.lost(second)]
            live = [t for t in live if not t.lost(second)]
            finding.update((second - a.start) / (a.end - a.start), f"{clock(second)}, {sum(t.seen >= MIN_SEEN for t in ended + live)} sightings")
        source.release()
        if not n:
            raise RuntimeError("no video frames in this range")
        tracks = sorted((t for t in ended + live if t.seen >= MIN_SEEN), key=lambda t: t.first_time)
        for t in tracks:
            t.crops.sort(key=lambda c: -c["quality"])
        finding.done(f"{len(tracks)} sightings")
        found = []
        for i, track in enumerate(tracks, 1):
            found.append(read(readers, track, a.format))
            reading.update(i / len(tracks), f"{i} of {len(tracks)}")
        found = together(found)
        reading.done(f"{len(found)} plates")
        write(folder, a.video, found, job)
        job.data["message"] = f"{sum(map(readable, found))} of {len(found)} plates are readable, fully or in part"
        print(folder / "plates.md")
        print(job.data["message"])
        for i in filter(readable, found):
            print(f"{clock(i['start'])}  {i['text'] or '?':<9} {i['sure']:.0%}  {i['seen']} frames, {i['width']} px wide")


if __name__ == "__main__":
    main()
