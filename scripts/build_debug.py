"""Build a Dew debug executable, matching native symbols or a core WASI command."""

import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from uuid import UUID
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from build_self_host import write_debug_source_package
from debug_runtime_layout import MAGIC as RUNTIME_DEBUG_MAGIC
from link_checked_desktop import desktop_symbols
from link_native import FORMATS, ROOT, named_providers, object_sections, protect_output
from native_image import debug_image


def tool(tool, *args):
    return subprocess.run((tool, *args), check=True, capture_output=True, text=True).stdout


def verify_linux(program, machine):
    linked = object_sections(program.read_bytes(), machine, kind=2)
    required = (".debug_info", ".debug_line", ".debug_frame", ".debug_dew_sources", ".note.gnu.build-id")
    if any(name not in linked or not linked[name][1] for name in required):
        raise ValueError("linked ELF is missing native debug sections or its build ID")
    note = linked[".note.gnu.build-id"][1]
    if len(note) != 36 or struct.unpack_from("<III4s", note) != (4, 20, 3, b"GNU\0"):
        raise ValueError("linked ELF has an invalid GNU build ID")
    return note


def split_elf(program, machine, objcopy, note):
    symbols = program.with_name(program.name + ".debug")
    tool(objcopy, "--only-keep-debug", program, symbols)
    tool(objcopy, "--strip-debug", "--keep-section=.debug_dew_types",
         f"--add-gnu-debuglink={symbols}", program)
    executable = object_sections(program.read_bytes(), machine, kind=2)
    companion = object_sections(symbols.read_bytes(), machine, kind=2)
    if (executable[".note.gnu.build-id"][1] != note or companion[".note.gnu.build-id"][1] != note or
            ".debug_info" in executable or not companion.get(".debug_info", (0, b""))[1] or
            ".debug_dew_sources" in executable or not companion.get(".debug_dew_sources", (0, b""))[1]):
        raise ValueError("failed to publish matching split ELF symbols")
    return symbols


def verify_desktop(args, program, platform, machine):
    data = program.read_bytes()
    host, actual, _ = debug_image(data)
    if (host, actual) != (platform, machine):
        raise ValueError("linked debug image does not match the selected platform")
    symbols = desktop_symbols(program, host)
    if host == "macos":
        output = tool(args.dwarfdump, "--uuid", program, symbols)
        ids = re.findall(r"^UUID: ([0-9a-f-]+)", output, flags=re.I | re.M)
        if len(ids) != 2 or ids[0] != ids[1]:
            raise ValueError("dSYM UUID does not match the linked Dew executable")
    else:
        output = tool(args.readobj, "--coff-debug-directory", program)
        summary = tool(args.pdbutil, "dump", "-summary", symbols)
        image_guid = re.search(r"PDBGUID: (\{[^}]+\}|\([^)]+\))", output)
        image_age = re.search(r"PDBAge: (\d+)", output)
        pdb_guid = re.search(r"\bGUID: (\{[^}]+\})", summary)
        pdb_age = re.search(r"\bAge: (\d+)", summary)
        if not all((image_guid, image_age, pdb_guid, pdb_age)):
            raise ValueError("missing PE or PDB build identity")
        # Older llvm-readobj versions print the 16 raw CodeView GUID bytes.
        raw_guid = image_guid[1]
        if raw_guid.startswith("("):
            guid = UUID(bytes_le=bytes.fromhex(raw_guid[1:-1]))
        else:
            guid = UUID(raw_guid)
        if guid != UUID(pdb_guid[1]) or int(image_age[1]) != int(pdb_age[1]):
            raise ValueError("PDB GUID and age do not match the linked Dew executable")
    return symbols


def package(output, program, symbols):
    files = [program]
    files.extend(sorted(path for path in symbols.rglob("*") if path.is_file()) if symbols.is_dir() else (symbols,))
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as bundle:
        for path in files:
            info = ZipInfo(path.relative_to(program.parent).as_posix())
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = path.stat().st_mode << 16
            with path.open("rb") as src, bundle.open(info, "w") as dest:
                shutil.copyfileobj(src, dest)


def compile_object(args, compiler, sources, artifact, flags):
    if args.compiler_kind == "bootstrap":
        source = artifact.with_suffix(".dew")
        mapping = artifact.with_suffix(".sources")
        write_debug_source_package(sources, source, mapping)
        subprocess.run((compiler, *flags, "--debug-source-map", mapping, source, artifact), check=True)
    else:
        with artifact.open("wb") as stream:
            subprocess.run((compiler, *flags, *sources), stdout=stream, check=True)


def build_wasm(args):
    from link_wasm import resolve_providers, protect_output as protect_wasm_output
    from wasm_debug import image_model

    if (args.bundle or args.directory or args.link_object or args.macos_sdk or args.debug_runtime == "inspect" or
            args.opt != "debug"):
        raise ValueError("build a single core WASI command with --link-module for Wasm dependencies")
    compiler = args.compiler.resolve(strict=True)
    sources = [source.resolve(strict=True) for source in args.source]
    output = args.output.resolve()
    protect_wasm_output(output, (compiler, *sources, args.lockfile,
                                 *(module for _, module in args.link_module)))
    output.parent.mkdir(parents=True, exist_ok=True)
    flags = ["-Dtarget=wasm32-wasi", "--opt=debug", f"--debug-info={args.debug_info}",
             *(f"--debug-prefix-map={mapping}" for mapping in args.debug_prefix_map)]
    with tempfile.TemporaryDirectory(prefix=".dewdrop-debug-", dir=output.parent) as directory:
        work = Path(directory)
        artifact = work / "program.object.wasm"
        compile_object(args, compiler, sources, artifact, flags)
        providers, _ = resolve_providers(artifact.read_bytes(), args)
        protect_wasm_output(output, providers.values())
        program = work / "command.wasm"
        runtime = "--runtime-bootstrap" if args.compiler_kind == "bootstrap" else "--runtime-dew"
        command = [sys.executable, ROOT / "scripts" / "link_wasm.py", artifact, program, "--debug-dwarf", runtime, compiler]
        for namespace, module in args.link_module:
            command.extend(("--link-module", namespace, module))
        if args.lockfile:
            command.extend(("--lockfile", args.lockfile))
        subprocess.run(command, check=True)
        image_model(program.read_bytes())
        os.replace(program, output)


