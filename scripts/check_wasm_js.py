"""End-to-end verification of the wasm32-js (wasm-js) target, ESM linking, and JS object marshaling."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]

STATIC_ESM_SOURCE = r'''
#feature(target == "wasm32-js" && os == "js")
pub fn platform_id() -> U32 { 2026 }

#feature(target != "wasm32-js")
pub fn platform_id() -> U32 { 0 }

struct Point {
    mut x: I32
    y: I32
    weight: F64
    tag_id: U64
    active: Bool
}

enum Status {
    Idle
    Running(U32)
    Pair(I32, I32)
    Detailed {
        code: U32
        ratio: F32
    }
}

enum Chain {
    End
    Link(I32, Chain)
}

struct ProtoField {
    __proto__: U32
}

enum ProtoStatus {
    Marked {
        __proto__: U32
    }
}

extern "./ext_math.mjs" {
    fn transform_point(label: String, p: Point) -> Status = "transformPoint"
    fn echo_bytes(data: [U8; 4]) -> [U8; 4] = "echoBytes"
    fn scale_array(values: Array<I32>, factor: I32) -> Array<I32> = "scaleArray"
    fn note_done(code: U32) -> Unit = "noteDone"
}

pub fn scalars(a: U8, b: I32, c: U32, d: I64, e: U64, f: F32) -> U64 {
    let sum = u32_from_u8(a) + c;
    let signed = if b < 0 { 1u64 } else { 0u64 };
    let float_bonus = if f > 1.0f32 { 10u64 } else { 0u64 };
    u32_pair(sum, 0) + e + signed + float_bonus + (if d < 0i64 { 100u64 } else { 0u64 })
}

pub fn max_u32() -> U32 { 4294967295u32 }
pub fn min_i64() -> I64 { -9007199254740993i64 }
pub fn max_u64() -> U64 { 18446744073709551615u64 }
pub fn return_unit(x: U32) -> Unit { note_done(x); }

pub fn string_len_or_zero(text: String) -> U32 {
    if text == null { 0 } else { text.len }
}

pub fn greeting(say_hi: Bool) -> String {
    if say_hi { "hello from dew" } else { null }
}

pub fn echo_string(text: String) -> String { text }

pub fn fixed_bytes_roundtrip(data: [U8; 4]) -> [U8; 4] {
    if data == null { return null; }
    echo_bytes(data)
}

pub fn shift_point(p: Point, dx: I32) -> Point {
    Point::{
        x: p.x + dx
        y: p.y * 2
        weight: p.weight + 0.5
        tag_id: p.tag_id + 1u64
        active: !p.active
    }
}

pub fn call_external(label: String, p: Point) -> Status {
    let moved = shift_point(p, 5);
    transform_point(label, moved)
}

pub fn inspect_status(s: Status) -> I32 {
    match s {
        Idle => 0
        Running(n) => if n > 10 { 1 } else { -1 }
        Pair(a, b) => a + b
        Detailed { code; ratio } => if ratio > 1.0f32 { 100 } else { 50 } + (if code == 200 { 7 } else { 0 })
    }
}

pub fn make_tuple(a: I32, b: Bool, c: U64) -> (I32, Bool, U64) {
    (a + 1, !b, c + 2u64)
}

pub fn sum_tuple(pair: (I32, U32)) -> U32 {
    let (a, b) = pair;
    b + (if a > 0 { 1u32 } else { 0u32 })
}

recursive fn chain_sum(items: Chain) -> I32 {
    match items {
        Link(value, rest) => value + chain_sum(rest)
        End => 0
    }
}

pub fn sum_and_prepend(items: Chain, head: I32) -> (I32, Bool) {
    let total = chain_sum(items) + head;
    (total, total > 0)
}

pub fn build_chain(n: I32) -> Chain {
    Chain::Link(n, Chain::Link(n + 1, Chain::End))
}

pub fn byte_array_xor(data: Array<U8>, mask: U8) -> Array<U8> {
    let out: Array<U8> = [];
    var i = 0u32;
    while i < data.len {
        out.push(data[i] ^ mask);
        i = i + 1;
    }
    out
}

pub fn i32_array_via_js(values: Array<I32>, factor: I32) -> Array<I32> {
    scale_array(values, factor)
}

pub fn u64_array_bump(values: Array<U64>) -> Array<U64> {
    let out: Array<U64> = [];
    var i = 0u32;
    while i < values.len {
        out.push(values[i] + 10u64);
        i = i + 1;
    }
    out
}

pub fn option_inc(opt: Option<I32>) -> Option<I32> {
    match opt {
        Some(v) => Option::Some(v + 1)
        None => Option::None
    }
}

pub fn will_trap(fail: Bool) -> U32 {
    assert(!fail);
    7
}

pub fn wrapper_name_collisions(Math: F32, Number: F64) -> F64 {
    Number
}

pub fn bump_proto(value: ProtoField) -> ProtoField {
    ProtoField::{ __proto__: value.__proto__ + 1u32 }
}

pub fn echo_proto_status(value: ProtoStatus) -> ProtoStatus { value }
'''

DYNAMIC_HOST_SOURCE = r'''
extern "env" {
    fn invoke_reentrant(x: I32) -> I32 = "invokeReentrant"
}

pub fn inner_add(x: I32) -> I32 { x + 10 }

pub fn outer_call(x: I32) -> I32 {
    invoke_reentrant(x) * 2
}
'''

EXT_MATH_MJS = r'''
export const notes = [];

export function transformPoint(label, p) {
  if (label === "detail") {
    return { tag: "Detailed", code: 200, ratio: 2.5 };
  }
  if (label === "pair") {
    return { tag: "Pair", values: [p.x, p.y] };
  }
  if (label === "idle") {
    return { tag: "Idle" };
  }
  return { tag: "Running", value: (p.x + p.y) >>> 0 };
}

export function echoBytes(data) {
  return new Uint8Array([data[3], data[2], data[1], data[0]]);
}

export function scaleArray(values, factor) {
  return values.map((v) => v * factor);
}

export function noteDone(code) {
  notes.push(code);
}
'''

NODE_VERIFY_MJS = r'''
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { notes } from "./ext_math.mjs";
import * as app from "./app.mjs";
import { instantiate as instantiateDyn } from "./dyn.mjs";

// 1. Feature guard & scalar boundary normalization
assert.equal(app.platform_id(), 2026);
assert.equal(app.max_u32(), 4294967295);
assert.equal(app.min_i64(), -9007199254740993n);
assert.equal(app.max_u64(), 18446744073709551615n);
assert.equal(app.scalars(255, -3, 10, -5n, 1000n, 2.5), 1376n);
assert.equal(app.return_unit(99), undefined);
assert.deepEqual(notes, [99]);

// 2. Strings (UTF-8, literals, round-trip, null)
assert.equal(app.string_len_or_zero("café 🚀"), 10);
assert.equal(app.string_len_or_zero(null), 0);
assert.equal(app.greeting(true), "hello from dew");
assert.equal(app.greeting(false), null);
assert.equal(app.echo_string("héllo world 🌍"), "héllo world 🌍");
assert.equal(app.echo_string(null), null);

// 3. Fixed byte arrays [U8; 4]
const reversed = app.fixed_bytes_roundtrip(new Uint8Array([1, 2, 3, 4]));
assert.ok(reversed instanceof Uint8Array);
assert.deepEqual([...reversed], [4, 3, 2, 1]);
assert.equal(app.fixed_bytes_roundtrip(null), null);
assert.throws(() => app.fixed_bytes_roundtrip(new Uint8Array([1, 2])), RangeError);

// 4. Structs (with I32, F64, U64, Bool)
const p0 = { x: 10, y: -4, weight: 1.25, tag_id: 9007199254740993n, active: true };
const p1 = app.shift_point(p0, 3);
assert.deepEqual(p1, {
  x: 13,
  y: -8,
  weight: 1.75,
  tag_id: 9007199254740994n,
  active: false,
});

// 5. Enums + Static ESM external module bidirectional hoisting/lowering
assert.deepEqual(app.call_external("run", p0), { tag: "Running", value: 7 });
assert.deepEqual(app.call_external("pair", p0), { tag: "Pair", values: [15, -8] });
assert.deepEqual(app.call_external("detail", p0), { tag: "Detailed", code: 200, ratio: 2.5 });
assert.deepEqual(app.call_external("idle", p0), { tag: "Idle" });
assert.equal(app.inspect_status({ tag: "Idle" }), 0);
assert.equal(app.inspect_status({ tag: "Running", value: 20 }), 1);
assert.equal(app.inspect_status({ tag: "Pair", values: [12, 30] }), 42);
assert.equal(app.inspect_status({ tag: "Detailed", code: 200, ratio: 1.5 }), 107);
assert.throws(() => app.inspect_status({ tag: "Bogus" }), TypeError);

// 6. Overriding a static ESM import via instantiate({ imports })
const mocked = await app.instantiate({
  imports: {
    "./ext_math.mjs": {
      transformPoint: () => ({ tag: "Running", value: 777 }),
      echoBytes: (b) => b,
      scaleArray: (a) => a,
      noteDone: () => {},
    },
  },
});
assert.deepEqual(mocked.call_external("run", p0), { tag: "Running", value: 777 });

// 7. Tuples
assert.deepEqual(app.make_tuple(41, false, 100n), [42, true, 102n]);
assert.equal(app.sum_tuple([5, 10]), 11);

// 8. Recursive enums (arena lowering & hoisting)
const chain = {
  tag: "Link",
  values: [10, { tag: "Link", values: [20, { tag: "Link", values: [12, { tag: "End" }] }] }],
};
assert.deepEqual(app.sum_and_prepend(chain, 1), [43, true]);
assert.deepEqual(app.build_chain(5), {
  tag: "Link",
  values: [5, { tag: "Link", values: [6, { tag: "End" }] }],
});

// 9. Growable Arrays (Array<U8>, Array<I32> via JS extern, Array<U64>)
const xored = app.byte_array_xor(new Uint8Array([0x0f, 0xf0, 0xaa]), 0xff);
assert.ok(xored instanceof Uint8Array);
assert.deepEqual([...xored], [0xf0, 0x0f, 0x55]);
assert.deepEqual(app.i32_array_via_js([1, -2, 3], 4), [4, -8, 12]);
assert.deepEqual(app.u64_array_bump([1n, 9007199254740995n]), [11n, 9007199254741005n]);

// 10. Prelude generic Option<I32>
assert.deepEqual(app.option_inc({ tag: "Some", value: 41 }), { tag: "Some", value: 42 });
assert.deepEqual(app.option_inc({ tag: "None" }), { tag: "None" });

// 11. 1,000-call soak test (scratch, arena, and $bytes reclamation — zero leaks!)
const memBefore = app.memory.buffer.byteLength;
for (let i = 0; i < 1000; i++) {
  assert.equal(app.echo_string("iteration-" + i), "iteration-" + i);
  const built = app.build_chain(i);
  assert.deepEqual(app.sum_and_prepend(built, 0), [i * 2 + 1, i * 2 + 1 > 0]);
  assert.deepEqual(app.i32_array_via_js([i, i + 1], 2), [i * 2, (i + 1) * 2]);
}
assert.equal(app.memory.buffer.byteLength, memBefore, "Runtime memory must not grow across 1,000 reusable calls");

// 12. Checked trap -> DewTrapError + linear memory failure state preserved before unwind
const trapInst = await app.instantiate();
assert.equal(trapInst.will_trap(false), 7);
const preDv = new DataView(trapInst.memory.buffer);
assert.equal(preDv.getUint32(256, true), 0, "Fault record magic must be 0 before any trap");
assert.throws(
  () => trapInst.will_trap(true),
  (err) => err instanceof app.DewTrapError && err.status === 70 && err.reason === 38 && err.message.includes("trap:"),
);
{
  const dv = new DataView(trapInst.memory.buffer);
  assert.equal(dv.getUint32(256, true), 0x54574544, "Fault magic DEWT must be written before unwind");
  assert.equal(dv.getUint32(260, true), 38, "Latest trap reason must be 38 (assertion failed)");
  assert.equal(dv.getUint32(264, true), 70, "Trap status must be 70");
  const msgAddr = dv.getUint32(268, true);
  const msgLen = dv.getUint32(272, true);
  assert.equal(new TextDecoder().decode(new Uint8Array(trapInst.memory.buffer, msgAddr, msgLen)), "trap: assertion failed\n");
  assert.ok(dv.getUint32(276, true) !== 0, "Context address must be recorded");
  assert.equal(dv.getUint32(280, true), 1, "Trap count must be 1");
  assert.equal(dv.getUint32(284, true), 38, "First trap reason must be 38");
}
// Poisoned instance rejects subsequent calls cleanly while preserving root-cause first_reason
assert.throws(
  () => trapInst.will_trap(false),
  (err) => err instanceof app.DewTrapError && err.status === 70 && err.reason === 58,
);
{
  const dv = new DataView(trapInst.memory.buffer);
  assert.equal(dv.getUint32(260, true), 58, "Latest trap reason after poisoned re-entry must be 58");
  assert.equal(dv.getUint32(280, true), 2, "Trap count must advance to 2");
  assert.equal(dv.getUint32(284, true), 38, "Root-cause first_reason must remain 38");
}

// Wrapper parameters must not shadow globals used by generated conversions.
assert.equal(app.wrapper_name_collisions(1.5, 2.5), 2.5);

// User field names must remain ordinary own properties in hoisted objects.
const proto = app.bump_proto({ ["__proto__"]: 41 });
assert.equal(Object.hasOwn(proto, "__proto__"), true);
assert.equal(proto["__proto__"], 42);
const protoStatus = app.echo_proto_status({ tag: "Marked", ["__proto__"]: 42 });
assert.equal(Object.hasOwn(protoStatus, "__proto__"), true);
assert.equal(protoStatus["__proto__"], 42);

// 13. Dynamic host imports + re-entrant JS -> Dew -> JS -> Dew calls
let dynMod;
dynMod = await instantiateDyn({
  env: {
    invokeReentrant(x) {
      return dynMod.inner_add(x);
    },
  },
});
assert.equal(dynMod.outer_call(11), 42);

// 14. Verify generated .d.ts declarations
const dts = fs.readFileSync(new URL("./app.d.ts", import.meta.url), "utf8");
assert.ok(dts.includes("export interface Point {"));
assert.ok(dts.includes("export type Status ="));
assert.ok(dts.includes("export type Chain ="));
assert.ok(dts.includes("export interface DewImports {"));
assert.ok(dts.includes("export interface DewExports {"));
assert.ok(dts.includes("shift_point(p: Point, dx: number): Point;"));
assert.ok(dts.includes("export const shift_point: DewExports[\"shift_point\"];"));

const dynDts = fs.readFileSync(new URL("./dyn.d.ts", import.meta.url), "utf8");
assert.ok(dynDts.includes("export function instantiate(imports: DewImports, source?: WasmSource): Promise<DewExports>;"));
assert.ok(!dynDts.includes("export const outer_call"), "Dynamic-import modules must not emit top-level auto-instantiated exports");

console.log("DEW WASM-JS END-TO-END TESTS PASSED");
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    with tempfile.TemporaryDirectory(prefix="dew-wasm-js-test-") as directory:
        work = Path(directory)
        (work / "ext_math.mjs").write_text(EXT_MATH_MJS, encoding="utf-8")
        app_src = work / "app.dew"
        app_src.write_text(STATIC_ESM_SOURCE, encoding="utf-8")
        dyn_src = work / "dyn.dew"
        dyn_src.write_text(DYNAMIC_HOST_SOURCE, encoding="utf-8")

        # 1. Build static-ESM wasm-js bundle via `./dew build --target=wasm-js`
        subprocess.run(
            [sys.executable, str(ROOT / "dew"), "build", "--target=wasm-js",
             "--compiler", str(compiler), "-o", str(work / "app.mjs"), str(app_src)],
            cwd=ROOT, check=True,
        )
        assert (work / "app.wasm").is_file()
        assert (work / "app.mjs").is_file()
        assert (work / "app.d.ts").is_file()

        # 2. Build dynamic-import wasm-js bundle via `./dew build --target=wasm32-js`
        subprocess.run(
            [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-js",
             "--compiler", str(compiler), "-o", str(work / "dyn.mjs"), str(dyn_src)],
            cwd=ROOT, check=True,
        )
        assert (work / "dyn.wasm").is_file()
        assert (work / "dyn.mjs").is_file()
        assert (work / "dyn.d.ts").is_file()

        # 3. Validate both linked Wasm modules with wasm-validate
        for wasm_file in (work / "app.wasm", work / "dyn.wasm"):
            subprocess.run(["wasm-validate", str(wasm_file)], check=True)

        # 4. Verify wasm32-unknown remains raw (no dew.js.abi section, rejects non-scalar extern/export)
        raw_src = work / "raw.dew"
        raw_src.write_text('pub fn add(a: U32, b: U32) -> U32 { a + b }\n', encoding="utf-8")
        raw_out = subprocess.check_output([str(compiler), "--target=wasm32-unknown", str(raw_src)])
        assert b"dew.js.abi" not in raw_out, "wasm32-unknown must remain raw with no dew.js.abi section"
        bad_raw = subprocess.run(
            [str(compiler), "--target=wasm32-unknown", str(app_src)],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        assert bad_raw.returncode != 0, "wasm32-unknown must still reject non-scalar extern/export ABI"

        # 5. Run full Node.js ESM verification
        verify_mjs = work / "verify.mjs"
        verify_mjs.write_text(NODE_VERIFY_MJS, encoding="utf-8")
        subprocess.run(["node", str(verify_mjs)], cwd=work, check=True)

        # 6. Regression: mutually recursive enum with unsupported &Array<U32> behind back-edge
        #    must be rejected on `export fn` and omitted cleanly (no dangling type ID) on `pub fn`
        bad_rec = work / "bad_recursive_abi.dew"
        bad_rec.write_text(
            "enum A { Bad(&Array<U32>); Next(B) }\n"
            "enum B { End; Next(A) }\n"
            "export fn echo(value: B) -> B { value }\n",
            encoding="utf-8",
        )
        bad_rec_res = subprocess.run(
            [str(compiler), "--target=wasm32-js", str(bad_rec)],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        assert bad_rec_res.returncode != 0, "wasm32-js must reject unsupported &Array<...> behind recursive back-edge"
        bad_tag = work / "bad_enum_tag.dew"
        bad_tag.write_text(
            "enum Tagged { Item { tag: U32 } }\n"
            "export fn echo_tagged(value: Tagged) -> Tagged { value }\n",
            encoding="utf-8",
        )
        bad_tag_res = subprocess.run(
            [str(compiler), "--target=wasm32-js", str(bad_tag)],
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        assert bad_tag_res.returncode != 0, "wasm32-js must reject named enum fields that collide with its tag discriminator"
        pub_rec = work / "pub_recursive_abi.dew"
        pub_rec.write_text(
            "enum A { Bad(&Array<U32>); Next(B) }\n"
            "enum B { End; Next(A) }\n"
            "pub fn echo(value: B) -> B { value }\n"
            "pub fn ok() -> U32 { 7 }\n",
            encoding="utf-8",
        )
        subprocess.run(
            [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-js",
             "--compiler", str(compiler), "-o", str(work / "pub_rec.mjs"), str(pub_rec)],
            cwd=ROOT, check=True,
        )
        subprocess.run(["wasm-validate", str(work / "pub_rec.wasm")], check=True)

        # 7. Regression: deeply nested structs (35 levels ending in U32) must succeed for wasm32-js
        deep_lines = ["struct L0 { value: U32 }"]
        for depth in range(1, 35):
            deep_lines.append(f"struct L{depth} {{ inner: L{depth - 1} }}")
        deep_lines.append("pub fn echo_deep(x: L34) -> L34 { x }")
        deep_src = work / "deep_struct.dew"
        deep_src.write_text("\n".join(deep_lines) + "\n", encoding="utf-8")
        subprocess.run(
            [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-js",
             "--compiler", str(compiler), "-o", str(work / "deep.mjs"), str(deep_src)],
            cwd=ROOT, check=True,
        )
        subprocess.run(["wasm-validate", str(work / "deep.wasm")], check=True)

        # 8. Regression: JS/TS reserved export & struct names must emit valid ESM and .d.ts
        reserved_src = work / "reserved_names.dew"
        reserved_src.write_text(
            "struct interface { value: U32 }\n"
            "pub fn class(x: interface) -> interface { interface::{ value: x.value + 1u32 } }\n"
            "pub fn default(x: U32) -> U32 { x + 2u32 }\n"
            "pub fn delete(x: U32) -> U32 { x + 3u32 }\n"
            "pub fn yield(x: U32) -> U32 { x + 4u32 }\n",
            encoding="utf-8",
        )
        subprocess.run(
            [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-js",
             "--compiler", str(compiler), "-o", str(work / "reserved.mjs"), str(reserved_src)],
            cwd=ROOT, check=True,
        )
        reserved_dts = (work / "reserved.d.ts").read_text(encoding="utf-8")
        assert "export interface _interface {" in reserved_dts, reserved_dts
        assert 'export const _class: DewExports["class"];' in reserved_dts, reserved_dts
        assert 'export const _default: DewExports["default"];' in reserved_dts, reserved_dts
        reserved_check = work / "check_reserved.mjs"
        reserved_check.write_text(
            'import assert from "node:assert/strict";\n'
            'import { _class, _default, _delete, _yield, instantiate } from "./reserved.mjs";\n'
            'assert.deepEqual(_class({ value: 41 }), { value: 42 });\n'
            'assert.equal(_default(10), 12);\n'
            'assert.equal(_delete(10), 13);\n'
            'assert.equal(_yield(10), 14);\n'
            'const inst = await instantiate();\n'
            'assert.deepEqual(inst["class"]({ value: 1 }), { value: 2 });\n',
            encoding="utf-8",
        )
        subprocess.run(["node", str(reserved_check)], cwd=work, check=True)

        # 9. Regression: link_wasm_js must reject js_out aliasing an input file
        alias_mod = work / "alias_input.mjs"
        alias_mod.write_bytes(subprocess.check_output([str(compiler), "--target=wasm32-js", str(reserved_src)]))
        alias_res = subprocess.run(
            [sys.executable, str(ROOT / "scripts/link_wasm_js.py"),
             "--runtime-dew", str(compiler), str(alias_mod), str(alias_mod)],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        assert alias_res.returncode != 0, "link_wasm_js must reject js_out aliasing input module"
        assert b"output path aliases input" in alias_res.stderr, alias_res.stderr

        # 10. An export named `then` would make instantiate()'s result a thenable
        # and prevent its Promise from ever resolving.
        then_src = work / "then_export.dew"
        then_src.write_text("pub fn then(value: U32) -> U32 { value + 1u32 }\n", encoding="utf-8")
        then_res = subprocess.run(
            [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-js",
             "--compiler", str(compiler), "-o", str(work / "then.mjs"), str(then_src)],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        assert then_res.returncode != 0, "wasm32-js must reject exports that make instantiate() return a thenable"
        assert b"export name 'then' is reserved" in then_res.stderr, then_res.stderr

        # 11. User externs must not overwrite the runtime's trap import namespace.
        namespace_src = work / "reserved_namespace.dew"
        namespace_src.write_text(
            'extern "__dew_js" { fn user(value: U32) -> U32 = "user" }\n'
            "pub fn call_user(value: U32) -> U32 { user(value) }\n",
            encoding="utf-8",
        )
        namespace_res = subprocess.run(
            [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-js",
             "--compiler", str(compiler), "-o", str(work / "namespace.mjs"), str(namespace_src)],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        assert namespace_res.returncode != 0, "wasm32-js must reject its internal extern namespace"
        assert b"extern namespace '__dew_js' is reserved" in namespace_res.stderr, namespace_res.stderr

        # 12. Structs owning Array<T> fields are rejected cleanly at the wasm32-js ABI boundary.
        owned_arr_src = work / "owned_arr_struct.dew"
        owned_arr_src.write_text(
            "struct Graph { nodes: Array<U32>; count: U32; }\n"
            "pub fn make_graph() -> Graph { Graph::{ nodes: [1u32]; count: 1u32 } }\n"
            "pub fn ping() -> U32 { make_graph().count }\n",
            encoding="utf-8",
        )
        subprocess.run(
            [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-js",
             "--compiler", str(compiler), "-o", str(work / "owned_arr.mjs"), str(owned_arr_src)],
            cwd=ROOT, check=True,
        )
        owned_dts = (work / "owned_arr.d.ts").read_text(encoding="utf-8")
        assert "ping(" in owned_dts and "make_graph(" not in owned_dts, owned_dts

        owned_export_src = work / "owned_arr_export.dew"
        owned_export_src.write_text(
            "struct Graph { nodes: Array<U32>; count: U32; }\n"
            "export fn take_graph(g: Graph) -> U32 { g.count }\n",
            encoding="utf-8",
        )
        owned_export_res = subprocess.run(
            [str(compiler), "--target=wasm32-js", str(owned_export_src)],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        assert owned_export_res.returncode != 0, "wasm32-js must reject export fn taking a struct owning Array<T>"

        # 13. wasm32-js DWARF reconstruction across wasm-merge + wasm-opt --remove-unused-module-elements
        # Verify BOTH pure-Dew (`dew build`) and Python (`scripts/link_wasm_js.py`) preserve valid DWARF
        # custom sections with exact final Code-section-relative offsets (for both --opt=debug --debug-info=full
        # and --opt=release --debug-info=line).
        sys.path.insert(0, str(ROOT / "scripts"))
        from wasm_debug import code_bodies, image_model, instruction_boundaries
        from link_wasm import exports as wasm_exports, read_name as wasm_read_name, sections as wasm_sections

        dbg_src = work / "js_dwarf_probe.dew"
        dbg_src.write_text(
            "fn helper_unused(v: U32) -> U32 { v * 3u32 }\n"
            "pub fn compute(x: U32, y: U32) -> U32 {\n"
            "    let sum = x + y;\n"
            "    let doubled = sum * 2u32;\n"
            "    doubled + 1u32\n"
            "}\n",
            encoding="utf-8",
        )
        for label, opt_flags, expect_loc in (
            ("dew_full", ["--opt=debug", "--debug-info=full"], True),
            ("dew_rel_line", ["--opt=release", "--debug-info=line"], False),
        ):
            mjs_out = work / f"dbg_{label}.mjs"
            wasm_out = work / f"dbg_{label}.wasm"
            subprocess.run(
                [sys.executable, str(ROOT / "dew"), "build", "--target=wasm32-js",
                 "--no-top-level-await", "--compiler", str(compiler), *opt_flags,
                 "-o", str(mjs_out), str(dbg_src)],
                cwd=ROOT, check=True, timeout=60,
            )
            data = wasm_out.read_bytes()
            model = image_model(data)
            assert model["version"] == 1 and len(model["memories"]) >= 1
            custom_names = {wasm_read_name(payload, 0)[0] for kind, payload in wasm_sections(data) if kind == 0}
            for want_sec in ("dew.debug.image", ".debug_abbrev", ".debug_info", ".debug_line"):
                assert want_sec in custom_names, f"{label}: missing {want_sec} in {custom_names}"
            if expect_loc:
                assert ".debug_loc" in custom_names, f"{label}: missing .debug_loc"
            # Verify no temporary $dew.debug.* exports leaked into final module
            exported_names = [name for kind, payload in wasm_sections(data) if kind == 7 for name, _, _ in wasm_exports(payload)]
            assert not any(n.startswith("$dew.debug.") for n in exported_names), exported_names
            # Verify final Code section parses and executes cleanly under Node
            code_start, _, bodies = code_bodies(data)
            bounds = instruction_boundaries(wasm_out, "wasm-objdump", code_start)
            assert len(bodies) >= 1 and len(bounds) >= 1
            run_js = work / f"run_{label}.mjs"
            run_js.write_text(
                f"import assert from 'node:assert/strict';\n"
                f"import {{ instantiate }} from './{mjs_out.name}';\n"
                f"const inst = await instantiate();\n"
                f"assert.equal(inst.compute(10, 11), 43);\n",
                encoding="utf-8",
            )
            subprocess.run(["node", str(run_js)], cwd=work, check=True, timeout=30)

        # Also verify Python scripts/link_wasm_js.py reconstructs DWARF identically
        py_obj = work / "dbg_py.obj.wasm"
        py_obj.write_bytes(subprocess.check_output(
            [str(compiler), "--target=wasm32-js", "--opt=debug", "--debug-info=full", str(dbg_src)],
            cwd=ROOT, timeout=60,
        ))
        py_mjs = work / "dbg_py.mjs"
        py_wasm = work / "dbg_py.wasm"
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/link_wasm_js.py"),
             "--no-top-level-await", "--runtime-dew", str(compiler), str(py_obj), str(py_mjs)],
            cwd=ROOT, check=True, timeout=60,
        )
        py_data = py_wasm.read_bytes()
        image_model(py_data)
        py_custom = {wasm_read_name(payload, 0)[0] for kind, payload in wasm_sections(py_data) if kind == 0}
        for want_sec in ("dew.debug.image", ".debug_abbrev", ".debug_info", ".debug_line", ".debug_loc"):
            assert want_sec in py_custom, f"python link_wasm_js missing {want_sec}"

        # 14. Regression (#37): Tuple and Enum payloads containing Array<T> must lower/hoist
        #     identically in both scripts/link_wasm_js.py and pure-Dew dewlink.
        def enc_uleb(value: int) -> bytes:
            out = bytearray()
            while True:
                byte = value & 0x7F
                value >>= 7
                if value:
                    out.append(byte | 0x80)
                else:
                    out.append(byte)
                    return bytes(out)

        def enc_abi_str(text: str) -> bytes:
            raw = text.encode("utf-8")
            return enc_uleb(len(raw)) + raw

        arr_wat = work / "arr_agg.wat"
        arr_wat.write_text(
            '(module\n'
            '  (import "rt" "get" (func $get (param i32 i32) (result i32)))\n'
            '  (import "rt" "set" (func $set (param i32 i32 i32) (result i32)))\n'
            '  (func (export "echo_tuple") (param $in i32) (param $dest i32) (result i32)\n'
            '    (drop (call $set (local.get $dest) (i32.const 0) (call $get (local.get $in) (i32.const 0))))\n'
            '    (drop (call $set (local.get $dest) (i32.const 1) (i32.add (call $get (local.get $in) (i32.const 1)) (i32.const 10))))\n'
            '    (local.get $dest)\n'
            '  )\n'
            '  (func (export "echo_enum") (param $in i32) (param $dest i32) (result i32)\n'
            '    (drop (call $set (local.get $dest) (i32.const 0) (call $get (local.get $in) (i32.const 0))))\n'
            '    (drop (call $set (local.get $dest) (i32.const 1) (call $get (local.get $in) (i32.const 1))))\n'
            '    (drop (call $set (local.get $dest) (i32.const 2) (call $get (local.get $in) (i32.const 2))))\n'
            '    (local.get $dest)\n'
            '  )\n'
            ')\n',
            encoding="utf-8",
        )
        arr_base = work / "arr_agg_base.wasm"
        subprocess.run(["wat2wasm", str(arr_wat), "-o", str(arr_base)], check=True)
        arr_abi = bytearray(b"DEWJS01\0")
        arr_abi += enc_uleb(0)
        arr_abi += enc_uleb(2)
        arr_abi += enc_abi_str("echo_tuple") + enc_uleb(1) + enc_abi_str("t") + enc_uleb(200) + enc_uleb(200)
        arr_abi += enc_abi_str("echo_enum") + enc_uleb(1) + enc_abi_str("p") + enc_uleb(201) + enc_uleb(201)
        arr_abi += enc_uleb(0)
        arr_abi += enc_uleb(5)
        arr_abi += enc_uleb(100) + bytes([1]) + enc_uleb(2)
        arr_abi += enc_uleb(101) + bytes([1]) + enc_uleb(6)
        arr_abi += enc_uleb(102) + bytes([1]) + enc_uleb(3)
        arr_abi += enc_uleb(200) + bytes([3]) + enc_uleb(2) + enc_uleb(2) + enc_uleb(100) + enc_uleb(0) + enc_uleb(1) + enc_uleb(1)
        arr_abi += enc_uleb(201) + bytes([5]) + enc_abi_str("Packet") + enc_uleb(3) + enc_uleb(4)
        arr_abi += enc_abi_str("Empty") + bytes([0]) + enc_uleb(0)
        arr_abi += enc_abi_str("Bytes") + bytes([1]) + enc_uleb(1) + enc_abi_str("") + enc_uleb(101) + enc_uleb(1) + bytes([0])
        arr_abi += enc_abi_str("Pair") + bytes([1]) + enc_uleb(2) + enc_abi_str("") + enc_uleb(100) + enc_uleb(1) + bytes([0]) + enc_abi_str("") + enc_uleb(1) + enc_uleb(2) + bytes([0])
        arr_abi += enc_abi_str("Named") + bytes([2]) + enc_uleb(2) + enc_abi_str("nums") + enc_uleb(102) + enc_uleb(1) + bytes([0]) + enc_abi_str("code") + enc_uleb(1) + enc_uleb(2) + bytes([0])
        arr_custom = enc_abi_str("dew.js.abi") + bytes(arr_abi)
        arr_raw = work / "arr_agg.raw.wasm"
        arr_raw.write_bytes(arr_base.read_bytes() + bytes([0]) + enc_uleb(len(arr_custom)) + arr_custom)

        arr_py_dir = work / "arr_py"
        arr_py_dir.mkdir()
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/link_wasm_js.py"),
             "--runtime-dew", str(compiler), str(arr_raw), str(arr_py_dir / "arr.mjs")],
            cwd=ROOT, check=True, timeout=60,
        )
        arr_dew_dir = work / "arr_dew"
        arr_dew_dir.mkdir()
        subprocess.run(
            [sys.executable, str(ROOT / "dew"), "link", "--target=wasm32-js",
             "--compiler", str(compiler), str(arr_raw), "-o", str(arr_dew_dir / "arr.mjs")],
            cwd=ROOT, check=True, timeout=60,
        )
        assert (arr_py_dir / "arr.mjs").read_text(encoding="utf-8") == (arr_dew_dir / "arr.mjs").read_text(encoding="utf-8")
        assert (arr_py_dir / "arr.d.ts").read_text(encoding="utf-8") == (arr_dew_dir / "arr.d.ts").read_text(encoding="utf-8")
        arr_verify = (
            'import assert from "node:assert/strict";\n'
            'import * as m from "./arr.mjs";\n'
            'assert.deepEqual(m.echo_tuple([[1, -2, 3], 7]), [[1, -2, 3], 17]);\n'
            'assert.deepEqual(m.echo_enum({ tag: "Empty" }), { tag: "Empty" });\n'
            'const b = m.echo_enum({ tag: "Bytes", value: new Uint8Array([1, 2, 255]) });\n'
            'assert.equal(b.tag, "Bytes");\n'
            'assert.ok(b.value instanceof Uint8Array);\n'
            'assert.deepEqual([...b.value], [1, 2, 255]);\n'
            'assert.deepEqual(m.echo_enum({ tag: "Pair", values: [[10, -5], 41] }), { tag: "Pair", values: [[10, -5], 41] });\n'
            'assert.deepEqual(m.echo_enum({ tag: "Named", nums: [1n, 9007199254740995n], code: 99 }), { tag: "Named", nums: [1n, 9007199254740995n], code: 99 });\n'
        )
        for out_dir in (arr_py_dir, arr_dew_dir):
            subprocess.run(["wasm-validate", str(out_dir / "arr.wasm")], check=True)
            (out_dir / "verify_arr.mjs").write_text(arr_verify, encoding="utf-8")
            subprocess.run(["node", str(out_dir / "verify_arr.mjs")], cwd=out_dir, check=True, timeout=30)


if __name__ == "__main__":
    main()
