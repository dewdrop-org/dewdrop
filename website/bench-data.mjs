#!/usr/bin/env node
// Turn every benchmarks/**/RESULTS*.md into public/js/bench-data.js, for benchmarks.html.
// build.mjs runs this first, so the page always shows the numbers from this commit.
// Run it alone with: node bench-data.mjs
//
// A table that is missing or changes shape stops the build with a message, rather than
// quietly drawing an empty or wrong chart.

import fs from 'node:fs';
import path from 'node:path';

const here = import.meta.dirname, bench = path.join(here, '..', 'benchmarks');
const out = path.join(here, 'public', 'js', 'bench-data.js');

const fail = (file, why) => { throw new Error(`bench-data: ${path.relative(bench, file)}: ${why}`); };
const read = (...p) => fs.readFileSync(path.join(bench, ...p), 'utf8').replaceAll('\r\n', '\n');

// Four significant figures is more than any chart can show.
const round = (x) => (x == null || !Number.isFinite(x) ? null : Number(x.toPrecision(4)));
const plain = (cell) => cell.replace(/\*\*|`/g, '').trim();
const cells = (line) => line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim());

// The first table under the heading that matches `title`: its header cells and body rows.
function table(file, text, title) {
  const lines = text.split('\n');
  const at = lines.findIndex((l) => /^#+ /.test(l) && title.test(l));
  if (at < 0) fail(file, `no heading matching ${title}`);
  let i = at + 1;
  while (i < lines.length && !lines[i].startsWith('|')) {
    if (/^#+ /.test(lines[i])) fail(file, `no table under "${lines[at]}"`);
    i++;
  }
  const head = cells(lines[i]).map(plain), rows = [];
  for (i += 2; i < lines.length && lines[i].startsWith('|'); i++) rows.push(cells(lines[i]));
  if (!rows.length) fail(file, `empty table under "${lines[at]}"`);
  return { head, rows };
}

const UNITS = { ns: 1, us: 1e3, 'µs': 1e3, ms: 1e6, s: 1e9 };
function nanoseconds(cell) {
  const m = plain(cell).match(/^([\d.,]+)\s*(ns|us|µs|ms|s)\b/);
  return m ? round(Number(m[1].replaceAll(',', '')) * UNITS[m[2]]) : null;
}
const milliseconds = (cell) => { const ns = nanoseconds(cell); return ns == null ? null : round(ns / 1e6); };
function number(cell) {
  const m = plain(cell).match(/^([\d.,]+)/);
  return m ? round(Number(m[1].replaceAll(',', ''))) : null;
}
function mebibytes(cell) {
  const m = plain(cell).match(/([\d.,]+)\s*(KiB|MiB|GiB)/);
  if (!m) return null;
  return round(Number(m[1].replaceAll(',', '')) * { KiB: 1 / 1024, MiB: 1, GiB: 1024 }[m[2]]);
}
const kibibytes = (cell) => { const mib = mebibytes(cell); return mib == null ? null : round(mib * 1024); };

// Run time: benchmarks/RESULTS*.md ------------------------------------------

const MACHINES = [
  { id: 'pc', file: 'RESULTS.md', name: 'PC', kind: 'x86-64 Linux laptop' },
  { id: 'mac', file: 'RESULTS_MACOS_AARCH64.md', name: 'Mac', kind: 'Apple M1' },
  { id: 'phone', file: 'RESULTS_AARCH64.md', name: 'Phone', kind: 'Android phone, Arm' },
  { id: 'board', file: 'RESULTS_RISCV64.md', name: 'RISC-V board', kind: 'VisionFive 2, RISC-V' },
];

function machine({ id, file, name, kind }) {
  const where = path.join(bench, file), text = read(file);
  const langs = text.match(/^Languages: ([^.]+)\./m)?.[1].split(',').map((s) => s.trim());
  if (!langs?.includes('c') || !langs.includes('dew')) fail(where, 'no "Languages:" line with c and dew');
  const cpu = plain(text.match(/^- \*\*CPU\*\*: (.+)$/m)?.[1] ?? fail(where, 'no CPU line'));

  // Scope rows, as a ratio to C for each language.
  const summary = table(where, text, /^## Executive Summary/);
  if (summary.head.length !== 2 + langs.length) fail(where, 'summary columns do not match the Languages line');
  const names = Object.fromEntries(langs.map((l, k) => [l, summary.head[2 + k]]));
  const scopes = summary.rows.map((r) => ({
    name: plain(r[0]), cases: number(r[1]),
    ratio: Object.fromEntries(langs.map((l, k) => [l, number(r[2 + k])])),
  }));

  // Dew against each other language: ratio, and how many cases Dew won.
  const versusTable = table(where, text, /^## Dew runtime against each competitor/);
  const others = langs.filter((l) => l !== 'dew');
  if (versusTable.rows.length !== others.length) fail(where, 'competitor rows do not match the Languages line');
  const versus = Object.fromEntries(versusTable.rows.map((r, k) => [others[k], { cases: number(r[1]), ratio: number(r[2]), wins: number(r[3]) }]));

  // Build time and program size for each suite.
  const buildTable = table(where, text, /^## Build Speed/);
  const build = buildTable.rows.map((r) => ({
    suite: plain(r[0]),
    ms: Object.fromEntries(langs.map((l, k) => [l, milliseconds(r[1 + k].split('/')[0])])),
    kib: Object.fromEntries(langs.map((l, k) => [l, kibibytes(r[1 + k].split('/')[1] ?? '')])),
  }));

  // Every case in every suite, as nanoseconds per call in `langs` order.
  const suites = [...text.matchAll(/^## (.+) \(`(\d\d_\w+)`\)$/gm)].map(([, title, suite]) => {
    const t = table(where, text, new RegExp(`\\(\`${suite}\`\\)$`));
    if (t.head[0] !== 'Benchmark' || t.head[1] !== 'Variant') fail(where, `${suite} table has unexpected columns`);
    return {
      id: suite, title,
      cases: t.rows.map((r) => ({ name: plain(r[0]), variant: plain(r[1]), ns: langs.map((l, k) => nanoseconds(r[2 + k])) })),
    };
  });
  if (!suites.length) fail(where, 'no suite tables');
  // The page draws the first three summary rows as the race and the rest as one card per suite.
  if (scopes.length !== 3 + suites.length || suites.some((s, k) => scopes[3 + k].name !== s.title)) fail(where, 'summary rows do not line up with the suite tables');
  const count = suites.reduce((n, s) => n + s.cases.length, 0);
  if (count !== scopes[0].cases) fail(where, `${count} cases in the suite tables, but the summary says ${scopes[0].cases}`);

  return { id, name, kind, source: `benchmarks/${file}`, cpu, langs, names, scopes, versus, build, suites };
}

