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
| **`extern "dew.raw"`** | Native & Wasm | Compiler-lowered machine intrinsics (never emitted as imports):<br>• Little-endian memory: `load8/16/32/64`, `store8/16/32/64`<br>• Bitcasts: `i32_from_bits`, `i64_from_bits`, `f32_from_bits`, `f64_from_bits`, and `*_bits`<br>• Unchecked math: `u32_div_nonzero`, `u32_rem_nonzero`<br>• Bulk memory: `memcpy`, `memmove`, `memset` (native); `move`, `fill`, `copy_from_application`, `copy_to_application`, `application_load8/store8`, `memory_size/grow`, `application_size/grow` (Wasm)<br>• Native atomics: `atomic_load_{relaxed,acquire}_{u32,u64}`, `atomic_store_{relaxed,release}_{u32,u64}`, `atomic_exchange_acqrel_u32`, `atomic_compare_exchange_acqrel_u32`<br>• Per-hart anchors & compile-time caps: `per_hart_{tp,sscratch,gs,fs,tpidr_el0,tpidr_el1}_{get,set}` (for `--per-hart=...`), `config_max_{specializations,scratch_slots,recursion_depth}`<br>• Indirect call & traps: `call_u32(fn_addr, arg)` (native), `linux_thread_key()` (Linux: `fs:0`/`tpidr_el0`/`tp`), `hardware_trap()` |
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
    src["Source Files (Dew, C99, Rust, Zig, Lean 4, K1)<br/>(2 sliding windows: 32 KiB / 4 KiB)"]
    lex["SIMD Lexer + fe_* Substrate<br/>(zero-alloc offset pairs, FeCtVm)"]
    decl["Pass 1: Declaration Index<br/>(module.dew, fe_decl_graph)"]
    types["Type & Layout Resolution<br/>(fe_types, #repr(C|k1|zig|rust))"]
    tape["Pass 2: Direct-to-SSA InstructionTape<br/>(8x32-bit TapeItem, no AST)"]
    prove["Optional --prove / CIC / Borrow Check<br/>(proof_side + K_CORE + borrow_check)"]
    opt["Legalization & Pure-SSA Rewrites<br/>(ir_legalize, mem2reg, inlining,<br/>DCE, VEC_PLAN, return-fact fixed-point)"]
    pack["Packed Retained Tapes<br/>(width-tag compressed bytes)"]
    reach["Task Validation &<br/>Reachability Pruning"]
    emit["Backend Emission<br/>(native_bw_core: x86-64/AArch64/RV64<br/>+ Wasm32 SIMD/tail-calls)"]

    src --> lex --> decl --> types --> tape --> prove --> opt --> pack --> reach --> emit
