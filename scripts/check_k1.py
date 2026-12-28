#!/usr/bin/env python3
"""Verify Dewdrop's zero-AST direct-to-SSA state-machine K1 frontend (`fixtures/k1/`)."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED = {
    "control_flow.k1": "control_flow OK: fib=55 w=55 r=55 l=37 bits=10 sc=13",
    "types_and_match.k1": "types_and_match OK: m=13 cw=60 area=190 opt=10",
    "collections_and_ptrs.k1": "collections_and_ptrs OK: w=300 arr=17 cnt=120 root=6",
    "tag_index.k1": "tag_index OK: sum=11846256",
    "k1_rt_regressions.k1": "k1_rt_regressions OK: len=140000 first=7 mid=393223 last=420004 rv=2.000000 nz=-0.000000",
}


def run_cmd(cmd: list[str], cwd: Path, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Dewdrop K1 frontend fixtures.")
    parser.add_argument("--dew", default="build/dew", help="Path to dew CLI binary")
    parser.add_argument("--compiler", default="build/dewdrop-dew", help="Path to dewdrop-dew compiler")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parent.parent
    dew = str((repo / args.dew).resolve()) if not os.path.isabs(args.dew) else args.dew
    compiler = str((repo / args.compiler).resolve()) if not os.path.isabs(args.compiler) else args.compiler
    fixtures_dir = repo / "fixtures" / "k1"
    fixtures = sorted(fixtures_dir.glob("*.k1"))
    if not fixtures:
        print("FAIL: no fixtures found under fixtures/k1/", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="dew-k1-check-") as td:
        tmp = Path(td)
        for fx in fixtures:
            name = fx.name
            out_bin = tmp / fx.stem
            # 1. Compile with --verify-ir to native executable
            res = run_cmd([dew, "build", "--verify-ir", "-o", str(out_bin), str(fx)], cwd=repo)
            if res.returncode != 0:
                print(f"FAIL: build {name} (rc={res.returncode})\n{res.stderr}{res.stdout}", file=sys.stderr)
                return 1
            # 2. Execute and check exact stdout + exit 0
            exec_res = run_cmd([str(out_bin)], cwd=repo)
            if exec_res.returncode != 0:
                print(f"FAIL: run {name} (rc={exec_res.returncode})\n{exec_res.stderr}{exec_res.stdout}", file=sys.stderr)
                return 1
            got = exec_res.stdout.strip()
            exp = EXPECTED.get(name)
            if exp is not None and got != exp:
                print(f"FAIL: output mismatch for {name}\n  expected: {exp!r}\n  got:      {got!r}", file=sys.stderr)
                return 1
            # 3. Also verify wasm32-wasi codegen with --verify-ir
            out_wasm = tmp / f"{fx.stem}.wasm"
            wres = run_cmd(
                [dew, "build", "--target", "wasm32-wasi", "--verify-ir", "-o", str(out_wasm), str(fx)],
                cwd=repo,
            )
            if wres.returncode != 0:
                print(f"FAIL: wasm32-wasi build {name} (rc={wres.returncode})\n{wres.stderr}{wres.stdout}", file=sys.stderr)
                return 1
            print(f"PASS: {name} -> {got} (native + wasm32-wasi + --verify-ir)")

        # 4. Multi-file Dew + K1 linking & #repr(k1) layout/raw_read/raw_write interop
        if not verify_repr_k1_and_linking(dew, repo, tmp):
            return 1

        # 5. Strict K1 type-checking negative suite & #static comptime regression tests
        if not verify_k1_typecheck_and_comptime(compiler, dew, repo, tmp):
            return 1

        # 6. Direct K1-6 runtime & POSIX regression suite (native + cross-target compile checks)
        if not verify_k1_rt_and_posix_regressions(dew, repo, tmp):
            return 1

    print(f"check-k1 PASSED ({len(fixtures)} fixtures + #repr(k1) & linking + strict typecheck & comptime + K1-6 rt/posix)")
    return 0


def verify_repr_k1_and_linking(dew: str, repo: Path, tmp: Path) -> bool:
    # Case A: Direct multi-file `dew build app.dew helper.k1` (bidirectional calls + #repr(k1))
    multi_dir = tmp / "multi"
    multi_dir.mkdir()
    (multi_dir / "helper.k1").write_text(
        """type k1_point = { tag: u8, x: i64, y: i16 }
type k1_opt_i64 = either { none, some(i64) }
type k1_color = either { red, green, blue }

fn k1_sum_point(p: *k1_point): i64 {
  let base: i64 = dew_bias()
  base + p.tag.as[i64] * 100 + p.x + p.y.as[i64]
}

fn k1_write_point(out: *k1_point, tag: u8, x: i64, y: i16) {
  out.* = .{ tag = tag, x = x, y = y }
}

fn k1_eval_opt(o: *k1_opt_i64): i64 {
  if o.* is { :none -> -1, :some v -> v * 2 }
}

fn k1_eval_color(c: *k1_color): i64 {
  if c.* is { :red -> 10, :green -> 20, :blue -> 30 }
}
""",
        encoding="utf-8",
    )
    (multi_dir / "app.dew").write_text(
        """#repr(k1)
struct K1Point {
    tag: U8
    x: I64
    y: I16
}

#repr(k1)
enum K1OptI64 {
    None
    Some(I64)
}

#repr(k1)
enum K1Color {
    Red
    Green
    Blue
}

static mut P_BUF: [U64; 4] = [0u64, 0u64, 0u64, 0u64]
static mut O_BUF: [U64; 4] = [0u64, 0u64, 0u64, 0u64]
static mut C_BUF: [U64; 2] = [0u64, 0u64]

pub fn dew_bias() -> I64 { 1000i64 }

pub fn main() -> I32 {
    if sizeof::<K1Point>() != 24usize || alignof::<K1Point>() != 8usize { return 1i32; }
    if offsetof::<K1Point>("tag") != 0usize || offsetof::<K1Point>("x") != 8usize || offsetof::<K1Point>("y") != 16usize { return 2i32; }
    if sizeof::<K1OptI64>() != 16usize || alignof::<K1OptI64>() != 8usize { return 3i32; }
    if sizeof::<K1Color>() != 1usize || alignof::<K1Color>() != 1usize { return 4i32; }

    unsafe {
        let pp = addr_of_mut(P_BUF);
        let op = addr_of_mut(O_BUF);
        let cp = addr_of_mut(C_BUF);

        raw_write::<K1Point>(pp, K1Point::{ tag: 3u8; x: 1000i64; y: -42i16 });
        if k1_sum_point(pp) != 2258i64 { return 10i32; }

        k1_write_point(pp, 7u8, 2000i64, -15i16);
        let rp = raw_read::<K1Point>(pp);
        if rp.tag != 7u8 || rp.x != 2000i64 || rp.y != -15i16 { return 11i32; }

        raw_write::<K1OptI64>(op, K1OptI64::None);
        if k1_eval_opt(op) != -1i64 { return 12i32; }
        raw_write::<K1OptI64>(op, K1OptI64::Some(21i64));
        if k1_eval_opt(op) != 42i64 { return 13i32; }
        let ro = raw_read::<K1OptI64>(op);
        let rv = match ro { K1OptI64::None => -1i64; K1OptI64::Some(v) => v };
        if rv != 21i64 { return 14i32; }

        raw_write::<K1Color>(cp, K1Color::Red);
        if k1_eval_color(cp) != 10i64 { return 15i32; }
        raw_write::<K1Color>(cp, K1Color::Blue);
        if k1_eval_color(cp) != 30i64 { return 16i32; }
        let rc = raw_read::<K1Color>(cp);
        let cv = match rc { K1Color::Red => 1i32; K1Color::Green => 2i32; K1Color::Blue => 3i32 };
        if cv != 3i32 { return 17i32; }
    }
    0i32
}
""",
        encoding="utf-8",
    )
    multi_bin = multi_dir / "app"
    res = run_cmd(
        [dew, "build", "--verify-ir", "-o", str(multi_bin), str(multi_dir / "app.dew"), str(multi_dir / "helper.k1")],
        cwd=repo,
    )
    if res.returncode != 0:
        print(f"FAIL: multi-file Dew+K1 build (rc={res.returncode})\n{res.stderr}{res.stdout}", file=sys.stderr)
        return False
    eres = run_cmd([str(multi_bin)], cwd=repo)
    if eres.returncode != 0:
        print(f"FAIL: multi-file Dew+K1 run (rc={eres.returncode})\n{eres.stderr}{eres.stdout}", file=sys.stderr)
        return False
    print("PASS: multi-file Dew+K1 bidirectional linking + #repr(k1) (--verify-ir)")

    # Case B: Separate compilation `dew build --emit-obj lib.k1` + positional `lib.o` link
    sep_dir = tmp / "separate"
    sep_dir.mkdir()
    (sep_dir / "k1lib.k1").write_text(
        """type k1_pair = { tag: u8, val: i64 }

@export("k1_obj_pair_eval")
fn pair-eval(p: *k1_pair): i64 {
  p.tag.as[i64] * 10 + p.val
}

fn(export("k1_obj_legacy_add")) legacy-add(a: i64, b: i64): i64 {
  a + b
}
""",
        encoding="utf-8",
    )
    lib_obj = sep_dir / "k1lib.o"
    res = run_cmd([dew, "build", "--emit-obj", "--verify-ir", "-o", str(lib_obj), str(sep_dir / "k1lib.k1")], cwd=repo)
    if res.returncode != 0:
        print(f"FAIL: --emit-obj k1lib.k1 (rc={res.returncode})\n{res.stderr}{res.stdout}", file=sys.stderr)
        return False
    (sep_dir / "main.dew").write_text(
        """#repr(k1)
struct K1Pair {
    tag: U8
    val: I64
}

static mut PAIR_BUF: [U64; 2] = [0u64, 0u64]

extern "k1lib" {
    fn k1_obj_pair_eval(p: Usize) -> I64 = "k1_obj_pair_eval"
    fn k1_obj_legacy_add(a: I64, b: I64) -> I64 = "k1_obj_legacy_add"
}

pub fn main() -> I32 {
    if sizeof::<K1Pair>() != 16usize || offsetof::<K1Pair>("val") != 8usize { return 1i32; }
    unsafe {
        let pp = addr_of_mut(PAIR_BUF);
        raw_write::<K1Pair>(pp, K1Pair::{ tag: 4u8; val: 2i64 });
        if k1_obj_pair_eval(pp) != 42i64 { return 2i32; }
    }
    if k1_obj_legacy_add(19i64, 23i64) != 42i64 { return 3i32; }
    0i32
}
""",
        encoding="utf-8",
    )
    sep_bin = sep_dir / "main"
    res = run_cmd(
        [dew, "build", "--allow-extern", "k1lib", "-o", str(sep_bin), str(sep_dir / "main.dew"), str(lib_obj)],
        cwd=repo,
    )
    if res.returncode != 0:
        print(f"FAIL: separate k1lib.o link (rc={res.returncode})\n{res.stderr}{res.stdout}", file=sys.stderr)
        return False
    eres = run_cmd([str(sep_bin)], cwd=repo)
    if eres.returncode != 0:
        print(f"FAIL: separate k1lib.o run (rc={eres.returncode})\n{eres.stderr}{eres.stdout}", file=sys.stderr)
        return False
    print("PASS: separate --emit-obj .k1 -> .o + positional .o link (@export + fn(export))")

    # Case C: If upstream `k1` is installed on PATH, verify bidirectional ABI against an upstream k1 .o
    k1_bin = shutil.which("k1")
    if k1_bin:
        up_dir = tmp / "upk1"
        up_dir.mkdir()
        (up_dir / "build.k1").write_text("fn module(): k1/module { .0 | .{ library = true } }\n", encoding="utf-8")
        (up_dir / "lib.k1").write_text(
            """type k1_point = { tag: u8, x: i64, y: i16 }
