#!/usr/bin/env node
/**
 * Zero-dependency WASI Preview 1 host for the self-hosted Dewdrop compiler (`dewdrop.wasm`).
 *
 * Runs `dewdrop.wasm` directly in V8 / Node.js without Wasmtime or Python:
 *   - Supports in-memory virtual files (ideal for LSP unsaved buffers & instant checking)
 *   - Supports disk preopen directories (for workspace builds & CLI invocation)
 *   - Caches compiled `WebAssembly.Module` instances for fast repeated compiles
 *   - Parses Dewdrop stderr diagnostics into structured `{ severity, message, file, line, col }`
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const encoder = new TextEncoder();
const decoder = new TextDecoder('utf-8');

const ESUCCESS = 0;
const EBADF = 8;
const ENOENT = 44;

class WasiExit extends Error {
  constructor(code) {
    super(`WASI proc_exit(${code})`);
    this.code = code >>> 0;
  }
}

/** @type {Map<string, WebAssembly.Module>} */
const moduleCache = new Map();

/**
 * Resolve the path to `dewdrop.wasm`.
 * Search order:
 *   1. explicitPath / DEWDROP_COMPILER_WASM env var
 *   2. co-located in `editors/vscode/server/dewdrop.wasm` (shipped VSIX / release bundle)
 *   3. repository `build/language-service/dewdrop.wasm` (local checkout)
 *   4. repository `build/dewdrop.wasm`
 *
 * @param {string | undefined} [explicitPath]
 * @returns {string | null}
 */
export function resolveCompilerWasmPath(explicitPath) {
  const candidates = [];
  if (explicitPath) candidates.push(path.resolve(explicitPath));
  if (process.env.DEWDROP_COMPILER_WASM) {
    candidates.push(path.resolve(process.env.DEWDROP_COMPILER_WASM));
  }
  candidates.push(path.resolve(__dirname, 'dewdrop.wasm'));
  candidates.push(path.resolve(__dirname, '../../../build/language-service/dewdrop.wasm'));
  candidates.push(path.resolve(__dirname, '../../../build/dewdrop.wasm'));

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
 * Compile (and cache) the `WebAssembly.Module` for `dewdrop.wasm`.
 *
 * @param {string | Uint8Array | Buffer | WebAssembly.Module} [source]
 * @returns {Promise<{ module: WebAssembly.Module; path: string | null }>}
 */
export async function loadCompilerWasm(source) {
  if (source instanceof WebAssembly.Module) {
    return { module: source, path: null };
  }
  if (source instanceof Uint8Array || Buffer.isBuffer(source)) {
    const mod = await WebAssembly.compile(source);
    return { module: mod, path: null };
  }
  const resolved = resolveCompilerWasmPath(typeof source === 'string' ? source : undefined);
  if (!resolved) {
    throw new Error(
      'Unable to locate dewdrop.wasm. Run `just language-service` or configure `dewdrop.compilerWasmPath`.',
    );
  }
  const stat = fs.statSync(resolved);
  const cacheKey = `${resolved}:${stat.mtimeMs}:${stat.size}`;
  let mod = moduleCache.get(cacheKey);
  if (!mod) {
    const bytes = fs.readFileSync(resolved);
    mod = await WebAssembly.compile(bytes);
    moduleCache.set(cacheKey, mod);
  }
  return { module: mod, path: resolved };
}

function normalizeVirtualKey(rawPath) {
  let clean = String(rawPath || '').replace(/\\/g, '/');
  while (clean.startsWith('./')) clean = clean.slice(2);
  while (clean.startsWith('/')) clean = clean.slice(1);
  return clean;
}

function concatChunks(chunks) {
  if (chunks.length === 0) return new Uint8Array(0);
  if (chunks.length === 1) return chunks[0];
  let total = 0;
  for (const c of chunks) total += c.length;
  const out = new Uint8Array(total);
  let off = 0;
  for (const c of chunks) {
    out.set(c, off);
    off += c.length;
  }
  return out;
}

/**
 * Parse Dewdrop compiler stderr output into structured diagnostic records.
 *
 * Recognizes blocks such as:
 *   error: message text
 *     --> path/to/file.dew:12:5
 *   warning: message text
 *     --> path/to/file.dew:12:5
 *
 * @param {string} stderrText
 * @returns {Array<{ severity: 'error' | 'warning'; message: string; file: string; line: number; col: number }>}
 */
export function parseCompilerDiagnostics(stderrText) {
  const results = [];
  if (!stderrText) return results;
  const lines = stderrText.split(/\r?\n/);
  let pending = null;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const headMatch = /^(?:dewdrop:\s*)?(warning|error)(?:\[[^\]]+\])?:\s*(.+)$/i.exec(line);
    if (headMatch) {
      if (pending) results.push(pending);
      pending = {
        severity: headMatch[1].toLowerCase() === 'warning' ? 'warning' : 'error',
        message: headMatch[2].trim(),
        file: '',
        line: 0,
        col: 0,
      };
      continue;
    }
    const dewdropMatch = /^dewdrop:\s+(.+)$/.exec(line);
    if (dewdropMatch) {
      if (pending) results.push(pending);
      const msg = dewdropMatch[1].trim();
      const isWarn = /^warning\b/i.test(msg);
      pending = {
        severity: isWarn ? 'warning' : 'error',
        message: msg,
        file: '',
        line: 0,
        col: 0,
      };
      continue;
    }
    const locMatch = /^\s*-->\s+(.+):(\d+):(\d+)\s*$/.exec(line);
    if (locMatch) {
      const file = locMatch[1];
      const lineNum = Math.max(0, Number.parseInt(locMatch[2], 10) - 1);
      const colNum = Math.max(0, Number.parseInt(locMatch[3], 10) - 1);
      if (pending && !pending.file) {
        pending.file = file;
        pending.line = lineNum;
        pending.col = colNum;
        results.push(pending);
        pending = null;
      } else {
        results.push({
          severity: 'error',
          message: 'Compiler error',
          file,
          line: lineNum,
          col: colNum,
        });
      }
    }
  }
  if (pending) results.push(pending);
  return results;
}

