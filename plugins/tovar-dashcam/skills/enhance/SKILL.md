---
name: enhance
description: Use when the user wants a video to look better or show more, such as rich crisp colors for a road trip, a brighter night drive, less noise or haze, or wants license plates found and read, by day or in poor light. Works on any video file at any time. To join dashcam clips first use /tovar-dashcam:sessions.
---

# Enhance a video

Always writes a new file. The original never changes.

| The user wants | Mode |
|---|---|
| Rich colors, a road trip, "make it pretty" | `scenic` |
| A dark video they can see | `night` |
| A license plate | `plates`, always on the original video, never on an enhanced one |

Use `python` where `python3` is missing. Times are seconds, `1:30` or `1:02:03`. `--start` and `--end` limit any command to a part. A pane shows the progress by itself.

## Scenic and night

1. Look at the video. Open the picture with Read:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/dashcam.py" frames <video> --out <picture.png> --count 9
   ```

   These frames go to Claude as pictures. The video stays on the computer.
2. Choose the look yourself from what you see: a preset, then small changes. Start near the preset. Natural beats strong: skin, white cars and road signs must keep their real color.
3. Make a before and after picture. Open it with Read, correct the look if needed, then show the user its path:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/dashcam.py" compare <video> --mode scenic --look '{"preset": "vivid", "warmth": 0.15}'
   ```

4. Render only after the user says yes. Run it in the background when the part is longer than about 10 minutes:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/dashcam.py" render <video> --mode scenic --look <the same look>
   ```

`--look` takes a preset name, JSON or the path of a JSON file. Use a file in PowerShell, where quotes in JSON get lost.

| Preset | For |
|---|---|
| `vivid` | Day, green land, blue sky. The default of `scenic`. |
| `golden-hour` | Low sun, sunrise, sunset. |
| `clean` | City, rain, clouds. Light touch. |
| `night` | Dark roads and garages. The default of `night`. |

| Setting | Range | Effect |
|---|---|---|
| `denoise` | 0 to 10 | Less grain. High values smear detail. |
| `light` | -1 to 1 | Darker or brighter. |
| `shadows`, `highlights` | 0 to 1 | Open dark parts, calm bright parts. |
| `haze` | 0 to 1 | Cut haze and windshield glare. |
| `contrast`, `saturation`, `vibrance` | -1 to 1 | `vibrance` lifts weak colors first, so prefer it over `saturation`. |
| `warmth` | -1 to 1 | Cooler or warmer. |
| `tint` | -1 to 1 | Greener or more magenta. |
| `sharpen` | 0 to 1 | Crisper edges. |

When the light changes a lot (tunnel, sunset), use one look per scene, so the color stays steady inside each scene. Times are those of the original video:

```json
[{"from": 0, "to": 620, "preset": "vivid"}, {"from": 620, "to": 700, "preset": "night"}, {"from": 700, "preset": "golden-hour"}]
```

## Plates

Needs `uv` (https://docs.astral.sh/uv/). The first run downloads the models, then it works offline.

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/dashcam.py" plates <video> --start 9:55 --end 10:25 --format LLLDDD --format LLLDDL
```

- Ask for the moment that matters and use a short part around it. A long video takes long.
- Give the plate formats of the country when you know them (L letter, D digit). Colombia: `LLLDDD` for cars, `LLLDDL` for motorcycles.
- `--every 1` looks at every frame. Use it for a car that passes fast.

It follows each plate, lines its frames up and merges them. Only real pixels are used. The report `plates.md` has the time, text, confidence and pictures: the best single frame on the left, the merged one on the right.

Tell the user, every time:

1. The text is a suggestion. `?` means the frames do not agree. Never fill in a `?` yourself or guess a letter from the picture as a fact.
2. Look-alikes (0 and O, 8 and B, H and W) can be wrong even with high confidence.
3. For an accident or a claim, keep the original clip. It is the evidence, not the enhanced picture.

A plate under about 45 pixels wide, washed out by light or blurred by speed often cannot be read. Say so plainly.
