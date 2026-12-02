# Debugger toolchain qualification (P0)

This record covers the P0 experiments for [the debugging plan](../dewdrop-debugging-plan.pdf). The baseline is `478e489642388b50833646cffc7394c80cb2ec5a`. The scalar fixture uses the baseline bootstrap's real x86-64 code and a handwritten, fixture-specific DWARF companion. Compiler-produced debug builds and the first usable slice are P1–P2 work.

## Starting point and dependencies

The inspected worktree matched the pinned commit and the implementation facts checked from plan §2. The separate project checkout containing the PDF was at `da9f70c73971318208f3d2791491ef904a23bf27`. Its newer driver options and Wasm linker were excluded from this baseline. Both baseline drivers lack the proposed debug controls. `just build` pins upstream Goose v2026.4 through mise. The development fork on this machine is Goose++ v2026.4-398-gc891acf1c. Both built the bootstrap and emitted identical fixture ELF bytes.

The qualification host was Linux x86-64, kernel 7.2.15-4-omarchy, on an AMD Ryzen 7 8845HS. LLVM, Clang, LLD, LLDB, and lldb-dap were 23.1.3, with Python 3.14.8 and its matching public LLDB bindings. The LLDB and LLD packages were extracted locally from signature-verified Arch packages, version `23.1.3-4`. Install the matching packages or put their extracted `usr/bin` on `PATH` and `usr/lib` on `LD_LIBRARY_PATH` to reproduce the probes. Linux parent/child launch worked at `ptrace_scope=1` with the test leaving ASLR enabled. Attach and clean desktop installations are undecided.

Wasm tools were Wasmtime 39.0.0 (`56b81c98a`), Binaryen 133, and WABT 1.0.42. The Python runtime suites used `requirements-check.txt` in a virtual environment. The C fixture qualifies existing Clang/LLVM and host tools. It adds no compiler or runtime build dependency.

## Linux x86-64

Run from the worktree root with the tools above:

```sh
just self-host
python3 scripts/check_debug_probe.py
goose++ check compiler/dewdrop.goose
goose++ build compiler/dewdrop.goose -O2 -o build/debug-p0/dewdrop-goose-plus
build/debug-p0/dewdrop-goose-plus -Dtarget=x86_64 -Dos=linux \
  fixtures/debug/p0/scalar.dew build/debug-p0/scalar-plus.o
cmp build/debug-p0/scalar-check/scalar.o build/debug-p0/scalar-plus.o
```

The probe linked the companion through `scripts/link_native.py`. `llvm-dwarfdump --verify` passed. Both stock debuggers resolved the source breakpoint, stepped over initialization, entered `bump`, recovered `caller` below it, showed `original = 7` in that suspended frame, stepped out, and saw `result = 15` before exit 22. `input = 4`, `input = 7`, `doubled = 14`, and unavailable pre-initialization locations matched the expected stops. The caller input was unavailable once its register was reused. The script used `frame variable` and the DAP `scopes` and `variables` requests for inspection. The matching Python bindings also resolved `SBDebugger.Create().CreateTarget(program).BreakpointCreateByLocation("scalar.dew", 7)` to one location.

Select DWARF 5 with an omitted language attribute, relocatable code addresses, explicit location ranges, and x86-64 call-frame rules. LLDB 23.1.3 presents the fixture's `U32` as `unsigned int`. The metadata retains the Dew type name and producer. The aggregate-reader control used the same omitted-language path with the fixture below. Clang 23.1.3 emits numeric type references in its assembly, so removing the two-byte language field requires adjusting those references.

```sh
probe=fixtures/debug/p0/host-probe.c
work=build/debug-p0
clang -O0 -gdwarf-4 -S "$probe" -o "$work/host-type.S"
sed -E \
  -e '/\.byte.*# DW_AT_language$/ { N; d; }' \
  -e '/\.short.*# DW_AT_language$/d' \
  -e 's/(\.long[[:blank:]]+[0-9]+)([[:blank:]]+# DW_AT_type)/\1-2\2/' \
  "$work/host-type.S" > "$work/host-type-unknown.S"
clang "$work/host-type-unknown.S" -o "$work/host-type-unknown"
llvm-dwarfdump --verify "$work/host-type-unknown"
lldb --batch --no-lldbinit "$work/host-type-unknown" \
  -o 'settings set target.disable-aslr false' \
  -o 'breakpoint set -f host-probe.c -l 5' -o run -o 'frame variable input pair'
```

