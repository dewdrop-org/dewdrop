# Dewdrop Debugging Tutorial

This guide walks through complete, verified Dew debugging workflows using real fixtures from this repository and their exact expected stops and values.

## Prerequisites

1. A built Dewdrop compiler (`build/dewdrop-dew`, built via `just self-host`, or an extracted `--with-debug-tools` release archive).
2. Pinned LLVM/LLDB **23.1.3** with Python bindings and `llvm-objcopy`/`llvm-dwarfdump` on `PATH`.
3. Verify the debugger engine before starting:
   ```sh
   python3 -m debugger.adapter --check-engine
   # Expected output contains: lldb version 23.1.3
   ```

On Linux, attaching to an already-running process with `ptrace_scope=1` works for descendant processes or with `CAP_SYS_PTRACE` / `ptrace_scope=0`. Launch sessions work unprivileged under default `ptrace_scope=1`.

---

## 1. End-to-End Native Workflow (Source, Stepping, Locals, Caller Frames)

This walkthrough uses the two-file fixture `fixtures/debug/native/main.dew` and `fixtures/debug/native/bump.dew`:

### Step 1: Build with full debug info and runtime inspection

```sh
python3 scripts/build_debug.py \
  --compiler build/dewdrop-dew \
  --platform linux-x86_64 \
  --source fixtures/debug/native/main.dew \
  --source fixtures/debug/native/bump.dew \
  --opt debug \
  --debug-info full \
  --debug-runtime inspect \
  --output build/tutorial/demo
```

### Step 2: Configure VS Code (`type: "dewdrop"`)

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Debug Dew tutorial",
      "type": "dewdrop",
      "request": "launch",
      "program": "${workspaceFolder}/build/tutorial/demo",
      "cwd": "${workspaceFolder}",
      "args": [],
      "stopOnEntry": false,
      "breakOnCheckedTrap": true,
      "debugRuntime": "required"
    }
  ]
}
```

### Step 3: Expected stops and values

1. **Set a breakpoint** at `fixtures/debug/native/main.dew:7` (`let total: U32 = bump(seed)`).
2. **Start debugging:** Execution stops at `main.dew:7`.
   - `Locals`: `seed = 7` (`U32`); `total` is not yet in scope until its initializer completes.
3. **Step Into (`F11`):** Enters `bump` at `fixtures/debug/native/bump.dew:2`.
   - `Arguments`: `input = 7` (`U32`).
   - **Select caller frame (`main` at `main.dew:7`):** `seed = 7` remains intact across the call boundary.
   - Return to active frame `bump`.
4. **Step Over (`F10`):** Moves to `bump.dew:3`.
   - `Locals`: `doubled = 14` (`U32`).
   - Watch expression `doubled + 1u32` evaluates to `15` (`U32`) using the read-only Dew evaluator (no target execution).
5. **Step Out (`Shift+F11`):** Returns to `main.dew` after `bump` completes.
   - `total = 15` (`U32`).
6. **Continue (`F5`):** Program exits normally with exit status `75`.

---

## 2. Inspecting Checked Arrays and References Without Target Execution

Build `fixtures/debug/native/runtime_values.dew` with `--debug-runtime inspect`:

```sh
python3 scripts/build_debug.py \
  --compiler build/dewdrop-dew \
  --platform linux-x86_64 \
  --source fixtures/debug/native/runtime_values.dew \
  --debug-runtime inspect \
  --output build/tutorial/runtime_values
```

1. **Set a breakpoint** at `fixtures/debug/native/runtime_values.dew:8` (`let current = data[2]`) after the loop has pushed 140 elements onto the `Ref<Array<U64>>`.
2. **Expected values at line 8:**
   - `previous = 42` (`U64`)
   - `index = 140` (`U32`)
   - `data`: `Ref<Array>` reporting `indexedVariables = 142` (paged lazily without copying the entire array)
   - `data[0] = 42`, `data[1] = 9223372036854775809` (exact 64-bit unsigned integer), `data[2] = 18446744073709551614`
   - `first`: `Ref<U64>` — because `data.push(...)` relocated the backing storage while preserving slot generation and identity, `first` resolves cleanly through the checked runtime descriptor without executing target code.
3. **Continue:** Exits with status `42`.

---

## 3. Inspecting Scoped Tasks and Worker Threads

Build `fixtures/debug/native/tasks.dew` with `--debug-runtime inspect`:

```sh
python3 scripts/build_debug.py \
  --compiler build/dewdrop-dew \
  --platform linux-x86_64 \
  --source fixtures/debug/native/tasks.dew \
  --debug-runtime inspect \
  --output build/tutorial/tasks
