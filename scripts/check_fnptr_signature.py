#!/usr/bin/env python3
"""Replay typed pointer SSA, signature table growth, and the Wasm target gate."""

import argparse
from itertools import product
from pathlib import Path
import re
import tempfile

from build_self_host import source_files
from check_name_resolution import ROOT, compilation_command, link, replace_once, run
from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os


FIXTURE = ROOT / "fixtures" / "proofs" / "fnptr-signature.dew"
WASM_DIAGNOSTIC = b"function pointer operations require a native target"
WASM_CASES = {
    "explicit-address": """
fn f(n: U32) -> U32 { n + 1u32 }
export fn main() -> U32 { let pointer = fn_ptr(f); pointer(41u32) }
""",
    "contextual-address": """
fn f(n: U32) -> U32 { n }
export fn main() -> U32 { let pointer: fn(U32) -> U32 = f; 42u32 }
""",
    "indirect": "export fn apply(pointer: fn(U32) -> U32) -> U32 { pointer(42u32) }",
    "to-address": "export fn address(pointer: fn(U32) -> U32) -> USize { fn_ptr_address(pointer) }",
    "from-address": """
export fn convert(addr: USize) -> U32 {
    let pointer = unsafe { fn_ptr_from_addr::<fn(U32) -> U32>(addr) };
    42u32
}
""",
}
WASM_LAYOUT = """
freestanding;
type Pointer = fn(U32) -> U32;
export fn layout() -> U32 {
    if sizeof::<Pointer>() == 4usize && alignof::<Pointer>() == 4usize { 42u32 } else { 0u32 }
}
"""
DECL = "fn f(a: U64, b: U32) -> U64 { a + u64_from_u32(b) }"
REJECT = {
    "parameter-order": (DECL, "let p = fn_ptr(f); u32_from_u64_trunc(p(1u32, 41u64))"),
    "same-width-argument": (DECL, "let p = fn_ptr(f); u32_from_u64_trunc(p(1i64, 41u32))"),
    "missing-parameter": (DECL, "let p = fn_ptr(f); u32_from_u64_trunc(p(1u64,))"),
    "extra-parameter": (DECL, "let p = fn_ptr(f); u32_from_u64_trunc(p(1u64, 2u32, 3u32))"),
    "declared-result": (DECL, "let p = fn_ptr(f); p(1u64, 41u32)"),
    "result-in-contextual-signature": (DECL, "let p: fn(U64, U32) -> U32 = f; p(1u64, 41u32)"),
    "safe-contextual-type": ("unsafe " + DECL, "let p: fn(U64, U32) -> U64 = f; 42u32"),
    "unsafe-contextual-type": (DECL, "let p: unsafe fn(U64, U32) -> U64 = f; 42u32"),
    "unsafe-indirect": ("unsafe " + DECL, "let p = fn_ptr(f); u32_from_u64_trunc(p(1u64, 41u32))"),
    "address-outside-unsafe": (
        DECL, """
let addr = fn_ptr_address(fn_ptr(f));
let p = fn_ptr_from_addr::<fn(U64, U32) -> U64>(addr);
u32_from_u64_trunc(p(1u64, 41u32))
"""),
    "address-wrong-type": (
        "", "let p = unsafe { fn_ptr_from_addr::<fn() -> U32>(0u64) }; 42u32"
    ),
    "address-wrong-destination": (
        "", "let p = unsafe { fn_ptr_from_addr::<USize>(0usize) }; 42u32"
    ),
    "too-many-parameters": (
        "", "u32_from_usize(sizeof::<fn(U32, U32, U32, U32, U32, U32, U32) -> U32>())"
    ),
}

