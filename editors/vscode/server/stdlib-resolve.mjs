// Stdlib manifest (`dew.json` "stdlib") and automatic symbol-based stdlib resolution
// for the Dewdrop VS Code LSP server.
//
// Single-source-of-truth architecture:
//   All Dew source scanning and builtin namespace canonicalization runs in
//   `dew-language.wasm` (`tooling/common/stdlib_scan.dew` + `tooling/analysis/metadata.dew`),
//   so the LSP and native `build/dew` execute the exact same Dew scanner with zero
//   duplicated JS syntax tables.

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SERVER_DIR = path.dirname(fileURLToPath(import.meta.url));
const MOD_NAME_RE = /^[A-Za-z_][A-Za-z0-9_]*$/;

const manifestCache = new Map();
const scanCacheByEngine = new WeakMap();
const MAX_SCAN_CACHE = 1024;
let activeScannerEngine = null;

export function setStdlibScannerEngine(engine) {
  activeScannerEngine = engine && typeof engine.scan_stdlib_source === 'function' ? engine : null;
}

export function getStdlibScannerEngine() {
  return activeScannerEngine;
}

function realPathSafe(p) {
  try {
    return fs.realpathSync(p);
  } catch {
    return path.resolve(p);
  }
}

function isValidModName(name) {
  return typeof name === 'string' && MOD_NAME_RE.test(name);
}

function isValidStdlibDir(dir) {
  if (!dir) return false;
  try {
    return fs.statSync(dir).isDirectory() && fs.existsSync(path.join(dir, 'manifest.json'));
  } catch {
    return false;
  }
}

export function findStdlibDir(hintDirs = []) {
  const candidates = [];
  if (process.env.DEW_STDLIB_DIR) candidates.push(process.env.DEW_STDLIB_DIR);
  if (process.env.DEW_ROOT) candidates.push(path.join(process.env.DEW_ROOT, 'stdlib'));
  for (const h of hintDirs) {
    if (!h) continue;
    let cur = path.resolve(h);
    for (let d = 0; d < 16; d += 1) {
      candidates.push(path.join(cur, 'stdlib'));
      const parent = path.dirname(cur);
      if (parent === cur) break;
      cur = parent;
    }
  }
  candidates.push(path.resolve(SERVER_DIR, '../../../stdlib'));
  candidates.push(path.resolve(SERVER_DIR, '../stdlib'));
  candidates.push(path.resolve(SERVER_DIR, '../../stdlib'));
  if (process.env.DEW_INSTALL_DIR) candidates.push(path.join(process.env.DEW_INSTALL_DIR, 'stdlib'));
  try {
    const home = os.homedir();
    if (home) candidates.push(path.join(home, '.dewdrop', 'stdlib'));
  } catch {
    // ignore
  }
  for (const cand of candidates) {
    if (isValidStdlibDir(cand)) return realPathSafe(cand);
  }
  return null;
}

function validateStrArray(arr) {
  if (arr === undefined || arr === null) return [];
  if (!Array.isArray(arr)) return null;
  for (const item of arr) {
    if (typeof item !== 'string' || item.includes('\0')) return null;
  }
  return arr;
}

export function loadStdlibManifest(stdlibDir) {
  const mfPath = path.join(stdlibDir, 'manifest.json');
  let st;
  try {
    st = fs.statSync(mfPath);
  } catch {
    return null;
  }
  const cached = manifestCache.get(mfPath);
  if (cached && cached.mtimeMs === st.mtimeMs && cached.size === st.size) {
    return cached.data;
  }
  try {
    const raw = JSON.parse(fs.readFileSync(mfPath, 'utf8'));
    if (
      !raw || typeof raw !== 'object' || Array.isArray(raw) ||
      raw.schema !== 'dew-stdlib-v1' ||
      !raw.modules || typeof raw.modules !== 'object' || Array.isArray(raw.modules)
    ) {
      return null;
    }
    const modules = {};
    const rawMods = raw.modules;
    for (const [modName, info] of Object.entries(rawMods)) {
      if (!isValidModName(modName)) return null;
      if (!info || typeof info !== 'object' || Array.isArray(info)) return null;
      if (info.auto !== undefined && typeof info.auto !== 'boolean') return null;
      const deps = validateStrArray(info.deps);
      const exportsList = validateStrArray(info.exports);
      const privList = validateStrArray(info.private_decls);
      if (!deps || !exportsList || !privList) return null;
      for (const dep of deps) {
        if (!isValidModName(dep) || !Object.prototype.hasOwnProperty.call(rawMods, dep)) {
          return null;
        }
      }
      modules[modName] = {
        auto: Boolean(info.auto),
        deps,
        exports: exportsList,
        private_decls: privList,
      };
    }
    const exportToMod = new Map();
    for (const [modName, info] of Object.entries(modules)) {
      if (!info.auto) continue;
      for (const sym of info.exports) {
        exportToMod.set(sym, modName);
      }
    }
    const data = { modules, exportToMod };
    manifestCache.set(mfPath, { mtimeMs: st.mtimeMs, size: st.size, data });
    return data;
  } catch {
    return null;
  }
}

