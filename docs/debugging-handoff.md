# Dewdrop debugging handoff

The last completed work package is **P8** on branch `feat/ll-dew-b` (branched from `feat/debugging-support` at `70bfad14`). The working PR for the initial debugging series is draft #12. P8 (optimized debug data, symbol/source identity, and self-host compiler debugging) is complete on Linux x86-64/AArch64/RV64 object & Linux x86-64 live suites. P9 and the Dew-native Python-free debugger migration (**`ll-dew-b`**) are next. [Draft PR #12](https://github.com/jtenner/dewdrop/pull/12) | [`ll-dew-b` architecture specification](ll-dew-b.md)

## Checkpoints

| Checkpoint | Commit | Evidence |
| --- | --- | --- |
| First usable slice, P2 | `c40887117ff926db72c8c4342aced20ed2474a7c` | `python3 scripts/check_native_debug.py` passed with both compilers through stock LLDB and lldb-dap on Linux x86-64. |
| Complete native feature, P6 | `09272f03a0e7a386c042864ac4ce4863dddd61b8` | Linux x86-64 and AArch64, Linux RV64 in a system-mode guest, macOS x86-64 and AArch64, and Windows x64 and ARM64 passed their recorded suites. RV64 uses Bootstrap and excludes scoped tasks. Windows ARM64 application output passed, and its compiler driver is outside the release matrix. [Exact native commands and results](debugging-platforms.md) |
| Named Wasmtime host, P7 | `886f0431fcc5ba3580dbadbca52f4a91d230544c` | The Linux x86-64 local suite and the hosted Wasmtime 39.0.0 job passed at this commit. [Hosted job](https://github.com/jtenner/dewdrop/actions/runs/46746349667/job/142997064663) |
| Optimized debug, symbols, and self-host dogfood, P8 | Working tree on `feat/ll-dew-b` | `scripts/check_optimized_debug.py`, `scripts/check_dew_debugger.py`, `scripts/check_debug_bundle.py`, `scripts/check_native_debug.py`, `scripts/check_debug_model.py`, `scripts/check_wasm_debug.py`, and `just check-wasm-runtime check-output-parity check-self-host-native-rebuild check-scoped-tasks` all passed on Linux x86-64. |

## P8 summary and verified evidence

P8 completed the following deliverables across both Bootstrap (`compiler/`) and Self-host (`self_host/`), `scripts/dwarf_elf.py`, `scripts/build_debug.py`, `scripts/build_self_host.py`, `scripts/native_image.py`, and `debugger/adapter.py`:

- **Release code identity (`BUILD-04` / T89):** Fixed all remaining optimizer-vs-debug-row interactions in `self_host/` (`body_is_total`, `inline_body_candidate`, `inline_saved_body`, `match.dew`, `control.dew`, `scalar_tape.dew`, `return_facts.dew`, and `uses_scratch_owner` in `records.dew`). `scripts/check_optimized_debug.py` verified 100% byte-identical non-debug sections between `--opt=release --debug-info=none`, `--debug-info=line`, and `--debug-info=full` across 60 Bootstrap fixture/arch pairs (`x86_64`, `aarch64`, `riscv64`), 40 Dew fixture/arch pairs (`x86_64`, `aarch64`), and the full 35-file `self_host/` compiler on both `x86_64` and `aarch64`.
- **Optimized location lists, constants, splits, removed bindings, and inline chains (T85–T88):** Extended `DEWDBG02` with tag `10` (multi-range, multi-piece location lists covering `DW_OP_reg*`, `DW_OP_fbreg`, `DW_OP_implicit_value` / `DW_OP_constu` + `DW_OP_stack_value`, and `DW_OP_piece` for eliminated `u32_pair`/`Join64` splits, with write-clobber and join termination) and tag `11` (nested `DW_TAG_inlined_subroutine` chains with abstract `DW_TAG_subprogram` origins). Omitted `DW_AT_location` for zero-range removed bindings so LLDB and Dew DAP report `<unavailable: no location, value may have been optimized out>`. Verified live in LLDB 23.1.3 and Dew DAP on `fixtures/debug/native/optimized.dew` for both compilers.
- **Original source content fingerprints and split symbol pairing (Section 6.4):** Emitted `.debug_dew_sources` (`DEWSRC01`) containing each original file's path and 64-bit FNV-1a content fingerprint; preserved in linked ELFs and split `.debug` companions (and stripped from split executables). Added verified `symbols` companion loading and `.note.gnu.build-id` checking plus `allowModifiedSources` override handling in `debugger/adapter.py` and `editors/vscode/package.json`. Verified stripped+matching, stripped+missing, stripped+mismatched, explicit-mismatched, modified-source rejection/warning, and `allowModifiedSources` override in live DAP sessions.
- **Self-host compiler debugging at original `self_host/` paths (T90–T93):** Added debug profile options to `scripts/build_self_host.py` preserving original `self_host/*.dew` paths for both Bootstrap and Dew builds. Verified `llvm-dwarfdump --verify` and live Dew DAP debugging of `dewdrop-dew` (in `dew-debug`, `bootstrap-debug`, and `dew-opt` builds) compiling `fixtures/debug/p0/scalar.dew`, inspecting real parameters and checked `module` arrays at `self_host/module.dew:1064`, stepping into `index_symbols`, and inspecting `compile_module -> main -> dd_main` frames with zero temporary `compiler.dew` leaks.

Verified commands run on Linux x86-64 (pinned LLDB 23.1.3 and Wasmtime 39.0.0):

- `goose++ check compiler/dewdrop.goose` and `just self-host` — passed.
- `python3 -u scripts/check_optimized_debug.py` — passed (60 Bootstrap + 40 Dew + 2 `self_host` code-identity pairs, live optimized values/splits/inlines on both compilers, symbol pairing & source hashes, 3 self-host compiler debug builds).
- `python3 -u scripts/check_debug_model.py --baseline-build build/debug-p0/release-baseline/build` — passed (24 baseline byte comparisons + 6 debug-optimization executions + retained tape/prefix/map checks).
- `python3 -u scripts/check_native_debug.py` — passed (both compilers, stock LLDB + lldb-dap + DWARF verify).
- `python3 -u scripts/check_debug_bundle.py` — passed (split `.debug` bundle + directory extraction + DAP + LLDB + lldb-dap).
- `python3 -u scripts/check_dew_debugger.py` — passed (full native Dew DAP + LLDB commands suite).
- `python3 -u scripts/check_wasm_debug.py --wasmtime "$(mise which wasmtime)"` — passed (both compilers).
- `PYTHON="$PWD/build/debug-p0/venv/bin/python" just check-wasm-runtime check-output-parity check-self-host-native-rebuild check-scoped-tasks` — passed (including byte-identical native and Wasmtime self-rebuilds).

Optimized desktop (Mach-O/CodeView) and optimized Wasm debug behavior remain **undecided** (unverified on matching desktop hosts / Wasm backend remains `--opt=debug` only).

## Remaining work and `ll-dew-b` migration

- **P9 (Release completion):** Still needs the protocol fault suite, metadata and reader fuzzing, boundedness checks, performance results, clean-install checks, user tutorials, and a requirements-to-evidence manifest per Section 19 of `dewdrop-debugging-plan.pdf`. Use **Complete planned feature** only after those criteria pass.
- **Python-free Dew-native migration (`ll-dew-b`):** Governed by `dewdrop-vscode-migration-plan.pdf` and documented in [`docs/ll-dew-b.md`](ll-dew-b.md). The next step after P8/P9 is porting the debugger core and language service to reusable Dew/Wasm modules (`ll-dew-b`) with a thin native LLDB SB API engine helper and TypeScript VS Code host, freezing `debugger/` as the executable parity reference until cutover.
