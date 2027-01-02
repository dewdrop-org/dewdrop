#!/usr/bin/env python3
"""Verify #impl(eq|ord|hash|default), type-variable constraints, and generic Array<T> sorting."""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
STDLIB_FILES = [
    ROOT / "stdlib/bytes.dew",
    ROOT / "stdlib/arrays.dew",
    ROOT / "stdlib/sort.dew",
]
FIXTURE = ROOT / "fixtures/checked/impl_decorators_test.dew"
BITWISE_FIXTURE = ROOT / "fixtures/checked/impl_bitwise_shift_test.dew"


def run(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False, timeout=60)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed ({proc.returncode}): {cmd}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc


def check_negative(
    compiler: pathlib.Path,
    tmp: pathlib.Path,
    name: str,
    source: str,
    expected_substr: str,
    *,
    with_stdlib: bool = False,
) -> None:
    src = tmp / f"{name}.dew"
    src.write_text(source, encoding="utf-8")
    files = [str(src)]
    if with_stdlib:
        files.extend(str(f) for f in STDLIB_FILES)
    proc = run([str(compiler), "--target=x86_64", "--os=linux", *files], check=False)
    stderr = proc.stderr.decode("utf-8", "replace")
    if proc.returncode == 0:
        raise AssertionError(f"[{name}] expected compile failure, but succeeded")
    if expected_substr and expected_substr not in stderr:
        raise AssertionError(
            f"[{name}] expected stderr to contain {expected_substr!r}, got:\n{stderr}"
        )


