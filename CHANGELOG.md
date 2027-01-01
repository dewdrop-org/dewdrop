# Changelog

All notable changes to Dewdrop are documented in this file.

Dewdrop follows `0.x` pre-1.0 versioning: minor releases (`0.x.0`) may refine syntax, standard library APIs, and CLI ergonomics while we stabilize toward `1.0.0`.

---

## [0.9.0] — 2027-01-01

Major systems/cryptography compiler features, Lean 4 Mathlib 4 & proof-memory reclaim substrate, canonical `#impl(drop)`/`#impl(clone)`/`#impl(fmt)` + `f"..."` template strings, zero-framework `dewdrop.sh` website + multi-file browser playground, 3-round codebase audit sweep, and refreshed 17-language multi-machine benchmarks.

### Highlights

- **Constant-time crypto, Spectre mitigation, x86-64 crypto ISA & `#inline`/`local` inliner (`#290`)**:
  - Added first-class `#constant_time` (with guaranteed branchless `ct_select` and secret-taint/branch/`div` enforcement), `#zeroed` (stack-frame spill & caller-saved register scrubbing on function epilogue), `speculation_barrier()` (`lfence` on x86-64, `csdb` on AArch64), x86-64 hardware crypto ISA intrinsics (`SHA-NI`, `AES-NI`, `PCLMULQDQ`, `ADX` `mulx`/`u64_add_carry`), granular `--cpu=x86-64-v1|v2|v3` targeting, unaligned SIMD raw pointer loads/stores (`raw_read_unaligned::<U32x4>` / `raw_write_unaligned::<U32x4>`), non-null stack-local folding, freestanding `const [T; N]` array indexing, and `#inline` / small `local fn` release inlining.
  - Hardened `--prove-strict` across loop-break invariant export, hypothesis-budget scaling, and shift-vs-linear bounds; pure-Dew `--prove-strict` SHA-NI SHA-256 reaches `2.07 GB/s` (91.9% of OpenSSL 4.1.1 asm).
- **Lean 4 Mathlib 4 substrate, per-theorem proof-memory reclaim & `.dewolean` v3 (`#281`, `#283`, `#286`)**:
  - Split `CicArena` to reclaim theorem proof terms immediately after `cic_check_decl`, added proof-stripped `.dewolean` v3 serialized module interfaces and Lake `[[require]]`/`lake-manifest.json` package resolution, completed Lean 4 syntax Waves A–E (`local infix`/`notation`, higher-order `Prop` binders, universe-polymorphic inductives, dot-constructors, named motives), and resolved issues `#254`–`#261`.
- **Canonical `#impl(drop)`/`#impl(clone)`/`#impl(fmt)`, `Box`/`Rc`/`Arc`, `f"..."` strings & cross-language types (`#270`, `#278`)**:
  - Added `f"..."` template strings with `#impl(fmt)` and opaque `Fmt`, canonical `#impl(drop)` / `#impl(clone)` with `Box<T>` / `Rc<T>` / `Arc<T>`, and seamless cross-language type interop across Dew, C, Rust, Zig, Lean 4, and K1.
- **Compiler, runtime, Wasm32 & `dewbug` performance and audit hardening (`#269`, `#271`, `#273`, `#274`, `#275`, `#277`, `#279`, `#280`, `#282`, `#284`, `#289`)**:
  - Landed laminar loop-interval closure (`tidx_close_laminar_loops`) across all 4 backends (fixing overlapping outer/inner loop register clobbers on x86-64 and RV64) and distinct virtual vector registers for multi-invariant `VPK_SKIP_SCAN` splats on AArch64 NEON.
  - Completed a 3-round codebase audit sweep (`#284`), `-6.3k` LOC mid-end/backend consolidation (`#277`), enum inlining & match fusion, `&Struct` borrow unboxing, 2D `VEC_PLAN`, Wasm32 SIMD128 & packed trap tables, auto-freestanding runtime `.text` DCE, Rust frontend fixes (`#280`), and `dewbug` launch args/cwd/env, auto exit-70 traps, and multi-thread ptrace (`#279`).
- **New zero-framework `dewdrop.sh` website, multi-file browser playground & refreshed 17-language benchmarks (`#272`, `#285`, `#287`, `#289`)**:
  - Replaced the Astro site with a zero-framework static site and multi-file WebAssembly browser playground (`48/48` playground tests passing).
  - Refreshed the 17-column, 131-case algorithmic benchmark suite with latest upstream compilers (`clang 23.1.7`, `rustc 1.101.0`, `zig 0.17.1`, `goose v2026.8`, `faun`, `blood 0.0.30`, `ultra v0.89`, `kujo 1.12.0`, `k1 v2026.12.03`, `clever 0.5.0`, `kova 0.4.0`, `pace 0.5.0`) across `x86_64` (**Dewdrop `1.02×` vs C**, beating Rust `1.04×` and Zig `1.10×`, with **18.6× faster builds**), Apple M1 `macos-aarch64` (**`1.07×`**), and VisionFive 2 `riscv64` (**`0.92×`**, 8% faster than C), plus updated formal, CLI, and linker suites.

---

## [0.8.0] — 2026-12-29

Major polyglot compiler architecture, native Rust & Zig 0.17.1 & full Lean 4 & K1 frontends, complete `InstructionTape` migration, Rocq 9.3.0 formal benchmarks, and compiler/Wasm/prover performance & hardening release.

### Highlights

- **Unified zero-AST DewIR multi-frontend compiler architecture (`#242`)**:
  - Built the shared Layer-10 zero-AST frontend substrate (`fe_scan_simd.dew`, `fe_types.dew`, `fe_decl_graph.dew`, `fe_builder.dew`, `fe_pattern.dew`, and universal yield/resume DewIR SSA VM `fe_comptime.dew`), Layer-20 ISA-neutral legalization (`ir_legalize.dew`), and unified `native_bw_core.dew` (extracting 32 target-neutral backward-emitter helpers across x86-64, AArch64, and RV64, `-1,694` lines).
  - Added 4-bit source language tags, `#repr(zig)` descending-alignment layout, Wasm32 atomic legalization, and 5-way `just check-dewir-parity` verification (`FeCtVm` + 4 ISAs).
