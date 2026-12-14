"""Build and run the checked Dew runtime on desktop platforms."""

if not __debug__:
    raise SystemExit("check_desktop_runtime.py requires assertions; do not run Python with -O")

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from checked_runtime import add_runtime_selection
from native_link import (
    add_desktop_options,
    dewlink_command,
    link_macos_objects,
    macos_sdk,
)
from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("macos-x86_64", "macos-aarch64", "windows-x86_64", "windows-aarch64")
SOURCES = ("self-host-native.dew", "growable-arrays.dew")
STDLIB_SMOKE_NAME = "desktop-stdlib-smoke"
STDLIB_NONET_NAME = "desktop-nonet-probe"
STDLIB_SMOKE_SOURCES = (
    "stdlib/types.dew",
    "stdlib/bytes.dew",
    "stdlib/numbers.dew",
    "stdlib/io.dew",
    "stdlib/files.dew",
    "stdlib/fs.dew",
    "stdlib/time.dew",
    "stdlib/args.dew",
    "stdlib/env.dew",
    "stdlib/path.dew",
    "stdlib/process.dew",
    "stdlib/net.dew",
    "stdlib/sockets.dew",
    "fixtures/checked/desktop-stdlib-smoke.dew",
)
STDLIB_NONET_SOURCES = (
    "stdlib/types.dew",
    "stdlib/bytes.dew",
    "stdlib/io.dew",
    "stdlib/files.dew",
    "stdlib/args.dew",
    "stdlib/env.dew",
    "stdlib/tls.dew",
)


def run(*args, status=0, env=None):
    process = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=90, env=env)
    if process.returncode != status:
        raise AssertionError(f"{args!r} exited {process.returncode}, expected {status}\n"
                             + process.stderr.decode(errors="replace"))
    return process.stdout, process.stderr


def executable(directory, platform, source):
    suffix = ".exe" if platform.startswith("windows-") else ""
    return directory / platform / Path(source).stem / f"app{suffix}"


def archive(args, directory, platform):
    host, arch = platform.split("-")
    args.platform = platform
    needs_sdk = host == "macos" and native_host_os() != "macos" and args.macos_sdk is None
    nonet_probe = directory / platform / STDLIB_NONET_NAME / "probe.dew"
    nonet_probe.parent.mkdir(parents=True, exist_ok=True)
    nonet_probe.write_text(
        'pub fn main() -> U32 {\n'
        '    if tls_supported() { return 1u32; }\n'
        '    let _ = write_ln("nonet-ok");\n'
        '    if args_count() == 0u32 { return 2u32; }\n'
        '    0u32\n'
        '}\n',
        encoding="ascii",
    )
    jobs = [(Path(source).stem, (ROOT / "fixtures" / source,)) for source in SOURCES]
    jobs.append((STDLIB_SMOKE_NAME, tuple(ROOT / path for path in STDLIB_SMOKE_SOURCES)))
    jobs.append((STDLIB_NONET_NAME, (*(ROOT / path for path in STDLIB_NONET_SOURCES), nonet_probe)))
    for stem, source_paths in jobs:
        output = executable(directory, platform, stem)
        output.parent.mkdir(parents=True, exist_ok=True)
        obj = output.with_suffix(".o")
        with obj.open("wb") as stream:
            subprocess.run((args.compiler, f"--target={arch}", f"--os={host}", *source_paths),
                           cwd=ROOT, stdout=stream, check=True, timeout=90)
        extra = [
            "--compiler", args.runtime_dew or args.compiler,
            "--clang", args.clang,
            "--lld", args.lld,
            "--llvm-dlltool", args.llvm_dlltool,
            *(("--no-vectors",) if getattr(args, "no_vectors", False) else ()),
        ]
        if args.macos_sdk is not None and host == "macos":
            extra.extend(("--macos-sdk", args.macos_sdk))
        if needs_sdk:
            bundle = output.parent / "objs"
            run(*dewlink_command(platform, obj, bundle, "--emit-macos-objects", *extra))
            objects = sorted(bundle.glob("*.obj"))
            for item in objects:
                dest = output.parent / item.name
                item.replace(dest)
                headers, _ = run(args.readobj, "--file-header", dest)
                assert b"Mach-O" in headers, headers
            bundle.rmdir()
        else:
            run(*dewlink_command(platform, obj, output, *extra))
    if needs_sdk:
        print(f"{platform}: compiled and translated to Mach-O, SDK link unavailable")


