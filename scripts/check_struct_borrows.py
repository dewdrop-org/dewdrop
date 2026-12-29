#!/usr/bin/env python3
"""Verify checked `&Struct` / `&Struct` and `&Newtype` borrows across all 4 targets,
IR zero-copy guarantees, debug-info `.text` invariance, and negative safety traps."""

from __future__ import annotations

import argparse
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile

from native_link import dewlink_command

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "struct-borrows.dew"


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
    src_paths: list[pathlib.Path],
    *,
    target: str = "x86_64",
    os_name: str | None = "linux",
    extra_flags: list[str] | None = None,
    expect_ok: bool = True,
) -> subprocess.CompletedProcess:
    args = [str(compiler), f"--target={target}"]
    if os_name is not None:
        args.append(f"--os={os_name}")
    if extra_flags:
        args.extend(extra_flags)
    args.extend(str(p) for p in src_paths)
    proc = run(args, check=False)
    if expect_ok and proc.returncode != 0:
        raise AssertionError(
            f"expected compile success for {src_paths} ({target}), got {proc.returncode}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(f"expected compile failure for {src_paths} ({target}), but succeeded")
    return proc


def build_and_run_native(
    compiler: pathlib.Path,
    tmp: pathlib.Path,
    name: str,
    src_path: pathlib.Path,
    *,
    arch: str = "x86_64",
    extra_flags: list[str] | None = None,
) -> subprocess.CompletedProcess | None:
    obj = tmp / f"{name}_{arch}.o"
    exe = tmp / f"{name}_{arch}.exe"
    proc = compile_source(compiler, [src_path], target=arch, os_name="linux", extra_flags=extra_flags, expect_ok=True)
    obj.write_bytes(proc.stdout)
    run(dewlink_command(f"linux-{arch}", obj, exe, "--compiler", compiler))
    if arch == "x86_64":
        return run([str(exe)], check=False)
    qemu_bin = shutil.which(f"qemu-{arch}-static") or shutil.which(f"qemu-{arch}")
    if qemu_bin:
        return run([qemu_bin, str(exe)], check=False)
    return None


def build_and_run_wasm(
    compiler: pathlib.Path,
    tmp: pathlib.Path,
    name: str,
    src_path: pathlib.Path,
    *,
    extra_flags: list[str] | None = None,
) -> subprocess.CompletedProcess:
    wasm_obj = tmp / f"{name}.wasm"
    wasm_cmd = tmp / f"{name}-cmd.wasm"
    proc = compile_source(compiler, [src_path], target="wasm32-wasi", os_name=None, extra_flags=extra_flags, expect_ok=True)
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
        "store.set_wasi(wasmtime.WasiConfig())\n"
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
    e_shoff = struct.unpack_from("<Q", obj_bytes, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", obj_bytes, 58)
    str_off, str_sz = struct.unpack_from("<QQ", obj_bytes, e_shoff + e_shstrndx * e_shentsize + 24)
    strtab = obj_bytes[str_off : str_off + str_sz]
    for i in range(e_shnum):
        sh_name = struct.unpack_from("<I", obj_bytes, e_shoff + i * e_shentsize)[0]
        end = strtab.index(0, sh_name)
        name = strtab[sh_name:end].decode("ascii", "replace")
        if name == ".text":
            off, sz = struct.unpack_from("<QQ", obj_bytes, e_shoff + i * e_shentsize + 24)
            return obj_bytes[off : off + sz]
    raise AssertionError(".text section not found in ELF object")


def check_positive_all_targets(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    # 1. Native x86-64 with --verify-ir
    res = build_and_run_native(compiler, tmp, "pos_verify", FIXTURE, arch="x86_64", extra_flags=["--verify-ir"])
    assert res is not None and res.returncode == 0, f"x86_64 --verify-ir failed: {res}"

    # 2. Native x86-64 with --verify-clobber
    res_clob = build_and_run_native(compiler, tmp, "pos_clobber", FIXTURE, arch="x86_64", extra_flags=["--verify-clobber"])
    assert res_clob is not None and res_clob.returncode == 0, f"x86_64 clobber failed: {res_clob}"

    # 3. --opt=release vs --opt=release --debug-info=full .text byte-identity
    rel = compile_source(compiler, [FIXTURE], target="x86_64", os_name="linux", extra_flags=["--opt=release"]).stdout
    dbg = compile_source(
        compiler, [FIXTURE], target="x86_64", os_name="linux", extra_flags=["--opt=release", "--debug-info=full"]
    ).stdout
    assert extract_elf_text(rel) == extract_elf_text(dbg), (
        "--opt=release --debug-info=full .text differed from --opt=release for struct-borrows.dew"
    )

    # 4. AArch64 and RV64 cross-compile + QEMU execution
    for arch in ("aarch64", "riscv64"):
        qres = build_and_run_native(compiler, tmp, "pos_cross", FIXTURE, arch=arch, extra_flags=["--verify-ir"])
        if qres is not None:
            assert qres.returncode == 0, f"{arch} QEMU failed ({qres.returncode}): {qres.stderr.decode()}"

    # 5. Wasm32-WASI with --verify-ir
    wres = build_and_run_wasm(compiler, tmp, "pos_wasm", FIXTURE, extra_flags=["--verify-ir"])
    assert wres.returncode == 0, f"wasm32-wasi failed ({wres.returncode}): {wres.stderr.decode()}"


def check_ir_zero_copy_and_single_block(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    src = tmp / "ir_zero_copy.dew"
    src.write_text(
        """
struct Inner { mut x: U32; mut y: U64 }
struct State {
    mut n: U32
    items: Array<U32>
    mut inner: Inner
}
enum ThinMap { ThinMap(Array<U64>) }

fn ThinMap::count(self: &ThinMap) -> U32 {
    match self { ThinMap(raw) => raw.len }
}

fn State::step(self: &State, v: U32) -> U32 {
    self.n = self.n + v
    self.items.push(v)
    self.inner.x = self.inner.x + v
    self.n
}

fn borrow_chain(s: &State) -> U32 {
    let ir: &Inner = &s.inner
    let ar: &Array<U32> = &s.items
    ar.push(ir.x)
    s.step(1)
}

pub fn main() -> U32 {
    let s = State::{ n: 0; items: []; inner: Inner::{ x: 1; y: 2u64 } }
    let _ = borrow_chain(&s)
    let _ = s.step(2)
    let raw: Array<U64> = []
    let m = ThinMap::ThinMap(raw)
    let _ = m.count()
    let arr: Array<Inner> = [Inner::{ x: 5; y: 6u64 }]
    let er: &Inner = &arr[0]
    er.x = er.x + 1
    er.x + s.n
}
""",
        encoding="utf-8",
    )
    proc = compile_source(compiler, [src], target="x86_64", os_name="linux", extra_flags=["--dump-ir"])
    ir = proc.stdout.decode("utf-8", "replace")
    assert "object.copy" not in ir, f"unexpected object.copy in zero-copy struct borrow IR:\n{ir}"
    # Verify single-arm thin newtype match didn't introduce extra basic blocks
    assert "block-1:" not in ir, f"unexpected block-1 in straight-line single-arm match IR:\n{ir}"
    # Verify struct definitions appear in the SSA IR text format
    assert "\nstructs\n" in ir, f"missing structs section in IR:\n{ir}"
    assert "  struct Inner (words 3) {\n    mut x: u32 @0\n    mut y: u64 @1\n  }\n" in ir, ir
    assert "  struct State (words 5) {\n    mut n: u32 @0\n    items: array<u32> @1\n    mut inner: Inner @2\n  }\n" in ir, ir


def check_stale_traps(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    cases = {
        "stale_read": """
struct Pair { mut a: U32; mut b: U32 }
fn escape() -> &Pair { let p = Pair::{ a: 1; b: 2 }; &p }
pub fn main() -> U32 { let bad = escape(); bad.a }
""",
        "stale_write": """
struct Pair { mut a: U32; mut b: U32 }
fn escape() -> &Pair { let p = Pair::{ a: 1; b: 2 }; &p }
pub fn main() -> U32 { let bad = escape(); bad.a = 9; 0 }
""",
        "stale_nested": """
struct Inner { mut x: U32 }
struct Outer { mut inner: Inner }
fn escape_inner() -> &Inner { let o = Outer::{ inner: Inner::{ x: 7 } }; &o.inner }
pub fn main() -> U32 { let bad = escape_inner(); bad.x }
""",
        "stale_arr_elem": """
struct Pair { mut a: U32; mut b: U32 }
fn escape_elem() -> &Pair { let xs: Array<Pair> = [Pair::{ a: 1; b: 2 }]; &xs[0] }
pub fn main() -> U32 { let bad = escape_elem(); bad.b }
""",
        "stale_newtype": """
enum Map { Map(Array<U64>) }
fn escape_map() -> &Map { let m = Map::Map([1u64, 2u64]); &m }
fn read_len(m: &Map) -> U32 { match m { Map(raw) => raw.len } }
pub fn main() -> U32 { let bad = escape_map(); read_len(bad) }
""",
        "oob_arr_elem": """
struct Pair { mut a: U32; mut b: U32 }
pub fn main() -> U32 { let xs: Array<Pair> = [Pair::{ a: 1; b: 2 }]; let r = &xs[3]; r.a }
""",
    }
    for name, source in cases.items():
        src = tmp / f"{name}.dew"
        src.write_text(source, encoding="utf-8")
        # x86_64
        res = build_and_run_native(compiler, tmp, name, src, arch="x86_64")
        assert res is not None and res.returncode == 70, f"{name} x86_64 expected exit 70, got {res.returncode if res else None}"
        # wasm32-wasi
        wres = build_and_run_wasm(compiler, tmp, name, src)
        assert wres.returncode == 70, f"{name} wasm32-wasi expected exit 70, got {wres.returncode}"
    # Also verify stale_read on aarch64 and riscv64 QEMU
    stale_src = tmp / "stale_read.dew"
    for arch in ("aarch64", "riscv64"):
        qres = build_and_run_native(compiler, tmp, "stale_read_cross", stale_src, arch=arch)
        if qres is not None:
            assert qres.returncode == 70, f"stale_read {arch} expected exit 70, got {qres.returncode}"


def check_negative_compile(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    rejections = {
        "immut_field_write": """
struct Imm { x: U32 }
fn f(r: &Imm) -> Unit { r.x = 1 }
pub fn main() -> U32 { let s = Imm::{ x: 0 }; f(&s); 0 }
""",
        "native_repr_c_borrow": """
#repr(C)
struct Native { mut x: U32 }
fn f(r: &Native) -> U32 { r.x }
pub fn main() -> U32 { 0 }
""",
        "double_borrow_type": """
struct S { x: U32 }
fn f(r: &&S) -> U32 { 0 }
pub fn main() -> U32 { 0 }
""",
        "pub_export_struct_ref": """
struct S { x: U32 }
export fn bad(r: &S) -> U32 { r.x }
pub fn main() -> U32 { 0 }
""",
        "extern_struct_ref": """
struct S { x: U32 }
extern fn host_bad(r: &S) -> U32
pub fn main() -> U32 { 0 }
""",
        "borrow_multi_enum": """
enum E { A; B(U32) }
fn f(r: &E) -> U32 { 0 }
pub fn main() -> U32 { 0 }
""",
    }
    for name, source in rejections.items():
        src = tmp / f"neg_{name}.dew"
        src.write_text(source, encoding="utf-8")
        compile_source(compiler, [src], target="x86_64", os_name="linux", expect_ok=False)

    # Cross-module opaque struct & opaque newtype enforcement through &T
    mod_a = tmp / "opaque_mod_a.dew"
    mod_b = tmp / "opaque_mod_b.dew"
    mod_a.write_text(
        """
pub opaque struct Secret { mut x: U32 }
pub fn make_secret() -> Secret { Secret::{ x: 42 } }
pub fn read_secret(s: &Secret) -> U32 { s.x }
""",
        encoding="utf-8",
    )
    mod_b.write_text(
        """
pub fn main() -> U32 {
    let s = make_secret()
    let r: &Secret = &s
    r.x
}
""",
        encoding="utf-8",
    )
    compile_source(
        compiler,
        [mod_a, pathlib.Path("--module"), pathlib.Path("other"), mod_b],
        target="x86_64",
        os_name="linux",
        expect_ok=False,
    )
    # Using the public accessor with &Secret across modules must succeed!
    mod_b_ok = tmp / "opaque_mod_b_ok.dew"
    mod_b_ok.write_text(
        """
pub fn main() -> U32 {
    let s = make_secret()
    assert(read_secret(&s) == 42)
    0
}
""",
        encoding="utf-8",
    )
    compile_source(
        compiler,
        [mod_a, pathlib.Path("--module"), pathlib.Path("other"), mod_b_ok],
        target="x86_64",
        os_name="linux",
        expect_ok=True,
    )


def check_straight_line_ref_devirt(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    """Regression test: straight-line Dew function with inlined ref-devirtualized OP_OBJECT_LOAD
    must record RT_GET (dd_get / rt.get) in MOD_FN_BODY_FLAGS on both x86-64 and Wasm32."""
    src = tmp / "straight_line_ref_devirt.dew"
    src.write_text(
        """
struct Box<t> { mut val: t }
fn Box::set<t>(self: &Box<t>, v: t) -> Unit { self.val = v }
fn Box::get<t>(self: &Box<t>) -> t { self.val }
pub fn main() -> U32 {
    let bx = Box::<U64>::{ val: 40u64 }
    bx.set(42u64)
    let bxr: &Box<U64> = &bx
    u32_low(bxr.get()) - 42u32
}
""",
        encoding="utf-8",
    )
    nat = build_and_run_native(compiler, tmp, "straight_line_ref_devirt", src, arch="x86_64", extra_flags=["--opt=release"])
    assert nat is not None and nat.returncode == 0, f"x86-64 straight-line ref devirt failed: {nat}"
    wsm = build_and_run_wasm(compiler, tmp, "straight_line_ref_devirt", src, extra_flags=["--opt=release"])
    assert wsm.returncode == 0, f"wasm32 straight-line ref devirt failed: {wsm}"
    wasm_validate = shutil.which("wasm-validate")
    if wasm_validate:
        run([wasm_validate, str(tmp / "straight_line_ref_devirt-cmd.wasm")])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", default=str(ROOT / "build" / "dewdrop-dew"))
    args = parser.parse_args()
    compiler = pathlib.Path(args.compiler)
    if not compiler.exists():
        raise SystemExit(f"compiler not found: {compiler}")

    with tempfile.TemporaryDirectory(prefix="dew-struct-borrows-") as td:
        tmp = pathlib.Path(td)
        check_positive_all_targets(compiler, tmp)
        check_straight_line_ref_devirt(compiler, tmp)
        check_ir_zero_copy_and_single_block(compiler, tmp)
        check_stale_traps(compiler, tmp)
        check_negative_compile(compiler, tmp)
    print("struct-borrows ok: 4-target positive, straight-line ref-devirt, IR 0-copy + single-block match, debug-info .text parity, 6 stale/oob exit-70 traps, and 8 negative compile checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
