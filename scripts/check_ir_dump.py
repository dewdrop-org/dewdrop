#!/usr/bin/env python3
"""Process and invariant tests for the Dewdrop IR tape disassembler."""

import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
DEW = ROOT / "dew"
HEADER = re.compile(
    rb"^;; Dewdrop IR v1 module-fnv1a64 ([0-9a-f]{16}) stage "
    rb"(pre-lowering|as-lifted optimizer passes disabled)( guards)?\n"
)


def fnv1a64(data: bytes) -> str:
    h = 14695981039346656037
    for b in data:
        h = ((h ^ b) * 1099511628211) & ((1 << 64) - 1)
    return f"{h:016x}"


def run_cmd(cmd, *, stdin_data=None, error=None):
    if stdin_data is not None:
        with tempfile.TemporaryFile() as fh:
            fh.write(stdin_data)
            fh.seek(0)
            res = subprocess.run(cmd, stdin=fh, capture_output=True, timeout=60)
    else:
        res = subprocess.run(cmd, capture_output=True, timeout=60)
    if error is None:
        assert res.returncode == 0 and not res.stderr, (cmd, res.returncode, res.stderr)
    else:
        assert res.returncode != 0 and not res.stdout, (cmd, res.returncode, res.stdout, res.stderr)
        for fragment in error:
            assert fragment in res.stderr, (cmd, fragment, res.stderr)
    return res


def check_ir_invariants(text: bytes, *, expected_hash=None, expected_stage=None, expect_guards=False):
    m = HEADER.match(text)
    assert m, text[:200]
    if expected_hash is not None:
        assert m.group(1).decode() == expected_hash, (m.group(1), expected_hash)
    if expected_stage is not None:
        assert m.group(2).decode() == expected_stage, (m.group(2), expected_stage)
    assert bool(m.group(3)) == expect_guards, (m.group(3), expect_guards)

    decoded = text.decode("utf-8")
    assert not re.search(r"\bop\.\d+\b", decoded), re.findall(r"\bop\.\d+\b", decoded)[:10]

    sections = re.split(r"\n(?=func )", decoded)
    for sec in sections[1:]:
        fname = sec.splitlines()[0]
        defined_blocks = set(re.findall(r"^block-(\d+):", sec, re.M))
        used_blocks = set(re.findall(r"\bblock-(\d+)\b", sec))
        assert used_blocks <= defined_blocks, (fname, used_blocks - defined_blocks)

        def_ids = []
        used_ids = set()
        for line in sec.splitlines()[1:]:
            if line.startswith(";;"):
                continue
            code = line.split(" ;; ", 1)[0]
            if bm := re.match(r"^block-\d+: \(([^)]+)\)$", code):
                def_ids.extend(re.findall(r"\$(\d+)", bm.group(1)))
                continue
            if dm := re.match(r"^  \$(\d+) = (.*)$", code):
                def_ids.append(dm.group(1))
                rhs = re.sub(r'"(?:\\.|[^"\\])*"', '""', dm.group(2))
                used_ids.update(re.findall(r"\$(\d+)", rhs))
            elif code.startswith("  "):
                rhs = re.sub(r'"(?:\\.|[^"\\])*"', '""', code)
                used_ids.update(re.findall(r"\$(\d+)", rhs))
            if tm := re.search(r" ;; \$(\d+)$", line):
                def_ids.append(tm.group(1))

        assert len(def_ids) == len(set(def_ids)), (fname, "duplicate $id definitions", def_ids)
        assert used_ids <= set(def_ids), (fname, "undefined $id uses", used_ids - set(def_ids))
        if expect_guards:
            assert re.search(
                r"^;; guards: explicit=\d+ \(zero=\d+ div=\d+ null=\d+ bounds=\d+ true=\d+\) implicit=\d+ trap=\d+$",
                sec,
                re.M,
            ), (fname, sec)


