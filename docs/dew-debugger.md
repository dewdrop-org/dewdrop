# Dew debugger on Linux x86-64

Build the compiler with `just self-host` and use LLVM 23.1.3's LLDB Python
bindings. Run `python3 -m debugger.adapter --check-engine` from the Dewdrop
checkout to check that they load under your selected Python interpreter.

## Native archive

Use the release packager to include the Dew debugger, editor extension,
runtime sources, and debugger fixtures with the native compiler.

```sh
python3 scripts/package_release.py build/dewdrop-dew build/dewdrop-debug-tools.zip --with-debug-tools
unzip build/dewdrop-debug-tools.zip -d dewdrop-debug-tools
cd dewdrop-debug-tools
python3 -m debugger.adapter --check-engine
```

Install the debugger and linker tools on the machine that will run the
archive. Open the extracted directory with the VS Code command below and
set `"compiler": "${workspaceFolder}/dewdrop"` in the launch configuration.

For an RV64 Bootstrap compiler archive, pass `--compiler-kind bootstrap` to
`scripts/package_release.py`. Use the same compiler kind with
`scripts/build_debug.py` and select `--platform linux-riscv64`. Scoped tasks
remain unsupported on RV64. [Platform test evidence](debugging-platforms.md)

### Windows LLDB server

The Windows debugger uses the LLVM 23.1.3 client and Python bindings with a
separately built `lldb-server.exe`. This server labels the Windows loader
breakpoint and releases LLDB's thread suspensions on detach so an
independently started program can continue.

Build the server on Linux x86-64 with Clang, CMake, Ninja, `curl`, and `patch`.
Use `aarch64` for native Windows on ARM.

```sh
bash scripts/build_windows_debug_server.sh x86_64 build/windows-debug-server
```

On Windows, set `LLDB_DEBUGSERVER_PATH` to the absolute path of the resulting
`lldb-server.exe` before launching VS Code or LLDB. A Windows compiler archive
can include the server and its licenses. The Dew VS Code extension picks up
the bundled server automatically from the extracted archive.

```powershell
python scripts/package_release.py dewdrop.exe dewdrop-debug-tools.zip --windows --with-debug-tools --windows-debug-server C:\path\to\windows-debug-server
$env:LLDB_DEBUGSERVER_PATH = 'C:\path\to\dewdrop-debug-tools\debugger\llvm\lldb-server.exe'
python -m debugger.adapter --check-engine
```

## VS Code

