"""Link a Dew ELF object against the matching native platform runtime."""

import argparse
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from checked_runtime import add_runtime_selection, compile_checked, linux_storage, uses_dew_runtime
from native_link import CALLBACK_HOST, C_FLAGS, LINK_FLAGS, runtime_commands
from package_link import package_artifact, package_lock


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


def undefined_symbols(parts):
    _, names = parts[".strtab"]
    _, raw_symbols = parts[".symtab"]
    return {
        read_string(names, name_offset)
        for name_offset, _, _, section, _, _ in struct.iter_unpack("<IBBHQQ", raw_symbols)
        if name_offset != 0 and section == 0
    }


def assembly_symbol(name):
    """Quote an exact ELF symbol without permitting assembler injection."""
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        raise ValueError(f"unsupported native symbol {name!r}")
    if re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name):
        return name
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


def assembly_bytes(data):
    for offset in range(0, len(data), 32):
        yield ".byte " + ",".join(map(str, data[offset:offset + 32]))


def translated_assembly(data, machine, platform, fixture=False, compiler_host=False, *, runtime_unit=False):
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
            name = read_string(names, name_offset)
            label = assembly_symbol(prefix + name)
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
            name = assembly_symbol(prefix + read_string(names, record[0]))
        kind = info & 0xffffffff
        if machine == 62:
            if kind == 4 and addend == -4 and offset and text[offset - 1:offset + 4] == b"\xe8\0\0\0\0":
                patches[offset - 1] = (f"callq {name}", 5)
            elif (kind == 2 and addend == -4 and offset >= 3 and
                  text[offset - 3:offset + 4] == b"\x48\x8d\x05\0\0\0\0"):
                patches[offset - 3] = (f"leaq {name}(%rip), %rax", 7)
            else:
                raise ValueError("unsupported x86-64 relocation")
        else:
            instruction = text[offset:offset + 4]
            if addend == 0 and kind == 283 and instruction == b"\0\0\0\x94":
                patches[offset] = (f"bl {name}", 4)
            elif addend == 0 and kind == 275 and instruction == b"\0\0\0\x90":
                expression = f"{name}@PAGE" if platform == "macos" else name
                patches[offset] = (f"adrp x0, {expression}", 4)
            elif addend == 0 and kind == 277 and instruction == b"\0\0\0\x91":
                expression = f"{name}@PAGEOFF" if platform == "macos" else f":lo12:{name}"
                patches[offset] = (f"add x0, x0, {expression}", 4)
            else:
                raise ValueError("unsupported AArch64 relocation")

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
    if runtime_unit:
        return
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


def named_providers(parts, args):
    if ".dew.extern" not in parts:
        return {}
    _, data = parts[".dew.extern"]
    fields = data.decode().split("\0")
    if len(fields) % 2 != 1 or fields[-1] != "" or any(not field for field in fields[:-1]):
        raise ValueError("invalid Dew foreign import section")
    providers = {}
    owners = {}
    for namespace, symbol in zip(fields[0:-1:2], fields[1:-1:2]):
        if namespace == "rt" and symbol.startswith("ds_"):
            continue
        if symbol in owners and owners[symbol] != namespace:
            raise ValueError(f"native symbol {symbol!r} is imported from both {owners[symbol]!r} and {namespace!r}")
        owners[symbol] = namespace
        providers.setdefault(namespace, set()).add(symbol)
    if not providers:
        return {}
    packages = package_lock(args.lockfile)
    for namespace in providers:
        if namespace not in packages:
            raise ValueError(f"unresolved native extern namespace {namespace!r}: no matching package in dew.lock")
    return {package_artifact(packages, name, args.platform): symbols for name, symbols in providers.items()}


def defined_symbols(path, nm):
    command = (nm, "--defined-only", "--extern-only", "--just-symbol-name", path)
    result = subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8")
    return set(result.stdout.splitlines())


def verify_providers(providers, others, args):
    if not providers:
        return
    prefix = "_" if args.platform.startswith("macos-") else ""
    required = {path: {prefix + name for name in symbols} for path, symbols in providers.items()}
    requested = set().union(*required.values())
    for path, symbols in required.items():
        present = defined_symbols(path, args.nm)
        if missing := symbols - present:
            raise ValueError(f"{path} does not define required symbols: {', '.join(sorted(missing))}")
        if ambiguous := (present & requested) - symbols:
            raise ValueError(f"{path} also defines symbols owned by another package: {', '.join(sorted(ambiguous))}")
    for path in others:
        if ambiguous := defined_symbols(path, args.nm) & requested:
            raise ValueError(f"{path} also defines locked package symbols: {', '.join(sorted(ambiguous))}")