type k1_opt_i64 = either { none, some(i64) }
type k1_color = either { red, green, blue }

fn(export("up_k1_point_sum")) up-k1-point-sum(p: *k1_point): i64 {
  p.tag.as[i64] * 100 + p.x + p.y.as[i64]
}

fn(export("up_k1_opt_eval")) up-k1-opt-eval(o: *k1_opt_i64): i64 {
  if o.* is { :none -> -1, :some v -> v * 2 }
}

fn(export("up_k1_color_id")) up-k1-color-id(c: *k1_color): i64 {
  if c.* is { :red -> 10, :green -> 20, :blue -> 30 }
}
""",
            encoding="utf-8",
        )
        up_build = run_cmd([k1_bin, "build", str(up_dir), "--no-cache"], cwd=repo, timeout=60)
        up_objs = list((up_dir / ".k1-out").rglob("*.o")) if up_build.returncode == 0 else []
        if up_objs:
            (up_dir / "app.dew").write_text(
                """#repr(k1)
struct K1Point { tag: U8; x: I64; y: I16 }

#repr(k1)
enum K1OptI64 { None; Some(I64) }

#repr(k1)
enum K1Color { Red; Green; Blue }

static mut P_BUF: [U64; 4] = [0u64, 0u64, 0u64, 0u64]
static mut O_BUF: [U64; 4] = [0u64, 0u64, 0u64, 0u64]
static mut C_BUF: [U64; 2] = [0u64, 0u64]

extern "upk1" {
    fn up_k1_point_sum(p: Usize) -> I64 = "up_k1_point_sum"
    fn up_k1_opt_eval(o: Usize) -> I64 = "up_k1_opt_eval"
    fn up_k1_color_id(c: Usize) -> I64 = "up_k1_color_id"
}

