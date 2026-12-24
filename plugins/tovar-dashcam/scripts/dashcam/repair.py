"""Rebuild a clip that lost its index because the camera lost power.

A Garmin clip stores one video frame, then one or two sound frames, and repeats. Each video
frame starts with an access unit delimiter (AUD), so the frames can be found without the index.
The file can end with old video that the camera had not overwritten yet. The chain of frames
breaks at that point, and everything after it is dropped.
"""
import collections
import re
import struct
import subprocess
from fractions import Fraction
from pathlib import Path

from . import media

AUD = re.compile(rb"\x00\x00\x00\x02\x09[\x10\x30\x50\x70\x90\xb0\xd0\xf0]")
NAL_TYPES = {1, 5, 6, 7, 8, 9, 12}
MAX_GAP = 8192
START = b"\0\0\0\1"


def parameter_sets(data):
    """The SPS and PPS (decoder settings) of a readable clip."""
    at = data.find(b"avcC")
    if at < 0:
        raise media.MediaError("the reference clip is not H.264")
    box = data[at + 4:at + 4096]
    if box[4] & 3 != 3:
        raise media.MediaError("the reference clip uses a frame layout this repair does not know")
    size = struct.unpack(">H", box[6:8])[0]
    sps, at = box[8:8 + size], 8 + size + 1
    size = struct.unpack(">H", box[at:at + 2])[0]
    return sps, box[at + 2:at + 2 + size]


def frame_at(data, start):
    """The NAL units of the video frame at `start` and where it ends, or None."""
    at, nals = start, []
    while at + 5 <= len(data):
        size, head = struct.unpack(">IB", data[at:at + 5])
        kind = head & 31
        if size < 2 or head & 0x80 or kind not in NAL_TYPES or (kind == 9 and at != start):
            break
        if at + 4 + size > len(data):
            return None
        nals.append(data[at + 4:at + 4 + size])
        at += 4 + size
    return (nals, at) if any(n[0] & 31 in (1, 5) for n in nals) else None


def frames_of(data):
    """The unbroken chain of video frames from the start, and the bytes between them."""
    first = AUD.search(data)
    frames, gaps = [], []
    at = first.start() if first else None
    while at is not None:
        found = frame_at(data, at)
        if not found:
            break
        nals, end = found
        frames.append(nals)
        following = AUD.search(data, end, min(len(data), end + MAX_GAP))
        if not following:
            frames.pop()  # The last frame may be cut, so it is not trusted.
            break
        gaps.append(data[end:following.start()])
        at = following.start()
    return frames, gaps[:len(frames)]


def split_sound(gap, heads, mean):
    """Sound frames in one gap. The usual size and first bytes come from a readable clip."""
    parts = []
    while gap:
        count = max(1, round(len(gap) / mean))
        if count == 1:
            return parts + [gap]
        middle = len(gap) / count
        cuts = [k for k in range(int(middle * .6), int(middle * 1.4) + 1) if gap[k:k + 2] in heads]
        cut = min(cuts, key=lambda k: abs(k - middle)) if cuts else round(middle)
        parts.append(gap[:cut])
        gap = gap[cut:]
    return parts


def sound_shape(reference, data):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "packet=pos,size",
                          "-of", "compact=p=0:nk=0", str(reference)], capture_output=True, text=True)
    packets = [(int(p), int(s)) for s, p in re.findall(r"size=(\d+)\|pos=(\d+)", out.stdout)]
    if not packets:
        return None
    heads = {h for h, n in collections.Counter(data[p:p + 2] for p, _ in packets).items() if n > 1}
    return heads, sum(s for _, s in packets) / len(packets)


def adts(frame, rate, channels):
    """One AAC-LC sound frame with the header that lets ffmpeg read it alone."""
    rates = (96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000)
    size = len(frame) + 7
    return bytes([0xFF, 0xF1, 0x40 | rates.index(rate) << 2 | channels >> 2, (channels & 3) << 6 | size >> 11,
                  size >> 3 & 255, (size & 7) << 5 | 0x1F, 0xFC]) + frame


def repair(broken, reference, out, work):
    """Write the readable part of `broken` to `out`. Returns (seconds, whether the sound is there too)."""
    info = media.probe(reference)
    if not info:
        raise media.MediaError("the reference clip cannot be read")
    good, data = Path(reference).read_bytes(), Path(broken).read_bytes()
    sps, pps = parameter_sets(good)
    frames, gaps = frames_of(data)
    if not frames:
        raise media.MediaError("no video frames found")
    video, sound = media.stream(info, "video"), media.stream(info, "audio")
    raw = Path(work) / "repair.h264"
    raw.write_bytes(START + sps + START + pps + b"".join(START + n for nals in frames for n in nals))
    picture = ["-r", video["r_frame_rate"], "-i", raw]
    tries = []
    shape = sound_shape(reference, good) if sound and sound["codec_name"] == "aac" else None
    if shape:
        pieces = [p for gap in gaps for p in split_sound(gap, *shape)]
        aac = Path(work) / "repair.aac"
        aac.write_bytes(b"".join(adts(p, int(sound["sample_rate"]), sound["channels"]) for p in pieces if len(p) > 6))
        tries.append((True, [*picture, "-i", aac, "-map", "0:v", "-map", "1:a", "-bsf:a", "aac_adtstoasc", "-c", "copy"]))
    if sound:  # Silence, so the clip still joins with the others when its sound cannot be split.
        silence = f"anullsrc=r={sound['sample_rate']}:cl={'mono' if sound['channels'] == 1 else 'stereo'}"
        length = len(frames) / Fraction(video["r_frame_rate"])
        tries.append((False, [*picture, "-f", "lavfi", "-t", f"{float(length):.3f}", "-i", silence, "-map", "0:v", "-map", "1:a",
                              "-c:v", "copy", "-c:a", "aac"]))
    else:
        tries.append((True, [*picture, "-c", "copy"]))
    for with_sound, args in tries:
        try:
            media.run([*args, out])
            if not media.run(["-i", out, "-f", "null", "-"]):
                return media.seconds(media.probe(out)), with_sound
        except media.MediaError:
            pass
    Path(out).unlink(missing_ok=True)
    raise media.MediaError("the rebuilt clip has picture errors")
