/**
 * Zero-dependency WASI Preview 1 host for the self-hosted Dewdrop compiler (`dewdrop.wasm`).
 *
 * Runs `dewdrop.wasm` directly inside V8 / Node.js without Wasmtime or Python:
 *   - Supports in-memory virtual files and disk preopen directories
 *   - Supports piped stdin via a virtual `<stdin>.dew` source entry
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

export const TARGET_ALIASES = Object.freeze({
  'wasm-js': 'wasm32-js',
  'wasm-js-fp16': 'wasm32-js-fp16',
  'wasm-wasi': 'wasm32-wasi',
  'wasm-wasi-fp16': 'wasm32-wasi-fp16',
  'wasm32-wasip2': 'wasm32-wasi',
  'wasm-wasip2': 'wasm32-wasi',
  wasi2: 'wasm32-wasi',
});

/**
 * Normalize Dew target aliases (e.g. `wasm-js` -> `wasm32-js`).
 *
 * @param {string} raw
 * @returns {string}
 */
export function normalizeTarget(raw) {
  return TARGET_ALIASES[raw] ?? raw;
}

/**
 * Return the first resolved existing regular file from `candidates`, or `null`.
 *
 * @param {Array<string | undefined | null>} candidates
 * @returns {string | null}
 */
export function findFirstExistingFile(candidates) {
  for (const raw of candidates) {
    if (!raw) continue;
    const candidate = path.resolve(raw);
    try {
      if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
        return candidate;
      }
    } catch {
      // ignore unreadable candidates
    }
  }
  return null;
}

/**
 * Resolve the path to `dewdrop.wasm`.
 * Search order:
 *   1. explicitPath / DEWDROP_COMPILER_WASM env var
 *   2. bundled `../dist/dewdrop.wasm` (shipped `@dewlang/cli` package)
 *   3. repository `build/language-service/dewdrop.wasm` (local checkout)
 *   4. repository `build/dewdrop.wasm`
 *
 * @param {string | undefined} [explicitPath]
 * @returns {string | null}
 */
