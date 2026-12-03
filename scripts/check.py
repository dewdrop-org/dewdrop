"""Build both targets from scratch and write the H01–H16 checker report."""

import argparse
import hashlib
import importlib.metadata
import os
from pathlib import Path
import platform
import re
import shutil
import shlex
import statistics
import subprocess
import sys
import tempfile
import time

import wasmtime
from native_link import CALLBACK_HOST, C_FLAGS, LINK_FLAGS, REGISTER_HOST, check_freestanding, linux_objects
from link_native import translated_assembly
from self_host_matrix import BOOTSTRAP_NATIVE_TARGETS


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/hard_slice.dw"
REFERENCE = ROOT / "fixtures/reference.dew"
SCALARS = ROOT / "fixtures/scalars.dew"
WASM_IMPORTS = ROOT / "fixtures/wasm-imports.dew"
INVALID_WASM_IMPORT = ROOT / "fixtures/wasm-import-invalid-utf8.dew"
IR_PROOFS = ROOT / "fixtures/ir-proofs.dew"
IR_PRUNING = ROOT / "fixtures/ir-pruning.dew"
SSA_FOLLOWUPS = ROOT / "fixtures/ssa-followups.dew"
SIMD_LOOPS = ROOT / "fixtures/simd-loops.dew"
SIMD_LANES = ROOT / "fixtures/simd-lanes.dew"
SIMD_FP16 = ROOT / "fixtures/simd-fp16.dew"
WASM_HOST = ROOT / "runtime/wasm_host.py"
BUILD = ROOT / "build"

COMPILE_FAILURES = {
    "builtin_method_name": (
        "struct S {} impl S { fn assert(self) -> U32 { 0 } }",
        "reserved method name",
    ),
    "public_type_alias": (
        "pub type Word = U32;", "visibility is not allowed on this declaration",
    ),
    "public_extern": (
        "pub extern fn host() -> U32;", "visibility is not allowed on this declaration",
    ),
    "public_export": (
        "pub export fn run() -> U32 { 0 }", "visibility is not allowed on this declaration",
    ),
    "public_callback": (
        "pub callback fn run() -> U32 { 0 }", "visibility is not allowed on this declaration",
    ),
    "simd_reinterpret_value": (
        "fn bad()->F64x2 { return reinterpret::<F64x2>(1u32); }",
        "reinterpret requires a 128-bit SIMD value",
    ),
    "simd_reinterpret_type": (
        "fn bad()->u32 { return reinterpret::<u32>(simd_splat(1u32)); }",
        "expected a 128-bit SIMD vector type",
    ),
    "simd_half_feature": (
        "fn bad()->F16x8 { return simd_splat::<F16x8>(1.0f32); }",
        "this F16x8 operation requires an FP16 target",
    ),
    "simd_half_lane": (
        "fn bad()->F32 { return simd_extract(reinterpret<F16x8>(simd_v128(0u64, 0u64)), 8); }",
        "SIMD lane index is out of range",
    ),
    "borrow_scalar": (
        "fn bad(a:U32)->U32 { &a; return 0; }", "expected an array or indexed array element after &",
    ),
    "borrow_immutable_byte": (
        'fn bad()->U32 { &"x"[0]; return 0; }', "cannot borrow an immutable byte sequence",
    ),
    "foreign_reference": (
        "extern fn borrow_here(x:Ref<U32>)->U32;", "foreign and exported parameters must be scalar",
    ),
    "exported_reference": (
        "export fn borrow_here()->Ref<U32> { let a:Array<U32> = [1]; array_ref(a, 0) }",
        "foreign and exported results must be scalar",
    ),
    "wrong_reference_type": (
        "fn wrong(a:Array<I32>, r:Ref<U32>)->U32 { ref_set(r, a[0]); return 0; }", "type mismatch",
    ),
    "simd_lane": ("fn bad()->u32 { return simd_extract(simd_splat(1), 4); }", "U32x4 lane must be in 0..3"),
    "simd_foreign": ("extern fn bad(value:U32x4)->u32;", "foreign and exported parameters must be scalar"),
    "simd_field": ("struct R { lane:U32x4; }", "aggregate fields cannot store SIMD vectors"),
    "escape": (
        "record R(4,4) { x:u32 @ 0; } root a:R[1]; "
        "fn bad() -> u32 { return borrow(a, 0); }",
        "owner reference cannot escape",
    ),
    "cross_agent": (
        "record R(4,4) { x:u32 @ 0; } root a:R[1]; "
        "fn bad() -> u32 { share(borrow(a, 0)); return 0; }",
        "cannot cross agents",
    ),
    "shared_runtime": ("fn bad() -> u32 { share(3); return 0; }", "shared storage is unavailable"),
    "direct_callback": (
        "callback fn cb(x:u32)->u32 { return x; } fn bad()->u32 { return cb(1); }",
        "callback entry may only be called by its host",
    ),
    "callback_result": (
        "callback fn cb(x:u32)->bool { return true; }",
        "callback result must be u32",
    ),
    "missing_variant": (
        "enum E { X; Y; } fn bad(value:E)->u32 { match value { X => 2; } }",
        "non-exhaustive match",
    ),
    "pattern_binding_mismatch": (
        "enum E { X(I32); Y(I32); } fn bad(value:E)->I32 { "
        "match value { X(p), Y(q) => p; } }",
        "alternatives must bind the same names",
    ),
    "duplicate_pattern_alternative": (
        "enum E { Left; Right; } fn bad(value:E)->u32 { "
        "match value { Left, Left => 1; Right => 2; } }",
        "duplicate pattern alternative",
    ),
    "not_a_receiver": (
        "struct R {} impl R { fn func()->I32 { 0 } } "
        "fn bad(value:R)->I32 { value.func() }",
        "unknown instance method",
    ),
    "wrong_variant": (
        "enum E { X; } fn bad()->E { E::Y }", "unknown enum variant",
    ),
    "missing_field": (
        "struct Point { x:I32; y:I32; } fn bad()->Point { Point::{ x:1; } }",
        "constructor is missing a field",
    ),
    "immutable_field": (
        "struct Point { x:I32; } fn bad(point:Point)->Unit { point.x = 2; }",
        "cannot assign to an immutable field",
    ),
    "expanding_type": (
        "enum Expanding<t> { Next(Expanding<Expanding<t>>); } "
        "fn bad(value:Expanding<I32>)->u32 { 0 }",
        "recursive type expands its generic arguments",
    ),
    "bad_type_arguments": (
        "struct Box<t> { value:t; } fn bad(value:Box)->u32 { 0 }",
        "wrong number of type arguments",
    ),
    "bad_array_element": (
        "fn bad()->Array<Bool> { [false, 7] }", "type mismatch",
    ),
    "product_arity": (
        "fn bad()->u32 { let (x, y) = (1, 2, 3); x }", "product binding has the wrong arity",
    ),
    "exact_overlap": ("record R(8,4) { a:u32 @ 0; b:u16 @ 3; }", "overlapping exact-layout fields"),
    "alignment": ("record R(16,3) { x:u32 @ 0; }", "invalid exact size, stride, or alignment"),
    "field_extent": ("record R(16,4) { x:u32 @ 4294967295; }", "field extends beyond"),
    "extent_overflow": (
        "record R(65536,8) { x:u32 @ 0; } root a:R[4294967295];",
        "root exceeds profile capacity",
    ),
    "literal_overflow": ("fn bad()->u32 { return 4294967296; }", "integer exceeds u32"),
    "wide_literal_overflow": ("fn bad()->u64 { return 18446744073709551616u64; }", "integer exceeds u64"),
    "signed_literal_overflow": ("fn bad()->i64 { return 9223372036854775808i64; }", "integer exceeds I64"),
    "byte_array_length": ("fn bad()->[U8; 2] { return [1]; }", "wrong fixed byte array length"),
    "byte_array_element": ("fn bad()->[U8; 1] { return [256]; }", "elements must be U8"),
    "bad_hex_escape": ('fn bad()->String { return "\\xQ0"; }', "invalid hex escape"),
    "call_arity": ("fn bad()->u32 { return id(); } fn id(x:u32)->u32 { return x; }", "wrong number of arguments"),
    "call_type": (
        "fn bad()->u32 { return id(array()); } fn id(x:u32)->u32 { return x; }",
        "type mismatch",
    ),
    "missing_return": ("fn bad()->u32 { if true { return 0; } }", "without returning"),
    "parse_location": ("fn bad()->u32 {\n  return 1 + ;\n}", "line 2:14"),
    "replayed_parse_location": (
        "fn bad<t>(value:t)->t {\r\n  let temp = value\r  return absent\r\n}\r\n"
        "fn use()->u32 { return bad(1); }",
        "line 3:10: unknown local (at `absent`)",
    ),
    "unterminated": ("fn bad()->u32 { if 1 < 2 { return 1; }", "unterminated block"),
    "unterminated_after_comment": ("fn bad()->u32 { return 0; // }", "unterminated block"),
    "duplicate_top_name": (
        "fn Identity<t>(value:t)->t { return value; } type Identity = u32;",
        "duplicate or reserved declaration (at `Identity`)",
    ),
    "generic_syntax": ("fn bad<T(x:u32)->u32 { return x; }", "expected `>`"),
    "ambiguous_expression": ("fn bad()->u32 { return 1 < <2; }", "expected a name"),
    "expression_nesting": (
        "fn bad()->u32 { " + "(" * 300 + "1u32" + ")" * 300 + " }",
        "expression is nested too deeply",
    ),
    "loop_control": ("fn bad()->u32 { break; }", "loop control outside a loop"),
    "immutable_assignment": ("fn bad()->u32 { let x = 4; x = 5; return x; }", "cannot assign to let"),
    "recursion": (
        "fn a()->u32 { return b(); } fn b()->u32 { return a(); }",
        "recursive call cycle requires a recursive fn",
    ),
}

