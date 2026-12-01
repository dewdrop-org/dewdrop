# `ll-dew-b`: Dew-native debugger architecture and migration specification

`ll-dew-b` is Dewdrop's Dew-native debugger implementation. Its goal is to move Dew-specific
expression evaluation, checked-runtime inspection, binary metadata decoding, and Debug Adapter
Protocol (DAP) session policy out of the Python reference adapter (`debugger/`) into portable Dew
modules compiled to WebAssembly, paired with a minimal native process-control helper over the
pinned LLDB SB API.

Normal editing and qualified debugging under `ll-dew-b` do not require Python at runtime. Python
remains permitted only in developer verification harnesses and the frozen reference oracle during
migration.

---

## 1. Design contract

`ll-dew-b` preserves all completed compiler, runtime, and binary contracts established through
Phase 8 without redesigning wire or object formats during the port:

1. **Direct-to-SSA, no AST:** Expression parsing and analysis in `ll-dew-b` lower directly to a
   bounded instruction tape and explicit evaluation stack, consistent with Dewdrop's compiler
   architecture.
2. **Preserved binary contracts:** `ll-dew-b` consumes the existing `DEWDBG02` compiler model,
   DWARF 5 sections (`.debug_info`, `.debug_line`, `.debug_loclists`, `.debug_frame`,
   `DW_OP_piece`, `DW_TAG_inlined_subroutine`), `.debug_dew_types` (`DEWTYP01`),
   `.debug_dew_sources` (`DEWSRC01`), ELF `.note.gnu.build-id` / Mach-O UUID / PE-PDB GUID+age
   identities, and the versioned checked-runtime inspection descriptor.
3. **Read-only target inspection:** Target memory remains strictly read-only. Watches,
   conditional breakpoints, and logpoints never invoke target functions or mutate target state.
4. **Explicit stop-epoch and handle invariants:** Every stop increments a monotonic stop epoch.
   Frame, variable, exception, and pending-evaluation handles expire before execution resumes, and
   late memory replies from an earlier stop are discarded.
5. **Truthful unavailability:** Optimized-out, clobbered, stale, or corrupt values report explicit
   unavailable or diagnostic states rather than plausible fabricated values.
6. **Verified symbol and source identity:** Split symbol companions (`.debug`, `.dSYM`, `.pdb`)
   must match the executable's build identity. Original source files are verified against their
   compiled 64-bit FNV-1a content fingerprints (`DEWSRC01`), flagging modified files unless an
   explicit override (`allowModifiedSources`) is requested.

---

## 2. System architecture and component ownership

`ll-dew-b` separates portable Dew semantics from OS/LLDB process control and editor UI transport:

| Component | Implementation language & host | Responsibilities |
| --- | --- | --- |
| **`ll-dew-b` core** | Dew compiled to reusable Wasm (`wasm32-unknown` / WASI service) | Bounded read-only expression tape evaluator; `DEWTYP01` type/layout decoder; `DEWSRC01` source-fingerprint verifier; checked-runtime descriptor, reference, array, variant, root, and logical-task reader; resumable `NeedMemory` continuation state; DAP session policy, handle tables, breakpoint ownership, and task stepping state machine. |
| **`ll-dew-b` native engine helper** | C++ / native binary linked against pinned LLDB 23.1.3 SB API | Isolated external process owning all `lldb::SB*` objects; framed typed RPC channel; image/symbol loading and build-identity verification; pre-attach running-image identity checks; launch/attach/pause/continue/step/restart; breakpoint address management; stopped-frame/register/bounded-memory reads; process stdout/stderr stream isolation. |
| **Editor & CLI host** | Thin TypeScript VS Code extension + headless CLI host | Worker lifecycle management (separate workers for language service and each `ll-dew-b` debug session); DAP transport framing; URI-to-local path translation and `sourceMap` resolution; Tasks view and Launch/Attach UI; spawning the native helper in trusted native workspaces. |
| **Frozen reference oracle** | Existing Python adapter (`debugger/`) | Executable behavioral reference during migration. Parity tests replay identical fixtures against both `debugger/` and `ll-dew-b`; a live session selects one implementation end-to-end and never falls back per request. |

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

## 6. Verification contract

Every `ll-dew-b` milestone must pass parity against the existing suites before advertising
support:

- `scripts/check_optimized_debug.py` (release code identity, optimized values/splits/inlines,
  symbol pairing, source fingerprints, self-host compiler debugging)
- `scripts/check_dew_debugger.py` (full headless native DAP and LLDB command suite)
- `scripts/check_debug_bundle.py` (split symbol extraction and verification)
- `scripts/check_wasm_debug.py` (pinned Wasmtime 39.0.0 core WASI suite)
- `scripts/check_vscode_debugger.py` (isolated VS Code integration smoke suite)
- `just check-self-host-native-rebuild` (byte-identical native and Wasmtime fixed-point rebuild)
