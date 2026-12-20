# Dewdrop Debugging Architecture & Internals (`dewbug`)

This document is the normative engineering reference for **`dewbug`** (`dewbug/`), Dewdrop's **100% self-hosted**, zero-libc Dew-native debugger, along with the compiler debug model, binary metadata formats, checked-runtime inspection ABI, DAP capability matrix, platform host status, resource limits, and maintenance policy.

For user setup, VS Code configuration, and step-by-step walkthroughs, see the [Debugging Guide](debugging-guide.md).

---

## 1. Design Contract

1. **100% self-hosted Dew, zero outside libraries or compilers:** Every `dewbug` component is written in Dew (checked Dew for portable core modules and `freestanding;` Dew + minimal OS syscall assembly for native process control) and compiled directly by `build/dewdrop-dew` to static zero-libc native executables and WebAssembly (`dewbug.wasm`).
2. **Direct-to-tape expression engine, never an AST:** `dewbug/src/in_tape_reter.dew` lowers watch, condition, and logpoint expressions directly to a bounded instruction tape with explicit jump patching for short-circuit `&&` and `||`, matching Dewdrop's AST-free compiler philosophy.
3. **Read-only target inspection:** Target memory is strictly read-only. Watches, conditional breakpoints, and logpoints never invoke target functions or mutate target state.
4. **Monotonic stop-epoch handle invalidation:** Every stop increments a monotonic stop epoch. Frame, variable, exception, and step-target handles expire before execution resumes; late or stale handles are rejected cleanly.
5. **Truthful unavailability (`wrong values are correctness bugs`):** Optimized-out, clobbered, stale, or mid-update values report explicit `<unavailable: ...>` or diagnostic states rather than fabricated data.
6. **Verified symbol and source identity:** Split companions (`.debug`, `.dSYM`, `.pdb`) must match the executable's build identity (ELF `.note.gnu.build-id`, Mach-O `LC_UUID`, PE/PDB CodeView `RSDS` GUID+age). Local sources are verified against 64-bit FNV-1a content fingerprints (`.debug_dew_sources` / `DEWSRC01`) unless `allowModifiedSources` is enabled.
7. **Release code identity (`BUILD-04`):** `--opt=release --debug-info=line|full --debug-runtime=off` must emit byte-identical non-debug sections (`.text`, `.rodata`, `.data`) compared to `--debug-info=none`.

---

## 2. `dewbug/` Module Architecture

`dewbug` isolates portable debugger semantics from OS process-control syscalls behind a single internal target-backend contract (`dewbug/src/target_backend.dew`, enforced by static AST/source checks in `scripts/check_dewbug.py`):

