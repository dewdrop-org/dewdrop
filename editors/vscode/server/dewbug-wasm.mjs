#!/usr/bin/env node
/**
 * Dewdrop Wasm Debug Adapter Protocol (DAP) server (`dewbug-wasm.mjs`).
 *
 * Runs 100% via WebAssembly in Node.js / V8 — zero Python, zero LLDB, zero Wasmtime:
 *   - Uses `dewbug.wasm` (compiled from `dewbug/sources_wasm.txt`) for:
 *       * Phase-9 bounded DAP framing (`dewbug_dap_parse_frame`)
 *       * `in_tape_reter` Dew expression evaluation (`dewbug_eval_expr`)
 *       * Conditional hit-count evaluation (`dewbug_hit_filter`)
 *       * Source-fingerprint verification (`dewbug_fnv1a64`, `dewbug_decode_sources`)
 *       * Wasm custom section & DWARF 5 / ELF64 inspection (`dewbug_wasm_custom_section`,
 *         `dewbug_dwarf_decode_lines_slice`, `dewbug_elf_line_to_pcs`, `dewbug_elf_pc_to_loc`)
 *   - Uses `dewdrop.wasm` (via `dewdrop-wasm.mjs`) to compile `.dew` sources on launch
 *     when `build: true` or when launching a `.dew` file directly.
 *   - Executes linked WASI Preview 1 `_start` modules and unlinked core Dewdrop `rt.*`
 *     Wasm modules directly inside V8 with stdout/stderr capture, traps, and inspection.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { compileWithWasm, resolveCompilerWasmPath } from './dewdrop-wasm.mjs';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const encoder = new TextEncoder();
const decoder = new TextDecoder('utf-8');

const EVAL_ERRORS = new Map([
  [1, 'expression is empty or exceeds 4096-byte limit'],
  [2, 'unsupported character in expression'],
  [3, 'too many tokens (> 256)'],
  [4, 'expression nesting depth exceeds 32'],
  [5, 'syntax error or unexpected token'],
  [6, 'target function calls are unsupported in read-only watch expressions'],
  [7, 'chained comparisons are unsupported'],
  [8, 'invalid integer literal or overflow'],
  [9, 'type mismatch (Dew has no implicit numeric promotions)'],
  [10, 'division or remainder by zero'],
  [11, 'signed division overflow'],
  [12, 'negative integer exponent'],
  [13, 'evaluation operation limit exceeded (> 512)'],
  [14, 'unknown binding, field, or out-of-bounds index'],
]);

const VALUE_KIND_NAMES = new Map([
  [0, 'Unit'],
  [1, 'Bool'],
  [2, 'U8'],
  [3, 'I32'],
  [4, 'U32'],
  [5, 'I64'],
  [6, 'U64'],
  [7, 'Int'],
  [8, 'Handle'],
]);

/**
 * Resolve the `dewbug.mjs` (wasm-js) loader module path.
 * Search order:
 *   1. explicitPath / DEWDROP_DEWBUG_WASM env var
 *   2. co-located `editors/vscode/server/dewbug.mjs` (shipped VSIX / release bundle)
 *   3. repository `build/language-service/dewbug.mjs` (local checkout)
 */
export function resolveDewbugWasmPath(explicitPath) {
  const candidates = [];
  if (explicitPath) candidates.push(path.resolve(explicitPath));
  if (process.env.DEWDROP_DEWBUG_WASM) {
    candidates.push(path.resolve(process.env.DEWDROP_DEWBUG_WASM));
  }
  candidates.push(path.resolve(__dirname, 'dewbug.mjs'));
  candidates.push(path.resolve(__dirname, '../../../build/language-service/dewbug.mjs'));

  for (const candidate of candidates) {
    try {
      if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
        return candidate;
      }
    } catch {
      // ignore
    }
  }
  return null;
}

/**
 * Instantiate the Dew-compiled `dewbug.wasm` engine.
 */
export async function loadDewbugWasm(explicitPath) {
  const resolved = resolveDewbugWasmPath(explicitPath);
  if (!resolved) {
    throw new Error(
      'Unable to locate dewbug.mjs / dewbug.wasm. Run `just language-service` or configure `dewdrop.dewbugWasmPath`.',
    );
  }
  const mod = await import(pathToFileURL(resolved).href);
  const wasmPath = resolved.replace(/\.mjs$/, '.wasm');
  const api = await mod.instantiate(fs.readFileSync(wasmPath));
  return { api, path: resolved };
}

/**
 * Encode a JS bindings array `[{ name, kind, value }]` into `in_tape_reter`'s
 * flat `(env_names: Uint8Array, env_meta: Uint32Array)` representation.
 * Each binding metadata record is 5 U32 words: [name_start, name_end, kind, lo32, hi32].
 */
export function encodeEvalEnv(bindings) {
  const nameBytes = [];
  const meta = [];
  for (const entry of bindings || []) {
    const start = nameBytes.length;
    const raw = encoder.encode(String(entry.name));
    for (let i = 0; i < raw.length; i++) nameBytes.push(raw[i]);
    const end = nameBytes.length;
    const kind = entry.kind >>> 0;
    const big = BigInt(entry.value ?? 0) & 0xffffffffffffffffn;
    const lo = Number(big & 0xffffffffn) >>> 0;
    const hi = Number((big >> 32n) & 0xffffffffn) >>> 0;
    meta.push(start, end, kind, lo, hi);
  }
  return {
    envNames: new Uint8Array(nameBytes),
    envMeta: meta,
  };
}

