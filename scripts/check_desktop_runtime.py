"""Cross-link the desktop runtime and run the hard slice when a loader is available."""

if not __debug__:
    raise SystemExit("check_desktop_runtime.py requires assertions; do not run Python with -O")

import argparse
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def run(*args, status=0):
    process = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=90)
    if process.returncode != status:
        raise AssertionError(f"{args!r} exited {process.returncode}, expected {status}\n"
                             + process.stderr.decode(errors="replace"))
    return process.stdout, process.stderr


def check(args, directory):
    expected = bytes.fromhex((ROOT / "fixtures" / "hard_slice.hex").read_text())
    executed = []
    host_machine = {"AMD64": "x86_64", "ARM64": "aarch64", "arm64": "aarch64"}.get(
        platform.machine(), platform.machine())
    for arch in ("x86_64", "aarch64"):
        program = directory / f"{arch}.o"
        run(args.compiler, f"-Dtarget={arch}", ROOT / "fixtures" / "hard_slice.dw", program)
        for host in ("macos", "windows"):
            target = f"{host}-{arch}"
            exe = directory / (target + (".exe" if host == "windows" else ""))
            command = [sys.executable, ROOT / "scripts" / "link_native.py", target, program, exe,
                       "--zig", args.zig, "--fixture-host"]
            run(*command)
            if host == "macos":
                imports, _ = run(args.objdump, "--macho", "--dylibs-used", exe)
                assert re.findall(rb"^\s+(/[^ ]+)", imports, re.M) == [b"/usr/lib/libSystem.B.dylib"]
            else:
                imports, _ = run(args.readobj, "--coff-imports", exe)
                assert re.findall(rb"Name: (\S+\.dll)", imports, re.I) == [b"KERNEL32.dll"]
                for name in (b"VirtualAlloc", b"VirtualProtect", b"WriteFile", b"ExitProcess", b"CreateThread"):
                    assert name in imports
            print(f"{target}: linked and system imports verified")

            if arch == host_machine and (host, sys.platform) in (("macos", "darwin"), ("windows", "win32")):
                launcher = (exe,)
            elif host == "windows" and arch == "x86_64" and args.wine:
                launcher = (args.wine, exe)
            else:
                continue
            output, errors = run(*launcher)
            if output != expected or b"trap:" in errors:
                raise AssertionError(f"{target} hard slice produced {output.hex()} and {errors!r}")
            for mode in ("trap", "callback-trap"):
                output, errors = run(*launcher, mode, status=70)
                if output or b"trap: assertion failed" not in errors.splitlines():
                    raise AssertionError(f"{target} {mode} produced {output!r} and {errors!r}")
            arrays = directory / f"{target}-arrays.o"
            run(args.compiler, f"-Dtarget={arch}", ROOT / "fixtures" / "growable-arrays.dew", arrays)
            executable = directory / (f"{target}-arrays" + (".exe" if host == "windows" else ""))
            run(sys.executable, ROOT / "scripts" / "link_native.py", target, arrays, executable, "--zig", args.zig)
            output, errors = run(*launcher[:-1], executable, status=42)
            if output or b"trap:" in errors:
                raise AssertionError(f"{target} arrays produced {output!r} and {errors!r}")
            executed.append(target)
    print("Executed hard-slice and trap modes on " + (", ".join(executed) if executed else "no desktop loader"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=ROOT / "build" / "dewdrop")
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--readobj", default="llvm-readobj")
    parser.add_argument("--wine")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-desktop-") as temporary:
        check(args, Path(temporary))


if __name__ == "__main__":
    main()