/**
 * If `fsPath` is a `.dew` file living directly inside a valid stdlib directory,
 * return the ordered list of absolute paths for its transitive manifest `deps` + itself.
 * Otherwise return `null`.
 */
export function resolveStdlibModuleClosure(fsPath) {
  if (!fsPath || !fsPath.endsWith('.dew')) return null;
  const resolved = realPathSafe(fsPath);
  const dir = path.dirname(resolved);
  if (!isValidStdlibDir(dir)) return null;
  const manifest = loadStdlibManifest(dir);
  if (!manifest) return null;
  const stem = path.basename(resolved, '.dew');
  if (!Object.prototype.hasOwnProperty.call(manifest.modules, stem)) return null;
  const info = manifest.modules[stem];
  const out = [];
  for (const dep of info.deps) {
    const depPath = path.join(dir, `${dep}.dew`);
    if (fs.existsSync(depPath)) out.push(depPath);
  }
  out.push(path.resolve(fsPath));
  return out;
}

// Canonical Dew Wasm scanner adapter (executes `tooling/common/stdlib_scan.dew`).
export function scanDewSourceWasm(text, engine = activeScannerEngine) {
  if (!engine || typeof engine.scan_stdlib_source !== 'function') {
    throw new Error('scanDewSourceWasm requires a dew-language engine exposing scan_stdlib_source');
  }
  const words = engine.scan_stdlib_source(text);
  const buf = Buffer.from(text, 'utf8');
  const flags = (words[0] || 0) >>> 0;
  const declCount = (words[1] || 0) >>> 0;
  const refCount = (words[2] || 0) >>> 0;
  const decls = new Set();
  const refs = new Set();
  const decode = (base, target) => {
    const nsHead = words[base] >>> 0;
    const nsEnd = words[base + 1] >>> 0;
    const nameS = words[base + 2] >>> 0;
    const nameE = words[base + 3] >>> 0;
    const name = buf.subarray(nameS, nameE).toString('utf8');
    if (nsEnd !== 0) {
      const typeName = (nsHead & 0x80000000) !== 0
        ? (engine.metadata_stdlib_builtin_ns(nsHead & 0x7fffffff) || '')
        : buf.subarray(nsHead, nsEnd).toString('utf8');
      target.add(`${typeName}::${name}`);
    } else if (name) {
      target.add(name);
    }
  };
  let off = 3;
  for (let i = 0; i < declCount; i += 1, off += 4) {
    decode(off, decls);
  }
  for (let i = 0; i < refCount; i += 1, off += 4) {
    decode(off, refs);
  }
  return { decls, refs, isFreestanding: (flags & 1) !== 0 };
}

export function scanDewSource(text, engine = activeScannerEngine) {
  return scanDewSourceWasm(text, engine);
}

function scanDewSourceWasmCached(file, engine) {
  const cacheId = file.uri || file.fsPath || null;
  if (cacheId && typeof file.key === 'string' && file.key.length > 0 && engine && typeof engine === 'object') {
    let cache = scanCacheByEngine.get(engine);
    if (!cache) {
      cache = new Map();
      scanCacheByEngine.set(engine, cache);
    }
    const cached = cache.get(cacheId);
    if (cached && cached.key === file.key) {
      cache.delete(cacheId);
      cache.set(cacheId, cached);
      return cached.result;
    }
    const result = scanDewSourceWasm(file.text, engine);
    if (cache.has(cacheId)) cache.delete(cacheId);
    cache.set(cacheId, { key: file.key, result });
    if (cache.size > MAX_SCAN_CACHE) {
      const oldest = cache.keys().next().value;
      cache.delete(oldest);
    }
    return result;
  }
  return scanDewSourceWasm(file.text, engine);
}

