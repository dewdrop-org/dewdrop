"""Build the freestanding serial checked runtime and its raw storage adapter."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from build_self_host import write_debug_source_package
from debug_runtime_layout import dew_layout, storage_sections


ROOT = Path(__file__).resolve().parents[1]
CHECKED = ROOT / "runtime" / "checked"
FOUNDATION = ROOT / "runtime" / "foundation"
DRIVER = ROOT / "runtime" / "driver"
COMPILER_CORE = ("lifecycle", "numeric", "aggregates", "references", "packed_words", "roots", "bytes")
SHARED = (*COMPILER_CORE, "codecs", "url", "json", "time", "net", "http", "streams", "fs", "tls",
          "collections_hash", "collections_ordered", "collections_bits_sort")
DRIVER_SOURCES = ("state", "features", "sources", "options", "scanner", "debug_source", "debug_native", "artifact", "tape")
CONTEXT_BYTES = 339456
COMMAND_STRINGS = (
    "trap", "callback-trap", "--stats", "root live ", " B, committed ",
    " B, reserved ", " B, scratch extents ", " B\n",
)


def add_runtime_selection(parser):
    runtime = parser.add_mutually_exclusive_group()
    runtime.add_argument("--runtime-bootstrap", type=Path, metavar="COMPILER",
                         help="use the Dew serial runtime compiled by the Goose bootstrap")
    runtime.add_argument("--runtime-dew", type=Path, metavar="COMPILER",
                         help="use the Dew serial runtime compiled by the self-hosted compiler")
    parser.add_argument("-Dvectors_enabled", dest="vectors_enabled", default="true",
                        choices=("true", "false"), help="select SIMD in the Dew runtime byte scanner (default: true)")
    parser.add_argument("--runtime-target", default=None,
                        help="override target passed when compiling the Dew checked runtime (e.g. x86_64-fp16)")


def runtime_compiler(args):
    return (args.runtime_dew or args.runtime_bootstrap or ROOT / "build" / "dewdrop").resolve()


def _cache_source_key(path):
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else Path("cache") / path.name


def compile_checked(args, work, target, host, *, wasi=False, wasi_sockets=False, wasi2=False, host_tls=False, tasks=False, wasm_debug=False, js_host=False):
    if (ROOT / "self_host").is_dir():
        cache = ROOT / "build" / "cache" / "dew-runtime"
    else:
        cache_env = "LOCALAPPDATA" if os.name == "nt" else "XDG_CACHE_HOME"
        cache_home = Path(os.environ.get(cache_env) or Path.home() / ".cache")
        cache = cache_home / "dewdrop" / "dew-runtime"
    cache.mkdir(parents=True, exist_ok=True)
    files = [FOUNDATION / "unit.dew"]
    if host != "wasm":
        files.append(FOUNDATION / "native_memory.dew")
    compiler_only = getattr(args, "compiler_host", False) and not getattr(args, "debugger_host", False)
    files.extend(CHECKED / f"{name}.dew" for name in (COMPILER_CORE if compiler_only else SHARED))
    if host == "wasm":
        files.append(CHECKED / ("wasm_js.dew" if js_host else "wasm.dew"))
    else:
        files.extend((CHECKED / "native.dew", CHECKED / f"{host}.dew"))
        if host != "linux":
            files.extend((FOUNDATION / f"{host}_platform.dew", CHECKED / "desktop_memory.dew"))
        if host == "windows":
            files.append(FOUNDATION / "windows_arguments.dew")
    if not compiler_only:
        if host == "wasm" and wasi2:
            files.extend((CHECKED / "wasi2_cabi.dew", CHECKED / "stdlib_io_wasip2.dew",
                          CHECKED / "files.dew", CHECKED / "net_wasip2.dew"))
        else:
            io = "linux" if host == "linux" else "wasi" if wasi else "unsupported"
            files.append(CHECKED / f"stdlib_io_{io}.dew")
            if io != "unsupported":
                files.append(CHECKED / "files.dew")
            network = "linux" if host == "linux" else "wasi" if (host == "wasm" and wasi_sockets and not js_host) else "unsupported"
            files.append(CHECKED / f"net_{network}.dew")
        tls_backend = "linux" if (host == "linux" and host_tls) else "unsupported"
        files.append(CHECKED / f"tls_{tls_backend}.dew")
        proc_backend = "linux" if host == "linux" else "wasi" if (host == "wasm" and wasi and not wasi2 and not js_host) else "unsupported"
        files.append(CHECKED / f"stdlib_proc_{proc_backend}.dew")
    if getattr(args, "compiler_host", False):
        files.extend(DRIVER / f"{name}.dew" for name in (*DRIVER_SOURCES, host))
        if host in ("linux", "macos"):
            files.append(DRIVER / "test_command.dew")
    if getattr(args, "debugger_host", False):
        host_adapters = {
            "linux": "ptrace_host.dew",
            "macos": "macos_mach_host.dew",
            "windows": "windows_debug_host.dew",
        }
        if adapter := host_adapters.get(host):
            files.append(ROOT / "dewbug" / "native" / adapter)
    if tasks:
        files.extend((CHECKED / "tasks.dew", CHECKED / f"tasks_{host}.dew"))
    inspect = getattr(args, "native_debug_inspect", False)
    if inspect:
        files.append(CHECKED / "debug_inspect.dew")
        if tasks:
            files.extend((CHECKED / "debug_tasks.dew", CHECKED / "tasks_inspect.dew", dew_layout(cache)))
    if wasm_debug:
        files.append(CHECKED / "debug_wasm.dew")
    suffix = ".wasm" if host == "wasm" else ".o"
    options = [f"-Dtarget={target}", f"-Dvectors_enabled={args.vectors_enabled}"]
    if host == "linux" and getattr(args, "compiler_host", False):
        options.append("-Dcompiler_host=true")
    if host != "wasm":
        options.append(f"-Dos={host}")
    if tasks:
        options.append("-Dtasks_enabled=true")
    if inspect or wasm_debug:
        options.append("-Ddebug_inspection=true")
    debug_info = getattr(args, "native_debug_info", "none")
    if debug_info != "none":
        optimization = getattr(args, "native_debug_optimization", "debug")
        options.extend((f"--opt={optimization}", f"--debug-info={debug_info}", "--debug-runtime=off"))
        options.extend(f"--debug-prefix-map={mapping}" for mapping in args.debug_prefix_map)
        if inspect and tasks:
            options.append(f"--debug-prefix-map={files[-1].parent}=<dew-generated>")
    use_dew = bool(args.runtime_dew) or (host == "wasm" and wasi2)
    compiler = (args.runtime_dew or (ROOT / "build" / "dewdrop-dew" if use_dew else runtime_compiler(args))).resolve()
    source_text = [path.read_bytes() for path in files]
    digest = hashlib.sha256(Path(__file__).read_bytes())
    digest.update(os.fsencode(compiler))
    with compiler.open("rb") as stream:
        digest.update(hashlib.file_digest(stream, "sha256").digest())
    digest.update(b"dew" if use_dew else b"bootstrap")
    digest.update("\0".join(options).encode())
    for path, contents in zip(files, source_text, strict=True):
        digest.update(b"\0" + os.fsencode(_cache_source_key(path)) + b"\0" + contents)
    artifact = cache / f"{host}-{target}-{digest.hexdigest()}{suffix}"
    magic = b"\0asm" if host == "wasm" else b"\x7fELF"
    if artifact.is_file():
        with artifact.open("rb") as stream:
            if stream.read(4) == magic:
                return artifact
    with tempfile.NamedTemporaryFile(prefix=f"{host}-{target}-", suffix=suffix, dir=cache, delete=False) as pending:
        output = Path(pending.name)
    try:
        if not use_dew:
            source = work / "checked.dew"
            if debug_info == "none":
                source.write_bytes(b"\n".join(source_text))
            else:
                mapping = work / "checked.sources"
                write_debug_source_package(files, source, mapping)
                options.extend(("--debug-source-map", mapping))
            subprocess.run((compiler, *options, source, output), cwd=ROOT, check=True)
        else:
            with output.open("wb") as stream:
                subprocess.run((compiler, *options, *files), cwd=ROOT, stdout=stream, check=True)
        with output.open("rb") as stream:
            if stream.read(4) != magic:
                raise ValueError(f"{compiler} did not produce a checked runtime object")
        os.replace(output, artifact)
    finally:
        output.unlink(missing_ok=True)
    return artifact


def strings(records, width):
    data = bytearray()
    for text in records:
        encoded = text.encode("ascii")
        if len(encoded) >= width:
            raise ValueError(f"checked runtime record exceeds {width} bytes: {text!r}")
        data.extend(encoded.ljust(width, b"\0"))
    return bytes(data)


def diagnostic_records():
    reasons = (CHECKED / "messages.txt").read_text(encoding="ascii").splitlines()
    return strings((f"trap: {reason}\n" for reason in reasons), 64)


def compiler_records():
    return strings(json.loads((DRIVER / "text.json").read_text(encoding="ascii")), 128)


def native_storage(work, host, *, compiler_host=False, tasks=False, inspect=False):
    prefix = "_" if host == "macos" else ""

    def data(symbol, contents):
        symbol = prefix + symbol
        yield f".globl {symbol}"
        yield f"{symbol}:"
        for start in range(0, len(contents), 32):
            yield ".byte " + ",".join(map(str, contents[start:start + 32]))

    def zero(symbol, bytes):
        symbol = prefix + symbol
        return [".balign 64", f".globl {symbol}", f"{symbol}:", f".zero {bytes}"]

    source = work / "checked-storage.S"
    scratch_spares = 384 if compiler_host and host == "linux" else (320 if host == "linux" else 32)
    lines = [".bss", *zero("dd_checked_state", CONTEXT_BYTES + scratch_spares),
             *zero("dd_checked_stats_buffer", 160),
             *zero("dd_proc_args", 32)]
    if not compiler_host:
        lines.extend((*zero("dd_fs_table", 2048), *zero("dd_tls_table", 1024)))
    if compiler_host:
        lines.extend(zero("dh_options", 512))
    if tasks:
        lines.extend(zero("dd_task_state", 2304))
    if inspect:
        debug_state, debug_descriptor = storage_sections(tasks, host)
        lines.extend(debug_state)
    sections = {"macos": ".section __TEXT,__const", "windows": '.section .rdata,"dr"',
                "linux": ".section .rodata"}
    lines.extend((sections[host], ".balign 8", *data("dd_checked_messages", diagnostic_records()),
                  *data("dd_checked_command_data", strings(COMMAND_STRINGS, 32))))
    if inspect:
        lines.extend(debug_descriptor)
    if compiler_host:
        lines.extend(data("dh_text", compiler_records()))
        if host in ("linux", "macos"):
            lines.extend(data("dh_test_launcher", (ROOT / "scripts" / "compiler_test_command.py").read_bytes() + b"\0"))
    if host == "linux":
        lines.append('.section .note.GNU-stack,"",%progbits')
    source.write_text("\n".join(lines) + "\n", encoding="ascii")
    return source


def wasm_storage(work, compiler_host=False, debug_fault=None, *, js_host=False):
    source = work / "checked-host.wat"
    entries = () if js_host else (
        ("root_commit", 2, True), ("root_clear", 3, False), ("root_copy", 4, False),
        ("entry_is_run", 0, True), ("entry_invoke", 1, True), ("entry_event", 1, True),
    )
    # This alias keeps generated application-only imports out of raw units.
    imports = ['  (import "rt" "memory" (memory $runtime 1))']
    exports = []
    for name, count, result in entries:
        params = f" (param {' '.join(['i32'] * count)})" if count else ""
        returns = " (result i32)" if result else ""
        imports.append(f'  (import "host" "{name}" (func ${name}{params}{returns}))')
        exports.append(f'  (export "{name}" (func ${name}))')
    messages = diagnostic_records()
    if len(messages) > 65536 - 1024:
        raise ValueError("checked diagnostics do not fit in the runtime static page")
    def init(position, data):
        encoded = "".join(f"\\{byte:02x}" for byte in data)
        return f'  (data (memory $runtime) (i32.const {position}) "{encoded}")'

    data = [init(1024, messages)]
    if compiler_host:
        records = compiler_records()
        if len(records) > 16384:
            raise ValueError("compiler diagnostics do not fit in the runtime static page")
        data.append(init(16384, records))
    if debug_fault:
        data.extend(('  (memory $debug_state (export "debug-state") 1 1)',
                     '  (global $fault_marker (mut i32) (i32.const 0))',
                     '  (func $debug_checked_fault (export "debug_checked_fault") '
                     f'(export "{debug_fault}") (param i32) '
                     'i32.const 0 local.get 0 i32.store $debug_state '
                     'i32.const 1 global.set $fault_marker)'))
    source.write_text("\n".join(["(module", *imports, *exports, *data, ")"]), encoding="ascii")
    return source