def check_core_features(compiler: Path, work: Path):
    src = work / "features.dew"
    src.write_text(
        """
struct Pair {
    x: I32
    y: I32
}

extern "provider" {
    fn log_i32(v: I32) -> Unit = "log_i32";
}

fn sum_pair(p: Pair) -> I32 {
    p.x + p.y
}

fn array_total(xs: Ref<Array<U32>>) -> U32 {
    var i = 0u32
    var acc = 0u32
    while i < xs.len {
        acc = acc + xs[i]
        i = i + 1
    }
    acc
}

recursive fn fact(n: U32) -> U32 {
    if n <= 1 { 1 } else { n * fact(n - 1) }
}

pub fn choose(c: Bool, x: I32, y: I32) -> I32 {
    if c { x + 1 } else { y + 2 }
}

pub fn float_mix(a: F64, b: F64) -> Bool {
    (-a + b) * 2.5 < b
}

pub fn div_and_assert(a: I32, b: I32) -> I32 {
    assert(a >= 0)
    log_i32(a)
    a / b
}

fn string_check(s: String, idx: U32) -> U32 {
    if s == null { return 0; }
    u32_from_u8(s[idx]) + s.len
}

pub fn dense_match(x: U32) -> U32 {
    match x {
        0 => 1000
        1 => 2000
        2 => 3000
        3 => 4000
        4 => 5000
        5 => 6000
        6 => 7000
        7 => 8000
        8 => 9000
        9 => 10000
        10 => 11000
        11 => 12000
        _ => 99999
    }
}

pub fn simd_work(a: U32, b: U32) -> U32 {
    let va = simd_u32x4(a, b, a, b)
    let vb = simd_splat::<U32x4>(3u32)
    let vc = black_box(simd_add(va, vb))
    simd_sum(vc) + simd_extract(vc, 1)
}

fn byte_sum(s: String) -> U8 {
    var i = 0u32
    var total = 0u8
    while i < s.len {
        total = total + s[i]
        i = i + 1
    }
    total
}

fn count_x(s: String) -> U32 {
    var i = 0u32
    var count = 0u32
    while i < s.len {
        if s[i] == 120u8 { count = count + 1; }
        i = i + 1
    }
    count
}

pub fn run_all(n: U32) -> U32 {
    let p = Pair::{ x: 3; y: 4 }
    let xs: Array<U32> = [1, 2, 3]
    xs.push(n)
    let a = array_total(&xs)
    let b = sum_pair(p)
    let c = fact(n)
    let s = if n == 0 { null } else { "hello world" }
    let d = string_check(s, n) + u32_from_u8(byte_sum("abcdef0123456789")) + count_x("xx_abc_x")
    if b > 0 { a + c + d } else { 0 }
}

pub fn const_leaf() -> I32 {
    40 + 2
}
""".lstrip(),
        encoding="utf-8",
    )
    expected_hash = fnv1a64(src.read_bytes())

    ir = run_cmd([sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), str(src)]).stdout
    check_ir_invariants(ir, expected_hash=expected_hash, expected_stage="pre-lowering", expect_guards=False)
    ir_dbg = run_cmd([str(compiler), "--dump-ir", "--debug-info=full", str(src)]).stdout
    check_ir_invariants(ir_dbg, expected_hash=expected_hash, expected_stage="pre-lowering", expect_guards=False)
    assert b";; debug line " in ir_dbg and b";; debug local " in ir_dbg and b";; debug value " in ir_dbg, ir_dbg[:400]
    assert b'  import func "provider"."log_i32" (i32) -> ()\n' in ir
    assert b'  export "choose" func ' in ir
    assert b"\nstructs\n  struct Pair (words 2) {\n    x: i32 @0\n    y: i32 @1\n  }\n" in ir
    assert b";; Functions: 1 imported, " in ir
    assert b" = select " in ir
    assert b" = f64.neg " in ir
    assert b" = f64.cmp.lt " in ir
    assert b"guard.true " in ir
    assert b"guard.zero " in ir
    assert b"guard.div " in ir
    assert b"guard.bounds " in ir
    assert b" = bytes.len " in ir
    assert b" = bytes.load8_u " in ir
    assert b" = bytes.is_null " in ir
    assert b" = u32x4.splat " in ir
    assert b" = u32x4.add " in ir
    assert b" = u32x4.sum " in ir
    assert b" = u32x4.extract_lane " in ir
    assert b" = bytes.reduce.sum " in ir
    assert b" = bytes.count " in ir
    assert b" = runtime.array" in ir
    assert b" = runtime.push " in ir
    assert b" = i32.const 42\n" in ir

    # Wasm target IR dump exercises OP_MATCH_TABLE (match.table) as well.
    wasm_ir = run_cmd(
        [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "-Dtarget=wasm32-unknown", str(src)]
    ).stdout
    check_ir_invariants(wasm_ir, expected_hash=expected_hash, expected_stage="pre-lowering", expect_guards=False)
    assert b" = match.table " in wasm_ir

    # Direct compiler invocation via stdin matches file invocation byte-for-byte.
    stdin_ir = run_cmd([str(compiler), "--dump-ir"], stdin_data=src.read_bytes()).stdout
    assert stdin_ir == ir

    # --no-optimize disables select lowering and loop rewrites.
    no_opt = run_cmd(
        [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "--no-optimize", str(src)]
    ).stdout
    check_ir_invariants(
        no_opt,
        expected_hash=expected_hash,
        expected_stage="as-lifted optimizer passes disabled",
        expect_guards=False,
    )
    assert b" = select " not in no_opt
    assert b" = bytes.reduce.sum " not in no_opt
    assert b"block-3: ($" in no_opt

    # --guards prints prologue, implicit checked-runtime, explicit trap reasons, and per-function summaries.
    guarded = run_cmd(
        [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "--guards", str(src)]
    ).stdout
    check_ir_invariants(guarded, expected_hash=expected_hash, expected_stage="pre-lowering", expect_guards=True)
    assert b"guard.recursion ;; prologue\n" in guarded
    assert b"guard.frame ;; prologue\n" in guarded
    assert b"guard.zero " in guarded and b" ;; trap division_by_zero\n" in guarded
    assert b"guard.div " in guarded and b" ;; trap division_overflow\n" in guarded
    assert b"guard.bounds " in guarded and b" ;; trap index_out_of_bounds\n" in guarded
    assert b"guard.true " in guarded and b" ;; trap assertion_failed\n" in guarded
    assert b"guard.handle " in guarded and b" ;; implicit\n" in guarded
    assert b"guard.capacity " in guarded and b" ;; implicit\n" in guarded
    assert b"guard.scratch ;; implicit\n" in guarded
    # Native scalar-only choose() should NOT have a prologue frame guard.
    choose_sec = re.search(r"func choose:.*?(?=\nfunc |\Z)", guarded.decode(), re.S).group(0)
    assert "guard.frame" not in choose_sec, choose_sec
    assert ";; guards: explicit=0 (zero=0 div=0 null=0 bounds=0 true=0) implicit=0 trap=0" in choose_sec

    # CLI routing, --stdout, --file, mutual exclusion, and input-aliasing protection.
    assert (
        run_cmd([sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "--stdout", str(src)]).stdout
        == ir
    )
    dest = work / "out.ir"
    dest.write_bytes(b"X" * (len(ir) + 32))
    written = run_cmd(
        [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), f"--file={dest}", str(src)]
    )
    assert written.stdout == b"" and dest.read_bytes() == ir

    alias = work / "alias.dew"
    os.link(src, alias)
    saved_digest = hashlib.sha256(src.read_bytes()).digest()
    for target in (src, alias):
        run_cmd(
            [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "--file", str(target), str(src)],
            error=[b"output is the input module"],
        )
        assert hashlib.sha256(src.read_bytes()).digest() == saved_digest

    for bad_opts in (("--stdout", "--file", str(dest)), ("--file", str(dest), "--stdout")):
        run_cmd(
            [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), *bad_opts, str(src)],
            error=[b"mutually exclusive"],
        )
    run_cmd(
        [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "--file", str(dest), "--file", str(dest), str(src)],
        error=[b"--file may only be given once"],
    )
    run_cmd([sys.executable, str(DEW), "dump", "wat", str(src)], error=[b"expected dump ir"])

    # Invalid source must not overwrite an existing destination file.
    bad_src = work / "bad.dew"
    bad_src.write_text("pub fn broken( -> I32 { }\n", encoding="utf-8")
    dest.write_bytes(b"keep existing contents")
    run_cmd(
        [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "--file", str(dest), str(bad_src)],
        error=[b"dewdrop:"],
    )
    assert dest.read_bytes() == b"keep existing contents"


