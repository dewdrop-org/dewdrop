# Dewdrop Debugging Maintenance Guide

This guide documents the internal invariants, binary format contracts, pinned toolchain upgrade procedures, regression policy, and the planned transition to **`ll-dew-b`**.

## 1. Layer Architecture and Failure Diagnosis

Always isolate defects to the exact responsible layer before patching:

| Layer | Files | Responsibility |
| --- | --- | --- |
| **Compiler front/mid-end (analyzer)** | `compiler/*.goose`, `self_host/*.dew` | Preserving original source spans, lexical scopes, binding histories, type layouts, and inline/location provenance without introducing an AST or altering `--opt=release` codegen. |
| **Debug side-table emitter** | `compiler/`, `self_host/native_debug.dew`, `self_host/wasm_debug.dew` | Emitting compact `DEWDBG02` (`.dew.debug`) or `dew.debug.sources` side-tables directly alongside machine/Wasm output. |
| **Debug materializer & linker** | `scripts/dwarf_elf.py`, `scripts/macho_dwarf.py`, `scripts/codeview.py`, `scripts/wasm_debug.py`, `scripts/build_debug.py`, `scripts/build_self_host.py` | Validating side-tables, materializing DWARF 5 / Mach-O dSYM / CodeView PDB / Wasm custom sections, stripping and pairing split symbols, and writing `.debug_dew_sources` (`DEWSRC01`). |
| **Checked runtime inspection ABI** | `runtime/checked/`, `scripts/debug_runtime_layout.py`, `scripts/dew_debug_runtime.py` | Publishing the read-only `dd_debug_runtime_descriptor`, scratch/arena slot headers, task ring/history, and pre-exit checked fault hook (`dd_debug_checked_fault`). |
| **DAP adapter & evaluator** | `debugger/protocol.py`, `debugger/adapter.py`, `debugger/inspection.py`, `debugger/evaluate.py`, `debugger/wasmtime.py`, `debugger/wasm_tasks.py` | Bounded DAP stdio framing, LLDB SB API process control, read-only checked-value decoding, Dew expression evaluation, and symbol/source verification. |
| **Editor host** | `editors/vscode/` | Configuration schema, Dew language/breakpoint registration, pre-launch build task integration, and Tasks view. |
| **Test harnesses** | `scripts/check_*debug*.py`, `scripts/check_p9_reliability.py`, `scripts/benchmark_debug_p9.py` | Static verification (`llvm-dwarfdump`, `llvm-pdbutil`), engine checks (LLDB / Wasmtime), and headless DAP / VS Code smoke runs. |

## 2. Format & ABI Versioning Rules

Never silently change a wire format or runtime layout without bumping its magic/version and updating all decoders in lockstep:

1. **Native side-table (`DEWDBG02` in `.dew.debug`):**
   - Tag IDs `1..11` are shared between `compiler/` (Goose bootstrap), `self_host/native_debug.dew` (Dew compiler), and `scripts/dwarf_elf.py` (`DebugRecords`).
   - Any incompatible field change requires bumping `DEWDBG02` -> `DEWDBG03` and rejecting unknown versions cleanly in `native_debug_flags()`.
   - Preserve `BUILD-04`: any new debug record emitted during `--opt=release --debug-info=full` must never affect SSA lowering, optimization decisions, or `.text`/`.rodata`/`.data` bytes. Run `scripts/check_optimized_debug.py` to verify 100% byte-identical non-debug sections across all fixture/arch pairs and `self_host/`.
2. **Checked type table (`DEWTYP01` in `.debug_dew_types` / `__dew_debug_type` / `.dewdbg` / `dew.debug.types`):**
   - Encoded by `scripts/dew_debug_types.py` (`encode_types`) and decoded by `read_type_tables`.
   - Maintain strict caps: `MAX_TYPE_BYTES = 16 MiB`, `MAX_TYPES = 4096`, `decode_aggregate` depth `<= 128` and node limit `4096`.
3. **Original source fingerprints (`DEWSRC01` in `.debug_dew_sources`):**
   - Emitted by `scripts/dwarf_elf.py` (`debug_sources_section`), decoded by `scripts/native_image.py` (`decode_debug_sources`), verified by `debugger/adapter.py`.
   - Must survive into split `.debug` files while remaining absent from stripped executables.
4. **Checked runtime ABI (`dd_debug_runtime_descriptor`):**
   - Single source of truth: `scripts/debug_runtime_layout.py` (`MAGIC`, `VERSION`, `ABI`, `LAYOUT`).
   - Any change to `runtime/checked/` context slots, task records, or root descriptors requires updating `debug_runtime_layout.py`, bumping `VERSION` or `ABI`, and verifying `just check-checked-runtime` plus `scripts/check_dew_debugger.py`.