- **Complete `InstructionTape` (`Array<TapeItem>`) migration & mid-end/x86-64 speedups (`#253`)**:
  - Migrated all 5 compiler layers (`00_schema/`..`40_driver/`, frontend, mid-end, proof subsystem, and all 4 backends) natively onto strongly-typed 8×32-bit `InstructionTape` (`TapeItem`) and retired legacy stride-7 tape bridges.
  - Landed Waves 2A–2H mid-end and x86-64 optimizations (caller-seeded length-guard elimination, secondary IV bounds, RO slot-base caching, AVX2 load+ALU/FMA/reduce fusion, 3-row rotate 1-step forwarding): **+2.48% overall** on the 16-suite (131-case) corpus and **-13.2% compile peak RSS**.
- **Full native Lean 4 compatibility across all 15 waves (`#262`)**:
  - Completed the zero-AST native Lean 4 frontend and proof engine: universe-polymorphic dependent CIC kernel & WHNF checker (`cic_kernel.dew`, `cic_whnf.dew`, `lean_cic_elab.dew`), tabled SLG typeclass synthesis, proof-term tactics (`omega`, `ring`, `bv_decide`, `aesop`, `grind`, `simp`, `conv`, `induction`), hygienic macros + `MetaM`/`Expr`/`Qq`, `dew lake [build|check|run]` workspace driver, native 72-byte `.olean` + 64-byte `.dewolean` v2 verified binary caching, **45** `stdlib/lean/` modules, `stdlib/lean_bigint.dew` / `stdlib/lean_rc.dew`, and a 60-proof conformance corpus (`just check-lean`, `just check-lean-smoke`).
- **Full direct-to-SSA Zig 0.17.1 & K1 frontends (`#263`)**:
  - Completed the zero-AST **Zig 0.17.1** frontend (`zig_lexer.dew`, `zig_decl.dew`, `zig_lower.dew`) with `FeCtVm` `comptime` generics/reflection, `@import`/`@embedFile`/`.zon` resolution (`--zig-lib-dir` / `$ZIG_LIB_DIR`), isolated per-allocator backing stacks (`stdlib/zig_rt.dew`), `#repr(zig)`, and polyglot `dew test`—passing **115/115 upstream Zig 0.17.1 behavior tests**, **16/16 Zig benchmark suites**, **162 negative + 76 trap checks across 4 targets**, and **compiling and testing the top 500 Zig libraries cleanly** (`just check-zig`).
  - Completed the zero-AST **K1** frontend on `fe_*` (`k1_*.dew`, `#repr(k1)`, `stdlib/k1_rt.dew`, zero-libc Linux `:posix-linux` in `stdlib/k1_posix.dew`) passing **84/84 K1 `suite1` conformance** and **20/20 K1 stdlib suites** (`just check-k1`).
- **Zero-AST Rust frontend, SSA-tape NLL borrow checker, Cargo/`FeCtVm`, `#repr(rust)` & polyglot `dew test` (`#265`)**:
  - Added the zero-AST **Rust** frontend (`rs_lexer.dew`, `rs_decl.dew`, `rs_macro.dew`, `rs_proc_macro.dew`, `rs_lower.dew`), Layer-20 CFG-sensitive SSA-tape NLL borrow checker (`borrow_check.dew`, with complete post-verify marker erasure), pure-Dew Cargo & workspace resolver (`--cargo Cargo.toml`, caret semver, feature unification, `vendor/`, `$CARGO_HOME/registry/src/`), `FeCtVm`-interpreted `build.rs` scripts and `proc-macro = true` crates, zero-AST multi-arm `macro_rules!`, zero-libc `stdlib/rust_rt.dew`, and polyglot `dew test` (`#[test]` for Rust/Cargo alongside Dew, Zig, and K1)—**compiling and testing the top 500 Rust libraries cleanly** (`just check-rust`).
  - Wired universal **`#repr(rust)`** layout directives across all six frontends (Dew `#repr(rust)`, Rust `#[repr(Rust)]`, C99 `__attribute__((repr_rust))`, Zig `extern "rust" struct`, K1 `@repr(rust)`, Lean 4 `@[repr(rust)]`), verified by 6-language compile-time interop into one zero-libc binary across all 4 targets.
- **Rocq 9.3.0 added to 18-case formal verification benchmarks (`#264`)**:
  - Added **Rocq 9.3.0** to [`benchmarks/formal/RESULTS.md`](benchmarks/formal/RESULTS.md) alongside Doppio, CBMC, `bee-lean`, CleverLang, Lean 4, `slean`, Verus, and Dafny: Dewdrop (`--prove-only`) is **39.89× faster than Rocq 9.3.0** (and **17.0×–349.2× faster** across all 9 external verifiers) at ~3.7–4.4 MiB peak RSS.
- **General improvement, hardening & performance sweep (`#266`)**:
  - Landed **100+ verified bug fixes** across all layers (schema, Dew/C99/Rust/Zig/K1/Lean frontends, CIC/prover, mid-end/borrow checker, all 4 backends + 9 new register-clobber detector fault classes totaling 104 cases, runtime, stdlib, tooling, and `dewbug`) while keeping **426/426 `.dew` files** (140 `self_host/`, 88 `runtime/`, 90 `stdlib/`, 78 `tooling/`, 16 `dewbug/`, 14 `scripts/dew/`) 100% self-verified under `--prove-strict` with zero `assume`s.
  - Achieved **-28% compile peak RSS** (worker/driver memory cuts, free-span recycling, chunked `return_facts`, O(1) indices, identical-tape folding), **2.3× faster `--prove-strict` proofs**, and **1.53× faster Wasm32** (Wasm32 tail calls, `VEC_IDIOM`/prefix-scan/2x-GEMM SIMD emitters, 32-bit slot pointers, `v3_inline` for Wasm32, curated `wasm-opt` release passes).