def check_freestanding(compiler: Path, work: Path):
    src = work / "raw.dew"
    src.write_text(
        """
freestanding;

extern "dew.raw" {
    fn load32(addr: U64) -> U32 = "load32";
    fn store32(addr: U64, val: U32) -> Unit = "store32";
    fn hardware_trap() -> Unit = "hardware_trap";
}

export fn bump(addr: U64) -> U32 {
    let v = load32(addr)
    if v == 0 { hardware_trap(); }
    store32(addr, v + 1)
    v + 1
}
""".lstrip(),
        encoding="utf-8",
    )
    ir = run_cmd([sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), str(src)]).stdout
    check_ir_invariants(ir, expected_hash=fnv1a64(src.read_bytes()), expected_stage="pre-lowering")
    assert b" = raw.load32 " in ir
    assert b"  raw.store32 " in ir
    assert b"  raw.hardware_trap\n" in ir


def check_audit34_simd_packed_rebrand(compiler: Path, work: Path):
    """Audit #34: packed_mem_op (582..594), SIMD 522..527 / 576..581, and OP_REBRAND."""
    src = work / "audit34.dew"
    src.write_text(
        """
enum UserId { Id(U32) }

pub fn simd_shifts(a: U32, b: U32) -> U32 {
    let va = simd_u32x4(a, b, a, b)
    let s1 = black_box(simd_shl(va, 2))
    let s2 = black_box(simd_shr(s1, 1))
    let s3 = black_box(simd_rotl(s2, 3))
    let m = black_box(simd_andnot(s3, va))
    simd_extract(m, 0)
}

fn packed_rw(buf: Ref<Array<U64>>, idx: U32, v: U32) -> U32 {
    packed_set_u32(buf, idx, v);
    packed_get_u32(buf, idx)
}

pub fn run_packed(idx: U32, v: U32) -> U32 {
    let buf: Array<U64> = [0u64, 0u64, 0u64, 0u64];
    packed_rw(&buf, idx, v)
}

pub fn rebrand_id(x: U32) -> U32 {
    let u = black_box(UserId::Id(x));
    match u { UserId::Id(n) => n }
}
""".lstrip(),
        encoding="utf-8",
    )
    ir = run_cmd([str(compiler), "-Dtarget=x86_64", "--dump-ir", str(src)]).stdout
    check_ir_invariants(ir, expected_hash=fnv1a64(src.read_bytes()), expected_stage="pre-lowering")
    assert b"f16x8.extract_lane 16" not in ir and b"f16x8.extract_lane 17" not in ir and b"f16x8.extract_lane 18" not in ir, ir.decode()
    assert b" = u32x4.shl " in ir and b" = u32x4.shr " in ir and b" = u32x4.rotl " in ir, ir.decode()
    assert b" = u32x4.andnot " in ir, ir.decode()
    assert b"  packed.store_u32 " in ir and b" = packed.load_u32 " in ir, ir.decode()


