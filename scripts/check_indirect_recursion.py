#!/usr/bin/env python3
"""Check static indirect recursion diagnostics and run acyclic pointer calls."""

import argparse
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "proofs"
NATIVE = ("--target", "x86_64", "--os", "linux")
UNOPTIMIZED = ("--dump-ir", "--no-optimize", "--guards")
TIMEOUT = 20
REJECTED = {
    "known-cycle": ("known_cycle",),
    "late-cycle": ("call_supplied", "late_cycle"),
    "guarded-cycle": ("call_checked", "guarded_cycle"),
    "merged-cycle": ("merged_cycle",),
}
ACYCLIC = {
    "known-targets": 3,
    "address-only": 0,
    "separate-signatures": 2,
    "guarded-entry": 2,
}


def fixture(name: str) -> Path:
    return FIXTURES / f"indirect-{name}.dew"


def run(command):
    return subprocess.run(command, capture_output=True, timeout=TIMEOUT)


def fail(name: str, operation: str, result) -> None:
    raise RuntimeError(
        f"{fixture(name).name}: {operation} returned {result.returncode}; "
        f"stdout has {len(result.stdout)} bytes; stderr is {result.stderr.decode(errors='replace')!r}"
    )


def check_rejected(compiler: Path) -> None:
    for name, routines in REJECTED.items():
        messages = {
            f"dewdrop: recursive function `{routine}` must be declared with `recursive fn`".encode()
            for routine in routines
        }
        for options in (NATIVE, (*NATIVE, *UNOPTIMIZED)):
            result = run([compiler, *options, fixture(name)])
            if result.returncode != 1 or result.stdout or not result.stderr:
                fail(name, "static rejection", result)
            if result.stderr.splitlines()[0] not in messages:
                fail(name, "recursion diagnostic", result)


def checked_dump(compiler: Path, name: str, calls: int) -> bytes:
    result = run([compiler, *NATIVE, *UNOPTIMIZED, fixture(name)])
    if result.returncode or result.stderr or result.stdout.count(b"call.indirect") != calls:
        fail(name, "indirect-call tape check", result)
    if b"addr.func" not in result.stdout:
        fail(name, "function-address tape check", result)
    return result.stdout


def native_object(compiler: Path, name: str) -> bytes:
    result = run([compiler, *NATIVE, fixture(name)])
    if result.returncode or result.stderr or not result.stdout.startswith(b"\x7fELF"):
        fail(name, "native compilation", result)
    return result.stdout


def check_cutpoint(compiler: Path) -> None:
    dump = checked_dump(compiler, "cutpoint", 1)
    prologue = b"guard.recursion ;; prologue"
    _, entry, rest = dump.partition(b"\nfunc marked_entry:\n")
    marked = rest.partition(b"\nfunc ")[0]
    if not entry or marked.count(prologue) != 1 or dump.count(prologue) != 1:
        raise RuntimeError("indirect-cutpoint.dew did not emit exactly one marked recursion prologue")
    native_object(compiler, "cutpoint")


def check_acyclic(compiler: Path, runner: tuple[str, ...], directory: Path) -> None:
    for name, calls in ACYCLIC.items():
        checked_dump(compiler, name, calls)
        obj = directory / f"{name}.o"
        obj.write_bytes(native_object(compiler, name))
        executable = directory / name
        linked = run([
            sys.executable, ROOT / "scripts" / "link_native.py", "linux-x86_64", obj, executable,
            "--runtime-dew", compiler,
        ])
        if linked.returncode:
            fail(name, "native link", linked)
        result = run([*runner, executable])
        if (result.returncode, result.stdout, result.stderr) != (42, b"", b""):
            fail(name, "acyclic execution", result)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve(strict=True)
    runner = ()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        qemu = shutil.which("qemu-x86_64") or shutil.which("qemu-x86_64-static")
        if not qemu:
            parser.error("Linux x86-64 or qemu-x86_64 is required for the acyclic execution checks")
        runner = (qemu, "-cpu", "max")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="indirect-recursion-", dir=build) as temporary:
            check_rejected(compiler)
            check_cutpoint(compiler)
            check_acyclic(compiler, runner, Path(temporary))
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"{error}\n")
    print(f"Checked {len(REJECTED)} indirect recursion diagnostics and the marked cutpoint.")
    print(f"Ran {len(ACYCLIC)} acyclic native controls for function pointers.")


if __name__ == "__main__":
    main()