# Only the isolated IR reporter is instrumented. It reads the live index and
# the very same descriptor accessors used by indirect-call lowering.
TABLE_REPORT = """
fn report_fnptr_table(module: Words) -> Unit {
    let info = module_info(module);
    let count = module[info + 58];
    ir_text(";; fnptr.table "); ir_u32(count); ir_byte(32);
    ir_u32(module[info + 59]); ir_byte(10);
    var i = 0u32;
    while i < count {
        let ty = TY_FNPTR_BASE + i;
        let arity = fnptr_arity(module, ty);
        ir_text(";; fnptr.row "); ir_u32(ty); ir_byte(32);
        ir_u32(arity); ir_byte(32);
        ir_u32(fnptr_ret(module, ty)); ir_byte(32); ir_u32(fnptr_flags(module, ty));
        var p = 0u32;
        while p < arity {
            ir_byte(32); ir_u32(fnptr_param(module, ty, p));
            p = p + 1;
        }
        ir_byte(10);
        i = i + 1;
    }
}
"""
CALL_REPORT = """
    if op == 609 {
        ir_text(";; fnptr.call "); ir_u32(left); ir_byte(32); ir_u32(ty);
        var link = tape[tape[row + 2] + 2];
        while link != 0 {
            ir_byte(32); ir_u32(tape[tape[link + 1] + 6]);
            link = tape[link + 2];
        }
        ir_byte(10);
    }
"""


def compile_source(compiler, target, source, *flags, expected=0, diagnostic=None):
    os_args = ["-Dos=linux"] if target in SELF_HOST_NATIVE_TARGETS else []
    return run([compiler, "--no-optimize", f"-Dtarget={target}", *os_args, *flags, source],
               expected, diagnostic)


def check_native(directory, compiler, arch):
    dump = compile_source(compiler, arch, FIXTURE, "--dump-ir")
    calls = re.findall(rb"^  \$\d+ = call\.indirect (\$\d+, \$\d+, \$\d+)$", dump, re.M)
    addresses = re.findall(rb"^  (\$\d+) = addr\.func$", dump, re.M)
    if len(calls) != 3 or len(addresses) != 3 or any(
        call.split(b", ")[0] not in addresses for call in calls
    ):
        raise AssertionError(f"expected three indirect calls through typed addresses\n{dump!r}")
    artifact = directory / "fnptr-signature.o"
    executable = directory / "fnptr-signature"
    artifact.write_bytes(compile_source(compiler, arch, FIXTURE))
    link(f"linux-{arch}", artifact, executable, compiler)
    run([executable], 42)
    for name, (declaration, body) in REJECT.items():
        source = directory / f"native-{name}.dew"
        source.write_text(f"{declaration}\npub fn main() -> U32 {{ {body} }}\n", encoding="ascii")
        if compile_source(compiler, arch, source, expected=1, diagnostic=b"dewdrop: "):
            raise AssertionError(f"native rejected case {name} emitted an artifact")
    print(f"{arch}: three indirect calls returned 42 in total; {len(REJECT)} invalid forms rejected")


def check_wasm(directory, compiler, wasmtime):
    for name, source_text in WASM_CASES.items():
        source = directory / f"wasm-{name}.dew"
        source.write_text(f"freestanding;\n{source_text}\n", encoding="ascii")
        targets = ("wasm32-unknown", "wasm32-wasi", "wasm32-js")
        for target in (*targets, *(f"{target}-fp16" for target in targets)):
            for flags in ((), ("--dump-ir",)):
                if compile_source(compiler, target, source, *flags, expected=1, diagnostic=WASM_DIAGNOSTIC):
                    raise AssertionError(f"{target} rejected case {name} emitted an artifact")
        artifact = directory / f"wasip2-{name}.wasm"
        run([ROOT / "dew", "build", "--compiler", compiler, "-Dtarget=wasm32-wasip2",
             "-o", artifact, source], 1, WASM_DIAGNOSTIC)
        if artifact.exists() and artifact.read_bytes():
            raise AssertionError(f"wasm32-wasip2 rejected case {name} emitted an artifact")
    layout = directory / "wasm-layout.dew"
    layout.write_text(WASM_LAYOUT, encoding="ascii")
    artifact = layout.with_suffix(".wasm")
    artifact.write_bytes(compile_source(compiler, "wasm32-unknown", layout))
    if not artifact.read_bytes().startswith(b"\x00asm"):
        raise AssertionError("pointer layout query did not emit a Wasm module")
    if wasmtime and run([wasmtime, "run", "--invoke", "layout", artifact]).strip() != b"42":
        raise AssertionError("Wasm function pointer size and alignment differ from 4")
    print("Wasm: all five operation paths rejected for unknown/WASI/JS/Preview 2; layout emitted")