- **Documentation, website, benchmarks, RV64GC SWAR & fast PR CI overhaul (`#267`)**:
  - Added dedicated frontend guides ([`docs/rust.md`](docs/rust.md), [`docs/zig.md`](docs/zig.md), [`docs/k1.md`](docs/k1.md)), refreshed all repository docs and the `dewdrop.sh` website for the 6-language v0.8.0 compiler, and streamlined PR CI by decoupling `build` from cross-platform staging, cutting redundant `5×` full self-rebuild sampling and double `language-service` rebuilds, parallelizing verification suites, and scoping slow cross-OS runners to `master`/nightly/release.
  - Upgraded Blood to `v0.0.26` across native FFI, formal, algorithmic, and CLI suites; brought `dew_rs`, `dew_zig`, and `dew_k1` to full 16/16 benchmark parity (`131/131` exact checksums) and published fresh multi-platform benchmarks (`x86_64`, Apple M1 `macos-aarch64`, VisionFive 2 `riscv64`).
  - Added non-RVV RV64GC SWAR/scalar explicit SIMD fallback, 128-bit target Zig wide-vector lowering, RV64 8-byte/4-byte runtime alignment prologs + 4B→8B SWAR `ds_hex_encode`, 64-bit aligned SWAR `OP_BYTES_REDUCE_*` / `VPK_SKIP_SCAN` / U8 `VPK_MAP_DAG` RV64GC backend fast paths, and non-blocking `dewbug --help`/`--version` CLI handling.

---

## [0.7.0] — 2026-12-25

Major frontends, formal verification, OS kernel compilation, IR architecture, optimizer, and open-source licensing release: native Lean 4 frontend & CIC kernel, CBMC-style C99 formal verification (`--prove-c-ub`), DewOS kernel compiler & `dewlink`, strongly-typed 8×32-bit `InstructionTape`, multi-register returns & unused diagnostics, 9+ codebase soundness/audit cycles, refreshed 13-language/linker/formal/CLI benchmarks, Offstage Apple Silicon macOS CI, and standard OSI-approved MIT licensing.

### Highlights

- **Native Lean 4 frontend, straight-to-proof prover, CIC kernel & LSP Infoview (`#238`, `#243`)**:
  - Added a direct-to-SSA/proof `.lean` frontend (UTF-8 lexer, scope/import resolver, Init/Std prelude, subtypes/`Fin`/`do`-notation, typeclasses, unification/notations, bidirectional Dew interop, and LSP Infoview).
  - Implemented a pure-Dew GoalStack tactic engine, CDCL+RUP `bv_decide`, `K_CORE` Farkas/ring/congruence verifiers, dependent CIC kernel/WHNF checker, and 57 adversarial TCB + CP14 soundness tests.
- **Native CBMC-style C99 formal verification (`--prove-c-ub`) & Pass D optimizer promotion (`#240`)**:
  - Extended `dew cc` with native CBMC-style C99 formal verification and undefined-behavior proofs (`--prove-c-ub`) backed directly by Dewdrop's `K_CORE` verifier, promoting certified facts into Pass D optimization.
- **DewOS kernel compiler, `dewlink` & 64-bit `K_CORE` prover upgrades (`#239`)**:
  - Delivered DewOS bare-metal kernel compilation support, standalone `dewlink` linking improvements, and 64-bit `K_CORE` prover enhancements.
- **Strongly-typed 8×32-bit `InstructionTape`, multi-register returns & unused diagnostics (`#232`, `#235`, `#237`, `#245`)**:
  - Introduced strongly-typed 8×32-bit `TapeItem` / `InstructionTape` with stride-8 runtime kernels and migrated `verify_ir` and `ir_dump` with full `--prove-strict` compliance (`#235`).
  - Shipped multi-register returns across the IR, all 4 backends, and `dew cc`, nested SROA, unit-enum unwrapping, paired SIMD+SWAR `dwjq` tail-skip and packed/ref probe optimizations, and unused-item diagnostics (`--warn-unused` + LSP `W002`–`W005`) (`#232`, `#237`, `#245`).
- **Deep audit hardening, prover compaction & `-7.2k` LOC consolidation (`#232`, `#237`, `#246`, `#247`, `#250`)**:
  - Completed 9+ multi-agent bug/soundness sweep cycles across `self_host/`, `runtime/`, `stdlib/`, `tooling/`, and `dewbug/`: post-emit clobber detector upgrades, prover scratch-slot reclamation across loops/DAG phases, mini-tape tombstone compaction & structural callee-return matching, and net `-7.2k` LOC codebase consolidation.
- **13-language algorithmic, 18-case formal, `dewlink` vs `mold`/`lld`, and CLI benchmark refresh (`#231`, `#233`, `#234`, `#236`, `#241`, `#243`, `#244`, `#245`, `#248`)**:
  - Expanded the 16-suite, **131-case** algorithmic suite to **13 toolchains** (adding Kujo 1.11, k1, CleverLang, and Kova v0.2.0): Dewdrop **0.98×** vs Clang 23 (`1.00×`), Goose (`0.99×`), k1 (`1.02×`), Rust (`1.04×`), Blood (`1.08×`), Zig (`1.10×`), Dewdrop C (`1.11×`), CleverLang (`1.25×`), Kova (`1.81×`), Faun (`2.25×`), UltraLang (`5.85×`).
  - Added the **`dewlink` vs `mold v3.1.0` / `ld.lld` / `ld.bfd`** linker suite (**0.56×** geomean vs `mold`, **0.57×** vs `ld.lld`, **0.41×** vs `ld.bfd`, and **0.18×** on small workloads) and expanded the **18-case formal verification** suite (native Dewdrop Lean 4, Doppio, `bee-lean`, `slean`, CleverLang) plus Kova `kjq` in CLI benchmarks and CLI RSS/build UI charts.
- **Standard MIT License & Offstage Apple Silicon macOS CI (`#249`, `#251`)**:
  - Switched Dewdrop back to the standard OSI-approved **MIT License** across `LICENSE`, npm `@dewlang/cli`, VS Code extension, and website metadata.
  - Migrated `macos-aarch64` GitHub Actions jobs across `self-host.yml`, `runtime-foundation.yml`, and `release.yml` to Offstage Apple Silicon (`offstage-macos`) runners with automatic `macos-15` fallback for external fork PRs.

---

## [0.6.0] — 2026-12-24

Major formal verification, optimizer, C99 (`dew cc`), stdlib, and reliability release: Lean-style Phases 1–6 verification parity, 38×–53× faster prover with preserved post-proof inlining/folding, Waves C1–C33 optimizer & SWAR/Eisel-Lemire parser wins, 10 structural soundness/ergonomics upgrades, 10x/8x codebase hardening sweeps, and native RISC-V 64 self-compilation fix.

