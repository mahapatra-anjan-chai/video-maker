"""reelforge: words to caption lines, the timeline that shows them, the caption and hook pictures, and a 3 s render
from a made-up transcript (no transcriber, no network)."""
import importlib.util, json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(HERE, "auto_reel.py")
spec = importlib.util.spec_from_file_location("auto_reel", SCRIPT)
ar = importlib.util.module_from_spec(spec); spec.loader.exec_module(ar)

WORDS = [(0.0, 0.3, "Most"), (0.3, 0.6, "people"), (0.6, 1.0, "edit"), (1.2, 1.5, "reels"), (1.5, 1.8, "by"),
         (1.8, 2.4, "hand."), (2.6, 2.9, "Not"), (2.9, 3.2, "anymore")]


def alpha_rows(path):
    from PIL import Image
    a = Image.open(path).getchannel("A")
    return [y for y in range(a.height) if a.crop((0, y, a.width, y + 1)).getextrema()[1] > 0]


class Words(unittest.TestCase):
    def test_reads_a_parakeet_transcript_as_a_list_or_a_dict(self):
        d = tempfile.mkdtemp()
        ws = [{"id": "w0", "text": "Hello", "start": 0, "end": 0.4}, {"id": "w1", "text": " ", "start": 0.4, "end": 0.5}]
        for body in (ws, {"type": "words", "words": ws}):
            p = os.path.join(d, "t.json")
            with open(p, "w") as f:
                json.dump(body, f)
            self.assertEqual(ar.read_words(p), [(0.0, 0.4, "Hello")])

    def test_a_written_transcript_reads_back_the_same(self):
        p = os.path.join(tempfile.mkdtemp(), "work", "transcript.json")
        ar.write_words(WORDS, p)
        self.assertEqual(ar.read_words(p), WORDS)

    def test_three_words_a_line_in_capitals(self):
        lines = ar.chunks(WORDS, 3)
        self.assertEqual([l[2] for l in lines], ["MOST PEOPLE EDIT", "REELS BY HAND.", "NOT ANYMORE"])
        self.assertEqual(lines[0][:2], (0.0, 1.0))
        self.assertEqual(lines[1][:2], (1.2, 2.4))

    def test_a_line_never_runs_into_the_next(self):
        lines = ar.chunks([(0, 1.0, "a"), (0.9, 1.5, "b")], 1)
        self.assertLessEqual(lines[0][1], lines[1][0])

    def test_the_timeline_covers_the_clip_with_gaps_blank(self):
        lines = ar.chunks(WORDS, 3)
        tl = ar.timeline(lines, 4.0)
        self.assertAlmostEqual(sum(s for _, s in tl), 4.0, places=6)
        self.assertEqual([i for i, _ in tl], [0, None, 1, None, 2, None])
        self.assertEqual(ar.timeline(lines, 1.1)[-1][0], None)        # a clip shorter than the words: cut at its end


class Pictures(unittest.TestCase):
    def test_a_caption_sits_low_and_centred(self):
        p = os.path.join(tempfile.mkdtemp(), "c.png")
        ar.caption_png("REELS BY HAND.", p)
        rows = alpha_rows(p)
        self.assertTrue(rows)
        self.assertGreater(min(rows), ar.H * 0.7)
        self.assertLessEqual(max(rows), ar.H - 300 + 12)

    def test_a_long_caption_shrinks_to_fit(self):
        from PIL import Image
        p = os.path.join(tempfile.mkdtemp(), "c.png")
        ar.caption_png("INTERNATIONALISATION RESPONSIBILITIES OVERWHELMINGLY", p)
        box = Image.open(p).getchannel("A").getbbox()
        self.assertGreaterEqual(box[0], 40); self.assertLessEqual(box[2], ar.W - 40)

    def test_the_hook_card_holds_every_line(self):
        from PIL import Image
        p = os.path.join(tempfile.mkdtemp(), "h.png")
        ar.hook_png("Stop editing reels by hand", "It captions itself", p)
        im = Image.open(p)
        left, top, right, _ = im.getchannel("A").getbbox()
        self.assertAlmostEqual(top, ar.H * 0.40, delta=40)
        box = [y for y in range(im.height) if im.getpixel((left + 3, y))[3] == 140]      # the box's left edge, no text
        text = [y for y in range(im.height)
                if any(im.getpixel((x, y)) == (255, 255, 255, 255) for x in range(left, right, 2))]
        self.assertTrue(box and text)
        self.assertGreaterEqual(min(text), min(box))
        self.assertLessEqual(max(text), max(box))                     # the last line ends inside the box

    def test_two_lines_are_balanced(self):
        f = ar.font(78)
        lines = ar.wrap("Stop editing reels by hand", f, ar.W - 160)
        self.assertEqual(len(lines), 2)
        self.assertGreater(len(lines[1].split()), 1)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
class Render(unittest.TestCase):
    def test_a_take_becomes_a_captioned_vertical_reel(self):
        d = tempfile.mkdtemp()
        take, tr, out, prev = (os.path.join(d, n) for n in ("take.mp4", "transcript.json", "reel.mp4", "prev.jpg"))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x335577:s=640x360:r=30:d=3.5",
                        "-f", "lavfi", "-i", "sine=f=220:d=3.5", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", take], check=True)
        ar.write_words(WORDS, tr)
        r = subprocess.run([sys.executable, SCRIPT, take, "--hook", "Stop editing reels", "--sub", "Sub", "--hook-len", "1",
                            "--transcript", tr, "--out", out, "--preview", prev, "--encoder", "x264"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                               "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip()
        self.assertEqual(info, "1080,1920")
        self.assertAlmostEqual(ar.duration(out), 3.5, delta=0.15)
        self.assertTrue(os.path.exists(prev))
        from PIL import Image

        def frame(t):
            p = os.path.join(d, "f%.1f.png" % t)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", out, "-frames:v", "1", p], check=True)
            return Image.open(p).convert("RGB")

        def bright(im, y0, y1):
            return max(max(px) for px in im.crop((0, y0, ar.W, y1)).getdata())

        caps = (ar.H - 380, ar.H - 290)
        self.assertGreater(bright(frame(0.5), *caps), 230)            # "MOST PEOPLE EDIT" is on screen
        self.assertLess(bright(frame(1.1), *caps), 140)               # the gap between lines is blank
        card = os.path.join(d, "card.png"); ar.hook_png("Stop editing reels", "Sub", card)
        pad = (ar.W // 2, Image.open(card).getchannel("A").getbbox()[1] + 4)   # the box's top padding, above the text
        self.assertLess(frame(0.5).getpixel(pad)[2], 60)              # the hook box darkens the picture
        self.assertGreater(frame(1.6).getpixel(pad)[2], 100)          # and is gone after --hook-len


if __name__ == "__main__":
    unittest.main()
