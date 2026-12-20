# Dewdrop Memory Model Specification

This document defines the memory, safety, provenance, aliasing, initialization, and concurrency semantics of Dewdrop's **dual-layer memory architecture**: Dew's existing checked memory model (`&T`, bounded regions) and the explicit native systems memory layer (`Ptr<T>`, `MutPtr<T>`, `NonNull<T>`, `Slice<T>`, `MutSlice<T>`, `static`, and hardware atomics).

---

## 1. Coexistence of Checked and Native Memory

Dewdrop preserves its checked memory model without compromise:
- **Checked layer (default safe Dew):** `&T`, general `Array<T>` (scalars, `F32`/`F64`, `String`, `&T`, and fixed-layout structs/enums/tuples), struct-owned growable arrays with deep copy/replace semantics, compact 1-byte packed `Array<U8>` (64-byte aligned base + 64-byte zeroed slack), `&Array<T>`, bounded activation scratch slots (default 256, configurable `1..4096` via `--max-scratch-slots=N` or `--profile=compact|large`, LIFO reclaim), immutable recursive arena, generational handle checks, and lexically scoped `spawn`/`join` tasks. No garbage collector, no implicit heap allocator, no raw pointers in safe code; violations deterministically trap (exit code `70`).
- **Native layer (explicit `unsafe` systems code):** Caller-managed physical/virtual memory accessed through opaque transparent pointer wrappers (`Ptr<T>`, `MutPtr<T>`, `NonNull<T>`) and typed slices (`Slice<T>`, `MutSlice<T>`), backed by caller-provided arenas, stack allocations (`uninit`/`zeroed`), `static` buffers, or hardware MMIO mappings.
- **No replacement of `&T`:** `&T` handles remain checked generational references and are never silently converted to or from `Ptr<T>`/`MutPtr<T>`.
- **Auditability invariant:** Every operation capable of violating memory safety (raw load/store, volatile MMIO, unaligned access, bulk copy/move/set, pointer-offset dereference, `#non_zero` unchecked construction, atomic raw access, privileged CPU instruction) is gated behind explicit `unsafe { ... }` or `unsafe fn` — including in `freestanding;` and `--profile=kernel` builds.

---

## 2. Address Domains & Provenance

### Nominal Address Separation (`stdlib/addr.dew`)
Systems code separates incompatible address spaces at compile time using `pub opaque` transparent single-variant ADTs:
- `PhysAddr` — physical memory byte address (`U64`)
- `VirtAddr` — virtual memory byte address (`USize`)
- `PageAddr` — 4 KiB-aligned virtual page base (`USize`)
- `FrameId` — 4 KiB physical frame index (`U64`)
- `DmaAddr` — device/IOMMU bus address (`U64`)
- `UserPtr<t>` — untrusted userspace virtual pointer (never directly dereferenceable by kernel code; must cross explicit `copy_from_user`/`copy_to_user` fault-guarded boundaries)
- `MmioPtr<t>` — memory-mapped I/O register pointer (accessed exclusively via volatile operations)
- `PerCpuPtr<t>` — per-CPU storage offset/pointer
- `Handle<t>` — opaque kernel object handle (`U32`)

All nine types compile to a single scalar register with zero discriminant and zero overhead, while preventing accidental cross-domain mixing (e.g., passing a `PhysAddr` where a `VirtAddr` is expected, or dereferencing a `UserPtr<T>` as a kernel `Ptr<T>`).

### Pointer Provenance & Validity Rules
For any `unsafe` memory access of type `T` at address `addr`:
1. **Validity:** The byte range `[addr, addr + sizeof::<T>())` must refer to a single live allocated object, mapped page range, static item, or valid MMIO window.
2. **Alignment:** Regular `raw_read`/`raw_write` (`ptr_read`/`mut_ptr_write`) and all atomic operations require `addr % alignof::<T>() == 0`. Unaligned memory must use `raw_read_unaligned`/`raw_write_unaligned`.
3. **Non-null invariant:** Values of `#non_zero` types (such as `NonNull<T>`) and typed function pointers (`fn(...) -> ...`) must never hold the bit pattern `0`. Constructing a `#non_zero` value from `0` is undefined behavior (literal `0` is rejected at compile time).
4. **Integer-to-pointer round-tripping:** Converting a valid address to `USize` via `ptr_addr`/`mut_ptr_addr`, performing checked arithmetic/alignment, and converting back via `ptr_from_addr`/`mut_ptr_from_addr` is defined as long as the resulting address stays within a valid mapped/allocated region.

