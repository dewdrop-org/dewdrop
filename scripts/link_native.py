"""Link a Dew ELF object against the matching native platform runtime."""

import argparse
from functools import partial
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

from checked_runtime import add_runtime_selection, demand_groups_for_symbols, runtime_compiler
from codeview import CodeView
from dwarf_elf import (DEBUG_INSPECT, DEBUG_OPTIMIZED, DebugElf, DebugRecords, materialize_dwarf, native_debug_flags,
                       object_debug_model, validate_debug_model)
from dwarf_macho import assembly_sections as macho_debug_sections, debug_model as macho_debug_model, unwind_directives
from link_checked_desktop import add_desktop_options, desktop_objects, desktop_symbols, link_checked_desktop
from native_link import CALLBACK_HOST, COMPILER_HOT_PATHS, assemble_linux, compiler_hot_paths, linux_objects
from package_link import package_artifact, package_lock, package_native_metadata
from windows_unwind import unwind_directives as windows_unwind_directives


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


def object_sections(data, machine, *, kind=1):
    if not data.startswith(b"\x7fELF\x02\x01\x01"):
        raise ValueError("expected a Dew ELF64 little-endian object")
    fields = struct.unpack_from("<HHIQQQIHHHHHH", data, 16)
    actual_kind, actual = fields[:2]
    table = fields[5]
    size, count, string_index = fields[10:]
    if actual_kind != kind or actual != machine or size != 64 or count <= string_index:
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


def text_section_names(parts):
    names = []
    if ".text" in parts:
        names.append(".text")
    names.extend(sorted(name for name in parts if name.startswith(".text.locality.")))
    return names


def global_functions(parts):
    text_indices = {parts[name][0] for name in text_section_names(parts)}
    _, names = parts[".strtab"]
    _, raw_symbols = parts[".symtab"]
    return {
        read_string(names, name_offset)
        for name_offset, info, _, section, _, _ in struct.iter_unpack("<IBBHQQ", raw_symbols)
        if info == 18 and section in text_indices
    }


def has_locality_sections(paths):
    marker = b".text.locality."
    for path in paths:
        try:
            data = Path(path).read_bytes()
        except OSError:
            continue
        if marker in data:
            return True
    return False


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


