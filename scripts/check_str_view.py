#!/usr/bin/env python3
"""Verify first-class StrView and unified .len/.length across all 4 targets, IR verification, traps, and diagnostics."""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys
import tempfile

from native_link import dewlink_command

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "str-view.dew"


def run(cmd: list[str], *, cwd: pathlib.Path = ROOT, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False, timeout=60)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed ({proc.returncode}): {cmd}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc


def compile_source(
    compiler: pathlib.Path,
    src_path: pathlib.Path,
    *,
    target: str = "x86_64",
    os_name: str | None = "linux",
    extra_args: list[str] | None = None,
    expect_ok: bool = True,
) -> subprocess.CompletedProcess:
    args = [str(compiler), f"--target={target}"]
    if os_name is not None:
        args.append(f"--os={os_name}")
    if extra_args:
        args.extend(extra_args)
    args.append(str(src_path))
    proc = run(args, check=False)
    if expect_ok and proc.returncode != 0:
        raise AssertionError(
            f"expected compile success for {src_path} ({target} {extra_args or []}), got {proc.returncode}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(f"expected compile failure for {src_path} ({target}), but compilation succeeded")
    return proc


def build_and_run_native(
    compiler: pathlib.Path,
    tmp: pathlib.Path,
    name: str,
    src_path: pathlib.Path,
    *,
    extra_args: list[str] | None = None,
) -> subprocess.CompletedProcess:
    obj = tmp / f"{name}.o"
    exe = tmp / f"{name}.exe"
    proc = compile_source(compiler, src_path, target="x86_64", os_name="linux", extra_args=extra_args, expect_ok=True)
    obj.write_bytes(proc.stdout)
    run(dewlink_command("linux-x86_64", obj, exe, "--compiler", compiler))
    return run([str(exe)], check=False)


def build_and_run_wasm(
    compiler: pathlib.Path,
    tmp: pathlib.Path,
    name: str,
    src_path: pathlib.Path,
    *,
    extra_args: list[str] | None = None,
) -> subprocess.CompletedProcess:
    wasm_obj = tmp / f"{name}.wasm"
    wasm_cmd = tmp / f"{name}-cmd.wasm"
    proc = compile_source(compiler, src_path, target="wasm32-wasi", os_name=None, extra_args=extra_args, expect_ok=True)
    wasm_obj.write_bytes(proc.stdout)
    run([sys.executable, str(ROOT / "scripts" / "link_wasm.py"), str(wasm_obj), str(wasm_cmd)])
    wasmtime = shutil.which("wasmtime")
    if wasmtime:
        return run([wasmtime, str(wasm_cmd)], check=False)
    code = (
        "import sys, wasmtime\n"
        "cfg = wasmtime.Config(); cfg.wasm_multi_memory = True\n"
        "engine = wasmtime.Engine(cfg)\n"
        "linker = wasmtime.Linker(engine); linker.define_wasi()\n"
        "store = wasmtime.Store(engine)\n"
        "wasi = wasmtime.WasiConfig(); store.set_wasi(wasi)\n"
        "mod = wasmtime.Module.from_file(engine, sys.argv[1])\n"
        "inst = linker.instantiate(store, mod)\n"
        "try:\n"
        "    inst.exports(store)['_start'](store)\n"
        "except wasmtime.ExitTrap as e:\n"
        "    sys.exit(e.code)\n"
        "except wasmtime.Trap as e:\n"
        "    sys.stderr.write(str(e) + '\\n')\n"
        "    sys.exit(70)\n"
    )
    return run([sys.executable, "-c", code, str(wasm_cmd)], check=False)


def extract_elf_text(obj_bytes: bytes) -> bytes:
    """Extract .text section bytes from an ELF64 relocatable object."""
    import struct

    e_shoff = struct.unpack_from("<Q", obj_bytes, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", obj_bytes, 58)
    shstr_off = struct.unpack_from("<Q", obj_bytes, e_shoff + e_shstrndx * e_shentsize + 24)[0]
    shstr_sz = struct.unpack_from("<Q", obj_bytes, e_shoff + e_shstrndx * e_shentsize + 32)[0]
    shstr = obj_bytes[shstr_off : shstr_off + shstr_sz]
    for i in range(e_shnum):
        hdr = e_shoff + i * e_shentsize
        sh_name = struct.unpack_from("<I", obj_bytes, hdr)[0]
        end = shstr.index(b"\x00", sh_name)
        if shstr[sh_name:end] == b".text":
            off, sz = struct.unpack_from("<QQ", obj_bytes, hdr + 24)
            return obj_bytes[off : off + sz]
    raise AssertionError(".text section not found in ELF object")


def check_positive_fixture(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    # 1. Native Linux x86-64 (default + --verify-after-each-pass)
    res = build_and_run_native(compiler, tmp, "str_view_x64", FIXTURE, extra_args=["--verify-after-each-pass"])
    if res.returncode != 0:
        raise AssertionError(
            f"x86-64 fixture failed with exit {res.returncode}\nstderr:\n{res.stderr.decode('utf-8', 'replace')}"
        )

    # 2. Release --debug-info=full .text byte-identity
    rel = compile_source(compiler, FIXTURE, target="x86_64", os_name="linux", extra_args=["--opt=release"])
    dbg = compile_source(
        compiler, FIXTURE, target="x86_64", os_name="linux", extra_args=["--opt=release", "--debug-info=full"]
    )
    if extract_elf_text(rel.stdout) != extract_elf_text(dbg.stdout):
        raise AssertionError("str-view.dew: --opt=release --debug-info=full .text diverged from --opt=release")

    # 3. Wasmtime (wasm32-wasi + --verify-after-each-pass) + wasm32-unknown compile
    wres = build_and_run_wasm(compiler, tmp, "str_view_wasm", FIXTURE, extra_args=["--verify-after-each-pass"])
    if wres.returncode != 0:
        raise AssertionError(
            f"wasm32-wasi fixture failed with exit {wres.returncode}\nstderr:\n{wres.stderr.decode('utf-8', 'replace')}"
        )
    compile_source(compiler, FIXTURE, target="wasm32-unknown", os_name=None, extra_args=["--verify-ir"])

    # 4. Cross-compile and execute AArch64 and RV64 under QEMU
    for arch, qemu in [("aarch64", "qemu-aarch64"), ("riscv64", "qemu-riscv64")]:
        obj = tmp / f"str_view_{arch}.o"
        exe = tmp / f"str_view_{arch}.exe"
        proc = compile_source(
            compiler, FIXTURE, target=arch, os_name="linux", extra_args=["--verify-after-each-pass"], expect_ok=True
        )
        obj.write_bytes(proc.stdout)
        run(dewlink_command(f"linux-{arch}", obj, exe, "--compiler", compiler))
        qemu_bin = shutil.which(qemu)
        if qemu_bin:
            qres = run([qemu_bin, str(exe)], check=False)
            if qres.returncode != 0:
                raise AssertionError(
                    f"{arch} fixture failed under {qemu} with exit {qres.returncode}\n"
                    f"stderr:\n{qres.stderr.decode('utf-8', 'replace')}"
                )


def check_runtime_traps(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    """Verify deterministic trap semantics (exit 70 native, trap in Wasm) for StrView bounds."""
    cases = [
        (
            "oob_string_view",
            "fn at(v: StrView, i: U32) -> U8 { v[i] }\npub fn main() -> U32 { u32_from_u8(at(\"abc\", 3)) }\n",
        ),
        (
            "oob_array_view",
            "fn at(v: StrView, i: U32) -> U8 { v[i] }\n"
            "pub fn main() -> U32 { let a: Array<U8> = [1u8, 2u8]; u32_from_u8(at(a, 2)) }\n",
        ),
        (
            "oob_negative_i32",
            "fn at(v: StrView, i: I32) -> U8 { v[i] }\npub fn main() -> U32 { u32_from_u8(at(\"abc\", -1i32)) }\n",
        ),
        (
            "slice_start_gt_end",
            "fn sl(v: StrView, s: U32, e: U32) -> U32 { v.slice(s, e).len }\n"
            "pub fn main() -> U32 { sl(\"abcd\", 3, 2) }\n",
        ),
        (
            "slice_end_gt_len",
            "fn sl(v: StrView, s: U32, e: U32) -> U32 { v.slice(s, e).len }\n"
            "pub fn main() -> U32 { let a: Array<U8> = [1u8, 2u8]; sl(a, 0, 3) }\n",
        ),
    ]
    for name, src in cases:
        path = tmp / f"trap_{name}.dew"
        path.write_text(src, encoding="utf-8")
        nres = build_and_run_native(compiler, tmp, f"trap_{name}_x64", path)
        if nres.returncode != 70:
            raise AssertionError(f"{name}: expected native trap exit 70, got {nres.returncode}")
        wres = build_and_run_wasm(compiler, tmp, f"trap_{name}_wasm", path)
        if wres.returncode == 0:
            raise AssertionError(f"{name}: expected wasm trap (non-zero exit), got 0")


def check_compile_rejections(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    """Verify compile-time rejection of escaping local StrViews, mutation, and fn_ptr."""
    cases = [
        (
            "escape_return_direct",
            "fn bad() -> StrView { let a: Array<U8> = [65u8]; a }\npub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_return_slice",
            "fn bad() -> StrView { let a: Array<U8> = [65u8, 66u8]; a.slice(0, 1) }\npub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_return_via_id",
            "fn id(v: StrView) -> StrView { v }\n"
            "fn bad() -> StrView { let a: Array<U8> = [65u8]; id(a) }\npub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_return_enum",
            "enum Opt { None; Some(StrView) }\n"
            "fn bad() -> Opt { let a: Array<U8> = [65u8]; Opt::Some(a) }\npub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_return_struct",
            "struct Boxed { v: StrView }\n"
            "fn bad() -> Boxed { let a: Array<U8> = [65u8]; Boxed::{ v: a } }\npub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_return_tuple",
            "fn bad() -> (StrView, U32) { let a: Array<U8> = [65u8]; (a, 1) }\npub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_return_wrapped_call",
            "enum Opt { None; Some(StrView) }\n"
            "fn wrap(v: StrView) -> Opt { Opt::Some(v) }\n"
            "fn bad() -> Opt { let a: Array<U8> = [65u8]; wrap(a) }\npub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_via_local_array_strview",
            "fn bad() -> StrView { let a: Array<U8> = [65u8]; let xs: Array<StrView> = [a]; xs[0] }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_store_ref_struct",
            "struct Boxed { mut v: StrView }\n"
            "fn bad(out: &Boxed) -> Unit { let a: Array<U8> = [65u8]; out.v = a; }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_push_ref_array",
            "fn bad(out: &Array<StrView>) -> Unit { let a: Array<U8> = [65u8]; out.push(a); }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_set_ref_array",
            "fn bad(out: &Array<StrView>) -> Unit { let a: Array<U8> = [65u8]; out[0] = a; }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "immutable_index_write",
            "fn bad(v: StrView) -> Unit { v[0] = 65u8; }\npub fn main() -> U32 { 0 }\n",
            None,
        ),
        (
            "fn_ptr_str_view_rejected",
            "fn f(v: StrView) -> U32 { v.len }\n"
            "pub fn main() -> U32 { let p = fn_ptr(f); 0 }\n",
            None,
        ),
        (
            "newtype_call_rejects_raw_string",
            "enum Tok { Tok(StrView) }\n"
            "fn take(t: Tok) -> U32 { match t { Tok::Tok(v) => v.len } }\n"
            "pub fn main() -> U32 { take(\"raw\") }\n",
            None,
        ),
        (
            "opaque_newtype_rejects_raw_binding_and_return",
            "opaque enum Secret { Secret(StrView) }\n"
            "fn leak() -> Secret { \"raw\" }\n"
            "pub fn main() -> U32 { let _ = leak(); 0 }\n",
            None,
        ),
        (
            "escape_return_array_strview_via_call",
            "fn make_arr(v: StrView) -> Array<StrView> { let a: Array<StrView> = [v]; a }\n"
            "fn bad() -> Array<StrView> { let b: Array<U8> = [65u8]; make_arr(b) }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_return_tuple_via_call",
            "fn make_pair(v: StrView) -> (StrView, U32) { (v, v.len) }\n"
            "fn bad() -> (StrView, U32) { let b: Array<U8> = [65u8]; make_pair(b) }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_local_ref_struct_write_then_return",
            "struct H { mut v: StrView }\n"
            "fn bad() -> H { let b: Array<U8> = [65u8]; let h = H::{ v: \"\" }; let r = &h; r.v = b; h }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_local_ref_array_push_then_return",
            "fn bad() -> Array<StrView> { let b: Array<U8> = [65u8]; let xs: Array<StrView> = []; let r = &xs; r.push(b); xs }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_helper_out_param_nonlocal",
            "fn fill(src: &Array<U8>, out: &Array<StrView>) -> Unit { out.push(src); }\n"
            "fn bad(out: &Array<StrView>) -> Unit { let b: Array<U8> = [65u8]; fill(&b, out); }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "escape_helper_out_param_local_then_return",
            "fn fill(src: &Array<U8>, out: &Array<StrView>) -> Unit { out.push(src); }\n"
            "fn bad() -> Array<StrView> { let b: Array<U8> = [65u8]; let out: Array<StrView> = []; fill(&b, &out); out }\n"
            "pub fn main() -> U32 { 0 }\n",
            "local Array<U8>",
        ),
        (
            "abi_arity_32_plus_sret_overflow",
            "fn bad(" + ", ".join(f"a{i}: U32" for i in range(32)) + ") -> StrView { \"x\" }\n"
            "pub fn main() -> U32 { 0 }\n",
            None,
        ),
    ]
    for name, src, expect_substr in cases:
        path = tmp / f"reject_{name}.dew"
        path.write_text(src, encoding="utf-8")
        proc = compile_source(compiler, path, expect_ok=False)
        stderr = proc.stderr.decode("utf-8", "replace")
        if "dewdrop:" not in stderr:
            raise AssertionError(f"{name}: expected dewdrop diagnostic, got:\n{stderr}")
        if expect_substr and expect_substr not in stderr:
            raise AssertionError(f"{name}: expected {expect_substr!r} in stderr, got:\n{stderr}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=pathlib.Path, required=True)
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="dew-str-view-") as td:
        tmp = pathlib.Path(td)
        check_positive_fixture(compiler, tmp)
        check_runtime_traps(compiler, tmp)
        check_compile_rejections(compiler, tmp)
    print("StrView + unified .len/.length checks passed (x86_64, aarch64, riscv64, wasm32-wasi, traps, escapes).")


if __name__ == "__main__":
    main()
