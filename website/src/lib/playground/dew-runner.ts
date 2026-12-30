/**
 * Checked Dew WebAssembly runtime host for executing user-compiled
 * `wasm32-unknown` modules (Dew, C99, Rust, Zig, Lean 4, K1, and polyglot
 * multi-language projects) directly in the browser playground.
 *
 * Implements Dew's bounded region semantics plus the `ds_*` runtime intrinsics
 * used by `stdlib/rust_rt.dew`, `stdlib/k1_rt.dew`, `stdlib/zig_rt.dew`, and
 * pure-Dew `stdlib/libc_*.dew`:
 *   - 256 LIFO activation scratch slots with O(1) mark/restore reclamation
 *   - Fixed structs/enums (`object`) and growable arrays (`array`, `array_u8`, multi-word elements)
 *   - Zero-copy borrowed views (`borrow_array`, `view_*`)
 *   - Generational element references (`array_ref`, `ref_*`)
 *   - Bounded 256-frame recursion guards (`recur_enter`, `recur_leave`)
 *   - Buffered stream writers (`ds_writer_*`), clock (`ds_monotonic_nanos`), process exit (`ds_proc_exit`)
 *   - Deterministic trap exit code 70 on OOB, divide-by-zero, stale ref, or `guard ... panic`
 *   - Preserves raw ANSI-capable `stdoutText` & `stderrText` for `libghostty` (`ghostty-web`).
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

class DewProcessExit extends Error {
  exitCode: number;
  constructor(code: number) {
    super(`process exit(${code})`);
    this.name = 'DewProcessExit';
    this.exitCode = code | 0;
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
  stdoutText: string;
  stderrText: string;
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
const MAX_STDOUT_BYTES = 256 * 1024;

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
  const slots: ScratchSlot[] = [];
  const arenaSlots: ScratchSlot[] = [];
  let scratchTop = 0;
  let peakScratchSlots = 0;
  let recurDepth = 0;
  let callPermits = 0;
  let nextHandle = 1n;
  const views = new Map<bigint, ViewRecord>();
  // Tracks `ds_writer_init(w_ref, kind, handle, cap)` -> target handle (1=stdout, 2=stderr)
  const writerHandles = new Map<number, number>();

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

  function resolveViewRecord(handle: bigint): { slotId: number; slot: ScratchSlot } {
    const rec = views.get(handle);
    if (!rec) throw new DewRuntimeTrap('invalid array borrow handle');
    const slot = slots[rec.slot];
    if (!slot || !slot.live || slot.gen !== rec.gen) {
      throw new DewRuntimeTrap('dangling &Array<T> borrow (slot reclaimed)');
    }
    return { slotId: rec.slot, slot };
  }

  function resolveView(handle: bigint): ScratchSlot {
    return resolveViewRecord(handle).slot;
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

  // Raw byte capture for both stdout and stderr (preserves ANSI VT sequences for libghostty)
  const stdoutBytes: number[] = [];
  const stderrBytes: number[] = [];
  const textEnc = new TextEncoder();
  const textDec = new TextDecoder('utf-8');
  let stdoutTruncated = false;
  let stderrTruncated = false;

  function writeStreamByte(stream: 'stdout' | 'stderr', byte: number) {
    if (stream === 'stderr') {
      if (stderrTruncated) return;
      if (stderrBytes.length >= MAX_STDOUT_BYTES) {
        stderrTruncated = true;
        for (const b of textEnc.encode('\n[stderr truncated]\n')) stderrBytes.push(b);
        return;
      }
      stderrBytes.push(byte & 0xff);
      return;
    }
    if (stdoutTruncated) return;
    if (stdoutBytes.length >= MAX_STDOUT_BYTES) {
      stdoutTruncated = true;
      for (const b of textEnc.encode('\n[output truncated]\n')) stdoutBytes.push(b);
      return;
    }
    stdoutBytes.push(byte & 0xff);
  }

  function writeStreamBytes(stream: 'stdout' | 'stderr', bytes: readonly number[] | Uint8Array) {
    for (let i = 0; i < bytes.length; i += 1) {
      writeStreamByte(stream, bytes[i]);
    }
  }

  function writeStreamText(stream: 'stdout' | 'stderr', text: string) {
    writeStreamBytes(stream, textEnc.encode(text));
  }

  function writerStream(wRef: bigint): 'stdout' | 'stderr' {
    const { slotId } = resolveViewRecord(wRef);
    return writerHandles.get(slotId) === 2 ? 'stderr' : 'stdout';
  }

  const rt: WebAssembly.ModuleImports = {
    mark: () => scratchTop,
    restore: (savedMark: number) => {
      const m = savedMark >>> 0;
      if (m > scratchTop) throw new DewRuntimeTrap('corrupt scratch restore mark');
      for (let i = m; i < scratchTop; i += 1) {
        slots[i].live = false;
        slots[i].gen += 1;
        writerHandles.delete(i);
      }
      // Reclaim view handles belonging to popped scratch slots so tight loops do not leak
      for (const [h, rec] of views.entries()) {
        if (rec.slot >= m) views.delete(h);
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
    memory: new WebAssembly.Memory({ initial: 64 }),
    slot_probe: () => 0n,
    view_probe: () => 0n,
    ref_probe: () => 0n,
    checked_state: () => 0,

    // ── Polyglot `ds_*` runtime intrinsics (Rust, K1, Zig, pure-Dew C99 libc) ──
    ds_writer_init: (wRef: bigint, _kind: number, handle: number, cap: number) => {
      const { slotId } = resolveViewRecord(wRef);
      writerHandles.set(slotId, handle >>> 0);
      return Math.max(1, cap >>> 0);
    },
    ds_writer_flush: (_wRef: bigint) => 0,
    ds_writer_write_byte: (wRef: bigint, byte: number) => {
      writeStreamByte(writerStream(wRef), byte & 0xff);
      return 0;
    },
    ds_writer_write_bytes: (wRef: bigint, srcRef: bigint) => {
      const src = resolveView(srcRef);
      writeStreamBytes(writerStream(wRef), src.bytes);
      return 0;
    },
    ds_writer_write_dec_u64: (wRef: bigint, val: bigint) => {
      writeStreamText(writerStream(wRef), BigInt.asUintN(64, val).toString());
      return 0;
    },
    ds_writer_write_dec_i64: (wRef: bigint, val: bigint) => {
      writeStreamText(writerStream(wRef), BigInt.asIntN(64, val).toString());
      return 0;
    },
    ds_monotonic_nanos: () => BigInt(Math.floor(performance.now() * 1e6)),
    ds_monotonic_cputime_nanos: () => 0xffff_ffff_ffff_ffffn,
    ds_epoch_seconds: () => BigInt(Math.floor(Date.now() / 1000)),
    ds_proc_exit: (code: number) => {
      throw new DewProcessExit(code & 255);
    },
    ds_args_count: () => 0,
    ds_args_get: () => 0,
    ds_env_get: () => 0,
    ds_env_cwd: () => 0,
    ds_proc_pid: () => 1,
    ds_proc_access: () => -1,
    ds_proc_is_executable: () => 0,
    ds_time_sleep_ns: () => 0,
    ds_bytes_truncate: (bufRef: bigint, newLen: number) => {
      const slot = resolveView(bufRef);
      const req = newLen >>> 0;
      if (slot.kind === 'array_u8') {
        const n = Math.min(req, slot.bytes.length);
        slot.bytes.length = n;
        return n;
      }
      const n = Math.min(req, slot.words.length);
      slot.words.length = n;
      return n;
    },
    ds_fs_open_file: () => -1n,
    ds_fs_close: () => 0,
    ds_fs_read: () => 0,
    ds_fs_write_all: (handle: number, dataRef: bigint) => {
      const src = resolveView(dataRef);
      if (handle === 1 || handle === 2) {
        writeStreamBytes(handle === 2 ? 'stderr' : 'stdout', src.bytes);
        return 0;
      }
      return -1;
    },
    ds_fs_seek: () => -1,
    ds_fs_stat_fd: () => -1,
    ds_fs_stat_path: () => -1,
    ds_fs_mkdir: () => -1,
    ds_fs_unlink: () => -1,
    ds_fs_rename: () => -1,
    ds_reader_init: () => 1,
    ds_reader_read_some: () => 0,
  };

  const env: WebAssembly.ModuleImports = {
    write_byte: (b: number) => {
      writeStreamByte('stdout', b & 0xff);
    },
    flush_line: () => {
      writeStreamByte('stdout', 10);
    },
    write_u32: (v: number) => {
      writeStreamText('stdout', String(v >>> 0));
    },
    write_i32: (v: number) => {
      writeStreamText('stdout', String(v | 0));
    },
    write_u64: (v: bigint) => {
      writeStreamText('stdout', BigInt.asUintN(64, v).toString());
    },
    write_i64: (v: bigint) => {
      writeStreamText('stdout', BigInt.asIntN(64, v).toString());
    },
    write_f64: (v: number) => {
      writeStreamText('stdout', String(v));
    },
    write_bool: (v: number) => {
      writeStreamText('stdout', v ? 'true' : 'false');
    },
    log_u32: (v: number) => {
      writeStreamText('stdout', `${v >>> 0}\n`);
    },
    log_i32: (v: number) => {
      writeStreamText('stdout', `${v | 0}\n`);
    },
    log_u64: (v: bigint) => {
      writeStreamText('stdout', `${BigInt.asUintN(64, v).toString()}\n`);
    },
    log_i64: (v: bigint) => {
      writeStreamText('stdout', `${BigInt.asIntN(64, v).toString()}\n`);
    },
    log_f64: (v: number) => {
      writeStreamText('stdout', `${String(v)}\n`);
    },
    log_bool: (v: number) => {
      writeStreamText('stdout', `${v ? 'true' : 'false'}\n`);
    },
  };

  function finalizeStreams() {
    const stdoutText = textDec.decode(new Uint8Array(stdoutBytes));
    const stderrText = textDec.decode(new Uint8Array(stderrBytes));
    const stdoutLines = stdoutText.length === 0 ? [] : stdoutText.replace(/\r?\n$/, '').split(/\r?\n/);
    return { stdoutText, stderrText, stdoutLines };
  }

  const mod = await WebAssembly.compile(wasmBytes as BufferSource);
  const instance = await WebAssembly.instantiate(mod, { rt, env });
  const entry = (instance.exports.main ?? instance.exports.run) as (() => number | bigint | undefined) | undefined;
  if (!entry) {
    throw new Error('Compiled module does not export `main`.');
  }

  try {
    const ret = entry();
    const { stdoutText, stderrText, stdoutLines } = finalizeStreams();
    const elapsedMs = performance.now() - startMs;
    const numericExit =
      typeof ret === 'number' ? ret | 0 : typeof ret === 'bigint' ? Number(BigInt.asIntN(32, ret)) : 0;
    return {
      exitCode: numericExit,
      returnValue: ret === undefined ? null : ret,
      stdoutLines,
      stdoutText,
      stderrText,
      trapMessage: null,
      elapsedMs,
      peakScratchSlots,
    };
  } catch (err) {
    const { stdoutText, stderrText, stdoutLines } = finalizeStreams();
    const elapsedMs = performance.now() - startMs;
    if (err instanceof DewProcessExit) {
      return {
        exitCode: err.exitCode,
        returnValue: err.exitCode,
        stdoutLines,
        stdoutText,
        stderrText,
        trapMessage: null,
        elapsedMs,
        peakScratchSlots,
      };
    }
    if (err instanceof DewRuntimeTrap) {
      return {
        exitCode: 70,
        returnValue: null,
        stdoutLines,
        stdoutText,
        stderrText,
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
        stdoutText,
        stderrText,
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
 * Execute a compiled Dew/Polyglot Wasm module inside a dedicated, killable Web Worker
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
      stdoutText: '',
      stderrText: '',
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
        stdoutText: '',
        stderrText: '',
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
        stdoutText: '',
        stderrText: '',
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

    const payload = new Uint8Array(wasmBytes);
    const req: DewWorkerRequest = { id, wasmBytes: payload };
    try {
      worker.postMessage(req, [payload.buffer]);
    } catch (err) {
      cleanup();
      reject(err instanceof Error ? err : new Error(String(err)));
    }
  });
}
