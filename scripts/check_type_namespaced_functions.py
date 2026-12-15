#!/usr/bin/env python3
"""Verify type-namespaced functions, value/ref method aliasing, and stdlib methods."""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(cmd: list[str], *, cwd: pathlib.Path = ROOT, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed ({proc.returncode}): {cmd}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc


def compile_and_run_both(
    compiler: pathlib.Path,
    sources: list[pathlib.Path],
    tmp: pathlib.Path,
    name: str,
    *,
    expected_exit: int = 0,
) -> None:
    obj = tmp / f"{name}.o"
    exe = tmp / f"{name}.bin"
    wasm_obj = tmp / f"{name}.wasm"
    wasi_cmd = tmp / f"{name}-wasi.wasm"

    proc_nat = run([str(compiler), "--target=x86_64", *(str(s) for s in sources)])
    obj.write_bytes(proc_nat.stdout)
    from native_link import dewlink_command
    run(dewlink_command("linux-x86_64", obj, exe, "--compiler", compiler))
    res_nat = run([str(exe)], check=False)
    if res_nat.returncode != expected_exit:
        raise AssertionError(
            f"{name} native returned {res_nat.returncode}, expected {expected_exit}\n"
            f"stdout: {res_nat.stdout.decode('utf-8', 'replace')}\n"
            f"stderr: {res_nat.stderr.decode('utf-8', 'replace')}"
        )

    proc_wasm = run([str(compiler), "--target=wasm32-wasi", *(str(s) for s in sources)])
    wasm_obj.write_bytes(proc_wasm.stdout)
    run([sys.executable, str(ROOT / "scripts" / "link_wasm.py"), str(wasm_obj), str(wasi_cmd)])
    res_wasi = run(["wasmtime", "run", "-W", "multi-memory=y", str(wasi_cmd)], check=False)
    if res_wasi.returncode != expected_exit:
        raise AssertionError(
            f"{name} WASI returned {res_wasi.returncode}, expected {expected_exit}\n"
            f"stdout: {res_wasi.stdout.decode('utf-8', 'replace')}\n"
            f"stderr: {res_wasi.stderr.decode('utf-8', 'replace')}"
        )


def check_core_fixture(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    fixture = ROOT / "fixtures" / "type-namespaced-functions.dew"
    compile_and_run_both(compiler, [fixture], tmp, "core", expected_exit=0)

    # Verify exact flagship syntax: fn Array::push<t>(val: &Array<t>, a: t) -> U32 {}
    flagship = tmp / "flagship_array_push.dew"
    flagship.write_text(
        """
fn Array::push<t>(val: &Array<t>, a: t) -> U32 {
    let _ = a;
    val.length + 10u32
}

fn run() -> U32 {
    let arry: Array<U32> = [1u32, 2u32];
    let v: &Array<U32> = &arry;
    let r1 = arry.push(9u32);
    let r2 = (&arry).push(9u32);
    let r3 = v.push(9u32);
    let r4 = Array::push(&arry, 9u32);
    let r5 = Array::push::<U32>(&arry, 9u32);
    if r1 == 12u32 && r2 == 12u32 && r3 == 12u32 && r4 == 12u32 && r5 == 12u32 { 42u32 } else { 1u32 }
}

pub fn main() -> I32 {
    if run() == 42u32 { 0 } else { 1 }
}
""",
        encoding="utf-8",
    )
    compile_and_run_both(compiler, [flagship], tmp, "flagship", expected_exit=0)

    # Verify IR dump emits Type::method names cleanly, including guard-cloned unchecked routines
    ir = run([str(compiler), "--dump-ir", str(fixture)]).stdout.decode("utf-8", "replace")
    if "Point::countdown" not in ir:
        raise AssertionError("expected Point::countdown in --dump-ir output")
    ir_dbg = run([str(compiler), "--opt=debug", "--dump-ir", str(fixture)]).stdout.decode("utf-8", "replace")
    if "func Point::new:" not in ir_dbg or "func Point::checked_div__" not in ir_dbg:
        raise AssertionError("expected Point::new and guard-cloned Point::checked_div__<id> in --opt=debug --dump-ir output")

    # Verify --debug-info=full compiles cleanly on x86-64 (DWARF subprograms + inlined Type::method)
    dbg_obj = tmp / "core_dbg.o"
    dbg_obj.write_bytes(run([str(compiler), "--target=x86_64", "--debug-info=full", str(fixture)]).stdout)
    if dbg_obj.stat().st_size == 0:
        raise AssertionError("expected non-empty --debug-info=full object")

    # Verify review regressions: ro_params aliasing safety, Array::push vs built-in .push,
    # 256-bit SIMD namespaces, &narrow/bool/string auto-deref, Array<Struct>, and turbofish dot-calls.
    edge_src = tmp / "ns_edges.dew"
    edge_src.write_text(
        """
struct Item { v: U32 }

fn Array::alias_check(a: Array<U32>, b: &Array<U32>) -> U32 {
    let _ = b.push(99u32);
    a.length
}

fn Array::push_item(xs: &Array<Item>, x: Item) -> U32 {
    xs.push(x)
}

fn Array::count_copy<t>(xs: Array<t>) -> U32 {
    xs.length
}

fn Array::plus_seven<t>(v: &Array<t>) -> U32 {
    v.length + 7u32
}

fn U8x32::tag() -> U32 { 32u32 }
fn F64x4::tag() -> U32 { 4u32 }
fn I8::neg_abs(x: I8) -> I8 { if x < 0i8 { 0i8 - x } else { x } }
fn Bool::as_u32(b: Bool) -> U32 { if b { 1u32 } else { 0u32 } }
fn String::is_nonempty(s: String) -> Bool { s.len > 0u32 }

fn run() -> U32 {
    // ro_params aliasing safety: view.alias_check(view) must copy `a` before `b.push(99u32)`
    let nums: Array<U32> = [10u32];
    let nv: &Array<U32> = &nums;
    let saw_len = nv.alias_check(nv);
    if saw_len != 1u32 || nums.length != 2u32 { return 1u32; }

    // Built-in .push and Array::plus_seven resolve on &Array<T>
    let new_len = nv.push(30u32);
    if new_len != 3u32 || nums.length != 3u32 { return 2u32; }
    if nv.plus_seven() != 10u32 { return 3u32; }

    // Array<Struct> auto-borrow + turbofish dot-call auto-deref
    let items: Array<Item> = [Item::{ v: 1u32 }];
    if items.push_item(Item::{ v: 2u32 }) != 2u32 { return 4u32; }
    let iv: &Array<Item> = &items;
    if iv.count_copy::<Item>() != 2u32 { return 5u32; }

    // 256-bit SIMD namespaces
    if U8x32::tag() + F64x4::tag() != 36u32 { return 6u32; }

    // &I8, &Bool, &String auto-deref
    let i8s: Array<I8> = [-5i8];
    let ri8: &I8 = &i8s[0u32];
    if ri8.neg_abs() != 5i8 { return 7u32; }
    let bs: Array<Bool> = [true];
    let rb: &Bool = &bs[0u32];
    if rb.as_u32() != 1u32 { return 8u32; }
    let ss: Array<String> = ["ok"];
    let rs: &String = &ss[0u32];
    if !rs.is_nonempty() { return 9u32; }

    42u32
}

pub fn main() -> I32 {
    if run() == 42u32 { 0 } else { 1 }
}
""",
        encoding="utf-8",
    )
    compile_and_run_both(compiler, [edge_src], tmp, "ns_edges", expected_exit=0)

    # Verify native fn_ptr(Type::method) and fn-value coercion
    fnptr_src = tmp / "fnptr_ns.dew"
    fnptr_src.write_text(
        """
struct Vec2 { x: U32; y: U32 }
fn Vec2::mix(a: U32, b: U32) -> U32 { a * 10u32 + b }
fn apply(f: fn(U32, U32) -> U32, a: U32, b: U32) -> U32 { f(a, b) }
pub fn main() -> I32 {
    let f1: fn(U32, U32) -> U32 = Vec2::mix;
    let f2: fn(U32, U32) -> U32 = fn_ptr(Vec2::mix);
    if apply(f1, 3u32, 9u32) == 39u32 && apply(f2, 4u32, 2u32) == 42u32 { 0 } else { 1 }
}
""",
        encoding="utf-8",
    )
    obj = tmp / "fnptr_ns.o"
    exe = tmp / "fnptr_ns.bin"
    obj.write_bytes(run([str(compiler), "--target=x86_64", str(fnptr_src)]).stdout)
    from native_link import dewlink_command
    run(dewlink_command("linux-x86_64", obj, exe, "--compiler", compiler))
    run([str(exe)])


def check_stdlib_methods(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    src = tmp / "stdlib_methods.dew"
    src.write_text(
        """
fn run() -> U32 {
    // arrays + sort + fast_sort
    let xs: Array<U32> = [30u32, 10u32, 20u32, 10u32];
    xs.reverse();
    if xs[0u32] != 10u32 || xs[3u32] != 30u32 { return 1u32; }
    xs.sort_u32();
    if !xs.is_sorted_u32() { return 2u32; }
    let sr = xs.binary_search_u32(20u32);
    if !sr.is_found() { return 3u32; }
    if xs.binary_search_u32_pos(20u32) >= xs.length { return 38u32; }
    let uniq = xs.dedup_u32();
    if uniq != 3u32 { return 4u32; }
    if !xs.contains_u32(30u32) { return 5u32; }

    // bytes (String + U8)
    let greeting = "hello_dew";
    if !greeting.starts_with("hello") { return 6u32; }
    if !greeting.ends_with("dew") { return 7u32; }
    if !greeting.contains("_") { return 8u32; }
    if greeting.compare("hello_dew") != 0i32 { return 39u32; }
    let digit: U8 = 53u8; // '5'
    if !digit.is_ascii_digit() { return 9u32; }
    let lower_a: U8 = 97u8;
    if lower_a.to_ascii_upper() != 65u8 { return 10u32; }

    // option + types (Option, Result, Ordering, Range, scalar clamp/min/max)
    let some_v: Option<U32> = Option::from_bool(true, 9u32);
    let none_v: Option<U32> = Option::from_bool(false, 9u32);
    if !some_v.is_some() || !none_v.is_none() || some_v.unwrap_or(0u32) != 9u32 || some_v.unwrap() != 9u32 { return 11u32; }
    if none_v.unwrap_or(7u32) != 7u32 || some_v.keep_if(false).is_some() { return 12u32; }
    if !some_v.and(Option::Some(true)).unwrap_or(false) || none_v.or(some_v).unwrap_or(0u32) != 9u32 { return 45u32; }
    if some_v.xor(some_v).is_some() || !(Option::Some(some_v).flatten().unwrap_or(0u32) == 9u32) { return 46u32; }
    if !(some_v.zip(Option::Some(true)) is Option::Some((9u32, true))) { return 47u32; }
    let tr_opt: Option<Result<U32, U32>> = Option::Some(Result::Ok(9u32));
    if !(tr_opt.transpose() is Result::Ok(Option::Some(9u32))) { return 48u32; }
    let ok_v: Result<U32, U32> = Result::Ok(12u32);
    if !ok_v.is_ok() || ok_v.unwrap_or(0u32) != 12u32 || ok_v.unwrap() != 12u32 { return 13u32; }
    let ord = (5u32).cmp(10u32);
    if !ord.is_less() || !ord.reverse().is_greater() { return 14u32; }
    if (15i32).clamp(0i32, 10i32) != 10i32 { return 15u32; }
    let rng = Range::new(10u32, 20u32);
    if !rng.u32_contains(15u32) || rng.u32_len() != 10u32 { return 16u32; }

    // math + numbers
    if (16.0).sqrt() != 4.0 { return 17u32; }
    if (-3.5).abs() != 3.5 { return 18u32; }
    if (7u32).popcnt() != 3u32 { return 19u32; }
    if (5u32).next_pow2() != 8u32 { return 20u32; }
    let parsed = U32::parse("12345");
    if parsed.unwrap_or(0u32) != 12345u32 { return 21u32; }
    if (10u32).checked_add(5u32).unwrap_or(0u32) != 15u32 { return 22u32; }
    if (3u32).saturating_sub(10u32) != 0u32 { return 23u32; }

    // uuid + semver + time
    let u_opt = Uuid::parse("550e8400-e29b-41d4-a716-446655440000");
    let u = match u_opt {
        Option::Some(v) => v
        Option::None => { return 24u32; }
    };
    if u.version() != 4u32 || !u.eq(u) { return 25u32; }
    let sv_opt = SemVer::parse("1.2.3");
    let sv = match sv_opt {
        Option::Some(v) => v
        Option::None => { return 26u32; }
    };
    if sv.major != 1u32 || sv.minor != 2u32 || sv.patch != 3u32 { return 27u32; }
    let dt = DateTimeUtc::from_epoch(1700000000i64);
    if dt.to_epoch() != 1700000000i64 { return 28u32; }

    // collections (HashMap, Deque, BinaryHeap, BitSet, StringBuilder, SlotMap, MiniBloom)
    let hm = HashMap::<U64, U64>::new();
    HashMap::put(&hm, 42u64, 9001u64);
    if HashMap::get(&hm, 42u64, 0u64) != 9001u64 { return 29u32; }

    let dq = Deque::<U64>::new();
    Deque::push_back(&dq, 11u64);
    Deque::push_front(&dq, 22u64);
    if Deque::pop_front(&dq, 0u64) != 22u64 { return 30u32; }

    let hp = BinaryHeap::<U64>::new();
    BinaryHeap::push(&hp, 30u64);
    BinaryHeap::push(&hp, 10u64);
    if BinaryHeap::pop(&hp, 0u64) != 10u64 { return 31u32; }

    let bs = BitSet::new(64u32);
    BitSet::set(&bs, 17u32);
    if !BitSet::test(&bs, 17u32) { return 32u32; }

    let sb = StringBuilder::new();
    let sb_len = StringBuilder::append(&sb, "ok");
    if sb_len != 2u32 { return 33u32; }

    let sm = SlotMap::<U64>::new();
    let sk = SlotMap::insert(&sm, 777u64);
    if !SlotMap::contains(&sm, sk) || SlotMap::get(&sm, sk).unwrap_or(0u64) != 777u64 { return 34u32; }

    let mb = MiniBloom::<U64>::empty().insert(12345u64);
    if !mb.may_contain(12345u64) { return 35u32; }

    // io Reader / Writer
    let r = Reader::from_str("hello");
    let w = Writer::to_memory();
    let copied = Reader::stream_all(&r, &w);
    match copied {
        Result::Ok(n) => { if n != 5u64 { return 36u32; } }
        Result::Err(_) => { return 37u32; }
    }

    // yaml / toml YamlDoc / TomlDoc
    let ysrc: Array<U8> = [];
    let _ = bytes_append_string(&ysrc, "answer: 42\\n");
    let ydoc = YamlDoc::new();
    if !ydoc.parse(&ysrc) { return 40u32; }
    let ynode = ydoc.map_get(&ysrc, YamlDoc::root(), "answer").unwrap_or(0u32);
    if ydoc.as_i64(&ysrc, ynode).unwrap_or(0i64) != 42i64 { return 41u32; }

    let tsrc: Array<U8> = [];
    let _ = bytes_append_string(&tsrc, "answer = 42\\n");
    let tdoc = TomlDoc::new();
    if !tdoc.parse(&tsrc) { return 43u32; }
    let tnode = tdoc.table_get(&tsrc, TomlDoc::root(), "answer").unwrap_or(0u32);
    if tdoc.as_i64(&tsrc, tnode).unwrap_or(0i64) != 42i64 { return 44u32; }

    42u32
}

pub fn main() -> I32 {
    if run() == 42u32 { 0 } else { 1 }
}
""",
        encoding="utf-8",
    )
    stdlib_files = [
        ROOT / "stdlib" / name
        for name in (
            "option.dew",
            "types.dew",
            "arrays.dew",
            "bytes.dew",
            "math.dew",
            "numbers.dew",
            "sort.dew",
            "fast_sort.dew",
            "uuid.dew",
            "semver.dew",
            "time.dew",
            "hash.dew",
            "deque.dew",
            "heap.dew",
            "bitset.dew",
            "buffers.dew",
            "arena.dew",
            "bloom.dew",
            "io.dew",
            "yaml.dew",
            "toml.dew",
        )
    ]
    compile_and_run_both(compiler, [src, *stdlib_files], tmp, "stdlib_methods", expected_exit=0)


def check_negative_cases(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    cases = [
        (
            "duplicate_ns_method",
            """
struct Point { x: U32 }
fn Point::get(p: Point) -> U32 { p.x }
fn Point::get(p: Point) -> U32 { p.x + 1u32 }
pub fn main() -> I32 { 0 }
""",
        ),
        (
            "unknown_type_namespace",
            """
fn NoSuchType::foo() -> U32 { 1u32 }
pub fn main() -> I32 { 0 }
""",
        ),
        (
            "receiver_type_mismatch",
            """
struct Point { x: U32 }
fn Point::take_u32(v: U32) -> U32 { v }
pub fn main() -> I32 {
    let p = Point::{ x: 1u32 };
    let _ = p.take_u32();
    0
}
""",
        ),
        (
            "enum_variant_collision",
            """
enum Color { Red; Blue }
fn Color::Red() -> U32 { 1u32 }
pub fn main() -> I32 { 0 }
""",
        ),
        (
            "prelude_enum_variant_collision",
            """
fn Option::Some() -> U32 { 1u32 }
pub fn main() -> I32 { 0 }
""",
        ),
        (
            "abi_mangled_collision",
            """
struct Foo { x: U32 }
pub fn Foo::bar() -> U32 { 1u32 }
pub fn Foo__bar() -> U32 { 2u32 }
pub fn main() -> I32 { 0 }
""",
        ),
        (
            "cross_spelling_builtin_duplicate",
            """
fn u32::dup(x: U32) -> U32 { x }
fn U32::dup(x: U32) -> U32 { x + 1u32 }
pub fn main() -> I32 { 0 }
""",
        ),
        (
            "unknown_builtin_method",
            """
pub fn main() -> I32 {
    let _ = U32::does_not_exist(1u32);
    0
}
""",
        ),
    ]
    for label, code in cases:
        f = tmp / f"neg_{label}.dew"
        f.write_text(code, encoding="utf-8")
        proc = run([str(compiler), "--target=x86_64", str(f)], check=False)
        if proc.returncode == 0:
            raise AssertionError(f"negative case {label} unexpectedly compiled cleanly")

    # Verify rich diagnostics for unresolved Type::method, dot-methods, and transparent type aliases
    diag_cases = [
        (
            "unresolved_struct_static_method",
            """struct Point { x: U32 }
pub fn main() -> I32 {
    let _ = Point::missing(1u32);
    0
}
""",
            [
                "no method `missing` found on type `Point`",
                ":3:13",
                "^^^^^^^^^^^^^^",
            ],
        ),
        (
            "unresolved_builtin_static_method",
            """pub fn main() -> I32 {
    let _ = U32::does_not_exist(1u32);
    0
}
""",
            [
                "no method `does_not_exist` found on type `U32`",
                ":2:13",
                "^^^^^^^^^^^^^^^^^^^",
            ],
        ),
        (
            "static_method_free_fn_hint",
            """fn helper(x: U32) -> U32 { x + 1u32 }
pub fn main() -> I32 {
    let _ = U32::helper(1u32);
    0
}
""",
            [
                "no method `helper` found on type `U32`",
                "exists as a free function; call `helper(...)` directly",
            ],
        ),
        (
            "static_method_other_type_hint",
            """struct Point { x: U32 }
struct Vec2 { x: U32 }
fn Vec2::length_sq(v: Vec2) -> U32 { v.x * v.x }
pub fn main() -> I32 {
    let _ = Point::length_sq(Point::{ x: 1u32 });
    0
}
""",
            [
                "no method `length_sq` found on type `Point`",
                "a method named `length_sq` exists on type `Vec2` (`Vec2::length_sq`)",
            ],
        ),
        (
            "static_transparent_alias_erasure",
            """type Handle = U64
pub fn main() -> I32 {
    let _ = Handle::foo(1u64);
    0
}
""",
            [
                "no method `foo` found on type `Handle`",
                ":3:13",
                "`Handle` is a transparent type alias that erases to `U64`",
                "call methods on `U64` (e.g. `U64::foo(...)`)",
                "enum Handle { Handle(U64) }",
            ],
        ),
        (
            "static_transparent_alias_underlying_exists",
            """type Handle = U64
fn U64::bump(v: U64) -> U64 { v + 1u64 }
pub fn main() -> I32 {
    let _ = Handle::bump(1u64);
    0
}
""",
            [
                "no method `bump` found on type `Handle`",
                "`Handle` is a transparent type alias that erases to `U64`",
                "call `U64::bump(...)` directly",
                "enum Handle { Handle(U64) }",
            ],
        ),
        (
            "dot_transparent_alias_method_exists",
            """type Handle = U64
fn Handle::foo(h: Handle) -> U64 { h + 1u64 }
pub fn main() -> I32 {
    let h: Handle = 1u64;
    let _ = h.foo();
    0
}
""",
            [
                "no method `foo` found for type `U64`",
                ":5:15",
                "`Handle` is a transparent type alias that erases to `U64`",
                "call `Handle::foo(...)` explicitly",
                "enum Handle { Handle(U64) }",
            ],
        ),
        (
            "dot_transparent_alias_annotated_missing",
            """type Handle = U64
pub fn main() -> I32 {
    let h: Handle = 1u64;
    let _ = h.missing();
    0
}
""",
            [
                "no method `missing` found for type `U64`",
                ":4:15",
                "`Handle` is a transparent type alias that erases to `U64`",
                "enum Handle { Handle(U64) }",
            ],
        ),
        (
            "dot_transparent_alias_return_missing",
            """type Handle = U64
fn make_handle() -> Handle { 1u64 }
pub fn main() -> I32 {
    let h = make_handle();
    let _ = h.missing();
    0
}
""",
            [
                "no method `missing` found for type `U64`",
                ":5:15",
                "`Handle` is a transparent type alias that erases to `U64`",
                "enum Handle { Handle(U64) }",
            ],
        ),
        (
            "dot_array_alias_method_exists",
            """type Bag = Array<U64>
fn Bag::new() -> Bag { [] }
fn Bag::insert(b: &Bag, v: U64) -> U32 { b.push(v) }
pub fn main() -> I32 {
    let b = Bag::new();
    let _ = b.insert(42u64);
    0
}
""",
            [
                "no method `insert` found for type `Array`",
                ":6:15",
                "`Bag` is a transparent type alias that erases to `Array<U64>`",
                "call `Bag::insert(...)` explicitly",
                "enum Bag { Bag(Array<U64>) }",
            ],
        ),
        (
            "dot_zero_arity_hint",
            """struct Point { x: U32 }
fn Point::origin() -> Point { Point::{ x: 0u32 } }
pub fn main() -> I32 {
    let p = Point::{ x: 1u32 };
    let _ = p.origin();
    0
}
""",
            [
                "`origin` takes no receiver parameter",
                ":5:15",
                "call `Point::origin(...)` directly instead of using dot syntax",
            ],
        ),
        (
            "dot_receiver_type_mismatch_detail",
            """struct Point { x: U32 }
fn Point::take_u32(v: U32) -> U32 { v }
pub fn main() -> I32 {
    let p = Point::{ x: 1u32 };
    let _ = p.take_u32();
    0
}
""",
            [
                "receiver type `Point` does not match first parameter of `take_u32` (expected `U32`)",
                ":5:15",
                "call `Point::take_u32(...)` with a `U32` first argument",
            ],
        ),
    ]
    for label, code, expected_snippets in diag_cases:
        f = tmp / f"diag_{label}.dew"
        f.write_text(code, encoding="utf-8")
        proc = run([str(compiler), "--target=x86_64", str(f)], check=False)
        if proc.returncode == 0:
            raise AssertionError(f"diagnostic case {label} unexpectedly compiled cleanly")
        stderr = proc.stderr.decode("utf-8", "replace")
        for snippet in expected_snippets:
            if snippet not in stderr:
                raise AssertionError(
                    f"diagnostic case {label} missing {snippet!r}\nactual stderr:\n{stderr}"
                )

    # Cross-module opaque ADT boundary must still hold inside `fn Secret::leak` declared in another package directory
    opaque_lib_dir = tmp / "opaque_lib"
    opaque_app_dir = tmp / "opaque_app"
    opaque_lib_dir.mkdir()
    opaque_app_dir.mkdir()
    opaque_def = opaque_lib_dir / "opaque_def.dew"
    opaque_def.write_text(
        """
pub opaque struct Secret { val: U32 }
pub fn Secret::new(v: U32) -> Secret { Secret::{ val: v } }
pub fn Secret::get(s: Secret) -> U32 { s.val }
""",
        encoding="utf-8",
    )
    opaque_ok = opaque_app_dir / "opaque_ok.dew"
    opaque_ok.write_text(
        """
pub fn main() -> I32 {
    let s = Secret::new(42u32);
    if s.get() == 42u32 { 0 } else { 1 }
}
""",
        encoding="utf-8",
    )
    run([str(compiler), "--target=x86_64", str(opaque_ok), "--module", "lib", str(opaque_def)])

    opaque_bad = opaque_app_dir / "opaque_bad.dew"
    opaque_bad.write_text(
        """
fn Secret::leak(s: Secret) -> U32 { s.val }
pub fn main() -> I32 {
    let s = Secret::new(42u32);
    let _ = s.leak();
    0
}
""",
        encoding="utf-8",
    )
    proc = run([str(compiler), "--target=x86_64", str(opaque_bad), "--module", "lib", str(opaque_def)], check=False)
    if proc.returncode == 0:
        raise AssertionError("negative case opaque cross-module field access unexpectedly compiled cleanly")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=pathlib.Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="dew-ns-fn-") as td:
        tmp = pathlib.Path(td)
        check_core_fixture(args.compiler, tmp)
        check_stdlib_methods(args.compiler, tmp)
        check_negative_cases(args.compiler, tmp)

    print("type-namespaced functions, value/ref method aliasing, and stdlib methods checks passed")


if __name__ == "__main__":
    main()
