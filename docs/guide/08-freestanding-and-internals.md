# Freestanding Dew & Compiler Internals

This guide is for systems programmers, runtime authors, and compiler contributors who want to understand how Dewdrop compiles itself with **no AST**, runs **libc-free**, and implements its own runtime in **freestanding Dew**.

---

## 1. Freestanding Dew (`freestanding;`)

Dewdrop's entire production checked runtime (`runtime/checked/`) and compiler driver (`runtime/driver/`) are written in **freestanding Dew**—a restricted, trusted subset of Dew with zero hidden runtime calls.

Place `freestanding;` as the very first tokens of the first source file in a compilation unit:

```dew
freestanding;

extern "dew.raw" {
    fn raw_load8(address: U64) -> U32 = "load8"
    fn raw_store8(address: U64, value: U32) -> Unit = "store8"
}

export fn copy_one_byte(src: U64, dst: U64) -> U32 {
    let byte = raw_load8(src)
    raw_store8(dst, byte)
    byte
}
```

### What `freestanding;` disables
- Suppresses the `Option`/`Result` prelude.
- Omits all implicit scratch marks, restores, foreign `dd_enter`/`dd_leave` gates, and recursion guards.
- Rejects structs, enums, arrays, strings, generics, `spawn`/`join`, `test` declarations, and *any* operation that would require calling a managed trap helper (such as checked division by zero unless proven nonzero, or `assert`).
- Exposes native `export fn` symbols under their **exact** names (no `dw_` prefix).

### What `freestanding;` unlocks

Three trusted `extern` namespaces become available (and are rejected in ordinary checked Dew):

| Namespace | Availability | Capabilities |
| --- | --- | --- |
| **`extern "dew.raw"`** | Native & Wasm | Compiler-lowered machine intrinsics (never emitted as imports):<br>• Little-endian memory: `load8/16/32/64`, `store8/16/32/64`<br>• Bitcasts: `i32_from_bits`, `i64_from_bits`, `f32_from_bits`, `f64_from_bits`, and `*_bits`<br>• Unchecked math: `u32_div_nonzero`, `u32_rem_nonzero`<br>• Bulk memory: `memcpy`, `memmove`, `memset` (native); `move`, `fill`, `copy_from_application`, `copy_to_application`, `application_load8/store8`, `memory_size/grow`, `application_size/grow` (Wasm)<br>• Native atomics: `atomic_load_{relaxed,acquire}_{u32,u64}`, `atomic_store_{relaxed,release}_{u32,u64}`, `atomic_exchange_acqrel_u32`, `atomic_compare_exchange_acqrel_u32`<br>• Per-hart anchors & compile-time caps: `per_hart_{tp,sscratch,gs,fs,tpidr_el0,tpidr_el1}_{get,set}` (for `-Dper_hart=...`), `config_max_{specializations,scratch_slots,recursion_depth}`<br>• Indirect call & traps: `call_u32(fn_addr, arg)` (native), `linux_thread_key()` (Linux: `fs:0`/`tpidr_el0`/`tp`), `hardware_trap()` |
| **`extern "dew.platform"`** | Native only | Direct, unguarded calls to OS or fixed-assembly platform leaf symbols (`dd_os_reserve`, syscall wrappers, etc.). Cannot call back into symbols exported by the same freestanding unit. |
| **`extern "dew.address"`** | Native only | Zero-argument `() -> U64` bindings returning the PC-relative address (`lea sym(%rip)` / `adrp+add`) of a data or function symbol in the linked image. |

On Wasm, freestanding units emit two memories (`memory` = memory 0 for runtime state, `$application` = memory 1) with zero `rt.*` imports.

