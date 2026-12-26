#!/usr/bin/env python3
"""Verify DewIR contract invariants and multi-target parity (Wave 1 gate)."""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, *, cwd=ROOT, env=None, timeout=45):
    res = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"command failed (exit {res.returncode}): {' '.join(map(str, cmd))}\n"
            f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )
    return res


def check_no_frontend_leaks():
    """Ensure 20_midend/ and 30_backends/ use generic capability flags, never is_c_abi_fn/MOD_INFO_C_STATE."""
    bad = []
    pat = re.compile(r"\b(is_c_abi_fn|MOD_INFO_C_STATE)\b")
    for sub in ("self_host/20_midend", "self_host/30_backends"):
        for p in sorted((ROOT / sub).glob("*.dew")):
            for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                code = line.split("//", 1)[0]
                if pat.search(code):
                    bad.append(f"{p.relative_to(ROOT)}:{lineno}: {line.strip()}")
    if bad:
        raise RuntimeError(
            "language-specific frontend leak(s) found in midend/backends:\n" + "\n".join(bad)
        )
    print("  [ok] zero is_c_abi_fn / MOD_INFO_C_STATE leaks in 20_midend/ & 30_backends/")


def extract_text_bytes(obj_path: Path) -> bytes:
    objcopy = shutil.which("llvm-objcopy") or shutil.which("objcopy")
    if not objcopy:
        raise RuntimeError("llvm-objcopy or objcopy is required for .text byte-identity check")
    out_bin = obj_path.with_suffix(".text.bin")
    run([objcopy, "-O", "binary", "--only-section=.text", str(obj_path), str(out_bin)])
    return out_bin.read_bytes()


def verify_fixture(compiler: str, dewlink: str, name: str, inputs: list[str], tmp: Path):
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)

    # 1. Native x86_64 release + --verify-ir + execute
    obj_rel = tmp / f"{name}.o"
    exe = tmp / f"{name}"
    with open(obj_rel, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--target", "x86_64", "--os", "linux", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} x86_64 compile failed: {res.stderr.decode(errors='replace')}")
    run([dewlink, "--target", "x86_64", "--os", "linux", "--compiler", compiler, str(obj_rel), "-o", str(exe)], env=env)
    run([str(exe)], timeout=15)

    # 2. --opt=release --debug-info=full .text byte-identity
    obj_dbg = tmp / f"{name}_dbg.o"
    with open(obj_dbg, "wb") as f:
        res = subprocess.run(
            [compiler, "--opt=release", "--debug-info=full", "--verify-ir", "--target", "x86_64", "--os", "linux", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} debug-info=full compile failed: {res.stderr.decode(errors='replace')}")
    if extract_text_bytes(obj_rel) != extract_text_bytes(obj_dbg):
        raise RuntimeError(f"{name}: .text mismatch between --opt=release and --opt=release --debug-info=full")

    # 3. wasm32-wasi + --verify-ir + execute with wasmtime
    wasm_raw = tmp / f"{name}.wasm"
    wasm_linked = tmp / f"{name}_linked.wasm"
    with open(wasm_raw, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--target", "wasm32-wasi", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} wasm32-wasi compile failed: {res.stderr.decode(errors='replace')}")
    run([dewlink, "--target", "wasm32-wasi", str(wasm_raw), "-o", str(wasm_linked)], env=env)
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi parity execution")
    run([wasmtime, str(wasm_linked)], timeout=15)

    # 4. Cross-ISA --verify-ir compile for aarch64 and riscv64
    for arch in ("aarch64", "riscv64"):
        obj_cross = tmp / f"{name}_{arch}.o"
        with open(obj_cross, "wb") as f:
            res = subprocess.run(
                [compiler, "--verify-ir", "--target", arch, "--os", "linux", *inputs],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.PIPE,
                timeout=45,
            )
        if res.returncode != 0:
            raise RuntimeError(f"{name} {arch} compile failed: {res.stderr.decode(errors='replace')}")

    print(f"  [ok] {name}: x86_64 (run + debug .text eq) + wasm32-wasi (run) + aarch64 + riscv64")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", default=str(ROOT / "build" / "dewdrop-dew"))
    ap.add_argument("--dewlink", default=str(ROOT / "build" / "dewlink"))
    args = ap.parse_args()

    print("check-dewir-parity:")
    check_no_frontend_leaks()
    with tempfile.TemporaryDirectory(prefix="dewir_parity_") as td:
        tmp = Path(td)
        verify_fixture(args.compiler, args.dewlink, "parity_trunc_sat", [str(ROOT / "fixtures/dewir/parity_trunc_sat.c")], tmp)
        verify_fixture(
            args.compiler,
            args.dewlink,
            "parity_fma",
            [str(ROOT / "fixtures/dewir/parity_fma.k1"), str(ROOT / "stdlib/k1_rt.dew")],
            tmp,
        )
        verify_fixture(
            args.compiler,
            args.dewlink,
            "parity_atomics",
            [str(ROOT / "fixtures/dewir/parity_atomics.dew")],
            tmp,
        )
    print("check-dewir-parity ok: all DewIR contract & 4-target parity checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
