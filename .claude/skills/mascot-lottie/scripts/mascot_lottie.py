#!/usr/bin/env python3
"""mascot_lottie.py: the Glance mascot's Lottie set (29 clips: moods that loop, moves that play once, the thinking card's
run) as an animation style for HyperFrames films.

  python3 mascot_lottie.py list                         the clips: name, mood or move, length, when to use it
  python3 mascot_lottie.py vendor                       fetch lottie-web (pinned, checksum-checked) once
  python3 mascot_lottie.py install --public W/public [--clips hop,05-happy,...]
                                                        copy the player, the runtime and the clips into a film's public/
                                                        folder and add their <script> tags to its index.html
  python3 mascot_lottie.py preview --out DIR [--groups moods,moves,thinking,chain] [--bg dark|light] [--render]
                                                        preview films: every clip playing in a labelled cell
  python3 mascot_lottie.py stills --out DIR [--groups moods,thinking] [--clips idle,hop@20] [--size 720] [--zip]
                                                        transparent PNGs, one per clip at its most telling frame

Run from the project folder. Everything is local: only `vendor` touches the network (cdn.jsdelivr.net, once).
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
ASSETS = os.path.join(SKILL, "assets")
LOTTIE = os.path.join(ASSETS, "lottie")
RUNTIME = os.path.join(ASSETS, "mascot-lottie.js")
VENDOR = os.path.join(ASSETS, "vendor", "lottie.min.js")
GSAP = os.path.join(os.path.dirname(SKILL), "youtube-edit", "assets", "vendor", "gsap.min.js")
LOTTIE_URL = "https://cdn.jsdelivr.net/npm/lottie-web@5.12.2/build/player/lottie.min.js"
LOTTIE_SHA256 = "a0757321f974527bda3cc2593bf56cc7ffe4578421249ced6ae49ffb1c529f90"
GROUPS = {"moods": ("loop", "Moods", "Loop while the state lasts"),
          "moves": ("once", "Moves", "Play once, then back to a mood (shown replaying)"),
          "thinking": ("thinking", "Thinking card", "The thinking card's own run, in order"),
          "chain": (None, "A chain", "Moves and moods one after another: each swap lands on the rest pose")}
THINK_ORDER = ["22", "04", "23", "24", "25", "26", "18", "27", "28", "29"]
STILLS_JS = os.path.join(ASSETS, "stills.js")
# the frame that shows each clip best (picked by eye from 8 candidates per clip); moves without a pick use the middle
KEY_FRAMES = {"01-idle": 68, "02-listening": 40, "03-asking": 40, "05-happy": 68, "06-surprised": 68, "07-sorry": 68,
              "08-sleeping": 126, "09-composing": 41, "10-talking": 45, "21-peek": 94, "22-thinking-start": 50, "04-thinking": 74,
              "23-thinking-nod": 21, "24-thinking-shake": 18, "25-thinking-tilt": 32, "26-thinking-idea": 24, "18-thinking-done": 18,
              "27-thinking-perch": 103, "28-thinking-open": 27, "29-thinking-close": 22}
CHAIN = [["move", "11-enter-portal"], ["mood", "01-idle", 3.0], ["move", "17-wiggle"], ["mood", "03-asking", 3.0],
         ["move", "13-nod"], ["mood", "05-happy", 3.0], ["move", "20-confetti"], ["mood", "01-idle", 2.0]]


def load(path):
    with open(path) as f:
        return json.load(f)


def read(path):
    with open(path) as f:
        return f.read()


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def index():
    return load(os.path.join(LOTTIE, "index.json"))


def stem(f):
    return f[:-5] if f.endswith(".json") else f


def aliases(idx):
    """'hop' -> '15-hop', 'thinking-done' -> '18-thinking-done' (the number is optional when naming a clip)."""
    return {stem(x["file"])[3:]: stem(x["file"]) for x in idx}


def resolve(names, idx):
    al, known, out = aliases(idx), {stem(x["file"]) for x in idx}, []
    for n in names:
        n = stem(n.strip())
        if not n:
            continue
        k = n if n in known else al.get(n)
        if not k:
            raise SystemExit("no clip '%s' (python3 mascot_lottie.py list)" % n)
        if k not in out:
            out.append(k)
    return out


def cmd_list(a):
    idx = index()
    if a.json:
        print(json.dumps(idx, indent=1))
        return
    for g, (grp, title, sub) in GROUPS.items():
        if not grp:
            continue
        print("\n%s (%s)" % (title, sub))
        for x in [x for x in idx if x["group"] == grp]:
            print("  %-22s %-4s %4.1f s  %s" % (stem(x["file"]), "loop" if x["kind"] == "loop" else "once", x["seconds"], x["trigger"]))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""):
            h.update(b)
    return h.hexdigest()


def ensure_vendor(src=None):
    """lottie-web 5.12.2 (MIT): from --lottie-js, or downloaded once into assets/vendor/ (not committed)."""
    if src:
        return src
    if os.path.exists(VENDOR) and sha256(VENDOR) == LOTTIE_SHA256:
        return VENDOR
    os.makedirs(os.path.dirname(VENDOR), exist_ok=True)
    tmp = VENDOR + ".part"
    urllib.request.urlretrieve(LOTTIE_URL, tmp)
    if sha256(tmp) != LOTTIE_SHA256:
        os.remove(tmp)
        raise SystemExit("lottie-web download did not match its checksum; nothing installed")
    os.replace(tmp, VENDOR)
    return VENDOR


def cmd_vendor(a):
    print(ensure_vendor(a.lottie_js))


def data_js(names):
    idx = index()
    data = {n: load(os.path.join(LOTTIE, n + ".json")) for n in names}
    al = {k: v for k, v in aliases(idx).items() if v in data}
    return ("/* the Glance mascot's Lottie clips (mascot-lottie skill) */\nwindow.MASCOT_LOTTIES = " +
            json.dumps(data, separators=(",", ":")) + ";\nwindow.MASCOT_LOTTIE_ALIASES = " + json.dumps(al) + ";\n")


TAGS = ['<script src="vendor/lottie.min.js"></script>', '<script src="vendor/mascot-lotties.js"></script>',
        '<script src="vendor/mascot-lottie.js"></script>']


def install(public, names, lottie_js=None):
    vend = os.path.join(public, "vendor")
    os.makedirs(vend, exist_ok=True)
    shutil.copy(ensure_vendor(lottie_js), os.path.join(vend, "lottie.min.js"))
    shutil.copy(RUNTIME, os.path.join(vend, "mascot-lottie.js"))
    write(os.path.join(vend, "mascot-lotties.js"), data_js(names))
    page = os.path.join(public, "index.html")
    added = False
    if os.path.exists(page):
        html = read(page)
        if TAGS[2] not in html:
            m = re.search(r'<script src="vendor/gsap\.min\.js"></script>', html)
            if not m:
                raise SystemExit("index.html has no vendor/gsap.min.js script tag to follow; add the three tags by hand:\n  " + "\n  ".join(TAGS))
            html = html[:m.end()] + "".join(TAGS) + html[m.end():]
            write(page, html)
            added = True
    return added


def cmd_install(a):
    idx = index()
    names = resolve(a.clips.split(","), idx) if a.clips else [stem(x["file"]) for x in idx]
    added = install(a.public, names, a.lottie_js)
    size = os.path.getsize(os.path.join(a.public, "vendor", "mascot-lotties.js")) / 1e6
    print("installed %d clips (%.1f MB) in %s/vendor%s" % (len(names), size, a.public, "; script tags added to index.html" if added else ""))


# ---------------------------------------------------------------------------------------------------- previews
PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>%(title)s</title><style>
  html,body{margin:0;background:%(bg)s}
  #stage{position:relative;width:1920px;height:1080px;overflow:hidden;font-family:-apple-system,"Helvetica Neue",Arial,sans-serif;background:%(stagebg)s}
  .h1{position:absolute;left:64px;top:44px;font-size:44px;color:%(ink)s;font-weight:600;letter-spacing:-.01em}
  .h2{position:absolute;left:64px;top:100px;font-size:20px;color:%(sub)s}
  .cell{position:absolute;width:336px;height:440px}
  .lab{position:absolute;left:14px;right:14px;top:314px;font-size:21px;color:%(ink)s;font-weight:600}
  .meta{position:absolute;left:14px;top:344px;font-size:15px;color:%(acc)s;letter-spacing:.04em;text-transform:uppercase}
  .trig{position:absolute;left:14px;right:10px;top:370px;font-size:14px;line-height:1.35;color:%(sub)s}
  .step{position:absolute;left:1180px;font-size:24px;color:%(sub)s;opacity:.45}
</style></head><body>
<div id="stage" data-composition-id="prev" data-start="0" data-duration="%(D)s" data-fps="30" data-width="1920" data-height="1080">
  <div class="h1">Glance mascot · %(title)s</div><div class="h2">%(subtitle)s</div>
  %(cells)s
</div>
<script src="vendor/gsap.min.js"></script>%(tags)s
<script>
  var root = gsap.timeline({ paused: true }), CELLS = %(cj)s, CHAIN = %(chain)s, D = %(D)s, DARK = %(dark)s;
  CELLS.forEach(function (c, i) {
    var m = MascotLottie.create(document.getElementById("c" + i), { timeline: root, x: 168, y: 162, size: 160, halo: DARK });
    if (c.kind === "loop") m.mood(c.name, 0, D);
    else for (var t = 0.4 + (i %% 5) * 0.15; t < D - 0.2; t = m.move(c.name, t) + 0.7) {}
  });
  if (CHAIN.length) {
    var m = MascotLottie.create(document.getElementById("stage"), { timeline: root, x: 640, y: 600, size: 300, halo: DARK }), t = 0.4;
    CHAIN.forEach(function (s, k) {
      var el = document.getElementById("s" + k), t1 = m.run(t, [s]);
      root.to(el, { opacity: 1, color: DARK ? "#F3EEFF" : "#111519", duration: 0.2 }, t);
      root.to(el, { opacity: 0.45, color: DARK ? "#A79CC9" : "#5F6971", duration: 0.2 }, t1);
      t = t1;
    });
  }
  MascotLottie.ready().then(function () {
    root.seek(0);
    window.__timelines = window.__timelines || {};
    window.__timelines["prev"] = root;
  });
</script></body></html>
"""


