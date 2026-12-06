#!/usr/bin/env python3
"""Verify opaque ADT enforcement and thin single-value newtype enums."""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(cmd: list[str], *, cwd: pathlib.Path = ROOT, check: bool = True, stdin_data: bytes | None = None):
    proc = subprocess.run(cmd, cwd=cwd, input=stdin_data, capture_output=True, check=False)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed ({proc.returncode}): {cmd}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc


def compile_self_host(compiler: pathlib.Path, args: list[str], *, expect_ok: bool = True) -> subprocess.CompletedProcess:
    proc = run([str(compiler), *args], check=False)
    if expect_ok and proc.returncode != 0:
        raise AssertionError(
            f"expected success for {args}, got {proc.returncode}\nstderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(f"expected compile failure for {args}, but it succeeded")
    return proc


def check_opaque_modules(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    mod_dir = tmp / "opaque_mods"
    mod_dir.mkdir()

    lib_types = mod_dir / "lib_types.dew"
    lib_types.write_text(
        """
pub opaque struct Secret {
    value: U32
}

pub opaque enum Token {
    Empty
    Num(U32)
    Named { code: U32 }
}

pub opaque enum Ptr<T> {
    Ptr(T)
}

pub fn make_secret(v: U32) -> Secret {
    Secret::{ value: v }
}

pub fn make_ptr<T>(x: T) -> Ptr<T> {
    Ptr(x)
}

pub fn make_token(v: U32) -> Token {
    Token::Num(v)
}

pub fn make_named_token(v: U32) -> Token {
    Token::Named::{ code: v }
}

pub fn read_secret(s: Secret) -> U32 {
    s.value
}

pub fn read_token(t: Token) -> U32 {
    match t {
        Empty => 0u32
        Num(n) => n
        Named { code } => code
    }
}

pub fn unwrap_ptr<T>(p: Ptr<T>) -> T {
    match p {
        Ptr(v) => v
    }
}

pub fn guard_ptr(p: Ptr<U32>) -> U32 {
    guard unwrap_ptr(p) == 0u32 return 0u32
    unwrap_ptr(p)
}
""",
        encoding="utf-8",
    )

    lib_helper = mod_dir / "lib_helper.dew"
    lib_helper.write_text(
        """
pub fn helper_construct(v: U32) -> U32 {
    let s: Secret = { value: v }
    let t: Token = Num(s.value)
    let p: Ptr<U32> = Ptr(v)
    let tv = match t {
        Empty => 0u32
        Num(n) => n
        Named { code } => code
    }
    let pv = match p {
        Ptr(n) => n
    }
    tv + pv
}
""",
        encoding="utf-8",
    )

    consumer_ok = mod_dir / "consumer_ok.dew"
    consumer_ok.write_text(
        """
pub fn main() -> U32 {
    let s = make_secret(10u32)
    let p = make_ptr(20u32)
    let t = make_token(5u32)
    let tn = make_named_token(7u32)
    let g = guard_ptr(p)
    let tv = read_token(t)
    let tnv = read_token(tn)
    let h = helper_construct(1u32)
    if read_secret(s) + g + tv + tnv == 42u32 && h == 2u32 { 42u32 } else { 1u32 }
}
""",
        encoding="utf-8",
    )

    # 1. Same project (module 0): multi-file construction succeeds.
    compile_self_host(compiler, ["-Dtarget=x86_64", str(lib_types), str(lib_helper), str(consumer_ok)])

    # 2. Consumer in module 0 + external module with two files sharing `--module lib`: succeeds.
    compile_self_host(
        compiler,
        [
            "-Dtarget=x86_64",
            str(consumer_ok),
            "--module",
            "lib",
            str(lib_types),
            str(lib_helper),
        ],
    )

    # 3. Cross-module construction attempts must all be rejected.
    bad_cases = {
        "struct_named": "pub fn main() -> U32 { let s = Secret::{ value: 1u32 }; s.value }\n",
        "struct_contextual": "pub fn main() -> U32 { let s: Secret = { value: 1u32 }; s.value }\n",
        "enum_qualified": "pub fn main() -> U32 { let t = Token::Num(1u32); match t { Num(v) => v; _ => 0u32 } }\n",
        "enum_unqualified": "pub fn main() -> U32 { let t: Token = Num(1u32); match t { Num(v) => v; _ => 0u32 } }\n",
        "enum_unit": "pub fn main() -> U32 { let t: Token = Empty; match t { Empty => 1u32; _ => 0u32 } }\n",
        "enum_named_variant": "pub fn main() -> U32 { let t = Token::Named::{ code: 1u32 }; match t { Named { code } => code; _ => 0u32 } }\n",
        "newtype_qualified": "pub fn main() -> U32 { let p = Ptr::Ptr(1u32); match p { Ptr(v) => v } }\n",
        "newtype_unqualified": "pub fn main() -> U32 { let p: Ptr<U32> = Ptr(1u32); match p { Ptr(v) => v } }\n",
        "extract_newtype_match": "pub fn main() -> U32 { let p = make_ptr(1u32); match p { Ptr(v) => v } }\n",
        "extract_newtype_qualified": "pub fn main() -> U32 { let p = make_ptr(1u32); match p { Ptr::Ptr(v) => v } }\n",
        "extract_newtype_is": "pub fn main() -> U32 { let p = make_ptr(1u32); if p is Ptr(v) { v } else { 0u32 } }\n",
        "extract_newtype_generic": "fn steal<T>(p: Ptr<T>) -> T { match p { Ptr(v) => v } }\npub fn main() -> U32 { steal(make_ptr(1u32)) }\n",
        "extract_enum_match": "pub fn main() -> U32 { let t = make_token(1u32); match t { Empty => 0u32; Num(v) => v; Named { code } => code } }\n",
        "extract_struct_field": "pub fn main() -> U32 { let s = make_secret(1u32); s.value }\n",
        "extract_struct_pattern": "pub fn main() -> U32 { let s = make_secret(1u32); match s { Secret { value } => value } }\n",
    }
    for name, src in bad_cases.items():
        bad_file = mod_dir / f"bad_{name}.dew"
        bad_file.write_text(src, encoding="utf-8")
        compile_self_host(
            compiler,
            ["-Dtarget=x86_64", str(bad_file), "--module", "lib", str(lib_types)],
            expect_ok=False,
        )

    # 4. Two distinct external modules (`--module a` vs `--module b`) cannot construct each other's opaque ADTs.
    bad_cross = mod_dir / "bad_newtype_qualified.dew"
    compile_self_host(
        compiler,
        ["-Dtarget=x86_64", "--module", "a", str(lib_types), "--module", "b", str(bad_cross)],
        expect_ok=False,
    )

    # 5. `opaque` is rejected on non-ADTs.
    for kw, decl in [
        ("fn", "opaque fn f() -> U32 { 0u32 }\n"),
        ("type", "opaque type Alias = U32\n"),
        ("const", "opaque const X: U32 = 1u32\n"),
    ]:
        bad_decl = mod_dir / f"bad_opaque_{kw}.dew"
        bad_decl.write_text(decl, encoding="utf-8")
        compile_self_host(compiler, ["-Dtarget=x86_64", str(bad_decl)], expect_ok=False)

    # 6. Automatic dew.json package boundary via `./dew build` and `./dew test`.
    pkg_a = mod_dir / "pkg_a"
    pkg_b = mod_dir / "pkg_b"
    pkg_a.mkdir()
    pkg_b.mkdir()
    (pkg_a / "dew.json").write_text('{"name": "pkg-a", "version": "0.1.0"}\n', encoding="utf-8")
    (pkg_b / "dew.json").write_text('{"name": "pkg-b", "version": "0.1.0"}\n', encoding="utf-8")
    (pkg_a / "api.dew").write_text(
        """
pub opaque enum Handle {
    Handle(U32)
}

pub fn make_handle(v: U32) -> Handle {
    Handle(v)
}

pub fn unwrap_handle(h: Handle) -> U32 {
    match h {
        Handle(v) => v
    }
}
""",
        encoding="utf-8",
    )
    (pkg_b / "ok.dew").write_text(
        """
test "opaque across dew.json packages via factory" {
    let h = make_handle(42u32)
    assert(unwrap_handle(h) == 42u32)
}

pub fn main() -> U32 {
    unwrap_handle(make_handle(42u32))
}
""",
        encoding="utf-8",
    )
    (pkg_b / "bad.dew").write_text(
        """
pub fn main() -> U32 {
    let h: Handle = Handle(1u32)
    unwrap_handle(h)
}
""",
        encoding="utf-8",
    )

    out_bin = tmp / "pkg_b_ok"
    run(
        [sys.executable, str(ROOT / "dew"), "build", "--compiler", str(compiler), "-o", str(out_bin), str(pkg_b / "ok.dew"), str(pkg_a / "api.dew")],
        cwd=pkg_b,
        check=True,
    )
    exec_proc = run([str(out_bin)], check=False)
    assert exec_proc.returncode == 42, f"expected exit 42 from pkg_b_ok, got {exec_proc.returncode}"

    run(
        [sys.executable, str(ROOT / "dew"), "test", "--compiler", str(compiler), str(pkg_b / "ok.dew"), str(pkg_a / "api.dew")],
        cwd=pkg_b,
        check=True,
    )

    bad_build = run(
        [sys.executable, str(ROOT / "dew"), "build", "--compiler", str(compiler), "-o", str(tmp / "pkg_b_bad"), str(pkg_b / "bad.dew"), str(pkg_a / "api.dew")],
        cwd=pkg_b,
        check=False,
    )
    assert bad_build.returncode != 0, "expected dew build to reject opaque construction across dew.json packages"


def check_thin_newtype_enums(compiler: pathlib.Path, bootstrap: pathlib.Path, tmp: pathlib.Path) -> None:
    fixture = ROOT / "fixtures" / "opaque-newtypes.dew"

    # 1. Zero-overhead IR check on self-hosted compiler.
    ir_proc = compile_self_host(compiler, ["--dump-ir", "-Dtarget=x86_64", str(fixture)])
    ir = ir_proc.stdout.decode("utf-8", "replace")
    for fn_name in ("bounce_u64", "add_f64", "guard_nonzero", "nested_unwrap"):
        marker = f"func {fn_name}:"
        pos = ir.find(marker)
        assert pos >= 0, f"missing {fn_name} in --dump-ir output"
        end = ir.find("\nfunc ", pos + 1)
        body = ir[pos : end if end >= 0 else len(ir)]
        assert "object.alloc" not in body, f"unexpected object.alloc in thin newtype fn {fn_name}:\n{body}"
        assert "slot.load" not in body, f"unexpected slot.load in thin newtype fn {fn_name}:\n{body}"
        assert "slot.store" not in body, f"unexpected slot.store in thin newtype fn {fn_name}:\n{body}"

    # 2. Wasm signature & zero-overhead check via wasm-validate and wasm2wat.
    wasm_out = tmp / "opaque-newtypes.wasm"
    proc = compile_self_host(compiler, ["-Dtarget=wasm32-unknown", str(fixture)])
    wasm_out.write_bytes(proc.stdout)
    run(["wasm-validate", "--enable-all", str(wasm_out)])
    wat = run(["wasm2wat", str(wasm_out)]).stdout.decode("utf-8", "replace")
    assert '(export "bounce_u64"' in wat, "expected scalar thin newtype pub fn bounce_u64 to be exported"
    assert '(export "add_f64"' in wat, "expected scalar thin newtype pub fn add_f64 to be exported"
    assert "(param i64) (result i64)" in wat, "expected thin Ptr<U64> ABI to lower to i64"
    assert "(param f64 f64) (result f64)" in wat, "expected thin Ptr<F64> ABI to lower to f64"

    # 3. Cross-target compilation + native execution.
    for target in ("x86_64", "aarch64", "riscv64", "wasm32-unknown", "wasm32-wasi", "wasm32-js"):
        compile_self_host(compiler, [f"-Dtarget={target}", str(fixture)])

    native_bin = tmp / "opaque-newtypes-bin"
    run([sys.executable, str(ROOT / "dew"), "build", "--compiler", str(compiler), "-o", str(native_bin), str(fixture)])
    res = run([str(native_bin)], check=False)
    assert res.returncode == 42, f"expected exit 42 from native opaque-newtypes, got {res.returncode}"

    # 4. Full payload matrix (U8, I32, U32, I64, U64, F32, F64, Bool, Unit, String, U32x4, Array, Ref, struct, nested).
    matrix_src = tmp / "matrix.dew"
    matrix_src.write_text(
        """
pub opaque enum Wrap<T> {
    Wrap(T)
}

struct Point {
    x: U32
    y: U32
}

fn id<T>(w: Wrap<T>) -> T {
    match w {
        Wrap(v) => v
    }
}

pub fn main() -> U32 {
    let b: U8 = id(Wrap::Wrap(7u8))
    let i32v: I32 = id(Wrap::Wrap(-3i32))
    let u32v: U32 = id(Wrap::Wrap(10u32))
    let i64v: I64 = id(Wrap::Wrap(-5i64))
    let u64v: U64 = id(Wrap::Wrap(9u64))
    let f32v: F32 = id(Wrap::Wrap(2.5f32))
    let f64v: F64 = id(Wrap::Wrap(3.5))
    let flag: Bool = id(Wrap::Wrap(true))
    let _u: Unit = id(Wrap::Wrap(()))
    let s: String = id(Wrap::Wrap("ok"))
    let v: U32x4 = id(Wrap::Wrap(simd_u32x4(1u32, 2u32, 3u32, 4u32)))
    let arr: Array<U32> = []
    arr.push(11u32)
    let warr: Wrap<Array<U32>> = Wrap(arr)
    let a2 = id(warr)
    let r: Ref<U32> = &a2[0]
    let r2 = id(Wrap::Wrap(r))
    let ra: Ref<Array<U32>> = &a2
    let ra2 = id(Wrap::Wrap(ra))
    let p = id(Wrap::Wrap(Point::{ x: 1u32; y: 2u32 }))
    let nested = match Wrap::Wrap(Wrap::Wrap(5u32)) {
        Wrap(Wrap(n)) => n
    }
    let is_ok = Wrap::Wrap(1u32) is Wrap(_)
    if b == 7u8 && i32v == -3i32 && u32v == 10u32 && i64v == -5i64 && u64v == 9u64 &&
       f32v == 2.5f32 && f64v == 3.5 && flag && s.len == 2u32 &&
       simd_sum(v) == 10u32 && ra2[0] == 11u32 && ref_get(r2) == 11u32 &&
       p.x + p.y == 3u32 && nested == 5u32 && is_ok {
        42u32
    } else {
        1u32
    }
}
""",
        encoding="utf-8",
    )
    for target in ("x86_64", "aarch64", "riscv64", "wasm32-unknown", "wasm32-wasi", "wasm32-js"):
        compile_self_host(compiler, [f"-Dtarget={target}", str(matrix_src)])
    for target in ("x86_64", "aarch64", "riscv64"):
        compile_self_host(compiler, ["--debug-info=full", f"-Dtarget={target}", str(matrix_src)])
    matrix_bin = tmp / "matrix-bin"
    run([sys.executable, str(ROOT / "dew"), "build", "--compiler", str(compiler), "-o", str(matrix_bin), str(matrix_src)])
    res = run([str(matrix_bin)], check=False)
    assert res.returncode == 42, f"expected exit 42 from payload matrix, got {res.returncode}"

    # 5. Nominal type mismatches and infinite recursive newtypes must be rejected.
    reject_cases = [
        ("nominal_plain", "enum Ptr<T> { Ptr(T) }\npub fn main() -> U64 { let p: Ptr<U64> = 1u64; 0u64 }\n"),
        ("nominal_param", "enum Ptr<T> { Ptr(T) }\nfn f(p: Ptr<U64>) -> U64 { match p { Ptr(v) => v } }\npub fn main() -> U64 { f(Ptr(1i64)) }\n"),
        ("recursive_direct", "enum Loop { Loop(Loop) }\npub fn main() -> U32 { 0u32 }\n"),
        ("recursive_mutual", "enum A { A(B) }\nenum B { B(A) }\npub fn main() -> U32 { 0u32 }\n"),
        (
            "freestanding_non_scalar",
            "freestanding;\nstruct S { x: U32 }\nenum Bad { Bad(S) }\nexport fn f() -> U32 { 0u32 }\n",
        ),
    ]
    for name, src in reject_cases:
        f = tmp / f"reject_{name}.dew"
        f.write_text(src, encoding="utf-8")
        compile_self_host(compiler, ["-Dtarget=x86_64", str(f)], expect_ok=False)

    # 6. Freestanding thin scalar newtype enum (self-host + Goose bootstrap).
    fs_src = tmp / "freestanding_newtype.dew"
    fs_src.write_text(
        """
freestanding;

pub opaque enum Ptr<T> {
    Ptr(T)
}

export fn bump(p: Ptr<U64>) -> Ptr<U64> {
    let v = match p {
        Ptr(x) => x
    }
    Ptr(v + 1u64)
}
""",
        encoding="utf-8",
    )
    compile_self_host(compiler, ["-Dtarget=x86_64", str(fs_src)])
    fs_wasm = tmp / "fs_self_host.wasm"
    fs_wasm.write_bytes(compile_self_host(compiler, ["-Dtarget=wasm32-unknown", str(fs_src)]).stdout)
    run(["wasm-validate", "--enable-all", str(fs_wasm)])
    fs_wat = run(["wasm2wat", str(fs_wasm)]).stdout.decode("utf-8", "replace")
    assert "(param i64) (result i64)" in fs_wat

    # 7. Foreign void calls returning a thin Unit wrapper preserve nominal type.
    done_src = tmp / "done_extern.dew"
    done_src.write_text(
        """
pub opaque enum Done {
    Done(Unit)
}

extern fn finish() -> Done;

pub fn complete() -> Done {
    finish()
}
""",
        encoding="utf-8",
    )
    compile_self_host(compiler, ["-Dtarget=x86_64", str(done_src)])
    done_wasm = tmp / "done_self_host.wasm"
    done_wasm.write_bytes(compile_self_host(compiler, ["-Dtarget=wasm32-unknown", str(done_src)]).stdout)
    run(["wasm-validate", "--enable-all", str(done_wasm)])
    done_wat = run(["wasm2wat", str(done_wasm)]).stdout.decode("utf-8", "replace")
    assert '(import "host" "finish"' in done_wat

    # 8. Goose bootstrap compiler parity on opaque + thin newtypes + freestanding + native + extern Unit wrapper.
    boot_wasm = tmp / "boot_checked.wasm"
    run([str(bootstrap), "-Dtarget=wasm32-unknown", str(fixture), str(boot_wasm)])
    run(["wasm-validate", "--enable-all", str(boot_wasm)])
    for target in ("x86_64", "aarch64", "riscv64"):
        run([str(bootstrap), f"-Dtarget={target}", str(fixture), str(tmp / f"boot_{target}.o")])
    boot_done_wasm = tmp / "boot_done.wasm"
    run([str(bootstrap), "-Dtarget=wasm32-unknown", str(done_src), str(boot_done_wasm)])
    run(["wasm-validate", "--enable-all", str(boot_done_wasm)])
    boot_fs_wasm = tmp / "boot_fs.wasm"
    run([str(bootstrap), "-Dtarget=wasm32-unknown", str(fs_src), str(boot_fs_wasm)])
    run(["wasm-validate", "--enable-all", str(boot_fs_wasm)])
    boot_bad = run([str(bootstrap), "--check", str(tmp / "reject_nominal_plain.dew")], check=False)
    assert boot_bad.returncode != 0, "expected bootstrap compiler to reject nominal mismatch"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=pathlib.Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--bootstrap", type=pathlib.Path, default=ROOT / "build" / "dewdrop")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="dew-opaque-newtypes-") as d:
        tmp = pathlib.Path(d)
        check_opaque_modules(args.compiler.resolve(), tmp)
        check_thin_newtype_enums(args.compiler.resolve(), args.bootstrap.resolve(), tmp)

    print("opaque ADT and thin single-value newtype enum checks passed")


if __name__ == "__main__":
    main()