def build(args):
    if args.platform == "wasm32-wasi":
        build_wasm(args)
        return
    if args.link_module:
        raise ValueError("--link-module requires --platform wasm32-wasi")
    host, arch = args.platform.split("-", 1)
    if arch == "riscv64" and args.compiler_kind != "bootstrap":
        raise ValueError("RV64 source debugging requires the Goose bootstrap compiler")
    if host != "linux" and not (args.bundle or args.directory):
        raise ValueError("use --bundle or --directory to publish the desktop executable and matching symbols together")
    if args.bundle and args.output.suffix != ".zip":
        raise ValueError("a debug bundle output must end in .zip")
    machine, _ = FORMATS[args.platform]
    compiler = args.compiler.resolve(strict=True)
    sources = [path.resolve(strict=True) for path in args.source]
    extras = [path.resolve(strict=True) for path in args.link_object]
    lockfile = args.lockfile.resolve(strict=True) if args.lockfile else None
    output = args.output.resolve()
    protect_output(output, (compiler, *sources, *extras, lockfile))
    if args.directory and output.exists():
        raise ValueError("a debug output directory must be new")
    output.parent.mkdir(parents=True, exist_ok=True)
    flags = [
        f"-Dtarget={arch}", f"-Dos={host}", f"--opt={args.opt}",
        f"--debug-info={args.debug_info}", f"--debug-runtime={args.debug_runtime}",
        *(f"--debug-prefix-map={mapping}" for mapping in args.debug_prefix_map),
    ]
    with tempfile.TemporaryDirectory(prefix=".dewdrop-debug-", dir=output.parent) as directory:
        work = Path(directory)
        artifact = work / "program.o"
        compile_object(args, compiler, sources, artifact, flags)

        parts = object_sections(artifact.read_bytes(), machine)
        if ".dew.debug" not in parts:
            raise ValueError("compiler emitted an object without a native debug model")
        providers = named_providers(parts, SimpleNamespace(lockfile=lockfile, platform=args.platform))
        protect_output(output, providers)
        payload = work / output.name if args.directory else work
        if args.directory:
            payload.mkdir()
        name = output.stem if args.bundle else output.name
        if host == "windows" and not name.lower().endswith(".exe"):
            name += ".exe"
        program = payload / name
        runtime = "--runtime-bootstrap" if args.compiler_kind == "bootstrap" else "--runtime-dew"
        command = [sys.executable, ROOT / "scripts" / "link_native.py", args.platform, artifact, program, runtime, compiler]
        for item in extras:
            command.extend(("--link-object", item))
        if lockfile:
            command.extend(("--lockfile", lockfile))
        for mapping in args.debug_prefix_map:
            command.extend(("--debug-prefix-map", mapping))
        if args.macos_sdk:
            command.extend(("--macos-sdk", args.macos_sdk))
        subprocess.run(command, check=True)
        if args.debug_runtime == "inspect" and RUNTIME_DEBUG_MAGIC not in program.read_bytes():
            raise ValueError("linked executable is missing its Dew runtime inspection descriptor")
        if host == "linux":
            note = verify_linux(program, machine)
            if not (args.bundle or args.directory):
                os.replace(program, output)
                return
            symbols = split_elf(program, machine, args.objcopy, note)
        else:
            symbols = verify_desktop(args, program, host, machine)
        if args.directory:
            os.rename(payload, output)
            return
        archive = work / "package.zip"
        package(archive, program, symbols)
        os.replace(archive, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--compiler-kind", choices=("dew", "bootstrap"), default="dew",
                        help="compiler driver to invoke (default: dew)")
    parser.add_argument("--platform", choices=(*FORMATS, "wasm32-wasi"), required=True)
    parser.add_argument("--source", action="append", required=True, type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--debug-info", choices=("line", "full"), default="full")
    parser.add_argument("--opt", choices=("debug", "release"), default="debug")
    parser.add_argument("--debug-runtime", choices=("off", "inspect"), default="off")
    parser.add_argument("--debug-prefix-map", action="append", default=[], metavar="OLD=NEW")
    parser.add_argument("--link-object", action="append", type=Path, default=[])
    parser.add_argument("--link-module", action="append", nargs=2, metavar=("NAMESPACE", "WASM"), default=[])
    parser.add_argument("--lockfile", type=Path)
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument("--bundle", action="store_true", help="publish an executable and its matching symbols in one ZIP")
    delivery.add_argument("--directory", action="store_true",
                          help="publish an executable and its symbols to a new directory")
    parser.add_argument("--macos-sdk", type=Path)
    parser.add_argument("--objcopy", default="llvm-objcopy")
    parser.add_argument("--readobj", default="llvm-readobj")
    parser.add_argument("--pdbutil", default="llvm-pdbutil")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    args = parser.parse_args()
    try:
        build(args)
    except (OSError, ValueError, subprocess.CalledProcessError, struct.error) as error:
        details = (error.stderr or error.stdout or "").strip() if isinstance(error, subprocess.CalledProcessError) else ""
        parser.exit(1, f"{error}\n" + (f"{details}\n" if details else ""))


if __name__ == "__main__":
    main()
