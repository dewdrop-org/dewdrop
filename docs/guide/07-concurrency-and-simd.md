# Scoped Concurrency & SIMD Programming

This guide covers Dew's two built-in performance engines: **lexically scoped parallel tasks (`spawn` / `join`)** and **128-bit SIMD vectors (including optional FP16)**, plus the automatic loop optimizations the compiler applies behind the scenes.

---

## 1. Scoped Concurrency (`spawn` and `join`)

*Available in the self-hosted compiler (`build/dewdrop-dew`).*

Dew provides **structured, lexically scoped concurrency** with zero data races, zero thread leaks, and zero shared mutable state.

### Basic syntax

```dew
fn square(value: U32) -> U32 {
    value * value
}

fn hypotenuse_squared(a: U32, b: U32) -> U32 {
    let left = spawn square(a)
    let right = square(b)
    join left + right        // `join` is a unary prefix operator!
}

test "scoped spawn and join" {
    assert(hypotenuse_squared(3, 4) == 25)
}
```

Notice two subtle syntax details:
1. **`join` is a prefix operator**, binding more tightly than binary operators (`join left + right` means `(join left) + right`).
2. Because it is a prefix operator rather than a call syntax, you can still define ordinary functions named `join(x)` without conflict!

### Compile-time safety rules

The self-hosted compiler (`self_host/10_frontend/tasks.dew`) statically proves every task is safe before emitting any code:

| Rule | Why & What Happens |
| --- | --- |
| **Worker signature `(U32) -> U32`** | The spawned function must be a directly named Dew function taking one `U32` and returning `U32`. The argument is evaluated once and copied by value. |
| **Pure Dew call graph** | Neither the worker nor any function it transitively calls may invoke an `extern` function (checked across the whole call graph). Workers *can* allocate local arrays, call helpers, recurse (`recursive fn`), and spawn nested child tasks of their own! |
| **Affine / linear handle** | A task binding must be immutable (`let`), cannot be copied, stored in structs/arrays, or passed to functions. Its only expression use is `join name`. |
| **Every `join` must be live** | Static fixed-point dataflow proves that on every incoming control-flow path, `join name` executes on a still-outstanding task. Double-joining or joining a task that was only conditionally joined earlier is a compile error. |
| **Automatic scope-exit join** | Leaving a block—whether by normal fallthrough, `return`, `break`, or `continue`—automatically waits for any unjoined tasks declared in that block and discards their results. Tasks can **never** outlive their declaring scope. |

Example with early returns and loop exits (all completely safe!):

```dew
fn search_pair(seed: U32) -> U32 {
    let bg = spawn square(seed)
    if seed == 0 {
        return 0             // compiler automatically joins `bg` before returning!
    }
    join bg
}

fn sum_squares(limit: U32) -> U32 {
    var i = 0u32
    var total = 0u32
    while i < limit {
        let task = spawn square(i)
        i = i + 1
        if i == 3 {
            continue         // `task` is automatically joined before next iteration
        }
        total = total + join task
    }
    total
}
```

### How the runtime executes tasks

- **WebAssembly / WASI:** Tasks lower directly to serial execution (no threads, no task runtime linked). Your code still obeys the exact same completion and trap semantics.
- **Native (`x86_64`, `aarch64`, and `riscv64` on Linux; `x86_64` and `aarch64` on macOS and Windows):** The linker automatically links the task executor *only* if your program uses `spawn`/`join`.
  - Starts up to **2 background worker threads** lazily on the first `spawn` (Linux: `clone` + 64 KiB guarded 1 MiB stacks + futexes; macOS: `pthread` + mutex/cond; Windows: `CreateThread` + `SRWLOCK`/`CONDITION_VARIABLE`).
  - Uses a bounded **16-entry job queue** and **64 task records**.
  - **Isolated activation contexts:** Each active task gets its own 384 KiB (`393,216` bytes: 360.5 KiB owner context + task slab/link metadata) checked scratch/arena context (reused across tasks on the same thread) and inherits the parent's recursion depth. No data is shared; a trap in any child terminates the whole program.
  - **Graceful inline fallback & work-stealing:** If the queue or 64-record pool is full (or workers are set to 0), `spawn` runs inline immediately; `join` can also steal a queued child and run it inline before blocking.
  - **Runtime tuning via environment variables:**
    - `DEW_TASK_WORKERS=0|1|2` (`0` forces inline execution for deterministic debugging)
    - `DEW_TASK_QUEUE=1..16` (controls pending queue capacity)

---

