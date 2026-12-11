// Stdlib manifest (`dew.json` "stdlib") and automatic symbol-based stdlib resolution
// for the Dewdrop VS Code LSP server.
//
// Single-source-of-truth architecture:
//   - When the Wasm language-service engine (`dew-language.wasm`, compiled directly
//     from `tooling/common/stdlib_scan.dew`) is registered via `setStdlibScannerEngine`
//     or passed via `{ engine }`, `scanDewSource` invokes `engine.scan_stdlib_source`
//     so the LSP and native `build/dew` execute the exact same Dew scanner.
//   - When invoked standalone without a Wasm engine, `scanDewSourceJs` runs the
//     canonical rule-driven JS fallback loaded from `tooling/common/stdlib_resolver_rules.json`
//     (with an embedded mirror for self-contained VSIX/release bundles).

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SERVER_DIR = path.dirname(fileURLToPath(import.meta.url));

// Embedded mirror of `tooling/common/stdlib_resolver_rules.json` for VSIX/release
// environments where `tooling/common/` is not bundled alongside the server.
// Verified identical to the JSON file by `scripts/check_stdlib_auto_resolve.py`.
export const EMBEDDED_RESOLVER_RULES = {
  schema: 'dew-stdlib-resolver-rules-v1',
  keywords: [
    'as', 'bench', 'break', 'const', 'continue', 'else', 'enum', 'export',
    'extern', 'false', 'fn', 'for', 'freestanding', 'guard', 'if', 'in',
    'join', 'let', 'match', 'mut', 'null', 'opaque', 'panic', 'pub',
    'recursive', 'return', 'spawn', 'static', 'struct', 'test', 'true',
    'type', 'unsafe', 'var', 'while',
  ],
  prelude: [
    'Array', 'Bool', 'Err', 'F16', 'F16x8', 'F32', 'F32x4', 'F64', 'F64x2',
    'F64x4', 'I8', 'I8x16', 'I16', 'I16x8', 'I32', 'I32x4', 'I32x8', 'I64',
    'I64x2', 'ISize', 'None', 'Ok', 'Option', 'Ref', 'Result', 'Some',
    'String', 'U8', 'U8x16', 'U8x32', 'U16', 'U16x8', 'U32', 'U32x4',
    'U32x8', 'U64', 'U64x2', 'U64x4', 'USize', 'Unit', 'V128',
  ],
  decl_modifiers: ['pub', 'opaque', 'recursive', 'unsafe', 'extern', 'export'],
  decl_kinds: ['fn', 'struct', 'enum', 'type', 'const', 'static'],
  local_intros: ['let', 'var', 'for'],
  binding_prev: ['let', 'var', 'mut', 'fn', 'struct', 'enum', 'type', 'const', 'static'],
  builtin_ns_names: [
    '',
    'U8', 'I8', 'U16', 'I16', 'U32', 'I32', 'U64', 'I64',
    'USize', 'ISize', 'F32', 'F64', 'Bool', 'Unit', 'String',
    'V128', 'I8x16', 'U8x16', 'I16x8', 'U16x8', 'I32x4', 'U32x4',
    'I64x2', 'U64x2', 'F16x8', 'F32x4', 'F64x2', 'U8x32', 'I32x8',
    'U32x8', 'U64x4', 'F64x4',
  ],
  canon_builtin_types: {
    u8: 'U8',
    i8: 'I8',
    u16: 'U16',
    i16: 'I16',
    u32: 'U32',
    i32: 'I32',
    u64: 'U64',
    i64: 'I64',
    usize: 'USize',
    Usize: 'USize',
    isize: 'ISize',
    Isize: 'ISize',
    f32: 'F32',
    f64: 'F64',
    bool: 'Bool',
    string: 'String',
    v128: 'V128',
    i8x16: 'I8x16',
    u8x16: 'U8x16',
    i16x8: 'I16x8',
    u16x8: 'U16x8',
    i32x4: 'I32x4',
    u32x4: 'U32x4',
    i64x2: 'I64x2',
    u64x2: 'U64x2',
    f16x8: 'F16x8',
    f32x4: 'F32x4',
    f64x2: 'F64x2',
    u8x32: 'U8x32',
    i32x8: 'I32x8',
    u32x8: 'U32x8',
    u64x4: 'U64x4',
    f64x4: 'F64x4',
  },
};

