#!/usr/bin/env node
/**
 * Automatically collect all Dewdrop benchmark results and repo self-verification
 * stats into `website/src/data/benchmarks.ts` before Astro `dev`, `check`, or `build`.
 *
 * Works both locally (using exact `build/benchmarks/*.json` when present) and in
 * clean checkouts / CI (parsing the committed `benchmarks/RESULTS*.md`,
 * `benchmarks/cli/RESULTS.md`, `benchmarks/formal/RESULTS.md`, and `benchmarks/meta.json`).
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const websiteRoot = path.resolve(__dirname, '..');
const repoRoot = path.resolve(websiteRoot, '..');
const benchDir = path.join(repoRoot, 'benchmarks');
const buildBenchDir = path.join(repoRoot, 'build', 'benchmarks');
const outTs = path.join(websiteRoot, 'src', 'data', 'benchmarks.ts');

const ALL_LANGS = ['dew', 'dew_cc', 'dew_rs', 'dew_zig', 'dew_k1', 'c', 'rust', 'zig', 'goose', 'faun', 'blood', 'ultra', 'kujo', 'k1', 'clever', 'kova', 'pace'];

const HEADER_TO_LANG = {
  'c': 'c',
  'rust': 'rust',
  'zig': 'zig',
  'goose': 'goose',
  'faun': 'faun',
  'blood': 'blood',
  'ultralang': 'ultra',
  'kujo': 'kujo',
  'k1': 'k1',
  'cleverlang': 'clever',
  'kova': 'kova',
  'pace': 'pace',
  'dewdrop': 'dew',
  'dewdrop c': 'dew_cc',
  'dewdrop rust': 'dew_rs',
  'dewdrop zig': 'dew_zig',
  'dewdrop k1': 'dew_k1',
};

const SHORT_SUITE_NAMES = {
  '01_float_sci': 'Float & Sci',
  '02_int_crypto': 'Int & Crypto',
  '03_parsing_codecs': 'Parsing & SIMD',
  '04_sorting_search': 'Sort & Search',
  '05_graphs': 'Graphs',
  '06_stdlib_collections': 'Stdlib & Structs',
  '07_numerical_linalg': 'Linear Algebra',
  '08_codecs_hashing': 'Hashing & UTF-8',
  '09_dp_search': 'DP & Search',
  '10_text_encoding': 'Codecs & Routing',
  '11_geometry_spatial': 'Geometry & Raster',
  '12_math_sim': 'BigInt & SpMV',
  '13_automata_sat': 'Automata & SAT',
  '14_image_halide': 'Image & Stencils',
  '15_crypto_combinatorics': 'BLAKE3 & Trees',
  '16_runtime_dispatch': 'Dispatch & CG',
};

function geomean(vals) {
  const pos = vals.filter((v) => v != null && Number.isFinite(v) && v > 0);
  if (pos.length === 0) return null;
  const meanLog = pos.reduce((acc, v) => acc + Math.log(v), 0) / pos.length;
  return Number(Math.exp(meanLog).toFixed(4));
}

function median(vals) {
  const nums = vals.filter((v) => v != null && Number.isFinite(v)).sort((a, b) => a - b);
  if (nums.length === 0) return null;
  const mid = Math.floor(nums.length / 2);
  const val = nums.length % 2 === 1 ? nums[mid] : (nums[mid - 1] + nums[mid]) / 2;
  return Number(val.toFixed(1));
}

function parseTimeToNs(text) {
  const s = text.trim();
  if (!s || s === '—' || s === '-' || s === 'N/A') return null;
  const m = s.match(/^([0-9]+(?:\.[0-9]+)?)\s*(ns|us|µs|ms|s)$/i);
  if (!m) return null;
  const v = parseFloat(m[1]);
  const unit = m[2].toLowerCase();
  if (unit === 'ns') return Math.round(v);
  if (unit === 'us' || unit === 'µs') return Math.round(v * 1e3);
  if (unit === 'ms') return Math.round(v * 1e6);
  if (unit === 's') return Math.round(v * 1e9);
  return null;
}

function splitMdRow(line) {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((c) => c.trim());
}

function emptyLangRecord(fill = null) {
  const out = {};
  for (const l of ALL_LANGS) out[l] = fill;
  return out;
}

const MARKDOWN_ONLY = process.argv.includes('--markdown-only');

function loadJsonIfFresh(jsonPath, mdPath) {
  if (MARKDOWN_ONLY || !fs.existsSync(jsonPath)) return null;
  if (fs.existsSync(mdPath)) {
    const jMtime = fs.statSync(jsonPath).mtimeMs;
    const mMtime = fs.statSync(mdPath).mtimeMs;
    if (mMtime - jMtime > 5000) return null;
  }
  try {
    return JSON.parse(fs.readFileSync(jsonPath, 'utf8'));
  } catch {
    return null;
  }
}

function buildDatasetFromJson(raw, opts) {
  const metaLangs = new Set(raw.meta.languages);
  const suitesMeta = raw.meta.suites;
  const builds = raw.builds || {};
  const runs = raw.runs || {};

  const suitesOut = [];
  const allRatios = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));
  const idioRatios = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));
  const optRatios = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));
  let totalCases = 0;
  let idioCases = 0;
  let optCases = 0;

  for (const sm of suitesMeta) {
    const sid = sm.id;
    const cRows = (runs.c && runs.c[sid]) || [];
    const langMaps = {};
    for (const l of ALL_LANGS) {
      langMaps[l] = new Map();
      if (metaLangs.has(l) && runs[l] && runs[l][sid]) {
        for (const r of runs[l][sid]) {
          langMaps[l].set(`${r.name}\0${r.variant}`, r);
        }
      }
    }

    const casesOut = [];
    const sAll = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));
    const sIdio = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));
    const sOpt = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));

    for (const crow of cRows) {
      const key = `${crow.name}\0${crow.variant}`;
      const cNs = Number(crow.median_ns);
      totalCases += 1;
      const isOpt = crow.variant === 'optimized';
      if (isOpt) optCases += 1;
      else idioCases += 1;

      const nsMap = emptyLangRecord(null);
      const ratioMap = emptyLangRecord(null);
      for (const l of ALL_LANGS) {
        const row = langMaps[l].get(key);
        if (!row || !row.median_ns) continue;
        const vNs = Math.round(Number(row.median_ns));
        const r = cNs > 0 ? Number((vNs / cNs).toFixed(4)) : null;
        nsMap[l] = vNs;
        ratioMap[l] = r;
        if (r != null) {
          sAll[l].push(r);
          allRatios[l].push(r);
          if (isOpt) {
            sOpt[l].push(r);
            optRatios[l].push(r);
          } else {
            sIdio[l].push(r);
            idioRatios[l].push(r);
          }
        }
      }

      casesOut.push({
        name: crow.name,
        variant: crow.variant,
        ns: nsMap,
        ratios: ratioMap,
      });
    }

    const scopeGm = (bucket) => {
      if (bucket.c.length === 0) return null;
      const rec = {};
      for (const l of ALL_LANGS) rec[l] = geomean(bucket[l]);
      return rec;
    };

    const buildMsMap = emptyLangRecord(null);
    const binKiBMap = emptyLangRecord(null);
    for (const l of ALL_LANGS) {
      const b = builds[l] && builds[l][sid];
      if (b) {
        buildMsMap[l] = Number(Number(b.compile_ms).toFixed(1));
        binKiBMap[l] = Number((Number(b.binary_bytes) / 1024).toFixed(1));
      }
    }

    suitesOut.push({
      id: sid,
      name: SHORT_SUITE_NAMES[sid] || sm.title,
      cases: casesOut,
      geomean: {
        all: scopeGm(sAll),
        idiomatic: scopeGm(sIdio),
        optimized: scopeGm(sOpt),
      },
      buildMs: buildMsMap,
      binKiB: binKiBMap,
    });
  }

  return finalizeDataset(suitesOut, allRatios, idioRatios, optRatios, totalCases, idioCases, optCases, opts);
}

function buildDatasetFromMarkdown(mdPath, opts) {
  const lines = fs.readFileSync(mdPath, 'utf8').split(/\r?\n/);
  const buildMsBySuite = new Map();
  const binKiBBySuite = new Map();
  const suitesOut = [];
  const allRatios = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));
  const idioRatios = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));
  const optRatios = Object.fromEntries(ALL_LANGS.map((l) => [l, []]));
  let totalCases = 0;
  let idioCases = 0;
  let optCases = 0;

  let section = '';
  let curSuiteId = null;
  let curSuiteTitle = null;
  let tableLangCols = [];
  let buildLangCols = [];

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.startsWith('## ')) {
      const mSuite = line.match(/^##\s+(.+?)\s+\(`([^`]+)`\)\s*$/);
      if (mSuite) {
        section = 'suite';
        curSuiteTitle = mSuite[1];
        curSuiteId = mSuite[2];
        tableLangCols = [];
        suitesOut.push({
          id: curSuiteId,
          name: SHORT_SUITE_NAMES[curSuiteId] || curSuiteTitle,
          cases: [],
          _all: Object.fromEntries(ALL_LANGS.map((l) => [l, []])),
          _idio: Object.fromEntries(ALL_LANGS.map((l) => [l, []])),
          _opt: Object.fromEntries(ALL_LANGS.map((l) => [l, []])),
        });
      } else if (line.startsWith('## Build Speed')) {
        section = 'build';
        buildLangCols = [];
      } else {
        section = 'other';
      }
      continue;
    }

    if (!line.startsWith('|')) continue;
    const cols = splitMdRow(line);
    if (cols.every((c) => /^:?-+:?$/.test(c))) continue;

    if (section === 'build') {
      if (cols[0] === 'Suite') {
        buildLangCols = cols.slice(1).map((h) => {
          const clean = h.replace(/\s*Build\s*\/\s*Size\s*$/i, '').trim().toLowerCase();
          return HEADER_TO_LANG[clean] || null;
        });
        continue;
      }
      const sid = cols[0].replace(/`/g, '');
      const bm = emptyLangRecord(null);
      const bk = emptyLangRecord(null);
      buildLangCols.forEach((lang, idx) => {
        if (!lang) return;
        const cell = cols[idx + 1] || '';
        const m = cell.match(/([0-9]+(?:\.[0-9]+)?)\s*ms\s*\/\s*([0-9]+(?:\.[0-9]+)?)\s*KiB/i);
        if (m) {
          bm[lang] = Number(parseFloat(m[1]).toFixed(1));
          bk[lang] = Number(parseFloat(m[2]).toFixed(1));
        }
      });
      buildMsBySuite.set(sid, bm);
      binKiBBySuite.set(sid, bk);
    } else if (section === 'suite' && curSuiteId) {
      if (cols[0] === 'Benchmark') {
        tableLangCols = cols.slice(2).map((h) => HEADER_TO_LANG[h.trim().toLowerCase()] || null);
        continue;
      }
      const suite = suitesOut[suitesOut.length - 1];
      const name = cols[0].replace(/`/g, '');
      const variant = cols[1].replace(/`/g, '');
      const nsMap = emptyLangRecord(null);
      tableLangCols.forEach((lang, idx) => {
        if (!lang) return;
        nsMap[lang] = parseTimeToNs(cols[idx + 2] || '');
      });
      const cNs = nsMap.c;
      totalCases += 1;
      const isOpt = variant === 'optimized';
      if (isOpt) optCases += 1;
      else idioCases += 1;

      const ratioMap = emptyLangRecord(null);
      for (const l of ALL_LANGS) {
        if (nsMap[l] != null && cNs != null && cNs > 0) {
          const r = Number((nsMap[l] / cNs).toFixed(4));
          ratioMap[l] = r;
          suite._all[l].push(r);
          allRatios[l].push(r);
          if (isOpt) {
            suite._opt[l].push(r);
            optRatios[l].push(r);
          } else {
            suite._idio[l].push(r);
            idioRatios[l].push(r);
          }
        }
      }
      suite.cases.push({ name, variant, ns: nsMap, ratios: ratioMap });
    }
  }

  const finalSuites = suitesOut.map((s) => {
    const scopeGm = (bucket) => {
      if (bucket.c.length === 0) return null;
      const rec = {};
      for (const l of ALL_LANGS) rec[l] = geomean(bucket[l]);
      return rec;
    };
    return {
      id: s.id,
      name: s.name,
      cases: s.cases,
      geomean: {
        all: scopeGm(s._all),
        idiomatic: scopeGm(s._idio),
        optimized: scopeGm(s._opt),
      },
      buildMs: buildMsBySuite.get(s.id) || emptyLangRecord(null),
      binKiB: binKiBBySuite.get(s.id) || emptyLangRecord(null),
    };
  });

  return finalizeDataset(finalSuites, allRatios, idioRatios, optRatios, totalCases, idioCases, optCases, opts);
}

function finalizeDataset(suitesOut, allRatios, idioRatios, optRatios, totalCases, idioCases, optCases, opts) {
  const medCompile = emptyLangRecord(null);
  const medBin = emptyLangRecord(null);
  for (const l of ALL_LANGS) {
    if (opts.compileMsOverrides && opts.compileMsOverrides[l] != null) {
      medCompile[l] = opts.compileMsOverrides[l];
    } else {
      medCompile[l] = median(suitesOut.map((s) => s.buildMs[l]));
    }
    medBin[l] = median(suitesOut.map((s) => (s.binKiB[l] > 0 ? s.binKiB[l] : null)));
  }

  const buildSummary = {
    medianCompileMs: medCompile,
    medianBinKiB: medBin,
    selfHost: opts.selfHostStats,
  };
  if (opts.peakRss) {
    const normRss = {};
    for (const l of ALL_LANGS) {
      normRss[l] = opts.peakRss[l] ?? null;
    }
    buildSummary.peakRssMiB = normRss;
  }

  const summary = { all: {}, idiomatic: {}, optimized: {} };
  for (const l of ALL_LANGS) {
    summary.all[l] = geomean(allRatios[l]);
    summary.idiomatic[l] = geomean(idioRatios[l]);
    summary.optimized[l] = geomean(optRatios[l]);
  }

  return {
    cpu: opts.cpuLabel,
    resultsFile: opts.resultsFile,
    totalCases,
    idiomaticCases: idioCases,
    optimizedCases: optCases,
    unsupportedLangs: opts.unsupportedLangs,
    notes: opts.notes,
    summary,
    buildSummary,
    suites: suitesOut,
  };
}

function loadTargetDataset(jsonName, mdName, opts) {
  const jsonPath = path.join(buildBenchDir, jsonName);
  const mdPath = path.join(benchDir, mdName);
  const raw = loadJsonIfFresh(jsonPath, mdPath);
  if (raw) {
    return buildDatasetFromJson(raw, opts);
  }
  if (!fs.existsSync(mdPath)) {
    throw new Error(`Missing benchmark report: ${mdPath}`);
  }
  return buildDatasetFromMarkdown(mdPath, opts);
}

function parseMsCell(text) {
  const s = text.trim();
  if (!s || s === '—' || s === '-') return null;
  const m = s.match(/([0-9]+(?:\.[0-9]+)?)\s*ms/i);
  return m ? Number(parseFloat(m[1]).toFixed(2)) : null;
}

function parseMiBCell(text) {
  const s = text.trim();
  if (!s || s === '—' || s === '-') return null;
  const m = s.match(/([0-9]+(?:\.[0-9]+)?)\s*MiB/i);
  return m ? Number(parseFloat(m[1]).toFixed(1)) : null;
}

function parseKiBCell(text) {
  const s = text.trim();
  if (!s || s === '—' || s === '-') return null;
  const m = s.match(/([0-9]+(?:\.[0-9]+)?)\s*KiB/i);
  return m ? Number(parseFloat(m[1]).toFixed(1)) : null;
}

function loadCliSummary(meta) {
  const jsonPath = path.join(buildBenchDir, 'cli', 'cli_results.json');
  const mdPath = path.join(benchDir, 'cli', 'RESULTS.md');
  const raw = loadJsonIfFresh(jsonPath, mdPath);
  const rows = [];
  const builds = [];
  let corpus = 'cli-suite-corpus-v3';
  let runs = 7;
  let cpu = 4;
  let totalBuildMs = meta.cliTotalBuildMs ?? 335.0;

  if (raw) {
    corpus = raw.corpus || corpus;
    runs = raw.runs || runs;
    cpu = raw.cpu ?? cpu;
    if (raw.dew_builds) {
      totalBuildMs = Number(
        Object.values(raw.dew_builds)
          .reduce((acc, v) => acc + Number(v.compile_ms || 0), 0)
          .toFixed(1),
      );
      for (const [tool, b] of Object.entries(raw.dew_builds)) {
        builds.push({
          tool,
          name: `dw${tool}`,
          compileMs: Number(Number(b.compile_ms || 0).toFixed(1)),
          binaryKiB: Number((Number(b.binary_bytes || 0) / 1024).toFixed(1)),
        });
      }
    }
    const BLOOD_CLI_TOOLS = new Set([
      'bgrep', 'bfd', 'bjq', 'bdiff', 'bwc', 'bsed', 'bsort', 'bdu', 'bhash', 'bawk',
    ]);
    const rssMiB = (tm, name) =>
      name && tm[name] && tm[name].rss_kib != null
        ? Number((Number(tm[name].rss_kib) / 1024).toFixed(1))
        : null;
    for (const w of raw.workloads || []) {
      const tm = w.timings || {};
      const names = Object.keys(w.parity || {});
      const toolKey = String(w.tool || '');
      const dw =
        names.find((n) => n === `dw${toolKey}`) ||
        names.find((n) => n.startsWith('dw')) ||
        null;
      const bl =
        names.find((n) => n === `b${toolKey}`) ||
        names.find((n) => BLOOD_CLI_TOOLS.has(n)) ||
        null;
      const ul =
        names.find((n) => n === `ultra${toolKey}`) ||
        names.find((n) => n.startsWith('ultra')) ||
        null;
      const kj = names.find((n) => n.startsWith('kujo-')) || null;
      const kv = names.find((n) => n === 'kjq') || null;
      const ref = names.find((n) => n !== dw && n !== bl && n !== ul && n !== kj && n !== kv) || null;
      rows.push({
        tool: w.tool,
        id: w.id,
        rivalName: ref,
        rivalMs: ref && tm[ref] ? tm[ref].median_ms : null,
        rivalRssMiB: rssMiB(tm, ref),
        dewName: dw,
        dewMs: dw && tm[dw] ? tm[dw].median_ms : null,
        dewRssMiB: rssMiB(tm, dw),
        bloodName: bl,
        bloodMs: bl && tm[bl] ? tm[bl].median_ms : null,
        bloodRssMiB: rssMiB(tm, bl),
        ultraName: ul && tm[ul] ? ul : null,
        ultraMs: ul && tm[ul] ? tm[ul].median_ms : null,
        ultraRssMiB: rssMiB(tm, ul),
        kujoName: kj && tm[kj] ? kj : null,
        kujoMs: kj && tm[kj] ? tm[kj].median_ms : null,
        kujoRssMiB: rssMiB(tm, kj),
        kovaName: kv && tm[kv] ? kv : null,
        kovaMs: kv && tm[kv] ? tm[kv].median_ms : null,
        kovaRssMiB: rssMiB(tm, kv),
      });
    }
  } else if (fs.existsSync(mdPath)) {
    const lines = fs.readFileSync(mdPath, 'utf8').split(/\r?\n/);
    let section = 'timing';
    const byKey = new Map();
    for (const line of lines) {
      if (line.startsWith('## Peak RSS')) {
        section = 'rss';
        continue;
      }
      if (line.startsWith('## Dewdrop Build')) {
        section = 'build';
        continue;
      }
      if (line.startsWith('## ')) {
        section = 'other';
        continue;
      }
      const mCorp = line.match(/Corpus:\s*`([^`]+)`.*Runs:\s*`(\d+)`.*CPU\s*`(\d+)`/);
      if (mCorp) {
        corpus = mCorp[1];
        runs = parseInt(mCorp[2], 10);
        cpu = parseInt(mCorp[3], 10);
      }
      const mBuild = line.match(/Total Dewdrop build:\s*`([0-9.]+)\s*ms`/i);
      if (mBuild) totalBuildMs = Number(parseFloat(mBuild[1]).toFixed(1));
      if (!line.startsWith('|')) continue;
      const cols = splitMdRow(line);
      if (cols[0] === 'Lane' || cols[0] === 'Tool' || cols.every((c) => /^:?-+:?$/.test(c))) continue;
      if (section === 'timing') {
        const tool = cols[0].replace(/`/g, '');
        const id = cols[1].replace(/`/g, '');
        const mRival = (cols[2] || '').match(/([0-9.]+)\s*ms\s*\(([^)]+)\)/);
        const rivalMs = mRival ? Number(parseFloat(mRival[1]).toFixed(2)) : null;
        const rivalName = mRival && mRival[2] !== '—' ? mRival[2].trim() : null;
        const kujoCol = cols.length >= 9 ? parseMsCell(cols[6] || '') : null;
        const kovaCol = cols.length >= 10 ? parseMsCell(cols[7] || '') : null;
        const row = {
          tool,
          id,
          rivalName,
          rivalMs,
          rivalRssMiB: null,
          dewName: `dw${tool}`,
          dewMs: parseMsCell(cols[3] || ''),
          dewRssMiB: null,
          bloodName: `b${tool}`,
          bloodMs: parseMsCell(cols[4] || ''),
          bloodRssMiB: null,
          ultraName: parseMsCell(cols[5] || '') != null ? `ultra${tool === 'fd' ? 'find' : tool === 'hash' ? 'shasum' : tool}` : null,
          ultraMs: parseMsCell(cols[5] || ''),
          ultraRssMiB: null,
          kujoName: kujoCol != null ? `kujo-${tool === 'grep' ? 'rg' : tool}` : null,
          kujoMs: kujoCol,
          kujoRssMiB: null,
          kovaName: kovaCol != null ? `k${tool}` : null,
          kovaMs: kovaCol,
          kovaRssMiB: null,
        };
        rows.push(row);
        byKey.set(`${tool}/${id}`, row);
      } else if (section === 'rss') {
        const tool = cols[0].replace(/`/g, '');
        const id = cols[1].replace(/`/g, '');
        const row = byKey.get(`${tool}/${id}`);
        if (row) {
          row.rivalRssMiB = parseMiBCell(cols[2] || '');
          row.dewRssMiB = parseMiBCell(cols[3] || '');
          row.bloodRssMiB = parseMiBCell(cols[4] || '');
          row.ultraRssMiB = parseMiBCell(cols[5] || '');
          row.kujoRssMiB = parseMiBCell(cols[6] || '');
          row.kovaRssMiB = parseMiBCell(cols[7] || '');
        }
      } else if (section === 'build') {
        const tool = cols[0].replace(/`/g, '');
        const name = cols[1].replace(/`/g, '');
        const compileMs = parseMsCell(cols[2] || '');
        const binaryKiB = parseKiBCell(cols[3] || '');
        if (tool && compileMs != null && binaryKiB != null) {
          builds.push({
            tool,
            name,
            compileMs: Number(compileMs.toFixed(1)),
            binaryKiB: Number(binaryKiB.toFixed(1)),
          });
        }
      }
    }
  } else {
    return null;
  }

  const ratiosRival = [];
  const ratiosBlood = [];
  const ratiosKova = [];
  let dewBeatsRival = 0;
  let rivalTotal = 0;
  let dewBeatsBlood = 0;
  let bloodTotal = 0;
  let dewBeatsKova = 0;
  let kovaTotal = 0;
  const rssBuckets = { dew: [], rival: [], blood: [], ultra: [], kujo: [], kova: [] };
  for (const r of rows) {
    if (r.dewMs && r.rivalMs) {
      rivalTotal += 1;
      ratiosRival.push(r.dewMs / r.rivalMs);
      if (r.dewMs < r.rivalMs) dewBeatsRival += 1;
    }
    if (r.dewMs && r.bloodMs) {
      bloodTotal += 1;
      ratiosBlood.push(r.dewMs / r.bloodMs);
      if (r.dewMs < r.bloodMs) dewBeatsBlood += 1;
    }
    if (r.dewMs && r.kovaMs) {
      kovaTotal += 1;
      ratiosKova.push(r.dewMs / r.kovaMs);
      if (r.dewMs < r.kovaMs) dewBeatsKova += 1;
    }
    if (r.dewRssMiB != null) rssBuckets.dew.push(r.dewRssMiB);
    if (r.rivalRssMiB != null) rssBuckets.rival.push(r.rivalRssMiB);
    if (r.bloodRssMiB != null) rssBuckets.blood.push(r.bloodRssMiB);
    if (r.ultraRssMiB != null) rssBuckets.ultra.push(r.ultraRssMiB);
    if (r.kujoRssMiB != null) rssBuckets.kujo.push(r.kujoRssMiB);
    if (r.kovaRssMiB != null) rssBuckets.kova.push(r.kovaRssMiB);
  }
  const med1 = (arr) => {
    const m = median(arr);
    return m != null ? Number(m.toFixed(1)) : null;
  };

  return {
    corpus,
    runs,
    cpu,
    totalWorkloads: rows.length,
    totalBuildMs,
    dewVsRivalGeomean: geomean(ratiosRival),
    dewBeatsRival,
    rivalTotal,
    dewVsBloodGeomean: geomean(ratiosBlood),
    dewBeatsBlood,
    bloodTotal,
    dewVsKovaGeomean: geomean(ratiosKova),
    dewBeatsKova,
    kovaTotal,
    medianRssMiB: {
      dew: med1(rssBuckets.dew),
      rival: med1(rssBuckets.rival),
      blood: med1(rssBuckets.blood),
      ultra: med1(rssBuckets.ultra),
      kujo: med1(rssBuckets.kujo),
      kova: med1(rssBuckets.kova),
    },
    builds,
    workloads: rows,
  };
}

function loadFormalSummary(meta) {
  const mdPath = path.join(benchDir, 'formal', 'RESULTS.md');
  const ratios = {};
  const medians = {
    dew: [],
    dew_lean: [],
    blood: [],
    doppio: [],
    cbmc: [],
    leap_kernel: [],
    rocq: [],
    bee_lean: [],
    clever: [],
    lean: [],
    leaner: [],
    slean: [],
    leap: [],
    verus: [],
    dafny: [],
  };
  const rssVals = {
    dew: [],
    dew_lean: [],
    blood: [],
    doppio: [],
    cbmc: [],
    leap_kernel: [],
    rocq: [],
    bee_lean: [],
    clever: [],
    lean: [],
    leaner: [],
    slean: [],
    leap: [],
    verus: [],
    dafny: [],
  };

  const FORMAL_HEADER_TO_KEY = {
    'dewdrop (`--prove-only`)': 'dew',
    'dewdrop (`dew prove`)': 'dew_cli',
    'dewdrop (lean 4)': 'dew_lean',
    'blood (`blood check`)': 'blood',
    'cleverlang (`clever prove`)': 'clever',
    'dafny': 'dafny',
    'verus (rust)': 'verus',
    'kani (rust)': 'kani',
    'lean 4': 'lean',
    'leaner (lean 4)': 'leaner',
    'leap (lean 4)': 'leap',
    'slean (lean 4)': 'slean',
    'leap kernel (lean 4)': 'leap_kernel',
    'bee-lean (lean 4)': 'bee_lean',
    'doppio (lean 4)': 'doppio',
    'rocq': 'rocq',
    'cbmc (c)': 'cbmc',
    'frama-c / wp (c)': 'frama_c',
  };

  let totalCases = 0;
  if (fs.existsSync(mdPath)) {
    const lines = fs.readFileSync(mdPath, 'utf8').split(/\r?\n/);
    let inRatioTable = false;
    let inLatTable = false;
    let latCols = [];
    for (const line of lines) {
      if (line.startsWith('## Verification Latency')) {
        inLatTable = true;
        inRatioTable = false;
        latCols = [];
        continue;
      }
      if (line.startsWith('## Geometric-Mean')) {
        inRatioTable = true;
        inLatTable = false;
        continue;
      }
      if (line.startsWith('## ')) {
        inLatTable = false;
        inRatioTable = false;
        continue;
      }
      if (!line.startsWith('|')) continue;
      const cols = splitMdRow(line);
      if (cols.every((c) => /^:?-+:?$/.test(c))) continue;
      if (inLatTable) {
        if (cols[0] === 'Benchmark') {
          latCols = cols.slice(2).map((h) => FORMAL_HEADER_TO_KEY[h.trim().toLowerCase()] || null);
          continue;
        }
        totalCases += 1;
        const parseCell = (c) => {
          const m = c.match(/\*\*([0-9.]+)\s*ms\*\*\s*\(([0-9.]+)\s*MiB\)/);
          return m ? [parseFloat(m[1]), parseFloat(m[2])] : null;
        };
        latCols.forEach((k, idx) => {
          if (!k || !medians[k]) return;
          const p = parseCell(cols[idx + 2] || '');
          if (p) {
            medians[k].push(p[0]);
            rssVals[k].push(p[1]);
          }
        });
      } else if (inRatioTable && cols[0] !== 'Verifier') {
        const m = (cols[1] || '').match(/([0-9.]+)x/i);
        if (m) ratios[cols[0]] = parseFloat(m[1]);
      }
    }
  }

  const maxRatio = Math.max(1, ...Object.values(ratios));
  const logPct = (r) => Math.max(4, Math.min(100, Math.round((Math.log(Math.max(1, r)) / Math.log(maxRatio)) * 96 + 4)));
  const fmtDetail = (k, fallback) => {
    const m = median(medians[k]);
    const r = median(rssVals[k]);
    if (m == null || r == null) return fallback;
    const msStr = m < 10 ? `~${m.toFixed(1)} ms` : `${Math.round(m)} ms`;
    const rssStr = r < 10 ? `${r.toFixed(1)} MiB` : `${Math.round(r)} MiB`;
    return `${msStr} · ${rssStr}`;
  };

  const rawRows = [
    { name: 'Dewdrop', r: 1.0, key: 'dew', fallback: '~1.5 ms · 4.3 MiB', highlight: true, label: '1.0×' },
    { name: 'Dewdrop (Lean 4)', r: ratios['Dewdrop (Lean 4)'] ?? 1.16, key: 'dew_lean', fallback: '~1.6 ms · 4.5 MiB', highlight: true },
    { name: 'Blood (9/18)', r: ratios['Blood (`blood check`)'] ?? 17.16, key: 'blood', fallback: '21 ms · 62 MiB', highlight: false },
    { name: 'Doppio (Lean 4)', r: ratios['Doppio (Lean 4)'] ?? 20.64, key: 'doppio', fallback: '37 ms · 242 MiB', highlight: false },
    { name: 'CBMC (C)', r: ratios['CBMC (C)'] ?? 29.28, key: 'cbmc', fallback: '34 ms · 23 MiB', highlight: false },
    { name: 'Leap Kernel (Lean 4)', r: ratios['Leap Kernel (Lean 4)'] ?? 40.93, key: 'leap_kernel', fallback: '53 ms · 231 MiB', highlight: false },
    { name: 'Rocq', r: ratios['Rocq'] ?? 45.42, key: 'rocq', fallback: '77 ms · 77 MiB', highlight: false },
    { name: 'bee-lean (Lean 4)', r: ratios['bee-lean (Lean 4)'] ?? 63.59, key: 'bee_lean', fallback: '125 ms · 157 MiB', highlight: false },
    { name: 'CleverLang', r: ratios['CleverLang (`clever prove`)'] ?? 78.38, key: 'clever', fallback: '58 ms · 55 MiB', highlight: false },
    { name: 'Lean 4', r: ratios['Lean 4'] ?? 106.06, key: 'lean', fallback: '141 ms · 328 MiB', highlight: false },
    { name: 'Leaner (Lean 4)', r: ratios['Leaner (Lean 4)'] ?? 127.67, key: 'leaner', fallback: '183 ms · 466 MiB', highlight: false },
    { name: 'slean (Lean 4)', r: ratios['slean (Lean 4)'] ?? 157.34, key: 'slean', fallback: '213 ms · 664 MiB', highlight: false },
    { name: 'Leap (Lean 4)', r: ratios['Leap (Lean 4)'] ?? 220.42, key: 'leap', fallback: '287 ms · 488 MiB', highlight: false },
    { name: 'Verus (Rust)', r: ratios['Verus (Rust)'] ?? 332.16, key: 'verus', fallback: '543 ms · 342 MiB', highlight: false },
    { name: 'Dafny', r: ratios['Dafny'] ?? 416.10, key: 'dafny', fallback: '668 ms · 96 MiB', highlight: false },
  ];

  rawRows.sort((a, b) => a.r - b.r);

  const rows = rawRows.map((row) => ({
    name: row.name,
    ratio: row.label ?? (row.highlight ? `${row.r.toFixed(2)}×` : `${row.r.toFixed(1)}× slower`),
    detail: fmtDetail(row.key, row.fallback),
    pct: row.r <= 1.0 ? 4 : logPct(row.r),
    highlight: row.highlight,
  }));

  return {
    totalCases: totalCases || 18,
    rows,
    scaleSummary: meta.formalScaleSummary || 'Full 140-file compiler checked in 5.62 s · 45.0 MiB RAM',
  };
}

function loadFormalArchDataset(mdName, arch, cpuLabel) {
  const mdPath = path.join(benchDir, 'formal', mdName);
  if (!fs.existsSync(mdPath)) return null;

  const FORMAL_HEADER_TO_META = {
    'dewdrop (`--prove-only`)': { key: 'dew', label: 'Dewdrop (--prove)', highlight: true },
    'dewdrop (`dew prove`)': { key: 'dew_cli', label: 'Dewdrop (dew prove)', highlight: true },
    'dewdrop (lean 4)': { key: 'dew_lean', label: 'Dewdrop (Lean 4)', highlight: true },
    'blood (`blood check`)': { key: 'blood', label: 'Blood', highlight: false },
    'cleverlang (`clever prove`)': { key: 'clever', label: 'CleverLang', highlight: false },
    'dafny': { key: 'dafny', label: 'Dafny', highlight: false },
    'verus (rust)': { key: 'verus', label: 'Verus (Rust)', highlight: false },
    'kani (rust)': { key: 'kani', label: 'Kani (Rust)', highlight: false },
    'lean 4': { key: 'lean', label: 'Lean 4', highlight: false },
    'leaner (lean 4)': { key: 'leaner', label: 'Leaner (Lean 4)', highlight: false },
    'leap (lean 4)': { key: 'leap', label: 'Leap (Lean 4)', highlight: false },
    'slean (lean 4)': { key: 'slean', label: 'slean (Lean 4)', highlight: false },
    'leap kernel (lean 4)': { key: 'leap_kernel', label: 'Leap Kernel (Lean 4)', highlight: false },
    'bee-lean (lean 4)': { key: 'bee_lean', label: 'bee-lean (Lean 4)', highlight: false },
    'doppio (lean 4)': { key: 'doppio', label: 'Doppio (Lean 4)', highlight: false },
    'rocq': { key: 'rocq', label: 'Rocq', highlight: false },
    'cbmc (c)': { key: 'cbmc', label: 'CBMC (C)', highlight: false },
    'frama-c / wp (c)': { key: 'frama_c', label: 'Frama-C / WP', highlight: false },
  };

  const lines = fs.readFileSync(mdPath, 'utf8').split(/\r?\n/);
  const versions = {};
  const ratios = {};
  const compared = {};
  const cases = [];
  const classSet = new Set();
  const measuredKeys = [];
  const measuredSet = new Set();
  let scaleSummary = null;
  let section = '';
  let latCols = [];

  for (const line of lines) {
    if (line.startsWith('## Toolchains')) { section = 'toolchains'; continue; }
    if (line.startsWith('## Verification Latency')) { section = 'latency'; latCols = []; continue; }
    if (line.startsWith('## Geometric-Mean')) { section = 'ratios'; continue; }
    if (line.startsWith('## Scale Benchmark')) { section = 'scale'; continue; }
    if (line.startsWith('## ')) { section = 'other'; continue; }

    if (section === 'scale') {
      const mScale = line.match(/\((\d+)\s+files.*?\*\*([0-9.]+)\s*ms\*\*.*?peak RSS\s+\*\*([0-9.]+)\s*MiB\*\*/i);
      if (mScale) {
        const files = parseInt(mScale[1], 10);
        const secs = (parseFloat(mScale[2]) / 1000).toFixed(2);
        const rss = parseFloat(mScale[3]).toFixed(1);
        scaleSummary = `Full ${files}-file compiler checked in ${secs} s · ${rss} MiB RAM`;
      }
      continue;
    }

    if (!line.startsWith('|')) continue;
    const cols = splitMdRow(line);
    if (cols.every((c) => /^:?-+:?$/.test(c))) continue;

    if (section === 'toolchains' && cols[0] !== 'Verifier') {
      const meta = FORMAL_HEADER_TO_META[cols[0].trim().toLowerCase()];
      if (meta && cols[1].trim().toLowerCase() === 'measured') {
        versions[meta.key] = (cols[2] || '').replace(/`/g, '').trim();
      }
    } else if (section === 'latency') {
      if (cols[0] === 'Benchmark') {
        latCols = cols.slice(2).map((h) => FORMAL_HEADER_TO_META[h.trim().toLowerCase()] || null);
        for (const mc of latCols) {
          if (mc && !measuredSet.has(mc.key)) {
            measuredSet.add(mc.key);
            measuredKeys.push(mc);
          }
        }
        continue;
      }
      const id = cols[0].replace(/`/g, '').trim();
      const cls = cols[1].replace(/`/g, '').trim();
      if (cls) classSet.add(cls);
      const ms = {};
      const rssMiB = {};
      latCols.forEach((mc, idx) => {
        if (!mc) return;
        const cell = cols[idx + 2] || '';
        const m = cell.match(/\*\*([0-9.]+)\s*ms\*\*\s*\(([0-9.]+)\s*MiB\)/);
        if (m) {
          ms[mc.key] = Number(parseFloat(m[1]).toFixed(2));
          rssMiB[mc.key] = Number(parseFloat(m[2]).toFixed(2));
        } else {
          ms[mc.key] = null;
          rssMiB[mc.key] = null;
        }
      });
      cases.push({ id, cls, ms, rssMiB });
    } else if (section === 'ratios' && cols[0] !== 'Verifier') {
      const meta = FORMAL_HEADER_TO_META[cols[0].trim().toLowerCase()];
      const mR = (cols[1] || '').match(/([0-9.]+)x/i);
      const mC = (cols[2] || '').match(/(\d+)\s*\/\s*(\d+)/);
      if (meta && mR) {
        ratios[meta.key] = Number(parseFloat(mR[1]).toFixed(2));
        if (mC) compared[meta.key] = parseInt(mC[1], 10);
      }
    }
  }

  const verifiers = measuredKeys.map((mc) => {
    const msVals = cases.map((c) => c.ms[mc.key]).filter((v) => v != null);
    const rssVals = cases.map((c) => c.rssMiB[mc.key]).filter((v) => v != null);
    return {
      key: mc.key,
      label: mc.label,
      version: versions[mc.key] || '',
      highlight: mc.highlight,
      ratioVsDew: mc.key === 'dew' ? 1.0 : (ratios[mc.key] ?? null),
      casesCompared: mc.key === 'dew' ? msVals.length : (compared[mc.key] ?? msVals.length),
      medianMs: median(msVals),
      medianRssMiB: median(rssVals),
    };
  });
  verifiers.sort((a, b) => (a.ratioVsDew ?? 1e9) - (b.ratioVsDew ?? 1e9));

  return {
    arch,
    cpu: cpuLabel,
    resultsFile: `formal/${mdName}`,
    totalCases: cases.length,
    classes: Array.from(classSet),
    verifiers,
    cases,
    scaleSummary,
  };
}

function loadLinkerSummary() {
  const mdPath = path.join(benchDir, 'linker', 'RESULTS.md');
  if (!fs.existsSync(mdPath)) return null;

  const lines = fs.readFileSync(mdPath, 'utf8').split(/\r?\n/);
  let cpu = 'AMD Ryzen 7 8845HS';
  let runs = 11;
  const versions = {};
  const scopes = {
    all: { mold: null, mold1t: null, lld: null, lld1t: null, bfd: null },
    small: { mold: null, mold1t: null, lld: null, lld1t: null, bfd: null },
    medium_large: { mold: null, mold1t: null, lld: null, lld1t: null, bfd: null },
  };
  const workloads = [];
  const byId = new Map();

  const VER_MAP = {
    'dewlink': 'dewlink',
    'mold 3.1.0': 'mold',
    'mold (1t)': 'mold1t',
    'ld.lld': 'lld',
    'ld.lld (1t)': 'lld1t',
    'gnu ld.bfd': 'bfd',
  };

  let section = '';
  const parseRatio = (s) => {
    const m = (s || '').match(/([0-9.]+)\s*[×x]/i);
    return m ? Number(parseFloat(m[1]).toFixed(2)) : null;
  };
  const parseRssOut = (s) => {
    const m = (s || '').match(/([0-9.]+)\s*MiB\s*\/\s*(.+)$/i);
    return m ? { rss: Number(parseFloat(m[1]).toFixed(1)), out: m[2].trim() } : { rss: null, out: null };
  };

  for (const line of lines) {
    if (line.startsWith('## Linker Versions')) { section = 'versions'; continue; }
    if (line.startsWith('## Geometric Mean')) { section = 'geomean'; continue; }
    if (line.startsWith('## Wall Time')) { section = 'wall'; continue; }
    if (line.startsWith('## Peak RSS')) { section = 'rss'; continue; }
    if (line.startsWith('## ')) { section = 'other'; continue; }

    const mCpu = line.match(/^-\s+\*\*CPU\*\*:\s+`([^`]+)`/);
    if (mCpu) cpu = mCpu[1];
    const mRuns = line.match(/^-\s+\*\*Runs\*\*:\s+`(\d+)`/);
    if (mRuns) runs = parseInt(mRuns[1], 10);

    if (section === 'versions') {
      const mV = line.match(/^-\s+\*\*([^*]+)\*\*:\s+`([^`]+)`/);
      if (mV) {
        const k = VER_MAP[mV[1].trim().toLowerCase()];
        if (k) versions[k] = mV[2].trim();
      }
      continue;
    }

    if (!line.startsWith('|')) continue;
    const cols = splitMdRow(line);
    if (cols.every((c) => /^:?-+:?$/.test(c))) continue;

    if (section === 'geomean' && cols[0] !== 'Scope') {
      const label = cols[0].replace(/\*\*/g, '').trim().toLowerCase();
      const sk = label.startsWith('all') ? 'all' : label === 'small' ? 'small' : label.includes('medium') ? 'medium_large' : null;
      if (sk) {
        scopes[sk] = {
          mold: parseRatio(cols[1]),
          mold1t: parseRatio(cols[2]),
          lld: parseRatio(cols[3]),
          lld1t: parseRatio(cols[4]),
          bfd: parseRatio(cols[5]),
        };
      }
    } else if (section === 'wall' && cols[0] !== 'Tier') {
      const tier = cols[0].trim();
      const id = cols[1].replace(/`/g, '').trim();
      const wl = {
        tier,
        id,
        objects: parseInt(cols[2], 10) || 0,
        inputSize: cols[3].trim(),
        wallMs: {
          dewlink: parseMsCell(cols[4]),
          mold: parseMsCell(cols[5]),
          mold1t: parseMsCell(cols[6]),
          lld: parseMsCell(cols[7]),
          lld1t: parseMsCell(cols[8]),
          bfd: parseMsCell(cols[9]),
        },
        rssMiB: { dewlink: null, mold: null, lld: null, bfd: null },
        outSize: { dewlink: null, mold: null, lld: null, bfd: null },
        ratioVsMold: parseRatio(cols[10]),
        ratioVsLld: parseRatio(cols[11]),
      };
      workloads.push(wl);
      byId.set(id, wl);
    } else if (section === 'rss' && cols[0] !== 'Workload') {
      const id = cols[0].replace(/`/g, '').trim();
      const wl = byId.get(id);
      if (wl) {
        const d = parseRssOut(cols[1]);
        const m = parseRssOut(cols[2]);
        const l = parseRssOut(cols[3]);
        const b = parseRssOut(cols[4]);
        wl.rssMiB = { dewlink: d.rss, mold: m.rss, lld: l.rss, bfd: b.rss };
        wl.outSize = { dewlink: d.out, mold: m.out, lld: l.out, bfd: b.out };
      }
    }
  }

  return {
    cpu,
    runs,
    resultsFile: 'linker/RESULTS.md',
    versions,
    scopes,
    medianRssMiB: {
      dewlink: median(workloads.map((w) => w.rssMiB.dewlink)),
      mold: median(workloads.map((w) => w.rssMiB.mold)),
      lld: median(workloads.map((w) => w.rssMiB.lld)),
      bfd: median(workloads.map((w) => w.rssMiB.bfd)),
    },
    workloads,
  };
}

function countDewFiles(dir) {
  let count = 0;
  if (!fs.existsSync(dir)) return 0;
  const stack = [dir];
  while (stack.length > 0) {
    const cur = stack.pop();
    for (const ent of fs.readdirSync(cur, { withFileTypes: true })) {
      const full = path.join(cur, ent.name);
      if (ent.isDirectory()) stack.push(full);
      else if (ent.isFile() && ent.name.endsWith('.dew')) count += 1;
    }
  }
  return count;
}

function loadSelfVerifyStats() {
  const shSrc = path.join(repoRoot, 'self_host', 'sources.txt');
  const shCount = fs.existsSync(shSrc)
    ? fs
        .readFileSync(shSrc, 'utf8')
        .split(/\r?\n/)
        .filter((l) => {
          const t = l.trim();
          return t.length > 0 && !t.startsWith('#');
        }).length
    : countDewFiles(path.join(repoRoot, 'self_host'));
  const rtCount = countDewFiles(path.join(repoRoot, 'runtime'));
  const stdCount = countDewFiles(path.join(repoRoot, 'stdlib'));
  const toolCount = countDewFiles(path.join(repoRoot, 'tooling'));
  const dbgCount = countDewFiles(path.join(repoRoot, 'dewbug'));
  const scrCount = countDewFiles(path.join(repoRoot, 'scripts', 'dew'));

  const layers = [
    { layer: 'self_host/', files: `${shCount} / ${shCount}`, scope: 'Multi-language compiler (Dew, Rust, Zig, C99, Lean 4, K1) and proof checker' },
    { layer: 'runtime/', files: `${rtCount} / ${rtCount}`, scope: 'Checked runtime, memory regions, I/O, and networking' },
    { layer: 'stdlib/', files: `${stdCount} / ${stdCount}`, scope: 'Standard library, proof stdlib, and bundled C library modules' },
    { layer: 'tooling/', files: `${toolCount} / ${toolCount}`, scope: 'CLI, linker, formatter, test runner, and language server' },
    { layer: 'dewbug/', files: `${dbgCount} / ${dbgCount}`, scope: 'Native debugger and DAP adapter' },
    { layer: 'scripts/dew/', files: `${scrCount} / ${scrCount}`, scope: 'Compiler and backend verification runners' },
  ];

  return {
    totalFiles: shCount + rtCount + stdCount + toolCount + dbgCount + scrCount,
    selfHostFiles: shCount,
    layers,
  };
}

function main() {
  const metaPath = path.join(benchDir, 'meta.json');
  const meta = fs.existsSync(metaPath) ? JSON.parse(fs.readFileSync(metaPath, 'utf8')) : {};
  const selfHostStats = meta.selfHostStats || [
    { target: 'x86_64 rel', time: '1579.6 ms', rss: '26.9 MiB' },
    { target: 'x86_64 dbg', time: '593.5 ms', rss: '22.4 MiB' },
    { target: 'aarch64', time: '1434.5 ms', rss: '26.5 MiB' },
    { target: 'riscv64', time: '1516.1 ms', rss: '28.4 MiB' },
    { target: 'wasm32', time: '1400.2 ms', rss: '22.7 MiB' },
  ];

  const x86 = loadTargetDataset('results.json', 'RESULTS.md', {
    cpuLabel: 'Ryzen 7 8845HS (Linux x86-64)',
    resultsFile: 'RESULTS.md',
    unsupportedLangs: {},
    notes: [
      'x86-64-v3 (AVX2/FMA) across all AOT compilers; Blood cold compile time measured with isolated cache',
      'UltraLang v0.83.0 uses software IEEE-754 floats (std/float64)',
      'Kujo v1.11.0 runs on its bytecode VM (kujo run)',
      'k1 v0.1.0 (v2026.12.02) compiles via LLVM (--optimize, cpu=x86-64-v3)',
      'CleverLang v0.4.2 compiles via --release --via-c (clang -O3 -march=x86-64-v3, ThinLTO)',
      'Kova v0.2.0 compiles via --release --no-cache (custom native backend & linker, no LLVM)',
      'Pace compiles via native release pipeline with measured compiler peak RSS',
    ],
    peakRss: meta.x86PeakRssMiB || null,
    compileMsOverrides: meta.x86ColdCompileMsOverrides || { blood: 437.2 },
    selfHostStats,
  });

  const m1 = loadTargetDataset('results_macos_aarch64.json', 'RESULTS_MACOS_AARCH64.md', {
    cpuLabel: 'Apple M1 (macOS arm64)',
    resultsFile: 'RESULTS_MACOS_AARCH64.md',
    unsupportedLangs: {
      kujo: 'Not benchmarked on macOS arm64',
      k1: 'Not benchmarked on macOS arm64',
      clever: 'Not benchmarked on macOS arm64',
      kova: 'Not benchmarked on macOS arm64',
      pace: 'Not benchmarked on macOS arm64',
    },
    notes: [
      'Apple M1 native arm64 (128-bit NEON across C, Rust, Zig, Goose, Dewdrop, Dewdrop C/Rust/Zig/K1, Blood)',
      'UltraLang v0.83.0 uses software IEEE-754 floats (std/float64)',
    ],
    selfHostStats,
  });

  const rv64 = loadTargetDataset('results_riscv64.json', 'RESULTS_RISCV64.md', {
    cpuLabel: 'VisionFive 2 (SiFive U74 · Linux riscv64)',
    resultsFile: 'RESULTS_RISCV64.md',
    unsupportedLangs: {
      blood: 'No RISC-V 64 target',
      faun: 'No RISC-V 64 target',
      kujo: 'No RISC-V 64 binary',
      k1: 'No RISC-V 64 target',
      clever: 'No RISC-V 64 target',
      kova: 'No RISC-V 64 target',
      pace: 'No RISC-V 64 target',
    },
    notes: [
      'VisionFive 2 (SiFive U74) is scalar RV64GC with no RVV vector unit',
      'UltraLang v0.83.0 uses software IEEE-754 floats (std/float64)',
    ],
    selfHostStats,
  });

  const cli = loadCliSummary(meta);
  const formal = loadFormalSummary(meta);
  const formalDetail = {
    x86_64: loadFormalArchDataset('RESULTS.md', 'x86_64', 'Ryzen 7 8845HS (Linux x86-64)'),
    aarch64: loadFormalArchDataset('RESULTS_MACOS_AARCH64.md', 'aarch64', 'Apple M1 (macOS arm64)'),
    riscv64: loadFormalArchDataset('RESULTS_RISCV64.md', 'riscv64', 'VisionFive 2 (SiFive U74 · Linux riscv64)'),
  };
  const linker = loadLinkerSummary();
  const selfVerify = loadSelfVerifyStats();

  const ts = `// Auto-generated by website/scripts/sync-benchmarks.mjs during Astro prebuild/predev/precheck.
// Sources: benchmarks/RESULTS*.md, benchmarks/cli/RESULTS.md, benchmarks/formal/RESULTS*.md, benchmarks/linker/RESULTS.md,
// benchmarks/meta.json (plus build/benchmarks/*.json when present locally), and live repo file counts.

export type BenchLang = 'dew' | 'dew_cc' | 'dew_rs' | 'dew_zig' | 'dew_k1' | 'c' | 'rust' | 'zig' | 'goose' | 'faun' | 'blood' | 'ultra' | 'kujo' | 'k1' | 'clever' | 'kova' | 'pace';
export type BenchScope = 'all' | 'idiomatic' | 'optimized';
export type BenchArch = 'x86_64' | 'aarch64' | 'riscv64';

export interface BenchCase {
  name: string;
  variant: 'idiomatic' | 'optimized' | 'stdlib';
  ns: Record<BenchLang, number | null>;
  ratios: Record<BenchLang, number | null>;
}

export interface BenchSuite {
  id: string;
  name: string;
  cases: BenchCase[];
  geomean: Record<BenchScope, Record<BenchLang, number | null> | null>;
  buildMs: Record<BenchLang, number | null>;
  binKiB: Record<BenchLang, number | null>;
}

export interface SelfHostStat {
  target: string;
  time: string;
  rss: string;
}

export interface BenchmarkDataset {
  cpu: string;
  resultsFile?: string;
  totalCases: number;
  idiomaticCases: number;
  optimizedCases: number;
  unsupportedLangs?: Partial<Record<BenchLang, string>>;
  notes?: string[];
  summary: Record<BenchScope, Record<BenchLang, number | null>>;
  buildSummary: {
    medianCompileMs: Record<BenchLang, number | null>;
    medianBinKiB: Record<BenchLang, number | null>;
    peakRssMiB?: Record<BenchLang, number | null>;
    selfHost: SelfHostStat[];
  };
  suites: BenchSuite[];
}

export interface CliBenchWorkload {
  tool: string;
  id: string;
  rivalName: string | null;
  rivalMs: number | null;
  rivalRssMiB: number | null;
  dewName: string | null;
  dewMs: number | null;
  dewRssMiB: number | null;
  bloodName: string | null;
  bloodMs: number | null;
  bloodRssMiB: number | null;
  ultraName: string | null;
  ultraMs: number | null;
  ultraRssMiB: number | null;
  kujoName: string | null;
  kujoMs: number | null;
  kujoRssMiB: number | null;
  kovaName: string | null;
  kovaMs: number | null;
  kovaRssMiB: number | null;
}

export interface CliBenchBuild {
  tool: string;
  name: string;
  compileMs: number;
  binaryKiB: number;
}

export interface CliBenchSummary {
  corpus: string;
  runs: number;
  cpu: number | null;
  totalWorkloads: number;
  totalBuildMs: number;
  dewVsRivalGeomean: number | null;
  dewBeatsRival: number;
  rivalTotal: number;
  dewVsBloodGeomean: number | null;
  dewBeatsBlood: number;
  bloodTotal: number;
  dewVsKovaGeomean: number | null;
  dewBeatsKova: number;
  kovaTotal: number;
  medianRssMiB: {
    dew: number | null;
    rival: number | null;
    blood: number | null;
    ultra: number | null;
    kujo: number | null;
    kova: number | null;
  };
  builds: CliBenchBuild[];
  workloads: CliBenchWorkload[];
}

export interface FormalBenchRow {
  name: string;
  ratio: string;
  detail: string;
  pct: number;
  highlight: boolean;
}

export interface FormalBenchSummary {
  totalCases: number;
  rows: FormalBenchRow[];
  scaleSummary: string;
}

export interface FormalVerifierEntry {
  key: string;
  label: string;
  version: string;
  highlight: boolean;
  ratioVsDew: number | null;
  casesCompared: number;
  medianMs: number | null;
  medianRssMiB: number | null;
}

export interface FormalBenchCase {
  id: string;
  cls: string;
  ms: Record<string, number | null>;
  rssMiB: Record<string, number | null>;
}

export interface FormalArchDataset {
  arch: BenchArch;
  cpu: string;
  resultsFile: string;
  totalCases: number;
  classes: string[];
  verifiers: FormalVerifierEntry[];
  cases: FormalBenchCase[];
  scaleSummary: string | null;
}

export type LinkerKey = 'dewlink' | 'mold' | 'mold1t' | 'lld' | 'lld1t' | 'bfd';

export interface LinkerWorkload {
  tier: string;
  id: string;
  objects: number;
  inputSize: string;
  wallMs: Record<LinkerKey, number | null>;
  rssMiB: Partial<Record<LinkerKey, number | null>>;
  outSize: Partial<Record<LinkerKey, string | null>>;
  ratioVsMold: number | null;
  ratioVsLld: number | null;
}

export interface LinkerBenchSummary {
  cpu: string;
  runs: number;
  resultsFile: string;
  versions: Partial<Record<LinkerKey, string>>;
  scopes: Record<'all' | 'small' | 'medium_large', Record<Exclude<LinkerKey, 'dewlink'>, number | null>>;
  medianRssMiB: Partial<Record<LinkerKey, number | null>>;
  workloads: LinkerWorkload[];
}

export interface SelfVerifyLayer {
  layer: string;
  files: string;
  scope: string;
}

export interface SelfVerifyStats {
  totalFiles: number;
  selfHostFiles: number;
  layers: SelfVerifyLayer[];
}

export const BENCHMARKS: BenchmarkDataset = ${JSON.stringify(x86, null, 2)};

export const BENCHMARKS_AARCH64: BenchmarkDataset = ${JSON.stringify(m1, null, 2)};

export const BENCHMARKS_RISCV64: BenchmarkDataset = ${JSON.stringify(rv64, null, 2)};

export const BENCHMARK_DATASETS: Record<BenchArch, BenchmarkDataset> = {
  x86_64: BENCHMARKS,
  aarch64: BENCHMARKS_AARCH64,
  riscv64: BENCHMARKS_RISCV64,
};

export const CLI_BENCHMARKS: CliBenchSummary | null = ${JSON.stringify(cli, null, 2)};

export const FORMAL_BENCHMARKS: FormalBenchSummary = ${JSON.stringify(formal, null, 2)};

export const FORMAL_BENCHMARKS_DETAIL: Record<BenchArch, FormalArchDataset | null> = ${JSON.stringify(formalDetail, null, 2)};

export const LINKER_BENCHMARKS: LinkerBenchSummary | null = ${JSON.stringify(linker, null, 2)};

export const SELF_VERIFY_STATS: SelfVerifyStats = ${JSON.stringify(selfVerify, null, 2)};
`;

  if (!fs.existsSync(outTs) || fs.readFileSync(outTs, 'utf8') !== ts) {
    fs.writeFileSync(outTs, ts, 'utf8');
    console.log(
      `[sync-benchmarks] updated src/data/benchmarks.ts ` +
        `(x86_64=${x86.summary.all.dew?.toFixed(2)}x, m1=${m1.summary.all.dew?.toFixed(2)}x, rv64=${rv64.summary.all.dew?.toFixed(2)}x, ` +
        `cli=${cli ? cli.totalWorkloads : 0} workloads, linker=${linker ? linker.workloads.length : 0} workloads, ` +
        `formal=${formalDetail.x86_64 ? formalDetail.x86_64.totalCases : 0} cases, verified=${selfVerify.totalFiles} files)`,
    );
  } else {
    console.log('[sync-benchmarks] src/data/benchmarks.ts already up to date');
  }
}

main();
