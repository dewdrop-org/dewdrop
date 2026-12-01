# Debugging platform evidence

Linux x86-64 remains the qualified first usable slice. Other platform rows record the evidence collected so far.

| Output | Compiler | Passing evidence | Undecided |
| --- | --- | --- | --- |
| Linux x86-64 thread control | Dew | A native worker breakpoint interrupts an owner step. Step-out lets the worker unblock the owner. Pause stops both OS threads during a blocking foreign read, and a second pause leaves the process stopped. Task stepping follows two short children from the same statement with zero, one, and two workers, and checks the child thread and result. | |
| Linux AArch64 | Bootstrap and Dew | QEMU user mode and an AArch64 Linux guest, split DWARF and build ID verification, stock LLDB and lldb-dap source stops, initialized locals, parent frames, stepping, exact integer, floating-point and SIMD values, checked fault code 38 before exit, stale handles and relocated arrays. The Dew compiler archive passed a clean installation, DAP launch and a VS Code run in the guest | Real-hardware verification |
| Linux AArch64 scoped tasks | Dew | Nested inline parent and child contexts, task entry and bounded history with zero workers. LLDB stops on a guest worker, selects its Dew frame and reads the worker's checked array. The fixture exits successfully with 0, 1 and 2 workers under QEMU | Real-hardware verification |
| Linux RV64 | Bootstrap | QEMU user mode and an RV64 Linux guest with LP64D and 128-bit RVV. LLVM 23.1.3 passed split DWARF, stock source and value checks, Dew DAP local process control, hardware and checked failures, code publication unwind and a clean Bootstrap compiler archive install | Real-hardware verification. Scoped tasks remain unsupported |
| macOS x86-64 and AArch64 | Bootstrap and Dew | Portable Mach-O application and runtime objects, verified DWARF, dSYM UUID pairing, unwind records, runtime inspection descriptor, and mapped breakpoint resolution for source, callback, attach, and worker fixtures in Linux-hosted LLDB | Native SDK link, execution, signing, launch and attach, checked-value runtime inspection, callback and installation tests |
| Windows x86-64 and AArch64 applications | Bootstrap and Dew | Portable PE/PDB archives, GUID and age pairing, native unwind tables, mapped source and lexical ranges, checked type and runtime descriptors, task and worker breakpoint resolution, and Bootstrap callback and bridge breakpoint resolution in Linux-hosted LLDB. Windows LLDB and lldb-dap also passed x86-64 scalar source checks under Wine. | Native execution, breakpoint and process control, runtime values and worker stops, callback and installation tests. The AArch64 compiler driver remains outside the release matrix |

The Linux tests used LLVM and LLDB 23.1.3 and QEMU 11.1.2. They use a private Unix socket for each guest and assert the caller frame at callee entry, after the first prologue instruction and at return. The Bootstrap compiler's owner-callback fixture also stops at those points in the native indirect-call bridge and inside the callback. LLDB reads the original Dew caller's local through the bridge on Linux x86-64 and on AArch64 and RV64 under QEMU. The bridge's Mach-O CFI and Windows unwind records passed object and link checks. Native desktop callback execution remains undecided.

Both Windows architectures resolve `dd_bridge` at the start of its linked unwind range and resolve the callback's Dew source line in Linux-hosted LLDB. In Wine 11.20, Windows LLDB stopped at the x86-64 bridge entry, after its first prologue instruction, in the callback and at the bridge return. The callback input and Dew caller local both read as 41, and the program exited with status 42. Windows-native callback stepping and caller-value inspection remain undecided.

The Linux worker probe checks the parent at clone entry and the child inside its rendezvous. The parent stack reaches `_start`. The worker stack ends at `ddf_clone`, where the debug unwind record marks the return address undefined. This passed on Linux x86-64 and under AArch64 QEMU. The macOS worker and probe callback records passed assembly and cross-link checks.

The Linux x86-64 test also stops the parent and child at the same instruction just after the clone syscall. The parent retains its caller and the child has one frame. On AArch64, the QEMU user-mode debugger connection failed when both threads hit that instruction, including with a hardware breakpoint. Remote packet logging showed checksum mismatches at the stop. Stock LLDB opened the guest snapshot after its ELF OS ABI tag was set to Linux. At the shared instruction the snapshot showed the parent stack reaching `_start` and the child stack ending at `ddf_clone`.

The AArch64 Linux guest used system-mode QEMU 11.1.2, Linux 6.18.66 and the official LLVM 23.1.3 build. Stock LLDB used the guest kernel's local process control and verified the parent and child at the shared clone return, followed by a worker stop with the checked array available. An unprivileged replay with `ptrace_scope=1` also passed the Dew DAP source, attach, pause, detach, wrong-build, fault and output checks.