def check_positive_compile(compiler: pathlib.Path, tmp: pathlib.Path, name: str, source: str) -> None:
    src = tmp / f"{name}.dew"
    src.write_text(source, encoding="utf-8")
    run([str(compiler), "--target=x86_64", "--os=linux", "--verify-ir", str(src)], check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=pathlib.Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--dewtest", type=pathlib.Path, default=ROOT / "build/dewtest")
    args = parser.parse_args()

    compiler = args.compiler.resolve()
    dewtest = args.dewtest.resolve()

    # 1. Verify SSA IR on the full fixtures for both native x86-64 and Wasm32
    base_files = [str(FIXTURE), *(str(f) for f in STDLIB_FILES)]
    run([str(compiler), "--test", "--target=x86_64", "--os=linux", "--verify-ir", "--verify-after-each-pass", *base_files])
    run([str(compiler), "--test", "--target=wasm32-wasi", "--verify-ir", *base_files])
    run([str(compiler), "--test", "--target=x86_64", "--os=linux", "--verify-ir", "--verify-after-each-pass", str(BITWISE_FIXTURE)])
    run([str(compiler), "--test", "--target=wasm32-wasi", "--verify-ir", str(BITWISE_FIXTURE)])

    # 2. Execute the full Dew test suites natively and under Wasmtime
    run([str(dewtest), *base_files])
    run([str(dewtest), "--target=wasm32-wasi", *base_files])
    run([str(dewtest), str(BITWISE_FIXTURE)])
    run([str(dewtest), "--target=wasm32-wasi", str(BITWISE_FIXTURE)])

    with tempfile.TemporaryDirectory(prefix="dew-impl-check-") as td:
        tmp = pathlib.Path(td)

        # 3. Unsatisfied constraint on generic function (Array::sort)
        check_negative(
            compiler,
            tmp,
            "unsatisfied_fn_sort",
            """
struct Unsortable { v: I32 }
pub fn main() -> I32 {
    let xs: Array<Unsortable> = [Unsortable::{ v: 1 }];
    let _ = xs.sort();
    0
}
""",
            "does not satisfy required #impl(...) constraint",
            with_stdlib=True,
        )

        # 4. Unsatisfied constraint on generic struct (both early signature & body)
        check_negative(
            compiler,
            tmp,
            "unsatisfied_struct_early",
            """
struct NoOrd { v: I32 }
struct OrderedBox<T: ord> { item: T }
fn take(b: OrderedBox<NoOrd>) -> I32 { b.item.v }
pub fn main() -> I32 { 0 }
""",
            "does not satisfy required #impl(...) constraint",
        )

        check_negative(
            compiler,
            tmp,
            "unsatisfied_struct_body",
            """
struct NoOrd { v: I32 }
struct OrderedBox<T: ord> { item: T }
pub fn main() -> I32 {
    let b: OrderedBox<NoOrd> = OrderedBox::{ item: NoOrd::{ v: 1 } };
    b.item.v
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        # 5. Unsatisfied compound constraint (<K: eq + hash> when only eq exists)
        check_negative(
            compiler,
            tmp,
            "unsatisfied_compound",
            """
struct OnlyEq { v: I32 }
#impl(eq)
fn OnlyEq::eq(a: OnlyEq, b: OnlyEq) -> Bool { a.v == b.v }
fn need_both<K: eq + hash>(a: K, b: K) -> U64 {
    if a == b { Hash::hash(a) } else { 0u64 }
}
pub fn main() -> I32 {
    let _ = need_both(OnlyEq::{ v: 1 }, OnlyEq::{ v: 1 });
    0
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        # 6. Unsatisfied explicit class call (Ord::cmp / Default::default)
        check_negative(
            compiler,
            tmp,
            "unsatisfied_ord_call",
            """
struct Plain { v: I32 }
pub fn main() -> I32 {
    Ord::cmp(Plain::{ v: 1 }, Plain::{ v: 2 })
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        check_negative(
            compiler,
            tmp,
            "unsatisfied_default_call",
            """
struct Plain { v: I32 }
pub fn main() -> I32 {
    let p = Default::default::<Plain>();
    p.v
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        # 7. Duplicate #impl(ord) on same type
        check_negative(
            compiler,
            tmp,
            "duplicate_impl",
            """
struct Dup { v: I32 }
#impl(ord)
fn Dup::cmp1(a: Dup, b: Dup) -> I32 { if a.v < b.v { -1 } else if a.v > b.v { 1 } else { 0 } }
#impl(ord)
fn Dup::cmp2(a: Dup, b: Dup) -> I32 { 0 }
pub fn main() -> I32 { 0 }
""",
            "duplicate #impl(...) implementation",
        )

        # 8. Overriding built-in scalar #impl(ord)
        check_negative(
            compiler,
            tmp,
            "override_builtin_ord",
            """
#impl(ord)
fn I32::bad_cmp(a: I32, b: I32) -> I32 { 0 }
pub fn main() -> I32 { 0 }
""",
            "duplicate #impl(...) implementation",
        )

        # 9. Invalid signatures for #impl classes
        check_negative(
            compiler,
            tmp,
            "invalid_sig_ord_ret",
            """
struct Pt { x: I32 }
#impl(ord)
fn Pt::bad_ord(a: Pt, b: Pt) -> Bool { a.x < b.x }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_ord_mismatch",
            """
struct Pt { x: I32 }
#impl(ord)
fn Pt::bad_ord(a: Pt, b: I32) -> I32 { 0 }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_hash_arity",
            """
struct Pt { x: I32 }
#impl(hash)
fn Pt::bad_hash(a: Pt, seed: U64) -> U64 { seed }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_default_unit",
            """
struct Pt { x: I32 }
#impl(default)
fn Pt::bad_default() -> Unit { }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_mixed_ref_param",
            """
struct Pt { x: I32 }
#impl(ord)
fn Pt::bad_mixed_ord(a: &Pt, b: Pt) -> I32 { 0 }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_default_ref",
            """
struct Pt { x: I32 }
#impl(default)
fn Pt::bad_default_ref() -> &Pt {
    let p = Pt::{ x: 0 };
    &p
}
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_and_ret",
            """
struct Mask { bits: U32 }
#impl(and)
fn Mask::bad_and(a: Mask, b: Mask) -> U32 { a.bits & b.bits }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "override_builtin_and",
            """
#impl(and)
fn U32::bad_and(a: U32, b: U32) -> U32 { a & b }
pub fn main() -> I32 { 0 }
""",
            "duplicate #impl(...) implementation",
        )

        check_negative(
            compiler,
            tmp,
            "override_builtin_logical_and",
            """
#impl(logical_and)
fn Bool::bad_land(a: Bool, b: Bool) -> Bool { a && b }
pub fn main() -> I32 { 0 }
""",
            "duplicate #impl(...) implementation",
        )

        check_negative(
            compiler,
            tmp,
            "unsatisfied_and_or",
            """
struct Plain { x: U32 }
fn combine<T: and + or>(a: T, b: T) -> T { a | b }
pub fn main() -> I32 {
    let _ = combine(Plain::{ x: 1 }, Plain::{ x: 2 });
    0
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        check_negative(
            compiler,
            tmp,
            "unsatisfied_logical_and",
            """
struct Plain { x: U32 }
fn check<T: logical_and>(a: T, b: T) -> Bool { a && b }
pub fn main() -> I32 {
    let _ = check(Plain::{ x: 1 }, Plain::{ x: 2 });
    0
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        check_negative(
            compiler,
            tmp,
            "unsatisfied_ref_default",
            """
struct Pt { x: I32 }
#impl(default)
fn Pt::default() -> Pt { Pt::{ x: 0 } }
fn mk<T: default>() -> T { Default::default::<T>() }
pub fn main() -> I32 {
    let _ = mk::<&Pt>();
    0
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        # 10. Invalid targets (#impl on bare free fn, mismatched type namespace, struct, local fn, generic fn)
        check_negative(
            compiler,
            tmp,
            "invalid_target_free_fn",
            """
struct Pt { x: I32 }
#impl(ord)
fn pt_cmp(a: Pt, b: Pt) -> I32 { if a.x < b.x { -1 } else if a.x > b.x { 1 } else { 0 } }
pub fn main() -> I32 { 0 }
""",
            "#impl(...) is only valid on concrete, non-extern, non-local type methods (fn Type::name)",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_wrong_namespace",
            """
struct Pt { x: I32 }
struct Other { x: I32 }
#impl(ord)
fn Other::cmp(a: Pt, b: Pt) -> I32 { if a.x < b.x { -1 } else if a.x > b.x { 1 } else { 0 } }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_target_struct",
            """
#impl(ord)
struct Bad { x: I32 }
pub fn main() -> I32 { 0 }
""",
            "#impl(...) is only valid on concrete",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_target_local",
            """
struct Pt { x: I32 }
#impl(ord)
local fn Pt::bad_local(a: Pt, b: Pt) -> I32 { 0 }
pub fn main() -> I32 { 0 }
""",
            "#impl(...) is only valid on concrete",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_target_generic",
            """
struct Pt { x: I32 }
#impl(ord)
fn Pt::bad_gen<T>(a: T, b: T) -> I32 { 0 }
pub fn main() -> I32 { 0 }
""",
            "#impl(...) is only valid on concrete",
        )

        # 11. Unknown class name & unknown type bound
        check_negative(
            compiler,
            tmp,
            "unknown_impl_class",
            """
struct Pt { x: I32 }
#impl(bogus)
fn f(a: Pt, b: Pt) -> I32 { 0 }
pub fn main() -> I32 { 0 }
""",
            "",
        )

        check_negative(
            compiler,
            tmp,
            "unknown_type_bound",
            """
fn f<T: bogus>(a: T) -> T { a }
pub fn main() -> I32 { 0 }
""",
            "",
        )

        # 12. Feature-gated skipped #impl declaration parses and skips cleanly
        check_positive_compile(
            compiler,
            tmp,
            "feature_skipped_impl",
            """
struct Pt { x: I32 }
#feature(os == "never_matches")
#impl(ord)
fn skipped_cmp(a: Pt, b: Pt) -> I32 { 0 }
pub fn main() -> I32 { 0 }
""",
        )

        # 13. Arithmetic #impl(add|sub|mul|div|rem|neg) negative checks
        check_negative(
            compiler,
            tmp,
            "unsatisfied_rem_f64",
            """
fn my_rem<T: rem>(a: T, b: T) -> T { a % b }
pub fn main() -> I32 {
    let _ = my_rem(5.0f64, 2.0f64);
    0
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        check_negative(
            compiler,
            tmp,
            "unsatisfied_neg_bool",
            """
fn my_neg<T: neg>(a: T) -> T { -a }
pub fn main() -> I32 {
    let _ = my_neg(true);
    0
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        check_negative(
            compiler,
            tmp,
            "unsatisfied_add_struct",
            """
struct Plain { x: I64 }
fn my_add<T: add>(a: T, b: T) -> T { a + b }
pub fn main() -> I32 {
    let _ = my_add(Plain::{ x: 1i64 }, Plain::{ x: 2i64 });
    0
}
""",
            "does not satisfy required #impl(...) constraint",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_add_ret",
            """
struct Vec2 { x: I64; y: I64 }
#impl(add)
fn Vec2::bad_add(a: Vec2, b: Vec2) -> I64 { a.x + b.x }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "invalid_sig_neg_arity",
            """
struct Vec2 { x: I64; y: I64 }
#impl(neg)
fn Vec2::bad_neg(a: Vec2, b: Vec2) -> Vec2 { a }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "override_builtin_add",
            """
#impl(add)
fn I32::bad_add(a: I32, b: I32) -> I32 { a + b }
pub fn main() -> I32 { 0 }
""",
            "duplicate #impl(...) implementation",
        )

        # 14. User-defined qualified methods win over capability calls (Xor/Shl/Shr/BitNot)
        user_ns_src = tmp / "user_ns_precedence_test.dew"
        user_ns_src.write_text(
            """
struct Xor { x: U32 }
struct Shl { x: U32 }
struct Shr { x: U32 }
struct BitNot { x: U32 }

fn Xor::xor(a: U32, b: U32) -> U32 { a + b }
fn Shl::shl(a: U32, b: U32) -> U32 { a + b + 10u32 }
fn Shr::shr(a: U32, b: U32) -> U32 { a + b + 20u32 }
fn BitNot::bitnot(a: U32) -> U32 { a + 100u32 }

test "user-declared Xor::xor/Shl::shl/Shr::shr/BitNot::bitnot win over capability dispatch" {
    assert(Xor::xor(3u32, 1u32) == 4u32);
    assert(Shl::shl(3u32, 1u32) == 14u32);
    assert(Shr::shr(3u32, 1u32) == 24u32);
    assert(BitNot::bitnot(7u32) == 107u32);
    // Built-in operators still dispatch normally even when user methods share capability names
    assert((3u32 ^ 1u32) == 2u32);
    assert((3u32 << 1u32) == 6u32);
    assert((6u32 >> 1u32) == 3u32);
    assert(~0u32 == 0xFFFF_FFFFu32);
}
""",
            encoding="utf-8",
        )
        run([str(compiler), "--test", "--target=x86_64", "--os=linux", "--verify-ir", str(user_ns_src)])
        run([str(dewtest), str(user_ns_src)])
        run([str(dewtest), "--target=wasm32-wasi", str(user_ns_src)])

        # 15. Bitwise & shift #impl(xor|shl|shr|bitnot) negative checks
        check_negative(
            compiler,
            tmp,
            "invalid_sig_shl_u64",
            """
enum V { V(U64) }
#impl(shl)
pub fn V::shl(a: V, s: U64) -> V { a }
pub fn main() -> I32 { 0 }
""",
            "signature does not match",
        )

        check_negative(
            compiler,
            tmp,
            "shl_u32_rhs_mismatch",
            """
enum V { V(U64) }
#impl(shl)
pub fn V::shl(a: V, s: U32) -> V { a }
pub fn main() -> I32 {
    let v = V::V(1u64);
    let _ = v << 3u64;
    0
}
""",
            "type mismatch",
        )

        check_negative(
            compiler,
            tmp,
            "shl_same_type_rhs_mismatch",
            """
enum V { V(U64) }
#impl(shl)
pub fn V::shl(a: V, b: V) -> V { a }
pub fn main() -> I32 {
    let v = V::V(1u64);
    let _ = v << 3u32;
    0
}
""",
            "type mismatch",
        )

        check_negative(
            compiler,
            tmp,
            "duplicate_impl_xor",
            """
enum V { V(U64) }
#impl(xor)
pub fn V::xor1(a: V, b: V) -> V { a }
#impl(xor)
pub fn V::xor2(a: V, b: V) -> V { b }
pub fn main() -> I32 { 0 }
""",
            "duplicate #impl(...) implementation",
        )

        check_negative(
            compiler,
            tmp,
            "override_builtin_xor",
            """
#impl(xor)
pub fn U32::bad_xor(a: U32, b: U32) -> U32 { a ^ b }
pub fn main() -> I32 { 0 }
""",
            "duplicate #impl(...) implementation",
        )

        check_negative(
            compiler,
            tmp,
            "missing_bitnot_op",
            """
enum V { V(U64) }
pub fn main() -> I32 {
    let v = V::V(1u64);
    let _ = ~v;
    0
}
""",
            "",
        )

        check_negative(
            compiler,
            tmp,
            "unsatisfied_xor_bound",
            """
enum V { V(U64) }
fn f<T: xor>(a: T, b: T) -> T { a ^ b }
pub fn main() -> I32 {
    let _ = f(V::V(1u64), V::V(2u64));
    0
}
""",
            "does not satisfy required #impl(...) constraint",
        )

    print("check_impl_decorators: all positive, --verify-ir, and negative checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
