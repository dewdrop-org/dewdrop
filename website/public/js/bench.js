// The benchmarks page: a raindrop race, then a chart for every results table.
// Every number comes from BENCH in bench-data.js. Charts grow when they scroll into view.

(() => {
  const FRAME = 64;           // the race picture updates about 15 times a second, like an old game
  const SECOND = 2400;        // C's time takes 2.4 real seconds of race
  const LIMIT = 4.5;          // the race stops here; slower drops are shown still on their way
  const GITHUB = 'https://github.com/dewdrop-org/dewdrop/blob/master/';

  const LANG = {
    c: ['C', '#7fa8ff'], rust: ['Rust', '#ff9d6e'], zig: ['Zig', '#ffc93f'], goose: ['Goose', '#8fd08a'],
    faun: ['Faun', '#d9a66b'], blood: ['Blood', '#ff6b6b'], ultra: ['UltraLang', '#9fe6e0'], kujo: ['Kujo', '#b7cddc'],
    k1: ['k1', '#ff8fb3'], clever: ['CleverLang', '#f4a6ff'], kova: ['Kova', '#fff0a8'], pace: ['Pace', '#c4a5ff'],
    dew: ['Dew', '#55b3ff'], dew_cc: ['C, with Dewdrop', '#7fa8ff'], dew_rs: ['Rust, with Dewdrop', '#ff9d6e'],
    dew_zig: ['Zig, with Dewdrop', '#ffc93f'], dew_k1: ['k1, with Dewdrop', '#ff8fb3'],
  };
  const PROVER = [
    [/^Dewdrop \(--prove-only\)/, '#55b3ff'], [/^Dewdrop \(dew prove\)/, '#8fd0f4'], [/^Dewdrop \(Lean/, '#c4a5ff'],
    [/^Blood/, '#ff6b6b'], [/^CleverLang/, '#f4a6ff'], [/^Lean 4$/, '#c4a5ff'], [/^slean/, '#9b7fe0'],
    [/^bee-lean/, '#ffc93f'], [/^Rocq/, '#ff9d6e'], [/^Leaner/, '#8fd08a'], [/^Leap/, '#9fe6e0'],
  ];
  const SCOPES = ['Everything', 'Plain code', 'Tuned code'];
  const VARIANT = { idiomatic: 'plain code', optimized: 'tuned code' };

  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const $ = (s, root = document) => root.querySelector(s), $$ = (s, root = document) => [...root.querySelectorAll(s)];

  function el(tag, attrs = {}, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v == null || v === false) continue;
      if (k === 'class') node.className = v;
      else if (k === 'style') for (const [p, x] of Object.entries(v)) node.style.setProperty(p, x);
      else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? '' : v);
    }
    node.append(...kids.flat().filter((x) => x != null && x !== false));
    return node;
  }
  const fill = (key, text) => $$(`[data-fill="${key}"]`).forEach((n) => { n.textContent = text; });

  // Numbers in plain words ----------------------------------------------------

  const sig = (x) => (x >= 100 ? Math.round(x).toLocaleString('en') : x >= 10 ? x.toFixed(1) : x.toFixed(2));
  const times = (r) => `${sig(r)}×`;
  const dur = (ns) => (ns >= 1e9 ? `${sig(ns / 1e9)} s` : ns >= 1e6 ? `${sig(ns / 1e6)} ms` : ns >= 1e3 ? `${sig(ns / 1e3)} µs` : `${sig(ns)} ns`);
  const ms = (x) => dur(x * 1e6);
  const size = (kib) => (kib >= 1024 ? `${sig(kib / 1024)} MiB` : `${sig(kib)} KiB`);
  const faster = (r) => (r < 0.97 ? `${sig(1 / r)}× faster` : r > 1.03 ? `${sig(r)}× slower` : 'about the same');
  const thanC = (r) => (r < 0.97 || r > 1.03 ? `${faster(r)} than C` : 'same as C');
  const median = (xs) => {
    const s = xs.filter((x) => x != null).sort((a, b) => a - b), n = s.length;
    return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : null;
  };

  const state = {
    machine: BENCH.machines.some((m) => m.id === new URLSearchParams(location.search).get('on')) ? new URLSearchParams(location.search).get('on') : 'pc',
    scope: 0, variant: 'both', suite: 0, rival: 0, link: 'ms',
    picked: new Set(['c', 'rust', 'zig', 'dew', 'dew_cc']),
    provers: new Set(),
  };
  const machine = () => BENCH.machines.find((m) => m.id === state.machine);
  const name = (l) => LANG[l]?.[0] ?? machine().names[l] ?? l;
  const color = (l) => LANG[l]?.[1] ?? '#b7cddc';
  const tone = (l) => (l === 'dew' ? 'us' : l.startsWith('dew') ? 'kin' : '');
  const proverColor = (v, k) => PROVER.find(([re]) => re.test(v))?.[1] ?? ['#ffe79a', '#8fb3c9', '#ffb3c7'][k % 3];
  const proverTone = (v, k) => (!v.startsWith('Dewdrop') ? '' : k === 0 ? 'us' : 'kin');

  // Show a chart when it scrolls into view. With reduced motion, show it straight away.
  const waiting = new Map();
  const seen = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      e.target.classList.add('in');
      waiting.get(e.target)?.();
      waiting.delete(e.target);
      seen.unobserve(e.target);
    }
  }, { threshold: 0.12 });
  function reveal(node, onShow) {
    if (still.matches) { node.classList.add('in'); onShow?.(); return node; }
    node.classList.remove('in');
    if (onShow) waiting.set(node, onShow);
    seen.observe(node);
    return node;
  }

  // Count a number up in a few chunky steps.
  function countUp(node, target, format) {
    if (still.matches) { node.textContent = format(target); return; }
    let k = 0;
    const steps = 12, timer = setInterval(() => {
      k += 1;
      node.textContent = format(k >= steps ? target : target * (k / steps));
      if (k >= steps) clearInterval(timer);
    }, FRAME);
  }

  // A row of press-down buttons. `key` is the state field it sets.
  function seg(key, options, onPick) {
    const box = $(`[data-pick="${key}"]`);
    box.setAttribute('role', 'group');
    box.replaceChildren(...options.map(([value, label]) => el('button', {
      type: 'button', 'aria-pressed': String(state[key] === value),
      onclick: () => {
        if (state[key] === value) return;
        state[key] = value;
        seg(key, options, onPick);
        onPick();
      },
    }, label)));
  }

  // Toggles for which languages (or provers) to show.
  function chips(box, items, picked, onChange) {
    box.replaceChildren(...items.map(([id, label, c, t]) => el('button', {
      type: 'button', class: t === 'kin' ? 'kin' : '', 'aria-pressed': String(picked.has(id)), style: { '--c': c },
      onclick: () => {
        if (picked.has(id)) picked.delete(id); else picked.add(id);
        onChange();
      },
    }, label)));
  }

  // Bars: each row is { label, color, tone, value, text }. `max` fills a whole bar; `scale` can bend it (log).
  function bars(box, rows, max, scale = (v) => v / max) {
    box.replaceChildren(...rows.flatMap((r, k) => [
      el('span', { class: `who ${r.tone === 'us' ? 'us' : ''}`, style: { '--c': r.color } }, r.label),
      el('span', { class: 'bar' }, el('i', {
        class: `${r.tone} ${r.value > max ? 'over' : ''}`,
        style: { '--w': String(Math.max(0.015, Math.min(1, scale(r.value)))), '--d': `${Math.min(k * 60, 900)}ms` },
      })),
      el('span', { class: 'val' }, r.text),
    ]));
    return reveal(box);
  }

  // Tick labels over a strip, at fractions from 0 to 1.
  const ticks = (marks) => el('span', { class: 'ticks' }, marks.map(([at, label, strong]) => el(strong ? 'b' : 'span', { style: { left: `${at * 100}%` } }, label)));

  // A square on a strip at fraction `x`; the Dew drop when `kind` is 'us'.
  function dot(x, kind, c, j, delay, title) {
    const off = x < 0 ? 'off lo' : x > 1 ? 'off hi' : '';
    return el('i', {
      class: `dot ${kind === 'us' ? 'dew' : kind} ${off}`, title,
      style: { '--x': `${Math.max(0, Math.min(1, x)) * 100}%`, '--c': c, '--y': `${((j % 5) - 2) * 7}px`, '--d': `${delay}ms` },
    });
  }

  // The race ------------------------------------------------------------------

  const race = { lanes: [], t: 0, end: 0, shown: 0, running: false, width: 0, seen: false, started: false };

  function setupRace() {
    const m = machine(), scope = m.scopes[state.scope];
    race.lanes = m.langs.filter((l) => scope.ratio[l] != null).map((l) => {
      const runner = el('b', { class: `runner ${l === 'dew' ? 'mascot' : ''}` }, el('i'));
      const time = el('span', { class: 'time' });
      const row = el('li', { style: { '--c': color(l) } },
        el('span', { class: `who ${tone(l) === 'us' ? 'us' : ''}`, title: name(l) }, name(l)),
        el('span', { class: 'lane' }, el('i', { class: 'trail' }), runner), time);
      return { l, r: scope.ratio[l], row, runner, time, done: false, slow: false };
    });
    [...race.lanes].sort((a, b) => a.r - b.r).forEach((x, k) => { x.place = k + 1; });
    const list = $('.race');
    list.replaceChildren(...race.lanes.map((x) => x.row));
    list.setAttribute('aria-label', `Average time as a multiple of C's: ${[...race.lanes].sort((a, b) => a.r - b.r).map((x) => `${name(x.l)} ${times(x.r)}`).join(', ')}`);
    race.end = Math.min(Math.max(...race.lanes.map((x) => x.r)), LIMIT);
    race.t = 0;
    race.running = false;
    race.started = false;
    measure();
    if (still.matches) race.t = race.end;
    drawRace();
    if (race.seen) startRace();
  }

  function measure() {
    const lane = $('.race .lane');
    race.width = lane ? lane.clientWidth - (lane.querySelector('.runner')?.offsetWidth ?? 36) : 0;
  }

  function drawRace() {
    const hop = Math.floor(race.t * 10) % 2;
    for (const x of race.lanes) {
      const part = Math.min(1, race.t / x.r);
      x.row.style.setProperty('--at', `${Math.round((part * race.width) / 4) * 4}px`);
      x.runner.style.setProperty('--hop', part < 1 && part > 0 && (hop ^ (x.place & 1)) ? '-3px' : '0px');
      if (part >= 1 && !x.done) {
        x.done = true;
        x.row.classList.add('done', `p${x.place}`);
        x.time.replaceChildren(el('b', { class: 'place' }, String(x.place)), times(x.r));
      }
      if (race.t >= race.end && part < 1 && !x.slow) {
        x.slow = true;
        x.row.classList.add('slow');
        x.time.textContent = times(x.r);
        x.time.title = `Still on its way: it finishes at ${times(x.r)} C's time`;
      }
    }
  }

  function frame(now) {
    if (!race.running) return;
    requestAnimationFrame(frame);
    if (now - race.shown < FRAME) return;
    race.t = Math.min(race.end, race.t + Math.min(now - race.shown, 200) / SECOND);
    race.shown = now;
    drawRace();
    if (race.t >= race.end) race.running = false;
  }

  function startRace() {
    race.started = true;
    if (still.matches) { race.t = race.end; drawRace(); return; }
    race.running = true;
    race.shown = performance.now();
    requestAnimationFrame(frame);
  }

  function score() {
    const m = machine();
    $('.score').replaceChildren(...Object.entries(m.versus).map(([l, v]) => {
      const won = Math.round((v.wins / v.cases) * 20), strong = el('strong', {}, '0');
      const card = el('li', { style: { '--c': color(l) } },
        el('b', {}, name(l)), strong,
        el('span', {}, `of ${v.cases} won by Dew. On average Dew is ${faster(v.ratio)}.`),
        el('span', { class: 'meter', 'aria-hidden': 'true' }, Array.from({ length: 20 }, (_, k) => el('i', { class: k < won ? 'won' : '' }))));
      reveal(card, () => countUp(strong, v.wins, (x) => String(Math.round(x))));
      return card;
    }));
  }

  // Every single benchmark ----------------------------------------------------

  const toX = (r) => (Math.log2(r) + 2) / 4;   // 4× faster at the left edge, 4× slower at the right

  function every() {
    const m = machine(), select = $('.every select');
    if (state.suite >= m.suites.length) state.suite = 0;
    select.replaceChildren(...m.suites.map((s, k) => el('option', { value: String(k), selected: k === state.suite }, `${s.title} (${s.cases.length})`)));
    const s = m.suites[state.suite], ci = m.langs.indexOf('c'), di = m.langs.indexOf('dew');
    const shown = m.langs.map((l, k) => [l, k]).filter(([l]) => state.picked.has(l));
    const rows = s.cases.filter((c) => state.variant === 'both' || c.variant === state.variant);
    const list = $('.every .cases');
    list.replaceChildren(
      el('li', { class: 'axis', 'aria-hidden': 'true' }, el('span', {}, 'Benchmark'),
        ticks([[0, '4× faster'], [0.25, '2×'], [0.5, 'C', true], [0.75, '2×'], [1, '4× slower']]), el('span', { style: { 'text-align': 'right' } }, 'Dew')),
      ...rows.map((c, row) => {
        const base = c.ns[ci], dew = c.ns[di];
        const have = shown.filter(([, k]) => c.ns[k] != null && base);
        const label = have.map(([l, k]) => `${name(l)} ${times(c.ns[k] / base)}`).join(', ');
        return el('li', {},
          el('span', { class: 'name' }, c.name, el('small', {}, VARIANT[c.variant] ?? c.variant)),
          el('span', { class: 'strip', role: 'img', 'aria-label': `Time compared with C: ${label}` },
            have.map(([l, k], j) => dot(toX(c.ns[k] / base), tone(l), color(l), j,
              Math.min(row * 35, 700) + j * 30, `${name(l)}: ${dur(c.ns[k])}, ${times(c.ns[k] / base)} C's time`))),
          el('span', { class: 'val' }, dew != null ? dur(dew) : '—', el('small', {}, dew != null && base ? thanC(dew / base) : '')));
      }));
    reveal(list);
  }

  // Suite by suite ------------------------------------------------------------

  function suites() {
    const m = machine(), shown = m.langs.filter((l) => state.picked.has(l));
    $('.cards').replaceChildren(...m.scopes.slice(3).map((s) => {
      const vals = shown.map((l) => [l, s.ratio[l]]).filter(([, r]) => r != null);
      const max = Math.min(4, Math.max(1.2, ...vals.map(([, r]) => r)));
      const chart = el('div', { class: 'chart' });
      bars(chart, vals.map(([l, r]) => ({ label: name(l), color: color(l), tone: tone(l), value: r, text: times(r) })), max);
      return el('div', { class: 'card' }, el('h3', {}, s.name), el('p', {}, `${s.cases} benchmarks`), chart);
    }));
  }

  function langChips() {
    const m = machine(), items = m.langs.map((l) => [l, name(l), color(l), tone(l)]);
    const redraw = () => { langChips(); every(); suites(); };
    $$('#every .langs, #suites .langs').forEach((box) => chips(box, items, state.picked, redraw));
  }

  // Builds --------------------------------------------------------------------

  function builds() {
    const m = machine();
    const total = (l) => m.build.reduce((sum, b) => sum + (b.ms[l] ?? NaN), 0);
    const kib = (l) => median(m.build.map((b) => b.kib[l]));
    const langs = m.langs.filter((l) => kib(l) > 0 && Number.isFinite(total(l)));
    const byTime = [...langs].sort((a, b) => total(a) - total(b)), bySize = [...langs].sort((a, b) => kib(a) - kib(b));
    bars($('[data-chart="build-time"]'), byTime.map((l) => ({ label: name(l), color: color(l), tone: tone(l), value: total(l), text: ms(total(l)) })), total(byTime.at(-1)));
    bars($('[data-chart="build-size"]'), bySize.map((l) => ({ label: name(l), color: color(l), tone: tone(l), value: kib(l), text: size(kib(l)) })), kib(bySize.at(-1)));
    const ratio = total('c') / total('dew'), big = $('[data-fill="build-times"]');
    const verdict = ratio > 1.05 ? 'Faster builds than clang' : ratio < 0.95 ? 'Slower builds than clang' : 'About as fast as clang';
    fill('build-line', `${verdict}. Dewdrop builds every suite in ${ms(total('dew'))}. Clang takes ${ms(total('c'))}.`);
    fill('build-kujo', m.langs.includes('kujo') ? ' Kujo is left out of both charts: it runs from source, so there is nothing to build.' : '');
    reveal(big, () => countUp(big, ratio >= 1 ? ratio : 1 / ratio, (x) => `${x >= 10 ? Math.round(x) : x.toFixed(1)}×`));
  }

  // Everyday tools ------------------------------------------------------------

  function tools() {
    const cli = BENCH.cli, rivals = [[0, 'The usual tool']];
    cli.tools.forEach((t, k) => { if (k && cli.workloads.some((w) => w.ms[k] != null)) rivals.push([k, t.replace(/ \(.*\)$/, '')]); });
    seg('rival', rivals, tools);
    const list = $('.split');
    list.replaceChildren(
      el('li', { class: 'head', 'aria-hidden': 'true' }, el('span', {}, 'Job'),
        ticks([[0, '32× faster'], [0.5, 'same', true], [1, '32× slower']]), el('span', {}, 'Dewdrop')),
      ...cli.workloads.map((w, k) => {
        const dew = w.ms[0], other = state.rival === 0 ? w.rival.ms : w.ms[state.rival];
        const who = state.rival === 0 ? w.rival.tool : rivals.find(([i]) => i === state.rival)[1];
        const job = el('span', { class: 'name' }, w.lane, ' ', el('small', {}, w.workload));
        if (dew == null || other == null) return el('li', {}, job, el('span', { class: 'track' }), el('span', { class: 'val' }, el('small', {}, 'not measured')));
        const r = dew / other;
        return el('li', {}, job,
          el('span', { class: 'track', role: 'img', 'aria-label': `Dewdrop ${faster(r)} than ${who}` },
            el('i', { class: r < 1 ? 'fast' : 'slow', style: { '--w': String(Math.min(1, Math.abs(Math.log2(r)) / 5)), '--d': `${Math.min(k * 45, 900)}ms` } })),
          el('span', { class: 'val' }, faster(r), el('small', {}, `${ms(dew)} vs ${ms(other)} ${who}`)));
      }));
    reveal(list);
    const small = cli.workloads.filter((w) => w.mib[0] != null && w.mib[0] < 1).length;
    const bt = cli.build.map((b) => b.ms), bs = cli.build.map((b) => b.kib);
    fill('cli-note', `Measured on the PC, ${cli.runs} runs each. Every Dewdrop tool builds in ${ms(Math.min(...bt))} to ${ms(Math.max(...bt))} and is ${size(Math.min(...bs))} to ${size(Math.max(...bs))}, with nothing else to install. ${small} of ${cli.workloads.length} jobs ran in under 1 MiB of memory.`);
  }

  // Linking -------------------------------------------------------------------

  function links() {
    const L = BENCH.linker, METRIC = { ms: ['Time', ms], mib: ['Memory', (x) => `${sig(x)} MiB`], outKib: ['Output size', size] };
    seg('link', Object.entries(METRIC).map(([k, [label]]) => [k, label]), links);
    const names = state.link === 'ms' ? L.linkers : L.memLinkers, fmt = METRIC[state.link][1];
    const shade = ['#55b3ff', '#7f9fb4', '#9db7c8', '#6b8ca3', '#8aa8bd', '#5d7a8f'];
    $('[data-chart="links"]').replaceChildren(...L.workloads.map((w) => {
      const vals = w[state.link], chart = el('div', { class: 'chart' });
      bars(chart, names.map((n, k) => ({ label: n, color: shade[k], tone: k === 0 ? 'us' : '', value: vals[k], text: vals[k] == null ? '—' : fmt(vals[k]) })).filter((r) => r.value != null), Math.max(...vals.filter((v) => v != null)));
      return el('div', { class: 'card' }, el('h3', {}, w.workload), el('p', {}, `${w.tier}: ${w.objects} objects, ${w.input} in`), chart);
    }));
    const vsMold = (scope) => L.geomean.find((g) => g.scope === scope)?.ratio[0];
    const small = vsMold('Small'), big = vsMold('Medium & Large');
    if (small && big) fill('link-line', `dewlink is Dewdrop's own linker. On small programs it is ${faster(small)} than mold. On medium and large ones it is ${faster(big)}.`);
  }

  // Proofs --------------------------------------------------------------------

  function proofs() {
    const f = BENCH.formal.find((x) => x.machine === state.machine) ?? BENCH.formal[0];
    const here = f.machine === state.machine;
    const geo = [{ verifier: f.verifiers[0], ratio: 1 }, ...f.geomean].sort((a, b) => a.ratio - b.ratio);
    const top = Math.max(...geo.map((g) => g.ratio));
    bars($('[data-chart="proof-geo"]'), geo.map((g) => {
      const k = f.verifiers.indexOf(g.verifier);
      return { label: g.verifier, color: proverColor(g.verifier, k), tone: proverTone(g.verifier, k), value: g.ratio, text: times(g.ratio) };
    }), top, (v) => (Math.log10(v) + 0.25) / (Math.log10(top) + 0.25));

    const lean = f.geomean.find((g) => g.verifier === 'Lean 4') ?? [...f.geomean].filter((g) => !g.verifier.startsWith('Dewdrop')).sort((a, b) => b.ratio - a.ratio)[0];
    const big = $('[data-fill="proof-times"]');
    fill('proof-line', `${lean.verifier} takes ${lean.ratio >= 10 ? Math.round(lean.ratio) : sig(lean.ratio)} times as long as Dew to check the same proofs.`);
    reveal(big, () => countUp(big, lean.ratio, (x) => `${x >= 10 ? Math.round(x) : x.toFixed(1)}×`));
    const where = BENCH.machines.find((m) => m.id === f.machine).name;
    fill('proof-note', `${here ? '' : `Proofs were not timed on the ${machine().name.toLowerCase()}, so these are from the ${where}. `}Measured on the ${where}, ${f.runs} runs each, counting only the proofs both could check: ${f.geomean.map((g) => `${g.verifier} ${g.compared}`).join(', ')}.`);

    // Every proof, on a log scale from 1 ms to 20 s.
    if (![...state.provers].some((v) => f.verifiers.includes(v))) state.provers = new Set(f.verifiers);
    const items = f.verifiers.map((v, k) => [v, v, proverColor(v, k), proverTone(v, k)]);
    chips($('[data-for="provers"]'), items, state.provers, proofs);
    const SPAN = Math.log10(20000), toMs = (x) => Math.log10(x) / SPAN;
    const shown = f.verifiers.map((v, k) => [v, k]).filter(([v]) => state.provers.has(v));
    const list = $('[data-list="proofs"]');
    list.replaceChildren(
      el('li', { class: 'axis', 'aria-hidden': 'true' }, el('span', {}, 'Proof'),
        ticks([[0, '1 ms'], [toMs(10), '10 ms'], [toMs(100), '100 ms'], [toMs(1000), '1 s'], [toMs(10000), '10 s']]), el('span', { style: { 'text-align': 'right' } }, 'Dewdrop')),
      ...f.cases.map((c, row) => {
        const have = shown.filter(([, k]) => c.ms[k] != null);
        return el('li', {},
          el('span', { class: 'name' }, c.name.replace(/^\d+_/, '').replaceAll('_', ' '), el('small', {}, c.kind)),
          el('span', { class: 'strip', role: 'img', 'aria-label': have.map(([v, k]) => `${v} ${ms(c.ms[k])}`).join(', ') || 'no prover checked this one' },
            have.map(([v, k], j) => dot(toMs(c.ms[k]), proverTone(v, k), proverColor(v, k), j, Math.min(row * 30, 700) + j * 30, `${v}: ${ms(c.ms[k])}, ${c.mib[k]} MiB`))),
          el('span', { class: 'val' }, c.ms[0] != null ? ms(c.ms[0]) : '—', el('small', {}, c.mib[0] != null ? `${c.mib[0]} MiB` : '')));
      }));
    reveal(list);

    const scale = $('.proofs .scale');
    scale.hidden = !f.scale;
    if (f.scale) {
      fill('scale-time', `${sig(f.scale.ms / 1000)} s`);
      fill('scale-line', `to prove all of Dewdrop's own compiler on the ${where}: ${f.scale.files} files, with nothing assumed, in ${sig(f.scale.mib)} MiB of memory.`);
    }
  }

  // Their benchmarks ----------------------------------------------------------

  function theirs() {
    $('[data-chart="theirs"]').replaceChildren(...BENCH.others.map((o) => {
      const wins = o.rows.filter((r) => r.ms[0] != null && r.ms[0] === Math.min(...r.ms.filter((x) => x != null))).length;
      const shade = ['#55b3ff', '#7f9fb4', '#9db7c8', '#6b8ca3'];
      return el('div', { class: 'pair-block' },
        el('h3', { style: { 'margin-top': '56px' } }, o.title),
        el('p', { class: 'note', style: { 'margin-top': '12px' } }, `Dewdrop was the fastest on ${wins} of ${o.rows.length}. Measured on the PC.`),
        el('div', { class: 'groups' }, o.rows.map((r) => {
          const chart = el('div', { class: 'chart' });
          bars(chart, o.runners.map((n, k) => ({ label: n, color: shade[k], tone: k === 0 ? 'us' : '', value: r.ms[k], text: r.ms[k] == null ? '—' : ms(r.ms[k]) })).filter((x) => x.value != null), Math.max(...r.ms.filter((x) => x != null)));
          return el('div', { class: 'card' }, el('h3', {}, r.name), chart);
        })));
    }));
  }

  function sources() {
    const link = (src) => el('a', { href: GITHUB + src }, el('code', {}, src));
    fill('sources', '');
    $('[data-fill="sources"]').append(
      ...BENCH.machines.map((m) => el('li', {}, `${m.name}: ${m.cpu}. `, link(m.source))),
      el('li', {}, 'Everyday tools: ', link(BENCH.cli.source)),
      el('li', {}, 'Linking: ', link(BENCH.linker.source)),
      ...BENCH.formal.map((f) => el('li', {}, `Proofs, ${BENCH.machines.find((m) => m.id === f.machine).name}: `, link(f.source))),
      ...BENCH.others.map((o) => el('li', {}, `${o.title}: `, link(o.source))));
  }

  // Put it together -----------------------------------------------------------

  function pickMachine() {
    const m = machine();
    $('.machine .cpu').textContent = `${m.kind}. ${m.cpu}`;
    fill('cases', String(m.scopes[state.scope].cases));
    fill('suites', String(m.suites.length));
    const url = new URL(location.href);
    if (m.id === 'pc') url.searchParams.delete('on'); else url.searchParams.set('on', m.id);
    history.replaceState(null, '', url);
    setupRace();
    score();
    langChips();
    every();
    suites();
    builds();
    proofs();
  }

  seg('machine', BENCH.machines.map((m) => [m.id, m.name]), pickMachine);
  seg('scope', SCOPES.map((label, k) => [k, label]), () => { fill('cases', String(machine().scopes[state.scope].cases)); setupRace(); });
  seg('variant', [['both', 'Both'], ['idiomatic', 'Plain code'], ['optimized', 'Tuned code']], every);
  $('.every select').addEventListener('change', (e) => { state.suite = Number(e.target.value); every(); });
  $('.replay').addEventListener('click', () => { setupRace(); startRace(); });
  new IntersectionObserver(([e]) => {
    race.seen = e.isIntersecting;
    if (race.seen && !race.started) startRace();
  }, { threshold: 0.3 }).observe($('.window'));
  addEventListener('resize', () => { measure(); drawRace(); });

  pickMachine();
  tools();
  links();
  theirs();
  sources();
})();