/**
 * Format an `in_tape_reter` `[err, kind, lo, hi]` result into a human-readable value + type.
 */
export function formatEvalResult(raw) {
  const [err, kind, lo, hi] = raw;
  if (err !== 0) {
    return {
      ok: false,
      error: EVAL_ERRORS.get(err) || `evaluation error (${err})`,
      code: err,
    };
  }
  const u64 = (BigInt(hi >>> 0) << 32n) | BigInt(lo >>> 0);
  const type = VALUE_KIND_NAMES.get(kind) || 'U64';
  let display;
  if (kind === 0) {
    display = '()';
  } else if (kind === 1) {
    display = u64 !== 0n ? 'true' : 'false';
  } else if (kind === 2) {
    display = String(Number(u64 & 0xffn));
  } else if (kind === 3) {
    display = String(lo | 0);
  } else if (kind === 4) {
    display = String(lo >>> 0);
  } else if (kind === 5) {
    const signed = u64 >= 0x8000000000000000n ? u64 - 0x10000000000000000n : u64;
    display = signed.toString();
  } else {
    display = u64.toString();
  }
  return { ok: true, result: display, type, kind, bits: u64 };
}

/**
 * Find the first executable line inside a Dew source file for a function (default: `main`).
 */
function findFunctionEntryLine(sourceText, fnName = 'main') {
  const lines = sourceText.split(/\r?\n/);
  const re = new RegExp(`\\bfn\\s+${fnName}\\b`);
  for (let i = 0; i < lines.length; i++) {
    if (re.test(lines[i])) {
      for (let j = i + 1; j < lines.length; j++) {
        const trimmed = lines[j].trim();
        if (!trimmed || trimmed.startsWith('//') || trimmed === '{') continue;
        if (trimmed === '}') return i + 1;
        return j + 1;
      }
      return i + 1;
    }
  }
  return 1;
}

/**
 * Extract simple `let` / `var` / `const` integer/bool declarations from Dew source for
 * initial static inspection when running uninstrumented Wasm.
 */
function scanSourceBindings(sourceText) {
  const found = [];
  const seen = new Set();
  const lines = sourceText.split(/\r?\n/);
  for (const line of lines) {
    const m = /^\s*(?:pub\s+)?(?:let|var|const)\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s*:\s*([A-Za-z0-9_]+))?\s*=\s*(-?(?:0x[0-9a-fA-F_]+|0b[01_]+|\d[0-9_]*)(?:u8|i32|u32|i64|u64)?|true|false)\s*;/.exec(line);
    if (!m) continue;
    const [, name, explicitTy, rawVal] = m;
    if (seen.has(name)) continue;
    seen.add(name);
    if (rawVal === 'true' || rawVal === 'false') {
      found.push({ name, kind: 1, value: rawVal === 'true' ? 1n : 0n });
      continue;
    }
    const suffixMatch = /(u8|i32|u32|i64|u64)$/.exec(rawVal);
    const numStr = (suffixMatch ? rawVal.slice(0, -suffixMatch[1].length) : rawVal).replace(/_/g, '');
    let kind = 4; // default U32
    const tyHint = suffixMatch ? suffixMatch[1] : (explicitTy || '').toLowerCase();
    if (tyHint === 'u8') kind = 2;
    else if (tyHint === 'i32') kind = 3;
    else if (tyHint === 'u32') kind = 4;
    else if (tyHint === 'i64') kind = 5;
    else if (tyHint === 'u64') kind = 6;
    else if (numStr.startsWith('-')) kind = 3;
    try {
      const val = BigInt(numStr);
      found.push({ name, kind, value: val });
    } catch {
      // ignore unparseable literal
    }
  }
  return found;
}

class WasiExit extends Error {
  constructor(code) {
    super(`exit(${code})`);
    this.code = code >>> 0;
  }
}

class DewRuntimeTrap extends Error {
  constructor(reason) {
    super(reason);
    this.status = 70;
  }
}

/**
 * Execute a Dewdrop `.wasm` binary (either linked WASI Preview 1 `_start` or unlinked
 * core `rt.*` module exporting `main`) in V8, capturing stdout, stderr, return value,
 * and traps.
 */