> For the complete freestanding ABI, syscall tables, and memory ordering rules, see the [Runtime Specification & Platform Contract](../runtime.md#compilation-and-effect-contract) and [Checked Storage Layout](../../runtime/checked/layout.md).

---

## 2. Architecture of the Self-Hosted Compiler (`self_host/`)

Dewdrop is intentionally built **without an Abstract Syntax Tree (AST)**. Every design choice optimizes for predictable linear-time compilation and minimal resident memory.

### High-level pipeline

```mermaid
flowchart LR
    src["Source Files<br/>(2 sliding windows: 32 KiB / 4 KiB)"]
    lex["Lexer + #feature<br/>(zero-alloc offset pairs)"]
    decl["Pass 1: Declaration Index<br/>(module.dew, symbol hash table)"]
    types["Type & Layout Resolution<br/>(structs, enums, generics, aliases)"]
    tape["Pass 2: Direct-to-SSA Tape<br/>(7-word rows, no AST)"]
    opt["Analysis & Rewrites<br/>(range/variant proofs, DCE,<br/>loop unroll & SIMD reduce,<br/>return/arg fact fixed-point)"]
    pack["Packed Retained Tapes<br/>(width-tag compressed bytes)"]
    reach["Task Validation &<br/>Reachability Pruning"]
    emit["Backend Emission<br/>(Wasm / x86-64 / AArch64 / RV64 ELF)"]

    src --> lex --> decl --> types --> tape --> opt --> pack --> reach --> emit
```

### Four key engineering ideas

1. **Zero-allocation lexing over sliding source windows:**
   The driver (`runtime/driver/scanner.dew`) stitches all input files into one virtual 32-bit offset space separated by virtual `\n` bytes and caches just **two source windows** (32 KiB for the first file or files > 64 KiB; 4 KiB for smaller files). Tokens in `self_host/10_frontend/lexer.dew` are packed `(start, end)` `U64` byte-offset pairs—lexing allocates nothing.
2. **Direct-to-SSA 7-word tape:**
   Parsing emits SSA instructions directly into a flat 7-word-per-row working tape (`self_host/10_frontend/scalar_tape.dew`). There is never a tree of heap-allocated AST nodes.
3. **Compressed retained tapes (`ds_compiler_save_tape` / `ds_compiler_load_tape`):**
   After analyzing each function (and specializing generics on demand), the compiler packs its 7-word rows using a 2-bit-per-field width tag (dropping zero fields and parser-only metadata) into a compact byte buffer. Once reachability and interprocedural return/argument facts (`return_facts.dew`) converge, each reachable function is decoded on the fly into the target backend—and the native backend even **reuses the packed tape memory** for emitted machine code (`reuse_native_span` in `elf.dew`)!
4. **Linear scaling & tiny footprint:**
   On a Ryzen 7 8845HS (Linux x86-64 release build, measured 2026-12-02 in [`docs/retained-tape-scaling.md`](../retained-tape-scaling.md#full-compiler-self-build-2026-12-02)):
   - Compiling the entire **40-file** self-hosted compiler (~714 KiB of Dew source) takes **102.13 ms median** to `wasm32-wasi` and **107.48 ms median** to `x86-64`, using **1,984 KiB (1.94 MiB) peak RSS**.
   - On the synthetic retained-tape scaling benchmark (`docs/retained-tape-scaling.md`), compiling **16,384** distinct public routines takes **196 ms** (5.96 MiB RSS) for Wasm and **223 ms** (8.05 MiB RSS) for x86-64—linear at ~12–14 µs and ~336–450 bytes of RSS per routine.

---

## 3. Codebase Map: Navigating `self_host/`

All **70** source files in `self_host/sources.txt`, grouped by subsystem:

| Subsystem | Files | What to Look Here For |
| --- | --- | --- |
| **Lexing & Guards** | `lexer.dew`, `features.dew`, `freestanding.dew`, `guards.dew` | Token scanning, `#feature` skipping, freestanding validation & raw intrinsics, top-of-function `guard` declarations |
| **Types, Layouts & Pointers** | `scalar_types.dew`, `float_bits.dew`, `simd.dew`, `type_syntax.dew`, `generic_types.dew`, `generic_routines.dew`, `native_layout.dew`, `native_ptr.dew` | Exact base-$2^{32}$ decimal-to-IEEE-754 float parsing, type interning, `&T` shorthand, generic inference & monomorphization, `#repr`/`#align` layouts, inline arrays `[T; N]`, `unsafe` raw pointers/atomics/alloca/fn pointers/RV64 S-mode privileged ops |
| **Aggregates & Data** | `records.dew`, `tuples.dew`, `enums.dew`, `arrays.dew`, `byte_sequences.dew` | Struct/enum word layouts, recursive arena boxing, array/ref lowering, 256-byte string literal checkpoints |
| **SSA Tape, IR & Control** | `ir_opcodes.dew`, `ir_dump.dew`, `scalar_tape.dew`, `tape_normalize.dew`, `verify_ir.dew`, `tape_loader.dew`, `control.dew`, `variables.dew`, `loops.dew`, `match.dew`, `tasks.dew` | Single-source-of-truth SSA schema constants, `--dump-ir` tape disassembler, core 7-word SSA tape, post-frontend normalization, opt-in `--verify-ir` / `--verify-after-each-pass` verifier, `--tape-ir` direct SSA-tape loader, `var` unified `OP_PHI` + `OP_EDGE_MOVE`, exhaustive `match` + variant facts, `spawn`/`join` affine verification |
| **Debug Metadata** | `debug_tape.dew`, `native_debug.dew`, `native_debug_types.dew` | Parallel debug side-table (`dbg` / `debug_side_remap`, extracted from `OP_DEBUG` post-normalization), `.dew.debug` (`DEWDBG02`), `.debug_dew_types` (`DEWTYP01`), `.debug_dew_sources` (`DEWSRC01`) |
| **Shared Mid-End & Vector Planning** | `range_proofs.dew`, `loop_rewrites.dew`, `loop_vector_reduction.dew`, `byte_reduction.dew`, `tape_index.dew`, `seg_liveness.dew`, `native_ssa_opt.dew`, `recur_opt.dew`, `copy_elision.dew`, `vec_loop_plan.dew`, `vec_idioms.dew`, `return_facts.dew` | Path-sensitive bounds/null proofs, loop unrolling & SIMD byte reductions, $O(N)$ `TapeIndex`, segmented liveness with loop-depth weighting, `TargetProfile`-gated shared Tape IR passes (LICM/IVSR, if-conversion, CSE), recursive TCO/shrink-wrapping/self-inlining, last-use `OP_OBJECT_COPY` elision, unified 4-ISA `VEC_PLAN` & idioms, interprocedural return-fact ranges & array min-length propagation |
| **Wasm & JS Backends** | `wasm_runtime.dew`, `scalar_wasm.dew`, `wasm_vec_emit.dew`, `js_abi.dew` | Runtime service import planning, multi-memory core Wasm binary writer, 128-bit Wasm SIMD `VEC_PLAN` emitter, `wasm32-js` (`DEWJS01`) ESM metadata |
| **Native Backends** | `native_bytes.dew`, `x86.dew`, `aarch64.dew`, `riscv64.dew`, `native_machine.dew`, `native_simd.dew`, `native_clobber.dew`, `x86_schedule.dew`, `native_map.dew`, `native_tape.dew`, `x86_abi.dew`, `x86_peepholes.dew`, `x86_vec_emit.dew`, `x86_backward.dew`, `native_aarch64.dew`, `aarch64_vec_emit.dew`, `aarch64_backward.dew`, `native_rv64.dew`, `rv64_vec_emit.dew`, `rv64_backward.dew`, `elf.dew` | Machine-code encoders (x86-64, AArch64, RV64GC + Zba/Zbb + S-mode + RVV 1.0), register-clobber & spill planning, 4-phase backward emitters for all 3 native ISAs (`x86_backward.dew`, `aarch64_backward.dew`, `rv64_backward.dew`), thin `VEC_PLAN` emitters for AVX2/NEON/RVV 1.0, SSE2/NEON/RVV/FP16 codegen, relocatable ELF64 writer |
| **Orchestration** | `module.dew`, `main.dew` | Top-level compilation pipeline, `local` visibility & prelude installation, `--test`/`--bench` emission, entry point & diagnostics |

---

## 4. Runtime, Driver & Self-Hosted Tooling Architecture

- **`runtime/checked/`:** The freestanding Dew implementation of memory regions (`aggregates.dew`, `references.dew`, `roots.dew`, including 256 scratch slots and packed 64-byte-aligned `Array<U8>` with 64-byte zeroed slack), numeric traps (`numeric.dew`), lifecycle & callbacks (`lifecycle.dew`), task pool & OS thread backends (`tasks.dew`, `tasks_{linux,macos,windows}.dew`), accelerated collection & SWAR/SIMD bulk byte/UTF-8 kernels (`collections_*.dew`, `ds_bytes_*`, `ds_utf8_*`), Zig-style streams, sync FS, and process/net backends across Linux, macOS, and Windows (`streams.dew`, `fs.dew`, `stdlib_io_{macos,windows}.dew`, `stdlib_proc_{macos,windows}.dew`, `net*.dew`, `stdlib_io_wasip2.dew`, `wasi2_cabi.dew`), host TLS (`tls*.dew`, `tls_linux_openssl.c`), `wasm32-js` runtime (`wasm_js.dew`), and stdlib native services (`bytes.dew`, `codecs.dew`, `url.dew`, `json.dew`, `files.dew`, `time.dew`, `http.dew`).
- **`runtime/driver/`:** The freestanding Dew compiler host—CLI parsing (`options.dew`), 2-3-4 B-tree feature flag table (`features.dew`), source window cache (`scanner.dew`, `sources.dew`), 3 KiB artifact stager (`artifact.dew`), retained-tape packer (`tape.dew`), and Linux/macOS `dew test` dispatcher (`test_command.dew`).
- **`runtime/bench/`:** Freestanding native benchmark harness (`native_harness.dew`) used by `dew bench`.
- **`runtime/linux/` & `runtime/foundation/`:** Minimal assembly adapters for libc-free Linux startup/syscalls/TLS (x86-64, AArch64, RV64), macOS entry (`macos_entry.S`), Windows entry & Win64 ABI thunks (`windows_abi.S`, `ws2_32.def`), per-hart freestanding scratch context (`per_hart_scratch.dew`), plus `runtime/linux/compiler_hot_paths.S` (x86-64/RV64 hot-path fast routines for compiler builds). Checked-runtime ABI shims (`macos_abi.S`, `windows_net_abi.S`, `stdlib_io_wasi.wat`) live alongside their callers in `runtime/checked/`.
- **`runtime/wasm/`:** WAT host glue for WASI Preview 1 (`wasi.wat`), pure WASI 0.2 (`wasi2_os.wat`, `wasi2-wit/`), Facet 0.1 (`facet.wat`), command entry (`command.wat`), and legacy WASI 0.2 socket WIT (`sockets-wit/`).
- **`tooling/` & `dewbug/`:** Self-hosted Dew developer tools—the CLI driver (`tooling/cli/`, including `dew.json`, `dew self-host`, and automatic stdlib resolution), `dewlink` (with on-demand runtime linking, bare-metal `--os none`, & executable DCE), `dewtest` & `dewbench`, the zero-AST streaming formatter (`tooling/fmt/dew_fmt.dew`), the Wasm-backed LSP language service core (`tooling/analysis/`), the disassembler (`dewdis`), differential fuzzers (`dewfuzz`, `dewtapefuzz`), Linux `dewpkg`, and the 100% self-hosted zero-libc debugger (`dewbug/`).

---

## 5. Self-Hosting, Fixed-Point & Stripped Releases

Dewdrop verifies a **true byte-identical self-hosting fixed point**:

```sh
# 1. Build the self-hosted compiler through a 3-stage fixed point (seed -> stage1 -> stage2 -> stage3)
just self-host

# 2. Rebuild the compiler with ITSELF (both native and WASI) and assert byte identity!
just check-self-host-native-rebuild

# 3. Produce a compact stripped Linux x86-64 release and verify identical Wasm output
just release-linux
```

`just release-linux` keeps the debuggable binary at `build/dewdrop-dew` and writes a stripped executable at `build/dewdrop-dew-stripped`, then compiles the entire `self_host/` source with both and checks with `cmp` that their outputs match byte for byte.

---

## 6. Self-Hosted Compiler Capabilities

The legacy Goose Stage-0 bootstrap (`compiler/*.goose`) was retired after `v0.1.0` (preserved at tag `bootstrap-goose-final`). Today `build/dewdrop-dew` (invoked via `./dew`) is the sole, 100% self-hosted compiler:

| Capability | Self-Hosted (`build/dewdrop-dew` via `./dew`) |
| --- | --- |
| **CLI style** | `./dew [SUBCOMMAND] [OPTS] [SRC ...]` (auto-discovers `dew.json` + stdlib modules; bare invocation compiles to stdout) |
| **Targets** | `x86_64` (AVX2/FMA/BMI), `aarch64` (128-bit NEON), `riscv64` (RV64GC + Zba/Zbb default; `-Drvv=true` for RVV 1.0; OpenSBI S-mode kernels), `wasm32-wasi`, `wasm32-unknown`, `wasm32-js` (`wasm-js`) (+ `-fp16`), all with 4-ISA `VEC_PLAN` auto-vectorization |
| **Function parameters** | Up to 32 parameters (stack spill + target-aware warning >6 x86-64 / >8 AArch64 & RV64) |
| **Methods & namespaces** | Type-namespaced functions (`fn Type::name<t>(...) -> Ret`), first-parameter dot calls, and automatic `T` ↔ `Ref<T>` value/ref aliasing |
| **Arrays & iteration** | General `Array<T>` element types (scalars, `String`, `Ref<T>`, inline structs/enums/tuples), struct-owned growable arrays, packed 64B-aligned `Array<U8>`, `for item in array` / `for (a, b) in pairs`, and `.push(...)` |
| **Scoped tasks (`spawn`/`join`)** | Parallel native worker pool on x86-64/AArch64/RV64 (Linux, macOS, Windows); deterministic serial execution on Wasm |
| **First-class `test` & `bench`** | Full `--test` and `--bench` (`black_box`) emission + `dew test` / `dew bench` |
| **Source debugging (`--debug-info`)** | Full native & Wasm debug info (`DEWDBG02`, `DEWTYP01`, `DEWSRC01`) |
| **Linking & footprint** | On-demand runtime group linking and executable dead-function elimination (DCE) |
| **Diagnostics** | Line/column locations (`--> file:line:col`) with source snippet & ASCII caret (`^`) (+ freestanding dependency & spill warnings) |
| **Self-hosting fixed point** | Compiles itself byte-for-byte identically natively and under Wasmtime (`seed -> stage1 -> stage2 == stage3`) |

---

## 7. Contributor Verification Recipes

Run `just --list` for all recipes. Key verification gates:

```sh
just pre-pr                         # CI-critical local meta-gate
just check                          # Stdlib, feature flags, opaque/newtypes, methods, local, &T, and profile caps
just check-verify-ir                # Opt-in SSA IR verifier (--verify-ir) & capacity guards
just check-vec-loop-plan            # Mid-end VEC_PLAN IR, TargetProfile gating & 4-ISA parity
just check-backend-isolation        # Cross-backend isolation boundaries in self_host/
just check-ir-schema                # Single-source-of-truth IR schema & raw-opcode ratchet
just check-cross                    # Cross-target x86-64, AArch64, and RV64 (scalar + explicit -Drvv=true RVV) QEMU checks
just check-encoders                 # Self-hosted x86-64, RV64 privileged, and RV64 Zba/Zbb encoder checks
just check-wasm-runtime             # Linked WASI Preview 1 and Facet 0.1 checks under Wasmtime
just check-wasm-js                  # wasm32-js ESM + TypeScript bundle verification
just check-desktop                  # macOS and Windows runtime checks (pass WINE=... on Linux)
just check-scoped-tasks             # Parallel task executor + WASI serial semantics
just check-stdlib-modules           # Core & collection stdlib modules (hash, json, bytes, fs, collections, ...)
just check-io-net-tls-wasi2         # Zig-style streams, sync FS, IPv4/IPv6 TCP+UDP, WASI 0.2, host TLS 1.3
just check-foreign-imports          # extern blocks and dew.lock package resolution
just check-wide-params              # Up to 32 function parameters & target spill warnings
just check-bench                    # First-class bench / black_box / ./dew bench suite
just check-fmt                      # Zero-AST streaming Dew formatter suite
just check-language-service         # TextMate grammar, Wasm-backed LSP, and formatter suite
just check-dewbug                   # 100% self-hosted dewbug debugger checks
just check-checked-runtime          # Production Dew checked runtime verification
just check-fuzz                     # 15-seed 4-target differential fuzz smoke (dewfuzz)
just check-tape-fuzz                # 20-seed 4-target direct SSA-tape fuzz smoke (dewtapefuzz)
just check-self-host-native-rebuild # Full self-rebuild & byte-identical fixed-point gate
```

**Next:** [Quick Reference & Cheat Sheet →](09-cheat-sheet.md)