def translated_assembly(data, machine, platform, fixture=False, compiler_host=False, *,
                        runtime_unit=False, test_entry=None):
    parts = object_sections(data, machine)
    code_sections = text_section_names(parts)
    text_index, text = parts[".text"]
    _, names = parts[".strtab"]
    _, raw_symbols = parts[".symtab"]
    symbols = list(struct.iter_unpack("<IBBHQQ", raw_symbols))
    prefix = "_" if platform == "macos" else ""
    static_debug = ".dew.debug" in parts and (native_debug_flags(parts[".dew.debug"][1]) & 3) != 0
    macho_debug = platform == "macos" and static_debug
    windows_debug = platform == "windows" and static_debug
    sec_labels = {sec_name: {} for sec_name in code_sections}
    sec_by_index = {parts[sec_name][0]: sec_name for sec_name in code_sections}
    function_labels = {}
    defined_names = {}
    section_labels = {}
    globals_ = set()
    for symbol_index, (name_offset, info, _, section, value, _) in enumerate(symbols):
        if section not in sec_by_index:
            continue
        sym_type = info & 15
        sec_name = sec_by_index[section]
        if sym_type == 3:  # STT_SECTION
            label = f".Ldew_sec_{section}"
            section_labels[sec_name] = label
            defined_names[symbol_index] = label
            continue
        if sym_type != 2:
            continue
        if info >> 4 == 1:
            name = read_string(names, name_offset)
            label = assembly_symbol(prefix + name)
            globals_.add(name)
            sec_labels[sec_name].setdefault(value, []).append(".globl " + label)
        else:
            label = f"dew_debug_local_{symbol_index}" if macho_debug else f".Ldew_{symbol_index}"
        defined_names[symbol_index] = label
        sec_labels[sec_name].setdefault(value, []).append(label + ":")
        if macho_debug and sec_name == ".text":
            function_labels[value] = label

    for sec_name, label in section_labels.items():
        sec_labels[sec_name].setdefault(0, []).insert(0, label + ":")

    def emit_relocated_section(sec_name, sec_bytes, rela_bytes, labels, directives):
        patches = {}
        for offset, info, addend in struct.iter_unpack("<QQq", rela_bytes):
            symbol_index = info >> 32
            name = defined_names.get(symbol_index)
            if name is None:
                record = symbols[symbol_index]
                name = assembly_symbol(prefix + read_string(names, record[0]))
            kind = info & 0xffffffff
            if machine == 62:
                if kind == 4 and addend == -4 and offset and sec_bytes[offset - 1:offset + 4] == b"\xe8\0\0\0\0":
                    patches[offset - 1] = (f"callq {name}", 5)
                elif (kind == 2 and offset >= 3
                        and sec_bytes[offset - 3] in (0x48, 0x4c)
                        and sec_bytes[offset - 2] == 0x8d
                        and (sec_bytes[offset - 1] & 0xc7) == 0x05
                        and sec_bytes[offset:offset + 4] == b"\0\0\0\0"):
                    reg_idx = ((sec_bytes[offset - 3] & 4) << 1) | ((sec_bytes[offset - 1] >> 3) & 7)
                    reg = ("%rax", "%rcx", "%rdx", "%rbx", "%rsp", "%rbp", "%rsi", "%rdi",
                           "%r8", "%r9", "%r10", "%r11", "%r12", "%r13", "%r14", "%r15")[reg_idx]
                    disp = addend + 4
                    expr = f"{name}+{disp}" if disp > 0 else (f"{name}{disp}" if disp < 0 else name)
                    patches[offset - 3] = (f"leaq {expr}(%rip), {reg}", 7)
                else:
                    raise ValueError("unsupported x86-64 relocation")
            else:
                instruction = sec_bytes[offset:offset + 4]
                expr_sym = f"{name}+{addend}" if addend > 0 else (f"{name}{addend}" if addend < 0 else name)
                if addend == 0 and kind == 283 and instruction == b"\0\0\0\x94":
                    patches[offset] = (f"bl {name}", 4)
                elif kind == 275 and instruction in (b"\0\0\0\x90", b"\x01\0\0\x90"):
                    reg = "x0" if instruction[0] == 0 else "x1"
                    expression = f"{expr_sym}@PAGE" if platform == "macos" else expr_sym
                    patches[offset] = (f"adrp {reg}, {expression}", 4)
                elif kind == 277 and instruction in (b"\0\0\0\x91", b"\x21\0\0\x91"):
                    reg = "x0" if instruction[0] == 0 else "x1"
                    expression = f"{expr_sym}@PAGEOFF" if platform == "macos" else f":lo12:{expr_sym}"
                    patches[offset] = (f"add {reg}, {reg}, {expression}", 4)
                else:
                    raise ValueError("unsupported AArch64 relocation")

        if sec_name == ".text":
            yield ".text"
        elif platform == "windows":
            group = sec_name.removeprefix(".text.locality.")
            yield f'.section .text$locality.{group},"xr"'
        else:
            yield ".text"
        yield ".p2align 4"
        pos = 0
        for point in sorted(labels.keys() | patches.keys() | directives.keys()):
            if not pos <= point <= len(sec_bytes):
                raise ValueError("overlapping native labels or relocations")
            yield from assembly_bytes(sec_bytes[pos:point])
            unwind = directives.get(point, ())
            if unwind and unwind[0] in (".cfi_endproc", ".seh_endproc"):
                yield unwind[0]
                unwind = unwind[1:]
            yield from labels.get(point, ())
            yield from unwind
            if point in patches:
                instruction, width = patches[point]
                yield instruction
                pos = point + width
            else:
                pos = point
        yield from assembly_bytes(sec_bytes[pos:])

    directives = {}
    sections = {}
    codeview = ()
    if macho_debug:
        functions, sections = macho_debug_model(data)
        directives = unwind_directives(functions)
    if windows_debug:
        elf = DebugElf(data)
        records = DebugRecords(parts[".dew.debug"][1])
        sources, functions, text_size = object_debug_model(elf, records)
        if functions or text_size:
            validate_debug_model(sources, functions, text_size)
            writer = CodeView(sources, functions, machine, assembly_bytes)
            codeview = list(writer.assembly(globals_))
            if layout := records.layout_section(functions):
                codeview.extend(('.section .dewdbg,"dr"', *assembly_bytes(layout.data)))
            directives = windows_unwind_directives(functions, text, machine, writer.point)
            for point, entries in writer.points.items():
                sec_labels[".text"].setdefault(point, []).extend(entries)

    for sec_name in code_sections:
        _, sec_bytes = parts[sec_name]
        rela_name = ".rela" + sec_name
        _, rela_bytes = parts.get(rela_name, (0, b""))
        yield from emit_relocated_section(
            sec_name, sec_bytes, rela_bytes, sec_labels[sec_name],
            directives if sec_name == ".text" else {},
        )
    yield from macho_debug_sections(sections, function_labels, assembly_bytes)
    yield from codeview
    if runtime_unit:
        return
    yield '.section __DATA_CONST,__const' if platform == "macos" else '.section .rdata,"dr"'
    yield ".p2align 3"
    for slot, entry in ENTRIES.items():
        yield f".globl {prefix}{slot}"
        if test_entry and slot == "dd_main_entry":
            entry = test_entry
        value = assembly_symbol(prefix + entry) if entry in globals_ else "0"
        yield f"{prefix}{slot}: .quad {value}"
    yield f".globl {prefix}dd_compiler_options"
    yield f"{prefix}dd_compiler_options: .quad {prefix + 'dh_options' if compiler_host else '0'}"
    if test_entry is None and "dw_run" not in globals_ and "dw_main" not in globals_:
        raise ValueError("the object must export run(u32) or main()")
    if fixture and "dw_on_event" not in globals_:
        raise ValueError("the callback fixture must export on_event")