The full unprivileged AArch64 replay also verified that a worker breakpoint interrupts an owner step, step-out lets the worker unblock the owner, and pause stops both OS threads while the owner waits in a host call. The test checks each thread state through the guest's `/proc`.

Microsoft VS Code 1.148.0 (`661626d0e72f97806550790a98fb87116c9db825`, Arm64) passed the smoke test from a clean compiler archive in the AArch64 guest under `ptrace_scope=1`. `python3 scripts/check_vscode_debugger.py --code /opt/run-code --compiler ./dewdrop --timeout 380 --event-timeout 90` ran the editor with Xvfb and GPU acceleration disabled. It verified the pre-launch build, Dew breakpoint, exact watch result, task selection, and mapped attach. The attached program reported a second wait after detach and then exited with status 42 after the test released it. The same smoke test passed from an extracted x86-64 archive with its default deadlines.

The RV64 code publication probe stops in the cache-flush wrapper at entry, after the stack allocation and at the shared return. It also stops at that return through the commit path. LLDB recovers the calling Dew line and the wrapper's canonical frame address at each stop. After publication the same session reads the checked record, lease extent and stub bytes. The release wrapper object is byte-identical to its earlier build.

The RV64 Linux guest used system-mode QEMU 11.1.2, Linux 7.3.7, LP64D and 128-bit RVV. LLDB, lldb-server, lldb-dap and the matching Python bindings were cross-built from the LLVM 23.1.3 release source. The unprivileged local replay with `ptrace_scope=1` passed source stepping, caller frames, exact scalar and vector values, attach, pause, detach, wrong-build rejection, fault delivery, checked arrays and code leases. Stock LLDB also ran the shipped `dew values` and `dew eval` commands against a checked array. An earlier LLVM 23.1.6 run passed the stock source and value cases and runtime reads through standalone bindings.

```sh
python3 scripts/check_risc_debug.py
python3 scripts/check_macho_debug.py
python3 scripts/check_windows_debug.py
python3 scripts/check_debug_bundle.py
```

The Linux RISC suite can replay linked fixtures without the compiler that emitted them. It checks matching build IDs and reads source and locals through split ELF symbols. Replay uses QEMU user mode by default. Add `--native` on a matching Linux runner to use local process control. This mode runs Dew DAP source, attach, pause and detach checks, rejects wrong or replaced executables, and verifies hardware and checked faults and binary stdout.

Both pinned Linux guests passed the local-process replay with LLDB 23.1.3 and `ptrace_scope=1`. The suite covers mapped same-line statement stepping, exact and generic source breakpoints, conditions and logpoints, aggregate and bounded array inspection, and restart with fresh process and frame identities. AArch64 also followed two short children from the same spawn statement with zero, one and two workers and checked the task histories. The RV64 replay uses Bootstrap fixtures and excludes scoped tasks.

```sh
python3 scripts/check_risc_debug.py --output build/risc-debug-tests
python3 scripts/check_risc_debug.py --native --verify-artifacts build/risc-debug-tests
```

The RV64 fixtures use the Bootstrap compiler. AArch64 includes the Dew task and worker cases.

Stage the macOS debug fixture objects on the compiler host and replay them with the target runner's SDK. The runner links against libSystem, ad hoc signs the temporary targets with the debug entitlement, and verifies the signatures. The harness checks source breakpoints after deleting the linker input copies and rejects an unrelated dSYM. The execution cases cover source stepping, checked values, native and checked faults, binary stdout and failure stderr, the owner callback bridge, attach and detach, and worker frame inspection. A replay on Linux cross-links with dynamic lookup to verify symbols and source breakpoint resolution.

```sh
python3 scripts/check_macho_debug.py --arch aarch64 --output build/macos-debug-tests
python3 scripts/check_macho_debug.py --native --verify-artifacts build/macos-debug-tests
```

Build the Windows acceptance artifacts on a machine with both compilers, then copy the output directory to the target runner. The replay uses the matching checkout for source files and remaps the recorded fixture root. Native replay requires a matching Windows host, LLDB with its Python bindings, lldb-dap, and the PDB inspection tools.

```sh
python3 scripts/check_windows_debug.py --arch aarch64 --output build/windows-debug-tests
python3 scripts/check_windows_debug.py --native --verify-artifacts build/windows-debug-tests
```

The replay verifies the architecture and PE/PDB identity before using the debugger. Its native checks cover source stepping, checked arrays, native exception codes, binary stdout and checked-failure stderr, task runs with zero, one, and two workers, and frame inspection on a separate worker. The attach fixture uses inherited pipes to hold the target in a host call. It checks pause, stops on mapped Dew source to read a local, and verifies the target resumes after detach. Artifact verification also works on Linux for static checks.

