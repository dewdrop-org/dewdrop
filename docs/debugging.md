# Source debugging on Linux x86-64

The [Dew DAP service and VS Code extension](dew-debugger.md) add watches,
compound values, and task inspection. The commands below use stock LLDB and
lldb-dap to exercise the first slice directly.

The [platform evidence and symbol package guide](debugging-platforms.md)
records the current AArch64, RV64, macOS and Windows verification.

Build the Dew-written compiler with `just self-host`. Install the matching LLVM 23.1.3 LLDB and lldb-dap tools. The [P0 toolchain record](debugging-p0.md) gives the versions and Linux launch settings used by the tests.

## Build and run in LLDB

```sh
python3 scripts/build_debug.py \
  --compiler build/dewdrop-dew --platform linux-x86_64 \
  --source fixtures/debug/native/main.dew --source fixtures/debug/native/bump.dew \
  --debug-runtime off --output build/debug/loop
lldb build/debug/loop
```

Use `--compiler build/dewdrop --compiler-kind bootstrap` to build the same program with the Goose bootstrap. The wrapper treats a compiler path as a Dew driver unless told to use the bootstrap invocation. Full application information is the default. `--debug-info line` selects source lines and frame rules. Repeat `--debug-prefix-map OLD=NEW` to record mapped source paths.

The wrapper builds an application and a compatible checked runtime with debug optimization and runtime inspection off. The runtime carries lines and call-frame rules. Application full mode adds scalar binding locations. The linker converts each compiler's private records to relocatable DWARF 5 before linking, then embeds a GNU build ID in the executable. The wrapper publishes the executable after verifying that the debug sections and build ID are present.

```text
(lldb) settings set target.disable-aslr false
(lldb) breakpoint set --file main.dew --line 6
(lldb) run
(lldb) frame variable
(lldb) next
(lldb) step
(lldb) thread backtrace
(lldb) frame select 1
(lldb) frame variable total
(lldb) frame select 0
(lldb) finish
(lldb) next
(lldb) continue
```

On the first stop at line 6, the outer `total` is 7 and `index` is 0. Stepping to line 7 introduces the inner `total` with value 8. Step into `bump.dew` and inspect its `input`, which is 8. The caller frame can still show its inner `total`, also 8. After `finish`, stock LLDB stops at the suspended call site. Advance once to reach line 9 and inspect `bonus = 17` and the outer `total = 7`. Continue to line 6 again to see `total = 24` and `index = 1`. The process exits with status 75.

Use LLDB's `frame variable` and VS Code's Variables view for read-only inspection. Both compilers emit signed and unsigned scalars, Boolean and Unit values, and SIMD lanes at source stops. The Linux tests exercise exact 64-bit values, binary16 lanes, assignment timing, caller values, and variant and tuple layout. Stock LLDB shows compound checked values as typed handles. Enable runtime inspection to use the checked-failure and task hooks from LLDB. [Linux runtime inspection](debugging-runtime.md)

## VS Code

Install the official LLDB DAP extension. Open the repository folder as the workspace. Add the following workspace setting to allow gutter breakpoints in Dew files while the Dew extension is pending.

```json
{
  "debug.allowBreakpointsEverywhere": true
}
```

Use this task in `.vscode/tasks.json`.

```json
{
  "version": "2.0.0",
  "tasks": [
    {
      "label": "dewdrop: build debug",
      "type": "process",
      "command": "python3",
      "args": [
        "scripts/build_debug.py",
        "--compiler", "build/dewdrop-dew",
        "--platform", "linux-x86_64",
        "--source", "fixtures/debug/native/main.dew",
        "--source", "fixtures/debug/native/bump.dew",
        "--output", "build/debug/loop"
      ],
      "options": { "cwd": "${workspaceFolder}" },
      "problemMatcher": []
    }
  ]
}
```

Use this configuration in `.vscode/launch.json`. Set a breakpoint on line 6 of `fixtures/debug/native/main.dew` before launching.

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Debug Dew loop",
      "type": "lldb-dap",
      "request": "launch",
      "program": "${workspaceFolder}/build/debug/loop",
      "cwd": "${workspaceFolder}",
      "stopOnEntry": false,
      "initCommands": ["settings set target.disable-aslr false"],
      "preLaunchTask": "dewdrop: build debug"
    }
  ]
}
```

## Check the slice

Run `python3 scripts/check_native_debug.py` with both compilers built. The fixture is tested through the real build wrapper, independent DWARF validation, LLDB, and the stock DAP transport. It covers pre-initialization state, shadowing, caller locals, cross-file stepping, successive loop iterations, and output publication on build failure. The VS Code configuration uses the same adapter and remains to be exercised in an editor smoke test.

The first slice uses Linux x86-64 and `--opt=debug`. Optimized static information, native attach qualification, remaining native targets, the Dew-specific service, and Wasmtime are subsequent packages.

### P2 qualification commands

| Command | Coverage |
| --- | --- |
| `goose++ check compiler/dewdrop.goose` | Bootstrap type check |
| `just self-host` | Builds both qualifying compilers |
| `python3 scripts/check_native_debug.py` | Independent DWARF verification, stock LLDB and lldb-dap, and atomic publication for both compilers |
| `python3 scripts/check_debug_model.py --baseline-build build/debug-p0/release-baseline/build` | 24 byte comparisons against the baseline, six debug-optimization executions, and source and tape checks |
| `python3 scripts/check_debug_probe.py` | P0 debugger and toolchain control |
| `just check-output-parity` | Bootstrap bytes on the five existing targets |
| `just check` | Encoder, H01–H16, reference syntax, and standard library checks |
| `just check-self-host-native-rebuild` | Native self-host fixed point and native application regression checks |
| `just check-scoped-tasks` | Existing scoped-task target matrix |
| `just check-wasm-runtime` | Existing Wasm runtime and self-host fixed point |

LLDB and lldb-dap both qualified at version 23.1.3. Two compiler issues surfaced during implementation. The emitter initially placed a loop exit before the loop body, which made an outer value unavailable during the body. Debug emission now keeps the block order from the parsed tape. The initial contiguous lifetime encoding also encountered overlapping intervals in runtime source. The P2 runtime build uses line and unwind information while the application fixture qualifies full scalar locations.

### P3 value checks

`python3 scripts/check_native_values.py` checks Debug profile values through
stock LLDB and lldb-dap. It checks assignment boundaries, returning through a
callee that uses several registers, branch-local visibility, vectors and exact
integer values. It also checks disjoint range construction and empty location
lists in the metadata model.

`python3 scripts/check_native_aggregates.py` checks the type tables and raw
handle locations. It uses lldb-dap's read-only memory request on a task-free
fixture and compares the packed bytes at a source breakpoint with the emitted
layout. It covers nested structures, the active enum payload, a tuple,
destructured and pattern bindings, and rejection of an invalid tag in a host
copy. Runtime-wide context discovery and checked-reference validation are P4.

Source anchors now distinguish the branch and outer binding in the runtime
lifetime case found in P2. Full-value DWARF for both runtime objects verifies
independently. The debug wrapper continues to build the runtime with lines and
unwind by default.