pub fn main() -> I32 {
    unsafe {
        let pp = addr_of_mut(P_BUF);
        let op = addr_of_mut(O_BUF);
        let cp = addr_of_mut(C_BUF);
        raw_write::<K1Point>(pp, K1Point::{ tag: 3u8; x: 1000i64; y: -42i16 });
        if up_k1_point_sum(pp) != 1258i64 { return 1i32; }
        raw_write::<K1OptI64>(op, K1OptI64::Some(21i64));
        if up_k1_opt_eval(op) != 42i64 { return 2i32; }
        raw_write::<K1Color>(cp, K1Color::Blue);
        if up_k1_color_id(cp) != 30i64 { return 3i32; }
    }
    0i32
}
""",
                encoding="utf-8",
            )
            up_app = up_dir / "app"
            lres = run_cmd(
                [dew, "build", "--allow-extern", "upk1", "-o", str(up_app), str(up_dir / "app.dew"), str(up_objs[0])],
                cwd=repo,
            )
            if lres.returncode != 0:
                print(f"FAIL: upstream k1 .o link (rc={lres.returncode})\n{lres.stderr}{lres.stdout}", file=sys.stderr)
                return False
            ures = run_cmd([str(up_app)], cwd=repo)
            if ures.returncode != 0:
                print(f"FAIL: upstream k1 .o run (rc={ures.returncode})\n{ures.stderr}{ures.stdout}", file=sys.stderr)
                return False
            print("PASS: upstream k1 .o binary ABI interop with #repr(k1)")
    return True


def verify_k1_typecheck_and_comptime(compiler: str, dew: str, repo: Path, tmp: Path) -> bool:
    neg_dir = tmp / "neg_k1"
    neg_dir.mkdir()
    k1_rt = str((repo / "stdlib" / "k1_rt.dew").resolve())
    neg_cases = [
        ("if_int", "fn main(): i32 { if 7 { return 1i32 }; 0i32 }"),
        ("while_int", "fn main(): i32 { while 7 { break }; 0i32 }"),
        ("require_int", "fn main(): i32 { require 7 else return 1i32; 0i32 }"),
        ("and_int_lhs", "fn main(): i32 { let _ = 7 and true; 0i32 }"),
        ("or_int_rhs", "fn main(): i32 { let _ = false or 7; 0i32 }"),
        ("not_int", "fn main(): i32 { let _ = not 7; 0i32 }"),
        ("assert_int", "fn main(): i32 { assert(7); 0i32 }"),
        ("match_guard_int", "fn main(): i32 { let x = 1; let _ = if x is { n if 7 -> n, _ -> 0 }; 0i32 }"),
        ("let_bool_int", "fn main(): i32 { let _b: bool = 7; 0i32 }"),
        ("let_narrow_i64_i32", "fn main(): i32 { let a: i64 = 1; let _b: i32 = a; 0i32 }"),
        ("let_sign_flip", "fn main(): i32 { let a: i32 = 1; let _b: u32 = a; 0i32 }"),
        ("let_str_to_int", 'fn main(): i32 { let _x: i64 = "hi"; 0i32 }'),
        ("let_u8_ovf", "fn main(): i32 { let _x: u8 = 256; 0i32 }"),
        ("let_neg_u8", "fn main(): i32 { let _x: u8 = -1; 0i32 }"),
        ("let_no_init", "fn main(): i32 { let _x: i64; 0i32 }"),
        ("let_unknown_ty", "fn main(): i32 { let _x: NoSuchType = 1; 0i32 }"),
        ("assign_rvalue", "fn main(): i32 { 7 = 8; 0i32 }"),
        ("assign_mismatch", 'fn main(): i32 { let x: i64 = 1; x = "bad"; 0i32 }'),
        ("ret_mismatch", "fn f(): i32 { let x: i64 = 1; x }\nfn main(): i32 { f() }"),
        ("ret_missing", "fn f(): i32 { let _x = 1 }\nfn main(): i32 { f() }"),
        ("call_too_few", "fn f(a: i64, b: i64): i64 { a + b }\nfn main(): i32 { let _ = f(1); 0i32 }"),
        ("call_too_many", "fn f(a: i64): i64 { a }\nfn main(): i32 { let _ = f(1, 2); 0i32 }"),
        ("call_arg_mismatch", 'fn f(a: i64): i64 { a }\nfn main(): i32 { let _ = f("no"); 0i32 }'),
        ("nominal_struct", "type a = { x: i64 }\ntype b = { x: i64 }\nfn f(v: a): i64 { v.x }\nfn main(): i32 { let v: b = .{ x = 1 }; let _ = f(v); 0i32 }"),
        ("bool_add", "fn main(): i32 { let _ = true + true; 0i32 }"),
        ("bool_eq_int", "fn main(): i32 { let _ = true == 7; 0i32 }"),
        ("signed_unsigned_add", "fn main(): i32 { let a: i32 = 1; let b: u32 = 2; let _ = a + b; 0i32 }"),
        ("int_float_add", "fn main(): i32 { let a: i64 = 1; let b: f64 = 2.0; let _ = a + b; 0i32 }"),
        ("neg_bool", "fn main(): i32 { let _ = -true; 0i32 }"),
        ("if_branch_mismatch", 'fn main(): i32 { let _ = if true { 1 } else { "x" }; 0i32 }'),
        ("if_value_no_else", "fn main(): i32 { let _x: i64 = if true { 1 }; 0i32 }"),
        ("match_non_exhaustive", "type c = either { a, b }\nfn f(x: c): i64 { if x is { :a -> 1 } }\nfn main(): i32 { let _ = f(:a); 0i32 }"),
        ("match_arm_mismatch", 'type c = either { a, b }\nfn f(x: c): i64 { if x is { :a -> 1, :b -> "x" } }\nfn main(): i32 { let _ = f(:a); 0i32 }'),
        ("is_null_int", "fn main(): i32 { let x: i64 = 0; let _ = x is null; 0i32 }"),
        ("deref_non_ptr", "fn main(): i32 { let x: i64 = 42; let _ = x.*; 0i32 }"),
        ("cast_str_int", 'fn main(): i32 { let _ = "hi".as[i64]; 0i32 }'),
        ("break_outside", "fn main(): i32 { break; 0i32 }"),
        ("for_non_iter", "fn main(): i32 { for x in 42 { let _ = x }; 0i32 }"),
        ("match_scope_leak", "type o = either { none, some(i64) }\nfn main(): i32 { let v: o = :some(5); if v is { :some leaked -> let _ = leaked, :none -> {} }; let _ = leaked; 0i32 }"),
        ("static_fuel_oom", "fn fib(n: i64): i64 { if n <= 1 { n } else { fib(n - 1) + fib(n - 2) } }\nfn main(): i32 { let _x: i64 = #static fib(35); 0i32 }"),
        ("static_trap", "fn main(): i32 { let _x: i64 = #static { assert(false); 1 }; 0i32 }"),
        # Wave 2B-2 negative regressions
        ("dot_non_exh", "type c = either { r, g, b }\nfn f(x: c): i64 { if x is { .r -> 1 } }\nfn main(): i32 { f(.r).as[i32] }"),
        ("null_non_exh", "fn f(x: ?i32): i64 { if x is { null -> 1 } }\nfn main(): i32 { f(:none).as[i32] }"),
        ("bogus_variant", "type c = either { r, g }\nfn main(): i32 { let x: c = :r; if x is :bogus { 1i32 } else { 0i32 } }"),
        ("bogus_field", "type pt = { x: i64 }\nfn main(): i32 { let p = pt.{ x = 1 }; if p is .{ bogus = 99 } { 1i32 } else { 0i32 } }"),
        ("coalesce_int", "fn main(): i32 { let _ = (42:i32) ? 99; 0i32 }"),
        ("coalesce_rhs_mismatch", 'fn main(): i32 { let o: ?i32 = :none; let _ = o ? "bad"; 0i32 }'),
        ("or_bind_mismatch", 'type p = { x: i64, y: string }\nfn f(v: p): i64 { if v is { .{ x = a } or .{ y = a } -> 1 } }\nfn main(): i32 { f(p.{ x = 1, y = "hi" }).as[i32] }'),
        ("is_not_leak", "fn main(): i32 { let o: ?i32 = :none; if not (o is :some(v)) { return v }; 0i32 }"),
        ("is_let_leak", "fn main(): i32 { let o: ?i32 = :none; let _ok = o is :some(v); v }"),
        ("bang_on_int", "fn main(): i32 { let x: i32 = 42i32; x.! }"),
        ("defer_break", "fn main(): i32 { loop { defer { break }; break }; 0i32 }"),
        ("defer_continue", "fn main(): i32 { for i in 0.until(3) { defer { continue } }; 0i32 }"),
        ("defer_return", "fn f(): i32 { defer { return 1i32 }; 0i32 }\nfn main(): i32 { f() }"),
        ("continue_outside", "fn main(): i32 { continue; 0i32 }"),
        ("break_bad_label", "fn main(): i32 { loop { break @nope }; 0i32 }"),
        ("loop_break_mismatch", 'fn main(): i32 { let _ = loop { if true { break 1 } else { break "x" } }; 0i32 }'),
        ("loop_bare_and_val", "fn f(c: bool): i64 { loop { if c { break } else { break 77 } } }\nfn main(): i32 { f(true).as[i32] }"),
        ("sret_missing_ret", "type big = { a: i64, b: i64, c: i64 }\nfn f(): big { let _x = 1 }\nfn main(): i32 { let _ = f(); 0i32 }"),
        ("defer_r_leak", "fn f(): i64 { defer r. { let _ = later }; let later: i64 = 9; 1 }\nfn main(): i32 { f().as[i32] }"),
        ("assign_immut_glb", "let G: i64 = 1\nfn main(): i32 { G = 2; 0i32 }"),
        ("clo_nonexistent", "fn main(): i32 { let _f = fn[nonexistent](). 1; 0i32 }"),
        ("let_semi_no_init", "fn main(): i32 { let x: i32; 42i32 }"),
        ("foo_seek_end", "fn main(): i32 { let _ = foo/SEEK_END; 0i32 }"),
        ("i8_200", "fn main(): i32 { let _x: i8 = 200; 0i32 }"),
        # Wave 2B-1 negative regressions (generics, abilities, layouts, comptime, lexer)
        ("blanket_bound_fail", "ability A { fn a(self): int }\nability B { fn b(self): int }\nimpl[t: A] B for t { fn b(self): int { 1 } }\ntype NeedB[t: B] = { x: t }\ntype NoA = { v: int }\nfn main(): i32 { let x: NeedB[NoA] = .{ x = .{ v = 1 } }; 0 }"),
        ("into_targs_mismatch", "ability Into[out] { fn into-val(self): out }\ntype S = { v: int }\nimpl Into[int] for S { fn into-val(self): int { self.v } }\ntype NeedStr[t: Into[string]] = { x: t }\nfn main(): i32 { let x: NeedStr[S] = .{ x = .{ v = 1 } }; 0 }"),
        ("ptr_impl_not_val", "ability Foo { fn foo(self): int }\ntype S = { v: int }\nimpl Foo for *S { fn foo(self): int { self.v } }\ntype NeedFoo[t: Foo] = { x: t }\nfn main(): i32 { let x: NeedFoo[S] = .{ x = .{ v = 1 } }; 0 }"),
        ("nested_generic_bound", "ability Must { fn m(self): int }\ntype Inner[t: Must] = { x: t }\ntype Outer[t] = { inn: Inner[t] }\ntype Nope = { v: int }\nfn main(): i32 { let o: Outer[Nope] = .{ inn = .{ x = .{ v = 1 } } }; 0 }"),
        ("impl_where_type_inst", "ability A { fn a(self): int }\nability B { fn b(self): int }\nimpl[t] B for t where t: A { fn b(self): int { 1 } }\ntype Nope = { v: int }\ntype NeedB[t: B] = { x: t }\nfn main(): i32 { let x: NeedB[Nope] = .{ x = .{ v = 1 } }; 0 }"),
        ("impl_where_fn_call", "ability A { fn a(self): int }\nability B { fn b(self): int }\nimpl[t] B for t where t: A { fn b(self): int { 1 } }\ntype Nope = { v: int }\nfn f[t: B](x: t): int { x.b() }\nfn main(): i32 { let _ = f(Nope.{ v = 1 }); 0 }"),
        ("five_params_wrong_arity", "type Five[a, b, c, d, e] = { a: a, b: b, c: c, d: d, e: e }\nfn main(): i32 { let x: Five[int, int, int, int] = .{ a = 1, b = 2, c = 3, d = 4, e = 5 }; 0 }"),
        ("either_dup_name", "type E = either { a, b, a }\nfn main(): i32 { 0 }"),
        ("either_dup_tag", "type E = either(u8) { a = 1, b = 1 }\nfn main(): i32 { 0 }"),
        ("either_tag_ovf", "type E = either(u8) { a = 256, b = 1000 }\nfn main(): i32 { 0 }"),
        ("either_tag_auto_ovf", "type E = either(u8) { a = 255, b }\nfn main(): i32 { 0 }"),
        ("dup_struct_field", "type S = { x: int, x: int }\nfn main(): i32 { 0 }"),
        ("dup_impl", "ability Foo { fn foo(self): int }\ntype S = { x: int }\nimpl Foo for S { fn foo(self): int { 1 } }\nimpl Foo for S { fn foo(self): int { 2 } }\nfn main(): i32 { 0 }"),
        ("either_self_cycle", "type E = either { a(E), b }\nfn main(): i32 { 0 }"),
        ("struct_enum_cycle", "type S = { e: E }\ntype E = either { s(S), none }\nfn main(): i32 { 0 }"),
        ("generic_array_cycle", "type G[t] = { a: array[G[t], 2], v: t }\nfn main(): i32 { 0 }"),
        ("generic_mutual_cycle", "type A[t] = { b: B[t] }\ntype B[t] = { a: A[t] }\nfn main(): i32 { 0 }"),
        ("unknown_field_ty", "type S = { a: Bogus, b: int }\nfn main(): i32 { 0 }"),
        ("unknown_param_ty", "fn f(a: Bogus): int { 0 }\nfn main(): i32 { 0 }"),
        ("unknown_ret_ty", "fn f(): Bogus { 0 }\nfn main(): i32 { 0 }"),
        ("unknown_global_ty", "let G: Bogus = 0\nfn main(): i32 { 0 }"),
        ("unknown_enum_payload", "type E = either { a(Bogus), b }\nfn main(): i32 { 0 }"),
        ("obj_safe_ret_self", "ability Clone { fn clone(self): self }\nfn f(d: dyn[Clone]): int { 0 }\nfn main(): i32 { 0 }"),
        ("obj_safe_generic_fn", "ability Gen { fn id[t](self, x: t): t }\nfn f(d: dyn[Gen]): int { 0 }\nfn main(): i32 { 0 }"),
        ("int_gt_u64", "fn main(): i32 { let x = 99999999999999999999999; 0 }"),
        ("u8_ovf", "fn main(): i32 { let x: u8 = 0x101u8; 0 }"),
        ("i8_ovf", "fn main(): i32 { let x: i8 = 128i8; 0 }"),
        ("bad_octal", "fn main(): i32 { let x = 0o89; 0 }"),
        ("bad_binary", "fn main(): i32 { let x = 0b102; 0 }"),
        ("bad_suffix", "fn main(): i32 { let x = 123abc; 0 }"),
        ("static_div_zero", "fn main(): i32 { let x: int = #static { 10 / 0 }; 0 }"),
        ("static_i64min_div_m1", "fn main(): i32 { let a: i64 = -9223372036854775808i64; let b: i64 = -1i64; let x: i64 = #static { a / b }; 0 }"),
        ("unexposed_use", "ns a { fn secret(): int { 7 } }\nns b { use a/secret }\nfn main(): i32 { b/secret(); 0 }"),
        ("bad_char_escape", "fn main(): i32 { let c: char = '\\q'; 0 }"),
        ("and_is_leak_after", "fn main(): i32 { let o: ?i32 = :none; let _ok = o is :some(v) and v > 0i32; v }"),
        # Round-2 K1 negative regressions (Waves R2-C, R2-D + shorthand struct field)
        ("r2_1_01_arr_u8_u64", "fn f(a: array[u8, 4]): array[u64, 4] { a }\nfn main(): i32 { let a: array[u8, 4] = [1u8, 2u8, 3u8, 4u8]; let _ = f(a); 0 }"),
        ("r2_1_01_arr_span_u64", "fn f(a: array[u8, 8]): span[u64] { a }\nfn main(): i32 { let a: array[u8, 8] = [0u8,0u8,0u8,0u8,0u8,0u8,0u8,0u8]; let _ = f(a); 0 }"),
        ("r2_1_01_span_opt", "fn f(s: span[i32]): span[?i32] { s }\nfn main(): i32 { let a: array[i32, 2] = [1i32, 2i32]; let _ = f(a); 0 }"),
        ("r2_1_01_list_u8_u64", "fn f(l: list[u8]): list[u64] { l }\nfn main(): i32 { let l: list[u8] = []; let _ = f(l); 0 }"),
        ("r2_1_03_dyn_targs_bind", "ns t {\n  ability Get[t] { fn get(self): t }\n  type Box = { v: i32 }\n  impl Get[i32] for Box { fn get(self): i32 { self.v } }\n  fn main(): i32 {\n    let b = Box.{ v = 1i32 }\n    let d: dyn[Get[i32]] = b.&.to-dyn[Get[i32]]()\n    let d2: dyn[Get[string]] = d\n    0\n  }\n}"),
        ("r2_1_03_dyn_targs_param", "ns t {\n  ability Get[t] { fn get(self): t }\n  type Box = { v: i32 }\n  impl Get[i32] for Box { fn get(self): i32 { self.v } }\n  fn take(x: dyn[Get[string]]): i32 { 0 }\n  fn main(): i32 {\n    let b = Box.{ v = 1i32 }\n    let d: dyn[Get[i32]] = b.&.to-dyn[Get[i32]]()\n    take(d)\n  }\n}"),
        ("r2_1_04_cycle_result", "type bad = { x: result[bad, i32] }\nfn main(): i32 { 0 }"),
        ("r2_1_04_cycle_enum_result", "type bad = either { A(result[bad, i32]), B }\nfn main(): i32 { 0 }"),
        ("r2_1_05_ptr_to_rawptr_ptr", "fn f(p: *i64): *ptr { p.as[*ptr] }\nfn main(): i32 { let x: i64 = 1; let _ = f(x.&); 0 }"),
        ("r2_1_05_nested_prefix", "type InnerA = { x: i64 }\ntype InnerB = { x: f64 }\ntype OuterA = { i: InnerA, tail: i64 }\ntype OuterB = { i: InnerB, tail: i64 }\nfn f(a: *OuterA): *OuterB { a.as[*OuterB] }\nfn main(): i32 { let a = OuterA.{ i = .{ x = 1 }, tail = 2 }; let _ = f(a.&); 0 }"),
        ("r2_1_05_fnptr_str", "fn id(x: i64): i64 { x }\nfn f(p: *fn(i64) -> i64): *fn(string) -> i64 { p.as[*fn(string) -> i64] }\nfn main(): i32 { let _ = f(id.&); 0 }"),
        ("r2_1_05_enum_pay", "type EA = either(u32) { A(i64), B }\ntype EB = either(u32) { A(string), B }\nfn f(e: EA): EB { e.as[EB] }\nfn main(): i32 { let _ = f(:B); 0 }"),
        ("r2_1_05_struct_val", "type SA = { x: i64 }\ntype SB = { y: f64 }\nfn f(a: SA): SB { a.as[SB] }\nfn main(): i32 { let _ = f(.{ x = 1 }); 0 }"),
        ("r2_1_06_anon_unknown", "fn f(x: { a: NoSuchType }): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_06_result_unknown", "fn f(x: result[i32, NoSuchType]): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_06_atomic_unknown", "fn f(x: atomic/cell[NoSuchType]): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_08_arr_underflow", "type A = array[u8, 1 - 2]\nfn f(x: A): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_08_arr_bogus_rhs", "type A = array[u8, 4 + bogus]\nfn f(x: A): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_08_arr_bogus", "type A = array[u8, bogus]\nfn f(x: A): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_09_dyn_missing_arg", "ability PairAbi[a, b] { fn get(self): a }\nfn f(x: dyn[PairAbi[i32]]): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_09_dyn_unknown_arg", "ability Get[t] { fn get(self): t }\nfn f(x: dyn[Get[NoSuchType]]): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_10_dup_anon_field", "fn f(x: { a: i32, a: i64 }): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_10_dup_gen_field", "type pair[t] = { x: t, x: i64 }\nfn f(p: pair[i32]): i32 { p.x }\nfn main(): i32 { let _ = f(.{ x = 1i32, x = 2 }); 0 }"),
        ("r2_1_11_dup_impl_ws", "ability Into[t] { fn into(self): t }\ntype Box = { v: i32 }\nimpl Into[i32] for Box { fn into(self): i32 { self.v } }\nimpl Into[ i32 ] for Box { fn into(self): i32 { self.v } }\nfn main(): i32 { 0 }"),
        ("r2_1_11_dup_impl_alias", "ability Into[t] { fn into(self): t }\ntype MyI32 = i32\ntype Box = { v: i32 }\nimpl Into[i32] for Box { fn into(self): i32 { self.v } }\nimpl Into[MyI32] for Box { fn into(self): i32 { self.v } }\nfn main(): i32 { 0 }"),
        ("r2_1_12_cross_ns_leak", "ns secret { fn hidden-val(): i32 { 42 } }\nns caller { fn use-it(): i32 { hidden-val() } }\nfn main(): i32 { caller/use-it() }"),
        ("r2_1_13_enum_sym_tag", "type E = either(i32) { A = 0, B = bogus_ident }\nfn main(): i32 { 0 }"),
        ("r2_1_13_enum_neg_sym", "type E = either(i32) { A = -foo }\nfn main(): i32 { 0 }"),
        ("r2_1_13_enum_str_tag", "type E = either(string) { A, B }\nfn main(): i32 { 0 }"),
        ("r2_1_13_enum_pay_garbage", "type E = either { A(i32 bogus_trailing), B }\nfn main(): i32 { 0 }"),
        ("r2_1_14_opaque_bogus", "type O = opaque[bogus, bogus]\nfn f(x: O): i32 { 0 }\nfn main(): i32 { 0 }"),
        ("r2_1_14_dup_fn_param", "fn f(a: i32, a: i32): i32 { a }\nfn main(): i32 { 0 }"),
        ("r2_1_14_varargs_non_extern", "fn f(a: i32, c-varargs): i32 { a }\nfn main(): i32 { 0 }"),
        ("r2_1_14_varargs_non_trail", "@extern fn f(c-varargs, a: i32): i32\nfn main(): i32 { 0 }"),
        ("r2_2_01_dup_then_missing", "type C = either { a, b, c }\nfn f(x: C): i64 { if x is { :a -> 1, :a -> 2 } }\nfn main(): i32 { f(:a).as[i32] }"),
        ("r2_2_03_str_on_i64", 'fn f(x: i64): i64 { if x is { "hi" -> 1, _ -> 0 } }\nfn main(): i32 { f(1).as[i32] }'),
        ("r2_2_03_flt_on_i64", "fn f(x: i64): i64 { if x is { 1.5 -> 1, _ -> 0 } }\nfn main(): i32 { f(1).as[i32] }"),
        ("r2_2_03_bool_on_i64", "fn f(x: i64): i64 { if x is { true -> 1, _ -> 0 } }\nfn main(): i32 { f(1).as[i32] }"),
        ("r2_2_03_char_on_i64", "fn f(x: i64): i64 { if x is { 'a' -> 1, _ -> 0 } }\nfn main(): i32 { f(1).as[i32] }"),
        ("r2_2_04_or_some_none", "fn f(o: ?i64): i64 { if o is { :some(v) or :none -> v } }\nfn main(): i32 { f(:none).as[i32] }"),
        ("r2_2_04_or_none_some", "fn f(o: ?i64): i64 { if o is { :none or :some(v) -> v } }\nfn main(): i32 { f(:none).as[i32] }"),
        ("r2_2_04_or_diff_names", "type E = either { a(i64), b(i64) }\nfn f(e: E): i64 { if e is { :a(x) or :b(y) -> x } }\nfn main(): i32 { f(:a(1)).as[i32] }"),
        ("r2_2_04_or_lit_bind", "type E = either { a(i64), b(i64) }\nfn f(e: E): i64 { if e is { :a(1) or :b(x) -> x, _ -> 0 } }\nfn main(): i32 { f(:a(1)).as[i32] }"),
        ("r2_2_05_is_eq_false", "fn main(): i32 { let o: ?i64 = :none; if (o is :some(v)) == false { return v.as[i32] }; 0i32 }"),
        ("r2_2_05_req_ne_true", "fn main(): i32 { let o: ?i64 = :none; require (o is :some(v)) != true else { return 1i32 }; v.as[i32] }"),
        ("r2_2_05_while_eq_false", "fn main(): i32 { let o: ?i64 = :none; while (o is :some(v)) == false { return v.as[i32] }; 0i32 }"),
        ("r2_2_06_unmatched_type_match", "fn f(x: i32): i64 { if x is { type[i64](v) -> v } }\nfn main(): i32 { f(1i32).as[i32] }"),
        ("r2_2_07_neg_ident", "fn f(x: i64): i64 { if x is { -n -> n, _ -> 0 } }\nfn main(): i32 { f(1).as[i32] }"),
        ("r2_2_07_trailing_tok", "fn f(x: i64): i64 { if x is { x y -> x, _ -> 0 } }\nfn main(): i32 { f(1).as[i32] }"),
        ("r2_3_01_unbound_tparam", "type S = { v: i64 }\nimpl S { fn id[t](self): i64 { 1 } }\nfn main(): i32 { let s = S.{ v = 1 }; let _ = s.id(); 0i32 }"),
        ("r2_3_02_method_where_fail", "ability Foo { fn foo(self): i64 }\ntype S = { v: i64 }\ntype NoFoo = { a: i64 }\nimpl S { fn need[t](self, x: t): i64 where t: Foo { x.foo() } }\nfn main(): i32 { let s = S.{ v = 1 }; let _ = s.need(NoFoo.{ a = 2 }); 0i32 }"),
        ("r2_3_02_method_inline_fail", "ability Foo { fn foo(self): i64 }\ntype S = { v: i64 }\ntype NoFoo = { a: i64 }\nimpl S { fn need[t: Foo](self, x: t): i64 { x.foo() } }\nfn main(): i32 { let s = S.{ v = 1 }; let _ = s.need(NoFoo.{ a = 2 }); 0i32 }"),
        ("r2_3_04_missing_method", 'fn main(): i32 { let s = "hi"; let _ = s.nonexistent(123); 0i32 }'),
        ("r2_3_04_missing_starts_with", "fn main(): i32 { let x = 42; let _ = x.starts-with(123); 0i32 }"),
        ("r2_3_06_immut_global_scalar_assign", "let GD: i64 = 1\nfn main(): i32 { GD = 99; 0i32 }"),
        ("r2_3_06_immut_global_struct", "type Box = { x: i64 }\nlet GB: Box = Box.{ x = 1 }\nfn main(): i32 { GB.x = 99; 0i32 }"),
        ("r2_3_06_immut_global_arr", "type Wrap = { arr: array[i64, 2] }\nlet GW: Wrap = Wrap.{ arr = [1, 2] }\nfn main(): i32 { GW.arr.[0] = 99; 0i32 }"),
        ("r2_3_07_addr_immut_global_scalar", "let GD: i64 = 1\nfn main(): i32 { GD.&.* = 99; 0i32 }"),
        ("r2_3_07_addr_const_global", "let GC: i64 = 10\nfn main(): i32 { GC.&.* = 99; 0i32 }"),
        ("r2_3_07_addr_immut_global_struct", "type Box = { x: i64 }\nlet GB: Box = Box.{ x = 1 }\nfn main(): i32 { GB.&.x = 99; 0i32 }"),
        ("r2_3_08_free_generic_bound_diag", "ability Foo { fn foo(self): i64 }\ntype NoFoo = { a: i64 }\nfn need[t: Foo](x: t): i64 { x.foo() }\nfn main(): i32 { let _ = need(NoFoo.{ a = 1 }); 0i32 }"),
        ("r2_4_cas_res_bad_field", "fn main(): i32 { let x: i64 = 1; let cr = atomic/cmpxchg(x.&, 1, 2); let _ = cr.value; 0i32 }"),
        ("r2_5_04_baked_dyn_fail", "ability Show { fn show(self): i64 }\ntype S = { v: i64 }\nimpl Show for S { fn show(self): i64 { self.v } }\nfn main(): i32 { let d: dyn[Show] = #static { let s = S.{ v = 7 }; s.to-dyn[Show]() }; let _ = d; 0i32 }"),
        ("r2_shorthand_undef_field", "fn main(): i32 { let x: ?i32 = :some(1i32); if x is :some(v) or true .{ v }; 0i32 }"),
        # Round-3 Wave R3-B & R3-D negative regressions
        ("r3_anon_enum_tag_mismatch", "type E = either { a = 1, b = 2 }\nfn f(e: E): either { a, b } { e }\nfn main(): i32 { let _ = f(:a); 0 }"),
        ("r3_anon_enum_payload_tag_mismatch", "type E = either { a = 1, b(i32) = 2 }\nfn f(e: E): either { a, b(i32) } { e }\nfn main(): i32 { let _ = f(:a); 0 }"),
        ("r3_anon_enum_u64_hi_mismatch", "type E = either(u64) { a = 0, b = 0x1_0000_0001u64 }\nfn f(e: E): either(u64) { a = 0, b = 0x2_0000_0001u64 } { e }\nfn main(): i32 { let _ = f(:a); 0 }"),
        ("r3_anon_enum_sign_mismatch", "type E = either(i8) { a = 0, b = 1 }\nfn f(e: E): either(u8) { a = 0, b = 1 } { e }\nfn main(): i32 { let _ = f(:a); 0 }"),
        ("r3_opt_i32_to_opt_i64", "fn f(x: ?i32): ?i64 { x }\nfn main(): i32 { let _ = f(:some(1i32)); 0 }"),
        ("r3_opt_i8_to_opt_i32", "fn f(x: ?i8): ?i32 { x }\nfn main(): i32 { let _ = f(:some(1i8)); 0 }"),
        ("r3_opt_u8_to_opt_i64", "fn f(x: ?u8): ?i64 { x }\nfn main(): i32 { let _ = f(:some(1u8)); 0 }"),
        ("r3_enum_cast_tag_width_mismatch", "type A = either(u8) { a = 0, b(i32) = 1 }\ntype B = either(u64) { a = 0, b(i32) = 1 }\nfn f(x: A): B { x.as[B] }\nfn main(): i32 { let _ = f(:a); 0 }"),
        ("r3_enum_cast_u64_hi_mismatch", "type A = either(u64) { a = 0, b = 0x1_0000_0001u64 }\ntype B = either(u64) { a = 0, b = 0x2_0000_0001u64 }\nfn f(x: A): B { x.as[B] }\nfn main(): i32 { let _ = f(:a); 0 }"),
        ("r3_enum_cast_sign_i8_u32", "type A = either(i8) { a = -1, b = 0 }\ntype B = either(u32) { a = 4294967295u32, b = 0 }\nfn f(x: A): B { x.as[B] }\nfn main(): i32 { let _ = f(:a); 0 }"),
        ("r3_const_int64_min_div_neg1_arr", "let X: array[u8, #if ((0 - 9223372036854775807 - 1) / (0 - 1)) == 0 { 1 } else { 2 }] = [1u8]\nfn main(): i32 { 0 }"),
        ("r3_fnptr_as_ret_sign_mismatch", "fn g(): i32 { 0i32 }\nfn f(): *fn() -> u32 { g.&.as[*fn() -> u32] }\nfn main(): i32 { let _ = f(); 0 }"),
        ("r3_fnptr_as_ret_bool_u8", "fn g(): bool { true }\nfn f(): *fn() -> u8 { g.&.as[*fn() -> u8] }\nfn main(): i32 { let _ = f(); 0 }"),
        ("r3_fnptr_as_ret_ptr_compat", "fn g(p: *u8): *u8 { p }\nfn f(): *fn(*u8) -> *u64 { g.&.as[*fn(*u8) -> *u64] }\nfn main(): i32 { let _ = f(); 0 }"),
        ("r3_fnptr_as_param_bool_u8", "fn g(b: bool): u8 { 0u8 }\nfn f(): *fn(u8) -> u8 { g.&.as[*fn(u8) -> u8] }\nfn main(): i32 { let _ = f(); 0 }"),
        ("r3_fnptr_as_param_rawptr_u8", "fn g(p: ptr): u8 { 0u8 }\nfn f(): *fn(u8) -> u8 { g.&.as[*fn(u8) -> u8] }\nfn main(): i32 { let _ = f(); 0 }"),
        ("r3_type_where_pre_unsat", "ability Foo { fn foo(self): int }\ntype Need[t] where t: Foo = { x: t }\nfn f(n: Need[int]): int { 0 }\nfn main(): i32 { 0 }"),
        ("r3_type_where_post_unsat", "ability Foo { fn foo(self): int }\ntype Need[t] = { x: t } where t: Foo\nfn f(n: Need[int]): int { 0 }\nfn main(): i32 { 0 }"),
        ("r3_const_unmatched_lparen", "let X: int = #if ((1 + 2) == 3 { 1 } else { 2 }\nfn main(): i32 { X.as[i32] }"),
        ("r3_const_unmatched_rparen", "let X: int = #if (1 + 2)) == 3 { 1 } else { 2 }\nfn main(): i32 { X.as[i32] }"),
        ("r3_cross_ns_val_cycle", "ns m1 { type A[t] = { b: m2/B[t] } }\nns m2 { type B[t] = { a: m1/A[t] } }\nfn main(): i32 { 0 }"),
        ("r3_generic_byval_cycle", "type BoxV[t] = { v: t }\ntype Bad[t] = { w: BoxV[Bad[t]] }\nfn main(): i32 { 0 }"),
        ("r3_payload_enum_as_i32", "type P = either { a, b(i32) }\nfn f(p: P): i32 { p.as[i32] }\nfn main(): i32 { let _ = f(:a); 0 }"),
        ("r3_enum_cast_niche_mismatch", "type N = either { more(*u8), end = null }\ntype NN = either { more(*u8), end }\nfn f(x: N): NN { x.as[NN] }\nfn main(): i32 { let _ = f(:end); 0 }"),
        ("r3_enum_cast_niche_idx_mismatch", "type N1 = either { more(*u8), end = null }\ntype N2 = either { end = null, more(*u8) }\nfn f(x: N1): N2 { x.as[N2] }\nfn main(): i32 { let _ = f(:end); 0 }"),
        ("r3_enum_cast_variant_name_mismatch", "type A = either(u8) { foo = 0, bar = 1 }\ntype B = either(u8) { baz = 0, qux = 1 }\nfn f(x: A): B { x.as[B] }\nfn main(): i32 { let _ = f(:foo); 0 }"),
        ("r3_static_arr_unmatched_paren", "let X: array[u8, (1 + 2] = [1u8, 2u8, 3u8]\nfn main(): i32 { 0 }"),
        ("r3_static_cyclic_ptr_bake", "type Node = { val: int, next: ?*Node }\nfn main(): i32 { let n: Node = #static { let p: Node = .{ val = 1, next = :none }; p.&.next = :some(p.&); p }; 0 }"),
        ("r3_top_meta_div0", '#meta { let x = 1 / 0; "" }\nfn main(): i32 { 0 }'),
        ("r3_top_meta_crash", '#meta { crash("boom"); "" }\nfn main(): i32 { 0 }'),
        ("r3_top_meta_infloop", 'fn spin(): string { loop {} }\n#meta spin()\nfn main(): i32 { 0 }'),
        ("r3_top_meta_bad_syntax", '#meta { "type Foo = { a: , }" }\nfn main(): i32 { 0 }'),
        ("r3_top_if_div0", "#if 1 / 0 == 0 type X = int\nfn main(): i32 { 0 }"),
        ("r3_top_if_bad_syntax", "#if true type Foo = { a: , }\nfn main(): i32 { 0 }"),
        # Round-3 Wave R3-C negative regressions
        ("r3_is_paren_rhs_eq_leak", 'fn f(o: ?i64): i64 { if false == (o is :some(v)) { v } else { 0 } }\nfn main(): i32 { let _ = f(:some(1)); 0i32 }'),
        ("r3_is_paren_rhs_ne_leak", 'fn f(o: ?i64): i64 { if true != (o is :some(v)) { v } else { 0 } }\nfn main(): i32 { let _ = f(:some(1)); 0i32 }'),
        ("r3_is_neg_and_inner_paren_leak", 'fn f(o: ?i64): i64 { if not ((o is :some(v)) and (v > 0 and true)) { v } else { 0 } }\nfn main(): i32 { let _ = f(:some(1)); 0i32 }'),
        ("r3_type_pat_non_exhaustive", 'fn f(x: bool): i64 { if x is { type[bool](true) -> 1 } }\nfn main(): i32 { let _ = f(true); 0i32 }'),
        ("r3_type_pat_unknown_type", 'fn f(x: i64): i64 { if x is { type[NoSuchType] -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1); 0i32 }'),
        ("r3_pat_int_neg_u64", 'fn f(x: u64): i64 { if x is { -1 -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1u64); 0i32 }'),
        ("r3_pat_int_neg_u32", 'fn f(x: u32): i64 { if x is { -1 -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1u32); 0i32 }'),
        ("r3_pat_int_u8_256", 'fn f(x: u8): i64 { if x is { 256 -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1u8); 0i32 }'),
        ("r3_pat_int_i8_128", 'fn f(x: i8): i64 { if x is { 128 -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1i8); 0i32 }'),
        ("r3_pat_int_i8_neg129", 'fn f(x: i8): i64 { if x is { -129 -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1i8); 0i32 }'),
        ("r3_pat_int_i64_ovf", 'fn f(x: i64): i64 { if x is { 9223372036854775808 -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1i64); 0i32 }'),
        ("r3_pat_int_i64_under", 'fn f(x: i64): i64 { if x is { -9223372036854775809 -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1i64); 0i32 }'),
        ("r3_pat_empty_struct_on_int", 'fn f(x: i64): i64 { if x is { .{} -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(1i64); 0i32 }'),
        ("r3_pat_struct_bad_item", 'type P = { a: i64 }\nfn f(p: P): i64 { if p is { .{ a = 1, 123 } -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(P.{ a = 1 }); 0i32 }'),
        ("r3_pat_struct_missing_val", 'type P = { a: i64 }\nfn f(p: P): i64 { if p is { .{ a = } -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(P.{ a = 1 }); 0i32 }'),
        ("r3_pat_unit_opt_payload", 'fn f(o: ?i64): i64 { if o is { :none(x) -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(:none); 0i32 }'),
        ("r3_pat_unit_enum_payload", 'type C = either { red, blue }\nfn f(c: C): i64 { if c is { :red(123) -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(:red); 0i32 }'),
        ("r3_pat_unit_ord_payload", 'fn f(o: ordering): i64 { if o is { :less(x) -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(:less); 0i32 }'),
        ("r3_pat_excess_deref_int", 'fn f(x: i64): i64 { if x is { 42* -> 1, _ -> 2 } }\nfn main(): i32 { let _ = f(42); 0i32 }'),
        ("r3_pat_excess_deref_ptr", 'fn f(x: *i64): i64 { if x is { 42** -> 1, _ -> 2 } }\nfn main(): i32 { let v: i64 = 42; let _ = f(v.&); 0i32 }'),
        ("r3_pat_excess_bind_ptr", 'fn f(x: *i64): i64 { if x is { v** -> 1, _ -> 2 } }\nfn main(): i32 { let v: i64 = 42; let _ = f(v.&); 0i32 }'),
        ("r3_defer_try_ret_mismatch", 'fn bad(): result[i64, i32] {\n  defer { }\n  let r: result[i64, string] = :err("no")\n  let v = r.try\n  :ok(v)\n}\nfn main(): i32 { let _ = bad(); 0i32 }'),
        ("r3_defer_ret_mismatch", 'fn bad(): i64 { defer { }\n return "oops" }\nfn main(): i32 { let _ = bad(); 0i32 }'),
        ("r3_defer_opt_bare_ret_mismatch", 'fn bad(o: ?i64): i64 { defer { }\n let v = o ? return\n v }\nfn main(): i32 { let _ = bad(:none); 0i32 }'),
        ("r3_defer_hides_post_local", 'fn f(): i64 { defer { let _ = post }\n let post: i64 = 1\n 0 }\nfn main(): i32 { let _ = f(); 0i32 }'),
        ("r3_ro_global_index_field_assign", 'type S = { x: i64 }\nlet GA: array[S, 1] = [S.{ x = 1 }]\nfn main(): i32 { GA.&.[0].x = 99; 0i32 }'),
        ("r3_ro_const_arr_assign", 'let CA: array[i64, 2] = [1, 2]\nlet CB: array[i64, 2] = [3, 4]\nfn main(): i32 { CA = CB; 0i32 }'),
        ("r3_ro_const_arr_elem_assign", 'let CA: array[i64, 2] = [1, 2]\nfn main(): i32 { CA.&.[0] = 99; 0i32 }'),
        ("r3_ro_let_ptr_write", 'type B = { x: i64 }\nlet GB: B = B.{ x = 1 }\nfn main(): i32 { let p = GB.&; p.* = B.{ x = 2 }; 0i32 }'),
        ("r3_fnptr_wrong_arity", 'fn main(): i32 { let f = fn(a: i64): i64 { a + 1 }; let _ = f(1, 2); 0i32 }'),
        ("r3_closure_wrong_arity", 'fn main(): i32 { let b: i64 = 1; let f = fn[b](a: i64): i64 { a + b }; let _ = f(1, 2); 0i32 }'),
        ("r3_dyn_wrong_arity", 'fn main(): i32 { let d: dyn[fn(i64) -> i64] = (fn(x: i64): i64 { x }).to-dyn(); let _ = d(1, 2); 0i32 }'),
        ("r3_require_else_non_diverging", 'fn f(b: bool): i64 { require b else { 1 }\n 2 }\nfn main(): i32 { let _ = f(false); 0i32 }'),
        ("r3_struct_lit_missing_field", 'type P = { x: i64, y: i64 }\nfn main(): i32 { let p = P.{ x = 1 }; 0i32 }'),
        ("r3_struct_lit_dup_field", 'type P = { x: i64, y: i64 }\nfn main(): i32 { let p = P.{ x = 1, x = 2, y = 3 }; 0i32 }'),
        ("r3_struct_lit_unknown_field", 'type P = { x: i64 }\nfn main(): i32 { let p = P.{ x = 1, z = 2 }; 0i32 }'),
        ("r3_int_trailing_underscore", 'fn main(): i32 { let x = 123_; 0i32 }'),
        ("r3_static_for_trap", 'fn main(): i32 { #for (1 / 0) { }; 0i32 }'),
        ("r3_static_if_trap", 'fn main(): i32 { #if (1 / 0) == 0 { 1 } else { 2 }; 0i32 }'),
        ("r3_static_meta_trap", 'fn main(): i32 { #meta { crash("boom"); "" }; 0i32 }'),
        ("r3_get_static_value_unknown", 'fn main(): i32 { let x: i64 = meta/get-static-value(999999u32); 0i32 }'),
        ("r3_dyn_missing_method", 'ability A { fn foo(self): i64 }\ntype S = { x: i64 }\nimpl A for S { fn foo(self): i64 { self.x } }\nfn f(d: dyn[A]): i64 { d.bar() }\nfn main(): i32 { let s = S.{ x = 1 }; let _ = f(s.to-dyn[A]()); 0i32 }'),
    ]
    for name, src in neg_cases:
        f_k1 = neg_dir / f"{name}.k1"
        f_k1.write_text(src + "\n", encoding="utf-8")
        res = run_cmd([compiler, "--target", "x86_64", "--os", "linux", k1_rt, str(f_k1)], cwd=repo, timeout=10)
        if res.returncode == 0 or res.returncode not in (1, 2):
            print(
                f"FAIL: negative K1 case '{name}' expected clean compile rejection (rc=1), got rc={res.returncode}\n{res.stderr}",
                file=sys.stderr,
            )
            return False

    # Positive comptime regression: fib(25) and fib(29) both in-function and top-level `#static`
    fib_k1 = neg_dir / "comptime_fib29.k1"
    fib_k1.write_text(
        """fn fib(n: i64): i64 {
  if n <= 1 { n } else { fib(n - 1) + fib(n - 2) }
}
let TOP_FIB29: i64 = #static fib(29)
fn main(): i32 {
  let a: i64 = #static fib(25)
  let b: i64 = #static fib(29)
  if a != 75025 { return 1i32 }
  if b != 514229 { return 2i32 }
  if TOP_FIB29 != 514229 { return 3i32 }
  0i32
}
""",
        encoding="utf-8",
    )
    fib_bin = neg_dir / "comptime_fib29"
    bres = run_cmd([dew, "build", "--verify-ir", "-o", str(fib_bin), str(fib_k1)], cwd=repo, timeout=15)
    if bres.returncode != 0:
        print(f"FAIL: comptime fib(29) build (rc={bres.returncode})\n{bres.stderr}{bres.stdout}", file=sys.stderr)
        return False
    eres = run_cmd([str(fib_bin)], cwd=repo, timeout=5)
    if eres.returncode != 0:
        print(f"FAIL: comptime fib(29) run (rc={eres.returncode})\n{eres.stderr}{eres.stdout}", file=sys.stderr)
        return False
    print(f"PASS: strict K1 type-check ({len(neg_cases)} negative cases) + #static fib(29) comptime")

    # Wave 2B-2 runtime trap checks (expect deterministic trap exit 70) + standalone str_eq without k1_rt
    trap_cases = [
        ("i64_min_div_m1", "fn d(a: i64, b: i64): i64 { a / b }\nfn main(): i32 { d(i64/min-value, -1).as[i32] }"),
        ("i32_min_div_m1", "fn d(a: i32, b: i32): i32 { a / b }\nfn main(): i32 { d(i32/min-value, -1i32) }"),
        ("i8_min_div_m1", "fn d(a: i8, b: i8): i8 { a / b }\nfn main(): i32 { d(i8/min-value, -1i8).as[i32] }"),
        ("i64_min_rem_m1", "fn d(a: i64, b: i64): i64 { a % b }\nfn main(): i32 { d(i64/min-value, -1).as[i32] }"),
        ("res_bang_main", "fn main(): i32 { let r: result[i32, i32] = :err(5i32); r.! }"),
        ("res_bang_callee", "fn unwrap(r: result[i32, i32]): i32 { r.! }\nfn main(): i32 { unwrap(:err(5i32)) }"),
        ("arr_oob_2p32", "let ARR: array[i64, 3] = [10, 20, 30]\nfn main(): i32 { ARR.[4294967296].as[i32] }"),
        ("r2_4_07_u16_rmw_off3", "fn main(): i32 { let buf: array[u8, 8] = [0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8]; let p = buf.&.as[ptr].add-bytes(3).ref[u16]; let _ = atomic/fetch-add(p, 1u16); 0i32 }"),
        ("r2_4_07_u16_cmpxchg_off3", "fn main(): i32 { let buf: array[u8, 8] = [0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8]; let p = buf.&.as[ptr].add-bytes(3).ref[u16]; let _ = atomic/cmpxchg(p, 0u16, 1u16); 0i32 }"),
        ("r2_4_07_u16_rmw_off1", "fn main(): i32 { let buf: array[u8, 8] = [0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8, 0u8]; let p = buf.&.as[ptr].add-bytes(1).ref[u16]; let _ = atomic/fetch-add(p, 1u16); 0i32 }"),
        # Round-3 K1-R3-3-01: 64-bit OP_GUARD_BOUNDS (>= 2^32 index must trap, never 32-bit truncate)
        ("r3_gb_array", 'fn idx_a(a: *array[u8, 4], i: u64): u8 { a.[i] }\nfn main(): i32 { let a: array[u8, 4] = [1u8, 2u8, 3u8, 4u8]; let i: u64 = 4294967296u64; println("${idx_a(a.&, i)}"); 0 }'),
        ("r3_gb_list", 'fn idx_l(xs: *list[u8], i: u64): u8 { xs.[i] }\nfn main(): i32 { let xs: list[u8] = list/empty(); xs.append(1u8); xs.append(2u8); let i: u64 = 4294967296u64; println("${idx_l(xs.&, i)}"); 0 }'),
        ("r3_gb_span", 'fn idx_s(s: span[u8], i: u64): u8 { s.[i] }\nfn main(): i32 { let xs: list[u8] = list/empty(); xs.append(1u8); xs.append(2u8); let s: span[u8] = .{ buffer = xs.buffer, len = xs.len }; let i: u64 = 4294967296u64; println("${idx_s(s, i)}"); 0 }'),
        ("r3_gb_buffer", 'fn idx_b(b: buffer[u8], i: u64): u8 { b.[i] }\nfn main(): i32 { let xs: list[u8] = list/empty(); xs.append(1u8); xs.append(2u8); let i: u64 = 4294967296u64; println("${idx_b(xs.buffer, i)}"); 0 }'),
        ("r3_gb_string", 'fn idx_st(s: string, i: u64): char { s.[i] }\nfn main(): i32 { let s: string = "abcd"; let i: u64 = 4294967296u64; println("${idx_st(s, i)}"); 0 }'),
    ]
    for name, src in trap_cases:
        tf = neg_dir / f"trap_{name}.k1"
        tb = neg_dir / f"trap_{name}"
        tf.write_text(src + "\n", encoding="utf-8")
        bres = run_cmd([dew, "build", "--verify-ir", "-o", str(tb), str(tf)], cwd=repo, timeout=30)
        if bres.returncode != 0:
            print(f"FAIL: K1 trap case '{name}' build failed (rc={bres.returncode})\n{bres.stderr}{bres.stdout}", file=sys.stderr)
            return False
        eres = run_cmd([str(tb)], cwd=repo, timeout=5)
        if eres.returncode != 70:
            print(f"FAIL: K1 trap case '{name}' expected exit 70, got rc={eres.returncode}", file=sys.stderr)
            return False

    # Round-2 K1-R2-4-06: unsigned div/rem-by-zero under --opt=release must print "trap: division by zero" (not expired array handle)
    for name, op in [("u64_div0_rel", "/"), ("u64_rem0_rel", "%")]:
        tf = neg_dir / f"trap_{name}.k1"
        tb = neg_dir / f"trap_{name}"
        tf.write_text(f'fn f(a: u64, b: u64): u64 {{ a {op} b }}\nfn main(): i32 {{ println("${{f(1u64, 0u64)}}"); 0 }}\n', encoding="utf-8")
        bres = run_cmd([dew, "build", "--opt=release", "--verify-ir", "-o", str(tb), str(tf)], cwd=repo, timeout=30)
        if bres.returncode != 0:
            print(f"FAIL: K1 trap case '{name}' build failed (rc={bres.returncode})\n{bres.stderr}{bres.stdout}", file=sys.stderr)
            return False
        eres = run_cmd([str(tb)], cwd=repo, timeout=5)
        if eres.returncode != 70 or "trap: division by zero" not in eres.stderr:
            print(f"FAIL: K1 trap case '{name}' expected exit 70 + 'trap: division by zero', got rc={eres.returncode} stderr={eres.stderr!r}", file=sys.stderr)
            return False

    # Round-2 K1-R2-4-01: IEEE-754 exact fmod (NaN on %0 / inf%, large-ratio exact reduction)
    fmod_k1 = neg_dir / "ieee_fmod.k1"
    fmod_bin = neg_dir / "ieee_fmod"
    fmod_k1.write_text(
        'fn f64_rem(a: f64, b: f64): f64 { a % b }\n'
        'fn f32_rem(a: f32, b: f32): f32 { a % b }\n'
        'fn main(): i32 {\n'
        '  println("${f64_rem(1.0, 0.0)}");\n'
        '  println("${f64_rem(1.0 / 0.0, 3.0)}");\n'
        '  println("${f64_rem(1e30, 3.0)}");\n'
        '  println("${f32_rem(1e20f32, 3.0f32)}");\n'
        '  0\n'
        '}\n',
        encoding="utf-8",
    )
    fres = run_cmd([dew, "build", "--opt=release", "--verify-ir", "-o", str(fmod_bin), str(fmod_k1)], cwd=repo, timeout=30)
    if fres.returncode != 0:
        print(f"FAIL: K1 IEEE fmod build failed (rc={fres.returncode})\n{fres.stderr}", file=sys.stderr)
        return False
    frun = run_cmd([str(fmod_bin)], cwd=repo, timeout=5)
    if frun.returncode != 0 or frun.stdout.strip().splitlines() != ["nan", "nan", "1.000000", "2.000000"]:
        print(f"FAIL: K1 IEEE fmod unexpected output rc={frun.returncode} stdout={frun.stdout!r}", file=sys.stderr)
        return False

    # Round-2 K1-R2-6-01: Wasm32 string literals & #static array
    wstr_k1 = neg_dir / "wasm_str_static.k1"
    wstr_wasm = neg_dir / "wasm_str_static.wasm"
    wstr_k1.write_text(
        'let ST_ARR: array[int, 3] = #static { [10, 20, 30] }\n'
        'fn main(): i32 {\n'
        '  println("hello");\n'
        '  if "hello" == "world" { print(1); } else { print(0); };\n'
        '  println("");\n'
        '  print(ST_ARR.[0]);\n'
        '  0\n'
        '}\n',
        encoding="utf-8",
    )
    wres = run_cmd([dew, "build", "--target", "wasm32-wasi", "--verify-ir", "-o", str(wstr_wasm), str(wstr_k1)], cwd=repo, timeout=30)
    if wres.returncode != 0:
        print(f"FAIL: K1 Wasm32 string/static build failed (rc={wres.returncode})\n{wres.stderr}", file=sys.stderr)
        return False
    wrun = run_cmd(["wasmtime", str(wstr_wasm)], cwd=repo, timeout=10)
    if wrun.returncode != 0 or wrun.stdout.strip().splitlines() != ["hello", "0", "10"]:
        print(f"FAIL: K1 Wasm32 string/static expected ['hello','0','10'], got rc={wrun.returncode} stdout={wrun.stdout!r}", file=sys.stderr)
        return False

    # Round-2 ZIG-R2-3-01: x86 BW_PLAN_CMP_GUARD forwarded-RHS float assert regression
    for name, dsrc in [
        ("fp_cmp_guard_f64", "export fn chk1(a: F64, b: F64, c: F64, d: F64) -> I32 { assert(a == (b * c + d)); 0i32 }\nexport fn main() -> I32 { chk1(99.0, 2.0, 3.0, 4.0) }\n"),
        ("fp_cmp_guard_f32", "export fn chk2(a: F32, b: F32, c: F32) -> I32 { assert(a == (b + c)); 0i32 }\nexport fn main() -> I32 { chk2(99.0f32, 2.0f32, 3.0f32) }\n"),
    ]:
        df = neg_dir / f"{name}.dew"
        db = neg_dir / f"{name}"
        df.write_text(dsrc, encoding="utf-8")
        dres = run_cmd([dew, "build", "--opt=release", "--verify-ir", "-o", str(db), str(df)], cwd=repo, timeout=30)
        if dres.returncode != 0:
            print(f"FAIL: Dew FP cmp-guard '{name}' build failed (rc={dres.returncode})\n{dres.stderr}", file=sys.stderr)
            return False
        drun = run_cmd([str(db)], cwd=repo, timeout=5)
        if drun.returncode != 70:
            print(f"FAIL: Dew FP cmp-guard '{name}' expected exit 70, got rc={drun.returncode}", file=sys.stderr)
            return False

    str_no_rt = neg_dir / "str_eq_no_rt.k1"
    str_no_rt_bin = neg_dir / "str_eq_no_rt"
    str_no_rt.write_text('fn main(): i32 { if "xyz" == "abc" { 1i32 } else { 0i32 } }\n', encoding="utf-8")
    sres = run_cmd([dew, "build", "--no-auto-stdlib", "--verify-ir", "-o", str(str_no_rt_bin), str(str_no_rt)], cwd=repo, timeout=30)
    if sres.returncode != 0:
        print(f"FAIL: K1-3-01 standalone str_eq build failed (rc={sres.returncode})\n{sres.stderr}", file=sys.stderr)
        return False
    srun = run_cmd([str(str_no_rt_bin)], cwd=repo, timeout=5)
    if srun.returncode != 0:
        print(f"FAIL: K1-3-01 standalone str_eq expected rc=0, got rc={srun.returncode}", file=sys.stderr)
        return False
    print(f"PASS: K1 runtime traps ({len(trap_cases)}/{len(trap_cases)} exit 70) + standalone str_eq")
    return True


def verify_k1_rt_and_posix_regressions(dew: str, repo: Path, tmp: Path) -> bool:
    reg_dir = tmp / "k1_rt_posix_reg"
    reg_dir.mkdir()
    k1_rt = str((repo / "stdlib" / "k1_rt.dew").resolve())
    k1_posix = str((repo / "stdlib" / "k1_posix.dew").resolve())
    libc_errno = str((repo / "stdlib" / "libc_errno.dew").resolve())
    libc_malloc = str((repo / "stdlib" / "libc_malloc.dew").resolve())

    # Part A: Native Linux x86_64 harness calling k1_rt.dew + k1_posix.dew directly.
    test_dew = reg_dir / "reg.dew"
    test_dew.write_text(
        """static mut LIST_HDR: [U64; 3] = [0u64, 0u64, 0u64]
