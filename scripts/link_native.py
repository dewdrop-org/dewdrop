"""Link a Dew ELF object against the matching native platform runtime."""

import argparse
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from native_link import CALLBACK_HOST, C_FLAGS, LINK_FLAGS, runtime_commands


ROOT = Path(__file__).resolve().parents[1]
FORMATS = {
    "linux-x86_64": (62, "x86_64-linux-gnu"),
    "linux-aarch64": (183, "aarch64-linux-gnu"),
    "linux-riscv64": (243, "riscv64-linux-gnu"),
    "macos-x86_64": (62, "x86_64-macos.12.0"),
    "macos-aarch64": (183, "aarch64-macos.12.0"),
    "windows-x86_64": (62, "x86_64-windows-gnu"),
    "windows-aarch64": (183, "aarch64-windows-gnu"),
}
ENTRIES = {
    "dd_run_entry": "dw_run",
    "dd_main_entry": "dw_main",
    "dd_event_entry": "dw_on_event",
    "dd_bridge_entry": "dw_bridge_entry",
    "dd_before_run": "dh_before_run",
}


def object_sections(data, machine):
    if not data.startswith(b"\x7fELF\x02\x01\x01"):
        raise ValueError("expected a Dew ELF64 little-endian object")
    fields = struct.unpack_from("<HHIQQQIHHHHHH", data, 16)
    kind, actual = fields[:2]
    table = fields[5]
    size, count, string_index = fields[10:]
    if kind != 1 or actual != machine or size != 64 or count <= string_index:
        raise ValueError("ELF object does not match the selected architecture")
    headers = [struct.unpack_from("<IIQQQQIIQQ", data, table + size * index) for index in range(count)]
    strings = headers[string_index]
    names = data[strings[4]:strings[4] + strings[5]]
    return {read_string(names, header[0]): (index, data[header[4]:header[4] + header[5]])
            for index, header in enumerate(headers)}


def read_string(table, offset):
    end = table.index(0, offset)
    return table[offset:end].decode()


def symbol_name(name):
    # Prevent arbitrary assembler input from being interpreted as a directive.
    if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name):
        raise ValueError(f"unsupported native symbol {name!r}")
    return name


def assembly_bytes(data):
    for offset in range(0, len(data), 32):
        yield ".byte " + ",".join(map(str, data[offset:offset + 32]))


def translated_assembly(data, machine, platform, fixture, compiler_host=False):
    parts = object_sections(data, machine)
    text_index, text = parts[".text"]
    _, names = parts[".strtab"]
    _, relocations = parts[".rela.text"]
    _, raw_symbols = parts[".symtab"]
    symbols = list(struct.iter_unpack("<IBBHQQ", raw_symbols))
    prefix = "_" if platform == "macos" else ""
    labels = {}
    defined_names = {}
    globals_ = set()
    for symbol_index, (name_offset, info, _, section, value, _) in enumerate(symbols):
        if section != text_index or info & 15 != 2:
            continue
        if info >> 4 == 1:
            name = symbol_name(read_string(names, name_offset))
            label = prefix + name
            globals_.add(name)
            labels.setdefault(value, []).append(".globl " + label)
        else:
            label = f".Ldew_{symbol_index}"
        defined_names[symbol_index] = label
        labels.setdefault(value, []).append(label + ":")

    patches = {}
    for offset, info, addend in struct.iter_unpack("<QQq", relocations):
        symbol_index = info >> 32
        name = defined_names.get(symbol_index)
        if name is None:
            record = symbols[symbol_index]
            name = prefix + symbol_name(read_string(names, record[0]))
        kind = info & 0xffffffff
        if machine == 62:
            if kind != 4 or addend != -4 or not offset or text[offset - 1:offset + 4] != b"\xe8\0\0\0\0":
                raise ValueError("unsupported x86-64 relocation")
            patches[offset - 1] = (f"callq {name}", 5)
        else:
            if kind != 283 or addend != 0 or text[offset:offset + 4] != b"\0\0\0\x94":
                raise ValueError("unsupported AArch64 relocation")
            patches[offset] = (f"bl {name}", 4)

    yield ".text"
    yield ".p2align 4"
    pos = 0
    for point in sorted(labels.keys() | patches.keys()):
        if not pos <= point <= len(text):
            raise ValueError("overlapping native labels or relocations")
        yield from assembly_bytes(text[pos:point])
        yield from labels.get(point, ())
        if point in patches:
            instruction, width = patches[point]
            yield instruction
            pos = point + width
        else:
            pos = point
    yield from assembly_bytes(text[pos:])
    yield '.section __DATA_CONST,__const' if platform == "macos" else '.section .rdata,"dr"'
    yield ".p2align 3"
    for slot, entry in ENTRIES.items():
        yield f".globl {prefix}{slot}"
        value = prefix + entry if entry in globals_ else "0"
        yield f"{prefix}{slot}: .quad {value}"
    yield f".globl {prefix}dd_compiler_options"
    yield f"{prefix}dd_compiler_options: .quad {prefix + 'dh_options' if compiler_host else '0'}"
    if "dw_run" not in globals_ and "dw_main" not in globals_:
        raise ValueError("the object must export run(u32) or main()")
    if fixture and "dw_on_event" not in globals_:
        raise ValueError("the callback fixture must export on_event")


