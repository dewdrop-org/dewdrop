#!/usr/bin/env python3
"""Verify Wave 3 Direct-to-SSA C99 frontend + mixed .c/.dew compilation across x86_64, aarch64, riscv64, and wasm32."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from check_name_resolution import ROOT, link


SINGLE_FIXTURES = [
    "arith_casts_floats.c",
    "pointers_arrays_strings.c",
    "structs_unions_bitfields.c",
    "control_flow_switch_goto.c",
    "fnptr_globals_variadics.c",
]

MIXED_FIXTURE = ["mixed_main.dew", "mixed_a.c", "mixed_b.c"]


def run_cmd(cmd, expected=0, timeout=30):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if proc.returncode != expected:
        raise AssertionError(
            f"command failed (exit {proc.returncode}, expected {expected}): {' '.join(map(str, cmd))}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc.stdout


def preprocess_c(dew_cli, src: Path, dst: Path, target_str: str):
    out = run_cmd([dew_cli, "cc", "-E", f"--target={target_str}", src])
    dst.write_bytes(out)


def prepare_inputs(dew_cli, directory: Path, stem: str, files, target_str: str, wasm_freestanding: bool):
    prepared = []
    for f in files:
        src = ROOT / "fixtures" / "c_frontend" / f
        if src.suffix == ".c":
            pp = directory / f"{stem}_{src.stem}.c"
            preprocess_c(dew_cli, src, pp, target_str)
            prepared.append(pp)
        else:
            if wasm_freestanding:
                fs = directory / f"{stem}_{src.stem}.dew"
                text = src.read_text(encoding="utf-8")
                fs.write_text("freestanding;\n" + text.replace("pub fn main()", "export fn main()"), encoding="utf-8")
                prepared.append(fs)
            else:
                prepared.append(src)
    return prepared


def test_native(directory, compiler, dew_cli, arch, label, files, opt_flags, qemu=None):
    stem = f"{arch}-{'opt' if not opt_flags else 'noopt'}-{label}"
    inputs = prepare_inputs(dew_cli, directory, stem, files, f"{arch}-linux", False)
    obj = directory / f"{stem}.o"
    exe = directory / stem
    obj_bytes = run_cmd([compiler, f"--target={arch}", "--os=linux", "--verify-after-each-pass", *opt_flags, *inputs])
    obj.write_bytes(obj_bytes)
    link(f"linux-{arch}", obj, exe, compiler)
    cmd = [qemu, exe] if qemu else [exe]
    run_cmd(cmd, expected=42)


def test_wasm(directory, compiler, dew_cli, label, files, opt_flags, wasmtime):
    stem = f"wasm32-{'opt' if not opt_flags else 'noopt'}-{label}"
    inputs = prepare_inputs(dew_cli, directory, stem, files, "wasm32-unknown", True)
    wasm = directory / f"{stem}.wasm"
    # For pure .c on wasm32-unknown, add a tiny freestanding Dew header stub only if no .dew file is present
    if all(p.suffix == ".c" for p in inputs):
        fs_stub = directory / f"{stem}_fs.dew"
        fs_stub.write_text("freestanding;\n", encoding="utf-8")
        inputs = [fs_stub, *inputs]
    wasm_bytes = run_cmd([compiler, "--target=wasm32-unknown", "--verify-after-each-pass", *opt_flags, *inputs])
    wasm.write_bytes(wasm_bytes)
    out = run_cmd([wasmtime, "run", "--invoke", "main", wasm]).strip()
    if out != b"42":
        raise AssertionError(f"wasm32 {label} ({opt_flags}) returned {out!r}, expected b'42'")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--dew-cli", type=Path, default=ROOT / "build" / "dew")
    parser.add_argument("--wasmtime", default="wasmtime")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    dew_cli = args.dew_cli.resolve()

    cases = [(Path(f).stem, [f]) for f in SINGLE_FIXTURES] + [("mixed_c_dew", MIXED_FIXTURE)]

    with tempfile.TemporaryDirectory(prefix="dew-wave3-") as tmp:
        directory = Path(tmp)
        ran = 0
        for opt_flags in ([], ["--opt=debug"]):
            for label, files in cases:
                test_native(directory, compiler, dew_cli, "x86_64", label, files, opt_flags)
                ran += 1
        print(f"wave3 c-frontend x86_64: {len(cases)}x2 PASS")

        for arch, qemu_names in [("aarch64", ("qemu-aarch64", "qemu-aarch64-static")), ("riscv64", ("qemu-riscv64", "qemu-riscv64-static"))]:
            qemu = next((shutil.which(q) for q in qemu_names if shutil.which(q)), None)
            if not qemu:
                print(f"wave3 c-frontend {arch}: SKIP ({qemu_names[0]} not found)")
                continue
            for opt_flags in ([], ["--opt=debug"]):
                for label, files in cases:
                    test_native(directory, compiler, dew_cli, arch, label, files, opt_flags, qemu=qemu)
                    ran += 1
            print(f"wave3 c-frontend {arch}: {len(cases)}x2 PASS")

        wasmtime = shutil.which(args.wasmtime)
        if wasmtime:
            for opt_flags in ([], ["--opt=debug"]):
                for label, files in cases:
                    test_wasm(directory, compiler, dew_cli, label, files, opt_flags, wasmtime)
                    ran += 1
            print(f"wave3 c-frontend wasm32: {len(cases)}x2 PASS")
        else:
            print("wave3 c-frontend wasm32: SKIP (wasmtime not found)")

        print(f"wave3 c-frontend ok: {ran} target-fixture runs passed")


if __name__ == "__main__":
    main()
