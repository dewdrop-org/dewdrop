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

    print(f"check-k1 PASSED ({len(fixtures)} fixtures + #repr(k1) & linking + strict typecheck & comptime)")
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
    return True


if __name__ == "__main__":
    raise SystemExit(main())
