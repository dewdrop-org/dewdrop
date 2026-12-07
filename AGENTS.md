# AGENTS.md

Guidance for AI coding agents working in the **Dewdrop** repository.

---

## 1. Communication & Tool-Use Discipline

- **Narrate before calling tools:** Before invoking tools (reading files, searching, editing code, or running commands), briefly tell the user in plain words **what you are about to do and why**. One or two sentences is plenty—keep it crisp so a human following along can verify your intent before side effects happen.
- **Plain words first:** Lead explanations, PR summaries, and issue reports with concrete, plain-English facts.
- **Be exact about evidence and failures:** Distinguish clearly between the compiler/runtime layers when diagnosing a problem—name whether a failure is in the **engine**, **analyzer**, **emitter**, **runtime**, **harness**, or **input**. Record real numbers when measuring; anything unproven is **undecided**, never a verdict.

---

## 2. Pull Requests & Issues: Polite Model Attribution

Whenever you create, draft, or update a pull request or issue in this repository, **politely disclose the AI model name** that assisted with the work:

- **Pull requests:** Follow [`.github/pull_request_template.md`](.github/pull_request_template.md) (`## What changed`, `## Gates run`, `## Measurements`) and always fill in the final line with the actual model name (never leave the placeholder):
  ```markdown
  I used an AI model for this pr: <model name>
  ```
- **Issues:** Follow [`.github/ISSUE_TEMPLATE/bug_report.md`](.github/ISSUE_TEMPLATE/bug_report.md) when filing bugs, and politely add a short attribution line at the bottom of the description:
  ```markdown
  *Drafted with assistance from <model name>.*
  ```

---

## 3. The Dewdrop Philosophy

Dewdrop is a self-hosted, ahead-of-time (AOT) compiler for the **Dew** programming language. Keep these foundational principles in mind for every design and code change:

1. **Direct-to-SSA, never an AST:**
   The parser lowers source directly into a packed, function-local 7-word SSA tape (`self_host/scalar_tape.dew`) and retains compressed tapes (`ds_compiler_save_tape` / `ds_compiler_load_tape`) across analysis and emission. **Do not introduce an AST** or speculative multi-pass syntax trees.
2. **Small, fast, linear footprint:**
   Source reading uses two sliding windows (`runtime/driver/scanner.dew`) and zero-allocation `(start, end)` token offset pairs (`self_host/lexer.dew`). Compile time and peak RSS should remain linear in program size (the Linux x86-64 release targets ~150 ms median and < 2 MiB peak RSS for compiling the full self-hosted compiler). Measure before and after optimization work.
3. **Self-hosted all the way down (zero Zig, zero libc on Linux):**
   Both the compiler (`self_host/`) and the production checked runtime and compiler driver (`runtime/checked/`, `runtime/driver/`) are written in Dew (`freestanding;` Dew for runtime layers). Linux executables link statically with **no libc** and no dynamic interpreter. Do not reintroduce Zig or unnecessary external runtime dependencies.
4. **Checked, bounded memory safety without a GC:**
   Dew has no garbage collector, no general-purpose heap allocator, no destructors, no unwinding, and no raw pointers in checked code. Safety rests on isolated, bounded regions (80 activation scratch slots with LIFO reclaim, 256-node immutable recursive arena, generational checked handles `Ref<T>`/`Ref<Array<T>>`, opt-in `recursive fn` depth limits, and lexically scoped `spawn`/`join` tasks). Violations deterministically **trap** (native exit code `70`).