/**
 * Invoke the self-hosted `dewdrop.wasm` compiler in-process.
 *
 * @param {{
 *   args?: string[];
 *   files?: Record<string, string | Uint8Array>;
 *   preopenDir?: string;
 *   wasmSource?: string | Uint8Array | Buffer | WebAssembly.Module;
 * }} options
 * @returns {Promise<{
 *   exitCode: number;
 *   artifact: Uint8Array;
 *   stderr: string;
 *   diagnostics: Array<{ severity: 'error' | 'warning'; message: string; file: string; line: number; col: number }>;
 *   elapsedMs: number;
 * }>}
 */
export async function compileWithWasm(options = {}) {
  const startMs = performance.now();
  const { module: wasmModule } = await loadCompilerWasm(options.wasmSource);

  const virtualMap = new Map();
  if (options.files) {
    for (const [k, v] of Object.entries(options.files)) {
      const bytes = typeof v === 'string' ? encoder.encode(v) : new Uint8Array(v);
      virtualMap.set(normalizeVirtualKey(k), bytes);
    }
  }
  const preopenRoot = options.preopenDir
    ? (() => {
        const resolved = path.resolve(options.preopenDir);
        try {
          return fs.realpathSync(resolved);
        } catch {
          return resolved;
        }
      })()
    : null;

  const argv = ['dewdrop', ...(options.args || [])];
  const encodedArgs = argv.map((a) => {
    const raw = encoder.encode(String(a));
    const buf = new Uint8Array(raw.length + 1);
    buf.set(raw, 0);
    buf[raw.length] = 0;
    return buf;
  });

  /** @type {Map<number, Uint8Array>} */
  const openFiles = new Map();
  let nextFd = 4;
  /** @type {Uint8Array[]} */
  const stdoutChunks = [];
  /** @type {Uint8Array[]} */
  const stderrChunks = [];

  /** @type {WebAssembly.Memory | null} */
  let memory = null;

  function view() {
    return new DataView(memory.buffer);
  }
  function u8() {
    return new Uint8Array(memory.buffer);
  }

  function readFileBytes(relPath) {
    const norm = normalizeVirtualKey(relPath);
    if (virtualMap.has(norm)) {
      return virtualMap.get(norm);
    }
    if (preopenRoot) {
      const candidate = path.resolve(preopenRoot, norm);
      // Prevent escaping preopen root (including via symlinks)
      const rel = path.relative(preopenRoot, candidate);
      if (
        rel !== '..' &&
        !rel.startsWith('..' + path.sep) &&
        !rel.startsWith('../') &&
        !rel.startsWith('..\\') &&
        !path.isAbsolute(rel)
      ) {
        try {
          const realCandidate = fs.realpathSync(candidate);
          const realRel = path.relative(preopenRoot, realCandidate);
          if (
            realRel !== '..' &&
            !realRel.startsWith('..' + path.sep) &&
            !realRel.startsWith('../') &&
            !realRel.startsWith('..\\') &&
            !path.isAbsolute(realRel) &&
            fs.statSync(realCandidate).isFile()
          ) {
            return new Uint8Array(fs.readFileSync(realCandidate));
          }
        } catch {
          return null;
        }
      }
    }
    return null;
  }

  const wasi = {
    args_sizes_get(argcPtr, argvBufSizePtr) {
      const dv = view();
      let totalBytes = 0;
      for (const a of encodedArgs) totalBytes += a.length;
      dv.setUint32(argcPtr, encodedArgs.length, true);
      dv.setUint32(argvBufSizePtr, totalBytes, true);
      return ESUCCESS;
    },

    args_get(argvPtr, argvBufPtr) {
      const dv = view();
      const mem = u8();
      let strOff = argvBufPtr;
      for (let i = 0; i < encodedArgs.length; i++) {
        dv.setUint32(argvPtr + i * 4, strOff, true);
        mem.set(encodedArgs[i], strOff);
        strOff += encodedArgs[i].length;
      }
      return ESUCCESS;
    },

    fd_prestat_get(fd, bufPtr) {
      if (fd !== 3) return EBADF;
      const dv = view();
      dv.setUint8(bufPtr, 0); // __WASI_PREOPENTYPE_DIR
      dv.setUint32(bufPtr + 4, 1, true); // pr_name_len ("/")
      return ESUCCESS;
    },

    path_open(
      dirfd,
      _dirflags,
      pathPtr,
      pathLen,
      _oflags,
      _fsRightsBase,
      _fsRightsInheriting,
      _fdflags,
      openedFdPtr,
    ) {
      if (dirfd !== 3) return EBADF;
      const relPath = decoder.decode(u8().subarray(pathPtr, pathPtr + pathLen));
      const data = readFileBytes(relPath);
      if (!data) return ENOENT;
      const fd = nextFd++;
      openFiles.set(fd, data);
      view().setUint32(openedFdPtr, fd, true);
      return ESUCCESS;
    },

    fd_filestat_get(fd, bufPtr) {
      const dv = view();
      const mem = u8();
      mem.fill(0, bufPtr, bufPtr + 64);
      if (fd === 3) {
        dv.setUint8(bufPtr + 16, 3); // DIRECTORY
        dv.setBigUint64(bufPtr + 24, 1n, true);
        return ESUCCESS;
      }
      const data = openFiles.get(fd);
      if (!data) return EBADF;
      dv.setUint8(bufPtr + 16, 4); // REGULAR_FILE
      dv.setBigUint64(bufPtr + 24, 1n, true);
      dv.setBigUint64(bufPtr + 32, BigInt(data.length), true);
      return ESUCCESS;
    },

    fd_pread(fd, iovsPtr, iovsLen, offsetBig, nreadPtr) {
      const data = openFiles.get(fd);
      if (!data) return EBADF;
      const dv = view();
      const mem = u8();
      let pos = Number(offsetBig);
      let total = 0;
      for (let i = 0; i < iovsLen; i++) {
        const ptr = dv.getUint32(iovsPtr + i * 8, true);
        const len = dv.getUint32(iovsPtr + i * 8 + 4, true);
        if (pos >= data.length) break;
        const avail = Math.min(len, data.length - pos);
        if (avail > 0) {
          mem.set(data.subarray(pos, pos + avail), ptr);
          pos += avail;
          total += avail;
        }
      }
      dv.setUint32(nreadPtr, total, true);
      return ESUCCESS;
    },

    fd_close(fd) {
      if (openFiles.delete(fd)) return ESUCCESS;
      return EBADF;
    },

    fd_write(fd, iovsPtr, iovsLen, nwrittenPtr) {
      if (fd !== 1 && fd !== 2) return EBADF;
      const dv = view();
      const mem = u8();
      let total = 0;
      const target = fd === 1 ? stdoutChunks : stderrChunks;
      for (let i = 0; i < iovsLen; i++) {
        const ptr = dv.getUint32(iovsPtr + i * 8, true);
        const len = dv.getUint32(iovsPtr + i * 8 + 4, true);
        if (len > 0) {
          target.push(mem.slice(ptr, ptr + len));
          total += len;
        }
      }
      dv.setUint32(nwrittenPtr, total, true);
      return ESUCCESS;
    },

    clock_time_get(_clockId, _precision, timePtr) {
      const ns = typeof process !== 'undefined' && process.hrtime?.bigint
        ? process.hrtime.bigint()
        : BigInt(Math.floor(performance.now() * 1e6));
      view().setBigUint64(timePtr, ns, true);
      return ESUCCESS;
    },

    proc_exit(code) {
      throw new WasiExit(code);
    },
  };

  const instance = await WebAssembly.instantiate(wasmModule, {
    wasi_snapshot_preview1: wasi,
  });
  memory = instance.exports.memory;
  if (!memory) {
    throw new Error('dewdrop.wasm does not export linear memory');
  }

  let exitCode = 0;
  try {
    instance.exports._start();
  } catch (err) {
    if (err instanceof WasiExit) {
      exitCode = err.code;
    } else {
      throw err;
    }
  }

  const artifact = concatChunks(stdoutChunks);
  const stderr = decoder.decode(concatChunks(stderrChunks));
  const diagnostics = parseCompilerDiagnostics(stderr);
  const elapsedMs = performance.now() - startMs;
  return { exitCode, artifact, stderr, diagnostics, elapsedMs };
}

