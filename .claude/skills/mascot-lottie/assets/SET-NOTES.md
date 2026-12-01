# Glance icon · L2 chat Lottie set

29 Lottie files for the Glance icon (the mascot) in the L2 chat, on the same body the L2 uses. Every file is one generic case that a
user-driven conversation can trigger from app state. There are no per-answer scenes (no sun, sunset,
wedding, coins, outfits) by design: the app picks a **mood** (a loop) and plays a **move** (a one-shot)
on events, and that is the whole vocabulary.

Open `preview.html` in a browser to see them all playing (self-contained, no server needed).

## Files

### Moods (loop while the state lasts)

| File | Mood | Length | When |
|---|---|---|---|
| `01-idle.json` | Idle | 216 fr · 3.6 s | Resting. The default whenever nothing else is happening. |
| `02-listening.json` | Listening | 216 fr · 3.6 s | While the user is typing in the ask bar (eyes down on the words, a bop now and then). |
| `03-asking.json` | Asking | 216 fr · 3.6 s | Glance has asked a question and waits for the user to pick or type (head tilted, eyes up at the options). |
| `05-happy.json` | Happy | 216 fr · 3.6 s | Pleased: after the user picks an option, saves something, or Glance has found results. |
| `06-surprised.json` | Surprised | 216 fr · 3.6 s | Startled: something unexpected (a tap, a drag, a result landing). |
| `07-sorry.json` | Sorry | 216 fr · 3.6 s | Glance can't help with that (off-script, an error, nothing found): looks down, a bead of sweat. |
| `08-sleeping.json` | Sleeping | 288 fr · 4.8 s | Dozed off after a while with nothing to do (e.g. idle on the thinking card). Any tap wakes it. |
| `09-composing.json` | Composing | 132 fr · 2.2 s | Glance is about to reply (the typing indicator over its shoulder). |
| `10-talking.json` | Talking | 144 fr · 2.4 s | While Glance's reply is streaming in (it chatters along). |
| `21-peek.json` | Peek | 216 fr · 3.6 s | Waiting beside the options, leaning in round the left edge of the screen (the app parks the box mostly off-screen). |

### Moves (play once, then return to a mood)

| File | Move | Length | When |
|---|---|---|---|
| `11-enter-portal.json` | Enter (portal) | 156 fr · 2.6 s | Its first appearance in the chat: rises out of a glowing portal with a somersault, lands, giggles. |
| `12-pop.json` | Pop | 54 fr · 0.9 s | A plain appearance for when there is no room for the portal (scales up with a blink). |
| `13-nod.json` | Nod | 42 fr · 0.7 s | Confirms a pick (the user chose an option): it smiles and nods. |
| `14-shake.json` | Shake | 36 fr · 0.6 s | A no: a firm shake of the head. |
| `15-hop.json` | Hop | 47 fr · 0.78 s | A little jump: landing somewhere new, catching a saved heart, a step done. |
| `16-giggle.json` | Giggle | 54 fr · 0.9 s | Poked or tapped, or pleased with itself. |
| `17-wiggle.json` | Wiggle | 48 fr · 0.8 s | A fidget while it waits for the user (every few seconds, at most). |
| `19-dizzy.json` | Dizzy | 90 fr · 1.5 s | Poked three times running: a spin and a wobble, stars. Follow with Giggle. |
| `20-confetti.json` | Confetti | 78 fr · 1.3 s | A celebration: results found, a save, something done. A happy hop with a little confetti (use sparingly). |

## The thinking card

The card has its own run, in this order. Sleeping and Giggle cover the doze on the folded card and the wake.

| Step | File | When |
|---|---|---|
| 1 | `22-thinking-start.json` | The card appears: it pops in beside "Thinking…", looks up, the cloud puffs up. Ends on Thinking's first frame. |
| 2 | `04-thinking.json` | Loops while the steps stream in. |
| 3 | `23-thinking-nod.json`, `24-thinking-shake.json`, `25-thinking-tilt.json`, `26-thinking-idea.json` | One per thought as it lands: agree, rule out, puzzled, idea. The cloud pulses, then the reaction. Each starts and ends on Thinking's first frame (eyes at the left), so switch at the loop's start or crossfade. |
| 4 | `18-thinking-done.json` | The last step is in: the cloud bursts, it is startled, then giggles. |
| 5 | `27-thinking-perch.json` | The card folds to "Thought for N seconds": it hops on to the card's top edge, squashes as it lands, sparkles for 1.5 s, looks about, rests. The app moves the box up to the edge over the first 0.8 s (in the design the inline icon is 30 px and the perched one 34 px). |
| 6 | `08-sleeping.json` | 4 s after landing with nothing to do. Any tap: `16-giggle.json`, then Idle. |
| 7 | `28-thinking-open.json`, `29-thinking-close.json` | The folded card tapped open (it looks down at its steps and nods; hold the last frame while open) and folded again (looks up, hops). |

