#!/usr/bin/env python3
"""Run mixed GP/FP indirect scalar calls on Linux x86-64, AArch64, and RV64."""

import argparse
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SELF_HOST = ROOT / "self_host"
SOURCE = ROOT / "fixtures/proofs/indirect-mixed-arguments.dew"
TARGETS = {
    "x86_64": ("x86_64", "max"),
    "aarch64": ("aarch64", "max"),
    "riscv64": ("riscv64", "rv64,v=true,vext_spec=v1.0,elen=64"),
}


def run(command: list, status: int = 0) -> subprocess.CompletedProcess:
    result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=30)
    if result.returncode != status:
        output = result.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"{' '.join(map(str, command))} exited {result.returncode}, expected {status}\n{output}")
    return result


def link(compiler: Path, linker: Path | None, target: str, obj: Path, executable: Path,
         compiler_host: bool = False) -> None:
    flags = ["--compiler-host"] if compiler_host else []
    if linker is None:
        from native_link import dewlink_command
        run(dewlink_command(f"linux-{target}", obj, executable, "--compiler", compiler, *flags))
    else:
        run([linker, "--target", target, "--os", "linux", "--compiler", compiler, obj, "-o", executable, *flags])


def force_snapshot_compiler(compiler: Path, linker: Path | None, host: str, temporary: Path) -> Path:
    if platform.system() != "Linux" or host not in TARGETS:
        raise RuntimeError("building the forced-snapshot compiler requires a supported Linux host")
    emitter = SELF_HOST / "30_backends" / "native_ptr_emit.dew"
    source = emitter.read_bytes()
    marker = b"var snapshot = false;"
    if source.count(marker) != 1:
        raise RuntimeError("could not uniquely locate the indirect snapshot selection")
    forced_source = temporary / emitter.name
    forced_source.write_bytes(source.replace(marker, b"var snapshot = true;"))
    sources = [forced_source if Path(name).name == emitter.name else SELF_HOST / name
               for line in (SELF_HOST / "sources.txt").read_text().splitlines()
               if (name := line.strip()) and not name.startswith("#")]
    obj = temporary / "force-snapshot.o"
    executable = temporary / "force-snapshot"
    obj.write_bytes(run([compiler, "--target", host, "--os", "linux", *sources]).stdout)
    link(compiler, linker, host, obj, executable, compiler_host=True)
    return executable


def check_target(compiler: Path, linker: Path | None, target: str, runner: list, temporary: Path) -> None:
    compile_command = [compiler, "--target", target, "--os", "linux", SOURCE]
    report = run([*compile_command, "--dump-ir", "--no-optimize", "--guards"])
    if report.stdout.count(b"call.indirect") != 4:
        raise RuntimeError(f"{target} compiler did not report four indirect calls")
    obj = temporary / f"{target}.o"
    executable = temporary / target
    compiled = run(compile_command)
    if not compiled.stdout.startswith(b"\x7fELF"):
        raise RuntimeError(f"{target} compiler did not produce an ELF object")
    obj.write_bytes(compiled.stdout)
    link(compiler, linker, target, obj, executable)
    result = run([*runner, executable], 42)
    if result.stdout or result.stderr:
        raise RuntimeError(f"{target} fixture produced unexpected output")
    print(f"{target} passed mixed, reverse mixed, six-GP, and FP-return indirect calls")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--linker", type=Path, help="optional native Dew linker executable")
    parser.add_argument("--target", choices=TARGETS, action="append", help="default: all three targets")
    parser.add_argument("--force-snapshot", action="store_true",
                        help="repeat with a private compiler built from the working tree that forces snapshot emission")
    for qemu, _ in TARGETS.values():
        parser.add_argument(f"--qemu-{qemu}", type=Path, help="Linux user-mode QEMU executable")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    host = platform.machine().lower()
    if host == "amd64":
        host = "x86_64"
    try:
        compiler = args.compiler.resolve(strict=True)
        linker = args.linker.resolve(strict=True) if args.linker else None
        with tempfile.TemporaryDirectory(prefix="indirect-arguments-", dir=build) as directory:
            temporary = Path(directory)
            runners = {}
            for target in args.target or TARGETS:
                qemu, cpu = TARGETS[target]
                explicit = getattr(args, f"qemu_{qemu}")
                runner = []
                if explicit or platform.system() != "Linux" or host != target:
                    path = explicit or shutil.which(f"qemu-{qemu}") or shutil.which(f"qemu-{qemu}-static")
                    if not path:
                        raise RuntimeError(f"{target} needs qemu-{qemu} or --qemu-{qemu}")
                    runner = [Path(path).resolve(strict=True), "-cpu", cpu]
                runners[target] = runner
                check_target(compiler, linker, target, runner, temporary)
            if args.force_snapshot:
                forced = force_snapshot_compiler(compiler, linker, host, temporary)
                print("Repeating with a private compiler that forces indirect argument snapshots")
                for target, runner in runners.items():
                    check_target(forced, linker, target, runner, temporary)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
