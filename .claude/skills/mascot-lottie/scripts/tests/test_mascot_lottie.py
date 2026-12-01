"""Tests for mascot_lottie.py and the mascot-lottie.js runtime. No network, no renders: a stand-in file replaces
lottie-web, and the runtime's scheduling runs under Node with stub timeline and player objects."""
import json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import mascot_lottie as ml  # noqa: E402


class SetTest(unittest.TestCase):
    def test_index_matches_files(self):
        idx = ml.index()
        self.assertEqual(len(idx), 29)
        self.assertEqual(sorted(x["group"] for x in idx).count("thinking"), 10)
        for x in idx:
            d = ml.load(os.path.join(ml.LOTTIE, x["file"]))
            self.assertEqual((d["w"], d["h"], d["fr"]), (500, 500, 60), x["file"])
            self.assertEqual(d["op"] - d["ip"], x["frames"], x["file"])
            self.assertAlmostEqual(x["frames"] / 60.0, x["seconds"], delta=0.02)
            self.assertIn(x["kind"], ("loop", "once"))
            self.assertIn(x["group"], ("loop", "once", "thinking"))
            body = [a for a in d["assets"] if a.get("id") == "body"]
            self.assertTrue(body and str(body[0].get("p", "")).startswith("data:image/png;base64"), x["file"])

    def test_names_and_aliases(self):
        idx = ml.index()
        self.assertEqual(ml.resolve(["hop", "05-happy", "hop.json", "15-hop"], idx), ["15-hop", "05-happy"])
        self.assertEqual(ml.resolve(["thinking-done"], idx), ["18-thinking-done"])
        with self.assertRaises(SystemExit):
            ml.resolve(["moonwalk"], idx)


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.fake = os.path.join(self.d, "lottie.min.js")
        ml.write(self.fake, "/* stand-in */")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def page(self, body):
        pub = os.path.join(self.d, "public")
        os.makedirs(pub, exist_ok=True)
        ml.write(os.path.join(pub, "index.html"), body)
        return pub

    def test_install_adds_files_and_tags_once(self):
        pub = self.page('<html><body><script src="vendor/gsap.min.js"></script><script>/* film */</script></body></html>')
        self.assertTrue(ml.install(pub, ["15-hop", "01-idle"], self.fake))
        self.assertFalse(ml.install(pub, ["15-hop"], self.fake))
        html = ml.read(os.path.join(pub, "index.html"))
        self.assertEqual(html.count("vendor/mascot-lottie.js"), 1)
        self.assertLess(html.index("gsap.min.js"), html.index("lottie.min.js"))
        self.assertLess(html.index("mascot-lottie.js"), html.index("/* film */"))
        data = ml.read(os.path.join(pub, "vendor", "mascot-lotties.js"))
        self.assertIn('"15-hop"', data)
        self.assertIn('"hop": "15-hop"', data)
        self.assertTrue(os.path.exists(os.path.join(pub, "vendor", "mascot-lottie.js")))

    def test_install_needs_the_gsap_tag(self):
        pub = self.page("<html><body><script>/* no gsap */</script></body></html>")
        with self.assertRaises(SystemExit):
            ml.install(pub, ["15-hop"], self.fake)

    def test_preview_pages(self):
        proj, D = ml.build_preview(self.d, "moods", "dark", self.fake, self.fake)
        html = ml.read(os.path.join(proj, "index.html"))
        self.assertEqual(html.count('class="cell"'), 10)
        self.assertIn("MascotLottie.create", html)
        proj, D = ml.build_preview(self.d, "chain", "light", self.fake, self.fake)
        self.assertGreater(D, 15)
        self.assertIn('id="s7"', ml.read(os.path.join(proj, "index.html")))

    def test_stills_jobs(self):
        idx = ml.index()
        jobs = ml.stills_jobs(["moods", "thinking"], ["hop", "thinking-done@18"], idx)
        self.assertEqual(len(jobs), 22)
        self.assertIn(["01-idle.json", 68, "moods/01-idle.png"], jobs)
        self.assertEqual(jobs[10], ["22-thinking-start.json", 50, "thinking/1-22-thinking-start.png"])
        self.assertEqual(jobs[-2], ["15-hop.json", 23, "15-hop.png"])            # a move with no pick: its middle frame
        self.assertEqual(jobs[-1], ["18-thinking-done.json", 18, "18-thinking-done-f18.png"])
        for k in ml.KEY_FRAMES:
            self.assertIn(k + ".json", [x["file"] for x in idx])
        with self.assertRaises(SystemExit):
            ml.stills_jobs([], ["hop@500"], idx)


