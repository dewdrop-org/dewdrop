# Dewdrop Debugging Guide (`dewbug`)

Dewdrop ships **`dewbug`** (`dewbug/`), a **100% self-hosted**, zero-libc Dew-native Debug Adapter Protocol (DAP) debugger compiled directly by Dewdrop (`build/dewdrop-dew`). Normal editing, building, and debugging require **no Python, no LLDB, and no external runtime dependencies**.

For internal binary formats, DAP protocol matrices, checked-runtime inspection layouts, platform host status, and resource caps, see the [Debugging Architecture & Internals](debugging-architecture.md).

---

## 1. Prerequisites & Building `dewbug`

Build the self-hosted compiler and standalone tools (including `dew` and `dewbug`):

```sh
just self-host
just dewbug
# Or install the full toolchain into ~/.dewdrop and ~/.local/bin:
just install
```

Check that `dewbug` runs cleanly (always bound target runs with `timeout` in scripts):

```sh
timeout 10s ./build/dewbug --help
```

On Linux, launching a program under `dewbug` works unprivileged under default `kernel.yama.ptrace_scope=1`. Attaching to an already-running process with `ptrace_scope=1` works for descendant processes, processes that opt in via `prctl(PR_SET_PTRACER, ...)`, or with `CAP_SYS_PTRACE` / `ptrace_scope=0`.

---

## 2. Building Debuggable Dew Programs

Compile and link a debug executable directly with `dew build`:

```sh
# Full debug symbols + checked-runtime inspection (recommended for local debugging)
./dew build --opt=debug --debug-info=full --debug-runtime=inspect -o build/debug/app src/main.dew

# Release machine code with full DWARF 5 metadata (byte-identical .text to --debug-info=none)
./dew build --opt=release --debug-info=full --debug-runtime=off -o build/release/app src/main.dew

# Normalize recorded source paths for reproducible builds or moved checkouts
./dew build --opt=debug --debug-info=full --debug-runtime=inspect \
  --debug-prefix-map "$PWD=/workspace" -o build/debug/app src/main.dew
```

### Debug Profile Flags

| Flag | Values | Meaning |
| --- | --- | --- |
| `--opt` | `debug` \| `release` | `debug` disables source-erasing transforms while keeping operand normalization and control-flow checks; `release` preserves exact release codegen (`BUILD-04`). |
| `--debug-info` | `none` \| `line` \| `full` | `-g` is shorthand for `--debug-info=full`. `line` emits line tables and frame unwind rules; `full` adds lexical scopes, binding locations, type tables, and source fingerprints. |
| `--debug-runtime` | `off` \| `inspect` | `inspect` links the checked-runtime inspection descriptor (`DEWRT001`), checked-fault hook (`dd_debug_checked_fault`), and scoped-task registry. |
| `--debug-prefix-map` | `OLD=NEW` | Repeatable. Longest matching component prefix wins; first option wins ties. |

### Split-Symbol Bundles (`dew debug --bundle`)

To publish a stripped executable paired with a verified companion `.debug` file (native `dew debug --bundle` currently supports `linux-*` ELF64 platforms):

```sh
./dew debug --bundle --platform linux-x86_64 \
  --source fixtures/debug/native/main.dew \
  --source fixtures/debug/native/bump.dew \
  --debug-runtime inspect \
  --debug-prefix-map "$PWD=/workspace" \
  --bundle --output build/debug/demo-bundle.zip
```

The leading `--bundle` right after `dew debug` selects bundle-builder mode (otherwise `dew debug` forwards arguments directly to `dewbug`); replace the trailing `--bundle` with `--directory` to emit the executable and companion symbols into a new directory rather than a `.zip` archive.

---

## 3. VS Code Extension (`editors/vscode/`)

The official VS Code extension (`dewdrop.dewdrop-lang`) invokes native `dew build` and `dewbug` directly with zero Python or LLDB.

### Quick Start

1. Open a Dew workspace (or launch a development window from this checkout with `code --extensionDevelopmentPath=editors/vscode .`).
2. Click the **Play (▶)** button on any `.dew` file (or press **`F5`**) to run `Dewdrop: Debug Project`. The extension saves modified project files, runs `dew build --opt=debug --debug-info=full --debug-runtime=inspect`, and launches `dewbug`.
3. Additional palette and toolbar commands include `Dewdrop: Run Project`, `Dewdrop: Run Project (Release)`, `Dewdrop: Build`, `Dewdrop: Build Project (Release)`, `Dewdrop: Only Perform Proofs`, `Dewdrop: Build with Proofs`, `Dewdrop: Build and Optimize with Proofs`, `Dewdrop: Compile Project (Wasm)`, `Dewdrop: Run Tests`, and `Dewdrop: Run Benchmarks`.

### `launch.json` Configurations