static mut SRET_BUF: [U64; 2] = [0u64, 0u64]
static mut F64_OUT: [U64; 1] = [0u64]
static mut HINTS_BUF: [U64; 6] = [0u64, 0u64, 0u64, 0u64, 0u64, 0u64]
static mut AI_OUT: [U64; 1] = [0u64]
static mut DIR_FAKE: [U8; 4112] = zeroed
static mut RAND_BUF: [U8; 32] = zeroed
static mut STR_BUF_A: [U8; 128] = zeroed
static mut STR_BUF_B: [U8; 128] = zeroed

local fn put_str(dst: USize, s: String) -> I64 {
    let n = s.len;
    var i: U32 = 0u32;
    while i < n && i < 127u32 {
        unsafe { raw_write::<U8>(dst + usize_from_u32(i), s[i]); }
        i = i + 1u32;
    }
    unsafe { raw_write::<U8>(dst + usize_from_u32(i), 0u8); }
    i64_from_i32(reinterpret::<I32>(i))
}

local fn check_parse_bits(s: String, expected_bits: U64) -> Bool {
    let p = addr_of_mut(STR_BUF_A);
    let len = put_str(p, s);
    let sret = addr_of_mut(SRET_BUF);
    let out = addr_of_mut(F64_OUT);
    unsafe {
        raw_write::<U64>(out, 0xDEAD_BEEF_CAFE_BABEu64);
        ffc_parse_double(sret, len, p, out);
        let err = raw_read::<U32>(sret + 8usize);
        let got = raw_read::<U64>(out);
        if err != 0u32 { return false; }
        got == expected_bits
    }
}

