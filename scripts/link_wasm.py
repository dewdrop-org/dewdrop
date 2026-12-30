"""Link a Dew wasm32 object as a standalone WASI or Facet command."""

import argparse
from pathlib import Path
import os
import subprocess
import tempfile

from checked_runtime import (
    COMPILER_HOST_EXPORTS, add_runtime_selection, compile_checked, parse_caps_payload,
    reconcile_caps, runtime_compiler, wasm_storage,
)
from package_link import package_artifact, package_lock


ROOT = Path(__file__).resolve().parents[1]
BINDINGS = ROOT / "runtime" / "wasm"
FEATURES = (
    "--enable-multimemory",
    "--enable-bulk-memory",
    "--enable-simd",
    "--enable-multivalue",
    "--enable-fp16",
    "--enable-nontrapping-float-to-int",
    "--enable-sign-ext",
    "--enable-mutable-globals",
    "--enable-tail-call",
)
RELEASE_OPT_PASSES = (
    "-O1",
    "--one-caller-inline-max-function-size=20",
    "--inlining-optimizing",
    "--remove-unused-brs",
    "--merge-blocks",
    "--coalesce-locals",
    "--reorder-locals",
    "--simplify-locals-nostructure",
    "--vacuum",
    "--precompute",
    "--rse",
    "--remove-unused-brs",
    "--merge-blocks",
    "--simplify-locals-nostructure",
    "--vacuum",
    "--remove-unused-module-elements",
)
HEADER = b"\0asm\x01\0\0\0"
COMPILER_HOST = {name: tuple(spec["params"]) for name, spec in COMPILER_HOST_EXPORTS.items()}
COMPILER_HOST_RESULTS = {name: spec["result"] for name, spec in COMPILER_HOST_EXPORTS.items()}


class OutputAliasesInput(ValueError):
    pass


def protect_output(output, inputs):
    output = output.resolve()
    for path in inputs:
        if path is None:
            continue
        candidate = Path(path).resolve()
        try:
            same = output.samefile(candidate)
        except FileNotFoundError:
            same = output == candidate
        if same:
            raise OutputAliasesInput(f"output path aliases input {candidate}")