def check_ref_hoist_guards(compiler: Path, work: Path):
    """PR-15: verify hoisted guard.ref / guard.handle reporting and aliasing conservatism."""
    src = work / "ref_hoist_guards.dew"
    src.write_text(
        """
fn ref_loop(r: Ref<U32>, n: U32) -> U32 {
    var acc = 0u32;
    var i = 0u32;
    while i < n {
        acc = acc + ref_get(r);
        let _ = ref_set(r, acc);
        i = i + 1u32;
    }
    acc
}

fn ref_straight(r: Ref<U32>) -> U32 {
    let a = ref_get(r);
    let b = ref_get(r);
    let _ = ref_set(r, a + b + 1u32);
    ref_get(r)
}

fn ref_aliasing_push(r: Ref<U32>, xs: Ref<Array<U32>>) -> U32 {
    let a = ref_get(r);
    xs.push(a);
    let _ = ref_set(r, a + 1u32);
    ref_get(r)
}

fn id_u32(x: U32) -> U32 { x + 1u32 }

fn ref_indirect_call(r: Ref<U32>, cb: fn(U32) -> U32) -> U32 {
    let a = ref_get(r);
    let b = cb(a);
    let _ = ref_set(r, b);
    ref_get(r)
}

fn view_open_elem(xs: Ref<Array<U32>>) -> U32 {
    let r = &xs[0u32];
    let n = xs.length;
    ref_get(r) + n
}

fn view_two_loops(xs: Ref<Array<U32>>, ys: Ref<Array<U32>>) -> U32 {
    let n = xs.length;
    var s = 0u32;
    var i = 0u32;
    while i < n {
        s = s + xs[i];
        i = i + 1u32;
    }
    var j = 0u32;
    while j < ys.length {
        s = s + ys[j];
        j = j + 1u32;
    }
    s
}

pub fn entry(n: U32) -> U32 {
    let a: Array<U32> = [1u32, 2u32, 3u32];
    let r = &a[0u32];
    ref_loop(r, n) + ref_straight(r) + ref_aliasing_push(r, &a) +
        ref_indirect_call(r, id_u32) + view_open_elem(&a) + view_two_loops(&a, &a)
}
""".lstrip(),
        encoding="utf-8",
    )
    expected_hash = fnv1a64(src.read_bytes())
    guarded = run_cmd([sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "--guards", str(src)]).stdout
    check_ir_invariants(guarded, expected_hash=expected_hash, expected_stage="pre-lowering", expect_guards=True)
    text = guarded.decode("utf-8")

    def section(name):
        m = re.search(rf"func {name}:.*?(?=\nfunc |\Z)", text, re.S)
        assert m, f"missing func {name}"
        return m.group(0)

    loop_sec = section("ref_loop")
    assert "  guard.ref $1 ;; hoisted\n" in loop_sec, loop_sec
    assert "  guard.ref $1 ;; implicit\n" not in loop_sec, loop_sec

    straight_sec = section("ref_straight")
    assert "  guard.ref $1 ;; hoisted\n" in straight_sec, straight_sec
    assert "  guard.ref $1 ;; implicit\n" not in straight_sec, straight_sec

    alias_sec = section("ref_aliasing_push")
    assert "  guard.ref $1 ;; hoisted\n" not in alias_sec, alias_sec
    assert alias_sec.count("  guard.ref $1 ;; implicit\n") == 3, alias_sec

    ind_sec = section("ref_indirect_call")
    assert "  guard.ref $1 ;; hoisted\n" not in ind_sec, ind_sec
    assert ind_sec.count("  guard.ref $1 ;; implicit\n") == 3, ind_sec

    open_sec = section("view_open_elem")
    assert "  guard.handle $1 ;; hoisted\n" not in open_sec, open_sec
    assert "  guard.handle $1 ;; implicit\n" in open_sec, open_sec

    view_sec = section("view_two_loops")
    assert "  guard.handle $1 ;; hoisted\n" in view_sec, view_sec
    assert "  guard.handle $2 ;; hoisted\n" in view_sec, view_sec
    assert "  guard.handle $1 ;; implicit\n" not in view_sec, view_sec
    assert "  guard.handle $2 ;; implicit\n" not in view_sec, view_sec

    no_opt = run_cmd(
        [sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), "--no-optimize", "--guards", str(src)]
    ).stdout
    check_ir_invariants(no_opt, expected_hash=expected_hash, expected_stage="as-lifted optimizer passes disabled", expect_guards=True)
    assert b";; hoisted\n" not in no_opt, no_opt.decode("utf-8")


