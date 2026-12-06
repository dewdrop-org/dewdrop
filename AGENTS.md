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
| `self_host/` | The 40-file self-hosted Dew compiler (build order lives in `self_host/sources.txt`). |
| `compiler/` | The Goose bootstrap compiler (`build/dewdrop`, written in Goose v2026.5). |
| `runtime/checked/` | Production checked runtime written in `freestanding;` Dew (memory, references, traps, tasks, collections, streams/FS/sockets/TLS, stdlib `ds_*` intrinsics). |
| `runtime/driver/` | Freestanding Dew compiler host (CLI options, feature B-tree, sliding source windows, tape packing, `test` launcher). |
| `runtime/bench/` | Freestanding native benchmark harness for `dew bench`. |
| `runtime/linux/`, `runtime/foundation/`, `runtime/wasm/` | Minimal OS/ABI assembly, WAT adapters, and WASI 0.2 WIT interfaces. |
| `stdlib/` | 35 standard library `.dew` modules (`stdlib/README.md` and `docs/guide/05-stdlib-handbook.md`). |
| `tooling/` | Self-hosted Dew developer tooling: tiny standalone CLI/linker/test/bench tools (`tooling/cli/`: `dew`, `dewlink`, `dewtest`, `dewbench`), zero-AST streaming formatter (`tooling/fmt/`: `dewfmt`), and Wasm-backed language service core (`tooling/analysis/`). |
| `dewbug/` | 100% self-hosted Dew-native debugger (DWARF/PDB/Mach-O/PE decoders, `in_tape_reter`, stdio DAP server, OS hosts). |
| `debugger/` | Frozen Python DAP debugger reference oracle (LLDB/Wasmtime). |
| `editors/vscode/` | VS Code extension (TextMate grammar, snippets, Wasm-backed LSP server, formatting, `dewbug`/LLDB debugging). |
| `scripts/` | Build, link (`link_native.py`, `link_wasm.py`, `link_wasm_js.py`), install (`install.sh`, `install.ps1`), test (`test_dew.py`), bench (`bench_dew.py`), and verification scripts. |
| `fixtures/` | Language, stdlib, runtime, encoder, debug, tooling, and regression test fixtures. |
| `docs/` | Human-readable guides (`docs/README.md`, `docs/guide/`), debugging docs, and normative specs (`docs/dew-syntax.md`, `docs/runtime-foundation.md`, `docs/runtime-platform.md`, `docs/self-host.md`). |
| `dew` | Top-level CLI wrapper (`./dew` compiles to stdout; `./dew build`, `./dew fmt`, `./dew test`, `./dew bench`). |

### Two compilers to keep straight
- **`build/dewdrop-dew` (via `./dew`):** Primary self-hosted compiler. Multi-file inputs or seekable stdin, writes artifact to stdout. Supports `x86_64`, `aarch64`, `riscv64`, `wasm32-wasi`, `wasm32-unknown`, `wasm32-js` (`wasm-js`) (+ `-fp16`), up to 32 parameters, `spawn`/`join`, `--test`, `--bench`, and `--debug-info`.
- **`build/dewdrop`:** Goose bootstrap compiler. Single-file `SOURCE OUTPUT` or `--check SOURCE`. Also supports inherent `impl` blocks, `for item in array`, and legacy Stage-0 `record`/`root`/`callback`/`code_*` fixtures.

---

## 5. Practical Guardrails

- **Check the spec first:** Read [`docs/dew-syntax.md`](docs/dew-syntax.md) (and [`docs/runtime-foundation.md`](docs/runtime-foundation.md) for freestanding runtime work) before changing syntax, semantics, or ABI behavior.
- **Named-field syntax:** In Dew, struct/enum named fields, named constructors (`Point::{ x: 1; y: 2 }`), and named patterns (`Point { x; y }`) are separated by **newlines or semicolons (`;`)**, never commas.
- **Freestanding purity:** Any file compiled with `freestanding;` must not introduce implicit runtime calls, checked traps, or managed allocations.
- **Keep `self_host/sources.txt` in sync:** If you add or rename files under `self_host/`, update `self_host/sources.txt` in exact dependency order.
- **Never commit generated artifacts:** Keep build outputs inside `build/` and leave the working tree clean of stray scratch files.

---

## 6. Verification Gates

Pinned tools are listed in [`.mise.toml`](.mise.toml) (`mise trust && mise install`). Run the gates relevant to what you changed and report exact results:

```sh
just self-host                       # Rebuild build/dewdrop and build/dewdrop-dew
./dew test                           # Run first-class Dew tests (add -Dtarget=wasm32-wasi or wasm32-wasip2)
./dew bench                          # Run first-class Dew benchmarks (bench "..." { ... })
./dew fmt --check                    # Check formatting with zero-AST streaming formatter
just check                           # Bootstrap + golden native/Wasm checks + first-shelf stdlib
just check-self-host-native          # Differential checks of self-host vs. Goose oracle
just check-self-host-native-rebuild  # Full self-rebuild & byte-identical fixed-point gate
just check-checked-runtime           # Production freestanding Dew checked runtime checks
just check-stdlib-modules            # Standard library module suite (pass module names to scope)
just check-io-net-tls-wasi2          # Streams, sync FS, IPv4/IPv6 TCP+UDP, WASI 0.2, and host TLS
just check-scoped-tasks              # Native worker pool + WASI serial task semantics
just check-foreign-imports           # extern blocks and dew.lock package resolution
just check-wasm-runtime              # WASI Preview 1 and Facet 0.1 runtime checks
just check-wasm-js                   # wasm32-js ESM + TypeScript bundle checks
just check-wide-params               # Up to 32 function parameters & target spill warnings
just check-bench                     # First-class bench / black_box / ./dew bench suite
just check-fmt                       # Streaming Dew formatter suite
just check-language-service          # TextMate grammar, Wasm-backed LSP, and formatter suite
just check-dewbug                  # 100% self-hosted dewbug debugger checks
just check-cross                     # x86-64, AArch64, and RV64 QEMU cross-target checks
just check-encoders                  # Standalone x86, AArch64, RV64, and Wasm encoder suites
just release-linux                   # Stripped Linux release + byte-identical output check
```