## 2. 128-Bit SIMD and FP16

Dew exposes portable 128-bit SIMD vector types that map cleanly to **x86-64 SSE2/AVX2** (plus AVX-512 FP16/VL), **AArch64 Advanced SIMD / NEON** (plus FP16), **RV64 RVV 1.0** (plus Zvfh; default `riscv64` targets scalar RV64GC with zero RVV instructions until `--rvv` is passed for loop auto-vectorization), and **WebAssembly SIMD128** (plus the Wasm FP16 proposal).

### Vector types

| Type (lowercase alias) | Lanes | Element Width |
| --- | --- | --- |
| `V128` (`v128`) | untyped raw 128 bits | 128-bit bag of bits |
| `I8x16` / `U8x16` | 16 signed / unsigned bytes | 8-bit |
| `I16x8` / `U16x8` | 8 signed / unsigned ints | 16-bit |
| `I32x4` / `U32x4` | 4 signed / unsigned ints | 32-bit |
| `I64x2` / `U64x2` | 2 signed / unsigned ints | 64-bit |
| `F16x8` (`f16x8`) | 8 IEEE half-precision floats | 16-bit |
| `F32x4` (`f32x4`) | 4 IEEE single-precision floats | 32-bit |
| `F64x2` (`f64x2`) | 2 IEEE double-precision floats | 64-bit |

SIMD values can be locals, function parameters, and return values inside Dew, but cannot be fields of structs/enums/tuples, `Array<T>` elements, or foreign/exported ABI parameters.

### Built-in SIMD intrinsics

| Operation | Purpose |
| --- | --- |
| `simd_v128(low: U64, high: U64) -> V128` | Construct raw 128-bit value from two `U64` halves |
| `simd_u32x4(a, b, c, d)` | Construct `U32x4` from four `U32` lanes |
| `simd_splat::<Vec>(scalar)` (or `simd_splat<Vec>(scalar)` / inferred) | Broadcast a scalar across every lane |
| `reinterpret::<Vec>(v)` | Bit-preserving 128-bit lane view cast |
| `simd_extract(vec, lane_lit)` | Extract lane at a compile-time constant index |
| `simd_replace(vec, lane_lit, val)` | Return a copy with one lane replaced |
| `simd_add(a, b)`, `simd_sub(a, b)` | Lane-wise add/subtract (integer lanes wrap) |
| `simd_mul(a, b)` | Lane-wise multiply (16-, 32-, 64-bit integer and float lanes) |
| `simd_div(a, b)` | Lane-wise divide (floating-point vectors only) |
| `simd_sum(v)` | Horizontal sum of lanes |
| `simd_and(a, b)`, `simd_or(a, b)`, `simd_xor(a, b)`, `simd_andnot(a, b)` | Bitwise 128-bit operations |
| `simd_cmpeq(a, b)`, `simd_lt(a, b)`, `simd_le(a, b)`, `simd_movemask(v)` | Lane-wise comparisons and MSB lane bitmask extraction |
| `simd_sqrt(v)`, `simd_shl(v, n)`, `simd_shr(v, n)`, `simd_rotl(v, n)` | Lane-wise floating-point square root and immediate integer shifts/rotates |
| `simd_shuffle(a, b, ...)`, `simd_swizzle(v, idx)`, `simd_select(mask, t, f)` | Constant 2-input lane shuffle, dynamic 16-byte swizzle, and bitwise vector select |
| `simd_load_{f64x2,u32x4,u8x16}`, `simd_store_{f64x2,u32x4,u8x16}` | Bounds-checked 128-bit packed array loads and stores (plus 256-bit `f64x4`/`u32x8`/`u64x4` loads & stores and `simd_load_u8x32` on x86-64 AVX2) |

### Lane extraction rules

- `I8x16` and `I16x8` lanes sign-extend to `I32`.
- `U16x8` lanes zero-extend to `U32`.
- `U8x16` extracts `U8` (or `U32` via `u32_from_u8`).
- `F16x8` extracts each half-precision lane widened to `F32`.
- Lane indices in `simd_extract` and `simd_replace` must be compile-time in-range literals.

### Example: Vectorized F32 math and bit reinterpretation

```dew
fn scaled_add(x: F32, y: F32) -> F32 {
    let a: F32x4 = simd_splat(x)
    let b = simd_replace(simd_splat::<F32x4>(y), 2, 10.0f32)
    let sum = simd_add(a, b)
    let scaled = simd_mul(sum, simd_splat::<F32x4>(2.0f32))
    simd_extract(scaled, 2)
}

test "SIMD F32x4 lanes" {
    assert(scaled_add(11.0f32, 1.0f32) == 42.0f32)
}
```