### Highlights

- **Lean-style formal verification parity (Phases 1–6), 38×–53× faster prover & `--prove` codegen parity (`#217`, `#219`, `#220`, `#222`, `#226`, `#227`)**:
  - Added compositional and inductive lemmas (`cases`, `calc`, `rw`), quantifiers & `old()`, unbounded math types (`MathNat`, `MathInt`), proof tactics, `spec enum`, proof stdlib modules, LSP Proof Infoview, and interactive playground `--prove` / `--prove-strict` toggles with 6 proof examples and 6 datatype tutorials (`#217`, `#219`, `#222`).
  - Cut prover latency by **38×–53×** (`#220`), verifying **371/371 `.dew` files** (100% of the repository, `0` assumes; full 100-file `self_host/` in **2.74 s / 35.4 MiB RAM**).
  - Preserved inlining, constant folding, and unused `pub` pruning after formal verification so `--prove` matches or improves emitted codegen instead of regressing it (`#227`), plus branch-safe `arr.length` tracking, relational `param.length` return propagation, and `CLZ`/`CTZ`/`POPCNT` bounds (`#226`).
- **10 structural soundness/ergonomics upgrades, post-emit clobber verifiers & RISC-V 64 self-compile fix (`#220`, `#221`, `#223`, `#228`)**:
  - Shipped 10 structural soundness and language/compiler ergonomics upgrades (Waves 1–6: `scratch { ... }`, `--warn-loop-alloc`, `checked_math`, non-reentrant `extern "rt"` leaf & counted-loop prover ergonomics) (`#223`).
  - Added post-emit register-clobber verifiers and hardened compiler, prover, backends, stdlib, and tooling across full-codebase 8x/10x audit sweeps (`#220`, `#221`).
  - Fixed the RISC-V (`riscv64`) `rv_try_cmov_diamond` and branch-helper fused-boolean miscompilation (`#228`), restoring byte-identical native self-compilation on StarFive VisionFive 2 hardware (`56.84 s`).
- **Optimizer waves C1–C33, `dew cc` C99 speedup, SWAR/Eisel-Lemire parsers & 9-language multi-device benchmarks (`#218`, `#220`, `#224`, `#225`)**:
  - Overhauled `dew cc` C99 optimization (`1.48× → 0.96×` on the 99-case C suite, `#218`) and landed Waves C1–C33 mid-end/backend/vectorization wins plus SWAR + Eisel-Lemire float/int parsing and 0-ULP C `strtod`/`strtof` (`#220`, `#224`, `#225`).
  - Added 10 pure-Dew CLI utilities (`27` workloads) and refreshed the 9-language, 16-suite, **131-case** multi-device benchmark suite (`0` checksum warnings across all 3 platforms) with auto-synced Astro website data:
    - **Linux x86-64** (`Ryzen 7 8845HS`): **0.96×** Dewdrop, **1.06×** Dewdrop C (vs Clang 23 `1.00×`, Rust `1.05×`, Blood `1.08×`, Zig `1.10×`, Goose `1.22×`, Faun `2.27×`, UltraLang `5.96×`)
    - **macOS arm64** (`Apple M1`): **1.05×** Dewdrop, **1.22×** Dewdrop C (vs Clang `1.00×`, Rust `1.03×`, Goose `1.04×`, Blood `1.05×`, Zig `1.06×`, Faun `1.99×`, UltraLang `4.36×`)
    - **Linux RISC-V 64** (`VisionFive 2`, SiFive U74): **0.91×** Dewdrop, **1.08×** Dewdrop C (vs Clang `1.00×`, Zig `1.04×`, Rust `1.08×`, Goose `1.40×`, UltraLang `8.31×`)

---

## [0.5.2] — 2026-12-21

**100% self-verified Dewdrop**: every single `.dew` file in the entire repository (**363/363 files** across compiler, checked runtime, stdlib, CLI/LSP tooling, `dewbug`, and verification scripts) is now formally verified natively by Dewdrop's own `--prove-strict` engine with **zero `assume` statements** and **zero external proof assistants**.

### Highlights

- **100% repository self-verification under `--prove-strict` (`#210`, `#215`)**:
  - Added `--prove-strict` (`dew prove --prove-strict`, `dew check --prove-strict`, `dew build --prove-strict`, `dewdrop-dew --prove-only --prove-strict`) which fails closed with `[UNDECIDED]` (exit `4`) if any concrete non-`spec` function or proof/lemma unit lacks verifiable proof obligations or contains any `assume` statement.
  - Formally verified **363/363 `.dew` files (100%)** with **zero `assume` statements**, enforced automatically by `just check-formal-verify`:
    - `self_host/` (**99/99** files — Dew & C99 compiler, `--prove` kernel, and T1/T2/T3 theorems)
    - `runtime/` (**87/87** files — freestanding checked runtime, driver, scratch/arena, OS/TLS/WASI adapters)
    - `stdlib/` (**74/74** files — 56 auto-resolved modules, 11 pure-Dew C99 `libc_*` modules, and 7 specialized/freestanding modules)
    - `tooling/` (**74/74** files — `dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewdis`, `dewpkg`, Wasm LSP, fuzzers)
    - `dewbug/` (**16/16** files — self-hosted DWARF/PDB/Mach-O/PE + DAP debugger & `in_tape_reter`)
    - `scripts/dew/` (**13/13** files — encoder, register-clobber, spill, and self-host matrix runners)
  - Retired the legacy external Lean 4 `proofs/` suite — all formal verification is now 100% dogfooded natively in Dew against the single shared semantics (`self_host/00_schema/eval_semantics.dew`).
