/* mascot-lottie.js: the Glance mascot's Lottie set as a seek-safe animation style for HyperFrames films.

   Load after GSAP, lottie-web (vendor/lottie.min.js) and the clip data (vendor/mascot-lotties.js, written by
   `mascot_lottie.py install`). Then, while building the film's paused GSAP timeline:

     var m = MascotLottie.create(parent, { timeline: root, x: 960, y: 540, size: 140 });
     var t = m.run(2.0, [["move", "11-enter-portal"], ["mood", "01-idle", 2.4], ["move", "15-hop"], ["mood", "05-happy", 2]]);
     m.hide(t + 1);

   x, y  where the centre of the mascot's body sits in `parent` (px); size  the body's width (px); the box around it is
   1.8 x size and keeps overflow visible (thought cloud, z's, the portal use the space around the body).
   halo  draw the soft purple halo the chat uses behind it (for dark backgrounds); fade  seconds of crossfade between
   clips (0 = swap; the clips start and end on the same rest pose, so a swap at a loop boundary is clean).

   Every frame comes from the timeline (goToAndStop), never from lottie's own clock, so any frame renders on its own.
   lottie-web is kept under a private name: HyperFrames' Lottie adapter would otherwise seek every player to the
   film's clock from 0 s. Never two clips at once: showing one hides the one before it. Schedule each mascot's
   clips in time order. */