def build_preview(out, group, bg="dark", lottie_js=None, gsap_js=None):
    idx = index()
    grp, title, sub = GROUPS[group]
    dark = bg == "dark"
    proj = os.path.join(out, "prev-" + group)
    names = []
    cells_html, cells, chain_html, D = [], [], [], 9.0
    if group == "chain":
        names = resolve([s[1] for s in CHAIN], idx)
        sec = {stem(x["file"]): x["frames"] / 60.0 for x in idx}
        # moods round up to whole loops in run(), as the runtime does
        D = 0.4 + sum(sec[s[1]] if s[0] == "move" else -(-s[2] // sec[s[1]]) * sec[s[1]] for s in CHAIN) + 3.0
        for k, s in enumerate(CHAIN):
            label = "%s  %s" % ("loop" if s[0] == "mood" else "once", s[1] + (" · %.1f s" % (-(-s[2] // sec[s[1]]) * sec[s[1]]) if s[0] == "mood" else ""))
            chain_html.append('<div class="step" id="s%d" style="top:%dpx">%s</div>' % (k, 260 + k * 64, label))
    else:
        items = [x for x in idx if x["group"] == grp]
        if grp == "thinking":
            items.sort(key=lambda x: THINK_ORDER.index(x["file"][:2]))
        names = [stem(x["file"]) for x in items]
        x0 = (1920 - 5 * 352) // 2
        for i, x in enumerate(items):
            trig = x["trigger"] if len(x["trigger"]) < 118 else x["trigger"][:115].rsplit(" ", 1)[0] + "…"
            kind = "loop" if x["kind"] == "loop" else "once"
            cells.append({"name": stem(x["file"]), "kind": kind})
            cells_html.append('<div class="cell" id="c%d" style="left:%dpx;top:%dpx"><div class="lab">%s · %s</div>'
                              '<div class="meta">%s · %.1f s</div><div class="trig">%s</div></div>'
                              % (i, x0 + (i % 5) * 352, 150 + (i // 5) * 456, x["file"][:2], x["title"], kind, x["seconds"], trig))
    os.makedirs(proj, exist_ok=True)
    gsrc = gsap_js or GSAP
    if not os.path.exists(gsrc):
        raise SystemExit("GSAP not found at %s (bash setup.sh fetches it)" % gsrc)
    os.makedirs(os.path.join(proj, "vendor"), exist_ok=True)
    shutil.copy(gsrc, os.path.join(proj, "vendor", "gsap.min.js"))
    install(proj, names, lottie_js)
    page = PAGE % {"title": title, "subtitle": sub, "D": round(D, 2), "cj": json.dumps(cells), "chain": json.dumps(CHAIN if group == "chain" else []),
                   "dark": "true" if dark else "false", "tags": "".join(TAGS),
                   "cells": "\n  ".join(cells_html + chain_html),
                   "bg": "#120F1C" if dark else "#F4F7FA",
                   "stagebg": "radial-gradient(ellipse at 50% 0%,#211A38 0%,#120F1C 60%)" if dark else "linear-gradient(180deg,#FFFFFF 0%,#EEF3F7 100%)",
                   "ink": "#F3EEFF" if dark else "#111519", "sub": "#A79CC9" if dark else "#5F6971", "acc": "#B9A6FF" if dark else "#2F5F7E"}
    write(os.path.join(proj, "index.html"), page)
    write(os.path.join(proj, "hyperframes.json"), json.dumps({"media": {"autoProxy": True}}))
    return proj, D


def cmd_preview(a):
    out = os.path.abspath(a.out)
    for g in [g.strip() for g in a.groups.split(",") if g.strip()]:
        if g not in GROUPS:
            raise SystemExit("unknown group %s (moods, moves, thinking, chain)" % g)
        proj, D = build_preview(out, g, a.bg, a.lottie_js, a.gsap_js)
        if a.render:
            mp4 = os.path.join(out, "mascot-lotties-%s.mp4" % g)
            r = subprocess.run(["npx", "hyperframes", "render", "--format", "mp4", "--quiet", "--output", mp4], cwd=proj,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            if r.returncode or not os.path.exists(mp4):
                raise SystemExit("render failed for %s:\n%s" % (g, r.stderr[-2000:]))
            print(mp4, "(%.1f s)" % D)
        else:
            print(proj)


def stills_jobs(groups, clips, idx):
    """[[file, frame, out name], ...]: by group (moods/, moves/, thinking/ numbered in the card's order) or named clips."""
    by = {stem(x["file"]): x for x in idx}
    picked = []
    for g in groups:
        grp = GROUPS[g][0]
        items = [x for x in idx if x["group"] == grp]
        if grp == "thinking":
            items.sort(key=lambda x: THINK_ORDER.index(x["file"][:2]))
        for x in items:
            step = {"22": 1, "04": 2, "18": 4, "27": 5, "28": 6, "29": 6}.get(x["file"][:2], 3) if grp == "thinking" else None
            picked.append((stem(x["file"]), None, "%s/%s%s.png" % (g, "%d-" % step if step else "", stem(x["file"]))))
    for c in clips:
        name, _, fr = c.partition("@")
        k = resolve([name], idx)[0]
        picked.append((k, int(fr) if fr else None, "%s%s.png" % (k, "-f" + fr if fr else "")))
    jobs = []
    for k, fr, out in picked:
        frames = by[k]["frames"]
        f = fr if fr is not None else KEY_FRAMES.get(k, frames // 2)
        if not 0 <= f < frames:
            raise SystemExit("%s has frames 0-%d" % (k, frames - 1))
        jobs.append([k + ".json", f, out])
    return jobs


def cmd_stills(a):
    idx = index()
    groups = [g.strip() for g in a.groups.split(",") if g.strip()] if a.groups else []
    for g in groups:
        if g not in ("moods", "moves", "thinking"):
            raise SystemExit("unknown group %s (moods, moves, thinking)" % g)
    clips = [c.strip() for c in a.clips.split(",") if c.strip()] if a.clips else []
    if not groups and not clips:
        groups = ["moods", "thinking"]
    jobs = stills_jobs(groups, clips, idx)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    spec = os.path.join(out, ".stills-jobs.json")
    write(spec, json.dumps({"lottieDir": LOTTIE, "lib": ensure_vendor(a.lottie_js), "out": out, "size": a.size,
                            "pad": round(a.size / 8), "jobs": jobs}))
    r = subprocess.run(["node", STILLS_JS, spec], cwd=os.getcwd(), capture_output=True, text=True)
    os.remove(spec)
    if r.returncode:
        raise SystemExit("stills failed:\n" + r.stderr[-2000:])
    print("%d PNGs (%d x %d, transparent) in %s" % (len(jobs), a.size + 2 * round(a.size / 8), a.size + 2 * round(a.size / 8), out))
    if a.zip:
        z = shutil.make_archive(out, "zip", out)
        print(z)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--json", action="store_true"); p.set_defaults(fn=cmd_list)
    p = sub.add_parser("vendor"); p.add_argument("--lottie-js"); p.set_defaults(fn=cmd_vendor)
    p = sub.add_parser("install"); p.add_argument("--public", required=True); p.add_argument("--clips", default="")
    p.add_argument("--lottie-js"); p.set_defaults(fn=cmd_install)
    p = sub.add_parser("preview"); p.add_argument("--out", required=True); p.add_argument("--groups", default="moods,moves,thinking,chain")
    p.add_argument("--bg", choices=["dark", "light"], default="dark"); p.add_argument("--render", action="store_true")
    p.add_argument("--lottie-js"); p.add_argument("--gsap-js"); p.set_defaults(fn=cmd_preview)
    p = sub.add_parser("stills"); p.add_argument("--out", required=True); p.add_argument("--groups", default="")
    p.add_argument("--clips", default=""); p.add_argument("--size", type=int, default=720); p.add_argument("--zip", action="store_true")
    p.add_argument("--lottie-js"); p.set_defaults(fn=cmd_stills)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