def check_interprocedural_return_facts_guards(compiler: Path, work: Path):
    """PR-17: verify interprocedural array-length & scalar-range return-fact guard elimination and soundness."""
    fixture = ROOT / "fixtures" / "interprocedural-return-facts.dew"
    ir = run_cmd(
        [str(compiler), "--target", "x86_64", "--verify-ir", "--verify-after-each-pass", "--dump-ir", "--guards", str(fixture)]
    ).stdout
    check_ir_invariants(ir, expected_hash=fnv1a64(fixture.read_bytes()), expected_stage="pre-lowering", expect_guards=True)
    decoded = ir.decode("utf-8")

    def fn_sec(name: str) -> str:
        m = re.search(rf"func {re.escape(name)}:.*?(?=\nfunc |\Z)", decoded, re.S)
        assert m, f"missing func {name} in IR dump"
        return m.group(0)

    # All explicit assert/guard.true checks in caller_nonempty must be eliminated.
    nonempty_sec = fn_sec("caller_nonempty")
    assert ";; guards: explicit=0 (zero=0 div=0 null=0 bounds=0 true=0)" in nonempty_sec, nonempty_sec

    # All 3 fixed-array guard.bounds and 1 guard.zero in caller_bounded_fixed must be eliminated.
    bounded_sec = fn_sec("caller_bounded_fixed")
    assert ";; guards: explicit=0 (zero=0 div=0 null=0 bounds=0 true=0)" in bounded_sec, bounded_sec

    # String indexing guard.bounds in caller_str_idx must be eliminated.
    str_sec = fn_sec("caller_str_idx")
    assert "guard.bounds " not in str_sec, str_sec
    assert "bounds=0" in str_sec, str_sec

    # Negative IR preservation: unprovable/mixed/empty/OOB/growing-recursive cases MUST retain their guards.
    neg_src = work / "rf_negative.dew"
    neg_src.write_text(
        """
const TBL: [U32; 8] = [10u32, 20u32, 30u32, 40u32, 50u32, 60u32, 70u32, 80u32]

pub fn make_maybe_empty(b: Bool) -> Array<U32> {
    if b { return [1u32]; }
    let empty: Array<U32> = [];
    empty
}
pub recursive fn make_bad_rec(n: U32) -> Array<U32> {
    if n == 0u32 { let e: Array<U32> = []; return e; }
    make_bad_rec(n - 1u32)
}
pub fn make_n_loop(n: U32) -> Array<U32> {
    let a: Array<U32> = [];
    var i = 0u32;
    while i < n { a.push(i); i = i + 1u32; }
    a
}
pub recursive fn bad_bound(x: U32, d: U32) -> U32 {
    if d == 0u32 { return if x <= 8u32 { x } else { 8u32 }; }
    bad_bound(x, d - 1u32)
}
pub recursive fn grow_rec(n: U32) -> U32 {
    if n == 0u32 { return 0u32; }
    grow_rec(n - 1u32) + 1u32
}
pub recursive fn maybe_zero(x: U32, d: U32) -> U32 {
    if d == 0u32 { return if x == 5u32 { 0u32 } else { 1u32 }; }
    maybe_zero(x, d - 1u32)
}
pub recursive fn mutual_oob_a(x: U32, d: U32) -> U32 {
    if d == 0u32 { return x & 7u32; }
    mutual_oob_b(x, d - 1u32)
}
pub recursive fn mutual_oob_b(x: U32, d: U32) -> U32 {
    if d == 0u32 { return x; }
    mutual_oob_a(x, d - 1u32)
}

pub fn make_pushed_then_replaced() -> Array<U32> {
    var a: Array<U32> = [1u32, 2u32];
    a = [];
    a
}
pub fn make_lit_neg() -> Array<U32> {
    [11u32, 22u32, 33u32]
}
pub recursive fn find_in_arr_neg(a: Ref<Array<U32>>, target: U32, i: U32) -> U32 {
    guard a.length == 0u32 panic;
    if i >= a.length { return 0u32; }
    if a[i] == target { return i; }
    find_in_arr_neg(a, target, i + 1u32)
}
pub fn caller_replaced(b: Bool) -> U32 {
    var a = make_lit_neg();
    if b { a = []; }
    a[0]
}
pub fn caller_idx_replaced(b: Bool) -> U32 {
    var a: Array<U32> = [10u32, 20u32, 30u32];
    let idx = find_in_arr_neg(&a, 30u32, 0u32);
    if b { a = [1u32]; }
    a[idx]
}
pub fn len_before_push_and_find() -> U32 {
    let a: Array<U32> = [10u32];
    let old_len = a.length;
    a.push(20u32);
    let idx = find_in_arr_neg(&a, 20u32, 0u32);
    assert(idx < old_len);
    idx
}
pub fn phi_max_lt_call_bug(b: Bool) -> U32 {
    var a: Array<U32> = [10u32, 20u32, 30u32];
    var idx = 0u32;
    if b {
        idx = find_in_arr_neg(&a, 30u32, 0u32);
        a = [1u32];
    } else {
        idx = find_in_arr_neg(&a, 10u32, 0u32);
    }
    assert(idx < a.length);
    idx
}
pub fn stale_len_cond() -> Array<U32> {
    var a: Array<U32> = [1u32, 2u32];
    let n = a.length;
    a = [];
    if n >= 1u32 { return a; }
    [99u32]
}
pub fn nested_loop_unsound(flag: Bool) -> Array<U32> {
    if flag { return [1u32]; }
    var a: Array<U32> = [];
    var i = 0u32;
    while i < 4u32 {
        var j = 0u32;
        while j < 4u32 {
            var k = 0u32;
            while k < 4u32 {
                a.push(1u32);
                k = k + 1u32;
            }
            j = j + 1u32;
        }
        a = [];
        i = i + 1u32;
    }
    a
}
pub fn header_shrink_loop() -> Array<U32> {
    var a: Array<U32> = [];
    var i = 0u32;
    while (if true { a = []; i < 4u32 } else { false }) {
        a.push(1u32);
        i = i + 1u32;
    }
    a
}

pub fn check_neg_empty(b: Bool, n: U32) -> U32 {
    let a = make_maybe_empty(b);
    assert(a.length != 0u32);
    let r = make_bad_rec(n);
    assert(r.length != 0u32);
    let l = make_n_loop(n);
    assert(l.length != 0u32);
    let s = make_pushed_then_replaced();
    assert(s.length != 0u32);
    a[0] + r[0] + l[0] + s[0]
}
pub fn check_neg_range(x: U32) -> U32 {
    let i1 = bad_bound(x, 2u32);
    let i2 = grow_rec(x);
    let i3 = mutual_oob_a(x, 2u32);
    let d = maybe_zero(x, 2u32);
    (TBL[i1] + TBL[i2] + TBL[i3]) / d
}
""".lstrip(),
        encoding="utf-8",
    )
    neg_ir = run_cmd(
        [str(compiler), "--target", "x86_64", "--verify-ir", "--verify-after-each-pass", "--dump-ir", "--guards", str(neg_src)]
    ).stdout
    check_ir_invariants(neg_ir, expected_hash=fnv1a64(neg_src.read_bytes()), expected_stage="pre-lowering", expect_guards=True)
    neg_decoded = neg_ir.decode("utf-8")
    neg_empty_sec = re.search(r"func check_neg_empty:.*?(?=\nfunc |\Z)", neg_decoded, re.S).group(0)
    assert "true=4" in neg_empty_sec, neg_empty_sec
    neg_range_sec = re.search(r"func check_neg_range:.*?(?=\nfunc |\Z)", neg_decoded, re.S).group(0)
    assert "zero=1" in neg_range_sec and "bounds=3" in neg_range_sec, neg_range_sec

    if sys.platform == "linux" and platform.machine() in ("x86_64", "amd64"):
        # Positive native execution (exit 0) + release .text byte-identical with --debug-info=full.
        pos_bin = work / "rf_pos"
        run_cmd([sys.executable, str(DEW), "build", "--compiler", str(compiler), "-o", str(pos_bin), str(fixture)])
        pos_run = subprocess.run([str(pos_bin)], capture_output=True, timeout=15)
        assert pos_run.returncode == 0, (pos_run.returncode, pos_run.stdout, pos_run.stderr)

        def extract_elf_text(obj: bytes) -> bytes:
            shoff, shentsize, shnum, shstrndx = struct.unpack_from("<QHHH", obj, 40)[:4] if False else (
                struct.unpack_from("<Q", obj, 40)[0],
                struct.unpack_from("<H", obj, 58)[0],
                struct.unpack_from("<H", obj, 60)[0],
                struct.unpack_from("<H", obj, 62)[0],
            )
            str_off, str_sz = struct.unpack_from("<QQ", obj, shoff + shstrndx * shentsize + 24)
            shstr = obj[str_off : str_off + str_sz]
            for si in range(shnum):
                ent = shoff + si * shentsize
                name_off = struct.unpack_from("<I", obj, ent)[0]
                end_nul = shstr.index(0, name_off)
                if shstr[name_off:end_nul] == b".text":
                    off, sz = struct.unpack_from("<QQ", obj, ent + 24)
                    return obj[off : off + sz]
            raise AssertionError("missing .text section in ELF object")

        obj_none = run_cmd([str(compiler), "--target", "x86_64", "--opt", "release", "--debug-info=none", str(fixture)]).stdout
        obj_full = run_cmd([str(compiler), "--target", "x86_64", "--opt", "release", "--debug-info=full", str(fixture)]).stdout
        assert extract_elf_text(obj_none) == extract_elf_text(obj_full), "OP_DEBUG drift: .text differs between --debug-info=none and --debug-info=full"

        # Negative must-trap native execution tests (every case MUST trap with exit 70).
        neg_base = neg_src.read_text(encoding="utf-8")
        trap_cases = [
            ("maybe_empty", "make_maybe_empty(false)[0]"),
            ("bad_rec", "make_bad_rec(3u32)[0]"),
            ("n_loop_zero", "make_n_loop(0u32)[0]"),
            ("pushed_then_replaced", "make_pushed_then_replaced()[0]"),
            ("caller_replaced", "caller_replaced(true)"),
            ("caller_idx_replaced", "caller_idx_replaced(true)"),
            ("len_before_push_and_find", "len_before_push_and_find()"),
            ("phi_max_lt_call_bug", "phi_max_lt_call_bug(true)"),
            ("stale_len_cond", "stale_len_cond()[0]"),
            ("nested_loop_unsound", "nested_loop_unsound(false)[0]"),
            ("header_shrink_loop", "header_shrink_loop()[0]"),
            ("bad_bound", "TBL[bad_bound(8u32, 2u32)]"),
            ("grow_rec", "TBL[grow_rec(8u32)]"),
            ("maybe_zero", "100u32 / maybe_zero(5u32, 2u32)"),
            ("mutual_oob", "TBL[mutual_oob_a(9u32, 1u32)]"),
        ]
        for case_name, expr in trap_cases:
            csrc = work / f"rf_trap_{case_name}.dew"
            cbin = work / f"rf_trap_{case_name}"
            csrc.write_text(neg_base + f"\npub fn main() -> U32 {{\n    {expr}\n}}\n", encoding="utf-8")
            run_cmd([sys.executable, str(DEW), "build", "--compiler", str(compiler), "-o", str(cbin), str(csrc)])
            trun = subprocess.run([str(cbin)], capture_output=True, timeout=15)
            assert trun.returncode == 70, (case_name, trun.returncode, trun.stdout, trun.stderr)


