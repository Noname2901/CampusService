/*
 * Басты беттегі «цифрлық кампус»: жеті корпустың шартты картасы бөлшектерден (brain.js тәсілі).
 *
 * - Корпустар — нүктелерден тұратын тіктөртбұрыштар, жолдар — әлсіз нүктелі сызықтар.
 * - C корпусы белгіленген: жарқынырақ нүктелер және баяу «тыныс алатын» жарық.
 * - Ашылғанда нүктелер шашыраңқы күйден картаға бір рет жиналады; курсор жанында сәл тартылады.
 * - Өтінім үлгісінің мәртебесі кезекпен ауысады: Жаңа → Жұмыста → Шешілді.
 * - «Анимацияны тоқтату» батырмасы картаны да, мәртебені де тоқтатады.
 * - prefers-reduced-motion: статикалық карта, мәртебе ауыспайды, батырма жасырылады.
 */
(function () {
  "use strict";

  var figure = document.querySelector("[data-campus-map]");
  if (!figure) return;
  var stage = figure.querySelector("[data-map-stage]");
  var canvas = figure.querySelector(".campus-canvas");
  var pauseBtn = figure.querySelector("[data-map-pause]");
  var steps = figure.querySelectorAll("[data-status]");
  if (!stage || !canvas || !canvas.getContext) return;

  var ctx = canvas.getContext("2d");
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  var COLOR = "143, 211, 255";
  var HIGHLIGHT = "C";

  // Карта: ені 1.3, биіктігі 1 (шартты бірлік). [әріп, x, y, w, h]
  var MAP_W = 1.3;
  var BUILDINGS = [
    ["A", 0.06, 0.08, 0.3, 0.2],
    ["B", 0.46, 0.05, 0.24, 0.22],
    ["C", 0.82, 0.1, 0.4, 0.27],
    ["D", 0.08, 0.42, 0.2, 0.3],
    ["E", 0.42, 0.44, 0.34, 0.17],
    ["F", 0.9, 0.5, 0.3, 0.2],
    ["G", 0.06, 0.8, 0.58, 0.14]
  ];
  // Корпустар арасындағы жолдар: [x0, y0, x1, y1]
  var PATHS = [
    [0.02, 0.36, 1.28, 0.36],
    [0.36, 0.02, 0.36, 0.98],
    [0.8, 0.36, 0.8, 0.98],
    [0.06, 0.74, 0.8, 0.74],
    [0.58, 0.27, 0.58, 0.36],
    [1.02, 0.37, 1.02, 0.5]
  ];

  var particles = [];
  var labels = [];
  var sprite = makeSprite();
  var layout = { unit: 0, ox: 0, oy: 0, gap: 9, hl: null };
  var pointer = { x: 0, y: 0, active: false, strength: 0 };
  var frame = null;
  var tick = 0;
  var paused = false;
  var statusIndex = 0;
  var statusTimer = null;

  function rand(seed) {
    var s = seed;
    return function () {
      s = (s * 16807) % 2147483647;
      return (s - 1) / 2147483646;
    };
  }

  function makeSprite() {
    var size = 32;
    var c = document.createElement("canvas");
    c.width = c.height = size;
    var g = c.getContext("2d");
    var grad = g.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    grad.addColorStop(0, "rgba(255, 255, 255, 1)");
    grad.addColorStop(0.18, "rgba(" + COLOR + ", 0.9)");
    grad.addColorStop(0.45, "rgba(" + COLOR + ", 0.22)");
    grad.addColorStop(1, "rgba(" + COLOR + ", 0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, size, size);
    return c;
  }

  function build() {
    var w = stage.clientWidth;
    var h = stage.clientHeight;
    var unit = Math.min(w / MAP_W, h) * 0.92;
    var ox = (w - MAP_W * unit) / 2;
    var oy = (h - unit) / 2;
    var gap = Math.max(6, Math.min(11, unit / 40));
    layout.unit = unit;
    layout.ox = ox;
    layout.oy = oy;
    layout.gap = gap;

    var random = rand(11);
    var list = [];
    function add(x, y, size, alpha, hl) {
      list.push({ hx: x, hy: y, x: x, y: y, vx: 0, vy: 0, r: size, a: alpha, hl: hl, ph: random() * Math.PI * 2 });
    }

    // Жолдар: сирек, әлсіз нүктелер.
    PATHS.forEach(function (p) {
      var x0 = ox + p[0] * unit, y0 = oy + p[1] * unit, x1 = ox + p[2] * unit, y1 = oy + p[3] * unit;
      var len = Math.sqrt((x1 - x0) * (x1 - x0) + (y1 - y0) * (y1 - y0));
      var n = Math.round(len / (gap * 1.6));
      for (var i = 0; i <= n; i++) add(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n, 0.8, 0.28, false);
    });

    // Корпустар: жарқын контур және ішкі тор.
    labels = [];
    BUILDINGS.forEach(function (b) {
      var hl = b[0] === HIGHLIGHT;
      var x = ox + b[1] * unit, y = oy + b[2] * unit, bw = b[3] * unit, bh = b[4] * unit;
      for (var yy = y; yy <= y + bh + 0.1; yy += gap) {
        for (var xx = x; xx <= x + bw + 0.1; xx += gap) {
          var edge = yy - y < gap * 0.5 || y + bh - yy < gap * 0.99 || xx - x < gap * 0.5 || x + bw - xx < gap * 0.99;
          if (edge) add(xx, yy, hl ? 1.9 : 1.45, hl ? 1 : 0.8, hl);
          else if (random() < 0.55) add(xx + (random() - 0.5) * 2, yy + (random() - 0.5) * 2, hl ? 1.2 : 0.95, hl ? 0.7 : 0.32, hl);
        }
      }
      labels.push({ text: b[0], x: x + bw / 2, y: y + bh / 2, hl: hl });
      if (hl) layout.hl = { x: x + bw / 2, y: y + bh / 2, r: Math.max(bw, bh) * 0.85 };
    });
    particles = list;
  }

  function resize() {
    var ratio = Math.min(window.devicePixelRatio || 1, 2);
    var w = stage.clientWidth;
    var h = stage.clientHeight;
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    build();
  }

  function drawHighlight(pulse) {
    var hl = layout.hl;
    if (!hl) return;
    var g = ctx.createRadialGradient(hl.x, hl.y, 0, hl.x, hl.y, hl.r);
    g.addColorStop(0, "rgba(" + COLOR + ", " + (0.2 + 0.1 * pulse) + ")");
    g.addColorStop(1, "rgba(" + COLOR + ", 0)");
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = g;
    ctx.fillRect(hl.x - hl.r, hl.y - hl.r, hl.r * 2, hl.r * 2);
  }

  function drawLabels() {
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "source-over";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    labels.forEach(function (l) {
      ctx.font = (l.hl ? "700 " : "600 ") + Math.round(Math.max(13, layout.unit / (l.hl ? 14 : 20))) + "px system-ui, sans-serif";
      ctx.fillStyle = l.hl ? "#ffffff" : "rgba(232, 240, 255, 0.7)";
      ctx.fillText(l.text, l.x, l.y);
    });
  }

  function drawParticle(p, alpha, scale) {
    var s = p.r * 6.5 * scale;
    ctx.globalAlpha = Math.max(0, Math.min(1, alpha));
    ctx.drawImage(sprite, p.x - s / 2, p.y - s / 2, s, s);
  }

  function render(moving) {
    var w = stage.clientWidth;
    var h = stage.clientHeight;
    ctx.clearRect(0, 0, w, h);
    var pulse = moving ? 0.5 + 0.5 * Math.sin(tick * 0.04) : 0.5;
    drawHighlight(pulse);
    ctx.globalCompositeOperation = "lighter";
    for (var i = 0; i < particles.length; i++) {
      var p = particles[i];
      var twinkle = moving ? 0.82 + 0.18 * Math.sin(tick * 0.03 + p.ph) : 1;
      var boost = p.hl ? 0.15 * pulse : 0;
      drawParticle(p, p.a * twinkle + boost + (p.influence || 0) * 0.3, 1 + (p.influence || 0) * 0.4);
    }
    drawLabels();
  }

  function step() {
    tick += 1;
    pointer.strength += ((pointer.active ? 1 : 0) - pointer.strength) * 0.07;
    var R = layout.unit * 0.25;
    for (var i = 0; i < particles.length; i++) {
      var p = particles[i];
      var tx = p.hx, ty = p.hy, influence = 0;
      if (pointer.strength > 0.01) {
        var dx = pointer.x - p.hx, dy = pointer.y - p.hy;
        var d = Math.sqrt(dx * dx + dy * dy);
        if (d < R) {
          var f = 1 - d / R;
          influence = f * f * (3 - 2 * f) * pointer.strength;
          tx += dx * 0.25 * influence;
          ty += dy * 0.25 * influence;
        }
      }
      p.vx = (p.vx + (tx - p.x) * 0.07) * 0.8;
      p.vy = (p.vy + (ty - p.y) * 0.07) * 0.8;
      p.x += p.vx;
      p.y += p.vy;
      p.influence = influence;
    }
    render(true);
    frame = window.requestAnimationFrame(step);
  }

  function stopFrames() {
    if (frame) window.cancelAnimationFrame(frame);
    frame = null;
  }

  function drawStatic() {
    particles.forEach(function (p) {
      p.x = p.hx;
      p.y = p.hy;
      p.influence = 0;
    });
    render(false);
  }

  /* ---------- Өтінім үлгісінің мәртебесі ---------- */

  function showStatus(index) {
    statusIndex = index;
    for (var i = 0; i < steps.length; i++) {
      steps[i].classList.toggle("is-current", i === index);
      steps[i].classList.toggle("is-done", i < index);
    }
  }

  function startStatus() {
    stopStatus();
    statusTimer = window.setInterval(function () {
      showStatus((statusIndex + 1) % steps.length);
    }, 2600);
  }

  function stopStatus() {
    if (statusTimer) window.clearInterval(statusTimer);
    statusTimer = null;
  }

  /* ---------- Басқару ---------- */

  function running() {
    return !paused && !reduceMotion.matches && !document.hidden;
  }

  function start(assemble) {
    stopFrames();
    resize();
    if (pauseBtn) pauseBtn.hidden = reduceMotion.matches;
    if (!running()) {
      stopStatus();
      if (reduceMotion.matches) showStatus(0);
      drawStatic();
      return;
    }
    if (assemble) {
      var random = rand(5);
      particles.forEach(function (p) {
        var angle = random() * Math.PI * 2;
        var dist = layout.unit * (0.2 + random() * 0.5);
        p.x = p.hx + Math.cos(angle) * dist;
        p.y = p.hy + Math.sin(angle) * dist;
      });
    }
    startStatus();
    frame = window.requestAnimationFrame(step);
  }

  if (pauseBtn) {
    pauseBtn.addEventListener("click", function () {
      paused = !paused;
      pauseBtn.setAttribute("aria-pressed", paused ? "true" : "false");
      // Бір батырма беттегі барлық автоматты қозғалысты тоқтатады («Бағдар» тербелісін де).
      document.body.classList.toggle("motion-paused", paused);
      var label = pauseBtn.getAttribute(paused ? "data-label-play" : "data-label-pause");
      pauseBtn.querySelector("span").textContent = label;
      pauseBtn.querySelector("use").setAttribute("href", paused ? "#i-play" : "#i-pause");
      start(false);
    });
  }

  stage.addEventListener("pointermove", function (event) {
    var rect = canvas.getBoundingClientRect();
    pointer.x = event.clientX - rect.left;
    pointer.y = event.clientY - rect.top;
    pointer.active = true;
  }, { passive: true });
  stage.addEventListener("pointerleave", function () { pointer.active = false; });

  var queued = false;
  function queueResize() {
    if (queued) return;
    queued = true;
    window.requestAnimationFrame(function () {
      queued = false;
      resize();
      if (!frame) drawStatic();
    });
  }
  if ("ResizeObserver" in window) new ResizeObserver(queueResize).observe(stage);
  else window.addEventListener("resize", queueResize);

  if (reduceMotion.addEventListener) reduceMotion.addEventListener("change", function () { start(false); });
  document.addEventListener("visibilitychange", function () { start(false); });

  start(true);
})();
