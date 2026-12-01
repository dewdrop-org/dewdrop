# Dewdrop debugging handoff

The last completed work package is P7 at `886f0431fcc5ba3580dbadbca52f4a91d230544c`. The branch is `feat/debugging-support` and the working PR is draft #12. The highest completed plan label is **Complete native feature**. P8 is in progress. P9 and the VS Code migration are pending. [Draft PR #12](https://github.com/jtenner/dewdrop/pull/12)

## Checkpoints

| Checkpoint | Commit | Evidence |
| --- | --- | --- |
| First usable slice, P2 | `c40887117ff926db72c8c4342aced20ed2474a7c` | `python3 scripts/check_native_debug.py` passed with both compilers through stock LLDB and lldb-dap on Linux x86-64. |
| Complete native feature, P6 | `09272f03a0e7a386c042864ac4ce4863dddd61b8` | Linux x86-64 and AArch64, Linux RV64 in a system-mode guest, macOS x86-64 and AArch64, and Windows x64 and ARM64 passed their recorded suites. RV64 uses Bootstrap and excludes scoped tasks. Windows ARM64 application output passed, and its compiler driver is outside the release matrix. [Exact native commands and results](debugging-platforms.md) |
| Named Wasmtime host, P7 | `886f0431fcc5ba3580dbadbca52f4a91d230544c` | The Linux x86-64 local suite and the hosted Wasmtime 39.0.0 job passed at this commit. [Hosted job](https://github.com/jtenner/dewdrop/actions/runs/46746349667/job/142997064663) |

P7 passed `goose++ check compiler/dewdrop.goose`, `just self-host`, and the following checks. The results apply to the P7 checkpoint.

- `python3 -u scripts/check_wasm_debug.py --wasmtime "$(mise which wasmtime)"` passed both compiler outputs with stock LLDB and Dew DAP. Coverage includes final-link source offsets, cross-module stepping, scalar and caller values, memory identities and growth, checked and hardware failures, callbacks, typed root and suspended-parent array values, and serial task state and bounded history. [Host and toolchain pins](debugging-wasmtime.md)
- `python3 -u scripts/check_dew_debugger.py` passed the native debugger regression suite with pinned LLDB 23.1.3.
- `python3 -u scripts/check_vscode_debugger.py --code "$code" --wasmtime "$(mise which wasmtime)" --timeout 180 --event-timeout 45` passed with VS Code 1.148.0 in an isolated Xvfb session. Here `$code` is the local VS Code launcher with `--disable-gpu --ozone-platform=x11`. Both the native and Wasmtime launches were exercised.
- `python3 scripts/check_debug_model.py --baseline-build build/debug-p0/release-baseline/build` passed 24 byte comparisons against the pinned baseline and six debug-optimization executions.
- `PYTHON="$PWD/build/debug-p0/venv/bin/python" just check-wasm-runtime check-output-parity check-self-host-native-rebuild` passed, including byte-identical native and Wasmtime self-rebuilds. `mise x actionlint@1.7.12 -- actionlint .github/workflows/self-host.yml` passed.

The original debugging PDF is checked into the root as `dewdrop-debugging-plan.pdf`. It matches the original under `/home/dev/.t3/projects/dewdrop/`. The plan is pinned to `478e489642388b50833646cffc7394c80cb2ec5a`. The original project checkout was newer, and the verified baseline differences are recorded in the P0 notes. [P0 baseline](debugging-p0.md)

## P8 work in progress

The live P8 patch is uncommitted in `/home/dev/.t3/worktrees/dewdrop/feat-debugging-support-96e0c903c85fecc4`. Run `git diff` there for the current implementation. The handoff commit carries this document. A fresh checkout can reproduce P7 independently of the local patch.

The patch separates native metadata emission from the debug preset's extra statement instructions and frame slots. It adds optimized constant records, explicit unavailable locations, and propagation of the selected optimization policy to the checked runtime. Bootstrap now preserves normal loop rewrites, AArch64 frame layout, and RV64 branch relaxation while remapping its debug positions. Dew's optimized leaf path retains source metadata and emits the same leaf code for the scalar probe.

Latest local P8 evidence:

- `goose++ check compiler/dewdrop.goose` and `just self-host` passed with the current worktree edits. `git diff --check` passed.
- As an exploratory check, both compilers built scalar objects with `--opt=release --debug-info=none` and `--opt=release --debug-info=full`, and their materialized objects passed `llvm-dwarfdump --verify`. The linked Dew scalar probe built with `scripts/build_debug.py --compiler build/dewdrop-dew --platform linux-x86_64 --opt release --source "$PWD/fixtures/debug/p0/scalar.dew" --output build/debug-p8/dew-scalar` and also verified. That link test predates the latest loop and frame fixes.
- The latest exploratory object comparison excluded `.dew.debug` and `.shstrtab` and included all other sections. Bootstrap matched 15 of 15 fixture and architecture pairs across x86-64, AArch64, and RV64. Dew matched 8 of 12 across x86-64 and AArch64. `simd-loops.dew` and `statement_steps.dew` differed on both Dew targets in `.text`, `.rela.text`, `.strtab`, and `.symtab`. This is a compiler code-generation difference. The exact optimizer interaction is undecided. Local output is in `build/debug-p8/handoff-code-comparison.log`.
- The optimized runtime initially failed line-table validation when multiple source statements had the same instruction address. This was a debug metadata conversion issue. Coalescing those rows fixed the linked scalar probe. Coverage of other optimized programs is undecided.

Continue P8 by restoring Dew code identity for the four failing pairs and making the comparison a repeatable gate. Then verify optimized constant and unavailable values in live sessions, split locations, inline call chains, original source content fingerprints, and wrong or missing symbol pairing. Exercise source and value inspection in the self-hosted compiler at its original `.dew` paths. Optimized desktop and Wasm behavior remains undecided. Re-run the P7 and native gates on the finished patch and checkpoint P8 before making a completion claim.

## Remaining work and migration

P9 still needs the protocol fault suite, metadata and reader fuzzing, boundedness checks, performance results, clean-install checks, user tutorials, and a requirements-to-evidence manifest. Apply the plan's section 19 completion criteria. Use **Complete planned feature** only after those criteria pass. Keep checkpoint work on `feat/debugging-support` and leave landing to the separate merge process.

The next document is `/home/dev/.t3/projects/dewdrop/dewdrop-vscode-migration-plan.pdf`. Its presence was verified at 326,535 bytes. Begin that migration after the last debugging stage. The document has yet to be read for implementation and migration has yet to start.