def check_simd_first_class_ops(compiler: Path, work: Path):
    fixture = ROOT / "fixtures" / "simd-first-class-ops.dew"
    ir = run_cmd([sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), str(fixture)]).stdout
    check_ir_invariants(ir, expected_stage="pre-lowering")
    text = ir.decode("utf-8")
    for token in (
        "f64x2.shuffle",
        "u32x4.shuffle",
        "f32x4.shuffle",
        "u16x8.shuffle",
        "u8x16.swizzle",
        "i8x16.swizzle",
        "u32x4.select",
        "f64x2.select",
        "u8x16.select",
        "packed.load_f64x2",
        "packed.store_f64x2",
        "packed.load_u32x4",
        "packed.store_u32x4",
        "packed.load_u8x16",
        "packed.store_u8x16",
    ):
        assert token in text, f"missing {token!r} in IR dump of simd-first-class-ops.dew"
    # Verify CSE/GVN + identity folding in shuffle_f64x2 (dup merged, [0, 1] folded).
    m = re.search(r"func shuffle_f64x2\b.*?(?=\nfunc |\Z)", text, re.S)
    assert m, "missing shuffle_f64x2 in IR dump"
    fn_text = m.group(0)
    assert fn_text.count("[1, 0]") == 1, f"expected CSE on f64x2.shuffle [1, 0]:\n{fn_text}"
    assert "[0, 1]" not in fn_text, f"expected identity f64x2.shuffle [0, 1] folded away:\n{fn_text}"

    # Verify x86-64-v3 lane-uniform blend (vblendvps/vblendvpd) and baseline SSE2 (-Dno_simd=true) execution.
    if platform.system().lower() == "linux" and platform.machine().lower() in ("x86_64", "amd64"):
        v3_src = work / "simd_v3_blend.dew"
        v3_src.write_text(
            "export fn blend_cmp(x: U32, y: U32) -> U32 {\n"
            "  let a = simd_u32x4(x, x + 1u32, x + 2u32, x + 3u32);\n"
            "  let b = simd_u32x4(y, y + 9u32, y + 2u32, y + 8u32);\n"
            "  let m = simd_cmpeq(a, b);\n"
            "  let r = simd_select(m, simd_u32x4(10u32, 20u32, 30u32, 40u32), simd_u32x4(1u32, 2u32, 3u32, 4u32));\n"
            "  let fa = simd_replace(simd_splat<F64x2>(1.0), 1, 9.0);\n"
            "  let fb = simd_replace(simd_splat<F64x2>(5.0), 1, 2.0);\n"
            "  let fr = simd_select(reinterpret<F64x2>(simd_lt(fa, fb)), fa, fb);\n"
            "  if simd_extract(fr, 0) == 1.0 && simd_extract(fr, 1) == 2.0 { simd_sum(r) } else { 0u32 }\n"
            "}\n"
            "pub fn main() -> I32 { if blend_cmp(black_box(7u32), black_box(7u32)) == 46u32 { 42i32 } else { 0i32 } }\n",
            encoding="utf-8",
        )
        v3_obj = work / "simd_v3_blend.o"
        v3_obj.write_bytes(run_cmd([str(compiler), "-Dtarget=x86_64", "-Dos=linux", str(v3_src)]).stdout)
        v3_bin = work / "simd_v3_blend"
        run_cmd([sys.executable, str(DEW), "build", "--compiler", str(compiler), "-o", str(v3_bin), str(v3_src)])
        assert subprocess.run([str(v3_bin)], capture_output=True, timeout=15).returncode == 42
        objdump = subprocess.run(["llvm-objdump", "-d", "--disassemble-symbols=dw_blend_cmp", str(v3_obj)], capture_output=True, timeout=15)
        if objdump.returncode == 0:
            asm = objdump.stdout.decode("utf-8", "replace")
            assert "vblendvps" in asm and "vblendvpd" in asm, asm

        sse2_bin = work / "simd_sse2"
        run_cmd([sys.executable, str(DEW), "build", "--compiler", str(compiler), "-Dno_simd=true", "-o", str(sse2_bin), str(fixture)])
        assert subprocess.run([str(sse2_bin)], capture_output=True, timeout=15).returncode == 42


def check_self_host(compiler: Path):
    sources = [str(ROOT / "self_host" / name) for name in (ROOT / "self_host" / "sources.txt").read_text().splitlines() if name]
    for flags, stage, expect_guards in (
        ([], "pre-lowering", False),
        (["--no-optimize"], "as-lifted optimizer passes disabled", False),
        (["--guards"], "pre-lowering", True),
    ):
        ir = run_cmd([sys.executable, str(DEW), "dump", "ir", "--compiler", str(compiler), *flags, *sources]).stdout
        check_ir_invariants(ir, expected_stage=stage, expect_guards=expect_guards)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="dew-ir-dump-") as tmp:
        work = Path(tmp)
        check_core_features(compiler, work)
        check_freestanding(compiler, work)
        check_audit34_simd_packed_rebrand(compiler, work)
        check_simd_first_class_ops(compiler, work)
        check_ref_hoist_guards(compiler, work)
        check_interprocedural_return_facts_guards(compiler, work)
    check_self_host(compiler)
    print("IR disassembler checks passed (features, guards, freestanding, CLI, and full self-host).")


if __name__ == "__main__":
    main()
