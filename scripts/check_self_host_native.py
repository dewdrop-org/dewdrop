"""Compare a native Dew compiler's output and record its wall time and peak RSS."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
import os
from pathlib import Path
from random import Random
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import time

from build_self_host import source_files
from package_source_fixture import package_sources
from self_host_matrix import EXECUTION_PROBES, SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os

ROOT = Path(__file__).resolve().parents[1]
SELF_SOURCE = "complete-compiler"
NATIVE_TARGETS = SELF_HOST_NATIVE_TARGETS
PACKAGE_CASE = "package-sources"
REBUILD_CASES = ("simd-lanes", "simd-loops", "simd-fp16", "nested-aggregates", "generic-types",
                 "generic-functions", "growable-arrays", "dot-calls", "guarded-patterns",
                 "recursive-aggregates", "return-facts", "generic-matrix", "pattern-edges",
                 "recursion-limits", "loop-carried-branches", "guard-call-arguments", "prelude")
CASES = ("large-source", "large-module", "forward-calls", "long-expression", "parameters", "foreign-calls",
         "typed-scalars", "typed-signatures", "local-records", "tuple-results", "aggregate-results",
         "unreachable-aggregate", "enum-constructors", "byte-abi", "compacted-byte-shift", "aggregate-parameters",
         "conditional-flow", "short-circuit", "pruned-host-call", "recursive-flow", "deep-control", "array-views", "array-growth",
         "word-intrinsics", "string-calls", "byte-guards", "large-literals", "indexed-quoted", "indexed-listed",
         "mutable-loops", "numeric-checks", "private-argument-facts", "float-literals", "float-folding", "float-scalars",
         "unit-results", "self-host-recursive-arena")
REJECTED = {
    "source-import": ('import "file.dew";\npub fn main()->U32 { 42 }', "import"),
    "selective-import": ('import { helper } from "file.dew";\npub fn main()->U32 { 42 }', "import"),
    "reserved-import-function": ("pub fn import()->U32 { 42 }", "import"),
    "reserved-import-binding": ("pub fn main()->U32 { let import=42; import }", "import=42"),
    "malformed-host-utf8": ('extern fn bad(x:U32)->U32 = "bad-\\xff"."field";\n'
                            'pub fn main()->U32 { bad(1) }\n', '"bad-\\xff"'),
    "undefined-name": ("pub fn main()->U32 { 42 }\nfn bad()->U32 { missing() }\n", "missing"),
    "overflowing-literal": ("pub fn big()->U64 { 18446744073709551616u64 }\n", None),
    "mixed-operands": ("pub fn invalid(a:U32, b:U64)->U64 { a + b }\n", None),
    "duplicate-field": ("struct Pair { x:U32; y:Bool }\npub fn invalid()->Bool { Pair::{ x:1; x:2 }.y }\n", None),
    "inline-struct-cycle": ("struct A { b:B }\nstruct B { a:A }\npub fn main()->U32 { 0 }\n", "A }"),
    "expanding-layout": ("enum Chain<t> { End; Next(Chain<Chain<t>>) }\n"
                         "pub fn main()->U32 { let x:Chain<U32> = Chain::End; 0 }\n", None),
    "duplicate-pattern-field": ("struct Row { a:U32 }\npub fn main()->U32 {\n"
                                "let row=Row::{a:0}; match row { Row { a:0; a:_ } => 1; _ => 0 } }\n", "a:_"),
    "partial-variant-coverage": ("enum Entry { Empty; At(U32) }\npub fn main()->U32 {\n"
                                 "match Entry::At(2) { Empty => 0; At(1) => 1 } }\n", None),
    "generic-arity": ("struct Box<t> { value:t }\ntype Bad=Box<U32,Bool>; pub fn main()->U32 { 0 }", "Box<U32,Bool>"),
    "duplicate-type-parameter": ("struct Box<t,t> { value:t }\npub fn main()->U32 { 0 }", "t>"),
    "malformed-unused-template": ("struct Box<t> { value t }\npub fn main()->U32 { 42 }", "t }"),
    "generic-alias-cycle": ("type A<t> = B<t>; type B<t> = A<t>; type C=A<U32>;\npub fn main()->U32 { 0 }", None),
    "inconsistent-inference": ("struct Pair<t> { left:t; right:t }\n"
                               "pub fn main()->U32 { let p=Pair::{ left:1u32; right:2u64 }; 0 }", None),
    "uninferred-phantom": ("struct Phantom<t> { value:U32 }\npub fn main()->U32 { Phantom::{ value:42 }.value }", None),
    "wrong-instance": ("struct Box<t> { value:t }\nfn get(v:Box<Bool>)->Bool { v.value }\n"
                       "pub fn main()->Bool { let b:Box<U32> = {value:42}; get(b) }", None),
    "generic-call-arity": ("fn id<t>(x:t)->t { x }\npub fn main()->U32 { id::<U32,Bool>(42) }", None),
    "generic-call-conflict": ("fn both<t>(x:t, y:t)->t { x }\npub fn main()->U32 { both(1u32,true) }", None),
    "generic-call-ambiguous": ("fn phantom<t>()->U32 { 42 }\npub fn main()->U32 { phantom() }", None),
    "duplicate-generic-formal": ("fn unused<t>(x:t,x:t)->t { x }\npub fn main()->U32 { 42 }", None),
    "dot-wrong-receiver": ("fn make(x:Bool)->U32 { 0 }\npub fn main()->U32 { (42u32).make() }", None),
    "dot-missing-argument": ("fn add_to(x:U32,y:U32)->U32 { x+y }\npub fn main()->U32 { (42u32).add_to() }", None),
    "dot-arity-zero": ("fn make()->U32 { 0 }\npub fn main()->U32 { true.make() }", None),
    "dot-empty-trailing-comma": ("fn id(x:U32)->U32 { x }\npub fn main()->U32 { (42u32).id(,) }", None),
    "dot-unknown-function": ("pub fn main()->U32 { (42u32).missing() }", "missing"),
    "unmarked-generic-cycle": ("fn loop_back<t>(x:t)->t { loop_back(x) }\n"
                               "pub fn main()->U32 { loop_back(42u32) }", "loop_back"),
    "tuple-arity": ("pub fn invalid()->U32 { let (a,b,c) = (1u32,2u32); a }\n", None),
    "tuple-member-type": ("fn invalid()->(U32,Bool) { (123,456) }\npub fn one()->U32 { 1 }\n", None),
    "unknown-shape": ("fn missing()->Unknown { 0 }\npub fn one()->U32 { 1 }\n", "Unknown"),
    "unknown-parameter-type": ("fn missing(a:Unknown)->U32 { 0 }\npub fn one()->U32 { 1 }\n", "Unknown"),
    "duplicate-variant": ("enum Event { Ready; Ready(U32); }\npub fn one()->U32 { 1 }\n", None),
    "unknown-variant": ("enum Event { Ready; }\nfn invalid()->Event { Event::Missing }\n", "Missing"),
    "wrong-variant-payload": ("enum Event { At(U32,U64); }\nfn invalid()->Event { Event::At(1) }\n", None),
    "byte-overflow": ("pub fn invalid()->U8 { 256 }\n", "256"),
    "branch-type": ("pub fn invalid(flag:Bool)->U32 { if flag { 3 } else { false } }\n", None),
    "rejected-condition": ("pub fn invalid(x:U32)->U32 { if x { return 1; } 2 }\n", None),
    "unmarked-cycle": ("fn turn()->U32 { turn() }\npub fn value()->U32 { turn() }\n", None),
    "recursive-alias": ("type A = B; type B = A; pub fn main()->U32 { 0 }\n", None),
    "wrong-array-item": ("pub fn main()->U32 { let x:Array<U32> = [true]; x.len }\n", None),
    "invalid-reference": ("pub fn main()->U32 { let x=1u32; ref_get(&x) }\n", None),
    "array-write-in-value": ("pub fn main()->U32 { let xs:Array<U32> = [1]; let x=(xs[0] = 2); 0 }\n", None),
    "invalid-escape": (r'pub fn main()->U32 { "\x00\q".len }' + "\n", None),
    "escaped-final-quote": ('pub fn main()->U32 { "\\"\n', None),
    "fixed-byte-width": ('pub fn main()->U32 { let bytes:[U8;2] = b"ABC"; bytes.len }\n', None),
    "fixed-byte-element": ('pub fn main()->U32 { let bytes:[U8;2] = [1,256]; bytes.len }\n', None),
    "fixed-byte-suffix": ('pub fn main()->U32 { let bytes:[U8;1] = [1u8u8]; bytes.len }\n', None),
    "fixed-byte-separator": ('pub fn main()->U32 { let bytes:[U8;2] = [1 2]; bytes.len }\n', None),
    "fixed-byte-underscore": ('pub fn main()->U32 { let bytes:[U8;1] = [1__2]; bytes.len }\n', None),
    "string-comparison": ('pub fn main()->Bool { "A" == "B" }\n', None),
    "immutable-assignment": ("pub fn main()->U32 { let x=1u32; x=2; x }\n", None),
    "assignment-type": ("pub fn main()->U32 { var x=1u32; x=true; x }\n", None),
    "break-outside-loop": ("pub fn main()->U32 { break; }\n", "break"),
    "nonexhaustive-match": ("pub fn main(x:U32)->U32 { match x { 42 => 1 } }\n", None),
    "duplicate-match-pattern": ("pub fn main(x:U32)->U32 { match x { 1, 1 => 2; _ => 3 } }\n", None),
    "guarded-match-coverage": ("pub fn bad(flag:Bool)->U32 { match flag { true if true => 1; false => 0 } }\n", None),
    "non-bool-guard": ("pub fn bad(x:U32)->U32 { match x { _ if 1u32 => 1; _ => 0 } }\n", None),
    "guard-outer-assignment": ("pub fn bad(flag:Bool)->U32 { var x=0u32; match flag { "
                               "_ if if flag { x=1; true } else { false } => 1; _ => 0 } }\n", None),
    "alternative-binding-name": ("enum E { Left(U32); Right(U32) }\n"
                                 "fn bad(e:E)->U32 { match e { Left(x), Right(y) => 0 } }\n", "Right(y)"),
    "alternative-binding-type": ("enum E { Left(U32); Right(U64) }\n"
                                 "fn bad(e:E)->U32 { match e { Left(x), Right(x) => 0 } }\n", "Right(x)"),
    "if-pattern-binding-scope": ("pub fn bad(input:U32)->U32 { if input is x { x } else { x } }\n", None),
    "is-binding-scope": ("pub fn bad(input:U32)->U32 { let yes = input is x; x }\n", "x }"),
    "mixed-float-widths": ("pub fn bad(a:F32,b:F64)->F64 { a + b }\n", None),
    "float-remainder": ("pub fn bad(a:F32,b:F32)->F32 { a % b }\n", None),
    "float-exponent": ("pub fn bad()->F64 { 1.5e+ }\n", None),
    "float-separator": ("pub fn bad()->F64 { 1.5e+_2 }\n", None),
    "simd-lane-range": ("pub fn bad(a:U32x4)->U32 { simd_extract(a, 4) }\n", "4) }"),
    "simd-lane-type": ("pub fn bad(a:F64x2)->F64 { simd_extract(simd_replace(a, 0, 1u64), 1) }\n", None),
    "simd-half-profile": ("pub fn bad(a:F32)->F16x8 { simd_splat(a) }\n", "simd_splat"),
    "simd-scalar-view": ("pub fn bad(a:U64)->V128 { reinterpret::<V128>(a) }\n", None),
}


def fixture_profile(name, target):
    return f"-Dtarget={target}-fp16" if name == "simd-fp16" else f"-Dtarget={target}"


def recursion_source(count, back_edge=None, marked=None, *, dead=False, guard=False, dead_guard=False):
    bodies = []
    for index in range(count):
        prefix = "recursive " if index == marked else ""
        target = index + 1 if index + 1 < count else back_edge
        if target is None:
            body = "n"
        elif dead_guard and index == count - 1:
            body = f"guard true return n; guard n == 0u32 return step_{target}(n); n"
        elif dead and index == count - 1:
            body = f"if false {{ step_{target}(n - 1u32) }} else {{ n }}"
        elif guard and index == 0:
            body = f"guard n == 0u32 return n; step_{target}(n - 1u32)"
        else:
            body = f"if n == 0u32 {{ n }} else {{ step_{target}(n - 1u32) }}"
        bodies.append(f"{prefix}fn step_{index}(n: U32) -> U32 {{ {body} }}")
    entry = "42u32" if dead or dead_guard else "step_0(2u32)"
    return "\n".join(bodies) + f"\npub fn main() -> U32 {{ {entry} }}\n"


def check_recursion_cycles(oracle, compiler, launcher, directory):
    cases = (
        ("deep-acyclic", recursion_source(96), True),
        ("eager-cycle", recursion_source(31, 0), False),
        ("at-eager-limit", recursion_source(32, 0), False),
        ("past-eager-limit", recursion_source(33, 0), False),
        ("late-two-cycle", recursion_source(33, 31), False),
        ("dead-unused-cycle", recursion_source(41, 0, dead=True), False),
        ("dead-guard-cycle", recursion_source(41, 0, dead_guard=True), False),
        ("guarded-cycle", recursion_source(33, 0, guard=True), False),
        ("freestanding-cycle", "freestanding;\n" +
         recursion_source(33, 0).replace("pub fn main", "export fn main"), False),
        ("marked-cycle", recursion_source(96, 0, marked=47), True),
        ("marked-guarded-cycle", recursion_source(33, 0, marked=0, guard=True), True),
    )
    for name, source, accepted in cases:
        path = directory / f"recursion-{name}.dew"
        path.write_text(source, encoding="utf-8")
        expected = 0 if accepted else 1
        if oracle:
            run = subprocess.run((oracle, "--check", path), capture_output=True, timeout=60)
            if run.returncode != expected or (
                not accepted and b"recursive call cycle requires a recursive fn" not in run.stdout
            ):
                raise RuntimeError(f"{path.name}: bootstrap status {run.returncode}, {run.stdout!r}, {run.stderr!r}")
        if compiler:
            for options in ((), ("--dump-ir", "--no-optimize", "-Dtarget=wasm32-unknown")):
                with path.open("rb") as input_stream:
                    run = subprocess.run((*launcher, compiler, *options), stdin=input_stream,
                                         capture_output=True, timeout=60)
                valid_artifact = bool(run.stdout) if accepted else not run.stdout
                valid_diagnostic = not run.stderr if accepted else b"must be declared with `recursive fn`" in run.stderr
                if run.returncode != expected or not valid_artifact or not valid_diagnostic:
                    raise RuntimeError(f"{path.name} {options}: self-host status {run.returncode}, {run.stderr!r}")


def check_source_files(directory, compile_files, targets):
    library = directory / "lib"
    library.mkdir(parents=True)
    entry = directory / "entry point.dew"
    empty = directory / "empty.dew"
    part = library / "part.dew"
    data = directory / "donnée.dew"
    main = "pub fn main()->U32 { answer() }\n"
    answer = "fn answer()->U32 { base() + 2 }"
    base = "fn base()->U32 { 40 }// end of file"
    entry.write_text(main, encoding="utf-8")
    empty.touch()
    # Split the second declaration's name across a source window boundary.
    padding = "//" + "x" * 32759 + "\n"
    part.write_text(padding + answer, encoding="utf-8")
    data.write_text(base, encoding="utf-8")
    flattened = directory / "flattened.dew"
    flattened.write_text(main + answer + "\n" + base, encoding="utf-8")
    for target in targets:
        status, expected, diagnostic = compile_files((flattened,), target)
        observed = compile_files((entry, empty, part, data), target)
        if status or diagnostic or not expected or observed != (0, expected, b""):
            raise RuntimeError(f"{target}: multiple sources diverged, status {observed[0]}, {observed[2]!r}")

    incomplete = directory / "incomplete.dew"
    tail = directory / "tail.dew"
    duplicate = directory / "duplicate.dew"
    incomplete.write_text("fn unfinished()->U32 {", encoding="utf-8")
    tail.write_text("42 }", encoding="utf-8")
    duplicate.write_text(base, encoding="utf-8")
    failures = (
        ((entry, directory / "absent.dew"), 2, b"could not open seekable source", b"absent.dew"),
        ((incomplete, tail), 1, b"unclosed '{'", b"incomplete.dew"),
        ((entry, part, data, duplicate), 1, b"duplicate declaration `base`", b"duplicate.dew"),
    )
    for sources, expected_status, message, location in failures:
        status, artifact, diagnostic = compile_files(sources, "wasm32-wasi")
        location_ok = (
            diagnostic.endswith(location + b"\n")
            if expected_status == 2
            else bool(re.search(rb"--> [^\n]*" + re.escape(location) + rb":\d+:\d+\n", diagnostic))
            and b"^\n" in diagnostic
        )
        if status != expected_status or artifact or message not in diagnostic or not location_ok:
            raise RuntimeError(f"{location!r}: expected source diagnostic, status {status}, {diagnostic!r}")


def prepare_floats(directory):
    random = Random(5041)
    with (directory / "float-literals.dew").open("w", newline="\n") as out:
        for ty in ("F32", "F64"):
            cases = ["1.000000059604644775390625", "1.00000005960464477539062500000001",
                     "1.00000005960464477539062499999999", "0", "-0.0", "5e-324", "2e-324", "3e-324",
                     "1e400", "-1e400", "3.40282356779733661637539395458142568448e38",
                     "1.7976931348623157e308", "1.7976931348623159e308", "1_234.56_78e+0_2",
                     "1.000000059604644775390625" + "0" * 800 + "1"]
            for _ in range(340):
                digits = "".join(str(random.randint(0, 9)) for _ in range(random.randint(1, 32)))
                point = random.randint(1, len(digits))
                sign = "-" if random.random() < 0.5 else ""
                cases.append(f"{sign}{digits[:point]}.{digits[point:] or '0'}e{random.randint(-365,345)}")
            for index, literal in enumerate(cases):
                out.write(f"pub fn literal_{ty}_{index}()->{ty} {{ {literal} }}\n")

    random = Random(2891)
    with (directory / "float-folding.dew").open("w", newline="\n") as out:
        for ty, low, high in (("f32", -52, 42), ("f64", -328, 309)):
            for index in range(320):
                a = f"{random.randint(0,9)}.{random.randint(0,10**19):019d}e{random.randint(low,high)}{ty}"
                b = f"{random.randint(0,9)}.{random.randint(0,10**19):019d}e{random.randint(low,high)}{ty}"
                operator = random.choice("+-*/")
                a = "-" + a if random.random() < 0.45 else a
                b = "-" + b if random.random() < 0.45 else b
                out.write(f"pub fn fold_{ty}_{index}()->{ty.upper()} {{ {a} {operator} {b} }}\n")

    (directory / "float-scalars.dew").write_text('''pub fn half()->F64 { 1.5 * 2.5 + 4.0 }
pub fn power()->F32 { 6.1e1f32 }
pub fn subnormal()->F64 { 5e-324 }
pub fn signed_zero()->F32 { -0.0 }
pub fn mixed(x:F32,y:F64,k:U32)->F64 { if k != 0 && x < 1.5 { y + 10 } else { -y } }
pub fn arithmetic(a:F64,b:F64)->F64 { ((a+2.5)*b) / (a-b) }
''')


def fold_oracle_local_pairs(path):
    # The Goose oracle emits separate local.set and local.get instructions.
    # Round-trip the original first so the reference changes only by the fold.
    text = subprocess.check_output(("wasm-tools", "print", path))
    folded = re.sub(rb"(?m)^([ \t]*)local\.set (\d+)\n\1local\.get \2\b", rb"\1local.tee \2", text)
    if folded == text:
        return
    if subprocess.check_output(("wasm-tools", "parse", "-"), input=text) != path.read_bytes():
        raise RuntimeError(f"{path.name}: Wasm tools did not preserve the Goose oracle artifact")
    path.write_bytes(subprocess.check_output(("wasm-tools", "parse", "-"), input=folded))


def prepare(oracle, directory):
    directory.mkdir(parents=True, exist_ok=True)
    prepare_floats(directory)
    large_source = directory / "large-source.dew"
    with large_source.open("wb") as stream:
        # Cross cache windows with each comment. The input never resides in RAM
        # as a single buffer in either the compiler or this test.
        line = b"//" + b"x" * 65535 + b"\r\n"
        for _ in range(512):
            stream.write(line)
        stream.write(b"pub fn main()->U32 { 42 }\n")
    large_module = directory / "large-module.dew"
    with large_module.open("w", newline="\n") as stream:
        for index in range(4096):
            stream.write(f"pub fn symbol_{index}(ignored:U32)->U32 {{ {index} + 98304u32 }}\n")
    (directory / "forward-calls.dew").write_text(
        "pub fn deep()->U32 { " + "(" * 20 + "chain_0()" + ")" * 20 + " }\n"
        "pub fn main()->U32 { double() + other() + 1 }\n"
        "fn unused()->U32 { 999 }\n"
        "fn double()->U32 { base() * 2 }\n"
        "pub fn exported(x:U32)->U32 { 127 }\n"
        "fn other()->U32 { base() + 2 }\n"
        "fn base()->U32 { chain_0() }\n"
        + "".join(f"fn chain_{i}()->U32 {{ chain_{i+1}() }}\n" for i in range(18))
        + "fn chain_18()->U32 { 13 }\n"
    )
    (directory / "deep-forward.dew").write_text(
        "pub fn main()->U32 { chain_0() }\n"
        + "".join(f"fn chain_{i}()->U32 {{ chain_{i+1}() }}\n" for i in range(40))
        + "fn chain_40()->U32 { 42 }\n"
    )
    nested_type = "U32"
    for _ in range(65):
        nested_type = f"Box<{nested_type}>"
    nested_if = "1u32"
    for index in range(65):
        nested_if = f"if x == {index}u32 {{ {index}u32 }} else {{ {nested_if} }}"
    (directory / "deep-types.dew").write_text(
        "struct Box<t> { value:t }\n"
        + "".join(f"struct S{i} {{ value:S{i+1} }}\n" for i in range(32))
        + "struct S32 { value:U32 }\n"
        + f"fn typed(value:{nested_type})->U32 {{ 7 }}\n"
        + "fn laid_out(value:S0)->U32 { 11 }\n"
        + f"fn deep(x:U32)->U32 {{ {nested_if} }}\n"
        + "pub fn main()->U32 { deep(0u32) }\n"
    )
    (directory / "long-expression.dew").write_text(
        "pub fn main()->U32 { " + " + ".join(f"{n}u32" for n in range(4096)) + " }\n"
    )
    (directory / "parameters.dew").write_text(
        "pub fn direct(a:U32)->U32 { a }\n"
        "pub fn three(a:U32,b:U32,c:U32)->U32 { c+(a*b) }\n"
        "pub fn two(a:U32,b:U32)->U32 { b-a }\n"
        "pub fn six(a:U32,b:U32,c:U32,d:U32,e:U32,f:U32)->U32 { (a+b) + ((c+d)*(e+f)) }\n"
        "pub fn composed(a:U32)->U32 { (a+2) * ((a+3) + (a+4)) }\n"
        "pub fn shared(a:U32)->U32 { (a+5) * (5u32+a) }\n"
        "pub fn duplicate(a:U32)->U32 { (a+5) - (5u32+a) }\n"
        "pub fn divide(a:U32)->U32 { a / 8 }\n"
        "pub fn remainder(a:U32)->U32 { a % 32 }\n"
        "pub fn with_lets(a:U32)->U32 { let b = a+2; let c = b*b; c+b }\n"
    )
    (directory / "foreign-calls.dew").write_text(
        "extern fn load_byte(index:U32)->U32;\n"
        "extern fn combine(a:U32,b:U32,c:U32)->U32;\n"
        "extern fn unused(a:U32)->U32;\n"
        "extern fn rebound(a:U32)->U32 = \"services-é\".\"math\\x2eincrement\";\n"
        "fn load_private()->U32 { load_byte(3) }\n"
        "pub fn use_rebound(a:U32)->U32 { rebound(a) }\n"
        "pub fn effect(a:U32)->U32 { combine(load_private(), a+2, load_byte(a)) + load_private() }\n"
        "fn known()->U32 { let ignored = load_byte(19); 41 }\n"
        "pub fn use_known()->U32 { known()+1 }\n"
        + "".join(
            f"extern fn host_{i}(x:U32)->U32; pub fn use_{i}(x:U32)->U32 {{ host_{i}(x) }}\n"
            for i in range(140)
        )
    )
    (directory / "typed-scalars.dew").write_text(
        "pub fn truth()->Bool { true }\n"
        "pub fn negate(a:Bool)->Bool { !a }\n"
        "pub fn test_bool(a:Bool,b:Bool)->Bool { a != b }\n"
        "pub fn test_u(a:U64,b:U64)->Bool { a >= b }\n"
        "pub fn test_s(a:I64,b:I64)->Bool { a < b }\n"
        "pub fn signed32(a:I32)->I32 { (-a + -19) >> 1 }\n"
        "pub fn signed64(a:I64)->I64 { (a * -3) / 7 }\n"
        "pub fn wrap64()->U64 { 18446744073709551615u64 + 7 }\n"
        "pub fn big64()->U64 { 17000000000000000000u64 }\n"
        "pub fn min64()->I64 { -9223372036854775808i64 }\n"
        "pub fn const_s()->I64 { -19i64 % 7 }\n"
        "extern fn wide(a:U64,b:Bool)->I64;\n"
        "extern fn small(a:I64,b:U32)->I32;\n"
        "extern fn flag(x:I32,z:U64)->Bool;\n"
        "pub fn shared(a:U64,b:U32)->Bool {\n"
        "    let x = wide(a+5,true); let y = small(x,b); let z = wide(a,false);\n"
        "    flag(y,a) == (x <= z)\n"
        "}\n"
        "fn wide_const()->U64 { 18446744073709551615u64 }\n"
        "pub fn from_call()->U64 { wide_const() / 2 }\n"
        "pub fn ignored(a:U32)->U64 { let x = small(3,a+2); let y = small(3,2u32+a); 42 }\n"
    )
    with (directory / "typed-signatures.dew").open("w", newline="\n") as stream:
        # Generate enough Wasm types for type indices to cross the ULEB boundary.
        for arity in range(7):
            for mask in range(1 << arity):
                types = ["U64" if mask & (1 << i) else "U32" for i in range(arity)]
                args = ",".join(f"a{i}:{ty}" for i, ty in enumerate(types))
                for result in ("U32", "U64"):
                    stream.write(f"pub fn sig_{arity}_{mask}_{result}({args})->{result} {{ 0 }}\n")
    (directory / "local-records.dew").write_text(
        "struct Pair { x:U64; y:Bool; }\n"
        "pub fn field(a:U64)->U64 { let p = Pair::{ x:a; y:true }; p.x }\n"
        "pub fn folded()->Bool { let p = Pair::{ y:false; x:3u64 }; p.y }\n"
        "struct Empty {}\n"
        "pub fn no_fields()->U32 { let e = Empty::{}; 42 }\n"
        "struct Plain { x:U32; y:I32; }\n"
        "pub fn arithmetic(a:U32)->U32 { let p = Plain::{ x:a+1; y:4 }; p.x+5 }\n"
        "extern fn pick(a:U32,b:I32)->Bool;\n"
        "pub fn pass_fields(a:U32)->Bool { let p = Plain::{ x:a; y:-4 }; pick(p.x,p.y) }\n"
    )
    (directory / "tuple-results.dew").write_text(
        "pub fn choose(n:U64,k:U32)->(U64,Bool) { (n,k != 0) }\n"
        "pub fn call_choose(n:U64,k:U32)->Bool { let (value, flag) = choose(n,k); flag != (value == n) }\n"
        "fn constant()->(U32,Bool) { ((1,true,)) }\n"
        "pub fn through()->U32 { let (i,_) = constant(); i+3 }\n"
        "fn pack(a:U32,b:I64,c:Bool,d:I32)->(U32,I64,Bool,I32) { return (a,b,c,d); }\n"
        "fn relay(a:U32,b:I64,c:Bool,d:I32)->(U32,I64,Bool,I32) { pack(a,b,c,d) }\n"
        "pub fn fourth(a:U32,b:I64,c:Bool,d:I32)->I32 { let (_,_,_,t,) = relay(a,b,c,d); t }\n"
        "pub fn local(a:U32)->U32 { let (x,_ignored):(U32,Bool) = (a+1,true); x }\n"
    )
    (directory / "aggregate-results.dew").write_text(
        "fn assemble(x:U64,f:Bool)->Data { Data::{ on:f; payload:x; } }\n"
        "fn relay(x:U64,f:Bool)->Data { let pair = assemble(x,f); pair }\n"
        "pub fn via_call(x:U64,f:Bool)->U64 { let value:Data = relay(x,f); value.payload }\n"
        "pub fn flag(x:U64,f:Bool)->Bool { assemble(x,f).on }\n"
        "struct Data { payload:U64; on:Bool }\n"
        "struct Empty {}\n"
        "fn empty()->Empty { Empty::{} }\n"
        "pub fn use_empty()->U32 { let value = empty(); 17 }\n"
        "extern fn fetch(a:U32)->U64;\n"
        "pub fn constructor_effect(x:U32)->U64 { let value = Data::{ on:false; payload:fetch(x) }; value.payload }\n"
        "pub fn first_read_after_call(x:U64,y:U32)->U64 {\n"
        "    let value = Data::{ payload:x; on:false }; let ignored = fetch(y); value.payload\n"
        "}\n"
    )
    (directory / "unreachable-aggregate.dew").write_text(
        "pub fn unused()->(U32,Bool) { (2,false) }\n"
    )
    (directory / "enum-constructors.dew").write_text(
        "enum Diagnostic { Good; At(U32); Span { start:U32; width:U64; }; Pair(U64,Bool,); }\n"
        "fn good()->Diagnostic { Diagnostic::Good }\n"
        "fn at(p:U32)->Diagnostic { Diagnostic::At(p,) }\n"
        "fn span(p:U32,w:U64)->Diagnostic { Span::{ width:w; start:p } }\n"
        "fn pair(x:U64,b:Bool)->Diagnostic { Diagnostic::Pair(x,b) }\n"
        "pub fn active(p:U32,w:U64,b:Bool)->U32 {\n"
        "    let a = good(); let c = at(p); let d = span(p,w); let e = pair(w,b); 0\n"
        "}\n"
        "pub fn folded()->U32 { let local = Diagnostic::At(19); 42 }\n"
    )
    (directory / "byte-abi.dew").write_text(
        "extern fn load_byte(n:U32)->U8;\n"
        "extern fn consume(n:U8)->U32;\n"
        "pub fn compare(x:U8,y:U8)->Bool { x < y }\n"
        "pub fn shift(x:U8,k:U8)->U8 { x << k }\n"
        "pub fn right(x:U8,k:U8)->U8 { x >> k }\n"
        "pub fn add(x:U8,y:U8)->U8 { x+y }\n"
        "pub fn rem(x:U8)->U8 { x%8 }\n"
        "pub fn div(x:U8)->U8 { x/8 }\n"
        "pub fn constant()->U8 { 254u8+5 }\n"
        "pub fn direct(x:U8)->U8 { x >> 2 }\n"
        "pub fn large(x:U8)->U8 { x << 9 }\n"
        "pub fn neg(x:U8)->U8 { -x }\n"
        "pub fn negative()->U8 { -1u8 }\n"
        "pub fn chain(n:U32)->U32 { consume(load_byte(n)) }\n"
        "pub fn id(x:U8)->U8 { x }\n"
        "pub fn ignore(n:U8)->U32 { 0 }\n"
    )
    (directory / "compacted-byte-shift.dew").write_text(
        "export fn shift(x:U8) -> U8 {\n"
        "    var i0 = 0u32; while i0 < 5u32 { i0 = i0 + 1; }\n"
        "    var i1 = 0u32; while i1 < 5u32 { i1 = i1 + 1; }\n"
        "    var i2 = 0u32; while i2 < 5u32 { i2 = i2 + 1; }\n"
        "    var i3 = 0u32; while i3 < 5u32 { i3 = i3 + 1; }\n"
        "    x / 8u8\n"
        "}\n"
    )
    (directory / "aggregate-parameters.dew").write_text(
        "fn read_data(data:Data)->U64 { data.payload }\n"
        "fn both(a:Data,b:Data)->Data { b }\n"
        "fn build(x:U64,f:Bool)->Data { Data::{ on:f; payload:x } }\n"
        "pub fn chain(a:U64,b:Bool)->U64 { read_data(both(Data::{ on:b; payload:a },build(a,b))) }\n"
        "struct Data { payload:U64; on:Bool }\n"
        "fn choose(pair:(U64,Bool))->U64 { let (x,_) = pair; x }\n"
        "pub fn product(a:U64,b:Bool)->U64 { choose((a,b)) }\n"
        "enum Status { Ok; Fail(U32) }\n"
        "fn carry(a:Status)->Status { a }\n"
        "pub fn tagged(code:U32)->U32 { let status = carry(Status::Fail(code)); 0 }\n"
    )
    (directory / "conditional-flow.dew").write_text(
        "extern fn load_byte(x:U32)->U32;\n"
        "pub fn choose(p:Bool,a:U32,b:U32)->U32 { if p { a+1 } else { b+2 } }\n"
        "pub fn wide(p:Bool,a:U64,b:U64)->U64 { let d = if p { a+1 } else { b*2 }; d+5 }\n"
        "pub fn early_check(p:Bool,a:U32)->U32 { if p { return a*2; } a+6 }\n"
        "pub fn guard_constant(a:U32,b:U32,c:U32)->U32 { if a != b { return a ^ c; } 22 }\n"
        "pub fn chained(p:Bool,q:Bool,x:U32)->U32 { if p { return x+1; } else if q { return x+2; } x+3 }\n"
        "pub fn fixed(a:U32)->U32 { if true { a } else { a+2 } }\n"
        "pub fn both(p:Bool,a:U32)->U32 { if p { return a+4; } else { return a+7; } }\n"
        "pub fn identical(p:Bool,a:U32)->U32 { if p { a } else { a } }\n"
        "pub fn simple(p:Bool,a:U32)->U32 { if p { 4 } else { a } }\n"
        "pub fn side(p:Bool,x:U32)->U32 { if p { let k = load_byte(x); }; 42 }\n"
        "pub fn cross_block(a:U32,b:U32)->U32 { let v = a+1; if v > b { v+9 } else { v-9 } }\n"
    )
    (directory / "short-circuit.dew").write_text(
        "extern fn read_flag(v:U32)->Bool;\n"
        "pub fn and_gate(p:Bool,n:U32)->Bool { p && read_flag(n) }\n"
        "pub fn or_gate(p:Bool,n:U32)->Bool { p || read_flag(n) }\n"
        "pub fn pure(p:Bool,a:Bool,b:Bool)->Bool { p && a || b }\n"
        "pub fn dead(n:U32)->Bool { false && read_flag(n) }\n"
        "pub fn early(p:Bool,n:U32)->U32 { if p && read_flag(n) { return n+1; } n }\n"
        "pub fn only(n:U32)->U32 { if true { return n+1; } let gone = read_flag(n); n+2 }\n"
        "pub fn duplicate_constant(p:Bool)->Bool { let unused = false; p || false }\n"
    )
    (directory / "pruned-host-call.dew").write_text(
        "extern fn read_flag(v:U32)->Bool;\n"
        "pub fn dead(n:U32)->Bool { false && read_flag(n) }\n"
    )
    (directory / "recursive-flow.dew").write_text(
        "recursive fn sum(n:U32)->U32 { if n==0 { return 0; } n+sum(n-1) }\n"
        "recursive fn ping(n:U32)->Bool { if n==0 { return true; } pong(n-1) }\n"
        "recursive fn pong(n:U32)->Bool { if n==0 { return false; } ping(n-1) }\n"
        "pub fn recursion(n:U32)->U32 { sum(n) }\n"
        "pub fn parity(n:U32)->Bool { ping(n) }\n"
        "pub fn constant()->U32 { 19 }\n"
    )
    (directory / "deep-control.dew").write_text(
        "pub fn deep(x:U32)->U32 {\n"
        + "".join(f"if x == {i} {{ return {2*i}; }}\n" for i in range(140))
        + "0\n}\n"
    )
    (directory / "array-views.dew").write_text(
        "type A = Ref<Array<U32>>; type Count = Word; type Word = U32;\n"
        "fn touch(xs:A,i:U32,v:U32)->U32 { let old = xs[i]; xs[i] = v; xs.push(old) }\n"
        "fn fresh(x:U64,y:U64)->Array<U64> { [x,y] }\n"
        "fn through(xs:Array<U64>,v:U64)->Array<U64> { xs.push(v); xs }\n"
        "fn adjust(first:Ref<U64>,x:U64)->U64 { ref_set(first,x) }\n"
        "fn word_at(xs:Ref<Array<U64>>,idx:U32)->Ref<U64> { &xs[idx] }\n"
        "pub fn basic(x:U32,y:U32,idx:U32)->Count {\n"
        "  let xs:Array<Count> = [x,y]; let view = &xs; let first = &xs[0];\n"
        "  let n = touch(view,idx,x); ref_set(first,y); xs[0]+n+xs.length\n"
        "}\n"
        "pub fn wide(x:U64,y:U64,idx:U32)->U64 {\n"
        "  let xs = fresh(x,y); let ys = through(xs,y); ys[0] = x;\n"
        "  let v = &ys; let p = word_at(v,idx); let before = ref_get(p); adjust(p,x);\n"
        "  v.push(x); let count = ys.length; let count2 = v.len; v[count-1] = before;\n"
        "  ys[count2-1]+ref_get(p)\n"
        "}\n"
        "pub fn ref_array(x:U32,y:U32)->U32 {\n"
        "  let backing:Array<U32> = [x,y]; let first = &backing[0]; let second = &backing[1];\n"
        "  let pointers:Array<Ref<U32>> = []; pointers.push(first); let view = &pointers;\n"
        "  view.push(second); view[1] = pointers[0];\n"
        "  ref_set(view[0],y)+ref_get(pointers[1])+view.length\n"
        "}\n"
    )
    (directory / "array-growth.dew").write_text(
        "pub fn grow(x:U32)->U32 {\nlet words:Array<U32> = [x];\nlet first = &words[0];\n"
        + "".join(f"words.push({i});\n" for i in range(4096))
        + "ref_set(first,x+3);\nwords.length+words[0]+words[4096]\n}\n"
    )
    (directory / "word-intrinsics.dew").write_text(
        "pub fn low(x:U64)->U32 { u32_low(x) }\n"
        "pub fn high(x:U64)->U32 { u32_high(x) }\n"
        "pub fn pack(a:U32,b:U32)->U64 { u32_pair(a,b) }\n"
        "pub fn widen(a:U32)->U64 { u32_pair(a,0) }\n"
        "pub fn zero_low(a:U32)->Bool { 0u32 == a }\n"
        "pub fn zero_wide(a:U64)->Bool { a == 0u64 }\n"
        "pub fn mix(a:U64)->U64 { (a << 13) ^ (a >> 7) }\n"
        "pub fn fixed()->U64 { u32_pair(4294967295,2147483648) }\n"
        "pub fn raw()->U32 { u32_high(18446744069414584320u64) }\n"
    )
    (directory / "string-calls.dew").write_text(r'''fn measure(text:String)->U32 { text.len }
fn fetch(text:String,pos:U32)->U8 { text[pos] }
fn make(p:Bool)->String { if p { "hello" } else { "world" } }
pub fn constant()->U8 { "x\n".len; "hello"[1] }
pub fn len_of(p:Bool)->U32 { measure(make(p)) }
pub fn byte_at(p:Bool,pos:U32)->U8 { fetch(make(p),pos) }
pub fn nullish(p:Bool)->Bool { let text = if p { "hello" } else { null }; text == null }
pub fn arr()->U8 { let x:[U8;3] = b"A\x00B"; x[2] }
''')
    (directory / "byte-guards.dew").write_text(r'''type Three = [U8;3];
pub fn list()->U8 { let words:Three = [255u8,1,0,]; words[0] }
pub fn empty()->U32 { "".len }
pub fn escapes()->U32 { "\\\"\n\r\t\0\x7f".len }
pub fn read_fixed(pos:U32)->U8 { let x:Three = b"A\x00B"; x[pos] }
pub fn read_string(pos:I32)->U8 { "carriage\r"[pos] }
pub fn nil_len()->U32 { let s:String = null; s.len }
pub fn oob()->U8 { "x"[1] }
pub fn both_len(p:Bool)->U32 { let s = if p { "hello" } else { null }; s.len+s.len }
''')
    with (directory / "large-literals.dew").open("wb") as stream:
        stream.write(b'pub fn head(i:U32)->U8 { "')
        chunk = b"x" * 65536
        for _ in range(16):
            stream.write(chunk)
        stream.write(b'"[i] }\npub fn tail(i:U32)->U8 { b"A\\x00B"[i] }\n')
    with (directory / "indexed-quoted.dew").open("wb") as stream:
        header = b'pub fn get(i:U32)->U8 { let data = "'
        prefix = 65535 - len(header)
        stream.write(header + b"A" * prefix)
        # Place the first escape across a source window boundary and vary its
        # distance from checkpoints. The final escapes leave a short batch.
        for page in range(32):
            stream.write(b"\\x40" + b"B" * (255 - page) + b"\\n" + b"C" * (256 + page))
        stream.write(b'\\x00\\\\";\nlet check = ')
        offsets = [0, prefix - 1, prefix, prefix + 255, prefix + 256, prefix + 257,
                   prefix + 31 * 513, prefix + 32 * 513, prefix + 32 * 513 + 1]
        stream.write(b" ^ ".join(f"data[{offset}]".encode() for offset in offsets))
        stream.write(b";\nif i == 0 { check } else { data[i] }\n}\n")
    with (directory / "indexed-listed.dew").open("w", newline="\n") as stream:
        stream.write("pub fn get(i:U32)->U8 { let data:[U8;32769] = [\n")
        for index in range(32768):
            value = (index + index // 256) & 255
            stream.write(f"{value}u8, " if index % 4 == 0 else f"{value}, ")
            if index % 32 == 31:
                stream.write("// line ending and trivia\n")
        stream.write("2_5_5u8\n];\nlet check = ")
        stream.write(" ^ ".join(f"data[{offset}]" for offset in (0, 254, 255, 256, 257, 16383, 16384, 32768)))
        stream.write("; if i == 0 { check } else { data[i] } }\n")
    (directory / "mutable-loops.dew").write_text('''pub fn count_up(n:U32)->U32 {
    var i = 0u32;
    while i < n { i = i+1; }
    i
}
pub fn add_up(n:U32,x:U64)->U64 {
    var i = 0u32;
    let mut sum = x;
    while i < n { sum = sum+3; i = i+1; }
    sum
}
pub fn stop_early(n:U32)->U32 {
    var i = 0u32;
    while i < n {
        i = i+1;
        if i == 2 { continue; }
        if i == 5 { break; }
        if i == 6 { return 99; }
    }
    i
}
pub fn bump(p:Bool,x:U32)->U32 {
    var v = x;
    if p { v = v+2; }
    v
}
pub fn swaps(n:U32,a:U32,b:U32)->U32 {
    let mut left = a;
    var right = b;
    var i=0u32;
    while i<n { let saved=left; left=right; right=saved; i=i+1; }
    left
}
''')
    (directory / "private-argument-facts.dew").write_text('''\
fn safe_divide(value:U32, divisor:U32)->U32 {
    if divisor != 0u32 { value / divisor } else { 0u32 }
}
fn forward(divisor:U32, value:U32)->U32 { safe_divide(value, divisor) }
fn dispatch(value:U32, divisor:U32)->U32 { forward(divisor, value) }
pub fn main()->U32 { dispatch(84u32, 2u32) }
''')
    (directory / "numeric-checks.dew").write_text('''pub fn uquot(a:U64,b:U64)->U64 { a / b }
pub fn squot(a:I64,b:I64)->I64 { a / b }
pub fn squot32(a:I32,b:I32)->I32 { a / b }
pub fn srem(a:I64,b:I64)->I64 { a % b }
pub fn sneg(a:I32)->I32 { a / -1 }
pub fn fixed_right(a:I64)->I64 { a / 117 }
pub fn ignored(a:U32,b:U32)->U32 { let discarded=a/b; 9 }
pub fn assertion(p:Bool)->U32 { assert(p); 17 }
pub fn asserted(p:Bool)->U32 { assert(p) }
pub fn zero()->U32 { 3u32/0u32 }
pub fn minimum()->I64 { -9223372036854775808i64 / -1 }
''')
    for name, (source, _) in REJECTED.items():
        (directory / (name + ".dew")).write_bytes(source.encode())
    free_dot_src = directory / "free-function-dot-call.dew"
    free_dot_src.write_text("""\
