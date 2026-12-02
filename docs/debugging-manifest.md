# Dewdrop Debugging Requirements-to-Evidence Manifest (P9)

This manifest traces every requirement ID (`GOAL-*`, `BUILD-*`, `SRC-*`, `NAT-*`, `BP-*`, `VAL-*`, `EVAL-*`, `DAP-*`, `WASM-*`) and test family (`T01`–`T97`) from `dewdrop-debugging-plan.pdf` to its owning layer, work package, supported targets, verification status, and concrete evidence.

## 1. Status Legend & Section 19 Honesty Assessment

- **`verified`:** Passing evidence exists on the stated targets with recorded commands and results.
- **`verified (Linux x86-64); undecided on desktop`:** Passing on Linux x86-64 locally; matching macOS/Windows runner verification has not yet been re-run for this post-P6/P8/P9 change.
- **`undecided`:** Not yet proven with matching-host/clean-machine evidence; never claimed as passing.

### Overall Release Readiness Verdict (per Section 19 of `dewdrop-debugging-plan.pdf`)

- **Linux x86-64 native + Wasmtime 39.0.0 (P0–P9):** All compiler, runtime, DWARF/split-symbol, optimized debug, self-host dogfood, protocol fault, fuzzing, leak, clean-install archive, and interactive latency gates are **verified and passing**.
- **Full multi-platform "Complete planned feature" declaration:** **Not yet claimed globally** because the following Section 19 items remain **undecided**:
  1. Re-running P8 optimized-debug (`check_optimized_debug.py`) and P9 reliability/clean-install/VS Code suites on matching **macOS Intel/AArch64**, **Windows x86-64/AArch64**, and **Linux AArch64** CI runners (P6 native + VS Code gates passed previously on those runners at `09272f03`/`d572d9b0`/`388355de`, as recorded in [`docs/debugging-platforms.md`](debugging-platforms.md)).
  2. Real-hardware **Linux RV64** verification (passed in an RV64 Linux system-mode QEMU guest at P6; scoped tasks excluded).
  3. Optimized debug info for Mach-O/CodeView desktop formats and Wasmtime (Wasm debug remains `--opt=debug` only).
  4. Compiler peak RSS ratio for full debug metadata on `self_host/` (`5.71–5.79 MiB`, `3.15x–3.19x` the `1.82 MiB` release baseline vs. the initial `<= 2.0x` target — recorded honestly in [`docs/debugging-performance.md`](debugging-performance.md)).
  5. Explicit non-goals / exclusions remain disabled: Windows AArch64 compiler driver, RV64 scoped tasks, browser/component Wasm engines, and Section 18.3 extensions (`setVariable`, `writeMemory`, `reverseContinue`, `stepBack`, `goto`, `restartFrame`, `setDataBreakpoints`).

---

## 2. Requirement Traceability Matrix