RUNTIME_FAILURES = {
    "null_vectorized_bytes": (
        "fn sum(bytes:String)->U8 { var i = 0u32; var total = 5u8; "
        "while i < bytes.len { total = total + bytes[i]; i = i + 1u32; } return total; } "
        "export fn run(mode:u32)->u32 { sum(null); return 0; }",
        "null reference",
    ),
    "transitively_discarded_argument": (
        "fn ignore(value:u32)->u32 { return 42; } "
        "fn relay(value:u32)->u32 { return ignore(value); } "
        "export fn run(mode:u32)->u32 { return relay(42 / mode); }",
        "division by zero",
    ),
    "effectful_identity_diamond": (
        "fn choose(mode:u32)->Bool { assert(mode != 0); return true; } "
        "export fn run(mode:u32)->u32 { if choose(mode) { mode + 0 } else { mode | 0 } }",
        "assertion failed",
    ),
    "known_result_call_with_trap": (
        "fn value(divisor:u32)->u32 { 42 / divisor; return 7; } "
        "export fn run(mode:u32)->u32 { if value(mode) == 7 { return 0; } return 1; }",
        "division by zero",
    ),
    "discarded_call_argument": (
        "fn ignore(n:u32)->u32 { return 7; } "
        "export fn run(mode:u32)->u32 { return ignore(42 / mode); }",
        "division by zero",
    ),
    "discarded_field_initializer": (
        "struct Pair { dead:u32; live:u32; } "
        "export fn run(mode:u32)->u32 { let pair = Pair::{ dead:42 / mode; live:7; }; return pair.live; }",
        "division by zero",
    ),
    "unchecked_branch": (
        "fn probe(d:u32, checked:Bool)->u32 { if checked { assert(d != 0); } return 42 / d; } "
        "export fn run(mode:u32)->u32 { probe(mode, false); return 0; }",
        "division by zero",
    ),
    "unchecked_phi": (
        "fn probe(left:u32, right:u32, checked:Bool)->u32 { var divisor = left; "
        "if checked { assert(left != 0); } else { divisor = right; } return 42 / divisor; } "
        "export fn run(mode:u32)->u32 { probe(1, mode, false); return 0; }",
        "division by zero",
    ),
    "redefined_loop_operand": (
        "fn probe(d:u32)->u32 { var index = 0; var divisor = d; "
        "while index < 2 { 42u32 / divisor; divisor = 0; index = index + 1; } return 0; } "
        "export fn run(mode:u32)->u32 { return probe(mode + 1); }",
        "division by zero",
    ),
    "unused_negative_power": (
        "fn probe(e:i64)->u32 { 1i64 ** e; return 0; } "
        "export fn run(mode:u32)->u32 { return probe(-1i64); }",
        "negative integer exponent",
    ),
    "literal_negative_index": (
        'export fn run(mode:u32)->u32 { b"one"[-1i32]; return 0; }', "byte index out of bounds",
    ),
    "null_bytes": (
        "fn first(value:String)->U8 { return value[0]; } "
        "export fn run(mode:u32)->u32 { first(null); return 0; }",
        "null reference",
    ),
    "byte_bounds": (
        'export fn run(mode:u32)->u32 { b"one"[3]; return 0; }', "byte index out of bounds",
    ),
    "offset_bounds_cache": (
        "fn probe(bytes:String,count:u32)->u32 { var total=0; if count < bytes.len { var i=0; "
        "while i < count { total=total+u32_from_u8(bytes[i]); "
        "total=total+u32_from_u8(bytes[i+2]); i=i+1; } } return total; } "
        'export fn run(mode:u32)->u32 { probe("abc",2); return 0; }',
        "byte index out of bounds",
    ),
    "division_by_zero": (
        "export fn run(mode:u32)->u32 { 12u64 / 0; return 0; }", "division by zero",
    ),
    "signed_division_overflow": (
        "export fn run(mode:u32)->u32 { -9223372036854775808i64 / -1; return 0; }",
        "signed division overflow",
    ),
    "recursion_limit": (
        "recursive fn deep(n:u32)->u32 { return deep(n + 1); } "
        "export fn run(mode:u32)->u32 { return deep(0); }",
        "recursion limit exhausted",
    ),
    "arena_capacity": (
        "enum Chain { End; Link(Chain); } "
        "export fn run(mode:u32)->u32 { let end = Chain::End; var index = 0; "
        "while index < 256 { Chain::Link(end); index = index + 1; } return 0; }",
        "recursive aggregate arena exhausted",
    ),
    "root_capacity": (
        "record R(4,4) { x:u32 @ 0; } root a:R[1]; "
        "export fn run(mode:u32)->u32 { emit(a, append(a, 5)); append(a, 6); return 0; }",
        "root capacity exhausted",
    ),
    "address_limit": (
        "record R(65536,4) { x:u32 @ 0; } root a:R[1]; "
        "export fn run(mode:u32)->u32 { append(a, 3); return load(a, 4294967295, x); }",
        "invalid record ID",
    ),
    "narrow_field": (
        "record R(4,4) { x:u8 @ 0; } root a:R[1]; "
        "export fn run(mode:u32)->u32 { append(a, 256); return 0; }",
        "assertion failed",
    ),
    "array_gap": (
        "export fn run(mode:u32)->u32 { let a = array(); a[1] = 99; return 0; }",
        "array index out of bounds",
    ),
    "expired_element_reference": (
        "fn temporary()->Ref<U32> { let a:Array<U32> = [7]; return &a[0]; } "
        "export fn run(mode:u32)->u32 { let r = temporary(); let reused:Array<U32> = [42]; "
        "assert(ref_get(array_ref(reused, 0)) == 42); return ref_get(r); }",
        "expired array reference",
    ),
    "expired_array_borrow": (
        "fn temporary()->Ref<Array<U32>> { let a:Array<U32> = [7]; return &a; } "
        "export fn run(mode:u32)->u32 { let r = temporary(); let reused:Array<U32> = [42]; "
        "assert((&reused) != r); return r.length; }",
        "expired array reference",
    ),
    "borrow_out_of_bounds": (
        "export fn run(mode:u32)->u32 { let a:Array<U32> = [7]; &a[1]; return 0; }",
        "array index out of bounds",
    ),
    "scratch_capacity": (
        "export fn run(mode:u32)->u32 { var i = 0; "
        "while i < 81 { array(); i = i + 1; } return 0; }",
        "scratch capacity exhausted",
    ),
    "array_bounds": (
        "export fn run(mode:u32)->u32 { let a = array(); return array_get(a, 0); }",
        "array index out of bounds",
    ),
}