export async function runWasmTarget(wasmBytes, options = {}) {
  const args = options.args || [];
  const cwd = options.cwd || process.cwd();
  const stdoutChunks = [];
  const stderrChunks = [];

  const mod = await WebAssembly.compile(wasmBytes);
  const importsNeeded = WebAssembly.Module.imports(mod);
  const needsWasi = importsNeeded.some((imp) => imp.module === 'wasi_snapshot_preview1');
  const needsRt = importsNeeded.some((imp) => imp.module === 'rt');

  /** @type {WebAssembly.Memory | null} */
  let memory = null;
  const openFiles = new Map();
  let nextFd = 4;

  const argv = [options.programName || 'dewapp', ...args];
  const encodedArgs = argv.map((a) => {
    const raw = encoder.encode(String(a));
    const buf = new Uint8Array(raw.length + 1);
    buf.set(raw, 0);
    return buf;
  });

  const envEntries = Object.entries(options.env || {}).map(([k, v]) => {
    const raw = encoder.encode(`${k}=${v}`);
    const buf = new Uint8Array(raw.length + 1);
    buf.set(raw, 0);
    return buf;
  });

  const importObject = {};

  if (needsWasi) {
    const dv = () => new DataView(memory.buffer);
    const u8 = () => new Uint8Array(memory.buffer);
    importObject.wasi_snapshot_preview1 = {
      args_sizes_get(argcPtr, argvBufSizePtr) {
        let total = 0;
        for (const a of encodedArgs) total += a.length;
        dv().setUint32(argcPtr, encodedArgs.length, true);
        dv().setUint32(argvBufSizePtr, total, true);
        return 0;
      },
      args_get(argvPtr, argvBufPtr) {
        let off = argvBufPtr;
        for (let i = 0; i < encodedArgs.length; i++) {
          dv().setUint32(argvPtr + i * 4, off, true);
          u8().set(encodedArgs[i], off);
          off += encodedArgs[i].length;
        }
        return 0;
      },
      environ_sizes_get(cntPtr, szPtr) {
        let total = 0;
        for (const e of envEntries) total += e.length;
        dv().setUint32(cntPtr, envEntries.length, true);
        dv().setUint32(szPtr, total, true);
        return 0;
      },
      environ_get(envPtr, bufPtr) {
        let off = bufPtr;
        for (let i = 0; i < envEntries.length; i++) {
          dv().setUint32(envPtr + i * 4, off, true);
          u8().set(envEntries[i], off);
          off += envEntries[i].length;
        }
        return 0;
      },
      fd_prestat_get(fd, bufPtr) {
        if (fd !== 3) return 8;
        dv().setUint8(bufPtr, 0);
        dv().setUint32(bufPtr + 4, 1, true);
        return 0;
      },
      fd_prestat_dir_name(fd, pathPtr, pathLen) {
        if (fd !== 3 || pathLen < 1) return 8;
        u8()[pathPtr] = 47; // '/'
        return 0;
      },
      path_open(dirfd, _df, pathPtr, pathLen, _of, _rb, _ri, _ff, fdOut) {
        if (dirfd !== 3) return 8;
        const rel = decoder.decode(u8().subarray(pathPtr, pathPtr + pathLen)).replace(/^\/+/, '');
        const full = path.resolve(cwd, rel);
        try {
          const data = new Uint8Array(fs.readFileSync(full));
          const fd = nextFd++;
          openFiles.set(fd, { data, pos: 0 });
          dv().setUint32(fdOut, fd, true);
          return 0;
        } catch {
          return 44; // ENOENT
        }
      },
      fd_filestat_get(fd, bufPtr) {
        u8().fill(0, bufPtr, bufPtr + 64);
        if (fd === 3) {
          dv().setUint8(bufPtr + 16, 3);
          return 0;
        }
        const entry = openFiles.get(fd);
        if (!entry) return 8;
        dv().setUint8(bufPtr + 16, 4);
        dv().setBigUint64(bufPtr + 32, BigInt(entry.data.length), true);
        return 0;
      },
      fd_pread(fd, iovsPtr, iovsLen, offBig, nreadPtr) {
        const entry = openFiles.get(fd);
        if (!entry) return 8;
        let pos = Number(offBig);
        let total = 0;
        for (let i = 0; i < iovsLen; i++) {
          const ptr = dv().getUint32(iovsPtr + i * 8, true);
          const len = dv().getUint32(iovsPtr + i * 8 + 4, true);
          if (pos >= entry.data.length) break;
          const avail = Math.min(len, entry.data.length - pos);
          u8().set(entry.data.subarray(pos, pos + avail), ptr);
          pos += avail;
          total += avail;
        }
        dv().setUint32(nreadPtr, total, true);
        return 0;
      },
      fd_read(fd, iovsPtr, iovsLen, nreadPtr) {
        const entry = openFiles.get(fd);
        if (!entry) {
          dv().setUint32(nreadPtr, 0, true);
          return fd === 0 ? 0 : 8;
        }
        let total = 0;
        for (let i = 0; i < iovsLen; i++) {
          const ptr = dv().getUint32(iovsPtr + i * 8, true);
          const len = dv().getUint32(iovsPtr + i * 8 + 4, true);
          if (entry.pos >= entry.data.length) break;
          const avail = Math.min(len, entry.data.length - entry.pos);
          u8().set(entry.data.subarray(entry.pos, entry.pos + avail), ptr);
          entry.pos += avail;
          total += avail;
        }
        dv().setUint32(nreadPtr, total, true);
        return 0;
      },
      fd_write(fd, iovsPtr, iovsLen, nwrittenPtr) {
        if (fd !== 1 && fd !== 2) return 8;
        let total = 0;
        const target = fd === 1 ? stdoutChunks : stderrChunks;
        for (let i = 0; i < iovsLen; i++) {
          const ptr = dv().getUint32(iovsPtr + i * 8, true);
          const len = dv().getUint32(iovsPtr + i * 8 + 4, true);
          if (len > 0) {
            target.push(u8().slice(ptr, ptr + len));
            total += len;
          }
        }
        dv().setUint32(nwrittenPtr, total, true);
        return 0;
      },
      fd_close(fd) {
        return openFiles.delete(fd) ? 0 : 8;
      },
      fd_fdstat_get(fd, bufPtr) {
        u8().fill(0, bufPtr, bufPtr + 24);
        dv().setUint8(bufPtr, fd <= 2 ? 2 : fd === 3 ? 3 : 4);
        return 0;
      },
      clock_time_get(_cid, _prec, outPtr) {
        const ns = process.hrtime?.bigint ? process.hrtime.bigint() : BigInt(Math.floor(performance.now() * 1e6));
        dv().setBigUint64(outPtr, ns, true);
        return 0;
      },
      random_get(bufPtr, bufLen) {
        const slice = u8().subarray(bufPtr, bufPtr + bufLen);
        for (let i = 0; i < slice.length; i++) slice[i] = (Math.random() * 256) | 0;
        return 0;
      },
      proc_exit(code) {
        throw new WasiExit(code);
      },
    };
  }

  if (needsRt) {
    // Minimal checked runtime host for unlinked core Dewdrop Wasm objects.
    const slots = Array.from({ length: 80 }, () => ({ words: [], serial: 1, growable: true }));
    let top = 0;
    let recursion = 0;
    const rt = {
      mark: () => top,
      restore: (m) => {
        if (m < 0 || m > top) throw new DewRuntimeTrap('invalid scratch restore');
        for (let i = m; i < top; i++) {
          slots[i].words = [];
          slots[i].serial = (slots[i].serial + 1) & 0x1ffffff;
        }
        top = m;
      },
      recur_enter: () => {
        recursion += 1;
        if (recursion > 256) throw new DewRuntimeTrap('recursion depth limit exceeded');
      },
      recur_leave: () => {
        if (recursion > 0) recursion -= 1;
      },
      array: () => {
        if (top >= 80) throw new DewRuntimeTrap('activation scratch exhausted');
        const h = top++;
        slots[h].words = [];
        slots[h].growable = true;
        return h;
      },
      array_u8: () => rt.array(),
      array_length: (h) => (slots[h]?.words.length ?? 0) >>> 0,
      array_length64: (h) => ((slots[h]?.words.length ?? 0) >>> 1) >>> 0,
      get: (h, i) => {
        const s = slots[h];
        if (!s || i < 0 || i >= s.words.length) throw new DewRuntimeTrap('array index out of bounds');
        return s.words[i] >>> 0;
      },
      set: (h, i, v) => {
        const s = slots[h];
        if (!s || i < 0 || i >= s.words.length) throw new DewRuntimeTrap('array index out of bounds');
        s.words[i] = v >>> 0;
      },
      push: (h, v) => {
        const s = slots[h];
        if (!s) throw new DewRuntimeTrap('invalid array handle');
        s.words.push(v >>> 0);
      },
      get64: (h, i) => {
        const s = slots[h];
        const idx = i * 2;
        if (!s || idx < 0 || idx + 1 >= s.words.length) throw new DewRuntimeTrap('array index out of bounds');
        return (BigInt(s.words[idx + 1] >>> 0) << 32n) | BigInt(s.words[idx] >>> 0);
      },
      set64: (h, i, v) => {
        const s = slots[h];
        const idx = i * 2;
        if (!s || idx < 0 || idx + 1 >= s.words.length) throw new DewRuntimeTrap('array index out of bounds');
        const big = BigInt(v) & 0xffffffffffffffffn;
        s.words[idx] = Number(big & 0xffffffffn) >>> 0;
        s.words[idx + 1] = Number((big >> 32n) & 0xffffffffn) >>> 0;
      },
      push64: (h, v) => {
        const s = slots[h];
        if (!s) throw new DewRuntimeTrap('invalid array handle');
        const big = BigInt(v) & 0xffffffffffffffffn;
        s.words.push(Number(big & 0xffffffffn) >>> 0, Number((big >> 32n) & 0xffffffffn) >>> 0);
      },
      copy: (src) => {
        const dst = rt.array();
        slots[dst].words = slots[src] ? slots[src].words.slice() : [];
        return dst;
      },
      replace: (dst, src) => {
        if (!slots[dst] || !slots[src]) throw new DewRuntimeTrap('invalid array handle');
        slots[dst].words = slots[src].words.slice();
      },
      borrow_array: (h) => (BigInt((slots[h]?.serial ?? 1) << 7 | (h & 0x7f)) << 32n),
      view_len: (ref) => rt.array_length(Number((BigInt(ref) >> 32n) & 0x7fn)),
      view_len64: (ref) => rt.array_length64(Number((BigInt(ref) >> 32n) & 0x7fn)),
      view_get: (ref, i) => rt.get(Number((BigInt(ref) >> 32n) & 0x7fn), i),
      view_get64: (ref, i) => rt.get64(Number((BigInt(ref) >> 32n) & 0x7fn), i),
      view_set: (ref, i, v) => rt.set(Number((BigInt(ref) >> 32n) & 0x7fn), i, v),
      view_set64: (ref, i, v) => rt.set64(Number((BigInt(ref) >> 32n) & 0x7fn), i, v),
      view_push: (ref, v) => rt.push(Number((BigInt(ref) >> 32n) & 0x7fn), v),
      view_push64: (ref, v) => rt.push64(Number((BigInt(ref) >> 32n) & 0x7fn), v),
      div: (l, r, signed) => {
        if (r === 0) throw new DewRuntimeTrap('division by zero');
        return signed ? Math.trunc((l | 0) / (r | 0)) | 0 : Math.floor((l >>> 0) / (r >>> 0)) >>> 0;
      },
      rem: (l, r, signed) => {
        if (r === 0) throw new DewRuntimeTrap('remainder by zero');
        return signed ? ((l | 0) % (r | 0)) | 0 : ((l >>> 0) % (r >>> 0)) >>> 0;
      },
      power: (b, e, signed) => {
        if (signed && (e | 0) < 0) throw new DewRuntimeTrap('negative exponent');
        return Math.pow(signed ? (b | 0) : (b >>> 0), e >>> 0) | 0;
      },
      power64: (b, e, signed) => {
        if (signed && e < 0n) throw new DewRuntimeTrap('negative exponent');
        let res = 1n;
        let base = b;
        let exp = e;
        while (exp > 0n) {
          if (exp & 1n) res = (res * base) & 0xffffffffffffffffn;
          base = (base * base) & 0xffffffffffffffffn;
          exp >>= 1n;
        }
        return res;
      },
      numeric_trap: (reason) => {
        throw new DewRuntimeTrap(`checked numeric trap (${reason})`);
      },
      assert: (cond) => {
        if (!cond) throw new DewRuntimeTrap('assertion failed');
      },
    };
    importObject.rt = rt;
  }

  const instance = await WebAssembly.instantiate(mod, importObject);
  memory = instance.exports.memory || instance.exports.$scratch || null;

  let exitCode = 0;
  let returnValue = null;
  let trapMessage = null;
  try {
    if (typeof instance.exports._start === 'function') {
      instance.exports._start();
    } else if (typeof instance.exports.main === 'function') {
      const r = instance.exports.main();
      if (r !== undefined) {
        returnValue = r;
        exitCode = typeof r === 'bigint' ? Number(r & 0xffn) : Number(r) & 0xff;
      }
    } else {
      throw new Error('Wasm module exports neither `_start` nor `main`');
    }
  } catch (err) {
    if (err instanceof WasiExit) {
      exitCode = err.code;
    } else if (err instanceof DewRuntimeTrap) {
      exitCode = 70;
      trapMessage = err.message;
    } else {
      exitCode = 70;
      trapMessage = err.message || String(err);
    }
  }

  const join = (chunks) => {
    let total = 0;
    for (const c of chunks) total += c.length;
    const out = new Uint8Array(total);
    let off = 0;
    for (const c of chunks) {
      out.set(c, off);
      off += c.length;
    }
    return decoder.decode(out);
  };

  return {
    exitCode,
    returnValue,
    trapMessage,
    stdout: join(stdoutChunks),
    stderr: join(stderrChunks),
    memoryBytes: memory ? memory.buffer.byteLength : 0,
    exports: Object.keys(instance.exports),
  };
}