function nearestDewJson(startDir) {
  if (!startDir) return null;
  let cur = path.resolve(startDir);
  for (let d = 0; d < 64; d += 1) {
    const cand = path.join(cur, 'dew.json');
    if (fs.existsSync(cand)) return cand;
    const parent = path.dirname(cur);
    if (parent === cur) break;
    cur = parent;
  }
  return null;
}

function readManifestStdlib(manifestPath, warn) {
  let data;
  try {
    data = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));
  } catch {
    return [];
  }
  if (!data || typeof data !== 'object' || data.stdlib === undefined || data.stdlib === null) {
    return [];
  }
  if (!Array.isArray(data.stdlib)) {
    if (warn) warn(`${manifestPath}: "stdlib" must be an array of stdlib module names`);
    return [];
  }
  const out = [];
  for (const item of data.stdlib) {
    if (typeof item !== 'string' || !item.trim()) {
      if (warn) warn(`${manifestPath}: "stdlib" entries must be non-empty strings`);
      continue;
    }
    let stem = item.trim();
    if (stem.endsWith('.dew')) stem = stem.slice(0, -4);
    if (!isValidModName(stem)) {
      if (warn) warn(`${manifestPath}: invalid stdlib module name "${item}"`);
      continue;
    }
    out.push(stem);
  }
  return out;
}

function explicitStdlibStem(fsPath, stdlibDir, modules) {
  if (!fsPath) return null;
  const resolved = realPathSafe(fsPath);
  if (!resolved.endsWith('.dew')) return null;
  const stem = path.basename(resolved, '.dew');
  if (!Object.prototype.hasOwnProperty.call(modules, stem)) return null;
  const dir = path.dirname(resolved);
  if (stdlibDir && dir === stdlibDir) return stem;
  if (isValidStdlibDir(dir)) return stem;
  return null;
}

function symCollides(sym, occupiedDecls, userDecls) {
  if (occupiedDecls.has(sym)) return true;
  const sep = sym.indexOf('::');
  return sep > 0 && userDecls.has(sym.slice(0, sep));
}

function tryAddStdlibModules(missing, stdlibDir, modules, selected, orderedToAdd, occupiedDecls, userDecls) {
  for (const m of missing) {
    const minfo = modules[m];
    if (!minfo || !fs.existsSync(path.join(stdlibDir, `${m}.dew`))) return;
    for (const sym of [...minfo.exports, ...minfo.private_decls]) {
      if (symCollides(sym, occupiedDecls, userDecls)) return;
    }
  }
  for (const m of missing) {
    selected.add(m);
    orderedToAdd.push(m);
    const minfo = modules[m];
    for (const sym of [...minfo.exports, ...minfo.private_decls]) occupiedDecls.add(sym);
  }
}

/**
 * Resolve additional stdlib/*.dew file paths for a list of project files.
 * `files` is an array of `{ fsPath: string|null, text: string }`.
 */
