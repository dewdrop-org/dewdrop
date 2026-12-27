#!/usr/bin/env python3
"""Verify the zero-AST direct-to-SSA Zig frontend (`fixtures/zig/`) across 4 targets."""

import argparse
import os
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


def extract_text_bytes(obj_path: Path) -> bytes:
    objcopy = shutil.which("llvm-objcopy") or shutil.which("objcopy")
    if not objcopy:
        raise RuntimeError("llvm-objcopy or objcopy is required for .text byte-identity check")
    out_bin = obj_path.with_suffix(".text.bin")
    run([objcopy, "-O", "binary", "--only-section=.text", str(obj_path), str(out_bin)])
    return out_bin.read_bytes()


def verify_zig_fixture(compiler: str, dewlink: str, name: str, inputs: list[str], tmp: Path):
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)

    # 1. Native x86_64 release + --verify-ir + execute
    obj_rel = tmp / f"{name}.o"
    exe = tmp / f"{name}"
    with open(obj_rel, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} x86_64 compile failed: {res.stderr.decode(errors='replace')}")
    run(
        [dewlink, "--target", "x86_64", "--os", "linux", "--compiler", compiler, str(obj_rel), "-o", str(exe)],
        env=env,
    )
    run([str(exe)], timeout=15)

    # 2. --opt=release --debug-info=full .text byte-identity
    obj_dbg = tmp / f"{name}_dbg.o"
    with open(obj_dbg, "wb") as f:
        res = subprocess.run(
            [
                compiler,
                "--opt=release",
                "--debug-info=full",
                "--verify-ir",
                "--target",
                "x86_64",
                "--os",
                "linux",
                *inputs,
            ],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} debug-info=full compile failed: {res.stderr.decode(errors='replace')}")
    rel_bytes = extract_text_bytes(obj_rel)
    dbg_bytes = extract_text_bytes(obj_dbg)
    if rel_bytes != dbg_bytes:
        raise RuntimeError(f"{name}: .text mismatch between --opt=release and --opt=release --debug-info=full")

    # 3. wasm32-wasi + --verify-ir + execute with wasmtime
    wasm_raw = tmp / f"{name}.wasm"
    wasm_linked = tmp / f"{name}_linked.wasm"
    with open(wasm_raw, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "wasm32-wasi", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} wasm32-wasi compile failed: {res.stderr.decode(errors='replace')}")
    run([dewlink, "--target", "wasm32-wasi", "--compiler", compiler, str(wasm_raw), "-o", str(wasm_linked)], env=env)
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")
    run([wasmtime, "-O", "memory-reservation=67108864", "-O", "memory-guard-size=0", str(wasm_linked)], timeout=15)

    # 4. Cross-ISA --verify-ir compile for aarch64 and riscv64
    for arch in ("aarch64", "riscv64"):
        obj_cross = tmp / f"{name}_{arch}.o"
        with open(obj_cross, "wb") as f:
            res = subprocess.run(
                [compiler, "--verify-ir", "--opt=release", "--target", arch, "--os", "linux", *inputs],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.PIPE,
                timeout=45,
            )
        if res.returncode != 0:
            raise RuntimeError(f"{name} {arch} compile failed: {res.stderr.decode(errors='replace')}")

    print(
        f"  [ok] {name}: x86_64 (run + debug .text eq, {len(rel_bytes)} B) "
        f"+ wasm32-wasi (run) + aarch64 + riscv64"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", default=str(ROOT / "build" / "dewdrop-dew"))
    ap.add_argument("--dewlink", default=str(ROOT / "build" / "dewlink"))
    args = ap.parse_args()

    print("check-zig:")
    with tempfile.TemporaryDirectory(prefix="dew_check_zig_") as td:
        tmp = Path(td)
        verify_zig_fixture(args.compiler, args.dewlink, "zig_core", [str(ROOT / "fixtures/zig/zig_core.zig")], tmp)
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_comptime_generics",
            [str(ROOT / "fixtures/zig/zig_comptime_generics.zig")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_interop",
            [str(ROOT / "fixtures/zig/zig_interop.dew"), str(ROOT / "fixtures/zig/zig_interop_lib.zig")],
            tmp,
        )
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_allocators",
            [str(ROOT / "stdlib/zig_rt.dew"), str(ROOT / "fixtures/zig/zig_allocators.zig")],
            tmp,
        )
    print("check-zig ok: all Zig frontend & Dew+Zig interop checks passed across 4 targets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
