# tovar-dashcam

Dashcam clips to one video per drive, with a live progress pane and optional enhancement. Made for Garmin cards (`GRMN*.MP4`). The enhancement works on any video.

| Command | What you can do |
|---|---|
| `/tovar-dashcam:sessions` | List the drives on a card, join each one into a video, repair broken clips, and clean the card when you ask. |
| `/tovar-dashcam:enhance` | `scenic` colors, `night` light, or `plates`: find and read license plates. |
| `/dashcam` | Open the progress pane again. |

## The pane

It opens by itself when a run starts: a bar per drive, the current clip, warnings, a before and after picture, and each finished file with a button that shows it in your file manager. It draws in the terminal and in local Code sessions of the Claude desktop app. Install the plugin from a terminal at the user level for the desktop app. In a terminal without picture support, the picture shows as text.

## What it needs

| Tool | For |
|---|---|
| Python 3.10 or newer, `ffmpeg`, `ffprobe` | Everything |
| `uv` | `plates` only. It installs the plate models on the first run. |

An NVIDIA card makes `scenic` and `night` faster. Without one it uses the processor.

## What to know

- The card is only read. Clips are deleted only by `cleanup --yes`, and never from a drive with a broken clip or a video of another length.
- Joining does not change the picture quality.
- Videos stay on your computer. For `scenic` and `night`, Claude looks at a few still frames.
- `plates` merges many frames of the same plate and never invents detail. The text is a suggestion, and `?` marks a letter the frames do not agree on. Keep the original clip as evidence.
- Run files are in `<config>/tovar-dashcam/jobs`. The newest 20 are kept.

Plate detection and reading use [open-image-models](https://github.com/ankandrew/open-image-models) and [fast-plate-ocr](https://github.com/ankandrew/fast-plate-ocr), both MIT.