5. **Explicitness and disciplined scope:**
   - Zero implicit numeric promotions—binary operands must match types exactly.
   - No `import` statements or module namespaces—package files share one flat scope; cross-package/host boundaries use explicit `extern` declarations and `dew.lock`.
   - Honor the intentional non-goals in [`docs/dew-syntax.md`](docs/dew-syntax.md#12-explicit-non-goals-of-this-compatibility-profile): **no traits/vtables, no closures, no derives, no implicit casts, no exceptions**. Never infer or invent syntax just because Goose or another language has it.
6. **Byte-identical parity & fixed-point discipline:**
   The self-hosted Dew compiler must reproduce itself byte for byte natively and under Wasmtime (`just check-self-host-native-rebuild`). Unintended emission drift is a bug; intentional changes must keep parity fixtures and fixed-point checks passing.

---

## 4. Repository Layout

| Path | Role |
| --- | --- |
| `self_host/` | Self-hosted Dew compiler (build order lives in `self_host/sources.txt`). |
| `compiler/` | The Goose bootstrap compiler (`build/dewdrop`, written in Goose v2026.5). |
| `runtime/checked/` | Production checked runtime written in `freestanding;` Dew (memory, references, traps, tasks, collections, streams/FS/sockets/TLS, stdlib `ds_*` intrinsics). |
| `runtime/driver/` | Freestanding Dew compiler host (CLI options, feature B-tree, sliding source windows, tape packing, `test` launcher). |
| `runtime/bench/` | Freestanding native benchmark harness for `dew bench`. |
| `runtime/linux/`, `runtime/foundation/`, `runtime/wasm/` | Minimal OS/ABI assembly, WAT adapters, and WASI 0.2 WIT interfaces. |
| `stdlib/` | 45 standard library `.dew` modules (`stdlib/README.md` and `docs/guide/05-stdlib-handbook.md`). |
| `tooling/` | Self-hosted Dew developer tooling: `dew`, `dewlink`, `dewtest`, `dewbench`, `dewfmt`, `dewbug`, the Linux package installer `dewpkg` (`tooling/dewpkg/`, host OpenSSL), and the Wasm-backed language service core (`tooling/analysis/`). |
| `dewbug/` | 100% self-hosted Dew-native debugger (DWARF/PDB/Mach-O/PE decoders, `in_tape_reter`, stdio DAP server, OS hosts). |
| `debugger/` | Frozen Python DAP debugger reference oracle (LLDB/Wasmtime). |
| `editors/vscode/` | VS Code extension (TextMate grammar, snippets, Wasm-backed LSP server, formatting, `dewbug`/LLDB debugging). |
| `scripts/` | Build, link (`link_native.py`, `link_wasm.py`, `link_wasm_js.py`), install (`install.sh`, `install.ps1`), Python env wrapper (`dew-python`), and verification scripts. |
| `fixtures/` | Language, stdlib, runtime, encoder, debug, tooling, and regression test fixtures. |
| `docs/` | Human-readable guides (`docs/README.md`, `docs/guide/`), debugging docs, and normative specs (`docs/dew-syntax.md`, `docs/runtime-foundation.md`, `docs/runtime-platform.md`, `docs/self-host.md`, `docs/ir-opcodes.md`). |
| `dew` | Top-level CLI wrapper (`./dew` compiles to stdout; `./dew build`, `./dew fmt`, `./dew test`, `./dew bench`, `./dew dump ir`). |

### Two compilers to keep straight
- **`build/dewdrop-dew` (via `./dew`):** Primary self-hosted compiler. Multi-file inputs or **seekable** stdin (pipes fail with exit `2`), writes artifact to stdout. Supports `x86_64` (AVX2/FMA/BMI v3 by default), `aarch64`, `riscv64`, `wasm32-wasi`, `wasm32-unknown`, `wasm32-js` (`wasm-js`) (+ `-fp16`), up to 32 parameters (warning above 6 on x86-64, 8 on AArch64/RV64), `spawn`/`join`, `guard`, `--test`, `--bench`, `--time-passes`, and `--debug-info=line|full` (`line` only on Wasm; not a bare boolean flag).
- **`build/dewdrop`:** Goose bootstrap compiler. Single-file `SOURCE OUTPUT` or `--check SOURCE` (defaults to native ELF, not Wasm). Enforces a 6-parameter cap and bootstrap-only reserved names (`length`, `native`, `root`, `offset`, `depth`, `ref`). Also supports inherent `impl` blocks, `for item in array`, and legacy Stage-0 `record`/`root`/`callback`/`code_*` fixtures.

---

## 5. Practical Guardrails

### Workflow, Worktrees & Git Hygiene
- **Worktree-first & PR-first:** Do non-trivial work in an isolated git worktree (`t3_worktree_handoff` / `isolation: "worktree"`), never mutating the shared main checkout concurrently with other active threads. Check `git status` and `git branch --show-current` before starting edits.
- **Squash-only PRs:** This repository enforces squash merges—always use `method: "squash"` (never merge commits or rebase merges). Prefer opening a PR so full CI and automated review run rather than pushing large compiler/runtime changes directly to `master`.
- **Checkpoint commits & wave reporting:** During long or multi-wave tasks, commit each verified wave as an atomic checkpoint and report measured numbers after each wave so progress is never lost to quota cutoffs or interrupts.
- **Scratch-file hygiene:** Never drop loose `.dew` files or `dew.json` directly into `/tmp/` (an ancestor `/tmp/dew.json` hijacks LSP discovery) or leave untracked `findings.md` files in the repo root. Always use `mktemp -d` or a subdirectory under `build/`.

### Debugging, Profiling & Timeouts
- **Dogfood `dewbug`:** Use Dewdrop's self-hosted debugger (`just dewbug`, `./build/dewbug`) for debugging Dew programs rather than reaching for `gdb` or `lldb`.
- **Always bound debugger/emulator commands with `timeout`:** Wrap `dewbug`, `gdb`, QEMU, and interactive probes with a hard timeout (e.g., `timeout 30s ...`) so a hung target or loop can never stall a session.
- **Use `--time-passes` for compiler latency:** Run `build/dewdrop-dew --time-passes ...` to profile compiler phases without `perf` or ad-hoc `gdb` loops.

### Dew, Goose & Compiler Invariants
- **Check the spec first:** Read [`docs/dew-syntax.md`](docs/dew-syntax.md) (and [`docs/runtime-foundation.md`](docs/runtime-foundation.md) for freestanding runtime work) before changing syntax, semantics, or ABI behavior.
- **Named-field & decorator syntax:** Separate struct/enum named fields, constructors (`Point::{ x: 1; y: 2 }`), and named patterns (`Point { x; y }`) with **newlines or semicolons (`;`)**, never commas. Decorators always use `#` (`#repr`, `#align`, `#non_zero`, `#section`, `#locality`, `#feature`), never `@`.
- **Goose bootstrap compatibility in `self_host/`:** Keep `self_host/` code compatible with `build/dewdrop`—avoid Goose-reserved local names (`length`, `native`, `root`, `offset`, `depth`, `ref`), respect Goose's 6-parameter cap in bootstrap-compiled functions, and mirror any new lexer tokens/keywords or driver externs in `scripts/check_bootstrap.py`.
- **Freestanding purity & safety:** Any file compiled with `freestanding;` must not introduce implicit runtime calls, checked traps, or managed allocations. Freestanding `ds_*` kernels must validate all caller-mutable `Array<U64>` header fields against actual backing capacities before dereferencing, and remember that freestanding compilation does not automatically inline private helpers on hot paths.
- **SSA constants & `OP_DEBUG` preservation:** Use named constants in `self_host/ir_opcodes.dew` (`OP_*`, `CODE_FLAG_*`, `MOD_*`) instead of raw opcode literals (`op == 4`, `op == 16`) or ad-hoc bit numbers. Every optimization pass that scans or rewrites SSA tape rows must preserve `OP_DEBUG` (`op == 16`) so `--opt=release --debug-info=full` emits byte-identical `.text` to `--opt=release`.
- **Keep `self_host/sources.txt` in sync:** If you add or rename files under `self_host/`, update `self_host/sources.txt` in exact dependency order.
- **Optimization materiality:** Do not discard substantial target runtime or code-size wins over trivial secondary noise (<0.5% compile RSS/time drift or a few bytes of `.text`). Keep reverted experiments on a branch or patch file rather than discarding them with `git checkout`.
- **Multi-agent campaigns:** Partition parallel workers by explicit disjoint path globs (separating `stdlib/`, `runtime/checked/`, and `self_host/`) to avoid cross-slice rebase collisions.
- **Never commit generated artifacts:** Keep build outputs inside `build/` and leave the working tree clean of stray scratch files.

---

## 6. Verification Gates

Pinned tools are listed in [`.mise.toml`](.mise.toml) (`mise trust && mise install`). `justfile` automatically resolves a `wasmtime`-capable Python via `scripts/dew-python` (falling back to `build/.venv`, `build/check-env`, or `uv run --with-requirements requirements-check.txt`).

> **Note on `just` recipes:** Several recipes accept variadic `*args` (`check`, `check-foundation`, `check-checked-runtime`, `check-stdlib-modules`, `check-native-ffi`, `check-ir-dump`). Always run them in **separate** `just` commands (`just check-checked-runtime && just check`), never chained in one `just` call.

```sh
just pre-pr                                    # CI-critical local meta-gate (run before opening a PR)
just self-host                                 # Rebuild build/dewdrop and fixed-point build/dewdrop-dew
just tools                                     # Build the standalone tools, including dewpkg
just check-dewpkg                              # Package contracts, resolution, install, and consumer build
just install                                   # Install self-hosted compiler + tools into ~/.dewdrop and ~/.local/bin
just test <path/to/test.dew ...>               # Run first-class Dew tests (bare `./dew test` at repo root has no sources)
./dew bench <path/to/bench.dew>                # Run first-class Dew benchmarks (bench "..." { ... })
just check-fmt                                 # Build language-service + dewfmt and run formatter suite
just check                                     # Bootstrap + golden native/Wasm checks + first-shelf stdlib
just check-bootstrap                           # Goose bootstrap parser/lexer/oracle checks (required after syntax/driver edits)
just check-foundation --dew-compiler build/dewdrop-dew  # Freestanding runtime foundation with self-hosted compiler
just check-self-host-native                    # Differential checks of self-host vs. Goose oracle
just check-self-host-native-rebuild            # Full self-rebuild & byte-identical fixed-point gate (native + Wasmtime)
just check-checked-runtime                     # Production freestanding Dew checked runtime checks
just check-stdlib-modules [fixture-groups...]  # Stdlib suite (takes fixture stems from fixtures/stdlib/, e.g. `hash` `collections`)
just check-io-net-tls-wasi2                    # Streams, sync FS, IPv4/IPv6 TCP+UDP, WASI 0.2, and host TLS
just check-scoped-tasks                        # Native worker pool + WASI serial task semantics
just check-foreign-imports                     # extern blocks and dew.lock package resolution
just check-native-ffi                          # C / Rust / foreign Zig native FFI linking checks
just check-wasm-runtime                        # WASI Preview 1 and Facet 0.1 runtime checks
just check-wasm-js                             # wasm32-js ESM + TypeScript bundle checks
just check-wide-params                         # Up to 32 function parameters & target spill warnings
just check-clobber                             # Register-clobber verifier checks
just check-spills                              # Register-spill diagnostic checks
just check-diagnostics                         # Line/column source diagnostic checks
just check-opaque-newtypes                     # Opaque ADT & thin newtype enum checks
just check-native-memory                       # Native memory, layouts, atomics, kernel profile & allocator checks
just check-ir-dump                             # Self-hosted SSA tape IR disassembler & --guards checks
just check-bench                               # First-class bench / black_box / dewbench suite
just check-cli                                 # Standalone CLI/linker/test/bench consistency checks
just check-language-service                    # TextMate grammar, Wasm-backed LSP, and formatter suite
just check-dewbug                              # 100% self-hosted dewbug debugger checks
just check-cross                               # x86-64, AArch64, and RV64 (non-RVV + explicit RVV) QEMU cross-target checks
just check-encoders                            # Standalone x86, AArch64, RV64, and Wasm encoder suites
just release-linux                             # Stripped Linux release + byte-identical output check
```
