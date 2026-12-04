"""Check opt-in spill diagnostics and object parity across native targets."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="spill-check-", dir=ROOT / "build") as directory:
        check_spills(args.compiler.resolve(), Path(directory) / "pressure.dew")


if __name__ == "__main__":
    main()