/**
 * Stateful DAP session backed by `dewbug.wasm` + `dewdrop.wasm`.
 */
export class DewbugWasmSession {
  constructor(dewbugApi, sendFn) {
    this.dewbug = dewbugApi;
    this.send = sendFn;
    this.seq = 1;
    this.state = 0; // 0=init, 1=launched, 2=stopped, 3=terminated
    this.launchConfig = null;
    this.wasmBytes = null;
    this.elfBytes = null;
    this.sourceFiles = []; // [{ path, text, fingerprintHex }]
    this.breakpoints = new Map(); // filePath -> [{ id, line, verified, condition, hitCondition, hits }]
    this.nextBpId = 1;
    this.currentFrame = { id: 1, name: 'main', path: '', line: 1, column: 1 };
    this.bindings = [];
    this.lastRun = null;
    this.hasExecuted = false;
  }

  emitEvent(event, body = {}) {
    this.send({ seq: this.seq++, type: 'event', event, body });
  }

  emitResponse(request, success, body = undefined, message = undefined) {
    const resp = {
      seq: this.seq++,
      type: 'response',
      request_seq: request.seq,
      success,
      command: request.command,
    };
    if (body !== undefined) resp.body = body;
    if (message !== undefined) resp.message = message;
    this.send(resp);
  }