local fn check_parse_err_preserves(s: String) -> Bool {
    let p = addr_of_mut(STR_BUF_A);
    let len = put_str(p, s);
    let sret = addr_of_mut(SRET_BUF);
    let out = addr_of_mut(F64_OUT);
    unsafe {
        let sentinel = 0x1234_5678_9ABC_DEF0u64;
        raw_write::<U64>(out, sentinel);
        ffc_parse_double(sret, len, p, out);
        let err = raw_read::<U32>(sret + 8usize);
        let got = raw_read::<U64>(out);
        err != 0u32 && got == sentinel
    }
}

local fn check_print_f64_str(val: F64, expected: String) -> Bool {
    var fds_buf: [I32; 2] = zeroed;
    let fp = addr_of_mut(fds_buf);
    if pipe(fp) != 0i32 { return false; }
    let rfd = unsafe { raw_read::<I32>(fp) };
    let wfd = unsafe { raw_read::<I32>(fp + 4usize) };
    let saved = fcntl(1i32, 0i32, 0u64); // F_DUPFD
    if saved < 0i32 { let _ = close(rfd); let _ = close(wfd); return false; }
    let _ = dup2(wfd, 1i32);
    let _ = close(wfd);
    k1_rt_print_f64(val);
    let _ = dup2(saved, 1i32);
    let _ = close(saved);
    var buf: [U8; 64] = zeroed;
    let n = read(rfd, addr_of_mut(buf), 64usize);
    let _ = close(rfd);
    let ep = addr_of_mut(STR_BUF_B);
    let elen = put_str(ep, expected);
    if n != elen { return false; }
    k1_rt_mem_eq(addr_of_mut(buf), ep, n)
}

