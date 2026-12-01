"""Build the freestanding serial checked runtime and its raw storage adapter."""

from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
CHECKED = ROOT / "runtime" / "checked"
FOUNDATION = ROOT / "runtime" / "foundation"
SHARED = ("lifecycle", "numeric", "aggregates", "references", "packed_words", "roots", "bytes")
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


def uses_dew_runtime(args):
    return args.runtime_bootstrap is not None or args.runtime_dew is not None


def compile_checked(args, work, target, host):
    files = [FOUNDATION / "unit.dew"]
    if host != "wasm":
        files.append(FOUNDATION / "native_memory.dew")
    files.extend(CHECKED / f"{name}.dew" for name in SHARED)
    if host == "wasm":
        files.append(CHECKED / "wasm.dew")
    else:
        files.extend((CHECKED / "native.dew", CHECKED / f"{host}.dew"))
    output = work / ("checked.wasm" if host == "wasm" else "checked.o")
    options = [f"-Dtarget={target}", f"-Dvectors_enabled={args.vectors_enabled}"]
    if host != "wasm":
        options.append(f"-Dos={host}")
    if args.runtime_bootstrap is not None:
        source = work / "checked.dew"
        source.write_bytes(b"\n".join(path.read_bytes() for path in files))
        subprocess.run((args.runtime_bootstrap.resolve(), *options, source, output), cwd=ROOT, check=True)
    else:
        with output.open("wb") as stream:
            subprocess.run((args.runtime_dew.resolve(), *options, *files), cwd=ROOT, stdout=stream, check=True)
    return output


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


def linux_storage(work):
    def data(symbol, contents):
        yield f".globl {symbol}"
        yield f"{symbol}:"
        for start in range(0, len(contents), 32):
            yield ".byte " + ",".join(map(str, contents[start:start + 32]))

    source = work / "checked-storage.S"
    lines = [".bss", ".balign 64", ".globl dd_checked_state", "dd_checked_state:",
             f".zero {CONTEXT_BYTES + 32}", ".globl dd_checked_stats_buffer",
             "dd_checked_stats_buffer:", ".zero 160", ".section .rodata", ".balign 8",
             *data("dd_checked_messages", diagnostic_records()),
             *data("dd_checked_command_data", strings(COMMAND_STRINGS, 32)),
             '.section .note.GNU-stack,"",%progbits']
    source.write_text("\n".join(lines) + "\n", encoding="ascii")
    return source


def wasm_storage(work):
    source = work / "checked-host.wat"
    entries = (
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
    encoded = "".join(f"\\{byte:02x}" for byte in messages)
    init = f'  (data (memory $runtime) (i32.const 1024) "{encoded}")'
    source.write_text("\n".join(["(module", *imports, *exports, init, ")"]), encoding="ascii")
    return source