| Component | Path(s) | Responsibilities |
| --- | --- | --- |
| **`in_tape_reter` + shared semantics** | `dewbug/src/in_tape_reter.dew`, `self_host/00_schema/eval_semantics.dew` | Direct-to-tape Pratt parser & stack interpreter (`Unit`/`Bool`/`U8`/`I8`/`I16`/`U16`/`I32`/`U32`/`I64`/`U64`/`F16`/`F32`/`F64`, casts, `.field`/`.0.1`, checked `[index]`, short-circuit `&&`/`||`, P9 caps, zero target calls); scalar evaluation semantics are shared with `--prove` via `eval_semantics.dew`. |
| **Binary & metadata decoders** | `dewbug/src/formats.dew` | 64-bit FNV-1a; `DEWSRC01`, `DEWCOL01`, `DEWTYP01`, `DEWDBG02`; bounds-checked ELF64 sections/build-ID/`.symtab`, Mach-O 64-bit `LC_SEGMENT_64`/`LC_UUID`, PE32+ COFF/`RSDS` GUID+age; unified `ll_bin_find_debug_section`. |
| **Windows PDB / CodeView** | `dewbug/src/pdb.dew` | Pure-Dew Microsoft MSF 7.00 SuperBlock & Stream Directory reader, Stream 1 GUID+age verifier, DBI Stream 3 scanner, CodeView `S_GPROC32`/`S_LPROC32` + `DEBUG_S_LINES` C13 decoder. |
| **DWARF 5 decoder & unwinder** | `dewbug/src/dwarf.dew` | Zero-scratch LEB128; `.debug_line` (DWARF 4 & 5, 32/64-bit), `.debug_abbrev` + `.debug_info` (subprograms with nested `DW_TAG_subprogram` save/restore, bindings, scopes, `DW_TAG_inlined_subroutine`, types), `.debug_rnglists`, `.debug_loclists` (`DW_OP_reg*`, `DW_OP_breg*`, `DW_OP_fbreg`, `DW_OP_implicit_value`, `DW_OP_constu`/`DW_OP_stack_value`, `DW_OP_piece`), `.debug_frame` CIE/FDE CFA unwinding. |
| **Checked-runtime inspector** | `dewbug/src/runtime.dew` | `dd_debug_descriptor_v1` (`DEWRT001` v1 + CRC-32 layout fingerprint) validation, activation context resolution (`context(tid, cfa)`), generational scratch/arena slot & handle validation, batched checked-array pages (`MAX_PAGE = 256`), seqlock task snapshots & 128-entry joined history ring, cycle limits (`MAX_DEPTH = 32`). |
| **DAP framing & session core** | `dewbug/src/protocol.dew`, `dewbug/src/dap_server.dew`, `dewbug/src/dap_features.dew` | Bounded `Content-Length` framing (`MAX_PACKET = 1 MiB` rejected before reading payload), `stdlib/json.dew` envelope validation, stop-epoch handles (`MAX_HANDLES = 8,192`, invalidated automatically on wait error or inferior exit), `hit_filter` (`N`, `>=N`, `%N`), 0/1-based coordinates, all 71 runtime trap messages, stdio DAP server. |
| **Target-backend boundary** | `dewbug/src/target_backend.dew`, `dewbug/src/ptrace.dew` | Narrow `tb_*` interface isolating `dap_server.dew`/`dap_features.dew` from OS/arch branching; switches cleanly between live host (`-Ddebugger_host=true`) and pure in-memory mock (`-Ddebugger_host!=true`, used by native & Wasm self-tests). |
| **Native OS host adapters** | `dewbug/native/{ptrace_host.dew,linux_ptrace.S,macos_mach_host.dew,windows_debug_host.dew,windows_debug_abi.S,kernel32_debug.def}` | Opt-in freestanding process-control adapters linked only with `--debugger-host` (zero byte impact on default builds): Linux (`fork`/`ptrace`/`wait4`/`process_vm_readv` with aliasing-safe `SYS_dup3` stdio redirection), macOS (`libSystem` `posix_spawn` + Mach `task_for_pid`/`mach_vm_*` restoring exact per-page protections/`thread_get_state`), Windows (`KERNEL32.dll` `CreateProcessW`/`WaitForDebugEvent`/`ReadProcessMemory`/`GetThreadContext`). |
| **Offline Wasm API** | `dewbug/src/wasm_api.dew` | `wasm32-js` / `wasm32-wasi` exports (`dewbug.wasm` / `dewbug.mjs`) exposing `in_tape_reter`, DAP frame parsing, `DEWDBG02`/`DEWSRC01`/`PDB` decoders, and DWARF 4/5 Wasm line decoding. |

---

## 3. Compiler Source Model, `OP_DEBUG`, and Parallel Debug Side-Table

The self-hosted compiler (`self_host/`) emits debug metadata during parsing via **`OP_DEBUG` (opcode 16)** without introducing an AST, and then extracts those records into a **parallel debug side-table** (`self_host/00_schema/debug_tape.dew`) keyed by SSA row ID during post-frontend normalization (`normalize_tape_with_debug` in `self_host/00_schema/tape_normalize.dew`):

