"""Translate and link the freestanding Dew checked runtime for desktop hosts."""

import os
import platform
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile

from checked_runtime import ROOT, CHECKED, FOUNDATION, compile_checked, native_storage
from debug_runtime_layout import MUTATION_ENTRIES, assembly_constants, write_mutation_wrappers
from dwarf_elf import DebugElf
from native_link import CALLBACK_HOST, C_FLAGS


def add_desktop_options(parser):
    parser.add_argument("--macos-sdk", type=Path, help="use this macOS SDK for a Dew desktop link")
    parser.add_argument("--dsymutil", default="dsymutil", help="build the macOS debug symbol bundle")
    parser.add_argument("--llvm-dlltool", default="llvm-dlltool", help="build the kernel32 import library")


def command(*args, **kwargs):
    return subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def desktop_objects(args, work, arch, artifact, translate, *, tasks=False):
    host = args.platform.split("-", 1)[0]
    macho = host == "macos"
    machine = 62 if arch == "x86_64" else 183
    triple = f"{arch}-apple-macos12" if macho else f"{arch}-windows-gnu"
    runtime = compile_checked(args, work, arch, host, tasks=tasks)
    inspect = getattr(args, "native_debug_inspect", False)
    runtime_data = runtime.read_bytes()
    if inspect:
        elf = DebugElf(runtime_data)
        elf.wrap_functions((*MUTATION_ENTRIES, "dd_main"))
        runtime_data = elf.extend({})
    program_source = work / "program.S"
    program_source.write_text("\n".join(translate(
        artifact.read_bytes(), machine, host, args.fixture_host, args.compiler_host)) + "\n",
        encoding="utf-8")
    runtime_source = work / "runtime.S"
    runtime_source.write_text("\n".join(translate(
        runtime_data, machine, host, runtime_unit=True)) + "\n", encoding="utf-8")
    storage = native_storage(work, host, compiler_host=args.compiler_host, tasks=tasks, inspect=inspect)
    sources = [program_source, runtime_source, storage,
               CHECKED / "desktop_entry.S", ROOT / "runtime" / "bridge.S"]
    if not macho:
        sources.append(FOUNDATION / "windows_abi.S")
        if getattr(args, "debugger_host", False):
            sources.append(ROOT / "ll-dew-b" / "native" / "windows_debug_abi.S")
    if tasks:
        sources.extend((CHECKED / "desktop_tasks.S", CHECKED / "task_options.S"))
    if args.fixture_host:
        sources.append(ROOT / CALLBACK_HOST[0])
    defines = ["-DDEW_CHECKED_RUNTIME"]
    if getattr(args, "native_debug_info", "none") != "none":
        defines.append("-DDEW_DEBUG_UNWIND")
    if args.compiler_host:
        defines.append("-DDEW_COMPILER_HOST")
    if tasks:
        defines.append("-DDEW_TASKS")
    if inspect:
        write_mutation_wrappers(work, desktop=host)
        defines.extend((f"-I{work}", *assembly_constants()))
        sources.append(CHECKED / "desktop_debug.S")
    objects = []
    for source in sources:
        obj = work / f"{source.stem}.obj"
        flags = C_FLAGS if source.suffix == ".c" else ()
        command(args.clang, f"--target={triple}", *defines, *flags,
                "-c", source, "-o", obj)
        objects.append(obj)
    return objects


def macos_sdk(path):
    if path is not None:
        return path.resolve(strict=True)
    if platform.system() != "Darwin":
        raise ValueError("macOS linking requires --macos-sdk outside a native Darwin host")
    result = command("xcrun", "--sdk", "macosx", "--show-sdk-path", capture_output=True, text=True)
    return Path(result.stdout.strip())


def macos_locality_order_file(work, machine, elf_blobs):
    import struct
    from link_native import object_sections, read_string
    grouped = {}
    for blob in elf_blobs:
        if b".text.locality." not in blob:
            continue
        parts = object_sections(blob, machine)
        loc_indices = {
            parts[name][0]: name.removeprefix(".text.locality.")
            for name in parts if name.startswith(".text.locality.")
        }
        if not loc_indices:
            continue
        _, names = parts[".strtab"]
        _, raw_symbols = parts[".symtab"]
        for name_offset, info, _, section, _, _ in struct.iter_unpack("<IBBHQQ", raw_symbols):
            if section in loc_indices and (info & 15) == 2 and (info >> 4) == 1:
                grouped.setdefault(loc_indices[section], []).append("_" + read_string(names, name_offset))
    if not grouped:
        return None
    order_path = work / "locality.order"
    lines = []
    for group in sorted(grouped):
        lines.extend(grouped[group])
    order_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return order_path