### 2.1 Top-Level Goals (`GOAL-01` – `GOAL-10`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `GOAL-01` | Launch and attach to supported native programs | `debugger/adapter.py` | P2, P5, P6 | `verified` (Linux x86-64/AArch64/RV64-guest, macOS x64/ARM64, Win x64/ARM64) | `scripts/check_dew_debugger.py`, `docs/debugging-platforms.md` |
| `GOAL-02` | Source breakpoints, pause, continue, step into/over/out | `debugger/adapter.py` | P2, P5, P6 | `verified` (all P6 native targets) | `scripts/check_native_debug.py`, `scripts/check_dew_debugger.py` |
| `GOAL-03` | Correct source frames, parameters, locals, and caller frames (incl. self-host) | Compiler + `scripts/dwarf_elf.py` + `debugger/` | P2, P3, P8 | `verified` (Linux x86-64; P6 native targets for debug builds) | `scripts/check_native_debug.py`, `scripts/check_optimized_debug.py` |
| `GOAL-04` | Inspect checked storage without running target code | `runtime/checked/` + `scripts/dew_debug_runtime.py` + `debugger/inspection.py` | P4, P5 | `verified` (all P6 native + Wasmtime targets) | `scripts/check_dew_debugger.py`, `scripts/check_wasm_debug.py`, `scripts/check_p9_reliability.py` |
| `GOAL-05` | Show native threads and Dew tasks with separate identities | `runtime/checked/` + `debugger/adapter.py` + `debugger/wasm_tasks.py` | P4, P5, P6, P7 | `verified` (Linux x64/ARM64, macOS x64/ARM64, Win x64/ARM64, Wasmtime; RV64 tasks excluded) | `scripts/check_dew_debugger.py`, `scripts/check_wasm_debug.py`, `docs/debugging-platforms.md` |
| `GOAL-06` | Stop at checked failures before exit or destructive teardown | `runtime/checked/` + `debugger/adapter.py` | P4, P5, P6, P7 | `verified` (all P6 native + Wasmtime targets) | `scripts/check_dew_debugger.py`, `scripts/check_wasm_debug.py` |
| `GOAL-07` | Bounded read-only Dew watch expressions, conditions, logpoints | `debugger/evaluate.py` + `debugger/adapter.py` | P5, P9 | `verified` (all P6 native + Wasmtime targets) | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `GOAL-08` | Support shipping native targets and one named Wasm host | Multi-target linkers + `debugger/` | P6, P7, P8 | `verified` (P6/P7 matrix; P8 optimized desktop **undecided**) | `docs/debugging-platforms.md`, `docs/debugging-wasmtime.md`, `scripts/check_optimized_debug.py` |
| `GOAL-09` | Preserve release execution behavior when debug is off | `compiler/`, `self_host/`, `runtime/` | P1, P8, P9 | `verified` (byte-identical baseline + self-rebuild fixed point) | `scripts/check_debug_model.py`, `scripts/check_optimized_debug.py`, `just check-self-host-native-rebuild` |
| `GOAL-10` | Package debugger, symbols, source mapping, and clean install | `scripts/package_release.py`, `scripts/build_debug.py`, `editors/vscode/` | P6, P8, P9 | `verified` (Linux x86-64 clean install at P9; P6 archive+VS Code on Linux ARM64, macOS x64/ARM64, Win x64; P9 desktop re-run **undecided**) | `scripts/check_clean_install_debug.py`, `scripts/check_debug_bundle.py`, `docs/debugging-platforms.md` |

### 2.2 Build Controls & Artifacts (`BUILD-01` – `BUILD-08`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `BUILD-01` | Both Goose and Dew drivers accept shared debug controls | `compiler/`, `self_host/`, `runtime/driver/` | P1, P8 | `verified` | `scripts/check_debug_model.py`, `scripts/check_optimized_debug.py` |
| `BUILD-02` | Debug settings reach every compiled unit incl. runtime | `scripts/build_debug.py`, `scripts/build_self_host.py` | P1, P4, P8 | `verified` | `scripts/check_debug_model.py`, `scripts/check_optimized_debug.py` |
| `BUILD-03` | Default release path adds zero debug polls/allocations/hooks | `compiler/`, `self_host/`, `runtime/checked/` | P1, P4, P8 | `verified` | `scripts/check_debug_model.py --baseline-build`, `just check-self-host-native-rebuild` |
| `BUILD-04` | `--opt=release -g --debug-runtime=off` preserves exact machine instructions | `compiler/`, `self_host/` | P8 | `verified` (60 Bootstrap + 40 Dew + 2 `self_host` arch pairs) | `scripts/check_optimized_debug.py`, `docs/debugging-performance.md` |
| `BUILD-05` | Debug profile preserves every in-scope initialized binding | `compiler/`, `self_host/` | P2, P3, P5 | `verified` | `scripts/check_native_debug.py`, `scripts/check_dew_debugger.py` |
| `BUILD-06` | Missing/mismatched symbols or runtime descriptors fail cleanly | `debugger/adapter.py`, `scripts/dew_debug_runtime.py` | P4, P5, P6, P8 | `verified` | `scripts/check_optimized_debug.py`, `scripts/check_p9_reliability.py`, `docs/debugging-platforms.md` |
| `BUILD-07` | Atomic temporary-file write and rename on build success only | `scripts/build_debug.py`, `scripts/package_release.py` | P1, P6 | `verified` | `scripts/check_debug_model.py`, `scripts/check_debug_bundle.py` |
| `BUILD-08` | Deterministic debug builds with `--debug-prefix-map` | `compiler/`, `self_host/`, `scripts/build_debug.py` | P1, P6, P8 | `verified` | `scripts/check_debug_model.py`, `scripts/check_debug_bundle.py` |