- Source files are indexed once per file (CRLF counts as one newline; UTF-8 byte offsets map to UTF-16 columns) within the sliding source windows (`runtime/driver/scanner.dew`), storing a 64-bit FNV-1a content fingerprint per file.
- After normalization, **zero** `OP_DEBUG` rows remain in the SSA tape (`VERIFY_STAGE_NO_DEBUG` in `self_host/00_schema/verify_ir.dew`), so mid-end and backend passes never branch on inline debug rows. Any pass that inserts, deletes, or reorders tape rows updates the parallel side-table via `debug_side_remap` so `--opt=release --debug-info=full` emits byte-identical `.text` to `--opt=release` (`BUILD-04`).
- Frontend `OP_DEBUG` fields after the opcode are `(kind, src_start, src_end, key, payload, enclosing_scope)` (stored in the side-table as 7-word records `[anchor_row, kind, start, stop, binding_or_mod, value_or_type, scope_id]`):

| Kind | Record | Key | Payload |
| ---: | --- | --- | --- |
| 0 | Function range | — | — |
| 1 | Lexical scope | — | — |
| 2 | Statement | — | — |
| 3 | Parameter initialization | Parser binding link | SSA value link |
| 4 | Local initialization | Parser binding link | SSA value link |
| 5 | Assignment | Parser binding link | SSA value link |
| 6 | Merge | Parser binding link | SSA value link |
| 7 | Lifetime end | Parser binding link | — |
| 8 | Declared binding type | Parser binding link | Type ID |
| 9 | Call | Callee routine ID | — |
| 10 | Return | — | SSA value link (if present) |
| 11 | Spawn | Callee routine ID | — |
| 12 | Join | Task binding link | Task value link |

---

## 4. Binary Metadata Formats & Checked-Runtime ABI

Never silently alter a wire format or runtime layout without bumping its magic/version and updating all encoders and decoders in lockstep.

### 4.1 Native Debug Side-Table (`DEWDBG02` in `.dew.debug`)

Emitted by `self_host/30_backends/native_debug.dew` and materialized into DWARF 5 / Mach-O dSYM / CodeView PDB by the primary pure-Dew materializers (`tooling/cli/dwarf_elf.dew`, `tooling/cli/dwarf_obj.dew`, `tooling/cli/link_desktop_debug.dew`, `tooling/cli/wasm_debug.dew`) and CI/reference helpers (`scripts/dwarf_elf.py`, `scripts/codeview.py`), then excluded from the linked executable.

- Header: 8-byte magic `DEWDBG02` + 1-byte profile (`bits 0..1`: `none`/`line`/`full`; `bit 3`: `runtime_inspection`).
- Words are little-endian `U32`; strings are `U32` byte length + UTF-8 bytes; file indices are 0-based; lines/columns are 1-based; code addresses are `.text` offsets (end exclusive).
- Record tags:
  - `1`: Source path string + `U64` FNV-1a content fingerprint.
  - `2`: Function start/end, source file/line, name string.
  - `3`: Line entry (PC, file, line, column, flags: `bit 0` statement, `bit 1` prologue end, `bit 2` epilogue begin).
  - `4`: Binding (name, type, width, encoding, file/line, init PC, visibility range, frame-base offset, param flag, binding ID, optional aggregate type ID). Encoding `256` marks a checked handle (8 bytes for array views/element refs; 4 bytes for other handles).
  - `5`: CFA unwind op (PC, DWARF CFA op, reg, operand).
  - `6`: Source-anchor PC + virtual source byte position.
  - `7`: Post-assignment / join-home update PC + binding ID.
  - `8`: Aggregate type definition (type ID, kind `1..8`: `1=struct`, `2=enum`, `3=tuple`, `4=owned array`, `5=array view`, `6=checked ref`, `7=code page/lease`, `8=root record`; packed size; source name; forms & fields; field encodings `0=nested aggregate`, `257=opaque checked`, `258=nested checked handle`).
  - `9..11`: Optimized location ranges, `DW_OP_piece` splits, and `DW_TAG_inlined_subroutine` records.

### 4.2 Companion Type, Source & Column Sections