RUN = r"""
const fs = require("fs");
global.window = global;
const node = (tag) => ({ tag, style: { cssText: "" }, children: [], appendChild(c) { this.children.push(c); return c; } });
global.document = { readyState: "loading", createElement: node };
global.addEventListener = () => {};
const played = [];
global.lottie = { loadAnimation: (o) => ({ data: o.animationData, addEventListener() {}, goToAndStop(f) { played.push([o.animationData.tag, f]); } }) };
global.MASCOT_LOTTIES = { "15-hop": { tag: "hop", ip: 0, op: 47, fr: 60 }, "01-idle": { tag: "idle", ip: 0, op: 216, fr: 60 },
                          "13-nod": { tag: "nod", ip: 0, op: 42, fr: 60 } };
global.MASCOT_LOTTIE_ALIASES = { hop: "15-hop", idle: "01-idle", nod: "13-nod" };
const calls = [];
const tl = { set: (t, v, at) => calls.push(["set", t, v, at]), to: (t, v, at) => calls.push(["to", t, v, at]),
             fromTo: (t, a, b, at) => calls.push(["fromTo", t, a, b, at]) };
eval(fs.readFileSync(process.argv[2], "utf8"));
const m = MascotLottie.create(document.createElement("div"), { timeline: tl, x: 100, y: 100, size: 100 });
const end = m.run(1.0, [["move", "hop"], ["mood", "idle", 3.0], ["move", "13-nod"]]);
m.hide(end + 1);
const drives = calls.filter((c) => c[0] === "fromTo");
drives[1][1].t = 3.7; drives[1][3].onUpdate();      // the idle loop, 3.7 s in: 0.1 s into its second loop
drives[0][1].t = 10; drives[0][3].onUpdate();       // the hop, long after it ended: its last frame
const who = (l) => Object.keys(m.clips).find((k) => m.clips[k].layer === l);
console.log(JSON.stringify({ end, lottieHidden: global.lottie === undefined, box: m.box,
  sets: calls.filter((c) => c[0] === "set").map((c) => [who(c[1]), c[2].opacity, +c[3].toFixed(3)]),
  durations: drives.map((c) => +c[3].duration.toFixed(3)), played, buildReady: !!(global.__hf && global.__hf.buildReady["mascot-lottie"]) }));
"""


@unittest.skipUnless(shutil.which("node"), "needs Node")
class RuntimeTest(unittest.TestCase):
    def test_runtime_is_hidden_from_the_hyperframes_lottie_adapter(self):
        src = ml.read(ml.RUNTIME)
        self.assertNotIn("lottie.loadAnimation", src)
        self.assertNotIn("__hfLottie", src)
        self.assertIn("goToAndStop", src)

    def test_schedule(self):
        d = tempfile.mkdtemp()
        try:
            js = os.path.join(d, "run.js")
            ml.write(js, RUN)
            r = subprocess.run(["node", js, ml.RUNTIME], capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        hop, idle, nod = 47 / 60, 3.6, 42 / 60                  # the idle mood rounds 3.0 s up to one whole 3.6 s loop
        self.assertAlmostEqual(out["end"], 1.0 + hop + idle + nod, places=6)
        self.assertTrue(out["lottieHidden"])
        self.assertTrue(out["buildReady"])
        self.assertEqual(out["box"], 180)
        t1, t2 = round(1.0 + hop, 3), round(1.0 + hop + idle, 3)
        self.assertEqual(out["sets"], [["15-hop", 1, 1.0], ["15-hop", 0, t1], ["01-idle", 1, t1], ["01-idle", 0, t2],
                                       ["13-nod", 1, t2], ["13-nod", 0, round(out["end"] + 1, 3)]])
        self.assertEqual(out["durations"], [round(hop, 3), round(idle, 3), round(nod, 3)])
        self.assertAlmostEqual(out["played"][0][1], 6.0, places=3)          # (3.7 % 3.6) s at 60 fps
        self.assertEqual(out["played"][0][0], "idle")
        self.assertAlmostEqual(out["played"][1][1], 46.999, places=3)      # held on the hop's last frame


if __name__ == "__main__":
    unittest.main()