fn biased(x: U32, y: U32) -> U32 { x + y }
pub fn main() -> U32 { let value = 40u32; value.biased(2u32) }
""")
    free_pos_src = directory / "free-function-pos-call.dew"
    free_pos_src.write_text("""\
fn biased(x: U32, y: U32) -> U32 { x + y }
pub fn main() -> U32 { let value = 40u32; biased(value, 2u32) }
""")
    subprocess.run((oracle, "-Dtarget=wasm32-wasi", free_dot_src, directory / "free-function-dot-call.wasm"),
                   cwd=ROOT, check=True)
    subprocess.run((oracle, "-Dtarget=wasm32-wasi", free_pos_src, directory / "free-function-pos-call.wasm"),
                   cwd=ROOT, check=True)
    if (directory / "free-function-dot-call.wasm").read_bytes() != (directory / "free-function-pos-call.wasm").read_bytes():
        raise RuntimeError("bootstrap free-function dot call did not emit identical Wasm to positional call")
    fold_oracle_local_pairs(directory / "free-function-dot-call.wasm")
    inherent = directory / "inherent-method.dew"
    inherent.write_text("""\
fn biased(x: U32, amount: U32) -> U32 { x + amount + 100 }
impl U32 { fn biased(self, amount: U32) -> U32 { self + amount } }
pub fn main() -> U32 { let value = 40u32; value.biased(2u32) }
""")
    subprocess.run((oracle, "-Dtarget=wasm32-wasi", inherent, directory / "inherent-method.wasm"), cwd=ROOT, check=True)
    (directory / "unit-results.dew").write_text("""\
