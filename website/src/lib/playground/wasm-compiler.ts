/**
 * Browser-native WASI Preview 1 host for `dewdrop.wasm` and formatter loader
 * for `dew-language.mjs` / `dew-language.wasm`.
 */

const encoder = new TextEncoder();
const decoder = new TextDecoder('utf-8');

const ESUCCESS = 0;
const EBADF = 8;
const ENOENT = 44;

class WasiExit extends Error {
  code: number;
  constructor(code: number) {
    super(`WASI proc_exit(${code})`);
    this.code = code >>> 0;
  }
}

export interface CompilerDiagnostic {
  severity: 'error' | 'warning';
  message: string;
  file: string;
  line: number;
  col: number;
}

export interface CompileResult {
  exitCode: number;
  artifact: Uint8Array;
  stderr: string;
  diagnostics: CompilerDiagnostic[];
  elapsedMs: number;
}

export interface DewLanguageEngine {
  readonly memory: WebAssembly.Memory;
  format_plan(source: string | null, indent_width: number): number[];
  analyze_diagnostics(source: string | null, file_starts: readonly number[], file_ends: readonly number[]): number[];
  analyze_diagnostics_file(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    file_idx: number,
  ): number[];
  query_hover(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    cursor: { file_idx: number; line: number; col: number },
  ): {
    found: boolean;
    kind: number;
    file_idx: number;
    name_start: number;
    name_end: number;
    sig_start: number;
    sig_end: number;
    doc_start: number;
    doc_end: number;
    range_start_line: number;
    range_start_col: number;
    range_end_line: number;
    range_end_col: number;
  };
  query_definition(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    cursor: { file_idx: number; line: number; col: number },
  ): { found: boolean; file_idx: number; start_line: number; start_col: number; end_line: number; end_col: number };
  query_type_definition(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    cursor: { file_idx: number; line: number; col: number },
  ): { found: boolean; file_idx: number; start_line: number; start_col: number; end_line: number; end_col: number };
  query_references(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    cursor: { file_idx: number; line: number; col: number },
    include_decl: boolean,
  ): number[];
  query_completions(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    cursor: { file_idx: number; line: number; col: number },
  ): number[];
  query_document_symbols(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    file_idx: number,
  ): number[];
  query_signature_help(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    cursor: { file_idx: number; line: number; col: number },
  ): {
    found: boolean;
    decl_file: number;
    name_start: number;
    name_end: number;
    sig_start: number;
    sig_end: number;
    active_param: number;
    param_count: number;
  };
  query_semantic_tokens(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    file_idx: number,
  ): number[];
  query_rename(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    cursor: { file_idx: number; line: number; col: number },
    new_name: string | null,
  ): number[];
  query_document_highlights(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    cursor: { file_idx: number; line: number; col: number },
  ): number[];
  query_folding_ranges(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    file_idx: number,
  ): number[];
  query_inlay_hints(
    source: string | null,
    file_starts: readonly number[],
    file_ends: readonly number[],
    span: { file_idx: number; line: number; col: number },
  ): number[];
}

let cachedCompilerPromise: Promise<WebAssembly.Module> | null = null;
let cachedLanguagePromise: Promise<DewLanguageEngine> | null = null;

function normalizeVirtualKey(rawPath: string): string {
  let clean = String(rawPath || '').replace(/\\/g, '/');
  while (clean.startsWith('./')) clean = clean.slice(2);
  while (clean.startsWith('/')) clean = clean.slice(1);
  return clean;
}