```

### Four key engineering ideas

1. **Zero-allocation lexing over sliding source windows:**
   The driver (`runtime/driver/scanner.dew`) stitches all input files into one virtual 32-bit offset space separated by virtual `\n` bytes, tags files with 4-bit language IDs (`.dew`, `.c`, `.rs`, `.zig`, `.lean`, `.k1`), and caches just **two source windows** (32 KiB for the first file or files > 64 KiB; 4 KiB for smaller files). Tokens in `self_host/10_frontend/lexer.dew` and `fe_scan_simd.dew` are packed `(start, end)` `U64` byte-offset pairs—lexing allocates nothing.
2. **Direct-to-SSA 8×32-bit `InstructionTape` (`TapeItem`):**
   Every frontend lowers directly into a flat, strongly-typed `Array<TapeItem>` (`self_host/00_schema/instruction_tape.dew`) with dense 0-based `NodeId` indexing. There is never a tree of heap-allocated AST nodes.
3. **Compressed retained tapes (`ds_compiler_save_tape` / `ds_compiler_load_tape`):**
   After analyzing each function (and specializing generics on demand), the compiler packs its rows using a 2-bit-per-field width tag (dropping zero fields and parser-only metadata) into a compact byte buffer. Once reachability and interprocedural return/argument facts (`return_facts.dew`) converge, each reachable function is decoded on the fly into the target backend—and the native backend even **reuses the packed tape memory** for emitted machine code (`reuse_native_span` in `elf.dew`) and folds identical tapes (`elf_fold_identical_tapes`)!
4. **Linear scaling & tiny footprint:**
   On a Ryzen 7 8845HS (Linux x86-64 release build, historical 40-file snapshot measured 2026-12-02 in [`docs/retained-tape-scaling.md`](../retained-tape-scaling.md#full-compiler-self-build-2026-12-02)):
   - Compiling the historical **40-file** self-hosted compiler (~714 KiB of Dew source) took **102.13 ms median** to `wasm32-wasi` and **107.48 ms median** to `x86-64`, using **1,984 KiB (1.94 MiB) peak RSS** (run `just check-compile-budget` to measure the current 140-file polyglot compiler; v0.8.0's `InstructionTape` and driver/mid-end sweeps cut compile peak RSS by **-13.2%** and **-28%** respectively).
   - On the synthetic retained-tape scaling benchmark (`docs/retained-tape-scaling.md`), compiling **16,384** distinct public routines takes **196 ms** (5.96 MiB RSS) for Wasm and **223 ms** (8.05 MiB RSS) for x86-64—linear at ~12–14 µs and ~336–450 bytes of RSS per routine.

---

## 3. Codebase Map: Navigating `self_host/`

All **140** source files in `self_host/sources.txt`, partitioned into five strictly ordered numbered layers (`00_schema/`..`40_driver/`, enforced by `just check-layers`):

| Layer | Files | What to Look Here For |
| --- | --- | --- |
| **`00_schema/`** *(13 files)* | `host_abi.dew`, `ir_opcodes.dew`, `module_table.dew`, `native_bytes.dew`, `tape_core.dew`, `instruction_tape.dew`, `wasm_runtime.dew`, `debug_tape.dew`, `eval_semantics.dew`, `proof_tape.dew`, `cic_tape.dew`, `verify_ir.dew`, `tape_normalize.dew` | Single-source-of-truth SSA schema constants, strongly-typed 8×32-bit `TapeItem` / `InstructionTape`, host ABI `extern` hooks, parallel debug (`dbg`), proof (`proof_side`), and proof-only CIC (`cic_tape`) arenas, shared scalar semantics (`eval_semantics.dew`, shared with `dewbug`), post-frontend normalization, and opt-in `--verify-ir` / `--verify-after-each-pass` verifier |
| **`10_frontend/`** *(67 files)* | Shared substrate: `fe_scan_simd.dew`, `fe_types.dew`, `fe_decl_graph.dew`, `fe_builder.dew`, `fe_pattern.dew`, `fe_comptime.dew`<br>Dew (31 files): `lexer.dew`, `parser.dew`, `scalar_tape.dew`, `native_layout.dew`, `proof_lower.dew`, `copy_elision.dew`, `tape_loader.dew`, `module_eval.dew`, ...<br>C99 (5): `c_{lexer,types,decl,expr,stmt}.dew`<br>Rust (5): `rs_{lexer,decl,macro,proc_macro,lower}.dew`<br>Zig (3): `zig_{lexer,decl,lower}.dew`<br>Lean 4 (9): `lean_{lexer,scope,types,expr,decl,match,tactic,tc,unify}.dew`<br>K1 (7): `k1_{lexer,decl,types,comptime,pattern,emit,lower}.dew` | Shared zero-AST `fe_*` substrate and universal `FeCtVm` SSA comptime VM powering all six zero-AST frontends (Dew, C99, Rust, Zig 0.17.1, Lean 4, K1), `#repr(C\|packed\|transparent\|union\|k1\|zig\|rust)` native layouts, `unsafe` raw pointers/atomics/RV64 S-mode ops, `--prove` lowering, last-use `OP_OBJECT_COPY` elision, and `--tape-ir` direct loader |
| **`20_midend/`** *(24 files)* | `ir_legalize.dew`, `borrow_check.dew`, `ssa_analysis.dew`, `return_facts.dew`, `seg_liveness.dew`, `tape_index.dew`, `mem2reg.dew`, `native_ssa_opt.dew`, `recur_opt.dew`, `vec_loop_plan.dew`, `vec_idioms.dew`, `proof_check.dew`, `proof_abstract.dew`, `proof_induct.dew`, `proof_eval.dew`, `proof_goal_stack.dew`, `proof_tactics.dew`, `proof_sat.dew`, `proof_opt_bridge.dew`, `cic_whnf.dew`, `cic_kernel.dew`, `lean_cic_elab.dew`, `language_soundness.dew`, `ir_dump.dew` | ISA-neutral DewIR legalization (`ir_legalize.dew`), Layer-20 CFG-sensitive SSA-tape NLL borrow checker (`borrow_check.dew`), SSA analysis & `TargetProfile`-gated pure-SSA passes (`mem2reg`, inlining, LICM/IVSR, if-conversion, CSE, `VEC_PLAN`), `--prove` trusted linear `K_CORE` kernel + tactics + CDCL/RUP SAT + Lean 4 CIC kernel/elaborator + `K_CORE` optimizer bridge + T1/T2/T3 soundness theorems, and `--dump-ir` tape disassembler |
| **`30_backends/`** *(33 files)* | Shared: `native_bw_core.dew`, `native_machine.dew`, `native_simd.dew`, `native_clobber.dew`, `native_map.dew`, `native_raw.dew`, `native_ptr_emit.dew`, `byte_reduction.dew`, `plan_scalar.dew`, `native_tape.dew`, `native_debug.dew`, `native_debug_types.dew`, `elf.dew`, `proof_jit.dew`<br>`x86`: `x86*.dew` (6) · `aarch64`: `aarch64*.dew`, `native_aarch64.dew` (4) · `rv64`: `riscv64.dew`, `rv64*.dew`, `native_rv64.dew` (4) · `wasm`: `wasm_*.dew`, `js_abi.dew`, `scalar_wasm.dew` (5) | Unified `native_bw_core.dew` 4-phase backward emitters (x86-64, AArch64, RV64GC + Zba/Zbb + S-mode + RVV 1.0), thin `VEC_PLAN` emitters (AVX2/NEON/RVV 1.0/Wasm `v128`), Wasm optimizer with tail calls, 32-bit slot pointers & `VEC_IDIOM`/GEMM SIMD (`wasm_opt.dew`, `wasm_vec_emit.dew`), sandboxed W^X proof JIT (`proof_jit.dew`), register-clobber verifier, identical-tape folding (`elf.dew`), `.dew.debug` / ELF64 writers, and `wasm32-js` (`DEWJS01`) metadata |
| **`40_driver/`** *(3 files)* | `module.dew`, `proof_driver.dew`, `main.dew` | Top-level compilation pipeline orchestration (`compile_module`), `--prove` verification scheduling (`proof_driver.dew`), and executable entry point & diagnostics (`main`) |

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
| **CLI style** | `dew [SUBCOMMAND] [OPTS] [SRC ...]` — 100% compiled Dew CLI (auto-discovers `dew.json` + Cargo + Lake + stdlib modules; includes `dew cc`, `dew lean`, `dew lake`, `dew prove`, and polyglot `dew test`; bare invocation compiles to stdout) |
| **Frontends** | Six zero-AST direct-to-SSA frontends sharing `fe_*` & `FeCtVm`: **Dew**, **C99** (`dew cc`), **Rust** (`.rs` / `--cargo`, SSA-tape NLL borrow checker, top-500 crates.io), **Zig 0.17.1** (`.zig`, isolated allocators, 115/115 behavior + top-500 Zig libs), **Lean 4** (`dew lean`/`dew lake`, CIC kernel, tactics, `MetaM`/`Qq`, `.olean`), and **K1** (`.k1`, 84/84 `suite1` + 20/20 stdlib) |
| **Formal verification (`--prove` / `--prove-strict`)** | First-class contracts (`requires`, `returns`, `invariant`, `decreases`, `prove`, `proof`, `spec fn`, `lemma`, `forall`, `by bmc(N)`), CBMC-style C99 `--prove-c-ub`, full native Lean 4 CIC prover, trusted linear `K_CORE` proof-tape kernel (`proof_check.dew`), gas-metered W^X proof JIT, strictly `K_CORE`-bound optimizer fact bridge (`proof_opt_bridge.dew`), and 426/426 full-repo `--prove-strict` self-verification |
| **Targets** | `x86_64` (AVX2/FMA/BMI), `aarch64` (128-bit NEON), `riscv64` (RV64GC + Zba/Zbb default; `--rvv` for RVV 1.0; OpenSBI S-mode kernels), `wasm32-wasi`, `wasm32-unknown`, `wasm32-js` (`wasm-js`) (+ `-fp16`), all with 4-ISA `VEC_PLAN` auto-vectorization |
| **Function parameters** | Up to 32 parameters (stack spill + target-aware warning >6 x86-64 / >8 AArch64 & RV64) |
| **Methods & namespaces** | Type-namespaced functions (`fn Type::name<t>(...) -> Ret`), first-parameter dot calls, and automatic `T` ↔ `&T` value/ref aliasing |
| **Arrays & iteration** | General `Array<T>` element types (scalars, `String`, `&T`, inline structs/enums/tuples), struct-owned growable arrays, packed 64B-aligned `Array<U8>`, `for item in array` / `for (a, b) in pairs`, and `.push(...)` |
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
just check-c                        # Native C99 frontend (`dew cc`), streaming preprocessor & pure-Dew libc suite
just check-rust                     # Native Rust frontend, SSA-tape NLL borrow checker, Cargo/FeCtVm & 6-lang interop
just check-zig                      # Native Zig 0.17.1 frontend (4 targets, negative diagnostics, traps & Dew interop)
just check-k1                       # Native K1 frontend conformance, runtime helpers & regressions
just check-lean                     # Full native Lean 4 suite (45 stdlib/lean modules, 60-proof corpus, dew lake, interop)
just check-dewir-parity             # 5-way DewIR parity (FeCtVm comptime + 4 ISAs)
just check-formal-verify            # First-class `--prove` formal verification, proof-tape & 426/426 full-repo self-verification
just check-verify-ir                # Opt-in SSA IR verifier (--verify-ir) & capacity guards
just check-vec-loop-plan            # Mid-end VEC_PLAN IR, TargetProfile gating & 4-ISA parity
just check-backend-isolation        # Cross-backend isolation boundaries in self_host/
just check-ir-schema                # Single-source-of-truth IR schema & raw-opcode ratchet
just check-cross                    # Cross-target x86-64, AArch64, and RV64 (scalar + explicit --rvv RVV) QEMU checks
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
