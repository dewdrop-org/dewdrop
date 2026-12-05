"""Check opt-in spill diagnostics and object parity across native targets."""

import argparse
import platform
from pathlib import Path
import re
import subprocess
import tempfile

from dwarf_elf import DebugElf


ROOT = Path(__file__).resolve().parents[1]
NATIVE_TARGETS = ("x86_64", "aarch64", "riscv64")
WARNING = re.compile(
    rb"dewdrop: warning: excessive register spilling in pressure "
    rb"\((\d+) stack-home loads, (\d+) stack-home stores\)\n"
    rb" --> [^\n]+:3:11\n"
    rb"  \|\n"
    rb"3 \| export fn pressure\(x: U32\) -> U32 \{\n"
    rb"  \|           \^\^\^\^\^\^\^\^\n"
)


def compile_object(compiler, source, target, *flags):
    os_flag = ("-Dos=linux",) if target in NATIVE_TARGETS else ()
    result = subprocess.run((compiler, f"-Dtarget={target}", *os_flag, *flags, source),
                            capture_output=True, cwd=ROOT, check=True)
    if not result.stdout.startswith(b"\x7fELF" if target in NATIVE_TARGETS else b"\x00asm"):
        raise AssertionError(f"{target}: expected an object")
    return result.stdout, result.stderr


def check_spills(compiler, source):
    values = "".join(f"    let v{i} = x * {i+2}u32 + {i+1}u32\n" for i in range(24))
    total = " + ".join(f"v{i}" for i in range(24))
    source.write_text(
        "extern fn hold(n: U32) -> U32;\n"
        "export fn light(a: U32, b: U32) -> U32 { a + b }\n"
        "export fn pressure(x: U32) -> U32 {\n"
        f"{values}    let result = hold(x);\n    result + {total}\n"
        "}\n", encoding="utf-8")
    for target in (*NATIVE_TARGETS, "wasm32-wasi"):
        expected, default_stderr = compile_object(compiler, source, target)
        disabled = compile_object(compiler, source, target, "-Dspills=false")
        if default_stderr or disabled != (expected, b""):
            raise AssertionError(f"{target}: unexpected output with checking disabled")
        for flags in (("-Dspills=true",), ("-Dspills=true", "-Dclobber=true")):
            artifact, stderr = compile_object(compiler, source, target, *flags)
            if artifact != expected:
                raise AssertionError(f"{target}: {flags} changed the object bytes")
            if target in NATIVE_TARGETS:
                match = WARNING.fullmatch(stderr)
                if match is None:
                    raise AssertionError(f"{target}: expected one warning for pressure, got {stderr!r}")
                loads, stores = map(int, match.groups())
                if not loads or not stores or loads + stores < 16:
                    raise AssertionError(f"{target}: unexpected spill counts {loads}, {stores}")
            elif stderr:
                raise AssertionError(f"{target}: unexpected warning {stderr!r}")
        print(f"{target}: spill diagnostics and output parity passed")


def window_accesses(stderr):
    # The driver omits the warning below its reporting threshold.
    for line in stderr.splitlines():
        if b"excessive register spilling in window " in line:
            counts = re.search(rb"\((\d+) stack-home loads, (\d+) stack-home stores\)", line)
            if counts is None:
                raise AssertionError(f"x86_64: malformed spill diagnostic: {line!r}")
            return sum(map(int, counts.groups()))
    return 0