export function resolveStdlibFiles(
  files,
  {
    targetFsPath = null,
    workspaceDir = null,
    warn = null,
    engine = activeScannerEngine,
    autoStdlib = true,
    stdlibDir: explicitStdlibDir = null,
  } = {},
) {
  if (!files || files.length === 0) return [];
  const hintDirs = [];
  if (targetFsPath) hintDirs.push(path.dirname(targetFsPath));
  if (workspaceDir) hintDirs.push(workspaceDir);

  const stdlibDir = explicitStdlibDir ? realPathSafe(explicitStdlibDir) : findStdlibDir(hintDirs);
  if (!stdlibDir) return [];
  const manifest = loadStdlibManifest(stdlibDir);
  if (!manifest) return [];
  const { modules, exportToMod } = manifest;

  const selected = new Set();
  const userFiles = [];
  for (const f of files) {
    const stem = explicitStdlibStem(f.fsPath, stdlibDir, modules);
    if (stem !== null) {
      selected.add(stem);
    } else {
      userFiles.push(f);
    }
  }

  const orderedToAdd = [];

  // 1. Explicit dew.json "stdlib" entries (skipping explicit stdlib files when picking anchorDir)
  const targetIsStdlib = targetFsPath ? explicitStdlibStem(targetFsPath, stdlibDir, modules) !== null : false;
  const anchorPath = (!targetIsStdlib && targetFsPath) ? targetFsPath : (userFiles[0]?.fsPath || null);
  const anchorDir = anchorPath ? path.dirname(realPathSafe(anchorPath)) : null;
  const dewJson = anchorDir && !isValidStdlibDir(anchorDir) ? nearestDewJson(anchorDir) : null;
  const manifestMods = dewJson ? readManifestStdlib(dewJson, warn) : [];
  for (const mod of manifestMods) {
    const info = modules[mod];
    const modPath = path.join(stdlibDir, `${mod}.dew`);
    if (!info || !fs.existsSync(modPath)) {
      if (warn) warn(`${dewJson}: unknown stdlib module "${mod}"`);
      continue;
    }
    let depsOk = true;
    for (const dep of info.deps) {
      if (!selected.has(dep) && !fs.existsSync(path.join(stdlibDir, `${dep}.dew`))) {
        if (warn) warn(`${dewJson}: missing stdlib dependency "${dep}" for module "${mod}"`);
        depsOk = false;
        break;
      }
    }
    if (!depsOk) continue;
    for (const dep of [...info.deps, mod]) {
      if (!selected.has(dep)) {
        selected.add(dep);
        orderedToAdd.push(dep);
      }
    }
  }

  // 2. Automatic symbol-based stdlib resolution (backed by Wasm `scan_stdlib_source`)
  if (autoStdlib && userFiles.length > 0 && engine && typeof engine.scan_stdlib_source === 'function') {
    const occupiedDecls = new Set();
    for (const m of selected) {
      const minfo = modules[m];
      for (const sym of [...minfo.exports, ...minfo.private_decls]) occupiedDecls.add(sym);
    }
    const userDecls = new Set();
    const userRefs = new Set();
    let anyFreestanding = false;
    for (const f of userFiles) {
      if (!f.text) continue;
      const { decls, refs, isFreestanding } = scanDewSourceWasmCached(f, engine);
      for (const d of decls) {
        userDecls.add(d);
        occupiedDecls.add(d);
      }
      for (const r of refs) userRefs.add(r);
      if (isFreestanding) anyFreestanding = true;
    }
    if (!anyFreestanding) {
      for (const cliMod of [...selected].sort()) {
        const missingDeps = (modules[cliMod].deps || []).filter((d) => !selected.has(d));
        if (missingDeps.length > 0) {
          tryAddStdlibModules(missingDeps, stdlibDir, modules, selected, orderedToAdd, occupiedDecls, userDecls);
        }
      }
      if (userRefs.size > 0) {
        const candidateSet = new Set();
        for (const ref of userRefs) {
          if (occupiedDecls.has(ref)) continue;
          const owner = exportToMod.get(ref);
          if (owner) {
            candidateSet.add(owner);
          } else if (
            ((ref === 'Box' && !occupiedDecls.has('Box')) ||
             (ref === 'Rc' && !occupiedDecls.has('Rc')) ||
             (ref === 'Arc' && !occupiedDecls.has('Arc')) ||
             (ref.startsWith('Box::') && !occupiedDecls.has('Box')) ||
             (ref.startsWith('Rc::') && !occupiedDecls.has('Rc')) ||
             (ref.startsWith('Arc::') && !occupiedDecls.has('Arc'))) &&
            Object.prototype.hasOwnProperty.call(modules, 'rust_rt')
          ) {
            candidateSet.add('rust_rt');
          }
        }
        for (const cand of [...candidateSet].sort()) {
          const info = modules[cand];
          const missing = [...info.deps, cand].filter((m) => !selected.has(m));
          if (missing.length > 0) {
            tryAddStdlibModules(missing, stdlibDir, modules, selected, orderedToAdd, occupiedDecls, userDecls);
          }
        }
      }
    }
  }

  return orderedToAdd.map((m) => path.join(stdlibDir, `${m}.dew`));
}
