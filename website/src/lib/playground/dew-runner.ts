/**
 * Checked Dew WebAssembly runtime host for executing user-compiled
 * `wasm32-unknown` modules directly in the browser playground.
 *
 * Implements Dew's bounded region semantics:
 *   - 80 LIFO activation scratch slots with O(1) mark/restore reclamation
 *   - Fixed structs/enums (`object`) and growable arrays (`array`, `array_u8`)
 *   - Zero-copy borrowed views (`borrow_array`, `view_*`)
 *   - Generational element references (`array_ref`, `ref_*`)
 *   - Bounded 256-frame recursion guards (`recur_enter`, `recur_leave`)
 *   - Deterministic trap exit code 70 on OOB, divide-by-zero, stale ref, or `guard ... panic`
 */

import type { DewWorkerRequest, DewWorkerResponse } from './dew-runner.worker';

export class DewRuntimeTrap extends Error {
  exitCode = 70;
  reason: string;
  constructor(reason: string) {
    super(reason);
    this.name = 'DewRuntimeTrap';
    this.reason = reason;
  }
}

interface ScratchSlot {
  kind: 'object' | 'array' | 'array_u8';
  gen: number;
  live: boolean;
  words: number[];
  words64: bigint[];
  bytes: number[];
}

interface ViewRecord {
  slot: number;
  gen: number;
}

interface RefRecord {
  slot: number;
  gen: number;
  index: number;
}

export interface ExecutionResult {
  exitCode: number;
  returnValue: number | bigint | null;
  stdoutLines: string[];
  trapMessage: string | null;
  elapsedMs: number;
  peakScratchSlots: number;
}

const MAX_SCRATCH_SLOTS = 80;
const MAX_RECUR_DEPTH = 256;

const NUMERIC_TRAP_REASONS: Record<number, string> = {
  0: 'division by zero',
  1: 'signed division overflow',
  2: 'null reference',
  3: 'byte index out of bounds',
  4: 'assertion failed (guard panic)',
  5: 'invalid check failure',
};

