---
name: mascot-lottie
description: The Glance mascot's own Lottie set as an animation style for videos. 29 clips on one rig (500 x 500, 60 fps): 10 moods that loop (idle, listening, asking, happy, surprised, sorry, sleeping, composing, talking, peek), 9 moves that play once (enter through a portal, pop, nod, shake, hop, giggle, wiggle, dizzy, confetti) and the thinking card's run (start, thinking, nod, shake, tilt, idea, done, perch, open, close). A seek-safe runtime plays any of them at exact moments in a HyperFrames film, chained cleanly from move to mood; preview films show every clip playing. Use for "the mascot Lotties", "make the mascot react", "mascot thinking", "mascot happy / nods / hops / celebrates", "animate the Glance icon", "add the mascot to the film", "show me the mascot animations".
---

# Mascot Lottie

The Glance mascot as a living character: pick a **mood** (a loop) for each stretch of a video and drop in a **move** (a
one-shot) on the beats. Every clip starts and ends on the same rest pose, so a swap at a loop boundary is clean.
Run from the project folder with `ML=".claude/skills/mascot-lottie/scripts"`. Everything is asked and shown in the chat.

## The clips

`python3 $ML/mascot_lottie.py list` prints every clip, its length and when it fits (from `assets/lottie/index.json`;
the set's own design notes are in `assets/SET-NOTES.md`). Name a clip by its file stem (`15-hop`) or without the number
(`hop`).

| Moods (loop) | Moves (once) | Thinking card (in order) |
|---|---|---|
| 01 idle · 02 listening · 03 asking · 05 happy · 06 surprised · 07 sorry · 08 sleeping · 09 composing · 10 talking · 21 peek | 11 enter-portal · 12 pop · 13 nod · 14 shake · 15 hop · 16 giggle · 17 wiggle · 19 dizzy · 20 confetti | 22 thinking-start → 04 thinking (loop) → 23 nod / 24 shake / 25 tilt / 26 idea → 18 thinking-done → 27 thinking-perch → 08 sleeping; 28 open / 29 close |

## 1. Show the clips (first time, or when someone asks)

```bash
python3 $ML/mascot_lottie.py preview --out videos/_previews/mascot-lotties --render            # dark, as in the app
python3 $ML/mascot_lottie.py preview --out videos/_previews/mascot-lotties --groups chain --bg light --render
```
Four films (moods, moves, thinking, a chain of moves and moods), each clip in a labelled cell. Send them with
SendUserFile. The first run downloads lottie-web 5.12.2 once (MIT, checksum-checked, not committed).

**Stills:** `python3 $ML/mascot_lottie.py stills --out videos/_previews/mascot-lotties/png --zip` writes one transparent
PNG per mood and thinking state (900 x 900, each at its most telling frame, the mascot in the same place in every file),
and a zip of them; `--groups moves`, `--clips hop,idle@40` (a clip at a frame) and `--size` for others. It draws with the
headless Chrome HyperFrames already downloaded.

## 2. Plan the mascot's part

Ask with AskUserQuestion what the mascot does in each scene, offering clips that fit the moment: it arrives
(`11-enter-portal`, or `12-pop` in a tight spot), waits (`01-idle`, `03-asking`, `21-peek`), reacts to a pick (`13-nod`,
then `05-happy`), says no (`14-shake`), celebrates (`15-hop`, `20-confetti`, sparingly), thinks (the thinking run), can't
help (`07-sorry`). Show the plan as a list of `time: clip` lines before building.

## 3. Put it in the film

```bash
python3 $ML/mascot_lottie.py install --public videos/<project>/public --clips enter-portal,idle,hop,happy
```
It copies lottie-web, the runtime (`assets/mascot-lottie.js`) and only the named clips (about 150 KB each) into
`public/vendor/`, and adds their script tags after GSAP's in `index.html`. A film rebuilt by `film.py` gets a fresh
`index.html`: run `install` after every build (a project's `build.py` can call it).

Then, in the scene's script (a `film.json` custom scene, or any composition with a paused GSAP timeline):

```js
var m = MascotLottie.create(L, { timeline: root, x: 1560, y: 300, size: 140 });   // x, y: the body's centre; size: its width
var t = m.run(SC[id].at + 0.3, [["move", "enter-portal"], ["mood", "idle", 2.4], ["move", "hop"], ["mood", "happy", 2]]);
m.hide(SC[id].end - 0.2);
```
- `m.mood(name, from, to)` loops; `m.move(name, at)` plays once and returns when it ends (it rests on the rest pose);
  `m.run(at, steps)` chains them and rounds each mood up to whole loops so every swap lands on the rest pose
  (`{ snap: false }` to keep exact times); `m.hide(at)`.
- Move or scale the mascot with your own tweens on `m.el` (it is an absolutely placed box, 1.8 x the body, overflow
  visible: the thought cloud, z's and the portal use the space around the body).
- `halo: true` draws the soft purple halo the app uses (for dark backgrounds); `fade: 0.12` crossfades between clips
  instead of swapping.
- Only one clip shows at a time, and a mascot's clips are scheduled in time order. Several mascots are fine.

## 4. Check before the render

Take stills at the moments the mascot changes (`npx hyperframes snapshot --at a,b,c --no-end` in `public/`, or the
`storyboard` skill) and look at each one. The body is a 399 x 320 image: keep `size` at about 220 px or less for a
crisp render at 1080p.

## How it works

- Every frame comes from the film's timeline (`goToAndStop`), so any frame renders on its own and seeking is safe.
- lottie-web is kept under a private name (`window.__mascotLottieLib`): HyperFrames' own Lottie adapter would otherwise
  seek every player to the film's clock from 0 s, and each clip would play once at the start and then freeze.
- `window.__hf.buildReady["mascot-lottie"]` makes the render wait until every clip has built its frames.

## Files

- `assets/lottie/*.json`, `index.json`, `images/body.png`: the set (the body image is also embedded in every file).
- `assets/SET-NOTES.md`: the set's design notes (geometry, the app's state machine, platform notes, colours).
- `assets/mascot-lottie.js`: the runtime. `assets/stills.js`: the PNG exporter. `scripts/mascot_lottie.py`: list, vendor,
  install, preview, stills.
- `assets/vendor/lottie.min.js`: fetched by `vendor` (or `setup.sh`), not committed.
