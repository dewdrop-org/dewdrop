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


NEGATIVE_ZIG_CASES = [
    # 1. Non-bool in boolean positions
    ("if_int", "pub fn main() void { var x: i32 = 7; if (x) {} }"),
    ("if_lit", "pub fn main() void { if (7) {} }"),
    ("if_float", "pub fn main() void { var f: f64 = 1.5; if (f) {} }"),
    ("while_int", "pub fn main() void { var x: i32 = 7; while (x) { break; } }"),
    ("not_int", "pub fn main() void { var x: i32 = 7; _ = !x; }"),
    ("and_int_lhs", "pub fn main() void { var x: i32 = 7; _ = x and true; }"),
    ("and_int_rhs", "pub fn main() void { var x: i32 = 7; var b: bool = true; _ = b and x; }"),
    ("or_int_lhs", "pub fn main() void { var x: i32 = 7; _ = x or false; }"),
    ("or_int_rhs", "pub fn main() void { var x: i32 = 7; var b: bool = false; _ = b or x; }"),
    # 2. Const immutability & *const enforcement
    ("assign_const_scalar", "pub fn main() void { const x: i32 = 1; x = 2; }"),
    ("assign_const_struct", "const S = struct { x: i32 }; pub fn main() void { const s: S = .{ .x = 1 }; s.x = 2; }"),
    ("assign_const_arr", "pub fn main() void { const a: [2]i32 = .{ 1, 2 }; a[0] = 3; }"),
    ("assign_const_ptr_deref", "pub fn main() void { const x: i32 = 1; const p: *const i32 = &x; p.* = 2; }"),
    ("const_ptr_to_mut_ptr", "pub fn main() void { const x: i32 = 1; const p: *i32 = &x; _ = p; }"),
    ("ptrcast_drops_const", "pub fn main() void { const x: i32 = 1; const p: *const i32 = &x; const q: *i32 = @ptrCast(p); _ = q; }"),
    ("assign_rvalue", "pub fn main() void { 7 = 8; }"),
    ("assign_param", "fn f(x: i32) void { x = 2; } pub fn main() void { f(1); }"),
    # 3. Variable init / assign / return type mismatches
    ("var_bool_int", "pub fn main() void { var x: i32 = 7; const b: bool = x; _ = b; }"),
    ("var_int_bool", "pub fn main() void { var b: bool = true; const x: i32 = b; _ = x; }"),
    ("var_narrow_u64_u32", "pub fn main() void { var a: u64 = 1; const b: u32 = a; _ = b; }"),
    ("var_sign_flip", "pub fn main() void { var a: i32 = 1; const b: u32 = a; _ = b; }"),
    ("var_float_to_int", "pub fn main() void { var f: f64 = 1.5; const x: i64 = f; _ = x; }"),
    ("var_int_to_float_lossy", "pub fn main() void { var x: i64 = 1; const f: f64 = x; _ = f; }"),
    ("var_u25_to_f32_lossy", "pub fn main() void { var x: u25 = 1; const f: f32 = x; _ = f; }"),
    ("assign_mismatch", "pub fn main() void { var x: i32 = 1; var b: bool = true; x = b; }"),
    ("assign_narrow", "pub fn main() void { var x: u32 = 1; var y: u64 = 2; x = y; }"),
    ("return_mismatch", "fn f() i32 { var b: bool = true; return b; } pub fn main() void { _ = f(); }"),
    ("return_narrow", "fn f() u32 { var x: u64 = 1; return x; } pub fn main() void { _ = f(); }"),
    # 4. Call arity & arg type mismatches
    ("call_too_few", "fn f(a: i32, b: i32) i32 { return a + b; } pub fn main() void { _ = f(1); }"),
    ("call_too_many", "fn f(a: i32) i32 { return a; } pub fn main() void { _ = f(1, 2); }"),
    ("call_arg_bool_int", "fn f(a: i32) i32 { return a; } pub fn main() void { var b: bool = true; _ = f(b); }"),
    ("call_arg_narrow", "fn f(a: u32) u32 { return a; } pub fn main() void { var x: u64 = 1; _ = f(x); }"),
    ("call_const_to_mut_ptr", "fn f(p: *i32) void { p.* = 1; } pub fn main() void { const x: i32 = 0; f(&x); }"),
    # 5. @bitCast, @as, binary ops, optional void
    ("bitcast_size_mismatch", "pub fn main() void { var x: u64 = 1; const y: u32 = @bitCast(x); _ = y; }"),
    ("bitcast_size_mismatch_small", "pub fn main() void { var x: u8 = 1; const y: u16 = @bitCast(x); _ = y; }"),
    ("as_bool_int", "pub fn main() void { var x: i32 = 7; const b = @as(bool, x); _ = b; }"),
    ("as_narrow", "pub fn main() void { var x: u64 = 1; const y = @as(u32, x); _ = y; }"),
    ("as_float_to_int", "pub fn main() void { var f: f64 = 1.5; const x = @as(i64, f); _ = x; }"),
    ("bool_add", "pub fn main() void { var a: bool = true; var b: bool = false; _ = a + b; }"),
    ("ptr_add", "pub fn main() void { var x: i32 = 1; const p: *i32 = &x; _ = p + p; }"),
    ("mixed_sign_add", "pub fn main() void { var a: i32 = 1; var b: u32 = 2; _ = a + b; }"),
    ("opt_eq_void", "pub fn main() void { var o: ?i32 = 5; _ = (o == {}); }"),
]


def verify_zig_negative(compiler: str, tmp: Path):
    neg_dir = tmp / "negative"
    neg_dir.mkdir(exist_ok=True)
    zig_rt = str(ROOT / "stdlib/zig_rt.dew")
    failed = []
    for name, src in NEGATIVE_ZIG_CASES:
        p = neg_dir / f"{name}.zig"
        p.write_text(src + "\n", encoding="utf-8")
        res = subprocess.run(
            [compiler, "--target", "x86_64", "--os", "linux", str(p), zig_rt],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=15,
        )
        if res.returncode != 1:
            failed.append((name, res.returncode, res.stderr.decode(errors="replace").strip()[:120]))
    if failed:
        lines = [f"  {n}: rc={rc} {err}" for n, rc, err in failed]
        raise RuntimeError(f"negative Zig type-check suite failed ({len(failed)}/{len(NEGATIVE_ZIG_CASES)}):\n" + "\n".join(lines))
    print(f"  [ok] zig_negative: {len(NEGATIVE_ZIG_CASES)}/{len(NEGATIVE_ZIG_CASES)} invalid programs rejected cleanly (rc=1)")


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
        verify_zig_fixture(
            args.compiler,
            args.dewlink,
            "zig_typecheck_regressions",
            [str(ROOT / "stdlib/zig_rt.dew"), str(ROOT / "fixtures/zig/zig_typecheck_regressions.zig")],
            tmp,
        )
        verify_zig_negative(args.compiler, tmp)
    print("check-zig ok: all Zig frontend & Dew+Zig interop checks passed across 4 targets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