def resolve_named_providers(parts, args):
    explicit = {}
    for namespace, file_path in getattr(args, "link_provider", ()):
        if namespace in explicit:
            raise ValueError(f"duplicate --link-provider for namespace {namespace!r}")
        explicit[namespace] = Path(file_path).resolve(strict=True)
    allowed = set(getattr(args, "allow_extern", ()))
    if overlap := explicit.keys() & allowed:
        name = sorted(overlap)[0]
        raise ValueError(f"namespace {name!r} cannot be given to both --link-provider and --allow-extern")
    if ".dew.extern" not in parts:
        return {}, False, ()
    _, data = parts[".dew.extern"]
    fields = data.decode().split("\0")
    if len(fields) % 2 != 1 or fields[-1] != "" or any(not field for field in fields[:-1]):
        raise ValueError("invalid Dew foreign import section")
    providers = {}
    owners = {}
    for namespace, symbol in zip(fields[0:-1:2], fields[1:-1:2]):
        if namespace == "rt" and (symbol.startswith("ds_") or (getattr(args, "compiler_host", False) and symbol.startswith("dh_"))):
            continue
        if symbol in owners and owners[symbol] != namespace:
            raise ValueError(f"native symbol {symbol!r} is imported from both {owners[symbol]!r} and {namespace!r}")
        owners[symbol] = namespace
        providers.setdefault(namespace, set()).add(symbol)
    if not providers:
        return {}, False, ()
    unresolved = [ns for ns in providers if ns not in explicit and ns not in allowed]
    packages = package_lock(args.lockfile) if unresolved else {}
    for namespace in unresolved:
        if namespace not in packages:
            raise ValueError(f"unresolved native extern namespace {namespace!r}: no matching package in dew.lock")
    resolved = {}
    needs_libc = False
    package_libs = []
    for namespace, symbols in providers.items():
        if namespace in allowed:
            continue
        if namespace in explicit:
            artifact_path = explicit[namespace]
        else:
            artifact_path = package_artifact(packages, namespace, args.platform)
            pkg_libc, pkg_libs = package_native_metadata(packages, namespace, args.platform)
            needs_libc = needs_libc or pkg_libc
            for lib in pkg_libs:
                if lib not in package_libs:
                    package_libs.append(lib)
        resolved.setdefault(artifact_path, set()).update(symbols)
    return resolved, needs_libc, tuple(package_libs)