  async handleRequest(req) {
    const cmd = req.command;
    try {
      switch (cmd) {
        case 'initialize':
          return this.onInitialize(req);
        case 'launch':
          return await this.onLaunch(req);
        case 'setBreakpoints':
          return this.onSetBreakpoints(req);
        case 'setExceptionBreakpoints':
          return this.emitResponse(req, true, { breakpoints: [] });
        case 'configurationDone':
          return await this.onConfigurationDone(req);
        case 'threads':
          return this.emitResponse(req, true, {
            threads: [{ id: 1, name: 'main (dewbug-wasm)' }],
          });
        case 'stackTrace':
          return this.onStackTrace(req);
        case 'scopes':
          return this.onScopes(req);
        case 'variables':
          return this.onVariables(req);
        case 'evaluate':
          return this.onEvaluate(req);
        case 'continue':
        case 'next':
        case 'stepIn':
        case 'stepOut':
          return await this.onStepOrContinue(req);
        case 'dewdrop/tasks':
          return this.emitResponse(req, true, {
            tasks: [
              {
                id: '1',
                parentId: '0',
                state: this.hasExecuted ? 'joined' : 'running',
                threadId: 1,
                source: this.currentFrame.path
                  ? { name: path.basename(this.currentFrame.path), path: this.currentFrame.path }
                  : null,
                line: this.currentFrame.line,
                result: this.lastRun?.returnValue != null ? String(this.lastRun.returnValue) : null,
              },
            ],
            droppedHistory: '0',
          });
        case 'dewdrop/selectTask':
          return this.emitResponse(req, true, {
            source: this.currentFrame.path
              ? { name: path.basename(this.currentFrame.path), path: this.currentFrame.path }
              : null,
            line: this.currentFrame.line,
          });
        case 'terminate':
        case 'disconnect':
          this.state = 3;
          this.emitResponse(req, true);
          this.emitEvent('terminated', {});
          return;
        default:
          return this.emitResponse(req, false, undefined, `Unsupported DAP command: ${cmd}`);
      }
    } catch (err) {
      this.emitResponse(req, false, undefined, err.message || String(err));
    }
  }

  onInitialize(req) {
    this.emitResponse(req, true, {
      supportsConfigurationDoneRequest: true,
      supportsEvaluateForHovers: true,
      supportsConditionalBreakpoints: true,
      supportsHitConditionalBreakpoints: true,
      supportsTerminateRequest: true,
      supportsSteppingGranularity: true,
    });
    this.emitEvent('initialized', {});
  }