To build a Linux AArch64 or RV64 module for the command line, pass `--platform linux-aarch64` or `--platform linux-riscv64` to `scripts/build_debug.py`. Choose `--compiler-kind bootstrap` for RV64. Use `--debug-runtime inspect` for checked values and the pre-exit failure hook.

Pass `--bundle --output program.zip` to publish the executable and its matching symbols together. Linux bundles carry split DWARF and a GNU debug link, macOS bundles carry a dSYM, and Windows bundles carry a PDB. Keep the extracted files together when opening the executable in LLDB or setting the VS Code `program` path. Cross-linking a macOS bundle requires `--macos-sdk`. On a macOS host the linker uses the local SDK and generates the dSYM before removing its temporary objects.

`--directory --output program` publishes the same files into a new directory. For automatic macOS and Windows builds, the VS Code extension uses a per-session directory so the matching symbols stay with the executable through launch.

Windows local locations use CodeView register-relative ranges. The PE image carries the unwind records and the PDB signature. [LLVM CodeView symbol records](https://llvm.org/docs/PDB/CodeViewSymbols.html) · [Microsoft CodeView record definitions](https://github.com/microsoft/microsoft-pdb/blob/master/include/cvinfo.h)

The Windows x86-64 probes used MSYS2 UCRT64 LLDB and lldb-dap 23.1.3 under Wine 11.20. Stock LLDB passed the scalar sequence for both compilers. Stock lldb-dap stopped at the mapped call, stepped into `bump`, and read the argument and the caller's shadowed local as 8. This MSYS2 LLDB build reports that embedded scripting is unavailable. The Dew service replay also requires a Windows build with matching public Python bindings. [MSYS2 package archive](https://repo.msys2.org/mingw/ucrt64/)

The Windows harness rejects an unrelated PDB and compares two bundles built under different temporary directories. The Linux bundle harness extracts a split-symbol build and checks source stepping through stock LLDB and lldb-dap, plus checked array reads.

An opt-in native compiler archive includes the debugger, editor extension, runtime sources and fixtures. The Linux x86-64 installation probe ran from an extracted directory outside the checkout. It built and unpacked a split-symbol application, mapped the original source root, inspected a Dew local through DAP, and passed the VS Code build, watch, task and attach smoke tests. The AArch64 guest replay extracted the matching compiler archive, built the application with LLVM 23.1.3, and verified remapped source and exact local values through the bundled Dew service. The default compiler archive matched its baseline bytes. [Native archive setup](dew-debugger.md#native-archive)

The RV64 guest extracted a Bootstrap compiler archive as an unprivileged user under `ptrace_scope=1`, outside the checkout. `python3 scripts/check_debug_bundle.py --compiler ./dewdrop --compiler-kind bootstrap --objcopy llvm23-objcopy` passed with LLDB and lldb-dap 23.1.3 and Alpine Clang, LLD and objcopy 23.1.6. It built and extracted split-symbol applications, resolved remapped source breakpoints, stepped through source frames, and inspected exact locals and checked arrays.

## Issues found during qualification

| Side | Issue | Result |
| --- | --- | --- |
| Compiler | Bootstrap emitted duplicate line rows for a frameless function. ARM64 PE frames placed some saved registers beyond the Windows unwind encoding. The initial Dew epilogue change also exceeded Dew's six-parameter ABI limit. | Corrected and retested with the RISC, Mach-O, Windows and release suites. |
| Compiler | CodeView emission omitted a source row at a callee's entry. Windows LLDB could resolve a body breakpoint and read its caller, but ordinary step-in skipped the callee. A Clang CodeView control stepped in with the same debugger. | Added a non-statement declaration row at function entry. The staged replay verifies the entry and body source rows for both Windows architectures. Stock LLDB and lldb-dap confirmed step-in under Wine on x86-64. |
| Compiler | Native Windows source paths could miss a directory-prefix map at a backslash boundary. | Both compilers now match either Windows separator and record the mapped suffix with forward slashes. The metadata suite tests overlapping prefixes and a partial-component rejection. The extracted Windows compiler archive resolved remapped sources under Wine. |
| Runtime | The indirect-call bridge lacked unwind records and reuses the frame register. Mach-O requires private branch labels to keep CFI location deltas inside the function's atom. | Added debug-only unwind records and verified the original caller through the bridge. Release bridge objects matched byte for byte on all seven target triples. |
| Runtime | The Windows linker published `dd_bridge` in the PDB without a function type, leaving the LLDB name breakpoint pending. | Added a debug-only COFF function declaration. Both Windows images resolve the bridge and have a matching unwind entry. Release bridge objects matched byte for byte on all seven target triples. |
| Runtime | In Windows inspection builds, a resolved call inside the runtime object bypassed the entry wrapper. The owner thread and stack boundary stayed zero during user code. | The debug startup calls the wrapper through a separate symbol. Both Windows architectures resolve that call to the wrapper, and stock LLDB and Dew DAP read checked arrays under Wine on x86-64. All four Windows release runtime objects matched byte for byte. |
| Runtime | Linux entry and worker wrappers and the macOS thread callbacks lacked unwind records. The Linux clone heuristic treated a worker stack slot as a return address. | Added debug-only records for the parent and worker paths and for macOS callback frame changes. All 11 checked release object and target combinations matched byte for byte. |
| Runtime | The RV64 cache-flush wrapper changed the stack pointer without an unwind record. The commit path jumped into its shared tail. | Added debug-only frame rules covering both entries and the shared tail. The RV64 LLDB probe passed under QEMU. |
| Debugger service and link integration | Linux-hosted LLDB required a PDB ID stream and function-classified inspection hooks. Temporary linker paths also changed the PDB identity across builds. | Added function IDs and hook symbols, stabilized link metadata, and passed breakpoint resolution, PDB rejection and bundle reproducibility checks. |
| Debugger service | Linux-hosted LLDB could resolve Mach-O source through the linker inputs and did not reliably load or reject an adjacent dSYM by itself. | The adapter matches the companion UUID and loads it explicitly. The Mach-O replay removes the linker inputs before checking mapped breakpoints. |
| Debugger service | A task step target could come from a comment or a different statement on the same line. | The adapter checks the current source location for a spawn declaration. The native regression covers both false targets and repeated children. |
| Debugger service | LLDB remapped the current frame path while its compile-unit line entries still held recorded paths. Same-line statement stepping could skip to the next line despite valid DWARF. | The adapter compares both through the same source map. Mapped statement stepping passed on Linux x86-64 and in the AArch64 and RV64 guests. |
| Debugger service | The adapter assumed Linux signal numbers for attach and pause. Windows LLDB can report its control breakpoint as a system exception. | Control stops use the engine's Unix signal names and the Windows system breakpoint form. The Linux attach and pause session and platform classification fixtures pass. Native macOS and Windows execution remains undecided. |
| Debugger service | During resume, LLDB's public state briefly reported stopped while thread enumeration was unavailable. The adapter sent a partial pause for thread zero and cancelled the active source step. | The adapter retries an unavailable or changed stop snapshot. Forty successive x86-64 same-line stepping sessions passed under build load after the fix. |
| Debugger service | Attach could accept a process from a different build. On Linux, LLDB's executable path could also refer to a replacement on disk while the process still ran the old executable. | Attach checks the running identity before enabling breakpoints. Linux checks the kernel's executable link. The test accepts a relocated copy and rejects unrelated or replaced paths while preserving the process. |
| Debugger service and test harness | The service ignored failed LLDB file-redirection requests. The output test assumed a single delivery chunk. | Launch checks each stream registration before starting. The harness reconstructs the separate streams and checks exact bytes through process exit. |
| Test harness | The initial tests expected one signed-byte rendering, tried to compile scoped tasks through Bootstrap, and placed raw address breakpoints before the remote module was loaded. | Normalized byte formatting, used the Dew task compiler and placed raw breakpoints after the guest connected. All affected tests passed. |
| Test harness | The official AArch64 LLDB build printed the return register as `lr`. The replacement attach fixture omitted the selected executable's split symbol file. | Accepted the register alias and staged the matching symbols so the test reaches the running-process identity check. |
| Test harness | RV64 LLDB 23.1.3 and 23.1.6 could finish a series of batch `-o` commands at the first Python `script` command, including a plain print. | The runtime harness uses a sourced command file. The pinned RV64 local runtime replay passed. |
| Test harness | The release packager expected the compiler to write Wasm to stdout. The first RV64 install image omitted the Alpine linker's `libscudo.so` dependency. | The packager now tests the selected compiler's output convention. The guest with the signed linker dependency passed the clean install replay. |
| Test harness | The VS Code attach fixture selected x86-64 and relied on a finite loop to keep the process alive after detach. Desktop emulation also exceeded the default editor and event deadlines. | The smoke test builds for its Linux host and uses two pipe-controlled waits to verify attach and detach. The configurable deadlines retain diagnostics and identify the pending event. Both Linux editor replays passed. |
| Test harness | The scalar CLI check used an invalid regex substitution when CodeView omitted columns. | Fixed the optional-column match and replayed it against both x86-64 Windows builds under Wine. |
| Test environment | The local machine runs Linux x86-64. Desktop execution, signing, attach, callback behavior and installation require the corresponding OS runners. | Undecided. |