def named_providers(parts, args):
    return resolve_named_providers(parts, args)[0]


def _normalize_dynamic_symbol(name):
    base, separator, _ = name.partition("@@")
    return base if separator else name


def defined_symbols(path, nm):
    def query(*extra, dynamic=False):
        command = (nm, *extra, "--defined-only", "--extern-only", "--just-symbol-name", path)
        result = subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8")
        raw = (line for line in result.stdout.splitlines() if line and not line.endswith(":"))
        return {_normalize_dynamic_symbol(line) for line in raw} if dynamic else set(raw)

    if path.suffix == ".so" or ".so." in path.name:
        return query("--dynamic", dynamic=True)
    symbols = query()
    if not symbols and path.suffix == ".dylib":
        symbols = query("--dynamic", dynamic=True)
    return symbols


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


def bench_objects(args, work, arch):
    compiler = runtime_compiler(args)
    harness = work / f"bench-harness-{arch}.o"
    source = ROOT / "runtime" / "bench" / "native_harness.dew"
    if args.runtime_dew:
        with harness.open("wb") as out:
            subprocess.run((compiler, f"-Dtarget={arch}", "-Dos=linux", source), cwd=ROOT, stdout=out, check=True)
    else:
        subprocess.run((compiler, f"-Dtarget={arch}", "-Dos=linux", source, harness), cwd=ROOT, check=True)
    parts = (args.bench_config or "25,15,20").split(",")
    if len(parts) != 3:
        raise ValueError("--bench-config expects SAMPLES,SAMPLE_MS,WARMUP_MS")
    samples, sample_ms, warmup_ms = (int(p) for p in parts)
    cfg_src = work / "bench_config.S"
    cfg_src.write_text(
        ".section .rodata\n"
        ".balign 4\n"
        ".globl dw_bench_config\n"
        "dw_bench_config:\n"
        f"    .long {samples}, {sample_ms}, {warmup_ms}\n"
        ".bss\n"
        ".balign 8\n"
        ".globl dw_bench_buffer\n"
        "dw_bench_buffer:\n"
        "    .zero 10240\n"
        ".section .note.GNU-stack,\"\",%progbits\n",
        encoding="utf-8",
    )
    cfg_objs = assemble_linux(args.clang, arch, work, (cfg_src,))
    return (harness, *cfg_objs)


