// Laid out like the AssemblyScript editor: a tab for each file, then module.wat and Run.
// Files rebuild as you type, so the last two tabs are always up to date.

const EXAMPLES = {
  six: {
    'main.dew': 'pub fn main() -> I32 {\n    write("Six languages say ")\n    log_i64(from_c(7))\n    0\n}\n',
    'one.c': 'long long from_c(long long n) {\n    return from_zig(n + 7);\n}\n',
    'two.zig': 'extern "c" fn from_rust(n: i64) i64;\n\nexport fn from_zig(n: i64) i64 {\n    return from_rust(n + 7);\n}\n',
    'three.rs': '#[no_mangle]\npub extern "C" fn from_rust(n: i64) -> i64 {\n    from_k1(n + 7)\n}\n',
    'four.k1': '@export("from_k1")\nfn from_k1(n: i64): i64 {\n  from_lean(n + 7)\n}\n',
    'five.lean': 'def from_lean (n : Int64) : Int64 :=\n  n + 7\n',
  },
  proof: {
    'main.dew': `fn clamp(x: U32, lo: U32, hi: U32) -> U32 {
    requires lo <= hi
    returns(r => r >= lo && r <= hi)
    if x < lo { return lo }
    if x > hi { return hi }    // delete this line
    x
}

pub fn main() -> I32 {
    log_u32(clamp(100, 1, 42))
    0
}
`,
  },
};

