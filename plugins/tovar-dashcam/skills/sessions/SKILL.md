---
name: sessions
description: Use when the user has a dashcam card or a folder of short Garmin clips (GRMN*.MP4, with .GLV files) and wants one video per drive, wants the drives of a day, wants a broken clip repaired, or wants the clips deleted from the card after joining. To improve the picture, colors or license plates of a video use /tovar-dashcam:enhance.
---

# Dashcam sessions

One video per drive, joined straight from the card without quality loss. The card is only read.

## Rules

1. **Never delete clips by hand.** Only `cleanup --yes` deletes, and only after the user asked for it and saw the list without `--yes`.
2. **Use a folder off the card for `--out`.** Cards are often nearly full, and FAT32 allows 4 GB per file.
3. A pane opens by itself and shows the progress. Do not repeat the progress in the chat.

Use `python` where `python3` is missing. Needs `ffmpeg` and `ffprobe`.

## Steps

1. List the drives and show them to the user:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/dashcam.py" preview <folder>
   ```

2. Agree on which drives and the output folder. Skip the question when the user already said both.
3. Join. Run it in the background when the drives are more than about 10 GB:

   ```
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/dashcam.py" join <folder> --out <folder> --date 2026-12-24
   ```

4. Report the videos, and each warning.
5. Offer `/tovar-dashcam:enhance` once, in one line.

| Option | Use |
|---|---|
| `--date YYYY-MM-DD` | Only drives of that day. Can repeat. |
| `--session <name>` | Only the drive with this name from `preview`. Can repeat. |
| `--gap <minutes>` | Minutes without clips that start a new drive, 15 by default. Use the same value in every command. |
| `--no-repair` | Leave broken clips out instead of repairing them. |

## Results per drive

| Word | Meaning |
|---|---|
| `ok` | Every clip is in the video, and the length matches. |
| `repaired` | A broken clip was rebuilt in part. The warning says how many seconds, and if the sound is lost. |
| `incomplete` | A broken clip could not be rebuilt and is not in the video. |
| `exists` | The video was already there. |
| `failed` | Not made. The warning says why. |

A clip breaks when the camera loses power while it saves. The end of such a file can hold old video from another day. The repair drops that part.

## Cleanup

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/dashcam.py" cleanup <folder> --out <folder>
```

This lists what is safe to delete. After the user agrees, add `--yes`. It keeps every drive that has a broken clip, no joined video or another length. Deleting cannot be undone.

## Dates

Names come from the file time, which follows the camera clock. The clock can be wrong until the camera finds GPS. If a time looks odd, make a picture with `frames` (see `/tovar-dashcam:enhance`) and compare the stamp with the daylight.