def native_link(args, work):
    def run(*command):
        subprocess.run(command, cwd=ROOT, check=True)

    machine, triple = FORMATS[args.platform]
    host, arch = args.platform.split("-", 1)
    zig = args.zig
    cc = (zig, "cc", "-target", triple)
    if arch == "riscv64":
        cc += ("-mcpu=baseline_rv64",)
    artifact = args.object.resolve()
    output = args.output.resolve()
    foreign_objects = [path.resolve() for path in args.link_object]
    compiler_objects = []
    omit_frame_pointer = args.compiler_host and args.platform == "linux-x86_64"
    if args.compiler_host:
        if args.platform in ("linux-riscv64", "windows-aarch64"):
            raise ValueError("the compiler driver does not support this platform")
        sources = ("runtime/compiler_host.zig", f"runtime/{host}/compiler_io")
        for source in (sources[0], sources[1] + (".S" if host == "linux" else ".zig")):
            obj = work / (Path(source).stem + ".o")
            if source.endswith(".zig"):
                frame_flags = ("-fomit-frame-pointer",) if omit_frame_pointer else ()
                run(zig, "build-obj", "-O", "ReleaseFast", "-target", triple, "-fno-stack-check",
                    "-fno-stack-protector", *frame_flags, "--dep", "stdlib", f"-Mroot={source}",
                    "-Mstdlib=stdlib/embedded.zig", f"-femit-bin={obj}")
            else:
                run(*cc, "-c", source, "-o", obj)
            compiler_objects.append(obj)
    if host == "linux":
        object_sections(artifact.read_bytes(), machine)
        objects = []
        for obj, command in runtime_commands(zig, cc, arch, work, omit_frame_pointer=omit_frame_pointer):
            run(*command)
            objects.append(obj)
        extra = CALLBACK_HOST if args.fixture_host else ()
        run(*cc, *C_FLAGS, *LINK_FLAGS, *objects, *compiler_objects, *extra, artifact, *foreign_objects, "-o", output)
        return

    assembly = work / "program.S"
    assembly.write_text("\n".join(translated_assembly(artifact.read_bytes(), machine, host, args.fixture_host,
                                                      args.compiler_host)) + "\n")
    objects = []
    for source in ("runtime/checked.zig", f"runtime/{host}/platform.zig"):
        obj = work / (Path(source).stem + ".o")
        run(zig, "build-obj", source, "-O", "ReleaseFast", "-target", triple, "-fno-stack-check",
            "-fno-stack-protector", f"-femit-bin={obj}")
        objects.append(obj)
    extra = (CALLBACK_HOST[0],) if args.fixture_host else ()
    link = ("-lSystem",) if host == "macos" else ("-lkernel32", "-Wl,-e,mainCRTStartup")
    run(*cc, *C_FLAGS, "-nostdlib", *objects, *compiler_objects, assembly, "runtime/bridge.S", *extra, *foreign_objects, *link, "-o", output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=FORMATS)
    parser.add_argument("object", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--link-object", type=Path, action="append", default=[], metavar="FILE",
                        help="link a target-native object or static archive")
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--compiler-host", action="store_true", help="link the compiler I/O driver")
    parser.add_argument("--fixture-host", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-") as temporary:
        try:
            native_link(args, Path(temporary))
        except (OSError, ValueError, KeyError, struct.error, subprocess.CalledProcessError) as error:
            parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
