"""Link a Dew wasm32 object as a standalone WASI or Facet command."""

import argparse
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
BINDINGS = ROOT / "runtime" / "wasm"
FEATURES = ("--enable-multimemory", "--enable-bulk-memory", "--enable-simd", "--enable-multivalue", "--enable-fp16")
HEADER = b"\0asm\x01\0\0\0"
COMPILER_HOST = {
    "source_length": (), "compiler_target": (), "source_byte": ("i32",), "source_line_end": ("i32", "i32"),
    "source_digit_end": ("i32", "i32"), "source_word_end": ("i32", "i32"), "source_layout_end": ("i32", "i32"),
    "source_name_hash": ("i32", "i32"), "source_name_equal": ("i32", "i32", "i32"),
    "source_brace_special": ("i32", "i32"),
    "source_quote_special": ("i32", "i32"), "artifact_word": ("i32",), "artifact_byte": ("i32",),
    "artifact_source": ("i32", "i32"), "artifact_chunk": ("i64", "i32"), "artifact_finish": (),
    "compile_error": ("i32",), "source_import": ("i32", "i32", "i32"), "source_file_end": ("i32",),
    "source_project": ("i32",), "source_prelude": ("i32",), "source_can_import": ("i32", "i32", "i32"), "source_is_stdlib": ("i32",),
}


def uleb(data, pos):
    value = 0
    for shift in range(0, 35, 7):
        if pos >= len(data):
            break
        byte = data[pos]
        pos += 1
        value |= (byte & 127) << shift
        if byte < 128 and value <= 0xffffffff:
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


def check_command(data, binding, sockets=False, host_imports=()):
    namespace = "wasi_snapshot_preview1" if binding == "wasi" else "facet"
    allowed = {namespace, *host_imports}
    for section, payload in sections(data):
        if section == 2:
            count, pos = uleb(payload, 0)
            for _ in range(count):
                module, pos = read_name(payload, pos)
                name, pos = read_name(payload, pos)
                wasi_socket = sockets and module.startswith(("wasi:sockets/", "wasi:io/"))
                if (not wasi_socket and module not in allowed) or pos >= len(payload) or payload[pos] != 0:
                    raise ValueError(f"unresolved command import {module}.{name}")
                _, pos = uleb(payload, pos + 1)
        if section == 7 and ("memory", 2, 0) not in exports(payload):
            raise ValueError("the command's host I/O memory must be memory 0")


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


def dispatch(roots, body, fallback):
    for index in range(len(roots)):
        yield f'    (if (i32.eq (local.get $root) (i32.const {index})) (then {body(index)}))'
    yield f'    {fallback})'