| Section / Magic | Purpose | Limits |
| --- | --- | --- |
| `.debug_dew_types` / `__dew_debug_type` / `.dewdbg` (`DEWTYP01`) | `DEWTYP01` + `U32` JSON length + namespaced aggregate layouts (`DewHandle_<ns>_<id>`). Kept in executable and split symbols. | `MAX_TYPE_BYTES = 16 MiB`, `MAX_TYPES = 4,096`, decode depth `<= 128`, nodes `<= 4,096`. |
| `.debug_dew_sources` (`DEWSRC01`) | Per-file original source paths and 64-bit FNV-1a fingerprints. Preserved in split `.debug`, stripped from split executables. | `<= 16 MiB`, `<= 65,536` sources. |
| `.dewcol` (`DEWCOL01`) | Column side-table complementing Windows PDB line records. | `<= 16 MiB`. |
| Wasm custom sections (`dew.debug.sources`, `dew.debug.image`, `dew.debug.types`) | Reconstructed across Wasm link/merge with SHA-256 non-custom section fingerprint (`scripts/wasm_debug.py`, decoded offline by `dewbug.wasm`). | `16 MiB` sources, `1 MiB` image metadata. |

### 4.3 Checked-Runtime Inspection ABI (`DEWRT001`)

Single source of truth: `scripts/debug_runtime_layout.py` (mirrored in `tooling/cli/dwarf_obj.dew` and `dewbug/src/runtime.dew`).

- **`dd_debug_descriptor_v1`:** Identifies magic (`DEWRT001`), version (`1`), fixed extent, IEEE CRC-32 fingerprint of the 58 `RT_LAYOUT_*` `U32` words (layout ABI fingerprint), pointer width, byte order, feature bits (`FEATURE_TASKS = 2`), owner context, task registry, and fault hook addresses.
- **Guarded mutations:** Checked mutation entry points increment an odd/even update counter per context; a read observing an odd counter reports context-updating unavailable state immediately.
- **Pre-exit checked fault hook:** `dd_debug_checked_fault` receives the runtime trap code (all 71 codes from `runtime/checked/messages.txt`) before formatting/exit (`70`), letting `dewbug` stop with full user stack frames and `exceptionInfo`.
- **Task registry & hooks:** Tracks up to 896 live task records (with seqlock publication) plus a 128-entry joined task history ring in join order (tracking dropped count). Lifecycle hooks: `dd_debug_task_announced`, `dd_debug_task_entry`, `dd_debug_task_completion`. On Linux, task frames are matched by OS `tid` and descending CFA below `task_execute`.

---

## 5. DAP Protocol & Capability Matrix

### 5.1 Requests (31 Requests)