(() => {
  const WAIT = 250, RUN_LIMIT = 3000, BUILD_LIMIT = 20000;
  const ICONS = { rust: 'RS', zig: 'ZG', c: 'C', lean: 'LN', k1: 'K1', dew: 'DW', text: '?' };
  const $ = (selector) => document.querySelector(selector);
  const tabs = $('.tabs'), panes = $('main'), run = $('#run'), wat = $('#wat'), options = $('#options'), examples = $('#examples');
  const online = location.protocol !== 'file:';
  let open = [];   // the files, in tab order: { name, tab, pane, area }

  const numbers = (text) => Array.from(text.matchAll(/\n|$/g), (_, n) => n + 1).join('\n');

  // The compiler ---------------------------------------------------------

  let worker, compiler, busy = false, stale = false, timer, limit, command = '';

  const start = () => {
    worker = new Worker('js/engine.js');
    worker.onmessage = ({ data }) => {
      if (data.type === 'ready') { compiler = data.module; if (busy) allow(BUILD_LIMIT); }
      if (data.type === 'built') allow(RUN_LIMIT);
      if (data.type === 'done') finish(data);
    };
    worker.onerror = () => finish({ broken: true, text: 'The compiler stopped. Reload the page to try again.' });
    worker.postMessage({ type: 'load', module: compiler });
  };

  // A loop that never ends would hang the worker, so it gets replaced.
  const allow = (ms) => {
    clearTimeout(limit);
    limit = setTimeout(() => {
      worker.terminate();
      start();
      finish({ text: '', trap: `still going after ${ms / 1000} seconds` });
    }, ms);
  };

  const files = () => Object.fromEntries(open.map(({ name, area }) => [name, area.value]));

  const hasProof = () => open.some(({ name, area: { value } }) => (
    (name.endsWith('.dew') && /^\s*(requires|returns\s*\(|invariant|prove|proof|lemma|theorem)\b/m.test(value))
    || (name.endsWith('.lean') && /^\s*(theorem|lemma|example)\b/m.test(value))
    || (name.endsWith('.c') && value.includes('__CPROVER_'))
  ));

  const flags = () => {
    const { proofs } = Object.fromEntries(new FormData(options));
    return [
      '--opt=release',   // debug builds of C with structs or arrays are not valid Wasm yet
      ...(proofs === 'strict' ? ['--prove-strict'] : proofs === 'check' && hasProof() ? ['--prove'] : []),
    ];
  };

  const build = () => {
    clearTimeout(timer);
    if (!online) return;
    if (busy) { stale = true; return; }
    busy = true;
    const args = flags();
    command = ['dew run', ...args, ...open.map(({ name }) => name)].join(' ');
    if (compiler) allow(BUILD_LIMIT);
    worker.postMessage({ type: 'run', files: files(), args, wat: !wat.hidden });
  };

  const change = () => { clearTimeout(timer); timer = setTimeout(build, WAIT); };

  const finish = ({ ran, code, text, trap, built, problems = [], broken, wat: module }) => {
    clearTimeout(limit);
    busy = false;
    if (stale) { stale = false; build(); return; }

    const bad = !ran || Boolean(trap);
    let say = text.replace(/^dewdrop: /gm, '').trimEnd();
    if (trap) say += `${say && '\n'}${trap[0].toUpperCase()}${trap.slice(1)}`;
    if (!say && problems.length) say = problems.map((p) => `${p.file}:${p.line + 1}: ${p.message}`).join('\n');
    if (!say && open.some(({ area }) => area.value.includes('std.debug.print'))) say = 'Zig\'s std.debug.print does not show here yet.';

    const proved = /--prove/.test(command) ? 'Proved and built' : 'Built';
    run.querySelector('.command span').textContent = command;
    run.querySelector('.status').textContent = bad
      ? (broken ? '' : trap ? 'Stopped' : code === 4 ? 'Not proved' : 'Did not build')
      : `${proved} in ${Math.max(1, Math.round(built))} ms`;
    run.querySelector('.said').textContent = say || String(code);
    run.classList.toggle('failed', bad);

    if (!wat.hidden) {
      const listing = `;; ${command}\n${module ?? say.replace(/^/gm, ';; ')}`.trimEnd();
      wat.querySelector('.lines').textContent = numbers(listing);
      wat.querySelector('.listing').replaceChildren(...paint(listing, 'wat'));
    }
    for (const file of open) {
      const at = bad ? problems.find((p) => p.file === file.name) : undefined;
      file.pane.querySelector('.bad').hidden = !at;
      file.tab.classList.toggle('failed', Boolean(at));
      if (at) file.pane.style.setProperty('--line', at.line);
    }
  };

  // Tabs -----------------------------------------------------------------

  const show = (tab) => {
    for (const other of tabs.querySelectorAll('.tab')) {
      const on = other === tab;
      other.setAttribute('aria-selected', on);
      other.tabIndex = on ? 0 : -1;
      document.getElementById(other.getAttribute('aria-controls')).hidden = !on;
    }
    tab.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (tab.id === 'tab-wat') build();
  };

  tabs.addEventListener('click', ({ target }) => {
    const tab = target.closest('.tab');
    if (tab && !target.closest('.close, input')) show(tab);
  });

  tabs.addEventListener('keydown', (e) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!step || e.target.matches('input')) return;
    const all = [...tabs.querySelectorAll('.tab')], next = all.at((all.indexOf(e.target) + step) % all.length);
    show(next);
    next.focus();
  });

  addEventListener('keydown', (e) => {
    if (e.key !== 'Enter' || !(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    show($('#tab-run'));
  });

  // Files ----------------------------------------------------------------

  let count = 0;

  const add = (name, code) => {
    const id = `file-${count += 1}`;
    const pane = $('#file').content.firstElementChild.cloneNode(true), area = pane.querySelector('textarea');
    const tab = document.createElement('div'), icon = document.createElement('i'), label = document.createElement('span'), close = document.createElement('button');
    const file = { name, tab, pane, area };

    const draw = () => {
      tab.dataset.lang = pane.dataset.lang = langOf(file.name);
      icon.textContent = ICONS[tab.dataset.lang];
      label.textContent = file.name;
      close.setAttribute('aria-label', `Remove ${file.name}`);
      area.setAttribute('aria-label', `Code in ${file.name}`);
      pane.querySelector('.lines').textContent = numbers(area.value);
      pane.querySelector('.sheet pre').replaceChildren(...paint(area.value, tab.dataset.lang), '\n');
    };

    const rename = () => {
      const box = Object.assign(document.createElement('input'), { value: file.name, spellcheck: false, ariaLabel: 'File name' });
      let settled = false;
      const settle = (keep) => {
        if (settled) return;
        settled = true;
        const typed = box.value.trim();
        if (keep && typed && !open.some((other) => other !== file && other.name === typed)) file.name = typed;
        box.replaceWith(label);
        draw();
        change();
      };
      box.size = Math.max(8, file.name.length);
      label.replaceWith(box);
      box.addEventListener('blur', () => settle(true));
      box.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') { settle(true); area.focus(); }
        if (e.key === 'Escape') { settle(false); tab.focus(); }
        e.stopPropagation();
      });
      box.focus();
      box.select();
    };

    Object.assign(pane, { id });
    pane.setAttribute('aria-labelledby', `tab-${id}`);
    Object.assign(tab, { id: `tab-${id}`, className: 'tab', title: 'Double-click to rename' });
    tab.setAttribute('role', 'tab');
    tab.setAttribute('aria-controls', id);
    Object.assign(icon, { className: 'icon' });
    Object.assign(close, { className: 'close', type: 'button', textContent: '×', tabIndex: -1 });
    tab.append(icon, label, close);
    tab.addEventListener('dblclick', rename);
    tab.addEventListener('keydown', (e) => {
      if (e.target !== tab) return;
      if (e.key === 'F2') rename();
      if (e.key === 'Delete') close.click();
      if (e.key === 'Enter') area.focus();
    });
    close.addEventListener('click', () => {
      if (open.length === 1) return;
      const at = open.indexOf(file), active = tab.getAttribute('aria-selected') === 'true';
      open.splice(at, 1);
      tab.remove();
      pane.remove();
      if (active) show(open[Math.max(0, at - 1)].tab);
      change();
    });

    area.value = code;
    area.addEventListener('input', () => { draw(); change(); });
    area.addEventListener('keydown', (e) => {
      if (e.key !== 'Tab' || e.shiftKey) return;   // Shift+Tab still leaves the editor
      e.preventDefault();
      document.execCommand('insertText', false, '    ');
    });
    draw();
    $('.files-open').append(tab);
    panes.append(pane);
    open.push(file);
    return { ...file, rename };
  };

  const load = (all) => {
    for (const { tab, pane } of open) { tab.remove(); pane.remove(); }
    open = [];
    for (const [name, code] of Object.entries(all)) add(name, code);
    show(open[0].tab);
    build();
  };

  $('.add').addEventListener('click', () => {
    let n = 1;
    while (`file${n}.dew` in files()) n += 1;
    const { tab, rename } = add(`file${n}.dew`, '');
    show(tab);
    rename();
  });

  // Examples, options and sharing ----------------------------------------

  const picked = { main: 2, lib: 1 };
  const selects = examples.querySelectorAll('select');

  const fill = () => selects.forEach((select) => {
    const { side } = select.dataset, can = new Set([picked[side], ...choices(picked, side)]);
    select.replaceChildren(...LANGS.map(({ name }, n) => Object.assign(new Option(name, n, false, n === picked[side]), { hidden: !can.has(n), disabled: !can.has(n) })));
  });

  const loadPair = () => {
    const main = LANGS[picked.main], lib = LANGS[picked.lib];
    fill();
    load({ [`main.${main.ext}`]: `${main.main}\n`, [`area.${lib.ext}`]: `${lib.lib}\n` });
  };

  const forget = () => history.replaceState(null, '', location.pathname);

  examples.addEventListener('change', ({ target }) => { picked[target.dataset.side] = Number(target.value); forget(); loadPair(); });
  examples.addEventListener('click', ({ target }) => {
    if (!EXAMPLES[target.value]) return;
    forget();
    load(EXAMPLES[target.value]);
    examples.hidePopover();
  });
  options.addEventListener('change', build);

  $('.share').addEventListener('click', async ({ target }) => {
    history.replaceState(null, '', `${location.pathname}#${await pack(files())}&${new URLSearchParams(new FormData(options))}`);
    const copied = await navigator.clipboard.writeText(location.href).then(() => true, () => false);
    target.textContent = copied ? 'Copied' : 'Copy the address';
    setTimeout(() => { target.textContent = 'Share'; }, 2000);
  });

  const fromLink = async () => {
    const [code, ...rest] = location.hash.slice(1).split('&');
    for (const [name, value] of new URLSearchParams(rest.join('&'))) if (options.elements[name]) options.elements[name].value = value;
    if (!code) loadPair();
    else if (EXAMPLES[code]) load(EXAMPLES[code]);
    else await unpack(code).then(load, loadPair);
    if (new URLSearchParams(location.search).has('run')) show($('#tab-run'));
  };

  fill();
  addEventListener('hashchange', fromLink);
  if (online) start();
  else run.querySelector('.said').textContent = 'The compiler needs a web server. In this folder, run\n  python3 -m http.server\nthen open http://localhost:8000/playground.html';
  fromLink();
})();