def link_dew_linux(args, work, arch, artifact, providers, foreign_objects, *,
                   tasks, host_tls=False, host_libc=False, link_dirs=(), link_libs=(), link_args=(), demand_groups=None):
    uses_libc = host_libc or host_tls
    objects = linux_objects(args, work, arch, tasks=tasks, host_tls=host_tls, host_libc=uses_libc, demand_groups=demand_groups)
    if args.fixture_host:
        objects.extend(assemble_linux(args.clang, arch, work, CALLBACK_HOST))
    if args.bench_entry:
        objects.extend(bench_objects(args, work, arch))
    verify_providers(providers, (*objects, artifact, *foreign_objects), args)
    build_id = "sha1" if getattr(args, "native_debug_info", "none") != "none" else "none"
    entry = ()
    if args.test_entry:
        entry = (f"--defsym=dw_main={args.test_entry}",)
    elif args.bench_entry:
        entry = (f"--defsym=dw_bench_target={args.bench_entry}",)
    wraps = tuple(f"--wrap={name}" for name in COMPILER_HOT_PATHS) if compiler_hot_paths(args, arch, tasks) else ()
    locality_script = None
    if has_locality_sections((*objects, artifact, *providers, *foreign_objects)):
        locality_script = work / "locality.lds"
        locality_script.write_text(
            "SECTIONS { .text.locality : { *(SORT_BY_NAME(.text.locality.*)) } } INSERT BEFORE .text;\n",
            encoding="utf-8",
        )
    dir_flags = tuple(f"-L{path}" for path in link_dirs)
    lib_flags = tuple(f"-l{lib}" for lib in link_libs)
    foreign_inputs = (*providers, *foreign_objects)
    output = args.output.resolve()
    fd, tmp_name = tempfile.mkstemp(prefix=".dewdrop-native-", dir=output.parent)
    os.close(fd)
    pending = Path(tmp_name)
    try:
        # Freestanding -nostdlib Linux binaries link static ET_EXEC because
        # runtime/linux/entries.S (.rodata .quad slots) and runtime/linux/x86_64.S
        # (.Lmain_tls .quad) emit absolute R_*_64 relocations without a runtime
        # self-relocator, and check_freestanding forbids PT_INTERP/PT_DYNAMIC.
        # Explicitly pass -z noexecstack so foreign objects cannot enable an executable stack.
        if uses_libc:
            wl_entry = tuple(f"-Wl,{flag}" for flag in entry)
            wl_wraps = tuple(f"-Wl,{flag}" for flag in wraps)
            wl_loc = (f"-Wl,-T,{locality_script}",) if locality_script else ()
            arch_flags = ("-march=rv64imafd", "-mabi=lp64d") if arch == "riscv64" else ()
            grouped_foreign = ("-Wl,--start-group", *foreign_inputs, "-Wl,--end-group") if foreign_inputs else ()
            tls_libs = ("-lssl", "-lcrypto") if host_tls else ()
            subprocess.run((args.clang, f"--target={arch}-linux-gnu", *arch_flags, "-no-pie",
                            "-Wl,-z,noexecstack", f"-Wl,--build-id={build_id}", *wl_entry, *wl_wraps, *wl_loc,
                            *objects, artifact, *grouped_foreign, *dir_flags, *lib_flags, *tls_libs,
                            *link_args, "-o", pending), cwd=ROOT, check=True)
        else:
            loc_flags = ("-T", locality_script) if locality_script else ()
            grouped_foreign = ("--start-group", *foreign_inputs, "--end-group") if foreign_inputs else ()
            subprocess.run((args.lld, "-flavor", "gnu", "-static", "-z", "noexecstack",
                            f"--build-id={build_id}", *entry, *wraps, *loc_flags, *objects,
                            artifact, *grouped_foreign, *dir_flags, *lib_flags, *link_args,
                            "-o", pending), cwd=ROOT, check=True)
        os.replace(pending, output)
    finally:
        pending.unlink(missing_ok=True)


def _is_shared_object(path):
    return path.suffix == ".so" or ".so." in path.name


