---
name: reelforge
description: One raw talking-head take in, a captioned vertical reel out (1080x1920). The take is cropped to 9:16 and transcribed on this Mac, word-synced captions are burned in three words at a time, and a hook card sits on the first seconds. Free, local, under a minute; a new hook re-renders in seconds. Adapted from reelforge (SkynetLabs, MIT). Use for "make a reel from this", "auto-edit this clip", "caption this talking head", "turn this into a reel / short / TikTok", "add a hook card", "reelforge", "/reel".
---

# Reelforge

Run from the project folder with `RF=".claude/skills/reelforge/scripts"`, prefixing commands with
`. .tools/env.sh 2>/dev/null;`. Everything is asked and shown in the chat.

1. **Ask, in one message** (skip what the brief already says): personal or work; the hook (a few words on screen
   for the first 2.5 s, or none) and an optional subline under it. The take goes in `videos/<project>/raw/`.
2. **Render:**

   ```bash
   python3 $RF/auto_reel.py videos/<project>/raw/take.mp4 --hook "Stop editing reels by hand" --sub "It captions itself" \
     --transcript videos/<project>/work/transcript.json \
     --out ~/Movies/"YouTube Renders"/<project>/<project>-v1-1080x1920.mp4 --preview videos/<project>/review/reel-v1.jpg
   ```
   The first run transcribes (Parakeet, local) and keeps the words in `--transcript`; later runs read them, so a
   new hook, subline or font re-renders in seconds.
3. **Show:** send the preview (the hook card and a caption, side by side) with SendUserFile, with the length. Read the
   captions in it: a misheard word is fixed in `transcript.json` and re-rendered, not re-transcribed.
4. **Notes** make v2, v3, ... Once a new version is delivered, the previous one goes to the Trash (`trash`).

## What it does

| Step | How |
|---|---|
| Transcribe | Parakeet through `npx hyperframes transcribe --engine parakeet` (the transcriber the rest of Video maker uses); `--engine whisper` uses faster-whisper when it is installed |
| Crop | Scales to fill 1080x1920 and centre-crops. The speaker should be in the middle of the frame; for an off-centre speaker reframe first (fast-cut) |
| Captions | Three words a line (`--wpl`), capitals, white with a dark outline and a soft shadow, bottom edge 300 px above the bottom (clear of the platform's buttons); a line too wide shrinks, then wraps |
| Hook card | White on a translucent black box from 40 % down, the subline in the accent colour under it, for `--hook-len` seconds |
| Encode | VideoToolbox, then libx264; AAC 160k audio |

Captions and the hook card are drawn as pictures (Pillow) and laid on with ffmpeg's `overlay`, so no ffmpeg with
libass or drawtext is needed.

## Flags

| Flag | Default |
|---|---|
| `--hook`, `--sub` | none (no card) |
| `--hook-len` | 2.5 s |
| `--wpl` | 3 words a caption line |
| `--size` | 66 px captions |
| `--font` | Poppins Bold (`fast-cut/assets/fonts`); any `.ttf` |
| `--accent` | `#E8B84B`, the subline's colour |
| `--transcript` | read when it exists, written when not |
| `--engine` | `auto` (Parakeet), `parakeet`, `whisper` (`--model tiny/base/small/medium`) |
| `--encoder` | `auto`, `videotoolbox`, `x264` |
| `--preview` | a JPG of the hook card and a caption |

## Rules

- Work videos: the company's look sets the font and the accent (`--font`, `--accent`); its footage stays in `videos/`.
- Parakeet can drop sentences in takes over about 3 minutes. Reels are short; cut a long take first (fast-cut).
- Parakeet only knows European languages (English included; it detects which itself). For a take in Hindi, Japanese
  or another language, use `--engine whisper --model small`. That needs faster-whisper installed plus a model download
  of a few hundred MB, so check the free disk space first.
- `scripts/auto_reel.py` started from SkynetLabs' reelforge (MIT, `LICENSE` here); what changed is in `CREDITS.md`.
