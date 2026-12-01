// stills.js: transparent PNG stills of the mascot's Lottie clips, drawn by headless Chrome (mascot-lottie skill).
//   node stills.js <jobs.json>   jobs: { lottieDir, lib, out, size, pad, jobs: [[file, frame, outname], ...] }
// Uses puppeteer-core from the project's node_modules and the headless Chrome HyperFrames already downloaded.
const fs = require("fs"), path = require("path"), os = require("os");
function findChrome() {
  const roots = [path.join(os.homedir(), ".cache", "hyperframes", "chrome"), path.join(os.homedir(), ".cache", "puppeteer")];
  const hits = [];
  const walk = (d, depth) => {
    if (depth > 4 || !fs.existsSync(d)) return;
    for (const n of fs.readdirSync(d)) {
      const p = path.join(d, n);
      if (/^chrome-headless-shell(\.exe)?$/.test(n) && fs.statSync(p).isFile()) hits.push(p);
      else if (fs.statSync(p).isDirectory()) walk(p, depth + 1);
    }
  };
  roots.forEach((r) => walk(r, 0));
  return hits.sort().pop();
}
(async () => {
  const J = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const puppeteer = require(require.resolve("puppeteer-core", { paths: [process.cwd()] }));
  const exe = process.env.CHROME || findChrome();
  if (!exe) throw new Error("no headless Chrome found (run a HyperFrames render once, or set CHROME)");
  const S = J.size, P = J.pad;
  const browser = await puppeteer.launch({ executablePath: exe, headless: true, args: ["--no-sandbox"] });
  const page = await browser.newPage();
  await page.setViewport({ width: S + 2 * P, height: S + 2 * P, deviceScaleFactor: 1 });
  await page.setContent(`<html><head><style>#b svg{overflow:visible!important}</style></head><body style="margin:0;background:transparent">` +
                        `<div id="b" style="position:absolute;left:${P}px;top:${P}px;width:${S}px;height:${S}px;overflow:visible"></div></body></html>`);
  await page.addScriptTag({ content: fs.readFileSync(J.lib, "utf8") });
  const cache = {};
  for (const [file, frame, name] of J.jobs) {
    if (!cache[file]) cache[file] = JSON.parse(fs.readFileSync(path.join(J.lottieDir, file), "utf8"));
    await page.evaluate(async (data, frame) => {
      const box = document.getElementById("b"); box.innerHTML = "";
      if (window.__a) window.__a.destroy();
      const a = lottie.loadAnimation({ container: box, renderer: "svg", loop: false, autoplay: false, animationData: data,
                                       rendererSettings: { preserveAspectRatio: "xMidYMid meet" } });
      window.__a = a;
      await new Promise((r) => a.addEventListener("DOMLoaded", r));
      box.querySelectorAll("svg > g[clip-path]").forEach((g) => g.removeAttribute("clip-path"));   // the set spills past its box
      a.goToAndStop(frame, true);
      const imgs = [...box.querySelectorAll("image")];
      await Promise.all(imgs.map((im) => new Promise((r) => { const i = new Image(); i.onload = r; i.onerror = r;
        i.src = im.getAttribute("href") || im.getAttributeNS("http://www.w3.org/1999/xlink", "href"); })));
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    }, cache[file], frame);
    fs.mkdirSync(path.dirname(path.join(J.out, name)), { recursive: true });
    await page.screenshot({ path: path.join(J.out, name), omitBackground: true, clip: { x: 0, y: 0, width: S + 2 * P, height: S + 2 * P } });
  }
  await browser.close();
  console.log(J.jobs.length);
})().catch((e) => { console.error(String(e && e.stack || e)); process.exit(1); });