| DAP Request | Status | Implementation & Known Remaining Work |
| --- | --- | --- |
| `initialize` | **Supported** | Advertises `supportsConfigurationDoneRequest`, `supportsTerminateRequest`, `supportsFunctionBreakpoints`, `supportsConditionalBreakpoints`, `supportsHitConditionalBreakpoints`, `supportsLogPoints`, `supportsEvaluateForHovers`, `supportsModulesRequest`, `supportsLoadedSourcesRequest`, `supportsExceptionInfoRequest`, `supportsBreakpointLocationsRequest`, `supportsRestartRequest`, `supportsStepInTargetsRequest`, and `exceptionBreakpointFilters: ["dewChecked"]`. Explicitly sets Section 1 read-only non-goals to `false`. |
| `launch` | **Partial** | Supports `program`, `symbols` (Build-ID verified), `sourceMap`, `allowModifiedSources`, `stopOnEntry`. Remaining: forwarding `args`/`cwd`/`env`/`stdin` via `ds_dbg_host_launch`, auto sibling `.debug`/`.dSYM` discovery, non-ELF symbol loading. |
| `attach` | **Partial** | Accepts `processId` and `pid`, emits `process`, verifies Build-ID against `/proc/<pid>/exe`, supports `symbols`, `sourceMap`, `allowModifiedSources`, `stopOnEntry`. Remaining: non-Linux attach exe discovery, Windows PE slide. |
| `configurationDone` | **Partial** | `stopOnEntry` stops at initial exec trap (resolving to `dw_run`/`dw_main` remaining). `dap_run_until_stop` blocks synchronously on wait (async `pause` remaining). |
| `disconnect` | **Partial** | Honors `terminateDebuggee`, emits `terminated`. Remaining: macOS stopped-detach `SIGCONT` recovery. |
| `terminate` | **Supported** | Rejects `terminate` on attached sessions; kills launched targets and emits `terminated`. |
| `restart` | **Supported** | Terminates inferior, relaunches saved target/symbols/sourceMap, re-arms logical breakpoints with reset hit counts. |
| `setBreakpoints` | **Partial** | 0/1-based lines, column matching, `sourceMap`, `sourceReference`, upfront `hitCondition` validation, strict `Bool` conditions, logpoints. Remaining: aggregate fields in conditions, Windows `.dewcol` merge. |
| `setFunctionBreakpoints` | **Supported** | Binds all concrete generic specializations matching function name; supports `logMessage` and `hitCondition`. |
| `setExceptionBreakpoints` | **Supported** | Toggles `dewChecked` (`dd_debug_checked_fault`) and rejects unknown filter names. |
| `breakpointLocations` | **Partial** | Deduplicates/sorts `(line, column)`, enforces 256-line cap, resolves `sourceMap`/`sourceReference`. Remaining: Windows `.dewcol` merge. |
| `dewdrop/breakpointInstances` | **Supported** | Lists all concrete resolved instances (`totalInstances`) for a logical breakpoint ID. |
| `continue`, `next`, `stepIn`, `stepOut` | **Partial** | Real call-skipping `next`, return-PC one-shot BP `stepOut`, single-step `stepIn` with `continued` events and cleared-BP/fault safety on Linux x86-64. Remaining: `granularity` statement stepping, `/runtime/checked/` frame skip, multi-thread worker tracing for `stepIn(targetId)`, macOS single-step host support. |
| `stepInTargets` | **Partial** | Discovers `spawn <callee>(...)` targets on the stopped source line; entering a spawned worker via `stepIn(targetId)` fails closed pending multi-thread `PTRACE_O_TRACECLONE` tracing. |
| `pause` | **Missing** | Returns OK if already stopped; interrupting a running inferior requires multiplexing DAP stdin with `wait4`. |
| `threads` | **Partial** | Single thread `{"id":1,"name":"main"}`; multi-thread worker enumeration & `thread` events pending. |
| `stackTrace` | **Partial** | Up to 32 physical frames (`.debug_frame` + frameless leaf fallback) and 64 nested `DW_TAG_inlined_subroutine` frames; `presentationHint: "subtle"` on `/runtime/checked/` frames. |
| `scopes` | **Supported** | Distinct `Arguments` and `Locals` scopes per frame. |
| `variables` | **Partial** | Scalars (`F16`/`F32`/`F64`/`Unit`), `DW_OP_piece`, constants, `<unavailable>`, `start`/`count` paging, `Array<T>`/`&Array<T>` paging (`<= 256`), `&T` deref, scratch/arena slots, `DEWTYP01` struct/enum/tuple expansion. Remaining: SIMD vector lanes, `CodePage`/`CodeLease` & root storage, `Array<Aggregate>`/`Array<Array<T>>`, per-thread/CFA `ll_rt_context`. |
| `evaluate` | **Partial** | Full `in_tape_reter` support (`Unit`/ints/`Bool`/`F32`/`F64`, casts, `**`, `&&`/`||`, `.field`/`.0.1`, checked `[index]`, expandable handle results, 512-op cap). Remaining: 500 ms wall-clock deadline and `context` validation. |
| `exceptionInfo` | **Supported** | Maps all 71 `runtime/checked/messages.txt` trap codes (`dew.checked.<code>`) and native signals (`native.<sig>`). |
| `loadedSources` / `source` | **Supported** | Deduplicated `.debug_line` paths, `sourceMap`, `sourceReference`, FNV-1a modified-source detection & `allowModifiedSources`. |
| `modules` | **Partial** | Emits main module with ELF Build-ID; Mach-O UUID / PE RSDS module wiring remaining. |
| `dewdrop/tasks` / `dewdrop/selectTask` | **Partial** | Reads active seqlock slots + 128-entry joined history ring with string IDs, `input`, `result`, `source`, `line`; validates live running frame before selecting. Remaining: multi-thread worker frame switching. |
| `dewdrop/wasmMemories` / `dewdrop/readWasmMemory` | **Explicit error** | Dispatched cleanly; returns `"this is a native Dew debug session"` (live Wasmtime guest debugging is out of scope). |