  async onLaunch(req) {
    const args = req.arguments || {};
    this.launchConfig = args;
    this.sourceFiles = [];
    this.bindings = [];
    this.lastRun = null;
    this.hasExecuted = false;

    const cwd = args.cwd || process.cwd();
    const rawSources = Array.isArray(args.sources) ? args.sources : [];
    const program = args.program ? path.resolve(cwd, args.program) : '';

    // Collect any explicit .dew sources (or if program itself is a .dew file)
    const dewPaths = [];
    for (const s of rawSources) {
      const abs = path.resolve(cwd, s);
      if (fs.existsSync(abs)) dewPaths.push(abs);
    }
    if (dewPaths.length === 0 && program.endsWith('.dew') && fs.existsSync(program)) {
      dewPaths.push(program);
    }

    for (const sp of dewPaths) {
      const text = fs.readFileSync(sp, 'utf8');
      const fp = this.dewbug.dewbug_fnv1a64(encoder.encode(text));
      const fpHex = (BigInt(fp[1] >>> 0) << 32n | BigInt(fp[0] >>> 0)).toString(16).padStart(16, '0');
      this.sourceFiles.push({ path: sp, text, fingerprintHex: fpHex });
      for (const b of scanSourceBindings(text)) {
        this.bindings.push(b);
      }
    }

    // Compile via dewdrop.wasm when requested or when no prebuilt .wasm exists yet
    if ((args.build || program.endsWith('.dew') || (dewPaths.length > 0 && (!program || !fs.existsSync(program))))) {
      if (dewPaths.length === 0) {
        return this.emitResponse(req, false, undefined, 'No Dew source files provided to build with dewdrop.wasm.');
      }
      const virtualFiles = {};
      const usedNames = new Set();
      const compilerArgs = ['-Dtarget=wasm32-wasi', '--opt=debug', '--debug-info=line'];
      for (const sf of this.sourceFiles) {
        let rel = cwd ? path.relative(cwd, sf.path).replace(/\\/g, '/') : '';
        if (!rel || rel.startsWith('..') || path.isAbsolute(rel)) {
          rel = path.basename(sf.path);
        }
        let uniqueName = rel;
        let suffix = 1;
        while (usedNames.has(uniqueName)) {
          uniqueName = `ext_${suffix++}/${path.basename(rel)}`;
        }
        usedNames.add(uniqueName);
        virtualFiles[uniqueName] = sf.text;
        compilerArgs.push(uniqueName);
      }
      const compilerWasm = args.compilerWasm || resolveCompilerWasmPath();
      const compiled = await compileWithWasm({
        args: compilerArgs,
        files: virtualFiles,
        preopenDir: cwd,
        wasmSource: compilerWasm || undefined,
      });
      if (compiled.exitCode !== 0) {
        this.emitEvent('output', {
          category: 'stderr',
          output: compiled.stderr || 'dewdrop.wasm compilation failed\n',
        });
        return this.emitResponse(
          req,
          false,
          undefined,
          compiled.diagnostics[0]?.message || compiled.stderr.trim() || 'dewdrop.wasm build failed',
        );
      }
      this.wasmBytes = compiled.artifact;
      if (program && program.endsWith('.wasm')) {
        fs.mkdirSync(path.dirname(program), { recursive: true });
        fs.writeFileSync(program, this.wasmBytes);
      }
      this.emitEvent('output', {
        category: 'console',
        output: `[dewbug-wasm] compiled ${this.sourceFiles.length} file(s) with dewdrop.wasm (${this.wasmBytes.length} B in ${compiled.elapsedMs.toFixed(1)} ms)\n`,
      });
    } else if (program && fs.existsSync(program)) {
      const bytes = new Uint8Array(fs.readFileSync(program));
      if (bytes.length >= 4 && bytes[0] === 0x00 && bytes[1] === 0x61 && bytes[2] === 0x73 && bytes[3] === 0x6d) {
        this.wasmBytes = bytes;
      } else if (bytes.length >= 4 && bytes[0] === 0x7f && bytes[1] === 0x45 && bytes[2] === 0x4c && bytes[3] === 0x46) {
        this.elfBytes = bytes;
      } else {
        return this.emitResponse(req, false, undefined, `Unsupported executable format for dewbug-wasm: ${program}`);
      }
    } else {
      return this.emitResponse(req, false, undefined, `Target program not found: ${program}`);
    }

    // Verify embedded dew.debug.sources via dewbug.wasm
    if (this.wasmBytes) {
      const sec = this.dewbug.dewbug_wasm_custom_section(this.wasmBytes, 'dew.debug.sources');
      if (sec[0] === 1) {
        const payload = this.wasmBytes.subarray(sec[1], sec[2]);
        const decoded = this.dewbug.dewbug_decode_sources(payload);
        if (decoded[0] === 0 && decoded.length >= 5 && this.sourceFiles.length === 0) {
          const p = decoder.decode(payload.subarray(decoded[1], decoded[2]));
          const full = path.resolve(cwd, p);
          if (fs.existsSync(full)) {
            const text = fs.readFileSync(full, 'utf8');
            this.sourceFiles.push({ path: full, text, fingerprintHex: '' });
            for (const b of scanSourceBindings(text)) this.bindings.push(b);
          }
        }
      }
    }

    const primary = this.sourceFiles[0];
    this.currentFrame = {
      id: 1,
      name: 'main',
      path: primary ? primary.path : program,
      line: primary ? findFunctionEntryLine(primary.text, 'main') : 1,
      column: 1,
    };
    this.state = 1;
    this.emitResponse(req, true);
    this.reverifyBreakpoints();
  }