function loadCanonicalResolverRules() {
  const candidates = [
    path.resolve(SERVER_DIR, '../../../tooling/common/stdlib_resolver_rules.json'),
    path.resolve(SERVER_DIR, '../tooling/common/stdlib_resolver_rules.json'),
  ];
  for (const cand of candidates) {
    try {
      if (fs.existsSync(cand)) {
        const parsed = JSON.parse(fs.readFileSync(cand, 'utf8'));
        if (parsed && parsed.schema === 'dew-stdlib-resolver-rules-v1') {
          return parsed;
        }
      }
    } catch {
      // fall through to embedded mirror
    }
  }
  return EMBEDDED_RESOLVER_RULES;
}

const RULES = loadCanonicalResolverRules();
const KEYWORDS = new Set(RULES.keywords);
const PRELUDE = new Set(RULES.prelude);
const DECL_MODIFIERS = new Set(RULES.decl_modifiers);
const DECL_KINDS = new Set(RULES.decl_kinds);
const LOCAL_INTROS = new Set(RULES.local_intros);
const BINDING_PREV = new Set(RULES.binding_prev);
const BUILTIN_NS_NAMES = RULES.builtin_ns_names;
const CANON_BUILTIN_TYPES = new Map(Object.entries(RULES.canon_builtin_types));

const MOD_NAME_RE = /^[A-Za-z_][A-Za-z0-9_]*$/;
const TOKEN_RE = /[0-9][0-9A-Za-z_]*(?:\.[0-9][0-9A-Za-z_]*)?|[A-Za-z_][A-Za-z0-9_]*|::|>>|->|\S/g;

const manifestCache = new Map();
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
  // Repo checkout (editors/vscode/server -> ../../../stdlib)
  candidates.push(path.resolve(SERVER_DIR, '../../../stdlib'));
  // VSIX bundle (extension/server -> ../stdlib)
  candidates.push(path.resolve(SERVER_DIR, '../stdlib'));
  // Release archive layout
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
        ? (BUILTIN_NS_NAMES[nsHead & 0x7fffffff] || '')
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

function stripCommentsAndLiterals(text) {
  const out = [];
  let i = 0;
  const n = text.length;
  while (i < n) {
    const c = text.charCodeAt(i);
    if (c === 47 && i + 1 < n && text.charCodeAt(i + 1) === 47) {
      i += 2;
      while (i < n && text.charCodeAt(i) !== 10) i += 1;
      out.push(' ');
      continue;
    }
    if (c === 47 && i + 1 < n && text.charCodeAt(i + 1) === 42) {
      i += 2;
      while (i < n) {
        if (text.charCodeAt(i) === 42 && i + 1 < n && text.charCodeAt(i + 1) === 47) {
          i += 2;
          break;
        }
        i += 1;
      }
      out.push(' ');
      continue;
    }
    if ((c === 119 || c === 98) && i + 1 < n && text.charCodeAt(i + 1) === 34) {
      i += 2;
      while (i < n && text.charCodeAt(i) !== 34) {
        i += (text.charCodeAt(i) === 92 && i + 1 < n) ? 2 : 1;
      }
      if (i < n) i += 1;
      out.push(' 0 ');
      continue;
    }
    if (c === 34 || c === 39) {
      const quote = c;
      i += 1;
      while (i < n && text.charCodeAt(i) !== quote) {
        i += (text.charCodeAt(i) === 92 && i + 1 < n) ? 2 : 1;
      }
      if (i < n) i += 1;
      out.push(' 0 ');
      continue;
    }
    out.push(text[i]);
    i += 1;
  }
  return out.join('');
}

function canonNsType(tok) {
  return CANON_BUILTIN_TYPES.get(tok) || tok;
}

function isIdent(tok) {
  if (!tok) return false;
  const c = tok.charCodeAt(0);
  return (c >= 65 && c <= 90) || (c >= 97 && c <= 122) || c === 95;
}

function isPreludeOrBuiltin(tok) {
  return PRELUDE.has(tok) || CANON_BUILTIN_TYPES.has(tok);
}

function skipGenericAngles(tokens, ltIdx) {
  let depth = 1;
  let k = ltIdx + 1;
  const n = tokens.length;
  while (k < n && depth > 0) {
    const t = tokens[k];
    if (t === '<') depth += 1;
    else if (t === '>') depth -= 1;
    else if (t === '>>') depth = depth >= 2 ? depth - 2 : 0;
    else if (t === '{' || t === '}' || t === ';') return n;
    k += 1;
  }
  return depth === 0 ? k : n;
}

