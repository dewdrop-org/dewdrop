"""Link a Dew wasm32-js module into a reusable .wasm + ESM .js/.mjs + .d.ts bundle."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from checked_runtime import (
    add_runtime_selection,
    compile_checked,
    parse_caps_payload,
    reconcile_caps,
    runtime_compiler,
    wasm_storage,
)
from link_wasm import (
    FEATURES,
    HEADER,
    RELEASE_OPT_PASSES,
    encode,
    exports as read_exports,
    imports as read_imports,
    inspect_module,
    protect_output,
    read_name,
    replace_exports,
    resolve_providers,
    runtime_names,
    sections,
    uleb,
)


ROOT = Path(__file__).resolve().parents[1]
JS_ABI_MAGIC = b"DEWJS01\0"
JS_EXTRA_RESERVED = ("js_bridge", "__dew_js")

SCALAR_TYPES = {
    1: "U32",
    2: "I32",
    3: "U64",
    4: "I64",
    5: "Bool",
    6: "U8",
    8: "F32",
    9: "F64",
    10: "Unit",
    16: "String",
}

SUPPORTED_ARRAY_ELEMENTS = frozenset({
    "U8", "I32", "U32", "Bool", "I64", "U64", "F32", "F64", "String",
})


def _require_array_elem(elem_tid):
    elem = SCALAR_TYPES.get(elem_tid)
    if elem not in SUPPORTED_ARRAY_ELEMENTS:
        raise ValueError(f"unsupported wasm32-js array element type {elem_tid}")
    return elem

BRIDGE_HELPERS = (
    ("object", "__dew_js_object", "(param i32 i32) (result i32)"),
    ("array", "__dew_js_array", "(result i32)"),
    ("array_u8", "__dew_js_array_u8", "(result i32)"),
    ("get", "__dew_js_get", "(param i32 i32) (result i32)"),
    ("set", "__dew_js_set", "(param i32 i32 i32) (result i32)"),
    ("push", "__dew_js_push", "(param i32 i32) (result i32)"),
    ("array_length", "__dew_js_len", "(param i32) (result i32)"),
    ("get64", "__dew_js_get64", "(param i32 i32) (result i64)"),
    ("set64", "__dew_js_set64", "(param i32 i32 i64) (result i64)"),
    ("push64", "__dew_js_push64", "(param i32 i64) (result i32)"),
    ("array_length64", "__dew_js_len64", "(param i32) (result i32)"),
)

JS_RESERVED = {
    "arguments", "await", "break", "case", "catch", "class", "const", "continue", "debugger",
    "default", "delete", "do", "else", "enum", "eval", "export", "extends", "false",
    "finally", "for", "function", "if", "implements", "import", "in", "instanceof", "interface",
    "let", "new", "null", "package", "private", "protected", "public", "return", "static",
    "super", "switch", "this", "throw", "true", "try", "typeof", "var", "void", "while",
    "with", "yield",
}

TS_TYPE_RESERVED = JS_RESERVED | {
    "any", "bigint", "boolean", "never", "number", "object", "string", "symbol", "undefined", "unknown",
    "DewTrapError", "WasmSource", "DewImports", "DewExports", "InstantiateOptions",
}

JS_TOP_LEVEL_RESERVED = JS_RESERVED | {
    "memory", "instantiate", "DewTrapError", "__defaultInstance",
}


def is_valid_abi_ident(name):
    return bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name))


def _require_abi_ident(kind, name):
    if not is_valid_abi_ident(name):
        raise ValueError(f"invalid dew.js.abi {kind} identifier: {name!r}")


def parse_js_abi(wasm_bytes, *, payload=None):
    if payload is None:
        for sec_id, sec_data in sections(wasm_bytes):
            if sec_id != 0:
                continue
            name, pos = read_name(sec_data, 0)
            if name == "dew.js.abi":
                payload = sec_data[pos:]
                break
    if payload is None:
        raise ValueError("input module does not contain a 'dew.js.abi' section (compile with --target=wasm32-js)")
    if not payload.startswith(JS_ABI_MAGIC):
        raise ValueError("unsupported dew.js.abi metadata version")
    pos = len(JS_ABI_MAGIC)

    def read_u8():
        nonlocal pos
        if pos >= len(payload):
            raise ValueError("truncated dew.js.abi section")
        value = payload[pos]
        pos += 1
        return value

    def read_u32():
        nonlocal pos
        value, pos = uleb(payload, pos)
        return value

    def read_str():
        nonlocal pos
        text, pos = read_name(payload, pos)
        return text

    def read_params():
        count = read_u32()
        params = []
        for _ in range(count):
            pname = read_str()
            ptype = read_u32()
            params.append({"name": pname, "type": ptype})
        result = read_u32()
        return params, result

    def read_fields(named=True):
        count = read_u32()
        fields = []
        for _ in range(count):
            fname = read_str()
            if named or fname:
                _require_abi_ident("field", fname)
            ftype = read_u32()
            slot = read_u32()
            indirect = read_u8() != 0
            fields.append({"name": fname, "type": ftype, "slot": slot, "indirect": indirect})
        return fields

    static_bytes_end = read_u32()

    export_count = read_u32()
    exports_list = []
    for _ in range(export_count):
        name = read_str()
        params, result = read_params()
        exports_list.append({"name": name, "params": params, "result": result})

    import_count = read_u32()
    imports_list = []
    for _ in range(import_count):
        module_name = read_str()
        field_name = read_str()
        dew_name = read_str()
        params, result = read_params()
        imports_list.append({
            "module": module_name,
            "field": field_name,
            "dew_name": dew_name,
            "params": params,
            "result": result,
        })

    type_count = read_u32()
    types = {}
    for _ in range(type_count):
        tid = read_u32()
        kind = read_u8()
        if kind == 1:
            elem_tid = read_u32()
            _require_array_elem(elem_tid)
            types[tid] = {"kind": "array", "element": elem_tid}
        elif kind == 2:
            types[tid] = {"kind": "fixed_bytes", "length": read_u32()}
        elif kind == 3:
            words = read_u32()
            fcount = read_u32()
            elems = []
            for _ in range(fcount):
                elems.append({"type": read_u32(), "slot": read_u32()})
            types[tid] = {"kind": "tuple", "words": words, "elements": elems}
        elif kind == 4:
            name = read_str()
            _require_abi_ident("struct", name)
            words = read_u32()
            fields = read_fields()
            types[tid] = {"kind": "struct", "name": name, "words": words, "fields": fields}
        elif kind == 5:
            name = read_str()
            _require_abi_ident("enum", name)
            words = read_u32()
            vcount = read_u32()
            variants = []
            for tag in range(vcount):
                vname = read_str()
                _require_abi_ident("variant", vname)
                vform = read_u8()
                vfields = read_fields(named=(vform == 2))
                variants.append({"name": vname, "form": vform, "tag": tag, "fields": vfields})
            types[tid] = {"kind": "enum", "name": name, "words": words, "variants": variants}
        else:
            raise ValueError(f"unknown dew.js.abi type kind {kind}")

    if pos != len(payload):
        raise ValueError("trailing bytes in dew.js.abi section")

    return {
        "static_bytes_end": static_bytes_end,
        "exports": exports_list,
        "imports": imports_list,
        "types": types,
    }


def is_aggregate(tid, types):
    t = types.get(tid)
    return t is not None and t["kind"] in ("array", "tuple", "struct", "enum")


def is_esm_specifier(namespace):
    return namespace.startswith(("./", "../", "/", "node:", "http://", "https://", "@"))


def is_plain_js_ident(name):
    return bool(re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", name)) and name not in JS_RESERVED


def js_ident(name, fallback="arg", reserved=JS_RESERVED):
    cleaned = re.sub(r"[^A-Za-z0-9_$]", "_", name)
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"_{cleaned}"
    if cleaned in reserved:
        return f"_{cleaned}"
    return cleaned or fallback


def js_object_key(name):
    # Computed keys keep "__proto__" as an ordinary own data property.
    return f"[{json.dumps(name)}]"


def ts_prop_name(name):
    return name if is_valid_abi_ident(name) else json.dumps(name)


JS_WRAPPER_RESERVED = frozenset({
    "rt", "bytesTop", "__saved", "__bytesMark", "__failed", "__dest", "__raw", "__out",
    "__allocBytes", "__utf8Dec", "__utf8Enc", "__hoistString", "__lowerString",
    "__hoistFixedBytes", "__lowerFixedBytes", "BigInt", "DewTrapError", "TypeError",
    "Uint8Array", "DataView", "ArrayBuffer", "Object", "Math", "Number",
})


def js_param_names(params, reserved=JS_WRAPPER_RESERVED):
    used = set(reserved)
    names = []
    for i, p in enumerate(params):
        base = js_ident(p["name"], f"arg{i}")
        candidate = base
        suffix = 1
        while candidate in used or re.fullmatch(r"__(?:lower|hoist)_(?:alloc_|arr_)?t\d+", candidate):
            candidate = f"{base}_{suffix}"
            suffix += 1
        used.add(candidate)
        names.append(candidate)
    return names


def assign_ts_type_names(types):
    used = set(TS_TYPE_RESERVED)
    raw_counts = {}
    for tdef in types.values():
        if tdef["kind"] in ("struct", "enum"):
            base = js_ident(tdef["name"], "Type", TS_TYPE_RESERVED)
            raw_counts[base] = raw_counts.get(base, 0) + 1
    seen = {}
    names = {}
    for tid, tdef in types.items():
        if tdef["kind"] in ("struct", "enum"):
            base = js_ident(tdef["name"], "Type", TS_TYPE_RESERVED)
            if raw_counts[base] == 1 and base not in used:
                candidate = base
            else:
                idx = seen.get(base, 0) + 1
                candidate = f"{base}_{idx}"
                while candidate in used:
                    idx += 1
                    candidate = f"{base}_{idx}"
                seen[base] = idx
            used.add(candidate)
            names[tid] = candidate
    return names


def assign_top_level_export_names(exports_list):
    used = set(JS_TOP_LEVEL_RESERVED)
    mapping = {}
    for exp in exports_list:
        raw = exp["name"]
        base = js_ident(raw, "fn", JS_TOP_LEVEL_RESERVED)
        candidate = base
        idx = 2
        while candidate in used:
            candidate = f"{base}_{idx}"
            idx += 1
        used.add(candidate)
        mapping[raw] = candidate
    return mapping


def ts_type(tid, types, ts_names, *, input_pos=False):
    scalar = SCALAR_TYPES.get(tid)
    if scalar is not None:
        if scalar in ("U8", "I32", "U32", "F32", "F64"):
            return "number"
        if scalar in ("I64", "U64"):
            return "bigint"
        if scalar == "Bool":
            return "boolean"
        if scalar == "Unit":
            return "void"
        if scalar == "String":
            return "string | null"
    tdef = types[tid]
    kind = tdef["kind"]
    if kind == "fixed_bytes":
        return "Uint8Array | null"
    if kind == "array":
        elem = _require_array_elem(tdef["element"])
        if elem == "U8":
            return "Uint8Array | readonly number[]" if input_pos else "Uint8Array"
        if elem == "Bool":
            return "readonly boolean[]" if input_pos else "boolean[]"
        if elem in ("I64", "U64"):
            return "readonly bigint[]" if input_pos else "bigint[]"
        if elem == "String":
            return "readonly (string | null)[]" if input_pos else "(string | null)[]"
        return "readonly number[]" if input_pos else "number[]"
    if kind == "tuple":
        inner = ", ".join(ts_type(el["type"], types, ts_names, input_pos=input_pos) for el in tdef["elements"])
        return f"[{inner}]"
    if kind in ("struct", "enum"):
        return ts_names[tid]
    raise ValueError(f"unsupported type {tid}")


def js_runtime_names(name, kind):
    if kind == 0 and name in ("__dew_js_enter", "__dew_js_leave"):
        return name
    return runtime_names(name, kind)


def build_bridge_wat(used_helpers):
    lines = ["(module"]
    for rt_name, export_name, sig in BRIDGE_HELPERS:
        if export_name in used_helpers:
            lines.append(f'  (import "rt" "{rt_name}" (func ${rt_name} {sig}))')
            lines.append(f'  (export "{export_name}" (func ${rt_name}))')
    lines.append(")")
    return "\n".join(lines) + "\n"


def needed_helpers(abi):
    types = abi["types"]
    helpers = set()
    for tdef in types.values():
        kind = tdef["kind"]
        if kind == "array":
            elem = _require_array_elem(tdef["element"])
            helpers.add("__dew_js_array_u8" if elem == "U8" else "__dew_js_array")
            if elem in ("I64", "U64", "F64"):
                helpers.update(("__dew_js_len64", "__dew_js_get64", "__dew_js_push64"))
            else:
                helpers.update(("__dew_js_len", "__dew_js_get", "__dew_js_push"))
        elif kind in ("tuple", "struct", "enum"):
            helpers.update(("__dew_js_object", "__dew_js_get", "__dew_js_set"))
    return helpers


def generate_js_and_dts(abi, wasm_filename, esm_map, *, top_level_await=True):
    types = abi["types"]
    ts_names = assign_ts_type_names(types)
    has_bytes = abi["static_bytes_end"] != 0
    uses_floats = any(
        tid in (8, 9)
        or (tdef["kind"] == "array" and tdef["element"] in (8, 9))
        or (tdef["kind"] == "tuple" and any(e["type"] in (8, 9) for e in tdef["elements"]))
        or (tdef["kind"] == "struct" and any(f["type"] in (8, 9) for f in tdef["fields"]))
        or (tdef["kind"] == "enum" and any(f["type"] in (8, 9) for v in tdef["variants"] for f in v["fields"]))
        for tid, tdef in types.items()
    )

    # Group imports by namespace preserving order
    import_groups = {}
    for imp in abi["imports"]:
        import_groups.setdefault(imp["module"], []).append(imp)

    static_imports = {}
    dynamic_namespaces = []
    for ns in import_groups:
        if ns in esm_map:
            static_imports[ns] = esm_map[ns]
        elif is_esm_specifier(ns):
            static_imports[ns] = ns
        else:
            dynamic_namespaces.append(ns)

    emit_top_level = top_level_await and len(dynamic_namespaces) == 0

    # --- Build ESM JS ---
    js = []
    js.append("// Generated by Dewdrop (target: wasm32-js). Do not edit by hand.")
    ext_var = {}
    for idx, (ns, spec) in enumerate(static_imports.items()):
        var = f"__dew_ext_{idx}"
        ext_var[ns] = var
        js.append(f"import * as {var} from {json.dumps(spec)};")
    js.append("")
    js.append("export class DewTrapError extends Error {")
    js.append("  constructor(message, status = 70, reason = undefined) {")
    js.append("    super(message);")
    js.append('    this.name = "DewTrapError";')
    js.append("    this.status = status;")
    js.append("    this.reason = reason;")
    js.append("  }")
    js.append("}")
    js.append("")

    if uses_floats:
        js.append("const __fbuf = new ArrayBuffer(8);")
        js.append("const __fview = new DataView(__fbuf);")
        js.append("const __f32ToU32 = (v) => { __fview.setFloat32(0, v, true); return __fview.getUint32(0, true); };")
        js.append("const __u32ToF32 = (u) => { __fview.setUint32(0, u >>> 0, true); return __fview.getFloat32(0, true); };")
        js.append("const __f64ToU64 = (v) => { __fview.setFloat64(0, v, true); return __fview.getBigUint64(0, true); };")
        js.append("const __u64ToF64 = (u) => { __fview.setBigUint64(0, BigInt.asUintN(64, u), true); return __fview.getFloat64(0, true); };")
        js.append("")

    js.append("const __utf8Dec = new TextDecoder();")
    if has_bytes:
        js.append("const __utf8Enc = new TextEncoder();")
    js.append("")
    js.append("async function __loadWasmBytes(source) {")
    js.append(f"  const target = source ?? new URL({json.dumps('./' + wasm_filename)}, import.meta.url);")
    js.append("  if (target instanceof WebAssembly.Module) return target;")
    js.append("  if (target instanceof ArrayBuffer || ArrayBuffer.isView(target)) return target;")
    js.append("  if (typeof Response !== 'undefined' && target instanceof Response) return await target.arrayBuffer();")
    js.append("  const url = target instanceof URL ? target : new URL(String(target), import.meta.url);")
    js.append("  if (url.protocol === 'file:') {")
    js.append("    const fs = await import('node:fs/promises');")
    js.append("    return await fs.readFile(url);")
    js.append("  }")
    js.append("  const response = await fetch(url);")
    js.append("  if (!response.ok) throw new Error(`Failed to fetch Wasm module ${url}: ${response.status}`);")
    js.append("  return await response.arrayBuffer();")
    js.append("}")
    js.append("")

    def emit_lower_word(tid, expr, handle_expr, slot_expr, indirect=False):
        lines = []
        if indirect:
            tdef = types[tid]
            lines.append(f"{{ const __child = rt.__dew_js_object({tdef['words']}, 1); __lower_t{tid}(__child, 0, {expr}); rt.__dew_js_set({handle_expr}, {slot_expr}, __child); }}")
            return lines
        scalar = SCALAR_TYPES.get(tid)
        if scalar is not None:
            if scalar == "U8":
                lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, ({expr}) & 0xff);")
            elif scalar == "I32":
                lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, ({expr}) | 0);")
            elif scalar == "U32":
                lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, ({expr}) >>> 0);")
            elif scalar == "Bool":
                lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, ({expr}) ? 1 : 0);")
            elif scalar == "F32":
                lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, __f32ToU32({expr}));")
            elif scalar in ("U64", "I64"):
                lines.append(f"{{ const __b = BigInt.asUintN(64, BigInt({expr})); rt.__dew_js_set({handle_expr}, {slot_expr}, Number(__b & 0xffffffffn)); rt.__dew_js_set({handle_expr}, ({slot_expr}) + 1, Number((__b >> 32n) & 0xffffffffn)); }}")
            elif scalar == "F64":
                lines.append(f"{{ const __b = __f64ToU64({expr}); rt.__dew_js_set({handle_expr}, {slot_expr}, Number(__b & 0xffffffffn)); rt.__dew_js_set({handle_expr}, ({slot_expr}) + 1, Number((__b >> 32n) & 0xffffffffn)); }}")
            elif scalar == "String":
                lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, __lowerString({expr}));")
            else:
                lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, 0);")
            return lines
        tdef = types[tid]
        if tdef["kind"] == "fixed_bytes":
            lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, __lowerFixedBytes({expr}, {tdef['length']}));")
        elif tdef["kind"] == "array":
            lines.append(f"rt.__dew_js_set({handle_expr}, {slot_expr}, __lower_arr_t{tid}({expr}));")
        elif tdef["kind"] in ("struct", "enum", "tuple"):
            lines.append(f"__lower_t{tid}({handle_expr}, {slot_expr}, {expr});")
        else:
            raise ValueError(f"unsupported inline field type {tid}")
        return lines

    def emit_hoist_word(tid, handle_expr, slot_expr, indirect=False):
        if indirect:
            return f"__hoist_t{tid}(rt.__dew_js_get({handle_expr}, {slot_expr}) >>> 0, 0)"
        scalar = SCALAR_TYPES.get(tid)
        if scalar is not None:
            if scalar == "U8":
                return f"(rt.__dew_js_get({handle_expr}, {slot_expr}) & 0xff)"
            if scalar == "I32":
                return f"(rt.__dew_js_get({handle_expr}, {slot_expr}) | 0)"
            if scalar == "U32":
                return f"(rt.__dew_js_get({handle_expr}, {slot_expr}) >>> 0)"
            if scalar == "Bool":
                return f"(rt.__dew_js_get({handle_expr}, {slot_expr}) !== 0)"
            if scalar == "F32":
                return f"__u32ToF32(rt.__dew_js_get({handle_expr}, {slot_expr}))"
            if scalar == "U64":
                return f"((BigInt(rt.__dew_js_get({handle_expr}, ({slot_expr}) + 1) >>> 0) << 32n) | BigInt(rt.__dew_js_get({handle_expr}, {slot_expr}) >>> 0))"
            if scalar == "I64":
                return f"BigInt.asIntN(64, (BigInt(rt.__dew_js_get({handle_expr}, ({slot_expr}) + 1) >>> 0) << 32n) | BigInt(rt.__dew_js_get({handle_expr}, {slot_expr}) >>> 0))"
            if scalar == "F64":
                return f"__u64ToF64((BigInt(rt.__dew_js_get({handle_expr}, ({slot_expr}) + 1) >>> 0) << 32n) | BigInt(rt.__dew_js_get({handle_expr}, {slot_expr}) >>> 0))"
            if scalar == "String":
                return f"__hoistString(rt.__dew_js_get({handle_expr}, {slot_expr}))"
            return "undefined"
        tdef = types[tid]
        if tdef["kind"] == "fixed_bytes":
            return f"__hoistFixedBytes(rt.__dew_js_get({handle_expr}, {slot_expr}), {tdef['length']})"
        if tdef["kind"] == "array":
            return f"__hoist_arr_t{tid}(rt.__dew_js_get({handle_expr}, {slot_expr}) >>> 0)"
        if tdef["kind"] in ("struct", "enum", "tuple"):
            return f"__hoist_t{tid}({handle_expr}, {slot_expr})"
        raise ValueError(f"unsupported inline field type {tid}")

    def lower_value_expr(tid, expr):
        scalar = SCALAR_TYPES.get(tid)
        if scalar is not None:
            if scalar == "U8":
                return f"(({expr}) & 0xff)"
            if scalar == "I32":
                return f"(({expr}) | 0)"
            if scalar == "U32":
                return f"(({expr}) >>> 0)"
            if scalar == "Bool":
                return f"(({expr}) ? 1 : 0)"
            if scalar == "I64":
                return f"BigInt.asIntN(64, BigInt({expr}))"
            if scalar == "U64":
                return f"BigInt.asUintN(64, BigInt({expr}))"
            if scalar == "F32":
                return f"Math.fround({expr})"
            if scalar == "F64":
                return f"Number({expr})"
            if scalar == "String":
                return f"__lowerString({expr})"
            return "0"
        tdef = types[tid]
        if tdef["kind"] == "fixed_bytes":
            return f"__lowerFixedBytes({expr}, {tdef['length']})"
        if tdef["kind"] == "array":
            return f"__lower_arr_t{tid}({expr})"
        return f"__lower_alloc_t{tid}({expr})"

    def hoist_value_expr(tid, expr):
        scalar = SCALAR_TYPES.get(tid)
        if scalar is not None:
            if scalar == "U8":
                return f"(({expr}) & 0xff)"
            if scalar == "I32":
                return f"(({expr}) | 0)"
            if scalar == "U32":
                return f"(({expr}) >>> 0)"
            if scalar == "Bool":
                return f"(({expr}) !== 0)"
            if scalar == "I64":
                return f"BigInt.asIntN(64, {expr})"
            if scalar == "U64":
                return f"BigInt.asUintN(64, {expr})"
            if scalar in ("F32", "F64"):
                return f"({expr})"
            if scalar == "String":
                return f"__hoistString({expr})"
            return "undefined"
        tdef = types[tid]
        if tdef["kind"] == "fixed_bytes":
            return f"__hoistFixedBytes({expr}, {tdef['length']})"
        if tdef["kind"] == "array":
            return f"__hoist_arr_t{tid}({expr} >>> 0)"
        return f"__hoist_t{tid}({expr} >>> 0, 0)"

    if dynamic_namespaces:
        js.append("export async function instantiate(imports, source) {")
        js.append("  if (!imports || typeof imports !== 'object') throw new TypeError('Dew instantiate() requires an imports object');")
    else:
        js.append("export async function instantiate(options = {}) {")
        js.append("  const isOpt = options && typeof options === 'object' && !(options instanceof URL) && !(options instanceof ArrayBuffer) && !ArrayBuffer.isView(options) && !(options instanceof WebAssembly.Module) && (typeof Response === 'undefined' || !(options instanceof Response));")
        js.append("  const source = isOpt ? (Object.hasOwn(options, 'source') ? options.source : undefined) : options;")
        js.append("  const imports = (isOpt && Object.hasOwn(options, 'imports') ? options.imports : undefined) ?? {};")

    js.append("  let rt = null;")
    js.append("  let trapBuffer = '';")
    if has_bytes:
        js.append(f"  let bytesTop = {abi['static_bytes_end']};")
        js.append("  function __allocBytes(byteLen) {")
        js.append("    if (!Number.isSafeInteger(byteLen) || byteLen < 0 || byteLen > 0x7ffffff8) {")
        js.append("      throw new DewTrapError(`Byte allocation size out of range: ${byteLen}`);")
        js.append("    }")
        js.append("    const total = (4 + byteLen + 3) & ~3;")
        js.append("    const ptr = bytesTop;")
        js.append("    const needed = ptr + total;")
        js.append("    if (needed > 0xffffffff) {")
        js.append("      throw new DewTrapError(`Linear memory byte arena exhausted (needed ${needed} bytes)`);")
        js.append("    }")
        js.append("    if (needed > rt.$bytes.buffer.byteLength) {")
        js.append("      rt.$bytes.grow(Math.ceil((needed - rt.$bytes.buffer.byteLength) / 65536));")
        js.append("    }")
        js.append("    bytesTop = needed;")
        js.append("    return ptr;")
        js.append("  }")
        js.append("  function __hoistString(offset) {")
        js.append("    const ptr = offset >>> 0;")
        js.append("    if (ptr === 0) return null;")
        js.append("    const bufLen = rt.$bytes.buffer.byteLength;")
        js.append("    if (ptr + 4 > bufLen) {")
        js.append("      throw new DewTrapError(`Invalid string slice header at ${ptr} (buffer length ${bufLen})`);")
        js.append("    }")
        js.append("    const dv = new DataView(rt.$bytes.buffer);")
        js.append("    const len = dv.getUint32(ptr, true);")
        js.append("    if (ptr + 4 + len > bufLen) {")
        js.append("      throw new DewTrapError(`Invalid string slice payload at ${ptr} (length ${len}, buffer length ${bufLen})`);")
        js.append("    }")
        js.append("    return __utf8Dec.decode(new Uint8Array(rt.$bytes.buffer, ptr + 4, len));")
        js.append("  }")
        js.append("  function __lowerString(value) {")
        js.append("    if (value === null || value === undefined) return 0;")
        js.append("    if (typeof value !== 'string') throw new TypeError('Expected string or null for Dew String');")
        js.append("    const encoded = __utf8Enc.encode(value);")
        js.append("    const ptr = __allocBytes(encoded.length);")
        js.append("    new DataView(rt.$bytes.buffer).setUint32(ptr, encoded.length, true);")
        js.append("    new Uint8Array(rt.$bytes.buffer, ptr + 4, encoded.length).set(encoded);")
        js.append("    return ptr;")
        js.append("  }")
        js.append("  function __hoistFixedBytes(offset, expectedLen) {")
        js.append("    const ptr = offset >>> 0;")
        js.append("    if (ptr === 0) return null;")
        js.append("    if (ptr + 4 > rt.$bytes.buffer.byteLength || ptr + 4 + expectedLen > rt.$bytes.buffer.byteLength) {")
        js.append("      throw new DewTrapError(`Invalid fixed bytes slice at ${ptr} (expected ${expectedLen} bytes)`);")
        js.append("    }")
        js.append("    const len = new DataView(rt.$bytes.buffer).getUint32(ptr, true);")
        js.append("    if (len !== expectedLen) {")
        js.append("      throw new DewTrapError(`Fixed bytes length mismatch: expected ${expectedLen}, got ${len}`);")
        js.append("    }")
        js.append("    return new Uint8Array(rt.$bytes.buffer.slice(ptr + 4, ptr + 4 + expectedLen));")
        js.append("  }")
        js.append("  function __lowerFixedBytes(value, expectedLen) {")
        js.append("    if (value === null || value === undefined) return 0;")
        js.append("    const bytes = value instanceof Uint8Array ? value : new Uint8Array(value);")
        js.append("    if (bytes.length !== expectedLen) throw new RangeError(`Expected ${expectedLen} bytes, got ${bytes.length}`);")
        js.append("    const ptr = __allocBytes(expectedLen);")
        js.append("    new DataView(rt.$bytes.buffer).setUint32(ptr, expectedLen, true);")
        js.append("    new Uint8Array(rt.$bytes.buffer, ptr + 4, expectedLen).set(bytes);")
        js.append("    return ptr;")
        js.append("  }")

    # Emit marshalers for every non-scalar type
    for tid, tdef in types.items():
        kind = tdef["kind"]
        if kind == "array":
            elem = _require_array_elem(tdef["element"])
            js.append(f"  function __lower_arr_into_t{tid}(dest, value) {{")
            js.append("    const len = value.length;")
            js.append("    for (let i = 0; i < len; i++) {")
            if elem == "U8":
                js.append("      rt.__dew_js_push(dest, value[i] & 0xff);")
            elif elem == "I32":
                js.append("      rt.__dew_js_push(dest, value[i] | 0);")
            elif elem == "U32":
                js.append("      rt.__dew_js_push(dest, value[i] >>> 0);")
            elif elem == "Bool":
                js.append("      rt.__dew_js_push(dest, value[i] ? 1 : 0);")
            elif elem == "F32":
                js.append("      rt.__dew_js_push(dest, __f32ToU32(value[i]));")
            elif elem == "String":
                js.append("      rt.__dew_js_push(dest, __lowerString(value[i]));")
            elif elem == "I64":
                js.append("      rt.__dew_js_push64(dest, BigInt.asIntN(64, BigInt(value[i])));")
            elif elem == "U64":
                js.append("      rt.__dew_js_push64(dest, BigInt.asUintN(64, BigInt(value[i])));")
            elif elem == "F64":
                js.append("      rt.__dew_js_push64(dest, __f64ToU64(value[i]));")
            else:
                raise ValueError(f"unsupported wasm32-js array element type {elem!r}")
            js.append("    }")
            js.append("    return dest;")
            js.append("  }")
            js.append(f"  function __lower_arr_t{tid}(value) {{")
            alloc = "rt.__dew_js_array_u8()" if elem == "U8" else "rt.__dew_js_array()"
            js.append(f"    return __lower_arr_into_t{tid}({alloc}, value);")
            js.append("  }")
            js.append(f"  function __hoist_arr_t{tid}(handle) {{")
            if elem in ("I64", "U64", "F64"):
                js.append("    const len = rt.__dew_js_len64(handle) >>> 0;")
                js.append("    const out = new Array(len);")
                if elem == "I64":
                    conv = "BigInt.asIntN(64, rt.__dew_js_get64(handle, i))"
                elif elem == "U64":
                    conv = "BigInt.asUintN(64, rt.__dew_js_get64(handle, i))"
                else:
                    conv = "__u64ToF64(rt.__dew_js_get64(handle, i))"
                js.append(f"    for (let i = 0; i < len; i++) out[i] = {conv};")
                js.append("    return out;")
            elif elem == "U8":
                js.append("    const len = rt.__dew_js_len(handle) >>> 0;")
                js.append("    const out = new Uint8Array(len);")
                js.append("    for (let i = 0; i < len; i++) out[i] = rt.__dew_js_get(handle, i) & 0xff;")
                js.append("    return out;")
            else:
                js.append("    const len = rt.__dew_js_len(handle) >>> 0;")
                js.append("    const out = new Array(len);")
                if elem == "Bool":
                    conv = "rt.__dew_js_get(handle, i) !== 0"
                elif elem == "I32":
                    conv = "rt.__dew_js_get(handle, i) | 0"
                elif elem == "U32":
                    conv = "rt.__dew_js_get(handle, i) >>> 0"
                elif elem == "F32":
                    conv = "__u32ToF32(rt.__dew_js_get(handle, i))"
                elif elem == "String":
                    conv = "__hoistString(rt.__dew_js_get(handle, i))"
                else:
                    raise ValueError(f"unsupported wasm32-js array element type {elem!r}")
                js.append(f"    for (let i = 0; i < len; i++) out[i] = {conv};")
                js.append("    return out;")
            js.append("  }")
        elif kind == "tuple":
            js.append(f"  function __lower_t{tid}(handle, base, value) {{")
            js.append(f"    if (!Array.isArray(value) || value.length !== {len(tdef['elements'])}) throw new TypeError('Expected tuple of length {len(tdef['elements'])}');")
            for idx, el in enumerate(tdef["elements"]):
                for line in emit_lower_word(el["type"], f"value[{idx}]", "handle", f"base + {el['slot']}"):
                    js.append(f"    {line}")
            js.append("  }")
            js.append(f"  function __lower_alloc_t{tid}(value) {{")
            js.append(f"    const h = rt.__dew_js_object({tdef['words']}, 0);")
            js.append(f"    __lower_t{tid}(h, 0, value);")
            js.append("    return h;")
            js.append("  }")
            js.append(f"  function __hoist_t{tid}(handle, base) {{")
            elems = ", ".join(emit_hoist_word(el["type"], "handle", f"base + {el['slot']}") for el in tdef["elements"])
            js.append(f"    return [{elems}];")
            js.append("  }")
        elif kind == "struct":
            js.append(f"  function __lower_t{tid}(handle, base, value) {{")
            for f in tdef["fields"]:
                fprop = f"value[{json.dumps(f['name'])}]"
                for line in emit_lower_word(f["type"], fprop, "handle", f"base + {f['slot']}", indirect=f["indirect"]):
                    js.append(f"    {line}")
            js.append("  }")
            js.append(f"  function __lower_alloc_t{tid}(value) {{")
            js.append(f"    const h = rt.__dew_js_object({tdef['words']}, 0);")
            js.append(f"    __lower_t{tid}(h, 0, value);")
            js.append("    return h;")
            js.append("  }")
            js.append(f"  function __hoist_t{tid}(handle, base) {{")
            props = ", ".join(
                f"{js_object_key(f['name'])}: {emit_hoist_word(f['type'], 'handle', 'base + ' + str(f['slot']), indirect=f['indirect'])}"
                for f in tdef["fields"]
            )
            js.append(f"    return {{ {props} }};")
            js.append("  }")
        elif kind == "enum":
            js.append(f"  function __lower_t{tid}(handle, base, value) {{")
            js.append("    switch (value?.tag) {")
            for v in tdef["variants"]:
                js.append(f"      case {json.dumps(v['name'])}: {{")
                js.append(f"        rt.__dew_js_set(handle, base, {v['tag']});")
                if v["form"] == 1:
                    if len(v["fields"]) == 1:
                        f = v["fields"][0]
                        for line in emit_lower_word(f["type"], "value.value", "handle", f"base + {f['slot']}", indirect=f["indirect"]):
                            js.append(f"        {line}")
                    else:
                        for idx, f in enumerate(v["fields"]):
                            for line in emit_lower_word(f["type"], f"value.values[{idx}]", "handle", f"base + {f['slot']}", indirect=f["indirect"]):
                                js.append(f"        {line}")
                elif v["form"] == 2:
                    for f in v["fields"]:
                        fprop = f"value[{json.dumps(f['name'])}]"
                        for line in emit_lower_word(f["type"], fprop, "handle", f"base + {f['slot']}", indirect=f["indirect"]):
                            js.append(f"        {line}")
                js.append("        return;")
                js.append("      }")
            js.append(f"      default: throw new TypeError(`Unknown variant tag ${{String(value?.tag)}} for ` + {json.dumps(tdef['name'])});")
            js.append("    }")
            js.append("  }")
            js.append(f"  function __lower_alloc_t{tid}(value) {{")
            js.append(f"    const h = rt.__dew_js_object({tdef['words']}, 0);")
            js.append(f"    __lower_t{tid}(h, 0, value);")
            js.append("    return h;")
            js.append("  }")
            js.append(f"  function __hoist_t{tid}(handle, base) {{")
            js.append("    const tag = rt.__dew_js_get(handle, base) >>> 0;")
            js.append("    switch (tag) {")
            for v in tdef["variants"]:
                if v["form"] == 0:
                    js.append(f"      case {v['tag']}: return {{ tag: {json.dumps(v['name'])} }};")
                elif v["form"] == 1:
                    if len(v["fields"]) == 1:
                        f = v["fields"][0]
                        val_expr = emit_hoist_word(f["type"], "handle", f"base + {f['slot']}", indirect=f["indirect"])
                        js.append(f"      case {v['tag']}: return {{ tag: {json.dumps(v['name'])}, value: {val_expr} }};")
                    else:
                        vals = ", ".join(
                            emit_hoist_word(f["type"], "handle", f"base + {f['slot']}", indirect=f["indirect"])
                            for f in v["fields"]
                        )
                        js.append(f"      case {v['tag']}: return {{ tag: {json.dumps(v['name'])}, values: [{vals}] }};")
                else:
                    props = ", ".join(
                        f"{js_object_key(f['name'])}: {emit_hoist_word(f['type'], 'handle', 'base + ' + str(f['slot']), indirect=f['indirect'])}"
                        for f in v["fields"]
                    )
                    js.append(f"      case {v['tag']}: return {{ tag: {json.dumps(v['name'])}, {props} }};")
            js.append(f"      default: throw new DewTrapError(`Invalid discriminant ${{tag}} for ` + {json.dumps(tdef['name'])});")
            js.append("    }")
            js.append("  }")

    # Build WebAssembly importObject
    js.append("  const wasmImports = {")
    js.append("    __dew_js: {")
    js.append("      trap_write(base, count) {")
    js.append("        trapBuffer += __utf8Dec.decode(new Uint8Array(rt.memory.buffer, base >>> 0, count >>> 0));")
    js.append("      },")
    js.append("      trap_exit(status) {")
    js.append("        let reason = undefined;")
    js.append("        if (rt && rt.memory && rt.memory.buffer.byteLength >= 288) {")
    js.append("          const dv = new DataView(rt.memory.buffer);")
    js.append("          if (dv.getUint32(256, true) === 0x54574544) reason = dv.getUint32(260, true);")
    js.append("        }")
    js.append("        const message = trapBuffer.trim() || 'trap: Dew runtime failure';")
    js.append("        trapBuffer = '';")
    js.append("        throw new DewTrapError(message, status >>> 0, reason);")
    js.append("      },")
    js.append("    },")

    for ns, members in import_groups.items():
        ns_lit = json.dumps(ns)
        own_ns = f"(imports != null && typeof imports === 'object' && Object.hasOwn(imports, {ns_lit}) ? imports[{ns_lit}] : undefined)"
        source_expr = f"({own_ns} ?? {ext_var[ns]})" if ns in ext_var else own_ns
        ns_key = f"[{ns_lit}]" if ns == "__proto__" else ns_lit
        js.append(f"    {ns_key}: {{")
        for imp in members:
            field_lit = json.dumps(imp["field"])
            ret_agg = is_aggregate(imp["result"], types)
            raw_params = [f"__p{i}" for i in range(len(imp["params"]))]
            if ret_agg:
                raw_params.append("__retDest")
            js.append(f"      {field_lit}({', '.join(raw_params)}) {{")
            js.append(f"        const __ns = {source_expr};")
            js.append(f"        const __fn = __ns != null && (typeof __ns === 'object' || typeof __ns === 'function') && Object.hasOwn(__ns, {field_lit}) ? __ns[{field_lit}] : undefined;")
            missing_msg = json.dumps(f"Missing Dew extern {ns}.{imp['field']}")
            js.append(f"        if (typeof __fn !== 'function') throw new TypeError({missing_msg});")
            hoisted_args = [hoist_value_expr(p["type"], f"__p{i}") for i, p in enumerate(imp["params"])]
            if SCALAR_TYPES.get(imp["result"]) == "Unit":
                js.append(f"        __fn({', '.join(hoisted_args)});")
            elif ret_agg:
                js.append(f"        const __res = __fn({', '.join(hoisted_args)});")
                rtdef = types[imp["result"]]
                if rtdef["kind"] == "array":
                    js.append(f"        return __lower_arr_into_t{imp['result']}(__retDest >>> 0, __res);")
                else:
                    js.append(f"        __lower_t{imp['result']}(__retDest >>> 0, 0, __res);")
                    js.append("        return __retDest >>> 0;")
            else:
                js.append(f"        const __res = __fn({', '.join(hoisted_args)});")
                js.append(f"        return {lower_value_expr(imp['result'], '__res')};")
            js.append("      },")
        js.append("    },")
    js.append("  };")
    js.append("")
    js.append("  const loaded = await __loadWasmBytes(source);")
    js.append("  const instance = loaded instanceof WebAssembly.Module")
    js.append("    ? await WebAssembly.instantiate(loaded, wasmImports)")
    js.append("    : (await WebAssembly.instantiate(loaded, wasmImports)).instance;")
    js.append("  rt = instance.exports;")
    js.append("")
    js.append("  return {")
    js.append("    memory: rt.memory,")
    for exp in abi["exports"]:
        pnames = js_param_names(exp["params"])
        ret_agg = is_aggregate(exp["result"], types)
        prop_name = exp["name"] if is_plain_js_ident(exp["name"]) else json.dumps(exp["name"])
        js.append(f"    {prop_name}({', '.join(pnames)}) {{")
        js.append("      const __saved = rt.__dew_js_enter();")
        if has_bytes:
            js.append("      const __bytesMark = bytesTop;")
        js.append("      let __failed = true;")
        js.append("      try {")
        lowered_args = [lower_value_expr(p["type"], pname) for p, pname in zip(exp["params"], pnames)]
        if ret_agg:
            rtdef = types[exp["result"]]
            if rtdef["kind"] == "array":
                alloc = "rt.__dew_js_array_u8()" if _require_array_elem(rtdef["element"]) == "U8" else "rt.__dew_js_array()"
                js.append(f"        const __dest = {alloc};")
            else:
                js.append(f"        const __dest = rt.__dew_js_object({rtdef['words']}, 0);")
            lowered_args.append("__dest")
        call_expr = f"rt[{json.dumps(exp['name'])}]({', '.join(lowered_args)})"
        if SCALAR_TYPES.get(exp["result"]) == "Unit":
            js.append(f"        {call_expr};")
            js.append("        __failed = false;")
        else:
            js.append(f"        const __raw = {call_expr};")
            js.append(f"        const __out = {hoist_value_expr(exp['result'], '__raw')};")
            js.append("        __failed = false;")
            js.append("        return __out;")
        js.append("      } finally {")
        if has_bytes:
            js.append("        bytesTop = __bytesMark;")
        js.append("        if (__failed) { try { rt.__dew_js_leave(__saved); } catch {} }")
        js.append("        else { rt.__dew_js_leave(__saved); }")
        js.append("      }")
        js.append("    },")
    js.append("  };")
    js.append("}")

    top_export_names = assign_top_level_export_names(abi["exports"])
    if emit_top_level:
        js.append("")
        js.append("const __defaultInstance = await instantiate();")
        js.append("export const memory = __defaultInstance.memory;")
        for exp in abi["exports"]:
            raw = exp["name"]
            binding = top_export_names[raw]
            if is_plain_js_ident(raw):
                js.append(f"export const {binding} = __defaultInstance.{raw};")
            else:
                js.append(f"export const {binding} = __defaultInstance[{json.dumps(raw)}];")

    # --- Build TypeScript .d.ts ---
    dts = []
    dts.append("// Generated by Dewdrop (target: wasm32-js). Do not edit by hand.")
    dts.append("")
    dts.append("export class DewTrapError extends Error {")
    dts.append("  readonly status: number;")
    dts.append("  readonly reason: number | undefined;")
    dts.append("  constructor(message: string, status?: number, reason?: number);")
    dts.append("}")
    dts.append("")
    dts.append("export type WasmSource = BufferSource | WebAssembly.Module | Response | URL | string;")
    dts.append("")

    for tid, tdef in types.items():
        if tdef["kind"] == "struct":
            dts.append(f"export interface {ts_names[tid]} {{")
            for f in tdef["fields"]:
                dts.append(f"  {ts_prop_name(f['name'])}: {ts_type(f['type'], types, ts_names)};")
            dts.append("}")
            dts.append("")
        elif tdef["kind"] == "enum":
            members = []
            for v in tdef["variants"]:
                if v["form"] == 0:
                    members.append(f"{{ readonly tag: {json.dumps(v['name'])} }}")
                elif v["form"] == 1:
                    if len(v["fields"]) == 1:
                        ft = ts_type(v["fields"][0]["type"], types, ts_names)
                        members.append(f"{{ readonly tag: {json.dumps(v['name'])}; value: {ft} }}")
                    else:
                        ft = ", ".join(ts_type(f["type"], types, ts_names) for f in v["fields"])
                        members.append(f"{{ readonly tag: {json.dumps(v['name'])}; values: [{ft}] }}")
                else:
                    fprops = "; ".join(f"{ts_prop_name(f['name'])}: {ts_type(f['type'], types, ts_names)}" for f in v["fields"])
                    members.append(f"{{ readonly tag: {json.dumps(v['name'])}; {fprops} }}")
            dts.append(f"export type {ts_names[tid]} =")
            for idx, m in enumerate(members):
                sep = ";" if idx == len(members) - 1 else ""
                dts.append(f"  | {m}{sep}")
            dts.append("")

    if import_groups:
        dts.append("export interface DewImports {")
        for ns, members in import_groups.items():
            opt = "?" if ns in static_imports else ""
            dts.append(f"  {json.dumps(ns)}{opt}: {{")
            for imp in members:
                pnames = js_param_names(imp["params"])
                pstr = ", ".join(
                    f"{pname}: {ts_type(p['type'], types, ts_names)}"
                    for pname, p in zip(pnames, imp["params"])
                )
                rstr = ts_type(imp["result"], types, ts_names, input_pos=True)
                dts.append(f"    {json.dumps(imp['field'])}({pstr}): {rstr};")
            dts.append("  };")
        dts.append("}")
        dts.append("")

    dts.append("export interface DewExports {")
    dts.append("  readonly memory: WebAssembly.Memory;")
    for exp in abi["exports"]:
        pnames = js_param_names(exp["params"])
        pstr = ", ".join(
            f"{pname}: {ts_type(p['type'], types, ts_names, input_pos=True)}"
            for pname, p in zip(pnames, exp["params"])
        )
        rstr = ts_type(exp["result"], types, ts_names)
        prop_name = exp["name"] if is_plain_js_ident(exp["name"]) else json.dumps(exp["name"])
        dts.append(f"  {prop_name}({pstr}): {rstr};")
    dts.append("}")
    dts.append("")

    if dynamic_namespaces:
        dts.append("export function instantiate(imports: DewImports, source?: WasmSource): Promise<DewExports>;")
    else:
        if import_groups:
            dts.append("export interface InstantiateOptions {")
            dts.append("  source?: WasmSource;")
            dts.append("  imports?: DewImports;")
            dts.append("}")
            dts.append("export function instantiate(options?: WasmSource | InstantiateOptions): Promise<DewExports>;")
        else:
            dts.append("export function instantiate(options?: WasmSource | { source?: WasmSource }): Promise<DewExports>;")

    if emit_top_level:
        dts.append("")
        dts.append("export const memory: WebAssembly.Memory;")
        for exp in abi["exports"]:
            raw = exp["name"]
            binding = top_export_names[raw]
            dts.append(f"export const {binding}: DewExports[{json.dumps(raw)}];")

    return "\n".join(js) + "\n", "\n".join(dts) + "\n"


def resolve_output_paths(output_arg):
    out = Path(output_arg)
    if out.suffix in (".js", ".mjs"):
        base = out.name[:-len(out.suffix)]
        js_path = out
    elif out.suffix == ".wasm":
        base = out.name[:-len(out.suffix)]
        js_path = out.with_name(f"{base}.mjs")
    else:
        base = out.name
        js_path = out.with_name(f"{base}.mjs")
    return out.with_name(f"{base}.wasm"), js_path, out.with_name(f"{base}.d.ts")


def link_js(args):
    app = args.module.read_bytes()
    app_info = inspect_module(app)
    js_abi_payload = app_info["custom"].get("dew.js.abi")
    if js_abi_payload is None:
        raise ValueError("input module does not contain a 'dew.js.abi' section (compile with --target=wasm32-js)")
    abi = parse_js_abi(app, payload=js_abi_payload)
    if any(imp["module"] == "__dew_js" for imp in abi["imports"]):
        raise ValueError("extern namespace '__dew_js' is reserved by the wasm32-js runtime")
    wasm_out, js_out, dts_out = resolve_output_paths(args.output)
    providers_cache, _ = resolve_providers(
        app, args, extra_reserved=JS_EXTRA_RESERVED, include_bytes=True, app_info=app_info,
    )
    provider_infos = {ns: inspect_module(raw) for ns, (_, raw) in providers_cache.items()}
    protected_inputs = (
        args.module, args.lockfile, runtime_compiler(args),
        *(module for _, module in args.link_module),
        *(path for path, _ in providers_cache.values()),
    )
    resolved_outputs = [p.resolve() for p in (wasm_out, js_out, dts_out)]
    if len(set(resolved_outputs)) != 3:
        raise ValueError("wasm32-js output paths collide with each other")
    for out_path in (wasm_out, js_out, dts_out):
        protect_output(out_path, protected_inputs)
    wasm_out.parent.mkdir(parents=True, exist_ok=True)

    user_exports = {e["name"] for e in abi["exports"]}
    for name in user_exports:
        if name == "then":
            raise ValueError("export name 'then' is reserved because instantiate() returns a Promise")
        if name.startswith("__dew_js_") or name in ("memory", "$bytes", "$scratch", "$arena"):
            raise ValueError(f"export name {name!r} is reserved by the wasm32-js runtime")

    used_helpers = needed_helpers(abi)
    esm_map = {}
    for entry in args.esm_import:
        if "=" in entry:
            ns, spec = entry.split("=", 1)
            esm_map[ns] = spec
        else:
            esm_map[entry] = entry

    want_debug = (
        getattr(args, "debug_dwarf", False)
        or "dew.debug.sources" in app_info["custom"]
        or any("dew.debug.sources" in info["custom"] for info in provider_infos.values())
    )
    debug = None
    link_prefix = None
    if want_debug:
        from wasm_debug import DebugLink, LINK_EXPORT_PREFIX
        link_prefix = LINK_EXPORT_PREFIX
        debug = DebugLink(
            app, args.module, getattr(args, "wasm_objdump", "wasm-objdump"),
            require_fault=False, required=getattr(args, "debug_dwarf", False),
        )

    app_caps_payload = app_info["custom"].get("dew.caps")
    max_scratch, max_recur = reconcile_caps(
        args, parse_caps_payload(app_caps_payload) if app_caps_payload is not None else None,
    )
    for prov_ns, prov_info in provider_infos.items():
        prov_caps_payload = prov_info["custom"].get("dew.caps")
        prov_caps = parse_caps_payload(prov_caps_payload) if prov_caps_payload is not None else None
        if prov_caps is not None:
            if prov_caps != (max_scratch, max_recur):
                raise ValueError(f"conflicting dew.caps in provider {prov_ns!r}: {prov_caps} vs {(max_scratch, max_recur)}")
        elif any(mod == "rt" for mod, _, _ in prov_info["imports"]) and (max_scratch, max_recur) != (256, 256):
            raise ValueError(f"conflicting dew.caps in provider {prov_ns!r}: default (256, 256) vs {(max_scratch, max_recur)}")

    with tempfile.TemporaryDirectory(prefix="dewdrop-wasm-js-") as temporary:
        work = Path(temporary)
        runtime = compile_checked(args, work, "wasm32-unknown", "wasm", wasi=False, js_host=True,
                                  max_scratch_slots=max_scratch, max_recursion_depth=max_recur)
        raw_runtime = work / "rt.wasm"
        rt_bytes = replace_exports(runtime.read_bytes(), js_runtime_names)
        raw_runtime.write_bytes(debug.track_memories(rt_bytes, "rt") if debug else rt_bytes)

        storage_wat = wasm_storage(work, compiler_host=False, js_host=True)
        storage_wasm = work / "checked_host.wasm"
        subprocess.run((args.wat2wasm, storage_wat, "-o", storage_wasm), check=True)
        if debug:
            storage_wasm.write_bytes(debug.track_memories(storage_wasm.read_bytes(), "checked.host"))

        bridge_wat = work / "js_bridge.wat"
        bridge_wat.write_text(build_bridge_wat(used_helpers), encoding="ascii")
        bridge_wasm = work / "js_bridge.wasm"
        subprocess.run((args.wat2wasm, bridge_wat, "-o", bridge_wasm), check=True)
        if debug:
            bridge_wasm.write_bytes(debug.track_memories(bridge_wasm.read_bytes(), "js_bridge"))

        app_module = args.module
        if debug:
            app_module = work / "debug-app.wasm"
            app_module.write_bytes(debug.instrumented)

        # Put app first so user export names never collide with rt internal names!
        command = [
            args.wasm_merge,
            app_module, "app",
            raw_runtime, "rt",
            bridge_wasm, "js_bridge",
            storage_wasm, "checked.host",
        ]
        for namespace, (module, prov_bytes) in providers_cache.items():
            if debug:
                provider = work / f"debug-provider-{len(command)}.wasm"
                provider.write_bytes(debug.add_sources(prov_bytes, module, namespace))
                module = provider
            command.extend((module, namespace))
        combined = work / "combined.wasm"
        subprocess.run((*command, *FEATURES, "--rename-export-conflicts", "-o", combined), check=True)

        selected = {"memory", "__dew_js_enter", "__dew_js_leave", *used_helpers, *user_exports}
        if abi["static_bytes_end"] != 0:
            selected.add("$bytes")

        def keep_export(name, _kind):
            if name in selected or (debug and name.startswith(link_prefix)):
                return name
            return None

        combined.write_bytes(replace_exports(combined.read_bytes(), keep_export))
        final = work / "linked.wasm"
        opt_passes = ("--remove-unused-module-elements",) if debug else RELEASE_OPT_PASSES
        subprocess.run((args.wasm_opt, *FEATURES, *opt_passes,
                        combined, "-o", final), check=True)
        linked_bytes = debug.finalize(final) if debug else final.read_bytes()

        # Verify no unresolved internal linker or merged provider imports remain
        internal = {"rt", "app", "os", "command", "checked.host", "driver.io", "stdlib.io", "socket_abi", "js_bridge"}
        for mod, name, kind in read_imports(linked_bytes):
            if mod in providers_cache:
                raise ValueError(f"unresolved wasm32-js provider import {mod}.{name}")
            if mod in internal or kind != 0:
                raise ValueError(f"unresolved internal wasm32-js import {mod}.{name}")

    js_abi = abi
    if providers_cache:
        js_abi = {
            **abi,
            "imports": [imp for imp in abi["imports"] if imp["module"] not in providers_cache],
        }
    js_text, dts_text = generate_js_and_dts(
        js_abi, wasm_out.name, esm_map, top_level_await=not args.no_top_level_await,
    )
    # Stage all three outputs in the destination directory before replacing atomically.
    staged = []
    try:
        for target_path, payload in (
            (wasm_out, linked_bytes),
            (js_out, js_text.encode("utf-8")),
            (dts_out, dts_text.encode("utf-8")),
        ):
            fd, tmp_name = tempfile.mkstemp(prefix=f".{target_path.name}.", dir=target_path.parent)
            tmp_path = Path(tmp_name)
            staged.append((tmp_path, target_path))
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(payload)
            except BaseException:
                tmp_path.unlink(missing_ok=True)
                raise
        for tmp_path, target_path in staged:
            os.replace(tmp_path, target_path)
    except BaseException:
        for tmp_path, _ in staged:
            tmp_path.unlink(missing_ok=True)
        raise
    return wasm_out, js_out, dts_out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path, help="compiled wasm32-js .wasm object")
    parser.add_argument("output", type=Path, help="output path or stem (writes .wasm, .mjs/.js, and .d.ts)")
    parser.add_argument("--esm-import", action="append", default=[], metavar="NAMESPACE[=SPECIFIER]",
                        help="bind a bare extern namespace to a static ESM import specifier")
    parser.add_argument("--no-top-level-await", action="store_true",
                        help="export only instantiate() without top-level auto-instantiation")
    add_runtime_selection(parser)
    parser.add_argument("--link-module", nargs=2, action="append", default=[], metavar=("NAMESPACE", "FILE"),
                        help="satisfy imports from a core Wasm library module")
    parser.add_argument("--lockfile", type=Path, help="resolve named externs from this dew.lock")
    parser.add_argument("--wat2wasm", default="wat2wasm")
    parser.add_argument("--wasm-merge", default="wasm-merge")
    parser.add_argument("--wasm-opt", default="wasm-opt")
    parser.add_argument("--wasm-objdump", default="wasm-objdump")
    parser.add_argument("--debug-dwarf", action="store_true", help="rebuild source DWARF for the linked wasm32-js module")
    args = parser.parse_args(argv)
    args.compiler_host = False
    link_js(args)


if __name__ == "__main__":
    main()