export async function runCompiledWasm(wasmBytes: Uint8Array): Promise<ExecutionResult> {
  const startMs = performance.now();
  const stdoutLines: string[] = [];
  const slots: ScratchSlot[] = [];
  let scratchTop = 0;
  let peakScratchSlots = 0;
  let recurDepth = 0;
  let callPermits = 0;
  let nextHandle = 1n;
  const views = new Map<bigint, ViewRecord>();
  const refs = new Map<bigint, RefRecord>();

  function allocSlot(kind: ScratchSlot['kind'], initialWords = 0): number {
    if (scratchTop >= MAX_SCRATCH_SLOTS) {
      throw new DewRuntimeTrap('scratch region exhausted (80-slot limit)');
    }
    const id = scratchTop++;
    if (scratchTop > peakScratchSlots) peakScratchSlots = scratchTop;
    const prev = slots[id];
    const gen = prev ? prev.gen + 1 : 1;
    slots[id] = {
      kind,
      gen,
      live: true,
      words: initialWords > 0 ? new Array<number>(initialWords).fill(0) : [],
      words64: initialWords > 0 ? new Array<bigint>(Math.ceil(initialWords / 2)).fill(0n) : [],
      bytes: [],
    };
    return id;
  }

  function getLiveSlot(id: number): ScratchSlot {
    const slot = slots[id];
    if (!slot || !slot.live || id < 0 || id >= scratchTop) {
      throw new DewRuntimeTrap(`invalid or reclaimed scratch handle (${id})`);
    }
    return slot;
  }

  function resolveView(handle: bigint): ScratchSlot {
    const rec = views.get(handle);
    if (!rec) throw new DewRuntimeTrap('invalid array borrow handle');
    const slot = slots[rec.slot];
    if (!slot || !slot.live || slot.gen !== rec.gen) {
      throw new DewRuntimeTrap('dangling Ref<Array<T>> borrow (slot reclaimed)');
    }
    return slot;
  }

  function resolveRef(handle: bigint): { slot: ScratchSlot; index: number } {
    const rec = refs.get(handle);
    if (!rec) throw new DewRuntimeTrap('invalid element reference handle');
    const slot = slots[rec.slot];
    if (!slot || !slot.live || slot.gen !== rec.gen) {
      throw new DewRuntimeTrap('dangling Ref<T> handle (generation mismatch)');
    }
    return { slot, index: rec.index };
  }

  function read32(slot: ScratchSlot, index: number): number {
    const i = index >>> 0;
    if (slot.kind === 'array_u8') {
      if (i >= slot.bytes.length) throw new DewRuntimeTrap(`byte array index ${i} out of bounds (len ${slot.bytes.length})`);
      return slot.bytes[i] & 0xff;
    }
    if (i >= slot.words.length) {
      throw new DewRuntimeTrap(`index ${i} out of bounds (len ${slot.words.length})`);
    }
    return slot.words[i] | 0;
  }

  function write32(slot: ScratchSlot, index: number, val: number): number {
    const i = index >>> 0;
    if (slot.kind === 'array_u8') {
      if (i === slot.bytes.length) slot.bytes.push(val & 0xff);
      else if (i < slot.bytes.length) slot.bytes[i] = val & 0xff;
      else throw new DewRuntimeTrap(`byte array write index ${i} out of bounds (len ${slot.bytes.length})`);
      return val & 0xff;
    }
    if (slot.kind === 'array' && i === slot.words.length) {
      slot.words.push(val | 0);
      return val | 0;
    }
    if (i >= slot.words.length) {
      throw new DewRuntimeTrap(`write index ${i} out of bounds (len ${slot.words.length})`);
    }
    slot.words[i] = val | 0;
    return val | 0;
  }

  function push32(slot: ScratchSlot, val: number): number {
    if (slot.kind === 'array_u8') {
      const idx = slot.bytes.length;
      slot.bytes.push(val & 0xff);
      return idx;
    }
    const idx = slot.words.length;
    slot.words.push(val | 0);
    return idx;
  }

  function read64(slot: ScratchSlot, index: number): bigint {
    const i = index >>> 0;
    if (i >= slot.words64.length) {
      throw new DewRuntimeTrap(`64-bit index ${i} out of bounds (len ${slot.words64.length})`);
    }
    return slot.words64[i];
  }

  function write64(slot: ScratchSlot, index: number, val: bigint): bigint {
    const i = index >>> 0;
    if (slot.kind === 'array' && i === slot.words64.length) {
      slot.words64.push(val);
      return val;
    }
    if (i >= slot.words64.length) {
      throw new DewRuntimeTrap(`64-bit write index ${i} out of bounds (len ${slot.words64.length})`);
    }
    slot.words64[i] = val;
    return val;
  }

  function push64(slot: ScratchSlot, val: bigint): number {
    const idx = slot.words64.length;
    slot.words64.push(val);
    return idx;
  }

  const rt: WebAssembly.ModuleImports = {
    mark: () => scratchTop,
    restore: (savedMark: number) => {
      const m = savedMark >>> 0;
      if (m > scratchTop) throw new DewRuntimeTrap('corrupt scratch restore mark');
      for (let i = m; i < scratchTop; i += 1) {
        slots[i].live = false;
        slots[i].gen += 1;
      }
      scratchTop = m;
      return m;
    },
    recur_enter: () => {
      if (recurDepth >= MAX_RECUR_DEPTH) {
        throw new DewRuntimeTrap(`recursion depth limit exceeded (${MAX_RECUR_DEPTH} frames)`);
      }
      recurDepth += 1;
      return recurDepth;
    },
    recur_leave: () => {
      if (recurDepth === 0) throw new DewRuntimeTrap('unbalanced recursion leave');
      recurDepth -= 1;
      return recurDepth;
    },
    enter: () => {
      if (callPermits >= 32) throw new DewRuntimeTrap('callback permit limit exceeded');
      callPermits += 1;
      return 0;
    },
    leave: () => {
      if (callPermits > 0) callPermits -= 1;
      return 0;
    },
    object: (words: number) => allocSlot('object', words >>> 0),
    array: () => allocSlot('array', 0),
    array_u8: () => allocSlot('array_u8', 0),
    array_length: (id: number) => {
      const s = getLiveSlot(id);
      return s.kind === 'array_u8' ? s.bytes.length : s.words.length;
    },
    array_length64: (id: number) => getLiveSlot(id).words64.length,
    copy: (id: number) => {
      const src = getLiveSlot(id);
      const dstId = allocSlot(src.kind, 0);
      const dst = slots[dstId];
      dst.words = src.words.slice();
      dst.words64 = src.words64.slice();
      dst.bytes = src.bytes.slice();
      return dstId;
    },
    replace: (dstId: number, srcId: number) => {
      const dst = getLiveSlot(dstId);
      const src = getLiveSlot(srcId);
      dst.kind = src.kind;
      dst.words = src.words.slice();
      dst.words64 = src.words64.slice();
      dst.bytes = src.bytes.slice();
      return dstId;
    },
    get: (id: number, idx: number) => read32(getLiveSlot(id), idx),
    set: (id: number, idx: number, val: number) => write32(getLiveSlot(id), idx, val),
    push: (id: number, val: number) => push32(getLiveSlot(id), val),
    get64: (id: number, idx: number) => read64(getLiveSlot(id), idx),
    set64: (id: number, idx: number, val: bigint) => write64(getLiveSlot(id), idx, val),
    push64: (id: number, val: bigint) => push64(getLiveSlot(id), val),
    borrow_array: (id: number) => {
      const s = getLiveSlot(id);
      const h = nextHandle++;
      views.set(h, { slot: id, gen: s.gen });
      return h;
    },
    open_array: (viewHandle: bigint) => {
      const rec = views.get(viewHandle);
      if (!rec) throw new DewRuntimeTrap('invalid array borrow handle');
      resolveView(viewHandle);
      return rec.slot;
    },
    view_len: (h: bigint) => {
      const s = resolveView(h);
      return s.kind === 'array_u8' ? s.bytes.length : s.words.length;
    },
    view_len64: (h: bigint) => resolveView(h).words64.length,
    view_get: (h: bigint, idx: number) => read32(resolveView(h), idx),
    view_get64: (h: bigint, idx: number) => read64(resolveView(h), idx),
    view_set: (h: bigint, idx: number, val: number) => write32(resolveView(h), idx, val),
    view_set64: (h: bigint, idx: number, val: bigint) => write64(resolveView(h), idx, val),
    view_push: (h: bigint, val: number) => push32(resolveView(h), val),
    view_push64: (h: bigint, val: bigint) => push64(resolveView(h), val),
    array_ref: (id: number, idx: number) => {
      const s = getLiveSlot(id);
      const i = idx >>> 0;
      const len = Math.max(s.words.length, s.words64.length, s.bytes.length);
      if (i >= len) throw new DewRuntimeTrap(`reference index ${i} out of bounds (len ${len})`);
      const h = nextHandle++;
      refs.set(h, { slot: id, gen: s.gen, index: i });
      return h;
    },
    ref_get: (h: bigint) => {
      const { slot, index } = resolveRef(h);
      return read32(slot, index);
    },
    ref_set: (h: bigint, val: number) => {
      const { slot, index } = resolveRef(h);
      return write32(slot, index, val);
    },
    ref_get64: (h: bigint) => {
      const { slot, index } = resolveRef(h);
      return read64(slot, index);
    },
    ref_set64: (h: bigint, val: bigint) => {
      const { slot, index } = resolveRef(h);
      return write64(slot, index, val);
    },
    numeric_trap: (reason: number) => {
      throw new DewRuntimeTrap(NUMERIC_TRAP_REASONS[reason] ?? `checked runtime trap (code ${reason})`);
    },
    region: () => 0,
    slot_probe: () => 0,
    view_probe: () => 0,
    checked_state: () => 0,
  };

  const env: WebAssembly.ModuleImports = {
    log_u32: (v: number) => {
      stdoutLines.push(String(v >>> 0));
    },
    log_i32: (v: number) => {
      stdoutLines.push(String(v | 0));
    },
    log_u64: (v: bigint) => {
      stdoutLines.push(BigInt.asUintN(64, v).toString());
    },
    log_i64: (v: bigint) => {
      stdoutLines.push(BigInt.asIntN(64, v).toString());
    },
    log_f64: (v: number) => {
      stdoutLines.push(String(v));
    },
    log_bool: (v: number) => {
      stdoutLines.push(v ? 'true' : 'false');
    },
  };

  const mod = await WebAssembly.compile(wasmBytes as BufferSource);
  const instance = await WebAssembly.instantiate(mod, { rt, env });
  const entry = (instance.exports.main ?? instance.exports.run) as (() => number | bigint | undefined) | undefined;
  if (!entry) {
    throw new Error('Compiled module does not export `pub fn main()`.');
  }

  try {
    const ret = entry();
    const elapsedMs = performance.now() - startMs;
    return {
      exitCode: 0,
      returnValue: ret === undefined ? null : ret,
      stdoutLines,
      trapMessage: null,
      elapsedMs,
      peakScratchSlots,
    };
  } catch (err) {
    const elapsedMs = performance.now() - startMs;
    if (err instanceof DewRuntimeTrap) {
      return {
        exitCode: 70,
        returnValue: null,
        stdoutLines,
        trapMessage: err.reason,
        elapsedMs,
        peakScratchSlots,
      };
    }
    if (err instanceof WebAssembly.RuntimeError) {
      return {
        exitCode: 70,
        returnValue: null,
        stdoutLines,
        trapMessage: `wasm trap: ${err.message}`,
        elapsedMs,
        peakScratchSlots,
      };
    }
    throw err;
  }
}