### 2.3 Source Identity & Retention (`SRC-01` – `SRC-08`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `SRC-01` | Every stop maps to original file and byte span; prelude/runtime separated | `compiler/`, `self_host/`, `debugger/adapter.py` | P1, P2 | `verified` | `scripts/check_debug_model.py`, `scripts/check_native_debug.py` |
| `SRC-02` | Line index built once per source file (no per-row rescan) | `compiler/`, `self_host/` | P1 | `verified` | `docs/debugging-model.md`, `scripts/benchmark_debug_p9.py` |
| `SRC-03` | Original source maps preserved across multi-file / bootstrap self-build | `scripts/build_self_host.py`, `compiler/`, `self_host/` | P1, P8 | `verified` (zero temp `compiler.dew` leaks) | `scripts/check_debug_model.py`, `scripts/check_optimized_debug.py` |
| `SRC-04` | UTF-16 column conversion & negotiated 0/1-based coordinates | `compiler/`, `self_host/`, `debugger/adapter.py` | P2, P5, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `SRC-05` | Lexical nesting, shadowed names, block lifetimes, parameters, generic instances | `compiler/`, `self_host/`, `scripts/dwarf_elf.py` | P3, P5 | `verified` | `scripts/check_native_debug.py`, `scripts/check_dew_debugger.py` |
| `SRC-06` | Separate declaration identity from execution locations (generics) | `compiler/`, `self_host/`, `debugger/adapter.py` | P3, P5 | `verified` | `fixtures/debug/native/generic_breakpoints.dew`, `scripts/check_dew_debugger.py` |
| `SRC-07` | Debug data survives retained-tape save/load, compaction, reachability | `self_host/`, `runtime/driver/` | P1, P8 | `verified` | `scripts/check_debug_model.py`, `scripts/check_optimized_debug.py` |
| `SRC-08` | Inlined/copied work retains original span and nested call-site chain | `compiler/`, `self_host/`, `scripts/dwarf_elf.py` | P8 | `verified` (Linux x86-64; desktop **undecided**) | `fixtures/debug/native/optimized.dew`, `scripts/check_optimized_debug.py` |

### 2.4 Native Unwind & ABI Boundaries (`NAT-01` – `NAT-06`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `NAT-01` | Accurate SP/CFA and saved-register unwind rules at every PC | `compiler/`, `self_host/`, `scripts/dwarf_elf.py`, `scripts/codeview.py` | P2, P6 | `verified` (instruction-by-instruction walk across P6 targets) | `scripts/check_native_debug.py`, `docs/debugging-platforms.md` |
| `NAT-02` | Caller return address and callee-saved register recovery | Unwind emitters + LLDB verification | P2, P6 | `verified` (all P6 native targets) | `scripts/check_native_debug.py`, `docs/debugging-platforms.md` |
| `NAT-03` | Cover generated code, callback bridges, worker entries, ABI wrappers | `runtime/linux/`, `runtime/foundation/`, `scripts/macho_dwarf.py`, `scripts/codeview.py` | P4, P6 | `verified` (all P6 native targets) | `fixtures/debug/native/bridge_callback.dew`, `docs/debugging-platforms.md` |
| `NAT-04` | Worker stack terminates cleanly at worker root (`ddf_clone`); logical parent separate | `runtime/linux/`, `runtime/checked/` | P4, P6 | `verified` (Linux x64/ARM64, macOS, Windows) | `fixtures/scoped-task-probe.dew`, `docs/debugging-platforms.md` |
| `NAT-05` | Per-architecture stack alignment, register numbering, unwind encoding | `scripts/dwarf_elf.py`, `scripts/codeview.py`, `scripts/macho_dwarf.py` | P2, P6 | `verified` (`x86_64`, `aarch64`, `riscv64`) | `scripts/check_risc_debug.py`, `scripts/check_macho_debug.py`, `scripts/check_windows_debug.py` |
| `NAT-06` | Frame pointers kept in debug profile without being sole unwind contract | `compiler/`, `self_host/`, `.debug_frame` / PE `.pdata` | P2, P6 | `verified` | `scripts/check_native_debug.py`, `docs/debugging-platforms.md` |