export function resolveCompilerWasmPath(explicitPath) {
  return findFirstExistingFile([
    explicitPath,
    process.env.DEWDROP_COMPILER_WASM,
    path.resolve(__dirname, '../dist/dewdrop.wasm'),
    path.resolve(__dirname, '../../../build/language-service/dewdrop.wasm'),
    path.resolve(__dirname, '../../../build/dewdrop.wasm'),
  ]);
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
      'Unable to locate dewdrop.wasm. Reinstall @dewlang/cli or set DEWDROP_COMPILER_WASM.',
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
 * @param {string} stderrText
 * @returns {Array<{ severity: 'error' | 'warning'; message: string; file: string; line: number; col: number }>}
 */
export function parseCompilerDiagnostics(stderrText) {
  const results = [];
  if (!stderrText) return results;
  const lines = stderrText.split(/\r?\n/);
  let pending = null;
  for (let i = 0; i < lines.length; i += 1) {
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
 *   stdin?: string | Uint8Array;
 *   preopenDir?: string;
 *   wasmSource?: string | Uint8Array | Buffer | WebAssembly.Module;
 * }} [options]
 * @returns {Promise<{
 *   exitCode: number;
 *   artifact: Uint8Array;
 *   stderr: string;
 *   diagnostics: Array<{ severity: 'error' | 'warning'; message: string; file: string; line: number; col: number }>;
 *   elapsedMs: number;
 * }>}
 */
export async function compile(options = {}) {
  const startMs = performance.now();
  const { module: wasmModule } = await loadCompilerWasm(options.wasmSource);

  const virtualMap = new Map();
  if (options.files) {
    for (const [k, v] of Object.entries(options.files)) {
      const bytes = typeof v === 'string' ? encoder.encode(v) : new Uint8Array(v);
      virtualMap.set(normalizeVirtualKey(k), bytes);
    }
  }

  const normalizedArgs = [...(options.args || [])];
  if (options.stdin !== undefined && options.stdin !== null) {
    const stdinBytes = typeof options.stdin === 'string'
      ? encoder.encode(options.stdin)
      : new Uint8Array(options.stdin);
    const stdinName = '<stdin>.dew';
    virtualMap.set(normalizeVirtualKey(stdinName), stdinBytes);
    normalizedArgs.push(stdinName);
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

  const argv = ['dewdrop', ...normalizedArgs];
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
      for (let i = 0; i < encodedArgs.length; i += 1) {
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
      for (let i = 0; i < iovsLen; i += 1) {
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
      for (let i = 0; i < iovsLen; i += 1) {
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

export const compileWithWasm = compile;

const VALUE_TAKING_OPTIONS = new Set([
  '--opt',
  '--debug-info',
  '--debug-runtime',
  '--debug-prefix-map',
  '--module',
  '--profile',
  '--per-hart',
  '--max-specializations',
  '--max-scratch-slots',
  '--max-recursion-depth',
]);

/**
 * Parse CLI arguments intended for `dewdrop.wasm`, distinguishing compiler options
 * (including separate-valued options like `--opt release` or `--debug-info line`)
 * from source file paths.
 *
 * @param {string[]} rawArgs
 * @param {{ allowOutput?: boolean; cwd?: string }} [options]
 * @returns {{
 *   outPath: string | null;
 *   compilerArgs: string[];
 *   files: Record<string, Uint8Array>;
 *   hasSourceFiles: boolean;
 * }}
 */
export function parseCompilerCliArgs(rawArgs, options = {}) {
  const allowOutput = options.allowOutput ?? true;
  const cwd = options.cwd ?? process.cwd();
  let outPath = null;
  const compilerArgs = [];
  /** @type {Record<string, Uint8Array>} */
  const files = {};
  let hasSourceFiles = false;
  let extIndex = 0;
  let afterDoubleDash = false;

  for (let i = 0; i < rawArgs.length; i += 1) {
    const arg = rawArgs[i];

    if (!afterDoubleDash) {
      if (arg === '--') {
        afterDoubleDash = true;
        compilerArgs.push('--');
        continue;
      }
      if (allowOutput && (arg === '-o' || arg === '--output') && i + 1 < rawArgs.length) {
        outPath = rawArgs[++i];
        continue;
      }
      if (allowOutput && arg.startsWith('--output=')) {
        outPath = arg.slice('--output='.length);
        continue;
      }
      if (arg === '--target' && i + 1 < rawArgs.length) {
        compilerArgs.push(`--target=${normalizeTarget(rawArgs[++i])}`);
        continue;
      }
      if (arg.startsWith('--target=')) {
        compilerArgs.push(`--target=${normalizeTarget(arg.slice('--target='.length))}`);
        continue;
      }
      if (arg === '--os' && i + 1 < rawArgs.length) {
        compilerArgs.push(`--os=${rawArgs[++i]}`);
        continue;
      }
      if (arg.startsWith('--os=')) {
        compilerArgs.push(`--os=${arg.slice('--os='.length)}`);
        continue;
      }
      if (arg === '-F' && i + 1 < rawArgs.length) {
        compilerArgs.push(`-F${rawArgs[++i]}`);
        continue;
      }
      if (arg === '-D' && i + 1 < rawArgs.length) {
        compilerArgs.push(`-D${rawArgs[++i]}`);
        continue;
      }
      if (VALUE_TAKING_OPTIONS.has(arg) && i + 1 < rawArgs.length) {
        compilerArgs.push(arg, rawArgs[++i]);
        continue;
      }
      if (arg.startsWith('-')) {
        compilerArgs.push(arg);
        continue;
      }
    }

    hasSourceFiles = true;
    const abs = path.resolve(cwd, arg);
    if (fs.existsSync(abs) && fs.statSync(abs).isFile()) {
      const rel = path.relative(cwd, abs).replace(/\\/g, '/');
      const virtualName = rel !== '..' && !rel.startsWith('../') && !path.isAbsolute(rel)
        ? rel
        : `_ext/${extIndex++}/${path.basename(abs)}`;
      files[virtualName] = fs.readFileSync(abs);
      compilerArgs.push(virtualName);
    } else {
      compilerArgs.push(arg);
    }
  }

  return { outPath, compilerArgs, files, hasSourceFiles };
}

/**
 * Execute a CLI compile/check/dump-ir invocation against `dewdrop.wasm`,
 * reading piped stdin when no source files are passed and writing output to
 * `-o`/`--output` or stdout.
 *
 * @param {string[]} rawArgs
 * @param {{ checkOnly?: boolean; dumpIr?: boolean; cwd?: string }} [options]
 * @returns {Promise<number>}
 */
export async function runCompilerCli(rawArgs, options = {}) {
  const checkOnly = options.checkOnly ?? false;
  const dumpIr = options.dumpIr ?? false;
  const cwd = options.cwd ?? process.cwd();
  const { outPath, compilerArgs, files, hasSourceFiles } = parseCompilerCliArgs(rawArgs, {
    allowOutput: !checkOnly,
    cwd,
  });
  if (dumpIr && !compilerArgs.includes('--dump-ir')) {
    compilerArgs.unshift('--dump-ir');
  }

  /** @type {Buffer | undefined} */
  let stdinData;
  if (!hasSourceFiles && !process.stdin.isTTY) {
    stdinData = fs.readFileSync(0);
  }

  const res = await compile({
    args: compilerArgs,
    files,
    stdin: stdinData,
    preopenDir: cwd,
  });

  if (res.stderr) process.stderr.write(res.stderr);
  if (res.exitCode !== 0) return res.exitCode;

  if (!checkOnly) {
    if (outPath !== null) {
      if (outPath.length === 0) {
        process.stderr.write('dewdrop: output path must not be empty\n');
        return 2;
      }
      const resolvedOut = path.resolve(cwd, outPath);
      fs.mkdirSync(path.dirname(resolvedOut), { recursive: true });
      fs.writeFileSync(resolvedOut, res.artifact);
    } else if (res.artifact.length > 0) {
      process.stdout.write(res.artifact);
    }
  }
  return 0;
}