function emitDeclAt(tokens, kindIdx, decls) {
  const n = tokens.length;
  const kind = tokens[kindIdx];
  if (kindIdx + 1 >= n || !isIdent(tokens[kindIdx + 1])) return kindIdx + 1;
  if (kind === 'static' && tokens[kindIdx + 1] === 'mut' && kindIdx + 2 < n && isIdent(tokens[kindIdx + 2])) {
    decls.add(tokens[kindIdx + 2]);
    return kindIdx + 3;
  }
  if (kind === 'fn' && kindIdx + 3 < n && tokens[kindIdx + 2] === '::' && isIdent(tokens[kindIdx + 3])) {
    decls.add(`${canonNsType(tokens[kindIdx + 1])}::${tokens[kindIdx + 3]}`);
    return kindIdx + 4;
  }
  decls.add(tokens[kindIdx + 1]);
  return kindIdx + 2;
}

// Standalone JS fallback mirroring `tooling/common/stdlib_scan.dew` identically.
export function scanDewSourceJs(text) {
  const clean = stripCommentsAndLiterals(text);
  const tokens = clean.match(TOKEN_RE) || [];
  const n = tokens.length;
  const decls = new Set();
  const refs = new Set();
  let isFreestanding = false;

  let depth = 0;
  let inExtern = false;
  let externDepth = -1;
  let i = 0;
  while (i < n) {
    const tok = tokens[i];
    if (tok === '{') {
      depth += 1;
      i += 1;
      continue;
    }
    if (tok === '}') {
      if (inExtern && depth === externDepth) {
        inExtern = false;
        externDepth = -1;
      }
      depth = Math.max(0, depth - 1);
      i += 1;
      continue;
    }
    if (depth === 0 || (inExtern && depth === externDepth)) {
      if (depth === 0 && tok === 'freestanding' && i + 1 < n && tokens[i + 1] === ';') {
        isFreestanding = true;
        i += 2;
        continue;
      }
      if (depth === 0 && tok === 'extern') {
        let k = i + 1;
        while (k < n && tokens[k] !== '{' && tokens[k] !== 'fn' && tokens[k] !== 'static' && tokens[k] !== ';') {
          k += 1;
        }
        if (k < n && tokens[k] === '{') {
          inExtern = true;
          depth += 1;
          externDepth = depth;
          i = k + 1;
          continue;
        }
        if (k < n && (tokens[k] === 'fn' || tokens[k] === 'static')) {
          i = emitDeclAt(tokens, k, decls);
          continue;
        }
      }
      if (DECL_MODIFIERS.has(tok)) {
        let j = i + 1;
        while (j < n && DECL_MODIFIERS.has(tokens[j])) j += 1;
        if (j < n && DECL_KINDS.has(tokens[j])) {
          i = emitDeclAt(tokens, j, decls);
          continue;
        }
      } else if (DECL_KINDS.has(tok)) {
        i = emitDeclAt(tokens, i, decls);
        continue;
      }
    }
    i += 1;
  }

  depth = 0;
  const fnLocals = new Set();
  for (let idx = 0; idx < n; idx += 1) {
    const tok = tokens[idx];
    if (tok === '#' && idx + 1 < n && isIdent(tokens[idx + 1])) {
      idx += 1;
      if (idx + 1 < n && tokens[idx + 1] === '(') {
        let pdepth = 1;
        idx += 2;
        while (idx < n && pdepth > 0) {
          if (tokens[idx] === '(') pdepth += 1;
          else if (tokens[idx] === ')') pdepth -= 1;
          idx += 1;
        }
        idx -= 1;
      }
      continue;
    }
    if (tok === '{') {
      depth += 1;
      continue;
    }
    if (tok === '}') {
      depth = Math.max(0, depth - 1);
      if (depth === 0) fnLocals.clear();
      continue;
    }
    if (!isIdent(tok)) continue;
    if (depth === 0 && (tok === 'fn' || tok === 'test' || tok === 'bench')) {
      fnLocals.clear();
    }
    const prev = idx > 0 ? tokens[idx - 1] : '';
    const prev2 = idx > 1 ? tokens[idx - 2] : '';
    const next = idx + 1 < n ? tokens[idx + 1] : '';
    const prevIsLocal = LOCAL_INTROS.has(prev) || (prev === 'mut' && prev2 === 'let');
    if (prevIsLocal || (depth === 0 && next === ':')) {
      if (!KEYWORDS.has(tok) && !isPreludeOrBuiltin(tok)) fnLocals.add(tok);
      continue;
    }
    if (prev === '.' || prev === '#' || prev === '::' || BINDING_PREV.has(prev)) continue;
    if (next === '::' && idx + 2 < n) {
      if (isIdent(tokens[idx + 2])) {
        refs.add(`${canonNsType(tok)}::${tokens[idx + 2]}`);
      } else if (tokens[idx + 2] === '<') {
        const afterGt = skipGenericAngles(tokens, idx + 2);
        if (afterGt + 1 < n && tokens[afterGt] === '::' && isIdent(tokens[afterGt + 1])) {
          refs.add(`${canonNsType(tok)}::${tokens[afterGt + 1]}`);
        }
      }
    }
    if (KEYWORDS.has(tok) || isPreludeOrBuiltin(tok)) continue;
    if (next === ':') continue;
    if (fnLocals.has(tok) && next !== '(') continue;
    refs.add(tok);
  }
  return { decls, refs, isFreestanding };
}