### Baseline vs. `-fp16` targets

- **Baseline targets** (`x86_64`, `aarch64`, `riscv64`, `wasm32-wasi`, `wasm32-unknown`, `wasm32-js`): support `F16x8` storage, `reinterpret`, bitwise ops, and `simd_extract` (widening to `F32`).
- **FP16 targets** (`x86_64-fp16`, `aarch64-fp16`, `riscv64-fp16`, `wasm32-wasi-fp16`, `wasm32-unknown-fp16`, `wasm32-js-fp16`): unlock packed half-precision arithmetic (`simd_add`, `simd_sub`, `simd_mul`, `simd_div`, `simd_splat::<F16x8>`, `simd_replace`). Requires CPU/engine support: AVX-512 FP16 + VL on x86-64, FP16 on AArch64, Zvfh on RV64, or the Wasm FP16 proposal.

---

## 3. Automatic Loop Optimizations & Cross-Target Auto-Vectorization

Even when you write plain scalar Dew loops, the self-hosted compiler's target-independent SSA passes (`range_proofs.dew`, `loop_rewrites.dew`, `loop_vector_reduction.dew`, `byte_reduction.dew`, `native_ssa_opt.dew`) and unified mid-end `VEC_PLAN` vectorizer (`vec_loop_plan.dew`, `vec_idioms.dew`; see [`docs/internals/vec-plan-ir.md`](../internals/vec-plan-ir.md)) run across **all four target ISAs** (`x86_64`, `aarch64`, `riscv64`, and `wasm32`):

1. **Counted loop unrolling & shared pure-SSA loop opts:** Unit-step loops with small statically known trip counts unroll on the SSA tape, while `mem2reg.dew`, direct-operand `OP_MEM_LOAD`/`OP_MEM_STORE`, guards, bounds checks, LICM/IVSR, loop-invariant address calculations, and `--prove`-verified facts (`proof_opt_bridge.dew`) hoist and eliminate checks across x86-64, AArch64, RV64, and Wasm32.
2. **Unified 4-ISA `VEC_PLAN` auto-vectorization (strictly backend-isolated thin emitters):**
   - **x86-64 (`x86_vec_emit.dew`, `native_map.dew`):** 256-bit AVX2/FMA/BMI (with 128-bit SSE2 fallback) `VEC_PLAN` lowering enabled by default (x86-64-v3), including raw-pointer C99/unsafe loops (`VSTREAM_FLAG_RAW_PTR`).
   - **AArch64 (`aarch64_vec_emit.dew`):** 128-bit NEON+FMA `VEC_PLAN` lowering (including 64-bit induction variables and saturating `fcvtzs v.2d + xtn`) alongside the 4-phase backward AArch64 emitter (`aarch64_backward.dew`).
   - **RV64 (`rv64_vec_emit.dew`):** Scalar RV64GC + Zba/Zbb by default so non-vector hardware (like StarFive VisionFive 2) executes cleanly; pass **`--rvv`** to enable VLEN-agnostic RVV 1.0 `VEC_PLAN` lowering alongside the 4-phase backward RV64 emitter (`rv64_backward.dew`).
   - **Wasm32 (`wasm_vec_emit.dew`, `wasm_opt.dew`):** 128-bit WebAssembly `v128` SIMD `VEC_PLAN` lowering over checked linear memory paired with hoisted loop slot probes, i32 pointer narrowing, and linear-scan local coalescing (disable SIMD with `--no-simd`).
3. **Automatic SIMD byte reductions & packed byte kernels:** Zero-based loops that accumulate a `U8` **sum**, **AND**, **OR**, or **XOR** over an immutable `String` lower to a vectorized 128-bit SIMD loop plus a checked scalar remainder on native and Wasm, and stdlib byte/UTF-8 operations run on freestanding SWAR/SIMD kernels backed by 64-byte-aligned packed `Array<U8>` buffers with 64 bytes of zeroed slack.

```dew
// Automatically vectorized by `self_host/30_backends/byte_reduction.dew`!
fn xor_checksum(text: String) -> U32 {
    var i = 0u32
    var acc = 0u32
    while i < text.len {
        acc = acc ^ u32_from_u8(text[i])
        i = i + 1
    }
    acc
}
```

**Next:** [Freestanding Dew & Compiler Internals →](08-freestanding-and-internals.md)
