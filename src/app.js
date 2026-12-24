(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var all = function (sel, root) { return [].slice.call((root || document).querySelectorAll(sel)); };
  var norm = function (s) { return (s || "").normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase(); };
  function readJSON(id) { try { return JSON.parse($(id).textContent); } catch (e) { return null; } }
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }

  /* theme: system by default, remembered per viewer */
  var tb = $("theme-btn"), root = document.documentElement;
  function isDark() { var t = root.dataset.theme; return t ? t === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches; }
  function label() { if (tb) tb.textContent = isDark() ? "Lights up" : "Lights down"; }
  if (tb) { label(); tb.addEventListener("click", function () { var n = isDark() ? "light" : "dark"; root.dataset.theme = n; store("animatronic-theme", n); label(); }); }

  /* reading progress */
  var pr = $("progress");
  if (pr) window.addEventListener("scroll", function () {
    var h = document.documentElement, max = h.scrollHeight - h.clientHeight;
    pr.style.width = (max > 0 ? (h.scrollTop / max) * 100 : 0) + "%";
  }, { passive: true });

  /* footnotes: hover or focus shows the source title */
  all("sup.fn a").forEach(function (a) {
    var li = $("src-" + a.dataset.n); if (li) a.title = li.textContent.trim();
  });

  /* chip groups + search filter helper */
  function filter(input, chipsSel, items, attrS, attrK) {
    var q = $(input), k = "", chips = all(chipsSel);
    function go() {
      var t = norm(q ? q.value.trim() : ""), n = 0;
      items.forEach(function (el) {
        var m = (!t || norm(el.dataset[attrS] || el.textContent).indexOf(t) > -1) && (!k || el.dataset[attrK] === k);
        el.classList.toggle("hide", !m); if (m) n++;
      });
      return n;
    }
    chips.forEach(function (b) { b.addEventListener("click", function () { k = b.dataset[attrK]; chips.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); }); after(go()); }); });
    var cnt = null, after = function (n) { if (cnt) cnt.textContent = n + " of " + items.length; };
    if (q) q.addEventListener("input", function () { after(go()); });
    return function (c) { cnt = c; after(go()); };
  }
  [["fi", "#figures"], ["nu", "#numbers"]].forEach(function (t) {
    var rows = all("#" + t[0] + "-list tr");
    if (rows.length) filter(t[0] + "-q", t[1] + " .chips button", rows, "s", "k")($(t[0] + "-cnt"));
  });
  var gl = all("#gl-list li");
  if (gl.length) filter("gl-q", "#glossary .chips button", gl, "s", "x")(null);
  var tl = all("#tl-list li");
  if (tl.length) filter(null, "#timeline .chips button", tl, "s", "era")(null);

  /* the robot: eight on-off valves, a sixteen-step tape, Web Audio, no samples. The tune was written for this page. */
  var st = $("house");
  if (st) {
    var ac = null, out = null, noise = null, bits = {}, valves = {}, clock = 0, step = -1, live = {}, go = $("go"), say = function (t) { var s = $("say"); if (s.textContent !== t) s.textContent = t; };
    all(".valve", st).forEach(function (v) { valves[v.dataset.p] = v; bits[v.dataset.p] = []; });
    all(".bit", st).forEach(function (b) {
      bits[b.dataset.p][+b.dataset.s] = b;
      b.addEventListener("click", function () { var n = b.getAttribute("aria-pressed") !== "true"; b.setAttribute("aria-pressed", n ? "true" : "false"); if (!clock) { say(n ? "Punched. Run the show to see it." : "Blank tape there now."); if (n) { set(b.dataset.p, true); setTimeout(function () { set(b.dataset.p, false); }, 180); } } });
    });
    var audio = function () {
      try {
        if (!ac) {
          ac = new (window.AudioContext || window.webkitAudioContext)(); out = ac.createGain(); out.gain.value = .5; var c = ac.createDynamicsCompressor(); out.connect(c); c.connect(ac.destination);
          noise = ac.createBuffer(1, ac.sampleRate * .3, ac.sampleRate); var d = noise.getChannelData(0); for (var i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
        }
        if (ac.state === "suspended") ac.resume(); return true;
      } catch (e) { return false; }
    };
    var puff = function (f, v, len) {
      if (!ac) return; var s = ac.createBufferSource(), b = ac.createBiquadFilter(), g = ac.createGain(), t = ac.currentTime; s.buffer = noise; b.type = "bandpass"; b.frequency.value = f; b.Q.value = .7;
      g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(.001, t + len); s.connect(b); b.connect(g); g.connect(out); s.start(t); s.stop(t + len);
    };
    var note = function (n, v, len, type) {
      if (!ac || n === null) return; var o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime; o.type = type; o.frequency.value = 110 * Math.pow(2, n / 12);
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + .008); g.gain.exponentialRampToValueAtTime(.001, t + len); o.connect(g); g.connect(out); o.start(t); o.stop(t + len + .02);
    };
    var set = function (p, on) {
      if (!!live[p] === on) return; live[p] = on; st.classList.toggle("on-" + p, on); valves[p].classList.toggle("on", on);
      if (on) puff(p === "arml" || p === "armr" ? 5200 : 2600, p === "eyes" ? .1 : .2, .09);
    };
    var B = [0, null, 7, null, 0, null, 7, 10, 5, null, 12, null, 7, null, 10, 11], M = [24, null, 27, 28, null, null, 31, null, 29, null, 28, 27, null, 24, null, null];
    var tick = function () {
      step = (step + 1) % 16; st.classList.toggle("tick", step % 2 === 1);
      Object.keys(bits).forEach(function (p) { bits[p].forEach(function (b, i) { b.classList.toggle("now", i === step); }); set(p, bits[p][step].getAttribute("aria-pressed") === "true"); });
      note(B[step], .34, .2, "triangle"); note(M[step], .09, .16, "square"); if (step % 4 === 2) puff(7000, .12, .05);
    };
    var halt = function () { clearInterval(clock); clock = 0; step = -1; st.classList.remove("running", "tick"); Object.keys(bits).forEach(function (p) { set(p, false); bits[p].forEach(function (b) { b.classList.remove("now"); }); }); go.setAttribute("aria-pressed", "false"); go.textContent = "Run the show"; };
    var hush = function () { if (!st.classList.contains("closed")) return; st.classList.remove("closed"); $("dark").setAttribute("aria-pressed", "false"); };
    go.addEventListener("click", function () {
      if (clock) { halt(); say("Stopped. He'll do it again exactly the same way."); return; }
      audio(); hush(); st.classList.add("running"); go.setAttribute("aria-pressed", "true"); go.textContent = "Stop the show"; say("Every orange square opens a valve. When it's blank, the part drops back."); tick(); clock = setInterval(tick, 168);
    });
    $("skin").addEventListener("click", function () { var n = st.classList.toggle("bare"); this.setAttribute("aria-pressed", n ? "true" : "false"); this.textContent = n ? "Skin on" : "Skin off"; say(n ? "Yellow is cylinders, black is hose. The eyes stay in." : "Better."); });
    $("dark").addEventListener("click", function () { if (clock) halt(); var n = st.classList.toggle("closed"); this.setAttribute("aria-pressed", n ? "true" : "false"); say(n ? "Everyone's gone home. Move around a bit." : "Open again."); look(0, 0); });
    $("wipe").addEventListener("click", function () { all(".bit", st).forEach(function (b) { b.setAttribute("aria-pressed", "false"); }); say("Blank tape. Punch some squares."); });
    Object.keys(valves).forEach(function (p) {
      var v = valves[p], up = function () { if (!clock) set(p, false); };
      v.addEventListener("pointerdown", function (e) { audio(); set(p, true); try { v.setPointerCapture(e.pointerId); } catch (x) {} });
      ["pointerup", "pointercancel", "lostpointercapture"].forEach(function (n) { v.addEventListener(n, up); });
      v.addEventListener("keydown", function (e) { if ((e.key === " " || e.key === "Enter") && !e.repeat) { e.preventDefault(); audio(); set(p, true); } });
      v.addEventListener("keyup", function (e) { if (e.key === " " || e.key === "Enter") up(); }); v.addEventListener("blur", up);
      v.addEventListener("contextmenu", function (e) { e.preventDefault(); });
    });
    var byKey = {}; Object.keys(valves).forEach(function (p) { byKey[valves[p].dataset.k] = p; });
    document.addEventListener("keydown", function (e) { var p = byKey[e.key]; if (!p || e.repeat || e.metaKey || e.ctrlKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return; audio(); set(p, true); });
    document.addEventListener("keyup", function (e) { var p = byKey[e.key]; if (p && !clock) set(p, false); });
    window.addEventListener("blur", function () { if (!clock) Object.keys(valves).forEach(function (p) { set(p, false); }); });
    document.addEventListener("visibilitychange", function () { if (document.hidden && clock) halt(); });
    /* after closing, the eyes follow the pointer */
    var pup = $("pup"), look = function (x, y) { pup.setAttribute("transform", "translate(" + x.toFixed(1) + " " + y.toFixed(1) + ")"); };
    st.addEventListener("pointermove", function (e) { if (!st.classList.contains("closed")) return; var r = $("bot").getBoundingClientRect(), x = e.clientX - (r.left + r.width / 2), y = e.clientY - (r.top + r.height * .22), d = Math.hypot(x, y) || 1, k = Math.min(11, d / 14); look(x / d * k, y / d * k); }, { passive: true });
  }

  /* quiz */
  var qd = readJSON("quiz-data"), qz = $("quiz");
  if (qd && qz) {
    var score = 0, done = 0;
    qd.forEach(function (q, i) {
      var d = document.createElement("div"); d.className = "q";
      d.innerHTML = "<p><b>" + (i + 1) + ".</b> " + q.q.replace(/</g, "&lt;") + "</p>";
      q.options.forEach(function (o, j) {
        var b = document.createElement("button"); b.type = "button"; b.textContent = o;
        b.addEventListener("click", function () {
          if (d.dataset.done) return; d.dataset.done = 1; done++;
          if (j === q.answer) { score++; b.classList.add("right"); } else { b.classList.add("wrong"); d.querySelectorAll("button")[q.answer].classList.add("right"); }
          var w = document.createElement("p"); w.className = "why";
          w.innerHTML = q.why.replace(/</g, "&lt;") + (q.section ? ' <a href="/' + q.section + '/">Read more</a>' : "") + (done === qd.length ? " <b>Score: " + score + " of " + qd.length + ".</b>" : "");
          d.appendChild(w);
        });
        d.appendChild(b);
      });
      qz.appendChild(d);
    });
  }
})();