/**
 * Parse standalone CLI arguments and map input file paths to collision-free virtual keys.
 *
 * @param {string[]} cliArgs
 * @param {string} [cwd]
 * @returns {{ outPath: string | null; compilerArgs: string[]; files: Record<string, Buffer> }}
 */
export function prepareCliInputs(cliArgs, cwd = process.cwd()) {
  let outPath = null;
  const parsed = [];
  const reservedKeys = new Set();
  const absBaseCounts = new Map();
  const seenAbsResolved = new Set();

  for (let i = 0; i < cliArgs.length; i++) {
    const arg = cliArgs[i];
    if (arg === '-o' && i + 1 < cliArgs.length) {
      outPath = cliArgs[++i];
      continue;
    }
    const resolved = !arg.startsWith('-') ? path.resolve(cwd, arg) : null;
    if (resolved && fs.existsSync(resolved) && fs.statSync(resolved).isFile()) {
      if (path.isAbsolute(arg)) {
        const rel = path.relative(cwd, resolved);
        if (rel && !rel.startsWith('..') && !path.isAbsolute(rel)) {
          const virt = rel.replace(/\\/g, '/');
          reservedKeys.add(normalizeVirtualKey(virt));
          parsed.push({ kind: 'file', arg, resolved, preferred: virt, isOutsideAbs: false });
        } else {
          const base = path.basename(resolved);
          const normBase = normalizeVirtualKey(base);
          if (!seenAbsResolved.has(resolved)) {
            seenAbsResolved.add(resolved);
            absBaseCounts.set(normBase, (absBaseCounts.get(normBase) || 0) + 1);
          }
          parsed.push({ kind: 'file', arg, resolved, preferred: base, isOutsideAbs: true });
        }
      } else {
        const virt = arg.replace(/\\/g, '/');
        reservedKeys.add(normalizeVirtualKey(virt));
        parsed.push({ kind: 'file', arg, resolved, preferred: virt, isOutsideAbs: false });
      }
    } else {
      parsed.push({ kind: 'arg', arg });
    }
  }

  const compilerArgs = [];
  const files = {};
  const usedVirtual = new Map();
  const resolvedToVirtual = new Map();
  let absIdx = 0;

  for (const item of parsed) {
    if (item.kind === 'arg') {
      compilerArgs.push(item.arg);
      continue;
    }
    const existing = resolvedToVirtual.get(item.resolved);
    if (existing !== undefined) {
      compilerArgs.push(existing);
      continue;
    }
    let virtualName = item.preferred;
    let norm = normalizeVirtualKey(virtualName);
    const needsDisambig = item.isOutsideAbs
      ? (reservedKeys.has(norm) || (absBaseCounts.get(norm) || 0) > 1 || usedVirtual.has(norm))
      : (usedVirtual.has(norm) && usedVirtual.get(norm) !== item.resolved);
    if (needsDisambig) {
      const base = path.basename(item.resolved);
      do {
        virtualName = `__abs_${absIdx++}/${base}`;
        norm = normalizeVirtualKey(virtualName);
      } while (usedVirtual.has(norm) || reservedKeys.has(norm));
    }
    usedVirtual.set(norm, item.resolved);
    resolvedToVirtual.set(item.resolved, virtualName);
    files[virtualName] = fs.readFileSync(item.resolved);
    compilerArgs.push(virtualName);
  }
  return { outPath, compilerArgs, files };
}

// Standalone CLI entry point: `node dewdrop-wasm.mjs [--target=...] file.dew ...`
const isMain = process.argv[1] && path.resolve(process.argv[1]) === __filename;
if (isMain) {
  const { outPath, compilerArgs, files } = prepareCliInputs(process.argv.slice(2), process.cwd());
  compileWithWasm({ args: compilerArgs, files, preopenDir: process.cwd() })
    .then((res) => {
      if (res.stderr) process.stderr.write(res.stderr);
      if (res.exitCode === 0) {
        if (outPath) {
          fs.mkdirSync(path.dirname(path.resolve(outPath)), { recursive: true });
          fs.writeFileSync(outPath, res.artifact);
        } else if (res.artifact.length > 0) {
          process.stdout.write(res.artifact);
        }
      }
      process.exit(res.exitCode);
    })
    .catch((err) => {
      process.stderr.write(`${err.message}\n`);
      process.exit(2);
    });
}