function concatChunks(chunks: Uint8Array[]): Uint8Array {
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

export function parseCompilerDiagnostics(stderrText: string): CompilerDiagnostic[] {
  const results: CompilerDiagnostic[] = [];
  if (!stderrText) return results;
  const lines = stderrText.split(/\r?\n/);
  let pending: CompilerDiagnostic | null = null;
  for (const line of lines) {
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
      pending = {
        severity: /^warning\b/i.test(msg) ? 'warning' : 'error',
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

export async function loadBrowserCompiler(wasmUrl = '/wasm/dewdrop.wasm'): Promise<WebAssembly.Module> {
  if (!cachedCompilerPromise) {
    cachedCompilerPromise = (async () => {
      const resp = await fetch(wasmUrl);
      if (!resp.ok) {
        throw new Error(
          `Failed to load ${wasmUrl} (HTTP ${resp.status}). Run \`just language-service\` and \`npm run sync-assets\` to enable live Wasm compilation.`,
        );
      }
      const bytes = await resp.arrayBuffer();
      return WebAssembly.compile(bytes);
    })().catch((err) => {
      cachedCompilerPromise = null;
      throw err;
    });
  }
  return cachedCompilerPromise;
}

export async function compileInBrowser(options: {
  args: string[];
  files: Record<string, string | Uint8Array>;
  wasmModule?: WebAssembly.Module;
  wasmUrl?: string;
}): Promise<CompileResult> {
  const startMs = performance.now();
  const wasmModule = options.wasmModule ?? (await loadBrowserCompiler(options.wasmUrl));

  const virtualMap = new Map<string, Uint8Array>();
  for (const [k, v] of Object.entries(options.files)) {
    const bytes = typeof v === 'string' ? encoder.encode(v) : new Uint8Array(v);
    virtualMap.set(normalizeVirtualKey(k), bytes);
  }

  const argv = ['dewdrop', ...options.args];
  const encodedArgs = argv.map((a) => {
    const raw = encoder.encode(String(a));
    const buf = new Uint8Array(raw.length + 1);
    buf.set(raw, 0);
    buf[raw.length] = 0;
    return buf;
  });

  const openFiles = new Map<number, Uint8Array>();
  let nextFd = 4;
  const stdoutChunks: Uint8Array[] = [];
  const stderrChunks: Uint8Array[] = [];
  let memory: WebAssembly.Memory | null = null;

  const view = () => new DataView(memory!.buffer);
  const u8 = () => new Uint8Array(memory!.buffer);

  const wasi: WebAssembly.ModuleImports = {
    args_sizes_get(argcPtr: number, argvBufSizePtr: number) {
      const dv = view();
      let totalBytes = 0;
      for (const a of encodedArgs) totalBytes += a.length;
      dv.setUint32(argcPtr, encodedArgs.length, true);
      dv.setUint32(argvBufSizePtr, totalBytes, true);
      return ESUCCESS;
    },
    args_get(argvPtr: number, argvBufPtr: number) {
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
    fd_prestat_get(fd: number, bufPtr: number) {
      if (fd !== 3) return EBADF;
      const dv = view();
      dv.setUint8(bufPtr, 0);
      dv.setUint32(bufPtr + 4, 1, true);
      return ESUCCESS;
    },
    path_open(
      dirfd: number,
      _dirflags: number,
      pathPtr: number,
      pathLen: number,
      _oflags: number,
      _fsRightsBase: bigint,
      _fsRightsInheriting: bigint,
      _fdflags: number,
      openedFdPtr: number,
    ) {
      if (dirfd !== 3) return EBADF;
      const relPath = decoder.decode(u8().subarray(pathPtr, pathPtr + pathLen));
      const data = virtualMap.get(normalizeVirtualKey(relPath));
      if (!data) return ENOENT;
      const fd = nextFd++;
      openFiles.set(fd, data);
      view().setUint32(openedFdPtr, fd, true);
      return ESUCCESS;
    },
    fd_filestat_get(fd: number, bufPtr: number) {
      const dv = view();
      const mem = u8();
      mem.fill(0, bufPtr, bufPtr + 64);
      if (fd === 3) {
        dv.setUint8(bufPtr + 16, 3);
        dv.setBigUint64(bufPtr + 24, 1n, true);
        return ESUCCESS;
      }
      const data = openFiles.get(fd);
      if (!data) return EBADF;
      dv.setUint8(bufPtr + 16, 4);
      dv.setBigUint64(bufPtr + 24, 1n, true);
      dv.setBigUint64(bufPtr + 32, BigInt(data.length), true);
      return ESUCCESS;
    },
    fd_pread(fd: number, iovsPtr: number, iovsLen: number, offsetBig: bigint, nreadPtr: number) {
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
    fd_close(fd: number) {
      return openFiles.delete(fd) ? ESUCCESS : EBADF;
    },
    fd_write(fd: number, iovsPtr: number, iovsLen: number, nwrittenPtr: number) {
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
    clock_time_get(_clockId: number, _precision: bigint, timePtr: number) {
      const ns = BigInt(Math.floor(performance.now() * 1e6));
      view().setBigUint64(timePtr, ns, true);
      return ESUCCESS;
    },
    proc_exit(code: number) {
      throw new WasiExit(code);
    },
  };

  const instance = await WebAssembly.instantiate(wasmModule, {
    wasi_snapshot_preview1: wasi,
  });
  memory = instance.exports.memory as WebAssembly.Memory;
  if (!memory) {
    throw new Error('dewdrop.wasm does not export linear memory');
  }

  let exitCode = 0;
  try {
    (instance.exports._start as () => void)();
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

export function applyFormatPlan(sourceText: string, ops: Uint32Array | number[]): string {
  const sourceBytes = encoder.encode(sourceText);
  if (ops.length === 0) return '';
  if (ops.length === 2 && ops[0] === 0 && ops[1] === sourceBytes.length) return sourceText;

  let total = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      total += b - a;
    } else {
      const spaces = a & 0x7fffffff;
      total += (b === 10 ? 1 : b === 20 ? 2 : 0) + spaces;
    }
  }
  const out = new Uint8Array(total);
  let dst = 0;
  for (let i = 0; i + 1 < ops.length; i += 2) {
    const a = ops[i] >>> 0;
    const b = ops[i + 1] >>> 0;
    if (a < 0x80000000) {
      if (b > a) {
        out.set(sourceBytes.subarray(a, b), dst);
        dst += b - a;
      }
    } else {
      const spaces = a & 0x7fffffff;
      if (b === 10) {
        out[dst++] = 10;
      } else if (b === 20) {
        out[dst++] = 10;
        out[dst++] = 10;
      }
      if (spaces > 0) {
        out.fill(32, dst, dst + spaces);
        dst += spaces;
      }
    }
  }
  return decoder.decode(out);
}

export async function loadLanguageEngine(): Promise<DewLanguageEngine> {
  if (!cachedLanguagePromise) {
    cachedLanguagePromise = (async () => {
      const resp = await fetch('/wasm/dew-language.mjs');
      if (!resp.ok) {
        throw new Error(`Failed to fetch /wasm/dew-language.mjs (HTTP ${resp.status})`);
      }
      const jsSource = await resp.text();
      const blobUrl = URL.createObjectURL(new Blob([jsSource], { type: 'text/javascript' }));
      try {
        const mod = await import(/* @vite-ignore */ blobUrl);
        const wasmUrl = new URL('/wasm/dew-language.wasm', window.location.origin);
        return (await mod.instantiate(wasmUrl)) as DewLanguageEngine;
      } finally {
        URL.revokeObjectURL(blobUrl);
      }
    })().catch((err) => {
      cachedLanguagePromise = null;
      throw err;
    });
  }
  return cachedLanguagePromise;
}

export async function formatInBrowser(sourceText: string, indentWidth = 4): Promise<string> {
  const engine = await loadLanguageEngine();
  const ops = engine.format_plan(sourceText, indentWidth);
  return applyFormatPlan(sourceText, ops);
}

export const DIS_KIND = {
  AUTO: 0,
  WASM: 1,
  X86_64: 2,
  AARCH64: 3,
  RISCV64: 4,
} as const;

interface DewDisEngine {
  dewdis_detect_kind(data: Uint8Array | number[]): number;
  dewdis_disassemble(data: Uint8Array | number[], kind: number): Uint8Array | number[];
}

let cachedDisEnginePromise: Promise<DewDisEngine> | null = null;

export async function loadDisassemblerEngine(): Promise<DewDisEngine> {
  if (!cachedDisEnginePromise) {
    cachedDisEnginePromise = (async () => {
      const resp = await fetch('/wasm/dewdis.mjs');
      if (!resp.ok) {
        throw new Error(`Failed to fetch /wasm/dewdis.mjs (HTTP ${resp.status})`);
      }
      const jsSource = await resp.text();
      const blobUrl = URL.createObjectURL(new Blob([jsSource], { type: 'text/javascript' }));
      try {
        const mod = await import(/* @vite-ignore */ blobUrl);
        const wasmUrl = new URL('/wasm/dewdis.wasm', window.location.origin);
        return (await mod.instantiate(wasmUrl)) as DewDisEngine;
      } finally {
        URL.revokeObjectURL(blobUrl);
      }
    })().catch((err) => {
      cachedDisEnginePromise = null;
      throw err;
    });
  }
  return cachedDisEnginePromise;
}

export async function disassembleInBrowser(bytes: Uint8Array, kind: number): Promise<string> {
  const engine = await loadDisassemblerEngine();
  const out = engine.dewdis_disassemble(bytes, kind);
  const u8 = out instanceof Uint8Array ? out : Uint8Array.from(out);
  return decoder.decode(u8);
}