Open the checkout with `code --extensionDevelopmentPath=editors/vscode .`.
Choose **Debug Dew with inspection** in Run and Debug. Set `sources` to the
application's original Dew files. The extension runs a build task, links the
executable, and hands it to the Dew service. The build terminal retains
compiler and linker diagnostics. A launch configuration can also name an
existing executable and a separate `preLaunchTask`.

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Debug the Dew loop",
      "type": "dewdrop",
      "request": "launch",
      "build": true,
      "sources": [
        "${workspaceFolder}/fixtures/debug/native/main.dew",
        "${workspaceFolder}/fixtures/debug/native/bump.dew"
      ],
      "program": "${workspaceFolder}/build/debug/loop",
      "runtimeInspection": true
    }
  ]
}
```

For attach, use `"request": "attach"`, the linked executable as `program`,
and the process ID as `processId`. An omitted process ID opens a prompt. The
running executable must match the selected build identity. A copy with the
same identity also works. Linux process ownership and ptrace permissions
apply. The extension selects the
compiler, Python interpreter, and LLDB path through the corresponding launch
options. `dewdropRoot` identifies the checkout or installation when the
extension lives outside it.

For launch, supply `args` as an array and `cwd` as the program's working
directory. `env` overrides inherited values. Set an entry to `null` to
remove it. Windows compares environment names case-insensitively.

For a build that records a different source root, add `sourceMap` to the
launch or attach configuration. Supply pairs in order, with the prefix
recorded in the executable first and the directory in the debugger's
workspace second. VS Code resolves relative local directories in that
workspace. A DAP client can use an absolute local directory or a path
relative to the launch working directory or attach executable's directory.
Paths LLDB has already resolved within a listed local directory stay local.
[LLDB DAP source mapping](https://lldb.llvm.org/use/lldbdap.html#common-configurations)

```json
{
  "sourceMap": [["/dew-build/sources", "${workspaceFolder}/src"]]
}
```

Set Dew breakpoints in the gutter. The Variables and Watch panes read source
bindings from the selected frame. Checked arrays expose paged elements.
Expand a variant to see its tag and active payload. The Dew Tasks view lists
logical tasks and their relationships. Clicking a running task selects its
native frame in the service and opens that source location. Use **Step Into
Targets** when paused on a spawn statement to follow its child task. When
several statements share a line, advance to the spawn first. An unrelated
stop cancels the pending task step.

## Command line

Use the same inspection build with stock LLDB. Load the supplied inspector
commands and use ordinary LLDB source breakpoints and stepping.

```text
(lldb) command script import debugger/lldb_commands.py
(lldb) settings set target.disable-aslr false
(lldb) run
(lldb) dew values
(lldb) dew eval data[1] + first
(lldb) dew tasks
```

`dew values` and `dew eval` use the selected native frame. The ordinary
`frame variable` workflow remains available for the static debug profile.
For rebased source paths in LLDB, use `settings set target.source-map`
with the recorded prefix followed by the local directory.
The [runtime contract](debugging-runtime.md) describes the pre-exit checked
failure breakpoint and task boundary symbols.

## Watches, conditions, and logpoints

The evaluator handles source names, numeric and Boolean values, grouping,
field and array access, and Dew scalar operators. Debugger-side numeric
conversions use `U32(value)`, `I64(value)`, or another scalar type name.
Evaluation is bounded and read-only. Target function calls, assignments,
and debugger-driven memory changes are outside the supported expression
subset. Use `&&` and `||` to short-circuit reads.

Breakpoint hit conditions accept `N` for an exact hit count, `>=N` for a
minimum, or `%N` for every Nth hit. Logpoints interpolate expressions inside
braces. A failed condition reports a stop. A failed logpoint interpolation
prints an error in that placeholder. An independently satisfied breakpoint
at the same location remains visible.

Source breakpoints bind to executable locations on the requested line.
Pending breakpoints update when a matching module loads. Run
`:breakpoints` in the VS Code Debug Console to see the resolved locations
and parameter types of generic instances. DAP clients can page through a
single breakpoint's locations with `dewdrop/breakpointInstances`.

Statement stepping visits each executable action on a shared source line,
including successive loop iterations and the next caller action after a
return. Explicit line stepping groups the actions on that line. User
breakpoints and exceptions can interrupt either mode. On an interruption
the adapter discards its pending step before accepting another resume
request. [LLDB stepping plans](https://lldb.llvm.org/use/tutorial.html#controlling-your-program)

Restart launches a new process with the session's breakpoint definitions
and fresh hit counts, frames and values. Normal disconnect from an attached
session is intended to preserve the target. On Linux x86-64 and Windows
x86-64 under Wine, losing the editor connection ended a session-owned target
through normal cleanup. Forcibly terminating the adapter released the trace
and resumed the stopped target in the Linux test. Under Wine, forced
termination also ended the target, including when it was independently
launched and attached. Native Windows and macOS crash behavior remains
undecided. [Debug Adapter Protocol](https://microsoft.github.io/debug-adapter-protocol/specification)

The adapter uses separate byte streams for the program and DAP. Output
events carry display text and preserve each raw chunk in `data.bytes` as
base64. Frame and value handles expire before execution resumes. Optional
native instruction controls, memory editing, and reverse execution stay
disabled.

## Core WASI on Linux x86-64

Use Wasmtime 39.0.0 (`56b81c98a`), LLVM 23.1.3 with its LLDB Python bindings,
WABT 1.0.42, and Binaryen 133. Build a linked command with `build_debug.py`.
Separate providers can use `--link-module NAMESPACE OBJECT.wasm` or a
`dew.lock` file. Compile a Dew provider with `--opt=debug -g` to keep its
original source locations through the merge.

```sh
python3 scripts/build_debug.py --compiler build/dewdrop-dew --platform wasm32-wasi \
  --source fixtures/debug/p0/scalar.dew --output build/debug/scalar.wasm
```

Choose **Dewdrop: Launch Wasmtime** in VS Code. Set `program` to the linked
`.wasm`, and set `wasmtime` if the pinned engine is outside `PATH`. A launch
with `build: true` builds the listed Dew files first. The adapter steps by
Dew source statements and displays serial tasks in **Dew Tasks**. The named
host uses the native guest-plus-host transport and supports owned launches.

Stock LLDB can set Dew source breakpoints and step through the command.
The `dew` commands read checked values and memory identities from a stopped
instance. For a checked failure, set a breakpoint on `dd_debug_checked_fault`
before launch, then use `dew failure` at the stop.

```text
$ TOKIO_WORKER_THREADS=1 lldb "$(mise which wasmtime)"
(lldb) settings set target.disable-aslr false
(lldb) command script import debugger/lldb_commands.py
(lldb) dew wasm build/debug/scalar.wasm
(lldb) breakpoint set --file scalar.dew --line 8
(lldb) run run -C cache=n -C parallel-compilation=n -W multi-memory=y -D debug-info=y -O opt-level=0 build/debug/scalar.wasm
(lldb) dew eval original
(lldb) dew memories
```

`thread step-inst` steps native JIT instructions in this transport.
The `dew` evaluator and memory reader use stopped-process reads. The build
maps runtime, root, and provider memories by final module index, and the
reader reacquires the extent at each stop. Browser and component debugging
require a separately qualified host.

## Optimized builds, symbols, source hashes, and self-debugging

To emit DWARF 5 metadata without changing release machine code (`BUILD-04`), pass `--opt release`
to `scripts/build_debug.py` (or `--opt=release --debug-info=full` directly to either compiler):

```sh
python3 scripts/build_debug.py --compiler build/dewdrop-dew --platform linux-x86_64 \
  --opt release --directory --source fixtures/debug/native/optimized.dew --output build/debug/optimized