export interface WorkerRunOptions {
  timeoutMs?: number;
  signal?: AbortSignal;
}

export const DEFAULT_EXECUTION_TIMEOUT_MS = 3000;

let sharedWorker: Worker | null = null;
let nextRunId = 1;

function resetWorker() {
  if (sharedWorker) {
    sharedWorker.terminate();
    sharedWorker = null;
  }
}

/**
 * Execute a compiled Dew Wasm module inside a dedicated, killable Web Worker
 * so non-terminating loops cannot freeze the main UI thread.
 * Falls back to direct execution in non-browser runtimes without Web Workers.
 */
export async function runCompiledWasmInWorker(
  wasmBytes: Uint8Array,
  options: WorkerRunOptions = {},
): Promise<ExecutionResult> {
  if (typeof Worker === 'undefined') {
    return runCompiledWasm(wasmBytes);
  }

  const timeoutMs = options.timeoutMs ?? DEFAULT_EXECUTION_TIMEOUT_MS;
  const signal = options.signal;
  const startMs = performance.now();

  if (signal?.aborted) {
    return {
      exitCode: 130,
      returnValue: null,
      stdoutLines: [],
      trapMessage: 'execution cancelled by user',
      elapsedMs: 0,
      peakScratchSlots: 0,
    };
  }

  if (!sharedWorker) {
    sharedWorker = new Worker(new URL('./dew-runner.worker.ts', import.meta.url), {
      type: 'module',
    });
  }
  const worker = sharedWorker;
  const id = nextRunId++;

  return new Promise<ExecutionResult>((resolve, reject) => {
    let settled = false;

    const cleanup = () => {
      clearTimeout(timer);
      worker.removeEventListener('message', onMessage);
      worker.removeEventListener('error', onError);
      if (signal) {
        signal.removeEventListener('abort', onAbort);
      }
    };

    const onMessage = (event: MessageEvent<DewWorkerResponse>) => {
      if (settled || event.data.id !== id) return;
      settled = true;
      cleanup();
      if (event.data.ok) {
        resolve(event.data.result);
      } else {
        reject(new Error(event.data.error));
      }
    };

    const onError = (event: ErrorEvent) => {
      if (settled) return;
      settled = true;
      cleanup();
      resetWorker();
      reject(new Error(event.message || 'Web Worker execution error'));
    };

    const onAbort = () => {
      if (settled) return;
      settled = true;
      cleanup();
      resetWorker();
      resolve({
        exitCode: 130,
        returnValue: null,
        stdoutLines: [],
        trapMessage: 'execution cancelled by user (terminated worker)',
        elapsedMs: performance.now() - startMs,
        peakScratchSlots: 0,
      });
    };

    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      cleanup();
      resetWorker();
      resolve({
        exitCode: 124,
        returnValue: null,
        stdoutLines: [],
        trapMessage: `execution timed out after ${timeoutMs} ms (terminated worker)`,
        elapsedMs: performance.now() - startMs,
        peakScratchSlots: 0,
      });
    }, timeoutMs);

    worker.addEventListener('message', onMessage);
    worker.addEventListener('error', onError);
    if (signal) {
      signal.addEventListener('abort', onAbort, { once: true });
    }

    // Copy the byte view so the caller's compiled artifact buffer remains intact.
    const payload = new Uint8Array(wasmBytes);
    const req: DewWorkerRequest = { id, wasmBytes: payload };
    worker.postMessage(req, [payload.buffer]);
  });
}

