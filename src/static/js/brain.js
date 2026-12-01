/*
 * Кіру бетіндегі бөлшектерден тұратын ми силуэті (product-plan.md, 5.2).
 *
 * - Нүктелер ми пішінін құрайды (бүйірден көрініс: үлкен ми, иірімдер, мишық, ми діңі).
 * - Курсор немесе саусақ жанында нүктелер соған қарай жиналып, сызықтармен жалғанады,
 *   содан кейін серіппе сияқты өз орнына оралады.
 * - prefers-reduced-motion қосулы болса, статикалық силуэт қана салынады.
 * - Canvas pointer-events: none — форманы басуға кедергі жасамайды.
 */
(function () {
  "use strict";

  var canvas = document.querySelector(".brain-canvas");
  var scene = document.querySelector(".auth-scene");
  var region = document.querySelector(".auth-visual");
  if (!canvas || !scene || !region || !canvas.getContext) return;

  var ctx = canvas.getContext("2d");
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  var SHAPE_W = 1.4; // пішіннің ені (биіктігі = 1)
  var COLOR = "143, 211, 255";

  var particles = [];
  var sprite = makeSprite();
  var pointer = { x: 0, y: 0, active: false, strength: 0, releaseTimer: null };
  var layout = { unit: 0, ox: 0, oy: 0, gap: 10, radius: 120, glow: null };
  var frame = null;
  var tick = 0;

  /* ---------- Пішін ---------- */

  var LOBES = [
    // cx, cy, rx, ry
    [0.38, 0.42, 0.32, 0.3], // маңдай бөлігі
    [0.7, 0.33, 0.38, 0.28], // төбе бөлігі
    [1.02, 0.45, 0.26, 0.25], // желке бөлігі
    [0.66, 0.6, 0.36, 0.17], // самай бөлігі
    [0.33, 0.55, 0.22, 0.15]
  ];
  var CEREBELLUM = [0.98, 0.75, 0.2, 0.12];
  var STEM = [[0.74, 0.66], [0.85, 0.66], [0.81, 0.99], [0.73, 0.99]];

  // Иірімдер мен сайлар: [x0, y0, c1x, c1y, c2x, c2y, x1, y1]
  var GROOVES = [
    [0.7, 0.06, 0.62, 0.22, 0.7, 0.32, 0.58, 0.52], // орталық сай
    [0.3, 0.6, 0.5, 0.5, 0.68, 0.53, 0.9, 0.44], // бүйір сай
    [0.18, 0.3, 0.3, 0.2, 0.42, 0.26, 0.52, 0.14],
    [0.13, 0.46, 0.27, 0.38, 0.4, 0.44, 0.53, 0.33],
    [0.8, 0.12, 0.84, 0.25, 0.93, 0.22, 1.02, 0.3],
    [0.76, 0.38, 0.88, 0.3, 0.98, 0.42, 1.16, 0.36],
    [0.42, 0.67, 0.56, 0.62, 0.72, 0.69, 0.9, 0.6],
    [0.82, 0.72, 0.92, 0.67, 1.04, 0.7, 1.15, 0.73], // мишық
    [0.83, 0.79, 0.94, 0.76, 1.04, 0.78, 1.12, 0.81]
  ];

  function fillShape(g, unit, ox, oy) {
    g.fillStyle = "#fff";
    LOBES.concat([CEREBELLUM]).forEach(function (e) {
      g.beginPath();
      g.ellipse(ox + e[0] * unit, oy + e[1] * unit, e[2] * unit, e[3] * unit, 0, 0, Math.PI * 2);
      g.fill();
    });
    g.beginPath();
    STEM.forEach(function (p, i) {
      var x = ox + p[0] * unit;
      var y = oy + p[1] * unit;
      if (i === 0) g.moveTo(x, y);
      else g.lineTo(x, y);
    });
    g.closePath();
    g.fill();
  }

  function bezier(c, t) {
    var u = 1 - t;
    var a = u * u * u;
    var b = 3 * u * u * t;
    var d = 3 * u * t * t;
    var e = t * t * t;
    return [a * c[0] + b * c[2] + d * c[4] + e * c[6], a * c[1] + b * c[3] + d * c[5] + e * c[7]];
  }

  function rand(seed) {
    // Тұрақты псевдо-кездейсоқ сандар: силуэт әр жүктелгенде бірдей.
    var s = seed;
    return function () {
      s = (s * 16807) % 2147483647;
      return (s - 1) / 2147483646;
    };
  }

  function buildParticles() {
    var sceneRect = scene.getBoundingClientRect();
    var r = region.getBoundingClientRect();
    var rx = r.left - sceneRect.left;
    var ry = r.top - sceneRect.top;
    var unit = Math.min(r.width / SHAPE_W, r.height) * 0.9;
    if (unit < 40) {
      particles = [];
      return;
    }
    var ox = rx + (r.width - SHAPE_W * unit) / 2;
    var oy = ry + (r.height - unit) / 2;
    var gap = Math.max(6, Math.min(14, unit / 24));

    layout.unit = unit;
    layout.ox = ox;
    layout.oy = oy;
    layout.gap = gap;
    layout.radius = Math.max(80, Math.min(180, unit * 0.42));

    // Пішінді жасырын canvas-қа салып, пиксельдер маскасын аламыз.
    var w = Math.ceil(SHAPE_W * unit) + 4;
    var h = Math.ceil(unit) + 4;
    var off = document.createElement("canvas");
    off.width = w;
    off.height = h;
    var g = off.getContext("2d");
    fillShape(g, unit, 2, 2);
    var data = g.getImageData(0, 0, w, h).data;
    function inside(x, y) {
      x = Math.round(x);
      y = Math.round(y);
      if (x < 0 || y < 0 || x >= w || y >= h) return false;
      return data[(y * w + x) * 4 + 3] > 128;
    }

    var random = rand(42);
    var list = [];
    function add(x, y, size, alpha) {
      list.push({
        hx: ox - 2 + x,
        hy: oy - 2 + y,
        x: ox - 2 + x,
        y: oy - 2 + y,
        vx: 0,
        vy: 0,
        r: size,
        a: alpha,
        ph: random() * Math.PI * 2
      });
    }

    // Ішкі нүктелер және контур.
    for (var y = gap / 2; y < h; y += gap) {
      for (var x = gap / 2; x < w; x += gap) {
        var jx = x + (random() - 0.5) * gap * 0.6;
        var jy = y + (random() - 0.5) * gap * 0.6;
        if (!inside(jx, jy)) continue;
        var edge =
          !inside(jx + gap, jy) || !inside(jx - gap, jy) || !inside(jx, jy + gap) || !inside(jx, jy - gap);
        if (edge) add(jx, jy, 1.7, 0.95);
        else add(jx, jy, 1.05, 0.42 + random() * 0.2);
      }
    }

    // Иірімдер бойындағы жарқын нүктелер.
    GROOVES.forEach(function (c) {
      var steps = Math.round((Math.abs(c[6] - c[0]) + Math.abs(c[7] - c[1])) * unit / (gap * 0.75));
      for (var i = 0; i <= steps; i++) {
        var p = bezier(c, i / steps);
        var px = 2 + p[0] * unit;
        var py = 2 + p[1] * unit;
        if (inside(px, py)) add(px, py, 1.4, 0.85);
      }
    });

    // Силуэттің артындағы әлсіз жарық.
    var cx = ox + 0.62 * unit;
    var cy = oy + 0.5 * unit;
    layout.glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, unit * 0.85);
    layout.glow.addColorStop(0, "rgba(" + COLOR + ", 0.16)");
    layout.glow.addColorStop(1, "rgba(" + COLOR + ", 0)");

    particles = list;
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

  /* ---------- Салу ---------- */

  function resize() {
    var ratio = Math.min(window.devicePixelRatio || 1, 2);
    var w = scene.clientWidth;
    var h = scene.clientHeight;
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
    canvas.style.width = w + "px";
    canvas.style.height = h + "px";
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    buildParticles();
  }

  function drawGlowBackground() {
    if (!layout.glow) return;
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = layout.glow;
    ctx.fillRect(layout.ox - layout.unit * 0.3, layout.oy - layout.unit * 0.4, layout.unit * 2, layout.unit * 1.8);
  }

  function drawParticle(p, alpha, scale) {
    var s = p.r * 7 * scale;
    ctx.globalAlpha = Math.max(0, Math.min(1, alpha));
    ctx.drawImage(sprite, p.x - s / 2, p.y - s / 2, s, s);
  }

  function drawStatic() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    drawGlowBackground();
    ctx.globalCompositeOperation = "lighter";
    particles.forEach(function (p) {
      p.x = p.hx;
      p.y = p.hy;
      drawParticle(p, p.a, 1);
    });
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "source-over";
  }

  function step() {
    tick += 1;
    pointer.strength += ((pointer.active ? 1 : 0) - pointer.strength) * 0.07;
    var s = pointer.strength;
    var R = layout.radius;
    var near = [];

    for (var i = 0; i < particles.length; i++) {
      var p = particles[i];
      var tx = p.hx + Math.sin(tick * 0.012 + p.ph) * 0.7;
      var ty = p.hy + Math.cos(tick * 0.011 + p.ph) * 0.7;
      var influence = 0;
      if (s > 0.01) {
        var dx = pointer.x - p.hx;
        var dy = pointer.y - p.hy;
        var d = Math.sqrt(dx * dx + dy * dy);
        if (d < R) {
          var f = 1 - d / R;
          influence = f * f * (3 - 2 * f) * s;
          tx += dx * 0.42 * influence;
          ty += dy * 0.42 * influence;
        }
      }
      // Серіппе: нүкте мақсатқа біртіндеп жетеді және орнына тегіс оралады.
      p.vx = (p.vx + (tx - p.x) * 0.075) * 0.8;
      p.vy = (p.vy + (ty - p.y) * 0.075) * 0.8;
      p.x += p.vx;
      p.y += p.vy;
      p.influence = influence;
      if (influence > 0.05) near.push(p);
    }

    // Сызықтар үшін курсорға ең жақын нүктелер ғана алынады (өнімділік үшін шектеу).
    if (near.length > 160) {
      near.sort(function (m, n) { return n.influence - m.influence; });
      near.length = 160;
    }

    ctx.clearRect(0, 0, canvas.width, canvas.height);
    drawGlowBackground();

    // Курсор жанында жиналған нүктелерді сызықтармен жалғау.
    if (near.length > 1) {
      var maxDist = layout.gap * 2.4;
      var buckets = [[], [], [], []];
      for (var a = 0; a < near.length; a++) {
        for (var b = a + 1; b < near.length; b++) {
          var ex = near[a].x - near[b].x;
          var ey = near[a].y - near[b].y;
          var dist = Math.sqrt(ex * ex + ey * ey);
          if (dist < maxDist) {
            var strength = (1 - dist / maxDist) * Math.min(near[a].influence, near[b].influence) * 2;
            var bucket = Math.min(3, Math.floor(strength * 4));
            if (bucket >= 0) buckets[bucket].push(near[a], near[b]);
          }
        }
      }
      ctx.globalCompositeOperation = "lighter";
      ctx.lineWidth = 0.8;
      buckets.forEach(function (pairs, index) {
        if (!pairs.length) return;
        ctx.strokeStyle = "rgba(" + COLOR + ", " + (0.12 + index * 0.16) + ")";
        ctx.beginPath();
        for (var k = 0; k < pairs.length; k += 2) {
          ctx.moveTo(pairs[k].x, pairs[k].y);
          ctx.lineTo(pairs[k + 1].x, pairs[k + 1].y);
        }
        ctx.stroke();
      });
    }

    ctx.globalCompositeOperation = "lighter";
    for (var j = 0; j < particles.length; j++) {
      var q = particles[j];
      var twinkle = 0.78 + 0.22 * Math.sin(tick * 0.03 + q.ph);
      drawParticle(q, q.a * twinkle + q.influence * 0.35, 1 + q.influence * 0.5);
    }
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "source-over";

    frame = window.requestAnimationFrame(step);
  }

  /* ---------- Басқару ---------- */

  function start() {
    stop();
    resize();
    if (reduceMotion.matches) {
      drawStatic();
      return;
    }
    // Ашылғанда нүктелер шашыраңқы күйден силуэтке жиналады.
    var random = rand(7);
    particles.forEach(function (p) {
      var angle = random() * Math.PI * 2;
      var dist = layout.unit * (0.3 + random() * 0.6);
      p.x = p.hx + Math.cos(angle) * dist;
      p.y = p.hy + Math.sin(angle) * dist;
    });
    frame = window.requestAnimationFrame(step);
  }

  function stop() {
    if (frame) window.cancelAnimationFrame(frame);
    frame = null;
  }

  function updatePointer(event) {
    var rect = canvas.getBoundingClientRect();
    pointer.x = event.clientX - rect.left;
    pointer.y = event.clientY - rect.top;
    pointer.active = true;
    if (pointer.releaseTimer) window.clearTimeout(pointer.releaseTimer);
    pointer.releaseTimer = null;
  }

  function releasePointer(delay) {
    if (pointer.releaseTimer) window.clearTimeout(pointer.releaseTimer);
    pointer.releaseTimer = window.setTimeout(function () {
      pointer.active = false;
    }, delay);
  }

  window.addEventListener("pointermove", updatePointer, { passive: true });
  window.addEventListener("pointerdown", updatePointer, { passive: true });
  window.addEventListener(
    "pointerup",
    function (event) {
      if (event.pointerType !== "mouse") releasePointer(700);
    },
    { passive: true }
  );
  window.addEventListener("pointercancel", function () { releasePointer(300); }, { passive: true });
  document.addEventListener("mouseleave", function () { releasePointer(0); });
  window.addEventListener("blur", function () { releasePointer(0); });

  var resizeQueued = false;
  function queueRestart() {
    if (resizeQueued) return;
    resizeQueued = true;
    window.requestAnimationFrame(function () {
      resizeQueued = false;
      var keepRunning = !!frame;
      resize();
      if (reduceMotion.matches || !keepRunning) drawStatic();
    });
  }

  if ("ResizeObserver" in window) {
    new ResizeObserver(queueRestart).observe(scene);
  } else {
    window.addEventListener("resize", queueRestart);
  }

  if (reduceMotion.addEventListener) reduceMotion.addEventListener("change", start);

  document.addEventListener("visibilitychange", function () {
    if (document.hidden) stop();
    else if (!reduceMotion.matches && !frame) frame = window.requestAnimationFrame(step);
  });

  start();
})();