(function () {
  var LW = window.__mascotLottieLib || window.lottie;
  if (!LW) throw new Error("mascot-lottie: load vendor/lottie.min.js first");
  window.__mascotLottieLib = LW;
  if (window.lottie === LW) window.lottie = undefined;

  var BODY_CX = 0.5, BODY_CY = 0.539, BOX = 1.8, HALO = 2.3;   // the rig: body x 111-389, y 158-381 in a 500 box
  var pending = [];

  function el(tag, css, parent) {
    var e = document.createElement(tag); e.style.cssText = css; if (parent) parent.appendChild(e); return e;
  }

  function Mascot(parent, o) {
    o = o || {};
    if (!o.timeline) throw new Error("mascot-lottie: pass { timeline } (the film's paused GSAP timeline)");
    this.tl = o.timeline;
    this.size = o.size || 120;
    this.box = Math.round(this.size * BOX);
    this.fade = o.fade || 0;
    this.clips = {};
    this.cur = null;
    var left = Math.round((o.x == null ? 0 : o.x) - this.box * BODY_CX), top = Math.round((o.y == null ? 0 : o.y) - this.box * BODY_CY);
    this.el = el("div", "position:absolute;left:" + left + "px;top:" + top + "px;width:" + this.box + "px;height:" + this.box +
                 "px;overflow:visible;pointer-events:none", parent);
    this.el.className = "mascot-lottie";
    if (o.halo) {
      var hw = Math.round(this.size * HALO);
      el("div", "position:absolute;left:" + Math.round(this.box * BODY_CX - hw / 2) + "px;top:" + Math.round(this.box * BODY_CY - hw / 2) +
         "px;width:" + hw + "px;height:" + hw + "px;border-radius:50%;background:radial-gradient(circle,rgba(124,92,255,.26) 0%,rgba(124,92,255,0) 68%)",
         this.el);
    }
  }

  // one lottie player per clip, in its own layer, hidden until shown
  Mascot.prototype.clip = function (name) {
    name = (window.MASCOT_LOTTIE_ALIASES || {})[name] || name;     // "hop" -> "15-hop"
    if (this.clips[name]) return this.clips[name];
    var data = (window.MASCOT_LOTTIES || {})[name];
    if (!data) throw new Error("mascot-lottie: no clip '" + name + "' (mascot_lottie.py install, or check the name)");
    var layer = el("div", "position:absolute;left:0;top:0;width:100%;height:100%;opacity:0;overflow:visible", this.el);
    var a = LW.loadAnimation({ container: layer, renderer: "svg", loop: false, autoplay: false, animationData: data,
                               rendererSettings: { preserveAspectRatio: "xMidYMid meet" } });
    pending.push(new Promise(function (res) {
      a.addEventListener("DOMLoaded", function () {
        // lottie-web clips the comp to its 500 x 500 box; the set is drawn to spill past it (thought cloud, sparkles)
        if (layer.querySelectorAll) [].forEach.call(layer.querySelectorAll("svg > g[clip-path]"), function (g) { g.removeAttribute("clip-path"); });
        a.goToAndStop(0, true); res();
      });
    }));
    var frames = data.op - data.ip;
    var c = { name: name, layer: layer, anim: a, frames: frames, fps: data.fr, len: frames / data.fr };
    this.clips[name] = c;
    return c;
  };

  // show a clip from `at` on, hiding the one shown before it
  Mascot.prototype.show = function (c, at) {
    var tl = this.tl, prev = this.cur;
    if (prev === c) return;
    if (this.fade > 0) {
      if (prev) tl.to(prev.layer, { opacity: 0, duration: this.fade, ease: "none" }, at);
      tl.fromTo(c.layer, { opacity: 0 }, { opacity: 1, duration: this.fade, ease: "none", immediateRender: false }, at);
    } else {
      if (prev) tl.set(prev.layer, { opacity: 0 }, at);
      tl.set(c.layer, { opacity: 1 }, at);
    }
    this.cur = c;
  };

  // drive a clip's frames from the timeline between `at` and `at + dur`, looping or once
  function drive(tl, c, at, dur, loop) {
    var p = { t: 0 };
    tl.fromTo(p, { t: 0 }, {
      t: dur, duration: dur, ease: "none", immediateRender: false,
      onUpdate: function () {
        var s = loop ? p.t % c.len : Math.min(p.t, c.len);
        c.anim.goToAndStop(Math.min(s * c.fps, c.frames - 0.001), true);
      }
    }, at);
  }

  // a mood loops from `from` to `to`
  Mascot.prototype.mood = function (name, from, to) {
    var c = this.clip(name);
    this.show(c, from);
    drive(this.tl, c, from, Math.max(0.001, to - from), true);
    return to;
  };

  // a move plays once from `at`; returns when it ends (it then rests on its last frame, the rest pose)
  Mascot.prototype.move = function (name, at) {
    var c = this.clip(name);
    this.show(c, at);
    drive(this.tl, c, at, c.len, false);
    return at + c.len;
  };

  // how long a mood lasts if it is rounded up to whole loops (so the next swap lands on the rest pose)
  Mascot.prototype.loops = function (name, seconds) {
    var c = this.clip(name);
    return Math.max(1, Math.ceil(seconds / c.len - 1e-6)) * c.len;
  };

  // a chain from `at`: [["move", name], ["mood", name, seconds], ["wait", seconds]]; moods round up to whole loops
  // unless { snap: false }. Returns the time the chain ends.
  Mascot.prototype.run = function (at, steps, o) {
    var t = at, snap = !(o && o.snap === false), self = this;
    steps.forEach(function (s) {
      if (s[0] === "move") t = self.move(s[1], t);
      else if (s[0] === "mood") t = self.mood(s[1], t, t + (snap ? self.loops(s[1], s[2]) : s[2]));
      else if (s[0] === "wait") t += s[1];
      else throw new Error("mascot-lottie: unknown step " + s[0]);
    });
    return t;
  };

  // hide the mascot from `at` on (fades when the mascot has a fade)
  Mascot.prototype.hide = function (at) {
    if (!this.cur) return;
    if (this.fade > 0) this.tl.to(this.cur.layer, { opacity: 0, duration: this.fade, ease: "none" }, at);
    else this.tl.set(this.cur.layer, { opacity: 0 }, at);
    this.cur = null;
  };

  // resolves once every clip made so far has built its frames (the body image is embedded in each file)
  function ready() { return Promise.resolve().then(function () { return Promise.all(pending.slice()); }); }

  window.MascotLottie = {
    create: function (parent, o) { return new Mascot(parent, o); },
    ready: ready,
    clips: function () { return Object.keys(window.MASCOT_LOTTIES || {}); }
  };
  // HyperFrames waits for this before it captures a frame: once the page has run every script (so every clip the film
  // asked for exists), every clip has built
  window.__hf = window.__hf || {};
  window.__hf.buildReady = window.__hf.buildReady || {};
  window.__hf.buildReady["mascot-lottie"] = new Promise(function (res) {
    function go() { Promise.all(pending.slice()).then(function () { res(); }); }
    if (document.readyState === "complete") setTimeout(go, 0); else window.addEventListener("load", go);
  });
})();
