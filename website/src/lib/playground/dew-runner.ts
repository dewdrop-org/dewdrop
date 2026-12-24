/**
 * Checked Dew WebAssembly runtime host for executing user-compiled
 * `wasm32-unknown` modules directly in the browser playground.
 *
 * Implements Dew's bounded region semantics:
 *   - 256 LIFO activation scratch slots with O(1) mark/restore reclamation
 *   - Fixed structs/enums (`object`) and growable arrays (`array`, `array_u8`, multi-word elements)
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
  bytes: number[];
}

interface ViewRecord {
  slot: number;
  gen: number;
}

export interface ExecutionResult {
  exitCode: number;
  returnValue: number | bigint | null;
  stdoutLines: string[];
  trapMessage: string | null;
  elapsedMs: number;
  peakScratchSlots: number;
}

const MAX_SCRATCH_SLOTS = 256;
const SCRATCH_BITS = 8;
const SCRATCH_MASK = (1 << SCRATCH_BITS) - 1;
const MAX_ARENA_SLOTS = 256;
const ARENA_HANDLE = 0x80000000;
const MAX_RECUR_DEPTH = 256;
const MAX_STDOUT_LINES = 4096;
const MAX_STDOUT_BYTES = 256 * 1024;
const MAX_LINE_BYTES = 16 * 1024;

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
  const arenaSlots: ScratchSlot[] = [];
  let scratchTop = 0;
  let peakScratchSlots = 0;
  let recurDepth = 0;
  let callPermits = 0;
  let nextHandle = 1n;
  const views = new Map<bigint, ViewRecord>();

  function slotIdentity(slot: ScratchSlot, index: number): bigint {
    const hi = (((slot.gen << SCRATCH_BITS) | (index & SCRATCH_MASK)) >>> 0);
    return BigInt(hi) << 32n;
  }

  function allocSlot(kind: ScratchSlot['kind'], initialWords = 0): number {
    if (scratchTop >= MAX_SCRATCH_SLOTS) {
      throw new DewRuntimeTrap(`scratch region exhausted (${MAX_SCRATCH_SLOTS}-slot limit)`);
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
      bytes: [],
    };
    return id;
  }

  function allocArena(initialWords: number): number {
    if (arenaSlots.length >= MAX_ARENA_SLOTS) {
      throw new DewRuntimeTrap(`recursive arena exhausted (${MAX_ARENA_SLOTS}-slot limit)`);
    }
    const idx = arenaSlots.length;
    arenaSlots.push({
      kind: 'object',
      gen: 1,
      live: true,
      words: initialWords > 0 ? new Array<number>(initialWords).fill(0) : [],
      bytes: [],
    });
    return (ARENA_HANDLE | idx) | 0;
  }

  function getLiveSlot(rawId: number): ScratchSlot {
    const id = rawId >>> 0;
    if ((id & ARENA_HANDLE) !== 0) {
      const aIdx = id & ~ARENA_HANDLE;
      const slot = arenaSlots[aIdx];
      if (!slot || !slot.live) {
        throw new DewRuntimeTrap(`invalid arena handle (${aIdx})`);
      }
      return slot;
    }
    const slot = slots[id];
    if (!slot || !slot.live || id >= scratchTop) {
      throw new DewRuntimeTrap(`invalid or reclaimed scratch handle (${id})`);
    }
    return slot;
  }

  function resolveView(handle: bigint): ScratchSlot {
    const rec = views.get(handle);
    if (!rec) throw new DewRuntimeTrap('invalid array borrow handle');
    const slot = slots[rec.slot];
    if (!slot || !slot.live || slot.gen !== rec.gen) {
      throw new DewRuntimeTrap('dangling &Array<T> borrow (slot reclaimed)');
    }
    return slot;
  }

  function resolveRef(handle: bigint): { slot: ScratchSlot; index: number } {
    const u = BigInt.asUintN(64, handle);
    const identity = Number(u >> 32n);
    const idx = Number(u & 0xffffffffn);
    if (identity === 0xffffffff || idx === 0xffffffff) {
      throw new DewRuntimeTrap('dangling &T handle');
    }
    if ((idx & ARENA_HANDLE) !== 0) {
      const aIdx = identity & SCRATCH_MASK;
      const gen = identity >>> SCRATCH_BITS;
      const slot = arenaSlots[aIdx];
      if (!slot || !slot.live || slot.gen !== gen) {
        throw new DewRuntimeTrap('dangling &T arena handle');
      }
      return { slot, index: (idx & ~ARENA_HANDLE) >>> 0 };
    }
    const slotId = identity & SCRATCH_MASK;
    const gen = identity >>> SCRATCH_BITS;
    const slot = slots[slotId];
    if (!slot || !slot.live || slotId >= scratchTop || slot.gen !== gen) {
      throw new DewRuntimeTrap('dangling &T handle (generation mismatch)');
    }
    return { slot, index: idx >>> 0 };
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
    const off = i * 2;
    if (off + 1 >= slot.words.length) {
      throw new DewRuntimeTrap(`64-bit index ${i} out of bounds (len ${slot.words.length >>> 1})`);
    }
    const lo = BigInt(slot.words[off] >>> 0);
    const hi = BigInt(slot.words[off + 1] >>> 0);
    return BigInt.asIntN(64, lo | (hi << 32n));
  }

  function write64(slot: ScratchSlot, index: number, val: bigint): bigint {
    const i = index >>> 0;
    const off = i * 2;
    const u = BigInt.asUintN(64, val);
    const lo = Number(u & 0xffffffffn) | 0;
    const hi = Number((u >> 32n) & 0xffffffffn) | 0;
    if (slot.kind === 'array' && off === slot.words.length) {
      slot.words.push(lo, hi);
      return val;
    }
    if (off + 1 >= slot.words.length) {
      throw new DewRuntimeTrap(`64-bit write index ${i} out of bounds (len ${slot.words.length >>> 1})`);
    }
    slot.words[off] = lo;
    slot.words[off + 1] = hi;
    return val;
  }

  function push64(slot: ScratchSlot, val: bigint): number {
    const idx = slot.words.length >>> 1;
    const u = BigInt.asUintN(64, val);
    slot.words.push(Number(u & 0xffffffffn) | 0, Number((u >> 32n) & 0xffffffffn) | 0);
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
    object: (words: number, arena = 0) => (arena ? allocArena(words >>> 0) : allocSlot('object', words >>> 0)),
    array: () => allocSlot('array', 0),
    array_u8: () => allocSlot('array_u8', 0),
    array_length: (id: number) => {
      const s = getLiveSlot(id);
      return s.kind === 'array_u8' ? s.bytes.length : s.words.length;
    },
    array_length64: (id: number) => getLiveSlot(id).words.length >>> 1,
    copy: (id: number) => {
      const src = getLiveSlot(id);
      const isArena = ((id >>> 0) & ARENA_HANDLE) !== 0;
      const dstId = isArena ? allocArena(src.words.length) : allocSlot(src.kind, 0);
      const dst = getLiveSlot(dstId);
      dst.words = src.words.slice();
      dst.bytes = src.bytes.slice();
      return dstId;
    },
    replace: (dstId: number, srcId: number) => {
      const dst = getLiveSlot(dstId);
      const src = getLiveSlot(srcId);
      dst.kind = src.kind;
      dst.words = src.words.slice();
      dst.bytes = src.bytes.slice();
      return dstId;
    },
    get: (id: number, idx: number) => read32(getLiveSlot(id), idx),
    set: (id: number, idx: number, val: number) => write32(getLiveSlot(id), idx, val),
    push: (id: number, val: number) => push32(getLiveSlot(id), val),
    get64: (id: number, idx: number) => read64(getLiveSlot(id), idx),
    set64: (id: number, idx: number, val: bigint) => write64(getLiveSlot(id), idx, val),
    push64: (id: number, val: bigint) => push64(getLiveSlot(id), val),
    push_words: (id: number, srcId: number, srcOff: number, words: number) => {
      const slot = getLiveSlot(id);
      const source = getLiveSlot(srcId);
      const off = srcOff >>> 0;
      const count = words >>> 0;
      if (slot.kind !== 'array') {
        throw new DewRuntimeTrap('array storage exhausted');
      }
      if (off > source.words.length || count > source.words.length - off) {
        throw new DewRuntimeTrap('invalid aggregate field extent');
      }
      const oldWords = slot.words.length;
      for (let k = 0; k < count; k += 1) {
        slot.words.push(source.words[off + k] | 0);
      }
      return oldWords;
    },
    get_words: (id: number, index: number, dstId: number, words: number) => {
      const slot = getLiveSlot(id);
      const target = getLiveSlot(dstId);
      const count = words >>> 0;
      if (count === 0 || count > target.words.length) {
        throw new DewRuntimeTrap('invalid aggregate field extent');
      }
      const off = (index >>> 0) * count;
      if (off >= slot.words.length || count > slot.words.length - off) {
        throw new DewRuntimeTrap(`array index ${index >>> 0} out of bounds`);
      }
      for (let k = 0; k < count; k += 1) {
        target.words[k] = slot.words[off + k] | 0;
      }
      return dstId;
    },
    set_words: (id: number, index: number, srcId: number, srcOff: number, words: number) => {
      const slot = getLiveSlot(id);
      const source = getLiveSlot(srcId);
      const offSrc = srcOff >>> 0;
      const count = words >>> 0;
      if (count === 0 || offSrc > source.words.length || count > source.words.length - offSrc) {
        throw new DewRuntimeTrap('invalid aggregate field extent');
      }
      const off = (index >>> 0) * count;
      if (off < slot.words.length && count <= slot.words.length - off) {
        for (let k = 0; k < count; k += 1) {
          slot.words[off + k] = source.words[offSrc + k] | 0;
        }
        return 0;
      }
      if (off === slot.words.length && slot.kind === 'array') {
        for (let k = 0; k < count; k += 1) {
          slot.words.push(source.words[offSrc + k] | 0);
        }
        return 0;
      }
      throw new DewRuntimeTrap(`array index ${index >>> 0} out of bounds`);
    },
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
    view_len64: (h: bigint) => resolveView(h).words.length >>> 1,
    view_get: (h: bigint, idx: number) => read32(resolveView(h), idx),
    view_get64: (h: bigint, idx: number) => read64(resolveView(h), idx),
    view_set: (h: bigint, idx: number, val: number) => write32(resolveView(h), idx, val),
    view_set64: (h: bigint, idx: number, val: bigint) => write64(resolveView(h), idx, val),
    view_push: (h: bigint, val: number) => push32(resolveView(h), val),
    view_push64: (h: bigint, val: bigint) => push64(resolveView(h), val),
    array_ref: (id: number, idx: number, width: number = 1) => {
      const rawId = id >>> 0;
      const s = getLiveSlot(rawId);
      const i = idx >>> 0;
      const w = width >>> 0;
      if (w === 0) {
        if ((rawId & ARENA_HANDLE) !== 0) {
          if (i > s.words.length || i >= ARENA_HANDLE) {
            throw new DewRuntimeTrap(`reference index ${i} out of bounds (len ${s.words.length})`);
          }
          const aIdx = rawId & ~ARENA_HANDLE;
          return slotIdentity(s, aIdx) | BigInt((i | ARENA_HANDLE) >>> 0);
        }
        if (s.kind === 'array_u8') {
          throw new DewRuntimeTrap('invalid array reference target');
        }
        if (i > s.words.length || i >= ARENA_HANDLE) {
          throw new DewRuntimeTrap(`reference index ${i} out of bounds (len ${s.words.length})`);
        }
        return slotIdentity(s, rawId) | BigInt(i);
      }
      if ((w & ARENA_HANDLE) !== 0) {
        const words = (w & ~ARENA_HANDLE) >>> 0;
        if ((rawId & ARENA_HANDLE) !== 0 || s.kind !== 'array' || words === 0) {
          throw new DewRuntimeTrap('invalid array reference target');
        }
        const off = i * words;
        if (off >= s.words.length || words > s.words.length - off || off >= ARENA_HANDLE) {
          throw new DewRuntimeTrap(`reference index ${i} out of bounds`);
        }
        return slotIdentity(s, rawId) | BigInt(off);
      }
      if ((rawId & ARENA_HANDLE) !== 0 || s.kind === 'object' || (w !== 1 && w !== 2) || (w === 2 && s.kind === 'array_u8')) {
        throw new DewRuntimeTrap('invalid array reference target');
      }
      const len = s.kind === 'array_u8' ? s.bytes.length : (w === 2 ? s.words.length >>> 1 : s.words.length);
      if (i >= len || i >= ARENA_HANDLE) {
        throw new DewRuntimeTrap(`reference index ${i} out of bounds (len ${len})`);
      }
      return slotIdentity(s, rawId) | BigInt(i);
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
    region: (destId: number, offset: number, srcId: number, origin: number, words: number) => {
      const target = getLiveSlot(destId).words;
      const source = getLiveSlot(srcId).words;
      const dstOff = offset >>> 0;
      const srcOff = origin >>> 0;
      const count = words >>> 0;
      if (dstOff + count > target.length || srcOff + count > source.length) {
        throw new DewRuntimeTrap('invalid aggregate field extent');
      }
      if (destId === srcId && dstOff > srcOff) {
        for (let k = count - 1; k >= 0; k -= 1) {
          target[dstOff + k] = source[srcOff + k] | 0;
        }
      } else {
        for (let k = 0; k < count; k += 1) {
          target[dstOff + k] = source[srcOff + k] | 0;
        }
      }
      return 0;
    },
    memory: new WebAssembly.Memory({ initial: 1 }),
    slot_probe: () => 0n,
    view_probe: () => 0n,
    ref_probe: () => 0n,
    checked_state: () => 0,
  };

  const lineBytes: number[] = [];
  const textEnc = new TextEncoder();
  const textDec = new TextDecoder('utf-8');
  let capturedBytes = 0;
  let stdoutTruncated = false;

  function markTruncated() {
    if (!stdoutTruncated) {
      stdoutTruncated = true;
      if (lineBytes.length > 0) {
        stdoutLines.push(textDec.decode(new Uint8Array(lineBytes)));
        lineBytes.length = 0;
      }
      stdoutLines.push('[output truncated]');
    }
  }

  function pushByte(byte: number) {
    if (stdoutTruncated) return;
    if (capturedBytes >= MAX_STDOUT_BYTES || lineBytes.length >= MAX_LINE_BYTES) {
      markTruncated();
      return;
    }
    lineBytes.push(byte);
    capturedBytes += 1;
  }

  function appendText(text: string) {
    if (stdoutTruncated) return;
    for (const b of textEnc.encode(text)) {
      pushByte(b);
      if (stdoutTruncated) break;
    }
  }

  function flushLine() {
    if (stdoutTruncated) {
      lineBytes.length = 0;
      return;
    }
    if (stdoutLines.length >= MAX_STDOUT_LINES) {
      markTruncated();
      return;
    }
    stdoutLines.push(textDec.decode(new Uint8Array(lineBytes)));
    lineBytes.length = 0;
  }

  function flushPartial() {
    if (!stdoutTruncated && lineBytes.length > 0) {
      flushLine();
    }
  }

  const env: WebAssembly.ModuleImports = {
    write_byte: (b: number) => {
      const byte = b & 0xff;
      if (byte === 10) flushLine();
      else pushByte(byte);
    },
    flush_line: () => {
      flushLine();
    },
    write_u32: (v: number) => {
      appendText(String(v >>> 0));
    },
    write_i32: (v: number) => {
      appendText(String(v | 0));
    },
    write_u64: (v: bigint) => {
      appendText(BigInt.asUintN(64, v).toString());
    },
    write_i64: (v: bigint) => {
      appendText(BigInt.asIntN(64, v).toString());
    },
    write_f64: (v: number) => {
      appendText(String(v));
    },
    write_bool: (v: number) => {
      appendText(v ? 'true' : 'false');
    },
    log_u32: (v: number) => {
      appendText(String(v >>> 0));
      flushLine();
    },
    log_i32: (v: number) => {
      appendText(String(v | 0));
      flushLine();
    },
    log_u64: (v: bigint) => {
      appendText(BigInt.asUintN(64, v).toString());
      flushLine();
    },
    log_i64: (v: bigint) => {
      appendText(BigInt.asIntN(64, v).toString());
      flushLine();
    },
    log_f64: (v: number) => {
      appendText(String(v));
      flushLine();
    },
    log_bool: (v: number) => {
      appendText(v ? 'true' : 'false');
      flushLine();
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
    flushPartial();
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
    flushPartial();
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

interface PendingWorkerRun {
  cleanup: () => void;
  reject: (err: Error) => void;
}

let sharedWorker: Worker | null = null;
let nextRunId = 1;
const pendingRuns = new Map<number, PendingWorkerRun>();

function resetWorker(reason = 'Web Worker was terminated') {
  if (sharedWorker) {
    sharedWorker.terminate();
    sharedWorker = null;
  }
  if (pendingRuns.size > 0) {
    const entries = Array.from(pendingRuns.values());
    pendingRuns.clear();
    const err = new Error(reason);
    for (const entry of entries) {
      entry.cleanup();
      entry.reject(err);
    }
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
      settled = true;
      pendingRuns.delete(id);
      clearTimeout(timer);
      worker.removeEventListener('message', onMessage);
      worker.removeEventListener('error', onError);
      if (signal) {
        signal.removeEventListener('abort', onAbort);
      }
    };

    const onMessage = (event: MessageEvent<DewWorkerResponse>) => {
      if (settled || event.data.id !== id) return;
      cleanup();
      if (event.data.ok) {
        resolve(event.data.result);
      } else {
        reject(new Error(event.data.error));
      }
    };

    const onError = (event: ErrorEvent) => {
      if (settled) return;
      const msg = event.message || 'Web Worker execution error';
      cleanup();
      resetWorker(msg);
      reject(new Error(msg));
    };

    const onAbort = () => {
      if (settled) return;
      cleanup();
      resetWorker('Web Worker terminated due to cancelled run');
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
      cleanup();
      resetWorker(`Web Worker terminated after ${timeoutMs} ms timeout`);
      resolve({
        exitCode: 124,
        returnValue: null,
        stdoutLines: [],
        trapMessage: `execution timed out after ${timeoutMs} ms (terminated worker)`,
        elapsedMs: performance.now() - startMs,
        peakScratchSlots: 0,
      });
    }, timeoutMs);

    pendingRuns.set(id, { cleanup, reject });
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