```

Optimized debug output preserves release instructions and emits DWARF 5 location lists
(`DW_OP_reg*`, `DW_OP_fbreg`), compile-time constants (`DW_OP_implicit_value` /
`DW_OP_constu` + `DW_OP_stack_value`), split composite values (`DW_OP_piece`), explicit
unavailable states for removed or clobbered bindings, and nested `DW_TAG_inlined_subroutine`
call chains.

With `--directory` or `--bundle`, Linux builds publish a stripped executable paired with a
companion `.debug` file sharing the same `.note.gnu.build-id` and carrying `.debug_dew_sources`
(64-bit FNV-1a content fingerprints for every compiled source file). Launch and attach
configurations accept:

- `symbols`: explicit path to a companion `.debug`, `.dSYM`, or `.pdb` symbol file; rejected if
  missing or if its build identity does not match the executable.
- `allowModifiedSources` (default `false`): when a local source file's FNV-1a hash differs from
  its compiled fingerprint, the adapter emits a console warning, marks the source as modified,
  and declines to serve it as exact compiled text unless `allowModifiedSources` is `true`.

To debug the self-hosted compiler (`dewdrop-dew`) itself at original `self_host/` paths:

```sh
python3 scripts/build_self_host.py linux-x86_64 build/debug/dewdrop-dew \
  --dew-compiler build/dewdrop-dew --opt debug --debug-info full --debug-runtime inspect
```

Launch `build/debug/dewdrop-dew` with normal compiler arguments (for example
`["-Dtarget=x86_64", "-Dos=linux", "fixtures/debug/p0/scalar.dew"]`) and set breakpoints directly
in `self_host/module.dew` or other `self_host/` files.

For the planned Dew-native, Python-free debugger core and migration roadmap, see
[ll-dew-b architecture and migration specification](ll-dew-b.md).

## Guides, limits, and traceability

- [User tutorial](debugging-tutorial.md) — end-to-end native, checked-array, task, split-symbol,
  optimized, self-host compiler, Wasmtime, and clean-install walkthroughs with exact expected values.
- [Performance, resource limits, and overhead (T97)](debugging-performance.md) — measured compiler,
  runtime, and interactive DAP latency budgets plus enforced `cap` / `cap + 1` bounds.
- [Maintenance guide](debugging-maintenance.md) — side-table versioning (`DEWDBG02`/`DEWTYP01`/`DEWSRC01`),
  toolchain pins, regression fixture policy, and `ll-dew-b` parity rules.
- [Requirements-to-evidence manifest](debugging-manifest.md) — complete traceability for all 77
  requirement IDs (`GOAL-*` through `WASM-*`) and `T01`–`T97`, including verified vs. undecided items.

## Checks

- `python3 scripts/check_p9_reliability.py` runs the DAP protocol fault suite (`T55`–`T61`),
  deterministic metadata/reader/evaluator fuzzing and `cap`/`cap + 1` bounds (`T94`–`T95`), and the
  repeated-session leak check (`T96`).
- `python3 scripts/benchmark_debug_p9.py` measures compiler build overhead, debug-runtime execution
  cost, and interactive DAP latency budgets (`T97`).
- `python3 scripts/check_clean_install_debug.py` packages a `--with-debug-tools` release archive,
  extracts it outside the repository checkout, and runs `--check-engine`, `check_debug_bundle.py`,
  and an external user project build and DAP session.
- `python3 scripts/check_optimized_debug.py` verifies release code identity (`BUILD-04`), live
  optimized values, `DW_OP_piece` splits, unavailable removed locals, nested inline call chains,
  stripped/missing/mismatched symbol pairing, original source content fingerprints, and live
  self-host compiler debugging at original `self_host/` paths.
- `python3 scripts/check_dew_debugger.py` runs the headless DAP sessions and
  the LLDB command-line inspector against linked Dew executables.
- `python3 scripts/check_vscode_debugger.py` opens an isolated VS Code
  instance and exercises the build task, source stop, exact watch, task
  selection, and attach. The smoke test uses the available desktop session.
- `python3 scripts/check_wasm_debug.py --wasmtime "$(mise which wasmtime)"`
  checks the final Wasmtime command through LLDB and Dew DAP. Pass the same
  `--wasmtime` option to the editor smoke test to replay the Wasmtime build
  and launch workflow.