def link_macos_objects(args, arch, sdk, inputs, output, *, order_file=None):
    order_flags = ("-Wl,-order_file", f"-Wl,{order_file}") if (order_file and platform.system() == "Darwin") else (
        ("-order_file", order_file) if order_file else ()
    )
    if platform.system() == "Darwin":
        command(args.clang, f"--target={arch}-apple-macos12", "-isysroot", sdk, "-nostdlib",
                *order_flags, *inputs, "-lSystem", "-o", output)
    else:
        command(args.lld, "-flavor", "darwin", "-arch", "arm64" if arch == "aarch64" else arch,
                "-platform_version", "macos", "12.0", "12.0", "-syslibroot", sdk,
                *order_flags, *inputs, "-lSystem", "-o", output)


def sign_macos_debug_target(program, work, codesign="codesign"):
    entitlements = work / "debug.entitlements"
    entitlements.write_bytes(plistlib.dumps({"com.apple.security.get-task-allow": True}))
    command(codesign, "--force", "--sign", "-", "--entitlements", entitlements, program)
    command(codesign, "--verify", "--strict", program)


def desktop_symbols(output, host):
    return output.with_name(output.name + ".dSYM") if host == "macos" else output.with_suffix(".pdb")


def publish_file_atomic(source, target):
    fd, tmp_name = tempfile.mkstemp(prefix=".dewdrop-desktop-", dir=target.parent)
    os.close(fd)
    pending = Path(tmp_name)
    try:
        shutil.copy2(source, pending)
        os.replace(pending, target)
    finally:
        pending.unlink(missing_ok=True)


def link_checked_desktop(args, work, arch, artifact, providers, foreign_objects, *,
                         translate, verify_providers, tasks=False):
    host = args.platform.split("-", 1)[0]
    sdk = macos_sdk(args.macos_sdk) if host == "macos" else None
    objects = desktop_objects(args, work, arch, artifact, translate, tasks=tasks)
    verify_providers(providers, (*objects, *foreign_objects), args)
    inputs = (*objects, *providers, *foreign_objects)
    output = args.output.resolve()
    if host == "macos":
        staged = work / "linked" / output.name
        staged.parent.mkdir(parents=True, exist_ok=True)
        machine = 62 if arch == "x86_64" else 183
        order_file = macos_locality_order_file(work, machine, (artifact.read_bytes(),))
        link_macos_objects(args, arch, sdk, inputs, staged, order_file=order_file)
        if getattr(args, "native_debug_info", "none") != "none":
            if platform.system() == "Darwin":
                sign_macos_debug_target(staged, work)
            staged_dsym = desktop_symbols(staged, host)
            command(args.dsymutil, staged, "-o", staged_dsym)
            final_dsym = desktop_symbols(output, host)
            if final_dsym.exists():
                shutil.rmtree(final_dsym)
            shutil.copytree(staged_dsym, final_dsym)
        publish_file_atomic(staged, output)
        return

    library = work / "kernel32.lib"
    def_file = (ROOT / "ll-dew-b" / "native" / "kernel32_debug.def"
                if getattr(args, "debugger_host", False) else FOUNDATION / "kernel32.def")
    command(args.llvm_dlltool, "-m", "arm64" if arch == "aarch64" else "i386:x86-64",
            "-d", def_file, "-l", library)
    if getattr(args, "native_debug_info", "none") != "none":
        staged = Path("linked") / output.name
        symbols = desktop_symbols(staged, host)
        (work / staged.parent).mkdir()
        debug = ("/debug:full", "/Brepro", f"/pdb:{symbols}", "/pdbaltpath:%_PDB%",
                 "/pdbsourcepath:/dew-build")
        staged_inputs = tuple(path.relative_to(work) if path.is_relative_to(work) else path for path in inputs)
        subprocess.run((args.lld, "-flavor", "link", "/entry:mainCRTStartup", "/subsystem:console",
                        "/nodefaultlib", f"/out:{staged}", *debug, *staged_inputs, library.name), cwd=work, check=True)
        publish_file_atomic(work / symbols, desktop_symbols(output, host))
        publish_file_atomic(work / staged, output)
        return
    staged = work / output.name
    command(args.lld, "-flavor", "link", "/entry:mainCRTStartup", "/subsystem:console",
            "/nodefaultlib", f"/out:{staged}", *inputs, library)
    publish_file_atomic(staged, output)
