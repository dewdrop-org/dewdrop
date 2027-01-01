/**
 * Browser-native WASI Preview 1 host for `dewdrop.wasm`.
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

function normalizeVirtualKey(rawPath: string): string {
  const parts = String(rawPath || '').replace(/\\/g, '/').split('/');
  const out: string[] = [];
  for (const part of parts) {
    if (!part || part === '.') continue;
    if (part === '..') {
      if (out.length > 0) out.pop();
    } else {
      out.push(part);
    }
  }
  return out.join('/');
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

export async function compileInBrowser(options: {
  args: string[];
  files: Record<string, string | Uint8Array>;
  wasmModule: WebAssembly.Module;
}): Promise<CompileResult> {
  const startMs = performance.now();
  const { wasmModule } = options;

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
      if (offsetBig < 0n) return 28; // EINVAL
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