**Launch (build before debugging):**

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Debug Dew (dewbug)",
      "type": "dewdrop",
      "request": "launch",
      "build": true,
      "sources": [
        "${workspaceFolder}/fixtures/debug/native/main.dew",
        "${workspaceFolder}/fixtures/debug/native/bump.dew"
      ],
      "program": "${workspaceFolder}/build/debug/loop",
      "cwd": "${workspaceFolder}",
      "runtimeInspection": true,
      "stopOnEntry": false
    }
  ]
}
```

**Attach to a running native Dew process** (omit `processId` to prompt interactively for a PID in VS Code, or specify an explicit integer PID):

```json
{
  "name": "Attach to Dew (dewbug)",
  "type": "dewdrop",
  "request": "attach",
  "program": "${workspaceFolder}/build/debug/loop",
  "stopOnEntry": true,
  "sourceMap": [["/dew-build/sources", "${workspaceFolder}/src"]]
}
```

### Key Configuration Properties

| Property | Scope | Description |
| --- | --- | --- |
| `program` | Launch & Attach | Linked native Dew executable. (`.wasm` binaries are rejected; see [Debugging Architecture](debugging-architecture.md#6-platform-host-status-matrix).) |
| `args` / `cwd` / `env` | Launch | Optional CLI argument array (`string[]`), working directory (`string`), and environment overrides (`{ KEY: "val" \| null }` where `null` unsets `KEY`). Preserved across DAP `restart`. |
| `build` / `sources` | Launch | Build listed `.dew` files via native `dew build` before launch (unless `preLaunchTask` is set). |
| `runtimeInspection` | Launch | Defaults to `true` (`--debug-runtime=inspect`). Set `false` for `--debug-runtime=off`. |
| `symbols` | Launch & Attach | Explicit companion `.debug` / `.dSYM` / `.pdb` path, verified against the executable's build identity. |
| `sourceMap` | Launch & Attach | Ordered `[recordedPrefix, localDir]` pairs mapping normalized build paths back to workspace directories. |
| `allowModifiedSources` | Launch & Attach | Defaults to `false`. When a local source file's 64-bit FNV-1a hash differs from `.debug_dew_sources`, `dewbug` warns and blocks `source` reads unless set to `true`. |
| `dewbug` / `compiler` / `dewdropRoot` | Launch & Attach | Optional explicit paths to `dewbug`, `dewdrop-dew`, or a Dewdrop checkout/install directory. When `dewdropRoot` is set, `<dewdropRoot>/build/` is checked before `PATH` and `~/.dewdrop`. |

---

## 4. Walkthroughs with Repository Fixtures

### 4.1 Multi-File Stepping, Locals & Caller Frames

```sh
./dew build --opt=debug --debug-info=full --debug-runtime=inspect \
  -o build/tutorial/demo \
  fixtures/debug/native/main.dew fixtures/debug/native/bump.dew
```

1. Set a breakpoint at `fixtures/debug/native/main.dew:6` (`let total = total + 1u32`) or line 7 (`bump(total)`).
2. At `main.dew:6` on the first iteration: `Locals` shows `total = 7`, `index = 0`.
3. Step Over (`F10`) to line 7: the shadowed inner `total` becomes `8`.
4. Step Into (`F11`) enters `bump` at `fixtures/debug/native/bump.dew:2` (`Arguments`: `input = 8`; `doubled` is not visible before initialization). Select the caller frame (`caller` at `main.dew:7`) to confirm `total = 8` stays intact across the call.
5. Step Over (`F10`) to `bump.dew:3`: `doubled = 16`; watch expression `doubled + 1u32` evaluates to `17` without running target code.
6. Step Out (`Shift+F11`) returns to `main.dew`; continuing exits with status `75`.

### 4.2 Checked Arrays, `&T`, and Aggregates

```sh
./dew build --opt=debug --debug-info=full --debug-runtime=inspect \
  -o build/tutorial/runtime_values \
  fixtures/debug/native/runtime_values.dew
```

- Break at `runtime_values.dew:2` (or after the loop pushes 140 elements):
  - `data` (`&Array<U64>`) reports exact length and pages lazily (at most 256 elements per page) without copying the whole array.
  - Watch expression `data[1] + first` evaluates to `9223372036854775851` using exact 64-bit unsigned arithmetic in `dewbug`'s read-only evaluator (`in_tape_reter`).
  - Even after `data.push(...)` relocates backing storage, generational handles (`first: &U64`) resolve cleanly through `DEWRT001` without executing target code.
- For `fixtures/debug/native/aggregates.dew` (breakpoint at line 19):
  - `DEWTYP01` layouts expand `Point { ... }`, active enum variants (`Choice::Found(...)`, `Choice::Missing`), nested structs (`payload.choice.point.position`), and tuples (`product.0`, `product.1`).

### 4.3 Scoped Tasks (`spawn` / `join`)

```sh
./dew build --opt=debug --debug-info=full --debug-runtime=inspect \
  -o build/tutorial/tasks \
  fixtures/debug/native/tasks.dew