class Checker:
    def __init__(self, args, work):
        self.args = args
        self.work = work
        self.commands = []
        self.compiler = work / "dewdrop"
        self.output = []
        self.results = {}
        self.stats = []

    def run(self, *command, status=0, measured=False):
        command = tuple(map(str, command))
        self.commands.append(shlex.join(command).replace(str(self.work), "$WORK").replace(str(ROOT) + "/", ""))
        with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
            started = time.perf_counter()
            process = subprocess.Popen(command, stdout=stdout, stderr=stderr, cwd=ROOT)
            _, state, resources = os.wait4(process.pid, 0)
            elapsed = time.perf_counter() - started
            process.returncode = os.waitstatus_to_exitcode(state)
            stdout.seek(0)
            stderr.seek(0)
            output, errors = stdout.read(), stderr.read()
        if process.returncode != status:
            raise AssertionError(
                f"{shlex.join(command)} returned {process.returncode}, expected {status}\n"
                f"{output.decode(errors='replace')}{errors.decode(errors='replace')}"
            )
        sample = (elapsed, resources.ru_maxrss) if measured else None
        return output, errors, sample

    def file(self, label, source):
        output = self.work / f"{label}.dw"
        output.write_text(source + "\n")
        return output

    def compile(self, source, name, target, compiler=None):
        output = self.work / (name + (".wasm" if target.startswith("wasm32-") else ".o"))
        out, _, sample = self.run(compiler or self.compiler, f"-Dtarget={target}", source, output, measured=True)
        if source == FIXTURE and name == "hard_slice":
            telemetry = out.decode().splitlines()[-1]
            if not telemetry.startswith("parser lookahead 1,"):
                raise AssertionError(f"parser telemetry: {telemetry}")
            self.output.append(f"- {target} compiler. {telemetry}.")
        return output, sample

    def link(self, obj, name, *extra):
        output = self.work / name
        if name in ("hard_slice", "repeat"):
            extra = (*extra, *CALLBACK_HOST)
        _, _, sample = self.run(self.args.cc, *C_FLAGS, "-march=x86-64", "-fuse-ld=bfd",
                                *LINK_FLAGS, *self.native_runtime, *extra, obj, "-o", output,
                                measured=True)
        headers, _, _ = self.run(self.args.readelf, "-ldW", output)
        symbols, _, _ = self.run(self.args.readelf, "-sW", output)
        check_freestanding(headers, symbols)
        return output, sample

    def check_streaming_lexer(self):
        # The dead branch changes the number of tokens without growing the tape.
        counts = []
        for repeats in (1, 512 * 1024):
            source = self.file(f"lexing-{repeats}",
                               "fn small()->u32 { const if native {} else { // }\r"
                               + "{ " + "x;" * repeats + " // {{{\r\n} } return 42; }")
            output, _, _ = self.run(self.compiler, "--check", "-Dtarget=x86_64", source)
            summary = output.decode().splitlines()[-1].partition(", source ")[0]
            counts.append(summary)
        if counts[0] != counts[1]:
            raise AssertionError(f"lexer state or function IR grew with discarded tokens: {counts}")

    def check_streaming_parser(self):
        # Repeating identical bodies changes module size without growing the function arenas.
        for target in ("x86_64", "wasm32-unknown"):
            peaks = []
            for count in (1, 140):
                label = f"streaming-{count}"
                bodies = "\n".join(
                    f"fn step_{index}(x:u32)->u32 {{ return identity::<u32>(x + 1); }}"
                    for index in range(count)
                )
                source = self.file(label, bodies + "\nextern fn unused(x:u32)->u32;\n"
                                   "fn identity<t>(value:t)->t { return value; }")
                artifact = self.work / (label + (".wasm" if target == "wasm32-unknown" else ".o"))
                output, _, _ = self.run(self.compiler, f"-Dtarget={target}", source, artifact)
                telemetry = output.decode().splitlines()[-1]
                if ", node size 16 B, " not in telemetry:
                    raise AssertionError(f"unexpected instruction node size: {telemetry}")
                _, _, peak = telemetry.partition(", peak function IR ")
                peaks.append(int(peak.split(" B", 1)[0]))
                if target == "wasm32-unknown":
                    self.run(self.args.wasm_validate, artifact)
            if peaks[0] != peaks[1] or peaks[0] == 0:
                raise AssertionError(f"function IR grew with the module ({target}): {peaks}")

    def check_forward_calls(self):
        # Duplicate call edges count separately. A marked entry breaks a cycle.
        chain = "\n".join(
            f"fn step_{index}()->u32 {{ step_{index + 1}(); return step_{index + 1}(); }}"
            for index in range(96)
        )
        source = self.file("forward-calls", chain +
                           "\nrecursive fn step_96()->u32 { return step_0(); }")
        for target in ("x86_64", "wasm32-unknown"):
            self.run(self.compiler, "--check", f"-Dtarget={target}", source)

    def check_declared_import(self):
        wasm, _ = self.compile(WASM_IMPORTS, "wasm-imports", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        engine = wasmtime.Engine()
        store = wasmtime.Store(engine)
        module = wasmtime.Module.from_file(engine, str(wasm))
        observed = [(item.module, item.name) for item in module.imports]
        if ("services-é", "math.increment") not in observed or ("host", "host_increment") in observed:
            raise AssertionError(f"declared Wasm import binding was not preserved: {observed}")

        imports = []
        for item in module.imports:
            def implementation(*values, binding=(item.module, item.name)):
                if binding == ("services-é", "math.increment"):
                    return values[0] + 2
                return 0
            imports.append(wasmtime.Func(store, item.type, implementation))
        exports = wasmtime.Instance(store, module, imports).exports(store)
        if exports["main"](store) != 42:
            raise AssertionError("declared Wasm import did not execute through Wasmtime")

        native, _ = self.compile(WASM_IMPORTS, "native-imports", "x86_64")
        symbols, _, _ = self.run(self.args.readelf, "-sW", native)
        undefined = {line.split()[-1] for line in symbols.splitlines() if b" UND " in line}
        if b"math.increment" not in undefined or b"dh_host_increment" in undefined:
            raise AssertionError(f"declared native import did not use its link symbol: {sorted(undefined)!r}")
        for platform, expected in (("macos", 'callq "_math.increment"'),
                                   ("windows", 'callq "math.increment"')):
            assembly = "\n".join(translated_assembly(native.read_bytes(), 62, platform, False))
            if expected not in assembly:
                raise AssertionError(f"{platform} translation lost exact native symbol spelling")
        executable, _ = self.link(native, "native-imports-exe", ROOT / "scripts/native_import_host.c")
        self.run(executable, status=42)

        for target in ("x86_64", "wasm32-unknown"):
            artifact = self.work / f"invalid-import-{target}"
            out, err, _ = self.run(self.compiler, f"-Dtarget={target}", INVALID_WASM_IMPORT, artifact, status=1)
            diagnostic = (out + err).decode()
            if "host binding name must be valid UTF-8" not in diagnostic or artifact.exists():
                raise AssertionError(f"malformed host import name was not rejected for {target}: {diagnostic}")

    def check_compiler_failures(self):
        cases = dict(COMPILE_FAILURES)
        for name, (source, expected) in cases.items():
            input_file = self.file(name, source)
            for target in ("x86_64", "wasm32-unknown"):
                artifact = self.work / (name + ".output")
                out, err, _ = self.run(self.compiler, f"-Dtarget={target}", input_file, artifact, status=1)
                diagnostic = (out + err).decode()
                if expected not in diagnostic or "line " not in diagnostic or artifact.exists():
                    raise AssertionError(f"{name} ({target}): {diagnostic}")
        publication = self.file(
            "unavailable",
            "export fn bridge_entry(x:u32)->u32 { return x; } "
            "fn probe()->u32 { code_alloc(); return 0; }",
        )
        self.run(self.compiler, "--check", "-Dtarget=x86_64", publication)
        artifact = self.work / "unavailable.wasm"
        out, err, _ = self.run(self.compiler, "-Dtarget=wasm32-unknown", publication, artifact, status=1)
        if b"native code publication is unavailable" not in out + err or artifact.exists():
            raise AssertionError(f"capability rejection failed: {out + err!r}")

    def check_runtime_failures(self):
        for name, (source, expected) in RUNTIME_FAILURES.items():
            input_file = self.file(name, source)
            obj, _ = self.compile(input_file, name, "x86_64")
            exe, _ = self.link(obj, name)
            wasm, _ = self.compile(input_file, name, "wasm32-unknown")
            for command in ((exe,), (sys.executable, WASM_HOST, wasm)):
                out, err, _ = self.run(*command, status=70)
                if out or expected.encode() not in err:
                    raise AssertionError(f"{name}: {out!r} {err!r}")

        closed = self.file(
            "closed_lease",
            "export fn bridge_entry(x:u32)->u32 { return x; } "
            "export fn run(mode:u32)->u32 { let page = code_alloc(); "
            "code_write_stub(page, bridge_entry, 0); let lease = code_publish(page); "
            "code_unlease(lease); return code_call(lease, 0); }",
        )
        obj, _ = self.compile(closed, "closed_lease", "x86_64")
        exe, _ = self.link(obj, "closed_lease")
        out, err, _ = self.run(exe, status=70)
        if out or b"execution lease is closed" not in err:
            raise AssertionError(f"closed lease: {out!r} {err!r}")

    def check_growable_arrays(self):
        source = ROOT / "fixtures" / "growable-arrays.dew"
        obj, _ = self.compile(source, "growable-arrays", "x86_64")
        exe, _ = self.link(obj, "growable-arrays")
        wasm, _ = self.compile(source, "growable-arrays", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        for command in ((exe,), (sys.executable, WASM_HOST, wasm)):
            out, err, _ = self.run(*command, status=42)
            if out or err:
                raise AssertionError(f"unexpected array fixture output: {out!r} {err!r}")

    def check_unaligned(self):
        source = self.file(
            "unaligned",
            "record Packed(6,2) { word:u32 @ 1; } root a:Packed[2]; "
            "export fn run(mode:u32)->u32 { let id = append(a, 305419896); "
            "assert(load(a, id, word) == 305419896); emit(a, id); return 0; }",
        )
        obj, _ = self.compile(source, "unaligned", "x86_64")
        exe, _ = self.link(obj, "unaligned")
        wasm, _ = self.compile(source, "unaligned", "wasm32-unknown")
        for command in ((exe,), (sys.executable, WASM_HOST, wasm)):
            out, _, _ = self.run(*command)
            if out != bytes.fromhex("00 78 56 34 12 00"):
                raise AssertionError(f"unaligned record: {out.hex()}")

    def check_encoders(self):
        self.run(self.args.goose, "check", "compiler/check_encoders.goose")
        executable = self.work / "check-encoders"
        self.run(self.args.goose, "build", "compiler/check_encoders.goose", "-O2", "-o", executable)
        directory = self.work / "encoders"
        directory.mkdir()
        self.run(executable, directory)
        for arch, triple, flags in (
            ("x86", "x86_64", ()),
            ("riscv", "riscv64", ("-mattr=+m,-c",)),
            ("aarch64", "aarch64", ()),
        ):
            assembly = ROOT / "fixtures" / "encoders" / (arch + ".s")
            oracle = directory / (arch + "-oracle.o")
            oracle_bytes = directory / (arch + "-oracle.bin")
            self.run(self.args.llvm_mc, f"-triple={triple}", *flags, "-filetype=obj", assembly, "-o", oracle)
            self.run(self.args.llvm_objcopy, "--only-section=.text", "-O", "binary", oracle, oracle_bytes)
            actual = directory / (arch + ".bin")
            encoded, expected = actual.read_bytes(), oracle_bytes.read_bytes()
            if encoded != expected:
                raise AssertionError(f"{triple} encoder mismatch\nactual   {encoded.hex()}\nexpected {expected.hex()}")

        artifact = directory / "encoder.wasm"
        self.run(self.args.wasm_validate, artifact)
        engine = wasmtime.Engine()
        store = wasmtime.Store(engine)
        module = wasmtime.Module.from_file(engine, str(artifact))
        exports = wasmtime.Instance(store, module, []).exports(store)
        if (exports["answer"](store) != 42 or exports["memory"].size(store) != 1
                or bytes(exports["memory"].read(store, 127, 134)) != b"dewdrop"):
            raise AssertionError("standalone Wasm module exports did not match")

        destination = BUILD / "encoders"
        destination.mkdir(exist_ok=True)
        for encoded in (artifact, *(directory.glob("*.bin"))):
            if encoded.name.endswith("-oracle.bin"):
                continue
            (destination / encoded.name).write_bytes(encoded.read_bytes())

    def check_reference(self):
        native, _ = self.compile(REFERENCE, "reference", "x86_64")
        executable, _ = self.link(native, "reference")
        wasm, _ = self.compile(REFERENCE, "reference", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        for command in ((executable,), (sys.executable, WASM_HOST, wasm)):
            out, err, _ = self.run(*command, status=42)
            if out or err:
                raise AssertionError(f"unexpected reference fixture output: {out!r} {err!r}")
        self.reference_hashes = (digest(native), digest(wasm))
        return native, executable, wasm

    def check_scalars(self):
        obj, _ = self.compile(SCALARS, "scalars", "x86_64")
        exe, _ = self.link(obj, "scalars")
        wasm, _ = self.compile(SCALARS, "scalars", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        for command in ((exe,), (sys.executable, WASM_HOST, wasm)):
            out, err, _ = self.run(*command, status=42)
            if out or err:
                raise AssertionError(f"unexpected scalar fixture output: {out!r} {err!r}")
        wat, _, _ = self.run(self.args.wasm2wat, wasm)
        for name, wasm_op, x86_op in (("folded64", b"i64.mul", b"imulq"),
                                      ("folded_float", b"f64.mul", b"mulsd")):
            machine, _, _ = self.run(self.args.objdump, "-d", f"--disassemble-symbols=dw_{name}", obj)
            index = re.search(rb'\(export "' + name.encode() + rb'" \(func (\d+)\)\)', wat).group(1)
            body = wat.split(b"(func (;" + index + b";)", 1)[1].split(b"\n  (", 1)[0]
            if wasm_op in body or b"<dw_" + name.encode() + b">" not in machine or x86_op in machine:
                raise AssertionError(f"expected assembly-time folding in {name}")

        source = self.file("scalar-ffi", "extern fn mix(a:f32, b:u64, c:f64, d:i64)->f64; "
                           "pub fn main()->i32 { if mix(1.25, 18446744073709551615, 1.5, -9) == 2.75 "
                           "{ return 42; } else { return 0; } }")
        obj, _ = self.compile(source, "scalar-ffi", "x86_64")
        host = self.work / "scalar-ffi.c"
        host.write_text("#include <stdint.h>\n"
                        "double dh_mix(float a, uint64_t b, double c, int64_t d) {\n"
                        "    return b == UINT64_MAX && d == -9 ? a + c : 0.0;\n}\n")
        exe, _ = self.link(obj, "scalar-ffi", host)
        self.run(exe, status=42)

    def check_review_regressions(self):
        source = ROOT / "fixtures/review-regressions.dew"
        obj, _ = self.compile(source, "review-regressions", "x86_64")
        native, _ = self.link(obj, "review-regressions")
        wasm, _ = self.compile(source, "review-regressions", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        self.run(native, status=42)
        self.run(sys.executable, WASM_HOST, wasm, status=42)
        obj, _ = self.compile(ROOT / "fixtures/native-registers.dew", "native-registers", "x86_64")
        exe, _ = self.link(obj, "native-registers", REGISTER_HOST)
        self.run(exe, status=42)

    def check_ir_proofs(self):
        obj, _ = self.compile(IR_PROOFS, "ir-proofs", "x86_64")
        native, _ = self.link(obj, "ir-proofs")
        wasm, _ = self.compile(IR_PROOFS, "ir-proofs", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        self.run(native, status=42)
        self.run(sys.executable, WASM_HOST, wasm, status=42)
        wat, _, _ = self.run(self.args.wasm2wat, wasm)
        trap = re.search(rb'\(import "rt" "numeric_trap" \(func \(;(\d+);\)', wat).group(1)

        def wasm_body(name):
            index = re.search(rb'\(export "' + name.encode() + rb'" \(func (\d+)\)\)', wat).group(1)
            return wat.split(b"(func (;" + index + b";)", 1)[1].split(b"\n  (", 1)[0]

        def native_body(name):
            body, _, _ = self.run(self.args.objdump, "-dr", f"--disassemble-symbols=dw_{name}", obj)
            if b"<dw_" + name.encode() + b">" not in body:
                raise AssertionError(f"missing native function {name}")
            return body

        for name, guards in (("literal", 0), ("joined", 2), ("phi_join", 2), ("conditional", 0)):
            if wasm_body(name).count(b"call " + trap + b"\n") != guards:
                raise AssertionError(f"Wasm guard elimination mismatch in {name}")
            if native_body(name).count(b"dd_numeric_trap") != guards:
                raise AssertionError(f"native guard elimination mismatch in {name}")
        if wasm_body("joined").count(b"i32.div_u") != 1 or native_body("joined").count(b"divl") != 1:
            raise AssertionError("the unused quotient must disappear while its guard stays")
        if b"call " + trap + b"\n" in wasm_body("literal") or b"load" in wasm_body("literal"):
            raise AssertionError("literal guard and read must fold together")
        if b"dd_numeric_trap" in native_body("byte_at"):
            raise AssertionError("dominating null and bounds branches must cover byte_at")
        if b"dd_power64" in native_body("dead_power"):
            raise AssertionError("unused unsigned power must disappear")
        record = native_body("record_check")
        if b"dd_check" in record or record.count(b"dd_field_address") != 3:
            raise AssertionError("fresh record IDs must reuse the reservation and retain native address validation")
        if b"i32.load" in wasm_body("record_check"):
            raise AssertionError("fresh record fields must forward from their verified initialization")
        if b"dd_mark" in native_body("scratchless") or b"dd_restore" in native_body("scratchless"):
            raise AssertionError("private scratch-free function retained bookkeeping")
        if b"dd_mark" not in native_body("needs_scratch"):
            raise AssertionError("allocation must retain its scratch frame")
        if b"dd_mark" not in native_body("literal"):
            raise AssertionError("export must retain its runtime entry validation")

        source = self.file("dead-static-data", 'pub fn main()->u32 { b"*" .len; return 42; }')
        module, _ = self.compile(source, "dead-static-data", "wasm32-unknown")
        self.run(self.args.wasm_validate, module)
        wat, _, _ = self.run(self.args.wasm2wat, module)
        if b"(data" in wat or b"(memory (;1;)" in wat:
            raise AssertionError("dead literal data retained a Wasm section or memory")

        source = self.file("rounded",
                           "fn dynamic(a:F64,b:F64)->F64 { a + b }\n"
                           "fn folded()->F64 { 1.0 + 1.1102230246251565e-16 }\n"
                           "pub fn main()->I32 { "
                           "if dynamic(1.0, 1.1102230246251565e-16) == folded() { 42 } else { 19 } }")
        obj, _ = self.compile(source, "rounded", "x86_64")
        rounding = self.work / "rounding.c"
        rounding.write_text("#include <xmmintrin.h>\n"
                            "void dh_before_run(void) {\n"
                            "    _MM_SET_ROUNDING_MODE(_MM_ROUND_UP);\n}\n")
        native, _ = self.link(obj, "rounding", rounding)
        self.run(native, status=42)

    def check_ir_pruning(self):
        obj, _ = self.compile(IR_PRUNING, "ir-pruning", "x86_64")
        native, _ = self.link(obj, "ir-pruning")
        wasm, _ = self.compile(IR_PRUNING, "ir-pruning", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        self.run(native, status=42)
        self.run(sys.executable, WASM_HOST, wasm, status=42)
        wat, _, _ = self.run(self.args.wasm2wat, wasm)

        def wasm_body(index):
            return wat.split(b"(func (;" + index + b";)", 1)[1].split(b"\n  (", 1)[0]

        def exported(name):
            return wasm_body(re.search(rb'\(export "' + name + rb'" \(func (\d+)\)\)', wat).group(1))

        def runtime_index(name):
            return re.search(rb'\(import "rt" "' + name + rb'" \(func \(;(\d+);\)', wat).group(1)

        def native_body(name):
            body, _, _ = self.run(self.args.objdump, "-dr", f"--disassemble-symbols=dw_{name}", obj)
            return body

        allocation = rb"i32.const (\d+)\s+i32.const 0\s+call " + runtime_index(b"object") + rb"\n"
        stores = b"call " + runtime_index(b"set") + b"\n"
        for name, words in ((b"packed", b"0"), (b"copied", b"3")):
            body = exported(name)
            if re.search(allocation, body).group(1) != words or body.count(stores) != int(words):
                raise AssertionError(f"unexpected Wasm field layout in {name!r}")
            if native_body(name.decode()).count(b"dd_set") != int(words):
                raise AssertionError(f"unexpected native field stores in {name!r}")
        if b"i32.const 17" in exported(b"loop_live") or b"$0x11" in native_body("loop_live"):
            raise AssertionError("an unobservable loop argument still feeds its own update")
        caller = exported(b"private_call")
        callee = re.findall(rb"\bcall (\d+)\n", caller)[-2]  # Last call restores the exported frame.
        if b"(param i32 f64)" not in wasm_body(callee):
            raise AssertionError("private Wasm signature still contains dead parameters")
        if b"(param f64 i32)" not in exported(b"fixed_signature"):
            raise AssertionError("an unused exported parameter changed the public ABI")
        if caller.count(b"f64.const") != 1 or b"i32.div_u" in caller:
            raise AssertionError("pure computations for discarded arguments were emitted")
        if b"dd_numeric_trap" not in native_body("private_call"):
            raise AssertionError("argument evaluation lost its division guard")
        trap = b"call " + runtime_index(b"numeric_trap") + b"\n"
        for name in (b"constant_edge", b"equal_phi", b"nonnull_phi", b"gufa_branch"):
            if trap in exported(name) or b"dd_numeric_trap" in native_body(name.decode()):
                raise AssertionError(f"flow analysis retained a dead trap in {name!r}")
        if b"br_table" in exported(b"constant_edge"):
            raise AssertionError("straight-line Wasm still has a dispatcher")
        if b"dd_numeric_trap" in native_body("gufa_leaf"):
            raise AssertionError("scalar parameter facts stopped at the forwarder")
        loads = b"call " + runtime_index(b"get") + b"\n"
        if loads in exported(b"separate_allocations") or stores in exported(b"separate_allocations"):
            raise AssertionError("independent allocation sites did not forward their field values")
        for name in (b"equal_return", b"identity_diamond"):
            body = exported(name)
            if any(op in body for op in (b"br_table", b"i32.add", b"i32.or")):
                raise AssertionError(f"dead phi or arithmetic retained in {name!r}")
        if not re.search(rb"call \d+\s+drop", exported(b"return_known_result")):
            raise AssertionError("known result was not rematerialized after its effectful call")
        if not re.search(rb"call.*\n.*dw_effectful_constant", native_body("return_known_result")):
            raise AssertionError("effectful call lost while rematerializing its result")
        for name in (b"common_product", b"common_constant"):
            if exported(name).count(b"i32.mul") != 1 or native_body(name.decode()).count(b"imull") != 1:
                raise AssertionError(f"local CSE retained duplicate products in {name!r}")
        for name, ty in ((b"narrow_div_rem", b"i32"), (b"wide_div_rem", b"i64")):
            body = exported(name)
            if ty + b".shr_u" not in body or ty + b".and" not in body or b".div_" in body or b".rem_" in body:
                raise AssertionError(f"unsigned division and remainder did not simplify in {name!r}")
            if re.search(rb"\bdiv[lq]\b", native_body(name.decode())):
                raise AssertionError(f"native unsigned division did not simplify in {name!r}")
        if exported(b"checked_join").count(trap) != 1 or native_body("checked_join").count(b"dd_numeric_trap") != 1:
            raise AssertionError("non-executable predecessor prevented the guard proof")

    def check_ssa_followups(self):
        obj, _ = self.compile(SSA_FOLLOWUPS, "ssa-followups", "x86_64")
        native, _ = self.link(obj, "ssa-followups")
        wasm, _ = self.compile(SSA_FOLLOWUPS, "ssa-followups", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        self.run(native, status=42)
        self.run(sys.executable, WASM_HOST, wasm, status=42)
        wat, _, _ = self.run(self.args.wasm2wat, wasm)
        if b"never_required" in wat or b"never_required" in obj.read_bytes() or b"never_called" in obj.read_bytes():
            raise AssertionError("dead private code or its host dependency survived module DCE")

        def wasm_body(index):
            return wat.split(b"(func (;" + index + b";)", 1)[1].split(b"\n  (", 1)[0]

        def exported(name):
            index = re.search(rb'\(export "' + name + rb'" \(func (\d+)\)\)', wat).group(1)
            return wasm_body(index)

        def native_body(name):
            body, _, _ = self.run(self.args.objdump, "-dr", f"--disassemble-symbols=dw_{name}", obj)
            return body

        forwarded = re.findall(rb"\bcall (\d+)\n", exported(b"forwarding"))[-2]
        if b"(param" in wasm_body(forwarded):
            raise AssertionError("the forwarding routine retained a transitively dead argument")
        if b"br_table" in exported(b"inferred_result") or b"i32.eq" in exported(b"inferred_result"):
            raise AssertionError("arithmetic constant propagation stopped at a private call")
        if b"select" not in exported(b"choose") or b"br_table" in exported(b"choose"):
            raise AssertionError("a pure value diamond still uses a dispatcher")
        chain = exported(b"stack_chain")
        if b"(local i32)" not in chain or chain.count(b"local.set") != 1:
            raise AssertionError("the arithmetic chain did not stay on the operand stack")
        reuse = exported(b"reused_local")
        slots = re.findall(rb"local.set (\d+)", reuse)
        if b"(local i32 i32)" not in reuse or len(slots) != 3 or slots[1] != slots[2]:
            raise AssertionError("the two nonoverlapping arithmetic values did not reuse a local")
        if exported(b"dominated_product").count(b"i32.mul") != 1 or native_body("dominated_product").count(b"imull") != 1:
            raise AssertionError("CSE missed a dominating product")
        if b"dd_numeric_trap" in native_body("shift_bounds"):
            raise AssertionError("the shifted index's known bits did not discharge its bounds check")
        if b"dd_numeric_trap" in native_body("offset_bounds"):
            raise AssertionError("the dominating branch did not discharge the offset bounds check")

    def check_abi_and_decimal_followups(self):
        source = self.file(
            "bool-abi",
            "extern fn read_flag()->Bool; extern fn pass_flag()->I32; "
            "export fn decode(flag:Bool)->I32 { if flag { 1i32 } else { 42i32 } } "
            "pub fn main()->I32 { if !read_flag() && pass_flag() == 42i32 { 42i32 } else { 0i32 } }",
        )
        obj, _ = self.compile(source, "bool-abi", "x86_64")
        host = self.work / "bool-abi.S"
        host.write_text(
            ".text\n.globl dh_read_flag\ndh_read_flag: movl $256, %eax\nret\n"
            ".globl dh_pass_flag\ndh_pass_flag: movl $256, %edi\njmp dw_decode\n"
            '.section .note.GNU-stack,"",@progbits\n'
        )
        executable, _ = self.link(obj, "bool-abi", host)
        self.run(executable, status=42)

        large = "0." + "0" * 999_999 + "1e1000000"
        sticky = "1.00000000000000011102230246251565404236316680908203125" + "0" * 800 + "1"
        source = self.file(
            "decimal-cancellation",
            f"pub fn main()->I32 {{ if {large}f32 == 1.0f32 && {large}f64 == 1.0f64 && "
            f"{sticky}f64 == 1.0000000000000002f64 {{ 42i32 }} else {{ 0i32 }} }}",
        )
        obj, _ = self.compile(source, "decimal-cancellation", "x86_64")
        native, _ = self.link(obj, "decimal-cancellation")
        wasm, _ = self.compile(source, "decimal-cancellation", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        self.run(native, status=42)
        self.run(sys.executable, WASM_HOST, wasm, status=42)

    def check_simd_and_loops(self):
        obj, _ = self.compile(SIMD_LOOPS, "simd-loops", "x86_64")
        native, _ = self.link(obj, "simd-loops")
        wasm, _ = self.compile(SIMD_LOOPS, "simd-loops", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        self.run(native, status=42)
        self.run(sys.executable, WASM_HOST, wasm, status=42)
        wat, _, _ = self.run(self.args.wasm2wat, wasm)
        disassembly, _, _ = self.run(self.args.objdump, "-dr", obj)
        for op in (b"i32x4.mul", b"i32x4.add", b"i32x4.sub", b"i16x8.extadd_pairwise_i8x16_u", b"v128.load"):
            if op not in wat:
                raise AssertionError(f"missing Wasm SIMD opcode {op!r}")
        for op in (b"pmuludq", b"paddd", b"psubd", b"psadbw", b"movdqu"):
            if op not in disassembly:
                raise AssertionError(f"missing native SSE2 opcode {op!r}")
        index = re.search(rb'\(export "unrolled" \(func (\d+)\)\)', wat).group(1)
        body = wat.split(b"(func (;" + index + b";)", 1)[1].split(b"\n  (", 1)[0]
        if b"br_table" in body or b"loop" in body or body.count(b"i32.mul") != 4:
            raise AssertionError("small counted loop did not unroll into four iterations")
        body, _, _ = self.run(self.args.objdump, "-dr", "--disassemble-symbols=dw_unrolled", obj)
        if re.search(rb"\bj[a-z]+\s", body) or body.count(b"imull") != 4:
            raise AssertionError("native counted loop retained the backedge or lost an iteration")
        index = re.search(rb'\(export "vector_loop" \(func (\d+)\)\)', wat).group(1)
        body = wat.split(b"(func (;" + index + b";)", 1)[1].split(b"\n  (", 1)[0]
        if b"br_table" in body or b"loop" not in body:
            raise AssertionError("a reducible loop still uses the dispatcher")
        xor_body, _, _ = self.run(self.args.objdump, "-d", "--disassemble-symbols=dw_xor_bytes", obj)
        if b"pxor" not in xor_body or b"v128.xor" not in wat:
            raise AssertionError("the byte XOR loop with a precomputed length did not vectorize")

    def check_simd_lanes(self):
        obj, _ = self.compile(SIMD_LANES, "simd-lanes", "x86_64")
        native, _ = self.link(obj, "simd-lanes")
        wasm, _ = self.compile(SIMD_LANES, "simd-lanes", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        self.run(native, status=42)
        self.run(sys.executable, WASM_HOST, wasm, status=42)
        wat, _, _ = self.run(self.args.wasm2wat, wasm)
        double = re.search(rb'\(export "double_lane" \(func (\d+)\)\)', wat).group(1)

        def body(index):
            return wat.split(b"(func (;" + index + b";)", 1)[1].split(b"\n  (", 1)[0]

        viewed = re.findall(rb"\bcall (\d+)\n", body(double))[-2]
        if re.sub(rb"^.*?\n", b"", body(viewed), count=1).split() != [b"local.get", b"0", b"return)"]:
            raise AssertionError("a V128-to-F64x2 view did not lower as a plain value return")
        for op in (b"f64x2.div", b"f32x4.replace_lane", b"i16x8.extract_lane_u", b"i8x16.extract_lane_s", b"i64x2.mul"):
            if op not in wat:
                raise AssertionError(f"missing typed SIMD instruction: {op!r}")

        fp16, _ = self.compile(SIMD_FP16, "simd-fp16", "wasm32-unknown-fp16")
        self.run(self.compiler, "--check", "-Dtarget=wasm32-unknown-fp16", SIMD_FP16)
        contents = fp16.read_bytes()
        # 0x120..0x122: lane operations. 0x13d..0x140: arithmetic.
        for opcode in (0x120, 0x121, 0x122, 0x13D, 0x13E, 0x13F, 0x140):
            if bytes((0xFD, (opcode & 127) | 128, opcode >> 7)) not in contents:
                raise AssertionError(f"missing Wasm FP16 proposal opcode {opcode:#x}")
        x64_half, _ = self.compile(SIMD_FP16, "simd-fp16-x64", "x86_64-fp16")
        encoded, _, _ = self.run(self.args.objdump, "-d", x64_half)
        for op in (b"vaddph", b"vsubph", b"vmulph", b"vdivph", b"vcvtss2sh", b"vcvtsh2ss"):
            if op not in encoded:
                raise AssertionError(f"missing x86-64 FP16 instruction {op!r}")
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.is_file() and { "avx512_fp16", "avx512vl" } <= set(cpuinfo.read_text().split()):
            exe, _ = self.link(x64_half, "simd-fp16-x64")
            self.run(exe, status=42)
        node = shutil.which("node")
        if node:
            options, _, _ = self.run(node, "--v8-options")
            if b"--experimental-wasm-fp16" in options:
                self.run(node, "--experimental-wasm-fp16", "-e", """
                    const m = new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]));
                    const e = new WebAssembly.Instance(m, {rt: {mark: () => 0, restore: () => 0}}).exports;
                    if (e.half_math(1.5) !== 2.5 ||
                        e.half_round(1 + 2**-11) !== 1 ||
                        e.half_round(1 + 3 * 2**-12) !== 1 + 2**-10) process.exit(1);
                """, fp16)

    def suite(self):
        self.run(self.args.goose, "check", "compiler/dewdrop.goose")
        if self.args.reuse_compiler:
            shutil.copy2(self.args.reuse_compiler, self.compiler)
            compiler_build = None
        else:
            _, _, compiler_build = self.run(
                self.args.goose, "build", "compiler/dewdrop.goose", "-O2", "-o", self.compiler,
                measured=True,
            )
        self.args.runtime_bootstrap = self.compiler
        self.args.runtime_dew = None
        self.args.compiler_host = False
        self.args.vectors_enabled = "true"
        self.native_runtime = linux_objects(self.args, self.work, "x86_64")
        obj, native_emit = self.compile(FIXTURE, "hard_slice", "x86_64")
        exe, native_link = self.link(obj, "hard_slice")
        wasm, wasm_emit = self.compile(FIXTURE, "hard_slice", "wasm32-unknown")
        self.run(self.args.wasm_validate, wasm)
        wat, _, _ = self.run(self.args.wasm2wat, wasm)
        if b"(memory (;1;)" not in wat or b"i32.store 1 offset=12 align=1" not in wat:
            raise AssertionError("expected a statically selected second Wasm memory")
        machine, _, _ = self.run(self.args.objdump, "-dr", obj)
        symbols, _, _ = self.run(self.args.readelf, "-sW", exe)
        for spelling in (b"R_X86_64_PLT32", b"dd_field_address", b"%r12d", b"movzwl"):
            if spelling not in machine:
                raise AssertionError(f"missing native decoder evidence {spelling!r}")
        for symbol in (b"dw_run", b"dw_on_event", b"dw_bridge_entry"):
            record = next(line.split() for line in symbols.splitlines() if line.split()[-1:] == [symbol])
            if int(record[1], 16) % 16 or record[3:5] != [b"FUNC", b"GLOBAL"]:
                raise AssertionError(f"invalid linked symbol placement {record!r}")

        expected = bytes.fromhex((ROOT / "fixtures/hard_slice.hex").read_text())
        native = (exe,)
        portable = (sys.executable, WASM_HOST, wasm)
        for label, command in (("native", native), ("Wasm", portable)):
            warm, error, _ = self.run(*command, "--stats")
            if warm != expected:
                raise AssertionError(f"{label} portable bytes: {warm.hex()}")
            self.output.append(f"- {label} storage. {error.decode().strip()}.")
            samples = []
            for _ in range(5):
                data, _, sample = self.run(*command, measured=True)
                if data != expected:
                    raise AssertionError(f"{label} output changed between runs")
                samples.append(sample)
            self.stats.append(
                (f"{label} process including startup", statistics.median(s[0] for s in samples),
                 max(s[1] for s in samples))
            )
        self.check_encoders()
        self.check_streaming_lexer()
        self.check_streaming_parser()
        self.check_forward_calls()
        self.check_declared_import()
        reference = self.check_reference()
        self.check_review_regressions()
        self.check_scalars()
        self.check_ir_proofs()
        self.check_ir_pruning()
        self.check_ssa_followups()
        self.check_abi_and_decimal_followups()
        self.check_simd_and_loops()
        self.check_simd_lanes()
        self.check_unaligned()
        self.check_growable_arrays()
        self.check_compiler_failures()
        self.check_runtime_failures()

        for command, diagnostic in (
            (native + ("trap",), b"assertion failed"),
            (native + ("callback-trap",), b"assertion failed"),
            (portable + ("--trap", 1), b"cannot reuse a trapped context"),
            (portable + ("--trap", 2), b"cannot reuse a trapped context"),
        ):
            out, err, _ = self.run(*command, status=70)
            if out or diagnostic not in err:
                raise AssertionError(f"trap output did not match: {out!r} {err!r}")

        rebuilt = self.work / "dewdrop-rebuilt"
        _, _, rebuilt_build = self.run(
            self.args.goose, "build", "compiler/dewdrop.goose", "-O2", "-o", rebuilt,
            measured=compiler_build is None,
        )
        if compiler_build is None:
            compiler_build = rebuilt_build
        obj_again, _ = self.compile(FIXTURE, "repeat", "x86_64", rebuilt)
        exe_again, _ = self.link(obj_again, "repeat")
        wasm_again, _ = self.compile(FIXTURE, "repeat", "wasm32-unknown", rebuilt)
        repeated = [(obj, obj_again), (exe, exe_again), (wasm, wasm_again)]
        cross_objects = {}
        for target in BOOTSTRAP_NATIVE_TARGETS:
            if target == "x86_64":
                continue
            original, _ = self.compile(FIXTURE, f"hard_slice-{target}", target)
            repeat, _ = self.compile(FIXTURE, f"repeat-{target}", target, rebuilt)
            repeated.append((original, repeat))
            cross_objects[target] = original
        for original, repeat in repeated:
            if original.read_bytes() != repeat.read_bytes():
                raise AssertionError(f"{original.name} is not reproducible")
        self.hashes = {
            "Compiler": digest(self.compiler),
            "Native object": digest(obj),
            "AArch64 object": digest(cross_objects["aarch64"]),
            "RV64 object": digest(cross_objects["riscv64"]),
            "Linked ELF": digest(exe),
            "Wasm module": digest(wasm),
            "Portable output": hashlib.sha256(expected).hexdigest(),
        }
        self.stats[:0] = [
            ("Goose compiler build", *compiler_build),
            ("Native emission", *native_emit),
            ("Native link including checker host compilation", *native_link),
            ("Native emission plus link", native_emit[0] + native_link[0], max(native_emit[1], native_link[1])),
            ("Wasm emission", *wasm_emit),
        ]
        self.results = {
            "H01 Layout": "48 golden bytes and an unaligned fixture matched independently on both targets.",
            "H02 Tape growth": "Both roots crossed page boundaries. Saved IDs and the borrowed field remained valid.",
            "H03 Value argument": "Callee mutation left the original array at 7.",
            "H04 Dynamic result": "The caller read the returned struct member after callee cleanup.",
            "H05 Overlap": "The a = transform(a) result preserved both old-input reads.",
            "H06 Real callback": "Native host and Wasmtime import reentered exported Dewdrop code.",
            "H07 Callback ownership": "The outer tape reached 8,195 records. The host checked scratch and depth before and after each entry.",
            "H08 Nested entry": "The nested call returned 41, the outer call returned 42, and the final depth was zero.",
            "H09 Native publication": "The RX stub called the AoT bridge entry and returned 42. Write and release attempts during its lease were rejected. A closed lease could not run.",
            "H10 ABI": "llvm-objdump decoded the object. Native assembly checked six preserved registers and stack alignment. Six-argument source and foreign calls and cyclic edge copies ran correctly.",
            "H11 Capability and entry rejection": "Wasm rejected active code-page operations. Both gates rejected idle, unmarked, and replayed entry. Native also rejected a real foreign thread.",
            "H12 Ownership rejection": "Both compiler profiles rejected a returned tape borrow and a cross-agent owner reference.",
            "H13 Exhaustion and overflow": "Both profiles rejected a maximal ID, expired references, invalid array indexes, and exhausted root and scratch capacity. Independent arrays grew past 75,000 elements with live references.",
            "H14 Trap handling": "Top-level and callback traps produced zero output. Native exited with 70 and Wasmtime refused a second invocation.",
            "H15 Parser and SSA": "Both verified forward calls, nested control, break/continue, simultaneous edge copies, dominance, and effect order. Invalid forms reported source locations.",
            "H16 Repeatability": "Two independent compiler builds emitted identical x86-64, AArch64, and RV64 ELF objects, linked x86-64 executables, and Wasm modules. Portable fixture bytes matched both executed targets.",
        }
        # Persist the primary artifacts outside the temporary checking directory.
        for original in (self.compiler, obj, exe, wasm, *reference):
            output = BUILD / original.name
            output.write_bytes(original.read_bytes())
            output.chmod(original.stat().st_mode & 0o777)

    def report(self):
        version = self.run(self.args.goose, "--version")[0].decode().strip()
        compiler = self.run(self.args.cc, "--version")[0].decode().splitlines()[0]
        linker = self.run("ld.bfd", "--version")[0].decode().splitlines()[0]
        validator = self.run(self.args.wasm_validate, "--version")[0].decode().strip()
        decoder = self.run(self.args.objdump, "--version")[0].decode().splitlines()[1].strip()
        revision = self.run("git", "rev-parse", "HEAD")[0].decode().strip()
        names = self.run("git", "ls-files", "-z")[0].decode().split("\0")
        files = [ROOT / name for name in names if name]
        tree = hashlib.sha256()
        for path in files:
            relative = str(path.relative_to(ROOT)).encode()
            if path.is_file():
                mode = path.stat().st_mode & 0o777
                tree.update(relative + b"\0" + f"{mode:o}".encode() + b"\0" + path.read_bytes())
            else:
                tree.update(relative + b"\0missing\0")
        dirty = bool(self.run("git", "status", "--porcelain", "--untracked-files=all")[0])
        platform_cpu = next(
            line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("model name")
        )
        content = [
            "# Dewdrop checker report", "",
            f"- Git base revision `{revision}`.",
            f"- Working tree `{'dirty' if dirty else 'clean'}`.",
            f"- Source input SHA-256 `{tree.hexdigest()}`.",
            f"- Host {platform.system()} {platform.release()} {platform.machine()}, {platform_cpu}.",
            f"- Compiler bootstrap `{version}`, release build with `-O2`.",
            f"- Libc-free native Linux x86-64 System V ELF64, base ISA, `{compiler}`, `{linker}`, `{decoder}`.",
            f"- Wasm multi-memory memory32, WABT `{validator}`, "
            f"Wasmtime `{importlib.metadata.version('wasmtime')}`, Python `{platform.python_version()}`.",
            "- Both guest profiles omit threads, shared capabilities, and blocking waits. Native code-page publication applies to Linux only.",
            "", "| Case | Result | Evidence |", "| --- | --- | --- |",
        ]
        for case, result in self.results.items():
            content.append(f"| {case} | Pass | {result} |")
        content.extend([
            "", "## Encoder checks", "",
            "The x86-64, RV64IM, and AArch64 instruction bytes match LLVM's assembler. "
            "Rejected operands and out-of-range fixups preserve the output buffer. "
            "WABT validated the standalone Wasm module, and its exported function returned 42 "
            "in Wasmtime with the expected memory size.",
            "", "## Reference Dew syntax", "",
            "The reference-syntax fixture returned 42 on Linux x86-64 and Wasmtime. "
            "It exercises generic and recursive ADTs, named and mutable structs, "
            "inherent methods, nested products, arrays, short-circuit expressions, guarded and "
            "alternative patterns, branch-local bindings, generic calls, and checked recursion.",
            "", f"- Reference ELF object SHA-256 `{self.reference_hashes[0]}`.",
            f"- Reference Wasm module SHA-256 `{self.reference_hashes[1]}`.",
            "", "## Baseline", "",
            "Execution samples include launch and host work. The table gives the median elapsed time and maximum process peak RSS over five runs after one warmup. Each build row is one sample. The fixture establishes no production performance threshold.",
            "", "| Work | Wall time | Peak RSS |", "| --- | ---: | ---: |",
        ])
        for name, elapsed, rss in self.stats:
            content.append(f"| {name} | {elapsed * 1000:.2f} ms | {rss} KiB |")
        content.extend(["", *self.output, "", "## Artifact fingerprints", ""])
        for name, value in self.hashes.items():
            content.append(f"- {name} SHA-256 `{value}`.")
        content.extend(["", "## Commands", "", "```sh", *dict.fromkeys(self.commands), "```", ""])
        return "\n".join(content)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--goose", default="goose")
    parser.add_argument("--cc", default="gcc")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--wasm-validate", default="wasm-validate")
    parser.add_argument("--wasm2wat", default="wasm2wat")
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--readelf", default="readelf")
    parser.add_argument("--llvm-mc", default="llvm-mc")
    parser.add_argument("--llvm-objcopy", default="llvm-objcopy")
    parser.add_argument("--reuse-compiler", type=Path,
                        help="reuse a prebuilt Goose bootstrap compiler for the first pass and still verify a fresh rebuild")
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dewdrop-check-", dir=BUILD) as directory:
        checker = Checker(args, Path(directory))
        checker.suite()
        report = BUILD / "checker-report.md"
        report.write_text(checker.report())
        print(f"Encoder checks, H01–H16, and the reference syntax fixture passed. Report written to {report}")


if __name__ == "__main__":
    main()