def check_native_windows(compiler, work):
    source = ROOT / "fixtures" / "x86-spill-window.dew"
    for target, limit in (("x86_64", 16), ("aarch64", 24), ("riscv64", 24)):
        flags = ("-Dspills=true", "-Dclobber=true") if target == "x86_64" else ("-Dspills=true",)
        default = compile_object(compiler, source, target, *flags)
        disabled = compile_object(compiler, source, target, *flags, "-Dlifetime_window=false")
        if window_accesses(default[1]) > limit or window_accesses(disabled[1]) <= window_accesses(default[1]):
            raise AssertionError(f"{target}: spill window regression: {default[1]!r}, {disabled[1]!r}")
    if compile_object(compiler, source, "wasm32-wasi") != compile_object(
            compiler, source, "wasm32-wasi", "-Dlifetime_window=false"):
        raise AssertionError("wasm32-wasi: unexpected scheduling drift")

    # Each sum can move past a foreign call because its input parameters
    # are already needed after that call. The callee may clobber scratch registers.
    source = work / "late.dew"
    params = ", ".join(f"a{i}: U32" for i in range(12))
    body = ["extern fn touch(a: U32, b: U32) -> U32;", f"export fn window({params}) -> U32 {{"]
    for i in range(4):
        body.extend((f"let p{i} = a{i} + a{i+4}", f"let q{i} = touch(a{i+4}, a{i+8})",
                     f"let t{i} = p{i} - q{i}"))
    body.extend((" + ".join([f"t{i}" for i in range(4)] + [f"a{i}" for i in range(12)]), "}"))
    source.write_text("\n".join(body) + "\n", encoding="utf-8")
    for target in NATIVE_TARGETS:
        flags = ("-Dspills=true", "-Dclobber=true") if target == "x86_64" else ("-Dspills=true",)
        default = compile_object(compiler, source, target, *flags)
        if compile_object(compiler, source, target, *flags, "-Dlifetime_window=true") != default:
            raise AssertionError(f"{target}: default scheduling differed from explicitly enabled scheduling")
        disabled = compile_object(compiler, source, target, *flags, "-Dlifetime_window=false")
        if window_accesses(default[1]) > 35 or window_accesses(disabled[1]) <= window_accesses(default[1]):
            raise AssertionError(f"{target}: expected fewer accesses across calls: {default[1]!r}, {disabled[1]!r}")
    if compile_object(compiler, source, "wasm32-wasi") != compile_object(
            compiler, source, "wasm32-wasi", "-Dlifetime_window=false"):
        raise AssertionError("wasm32-wasi: unexpected late-scheduling drift")


def check_field_schedule(compiler, work):
    source = ROOT / "fixtures" / "x86-effect-scheduling.dew"
    for target, flags in (("x86_64", ("--opt=debug", "--debug-info=full")),
                          ("aarch64", ("--opt=debug", "--debug-info=full")),
                          ("riscv64", ("--opt=debug", "--debug-info=full")),
                          ("wasm32-wasi", ())):
        if compile_object(compiler, source, target, *flags) != compile_object(
                compiler, source, target, *flags, "-Dlifetime_window=false"):
            raise AssertionError(f"{target} {flags}: unexpected scheduling drift")
    for target in NATIVE_TARGETS:
        sections = []
        for level in ("none", "line", "full"):
            artifact, _ = compile_object(compiler, source, target, "--opt=release", f"--debug-info={level}")
            elf = DebugElf(artifact)
            sections.append({name: bytes(elf.contents(index)) for name, index in elf.by_name.items()
                             if name not in ("", ".dew.debug", ".shstrtab")})
        if not sections[0] == sections[1] == sections[2]:
            raise AssertionError(f"{target}: optimized field scheduling depends on debug information")
    if platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64"):
        obj = work / "fields.o"
        exported = work / "fields-callable.o"
        exe = work / "field-growth"
        harness = ROOT / "fixtures" / "checked" / "x86_field_growth.c"
        for mode in ("false", "true"):
            artifact, _ = compile_object(compiler, source, "x86_64", "-Dclobber=true",
                                         f"-Dlifetime_window={mode}")
            obj.write_bytes(artifact)
            subprocess.run(("objcopy", "--globalize-symbol=dw_disjoint_fields", obj, exported), check=True)
            subprocess.run(("cc", "-O2", "-no-pie", harness, exported, "-o", exe), check=True)
            subprocess.run((exe,), check=True)
    print("Field scheduling target parity and applicable growth checks passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="spill-check-", dir=ROOT / "build") as directory:
        check_spills(args.compiler.resolve(), Path(directory) / "pressure.dew")
        check_native_windows(args.compiler.resolve(), Path(directory))
        check_field_schedule(args.compiler.resolve(), Path(directory))


if __name__ == "__main__":
    main()