def native_link(args, work):
    machine, _ = FORMATS[args.platform]
    host, arch = args.platform.split("-", 1)
    artifact = args.object.resolve()
    output = args.output.resolve()
    foreign_objects = [path.resolve() for path in args.link_object]
    parts = object_sections(artifact.read_bytes(), machine)
    translate = translated_assembly
    if args.test_entry and args.bench_entry:
        raise ValueError("cannot combine --test-entry and --bench-entry")
    if args.test_entry:
        functions = global_functions(parts)
        if (not re.fullmatch(r"dw_\.test\.[0-9a-f]{8}\.(?:[0-9a-f]{2})*", args.test_entry)
                or args.test_entry not in functions):
            raise ValueError(f"unknown Dew test entry {args.test_entry!r}")
        if functions & {"dw_main", "dw_run"}:
            raise ValueError("Dew test entries require an object built with --test")
        translate = partial(translated_assembly, test_entry=args.test_entry)
    if args.bench_entry:
        if host != "linux":
            raise ValueError("native --bench-entry currently requires a Linux target")
        functions = global_functions(parts)
        if (not re.fullmatch(r"dw_\.bench\.[0-9a-f]{8}\.(?:[0-9a-f]{2})*", args.bench_entry)
                or args.bench_entry not in functions):
            raise ValueError(f"unknown Dew benchmark entry {args.bench_entry!r}")
        if functions & {"dw_main", "dw_run"}:
            raise ValueError("Dew benchmark entries require an object built with --bench")
    providers, package_libc, package_libs = resolve_named_providers(parts, args)
    undef = undefined_symbols(parts)
    task_symbols = {"dd_task_spawn", "dd_task_join"}
    required_tasks = undef & task_symbols
    uses_tls = getattr(args, "host_tls", False) or any(sym.startswith("ds_tls_") for sym in undef)
    has_shared = host == "linux" and any(_is_shared_object(path) for path in (*providers, *foreign_objects))
    uses_libc = getattr(args, "host_libc", False) or package_libc or uses_tls or has_shared
    if host == "windows" and (getattr(args, "host_libc", False) or package_libc):
        raise ValueError("--libc is not supported on Windows /nodefaultlib builds; link CRT libraries explicitly with --link-lib or --link-object")
    link_dirs = tuple(Path(path).resolve() for path in getattr(args, "link_dir", ()))
    link_libs = list(package_libs)
    for lib in getattr(args, "link_lib", ()):
        if lib not in link_libs:
            link_libs.append(lib)
    link_args = tuple(getattr(args, "link_arg", ()))
    if required_tasks and required_tasks != task_symbols:
        raise ValueError("native object must use task spawn and join together")
    if args.compiler_host and args.platform == "windows-aarch64":
        raise ValueError("the compiler driver does not support this platform")
    foreign_objects = [path for path in foreign_objects if path not in providers]
    explicit_provider_paths = tuple(Path(path) for _, path in getattr(args, "link_provider", ()))
    protect_output(output, (artifact, args.lockfile, runtime_compiler(args), *args.link_object,
                            *explicit_provider_paths, *providers))
    args.native_debug_info = "none"
    args.native_debug_inspect = False
    if ".dew.debug" in parts:
        # Runtime frames need source lines and unwind rules in the first
        # profile. Full value locations are for the application.
        args.native_debug_info = "line"
        debug_flags = native_debug_flags(parts[".dew.debug"][1])
        args.native_debug_inspect = bool(debug_flags & DEBUG_INSPECT)
        args.native_debug_optimization = "release" if debug_flags & DEBUG_OPTIMIZED else "debug"
        if host != "linux" and not args.emit_macos_objects:
            protect_output(desktop_symbols(output, host),
                           (output, artifact, args.lockfile, runtime_compiler(args), *args.link_object,
                            *explicit_provider_paths, *providers))
        if host == "linux":
            enriched = work / "application-debug.o"
            enriched.write_bytes(materialize_dwarf(artifact.read_bytes()))
            artifact = enriched
    if args.emit_macos_objects:
        if host != "macos" or providers or foreign_objects:
            raise ValueError("macOS object bundles require a macOS input without separate foreign objects")
        objects = desktop_objects(args, work, arch, artifact, translate, tasks=bool(required_tasks))
        output.mkdir(parents=True, exist_ok=False)
        for obj in objects:
            shutil.copy2(obj, output / obj.name)
        return
    if host == "linux":
        demand_groups = demand_groups_for_symbols(
            undef,
            host_tls=uses_tls,
            debugger_host=getattr(args, "debugger_host", False),
            bench_entry=bool(args.bench_entry),
            all_optional=bool(providers or foreign_objects or args.native_debug_inspect),
        )
        link_dew_linux(args, work, arch, artifact, providers, foreign_objects,
                       tasks=bool(required_tasks), host_tls=uses_tls, host_libc=uses_libc,
                       link_dirs=link_dirs, link_libs=tuple(link_libs), link_args=link_args,
                       demand_groups=demand_groups)
    else:
        link_checked_desktop(args, work, arch, artifact, providers, foreign_objects,
                             translate=translate, verify_providers=verify_providers,
                             tasks=bool(required_tasks), link_dirs=link_dirs,
                             link_libs=tuple(link_libs), link_args=link_args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=FORMATS)
    parser.add_argument("object", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--link-object", type=Path, action="append", default=[], metavar="FILE",
                        help="link a target-native object or static archive")
    parser.add_argument("--link-provider", nargs=2, action="append", default=[], metavar=("NAMESPACE", "FILE"),
                        help="bind a named extern block directly to a native object, archive, or shared library")
    parser.add_argument("--allow-extern", action="append", default=[], metavar="NAMESPACE",
                        help="allow a named extern namespace to resolve from system or linked libraries")
    parser.add_argument("--libc", "--host-libc", dest="host_libc", action="store_true",
                        help="link with the host C runtime/libc (for C, Zig, or Rust std libraries)")
    parser.add_argument("-L", "--link-dir", dest="link_dir", type=Path, action="append", default=[], metavar="DIR",
                        help="add a native library search directory")
    parser.add_argument("-l", "--link-lib", dest="link_lib", action="append", default=[], metavar="LIB",
                        help="link an external or system library (e.g. -lm, -lpthread)")
    parser.add_argument("--link-arg", dest="link_arg", action="append", default=[], metavar="ARG",
                        help="pass an extra raw argument to the native linker")
    parser.add_argument("--lockfile", type=Path, help="resolve named externs from this dew.lock")
    parser.add_argument("--nm", default="llvm-nm", help="inspect native package provider symbols")
    add_runtime_selection(parser)
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"), help="assemble Dew runtime adapters")
    parser.add_argument("--debug-prefix-map", action="append", default=[], metavar="OLD=NEW",
                        help="remap source paths recorded in the native debug runtime")
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"), help="link the freestanding Dew runtime")
    add_desktop_options(parser)
    parser.add_argument("--compiler-host", action="store_true", help="link the compiler I/O driver")
    parser.add_argument("--host-tls", action="store_true", help="link the Linux host OpenSSL TLS provider")
    parser.add_argument("--debugger-host", action="store_true", help="link the dewbug OS debugger host adapter")
    parser.add_argument("--test-entry", help="use the named Dew test symbol as the command entry")
    parser.add_argument("--bench-entry", help="wrap the named Dew benchmark symbol in the freestanding benchmark harness")
    parser.add_argument("--bench-config", help="benchmark harness config SAMPLES,SAMPLE_MS,WARMUP_MS (default: 25,15,20)")
    parser.add_argument("--emit-macos-objects", action="store_true",
                        help="stage Mach-O objects in the output directory for linking with a macOS SDK")
    parser.add_argument("--fixture-host", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-") as temporary:
        try:
            protect_output(args.output, (args.object, args.lockfile, runtime_compiler(args), *args.link_object,
                                         *(Path(path) for _, path in args.link_provider)))
            native_link(args, Path(temporary))
        except OutputAliasesInput as error:
            parser.exit(1, f"{error}\n")
        except (OSError, ValueError, KeyError, struct.error, subprocess.CalledProcessError) as error:
            try:
                if not args.emit_macos_objects:
                    args.output.unlink(missing_ok=True)
            except OSError:
                pass
            parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