def link_dew_serial(args, work, arch, artifact, providers, foreign_objects):
    compiler = (args.clang, f"--target={arch}-linux-gnu")
    if arch == "riscv64":
        compiler += ("-march=rv64imafd", "-mabi=lp64d")
    objects = [compile_checked(args, work, arch, "linux")]
    sources = [f"runtime/linux/{arch}.S", "runtime/linux/entries.S", "runtime/bridge.S",
               "runtime/checked/native_entry.S", "runtime/foundation/linux_syscalls.S",
               linux_storage(work)]
    if args.fixture_host:
        sources.extend(CALLBACK_HOST)
    for source in sources:
        obj = work / f"{Path(source).stem}.o"
        subprocess.run((*compiler, *C_FLAGS, "-c", source, "-o", obj), cwd=ROOT, check=True)
        objects.append(obj)
    verify_providers(providers, (*objects, artifact, *foreign_objects), args)
    subprocess.run((args.lld, "-flavor", "gnu", "-static", "--build-id=none", *objects,
                    artifact, *providers, *foreign_objects, "-o", args.output.resolve()), cwd=ROOT, check=True)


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
    parts = object_sections(artifact.read_bytes(), machine)
    providers = named_providers(parts, args)
    task_symbols = {"dd_task_spawn", "dd_task_join"}
    required_tasks = undefined_symbols(parts) & task_symbols
    if required_tasks and required_tasks != task_symbols:
        raise ValueError("native object must use task spawn and join together")
    # Desktop platform adapters expose an OS thread entry that refers to the
    # worker shim unconditionally. Linux can omit the pool when generated code
    # has no spawn/join relocations.
    uses_tasks = bool(required_tasks) or host != "linux"
    foreign_objects = [path for path in foreign_objects if path not in providers]
    protect_output(output, (artifact, args.lockfile, args.runtime_bootstrap, args.runtime_dew,
                            *args.link_object, *providers))
    args.output.unlink(missing_ok=True)
    if uses_dew_runtime(args):
        if host != "linux" or required_tasks or args.compiler_host:
            raise ValueError("the Dew serial runtime currently requires a task-free Linux application")
        link_dew_serial(args, work, arch, artifact, providers, foreign_objects)
        return
    compiler_objects = []
    omit_frame_pointer = args.compiler_host and args.platform == "linux-x86_64"
    section_gc = args.compiler_host and host == "linux"
    if args.compiler_host:
        if args.platform in ("linux-riscv64", "windows-aarch64"):
            raise ValueError("the compiler driver does not support this platform")
        sources = ("runtime/compiler_host.zig", f"runtime/{host}/compiler_io")
        for source in (sources[0], sources[1] + (".S" if host == "linux" else ".zig")):
            obj = work / (Path(source).stem + ".o")
            if source.endswith(".zig"):
                frame_flags = ("-fomit-frame-pointer",) if omit_frame_pointer else ()
                section_flags = ("-ffunction-sections", "-fdata-sections") if section_gc else ()
                run(zig, "build-obj", source, "-O", "ReleaseFast", "-target", triple, "-fno-stack-check",
                    "-fno-stack-protector", *frame_flags, *section_flags, f"-femit-bin={obj}")
            else:
                run(*cc, "-c", source, "-o", obj)
            compiler_objects.append(obj)
    if host == "linux":
        objects = []
        for obj, command in runtime_commands(zig, cc, arch, work, omit_frame_pointer=omit_frame_pointer,
                                             section_gc=section_gc, tasks=uses_tasks):
            run(*command)
            objects.append(obj)
        extra = CALLBACK_HOST if args.fixture_host else ()
        verify_providers(providers, (*objects, *compiler_objects, artifact, *foreign_objects), args)
        gc_flags = ("-Wl,--gc-sections",) if section_gc else ()
        run(*cc, *C_FLAGS, *LINK_FLAGS, *gc_flags, *objects, *compiler_objects, *extra, artifact, *providers,
            *foreign_objects, "-o", output)
        return

    assembly = work / "program.S"
    assembly.write_text("\n".join(translated_assembly(artifact.read_bytes(), machine, host, args.fixture_host,
                                                      args.compiler_host)) + "\n")
    objects = []
    checked = "runtime/checked.zig" if uses_tasks else "runtime/checked_serial.zig"
    for source in (checked, f"runtime/{host}/platform.zig"):
        obj = work / (Path(source).stem + ".o")
        run(zig, "build-obj", source, "-O", "ReleaseFast", "-target", triple, "-fno-stack-check",
            "-fno-stack-protector", f"-femit-bin={obj}")
        objects.append(obj)
    extra = (CALLBACK_HOST[0],) if args.fixture_host else ()
    link = ("-lSystem",) if host == "macos" else ("-lkernel32", "-Wl,-e,mainCRTStartup")
    verify_providers(providers, (*objects, *compiler_objects, artifact, *foreign_objects), args)
    run(*cc, *C_FLAGS, "-nostdlib", *objects, *compiler_objects, assembly, "runtime/bridge.S", *extra, *providers, *foreign_objects, *link, "-o", output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=FORMATS)
    parser.add_argument("object", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--link-object", type=Path, action="append", default=[], metavar="FILE",
                        help="link a target-native object or static archive")
    parser.add_argument("--lockfile", type=Path, help="resolve named externs from this dew.lock")
    parser.add_argument("--nm", default="llvm-nm", help="inspect native package provider symbols")
    parser.add_argument("--zig", default="zig")
    add_runtime_selection(parser)
    parser.add_argument("--clang", default="clang", help="assemble Dew runtime adapters")
    parser.add_argument("--lld", default="lld", help="link the freestanding Dew runtime")
    parser.add_argument("--compiler-host", action="store_true", help="link the compiler I/O driver")
    parser.add_argument("--fixture-host", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-") as temporary:
        try:
            protect_output(args.output, (args.object, args.lockfile, *args.link_object))
            native_link(args, Path(temporary))
        except OutputAliasesInput as error:
            parser.exit(1, f"{error}\n")
        except (OSError, ValueError, KeyError, struct.error, subprocess.CalledProcessError) as error:
            try:
                args.output.unlink(missing_ok=True)
            except OSError:
                pass
            parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
