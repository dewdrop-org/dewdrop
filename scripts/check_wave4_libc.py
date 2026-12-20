#!/usr/bin/env python3
"""Verify Wave 4 pure-Dew libc across x86_64, aarch64, riscv64, and wasm32-wasi, plus NEEDED==0."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run_cmd(cmd, expected=0, timeout=60):
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if proc.returncode != expected:
        raise AssertionError(
            f"command failed (exit {proc.returncode}, expected {expected}): {' '.join(map(str, cmd))}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc.stdout


def check_no_needed(exe: Path):
    out = run_cmd(["readelf", "-d", str(exe)]).decode("utf-8", "replace")
    if "NEEDED" in out:
        raise AssertionError(f"Expected 0 NEEDED dynamic libraries in {exe}, got:\n{out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dew-cli", type=Path, default=ROOT / "build" / "dew")
    parser.add_argument("--dewtest", type=Path, default=ROOT / "build" / "dewtest")
    parser.add_argument("--wasmtime", default="wasmtime")
    parser.add_argument(
        "--require-all",
        action="store_true",
        help="fail if any cross-target emulator (QEMU) or Wasmtime runtime is missing",
    )
    args = parser.parse_args()
    dew_cli = args.dew_cli.resolve()
    dewtest = args.dewtest.resolve()

    # 1. Pure-Dew unit tests for stdlib/libc_*.dew via dewtest
    libc_deps = [
        "stdlib/types.dew", "stdlib/bytes.dew", "stdlib/io.dew", "stdlib/fs.dew",
        "stdlib/path.dew", "stdlib/args.dew", "stdlib/env.dew", "stdlib/process.dew",
        "stdlib/time.dew", "stdlib/math.dew", "stdlib/libc_errno.dew",
        "stdlib/libc_malloc.dew", "stdlib/libc_string.dew", "stdlib/libc_ctype.dew",
        "stdlib/libc_stdlib.dew", "stdlib/libc_math.dew", "stdlib/libc_time.dew",
        "stdlib/libc_posix.dew", "stdlib/libc_printf.dew", "stdlib/libc_stdio.dew", "stdlib/libc_scanf.dew",
        "fixtures/c_libc/libc_pure_dew_test.dew",
    ]
    run_cmd([dewtest, "--no-auto-stdlib", *[str(ROOT / f) for f in libc_deps]])
    print("wave4 pure-Dew libc unit tests: PASS")

    with tempfile.TemporaryDirectory(prefix="dew-wave4-") as tmp:
        d = Path(tmp)

        # 2. Native x86_64: dew cc + NEEDED==0 + full E2E libc + argc/argv/FILE*/auto-fflush
        e2e_src = ROOT / "fixtures" / "c_libc" / "libc_full_e2e.c"
        e2e_exe = d / "libc_full_e2e_x86_64"
        run_cmd([dew_cli, "cc", "--verify-ir", "-o", e2e_exe, e2e_src])
        check_no_needed(e2e_exe)
        run_cmd([e2e_exe], expected=42)

        argv_src = ROOT / "fixtures" / "c_libc" / "argc_argv_stdio.c"
        argv_exe = d / "argc_argv_x86_64"
        run_cmd([dew_cli, "cc", "--verify-ir", "-o", argv_exe, argv_src])
        check_no_needed(argv_exe)
        probe_file = d / "probe.txt"
        out = run_cmd([argv_exe, "alpha", "42", str(probe_file)], expected=0)
        if out != b"argc=4:alpha":
            raise AssertionError(f"argc_argv_stdio stdout mismatch: got {out!r}, expected b'argc=4:alpha'")

        # Also test `dew run` directly on a `.c` file with arguments!
        out_run = run_cmd([dew_cli, "run", "--no-cache", argv_src, "--", "alpha", "42", str(probe_file)], expected=0)
        if out_run != b"argc=4:alpha":
            raise AssertionError(f"dew run .c stdout mismatch: got {out_run!r}")
        print("wave4 libc x86_64 (dew cc + dew run + NEEDED==0): PASS")

        verified = ["x86_64"]
        skipped = []

        # 3. Cross-target Linux AArch64 & RV64 under QEMU + NEEDED==0
        for arch, qnames in [("aarch64", ("qemu-aarch64", "qemu-aarch64-static")), ("riscv64", ("qemu-riscv64", "qemu-riscv64-static"))]:
            qemu = next((shutil.which(q) for q in qnames if shutil.which(q)), None)
            if not qemu:
                if args.require_all:
                    raise AssertionError(f"wave4 libc {arch}: required emulator {qnames[0]} not found on PATH")
                print(f"wave4 libc {arch}: SKIP ({qnames[0]} not found)")
                skipped.append(arch)
                continue
            exe = d / f"libc_full_e2e_{arch}"
            run_cmd([dew_cli, "cc", f"--target={arch}-linux", "--verify-ir", "-o", exe, e2e_src])
            check_no_needed(exe)
            run_cmd([qemu, exe], expected=42)
            print(f"wave4 libc {arch} (QEMU + NEEDED==0): PASS")
            verified.append(arch)

        # 4. Wasm32-WASI under Wasmtime!
        wasmtime = shutil.which(args.wasmtime)
        if not wasmtime:
            if args.require_all:
                raise AssertionError(f"wave4 libc wasm32-wasi: required runtime {args.wasmtime} not found on PATH")
            print(f"wave4 libc wasm32-wasi: SKIP ({args.wasmtime} not found)")
            skipped.append("wasm32-wasi")
        else:
            wasm = d / "libc_full_e2e.wasm"
            run_cmd([dew_cli, "cc", "--target=wasm32-wasi", "--verify-ir", "-o", wasm, e2e_src])
            run_cmd([wasmtime, "run", wasm], expected=42)
            print("wave4 libc wasm32-wasi (Wasmtime): PASS")
            verified.append("wasm32-wasi")

    if skipped:
        print(f"wave4 pure-Dew libc ok: verified=[{', '.join(verified)}], skipped=[{', '.join(skipped)}]")
    else:
        print(f"wave4 pure-Dew libc ok: all targets verified ({', '.join(verified)})!")


if __name__ == "__main__":
    main()
