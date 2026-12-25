#!/usr/bin/env python3
"""Verify Wave 1 C99 IR/backend prerequisites across x86_64, aarch64, riscv64, and wasm32."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_name_resolution import ROOT, link


FIXTURES = [
    "union_layout.dew",
    "cross_block_alloca.dew",
    "wide_fnptr.dew",
    "reloc_statics.dew",
    "variadics.dew",
]


def run_cmd(cmd, expected=0, timeout=30):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if proc.returncode != expected:
        raise AssertionError(
            f"command failed (exit {proc.returncode}, expected {expected}): {' '.join(map(str, cmd))}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc.stdout


def test_native(directory, compiler, arch, fixture, opt_flags, qemu=None):
    src = ROOT / "fixtures" / "c_prereqs" / fixture
    stem = f"{arch}-{'opt' if not opt_flags else 'noopt'}-{src.stem}"
    obj = directory / f"{stem}.o"
    exe = directory / stem
    obj_bytes = run_cmd([compiler, f"--target={arch}", "--os=linux", "--verify-ir", *opt_flags, src])
    obj.write_bytes(obj_bytes)
    link(f"linux-{arch}", obj, exe, compiler)
    cmd = [qemu, exe] if qemu else [exe]
    run_cmd(cmd, expected=42)


def test_wasm(directory, compiler, fixture, opt_flags, wasmtime):
    src = ROOT / "fixtures" / "c_prereqs" / fixture
    stem = f"wasm32-{'opt' if not opt_flags else 'noopt'}-{src.stem}"
    fs_src = directory / f"{stem}.dew"
    text = src.read_text(encoding="utf-8")
    fs_src.write_text("freestanding;\n" + text.replace("pub fn main()", "export fn main()"), encoding="utf-8")
    wasm = directory / f"{stem}.wasm"
    wasm_bytes = run_cmd([compiler, "--target=wasm32-unknown", "--verify-ir", *opt_flags, fs_src])
    wasm.write_bytes(wasm_bytes)
    out = run_cmd([wasmtime, "run", "--invoke", "main", wasm]).strip()
    if out != b"42":
        raise AssertionError(f"wasm32 {fixture} ({opt_flags}) returned {out!r}, expected b'42'")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--wasmtime", default="wasmtime")
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    qemu_a64 = shutil.which("qemu-aarch64") or shutil.which("qemu-aarch64-static")
    qemu_rv64 = shutil.which("qemu-riscv64") or shutil.which("qemu-riscv64-static")
    wasmtime = shutil.which(args.wasmtime)
    if os.environ.get("CI"):
        missing = []
        if not qemu_a64:
            missing.append("qemu-aarch64")
        if not qemu_rv64:
            missing.append("qemu-riscv64")
        if not wasmtime:
            missing.append(args.wasmtime)
        if missing:
            raise RuntimeError(f"required CI tools missing on PATH: {', '.join(missing)}")

    with tempfile.TemporaryDirectory(prefix="wave1-prereqs-", dir=ROOT / "build") as tmp:
        directory = Path(tmp)
        for fixture in FIXTURES:
            # Verify --dump-ir and --verify-after-each-pass on x86_64
            src = ROOT / "fixtures" / "c_prereqs" / fixture
            run_cmd([compiler, "--target=x86_64", "--os=linux", "--verify-after-each-pass", src])
            dump = run_cmd([compiler, "--target=x86_64", "--os=linux", "--dump-ir", src])
            if fixture == "variadics.dew":
                for tok in (b"va.start", b"va.arg", b"va.copy", b"va.end"):
                    if tok not in dump:
                        raise AssertionError(f"missing {tok!r} in --dump-ir for variadics.dew")

            for opt_flags in ((), ("--no-optimize",)):
                test_native(directory, compiler, "x86_64", fixture, opt_flags)
                if qemu_a64:
                    test_native(directory, compiler, "aarch64", fixture, opt_flags, qemu=qemu_a64)
                if qemu_rv64:
                    test_native(directory, compiler, "riscv64", fixture, opt_flags, qemu=qemu_rv64)
                if wasmtime:
                    test_wasm(directory, compiler, fixture, opt_flags, wasmtime)
            print(f"PASS: {fixture} (x86_64{', aarch64' if qemu_a64 else ''}{', riscv64' if qemu_rv64 else ''}{', wasm32' if wasmtime else ''}; opt + no-opt + verify-after-each-pass)")

    print("ALL WAVE 1 PREREQUISITE FIXTURES PASSED!")


if __name__ == "__main__":
    main()