## Geometry, so the files swap in place

- Every file is **500 × 500 px, 60 fps**, same rig, same placement. The body sits at **x 111–389, y 158–381**
  (it floats up to 10 px) and is **278 px wide**, so the box is **1.8 × the body width**. For a 38 px icon,
  render the box at **68 × 68 px**. Keep the box's overflow visible: the thought cloud, z's, typing
  pill, sweat and the portal use the empty top-right and the foot of the box.
- Loops start and end on the same pose (frame 0 = the rest pose: body at its lowest float, eyes open).
  One-shots start and end on that same rest pose, so chaining is clean: **swap at a loop boundary, or
  crossfade 100–150 ms** if you must switch mid-loop. Never play two files at once.
- The transparent background is meant for the chat's dark surface. The soft purple halo behind the icon
  in the chat is not in the files; draw it as a radial gradient behind the box
  (`rgba(124,92,255,.26)` → transparent, about 2.3 × the icon's width).

## Suggested state machine

```
enter            → 11-enter-portal (once; 12-pop where there is no room for it) → 01-idle
user types       → 02-listening (loop)           → back to 03-asking / 01-idle 1.4 s after the last key
Glance asks      → 03-asking (loop), or 21-peek (loop) parked off the left edge beside the options
                                                  (fidget: 17-wiggle every 4–6 s, at most)
user picks       → 13-nod (once, happy eyes)     → 05-happy for ~0.5 s → next state
user says no     → 14-shake (once)
reply pending    → 09-composing (loop)           → 10-talking (loop) while the reply streams → 01-idle
thinking card    → 04-thinking (loop)            → 18-thinking-done (once) when it finishes → 05-happy → 01-idle
result found     → 05-happy (loop), 15-hop (once) or 20-confetti (once, sparingly)
user saves/likes → 15-hop (once)
can't help       → 07-sorry (loop) while the apology shows → 01-idle
nothing for 4 s  → 08-sleeping (loop)            → any tap: 16-giggle (once) → 01-idle
tap on the icon  → 16-giggle (once); 3 taps running → 19-dizzy (once) → 16-giggle
```

The body in every file is the L2 mascot itself: the 3D render `glance-icon/body.png`, embedded (base64,
about 140 KB per file). A copy sits in `lottie/images/body.png`; to share one image across all files instead
of embedding, set the asset's `u` to `"images/"`, `p` to `"body.png"` and `e` to `0` in each file.

## Platform notes

- **Web:** `lottie-web` (`renderer: "svg"`), or dotLottie players. Load with `loop: true` for moods and
  `loop: false` + `complete` listener for moves.
- **iOS:** `lottie-ios` ≥ 4 (`LottieAnimationView`, `loopMode: .loop` / `.playOnce`). No merge paths,
  no effects, no masks, no text layers are used, so everything renders on the Core Animation engine.
- **Android:** `lottie-android` ≥ 6 (`LottieAnimationView`, `repeatCount`).
- **Reduced motion:** hold frame 0 of the mood (`goToAndStop(0)`), skip the moves.
- Apart from the body image, everything is vector: rectangles, ellipses, bezier paths, strokes, solid and
  gradient fills (linear and radial, with alpha), one trim path (the portal's front lip), and transform
  keyframes. The body is a 399 × 320 PNG, so render the box at 2× or less of its native size (a box up to
  about 280 px, i.e. a 155 px icon) for a crisp body.

## Colours

Eyes `#FFFFFF` with a lavender glow, body glow and portal light `#7C5CFF`, thought cloud `#FFFFFF → #DCD2FF`
with `#7C5CFF` dots, typing dots `#A48CFF`, z's `#E6DEFF`, sweat `#8FD3FF`, stars white / `#FFE9A8` / `#B9A6FF`.
