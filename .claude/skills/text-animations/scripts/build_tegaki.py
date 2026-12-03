#!/usr/bin/env python3
"""Rebuild vendor/tegaki/ from a checkout of tegaki (https://github.com/gkurt/tegaki, MIT):

  python3 build_tegaki.py --src ~/Desktop/tegaki [--esbuild PATH]

writes tegaki.js (the core engine as one browser script: window.Tegaki) and caveat.js (the Caveat stroke font:
window.TegakiFonts.caveat, its glyph data and the 88 KB subset font inlined as a data: URL, so it works from a file,
a server or a widget alike). Run it when moving to a newer tegaki; nothing else in Video maker builds it.
"""
import argparse, base64, glob, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "vendor", "tegaki")


def esbuild_bin(given):
    if given:
        return given
    found = shutil.which("esbuild") or next(iter(sorted(glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/esbuild/bin/esbuild")))), None)
    if not found:
        sys.exit("esbuild not found: pass --esbuild, or run `npx hyperframes doctor` once (it brings esbuild)")
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="the tegaki checkout")
    ap.add_argument("--esbuild")
    a = ap.parse_args()
    r = os.path.join(os.path.expanduser(a.src), "packages", "renderer")
    os.makedirs(OUT, exist_ok=True)
    rev = subprocess.run(["git", "-C", a.src, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    ver = json.load(open(os.path.join(r, "package.json")))["version"]
    banner = "/* tegaki %s (%s), https://github.com/gkurt/tegaki, MIT (c) Gokhan Kurt: LICENSE next to this file. */" % (ver, rev)
    subprocess.run([esbuild_bin(a.esbuild), os.path.join(r, "src", "core", "index.ts"), "--bundle", "--format=iife",
                    "--global-name=Tegaki", "--minify", "--target=es2020", "--legal-comments=none",
                    "--banner:js=" + banner, "--outfile=" + os.path.join(OUT, "tegaki.js")], check=True)
    f = os.path.join(r, "fonts", "caveat")
    src = open(os.path.join(f, "bundle.ts")).read()
    family = re.search(r"family: '([^']+)'", src).group(1)
    ttf = re.search(r"import fontUrl from '\./([^']+\.ttf)'", src).group(1)
    uri = "data:font/ttf;base64," + base64.b64encode(open(os.path.join(f, ttf), "rb").read()).decode()
    glyphs = json.load(open(os.path.join(f, "glyphData.json")))
    bundle = {"version": 1, "family": family, "lineCap": "round", "fontUrl": uri,
              "fontFaceCSS": "@font-face { font-family: '%s'; src: url(%s); }" % (family, uri),
              "unitsPerEm": int(re.search(r"unitsPerEm: (\d+)", src).group(1)),
              "ascender": int(re.search(r"ascender: (-?\d+)", src).group(1)),
              "descender": int(re.search(r"descender: (-?\d+)", src).group(1)),
              "glyphData": glyphs,
              "features": json.loads(re.search(r"features: (\[[^\]]*\])", src).group(1))}
    with open(os.path.join(OUT, "caveat.js"), "w") as o:
        o.write("/* Caveat as a tegaki stroke font (tegaki %s, %s). Caveat: SIL Open Font License, Copyright 2014 The Caveat\n"
                " * Project Authors (OFL.txt next to this file); the stroke data: tegaki, MIT. */\n" % (ver, rev))
        o.write("(window.TegakiFonts = window.TegakiFonts || {}).caveat = %s;\n" % json.dumps(bundle, separators=(",", ":")))
    shutil.copy(os.path.join(a.src, "LICENSE"), os.path.join(OUT, "LICENSE"))
    print("wrote", OUT, "(tegaki %s, %s)" % (ver, rev))


if __name__ == "__main__":
    main()