LLDB read `input = 7` and `Pair { left = 7, right = 14 }`. The existing duplicate-file row in the Clang line table produced a dwarfdump warning. Runtime task context, source types as rendered by the Dew service, later prologue/epilogue tests, and native aggregate ABI remain undecided. Stock LLDB tools expose their own expression and mutation commands. Dew inspection uses the read-only requests above, and the Dew service's restricted capabilities belong to P5.

## Mach-O and Windows

The smallest verified Mach-O route extends the existing converter. The probe feeds its actual translated Dew instructions and relocations to Clang with target DWARF sections, relocated function and value addresses, a compilation-unit range, and an address table. The address base allows `dsymutil` to rewrite indexed locations. The unit range lets stock LLDB attribute a bound address to its original source file.

```sh
work=build/debug-p0
python3 fixtures/debug/p0/macho_probe.py "$work/scalar-check/scalar.o" "$work/macho-probe.S"
clang --target=x86_64-apple-macos12 -c "$work/macho-probe.S" -o "$work/macho-probe.o"
llvm-dwarfdump --verify "$work/macho-probe.o"
ld64.lld -arch x86_64 -platform_version macos 12.0 12.0 -e _dw_main \
  -o "$work/macho-probe" "$work/macho-probe.o"
dsymutil "$work/macho-probe"
llvm-dwarfdump --verify "$work/macho-probe.dSYM"
llvm-dwarfdump --uuid "$work/macho-probe" "$work/macho-probe.dSYM"
lldb --batch --no-lldbinit "$work/macho-probe" -o 'breakpoint set -f scalar.dew -l 2'
```

The object and dSYM verified, the UUIDs matched, and LLDB on Linux resolved `scalar.dew:2:5`. The dSYM contained FDEs for `bump` and `caller`. Execution, signing, attach, and AArch64 target behavior are undecided pending macOS runners.

Select CodeView/PDB and target unwind tables for Windows. A toolchain control for each architecture used:

```sh
work=build/debug-p0
for arch in x86_64 aarch64; do
  output="$work/host-probe-$arch"
  clang --target="$arch-pc-windows-msvc" -O0 -g -gcodeview -fno-stack-protector \
    -c fixtures/debug/p0/host-probe.c -o "$output.obj"
  lld-link /debug:full /subsystem:console /entry:main /nodefaultlib \
    "/out:$output.exe" "/pdb:$output.pdb" "$output.obj"
  llvm-pdbutil dump -summary -types -symbols "$output.pdb"
  llvm-readobj --coff-debug-directory --unwind "$output.exe"
  lldb --batch --no-lldbinit "$output.exe" -o 'breakpoint set -f host-probe.c -l 5'
done
```

Both architectures had a matching PE/PDB GUID and age, `input` and `Pair` locals in the PDB, two unwind records, and a resolved source breakpoint in Linux-hosted LLDB. This selects the format. Dew's CodeView source marker, converter integration, and behavior on both Windows runtimes remain undecided.

## Wasmtime native guest-plus-host debugging

```sh
work=build/debug-p0
clang --target=wasm32-unknown-unknown -O0 -gdwarf-4 -fno-builtin -nostdlib \
  -Wl,--no-entry -Wl,--export=entry -Wl,--export=bump \
  -o "$work/host-probe.wasm" fixtures/debug/p0/host-probe.c
lldb --batch --no-lldbinit "$(mise which wasmtime)" \
  -o 'settings set target.disable-aslr false' -o 'breakpoint set -f host-probe.c -l 5' \
  -o 'run run -D debug-info=y -O opt-level=0 --invoke entry build/debug-p0/host-probe.wasm' \
  -o bt -o 'frame variable'
build/dewdrop -Dtarget=wasm32-wasi fixtures/debug/p0/wasm-app.dew "$work/wasm-app.wasm"
python3 scripts/link_wasm.py "$work/wasm-app.wasm" "$work/wasm-final.wasm" \
  --link-module probe "$work/host-probe.wasm"
wasm-objdump -h "$work/wasm-final.wasm"
wasmtime -W multi-memory=y -D debug-info=y "$work/wasm-final.wasm"
```

