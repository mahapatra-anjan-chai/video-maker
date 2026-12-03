#!/usr/bin/env python3
"""reelforge: one raw talking-head take -> a captioned vertical reel (1080x1920): cropped to 9:16, word-synced
captions burned in, a hook card on the first seconds.

Adapted from reelforge by SkynetLabs (Waseem Nasir), MIT: LICENSE next to SKILL.md, source and commit in CREDITS.md.
Changed for Video maker:
  - transcription: the Parakeet transcriber Video maker already uses (`npx hyperframes transcribe --engine parakeet`),
    or faster-whisper when it is installed (`--engine whisper`); `--transcript` keeps the words, so a new hook
    re-renders in seconds;
  - the captions and the hook card are drawn with Pillow and laid on with ffmpeg's overlay filter, so no libass or
    drawtext is needed (the ffmpeg on most Macs here has neither);
  - encoder: VideoToolbox, then libx264 (no NVENC on a Mac);
  - no promo defaults: the hook card shows only when --hook is given.

  python3 auto_reel.py take.mp4 --hook "Stop editing reels by hand" --sub "It captions itself" \
      --transcript work/transcript.json --out reel.mp4 [--preview reel.jpg]
"""
import argparse, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
W, H = 1080, 1920
FONTS = [os.path.join(ROOT, ".claude", "skills", "fast-cut", "assets", "fonts", "Poppins-Bold.ttf"),
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def need(binname):
    if shutil.which(binname) is None:
        sys.exit(f"[x] '{binname}' not found on PATH. Install it, then retry.")


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        sys.exit(f"[x] can't read the length of {path}")


# ---- words ------------------------------------------------------------------------------------------------------

def read_words(path):
    """[(start, end, text)] from a Parakeet transcript.json (a list of words, or {"words": [...]})."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    ws = d["words"] if isinstance(d, dict) else d
    return [(float(w["start"]), float(w["end"]), w["text"].strip()) for w in ws if w.get("text", "").strip()]


def write_words(words, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump([{"id": "w%d" % i, "text": t, "start": round(s, 3), "end": round(e, 3)}
                   for i, (s, e, t) in enumerate(words)], f, indent=1)


def transcribe(src, engine, model_size, work):
    if engine == "auto":
        engine = "parakeet" if shutil.which("npx") else "whisper"
    if engine == "whisper":
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            sys.exit("[x] faster-whisper is not installed; use --engine parakeet (Video maker's transcriber).")
        print(f"[*] Transcribing with faster-whisper ({model_size}, local)…")
        segments, _ = WhisperModel(model_size, device="cpu", compute_type="int8").transcribe(src, word_timestamps=True)
        words = [(w.start, w.end, w.word.strip()) for seg in segments for w in (seg.words or []) if w.word.strip()]
    else:
        need("npx")
        print("[*] Transcribing with Parakeet (local)…")
        wav = os.path.join(work, "audio.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
        r = subprocess.run(["npx", "hyperframes", "transcribe", wav, "-d", work, "--engine", "parakeet", "--json"],
                           cwd=ROOT, capture_output=True, text=True)
        out = os.path.join(work, "transcript.json")
        if r.returncode != 0 or not os.path.exists(out):
            sys.exit("[x] Parakeet failed (install it with `npx hyperframes models install parakeet`):\n" + r.stderr[-1200:])
        words = read_words(out)
    if not words:
        sys.exit("[x] No speech detected. Is there audio in the clip?")
    print(f"[*] {len(words)} words timestamped.")
    return words


def chunks(words, per_line=3):
    """Caption lines: `per_line` words each, upper case, shown from the first word's start to the last word's end
    (never past the next line's start)."""
    out = []
    for i in range(0, len(words), per_line):
        c = words[i:i + per_line]
        out.append([c[0][0], c[-1][1], " ".join(w[2] for w in c).upper().replace("\n", " ")])
    for a, b in zip(out, out[1:]):
        a[1] = min(a[1], b[0])
    return [tuple(c) for c in out if c[1] - c[0] > 0.02]


def timeline(lines, length):
    """[(index or None, seconds)] covering 0..length: each caption line by its index, None for the gaps."""
    t, out = 0.0, []
    for i, (s, e, _) in enumerate(lines):
        s, e = max(s, t), min(e, length)
        if e <= s:
            continue
        if s - t > 0.001:
            out.append((None, s - t))
        out.append((i, e - s))
        t = e
    if length - t > 0.001:
        out.append((None, length - t))
    return out


# ---- pictures ---------------------------------------------------------------------------------------------------

def font(size, path=None):
    from PIL import ImageFont
    for p in ([path] if path else []) + FONTS:
        if p and os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def fitted(text, size, maxw, path=None, floor=0.5):
    """The font at `size`, shrunk until `text` fits `maxw` (down to `floor` of it)."""
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    s = size
    while s > size * floor:
        f = font(s, path)
        if d.textlength(text, font=f) <= maxw:
            return f
        s -= 2
    return font(int(size * floor), path)


def wrap(text, f, maxw):
    """Lines no wider than `maxw`; two lines are balanced (no single word left alone on the second)."""
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    words = text.split()
    lines, cur = [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if cur and d.textlength(nxt, font=f) > maxw:
            lines.append(cur); cur = w
        else:
            cur = nxt
    lines += [cur] if cur else []
    if len(lines) == 2:
        splits = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
        lines = list(min(splits, key=lambda s: max(d.textlength(s[0], font=f), d.textlength(s[1], font=f))))
    return lines


def caption_png(text, path, size=66, margin_v=300, fontpath=None):
    """One caption, bottom-centre: white, a 5 px dark outline and a soft shadow (the original's ASS style). Too wide at
    three quarters of `size`, it goes on two balanced lines."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    maxw = W - 140
    f = fitted(text, size, maxw, fontpath, floor=0.75)
    lines = [text]
    if d.textlength(text, font=f) > maxw and len(text.split()) > 1:
        lines = wrap(text, font(size, fontpath), maxw)
        widest = max(lines, key=lambda ln: d.textlength(ln, font=f))
        f = fitted(widest, size, maxw, fontpath, floor=0.4)
    step = int(f.size * 1.15)
    for n, ln in enumerate(reversed(lines)):
        x, y = W / 2, H - margin_v - n * step
        d.text((x + 2, y + 2), ln, font=f, anchor="md", fill=(0, 0, 0, 128), stroke_width=5, stroke_fill=(0, 0, 0, 128))
        d.text((x, y), ln, font=f, anchor="md", fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(16, 16, 16, 255))
    im.save(path)


def hook_png(hook, sub, path, accent="#E8B84B", fontpath=None):
    """The hook card: white text on a translucent black box from 40 % down, the subline in the accent under it."""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f = font(78, fontpath)
    lines = wrap(hook, f, W - 160)
    if len(lines) > 2:
        f = fitted(hook, 78, 2 * (W - 160), fontpath); lines = wrap(hook, f, W - 160)
    y, pad, gap = int(H * 0.40), 22, 14
    boxes = []
    for ln in lines:
        l, t, r, b = d.textbbox((W / 2, y), ln, font=f, anchor="ma")
        boxes.append((ln, y, l, t, r, b)); y = b + gap
    top, bottom = min(b[3] for b in boxes), max(b[5] for b in boxes)
    left, right = min(b[2] for b in boxes), max(b[4] for b in boxes)
    d.rectangle((left - pad, top - pad, right + pad, bottom + pad), fill=(0, 0, 0, 140))
    for ln, ly, *_ in boxes:
        d.text((W / 2, ly), ln, font=f, anchor="ma", fill=(255, 255, 255, 255))
    if sub:
        fs = fitted(sub, 42, W - 160, fontpath)
        d.text((W / 2, bottom + pad + 30), sub, font=fs, anchor="ma", fill=accent)
    im.save(path)


# ---- render -----------------------------------------------------------------------------------------------------

def caption_track(lines, length, work, size, fontpath):
    """Caption PNGs and an ffconcat list that shows each for exactly its line's time (blank in the gaps)."""
    blank = os.path.join(work, "blank.png")
    from PIL import Image
    Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank)
    rows = ["ffconcat version 1.0"]
    for i, secs in timeline(lines, length):
        p = blank
        if i is not None:
            p = os.path.join(work, "cap%04d.png" % i)
            if not os.path.exists(p):
                caption_png(lines[i][2], p, size, fontpath=fontpath)
        rows += ["file '%s'" % p.replace("'", "'\\''"), "duration %.3f" % secs]
    rows += ["file '%s'" % blank.replace("'", "'\\''")]        # the list's last duration only counts when a file follows
    lst = os.path.join(work, "captions.ffconcat")
    with open(lst, "w", encoding="utf-8") as f:
        f.write("\n".join(rows) + "\n")
    return lst


def render(src, captions, hook, hook_len, out, encoder="auto"):
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-f", "concat", "-safe", "0", "-i", captions]
    graph = ("[0:v]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,setsar=1[b];"
             "[1:v]format=rgba[c];[b][c]overlay=0:0:eof_action=pass[v1]" % (W, H, W, H))
    last = "v1"
    if hook:
        cmd += ["-loop", "1", "-framerate", "30", "-t", "%.3f" % hook_len, "-i", hook]
        graph += ";[2:v]format=rgba[h];[v1][h]overlay=0:0:eof_action=pass[v2]"; last = "v2"
    graph += ";[%s]format=yuv420p[v]" % last
    cmd += ["-filter_complex", graph, "-map", "[v]", "-map", "0:a?", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
    tries = {"videotoolbox": ["-c:v", "h264_videotoolbox", "-b:v", "12M"], "x264": ["-c:v", "libx264", "-preset", "medium", "-crf", "20"]}
    order = ["videotoolbox", "x264"] if encoder == "auto" else [encoder]
    for name in order:
        print("[*] Rendering (%s)…" % name)
        r = subprocess.run(cmd + tries[name] + [out], capture_output=True, text=True)
        if r.returncode == 0:
            return
        print("[!] %s failed, trying the next encoder." % name)
    sys.exit("[x] ffmpeg failed:\n" + r.stderr[-1500:])


def preview(out, times, path):
    """The reel at a few moments (e.g. the hook card and a caption), side by side, half size, for the chat."""
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for t in times:
        cmd += ["-ss", "%.2f" % t, "-i", out]
    graph = "".join("[%d:v]scale=%d:%d[p%d];" % (i, W // 2, H // 2, i) for i in range(len(times)))
    graph += "".join("[p%d]" % i for i in range(len(times))) + ("hstack=inputs=%d[v]" % len(times) if len(times) > 1 else "null[v]")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    subprocess.run(cmd + ["-filter_complex", graph, "-map", "[v]", "-frames:v", "1", "-q:v", "3", path], check=True)


def main():
    p = argparse.ArgumentParser(description="One raw take -> a captioned, hook-carded 9:16 reel")
    p.add_argument("input", help="raw clip (mp4/mov)")
    p.add_argument("--hook", default="", help="on-screen hook card (none when empty)")
    p.add_argument("--sub", default="", help="the hook's subline, in the accent colour")
    p.add_argument("--out", default="reel.mp4", help="output file")
    p.add_argument("--hook-len", type=float, default=2.5, help="hook card seconds")
    p.add_argument("--engine", default="auto", choices=["auto", "parakeet", "whisper"], help="transcriber")
    p.add_argument("--model", default="base", help="faster-whisper size: tiny|base|small|medium")
    p.add_argument("--transcript", help="transcript.json: read when it exists, written after transcribing when not")
    p.add_argument("--wpl", type=int, default=3, help="words per caption line")
    p.add_argument("--size", type=int, default=66, help="caption font size (px at 1080x1920)")
    p.add_argument("--font", help="a .ttf for the captions and the hook (default: Poppins Bold)")
    p.add_argument("--accent", default="#E8B84B", help="the subline's colour")
    p.add_argument("--encoder", default="auto", choices=["auto", "videotoolbox", "x264"])
    p.add_argument("--preview", help="write a JPG of the hook card and a caption side by side")
    a = p.parse_args()

    need("ffmpeg"); need("ffprobe")
    src = os.path.abspath(a.input)
    if not os.path.exists(src):
        sys.exit(f"[x] input not found: {src}")
    out = os.path.abspath(os.path.expanduser(a.out))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    length = duration(src)
    work = tempfile.mkdtemp(prefix="reelforge_")
    try:
        if a.transcript and os.path.exists(a.transcript):
            words = read_words(a.transcript)
            print(f"[*] {len(words)} words from {a.transcript}")
        else:
            words = transcribe(src, a.engine, a.model, work)
            if a.transcript:
                write_words(words, a.transcript)
        lines = chunks(words, a.wpl)
        captions = caption_track(lines, length, work, a.size, a.font)
        hook = None
        if a.hook:
            hook = os.path.join(work, "hook.png")
            hook_png(a.hook, a.sub, hook, a.accent, a.font)
        render(src, captions, hook, min(a.hook_len, length), out, a.encoder)
        if a.preview:
            after = [(s + e) / 2 for s, e, _ in lines if s >= a.hook_len] or [length / 2]
            times = ([min(a.hook_len / 2, length / 2)] if hook else []) + [after[0]]
            preview(out, times, a.preview)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n[OK] Reel ready -> {out}  ({length:.1f} s, {len(lines)} caption lines)")


if __name__ == "__main__":
    main()