fn named() -> Unit { }
fn empty() -> () { return (); }
pub fn main() -> U32 { named(); empty(); 42 }
""")
    (directory / "self-host-recursive-arena.dew").write_bytes(
        (ROOT / "fixtures" / "self-host-recursive-arena.dew").read_bytes()
    )
    for name in REBUILD_CASES:
        path = f"{name}.dew"
        (directory / path).write_bytes((ROOT / "fixtures" / path).read_bytes())
    subprocess.run((oracle, "-Dtarget=wasm32-wasi", directory / "dot-calls.dew", directory / "dot-calls.bootstrap.wasm"),
                   cwd=ROOT, check=True)
    subprocess.run((oracle, "-Dtarget=wasm32-wasi", directory / "prelude.dew", directory / "prelude.bootstrap.wasm"),
                   cwd=ROOT, check=True)
    for name in CASES:
        artifact = directory / f"{name}.wasm"
        result = subprocess.run((oracle, "-Dtarget=wasm32-wasi", directory / f"{name}.dew", artifact),
                                cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode:
            raise RuntimeError(f"{name}: Goose compiler status {result.returncode}\n{result.stdout}")
        fold_oracle_local_pairs(artifact)


def windows_peak_rss(process):
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                    ("peak_working_set", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
                    ("quota_peak_paged", ctypes.c_size_t), ("quota_paged", ctypes.c_size_t),
                    ("quota_peak_non_paged", ctypes.c_size_t), ("quota_non_paged", ctypes.c_size_t),
                    ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t)]

    counters = Counters()
    counters.size = ctypes.sizeof(counters)
    query = ctypes.WinDLL("kernel32", use_last_error=True).K32GetProcessMemoryInfo
    query.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    query.restype = wintypes.BOOL
    if not query(int(process._handle), ctypes.byref(counters), counters.size):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters.peak_working_set


def run(command, source, output, monitor):
    with source.open("rb") as stdin, output.open("wb") as stdout, tempfile.TemporaryFile() as stderr:
        start = time.perf_counter_ns()
        process = subprocess.Popen((monitor, *command) if monitor else command,
                                   stdin=stdin, stdout=stdout, stderr=stderr, start_new_session=bool(monitor))
        try:
            process.wait(timeout=60)
            rss = 0 if monitor else windows_peak_rss(process)
        except BaseException:
            if process.poll() is None:
                if monitor:
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                process.wait()
            raise
        elapsed = time.perf_counter_ns() - start
        stderr.seek(0)
        diagnostic = stderr.read()
        if monitor:
            timing = re.search(rb"\nmeasured (\d+) (\d+)\n$", diagnostic)
            if timing is None:
                raise RuntimeError(f"measuring launcher failed with {process.returncode}: {diagnostic!r}")
            elapsed, rss = map(int, timing.groups())
            diagnostic = diagnostic[:timing.start()]
        return process.returncode, elapsed, rss, diagnostic


def check(compiler, directory, samples, output_path, launcher=(), rebuild=False, targets=(), probe=None,
          execution_probes=(), parity_samples=1):
    report = {}
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-check-") as tmp:
        actual = Path(tmp) / "output.wasm"
        monitor = None
        if os.name == "posix":
            monitor = Path(tmp) / "measure-process"
            subprocess.run((os.environ.get("CC", "cc"), "-O2", "-Wall", "-Wextra", "-Werror",
                            ROOT / "scripts" / "measure_process.c", "-o", monitor), check=True)
        fixture_os_file = directory / "host-os.txt"
        fixture_os = fixture_os_file.read_text(encoding="utf-8").strip() if fixture_os_file.exists() else native_host_os()
        names = (*CASES, SELF_SOURCE) if rebuild else CASES
        cases = [(name, directory / f"{name}.dew", name + ".wasm", ("-Dtarget=wasm32-wasi",)) for name in names]
        combined = directory / f"{SELF_SOURCE}.dew"
        compiler_sources = tuple(source_files(executable=True))
        package = package_sources(directory / PACKAGE_CASE)
        cases.extend((f"{SELF_SOURCE}-{target}", combined, f"{SELF_SOURCE}.{target}.o",
                      (f"-Dtarget={target}", f"-Dos={fixture_os}"))
                     for target in targets)
        if rebuild:
            if not launcher:
                host_arch = native_host_arch()
                if host_arch in targets:
                    if native_host_os() == fixture_os:
                        cases.append((f"{SELF_SOURCE}-default", combined, f"{SELF_SOURCE}.{host_arch}.o",
                                      compiler_sources))
                    else:
                        explicit = Path(tmp) / f"{SELF_SOURCE}.host-default.o"
                        status, _, _, diagnostic = run((compiler, f"-Dtarget={host_arch}",
                                                        f"-Dos={native_host_os()}", *compiler_sources),
                                                       combined, explicit, monitor)
                        if status != 0 or diagnostic:
                            raise RuntimeError(f"{SELF_SOURCE}-default reference: status {status}, {diagnostic!r}")
                        status, _, _, diagnostic = run((compiler, *compiler_sources), combined, actual, monitor)
                        if status != 0 or actual.read_bytes() != explicit.read_bytes():
                            raise RuntimeError(f"{SELF_SOURCE}-default: compiler status {status}, "
                                               f"diagnostic {diagnostic!r}, diverged from host target/OS defaults")
                    host_source = Path(tmp) / "host-os.dew"
                    host_source.write_text(
                        f'#feature(os != "{native_host_os()}")\npub fn invalid() -> U32 {{ unknown() }}\n'
                        'pub fn main() -> U32 { 42 }\n',
                        encoding="utf-8",
                    )
                    status, _, _, diagnostic = run((compiler,), host_source, actual, monitor)
                    if status or not actual.read_bytes().startswith(b"\x7fELF"):
                        raise RuntimeError(f"default host OS: compiler status {status}, diagnostic {diagnostic!r}")
            cases.extend((name, directory / f"{name}.dew", f"{name}.wasm", (fixture_profile(name, "wasm32-wasi"),))
                         for name in REBUILD_CASES)
            for target in ("wasm32-wasi", *targets):
                suffix = "wasm" if target == "wasm32-wasi" else f"{target}.o"
                os_flags = () if target == "wasm32-wasi" else (f"-Dos={fixture_os}",)
                cases.append((f"{SELF_SOURCE}-sources-{target}", combined, f"{SELF_SOURCE}.{suffix}",
                              (f"-Dtarget={target}", *os_flags, *compiler_sources)))
                cases.append((f"{PACKAGE_CASE}-{target}", package[0], f"{PACKAGE_CASE}.{suffix}",
                              (f"-Dtarget={target}", *os_flags, *package)))
        cases.extend((f"{name}-{target}", directory / f"{name}.dew", f"{name}.{target}.o",
                      (fixture_profile(name, target), f"-Dos={fixture_os}"))
                     for target in targets for name in REBUILD_CASES)
        for key, source, artifact, arguments in cases:
            expected = (directory / artifact).read_bytes()
            is_benchmark = key == SELF_SOURCE or key.startswith(f"{SELF_SOURCE}-")
            case_samples = samples if is_benchmark else parity_samples
            measurements = []
            for _ in range(case_samples):
                status, elapsed, rss, diagnostic = run((*launcher, compiler, *arguments), source, actual, monitor)
                if status != 0 or actual.read_bytes() != expected:
                    raise RuntimeError(f"{key}: compiler status {status}, diagnostic {diagnostic!r}, "
                                       f"expected {len(expected)} artifact bytes")
                measurements.append((elapsed, rss))
            paths = [argument for argument in arguments if isinstance(argument, Path)]
            input_bytes = sum(path.stat().st_size for path in paths or [source])
            report[key] = {
                "input_bytes": input_bytes,
                "output_bytes": len(expected),
                "median_ms": round(statistics.median(t for t, _ in measurements) / 1e6, 3),
                "max_rss_bytes": max(rss for _, rss in measurements),
                "samples": len(measurements),
            }

        rejected_jobs = [
            (index, name, source, marker, arguments)
            for index, (name, (source, marker)) in enumerate(REJECTED.items())
            for arguments in ((), *((f"-Dtarget={target}",) for target in ("wasm32-wasi", *targets)))
        ]

        def check_rejected(job):
            index, name, source, marker, arguments = job
            rejected = directory / (name + ".dew")
            if marker:
                prefix = source[:source.index(marker)]
                line = prefix.count("\n") + 1
                col = len(prefix.rsplit("\n", 1)[-1]) + 1
                expected_position = re.escape(f"--> <stdin>:{line}:{col}\n").encode()
            else:
                expected_position = rb"--> <stdin>:\d+:\d+\n"
            out_path = Path(tmp) / f"rejected-{index}-{abs(hash(arguments))}.out"
            status, _, _, diagnostic = run((*launcher, compiler, *arguments), rejected, out_path, monitor)
            if (status != 1 or out_path.stat().st_size or not re.search(expected_position, diagnostic)
                    or b"^\n" not in diagnostic):
                raise RuntimeError(f"{name} {arguments}: invalid module produced status {status} and {diagnostic!r}")

        workers = min(4, max(1, os.cpu_count() or 2))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for future in [pool.submit(check_rejected, job) for job in rejected_jobs]:
                future.result()

        def compile_files(sources, target):
            status, _, _, diagnostic = run((*launcher, compiler, f"-Dtarget={target}", *sources),
                                           sources[0], actual, monitor)
            return status, actual.read_bytes(), diagnostic

        check_source_files(Path(tmp) / "sources", compile_files, ("wasm32-wasi", *targets))
    if probe:
        for arguments, status, diagnostic in (((), 0, b""), (("trap",), 70, b"trap: division by zero\n"),
                                              (("callback-trap",), 70, b"trap: signed division overflow\n")):
            observed = subprocess.run((*launcher, probe, *arguments), capture_output=True, timeout=60)
            if (observed.returncode, observed.stdout, observed.stderr) != (status, b"", diagnostic):
                raise RuntimeError(f"native execution {arguments}: got {observed.returncode}, "
                                   f"{observed.stdout!r}, {observed.stderr!r}")
    if execution_probes:
        def run_probe(executable):
            observed = subprocess.run((*launcher, executable), capture_output=True, timeout=60)
            if (observed.returncode, observed.stdout, observed.stderr) != (42, b"", b""):
                raise RuntimeError(f"{executable.name}: got {observed.returncode}, {observed.stdout!r}, {observed.stderr!r}")

        workers = min(len(execution_probes), max(1, os.cpu_count() or 2))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for future in [pool.submit(run_probe, executable) for executable in execution_probes]:
                future.result()
    result = json.dumps(report, indent=2)
    print(result)
    if output_path:
        output_path.write_text(result + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracle", type=Path, help="use this compiler to prepare the test cases")
    parser.add_argument("--compiler", type=Path, help="check this native executable")
    parser.add_argument("--fixtures", type=Path, help="persist prepared fixtures or use existing fixtures")
    parser.add_argument("--launcher", action="append", default=[], help="prefix the test executable command")
    parser.add_argument("--rebuild", action="store_true", help="also compare the complete compiler from prepared fixtures")
    native_rebuild = parser.add_mutually_exclusive_group()
    native_rebuild.add_argument("--rebuild-native", choices=NATIVE_TARGETS, action="append", default=[],
                                help="compare a native compiler object from prepared fixtures")
    native_rebuild.add_argument("--rebuild-native-all", action="store_true",
                                help="compare every native object emitted by the Dew-written compiler")
    parser.add_argument("--probe", type=Path, help="run the linked native instruction and trap fixture")
    parser.add_argument("--execution-probe", "--simd-probe", type=Path, action="append", default=[],
                        help="run a linked fixture that returns 42")
    parser.add_argument("--execution-probe-directory", type=Path,
                        help="run the standard linked fixture matrix from this directory")
    parser.add_argument("--execution-probe-suffix", default="",
                        help="suffix on standard linked fixtures, such as .exe")
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--parity-samples", type=int, default=1)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.samples < 1 or args.parity_samples < 1 or not (args.oracle or args.compiler):
        parser.error("specify --oracle or --compiler and at least one sample")
    if not args.fixtures and not (args.oracle and args.compiler):
        parser.error("specify --fixtures when preparing and testing separately")
    if (args.rebuild or args.rebuild_native or args.rebuild_native_all) and not (args.compiler and args.fixtures):
        parser.error("--rebuild requires a compiler and prepared fixtures")
    rebuild_native = NATIVE_TARGETS if args.rebuild_native_all else args.rebuild_native
    execution_probes = list(args.execution_probe)
    if args.execution_probe_directory:
        execution_probes.extend(
            args.execution_probe_directory / (name + args.execution_probe_suffix) for name in EXECUTION_PROBES
        )
    with ExitStack() as stack:
        directory = (args.fixtures.resolve() if args.fixtures else
                     Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="dewdrop-self-host-cases-"))))
        directory.mkdir(parents=True, exist_ok=True)
        check_recursion_cycles(args.oracle.resolve() if args.oracle else None,
                               args.compiler.resolve() if args.compiler else None, args.launcher, directory)
        if args.oracle:
            prepare(args.oracle.resolve(), directory)
        if args.compiler:
            check(args.compiler.resolve(), directory, args.samples, args.report, args.launcher,
                  args.rebuild, rebuild_native, args.probe.resolve() if args.probe else None,
                  [path.resolve() for path in execution_probes],
                  parity_samples=args.parity_samples)


if __name__ == "__main__":
    main()