// Command line tools: benchmarks/cli/RESULTS.md ------------------------------

function cli() {
  const file = path.join('cli', 'RESULTS.md'), where = path.join(bench, file), text = read(file);
  const time = table(where, text, /^# Dewdrop CLI Tools/), rss = table(where, text, /^## Peak RSS/);
  const builds = table(where, text, /^## Dewdrop Build Times/);
  const tools = time.head.slice(3, 8);
  const runs = text.match(/Runs: `(\d+)`/)?.[1];
  const workloads = time.rows.map((r, k) => {
    const mem = rss.rows[k];
    if (plain(mem[1]) !== plain(r[1])) fail(where, 'time and memory tables list different workloads');
    return {
      lane: plain(r[0]), workload: plain(r[1]),
      rival: { tool: r[2].match(/\(([^)]*)\)/)?.[1].replace('—', '') || null, ms: milliseconds(r[2]), mib: mebibytes(mem[2]) },
      ms: tools.map((_, j) => milliseconds(r[3 + j])),
      mib: tools.map((_, j) => mebibytes(mem[3 + j])),
    };
  });
  const build = builds.rows.map((r) => ({ lane: plain(r[0]), binary: plain(r[1]), ms: milliseconds(r[2]), kib: kibibytes(r[3]) }));
  return { source: `benchmarks/${file}`, runs: Number(runs), tools, workloads, build };
}

// Linkers: benchmarks/linker/RESULTS.md --------------------------------------

function linker() {
  const file = path.join('linker', 'RESULTS.md'), where = path.join(bench, file), text = read(file);
  const geo = table(where, text, /^## Geometric Mean Ratio/), wall = table(where, text, /^## Wall Time by Workload/);
  const mem = table(where, text, /^## Peak RSS/);
  const linkers = wall.head.slice(4, 10);
  const workloads = wall.rows.map((r) => {
    const m = mem.rows.find((x) => plain(x[0]) === plain(r[1])) ?? fail(where, `no memory row for ${plain(r[1])}`);
    return {
      tier: plain(r[0]), workload: plain(r[1]), objects: number(r[2]), input: plain(r[3]),
      ms: linkers.map((_, j) => milliseconds(r[4 + j])),
      // Memory and output size are measured for dewlink, mold, ld.lld and ld.bfd only.
      mib: m.slice(1).map((c) => mebibytes(c.split('/')[0])),
      outKib: m.slice(1).map((c) => kibibytes(c.split('/')[1] ?? '')),
    };
  });
  return {
    source: `benchmarks/${file}`, linkers, memLinkers: mem.head.slice(1).map((h) => h.replace(/ RSS \/ Out$/, '')),
    geomean: geo.rows.map((r) => ({ scope: plain(r[0]), vs: geo.head.slice(1).map((h) => h.replace(/^vs /, '')), ratio: r.slice(1).map(number) })),
    workloads,
  };
}

// Proofs: benchmarks/formal/RESULTS*.md --------------------------------------

function formal(id, name) {
  const file = path.join('formal', name), where = path.join(bench, file), text = read(file);
  const lat = table(where, text, /^## Verification Latency/), geo = table(where, text, /^## Geometric-Mean Ratio/);
  const verifiers = lat.head.slice(2);
  const cases = lat.rows.map((r) => ({
    name: plain(r[0]), kind: plain(r[1]),
    ms: verifiers.map((_, j) => milliseconds(r[2 + j])),
    mib: verifiers.map((_, j) => mebibytes(r[2 + j].replace(/^[^(]*/, ''))),
  }));
  const geomean = geo.rows.map((r) => ({ verifier: plain(r[0]), ratio: number(r[1]), compared: plain(r[2]) }));
  const scaleLine = text.match(/^## Scale Benchmark: Full `self_host\/` Compiler \((\d+) files[\s\S]*?\*\*([\d.]+) ms\*\* median[\s\S]*?peak RSS \*\*([\d.]+) MiB\*\*/m);
  const scale = scaleLine ? { files: Number(scaleLine[1]), ms: round(Number(scaleLine[2])), mib: round(Number(scaleLine[3])) } : null;
  const runs = Number(text.match(/`(\d+)` runs/)?.[1]);
  return { machine: id, source: `benchmarks/${file}`, runs, verifiers, cases, geomean, scale };
}

// Other projects' own suites: Kujo and Pace ----------------------------------

function workloads(dir, title) {
  const file = path.join(dir, 'RESULTS.md'), where = path.join(bench, file), text = read(file);
  const wall = table(where, text, /^## Median Wall Time/);
  const runners = wall.head.slice(1).filter((h) => !/ \/ /.test(h));
  const rows = wall.rows.filter((r) => !r[0].startsWith('**')).map((r) => {
    const label = plain(r[0]), id = label.match(/^(\S+)/)[1], what = label.match(/\((.*)\)$/)?.[1];
    return { name: what ?? id, ms: runners.map((_, j) => milliseconds(r[1 + j])) };
  });
  return { source: `benchmarks/${file}`, title, runners: runners.map((h) => h.replace(/ \(.*\)$/, '')), rows };
}

// Put it together ------------------------------------------------------------

// benchmarks/meta.json is left out on purpose: it is kept by hand and nothing re-measures it.
export function benchData() {
  return {
    machines: MACHINES.map(machine),
    cli: cli(),
    linker: linker(),
    formal: [formal('pc', 'RESULTS.md'), formal('mac', 'RESULTS_MACOS_AARCH64.md'), formal('board', 'RESULTS_RISCV64.md')],
    others: [workloads('kujo_workloads', "Kujo's own 8 workloads"), workloads('pace_workloads', "Pace's own 12 programs")],
  };
}

export function writeBenchData() {
  const text = '// Every benchmark result, for benchmarks.html. Made by bench-data.mjs from benchmarks/**/RESULTS*.md.\n'
    + '// Do not edit by hand: change the results, then run `node bench-data.mjs` (npm run build does it too).\n\n'
    + `const BENCH = ${JSON.stringify(benchData())};\n`;
  const old = fs.existsSync(out) ? fs.readFileSync(out, 'utf8') : '';
  if (old !== text) fs.writeFileSync(out, text);
  return { bytes: text.length, changed: old !== text };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const { bytes, changed } = writeBenchData();
  console.log(`${changed ? 'Wrote' : 'Unchanged:'} public/js/bench-data.js, ${(bytes / 1024).toFixed(0)} KiB`);
}