### 2.5 Breakpoints & Stepping (`BP-01` – `BP-09`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `BP-01` | Resolve file/line/optional column to legal source stops | `debugger/adapter.py` | P2, P5, P6 | `verified` | `scripts/check_dew_debugger.py`, `fixtures/debug/native/statement_steps.dew` |
| `BP-02` | Source breakpoint updates replace full list for that source | `debugger/adapter.py` | P5 | `verified` | `scripts/check_dew_debugger.py` |
| `BP-03` | Never silently slide breakpoint to unrelated function/file | `debugger/adapter.py` | P5 | `verified` | `scripts/check_dew_debugger.py` |
| `BP-04` | Pending breakpoints resolve and notify on late module load | `debugger/adapter.py` | P5 | `verified` | `fixtures/debug/native/late_module.dew`, `scripts/check_dew_debugger.py` |
| `BP-05` | Generic source locations bind all emitted instances + inspectable list | `debugger/adapter.py` (`dewdrop/breakpointInstances`, `:breakpoints`) | P5 | `verified` | `fixtures/debug/native/generic_breakpoints.dew`, `scripts/check_dew_debugger.py` |
| `BP-06` | Multiple logical breakpoints at one instruction share physical trap safely | `debugger/adapter.py` + LLDB | P5 | `verified` | `scripts/check_dew_debugger.py` |
| `BP-07` | Delegate trap insertion/restore/single-step over trap to LLDB | `debugger/adapter.py` | P2, P5 | `verified` | `scripts/check_dew_debugger.py` |
| `BP-08` | Internal step/task/fault breakpoints kept separate from user breakpoints | `debugger/adapter.py` | P5 | `verified` | `scripts/check_dew_debugger.py` |
| `BP-09` | Source and function breakpoints supported; instruction breakpoints disabled | `debugger/adapter.py` | P5, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |

### 2.6 Value Inspection (`VAL-01` – `VAL-08`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `VAL-01` | Correct activation context per frame, incl. parent below inline child | `scripts/dew_debug_runtime.py` (`Runtime.context`) | P4, P5, P6 | `verified` | `scripts/check_dew_debugger.py`, `fixtures/debug/native/tasks.dew` |
| `VAL-02` | Validate scratch generation, slot identity, bounds, and runtime ABI | `scripts/dew_debug_runtime.py` | P4, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `VAL-03` | Invalidate address/value handles on resume or restart | `debugger/adapter.py`, `debugger/inspection.py` | P5, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `VAL-04` | Page large collections and stack traces (bounded, batched) | `debugger/adapter.py`, `debugger/inspection.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py`, `scripts/benchmark_debug_p9.py` |
| `VAL-05` | Exact 64-bit integers, floats (`F16`/`F32`/`F64`), `Unit`, SIMD lanes | `debugger/inspection.py`, `scripts/dew_debug_types.py` | P3, P5, P6 | `verified` | `fixtures/debug/native/values.dew`, `scripts/check_dew_debugger.py` |
| `VAL-06` | Stable `<unavailable: ...>` display for null/stale/corrupt/in-progress values | `scripts/dew_debug_runtime.py`, `debugger/adapter.py` | P4, P5, P8, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_optimized_debug.py`, `scripts/check_p9_reliability.py` |
| `VAL-07` | Hidden ABI/runtime parameters excluded from user locals (`__vmctx` filtered) | `compiler/`, `self_host/`, `debugger/adapter.py` | P3, P5, P7 | `verified` | `scripts/check_native_debug.py`, `scripts/check_wasm_debug.py` |
| `VAL-08` | Debugger never extends source object lifetime | `runtime/checked/`, `scripts/dew_debug_runtime.py` | P4, P8 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_optimized_debug.py` |

### 2.7 Expression Evaluation (`EVAL-01` – `EVAL-06`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `EVAL-01` | Parse and type-check permitted Dew subset in selected frame | `debugger/evaluate.py` | P5 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `EVAL-02` | Strictly read-only (no target calls or memory writes) | `debugger/evaluate.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |
| `EVAL-03` | Exact `U64`/`I64` arithmetic and Dew operator/no-implicit-cast rules | `debugger/evaluate.py` | P5, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `EVAL-04` | Enforce length, token, nesting, op-count, memory-read, and 500 ms limits | `debugger/evaluate.py`, `debugger/inspection.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |
| `EVAL-05` | Identical evaluator semantics across watches, conditions, logpoints | `debugger/adapter.py` | P5 | `verified` | `scripts/check_dew_debugger.py` |
| `EVAL-06` | Arbitrary REPL execution and variable mutation explicitly unsupported | `debugger/adapter.py`, `debugger/evaluate.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |

### 2.8 DAP Service Contract (`DAP-01` – `DAP-12`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `DAP-01` | Valid ASCII/UTF-8 `Content-Length` framing, partial/combined reads, pre-alloc cap | `debugger/protocol.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |
| `DAP-02` | Match `request_seq`, serialize state changes, reject invalid state transitions | `debugger/adapter.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |
| `DAP-03` | `allThreadsStopped` and `allThreadsContinued` match actual engine state | `debugger/adapter.py` | P5, P6 | `verified` | `scripts/check_dew_debugger.py`, `docs/debugging-platforms.md` |
| `DAP-04` | Default stepping permits other-thread progress; `singleThread` rejected cleanly | `debugger/adapter.py` | P5, P6 | `verified` | `scripts/check_dew_debugger.py`, `docs/debugging-platforms.md` |
| `DAP-05` | Expire frame/variable handles on resume; stable native thread IDs | `debugger/adapter.py`, `debugger/inspection.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |
| `DAP-06` | Pagination and exact `indexedVariables`/`namedVariables`/`totalFrames` counts | `debugger/adapter.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py`, `scripts/benchmark_debug_p9.py` |
| `DAP-07` | DAP stdout isolated from target stdout/stderr, incl. raw binary output | `debugger/adapter.py` | P5, P6, P9 | `verified` | `fixtures/debug/native/output.dew`, `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `DAP-08` | UTF-16 columns and negotiated 0-based / 1-based line & column bases | `debugger/adapter.py` | P5, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `DAP-09` | Precise unverified breakpoint messages, unavailable values, partial-stop errors | `debugger/adapter.py` | P5, P8, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_optimized_debug.py`, `scripts/check_p9_reliability.py` |
| `DAP-10` | Reject unsupported mutation, reverse, goto, restartFrame, data breakpoints | `debugger/adapter.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |
| `DAP-11` | Treat source/module/memory/frame/variable IDs as opaque validated handles | `debugger/adapter.py`, `debugger/inspection.py` | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |
| `DAP-12` | Disconnect, repeated pause, late/post-disconnect requests, framing errors | `debugger/adapter.py` | P5, P6, P9 | `verified` | `scripts/check_p9_reliability.py`, `scripts/check_dew_debugger.py` |

### 2.9 Named Wasmtime Backend (`WASM-01` – `WASM-10`)

| ID | Summary | Layer / Owner | WP | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `WASM-01` | Preserve/reconstruct debug metadata across Wasm merge & link | `scripts/wasm_debug.py`, `scripts/link_wasm.py` | P7 | `verified` (Wasmtime 39.0.0) | `scripts/check_wasm_debug.py`, `docs/debugging-wasmtime.md` |
| `WASM-02` | Verify statement offsets against final linked instruction boundaries | `scripts/wasm_debug.py` (`wasm-objdump` check + SHA-256 fingerprint) | P7 | `verified` | `scripts/check_wasm_debug.py` |
| `WASM-03` | Stable debug locals / shadow writes surviving local reuse | `scripts/wasm_debug.py`, `compiler/`, `self_host/` | P7 | `verified` | `scripts/check_wasm_debug.py` |
| `WASM-04` | Multi-memory identity by `(module, name, index)` plus offset | `debugger/wasmtime.py`, `debugger/adapter.py` | P7 | `verified` | `scripts/check_wasm_debug.py` |
| `WASM-05` | Reacquire guest memory base/length after `memory.grow` | `debugger/wasmtime.py` | P7 | `verified` | `scripts/check_wasm_debug.py` |
| `WASM-06` | Pause/resume across guest calls and host callbacks | `debugger/wasmtime.py`, `debugger/adapter.py` | P7 | `verified` | `scripts/check_wasm_debug.py` |
| `WASM-07` | Explicit Dew source stepping vs host boundary | `debugger/adapter.py`, `docs/debugging-wasmtime.md` | P7 | `verified` | `scripts/check_wasm_debug.py`, `docs/debugging-wasmtime.md` |
| `WASM-08` | Preserve source and checked-failure state before Wasm trap unwind | `scripts/wasm_debug.py`, `debugger/wasmtime.py` | P7 | `verified` | `scripts/check_wasm_debug.py` |
| `WASM-09` | Logical serial-task boundaries and task inspection in Wasmtime | `debugger/wasm_tasks.py`, `scripts/wasm_debug.py` | P7 | `verified` | `scripts/check_wasm_debug.py` |
| `WASM-10` | Runtime and root memories inspectable after final WASI link | `scripts/wasm_debug.py`, `debugger/wasmtime.py` | P7 | `verified` | `scripts/check_wasm_debug.py` |

---

## 3. Test Family Coverage (`T01` – `T97`)

| Family | Scope | Work Package | Status | Automated Gate / Evidence |
| --- | --- | --- | --- | --- |
| `T01–T04` | Source identity, multi-file, self-build, Unicode/CRLF | P1, P2, P8 | `verified` | `scripts/check_debug_model.py`, `scripts/check_native_debug.py`, `scripts/check_optimized_debug.py` |
| `T05–T08` | Retained-tape save/load, cache compaction, determinism | P1, P8 | `verified` | `scripts/check_debug_model.py`, `scripts/check_debug_bundle.py` |
| `T09–T13` | Parameter homes, assignment start, stack-slot lifetimes | P2, P3 | `verified` | `scripts/check_native_debug.py`, `scripts/check_dew_debugger.py` |
| `T14–T17` | Same-line statements, multi-line calls, same-line loops | P5, P6 | `verified` | `fixtures/debug/native/statement_steps.dew`, `scripts/check_dew_debugger.py` |
| `T18–T22` | Breakpoint replace/clear, conditions, logpoints, generics, late load | P5 | `verified` | `scripts/check_dew_debugger.py` |
| `T23–T27` | Step into/over/out, recursion, loop pause, worker interruption | P2, P5, P6 | `verified` | `scripts/check_dew_debugger.py`, `docs/debugging-platforms.md` |
| `T28–T33` | Nested structs/variants, wide arrays, SIMD, exact `U64`/`I64`, `Unit` | P3, P4, P5 | `verified` | `fixtures/debug/native/{values,aggregates,runtime_values,root_values}.dew`, `scripts/check_dew_debugger.py` |
| `T34–T38` | Storage relocation, scratch reuse, in-progress/corrupt/stale guards | P4, P5, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `T39–T45` | Tasks with 0/1/2 workers, history, overflow, short-child stepping | P4, P5, P6 | `verified` (excl. RV64 tasks) | `fixtures/debug/native/{tasks,short_tasks,thread_control}.dew`, `scripts/check_dew_debugger.py`, `docs/debugging-platforms.md` |
| `T46–T49` | Runtime waits, owner callback bridge, worker boundaries | P4, P6 | `verified` | `fixtures/debug/native/{bridge_callback,thread_control}.dew`, `docs/debugging-platforms.md` |
| `T50–T54` | Dew evaluator operators, short-circuit, bounds, caps, read-only | P5, P9 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py` |
| `T55–T61` | DAP framing faults, stale handles, unsupported ops, stdout isolation, pagination | P5, P9 | `verified` | `scripts/check_p9_reliability.py` |
| `T62–T66` | Launch disconnect, attach detach, restart, editor pipe loss | P5, P6 | `verified` (controller forced kill on Win/macOS **undecided**) | `scripts/check_dew_debugger.py`, `docs/debugging-platforms.md` |
| `T67–T71` | Checked failure before exit, hardware fault, wrong-build attach, missing/mismatched symbols & modified source | P4, P5, P6, P8 | `verified` | `scripts/check_dew_debugger.py`, `scripts/check_optimized_debug.py` |
| `T72–T77` | Per-arch unwind, bridges, worker root, split symbols, clean install | P6, P8, P9 | `verified` (Linux x64 at P9; P6 matrix in `docs/debugging-platforms.md`; P9 desktop re-run **undecided**) | `scripts/check_clean_install_debug.py`, `scripts/check_debug_bundle.py`, `docs/debugging-platforms.md` |
| `T78–T84` | Wasm final merged map, locals, multi-memory, growth, callback, trap, serial tasks | P7 | `verified` (Wasmtime 39.0.0) | `scripts/check_wasm_debug.py`, `docs/debugging-wasmtime.md` |
| `T85–T89` | Optimized constants, removed locals, `DW_OP_piece` splits, nested inlines, `BUILD-04` code identity | P8 | `verified` (Linux x64/AArch64/RV64 objects + Linux x64 live; desktop optimized **undecided**) | `fixtures/debug/native/optimized.dew`, `scripts/check_optimized_debug.py` |
| `T90–T93` | Self-host compiler debugging at original `self_host/` files, Bootstrap/Dew parity | P8 | `verified` (Linux x86-64) | `scripts/check_optimized_debug.py`, `scripts/build_self_host.py` |
| `T94–T97` | Metadata/reader/evaluator fuzzing, cap/cap+1 bounds, repeated-session leaks, measured budgets | P9 | `verified` (Linux x86-64; other hosts **undecided**; compiler RSS ratio recorded in `docs/debugging-performance.md`) | `scripts/check_p9_reliability.py`, `scripts/benchmark_debug_p9.py`, `docs/debugging-performance.md` |