/**
 * Summarize a compiled artifact (WebAssembly module or ELF64 native object)
 * for display in the playground's Target Binary tab.
 */
export async function inspectArtifact(bytes: Uint8Array, target: string): Promise<string> {
  const lines: string[] = [];
  const isWasm =
    bytes.length >= 4 &&
    bytes[0] === 0x00 &&
    bytes[1] === 0x61 &&
    bytes[2] === 0x73 &&
    bytes[3] === 0x6d;
  const isElf =
    bytes.length >= 4 &&
    bytes[0] === 0x7f &&
    bytes[1] === 0x45 &&
    bytes[2] === 0x4c &&
    bytes[3] === 0x46;

  lines.push(`;; Target: ${target}`);
  lines.push(`;; Format: ${isWasm ? 'WebAssembly Binary (.wasm)' : isElf ? 'ELF64 Relocatable Object (.o)' : 'Binary artifact'}`);
  lines.push(`;; Size:   ${bytes.length.toLocaleString()} bytes (${(bytes.length / 1024).toFixed(2)} KB)`);
  lines.push('');

  if (isWasm) {
    try {
      const mod = await WebAssembly.compile(bytes as BufferSource);
      const imports = WebAssembly.Module.imports(mod);
      const exports = WebAssembly.Module.exports(mod);
      lines.push(`Exports (${exports.length}):`);
      for (const ex of exports) {
        lines.push(`  (${ex.kind} "${ex.name}")`);
      }
      lines.push('');
      lines.push(`Imports (${imports.length}):`);
      for (const im of imports) {
        lines.push(`  (import "${im.module}" "${im.name}" (${im.kind}))`);
      }
      lines.push('');
    } catch (err) {
      lines.push(`;; Wasm inspection note: ${err instanceof Error ? err.message : String(err)}`);
      lines.push('');
    }
  } else if (isElf && bytes.length >= 20) {
    const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    const machine = dv.getUint16(18, true);
    const machineName =
      machine === 62 ? 'EM_X86_64' : machine === 183 ? 'EM_AARCH64' : machine === 243 ? 'EM_RISCV' : `0x${machine.toString(16)}`;
    lines.push(`ELF64 Header:`);
    lines.push(`  e_ident:   7f 45 4c 46 (ELF64, little-endian)`);
    lines.push(`  e_type:    ET_REL (relocatable object)`);
    lines.push(`  e_machine: ${machineName}`);
    lines.push('');
  }

  // First 192 bytes hex preview
  const previewLen = Math.min(bytes.length, 192);
  lines.push(`Hex preview (first ${previewLen} of ${bytes.length} bytes):`);
  for (let off = 0; off < previewLen; off += 16) {
    const slice = bytes.subarray(off, Math.min(previewLen, off + 16));
    const hex = Array.from(slice, (b) => b.toString(16).padStart(2, '0')).join(' ');
    const ascii = Array.from(slice, (b) => (b >= 32 && b <= 126 ? String.fromCharCode(b) : '.')).join('');
    lines.push(`  ${off.toString(16).padStart(4, '0')}: ${hex.padEnd(47, ' ')}  |${ascii}|`);
  }

  return lines.join('\n');
}
