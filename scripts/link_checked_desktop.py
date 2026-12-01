"""Translate and link the freestanding Dew checked runtime for desktop hosts."""

import platform
from pathlib import Path
import subprocess

from checked_runtime import ROOT, CHECKED, FOUNDATION, compile_checked, native_storage
from native_link import CALLBACK_HOST, C_FLAGS


def add_desktop_options(parser):
    parser.add_argument("--macos-sdk", type=Path, help="use this macOS SDK for a Dew desktop link")
    parser.add_argument("--llvm-dlltool", default="llvm-dlltool", help="build the kernel32 import library")


def command(*args, **kwargs):
    return subprocess.run(args, cwd=ROOT, check=True, **kwargs)


def desktop_objects(args, work, arch, artifact, translate, *, tasks=False):
    host = args.platform.split("-", 1)[0]
    macho = host == "macos"
    machine = 62 if arch == "x86_64" else 183
    triple = f"{arch}-apple-macos12" if macho else f"{arch}-windows-gnu"
    runtime = compile_checked(args, work, arch, host, tasks=tasks)
    program_source = work / "program.S"
    program_source.write_text("\n".join(translate(
        artifact.read_bytes(), machine, host, args.fixture_host, args.compiler_host)) + "\n",
        encoding="utf-8")
    runtime_source = work / "runtime.S"
    runtime_source.write_text("\n".join(translate(
        runtime.read_bytes(), machine, host, runtime_unit=True)) + "\n", encoding="utf-8")
    storage = native_storage(work, host, compiler_host=args.compiler_host, tasks=tasks)
    sources = [program_source, runtime_source, storage,
               CHECKED / "desktop_entry.S", ROOT / "runtime" / "bridge.S"]
    if not macho:
        sources.append(FOUNDATION / "windows_abi.S")
    if tasks:
        sources.extend((CHECKED / "desktop_tasks.S", CHECKED / "task_options.S"))
    if args.fixture_host:
        sources.append(ROOT / CALLBACK_HOST[0])
    defines = ["-DDEW_CHECKED_RUNTIME"]
    if args.compiler_host:
        defines.append("-DDEW_COMPILER_HOST")
    if tasks:
        defines.append("-DDEW_TASKS")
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


def link_macos_objects(args, arch, sdk, inputs, output):
    if platform.system() == "Darwin":
        command(args.clang, f"--target={arch}-apple-macos12", "-isysroot", sdk, "-nostdlib",
                *inputs, "-lSystem", "-o", output)
    else:
        command(args.lld, "-flavor", "darwin", "-arch", "arm64" if arch == "aarch64" else arch,
                "-platform_version", "macos", "12.0", "12.0", "-syslibroot", sdk,
                *inputs, "-lSystem", "-o", output)


def link_checked_desktop(args, work, arch, artifact, providers, foreign_objects, *,
                         translate, verify_providers, tasks=False):
    host = args.platform.split("-", 1)[0]
    sdk = macos_sdk(args.macos_sdk) if host == "macos" else None
    objects = desktop_objects(args, work, arch, artifact, translate, tasks=tasks)
    verify_providers(providers, (*objects, *foreign_objects), args)
    inputs = (*objects, *providers, *foreign_objects)
    output = args.output.resolve()
    if host == "macos":
        link_macos_objects(args, arch, sdk, inputs, output)
        return

    library = work / "kernel32.lib"
    command(args.llvm_dlltool, "-m", "arm64" if arch == "aarch64" else "i386:x86-64",
            "-d", FOUNDATION / "kernel32.def", "-l", library)
    command(args.lld, "-flavor", "link", "/entry:mainCRTStartup", "/subsystem:console",
            "/nodefaultlib", f"/out:{output}", *inputs, library)