  verifyBreakpoint(srcPath, line) {
    if (this.elfBytes && srcPath) {
      const pcs = this.dewbug.dewbug_elf_line_to_pcs(this.elfBytes, path.basename(srcPath), line);
      const verified = pcs.length > 0;
      return {
        verified,
        message: verified ? undefined : 'No executable PC mapped to this line in DWARF .debug_line',
      };
    }
    const entryPath = this.currentFrame?.path ? path.resolve(this.currentFrame.path) : '';
    const entryLine = this.currentFrame?.line || 1;
    const verified = Boolean(entryPath && srcPath === entryPath && line === entryLine);
    return {
      verified,
      message: verified
        ? undefined
        : 'Mid-function breakpoints require native dewbug (install Dewdrop from https://dewdrop.sh/downloads and use debuggerBackend: "dewbug").',
    };
  }

  reverifyBreakpoints() {
    for (const [srcPath, list] of this.breakpoints.entries()) {
      for (const bp of list) {
        const check = this.verifyBreakpoint(srcPath, bp.line);
        if (check.verified !== bp.verified || check.message !== bp.message) {
          bp.verified = check.verified;
          bp.message = check.message;
          this.emitEvent('breakpoint', {
            reason: 'changed',
            breakpoint: {
              id: bp.id,
              line: bp.line,
              verified: bp.verified,
              ...(bp.source ? { source: bp.source } : {}),
              ...(bp.message ? { message: bp.message } : {}),
            },
          });
        }
      }
    }
  }

  onSetBreakpoints(req) {
    const args = req.arguments || {};
    const srcPath = args.source?.path ? path.resolve(args.source.path) : '';
    const requested = Array.isArray(args.breakpoints)
      ? args.breakpoints
      : (Array.isArray(args.lines) ? args.lines.map((line) => ({ line })) : []);

    const list = [];
    for (const bp of requested) {
      const line = Math.max(1, Number(bp.line) || 1);
      const { verified, message } = this.verifyBreakpoint(srcPath, line);
      const record = {
        id: this.nextBpId++,
        line,
        verified,
        condition: bp.condition || '',
        hitCondition: bp.hitCondition || '',
        hits: 0,
        source: args.source,
        ...(message ? { message } : {}),
      };
      list.push(record);
    }
    if (srcPath) this.breakpoints.set(srcPath, list);
    this.emitResponse(req, true, {
      breakpoints: list.map(({ id, line, verified, message, source }) => ({
        id,
        line,
        verified,
        ...(source ? { source } : {}),
        ...(message ? { message } : {}),
      })),
    });
  }

  async onConfigurationDone(req) {
    this.emitResponse(req, true);
    const stopOnEntry = Boolean(this.launchConfig?.stopOnEntry);
    const bpHit = this.checkBreakpointAtCurrentLine();
    if (stopOnEntry || bpHit) {
      this.state = 2;
      this.emitEvent('stopped', {
        reason: stopOnEntry ? 'entry' : 'breakpoint',
        threadId: 1,
        allThreadsStopped: true,
      });
      return;
    }
    await this.executeTarget();
  }

  checkBreakpointAtCurrentLine() {
    const bps = this.breakpoints.get(this.currentFrame.path) || [];
    for (const bp of bps) {
      if (!bp.verified) continue;
      if (bp.line !== this.currentFrame.line) continue;
      bp.hits += 1;
      if (bp.hitCondition) {
        const match = this.dewbug.dewbug_hit_filter(bp.hitCondition, bp.hits);
        if (match === 0) continue;
      }
      if (bp.condition) {
        const { envNames, envMeta } = encodeEvalEnv(this.bindings);
        const raw = this.dewbug.dewbug_eval_expr(bp.condition, envNames, envMeta);
        const res = formatEvalResult(raw);
        if (!res.ok || res.result === 'false' || res.result === '0') continue;
      }
      return bp;
    }
    return null;
  }

  async onStepOrContinue(req) {
    this.emitResponse(req, true, req.command === 'continue' ? { allThreadsContinued: true } : undefined);
    this.emitEvent('continued', { threadId: 1, allThreadsContinued: true });
    await this.executeTarget();
  }

  async executeTarget() {
    if (this.hasExecuted) {
      this.emitEvent('exited', { exitCode: this.lastRun?.exitCode ?? 0 });
      this.emitEvent('terminated', {});
      this.state = 3;
      return;
    }
    this.hasExecuted = true;
    if (!this.wasmBytes) {
      this.emitEvent('output', {
        category: 'console',
        output: '[dewbug-wasm] ELF binary loaded for DWARF/expression inspection (live native ptrace requires native dewbug).\n',
      });
      this.emitEvent('exited', { exitCode: 0 });
      this.emitEvent('terminated', {});
      this.state = 3;
      return;
    }
    const run = await runWasmTarget(this.wasmBytes, {
      args: this.launchConfig?.args || [],
      env: this.launchConfig?.env || {},
      cwd: this.launchConfig?.cwd || process.cwd(),
      programName: path.basename(this.launchConfig?.program || 'dewapp.wasm'),
    });
    this.lastRun = run;
    if (run.returnValue != null) {
      this.bindings.push({
        name: '__result',
        kind: typeof run.returnValue === 'bigint' ? 6 : 4,
        value: BigInt(run.returnValue),
      });
    }
    if (run.stdout) {
      this.emitEvent('output', { category: 'stdout', output: run.stdout });
    }
    if (run.stderr) {
      this.emitEvent('output', { category: 'stderr', output: run.stderr });
    }
    if (run.trapMessage) {
      this.emitEvent('output', {
        category: 'stderr',
        output: `[dewbug-wasm] trapped (exit 70): ${run.trapMessage}\n`,
      });
    } else if (run.returnValue != null) {
      this.emitEvent('output', {
        category: 'console',
        output: `[dewbug-wasm] main() returned ${run.returnValue} (exit ${run.exitCode})\n`,
      });
    }
    this.emitEvent('exited', { exitCode: run.exitCode });
    this.emitEvent('terminated', {});
    this.state = 3;
  }

