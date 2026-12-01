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

## Checks

- `python3 scripts/check_dew_debugger.py` runs the headless DAP sessions and
  the LLDB command-line inspector against linked Dew executables.
- `python3 scripts/check_vscode_debugger.py` opens an isolated VS Code
  instance and exercises the build task, source stop, exact watch, task
  selection, and attach. The smoke test uses the available desktop session.