def verify(args, directory, platform):
    host, arch = platform.split("-")
    hard_slice = executable(directory, platform, SOURCES[0])
    arrays = executable(directory, platform, SOURCES[1])
    stdlib_smoke = executable(directory, platform, STDLIB_SMOKE_NAME)
    nonet_probe = executable(directory, platform, STDLIB_NONET_NAME)
    if host == "macos":
        if native_host_os() != "macos" and args.macos_sdk is None:
            return
        sdk = macos_sdk(args.macos_sdk)
        run(args.clang, f"--target={arch}-apple-macos12", "-isysroot", sdk, "-fsyntax-only",
            ROOT / "fixtures" / "foundation" / "macos_layout_probe.c")
        for output in (hard_slice, arrays, stdlib_smoke, nonet_probe):
            if output.is_file():
                continue
            objects = sorted(output.parent.glob("*.obj"))
            if not objects:
                raise ValueError(f"no translated macOS objects in {output.parent}")
            link_macos_objects(args, arch, sdk, objects, output)
        tool = ("xcrun", "otool", "-L") if native_host_os() == "macos" else (
            args.objdump, "--macho", "--dylibs-used",
        )
        for binary in (hard_slice, stdlib_smoke, nonet_probe):
            imports, _ = run(*tool, binary)
            assert re.findall(rb"^\s+(/[^ ]+)", imports, re.M) == [b"/usr/lib/libSystem.B.dylib"]
    elif not args.skip_windows_import_audit:
        imports, _ = run(args.readobj, "--coff-imports", hard_slice)
        assert [name.lower() for name in re.findall(rb"Name: (\S+\.dll)", imports, re.I)] == [b"kernel32.dll"]
        for name in (b"VirtualAlloc", b"VirtualProtect", b"WriteFile", b"ExitProcess", b"CreateThread"):
            assert name in imports
        nonet_imports, _ = run(args.readobj, "--coff-imports", nonet_probe)
        assert [name.lower() for name in re.findall(rb"Name: (\S+\.dll)", nonet_imports, re.I)] == [b"kernel32.dll"]
        net_imports, _ = run(args.readobj, "--coff-imports", stdlib_smoke)
        dlls = sorted({name.lower() for name in re.findall(rb"Name: (\S+\.dll)", net_imports, re.I)})
        assert dlls == [b"kernel32.dll", b"ws2_32.dll"], dlls
        for name in (b"CreateProcessW", b"FindFirstFileW", b"WSAStartup", b"socket", b"getaddrinfo"):
            assert name in net_imports, name
    if host != "windows" or not args.skip_windows_import_audit:
        print(f"{platform}: linked and system imports verified")

    if arch == native_host_arch() and host == native_host_os():
        launcher = ()
    elif host == "windows" and arch == "x86_64" and args.wine:
        launcher = (args.wine,)
    else:
        print(f"{platform}: native execution unavailable")
        return

    output, errors = run(*launcher, hard_slice)
    if output or b"trap:" in errors:
        raise AssertionError(f"{platform} native probe produced {output.hex()} and {errors!r}")
    for mode, expected_trap in (("trap", b"trap: division by zero"),
                                ("callback-trap", b"trap: signed division overflow")):
        output, errors = run(*launcher, hard_slice, mode, status=70)
        if output or expected_trap not in errors.splitlines():
            raise AssertionError(f"{platform} {mode} produced {output!r} and {errors!r}")
    output, errors = run(*launcher, arrays, status=42)
    if output or b"trap:" in errors:
        raise AssertionError(f"{platform} arrays produced {output!r} and {errors!r}")
    output, errors = run(*launcher, nonet_probe)
    if output != b"nonet-ok\n" or errors:
        raise AssertionError(f"{platform} nonet probe produced {output!r} and {errors!r}")
    with tempfile.TemporaryDirectory(prefix="dewdrop-stdlib-smoke-") as work_dir:
        smoke_env = dict(os.environ)
        smoke_env["DEW_DESKTOP_TEST_VAR"] = "dew-parity-ok"
        output, errors = run(*launcher, stdlib_smoke.resolve(), work_dir, "hello-arg", env=smoke_env)
        if b"desktop-stdlib: start\n" not in output or b"desktop-stdlib: ok\n" not in output or errors:
            raise AssertionError(f"{platform} stdlib smoke produced {output!r} and {errors!r}")
    print(f"{platform}: native probe, trap modes, arrays, and stdlib smoke passed" + (" under Wine" if launcher else " natively"))


def check(args, directory):
    for platform in args.target or PLATFORMS:
        if args.verify_artifacts is None:
            archive(args, directory, platform)
        verify(args, directory, platform)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--readobj", default="llvm-readobj")
    parser.add_argument("--wine")
    parser.add_argument("--target", action="append", choices=PLATFORMS)
    directories = parser.add_mutually_exclusive_group()
    directories.add_argument("--output", type=Path, help="keep the test artifacts for native verification")
    directories.add_argument("--verify-artifacts", type=Path, help="verify a directory created with --output")
    parser.add_argument("--skip-windows-import-audit", action="store_true",
                        help="execute Windows artifacts whose producer audited their PE imports")
    add_runtime_selection(parser)
    add_desktop_options(parser)
    args = parser.parse_args()
    if args.skip_windows_import_audit and args.verify_artifacts is None:
        parser.error("--skip-windows-import-audit requires --verify-artifacts")
    args.compiler = args.compiler.resolve()
    args.compiler_host = False
    if args.runtime_dew is None:
        args.runtime_dew = args.compiler
    if args.verify_artifacts is not None:
        check(args, args.verify_artifacts.resolve(strict=True))
    elif args.output is not None:
        args.output.mkdir(parents=True, exist_ok=False)
        check(args, args.output.resolve())
    else:
        with tempfile.TemporaryDirectory(prefix="dewdrop-desktop-") as temporary:
            check(args, Path(temporary))


if __name__ == "__main__":
    main()