The stand-alone control registered a JIT image and resolved the pending source breakpoint. LLDB recovered `bump` and `entry`. With optimization level 0, `frame variable` read `input = 7` and `Pair { left = 7, right = 14 }`. Under default JIT optimization, those values were unavailable at the tested stop. The final Dew link kept three linear memories and exited 42. The linked artifact lost the provider's DWARF, and the native guest source breakpoint remained pending through exit. Passing `-g` to both Binaryen tools through the existing linker overrides preserved a name section only. Wasmtime 39.0.0 rejects the guest-only guide's `run -g PORT`.

For P7, keep Wasmtime 39.0.0's native JIT path as the first host to test and reconstruct offsets against final code or use a debug-aware merge that proves equivalent offsets. Preserve explicit memory identity for roots and runtime storage. Final source stops, local recovery in multiple memories, and the guest-only transport are undecided. The debugger cannot use a target call such as `__vmctx->set()` to offer inspection. [Wasmtime 39.0.0 native debugging documentation](https://github.com/bytecodealliance/wasmtime/blob/v39.0.0/docs/examples-debugging-native-debugger.md)

## Release baseline and measurements

- `just check` passed its encoder, H01–H16, syntax, Linux stdlib and Wasm stdlib checks.
- `just check-output-parity` passed for both Wasm targets and x86-64, AArch64, and RV64.
- `just check-self-host-native` and `just check-self-host-native-rebuild` passed, including bootstrap/self-host byte parity, separate source files versus concatenated input, native floating-point effects, and WASI execution.
- `just check-scoped-tasks` passed Linux x86-64, emulated Linux AArch64, and WASI serial cases. It produced Mac task objects and linked Windows task executables. Mac and Windows task execution remain undecided.
- `just check-wasm-runtime` passed WASI and Facet execution. RV64 scoped tasks remain outside the runtime contract.

`python3 scripts/benchmark_retained_tapes.py --counts 256,2048,8192 --samples 5 --warmups 1 --target TARGET --output REPORT` recorded these medians, maximum child RSS values, and deterministic output sizes. Native self-compilation reproduced the 278,667-byte Wasm artifact in 121.0 ms in the rebuild check. Use repeated same-host measurements for future comparisons.

| Target | Routines | Median ms | Peak RSS bytes | Output bytes |
| --- | ---: | ---: | ---: | ---: |
| x86_64 | 256 | 4.29 | 851968 | 36760 |
| x86_64 | 2048 | 32.00 | 1245184 | 289432 |
| x86_64 | 8192 | 124.63 | 2555904 | 1155736 |
| wasm32-wasi | 256 | 4.12 | 851968 | 13708 |
| wasm32-wasi | 2048 | 29.18 | 1114112 | 110002 |
| wasm32-wasi | 8192 | 113.79 | 2293760 | 440243 |

## Failure attribution

- Test harness. The initial timing command selected an absent external `time` binary. Shell timing and the existing process monitor worked. The first benchmark overlapped a build replacing its compiler artifact and was rerun with that artifact in place. A missing Python Wasmtime dependency in the task run was resolved with the pinned virtual environment. The first DAP client waited for `launch` before sending configuration. It now follows the stock adapter's deferred launch response. An early Wasm smoke command used the hard-slice fixture's unresolved host callback. The final test explicitly links its provider.
- Compiler-side probe metadata. The initial scalar companion used an out-of-range compact CFA advance, and the first aggregate control edit left numeric type references two bytes too high. The probes now use a full advance operand and corrected type references, respectively. The initial Mach-O attempt needed native temporary labels, an address base, and a unit range. The corrected cross-link passed static validation and source resolution.
- Compiler/linker. The actual Binaryen merge and unused-element pipeline drops the tested Wasm DWARF even with `-g`. Selecting the same-byte debug link strategy remains P7 work.
- Debugger service. The pinned Wasmtime's native JIT path needs level 0 for the demonstrated values. Its CLI lacks the guest-only transport from the newer guide. The plan treats that transport as an optional candidate.