### 5.2 Events

`initialized`, `process`, `stopped`, `continued`, `output` (stdout/stderr with lossless base64 `data` + console warnings/logpoints), `exited`, and `terminated` are emitted by `dewbug`. Multi-thread `thread` events and dynamic `breakpoint` events await multi-thread tracing.

---

## 6. Platform Host Status Matrix

| Target / Host | Implementation | Verification Status | Remaining Work |
| --- | --- | --- | --- |
| **Linux x86-64** | `ptrace_host.dew` + `linux_ptrace.S` | **Verified live** (`just check-dewbug`, 20 live DAP sessions, live ptrace, `BUILD-04`, `llvm-dwarfdump --verify`) | Async `pause`, multi-thread `PTRACE_O_TRACECLONE`, `args`/`cwd`/`env`/`stdin` launch forwarding. |
| **Linux AArch64** | `ptrace_host.dew` + `linux_ptrace.S` + `ptrace.dew` | **Cross-linked & freestanding-audited / undecided live** | Run `just check-dewbug` live on an ARM64 Linux runner. |
| **Linux RISC-V 64** | `linux_ptrace.S` (raw syscalls only) | **Not implemented** | RV64 register map, `ebreak` BP patching, `#feature` arch guards in `ptrace_host.dew` & `ptrace.dew`. |
| **macOS ARM64 & x86-64** | `macos_mach_host.dew` + Mach-O decoders in `formats.dew` | **Cross-compiled `.obj` bundles / undecided live** | Implement Mach single-step (`ds_dbg_host_step`), child stdout/stderr draining (`ds_dbg_host_drain_output`), Mach-O UUID/`.dSYM` loading in `dap_server.dew`, qualify live on macOS. |
| **Windows x86-64 & ARM64** | `windows_debug_host.dew` + `windows_debug_abi.S` + `pdb.dew` | **Cross-linked zero-CRT PE32+ `.exe` / undecided live** | Wire `pdb.dew` lines/procs/locals + `.dewcol` into `dap_server.dew`, implement `ds_dbg_host_drain_output` and PE RSDS attach slide, qualify live on Windows. |
| **WebAssembly (`wasm32-wasi`, `wasm32-js`)** | `dewbug/src/wasm_api.dew` (`dewbug.wasm`) + DWARF 4/5 line decoder | **Verified offline** (6 Dew Wasm fixtures in `check_dewbug.py`) | Live Wasmtime guest debugging is out of scope for native `dewbug`; VS Code enforces native executables. |

---

## 7. Resource Limits & Performance Baselines

### 7.1 Enforced Boundedness Caps

Every parser, metadata reader, runtime inspector, expression evaluator, and DAP transport bounds sizes and iterations *before* allocating:

| Component | Limit | Cap |
| --- | --- | ---: |
| DAP framing (`protocol.dew`) | Packet / header / header fields | `1 MiB` (rejected before read) / `8 KiB` / `32` |
| DAP session (`dap_server.dew`) | Source file read / opaque handles per stop | `512 KiB` / `8,192` |
| Expression engine (`in_tape_reter.dew`) | Expression length / tokens / nesting / ops | `4,096` chars / `256` tokens / depth `32` / `512` ops |
| Checked runtime (`runtime.dew`) | Array page / value recursion depth / live tasks / joined history | `256` items / depth `32` / `896` live / `128` history |
| Metadata decoders (`formats.dew`, `dwarf_elf.py`, `dew_debug_types.py`) | `DEWDBG02` / `DEWTYP01` / `DEWSRC01` / types / aggregate decode | `16 MiB` / `4,096` types / depth `128` / `4,096` nodes |