- **Overarching soundness theorems (T1, T2, T3), `K_CORE`-bound Pass D & TCB hardening (`#211`, `#213`)**:
  - Proved **138 core soundness lemmas** (**73 universal symbolic** + **65 exhaustive BMC**) and **9 `proof` blocks** natively in Dew (`self_host/00_schema/eval_semantics.dew`, `self_host/20_midend/proof_check.dew`, `self_host/20_midend/language_soundness.dew`):
    - **T1**: Core Language Type Soundness (Progress + Preservation across all 12 concrete scalar types & 17 binary ops + M1–M8 operational memory-safety models).
    - **T2**: Trusted linear proof-tape kernel soundness (`K_CORE` rules across 32/64-bit induction, branch refinement, relational arithmetic transfer, `PF_CASE_SPLIT`, `PF_POST_JOIN`, and `PF_IMPORT_CALL_FACT`), backed by **110/110** adversarial forged-tape tests exercising all **17** `PCHK_ERR_*` codes.
    - **T3**: Lowering Refinement from source semantics to SSA tape, real `K_CORE`-bound Pass D guard elision (`proof_opt_bridge.dew` consumes strictly `K_CORE` certified facts from `proof_check_tape_certify` with zero untrusted re-execution), and `VEC_PLAN` SIMD guards.
  - Added target-neutral SSA gas metering to the sandboxed W^X native proof JIT (`proof_jit.dew`) with fail-closed `PEVAL_FUEL` handling and resolved **69+ verified audit bugs** across compiler, prover, runtime, stdlib, tooling, and `dewbug` (including the x86-64 backward `gp_call_saves` restore ordering bug).
- **Self-compile & `--prove` performance + RSS cuts (`#210`, `#211`, `#212`)**:
  - Sped up self-compile and `--prove` by **>20%** (W^X JIT cache, `PevalEnv` tape cache, parallel proof units & `proof_opt_bridge`, warm worker slabs, merged LPT emit waves, and in-place tape overwrite fixing parallel `retain_replay` RSS cascades).
  - Added the 10-case formal verification benchmark suite (`benchmarks/formal/RESULTS.md`): Dewdrop (`--prove-only`) runs **~1.2 ms / 2.5 MiB RSS** median (**25.8×** faster than CBMC, **108.0×** faster than Lean 4, **327.3×** faster than Verus, **430.3×** faster than Dafny), verifying the full 99-file `self_host/` compiler in **~0.70 s / 18.5 MiB RSS**.
- **Full proof-syntax support in LSP, VS Code, grammar, snippets & website**:
  - Updated `tooling/analysis/` (`dew-language.wasm`) with scoped binder resolution & type hover for `returns(res => ...)` and `forall(i: T in lo..hi, ...)`, `guard`-after-proof-header support, proof-keyword hover/completions/contextual semantic tokens (`requires`, `returns`, `invariant`, `decreases`, `prove`, `assume`, `proof`, `spec`, `lemma`, `forall`, `old`, `by`, `bmc`), and distinct **`Run Proof`** CodeLens on `proof "..."` blocks.
  - Updated the VS Code extension (`dewdrop.dewdrop-lang` `0.5.2`) with `Dewdrop: Prove Strictly (--prove-strict)`, fast standalone `dew prove`, enhanced TextMate grammar (`lemma`, `proof "..."`, `by bmc`, `local spec/lemma`), and new proof snippets (`invariant`, `decreases`, `prove`, `forall`, `bmc`).

---

## [0.5.0] — 2026-12-20

Major compiler, C99 frontend, formal verification (`--prove`), pure-SSA midend/backend split, WebAssembly/ARM64 performance, 100% compiled Dew CLI, and reliability release.

### Highlights

- **Native direct-to-SSA C99 frontend (`dew cc`), streaming preprocessor & pure-Dew libc (`#196`, `#198`, `#204`)**:
  - Added a direct-to-SSA C99 frontend (`self_host/10_frontend/c_*.dew`), streaming zero-AST preprocessor (`tooling/common/c_pp.dew`), 22 bundled C headers (`stdlib/libc/include/`), and 11 demand-resolved pure-Dew `libc_*` modules (`stdlib/libc_*.dew`, growing the stdlib from `63 → 74` modules).
  - Added `dew cc` (`-E`, `-c`, `-O0..-O3`, `-g`, `-I`, `-D`, `-U`, `-ffreestanding`, `--target`, `--os`, `--verify-ir`, `-o`) plus mixed `.c` + `.dew` compilation in `dew build`/`run`/`compile`/`check` and the `just check-c` verification suite.
