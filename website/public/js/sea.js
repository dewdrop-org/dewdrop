// The stormy sea: two slow swells, ripples, and four log rafts that really float.
// The world advances 120 times a second. The picture updates 15 times, like an old game.

(() => {
  const STEP = 1 / 120, FRAME = 64, TAU = Math.PI * 2;
  const INK = '#14222e', WATER = '#33566f', FAR_WATER = '#25455b', FOAM = '#8fb3c9', GLINT = '#47708a', SPRAY = '#cfe2ee';
  const BARK = '#c08a56', CORE = '#8d5f38', DECK = '#a8754a';
  const CARGO = [
    ['Rust', 'serde', '#ff9d6e'],
    ['Zig', 'libxev', '#ffc93f'],
    ['C', 'sqlite', '#7fa8ff'],
    ['Lean', 'mathlib', '#c4a5ff'],
  ];

  const rnd = (a, b) => a + Math.random() * (b - a);
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const snap = (v) => Math.round(v / 4) * 4;
  const chunk = (v) => Math.round(v / 8) * 8;

  function createSea(canvas, W) {
    const H = 384, LEVEL = 244, GRAVITY = 900;
    const COL = 16, COLS = W / COL + 1;            // one column of water, and how many
    const TETHER = 3.2 * (1280 / W) ** 2;          // firmer on phones, where the rafts sit closer
    const HALF = 84, POINTS = 9, SIT = 18;         // raft half width, float points, resting depth

    const ctx = canvas.getContext('2d'), ratio = clamp(devicePixelRatio || 1, 1, 2);
    canvas.width = W * ratio;
    canvas.height = H * ratio;
    ctx.scale(ratio, ratio);

    const waves = [[640, 17, 1], [320, 6, -1]].map(([length, amp, dir]) => ({
      k: TAU / length * dir, w: Math.sqrt(150 * TAU / length), amp, phase: rnd(0, TAU),
    }));
    const height = new Float32Array(COLS), speed = new Float32Array(COLS);
    const rafts = CARGO.map(([name, lib, color], i) => {
      const home = W / CARGO.length * (i + 0.5);
      return { name, lib, color, home, x: home, y: LEVEL, tilt: 0, vx: 0, vy: 0, spin: 0, splashed: 0 };
    });
    let spray = [], t = rnd(0, 50);

    // Height, rise and drift of the water at x. `back` gives the far swell, which has no ripples.
    const water = (x, back = 0) => {
      const c = clamp(x / COL, 0, COLS - 1.001), i = c | 0, f = c - i;
      const swell = 0.95 + 0.3 * Math.sin(t * 0.31) + 0.12 * Math.sin(t * 0.83);
      let h = 0, rise = 0, drift = 0;
      if (!back) {
        h = height[i] * (1 - f) + height[i + 1] * f;
        rise = speed[i] * (1 - f) + speed[i + 1] * f;
      }
      for (const { k, w, amp, phase } of waves) {
        const a = amp * swell, th = k * x - w * t * (back ? 0.8 : 1) + phase + back;
        h += a * (Math.cos(th) + 0.15 * Math.cos(2 * th));
        rise += a * w * (Math.sin(th) + 0.3 * Math.sin(2 * th));
        drift += a * w * Math.cos(th) * Math.sign(k);
      }
      return { h, rise, drift };
    };

    const splash = (x, y, power) => {
      for (let i = 0; i < 9; i++) spray.push({ x: x + rnd(-10, 10), y, vx: rnd(-120, 120), vy: -rnd(0.4, 1) * power });
    };

    const moveRipples = () => {
      for (let i = 1; i < COLS - 1; i++) {
        speed[i] += ((height[i - 1] + height[i + 1] - 2 * height[i]) * (230 / COL) ** 2 - 0.9 * speed[i]) * STEP;
      }
      for (let i = 0; i < COLS; i++) height[i] = clamp(height[i] + speed[i] * STEP, -30, 30);
      height[0] = height[1];
      height[COLS - 1] = height[COLS - 2];
    };

    // The water lifts each raft at nine points. Uneven lift tilts it, sloping water pushes it, a tether brings it home.
    const moveRaft = (r) => {
      const sin = Math.sin(r.tilt), cos = Math.cos(r.tilt);
      let fx = -TETHER * (r.x - r.home) - 0.25 * r.vx, fy = GRAVITY, turn = GRAVITY * 4 * sin;
      for (let i = 0; i < POINTS; i++) {
        const along = (i / (POINTS - 1) * 2 - 1) * HALF;
        const ox = along * cos - 13 * sin, oy = along * sin + 13 * cos, x = r.x + ox, here = water(x);
        const deep = clamp(r.y + oy - (LEVEL - here.h), 0, 30);
        if (!deep) continue;
        const part = deep / SIT / POINTS;
        const sink = r.vy + r.spin * ox + here.rise, slide = r.vx - r.spin * oy - here.drift * 0.6;
        const slope = (water(x + 6).h - water(x - 6).h) / 12;
        const lift = -(GRAVITY + 3.4 * sink) * part, push = -(GRAVITY * slope * 0.55 + 1.5 * slide) * part;
        fx += push;
        fy += lift;
        turn += ox * lift - oy * push;
        speed[clamp(Math.round(x / COL), 1, COLS - 2)] -= sink * part * STEP * 5;
        const corner = i === 0 || i === POINTS - 1;
        if (corner && sink > 70 && deep < 12 && t > r.splashed) {
          splash(x, LEVEL - here.h, 90 + sink * 1.3);
          r.splashed = t + 0.25;
        }
      }
      r.vx += fx * STEP;
      r.vy += fy * STEP;
      r.spin += (turn / 6000 - 3 * r.spin) * STEP;
      r.x += r.vx * STEP;
      r.y += r.vy * STEP;
      r.tilt = clamp(r.tilt + r.spin * STEP, -0.22, 0.22);
    };

    const step = () => {
      t += STEP;
      moveRipples();
      rafts.forEach(moveRaft);
      for (const s of spray) {
        s.vy += GRAVITY * STEP;
        s.x += s.vx * STEP;
        s.y += s.vy * STEP;
      }
      spray = spray.filter((s) => s.y < LEVEL + 12 - water(s.x).h);
    };

    const block = (x, y, w, h, color) => {
      ctx.fillStyle = color;
      ctx.fillRect(x, y, w, h);
    };

    const drawRaft = (r) => {
      ctx.save();
      ctx.translate(snap(r.x), snap(r.y) - 8);
      ctx.rotate(Math.round(r.tilt / 0.035) * 0.035);
      for (let x = -70; x <= 70; x += 28) {        // logs, seen end on
        block(x - 12, -16, 24, 32, INK);
        block(x - 16, -12, 32, 24, INK);
        block(x - 8, -12, 16, 24, BARK);
        block(x - 12, -8, 24, 16, BARK);
        block(x - 4, -4, 8, 8, CORE);
      }
      block(-HALF, -24, HALF * 2, 12, INK);
      block(-HALF + 4, -20, HALF * 2 - 8, 4, DECK);
      block(-76, -116, 152, 96, INK);
      block(-68, -108, 136, 80, r.color);
      ctx.fillStyle = INK;
      ctx.textAlign = 'center';
      ctx.font = '48px "Jersey 15", sans-serif';
      ctx.fillText(r.name, 0, -70);
      ctx.font = '600 22px "Fira Sans", sans-serif';
      ctx.fillText(r.lib, 0, -42);
      ctx.restore();
    };

    const draw = () => {
      ctx.clearRect(0, 0, W, H);
      for (let x = 0; x < W; x += COL) block(x, chunk(LEVEL - 28 - water(x + 8, 2.1).h * 0.7), COL, H, FAR_WATER);
      rafts.forEach(drawRaft);
      for (let x = 0, i = 0; x < W; x += COL, i++) {
        const y = chunk(LEVEL - water(x + 8).h);
        block(x, y, COL, H - y, WATER);
        block(x, y, COL, 8, FOAM);
        if (i * 5 % 9 === 0) block(x, y + 48, COL * 2, 8, GLINT);
      }
      for (const s of spray) block(snap(s.x), snap(s.y), 8, 8, SPRAY);
    };

    // Stir the water around a point between 0 (left) and 1 (right).
    const stir = (at, force) => {
      const i = Math.round(at * (COLS - 1));
      for (let k = Math.max(0, i - 3); k <= Math.min(COLS - 1, i + 3); k++) speed[k] -= Math.min(40, force * 3);
    };

    for (let i = 0; i < 240; i++) step();          // settle before the first picture
    return { step, draw, stir };
  }

  const canvas = document.querySelector('#sea');
  const phone = matchMedia('(max-width: 700px)'), still = matchMedia('(prefers-reduced-motion: reduce)');
  let sea, seen = true, last = 0, owed = 0, shown = 0;

  const build = () => {
    sea = createSea(canvas, phone.matches ? 800 : 1280);
    sea.draw();
  };

  const frame = (now) => {
    requestAnimationFrame(frame);
    if (!seen || still.matches) { last = now; return; }
    owed = Math.min(owed + (now - last) / 1000, 0.05);
    last = now;
    for (; owed >= STEP; owed -= STEP) sea.step();
    if (now - shown > FRAME) { shown = now; sea.draw(); }
  };

  canvas.addEventListener('pointermove', (e) => {
    const box = canvas.getBoundingClientRect();
    if (e.clientY > box.top + box.height * 0.55) sea.stir((e.clientX - box.left) / box.width, Math.hypot(e.movementX, e.movementY));
  });
  new IntersectionObserver(([entry]) => { seen = entry.isIntersecting; }).observe(canvas);
  phone.addEventListener('change', build);
  Promise.all(['48px "Jersey 15"', '600 22px "Fira Sans"'].map((f) => document.fonts.load(f))).finally(() => sea.draw());

  build();
  requestAnimationFrame(frame);
})();