### 7.2 Recorded Compiler & Runtime Overhead Baseline (Linux x86-64, Historical Snapshot)

Measured on the pre-v0.5 self-hosted compiler (`self_host/`, `linux-x86_64`, AMD Ryzen 7 8845HS, `scripts/measure_process.c`):

| Build Mode | Compile Wall Median | Wall Ratio | Peak RSS Median | `.text` Bytes | Linked `.debug_*` Bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `--opt=release --debug-info=none --debug-runtime=off` | 144.8 ms | 1.00x | 1,860 KiB | 678,666 B | 0 B |
| `--opt=release --debug-info=full --debug-runtime=off` | 237.1 ms | 1.64x | 5,932 KiB | 678,666 B | 671,941 B |
| `--opt=debug --debug-info=full --debug-runtime=off` | 193.0 ms | 1.33x | 5,860 KiB | 850,122 B | 732,583 B |
| `--opt=debug --debug-info=full --debug-runtime=inspect` | 194.1 ms | 1.34x | 5,852 KiB | 850,122 B | 733,585 B |

- `release_none` and `release_full` emit exact byte-identical `.text` (`BUILD-04`).
- Debug-runtime execution overhead (`--debug-runtime=inspect`) measured `0.99x`–`1.05x` on a 1,000,000-read checked-array loop and `1.15x` on a full self-hosted compiler run.

---

## 8. Maintenance, Regression Policy & Legacy Cutover Record

### 8.1 Layer Isolation

Always attribute bugs to the responsible layer before editing:
1. **Compiler front/mid-end (`self_host/`):** `OP_DEBUG` emission, parallel debug side-table (`self_host/00_schema/debug_tape.dew`, `debug_side_remap`), source spans, lexical scopes, `BUILD-04`.
2. **Debug emitter (`self_host/30_backends/native_debug.dew`, `self_host/30_backends/native_debug_types.dew`, `self_host/30_backends/scalar_wasm.dew`):** `DEWDBG02` / `DEWTYP01` / Wasm custom-section encoding.
3. **Materializer & linker (`tooling/cli/dwarf_*.dew`, `tooling/cli/link_desktop_debug.dew`, `tooling/cli/wasm_debug.dew`, `scripts/dwarf_elf.py`, `scripts/codeview.py`, `scripts/wasm_debug.py`):** DWARF 5 / Mach-O dSYM / CodeView PDB / split symbols.
4. **Checked runtime ABI (`runtime/checked/`, `scripts/debug_runtime_layout.py`):** `DEWRT001`, fault hook, task seqlock registry.
5. **Debugger core & hosts (`dewbug/src/`, `dewbug/native/`):** `in_tape_reter`, decoders, DAP server, `tb_*` OS hosts.
6. **VS Code extension (`editors/vscode/`):** native `dew build` task + `dewbug` DAP launch + `Dew Tasks` view.

### 8.2 Regression Policy

- **Wrong values are hard failures:** Displaying stale, wrong-context, or uninitialized data is a correctness bug even if the target exits cleanly.
- **No silent capability creep:** Keep unimplemented DAP capabilities explicitly `false` until qualified end to end.
- **Zero legacy regressions:** `scripts/check_dewbug.py` enforces `target_backend.dew` isolation and forbids `debugger.*` imports; `editors/vscode/test/grammar.test.js` enforces zero Python / legacy debugger invocations in `editors/vscode/extension.js` and `language-client.js`.

### 8.3 Legacy Python Debugger Retirement Record

The legacy Python LLDB/Wasmtime debugger (`debugger/`) and its associated LLDB-only test harnesses, Windows `lldb-server.exe` patch/build scripts, and macOS LLDB build scripts were retired after `dewbug` achieved self-hosted DAP/evaluator/runtime/Wasm-offline verification (`scripts/check_dewbug.py`) and VS Code switched exclusively to native `dew build` + `dewbug`. All debugging work now targets `dewbug/` exclusively.
