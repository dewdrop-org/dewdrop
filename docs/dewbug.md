# `dewbug`: 100% Self-Hosted Dew-Native Debugger Specification

`dewbug` is Dewdrop's **100% self-hosted**, Dew-native debugger implementation. It is written
entirely in Dew, compiled exclusively by Dewdrop (`build/dewdrop-dew`), and uses **zero outside
libraries and zero outside compilers**.

Normal editing and qualified debugging under `dewbug` require no Python, no C/C++ toolchain, and
no third-party libraries at runtime. The legacy Python adapter (`debugger/`) is **frozen and
deprecated** — retained solely as an executable differential parity oracle with no new features
accepted — and will be deleted once the [cutover checklist](#8-legacy-python-debugger-cutover-checklist)
is complete.

---

## 1. Design contract

`dewbug` preserves all completed compiler, runtime, and binary contracts established through
Phase 9 without redesigning wire or object formats during the port:

1. **100% self-hosted Dew, zero outside libraries or compilers:** Every `dewbug` component is
   written in Dew (ordinary checked Dew for portable core modules and `freestanding;` Dew + OS
   syscall adapters for native process control) and compiled directly by `build/dewdrop-dew` to
   static zero-libc native executables (`x86_64`, `aarch64`) and WebAssembly (`wasm32-wasi` /
   `wasm32-unknown`).
2. **Direct-to-SSA tape, never an AST:** Expression parsing and analysis in `dewbug` lower
   directly to a bounded instruction tape (`dewbug/src/in_tape_reter.dew`, the **`in_tape_reter`**
   subsystem) with explicit conditional jump patching for short-circuit `&&` and `||`, matching
   Dewdrop's compiler architecture.
3. **Preserved binary contracts:** `dewbug` consumes the existing `DEWDBG02` compiler model,
   DWARF 5 sections (`.debug_info`, `.debug_line`, `.debug_loclists`, `.debug_frame`,
   `DW_OP_piece`, `DW_TAG_inlined_subroutine`), `.debug_dew_types` (`DEWTYP01`),
   `.debug_dew_sources` (`DEWSRC01`), `.dewcol` (`DEWCOL01`), ELF `.note.gnu.build-id` / Mach-O
   UUID / PE-PDB GUID+age identities, and the versioned checked-runtime inspection descriptor
   (`DEWRT01\0`).
4. **Read-only target inspection:** Target memory remains strictly read-only. Watches,
   conditional breakpoints, and logpoints never invoke target functions or mutate target state.
5. **Explicit stop-epoch and handle invariants:** Every stop increments a monotonic stop epoch.
   Frame, variable, exception, and pending-evaluation handles expire before execution resumes, and
   late replies from an earlier stop are discarded.
6. **Truthful unavailability:** Optimized-out, clobbered, stale, or corrupt values report explicit
   unavailable or diagnostic states rather than plausible fabricated values.
7. **Verified symbol and source identity:** Split symbol companions (`.debug`, `.dSYM`, `.pdb`)
   must match the executable's build identity. Original source files are verified against their
   compiled 64-bit FNV-1a content fingerprints (`DEWSRC01`), flagging modified files unless an
   explicit override (`allowModifiedSources`) is requested.

---

## 2. System architecture and package layout (`dewbug/`)

`dewbug` separates portable Dew debugger semantics from OS process-control syscalls, with every
layer written in Dew and compiled by Dewdrop:

| Module | Path | Responsibilities |
| --- | --- | --- |
| **`in_tape_reter` (expression tape engine)** | `dewbug/src/in_tape_reter.dew` | Direct-to-tape Pratt parser and stack interpreter (`in_tape_reter`); exact `U8`/`I32`/`U32`/`I64`/`U64`/`Bool`/`Unit` Dew arithmetic, explicit casts, field/index lookup, short-circuit jumps, strict P9 caps (4,096 chars, 256 tokens, depth 32, 512 ops), zero target calls. |
| **Binary & metadata decoders** | `dewbug/src/formats.dew` | 64-bit FNV-1a hashing; `DEWSRC01`, `DEWCOL01`, `DEWTYP01`, `DEWDBG02`, bounds-checked ELF64 section / `.note.gnu.build-id` / `.symtab` decoders, Mach-O 64-bit `LC_SEGMENT_64` + `LC_UUID` decoders (for macOS `.dSYM`), PE32+ COFF section & CodeView `RSDS` PDB GUID+age extractors, and unified multi-format `ll_bin_find_debug_section`. |
| **Windows PDB & CodeView C13 decoder** | `dewbug/src/pdb.dew` | Pure-Dew Microsoft MSF 7.00 SuperBlock & Stream Directory reader, Stream 1 PDB Info GUID+age extractor (verified byte-for-byte against PE32+ `RSDS`), DBI Stream 3 module stream scanner, and CodeView `S_GPROC32`/`S_LPROC32` + `DEBUG_S_LINES` C13 decoder. |
| **DWARF 5 decoder & unwinder** | `dewbug/src/dwarf.dew` | Zero-scratch LEB128 decoders; DWARF 5 `.debug_line` (`pc <-> file:line:col`), `.debug_abbrev` + `.debug_info` (subprograms, variables, lexical scopes, `DW_TAG_inlined_subroutine`, types), `.debug_rnglists`, `.debug_loclists` + location evaluator (`DW_OP_reg*`, `DW_OP_breg*`, `DW_OP_fbreg`, `DW_OP_implicit_value`, `DW_OP_constu`/`DW_OP_stack_value`, composite `DW_OP_piece`), and `.debug_frame` CIE/FDE CFA/saved-register unwinding. |
| **Checked-runtime inspector** | `dewbug/src/runtime.dew` | `dd_debug_runtime_descriptor` (`DEWRT01\0` v1 ABI 2) validation, activation context resolution (`context(tid, cfa)`), generational scratch/arena slot & handle validation, batched checked-array page reads (`MAX_PAGE = 256`), seqlock-protected logical task snapshots, cycle depth limits (`MAX_DEPTH = 32`), and per-request read budgets. |
| **DAP framing & session core** | `dewbug/src/protocol.dew` | Bounded ASCII/UTF-8 `Content-Length` framing (`MAX_PACKET = 1 MiB` rejected before reading payload, `MAX_HEADER = 8 KiB`, `MAX_FIELDS = 32`), `stdlib/json.dew` envelope validation, monotonic stop-epoch opaque handles (`MAX_HANDLES = 8,192`), `hit_filter` (`N`, `>=N`, `%N`), 0/1-based coordinate conversion, and DAP session state machine enforcing Section 18.3 non-goals. |
| **Target-backend interface** | `dewbug/src/target_backend.dew` | Single narrow internal `tb_*` target-backend contract (target lifecycle, execution control, memory/register reads, breakpoints, live unwind/eval, thread/stop queries, attach image path, child output draining, host file/transport I/O) isolating `dap_server.dew` and `dap_features.dew` from all OS/arch/host branching. |
| **Native OS host adapters (`--debugger-host`)** | `dewbug/src/ptrace.dew`, `dewbug/native/{ptrace_host.dew,linux_ptrace.S,macos_mach_host.dew,windows_debug_host.dew,windows_debug_abi.S,kernel32_debug.def}` | Opt-in freestanding Dew process-control adapters behind `target_backend.dew` with zero byte impact on default builds: **Linux** (`fork`/`PTRACE_TRACEME`/`pipe2`/`dup3`/`execve`/`wait4`/`ptrace`/`process_vm_readv` across x86-64, AArch64, RISC-V 64), **macOS** (`libSystem` `posix_spawn` + Mach `task_for_pid`/`mach_vm_*`/`thread_get_state` for ARM64 & x86-64), and **Windows** (`KERNEL32.dll` `CreateProcessW`/`WaitForDebugEvent`/`ReadProcessMemory`/`GetThreadContext` + arch-specific single-step for x86-64 & ARM64). |
| **Stdio DAP server & VS Code integration** | `dewbug/src/dap_server.dew`, `dewbug/src/dap_features.dew`, `scripts/build_dewbug.py`, `editors/vscode/` | 100% self-hosted stdio DAP server (`just dewbug` -> `build/dewbug`, zero libc/CRT) with conditional/hit-count/logpoint/function breakpoints, `breakpointLocations`, `source`, real `next`/`stepOut`/`stepIn`, nested `DW_TAG_inlined_subroutine` stack frames, checked-fault `dd_debug_checked_fault` + frameless leaf unwind + `exceptionInfo`, captured child stdout/stderr DAP `output` events, `.debug_dew_sources` FNV-1a verification, split companion symbol verification (`arguments.symbols`), `.debug_dew_types` (`DEWTYP01`) struct/enum/array/ref inspection & expansion, `dewdrop/tasks` + `dewdrop/selectTask`, `loadedSources`, `modules`, `attach`/`detach`, `in_tape_reter` live evaluation, and direct native `dewbug` launch in VS Code (`editors/vscode/extension.js`). |
| **Deprecated reference oracle** | `debugger/` | **Frozen & deprecated** legacy Python adapter (LLDB/Wasmtime) kept solely for differential parity verification until cutover completes (see [Section 7](#7-parity-audit-debugger-vs-dewbug) and [Section 8](#8-legacy-python-debugger-cutover-checklist)). |

---

## 3. Porting inventory and order

`dewbug` replaces the Python debugger in tested vertical units following Section 12 and Section 13
of `dewdrop-vscode-migration-plan.pdf`:

1. **Read-only evaluator (`debugger/evaluate.py` -> `dewbug` evaluator):**
   Replace Python AST tuples with a bounded instruction tape, explicit conditional jumps for
   short-circuit `&&` / `||`, and tagged `ValueId` records (no closures). Preserve exact `U64`/`I64`
   arithmetic, overflow/division rules, `F32`/`F64` semantics, scalar conversions, operation count
   limits, and the 500 ms evaluation deadline.
2. **Type, source, and image decoders (`scripts/dew_debug_types.py`, `scripts/native_image.py` -> `dewbug` decoders):**
   Decode `DEWTYP01` layouts, `DEWSRC01` source fingerprints, and bounded ELF/Mach-O/PE metadata
   tables with strict bounds and cap validation before allocation.
3. **Checked-runtime and task reader (`scripts/dew_debug_runtime.py`, `debugger/inspection.py` -> `dewbug` inspector):**
   Decode the versioned runtime descriptor, generational handles, scratch slots, arrays, variants,
   roots, and logical tasks via resumable bounded memory requests (`NeedMemory`) and coalesced
   array-page reads cached only within the active stop epoch.
4. **Native engine bridge (`dewbug` engine helper):**
   Implement the minimal SB API RPC helper covering handshake, image/symbol pairing, attach
   identity, execution control, breakpoint management (including replacing Python Windows column
   resolvers with public SB operations), stopped-state reads, and cleanup. Keep the pinned Windows
   `23.1.3-dew-windows-control` server pairing until a replacement passes native Windows gates.
5. **Session policy (`debugger/adapter.py` -> `dewbug` session core):**
   Port in tested increments: session identity and handles -> initialize/configuration ->
   `sourceMap` and source fingerprints -> stack/inline frames and scopes -> variables and
   evaluation -> source/function/generic breakpoints -> conditions/hit counts/logpoints ->
   statement and line stepping -> checked failure stops -> logical tasks and task stepping ->
   restart/disconnect/cleanup.
6. **Python-free build & link tooling (`scripts/build_debug.py` and link helpers):**
   Replace automatic debug build invocation of Python so the extension builds, links, verifies
   identities, and launches `dewbug` without Python installed.

---

## 4. Capabilities carried forward from Phase 8

Before cutover, `dewbug` must preserve every verified Phase 8 capability:

- **Release code identity (`BUILD-04`):** `--opt=release --debug-info=line|full --debug-runtime=off`
  produces byte-identical executable sections compared to `--debug-info=none`.
- **Optimized debug values:** Live register (`DW_OP_reg*`) and frame-slot (`DW_OP_fbreg`) location
  lists with clobber termination, compile-time constants (`DW_OP_implicit_value` /
  `DW_OP_constu` + `DW_OP_stack_value`), split composite values (`DW_OP_piece`), explicit
  unavailable reporting for removed bindings, and nested `DW_TAG_inlined_subroutine` chains.
- **Artifact and symbol verification:** Automatic and explicit (`symbols`) companion symbol
  pairing verified by build identity, rejecting missing or mismatched symbol files.
- **Original source content verification:** Local files are hashed with 64-bit FNV-1a and compared
  against `.debug_dew_sources`; modified files emit a console warning and are marked modified
  unless `allowModifiedSources` is enabled.
- **Self-hosted compiler debugging:** Full debugging of `dewdrop-dew` at original `self_host/`
  source paths (in both debug-inspection and release-optimized builds).

---

## 5. Explicit non-goals

The following capabilities remain disabled (`false` in DAP capabilities) unless separately
specified and qualified:

- Target memory writes and `setVariable`
- Arbitrary target function invocation during expression evaluation
- Hardware data watchpoints
- Reverse execution / time-travel debugging
- Jump-to-source / restart-frame mutation
- Remote network debugging and offline crash-dump analysis

---

## 6. Verification contract and platform status

`scripts/check_dewbug.py` (wired into `.github/workflows/self-host.yml` and `just check-dewbug`)
verifies the self-hosted `dewbug` build end to end:

- **Live execution verified on Linux x86-64 & Wasmtime:**
  - Native self-test (`exit=42`, static zero-libc ELF) and CLI startup check (`exit=0`)
  - Wasm32-WASI self-test under Wasmtime (`exit=42`)
  - Live DWARF 5 inspection of real debug + release-optimized Dew ELFs AND live Windows
    PE32+/PDB (MSF 7.00 / Stream 1 GUID+age / `.dewdbg` / CodeView C13) inspection (`exit=42`)
  - Live zero-LLDB `ptrace` debugging of real Dew binaries (`exit=42`)
  - 15-session live stdio DAP suite covering multi-file breakpoints, checked runtime values,
    framing-limit rejection, conditional/hit-count/logpoint/function BPs, `next`/`stepOut`/`stepIn`,
    checked-fault `exceptionInfo` + captured child stderr, nested release inlines + `DW_OP_piece`,
    `dewdrop/tasks` + `dewdrop/selectTask`, live `attach`/`detach`, `DEWTYP01` struct/enum
    expansion + `breakpointLocations` + `source`, split companion `.debug` symbols + Build-ID
    mismatch rejection, failed-launch recovery, 0-based `breakpointLocations`, and non-trap fault
    reporting during stepping
  - Release `BUILD-04` code identity + `llvm-dwarfdump --verify` on `dewbug` itself
- **Cross-compilation, linking, and freestanding audit verified (live host execution undecided until
  tested on target hardware/runners):**
  - `linux-aarch64` static zero-libc ELF (`--debugger-host` audited with `check_freestanding`)
  - `windows-x86_64` and `windows-aarch64` zero-CRT PE32+ `.exe` (linked via `lld-link` + `kernel32_debug.def`)
  - `macos-aarch64` and `macos-x86_64` Mach-O `.obj` bundles (for `clang -nostdlib -lSystem`)

Additional parity and fixed-point gates:

- `scripts/check_optimized_debug.py` (release code identity, optimized values/splits/inlines,
  symbol pairing, source fingerprints, self-host compiler debugging)
- `scripts/check_dew_debugger.py` (full headless native DAP and LLDB command suite)
- `scripts/check_debug_bundle.py` (split symbol extraction and verification)
- `scripts/check_wasm_debug.py` (pinned Wasmtime 51.0.1 core WASI suite)
- `scripts/check_vscode_debugger.py` (isolated VS Code integration smoke suite)
- `just check-self-host-native-rebuild` (byte-identical native and Wasmtime fixed-point rebuild)

---

## 7. Parity Audit: debugger vs dewbug

Audited against repository commit `6c3077c8` (`debugger/adapter.py`, `debugger/protocol.py`,
`debugger/evaluate.py`, `debugger/inspection.py`, `debugger/wasmtime.py`, `debugger/wasm_tasks.py`,
`debugger/lldb_commands.py`, `debugger/macos_process.py`, `debugger/windows_process.py`, and
`debugger/windows_breakpoints.py` vs `dewbug/src/dap_server.dew`, `dewbug/src/dap_features.dew`,
`dewbug/src/protocol.dew`, `dewbug/src/in_tape_reter.dew`, `dewbug/src/ptrace.dew`,
`dewbug/src/runtime.dew`, `dewbug/src/formats.dew`, `dewbug/src/pdb.dew`, `dewbug/src/wasm_api.dew`,
`dewbug/native/*`, and `dewbug/tests/self_test.dew`).

Status definitions:
- **Supported**: Implemented in `dewbug/` and functionally equivalent for covered targets.
- **Partial**: Dispatched and working in `dewbug/`, with concrete semantic or feature gaps listed.
- **Missing**: Not dispatched in `dewbug/src/dap_server.dew` (or stubbed to fail closed).

### 7.1 DAP Request Matrix (31 Requests)

Every request in `debugger/adapter.py:143-156` compared against `dewbug/src/protocol.dew:376-410`
and `dewbug/src/dap_server.dew:2937-3015`:

| DAP Request | Legacy `debugger/` | Self-Hosted `dewbug/` | Status | Concrete Gaps in `dewbug/` |
| --- | --- | --- | --- | --- |
| `initialize` | [`adapter.py:227-242`](../debugger/adapter.py#L227-L242) | [`dap_server.dew:1878-1907`](../dewbug/src/dap_server.dew#L1878-L1907) | **Partial** | Omits `supportsRestartRequest`, `supportsStepInTargetsRequest`, `supportsBreakpointLocationsRequest` (handler exists at `dap_server.dew:2977`), and `exceptionBreakpointFilters` (`dewChecked`) in capabilities (`dap_server.dew:1903`). Emits `initialized` during `initialize` (`dap_server.dew:1906`) instead of after `launch`/`attach` (`adapter.py:310`). |
| `launch` | [`adapter.py:46-74`](../debugger/adapter.py#L46-L74), [`244-310`](../debugger/adapter.py#L244-L310), [`528-585`](../debugger/adapter.py#L528-L585) | [`dap_server.dew:1909-1995`](../dewbug/src/dap_server.dew#L1909-L1995), [`ptrace_host.dew:47-95`](../dewbug/native/ptrace_host.dew#L47-L95) | **Partial** | Ignores `args`, `cwd`, `env`, `stdin`, `sourceMap`, `debugRuntimeSource`, and `wasmtime` (`.wasm` launch unsupported). `ds_dbg_host_launch` passes `[program, NULL]` and empty `envp` (`ptrace_host.dew:59-61`). No automatic sibling `.debug`/`.dSYM` discovery (explicit `symbols` only). Symbol lookup (`dd_debug_descriptor_v1`, `dd_debug_checked_fault`) and `.debug_dew_sources` checks are ELF-only (`dap_server.dew:727-736`, `dap_features.dew:840`). |
| `attach` | [`adapter.py:244-330`](../debugger/adapter.py#L244-L330), [`471-526`](../debugger/adapter.py#L471-L526), [`macos_process.py:36-72`](../debugger/macos_process.py#L36-L72), [`windows_process.py:13-59`](../debugger/windows_process.py#L13-L59) | [`dap_server.dew:1997-2052`](../dewbug/src/dap_server.dew#L1997-L2052), [`dap_features.dew:268-272`](../dewbug/src/dap_features.dew#L268-L272) | **Partial** | Does not verify build identity between `program` and running PID before/after attach; ignores `sourceMap`, `symbols`, `allowModifiedSources`, and `stopOnEntry: false` (always stops in `configurationDone` when attached at `dap_server.dew:2258`); does not emit `process` event on attach; `/proc/<pid>/exe` fallback is Linux-only; lacks Windows PE load-address slide adjustment. |
| `configurationDone` | [`adapter.py:543-608`](../debugger/adapter.py#L543-L608) | [`dap_server.dew:2248-2273`](../dewbug/src/dap_server.dew#L2248-L2273) | **Partial** | `stopOnEntry` stops at the initial exec trap rather than setting a user-entry breakpoint at `dw_run`/`dw_main` (`adapter.py:587-608`). When continuing, `dap_run_until_stop` (`dap_server.dew:1637-1690`) blocks synchronously until the next stop/exit, preventing async `pause`. |
| `disconnect` | [`adapter.py:1435-1453`](../debugger/adapter.py#L1435-L1453), [`macos_process.py:75-82`](../debugger/macos_process.py#L75-L82) | [`dap_server.dew:3002-3012`](../dewbug/src/dap_server.dew#L3002-L3012), [`1322-1347`](../dewbug/src/dap_server.dew#L1322-L1347) | **Partial** | Ignores `arguments.terminateDebuggee` (`is_term` is hardcoded `false` for `disconnect` at `dap_server.dew:3003-3004`); does not emit `terminated` event on disconnect; lacks macOS stopped-detach `SIGCONT` recovery (`macos_process.py:75-82`). |
| `terminate` | [`adapter.py:1455-1462`](../debugger/adapter.py#L1455-L1462) | [`dap_server.dew:3002-3012`](../dewbug/src/dap_server.dew#L3002-L3012) | **Partial** | Kills the target even when attached (`adapter.py:1456-1457` rejects `terminate` on attached sessions); immediately transitions to `DAP_PHASE_DISCONNECTED` (`dap_server.dew:3007`, exiting `ll_dap_serve_stdio` at line 3063) without emitting `exited` or `terminated` events. |
| `restart` | [`adapter.py:610-649`](../debugger/adapter.py#L610-L649) | [`protocol.dew:408`](../dewbug/src/protocol.dew#L408) (whitelisted only) | **Missing** | Not dispatched in `dap_server.dew:2937-3015` (returns `"command not implemented"` at line 3014); `supportsRestartRequest` omitted. |
| `setBreakpoints` | [`adapter.py:682-768`](../debugger/adapter.py#L682-L768), [`windows_breakpoints.py:1-24`](../debugger/windows_breakpoints.py#L1-L24) | [`dap_server.dew:2054-2161`](../dewbug/src/dap_server.dew#L2054-L2161), [`dap_features.dew:860-915`](../dewbug/src/dap_features.dew#L860-L915) | **Partial** | Ignores `source.sourceReference`, `sourceMap`, and per-breakpoint `column` (`dap_features.dew:880-906`); drops `line == 0` under 0-based indexing (`dap_features.dew:882` checks `ln > 0u32` before `ll_in_coord`); does not validate `hitCondition` syntax upfront (`dap_server.dew:1464` lets invalid syntax `2u32` silently pass); `dap_eval_bp_condition` (`dap_features.dew:107-116`) treats any non-zero integer as truthy instead of requiring `Bool` and stops silently on eval error without `stopped.description`; omits `source` and unverified `message` fields in reply; condition/logpoint evaluation only binds scalar locals. |
| `setFunctionBreakpoints` | [`adapter.py:682-712`](../debugger/adapter.py#L682-L712), [`770-777`](../debugger/adapter.py#L770-L777) | [`dap_server.dew:2163-2246`](../dewbug/src/dap_server.dew#L2163-L2246), [`dap_features.dew:919-968`](../dewbug/src/dap_features.dew#L919-L968) | **Partial** | Ignores `logMessage` (`dap_features.dew:939-958`, `dap_server.dew:2229`); binds only the first matching DWARF subprogram instead of all generic specializations/overloads; does not validate `hitCondition` upfront or include `source`/`line`/`message`. |
| `setExceptionBreakpoints` | [`adapter.py:816-832`](../debugger/adapter.py#L816-L832) | [`protocol.dew:384`](../dewbug/src/protocol.dew#L384) (whitelisted only) | **Missing** | Not dispatched in `dap_server.dew:2937-3015` (returns `"command not implemented"`). `dd_debug_checked_fault` is always hard-armed at `launch`/`attach` (`dap_server.dew:1963-1968`, `2044-2049`) and cannot be toggled. |
| `breakpointLocations` | [`adapter.py:936-945`](../debugger/adapter.py#L936-L945) | [`dap_server.dew:2404-2432`](../dewbug/src/dap_server.dew#L2404-L2432), [`dap_features.dew:523-560`](../dewbug/src/dap_features.dew#L523-L560) | **Partial** | Implemented and tested (0-based & 1-based), but `supportsBreakpointLocationsRequest` is not advertised (`dap_server.dew:1903`); does not deduplicate/sort results, enforce the 256-line range cap, resolve `sourceReference`/`sourceMap`, or merge Windows `.dewcol` columns. |
| `dewdrop/breakpointInstances` | [`adapter.py:779-804`](../debugger/adapter.py#L779-L804) | [`protocol.dew:389`](../dewbug/src/protocol.dew#L389) (whitelisted only) | **Missing** | Not dispatched in `dap_server.dew:2937-3015` (returns `"command not implemented"`). |
| `continue` | [`adapter.py:1234-1243`](../debugger/adapter.py#L1234-L1243) | [`dap_server.dew:2679-2712`](../dewbug/src/dap_server.dew#L2679-L2712) | **Partial** | Ignores `threadId` and `singleThread` validation; runs synchronously via `dap_run_until_stop` (blocks DAP stdin until stop/exit). |
| `next` | [`adapter.py:1258-1295`](../debugger/adapter.py#L1258-L1295), [`1355-1399`](../debugger/adapter.py#L1355-L1399), [`1680-1699`](../debugger/adapter.py#L1680-L1699) | [`dap_server.dew:2745-2838`](../dewbug/src/dap_server.dew#L2745-L2838), [`dap_features.dew:1098-1276`](../dewbug/src/dap_features.dew#L1098-L1276) | **Partial** | Real call-skipping line step-over works on Linux x86-64 (AArch64 callee probe unit-tested in `self_test.dew:697-747`). Ignores `granularity` (no same-line statement-column stepping), ignores `singleThread`, does not skip `/runtime/checked/` frames, caps at 16,384 steps, and fails on macOS (`macos_mach_host.dew:223-226`). |
| `stepIn` | [`adapter.py:1355-1399`](../debugger/adapter.py#L1355-L1399), [`1680-1699`](../debugger/adapter.py#L1680-L1699) | [`dap_server.dew:2714-2743`](../dewbug/src/dap_server.dew#L2714-L2743), [`1693-1872`](../dewbug/src/dap_server.dew#L1693-L1872) | **Partial** | Single-steps up to 64 instructions until line/file changes. Lacks `targetId` (spawned-task step-in), `granularity`/statement stepping, `/runtime/checked/` frame skipping, and `continued` event emission; fails on macOS (`ds_dbg_host_step` stubbed). |
| `stepOut` | [`adapter.py:1297-1314`](../debugger/adapter.py#L1297-L1314), [`1355-1399`](../debugger/adapter.py#L1355-L1399), [`1668-1699`](../debugger/adapter.py#L1668-L1699) | [`dap_server.dew:2840-2898`](../dewbug/src/dap_server.dew#L2840-L2898), [`dap_features.dew:987-1080`](../dewbug/src/dap_features.dew#L987-L1080) | **Partial** | Real return-PC one-shot BP step-out works on Linux x86-64. Lacks task-root completion step-out (`dd_debug_task_completion` / Wasm serial task completion), `/runtime/checked/` skipping, same-position follow-up, and `continued` event emission. |
| `stepInTargets` | [`adapter.py:1316-1353`](../debugger/adapter.py#L1316-L1353) | [`protocol.dew:395`](../dewbug/src/protocol.dew#L395) (whitelisted only) | **Missing** | Not dispatched in `dap_server.dew:2937-3015` (returns `"command not implemented"`); `supportsStepInTargetsRequest` omitted. Required by `editors/vscode/test/smoke.js:136-138`. |
| `pause` | [`adapter.py:1401-1416`](../debugger/adapter.py#L1401-L1416), [`1914-1936`](../debugger/adapter.py#L1914-L1936) | [`dap_server.dew:2989-2995`](../dewbug/src/dap_server.dew#L2989-L2995) | **Missing** | Stub only: returns OK when already `DAP_PHASE_STOPPED`, otherwise returns `"target not stopped"`. Cannot interrupt a running inferior because `ll_dap_serve_stdio` (`dap_server.dew:3054-3080`) blocks synchronously on `ll_proc_wait`. |
| `threads` | [`adapter.py:954-957`](../debugger/adapter.py#L954-L957), [`1489-1499`](../debugger/adapter.py#L1489-L1499) | [`dap_server.dew:2949-2952`](../dewbug/src/dap_server.dew#L2949-L2952) | **Partial** | Hardcodes a single thread `{"id":1,"name":"main"}`; does not enumerate OS worker threads (e.g. `spawn`/`join` pool) or track thread lifecycle. |
| `stackTrace` | [`adapter.py:959-987`](../debugger/adapter.py#L959-L987) | [`dap_server.dew:2275-2369`](../dewbug/src/dap_server.dew#L2275-L2369), [`787-834`](../dewbug/src/dap_server.dew#L787-L834), [`dap_features.dew:139-176`](../dewbug/src/dap_features.dew#L139-L176) | **Partial** | Unwinds up to 32 physical frames (`.debug_frame` + frameless leaf fallback) and up to 64 nested `DW_TAG_inlined_subroutine` frames. Ignores `threadId`; omits `source.name`, `sourceReference`, modified-source hints, `sourceMap` remapping, and `presentationHint: "subtle"` on runtime frames; inline frame handles alias physical frame index `fi` (`dap_server.dew:2321`). |
| `scopes` | [`adapter.py:1006-1022`](../debugger/adapter.py#L1006-L1022) | [`dap_server.dew:2458-2479`](../dewbug/src/dap_server.dew#L2458-L2479) | **Partial** | Returns only one `Locals` scope (merges arguments and locals); omits `Arguments` scope, `presentationHint`, and `namedVariables`. |
| `variables` | [`adapter.py:1037-1078`](../debugger/adapter.py#L1037-L1078), [`inspection.py:92-224`](../debugger/inspection.py#L92-L224) | [`dap_server.dew:2481-2627`](../dewbug/src/dap_server.dew#L2481-L2627), [`849-991`](../dewbug/src/dap_server.dew#L849-L991), [`dap_features.dew:631-812`](../dewbug/src/dap_features.dew#L631-L812) | **Partial** | Supports DWARF scalars, `DW_OP_piece`, constants, `<unavailable>`, `Array<T>`/`Ref<Array<T>>` paging (<=256), `Ref<T>` scalar deref, top-level owned scratch/arena slots (`runtime.dew:448-452`, `dap_server.dew:930`), and `DEWTYP01` struct/enum/tuple expansion. Missing: `F16`/`F32`/`F64` float formatting (`dap_server.dew:171-181`), `Unit` `()`, SIMD vector lanes, kind 7/8 `CodePage`/`CodeLease` & root storage (`dap_server.dew:921` rejects `dkind > 6`), `Ref<Struct>`/`Ref<Enum>` (`dap_server.dew:968-989`), indirect recursive-arena or `Array`/`Ref` fields inside structs (`dap_features.dew:771-778`), `Array<Aggregate>`/`Array<Array<T>>` element expansion (`dap_server.dew:1240-1263`), `start`/`count` paging on locals/structs, and per-thread/CFA `ll_rt_context` resolution (`dap_server.dew:923` always uses `rv.owner_addr`). |
| `evaluate` | [`adapter.py:1080-1084`](../debugger/adapter.py#L1080-L1084), [`1108-1138`](../debugger/adapter.py#L1108-L1138), [`evaluate.py:1-319`](../debugger/evaluate.py#L1-L319) | [`dap_server.dew:2629-2677`](../dewbug/src/dap_server.dew#L2629-L2677), [`1073-1135`](../dewbug/src/dap_server.dew#L1073-L1135), [`in_tape_reter.dew:1-787`](../dewbug/src/in_tape_reter.dew#L1-L787) | **Partial** | Supports `Bool`/`U8`/`I32`/`U32`/`I64`/`U64` arithmetic, shifts, `**`, casts, short-circuit `&&`/`||`, and scalar DWARF variables. Missing: `.field`/tuple access and `[index]` checked array indexing (`in_tape_reter.dew:354-356` returns error 14; `dap_bind_vars_at_pc` skips non-scalar `kind == 0` bindings at `dap_server.dew:1099-1100`, breaking `data[1] + first` in `editors/vscode/test/smoke.js:115`), `F32`/`F64` floats, expandable aggregate results (`variablesReference` hardcoded `0` at `dap_server.dew:1133`), `context` validation, REPL `:breakpoints`, and 500 ms wall-clock deadline (enforces 512-op cap only). |
| `exceptionInfo` | [`adapter.py:1140-1146`](../debugger/adapter.py#L1140-L1146), [`1587-1601`](../debugger/adapter.py#L1587-L1601), [`1766-1777`](../debugger/adapter.py#L1766-L1777) | [`dap_server.dew:2967-2970`](../dewbug/src/dap_server.dew#L2967-L2970), [`dap_features.dew:5-33`](../dewbug/src/dap_features.dew#L5-L33), [`256-265`](../dewbug/src/dap_features.dew#L256-L265) | **Partial** | `exceptionId` uses `dew.checked_trap.<code>` instead of `dew.checked.<code>`; `dap_trap_message` maps only 24 explicit codes of 71 in `runtime/checked/messages.txt` (line 31 is a wildcard fallback); does not error when not stopped on an exception; does not report native hardware signals (`native.<sig>`). |
| `loadedSources` | [`adapter.py:875-892`](../debugger/adapter.py#L875-L892) | [`dap_server.dew:2955-2960`](../dewbug/src/dap_server.dew#L2955-L2960), [`dap_features.dew:179-234`](../dewbug/src/dap_features.dew#L179-L234) | **Partial** | Deduplicates `.debug_line` file paths; omits `name`, `sourceReference`, `sourceMap` remapping, and modified-source `origin`/`presentationHint`. |
| `source` | [`adapter.py:894-909`](../debugger/adapter.py#L894-L909) | [`dap_server.dew:2434-2456`](../dewbug/src/dap_server.dew#L2434-L2456) | **Partial** | Reads `arguments.source.path` only — ignores DAP `sourceReference`; omits `mimeType`; does not reject modified sources on read when `allowModifiedSources` is false. |
| `modules` | [`adapter.py:911-922`](../debugger/adapter.py#L911-L922) | [`dap_server.dew:2961-2966`](../dewbug/src/dap_server.dew#L2961-L2966), [`dap_features.dew:237-253`](../dewbug/src/dap_features.dew#L237-L253) | **Partial** | Emits only the single main module with string ELF Build-ID as `id` (`dap_features.dew:243`) and full `prog_path` as `name` (`dap_features.dew:249`, vs integer `index + 1` and basename in `adapter.py:920`); ignores `startModule`/`moduleCount`, omits `version`, and does not read Mach-O UUID or PE RSDS identity. |
| `dewdrop/tasks` | [`adapter.py:1156-1176`](../debugger/adapter.py#L1156-L1176), [`wasm_tasks.py:117-125`](../debugger/wasm_tasks.py#L117-L125) | [`dap_server.dew:2971-2974`](../dewbug/src/dap_server.dew#L2971-L2974), [`dap_features.dew:286-360`](../dewbug/src/dap_features.dew#L286-L360) | **Partial** | Reads active native seqlock slots only — omits joined task history ring, `enclosingId`, `input`, `source`, `line`, and real `result` (hardcodes `result: null` at `dap_features.dew:348`); emits numeric `id`/`parentId` instead of strings; does not check `DAP_PHASE_STOPPED`; no Wasm serial-task backend. |
| `dewdrop/selectTask` | [`adapter.py:1178-1220`](../debugger/adapter.py#L1178-L1220) | [`dap_server.dew:2371-2402`](../dewbug/src/dap_server.dew#L2371-L2402), [`dap_features.dew:563-590`](../dewbug/src/dap_features.dew#L563-L590) | **Partial** | Parses numeric `taskId` via `dap_json_parse_u32` (rejects string `taskId` used by `adapter.py:1181`); does not require stopped state or running status; returns a synthetic frame at `entry_pc` with hardcoded `id: 1` (`dap_server.dew:2395`) instead of selecting the task's live OS thread and unwound frame (`threadId`/`frameIndex`). |
| `dewdrop/wasmMemories` | [`adapter.py:1086-1097`](../debugger/adapter.py#L1086-L1097), [`wasmtime.py:124-152`](../debugger/wasmtime.py#L124-L152) | [`protocol.dew:404`](../dewbug/src/protocol.dew#L404) (whitelisted only) | **Missing** | Not dispatched in `dap_server.dew:2937-3015` (returns `"command not implemented"`). |
| `dewdrop/readWasmMemory` | [`adapter.py:1099-1106`](../debugger/adapter.py#L1099-L1106), [`wasmtime.py:154-158`](../debugger/wasmtime.py#L154-L158) | [`protocol.dew:405`](../dewbug/src/protocol.dew#L405) (whitelisted only) | **Missing** | Not dispatched in `dap_server.dew:2937-3015` (returns `"command not implemented"`). |

### 7.2 DAP Events & Capabilities Matrix

#### Events

| DAP Event | Legacy `debugger/` | Self-Hosted `dewbug/` | Status | Concrete Gaps in `dewbug/` |
| --- | --- | --- | --- | --- |
| `initialized` | [`adapter.py:310`](../debugger/adapter.py#L310) | [`dap_server.dew:1906`](../dewbug/src/dap_server.dew#L1906) | **Supported** | Emitted during `initialize` rather than after `launch`/`attach`. |
| `process` | [`adapter.py:583-584`](../debugger/adapter.py#L583-L584) | [`dap_server.dew:1978`](../dewbug/src/dap_server.dew#L1978) | **Partial** | Emitted on `launch` only; omitted on `attach` (`dap_server.dew:1997-2052`). |
| `stopped` | [`adapter.py:1810-1815`](../debugger/adapter.py#L1810-L1815) | [`dap_server.dew:1521`](../dewbug/src/dap_server.dew#L1521), [`1558`](../dewbug/src/dap_server.dew#L1558), [`1615`](../dewbug/src/dap_server.dew#L1615), [`1625`](../dewbug/src/dap_server.dew#L1625), [`1706`](../dewbug/src/dap_server.dew#L1706), [`1761`](../dewbug/src/dap_server.dew#L1761), [`1770`](../dewbug/src/dap_server.dew#L1770), [`1803`](../dewbug/src/dap_server.dew#L1803), [`1812`](../dewbug/src/dap_server.dew#L1812), [`1837`](../dewbug/src/dap_server.dew#L1837), [`1857`](../dewbug/src/dap_server.dew#L1857), [`2269`](../dewbug/src/dap_server.dew#L2269), [`2807`](../dewbug/src/dap_server.dew#L2807), [`2816`](../dewbug/src/dap_server.dew#L2816), [`2879`](../dewbug/src/dap_server.dew#L2879), [`2884`](../dewbug/src/dap_server.dew#L2884) | **Partial** | Hardcodes `threadId: 1`; no `pause` reason; `hitBreakpointIds` omitted when landing on a BP during `next`/`stepIn`/`stepOut` (`dap_server.dew:1853`, `2803`, `2875`). |
| `continued` | [`adapter.py:1242`](../debugger/adapter.py#L1242), [`1398`](../debugger/adapter.py#L1398) | [`dap_server.dew:2699`](../dewbug/src/dap_server.dew#L2699), [`2798`](../dewbug/src/dap_server.dew#L2798), [`2811`](../dewbug/src/dap_server.dew#L2811) | **Partial** | Emitted on `continue` and `next`; omitted on `stepIn` (`dap_server.dew:2714-2743`) and `stepOut` (`dap_server.dew:2840-2898`). |
| `output` | [`adapter.py:444`](../debugger/adapter.py#L444), [`1446`](../debugger/adapter.py#L1446), [`1464-1487`](../debugger/adapter.py#L1464-L1487), [`1622`](../debugger/adapter.py#L1622), [`1757`](../debugger/adapter.py#L1757) | [`dap_features.dew:456-477`](../dewbug/src/dap_features.dew#L456-L477), [`dap_server.dew:1490`](../dewbug/src/dap_server.dew#L1490), [`1992`](../dewbug/src/dap_server.dew#L1992) | **Partial** | `stdout`/`stderr` with base64 `data` + `console` logpoints/warnings work on Linux; `ds_dbg_host_drain_output` is stubbed to `0` on macOS (`macos_mach_host.dew:566`) and Windows (`windows_debug_host.dew:641`). |
| `exited` | [`adapter.py:1840`](../debugger/adapter.py#L1840) | [`dap_server.dew:1549`](../dewbug/src/dap_server.dew#L1549), [`1588`](../dewbug/src/dap_server.dew#L1588), [`1791`](../dewbug/src/dap_server.dew#L1791), [`1825`](../dewbug/src/dap_server.dew#L1825), [`1867`](../dewbug/src/dap_server.dew#L1867), [`2834`](../dewbug/src/dap_server.dew#L2834), [`2894`](../dewbug/src/dap_server.dew#L2894) | **Supported** | Equivalent exit-code reporting across continue and step paths. |
| `terminated` | [`adapter.py:1449`](../debugger/adapter.py#L1449), [`1841`](../debugger/adapter.py#L1841) | [`dap_server.dew:1552`](../dewbug/src/dap_server.dew#L1552), [`1576`](../dewbug/src/dap_server.dew#L1576), [`1590`](../dewbug/src/dap_server.dew#L1590), [`1631`](../dewbug/src/dap_server.dew#L1631), [`1794`](../dewbug/src/dap_server.dew#L1794), [`1828`](../dewbug/src/dap_server.dew#L1828), [`1870`](../dewbug/src/dap_server.dew#L1870), [`2836`](../dewbug/src/dap_server.dew#L2836), [`2896`](../dewbug/src/dap_server.dew#L2896) | **Partial** | Emitted on target exit/crash; omitted on `disconnect` and `terminate` (`dap_server.dew:3002-3012`). |
| `thread` | [`adapter.py:1497`](../debugger/adapter.py#L1497), [`1499`](../debugger/adapter.py#L1499) | — | **Missing** | No multi-thread tracking or `thread(started|exited)` events. |
| `breakpoint` | [`adapter.py:814`](../debugger/adapter.py#L814) | — | **Missing** | No dynamic `breakpoint(changed)` notifications. |

#### Capabilities (`initialize` Response)

| Capability (`adapter.py:235-242` vs `dap_server.dew:1903`) | `debugger/` | `dewbug/` | Gap |
| --- | --- | --- | --- |
| `supportsConfigurationDoneRequest`, `supportsTerminateRequest`, `supportsFunctionBreakpoints`, `supportsConditionalBreakpoints`, `supportsHitConditionalBreakpoints`, `supportsLogPoints`, `supportsEvaluateForHovers`, `supportsModulesRequest`, `supportsLoadedSourcesRequest`, `supportsExceptionInfoRequest` | `true` | `true` | Advertised by both (per-command gaps noted in 7.1). |
| `supportsBreakpointLocationsRequest` | `true` | *(omitted)* | Handler exists at `dap_server.dew:2977`, but capability flag is missing from `dap_server.dew:1903`. |
| `supportsRestartRequest` | `true` | *(omitted)* | Handler missing. |
| `supportsStepInTargetsRequest` | `true` | *(omitted)* | Handler missing. |
| `exceptionBreakpointFilters` (`dewChecked`) | Present (`default: true`) | *(omitted)* | `setExceptionBreakpoints` handler missing. |
| Explicit Section 5 non-goals (`supportsSetVariable`, `supportsWriteMemoryRequest`, `supportsDataBreakpoints`, `supportsRestartFrame`, `supportsStepBack`, `supportsGotoTargetsRequest`) | Omitted (`false`), rejected at `adapter.py:217-218` | Explicit `false` at `dap_server.dew:1903`, rejected at `protocol.dew:376-410` | **Parity** (both enforce read-only non-goals). |

### 7.3 End-to-End Scenarios & Platform Backend Matrix

| Scenario / Backend | Legacy `debugger/` | Self-Hosted `dewbug/` | Status | Evidence & Remaining Gaps |
| --- | --- | --- | --- | --- |
| **Source breakpoints & multi-file stepping** | Full (line + column, `sourceMap`, runtime-skip) | Multi-file line BPs, hit/cond/logpoints, `next`/`stepOut`/`stepIn` (`scripts/check_dewbug.py` Sessions 1, 4, 5, 6, 15) | **Partial** | Missing `sourceMap`, column BPs, runtime frame skipping, `granularity`, and `line == 0` under 0-based coordinates. |
| **Locals & checked runtime inspection** | Scalars (`F16`/`F32`/`F64`), SIMD, `Array`/`Ref`, structs/enums/tuples, `CodePage`/`CodeLease`, arena/roots, multi-thread `context(tid, cfa)` | DWARF scalars, `DW_OP_piece`, constants, `<unavailable>`, `Array`/`Ref<Array>` paging, scalar `Ref<T>`, top-level scratch/arena slots, `DEWTYP01` struct/enum/tuple expansion (`scripts/check_dewbug.py` Sessions 1, 2, 8, 11; `self_test.dew:248-341`) | **Partial** | Missing float/Unit/SIMD formatting, kind 7/8 `CodePage`/`CodeLease` & root storage, `Ref<Aggregate>`, indirect arena/array/ref struct fields, `Array<Aggregate>`/`Array<Array<T>>` elements, `Arguments` scope, and wiring `ll_rt_context` (`runtime.dew:386`) into `dap_server.dew:923`. |
| **2+ stack frames & release inlines** | Full multi-thread unwind + inlines (`adapter.py:959-987`) | Up to 32 native frames (`.debug_frame` + leaf fallback) + 64 nested `DW_TAG_inlined_subroutine` (`scripts/check_dewbug.py` Sessions 1, 7, 8) | **Partial** | Single thread; 32-frame cap; inline frames alias physical frame index; no `presentationHint: "subtle"` for runtime frames. |
| **Evaluate / watch / hover** | `debugger/evaluate.py:1-319` (ints, `F32`/`F64`, `.field`/`.0`, `[idx]`, expandable results, `:breakpoints`, 500 ms deadline) | `dewbug/src/in_tape_reter.dew:1-787` (ints/Bool, short-circuit `&&`/`||`, casts, 512 ops cap; `self_test.dew:63-137`) | **Partial** | Missing `.field`/tuple access, `[index]` array indexing (`in_tape_reter.dew:354-356`), `F32`/`F64`, aggregate binding in `dap_bind_vars_at_pc`, expandable results, `:breakpoints`. |
| **Dew Tasks view (`spawn`/`join`)** | Active + joined history ring, `source`/`line`/`input`/`result`, live frame selection, `stepInTargets` + task `stepIn`/`stepOut`, Wasm serial tasks | Active seqlock snapshot (`dewdrop/tasks`) + entry-PC lookup (`dewdrop/selectTask`) (`scripts/check_dewbug.py` Session 9) | **Partial** | Missing history ring, `result`/`input`/`enclosingId`/`source`/`line`, string `taskId`, live OS thread/frame selection, `stepInTargets`, task-spawn `stepIn(targetId)`, task-root `stepOut`, and Wasm serial tasks. |
| **Attach / detach** | Build-ID/UUID check before & after attach, `terminateDebuggee`, macOS `SIGCONT` repair, Windows PE slide | Linux `PTRACE_ATTACH`, BP disarm, `PTRACE_DETACH` (`scripts/check_dewbug.py` Session 10) | **Partial** | Missing build-identity verification, `process` event, `terminateDebuggee`, non-Linux attach exe discovery, Windows PE slide, macOS detach repair. |
| **Linux x86-64 host** | Verified via LLDB 23.1.3 | `ptrace_host.dew` + `linux_ptrace.S` | **Verified live** | 15-session DAP suite + live ptrace + `BUILD-04` pass in `scripts/check_dewbug.py`. Single-threaded ptrace; `args`/`cwd`/`env`/`stdin` not yet forwarded. |
| **Linux AArch64 host** | Verified in CI (`check_risc_debug.py --native`) | `ptrace_host.dew` + `linux_ptrace.S` + `ptrace.dew` | **Cross-linked / undecided live** | Cross-compiles, links static ELF, and passes freestanding audit (`scripts/check_dewbug.py:721-738, 868-880`); live ARM64 execution not yet run in CI. |
| **Linux RISC-V 64 host** | Supported via `check_risc_debug.py` (LLDB) | `linux_ptrace.S:16-18, 179, 267` (raw syscalls only) | **Missing** | `ptrace_host.dew` and `ptrace.dew` have `#feature` guards only for `x86_64` and `aarch64`; no RV64 register map, `ebreak` BP patching, or `ll_arch_*` constants (`ptrace.dew:238-260` falls back to x86-64). |
| **macOS ARM64 & x86-64 host** | Verified in CI (`check_macho_debug.py`, `check_native_detach.py`) | `macos_mach_host.dew` + Mach-O decoders in `formats.dew` | **Partial / undecided live** | Cross-compiles `.obj` bundles (`check_dewbug.py:969-985`), but `ds_dbg_host_step` returns `-1` (`macos_mach_host.dew:223-226`, blocking `next`/`stepIn`/BP-step-over), `ds_dbg_host_drain_output` returns `0` (`macos_mach_host.dew:566`), no Mach-O symbol/UUID/fingerprint wiring in `dap_server.dew:727-736` & `dap_features.dew:243, 840`, and no `.dSYM` auto-discovery. |
| **Windows x86-64 & ARM64 host** | Verified in CI (`check_windows_debug.py`, pinned `lldb-server.exe`) | `windows_debug_host.dew` + `windows_debug_abi.S` + `pdb.dew` | **Partial / undecided live** | Cross-links zero-CRT PE32+ `.exe` (`check_dewbug.py:883-967`) and `pdb.dew` decodes MSF/GUID/summary (`main.dew:220-245`), but `dap_server.dew:713-750` only loads DWARF sections (does not wire PDB lines/procs/locals or `.dewcol`), `ds_dbg_host_drain_output` returns `0` (`windows_debug_host.dew:641`), and `dap_build_modules`/symbol lookup are ELF-only. |
| **Wasmtime (`wasm32-wasi` live debugging)** | `debugger/wasmtime.py` + `debugger/wasm_tasks.py` (LLDB on pinned Wasmtime 51.0.1) | `dewbug/src/wasm_api.dew:1-226` (offline Wasm-JS decoder/evaluator exports only) | **Missing** | `dewbug/` has no live Wasmtime guest debugger, multi-memory inspector, or serial-task tracker. VS Code already rejects `.wasm` debugging (`editors/vscode/extension.js:551-553`). |
| **Stock LLDB CLI commands** | `debugger/lldb_commands.py:1-86` (`dew eval\|values\|tasks\|wasm\|memories\|failure`) | — | **Missing (legacy-only)** | Only relevant while LLDB debugging is supported; retired with `debugger/`. |

### 7.4 Repository Coupling Inventory

Before `debugger/` can be deleted, every reference outside `debugger/` must be isolated, migrated,
or retired alongside its test suite:

- **VS Code extension & smoke test:**
  - [`editors/vscode/extension.js:605-621`](../editors/vscode/extension.js#L605-L621) already launches `dewbug` directly (no longer invokes `debugger.adapter`), and [`extension.js:551-553`](../editors/vscode/extension.js#L551-L553) already rejects `.wasm` debugging.
  - [`editors/vscode/extension.js:256-315`](../editors/vscode/extension.js#L256-L315) still invokes `scripts/build_debug.py` via `python3` when `--debug-runtime=inspect` or non-Linux checkout staging is needed.
  - [`editors/vscode/test/smoke.js:115`](../editors/vscode/test/smoke.js#L115) (`data[1] + first`), [`136-138`](../editors/vscode/test/smoke.js#L136-L138) (`stepInTargets` + `stepIn(targetId)`), [`168`](../editors/vscode/test/smoke.js#L168) (`sourceMap`), and [`213`](../editors/vscode/test/smoke.js#L213) (`from debugger.macos_process import process_state`) still rely on capabilities or helpers from `debugger/`.
- **Test & verification harnesses:**
  - `scripts/check_dewbug.py:1073` imports `debugger.evaluate` for a Wave 3D regression check (`t.0.1` + >32-bit unsuffixed literals).
  - `scripts/check_runtime_lldb.py:11` imports `debugger.inspection.integer_argument` (invoked by `scripts/check_native_runtime.py:21, 148, 204`).
  - `scripts/benchmark_debug_p9.py:266, 385` launches `python -m debugger.adapter` for P9 debug latency/RSS benchmarks.
  - `scripts/check_dew_debugger.py`, `scripts/check_p9_reliability.py`, `scripts/check_optimized_debug.py`, `scripts/check_debug_bundle.py`, `scripts/check_wasm_debug.py`, `scripts/check_macho_debug.py`, `scripts/check_windows_debug.py`, `scripts/check_risc_debug.py`, `scripts/check_native_detach.py`, `scripts/check_vscode_debugger.py`, and `scripts/check_clean_install_debug.py` invoke `python -m debugger.adapter` or import `debugger.*`.
- **Release packaging & CI workflows:**
  - `scripts/package_release.py:283-288` (`--with-debug-tools` / `--windows-debug-server` bundles `debugger/` and `debugger/llvm/lldb-server.exe`).
  - `scripts/build_windows_debug_server.sh:45` applies `debugger/llvm/windows-detach.patch`.
  - `.github/workflows/self-host.yml:85-86, 553-576, 603, 752-824` runs `python -m debugger.adapter --check-engine`, the platform LLDB suites, and `check_vscode_debugger.py`.

---

## 8. Legacy Python Debugger Cutover Checklist

Follow these ordered phases across **PR-A3**, **PR-A4**, and **PR-A5** to retire `debugger/`
without regressing native debugging quality or CI coverage.

### Phase 1 — Interface Isolation & Core Parity Closure (PR-A3)

- [ ] **Decouple `scripts/check_dewbug.py` from `debugger/`:** Remove the `from debugger.evaluate` import at `scripts/check_dewbug.py:1073` by verifying the `t.0.1` and >32-bit literal cases directly through `dewbug` (`in_tape_reter` / `dewbug/tests/self_test.dew`).
- [ ] **Close DAP protocol & metadata gaps in `dewbug/src/dap_server.dew` and `dewbug/src/dap_features.dew`:**
  - [ ] Advertise `supportsBreakpointLocationsRequest: true`, `supportsRestartRequest: true`, `supportsStepInTargetsRequest: true`, and `exceptionBreakpointFilters: [{"filter":"dewChecked",...}]` in `dap_cmd_initialize` (`dap_server.dew:1903`).
  - [ ] Implement `setExceptionBreakpoints` (`dewChecked` toggle), `restart`, and `dewdrop/breakpointInstances`.
  - [ ] Fix `setBreakpoints` 0-based `line == 0` handling (`dap_features.dew:882`), add `sourceMap` prefix remapping across `launch`/`attach`/`setBreakpoints`/`breakpointLocations`/`stackTrace`/`loadedSources`, add `sourceReference` support to `source`/`setBreakpoints`/`loadedSources`, and enforce `allowModifiedSources` on `source` reads.
  - [ ] Forward `args`, `cwd`, `env`, and `stdin` from `launch` through `ds_dbg_host_launch`; resolve `stopOnEntry` to user entry (`dw_run`/`dw_main`); respect `terminateDebuggee` and emit `terminated` on `disconnect`; emit `process` on `attach` and `continued` on `stepIn`/`stepOut`.
  - [ ] Map all 71 runtime trap codes from `runtime/checked/messages.txt` in `dap_trap_message`, align `exceptionId` to `dew.checked.<code>` (plus `native.<sig>`), and validate stopped-on-exception state in `exceptionInfo`.
  - [ ] Add `Arguments` + `Locals` scopes in `dap_cmd_scopes`, float (`F16`/`F32`/`F64`) / `Unit` / SIMD / `CodePage`/`CodeLease` / `Ref<Aggregate>` / nested-array-in-struct formatting in `variables`, and wire `ll_rt_context(tid, cfa)` into `dap_eval_checked_ref_var` (`dap_server.dew:923`).
- [ ] **Close `in_tape_reter` & task parity gaps needed by VS Code (`editors/vscode/test/smoke.js`):**
  - [ ] Wire `.field` / `.0` tuple access and `[index]` checked-array indexing callbacks into `dewbug/src/in_tape_reter.dew` (removing the error-14 stub at line 354) and bind checked-handle locals in `dap_bind_vars_at_pc` so `data[1] + first` evaluates cleanly; add `F32`/`F64` expression support.
  - [ ] Align `dewdrop/tasks` and `dewdrop/selectTask` schema (accept string `taskId`, include joined history ring + `input`/`result`/`enclosingId`/`source`/`line`, select real live frame) and implement `stepInTargets` + spawned-task `stepIn(targetId)` + task-root `stepOut`.
- [ ] **Async `pause` & multi-thread support:** Replace synchronous blocking `ll_proc_wait` in `ll_dap_serve_stdio` with multiplexed stdin/wait polling so `pause` interrupts running targets and `threads` enumerates live worker threads with `thread` events.
- [ ] **Gate (PR-A3):** `just check-dewbug` passes all expanded sessions (including `data[1] + first`, `sourceMap`, `stepInTargets`, `restart`, `setExceptionBreakpoints`, and `pause`).

### Phase 2 — Cross-Platform Parity, Test/Fixture & VS Code Cutover (PR-A4)

- [ ] **Platform host parity (`dewbug/native/` + `dewbug/src/dap_server.dew`):**
  - [ ] **Linux AArch64:** Run `just check-dewbug` live on an ARM64 Linux host/runner (moving status from undecided to verified live).
  - [ ] **Linux RISC-V 64 (if retained in scope):** Implement RV64 register mapping, `ebreak` BP patching, and `ll_arch_*` guards in `dewbug/native/ptrace_host.dew` and `dewbug/src/ptrace.dew` (matching `linux_ptrace.S`).
  - [ ] **macOS (ARM64 & x86-64):** Implement Mach exception-port single-step (`ds_dbg_host_step`), child stdout/stderr capture (`ds_dbg_host_drain_output`), Mach-O symbol/UUID/`.debug_dew_sources` loading in `dap_server.dew`, automatic `.dSYM` discovery, and attach build-UUID verification; qualify live on macOS runner.
  - [ ] **Windows (x86-64 & ARM64):** Wire full CodeView/PDB line, procedure, local, and `.dewcol` decoding (`dewbug/src/pdb.dew`, `formats.dew:ll_decode_dew_columns`) into `dap_server.dew`, implement `ds_dbg_host_drain_output` and PE RSDS attach identity + load-address slide; qualify live on Windows runner.
- [ ] **Explicitly decide Wasmtime live-debugging scope:** Either implement a `dewbug` Wasmtime guest backend (`dewdrop/wasmMemories`, `dewdrop/readWasmMemory`, serial tasks) OR formally document native-only debugging scope (matching `editors/vscode/extension.js:551-553`) and retire `scripts/check_wasm_debug.py` + `WASM-04..10` live LLDB gates.
- [ ] **Cut over test suites & CI gates from `debugger.adapter` to `build/dewbug`:**
  - [ ] Port or replace `scripts/check_dew_debugger.py`, `scripts/check_optimized_debug.py`, `scripts/check_debug_bundle.py`, `scripts/check_p9_reliability.py`, `scripts/check_macho_debug.py`, `scripts/check_windows_debug.py`, `scripts/check_risc_debug.py`, `scripts/check_native_detach.py`, `scripts/check_runtime_lldb.py` (called from `scripts/check_native_runtime.py`), and `scripts/benchmark_debug_p9.py` to drive `build/dewbug` directly (zero `debugger.*` imports).
  - [ ] Update `scripts/package_release.py` (`--with-debug-tools`) and `scripts/check_clean_install_debug.py` to ship and verify `dewbug` instead of `debugger/` and `lldb-server.exe`.
- [ ] **Finish VS Code extension & smoke test cutover:**
  - [ ] Replace `scripts/build_debug.py` invocation in `editors/vscode/extension.js:256-315` with native `dew build --opt=debug --debug-info=full --debug-runtime=inspect` so VS Code debugging requires zero Python on all platforms.
  - [ ] Remove the `debugger.macos_process` diagnostic import in `editors/vscode/test/smoke.js:213` and verify `scripts/check_vscode_debugger.py` passes end-to-end against `build/dewbug` on Linux, macOS, and Windows.
- [ ] **Gate (PR-A4):** `.github/workflows/self-host.yml` (alongside `.github/workflows/release.yml`, which already uses `check_dewbug.py`) runs exclusively against `dewbug` with zero invocations of `python -m debugger.adapter`.

### Phase 3 — Final `debugger/` Deletion & Cleanup (PR-A5)

- [ ] **Confirm zero remaining code/CI references:** Verify `grep -rnE "debugger[/.]" scripts/ editors/ .github/ justfile` returns no live code, test, packaging, or CI dependencies.
- [ ] **Delete legacy directory & Windows LLDB server scripts:** Remove `debugger/` (including `debugger/llvm/windows-detach.patch`) and `scripts/build_windows_debug_server.sh`, and prune any `scripts/dew_debug_*.py` modules made dead by the removal.
- [ ] **Update documentation:** Update `README.md`, `AGENTS.md`, `docs/dewbug.md`, `docs/dew-debugger.md`, `docs/debugging-maintenance.md`, and `docs/debugging-manifest.md` to remove legacy Python/LLDB references and record `dewbug` as the sole debugger.
- [ ] **Gate (PR-A5):** `just pre-pr`, `just check-dewbug`, `just check-self-host-native-rebuild`, and CI matrix green after removal.