def instrumented_compiler(directory, compiler, arch):
    # Snapshot every input. Compiler analysis and code emission read the same
    # source offsets at different times.
    sources = []
    for original in source_files(executable=True):
        source = directory / original.name
        data = original.read_bytes()
        if original.name == "ir_dump.dew":
            text = data.decode("utf-8")
            declaration = ("fn emit_ir(module: Words, routines: Words, root_end: U32, "
                           "user_source_end: U32, show_guards: Bool) -> U32 {")
            text = replace_once(text, declaration, declaration + "\n    report_fnptr_table(module);")
            start = text.index("fn ir_dump_instruction(")
            hook = "    let show_guards = meta[7] != 0;\n"
            text = text[:start] + replace_once(text[start:], hook, hook + CALL_REPORT)
            data = (text + TABLE_REPORT).encode("utf-8")
        source.write_bytes(data)
        sources.append(source)
    artifact = directory / "reporter.o"
    executable = directory / "reporter"
    artifact.write_bytes(run(compilation_command(compiler, arch, sources)))
    link(f"linux-{arch}", artifact, executable, compiler, compiler_host=True)
    return executable


def check_table(directory, compiler, arch, lake):
    reporter = instrumented_compiler(directory, compiler, arch)
    positive = compile_source(reporter, arch, FIXTURE, "--dump-ir")
    base = 0x60000000
    if set(report_rows(positive, b"row")) != {
        (base, 2, 3, 0, 3, 1), (base + 1, 2, 3, 1, 3, 1),
    } or report_rows(positive, b"call") != [
        (base, 3, 3, 1), (base, 3, 3, 1), (base + 1, 3, 3, 1),
    ]:
        raise AssertionError(f"unexpected flags, parameter types, or result types\n{positive!r}")
    names = {"U32": 1, "I32": 2, "U64": 3, "I64": 4, "Bool": 5}
    pairs = list(product(names, repeat=2))
    layout = [f"sizeof::<fn({left}, {right}) -> U32>()" for left, right in pairs]
    # Revisit the old signature after growth to check equality and index reuse.
    source = directory / "descriptor-growth.dew"
    source.write_text(
        "pub fn main() -> USize {\n    " + " +\n    ".join(layout + [layout[0]]) + "\n}\n",
        encoding="ascii",
    )
    dump = compile_source(reporter, arch, source, "--dump-ir")
    observed = report_rows(dump, b"row")
    expected = [(base + i, 2, 1, 0, names[left], names[right]) for i, (left, right) in enumerate(pairs)]
    if report_rows(dump, b"table") != [(25, 32)] or observed != expected:
        raise AssertionError(f"signature table/ordered descriptor words after growth\n{dump!r}")
    print("SSA descriptor replay: distinct unsafe flags, exact ordered types, 25 entries after 16 → 32 growth")
    if lake:
        check_lean_rows(directory, lake, [(names[left], names[right]) for left, right in pairs], observed)


def check_lean_rows(directory, lake, parameters, observed):
    keys = [f"⟨[{left}, {right}], 1, 0⟩" for left, right in parameters]
    rows = ["[" + ", ".join(map(str, row)) + "]" for row in observed]
    witness = directory / "DescriptorReplay.lean"
    witness.write_text(
        "import Dewdrop.FnPointerSignature\n"
        "open Dewdrop.FnPointerSignature\n\n"
        f"def input : List Signature := [{', '.join(keys + keys[:1])}]\n"
        f"def emitted : List (List Word) := [{', '.join(rows)}]\n"
        "example : ((internAll [] input).zipIdx.map "
        "(fun (key, index) => typeWord index :: key.words)) = emitted := by decide\n",
        encoding="utf-8",
    )
    run([lake, "-d", ROOT / "proofs", "build", "Dewdrop.FnPointerSignature"])
    run([lake, "-d", ROOT / "proofs", "env", "lean", witness])
    print("Lean: kernel checked every emitted signature row against exact ordered interning")


def report_rows(dump, row):
    return [tuple(map(int, line.split())) for line in
            re.findall(rb"^;; fnptr\." + row + rb" ([0-9 ]+)$", dump, re.M)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--wasmtime", help="run the Wasm layout export with this executable")
    parser.add_argument("--lake", help="kernel check the emitted signature table with this Lake executable")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the function-pointer replay requires a supported Linux host")
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="fnptr-signature-", dir=ROOT / "build") as temp:
        directory = Path(temp)
        check_native(directory, compiler, arch)
        check_wasm(directory, compiler, args.wasmtime)
        check_table(directory, compiler, arch, args.lake)


if __name__ == "__main__":
    main()
