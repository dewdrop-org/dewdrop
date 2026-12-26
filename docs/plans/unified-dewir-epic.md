# Unified DewIR, Backend Core, and Multi-Frontend Platform Epic

**Status:** Active Architectural Direction  
**Top-Level Frontend Epic Goals:** **Dew**, **C99**, **Lean**, **K1**, **Zig**, and future systems/functional frontends sharing one zero-AST, direct-to-SSA compiler substrate.

---

## 1. Motivation & Design Principle

Dewdrop's core strength is its **direct-to-SSA 7-word tape IR (DewIR)**, linear memory footprint, self-hosted zero-libc runtime, and 4-target AOT codegen (`x86_64`, `aarch64`, `riscv64`, `wasm32`).

Prior multi-language work (`c_*.dew` 13.7k lines, `lean_*.dew` 19.7k lines, `k1_*.dew` 33.4k lines) proved that DewIR can express C99, Lean, and K1 directly without an AST—but also exposed two scaling bottlenecks if Dewdrop is to host **many** frontends (including **K1** and **Zig**):

1. **Backend & Mid-end Divergence Leaks into Frontends:**
   - Language-specific checks (`is_c_abi_fn`, `MOD_INFO_C_STATE`) gated mid-end `mem2reg`/SROA/auto-vectorization so only C99 benefited automatically.
   - Missing mid-end legalization forced frontends to work around ISA divergences (e.g., x86-64 `OP_I64_TRUNC_SAT_F64_U` edge cases, pre-normalize `OP_F32_FMADD`/`OP_F64_FMADD` vs implicit contraction, `OP_MEM_STORE` of `TY_BOOL`, narrow `i8`/`i16` div overflow, unaligned loads/stores, `sret`/aggregate ABI marshaling).
   - `x86_backward.dew` (15.4k), `aarch64_backward.dew` (8.0k), and `rv64_backward.dew` (6.6k) duplicated 4-phase backward liveness, phi parallel-copy lowering, spill-slot layout, rematerialization, guard stubs, and call framing with uneven opcode coverage (`289` vs `191` vs `179` ops).
2. **Every Frontend Re-Implemented the Same Semantic Substrate:**
   - Separate type/layout engines, comptime SSA tape evaluators, pattern-matching compilers, SIMD lexers, and defer/loop/vtable builders.
   - Fixed pass ordering (Stage 1 -> finalize -> evaluate) struggled with order-independent comptime types (`#meta`/`#type` in K1, `fn(comptime T: type) type` in Zig).

---

## 2. Target Layered Architecture (100% Zero-AST)

```
  Thin Language Frontends (~3k–6k lines each):
    Dew · C99 · Lean · K1 · Zig · (future languages)
                           │
                           ▼
  Layer 10B — Shared Zero-AST Frontend Substrate (`self_host/10_frontend/fe_*.dew`):
    • fe_scan_simd.dew  : Parameterized SIMD/SWAR byte-class lexer kernels
    • fe_decl_graph.dew : Lazy demand-driven byte-span declaration/type/comptime worklist
    • fe_types.dew      : Canonical structural + nominal type interner, pluggable ABI
                          layouts (#repr(dew|c|k1|zig)), niches, 2-phase generic cycles
    • fe_comptime.dew   : ONE universal DewIR 7-word SSA tape VM (Zig comptime, K1 #static/
                          #meta/#type, C const-eval, Dew const) + fe_types reflection
    • fe_builder.dew    : Direct-to-SSA helpers (loops, defer/errdefer, slices, tagged
                          unions, SIMD vectors, closures, fat-pointer dyn vtables)
    • fe_pattern.dew    : Shared switch/match lowering & exhaustiveness checker
                           │
                           ▼  Clean, ISA-agnostic DewIR (7-word SSA tape)
  Layer 20 — Shared Mid-end & Legalization (`self_host/20_midend/`):
    • Capability flags (`DECL_EXTRA_FLAT_MEM`, `DECL_EXTRA_RAW_EXPORT`, `DECL_EXTRA_VARIADIC`)
    • ir_legalize.dew   : Single canonical lowering for trunc-sat, explicit FMA vs strict
                          IEEE, bool/sub-word/unaligned memory, narrow div overflow, bulk copy
    • abi_lower.dew     : Target-parameterized calling conventions & sret/aggregate ABI
    • Shared mem2reg / native_ssa_opt / recur_opt / vec_loop_plan / vec_idioms
                           │
                           ▼  Legalized, ABI-lowered DewIR
  Layer 30 — Unified Native Core + 4 Thin ISA Emitters (`self_host/30_backends/`):
    • native_regalloc_core.dew + TargetIsaDesc tables (shared backward liveness, phi
      parallel-copy cycle breaking, spill/frame layout, remat, guard stubs, call framing)
    • Thin ISA instruction selectors/encoders: x86_64 · aarch64 · riscv64 · wasm32
```

---

## 3. Execution Waves & Verification Gates

Every wave must preserve:
- **Zero AST**, **zero `recursive fn`** in frontends, **zero `dd_copy`**, **zero `assume`**.
- **Parallel debug side-table (`dbg`) & `OP_DEBUG` preservation** (`--opt=release --debug-info=full` `.text` byte-identical to `--opt=release`).
- **Green gates:** `just check-tier0`, `just check-compile-budget`, `just check-layers`, `just check-clobber`, `just check-cross`, and byte-identical `just self-host`.

| Wave | Scope | Key Deliverables & Gates |
| --- | --- | --- |
| **Wave 0** | Spec & Checkpoint | Commit K1 Wave 2 baseline; publish this epic spec. |
| **Wave 1** | DewIR Contract & Legalization | Replace `is_c_abi_fn` leaks with capability bits; add `ir_legalize.dew`; fix pre-normalize FMA + x86 trunc-sat + bool `OP_MEM_STORE`; add `just check-dewir-parity` (5-way `fe_comptime` + 4 ISA parity). |
| **Wave 2** | Unified Native Backend Core | Factor `TargetIsaDesc` + `native_regalloc_core.dew` across x86-64 / AArch64 / RV64; close opcode parity across all 4 targets; verify `check-cross`, `check-clobber`, `check-spills`. |
| **Wave 3** | Shared `fe_*` Frontend Substrate | Build `fe_scan_simd`, `fe_decl_graph`, `fe_types`, `fe_comptime`, `fe_builder`, `fe_pattern` on top of DewIR. |
| **Wave 4** | Thin K1 Frontend on `fe_*` | Migrate `k1_*.dew` onto `fe_*`; reach full `suite1` parity + compile/RSS/runtime benchmarks vs upstream `k1`. |
| **Wave 5** | First-Class Zig Frontend on `fe_*` | Wire `.zig` in driver/CLI; build thin zero-AST Zig frontend (`@import`, `comptime`, `fn(comptime T: type) type`, `@typeInfo`/`@Type`, `?T`, `E!T`, `[]T`, `@Vector`, `defer`/`errdefer`, `packed`/`extern`, `#repr(zig)`); add `just check-zig` + benchmarks. |