def uleb(data, pos, bits=32):
    value = 0
    for shift in range(0, bits, 7):
        if pos >= len(data):
            break
        byte = data[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128 and value < 1 << bits:
            return value, pos
    raise ValueError("malformed Wasm index")


def encode(value):
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    out.append(value)
    return bytes(out)


def sections(data):
    if not data.startswith(HEADER):
        raise ValueError("expected a core Wasm module")
    pos = len(HEADER)
    while pos < len(data):
        section = data[pos]
        size, start = uleb(data, pos + 1)
        pos = start + size
        if pos > len(data):
            raise ValueError("truncated Wasm section")
        yield section, data[start:pos]


def read_name(data, pos):
    length, start = uleb(data, pos)
    end = start + length
    if end > len(data):
        raise ValueError("truncated Wasm name")
    return data[start:end].decode(), end


def value_type_end(payload, pos):
    if pos >= len(payload):
        raise ValueError("truncated Wasm value type")
    return uleb(payload, pos + 1, 33)[1] if payload[pos] in (0x63, 0x64) else pos + 1


def import_limits_end(payload, pos):
    flags, pos = uleb(payload, pos)
    bits = 64 if flags & 4 else 32
    _, pos = uleb(payload, pos, bits)
    if flags & 1:
        _, pos = uleb(payload, pos, bits)
    if flags & 8:
        _, pos = uleb(payload, pos)
    return pos


def imports(data):
    for section, payload in sections(data):
        if section != 2:
            continue
        count, pos = uleb(payload, 0)
        for _ in range(count):
            module, pos = read_name(payload, pos)
            name, pos = read_name(payload, pos)
            if pos >= len(payload):
                raise ValueError("truncated Wasm import")
            kind = payload[pos]
            pos += 1
            if kind == 0:
                _, pos = uleb(payload, pos)
            elif kind == 1:
                pos = import_limits_end(payload, value_type_end(payload, pos))
            elif kind == 2:
                pos = import_limits_end(payload, pos)
            elif kind == 3:
                pos = value_type_end(payload, pos) + 1
            elif kind == 4:
                _, pos = uleb(payload, pos + 1)
            else:
                raise ValueError(f"unknown Wasm import kind {kind}")
            yield module, name, kind
        if pos != len(payload):
            raise ValueError("invalid Wasm import section size")


def value_types(payload, pos):
    count, pos = uleb(payload, pos)
    result = []
    for _ in range(count):
        end = value_type_end(payload, pos)
        result.append(bytes(payload[pos:end]))
        pos = end
    return tuple(result), pos


def function_signatures(data):
    types = []
    function_types = []
    exported = {}
    for section, payload in sections(data):
        if section == 1:
            count, pos = uleb(payload, 0)
            for _ in range(count):
                if pos >= len(payload) or payload[pos] != 0x60:
                    raise ValueError("unsupported Wasm function type")
                params, pos = value_types(payload, pos + 1)
                results, pos = value_types(payload, pos)
                types.append((params, results))
            if pos != len(payload):
                raise ValueError("invalid Wasm type section size")
        elif section == 2:
            count, pos = uleb(payload, 0)
            for _ in range(count):
                _, pos = read_name(payload, pos)
                _, pos = read_name(payload, pos)
                if pos >= len(payload):
                    raise ValueError("truncated Wasm import")
                kind = payload[pos]
                pos += 1
                if kind == 0:
                    type_index, pos = uleb(payload, pos)
                    function_types.append(type_index)
                elif kind == 1:
                    pos = import_limits_end(payload, value_type_end(payload, pos))
                elif kind == 2:
                    pos = import_limits_end(payload, pos)
                elif kind == 3:
                    pos = value_type_end(payload, pos) + 1
                elif kind == 4:
                    _, pos = uleb(payload, pos + 1)
                else:
                    raise ValueError(f"unknown Wasm import kind {kind}")
            if pos != len(payload):
                raise ValueError("invalid Wasm import section size")
        elif section == 3:
            count, pos = uleb(payload, 0)
            for _ in range(count):
                type_index, pos = uleb(payload, pos)
                function_types.append(type_index)
            if pos != len(payload):
                raise ValueError("invalid Wasm function section size")
        elif section == 7:
            for name, kind, index in exports(payload):
                if kind == 0:
                    exported[name] = index
    result = {}
    for name, index in exported.items():
        if index >= len(function_types) or function_types[index] >= len(types):
            raise ValueError("invalid Wasm function type index")
        result[name] = types[function_types[index]]
    return result


def inspect_module(data):
    """Single-pass parse of a core Wasm module's imports, exports, signatures, and custom sections."""
    types = []
    function_types = []
    mod_imports = []
    mod_exports = []
    exported_funcs = {}
    custom = {}
    for section, payload in sections(data):
        if section == 0:
            name, after = read_name(payload, 0)
            if name not in custom:
                custom[name] = payload[after:]
        elif section == 1:
            count, pos = uleb(payload, 0)
            for _ in range(count):
                if pos >= len(payload) or payload[pos] != 0x60:
                    raise ValueError("unsupported Wasm function type")
                params, pos = value_types(payload, pos + 1)
                results, pos = value_types(payload, pos)
                types.append((params, results))
            if pos != len(payload):
                raise ValueError("invalid Wasm type section size")
        elif section == 2:
            count, pos = uleb(payload, 0)
            for _ in range(count):
                module, pos = read_name(payload, pos)
                name, pos = read_name(payload, pos)
                if pos >= len(payload):
                    raise ValueError("truncated Wasm import")
                kind = payload[pos]
                pos += 1
                if kind == 0:
                    type_index, pos = uleb(payload, pos)
                    function_types.append(type_index)
                elif kind == 1:
                    pos = import_limits_end(payload, value_type_end(payload, pos))
                elif kind == 2:
                    pos = import_limits_end(payload, pos)
                elif kind == 3:
                    pos = value_type_end(payload, pos) + 1
                elif kind == 4:
                    _, pos = uleb(payload, pos + 1)
                else:
                    raise ValueError(f"unknown Wasm import kind {kind}")
                mod_imports.append((module, name, kind))
            if pos != len(payload):
                raise ValueError("invalid Wasm import section size")
        elif section == 3:
            count, pos = uleb(payload, 0)
            for _ in range(count):
                type_index, pos = uleb(payload, pos)
                function_types.append(type_index)
            if pos != len(payload):
                raise ValueError("invalid Wasm function section size")
        elif section == 7:
            for name, kind, index in exports(payload):
                mod_exports.append((name, kind, index))
                if kind == 0:
                    exported_funcs[name] = index
    signatures = {}
    for name, index in exported_funcs.items():
        if index >= len(function_types) or function_types[index] >= len(types):
            raise ValueError("invalid Wasm function type index")
        signatures[name] = types[function_types[index]]
    return {
        "imports": mod_imports,
        "exports": mod_exports,
        "signatures": signatures,
        "custom": custom,
    }


LINKER_NAMESPACES = {"rt", "app", "host", "os", "command", "checked.host", "driver.io", "stdlib.io", "socket_abi"}


def resolve_providers(app, args, *, extra_reserved=(), include_bytes=False, app_info=None):
    reserved = LINKER_NAMESPACES | set(extra_reserved)
    locked = package_lock(args.lockfile)
    for ns in locked:
        if not ns or ns in reserved:
            raise ValueError(f"empty or reserved module namespace {ns!r} in dew.lock")
    providers = {}
    for namespace, module in args.link_module:
        if not namespace or namespace in reserved or namespace in providers:
            raise ValueError(f"empty, reserved, or duplicate module namespace {namespace!r}")
        if namespace in locked:
            raise ValueError(f"namespace {namespace!r} is supplied by dew.lock")
        path = Path(module).resolve()
        providers[namespace] = (path, path.read_bytes())

    namespaces = set()
    queue = [
        app_info["imports"] if app_info is not None else imports(app),
        *(imports(raw) for _, raw in providers.values()),
    ]
    for mod_imports in queue:
        for namespace, _, kind in mod_imports:
            if kind == 0:
                namespaces.add(namespace)
            if namespace in locked and namespace not in providers:
                if not namespace or namespace in reserved:
                    raise ValueError(f"empty or reserved module namespace {namespace!r} in dew.lock")
                module = package_artifact(locked, namespace, "wasm32")
                raw = module.read_bytes()
                providers[namespace] = (module, raw)
                queue.append(imports(raw))
    unresolved = namespaces - providers.keys()
    if include_bytes:
        return providers, unresolved
    return {ns: path for ns, (path, _) in providers.items()}, unresolved


def check_command(data, providers, host_imports=(), *, wasi2=False):
    internal = LINKER_NAMESPACES - ({"host"} | set(host_imports))
    info = inspect_module(data)
    for module, name, kind in info["imports"]:
        if module in providers or module in internal or kind != 0:
            raise ValueError(f"unresolved command import {module}.{name}")
    entry_name = "wasi:cli/run@0.2.0#run" if wasi2 else "_start"
    entries = info["exports"]
    memory_exported = ("memory", 2, 0) in entries
    start_exported = any(name == entry_name and kind == 0 for name, kind, _ in entries)
    if not memory_exported:
        raise ValueError("the command's host I/O memory must be memory 0")
    expected_sig = ((), (b"\x7f",)) if wasi2 else ((), ())
    if not start_exported or info["signatures"].get(entry_name) != expected_sig:
        raise ValueError(f"the command must export {entry_name}")


def exports(payload):
    number, pos = uleb(payload, 0)
    for _ in range(number):
        name, pos = read_name(payload, pos)
        if pos >= len(payload):
            raise ValueError("truncated Wasm export")
        kind = payload[pos]
        index, pos = uleb(payload, pos + 1)
        yield name, kind, index
    if pos != len(payload):
        raise ValueError("trailing bytes in Wasm export section")


def replace_exports(data, select):
    module = bytearray(HEADER)
    for section, payload in sections(data):
        if section == 7:
            items = []
            for old, kind, index in exports(payload):
                name = select(old, kind)
                if name is not None:
                    key = name.encode()
                    items.append(encode(len(key)) + key + bytes([kind]) + encode(index))
            payload = encode(len(items)) + b"".join(items)
        module.extend(bytes([section]) + encode(len(payload)) + payload)
    return bytes(module)


def runtime_names(name, kind):
    if kind == 2 and name == "memory":
        return name
    if kind != 0:
        return None
    if name == "dd_wasm_run":
        return "$call"
    if name == "dd_mark_impl":
        return "mark"
    if name.startswith("ds_") or name == "cabi_realloc":
        return name
    if name.startswith("dh_") and name.removeprefix("dh_") in COMPILER_HOST:
        return name
    if name.startswith("dd_") and not name.startswith("dd_code_") and name not in (
        "dd_main", "dd_alignment_trap", "dd_field_address",
    ):
        return name.removeprefix("dd_")
    return None


def wat_name(text):
    return '"' + "".join(f"\\{byte:02x}" for byte in text.encode()) + '"'


def root_exports(entries):
    return [name for name, kind, _ in sorted(entries, key=lambda entry: entry[2])
            if kind == 2 and not name.startswith("$")]


def dispatch(roots, body, fallback):
    for index in range(len(roots)):
        yield f'    (if (i32.eq (local.get $root) (i32.const {index})) (then {body(index)}))'
    yield f'    {fallback})'


def wasm_bench_wat(samples, sample_ms, warmup_ms):
    max_i64 = (1 << 63) - 1
    sample_ns = min(sample_ms * 1_000_000, max_i64)
    warmup_ns = min(warmup_ms * 1_000_000, max_i64)
    if sample_ns <= 0xFFFFFFFFFFFFFFFF // 67108864:
        iters_expr = f"(i64.div_u (i64.mul (local.get $last_batch) (i64.const {sample_ns})) (local.get $last_ns))"
    else:
        max_safe_batch = 0xFFFFFFFFFFFFFFFF // sample_ns
        iters_expr = (
            f"(if (result i64) (i64.le_u (local.get $last_batch) (i64.const {max_safe_batch}))"
            f" (then (i64.div_u (i64.mul (local.get $last_batch) (i64.const {sample_ns})) (local.get $last_ns)))"
            f" (else (i64.trunc_f64_u (f64.min (f64.const 100000000.0) (f64.max (f64.const 1.0)"
            f" (f64.div (f64.mul (f64.convert_i64_u (local.get $last_batch))"
            f" (f64.convert_i64_u (i64.const {sample_ns}))) (f64.convert_i64_u (local.get $last_ns))))))))"
        )
    return f'''
  (func $bench_run (param $n i64) (result i64)
    (local $t0 i64) (local $t1 i64) (local $i i64)
    (local.set $t0 (call $bench_clock))
    (block $done (loop $again
      (br_if $done (i64.ge_u (local.get $i) (local.get $n)))
      (drop (call $main))
      (local.set $i (i64.add (local.get $i) (i64.const 1)))
      (br $again)))
    (local.set $t1 (call $bench_clock))
    (if (result i64) (i64.gt_u (local.get $t1) (local.get $t0))
      (then (i64.sub (local.get $t1) (local.get $t0)))
      (else (i64.const 0))))
  (func $bench_append_u64 (param $out i32) (param $val i64) (result i32)
    (local $end i32) (local $low i32) (local $high i32) (local $tmp i32)
    (local.set $end (local.get $out))
    (loop $digits
      (i32.store8 $runtime (local.get $end)
        (i32.add (i32.const 48) (i32.wrap_i64 (i64.rem_u (local.get $val) (i64.const 10)))))
      (local.set $end (i32.add (local.get $end) (i32.const 1)))
      (local.set $val (i64.div_u (local.get $val) (i64.const 10)))
      (br_if $digits (i64.ne (local.get $val) (i64.const 0))))
    (local.set $low (local.get $out))
    (local.set $high (i32.sub (local.get $end) (i32.const 1)))
    (block $rev_done (loop $rev
      (br_if $rev_done (i32.ge_u (local.get $low) (local.get $high)))
      (local.set $tmp (i32.load8_u $runtime (local.get $low)))
      (i32.store8 $runtime (local.get $low) (i32.load8_u $runtime (local.get $high)))
      (i32.store8 $runtime (local.get $high) (local.get $tmp))
      (local.set $low (i32.add (local.get $low) (i32.const 1)))
      (local.set $high (i32.sub (local.get $high) (i32.const 1)))
      (br $rev)))
    (local.get $end))
  (func (export "entry_invoke") (param $mode i32) (result i32)
    (local $page i32) (local $base i32) (local $batch i64) (local $warmup i64)
    (local $last_batch i64) (local $last_ns i64) (local $dt i64) (local $iters i64)
    (local $s i32) (local $text i32) (local $cursor i32) (local $iov i32) (local $written i32)
    (local $total i32) (local $sent i32) (local $rc i32)
    (local.set $page (memory.grow $runtime (i32.const 1)))
    (if (i32.eq (local.get $page) (i32.const -1)) (then (return (i32.const 1))))
    (local.set $base (i32.shl (local.get $page) (i32.const 16)))
    (drop (call $main))
    (local.set $batch (i64.const 1))
    (local.set $last_batch (i64.const 1))
    (local.set $last_ns (i64.const 1))
    (block $cal_done (loop $cal
      (local.set $dt (call $bench_run (local.get $batch)))
      (local.set $warmup (i64.add (local.get $warmup) (local.get $dt)))
      (local.set $last_batch (local.get $batch))
      (local.set $last_ns (if (result i64) (i64.ne (local.get $dt) (i64.const 0)) (then (local.get $dt)) (else (i64.const 1))))
      (br_if $cal_done (i64.ge_u (local.get $warmup) (i64.const {warmup_ns})))
      (br_if $cal_done (i64.ge_u (local.get $dt) (i64.const {sample_ns})))
      (br_if $cal_done (i64.ge_u (local.get $batch) (i64.const 67108864)))
      (local.set $batch (i64.shl (local.get $batch) (i64.const 1)))
      (br $cal)))
    (local.set $iters {iters_expr})
    (if (i64.lt_u (local.get $iters) (i64.const 1)) (then (local.set $iters (i64.const 1))))
    (if (i64.gt_u (local.get $iters) (i64.const 100000000)) (then (local.set $iters (i64.const 100000000))))
    (block $meas_done (loop $meas
      (br_if $meas_done (i32.ge_u (local.get $s) (i32.const {samples})))
      (i64.store $runtime (i32.add (local.get $base) (i32.shl (local.get $s) (i32.const 3)))
        (call $bench_run (local.get $iters)))
      (local.set $s (i32.add (local.get $s) (i32.const 1)))
      (br $meas)))
    (local.set $text (i32.add (local.get $base) (i32.const 4096)))
    (i32.store8 $runtime (local.get $text) (i32.const 68))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 1)) (i32.const 69))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 2)) (i32.const 87))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 3)) (i32.const 95))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 4)) (i32.const 66))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 5)) (i32.const 69))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 6)) (i32.const 78))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 7)) (i32.const 67))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 8)) (i32.const 72))
    (i32.store8 $runtime (i32.add (local.get $text) (i32.const 9)) (i32.const 32))
    (local.set $cursor (call $bench_append_u64 (i32.add (local.get $text) (i32.const 10)) (local.get $iters)))
    (i32.store8 $runtime (local.get $cursor) (i32.const 32))
    (local.set $cursor (call $bench_append_u64 (i32.add (local.get $cursor) (i32.const 1)) (i64.const 0)))
    (local.set $s (i32.const 0))
    (block $fmt_done (loop $fmt
      (br_if $fmt_done (i32.ge_u (local.get $s) (i32.const {samples})))
      (i32.store8 $runtime (local.get $cursor) (i32.const 32))
      (local.set $cursor (call $bench_append_u64 (i32.add (local.get $cursor) (i32.const 1))
        (i64.load $runtime (i32.add (local.get $base) (i32.shl (local.get $s) (i32.const 3))))))
      (local.set $s (i32.add (local.get $s) (i32.const 1)))
      (br $fmt)))
    (i32.store8 $runtime (local.get $cursor) (i32.const 10))
    (local.set $total (i32.sub (i32.add (local.get $cursor) (i32.const 1)) (local.get $text)))
    (local.set $iov (i32.add (local.get $base) (i32.const 3968)))
    (local.set $written (i32.add (local.get $base) (i32.const 4000)))
    (block $wr_done (loop $wr
      (br_if $wr_done (i32.ge_u (local.get $sent) (local.get $total)))
      (i32.store $runtime (local.get $iov) (i32.add (local.get $text) (local.get $sent)))
      (i32.store $runtime (i32.add (local.get $iov) (i32.const 4)) (i32.sub (local.get $total) (local.get $sent)))
      (local.set $rc (call $bench_write_chunk (i32.const 1) (local.get $iov) (local.get $written)))
      (br_if $wr (i32.eq (local.get $rc) (i32.const 1)))
      (br_if $wr_done (i32.ne (local.get $rc) (i32.const 0)))
      (local.set $sent (i32.add (local.get $sent) (i32.load $runtime (local.get $written))))
      (br $wr)))
    (i32.const 0))'''


def host_module(app, fixture, compiler_host=False, *, test_entry=None, bench_entry=None, bench_config=None, app_info=None):
    info = app_info if app_info is not None else inspect_module(app)
    entries = info["exports"]
    if any(name == "_start" for name, _, _ in entries):
        raise ValueError("application export name '_start' is reserved by the command adapter")
    roots = root_exports(entries)
    functions = {name for name, kind, _ in entries if kind == 0}
    signatures = info["signatures"]
    i32 = b"\x7f"
    run = "run" in functions
    if test_entry is not None and bench_entry is not None:
        raise ValueError("cannot combine --test-entry and --bench-entry")
    if test_entry is not None:
        if not test_entry.startswith(".test.") or test_entry not in functions:
            raise ValueError(f"unknown Dew test entry {test_entry!r}")
        if "run" in functions:
            raise ValueError("Dew test entries require a module built with --test")
    elif bench_entry is not None:
        if not bench_entry.startswith(".bench.") or bench_entry not in functions:
            raise ValueError(f"unknown Dew benchmark entry {bench_entry!r}")
        if functions & {"run", "main"}:
            raise ValueError("Dew benchmark entries require a module built with --bench")
    elif not run and "main" not in functions:
        raise ValueError("the module must export run(u32) or main()")
    entry = test_entry or bench_entry or ("run" if run else "main")
    expected = ((i32,), (i32,)) if run else ((), (i32,))
    if signatures[entry] != expected:
        raise ValueError(f"{entry} has an incompatible command entry signature")
    if "on_event" in functions and signatures["on_event"] != ((i32,), (i32,)):
        raise ValueError("on_event has an incompatible callback signature")
    yield "(module"
    yield '  (import "rt" "memory" (memory $runtime 0))'
    for index, name in enumerate(roots):
        yield f'  (import "app" {wat_name(name)} (memory $root{index} 0))'
    signature = "(param i32) " if run else ""
    yield f'  (import "app" {wat_name(entry)} (func $main {signature}(result i32)))'
    if bench_entry is not None:
        yield '  (import "rt" "ds_monotonic_nanos" (func $bench_clock (result i64)))'
        yield '  (import "os" "write_chunk" (func $bench_write_chunk (param i32 i32 i32) (result i32)))'
    if compiler_host:
        for name, types in COMPILER_HOST.items():
            params = f"(param {' '.join(types)}) " if types else ""
            result = COMPILER_HOST_RESULTS[name]
            yield f'  (import "rt" "dh_{name}" (func ${name} {params}(result {result})))'
        for name in COMPILER_HOST:
            yield f'  (export "{name}" (func ${name}))'
    event = "on_event" in functions
    if event:
        yield '  (import "app" "on_event" (func $callback (param i32) (result i32)))'
    if fixture and event:
        yield (BINDINGS / "fixture_host.wat").read_text()

    yield f'  (func (export "entry_is_run") (result i32) (i32.const {int(run)}))'
    if bench_entry is not None:
        parts = (bench_config or "25,15,20").split(",")
        if len(parts) != 3:
            raise ValueError("--bench-config expects SAMPLES,SAMPLE_MS,WARMUP_MS")
        samples = max(1, min(256, int(parts[0])))
        sample_ms = max(1, int(parts[1]))
        warmup_ms = max(1, int(parts[2]))
        yield wasm_bench_wat(samples, sample_ms, warmup_ms)
    else:
        argument = " (local.get $mode)" if run else ""
        yield f'  (func (export "entry_invoke") (param $mode i32) (result i32) (call $main{argument}))'
    call = "(call $callback (local.get $value))" if event else "(i32.const -1)"
    yield f'  (func $event (export "entry_event") (param $value i32) (result i32) {call})'
    yield '  (func (export "root_commit") (param $root i32) (param $pages i32) (result i32)'
    yield from dispatch(roots, lambda i: f'''
      (return (i32.ne
        (memory.grow $root{i} (i32.sub (local.get $pages) (memory.size $root{i})))
        (i32.const -1)))''', "(i32.const 0)")
    yield '  (func (export "root_clear") (param $root i32) (param $offset i32) (param $length i32)'
    yield from dispatch(roots, lambda i: f'''
      (memory.fill $root{i} (local.get $offset) (i32.const 0) (local.get $length))
      (return)''', "unreachable")
    yield '  (func (export "root_copy") (param $root i32) (param $offset i32) (param $dest i32) (param $length i32)'
    yield from dispatch(roots, lambda i: f'''
      (memory.copy $runtime $root{i} (local.get $dest) (local.get $offset) (local.get $length))
      (return)''', "unreachable")
    yield ")"


def link(args):
    wasi2 = getattr(args, "wasi2", False)
    if wasi2 and (args.wasi_sockets_adapter or args.facet or args.compiler_host or args.fixture_host):
        raise ValueError("--wasi2 cannot be combined with --wasi-sockets-adapter, --facet, --compiler-host, or --fixture-host")
    if args.wasi_sockets_adapter and (args.facet or args.compiler_host or args.fixture_host):
        raise ValueError("the WASI sockets component is an application command")
    if args.compiler_host and args.facet:
        raise ValueError("the seekable compiler command uses WASI file input")
    app = args.module.read_bytes()
    app_info = inspect_module(app)
    providers_cache, namespaces = resolve_providers(app, args, include_bytes=True, app_info=app_info)
    provider_infos = {ns: inspect_module(raw) for ns, (_, raw) in providers_cache.items()}
    protect_output(args.output, (args.module, args.lockfile, args.wasi_sockets_adapter,
                                 runtime_compiler(args),
                                 *(module for _, module in args.link_module),
                                 *(path for path, _ in providers_cache.values())))
    wasi_command = args.compiler_host or args.wasi_sockets_adapter or wasi2
    facet_imports = "facet" in namespaces and "wasi_snapshot_preview1" not in namespaces
    binding = "facet" if args.facet or (facet_imports and not wasi_command) else "wasi"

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
    debug = None
    auto_debug = (not args.debug_dwarf and not args.wasi_sockets_adapter and not wasi2 and not args.compiler_host and
                  ("dew.debug.sources" in app_info["custom"] or
                   any("dew.debug.sources" in info["custom"] for info in provider_infos.values())))
    if args.debug_dwarf or auto_debug:
        if args.debug_dwarf and (binding != "wasi" or args.wasi_sockets_adapter or wasi2 or args.compiler_host):
            raise ValueError("Wasm debugging requires a core WASI application command")
        from wasm_debug import DebugLink, FAULT_EXPORT, LINK_EXPORT_PREFIX
        debug = DebugLink(app, args.module, args.wasm_objdump,
                          require_fault=binding == "wasi", required=args.debug_dwarf)
    with tempfile.TemporaryDirectory(prefix="dewdrop-wasm-") as temporary:
        work = Path(temporary)
        runtime = compile_checked(args, work, "wasm32-wasi", "wasm", wasi=binding == "wasi",
                                  wasi_sockets=bool(args.wasi_sockets_adapter), wasi2=wasi2,
                                  wasm_debug=debug is not None,
                                  max_scratch_slots=max_scratch, max_recursion_depth=max_recur)
        raw_runtime = work / "rt.wasm"
        runtime_data = replace_exports(runtime.read_bytes(), runtime_names)
        raw_runtime.write_bytes(debug.track_memories(runtime_data, "rt") if debug else runtime_data)
        host = work / "host.wat"
        host.write_text("\n".join(host_module(
            app, args.fixture_host, args.compiler_host,
            test_entry=args.test_entry,
            bench_entry=getattr(args, "bench_entry", None),
            bench_config=getattr(args, "bench_config", None),
            app_info=app_info,
        )))
        foundation = ROOT / "runtime" / "foundation"
        if wasi2:
            sources = ((host, "host"), (BINDINGS / "wasi2_os.wat", "os"),
                       (wasm_storage(work, False, None), "checked.host"))
        else:
            sources = ((host, "host"), (BINDINGS / f"{binding}.wat", "os"), (BINDINGS / "command.wat", "command"))
            sources += ((wasm_storage(work, args.compiler_host, FAULT_EXPORT if debug else None), "checked.host"),
                        (foundation / "socket_abi.wat", "socket_abi"))
            if binding == "wasi":
                sources += ((ROOT / "runtime" / "checked" / "stdlib_io_wasi.wat", "stdlib.io"),)
            if args.compiler_host:
                sources += ((foundation / "wasi_input.wat", "driver.io"),)
        app_module = args.module
        if debug:
            app_module = work / "debug-app.wasm"
            app_module.write_bytes(debug.instrumented)
        command = [args.wasm_merge, raw_runtime, "rt", app_module, "app"]
        for source, label in sources:
            binary = work / f"{label}.wasm"
            subprocess.run((args.wat2wasm, source, "-o", binary), check=True)
            if debug:
                binary.write_bytes(debug.track_memories(binary.read_bytes(), label, instrumented=label == "checked.host"))
            command.extend((binary, label))
        for namespace, (module, prov_bytes) in providers_cache.items():
            if debug:
                provider = work / f"debug-provider-{len(command)}.wasm"
                provider.write_bytes(debug.add_sources(prov_bytes, module, namespace))
                module = provider
            command.extend((module, namespace))
        combined = work / "combined.wasm"
        subprocess.run((*command, *FEATURES, "--rename-export-conflicts", "-o", combined), check=True)
        selected = {"memory", "wasi:cli/run@0.2.0#run", "cabi_realloc"} if wasi2 else {"memory", "_start"}
        if args.fixture_host:
            selected.add("$call")
        if args.wasi_sockets_adapter:
            selected.add("cabi_realloc")
        def keep_export(name, _):
            if name in selected or (debug and name.startswith(LINK_EXPORT_PREFIX)):
                return name
            return None

        combined.write_bytes(replace_exports(combined.read_bytes(), keep_export))
        final = work / "linked.wasm"
        opt_passes = ("--remove-unused-module-elements",) if debug else RELEASE_OPT_PASSES
        subprocess.run((args.wasm_opt, *FEATURES, *opt_passes,
                        combined, "-o", final), check=True)
        command_bytes = debug.finalize(final) if debug else final.read_bytes()
        check_command(command_bytes, providers_cache, args.allow_import, wasi2=wasi2)
        if wasi2:
            embedded = work / "embedded.wasm"
            subprocess.run((args.wasm_tools, "component", "embed", BINDINGS / "wasi2-wit",
                            final, "-o", embedded), check=True)
            fd, tmp_name = tempfile.mkstemp(prefix=".dewdrop-wasm-", dir=args.output.resolve().parent)
            os.close(fd)
            pending = Path(tmp_name)
            try:
                subprocess.run((args.wasm_tools, "component", "new", embedded, "-o", pending), check=True)
                os.replace(pending, args.output)
            finally:
                pending.unlink(missing_ok=True)
        elif args.wasi_sockets_adapter:
            embedded = work / "embedded.wasm"
            subprocess.run((args.wasm_tools, "component", "embed", BINDINGS / "sockets-wit",
                            final, "-o", embedded), check=True)
            fd, tmp_name = tempfile.mkstemp(prefix=".dewdrop-wasm-", dir=args.output.resolve().parent)
            os.close(fd)
            pending = Path(tmp_name)
            try:
                subprocess.run((args.wasm_tools, "component", "new", embedded, "--adapt",
                                f"wasi_snapshot_preview1={args.wasi_sockets_adapter}", "--realloc-via-memory-grow",
                                "-o", pending), check=True)
                os.replace(pending, args.output)
            finally:
                pending.unlink(missing_ok=True)
        else:
            with tempfile.NamedTemporaryFile(prefix=".dewdrop-wasm-", dir=args.output.resolve().parent, delete=False) as stream:
                pending = Path(stream.name)
                try:
                    stream.write(command_bytes)
                    stream.close()
                    os.replace(pending, args.output)
                finally:
                    pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--facet", action="store_true", help="select the Facet command adapter explicitly")
    parser.add_argument("--compiler-host", action="store_true", help="link seekable WASI source input and artifact output")
    parser.add_argument("--test-entry", help="use the named Dew test export as the command entry")
    parser.add_argument("--bench-entry", help="wrap the named Dew benchmark export in the in-process WASI benchmark harness")
    parser.add_argument("--bench-config", help="benchmark harness config SAMPLES,SAMPLE_MS,WARMUP_MS (default: 25,15,20)")
    parser.add_argument("--fixture-host", action="store_true", help=argparse.SUPPRESS)
    add_runtime_selection(parser)
    parser.add_argument("--link-module", nargs=2, action="append", default=[], metavar=("NAMESPACE", "FILE"),
                        help="satisfy imports from a core Wasm library module")
    parser.add_argument("--lockfile", type=Path, help="resolve named externs from this dew.lock")
    parser.add_argument("--allow-import", action="append", default=[], metavar="NAMESPACE",
                        help="allow an internal linker namespace to remain a host import")
    parser.add_argument("--wat2wasm", default="wat2wasm")
    parser.add_argument("--wasm-merge", default="wasm-merge")
    parser.add_argument("--wasm-opt", default="wasm-opt")
    parser.add_argument("--wasm-objdump", default="wasm-objdump")
    parser.add_argument("--debug-dwarf", action="store_true", help="rebuild source DWARF for the linked WASI command")
    parser.add_argument("--wasm-tools", default="wasm-tools")
    parser.add_argument("--wasi-sockets-adapter", type=Path, metavar="PREVIEW1_COMMAND_ADAPTER",
                        help="link as a WASI 0.2 command component with sockets")
    parser.add_argument("--wasi2", action="store_true",
                        help="link as a pure adapter-free WASI 0.2 command component (FS, TCP, UDP, streams, clocks)")
    args = parser.parse_args()
    try:
        protect_output(args.output, (args.module, args.lockfile, args.wasi_sockets_adapter, runtime_compiler(args),
                                     *(module for _, module in args.link_module)))
        link(args)
    except OutputAliasesInput as error:
        parser.exit(1, f"{error}\n")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        try:
            args.output.unlink(missing_ok=True)
        except OSError:
            pass
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