pub fn main() -> I32 {
    // 1. K1-6-01 & K1-6-02: list reserve/grow strictly past 1 MiB (140,000 * 8 = 1,120,000 bytes).
    let lp = addr_of_mut(LIST_HDR);
    let n_elems: I64 = 140000i64;
    var i: I64 = 0i64;
    while i < n_elems {
        let slot = k1_rt_list_grow(lp, 8i64, 8i64);
        if slot == 0usize { return 1i32; }
        unsafe { raw_write::<I64>(slot, i * 3i64 + 7i64); }
        i = i + 1i64;
    }
    let data0 = unsafe { raw_read::<USize>(lp) };
    if unsafe { raw_read::<I64>(data0) } != 7i64 { return 2i32; }
    if unsafe { raw_read::<I64>(data0 + 139999usize * 8usize) } != 139999i64 * 3i64 + 7i64 { return 3i32; }
    // Force a reserve where current len * stride > 1 MiB (140,000 * 8 = 1.12 MiB > 1 MiB).
    k1_rt_list_reserve(lp, 300000i64, 8i64, 8i64);
    let data1 = unsafe { raw_read::<USize>(lp) };
    let cap1 = unsafe { raw_read::<I64>(lp + 8usize) };
    if cap1 < 300000i64 { return 4i32; }
    if unsafe { raw_read::<I64>(data1) } != 7i64 { return 5i32; }
    if unsafe { raw_read::<I64>(data1 + 131072usize * 8usize) } != 131072i64 * 3i64 + 7i64 { return 6i32; }
    if unsafe { raw_read::<I64>(data1 + 139999usize * 8usize) } != 139999i64 * 3i64 + 7i64 { return 7i32; }

    // 2. K1-6-04: ffc_parse_double exact IEEE-754 rounding + nan/inf + no clobber on error.
    if !check_parse_bits("1.7976931348623157e308", 0x7FEF_FFFF_FFFF_FFFFu64) { return 10i32; } // DBL_MAX
    if !check_parse_bits("1.7976931348623158e308", 0x7FEF_FFFF_FFFF_FFFFu64) { return 11i32; } // still rounds to DBL_MAX
    if !check_parse_bits("1.7976931348623159e308", 0x7FF0_0000_0000_0000u64) { return 12i32; } // +inf overflow
    if !check_parse_bits("2.2250738585072014e-308", 0x0010_0000_0000_0000u64) { return 13i32; } // DBL_MIN
    if !check_parse_bits("4.9406564584124654e-324", 0x0000_0000_0000_0001u64) { return 14i32; } // DBL_TRUE_MIN
    if !check_parse_bits("-0.0", 0x8000_0000_0000_0000u64) { return 15i32; }
    if !check_parse_bits("inf", 0x7FF0_0000_0000_0000u64) { return 16i32; }
    if !check_parse_bits("+INF", 0x7FF0_0000_0000_0000u64) { return 17i32; }
    if !check_parse_bits("-infinity", 0xFFF0_0000_0000_0000u64) { return 18i32; }
    if !check_parse_bits("NaN", 0x7FF8_0000_0000_0000u64) { return 19i32; }
    if !check_parse_bits("-nan", 0xFFF8_0000_0000_0000u64) { return 20i32; }
    if !check_parse_err_preserves("not_a_number") { return 21i32; }
    if !check_parse_err_preserves("+") { return 22i32; }
    if !check_parse_err_preserves("") { return 23i32; }
    // Trailing incomplete exponent "1.5e+" rolls back end_ptr to index 3.
    let sp = addr_of_mut(STR_BUF_A);
    let _ = put_str(sp, "1.5e+");
    unsafe {
        let sret = addr_of_mut(SRET_BUF);
        let out = addr_of_mut(F64_OUT);
        ffc_parse_double(sret, 5i64, sp, out);
        if raw_read::<U32>(sret + 8usize) != 0u32 { return 24i32; }
        if raw_read::<USize>(sret) != sp + 3usize { return 25i32; }
        if raw_read::<U64>(out) != 0x3FF8_0000_0000_0000u64 { return 26i32; }
    }

    // 3. K1-6-07 & K1-6-08: mem_eq, str_eq, str_cmp (NULL guard + >1 MiB), str_contains (>16 MiB).
    let buf_len: I64 = 1200000i64;
    let ba = k1_rt_alloc(buf_len, 8i64);
    let bb = k1_rt_alloc(buf_len, 8i64);
    if ba == 0usize || bb == 0usize { return 30i32; }
    unsafe {
        raw_write::<U8>(ba + 1199999usize, 65u8);
        raw_write::<U8>(bb + 1199999usize, 66u8);
    }
    if k1_rt_mem_eq(ba, bb, buf_len) { return 31i32; }
    if k1_rt_str_eq(ba, buf_len, bb, buf_len) { return 32i32; }
    if k1_rt_str_cmp(ba, buf_len, bb, buf_len) != -1i32 { return 33i32; }
    if k1_rt_str_cmp(0usize, 5i64, ba, 5i64) != -1i32 { return 34i32; }
    if k1_rt_str_cmp(ba, 5i64, 0usize, 5i64) != 1i32 { return 35i32; }
    if k1_rt_str_cmp(0usize, 5i64, 0usize, 5i64) != 0i32 { return 36i32; }
    let np = addr_of_mut(STR_BUF_A);
    let _ = put_str(np, "Z");
    unsafe { raw_write::<U8>(ba + 1199990usize, 90u8); }
    if !k1_rt_str_contains(ba, buf_len, np, 1i64) { return 37i32; }
    // Also test >16 MiB buffer for str_eq / str_cmp / str_contains.
    let big_len: I64 = 17000000i64;
    let big_a = k1_rt_alloc(big_len, 8i64);
    let big_b = k1_rt_alloc(big_len, 8i64);
    if big_a == 0usize || big_b == 0usize { return 38i32; }
    unsafe {
        raw_write::<U8>(big_a + 16999999usize, 88u8);
        raw_write::<U8>(big_b + 16999999usize, 89u8);
    }
    if k1_rt_str_eq(big_a, big_len, big_b, big_len) { return 39i32; }
    if k1_rt_str_cmp(big_a, big_len, big_b, big_len) != -1i32 { return 40i32; }
    let _ = put_str(np, "X");
    if !k1_rt_str_contains(big_a, big_len, np, 1i64) { return 41i32; }

    // 4. K1-6-12: StringBuilder past 1 MiB.
    let sb = k1_rt_sb_new();
    k1_rt_sb_push_bytes(sb, ba, buf_len);
    k1_rt_sb_push_char(sb, 81u8);
    if k1_rt_sb_len(sb) != buf_len + 1i64 { return 45i32; }
    let sbd = k1_rt_sb_data(sb);
    if unsafe { raw_read::<U8>(sbd + 1199999usize) } != 65u8 { return 46i32; }
    if unsafe { raw_read::<U8>(sbd + 1200000usize) } != 81u8 { return 47i32; }

    // 5. K1-6-05: k1_platform_io_write writes full >1 MiB payload to a real fd.
    let pp = addr_of_mut(STR_BUF_A);
    let _ = put_str(pp, "/dev/null");
    let nfd = open(pp, 1i32, 0u32); // O_WRONLY
    if nfd < 0i32 { return 50i32; }
    let wn = k1_platform_io_write(nfd, ba, buf_len);
    let _ = close(nfd);
    if wn != buf_len { return 51i32; }

    // 6. K1-6-11: k1_rt_print_f64 formatting (carry, -0.0, nan, inf, -inf).
    if !check_print_f64_str(1.9999999, "2.000000") { return 60i32; }
    if !check_print_f64_str(reinterpret::<F64>(0x8000_0000_0000_0000u64), "-0.000000") { return 61i32; }
    if !check_print_f64_str(reinterpret::<F64>(0x7FF8_0000_0000_0000u64), "nan") { return 62i32; }
    if !check_print_f64_str(reinterpret::<F64>(0x7FF0_0000_0000_0000u64), "inf") { return 63i32; }
    if !check_print_f64_str(reinterpret::<F64>(0xFFF0_0000_0000_0000u64), "-inf") { return 64i32; }

    // 7. K1-6-09: readdir rejects malformed d_reclen without OOB read.
    let df = addr_of_mut(DIR_FAKE);
    unsafe {
        raw_write::<I32>(df, -1i32);
        raw_write::<U32>(df + 4usize, 0u32);
        raw_write::<U32>(df + 8usize, 32u32);
        raw_write::<U16>(df + 16usize + 16usize, 64u16); // reclen 64 > end - pos (32)
    }
    if readdir(df) != 0usize { return 70i32; }
    unsafe {
        raw_write::<U32>(df + 4usize, 0u32);
        raw_write::<U32>(df + 8usize, 32u32);
        raw_write::<U16>(df + 16usize + 16usize, 8u16); // reclen 8 < header 19
    }
    if readdir(df) != 0usize { return 71i32; }

    // 8. K1-6-10: getaddrinfo numeric port, AI_PASSIVE, IPv6 "::1", invalid service.
    let hp = addr_of_mut(HINTS_BUF);
    let ao = addr_of_mut(AI_OUT);
    let host_p = addr_of_mut(STR_BUF_A);
    let svc_p = addr_of_mut(STR_BUF_B);
    let _ = put_str(svc_p, "8080");
    // 8a. AI_PASSIVE + NULL host + AF_INET + port 8080 -> 0.0.0.0:8080
    unsafe {
        raw_write::<I32>(hp, 1i32); // AI_PASSIVE
        raw_write::<I32>(hp + 4usize, 2i32); // AF_INET
        raw_write::<I32>(hp + 8usize, 1i32); // SOCK_STREAM
        if getaddrinfo(0usize, svc_p, hp, ao) != 0i32 { return 80i32; }
        let ai = raw_read::<USize>(ao);
        let sa = raw_read::<USize>(ai + 24usize);
        if raw_read::<U8>(sa + 2usize) != 0x1Fu8 || raw_read::<U8>(sa + 3usize) != 0x90u8 { return 81i32; }
        if raw_read::<U8>(sa + 4usize) != 0u8 || raw_read::<U8>(sa + 7usize) != 0u8 { return 82i32; }
        freeaddrinfo(ai);
    }
    // 8b. AI_PASSIVE + NULL host + AF_INET6 + port 8080 -> :::8080
    unsafe {
        raw_write::<I32>(hp, 1i32);
        raw_write::<I32>(hp + 4usize, 10i32); // AF_INET6
        if getaddrinfo(0usize, svc_p, hp, ao) != 0i32 { return 83i32; }
        let ai = raw_read::<USize>(ao);
        let sa = raw_read::<USize>(ai + 24usize);
        if raw_read::<I32>(ai + 4usize) != 10i32 { return 84i32; }
        if raw_read::<U8>(sa + 2usize) != 0x1Fu8 || raw_read::<U8>(sa + 3usize) != 0x90u8 { return 85i32; }
        if raw_read::<U8>(sa + 23usize) != 0u8 { return 86i32; }
        freeaddrinfo(ai);
    }
    // 8c. "::1" + port 443
    let _ = put_str(host_p, "::1");
    let _ = put_str(svc_p, "443");
    unsafe {
        raw_write::<I32>(hp, 0i32);
        raw_write::<I32>(hp + 4usize, 0i32); // AF_UNSPEC
        if getaddrinfo(host_p, svc_p, hp, ao) != 0i32 { return 87i32; }
        let ai = raw_read::<USize>(ao);
        let sa = raw_read::<USize>(ai + 24usize);
        if raw_read::<I32>(ai + 4usize) != 10i32 { return 88i32; }
        if raw_read::<U8>(sa + 2usize) != 0x01u8 || raw_read::<U8>(sa + 3usize) != 0xBBu8 { return 89i32; }
        if raw_read::<U8>(sa + 23usize) != 1u8 { return 90i32; }
        freeaddrinfo(ai);
    }
    // 8d. Invalid service returns EAI_SERVICE (-8).
    let _ = put_str(svc_p, "badport");
    if getaddrinfo(0usize, svc_p, hp, ao) != -8i32 { return 91i32; }
    // 8e. K1-R3-6-03: unsupported ai_family returns EAI_FAMILY (-6); gai_strerror differentiates codes.
    let _ = put_str(svc_p, "80");
    unsafe { raw_write::<I32>(hp + 4usize, 1i32); } // AF_UNIX
    if getaddrinfo(0usize, svc_p, hp, ao) != -6i32 { return 92i32; }
    unsafe { raw_write::<I32>(hp + 4usize, 17i32); } // AF_PACKET
    if getaddrinfo(0usize, svc_p, hp, ao) != -6i32 { return 93i32; }
    let es6 = gai_strerror(-6i32);
    if es6 == 0usize { return 94i32; }
    let c6 = unsafe { raw_read::<U8>(es6) };
    let es8 = gai_strerror(-8i32);
    if es8 == 0usize { return 94i32; }
    let c8 = unsafe { raw_read::<U8>(es8) };
    if c6 == c8 { return 94i32; }

    // 9. getentropy bounds and valid read.
    if getentropy(addr_of_mut(RAND_BUF), 16usize) != 0i32 { return 95i32; }
    if getentropy(addr_of_mut(RAND_BUF), 300usize) != -1i32 { return 96i32; }
    if getentropy(0usize, 8usize) != -1i32 { return 97i32; }

    // 10. opendir/closedir on /tmp.
    let _ = put_str(host_p, "/tmp");
    let d = opendir(host_p);
    if d == 0usize { return 98i32; }
    if readdir(d) == 0usize { let _ = closedir(d); return 99i32; }
    let _ = closedir(d);

    0i32
}
""",
        encoding="utf-8",
    )
    reg_bin = reg_dir / "reg"
    bres = run_cmd(
        [dew, "build", "--verify-ir", "-o", str(reg_bin), k1_rt, libc_errno, libc_malloc, k1_posix, str(test_dew)],
        cwd=repo,
        timeout=30,
    )
    if bres.returncode != 0:
        print(f"FAIL: K1-6 rt/posix regression build (rc={bres.returncode})\n{bres.stderr}{bres.stdout}", file=sys.stderr)
        return False
    eres = run_cmd([str(reg_bin)], cwd=repo, timeout=15)
    if eres.returncode != 0:
        print(f"FAIL: K1-6 rt/posix regression run (rc={eres.returncode})\n{eres.stderr}{eres.stdout}", file=sys.stderr)
        return False

    # Part B: Cross-target compilation checks (aarch64, riscv64 Linux) for k1_rt.dew + k1_posix.dew.
    for tgt in ("aarch64", "riscv64"):
        obj = reg_dir / f"k1_posix_{tgt}.o"
        cres = run_cmd(
            [dew, "build", "--target", tgt, "--os", "linux", "--emit-obj", "--verify-ir", "-o", str(obj),
             k1_rt, libc_errno, libc_malloc, k1_posix, str(test_dew)],
            cwd=repo,
            timeout=30,
        )
        if cres.returncode != 0:
            print(f"FAIL: K1-6 cross-compile {tgt} (rc={cres.returncode})\n{cres.stderr}{cres.stdout}", file=sys.stderr)
            return False

    # Part C: Scanner interpolation regression (K1-6-06): nested `${...}` and `//` comment with `}`/`"` inside `${...}`.
    interp_k1 = reg_dir / "k1_interp_scanner.k1"
    interp_k1.write_text(
        'fn main(): i32 {\n'
        '  let a: string = "outer ${"inner ${1 + 2}"}"\n'
        '  let b: string = "val=${\n'
        '    // } "\n'
        '    40 + 2\n'
        '  }"\n'
        '  println(a)\n'
        '  println(b)\n'
        '  0\n'
        '}\n',
        encoding="utf-8",
    )
    interp_bin = reg_dir / "k1_interp_scanner"
    ires = run_cmd([dew, "build", "--verify-ir", "-o", str(interp_bin), str(interp_k1)], cwd=repo, timeout=30)
    if ires.returncode != 0:
        print(f"FAIL: K1-6-06 nested interpolation build (rc={ires.returncode})\n{ires.stderr}{ires.stdout}", file=sys.stderr)
        return False
    irun = run_cmd([str(interp_bin)], cwd=repo, timeout=10)
    if irun.returncode != 0 or irun.stdout.strip() != "outer inner 3\nval=42":
        print(f"FAIL: K1-6-06 nested interpolation run (rc={irun.returncode}, out={irun.stdout!r})", file=sys.stderr)
        return False

    print("PASS: K1-6 runtime, POSIX & scanner regressions (x86_64 run + aarch64/riscv64 cross-compile + --verify-ir)")
    return True


if __name__ == "__main__":
    raise SystemExit(main())