---

## 3. Aliasing, Mutability, and Volatility

- **`Ptr<T>` vs. `MutPtr<T>`:** `Ptr<T>` expresses read-only intent; `MutPtr<T>` expresses read-write intent. Unlike Rust's `&mut T`, raw `MutPtr<T>` values **may alias** unless an API's safety contract specifies disjointness (for example, `raw_mem_copy` requires non-overlapping `[src, src+n)` and `[dst, dst+n)`, whereas `raw_mem_move` permits overlap).
- **Compiler assumptions today:** Dewdrop does **not** perform speculative type-based alias analysis (TBAA) across `unsafe` raw loads/stores (`OP_MEM_LOAD`, `OP_MEM_STORE`, `OP_MEM_BULK`, `OP_ATOMIC_LOAD`..`OP_ATOMIC_CAS`, `OP_MEM_FENCE`). Volatile `OP_MEM_LOAD`/`OP_MEM_STORE` (`MEM_FLAG_VOLATILE = 32`), all atomics/fences, `OP_MEM_BULK`, `OP_CALL_INDIRECT`, `OP_CPU_PRIV`, `OP_WASM_GLOBAL_SET`, `OP_HOST_STACK_OP`, and C99 variadic ops (`OP_VA_START`..`OP_VA_COPY`, `626..629`) are effect-pinned (`native_effect_pinned`). By contrast, `OP_ADDR_STATIC` (`608`) and `OP_ADDR_FUNC` (`610`) are classified `IR_PROP_PURE`; unused non-volatile `OP_MEM_LOAD`, unused `OP_STACK_ALLOCA`, and `OP_WASM_GLOBAL_GET` may be eliminated by DCE; `mem2reg.dew` promotes eligible non-volatile `OP_STACK_ALLOCA` locals to SSA registers/phis; and `vec_loop_plan.dew` can vectorize non-volatile raw-pointer `OP_MEM_LOAD`/`OP_MEM_STORE` loops (`VSTREAM_FLAG_RAW_PTR`) under static disjointness proofs or runtime overlap guards.
- **Volatile accesses (`raw_read_volatile`, `raw_write_volatile`, and C99 `volatile`):** Set `MEM_FLAG_VOLATILE` (bit `32`) on `OP_MEM_LOAD`/`OP_MEM_STORE` and are guaranteed never to be elided, duplicated, reordered past other volatile accesses or fences, or merged by the compiler. Volatile accesses provide **compiler ordering** for MMIO/device registers, **not** inter-thread synchronization (use atomics/fences for SMP synchronization).

---

## 4. Initialization and Lifetime Semantics

- **Stack `uninit` and `zeroed`:**
  - `var buf: T = zeroed;` reserves an aligned stack slot (`OP_STACK_ALLOCA`) and zero-initializes all `sizeof::<T>()` bytes before first use.
  - `var buf: T = uninit;` reserves an aligned stack slot without zeroing. Reading uninitialized bytes before writing them is undefined behavior.
- **Static `uninit` and `zeroed`:**
  - `static [mut] S: T = zeroed;` is placed in `.bss` (zero-filled by the OS loader or early kernel `.bss` clear).
  - `static [mut] S: T = uninit;` is also placed in `.bss` with no compile-time initializer data; callers must initialize before reading if `.bss` has not been cleared yet.
- **Stack lifetime:** Addresses obtained via `addr_of(x)` / `addr_of_mut(x)` are valid only until the declaring function returns. Escaping a stack pointer past function return is undefined behavior.
- **No implicit destructors:** Native memory has no automatic drop/deallocation. Allocators (`BumpAllocator`, `ObjectPool<T>`, `FrameBitmapAllocator`, `SlabAllocator<T>`) operate purely on caller-supplied backing memory with explicit `*_free` / `*_reset` / `*_reclaim_*` calls.

---

## 5. Atomic Memory Ordering & Hardware Mappings

Dewdrop adopts the C11/C++20/Rust acquire-release memory ordering model for `atomic_*` intrinsics and `stdlib/atomic.dew` (`AtomicU32`, `AtomicU64`, `AtomicUSize`, `AtomicBool`, plus lock/sync primitives `SpinLock`, `Once`, `RwSpinLock`, `WaitGroup`, and `SpscRing`, all with type-namespaced constructors and operations such as `AtomicU32::init` and `SpinLock::init`):