```

1. Stop on a `let handle = spawn worker(...)` statement.
2. **Step Into Targets** offers `Enter spawned task worker`, which follows task publication (`dd_debug_task_announced` -> `dd_debug_task_entry`) and lands on the first user statement of `worker`, whether scheduled on a native worker thread or run inline on the owner thread.
3. Open the **Dew Tasks** view (backed by `dewdrop/tasks`) to inspect physical native threads separately from logical Dew tasks (`id`, `parentId`, `enclosingId`, `state`: `queued` / `running` / `completed` / `joined`, `input`, `result`, and spawn source location).
4. Select a live task (`dewdrop/selectTask`) to jump directly to its owning native thread and frame.
5. **Step Out** at a task root stops at logical task completion rather than dropping into raw worker-pool internals.

---

## 4. Split Symbols, Source Remapping, and Source Fingerprints

Build a stripped executable plus a verified companion `.debug` bundle with normalized source prefixes:

```sh
python3 scripts/build_debug.py \
  --compiler build/dewdrop-dew \
  --platform linux-x86_64 \
  --source fixtures/debug/native/main.dew \
  --source fixtures/debug/native/bump.dew \
  --debug-runtime inspect \
  --debug-prefix-map "$PWD=/workspace" \
  --bundle \
  --output build/tutorial/demo-bundle.zip
```

When launching the stripped binary after extracting the archive:

- The debugger matches the companion `.debug` (Linux), `.dSYM` (macOS), or `.pdb` (Windows) by build ID / UUID before loading symbols. You may also pass an explicit `"symbols": "/path/to/demo.debug"` in `launch.json`; mismatched or missing symbol files fail fast with a clear error.
- Use `"sourceMap": [["/workspace", "${workspaceFolder}"]]` to map normalized build paths back to local files.
- Each `.dew` file's 64-bit FNV-1a fingerprint is stored in `.debug_dew_sources` (`DEWSRC01`). If a local source file was modified after the build, the debugger emits a console warning, marks the source as modified since build, and blocks `source` reads unless `"allowModifiedSources": true` is explicitly configured.

---

## 5. Debugging Optimized Builds (`--opt=release --debug-info=full`)

Metadata-only release builds emit **byte-identical** executable instructions compared to `--opt=release --debug-info=none`, while preserving constants, register/stack location ranges, split 64-bit pieces (`DW_OP_piece`), and nested inlined call chains:

```sh
python3 scripts/build_debug.py \
  --compiler build/dewdrop-dew \
  --platform linux-x86_64 \
  --source fixtures/debug/native/optimized.dew \
  --opt release \
  --debug-info full \
  --debug-runtime off \
  --output build/tutorial/optimized
```

At `fixtures/debug/native/optimized.dew`:
- Constant locals (such as `tag = 42` and `wide = 0x1122334455667788`) report their exact values via `DW_OP_implicit_value` / `DW_OP_constu` + `DW_OP_stack_value`.
- Eliminated `u32_pair` / `Join64` locals reconstruct their full 64-bit value from live register/constant halves via `DW_OP_piece`.
- Dead or optimized-out bindings (such as `unused_dead`) appear honestly as `<unavailable: no location, value may have been optimized out>` rather than showing stale register contents.
- Nested inlined helpers appear in the call stack with original `DW_TAG_inlined_subroutine` call-site lines.

---

## 6. Debugging the Self-Hosted Dew Compiler (`self_host/`)

Build a debuggable native `dewdrop-dew` that retains original `self_host/*.dew` file paths:

```sh
python3 scripts/build_self_host.py \
  --dew-compiler build/dewdrop-dew \
  --opt debug \
  --debug-info full \
  --debug-runtime inspect \
  linux-x86_64 \
  build/tutorial/dewdrop-debug
```

Launch `build/tutorial/dewdrop-debug` under Dew DAP with arguments `["-Dtarget=x86_64", "-Dos=linux", "fixtures/debug/p0/scalar.dew"]` and a breakpoint at `self_host/module.dew:1064`:
- Execution stops inside `compile_module` at `self_host/module.dew:1064` (never in a concatenated temporary file).
- Inspect `target_id`, `opt_level`, `debug_info`, and the checked `module` array directly.
- Step into `index_symbols` and view the caller chain `index_symbols -> compile_module -> main -> dd_main`.

---

## 7. Wasmtime 51.0.1 WASI Debugging

Build a debuggable linked core Wasm/WASI module:

```sh
python3 scripts/build_debug.py \
  --compiler build/dewdrop-dew \
  --platform wasm32-wasi \
  --source fixtures/debug/p0/scalar.dew \
  --opt debug \
  --debug-info full \
  --debug-runtime inspect \
  --output build/tutorial/scalar.wasm
```

Launch with `"program": "${workspaceFolder}/build/tutorial/scalar.wasm"` and `"wasmtime": "/path/to/wasmtime"` (pinned Wasmtime 51.0.1). Source breakpoints, scalar/checked locals, multi-memory inspection (`dewdrop/wasmMemories`, `dewdrop/readWasmMemory`), checked failures, and serial task views work through the same Dew DAP adapter.

---

## 8. Clean-Install Archive Workflow

To package and run the compiler and debugger outside a repository checkout:

```sh
python3 scripts/package_release.py build/dewdrop-dew build/dewdrop-debug-tools.zip --with-debug-tools
unzip build/dewdrop-debug-tools.zip -d /tmp/dewdrop-installed
cd /tmp/dewdrop-installed
python3 -m debugger.adapter --check-engine
python3 scripts/check_debug_bundle.py --compiler ./dewdrop
```