  onStackTrace(req) {
    const frame = {
      id: this.currentFrame.id,
      name: this.currentFrame.name,
      line: this.currentFrame.line,
      column: this.currentFrame.column,
      ...(this.currentFrame.path
        ? { source: { name: path.basename(this.currentFrame.path), path: this.currentFrame.path } }
        : {}),
    };
    this.emitResponse(req, true, { stackFrames: [frame], totalFrames: 1 });
  }

  onScopes(req) {
    this.emitResponse(req, true, {
      scopes: [
        { name: 'Locals', variablesReference: 1, expensive: false },
        { name: 'Wasm Runtime', variablesReference: 2, expensive: false },
      ],
    });
  }

  onVariables(req) {
    const ref = req.arguments?.variablesReference;
    if (ref === 1) {
      const vars = this.bindings.map((b) => {
        const formatted = formatEvalResult([
          0,
          b.kind,
          Number(BigInt(b.value) & 0xffffffffn) >>> 0,
          Number((BigInt(b.value) >> 32n) & 0xffffffffn) >>> 0,
        ]);
        return {
          name: b.name,
          value: formatted.result,
          type: formatted.type,
          variablesReference: 0,
        };
      });
      return this.emitResponse(req, true, { variables: vars });
    }
    if (ref === 2) {
      const vars = [
        { name: 'engine', value: 'dewbug.wasm (V8)', type: 'String', variablesReference: 0 },
        {
          name: 'wasmSizeBytes',
          value: String(this.wasmBytes ? this.wasmBytes.length : 0),
          type: 'U32',
          variablesReference: 0,
        },
        {
          name: 'sources',
          value: String(this.sourceFiles.length),
          type: 'U32',
          variablesReference: 0,
        },
      ];
      if (this.lastRun) {
        vars.push({ name: 'exitCode', value: String(this.lastRun.exitCode), type: 'U32', variablesReference: 0 });
        vars.push({ name: 'memoryBytes', value: String(this.lastRun.memoryBytes), type: 'U32', variablesReference: 0 });
      }
      return this.emitResponse(req, true, { variables: vars });
    }
    this.emitResponse(req, true, { variables: [] });
  }

  onEvaluate(req) {
    const expr = String(req.arguments?.expression || '').trim();
    if (!expr) {
      return this.emitResponse(req, false, undefined, 'Empty expression');
    }
    const { envNames, envMeta } = encodeEvalEnv(this.bindings);
    const raw = this.dewbug.dewbug_eval_expr(expr, envNames, envMeta);
    const evaluated = formatEvalResult(raw);
    if (!evaluated.ok) {
      return this.emitResponse(req, false, undefined, evaluated.error);
    }
    this.emitResponse(req, true, {
      result: evaluated.result,
      type: evaluated.type,
      variablesReference: 0,
    });
  }
}

function encodeDapFrame(message) {
  const payload = Buffer.from(JSON.stringify(message), 'utf8');
  const header = Buffer.from(`Content-Length: ${payload.length}\r\n\r\n`, 'ascii');
  return Buffer.concat([header, payload]);
}

async function runStdioDapServer() {
  const { api } = await loadDewbugWasm();
  const session = new DewbugWasmSession(api, (msg) => {
    process.stdout.write(encodeDapFrame(msg));
  });

  let buffer = Buffer.alloc(0);
  let queue = Promise.resolve();

  function drain() {
    while (buffer.length > 0) {
      const parsed = api.dewbug_dap_parse_frame(new Uint8Array(buffer), 0);
      if (parsed.status === 1) {
        // Need more bytes
        return;
      }
      if (parsed.status !== 0) {
        process.stderr.write(`[dewbug-wasm] DAP framing error status=${parsed.status}\n`);
        process.exit(2);
      }
      const bodyStr = buffer.subarray(parsed.body_start, parsed.body_end).toString('utf8');
      buffer = buffer.subarray(parsed.next_cursor);
      let req;
      try {
        req = JSON.parse(bodyStr);
      } catch (err) {
        process.stderr.write(`[dewbug-wasm] invalid JSON DAP payload: ${err.message}\n`);
        continue;
      }
      queue = queue.then(async () => {
        await session.handleRequest(req);
        if (req.command === 'disconnect') {
          process.exit(0);
        }
      });
    }
  }

  process.stdin.on('data', (chunk) => {
    buffer = buffer.length === 0 ? chunk : Buffer.concat([buffer, chunk]);
    drain();
  });
  process.stdin.on('end', () => {
    queue.then(() => process.exit(0));
  });
}

const isMain = process.argv[1] && path.resolve(process.argv[1]) === __filename;
if (isMain) {
  runStdioDapServer().catch((err) => {
    process.stderr.write(`[dewbug-wasm] fatal: ${err.message}\n`);
    process.exit(1);
  });
}