| Constant | Value | Meaning | Valid Operations |
| --- | --- | --- | --- |
| `ORDER_RELAXED` | `0` | Atomicity & per-location modification order only; no cross-location ordering | Load, Store, RMW, CAS, Fence (no-op) |
| `ORDER_ACQUIRE` | `1` | Subsequent reads/writes cannot be reordered before this operation | Load, RMW, CAS (succ/fail), Fence |
| `ORDER_RELEASE` | `2` | Prior reads/writes cannot be reordered after this operation | Store, RMW, CAS (succ only), Fence |
| `ORDER_ACQ_REL` | `3` | Combined Acquire + Release | RMW, CAS (succ only), Fence |
| `ORDER_SEQ_CST` | `4` | Acquire/Release plus single total order across all `SeqCst` operations | Load, Store, RMW, CAS (succ/fail), Fence |

Invalid orderings (e.g., `Release`/`AcqRel` on load, `Acquire`/`AcqRel` on store, `Release`/`AcqRel` on CAS failure, or CAS `fail_ord > succ_ord`) are **compile-time errors**.

### Target Hardware Instruction Mappings

| Operation | x86-64 (TSO) | AArch64 | RV64A |
| --- | --- | --- | --- |
| `atomic_load` (Relaxed) | `mov` | `ldr` | `lw` / `ld` |
| `atomic_load` (Acquire/SeqCst) | `mov` (TSO) | `ldar` | `lw`/`ld` + `fence r, rw` (`fence rw, rw` before SeqCst) |
| `atomic_store` (Relaxed) | `mov` | `str` | `sw` / `sd` |
| `atomic_store` (Release) | `mov` (TSO) | `stlr` | `fence rw, w` + `sw`/`sd` |
| `atomic_store` (SeqCst) | `xchg` (implicit `lock`) | `stlr` | `fence rw, w` + `sw`/`sd` + `fence rw, rw` |
| `atomic_xchg` | `xchg` | `ldaxr`/`stlxr` loop | `amoswap.{w,d}.aqrl` |
| `atomic_fetch_add` / `sub` | `lock xadd` | `ldaxr`/`stlxr` loop | `amoadd.{w,d}.aqrl` |
| `atomic_fetch_and`/`or`/`xor` | `lock cmpxchg` loop | `ldaxr`/`stlxr` loop | `amo{and,or,xor}.{w,d}.aqrl` |
| `atomic_cas` | `lock cmpxchg` | `ldaxr`/`stlxr` loop | `lr.{w,d}.aqrl` / `sc.{w,d}.aqrl` loop |
| `memory_fence` (Acquire/Release/AcqRel) | compiler barrier (TSO) | `dmb ishld` / `dmb ish` | `fence r, rw` / `fence rw, w` / `fence rw, rw` |
| `memory_fence` (SeqCst) | `mfence` | `dmb ish` | `fence rw, rw` |
| `compiler_fence` | no machine insn (compiler barrier only) | no machine insn | no machine insn |

Data races (unsynchronized concurrent accesses to the same memory location where at least one is a write) are undefined behavior.

---

## 6. Future Ownership, Borrowing, and Effect Extension Points

Opacity (`pub opaque`), nominal address types (`PhysAddr`, `UserPtr<T>`), and explicit `unsafe` establish **type-level domain separation and auditability**, not exclusive ownership or lifetime checking. Dewdrop's native memory layer is intentionally structured so future compiler milestones can layer compile-time guarantees on top without breaking ABI or existing checked `&T` code:
- **Linear / affine ownership wrappers:** `Owned<T>`, `Borrow<T>`, `MutBorrow<T>`, and `Pinned<T>` (transparent at ABI level, enforcing unique ownership, non-escaping scoped borrows, and non-relocatable intrusive-list/DMA nodes statically).
- **Execution-context effect checking:** Static tracking of `no_alloc`, `no_sleep`, `irq_safe`, and `may_fault` effects to prevent sleeping in spinlock/IRQ contexts or unbounded stack recursion in kernel trap handlers.
- **Kernel fault tables:** Compiler-assisted fixup sections (`.dew_extable`) for `UserPtr<T>` `copy_from_user`/`copy_to_user` page-fault recovery without dynamic exception unwinding.