```

- Break at `tasks.dew:17` (`let child = spawn branch(23u32)`): **Step Into Targets** (`stepInTargets`) discovers `Enter spawned task branch`.
- Break at `tasks.dew:19` (after `join`): open the **Dew Tasks** view (`dewdrop/tasks`) to inspect logical task IDs (`id`, `parentId`, `enclosingId`), states (`queued`, `running`, `completed`, `joined`, `failed`), inputs, results (`42`), and spawn locations from both active seqlock slots and the 128-entry joined history ring.
- Clicking a running task invokes `dewdrop/selectTask` to select its live frame (joined or non-running tasks cleanly report that they have no live frame).

### 4.4 Checked Failure Traps & Multi-Threaded `spawn` Targets

Whenever the `dewChecked` exception filter is enabled (default `true`; toggled via `setExceptionBreakpoints`), `dewbug` automatically stops **before** `exit(70)` on every checked Dew trap (bounds, null, division-by-zero, overflow, assertion):

- With `--debug-runtime=inspect`, `dewbug` arms `dd_debug_checked_fault`.
- With `--debug-runtime=off`, `dewbug` arms the exported `checked_trap` entrypoint (falling back to `dd_numeric_trap`, `dd_alignment_trap`, and `dd_os_exit(70)` on legacy binaries).
- On Linux, `dewbug` traces cloned `spawn`/`join` worker threads (`PTRACE_O_TRACECLONE`), synchronizes sibling threads on stops, reports all live threads in `threads`, and supports per-thread `stackTrace`, breakpoints, and trap stops inside worker threads.
- On `fixtures/debug/native/failure.dew`, execution stops before exit at the failing assertion (`input = 41`, `before = 42`).
- `exceptionInfo` reports `exceptionId: "dew.checked.38"` with the exact message from `runtime/checked/messages.txt` (`trap: assertion failed`). Native signals report `native.<sig>` (e.g., `native.11` for `SIGSEGV`).
- Continuing from the hook runs the normal checked trap message and exits with status `70`.

For quick terminal diagnosis without a DAP client (for example, capturing a backtrace from a CLI invocation that traps):

```sh
timeout 30s ./build/dewbug run [--break FILE:LINE] [--break-fn NAME] [--cwd DIR] [--] ./build/app arg1 arg2
```

### 4.5 Optimized Builds (`--opt=release --debug-info=full`)

```sh
./dew build --opt=release --debug-info=full --debug-runtime=off \
  -o build/tutorial/optimized \
  fixtures/debug/native/optimized.dew
```

Release debug builds emit byte-identical executable sections to `--debug-info=none` (`BUILD-04`) while preserving:
- Compile-time constants (`DW_OP_implicit_value` / `DW_OP_constu` + `DW_OP_stack_value`).
- Split 64-bit values (`DW_OP_piece`) reconstructed from register/constant halves.
- Nested `DW_TAG_inlined_subroutine` call stacks.
- Honest `<unavailable: ...>` reporting for optimized-out or clobbered bindings.

### 4.6 Debugging the Self-Hosted Compiler (`self_host/`)

Build a debuggable `dewdrop-dew` that retains original `self_host/` paths:

```sh
build/dew self-host linux-x86_64 build/debug/dewdrop-dew \
  --compiler build/dewdrop-dew --opt debug --debug-info full --debug-runtime inspect
```

Set breakpoints directly in `self_host/40_driver/module.dew` (or any other `self_host/` file) and inspect compiler state with `dewbug`.

---

## 5. Watches, Breakpoints & Read-Only Contract

- **Expression evaluator (`in_tape_reter`):** Supports source identifiers, `Unit`, `Bool`, `U8`/`I8`/`I16`/`U16`/`I32`/`U32`/`I64`/`U64`/`F16`/`F32`/`F64` literals and exact Dew arithmetic (sharing scalar semantics with `--prove` via `self_host/00_schema/eval_semantics.dew`), shifts, `**`, explicit casts (`U32(x)`, `I64(x)`), short-circuit `&&` / `||`, `.field` and nested tuple `.0.1` access, checked `[index]` array indexing, and expandable aggregate/array handles.
- **Hit conditions & logpoints:** Hit conditions accept `N` (exact), `>=N` (at least), or `%N` (every Nth hit). Logpoints interpolate `{expr}` placeholders without stopping execution.
- **Function & generic breakpoints:** `setFunctionBreakpoints` binds all matching concrete generic specializations; `dewdrop/breakpointInstances` lists resolved instances for a logical breakpoint ID.
- **Strictly read-only non-goals:** `dewbug` never mutates target memory or calls target functions during evaluation. `setVariable`, `writeMemory`, data watchpoints, `restartFrame`, `stepBack`, and `gotoTargets` remain explicitly disabled (`false` in DAP capabilities).

---

## 6. Verification Commands

```sh
just dewbug                              # Build standalone zero-libc build/dewbug
just check-dewbug                        # Full self-test, 24 live DAP sessions, `dewbug run` CLI, Wasm offline suite, cross-link & BUILD-04 audit
just check-language-service              # Grammar, LSP, formatter, and zero-Python extension assertions
just check-vsix                          # Package and verify deterministic dewdrop-vscode.vsix
```
