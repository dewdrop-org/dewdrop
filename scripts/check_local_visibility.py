#!/usr/bin/env python3
"""Verify file-private (`local`) visibility across multi-file Dew compilations."""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import tempfile

from native_link import dewlink_command

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(cmd: list[str], *, cwd: pathlib.Path = ROOT, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False, timeout=60)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed ({proc.returncode}): {cmd}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc


def compile_files(
    compiler: pathlib.Path,
    args: list[str],
    *,
    expect_ok: bool = True,
) -> subprocess.CompletedProcess:
    proc = run([str(compiler), *args], check=False)
    if expect_ok and proc.returncode != 0:
        raise AssertionError(
            f"expected compile success for {args}, got {proc.returncode}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(f"expected compile failure for {args}, but compilation succeeded")
    return proc


def build_and_run_native(compiler: pathlib.Path, tmp: pathlib.Path, name: str, files: list[pathlib.Path], *, extra_args: list[str] | None = None) -> int:
    obj = tmp / f"{name}.o"
    exe = tmp / f"{name}.exe"
    cmd_args = ["--target=x86_64", "--os=linux", *(extra_args or []), *(str(f) for f in files)]
    proc = compile_files(compiler, cmd_args, expect_ok=True)
    obj.write_bytes(proc.stdout)
    run(dewlink_command("linux-x86_64", obj, exe, "--compiler", compiler))
    res = run([str(exe)], check=False)
    return res.returncode


def check_positive_multi_file(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    case = tmp / "pos_multi"
    case.mkdir()

    file_a = case / "file_a.dew"
    file_b = case / "file_b.dew"
    shared = case / "shared.dew"
    entry = case / "main.dew"

    shared.write_text(
        """
struct Shared {
    v: U32
}

fn shadowed() -> U32 { 100u32 }
""",
        encoding="utf-8",
    )

    file_a.write_text(
        """
local const MASK: U32 = 0x0Fu32
local const TAG: U32 = 3u32
local const LABEL: String = "alpha"

local type Word = U32
local type Pair<t> = (t, t)

local struct Scratch {
    x: Word
    y: Word
}

local struct Box<t> {
    item: t
}

local enum Mode {
    Idle
    Step(U32)
}

local opaque enum Token {
    Token(U32)
}

local fn Token::get(self: Token) -> U32 {
    match self { Token(v) => v }
}

local fn Scratch::score(self: Scratch) -> U32 {
    self.x + self.y
}

local recursive fn Shared::tag(self: Shared) -> U32 {
    self.v + 1u32
}

local fn helper(v: U32) -> U32 {
    (v & MASK) + 1u32
}

local recursive fn walk(n: U32) -> U32 {
    if n == 0u32 { 0u32 } else { 1u32 + walk(n - 1u32) }
}

local fn id<t>(x: t) -> t { x }

local fn checked(x: U32) -> U32 {
    guard x == 0u32 return 0u32
    x + 2u32
}

local fn local(local: U32) -> U32 {
    let p: Pair<U32> = (local, 1u32)
    let (a, b) = p
    a + b
}

#feature(mode == "alt")
local fn feat_val() -> U32 { 9u32 }

#feature(mode != "alt")
local fn feat_val() -> U32 { 4u32 }

#locality("hot_local")
local fn hot_helper(x: U32) -> U32 { x + 3u32 }

fn from_a() -> U32 {
    let s = Scratch::{ x: 2u32; y: 3u32 }
    let b = Box::{ item: 5u32 }
    let m = Mode::Step(6u32)
    let mv = match m {
        Idle => 0u32
        Step(n) => n
    }
    let tv = match 3u32 {
        TAG => 7u32
        _ => 0u32
    }
    let tok = Token::Token(8u32)
    let sh = Shared::{ v: 10u32 }
    let f: fn(U32) -> U32 = helper
    // 5 + 5 + 6 + 7 + 8 + 11 + 11 + 3 + 4 + 2 + 5 + 2 + 4 + 4 + 5 = 82
    s.score() + b.item + mv + tv + tok.get() + sh.tag() + Shared::tag(sh) +
        f(2u32) + walk(4u32) + id(2u32) + checked(3u32) + local(1u32) +
        feat_val() + hot_helper(1u32) + LABEL.len
}
""",
        encoding="utf-8",
    )

    file_b.write_text(
        """
local const MASK: U32 = 0xF0u32
local const TAG: U32 = 9u32
local const LABEL: String = "bb"

local type Word = U64
local type Pair<t> = (t, t, t)

local struct Scratch {
    total: Word
}

local struct Box<t> {
    first: t
    second: t
}

local enum Mode {
    Off
    On(U32)
}

local fn Scratch::score(self: Scratch) -> U32 {
    u32_from_u64_trunc(self.total)
}

local recursive fn Shared::tag(self: Shared) -> U32 {
    self.v + 2u32
}

local fn helper(v: U32) -> U32 {
    ((v & MASK) >> 4u32) + 2u32
}

local recursive fn walk(n: U32) -> U32 {
    if n == 0u32 { 0u32 } else { 2u32 + walk(n - 1u32) }
}

local fn id<t>(x: t) -> t { x }

local fn checked(x: U32) -> U32 {
    guard x == 0u32 return 0u32
    x + 5u32
}

local fn shadowed() -> U32 { 7u32 }

#feature(mode == "alt")
local fn feat_val() -> U32 { 11u32 }

#feature(mode != "alt")
local fn feat_val() -> U32 { 3u32 }

#locality("hot_local")
local fn hot_helper(x: U32) -> U32 { x + 6u32 }

fn from_b() -> U32 {
    let s = Scratch::{ total: 4u64 }
    let b = Box::{ first: 1u32; second: 2u32 }
    let t: Pair<U32> = (1u32, 2u32, 3u32)
    let (p0, p1, p2) = t
    let m = Mode::On(5u32)
    let mv = match m {
        Off => 0u32
        On(n) => n
    }
    let tv = match 9u32 {
        TAG => 6u32
        _ => 0u32
    }
    let sh = Shared::{ v: 10u32 }
    let f: fn(U32) -> U32 = helper
    // 4 + 3 + 6 + 5 + 6 + 12 + 3 + 6 + 1 + 8 + 7 + 3 + 7 + 2 = 73
    s.score() + b.first + b.second + p0 + p1 + p2 + mv + tv + sh.tag() +
        f(0x10u32) + walk(3u32) + id(1u32) + checked(3u32) + shadowed() +
        feat_val() + hot_helper(1u32) + LABEL.len
}
""",
        encoding="utf-8",
    )

    entry.write_text(
        """
pub fn main() -> U32 {
    // 82 + 73 + 100 = 255 -> return 42 if exact match, else 1
    let sum = from_a() + from_b() + shadowed()
    if sum == 255u32 { 42u32 } else { 1u32 }
}
""",
        encoding="utf-8",
    )

    files = [file_a, file_b, shared, entry]

    # 1. Native x86_64 execution (default mode)
    rc = build_and_run_native(compiler, case, "pos_default", files)
    assert rc == 42, f"expected exit 42 for default multi-file local test, got {rc}"

    # 2. Native x86_64 execution with -Fmode=alt (expected sum = 82 + 5 + 73 + 8 + 100 = 268)
    entry_alt = case / "main_alt.dew"
    entry_alt.write_text(
        "pub fn main() -> U32 { if from_a() + from_b() + shadowed() == 268u32 { 42u32 } else { 1u32 } }\n",
        encoding="utf-8",
    )
    rc_alt = build_and_run_native(compiler, case, "pos_alt", [file_a, file_b, shared, entry_alt], extra_args=["-Fmode=alt"])
    assert rc_alt == 42, f"expected exit 42 for -Fmode=alt local test, got {rc_alt}"

    # 3. Verify ELF .symtab disambiguation on x86_64, aarch64, and riscv64
    readelf = shutil.which("readelf")
    for arch in ("x86_64", "aarch64", "riscv64"):
        obj = case / f"pos_{arch}.o"
        proc = compile_files(compiler, [f"--target={arch}", "--os=linux", *(str(f) for f in files)])
        obj.write_bytes(proc.stdout)
        if readelf:
            sym_out = run([readelf, "-Ws", str(obj)]).stdout.decode("utf-8", "replace")
            # file_a is index 0, file_b is index 1
            for want in (
                "dw_helper.local.0",
                "dw_helper.local.1",
                "dw_walk.local.0",
                "dw_walk.local.1",
                "dw_id.local.0",
                "dw_id.local.1",
                "dw_Shared__tag.local.0",
                "dw_Shared__tag.local.1",
                "dw_from_a",
                "dw_from_b",
            ):
                assert want in sym_out, f"missing expected symbol {want!r} in {arch} ELF symtab:\n{sym_out}"
            # Non-local symbols must not have .local. suffix
            assert "dw_from_a.local." not in sym_out, f"unexpected .local. suffix on non-local dw_from_a ({arch})"
            assert "dw_from_b.local." not in sym_out, f"unexpected .local. suffix on non-local dw_from_b ({arch})"

    # 4. Verify Wasm32-WASI compilation + wasm-validate (skip fn ptr line in wasm file)
    wasm_a = case / "wasm_a.dew"
    wasm_b = case / "wasm_b.dew"
    wasm_a.write_text(file_a.read_text(encoding="utf-8").replace("    let f: fn(U32) -> U32 = helper\n", "").replace("f(2u32)", "helper(2u32)"), encoding="utf-8")
    wasm_b.write_text(file_b.read_text(encoding="utf-8").replace("    let f: fn(U32) -> U32 = helper\n", "").replace("f(0x10u32)", "helper(0x10u32)"), encoding="utf-8")
    wasm_proc = compile_files(compiler, ["--target=wasm32-wasi", str(wasm_a), str(wasm_b), str(shared), str(entry)])
    wasm_path = case / "pos.wasm"
    wasm_path.write_bytes(wasm_proc.stdout)
    wasm_validate = shutil.which("wasm-validate")
    if wasm_validate:
        run([wasm_validate, str(wasm_path)])

    # 5. Verify --dump-ir disambiguates local functions
    ir_proc = compile_files(compiler, ["--dump-ir", "--target=x86_64", "--os=linux", *(str(f) for f in files)])
    ir_text = ir_proc.stdout.decode("utf-8", "replace")
    assert "helper.local.0" in ir_text and "helper.local.1" in ir_text, f"missing .local.0/.local.1 in IR dump:\n{ir_text[:800]}"

    # 6. Verify local static across two files (native x86_64 + ELF symtab)
    st_a = case / "st_a.dew"
    st_b = case / "st_b.dew"
    st_main = case / "st_main.dew"
    st_a.write_text("local static COUNT: U32 = 17u32\nfn get_a() -> U32 { COUNT }\n", encoding="utf-8")
    st_b.write_text("local static COUNT: U32 = 25u32\nfn get_b() -> U32 { COUNT }\n", encoding="utf-8")
    st_main.write_text("pub fn main() -> U32 { get_a() + get_b() }\n", encoding="utf-8")
    rc_st = build_and_run_native(compiler, case, "pos_static", [st_a, st_b, st_main])
    assert rc_st == 42, f"expected exit 42 for local static test, got {rc_st}"
    if readelf:
        st_syms = run([readelf, "-Ws", str(case / "pos_static.o")]).stdout.decode("utf-8", "replace")
        assert "dw_COUNT.local.0" in st_syms and "dw_COUNT.local.1" in st_syms, f"missing disambiguated local statics:\n{st_syms}"

    # 7. Verify test block in declaring file accesses local items cleanly
    tst = case / "local_test.dew"
    tst.write_text(
        "local const K: U32 = 7u32\n"
        "local fn mul(x: U32) -> U32 { x * K }\n"
        'test "local visible in same file test" { assert(mul(6u32) == 42u32) }\n',
        encoding="utf-8",
    )
    compile_files(compiler, ["--test", "--target=x86_64", "--os=linux", str(tst)])

    # 8. Package-wide struct `Widget` with `fn Widget::val` shadowed in another file by
    # `local struct Widget` + `local fn Widget::val`: dot-calls on BOTH types dispatch accurately!
    sh_a = case / "shadow_pkg.dew"
    sh_b = case / "shadow_loc.dew"
    sh_a.write_text(
        "struct Widget { x: U32 }\n"
        "fn Widget::val(self: Widget) -> U32 { self.x + 10u32 }\n"
        "fn make_pkg_widget(v: U32) -> Widget { Widget::{ x: v } }\n",
        encoding="utf-8",
    )
    sh_b.write_text(
        "local struct Widget { a: U32; b: U32 }\n"
        "local fn Widget::val(self: Widget) -> U32 { self.a + self.b }\n"
        "pub fn main() -> U32 {\n"
        "    let pkg = make_pkg_widget(20u32)\n"
        "    let loc = Widget::{ a: 5u32; b: 7u32 }\n"
        "    // pkg.val() == 30, loc.val() == 12 -> 42\n"
        "    pkg.val() + loc.val()\n"
        "}\n",
        encoding="utf-8",
    )
    rc_sh = build_and_run_native(compiler, case, "pos_shadow_widget", [sh_a, sh_b])
    assert rc_sh == 42, f"expected exit 42 for shadowed Widget dot-call test, got {rc_sh}"

    # 9. `local enum Option` in one file does not suppress prelude `Option<T>` in another file.
    pr_a = case / "prelude_a.dew"
    pr_b = case / "prelude_b.dew"
    pr_a.write_text(
        "local enum Option { Custom(U32) }\n"
        "fn from_custom() -> U32 {\n"
        "    let o = Option::Custom(12u32)\n"
        "    match o { Custom(v) => v }\n"
        "}\n",
        encoding="utf-8",
    )
    pr_b.write_text(
        "pub fn main() -> U32 {\n"
        "    let o: Option<U32> = Some(30u32)\n"
        "    let v = match o { Some(x) => x; None => 0u32 }\n"
        "    v + from_custom()\n"
        "}\n",
        encoding="utf-8",
    )
    rc_pr = build_and_run_native(compiler, case, "pos_prelude_shadow", [pr_a, pr_b])
    assert rc_pr == 42, f"expected exit 42 for local Option prelude-shadow test, got {rc_pr}"


def check_negative_cases(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    neg = tmp / "neg"
    neg.mkdir()

    def expect_fail(label: str, files_map: dict[str, str], expected_substring: str, extra_args: list[str] | None = None) -> None:
        sub = neg / label
        sub.mkdir()
        paths = []
        for fname, content in files_map.items():
            p = sub / fname
            p.write_text(content, encoding="utf-8")
            paths.append(p)
        proc = compile_files(
            compiler,
            ["--target=x86_64", "--os=linux", *(extra_args or []), *(str(p) for p in paths)],
            expect_ok=False,
        )
        err = proc.stderr.decode("utf-8", "replace")
        if expected_substring not in err:
            raise AssertionError(
                f"negative case {label!r}: expected {expected_substring!r} in stderr, got:\n{err}"
            )
        if "--> " not in err:
            raise AssertionError(f"negative case {label!r}: missing file:line:col location in stderr:\n{err}")

    # Cross-file references to local items
    expect_fail(
        "cross_fn",
        {
            "a.dew": "local fn secret() -> U32 { 1u32 }\n",
            "b.dew": "pub fn main() -> U32 { secret() }\n",
        },
        "`secret` is local to another file",
    )
    expect_fail(
        "cross_const_expr",
        {
            "a.dew": "local const SECRET: U32 = 1u32\n",
            "b.dew": "pub fn main() -> U32 { SECRET }\n",
        },
        "`SECRET` is local to another file",
    )
    expect_fail(
        "cross_const_match",
        {
            "a.dew": "local const SECRET: U32 = 1u32\n",
            "b.dew": "pub fn main() -> U32 { match 1u32 { SECRET => 1u32; _ => 0u32 } }\n",
        },
        "`SECRET` is local to another file",
    )
    expect_fail(
        "cross_struct_type",
        {
            "a.dew": "local struct Hidden { x: U32 }\n",
            "b.dew": "fn f(h: Hidden) -> U32 { h.x }\npub fn main() -> U32 { 0u32 }\n",
        },
        "`Hidden` is local to another file",
    )
    expect_fail(
        "cross_struct_lit",
        {
            "a.dew": "local struct Hidden { x: U32 }\n",
            "b.dew": "pub fn main() -> U32 { let h = Hidden::{ x: 1u32 }; h.x }\n",
        },
        "`Hidden` is local to another file",
    )
    expect_fail(
        "cross_generic_struct",
        {
            "a.dew": "local struct LocalBox<t> { x: t }\n",
            "b.dew": "fn f(b: LocalBox<U32>) -> U32 { b.x }\npub fn main() -> U32 { 0u32 }\n",
        },
        "`LocalBox` is local to another file",
    )
    expect_fail(
        "cross_enum_type",
        {
            "a.dew": "local enum Priv { A; B }\n",
            "b.dew": "fn f(p: Priv) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n",
        },
        "`Priv` is local to another file",
    )
    expect_fail(
        "cross_enum_ctor",
        {
            "a.dew": "local enum Priv { A; B }\n",
            "b.dew": "pub fn main() -> U32 { let _ = Priv::A; 0u32 }\n",
        },
        "`Priv` is local to another file",
    )
    expect_fail(
        "cross_type_alias",
        {
            "a.dew": "local type LocalWord = U32\n",
            "b.dew": "fn f(x: LocalWord) -> U32 { x }\npub fn main() -> U32 { 0u32 }\n",
        },
        "`LocalWord` is local to another file",
    )
    expect_fail(
        "cross_static",
        {
            "a.dew": "local static SECRET_STAT: U32 = 1u32\n",
            "b.dew": "pub fn main() -> U32 { SECRET_STAT }\n",
        },
        "`SECRET_STAT` is local to another file",
    )
    expect_fail(
        "cross_ns_method_static",
        {
            "a.dew": "struct Point { x: U32 }\nlocal fn Point::secret(self: Point) -> U32 { self.x }\n",
            "b.dew": "pub fn main() -> U32 { let p = Point::{ x: 1u32 }; Point::secret(p) }\n",
        },
        "`secret` is local to another file",
    )
    expect_fail(
        "cross_ns_method_dot",
        {
            "a.dew": "struct Point { x: U32 }\nlocal fn Point::secret(self: Point) -> U32 { self.x }\n",
            "b.dew": "pub fn main() -> U32 { let p = Point::{ x: 1u32 }; p.secret() }\n",
        },
        "`secret` is local to another file",
    )
    expect_fail(
        "cross_spawn",
        {
            "a.dew": "local fn worker(x: U32) -> U32 { x + 1u32 }\n",
            "b.dew": "pub fn main() -> U32 { let t = spawn worker(1u32); join t }\n",
        },
        "`worker` is local to another file",
    )
    expect_fail(
        "cross_test",
        {
            "a.dew": "local fn secret() -> U32 { 1u32 }\n",
            "b.dew": 'test "cross" { assert(secret() == 1u32) }\n',
        },
        "`secret` is local to another file",
        extra_args=["--test"],
    )
    expect_fail(
        "cross_struct_match",
        {
            "a.dew": "local struct Secret { x: U32 }\nfn mk_secret() -> Secret { Secret::{ x: 7u32 } }\n",
            "b.dew": "pub fn main() -> U32 { match mk_secret() { Secret { x } => x } }\n",
        },
        "`Secret` is local to another file",
    )
    expect_fail(
        "cross_enum_local_method",
        {
            "a.dew": "enum Color { Red; Blue }\nlocal fn Color::secret() -> U32 { 1u32 }\n",
            "b.dew": "pub fn main() -> U32 { Color::secret() }\n",
        },
        "`secret` is local to another file",
    )
    expect_fail(
        "shadowed_local_type_spawn_pkg_method",
        {
            "a.dew": "struct Worker { x: U32 }\nfn Worker::run(n: U32) -> U32 { n + 1u32 }\n",
            "b.dew": "local struct Worker { y: U64 }\npub fn main() -> U32 { let t = spawn Worker::run(1u32); join t }\n",
        },
        "dewdrop:",
    )
    expect_fail(
        "shadowed_local_type_fn_ptr_pkg_method",
        {
            "a.dew": "struct Worker { x: U32 }\nfn Worker::run(n: U32) -> U32 { n + 1u32 }\n",
            "b.dew": "local struct Worker { y: U64 }\npub fn main() -> U32 { let _ = fn_ptr(Worker::run); 0u32 }\n",
        },
        "dewdrop:",
    )
    expect_fail(
        "same_file_local_mangled_ns_collision",
        {
            "a.dew": (
                "local struct S { x: U32 }\n"
                "local fn S::m(self: S) -> U32 { self.x }\n"
                "local fn S__m(x: U32) -> U32 { x }\n"
                "pub fn main() -> U32 { 0u32 }\n"
            ),
        },
        "duplicate declaration `m`",
    )

    # Same-file duplicate errors
    expect_fail(
        "same_file_dup_local",
        {"a.dew": "local fn dup() -> U32 { 1u32 }\nlocal fn dup() -> U32 { 2u32 }\npub fn main() -> U32 { dup() }\n"},
        "duplicate declaration `dup`",
    )
    expect_fail(
        "same_file_pkg_then_local",
        {"a.dew": "fn dup() -> U32 { 1u32 }\nlocal fn dup() -> U32 { 2u32 }\npub fn main() -> U32 { dup() }\n"},
        "duplicate declaration `dup`",
    )
    expect_fail(
        "same_file_local_then_pkg",
        {"a.dew": "local fn dup() -> U32 { 1u32 }\nfn dup() -> U32 { 2u32 }\npub fn main() -> U32 { dup() }\n"},
        "duplicate declaration `dup`",
    )
    expect_fail(
        "same_file_dup_ns",
        {
            "a.dew": (
                "struct P { x: U32 }\n"
                "fn P::m(self: P) -> U32 { self.x }\n"
                "local fn P::m(self: P) -> U32 { self.x }\n"
                "pub fn main() -> U32 { 0u32 }\n"
            ),
        },
        "duplicate declaration `P::m`",
    )

    # Non-local method on local type
    expect_fail(
        "non_local_method_on_local_type",
        {
            "a.dew": (
                "local struct Hidden { x: U32 }\n"
                "fn Hidden::get(self: Hidden) -> U32 { self.x }\n"
                "pub fn main() -> U32 { 0u32 }\n"
            ),
        },
        "method on a `local` type must also be declared `local`",
    )

    # Conflicting / invalid visibility modifiers
    for label, src, want in (
        ("pub_local", "pub local fn f() -> U32 { 1u32 }\n", "conflicting visibility modifier"),
        ("local_pub", "local pub fn f() -> U32 { 1u32 }\n", "conflicting visibility modifier"),
        ("export_local", "export local fn f() -> U32 { 1u32 }\n", "conflicting visibility modifier"),
        ("local_export", "local export fn f() -> U32 { 1u32 }\n", "conflicting visibility modifier"),
        ("extern_local", "extern local fn f() -> U32;\n", "conflicting visibility modifier"),
        ("local_extern", "local extern fn f() -> U32;\n", "conflicting visibility modifier"),
        ("local_local", "local local fn f() -> U32 { 1u32 }\n", "conflicting visibility modifier"),
        ("opaque_local", "opaque local struct S { x: U32 }\n", "conflicting visibility modifier"),
        ("extern_block_local", 'extern "rt" { local fn f() -> Unit = "f"; }\n', "conflicting visibility modifier"),
        ("local_test", 'local test "t" { assert(true) }\n', "`local` visibility cannot be applied to this declaration"),
        ("local_bench", 'local bench "b" { let _ = black_box(1u32) }\n', "`local` visibility cannot be applied to this declaration"),
    ):
        expect_fail(label, {"a.dew": src}, want)


def check_collision_only_mangling_regressions(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    """Regression suite: unique `local` decls omit `.local.<file_index>` so single-file and
    multi-file builds stay byte-identical, while all flat/namespaced collisions still disambiguate."""
    case = tmp / "mangle_reg"
    case.mkdir()
    readelf = shutil.which("readelf")

    # 1. Unique local fn / local static / local fn Type::m across multi-file vs concatenated single-file
    pad_a = case / "pad_a.dew"
    pad_b = case / "pad_b.dew"
    uniq = case / "uniq.dew"
    pad_a.write_text("struct Tag { v: U32 }\nfn pad_a_fn() -> U32 { 10u32 }\n", encoding="utf-8")
    pad_b.write_text("fn pad_b_fn() -> U32 { 12u32 }\n", encoding="utf-8")
    uniq.write_text(
        """
local const UNIQ_STEP: U32 = 5u32
local static UNIQ_BIAS: U32 = 2u32
local fn uniq_helper(x: U32) -> U32 {
    requires x <= 100u32
    returns(r => r <= 105u32)
    x + UNIQ_STEP
}
local fn Tag::uniq_score(self: Tag) -> U32 { self.v + uniq_helper(10u32) + UNIQ_BIAS }
pub fn main() -> U32 {
    let t = Tag::{ v: 3u32 }
    // 10 + 12 + (3 + 15 + 2) = 42
    pad_a_fn() + pad_b_fn() + t.uniq_score()
}
""",
        encoding="utf-8",
    )
    combined = case / "combined.dew"
    combined.write_text(
        pad_a.read_text(encoding="utf-8") + "\n" + pad_b.read_text(encoding="utf-8") + "\n" + uniq.read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    # Byte-identical x86_64 ELF and wasm32-wasi output between 3-file and concatenated 1-file!
    for flags in (["--target=x86_64", "--os=linux"], ["--target=wasm32-wasi"]):
        out_multi = compile_files(compiler, flags + [str(pad_a), str(pad_b), str(uniq)]).stdout
        out_single = compile_files(compiler, flags + [str(combined)]).stdout
        assert out_multi == out_single, f"unique local symbol output diverged between multi-file and single-file for {flags}"

    # Verify --prove works cleanly on local fn contracts
    compile_files(compiler, ["--prove", "--target=x86_64", "--os=linux", str(pad_a), str(pad_b), str(uniq)])

    # Verify no `.local.` suffix appears on unique locals in ELF symtab or --dump-ir
    if readelf:
        obj = case / "uniq_multi.o"
        obj.write_bytes(compile_files(compiler, ["--no-optimize", "--target=x86_64", "--os=linux", str(pad_a), str(pad_b), str(uniq)]).stdout)
        sym_out = run([readelf, "-Ws", str(obj)]).stdout.decode("utf-8", "replace")
        for sym in ("dw_uniq_helper", "dw_UNIQ_BIAS", "dw_Tag__uniq_score"):
            assert sym in sym_out, f"missing unique local symbol {sym!r}:\n{sym_out}"
            assert f"{sym}.local." not in sym_out, f"unexpected .local. suffix on unique symbol {sym!r}:\n{sym_out}"
    ir_out = compile_files(compiler, ["--dump-ir", "--target=x86_64", "--os=linux", str(pad_a), str(pad_b), str(uniq)]).stdout.decode("utf-8", "replace")
    assert ".local." not in ir_out, f"unexpected .local. suffix in IR dump for unique locals:\n{ir_out}"

    # Native execution check
    assert build_and_run_native(compiler, case, "uniq_run", [pad_a, pad_b, uniq]) == 42

    # 2. Cross-collision: flat `local fn Foo__bar` in file A vs package `fn Foo::bar` in file B
    #    AND flat `local fn Bar__baz` in file A vs `local fn Bar::baz` in file B
    cross_a = case / "cross_a.dew"
    cross_b = case / "cross_b.dew"
    cross_main = case / "cross_main.dew"
    cross_a.write_text(
        """
struct Foo { x: U32 }
struct Bar { y: U32 }
local fn Foo__bar(v: U32) -> U32 { v + 10u32 }
local fn Bar__baz(v: U32) -> U32 { v + 20u32 }
fn from_cross_a() -> U32 { Foo__bar(1u32) + Bar__baz(2u32) }
""",
        encoding="utf-8",
    )
    cross_b.write_text(
        """
fn Foo::bar(self: Foo) -> U32 { self.x + 3u32 }
local fn Bar::baz(self: Bar) -> U32 { self.y + 4u32 }
fn from_cross_b() -> U32 {
    let f = Foo::{ x: 1u32 }
    let b = Bar::{ y: 1u32 }
    f.bar() + b.baz()
}
""",
        encoding="utf-8",
    )
    cross_main.write_text(
        "pub fn main() -> U32 { from_cross_a() + from_cross_b() }\n",
        encoding="utf-8",
    )
    # 11 + 22 + 4 + 5 = 42
    rc_cross = build_and_run_native(compiler, case, "cross_col", [cross_a, cross_b, cross_main])
    assert rc_cross == 42, f"expected exit 42 for flat-vs-ns local collision test, got {rc_cross}"
    if readelf:
        cobj = case / "cross_col_noopt.o"
        cobj.write_bytes(compile_files(compiler, ["--no-optimize", "--target=x86_64", "--os=linux", str(cross_a), str(cross_b), str(cross_main)]).stdout)
        csym = run([readelf, "-Ws", str(cobj)]).stdout.decode("utf-8", "replace")
        assert "dw_Foo__bar.local.0" in csym, f"missing disambiguated dw_Foo__bar.local.0:\n{csym}"
        assert "dw_Foo__bar\n" in csym or " dw_Foo__bar " in csym or csym.endswith("dw_Foo__bar"), f"missing package dw_Foo__bar:\n{csym}"
        assert "dw_Bar__baz.local.0" in csym and "dw_Bar__baz.local.1" in csym, f"missing disambiguated dw_Bar__baz.local.0/1:\n{csym}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=pathlib.Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="local-vis-", dir=ROOT / "build") as directory:
        tmp = pathlib.Path(directory)
        check_positive_multi_file(compiler, tmp)
        check_negative_cases(compiler, tmp)
        check_collision_only_mangling_regressions(compiler, tmp)
    print("File-private (`local`) visibility checks passed")


if __name__ == "__main__":
    main()
