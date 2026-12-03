# Credits

- `scripts/auto_reel.py` started from `auto_reel.py` in **reelforge** by SkynetLabs (Waseem Nasir),
  https://github.com/waseemnasir2k26/reelforge, commit `71ea34a` (2026-11-02). MIT licence, copied unchanged in
  `LICENSE` in this folder. Changed here:
  - Parakeet as the transcriber, with faster-whisper as an option;
  - the captions and the hook card are drawn with Pillow and laid on with `overlay`, not libass or drawtext;
  - VideoToolbox, then libx264, as the encoders;
  - no promo defaults;
  - `--transcript`, `--preview`, `--font`, `--accent` and `--size` were added.

  The changes, `SKILL.md` and the tests are Video maker's, under the repo's MIT licence.
- The captions' default font is Poppins Bold, read from `.claude/skills/fast-cut/assets/fonts/` (SIL Open Font
  License, `OFL.txt` there). It is not copied into this folder.
