# Debugging platform evidence

Linux x86-64 remains the qualified first usable slice. Other platform rows record the evidence collected so far.

| Output | Compiler | Passing evidence | Undecided |
| --- | --- | --- | --- |
| Linux AArch64 | Bootstrap and Dew | Linux QEMU user mode, DWARF verification, stock LLDB and lldb-dap source stops, initialized locals, parent frames, stepping, exact integer, floating-point and SIMD values, checked fault code 38 before exit, stale handles and relocated arrays | Real-host thread stops, permissions, failure delivery and installation |
| Linux AArch64 scoped tasks | Dew | Nested inline parent and child contexts, task entry and bounded history with zero workers. LLDB stops on a real guest worker, selects its Dew frame and reads the worker's checked array. The fixture exits successfully with 0, 1 and 2 workers under QEMU | Native thread stop and task frame inspection on an AArch64 runner |
| Linux RV64 | Bootstrap | Linux QEMU user mode with LP64D and 128-bit RVV, DWARF verification, stock LLDB and lldb-dap source/value tests, checked fault code 38 before exit and relocated arrays | Real-host process control and installation. Scoped tasks remain unsupported |
| macOS x86-64 and AArch64 | Bootstrap and Dew | Cross-assembled application and runtime objects, verified DWARF, dSYM UUID pairing, unwind records, runtime inspection descriptor, and source breakpoint resolution in Linux-hosted LLDB | Native SDK link, execution, signing, launch and attach, checked-value runtime inspection, callback and installation tests |
| Windows x86-64 and AArch64 applications | Bootstrap and Dew | Cross-linked PE/PDB archives, GUID and age pairing, native unwind tables, source and lexical ranges, checked type and runtime descriptors, and task breakpoint resolution in Linux-hosted LLDB | Native execution, breakpoint and process control, runtime values and worker stops, callback and installation tests. The AArch64 compiler driver remains outside the release matrix |

The Linux tests used LLVM and LLDB 23.1.3 and QEMU 11.1.2. They use a private Unix socket for each guest and assert the caller frame at callee entry, after the first prologue instruction and at return.

```sh
python3 scripts/check_risc_debug.py
python3 scripts/check_macho_debug.py
python3 scripts/check_windows_debug.py
python3 scripts/check_debug_bundle.py
```

Run the Mach-O suite on a macOS runner with its SDK and one of `--arch x86_64` or `--arch aarch64` to add a linked application launch and stepping check through LLDB and lldb-dap. On other hosts the harness stages real Dew Mach-O objects and cross-links them using dynamic lookup for the unavailable system library.

To build a Linux AArch64 or RV64 module for the command line, pass `--platform linux-aarch64` or `--platform linux-riscv64` to `scripts/build_debug.py`. Choose `--compiler-kind bootstrap` for RV64. Use `--debug-runtime inspect` for checked values and the pre-exit failure hook.

Pass `--bundle --output program.zip` to publish the executable and its matching symbols together. Linux bundles carry split DWARF and a GNU debug link, macOS bundles carry a dSYM, and Windows bundles carry a PDB. Keep the extracted files together when opening the executable in LLDB or setting the VS Code `program` path. Cross-linking a macOS bundle requires `--macos-sdk`. On a macOS host the linker uses the local SDK and generates the dSYM before removing its temporary objects.

`--directory --output program` publishes the same files into a new directory. For automatic macOS and Windows builds, the VS Code extension uses a per-session directory so the matching symbols stay with the executable through launch.

Windows local locations use CodeView register-relative ranges. The PE image carries the unwind records and the PDB signature. [LLVM CodeView symbol records](https://llvm.org/docs/PDB/CodeViewSymbols.html) · [Microsoft CodeView record definitions](https://github.com/microsoft/microsoft-pdb/blob/master/include/cvinfo.h)

The Windows harness rejects an unrelated PDB and compares two bundles built under different temporary directories. The Linux bundle harness extracts a split-symbol build and checks source stepping through stock LLDB and lldb-dap, plus checked array reads.
