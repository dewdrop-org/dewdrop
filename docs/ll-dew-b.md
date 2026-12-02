# `ll-dew-b`: 100% Self-Hosted Dew-Native Debugger Specification

`ll-dew-b` is Dewdrop's **100% self-hosted**, Dew-native debugger implementation. It is written
entirely in Dew, compiled exclusively by Dewdrop (`build/dewdrop-dew`), and uses **zero outside
libraries and zero outside compilers**.

Normal editing and qualified debugging under `ll-dew-b` require no Python, no C/C++ toolchain, and
no third-party libraries at runtime. The existing Python adapter (`debugger/`) remains frozen solely
as an executable differential parity oracle until full cutover.

---

## 1. Design contract

`ll-dew-b` preserves all completed compiler, runtime, and binary contracts established through
Phase 9 without redesigning wire or object formats during the port:

1. **100% self-hosted Dew, zero outside libraries or compilers:** Every `ll-dew-b` component is
   written in Dew (ordinary checked Dew for portable core modules and `freestanding;` Dew + OS
   syscall adapters for native process control) and compiled directly by `build/dewdrop-dew` to
   static zero-libc native executables (`x86_64`, `aarch64`) and WebAssembly (`wasm32-wasi` /
   `wasm32-unknown`).
2. **Direct-to-SSA tape, never an AST:** Expression parsing and analysis in `ll-dew-b` lower
   directly to a bounded instruction tape (`ll-dew-b/src/in_tape_reter.dew`, the **`in_tape_reter`**
   subsystem) with explicit conditional jump patching for short-circuit `&&` and `||`, matching
   Dewdrop's compiler architecture.
3. **Preserved binary contracts:** `ll-dew-b` consumes the existing `DEWDBG02` compiler model,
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

## 2. System architecture and package layout (`ll-dew-b/`)

`ll-dew-b` separates portable Dew debugger semantics from OS process-control syscalls, with every
layer written in Dew and compiled by Dewdrop:

| Module | Path | Responsibilities |
| --- | --- | --- |
| **`in_tape_reter` (expression tape engine)** | `ll-dew-b/src/in_tape_reter.dew` | Direct-to-tape Pratt parser and stack interpreter (`in_tape_reter`); exact `U8`/`I32`/`U32`/`I64`/`U64`/`Bool`/`Unit` Dew arithmetic, explicit casts, field/index lookup, short-circuit jumps, strict P9 caps (4,096 chars, 256 tokens, depth 32, 512 ops), zero target calls. |
| **Binary & metadata decoders** | `ll-dew-b/src/formats.dew` | 64-bit FNV-1a hashing; `DEWSRC01`, `DEWCOL01`, `DEWTYP01`, `DEWDBG02`, bounds-checked ELF64 section / `.note.gnu.build-id` / `.symtab` decoders, Mach-O 64-bit `LC_SEGMENT_64` + `LC_UUID` decoders (for macOS `.dSYM`), PE32+ COFF section & CodeView `RSDS` PDB GUID+age extractors, and unified multi-format `ll_bin_find_debug_section`. |
| **Windows PDB & CodeView C13 decoder** | `ll-dew-b/src/pdb.dew` | Pure-Dew Microsoft MSF 7.00 SuperBlock & Stream Directory reader, Stream 1 PDB Info GUID+age extractor (verified byte-for-byte against PE32+ `RSDS`), DBI Stream 3 module stream scanner, and CodeView `S_GPROC32`/`S_LPROC32` + `DEBUG_S_LINES` C13 decoder. |
| **DWARF 5 decoder & unwinder** | `ll-dew-b/src/dwarf.dew` | Zero-scratch LEB128 decoders; DWARF 5 `.debug_line` (`pc <-> file:line:col`), `.debug_abbrev` + `.debug_info` (subprograms, variables, lexical scopes, `DW_TAG_inlined_subroutine`, types), `.debug_rnglists`, `.debug_loclists` + location evaluator (`DW_OP_reg*`, `DW_OP_breg*`, `DW_OP_fbreg`, `DW_OP_implicit_value`, `DW_OP_constu`/`DW_OP_stack_value`, composite `DW_OP_piece`), and `.debug_frame` CIE/FDE CFA/saved-register unwinding. |
| **Checked-runtime inspector** | `ll-dew-b/src/runtime.dew` | `dd_debug_runtime_descriptor` (`DEWRT01\0` v1 ABI 2) validation, activation context resolution (`context(tid, cfa)`), generational scratch/arena slot & handle validation, batched checked-array page reads (`MAX_PAGE = 256`), seqlock-protected logical task snapshots, cycle depth limits (`MAX_DEPTH = 32`), and per-request read budgets. |
| **DAP framing & session core** | `ll-dew-b/src/protocol.dew` | Bounded ASCII/UTF-8 `Content-Length` framing (`MAX_PACKET = 1 MiB` rejected before reading payload, `MAX_HEADER = 8 KiB`, `MAX_FIELDS = 32`), `stdlib/json.dew` envelope validation, monotonic stop-epoch opaque handles (`MAX_HANDLES = 8,192`), `hit_filter` (`N`, `>=N`, `%N`), 0/1-based coordinate conversion, and DAP session state machine enforcing Section 18.3 non-goals. |
| **Native OS host adapters (`--debugger-host`)** | `ll-dew-b/src/ptrace.dew`, `ll-dew-b/native/{ptrace_host.dew,linux_ptrace.S,macos_mach_host.dew,windows_debug_host.dew,windows_debug_abi.S,kernel32_debug.def}` | Opt-in freestanding Dew process-control adapters with zero byte impact on default builds: **Linux** (`fork`/`PTRACE_TRACEME`/`pipe2`/`dup3`/`execve`/`wait4`/`ptrace`/`process_vm_readv` across x86-64, AArch64, RISC-V 64), **macOS** (`libSystem` `posix_spawn` + Mach `task_for_pid`/`mach_vm_*`/`thread_get_state` for ARM64 & x86-64), and **Windows** (`KERNEL32.dll` `CreateProcessW`/`WaitForDebugEvent`/`ReadProcessMemory`/`GetThreadContext` + arch-specific single-step for x86-64 & ARM64). |
| **Stdio DAP server & VS Code integration** | `ll-dew-b/src/dap_server.dew`, `ll-dew-b/src/dap_features.dew`, `scripts/build_ll_dew_b.py`, `editors/vscode/` | 100% self-hosted stdio DAP server (`just ll-dew-b` -> `build/ll-dew-b`, zero libc/CRT) with conditional/hit-count/logpoint/function breakpoints, `breakpointLocations`, `source`, real `next`/`stepOut`/`stepIn`, nested `DW_TAG_inlined_subroutine` stack frames, checked-fault `dd_debug_checked_fault` + frameless leaf unwind + `exceptionInfo`, captured child stdout/stderr DAP `output` events, `.debug_dew_sources` FNV-1a verification, split companion symbol verification (`arguments.symbols`), `.debug_dew_types` (`DEWTYP01`) struct/enum/array/ref inspection & expansion, `dewdrop/tasks` + `dewdrop/selectTask`, `loadedSources`, `modules`, `attach`/`detach`, `in_tape_reter` live evaluation, and `"debuggerBackend": "ll-dew-b"` support in VS Code. |
| **Frozen reference oracle** | `debugger/` | Existing Python adapter kept frozen for differential parity verification until `ll-dew-b` passes all P0–P9 gates. |

---

## 3. Porting inventory and order

`ll-dew-b` replaces the Python debugger in tested vertical units following Section 12 and Section 13
of `dewdrop-vscode-migration-plan.pdf`:

1. **Read-only evaluator (`debugger/evaluate.py` -> `ll-dew-b` evaluator):**
   Replace Python AST tuples with a bounded instruction tape, explicit conditional jumps for
   short-circuit `&&` / `||`, and tagged `ValueId` records (no closures). Preserve exact `U64`/`I64`
   arithmetic, overflow/division rules, `F32`/`F64` semantics, scalar conversions, operation count
   limits, and the 500 ms evaluation deadline.
2. **Type, source, and image decoders (`scripts/dew_debug_types.py`, `scripts/native_image.py` -> `ll-dew-b` decoders):**
   Decode `DEWTYP01` layouts, `DEWSRC01` source fingerprints, and bounded ELF/Mach-O/PE metadata
   tables with strict bounds and cap validation before allocation.
3. **Checked-runtime and task reader (`scripts/dew_debug_runtime.py`, `debugger/inspection.py` -> `ll-dew-b` inspector):**
   Decode the versioned runtime descriptor, generational handles, scratch slots, arrays, variants,
   roots, and logical tasks via resumable bounded memory requests (`NeedMemory`) and coalesced
   array-page reads cached only within the active stop epoch.
4. **Native engine bridge (`ll-dew-b` engine helper):**
   Implement the minimal SB API RPC helper covering handshake, image/symbol pairing, attach
   identity, execution control, breakpoint management (including replacing Python Windows column
   resolvers with public SB operations), stopped-state reads, and cleanup. Keep the pinned Windows
   `23.1.3-dew-windows-control` server pairing until a replacement passes native Windows gates.
5. **Session policy (`debugger/adapter.py` -> `ll-dew-b` session core):**
   Port in tested increments: session identity and handles -> initialize/configuration ->
   `sourceMap` and source fingerprints -> stack/inline frames and scopes -> variables and
   evaluation -> source/function/generic breakpoints -> conditions/hit counts/logpoints ->
   statement and line stepping -> checked failure stops -> logical tasks and task stepping ->
   restart/disconnect/cleanup.
6. **Python-free build & link tooling (`scripts/build_debug.py` and link helpers):**
   Replace automatic debug build invocation of Python so the extension builds, links, verifies
   identities, and launches `ll-dew-b` without Python installed.

---

## 4. Capabilities carried forward from Phase 8

Before cutover, `ll-dew-b` must preserve every verified Phase 8 capability:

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

`scripts/check_ll_dew_b.py` (wired into `.github/workflows/self-host.yml` and `just check-ll-dew-b`)
verifies the self-hosted `ll-dew-b` build end to end:

- **Live execution verified on Linux x86-64 & Wasmtime:**
  - Native self-test (`exit=42`, static zero-libc ELF) and CLI startup check (`exit=0`)
  - Wasm32-WASI self-test under Wasmtime (`exit=42`)
  - Live DWARF 5 inspection of real debug + release-optimized Dew ELFs AND live Windows
    PE32+/PDB (MSF 7.00 / Stream 1 GUID+age / `.dewdbg` / CodeView C13) inspection (`exit=42`)
  - Live zero-LLDB `ptrace` debugging of real Dew binaries (`exit=42`)
  - 12-session live stdio DAP suite covering multi-file breakpoints, checked runtime values,
    disassembly/memory, conditional/hit-count/logpoint/function BPs, `next`/`stepOut`/`stepIn`,
    checked-fault `exceptionInfo` + captured child stderr, nested release inlines + `DW_OP_piece`,
    `dewdrop/tasks` + `dewdrop/selectTask`, live `attach`/`detach`, `DEWTYP01` struct/enum
    expansion + `breakpointLocations` + `source`, and split companion `.debug` symbols + Build-ID
    mismatch rejection
  - Release `BUILD-04` code identity + `llvm-dwarfdump --verify` on `ll-dew-b` itself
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
- `scripts/check_wasm_debug.py` (pinned Wasmtime 39.0.0 core WASI suite)
- `scripts/check_vscode_debugger.py` (isolated VS Code integration smoke suite)
- `just check-self-host-native-rebuild` (byte-identical native and Wasmtime fixed-point rebuild)