export function scanDewSource(text, engine = activeScannerEngine) {
  if (engine && typeof engine.scan_stdlib_source === 'function') {
    return scanDewSourceWasm(text, engine);
  }
  return scanDewSourceJs(text);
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

  // 2. Automatic symbol-based stdlib resolution
  if (autoStdlib && userFiles.length > 0) {
    const occupiedDecls = new Set();
    for (const m of selected) {
      const minfo = modules[m];
      for (const sym of [...minfo.exports, ...minfo.private_decls]) occupiedDecls.add(sym);
    }
    const userRefs = new Set();
    let anyFreestanding = false;
    for (const f of userFiles) {
      if (!f.text) continue;
      const { decls, refs, isFreestanding } = scanDewSource(f.text, engine);
      for (const d of decls) occupiedDecls.add(d);
      for (const r of refs) userRefs.add(r);
      if (isFreestanding) anyFreestanding = true;
    }
    if (!anyFreestanding) {
      for (const cliMod of [...selected].sort()) {
        const missingDeps = (modules[cliMod].deps || []).filter((d) => !selected.has(d));
        if (missingDeps.length === 0) continue;
        let blocked = false;
        for (const m of missingDeps) {
          const minfo = modules[m];
          if (!minfo || !fs.existsSync(path.join(stdlibDir, `${m}.dew`))) {
            blocked = true;
            break;
          }
          for (const sym of [...minfo.exports, ...minfo.private_decls]) {
            if (occupiedDecls.has(sym)) {
              blocked = true;
              break;
            }
          }
          if (blocked) break;
        }
        if (!blocked) {
          for (const m of missingDeps) {
            selected.add(m);
            orderedToAdd.push(m);
            const minfo = modules[m];
            for (const sym of [...minfo.exports, ...minfo.private_decls]) occupiedDecls.add(sym);
          }
        }
      }
    }
    if (!anyFreestanding && userRefs.size > 0) {
      const candidateSet = new Set();
      for (const ref of userRefs) {
        if (occupiedDecls.has(ref)) continue;
        const owner = exportToMod.get(ref);
        if (owner) candidateSet.add(owner);
      }
      const candidates = [...candidateSet].sort();
      for (const cand of candidates) {
        const info = modules[cand];
        const closure = [...info.deps, cand];
        const missing = closure.filter((m) => !selected.has(m));
        if (missing.length === 0) continue;
        let blocked = false;
        for (const m of missing) {
          const minfo = modules[m];
          if (!minfo || !fs.existsSync(path.join(stdlibDir, `${m}.dew`))) {
            blocked = true;
            break;
          }
          for (const sym of [...minfo.exports, ...minfo.private_decls]) {
            if (occupiedDecls.has(sym)) {
              blocked = true;
              break;
            }
          }
          if (blocked) break;
        }
        if (blocked) continue;
        for (const m of missing) {
          selected.add(m);
          orderedToAdd.push(m);
          const minfo = modules[m];
          for (const sym of [...minfo.exports, ...minfo.private_decls]) occupiedDecls.add(sym);
        }
      }
    }
  }

  return orderedToAdd.map((m) => path.join(stdlibDir, `${m}.dew`));
}