def host_module(app, fixture, compiler_host=False):
    entries = next((list(exports(payload)) for section, payload in sections(app) if section == 7), [])
    roots = [name for name, kind, _ in sorted(entries, key=lambda entry: entry[2])
             if kind == 2 and not name.startswith("$")]
    functions = {name for name, kind, _ in entries if kind == 0}
    run = "run" in functions
    if not run and "main" not in functions:
        raise ValueError("the module must export run(u32) or main()")
    yield "(module"
    yield '  (import "rt" "memory" (memory $runtime 0))'
    for index, name in enumerate(roots):
        yield f'  (import "app" {wat_name(name)} (memory $root{index} 0))'
    signature = "(param i32) " if run else ""
    entry = "run" if run else "main"
    yield f'  (import "app" "{entry}" (func $main {signature}(result i32)))'
    if compiler_host:
        for name, types in COMPILER_HOST.items():
            params = f"(param {' '.join(types)}) " if types else ""
            yield f'  (import "rt" "dh_{name}" (func ${name} {params}(result i32)))'
        for name in COMPILER_HOST:
            yield f'  (export "{name}" (func ${name}))'
    event = "on_event" in functions
    if event:
        yield '  (import "app" "on_event" (func $callback (param i32) (result i32)))'
    if fixture:
        if not event:
            raise ValueError("the callback fixture must export on_event")
        yield (BINDINGS / "fixture_host.wat").read_text()

    yield f'  (func (export "entry_is_run") (result i32) (i32.const {int(run)}))'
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
    binding = "facet" if args.facet else "wasi"
    if args.wasi_sockets_adapter and (args.facet or args.compiler_host or args.fixture_host):
        raise ValueError("the WASI sockets component is an application command")
    if args.compiler_host and args.facet:
        raise ValueError("the seekable compiler command uses WASI file input")
    module_names = {"rt", "app", "host", "os", "command"}
    for namespace, _ in args.link_module:
        if not namespace or namespace in module_names:
            raise ValueError(f"empty or duplicate module namespace {namespace!r}")
        module_names.add(namespace)
    with tempfile.TemporaryDirectory(prefix="dewdrop-wasm-") as temporary:
        work = Path(temporary)
        raw_runtime = work / "runtime.wasm"
        source = "compiler_wasi.zig" if args.compiler_host else "checked.zig"
        source_path = ROOT / "runtime" / source
        modules = (
            ("--dep", "stdlib", f"-Mroot={source_path}", f"-Mstdlib={ROOT / 'stdlib/embedded.zig'}")
            if args.compiler_host else (source_path,)
        )
        subprocess.run((args.zig, "build-exe", "-O", "ReleaseFast",
                        "-target", "wasm32-freestanding", "-fno-entry", "-rdynamic", "-fstrip", "--export-memory",
                        "-fno-stack-check", "-fno-stack-protector", *modules, f"-femit-bin={raw_runtime}"), check=True)
        raw_runtime.write_bytes(replace_exports(raw_runtime.read_bytes(), runtime_names))
        host = work / "host.wat"
        host.write_text("\n".join(host_module(args.module.read_bytes(), args.fixture_host, args.compiler_host)))
        sources = ((host, "host"), (BINDINGS / f"{binding}.wat", "os"), (BINDINGS / "command.wat", "command"))
        command = [args.wasm_merge, raw_runtime, "rt", args.module, "app"]
        for source, label in sources:
            binary = work / f"{label}.wasm"
            subprocess.run((args.wat2wasm, source, "-o", binary), check=True)
            command.extend((binary, label))
        for namespace, module in args.link_module:
            command.extend((Path(module).resolve(), namespace))
        combined = work / "combined.wasm"
        subprocess.run((*command, *FEATURES, "--rename-export-conflicts", "-o", combined), check=True)
        selected = {"memory", "_start"}
        if args.fixture_host:
            selected.add("$call")
        if args.wasi_sockets_adapter:
            selected.add("cabi_realloc")
        combined.write_bytes(replace_exports(combined.read_bytes(), lambda name, _: name if name in selected else None))
        final = work / "linked.wasm"
        subprocess.run((args.wasm_opt, *FEATURES, "--remove-unused-module-elements",
                        combined, "-o", final), check=True)
        command_bytes = final.read_bytes()
        check_command(command_bytes, binding, bool(args.wasi_sockets_adapter), args.allow_import)
        if args.wasi_sockets_adapter:
            embedded = work / "embedded.wasm"
            subprocess.run((args.wasm_tools, "component", "embed", BINDINGS / "sockets-wit",
                            final, "-o", embedded), check=True)
            subprocess.run((args.wasm_tools, "component", "new", embedded, "--adapt",
                            f"wasi_snapshot_preview1={args.wasi_sockets_adapter}", "--realloc-via-memory-grow",
                            "-o", args.output), check=True)
        else:
            args.output.write_bytes(command_bytes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("module", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--facet", action="store_true", help="bind Facet instead of WASI Preview 1")
    parser.add_argument("--compiler-host", action="store_true", help="link seekable WASI source input and artifact output")
    parser.add_argument("--fixture-host", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--link-module", nargs=2, action="append", default=[], metavar=("NAMESPACE", "FILE"),
                        help="satisfy imports from a core Wasm library module")
    parser.add_argument("--allow-import", action="append", default=[], metavar="NAMESPACE",
                        help="leave function imports for an embedding host to supply")
    parser.add_argument("--wat2wasm", default="wat2wasm")
    parser.add_argument("--wasm-merge", default="wasm-merge")
    parser.add_argument("--wasm-opt", default="wasm-opt")
    parser.add_argument("--wasm-tools", default="wasm-tools")
    parser.add_argument("--wasi-sockets-adapter", type=Path, metavar="PREVIEW1_COMMAND_ADAPTER",
                        help="link as a WASI 0.2 command component with sockets")
    try:
        link(parser.parse_args())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