5. **Wasm debug sections (`dew.debug.sources`, `dew.debug.image`, `dew.debug.types`):**
   - `dew.debug.image` carries a SHA-256 fingerprint of all non-custom Wasm sections. Any link-stage rewrite must recompute the image fingerprint and re-verify instruction boundaries against the final linked module (`scripts/check_wasm_debug.py`).

## 3. Upgrading Pinned Toolchains

Tool versions are explicitly qualified and enforced at runtime:

- **LLVM / LLDB (`23.1.3`):** `debugger/adapter.py` (`import_lldb`) checks `\blldb version 23\.1\.3\b`. When upgrading LLDB:
  1. Update the version check in `debugger/adapter.py` and CI pins.
  2. Re-verify `llvm-dwarfdump --verify`, `DW_OP_piece` composite location handling, `DW_AT_location` omission for optimized-out locals, and `SBProcess` detach/pause semantics on Linux, macOS, and Windows.
  3. On Windows, re-test `scripts/build_windows_debug_server.sh` and confirm whether Dew's `lldb-server.exe` process-control patches (`23.1.3-dew-windows-control.3` for detach thread-resume, `OnDebugException` lifetime, and exit-thread join) are upstreamed or need rebasing.
- **Wasmtime (`39.0.0`):** Pin lives in `.mise.toml` and CI. Upgrading requires re-running `scripts/check_wasm_debug.py --wasmtime <bin>` and verifying guest-memory growth, host callbacks, trap inspection, and serial task stepping.
- **VS Code (`1.148.0`):** Qualified via `scripts/check_vscode_debugger.py` on clean extracted archives across Linux x86-64/AArch64, macOS Intel/AArch64, and Windows x86-64.

## 4. Regression & Security Policy

- **Wrong values are correctness bugs:** Per Section 16.5 of `dewdrop-debugging-plan.pdf`, displaying a stale, wrong-context, or uninitialized variable value is a hard failure even if the program continues and exits normally. Prefer `<unavailable: ...>` whenever a location cannot be proven valid.
- **Keep regression fixtures:** Every fixed stale-value, bad-unwind, wrong-context, inline-range, or source-map bug must gain a deterministic fixture under `fixtures/debug/` and an assertion in the relevant `scripts/check_*debug*.py` gate.
- **Fuzz & cap discipline:** Any new metadata decoder or DAP request parser must bound input sizes and loop counts *before* allocating, and be added to `scripts/check_p9_reliability.py` with explicit `cap` and `cap + 1` tests.
- **No silent capability creep:** Never flip unimplemented DAP capability flags (`supportsSetVariable`, `supportsStepBack`, `supportsGotoTargetsRequest`, `supportsRestartFrame`, `supportsDataBreakpoints`, etc.) to `true` without implementing and qualifying their full Section 18.3 contract.

## 5. Verification Gate Summary

Run all relevant gates before merging debugging changes:

```sh
goose++ check compiler/dewdrop.goose
just self-host
python3 -u scripts/check_debug_model.py --baseline-build build/debug-p0/release-baseline/build
python3 -u scripts/check_native_debug.py
python3 -u scripts/check_debug_bundle.py
python3 -u scripts/check_dew_debugger.py
python3 -u scripts/check_optimized_debug.py
python3 -u scripts/check_wasm_debug.py --wasmtime "$(mise which wasmtime)"
python3 -u scripts/check_p9_reliability.py
python3 -u scripts/check_clean_install_debug.py
python3 -u scripts/benchmark_debug_p9.py
just check-wasm-runtime check-output-parity check-self-host-native-rebuild check-scoped-tasks
```

## 6. Transition to `ll-dew-b` (Python-Free Dew-Native Debugger)

Following Phase 9 completion, the next major engineering phase migrates the Python debugger core (`debugger/` and `scripts/dew_debug_*.py`) into **`ll-dew-b`** — a Dew-written, Python-free debugger core and language service compiled via Dewdrop itself, paired with a thin native LLDB SB API engine helper and TypeScript VS Code host (see [`docs/ll-dew-b.md`](ll-dew-b.md)).

Until `ll-dew-b` reaches full differential parity across all gates above, `debugger/` remains frozen as the executable reference oracle: any protocol or inspection semantics change must preserve parity with `scripts/check_p9_reliability.py`, `scripts/check_dew_debugger.py`, and `scripts/check_optimized_debug.py`.