- **First-class `--prove` formal verification (`#206`)**:
  - Added first-class proof statements (`requires`, `returns(t => ...)`, `invariant`, `decreases`, `prove`, `assume`, `proof { ... }`, `spec fn`, `lemma`, `proof "..."`, `forall`, `old`, `by bmc(N)`), lowered via temporary `OP_PROOF_*` (`630..639`) rows into a parallel `proof_side` table with zero overhead when `--prove` is omitted.
  - Added the trusted linear proof-tape kernel verifier (`proof_check.dew`), abstract-domain prover (`proof_abstract.dew`), induction/termination prover (`proof_induct.dew`), shared `eval_semantics.dew` core (unified with `dewbug`'s `in_tape_reter.dew`), sandboxed W^X native JIT (`proof_jit.dew`), verified fact-to-optimizer bridge (`proof_opt_bridge.dew`), and 4 VS Code proof/build commands.
- **100% compiled Dew CLI & release endpoints (`#199`)**:
  - Replaced all non-CI Python CLI/release wrappers and helper scripts with 100% compiled native Dew binaries across Linux, macOS, and Windows archives (enforced by archive purity checks in `scripts/package_release.py`).
- **Pure-SSA midend/backend split, Wasm & ARM64 performance (`#200`, `#201`, `#203`, `#204`, `#205`, `#209`)**:
  - Split monolithic tape rows into pure SSA primitives across x86-64, AArch64, RV64, and Wasm32 (`OP_MEM_LOAD`/`OP_MEM_STORE` direct operands, unpaired `OP_SELECT`, `OP_I32_ANDNOT`/`OP_I64_ANDNOT`, `mem2reg.dew`, Tape IR inlining, zero-flush folded memory ops, empty-block threading).
  - Overhauled the WebAssembly backend and checked runtime (`wasm_opt.dew`, linear-scan fixed-home local coalescing, i32 pointer narrowing, hoisted loop slot probes, memory-0 fast paths, 64 KiB Wasm artifact buffer, `clz` scratch bins) for `2.9×` Node, `4.0×` Wago, and `7.5×` Wasmtime speedups.
  - Added ARM64 NEON vectorization (64-bit IVs, `fcvtzs`/`fcvtzu` scalar & NEON lowering), unsigned constant multiply-high division, buffered `fread`/`fwrite` libc speedups, and fixed a backward-emitter cyclic `OP_EDGE` backedge jump bug on AArch64 (`#209`).
  - Refreshed verified 6-column hardware benchmarks (`99/99` passing, `0` warnings across all 3 platforms): **Linux x86-64** (`0.87×` Dewdrop, `1.47×` Dewdrop C down from `2.78×`), **macOS Apple M1** (`1.00×` Dewdrop, `1.28×` Dewdrop C down from `1.84×`), and **RISC-V 64 VisionFive 2** (`0.83×` Dewdrop, `1.28×` Dewdrop C down from `1.55×`).
- **Rich diagnostics, reliability sweeps, docs/website & relicensing (`#195`, `#197`, `#198`, `#202`, `#207`, `#208`)**:
  - Added rich, specific diagnostics across both Dew and C99 frontends.
  - Resolved 130+ verified bugs across two full-codebase audit sweeps (`#197` 8x review + expanded clobber detector, `#207` 10x review with 65 verified fixes across compiler, C99, stdlib, runtime, tooling, and `dewbug`).
  - Relicensed Dewdrop to **MIT + NO CLAUDE License (`MITNC-1.0`)** (prior tagged releases remain under their original MIT terms).
  - Refreshed the website with the Slate-Emerald elevation palette, hero flow field, 6-column interactive benchmark visualizer (with `Dewdrop C` and Apple M1), and a 5-agent docs/website audit (`#208`).

---

## [0.4.0] — 2026-12-15

Major language, standard library, compiler performance, and reliability release: `#impl(...)` capability decorators & generic stdlib collections, first-class `StrView`, `b'x'` byte character literals, unary `&T` borrow cutover, opaque methods-only stdlib newtypes, unified CLI flags (`-F` / `-D`), quadratic pass elimination, and 139+ verified audit fixes.

### Highlights

- **Capability decorators (`#impl(...)`), type-variable constraints & turbofish**:
  - Added `#impl(eq|ord|hash|default|and|or|logical_and|logical_or)` and arithmetic `#impl(add|sub|mul|div|rem|neg)` capability decorators on concrete type-namespaced methods (`fn Type::name`), with `<T: ord>` / `<K: eq + hash>` type-variable constraints, reference comparisons, generic `Array::sort`, and turbofish `Type::<T>::method()` calls.
  - Added built-in `Array<T>::truncate`, `Array<T>::clear`, and `Array<T>::reserve`, plus `&T` `#impl` inlining, local-borrow SROA folding, empty scratch bracket stripping, and cached sort loads.
  - Updated TextMate grammar, LSP (`dew-language.wasm`), docs, and browser playground examples.
- **First-class `StrView`, `b'x'` byte literals & `&T` borrow cutover**:
  - Added first-class `StrView` across all 4 targets (`x86-64`, `AArch64`, `RISC-V 64`, `Wasm32`) accepting both `String` and `&Array<U8>`, unifying `.len`/`.length` and doubled byte/string APIs across the standard library and tooling.
  - Added `b'x'` byte character literals (`U8`) and removed legacy `Ref<T>` syntax in favor of unary `&T` checked borrows across the compiler, runtime, stdlib (`2,737` call sites modernized), formatter, TextMate grammar, and LSP.
- **Genericized standard library collections & opaque methods-only newtypes**:
  - Converted all 36 array-backed standard library containers, buffers, streams, and parsers (`HashMap`, `Flags`, `Reader`, `Writer`, `ByteBuffer`, `BinBuf`, `YamlDoc`, `TomlDoc`, `Regex`, etc.) to zero-copy opaque newtypes with methods-only APIs.
  - Genericized standard library collections (replacing `U64`/`I64`-only collections plus kernel ring/AVL) with stdlib `#impl`s and optimized layouts/fast paths, and expanded `stdlib/option.dew` with auto-resolved generic `Option<T>` methods and `#feature`-gated `fn_ptr` combinators.
- **Unified first-class compiler CLI flags, typed `-F` features & `-D` constants**:
  - Unified `--target`, `--os`, `--runner`, `--profile`, `--rvv`, `--no-zba`, `--no-zbb`, `--max-scratch-slots`, and `--max-recursion-depth` across `dew` and `dewdrop`, cleanly separating typed `#feature(...)` flags (`-F`) from developer-visible compile-time global `const` definitions (`-D`).
- **Compiler performance, codegen, reliability & website docs**:
  - Eliminated quadratic and cubic passes across frontend, mid-end, backends, stdlib, and tooling (`12.5×` faster `plan_loadcombine`, `~9,477 → ~139` `stat` calls in `stdlib_resolve`, O(N)/O(log B) liveness & dominance passes), plus x86-64 codegen, bounds-elision, and 64-byte alignment improvements.
  - Landed **139+ verified reliability fixes** across three full-codebase 8-agent audit sweeps (`#187` 66 fixes + expanded `CLOBBER-1..11` register clobber detection, `#190` 73 fixes, `#193` P0/P1 audit + dead-code cleanup deleting ~114 unused functions and ratcheting the IR schema raw-opcode baseline `532 → 140`).
  - Expanded the documentation portal (`docs.dewdrop.sh`) with dedicated API reference pages and realistic Dew `0.4.0` usage snippets for all 63 standard library modules.

---

## [0.3.1] — 2026-12-13

Checked struct & thin-newtype borrows across all 4 targets, SSA IR `structs` definitions, standard library zero-copy refactors, and CLI performance & packaging fixes.

### Highlights

- **Checked `&Struct` / `Ref<Struct>` & `&Newtype` borrows (x86-64, AArch64, RISC-V 64, Wasm32)**:
  - Reuses Dewdrop's generational checked handle model with zero new runtime ABI entries, `dd_ref_probe` loop hoisting, and deterministic exit-`70` traps on stale, escaping, or out-of-bounds borrows.
  - Supports zero-copy `&s` on locals/params, scalar field reads/writes (`r.x`, `r.x = ...`), nested borrows (`&r.inner`, `&r.items`, `r.items.push(...)`), `&arr[i]` on `Array<Struct>`, automatic `Struct` ↔ `&Struct` and `Newtype` ↔ `&Newtype` dot-call receiver aliasing, `&Newtype` pattern unwrapping, and straight-line single-arm `match` lowering (zero extra basic blocks/phis).
- **SSA IR text format `structs` section**: `--dump-ir` now emits concrete and generic-instantiated `structs` definitions (word counts, `mut` fields, types, and `@offset` layouts) and `ref<Type>` formatting.
- **Standard library & CLI zero-copy refactors & O(N) fix**:
  - Refactored struct receivers and internal helpers across `stdlib/log.dew`, `stdlib/process.dew`, `stdlib/csv.dew`, `stdlib/json.dew`, `stdlib/url.dew`, `stdlib/semver.dew`, `stdlib/time.dew`, `stdlib/tls.dew`, `stdlib/sockets.dew`, `tooling/cli/stdlib_resolve.dew`, and `tooling/dewpkg/registry.dew` to borrow `&Struct` (`wave_s1_modules_test.dew` `object.copy` `16 → 2` with zero `Logger` copies, `wave_e2_builders_test.dew` `scratch.mark` `24 → 11`).
  - Fixed an O(N²) `cli_pack_get` scan in `tooling/cli/stdlib_resolve.dew` (`build/dew dump ir` on all 81 `self_host/` files: `>60s → ~1.6s`) and updated `@dewlang/cli` repository URLs to `dewdrop-org/dewdrop`.

---

## [0.3.0] — 2026-12-13

Major language ergonomics, 4-ISA unified compiler architecture, self-compile performance, standard library expansion (`46 → 63` modules), and reliability release.

### Highlights

- **Language ergonomics**:
  - Unary `&T` shorthand for `Ref<T>` in every type position and file-private `local` visibility (`local fn` / `const` / `struct` / `opaque enum`).
  - Type-namespaced functions (`fn Type::name<t>(...) -> Ret`) with automatic `T` ↔ `Ref<T>` value/ref receiver aliasing, plus type-namespaced methods across the standard library.
  - General `Array<T>` element types (fixed-layout structs, enums, tuples), struct-owned growable arrays with deep copy/replace semantics, native `Array<F64>` / `Array<F32>` support with `stdlib/arrays.dew` sort & search helpers, and native `for item in array` / `for (a, b) in pairs` iteration.
  - Activation scratch ceiling raised from 80 to 256 slots, with profile-configurable bounded capacity caps (`-Dprofile=compact|checked|large|kernel`, `-Dmax_specializations=N`, `-Dmax_scratch_slots=N`, `-Dmax_recursion_depth=N`).
- **4-ISA unified compiler architecture**:
  - 4-phase backward register-allocating emitters across all three native ISAs (`x86_64`, `aarch64`, and `riscv64`) with Belady's MIN eviction, 1-step forwarding, `10^loop_depth` spill weighting, and dead forward emitters deleted.
  - Unified mid-end `VEC_PLAN` SIMD loop planner shared across all 4 targets: x86-64 AVX2/FMA/BMI (v3 default), AArch64 128-bit NEON, opt-in VLEN-agnostic RVV 1.0 (`-Drvv=true`), and 128-bit WebAssembly SIMD, alongside first-class SIMD and scalar bit-manip/math/wide-arithmetic IR opcodes.
  - Default RV64 Zba & Zbb bitmanip encoders (`-Dzba=false`/`-Dzbb=false` opt-out, verified against LLVM MC) and S-mode/OpenSBI bare-metal kernel profile (`-Dos=none -Dprofile=kernel -Dper_hart=tp`, bare-metal ELF64 `dewlink`, Sv39 Hello Kernel fixture).
  - Unified block parameters + `OP_EDGE_MOVE`, parallel `OP_DEBUG` side-table (`--opt=release --debug-info=full` emits byte-identical `.text` to `--opt=release`), CFG last-use `OP_OBJECT_COPY` elision, hoisted `&T` entry guards, interprocedural return-range facts, and `recursive fn` tail-call optimization, shrink-wrapping, and 1-level self-inlining.
  - Strict 5-layer `self_host/` layout (`00_schema/`..`40_driver/`) enforced by `dewtest check-layers`, opt-in `--verify-ir` / `--verify-after-each-pass` SSA verifier, and fast-gated pre-encode final tape compaction.
- **Self-compile performance & cross-OS parallelism**:
  - Runtime slab/allocator overhaul (`mmap`/`munmap` churn `-99.1%`), eliminated O(N²) compile-time spikes, bounded parallel finish RSS, vectorized tape normalization and load CSE, and enabled the parallel compiler driver on macOS and Windows alongside Linux.
  - Automated `just check-compile-budget` guard plus tiered CI: fast Tier 0 PR Gate (`just check-tier0`, < 60 s) and Tier 1 Nightly/Release 4-ISA matrix, Lean 4 proofs, differential fuzzing, and benchmarks.
- **Standard library expansion (`46 → 63` modules) & ergonomics**:
  - `dew.json` manifest support and automatic standard library module resolution (`--no-auto-stdlib` to opt out), plus native macOS and Windows I/O, filesystem, clocks, args/env, process, and IPv4/IPv6 TCP/UDP/DNS parity.
  - 17 new modules since `v0.2.0`: `yaml.dew`, `toml.dew`, `crypto.dew` (streaming SHA-256/SHA-512, AVX2 BLAKE3, HKDF, PBKDF2, HMAC), `compress.dew` (DEFLATE/zlib/gzip), `csv.dew`, `glob.dew`, `semver.dew`, `uuid.dew`, `utf8.dew`, `strlist.dew`, `math.dew` (table-driven ULP-gated transcendentals), `platform.dew`, `fmt.dew`, `log.dew`, `regex.dew`, `diff.dew`, and `stats.dew`, plus `SpinLock`/`RwSpinLock`/`Once`/`WaitGroup`/`SpscRing` in `atomic.dew`.
  - Packed 64-byte-aligned `Array<U8>` SWAR/SIMD kernels, zero-copy thin newtypes, builders/cursors, 192-bit 0-ULP Ryu `json_write_f64` & structured `JsonError`, 28 zero-copy nominal collection/buffer handles (`*Handle`) across 20 modules, on-demand runtime linking, and executable DCE.
- **Tooling, verification & website**:
  - Ported native linking and self-host build/check drivers into pure-Dew `dew`, `dewlink`, and `dewtest`, cut over VS Code exclusively to `dewbug` (retiring legacy `debugger/`), served LSP metadata from `dew-language.wasm`, and added Freestanding Wasm ABI v2.
  - Added differential fuzzers (`dewfuzz` and direct SSA-tape `--tape-ir` `dewtapefuzz`), upgraded the Astro + Monaco website and browser playground, completed a full documentation audit (`0` broken links), and landed **233 verified reliability fixes** (105 initial audit fixes + 128 across 3 full-codebase 8-agent bug-hunt sweeps).

---

## [0.2.0] — 2026-12-10

Major compiler performance, self-hosting purity, and developer experience release.

### Highlights

- **Faster x86-64 codegen (`0.81×` overall / `0.97×` optimized vs Clang 23)**: Expanded SSA tape fact recovery, bounds-check elimination, branch fusion, AVX2 loop auto-vectorization, and instruction scheduling across 99 checksum-verified benchmarks (50/99 wins vs Clang 23, 49 vs Rust, 55 vs Zig, 73 vs Goose).
- **4× faster release compilation (`11.4 ms` median suite build)**: Deterministic parallel native function emission, fast-gated vectorizers, hash-indexed CSE/BCE passes, and native `dewlink` linking (`5.1 MiB` median peak RSS; full 57-file, 108k-line self-host rebuild in `440.9 ms` / `26.1 MiB` RSS).
- **100% self-hosted bootstrap**: Retired the legacy Goose Stage-0 bootstrap (`compiler/`) from `master`; CI and `just self-host` now bootstrap directly from published Dewdrop releases.
- **Architectural consolidation (-5,421 LOC)**: Shared metadata and runtime manifests across the compiler, freestanding runtime, driver, CLI tooling, VS Code LSP, and `dewbug`.
- **Tooling, VS Code & Website**:
  - `dewdis`: skip trailing inter-function `int3` alignment padding on x86-64.
  - VS Code extension renamed to `dewdrop.dewdrop-lang` with Open VSX publishing support.
  - Interactive benchmark visualizer (`All` / `Idiomatic` / `Optimized` / `Build & RSS`), streamlined website copy, and upgraded browser playground with Hello, World and built-in UTF-8 I/O helpers.

---

## [0.1.0] — 2026-12-08

First public release of the self-hosted **Dewdrop** AOT compiler, checked freestanding runtime, standard library, and developer toolchain.

### Highlights

- **Self-hosted direct-to-SSA compiler (`dewdrop`)**: Compiles Dew directly into a compact function-local SSA tape with byte-identical fixed-point self-rebuild parity across native and Wasmtime hosts, including first-parameter method calls and next-line dot chains.
- **Native & WebAssembly targets**:
  - Static zero-libc native binaries on Linux (`x86_64` with AVX2/FMA/BMI v3 default, `aarch64`, `riscv64`), plus macOS (`aarch64`, `x86_64`) and Windows (`x86_64`).
  - WebAssembly targets: `wasm32-wasi` (Preview 1 & WASI 0.2 components), `wasm32-unknown`, and `wasm32-js` (ESM + TypeScript `.d.ts` bundles).
- **Checked, deterministic region memory (no GC)**:
  - Bounded activation scratch slots, immutable recursive arena, generational checked `Ref<T>` / `Ref<Array<T>>` handles, opt-in `recursive fn` depth limits, and lexically scoped `spawn`/`join` tasks with deterministic traps.
  - Lean 4 formal verification suite (`proofs/`) covering compiler and runtime soundness invariants.
- **Standard library (46 modules)**: Console I/O (`write`, `write_ln`, `write_err`, `write_err_ln`, `read_in`), cross-target CLI `args` (Linux & WASI) + declarative flag parser (`stdlib/flags.dew`, dogfooded by `dewdis`), collections, byte/string/UTF-8 utilities, streams, synchronous FS, IPv4/IPv6 TCP & UDP sockets, host TLS, JSON, HTTP, crypto/hashing, math/SIMD, WASI helpers, and freestanding intrinsics.
- **Self-hosted developer tooling**:
  - `dew`, `dewlink`, `dewtest`, `dewbench`, `dewfmt`, `dewbug` (DAP debugger), `dewdis` (pure-Dew `.wasm` / ELF64 disassembler), and `dewpkg` (Linux package installer).
  - `@dewlang/cli` zero-dependency WebAssembly CLI & Node.js ESM/TS API.
  - Self-contained VS Code / Cursor / VSCodium extension (`dewdrop-vscode.vsix`) bundling LSP 3.17 (`dew-language.wasm`), `dewdrop.wasm`, `dewbug.wasm`, TextMate grammar, and snippets.
- **Multi-platform release distribution**:
  - Prebuilt archives for `linux-x86_64`, `linux-aarch64`, `linux-riscv64`, `macos-aarch64`, `macos-x86_64`, `windows-x86_64`, `wasm32-wasi`, `wasm32-js`, and `dewdrop-vscode.vsix`, each with `.sha256` sidecars and a unified `SHA256SUMS.txt`.
  - Hosted installers at `https://dewdrop.sh/install.sh` and `https://dewdrop.sh/install.ps1`, plus `mise use -g github:jtenner/dewdrop`.

### Known `0.1.0` Platform Notes

- **Linux (`x86_64`, `aarch64`, `riscv64`)**: Core tools (`dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewdis`, `dewbug`) are static zero-libc executables. `dewpkg` is Linux-only (`x86_64` / `aarch64`) and dynamically links host OpenSSL (`libssl`).
- **macOS (`aarch64`, `x86_64`)**: Ships native `dewdrop` and `dewbug` alongside the Python `dew` wrapper and bundled Wasm formatter/LSP. Binaries are currently unsigned/unnotarized; if downloaded via a browser instead of `install.sh`, clear quarantine with `xattr -dr com.apple.quarantine dewdrop-macos-*`.
- **Windows (`x86_64`)**: Ships native `dewdrop.exe` and `dewbug.exe` alongside `dew.cmd` (Python wrapper) and bundled Wasm formatter/LSP.
