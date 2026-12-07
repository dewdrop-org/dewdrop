"""Exercise ordinary direct-call arity, source type, and cast checks."""

import argparse
from pathlib import Path
import tempfile

from check_name_resolution import ROOT, link, run
from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os


POSITIVE = """freestanding;
type Alias = U32;
enum Meter { Meter(U32) }
fn wrap(value: U32) -> Meter { Meter::Meter(value) }
fn zero_args() -> U32 { 3u32 }
fn combine(a: U32, b: I32, c: U64, d: Bool, e: U8, f: U16, g: Meter, h: USize) -> U32 {
    let payload = match g { Meter(value) => value };
    if d && e == 7u8 && f == 11u16 && h == 9usize && i64_from_i32(b) == -5i64 {
        a + u32_from_i32_bits(-b) + u32_from_u64_trunc(c) + payload
    } else { 0u32 }
}
export fn typed_call() -> U32 {
    let a: Alias = 7;
    let signed = i32_from_u32_bits(4_294_967_291u32);
    let wide = 4_294_967_296u64 + u64_from_u32(10u32);
    combine(a, signed, wide, true, 7u8, 11u16, wrap(17u32,), 9usize,) + zero_args()
}
pub fn main() -> U32 { typed_call() }
"""

CHECKED_TRAP = """fn narrowed(value: USize) -> U32 { u32_from_usize(value) }
pub fn main() -> U32 { narrowed(4_294_967_296usize) }
"""

PAIR = "fn f(a: U32, b: U32) -> U32 { a + b }"
ZERO = "fn f() -> U32 { 42u32 }"
METERS = """enum Meter { Meter(U32) }
fn f(a: Meter) -> U32 { match a { Meter(n) => n } }
"""
ARITY = b"expected ',' or ')' in call arguments"
ARGUMENT = b"argument type mismatch"
RETURN = b"return type mismatch"
EXPRESSION = b"unsupported or invalid source"
REJECT = [
    ("missing-argument", PAIR, "f(1u32)", ARITY),
    ("extra-argument", PAIR, "f(1u32, 2u32, 3u32)", ARITY),
    ("empty-first", PAIR, "f(, 1u32)", EXPRESSION),
    ("empty-middle", PAIR, "f(1u32,, 2u32)", EXPRESSION),
    ("comma-cannot-replace-argument", PAIR, "f(1u32,)", EXPRESSION),
    ("doubled-trailing-comma", PAIR, "f(1u32, 2u32,,)", ARITY),
    ("comma-only", ZERO, "f(,)", ARITY),
    ("unexpected-nonempty", ZERO, "f(1u32)", ARITY),
    ("same-width-argument", "fn f(a: I32) -> U32 { u32_from_i32_bits(a) }", "f(42u32)", ARGUMENT),
    ("different-width-argument", "fn f(a: U64) -> U32 { u32_from_u64_trunc(a) }", "f(42u32)", ARGUMENT),
    ("bool-argument", "fn f(a: Bool) -> U32 { if a { 42u32 } else { 0u32 } }", "f(1u32)", ARGUMENT),
    ("nominal-argument", METERS, "f(42u32)", ARGUMENT),
    ("distinct-nominal-argument", METERS + "enum Other { Other(U32) }", "f(Other::Other(42u32))", ARGUMENT),
    ("same-width-result", "fn f() -> I32 { 42i32 }", "f()", RETURN),
    ("nominal-result", "enum Meter { Meter(U32) }\nfn f() -> Meter { Meter::Meter(42u32) }", "f()", RETURN),
    ("wrong-intrinsic-source", "fn f(a: U64) -> U32 { u32_from_u64_trunc(a) }",
     "f(u64_from_u32(42u64))", EXPRESSION),
    ("late-signature-slot", "fn f(a: U32, b: U32, c: U32, d: U32, e: U32, g: U32, h: USize) -> U32 { a }",
     "f(42u32, 0u32, 0u32, 0u32, 0u32, 0u32, 0u32)", ARGUMENT),
]


def compile_source(compiler, target, source, expected=0, diagnostic=None):
    options = [] if target == "wasm32-unknown" else ["-Dos=linux"]
    return run([compiler, "--no-optimize", f"-Dtarget={target}", *options, source],
               expected, diagnostic)


def check(compiler, arch, directory, wasmtime):
    positive = directory / "typed-call.dew"
    for target in (arch, "wasm32-unknown"):
        # The native harness uses ordinary main; the Wasm export needs no host imports.
        contents = POSITIVE.removeprefix("freestanding;\n") if target == arch else POSITIVE
        positive.write_text(contents, encoding="ascii")
        emitted = compile_source(compiler, target, positive)
        if target == arch:
            artifact = positive.with_suffix(".o")
            executable = positive.with_suffix("")
            artifact.write_bytes(emitted)
            link(f"linux-{arch}", artifact, executable, compiler)
            run([executable], 42)
        else:
            if not emitted.startswith(b"\x00asm"):
                raise AssertionError("accepted call source did not emit a Wasm module")
            if wasmtime:
                artifact = positive.with_suffix(".wasm")
                artifact.write_bytes(emitted)
                result = run([wasmtime, "run", "--invoke", "typed_call", artifact])
                if result.strip() != b"42":
                    raise AssertionError(f"typed_call returned {result!r}, expected 42")
        for name, declaration, call, diagnostic in REJECT:
            source = directory / f"{name}.dew"
            source.write_text(f"{declaration}\npub fn main() -> U32 {{ {call} }}\n", encoding="ascii")
            if compile_source(compiler, target, source, 1, diagnostic):
                raise AssertionError(f"{target} {name}: rejected call emitted an artifact")
        print(f"{target}: typed call accepted and {len(REJECT)} invalid calls rejected", flush=True)

    source = directory / "checked-cast.dew"
    source.write_text(CHECKED_TRAP, encoding="ascii")
    artifact = source.with_suffix(".o")
    executable = source.with_suffix("")
    artifact.write_bytes(compile_source(compiler, arch, source))
    link(f"linux-{arch}", artifact, executable, compiler)
    run([executable], 70)
    print(f"{arch}: typed call returned 42; checked narrowing trapped with exit 70", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--wasmtime", help="also execute the accepted Wasm export with this Wasmtime executable")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the production call replay requires a supported native Linux host")
    with tempfile.TemporaryDirectory(prefix="call-signature-", dir=ROOT / "build") as directory:
        check(args.compiler.resolve(), arch, Path(directory), args.wasmtime)


if __name__ == "__main__":
    main()
