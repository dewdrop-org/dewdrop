"""Compile and run top-level Dew tests."""

import argparse
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

from link_native import FORMATS, global_functions, object_sections
from link_wasm import exports, sections
from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]


def test_cases(data, platform):
    if platform is None:
        export_section = next((payload for tag, payload in sections(data) if tag == 7), b"\0")
        names = (name for name, kind, _ in exports(export_section) if kind == 0)
    else:
        names = global_functions(object_sections(data, FORMATS[platform][0]))
    cases = []
    for name in names:
        match = re.fullmatch(r"(?:dw_)?\.test\.([0-9a-f]{8})\.((?:[0-9a-f]{2})*)", name)
        if match:
            offset, label = match.groups()
            description = bytes.fromhex(label).decode("utf-8", errors="backslashreplace")
            cases.append((offset, name, description))
    return sorted(cases)


def run_tests(args):
    defines = {}
    for define in args.defines:
        name, separator, value = define.partition("=")
        if not separator:
            raise ValueError(f"expected -Dname=value, got -D{define}")
        if name in defines:
            raise ValueError(f"duplicate feature: {name}")
        defines[name] = value

    arch = native_host_arch()
    requested_target = defines.get("target", "").removesuffix("-fp16")
    default_runtime = "native" if requested_target and requested_target == arch else "wasmtime"
    runtime = defines.setdefault("runtime", default_runtime)
    if runtime == "wasmtime":
        platform = None
        target = defines.setdefault("target", "wasm32-wasi")
        if target.removesuffix("-fp16") != "wasm32-wasi":
            raise ValueError("-Druntime=wasmtime requires a wasm32-wasi target")
    elif runtime == "native":
        platform = f"{native_host_os()}-{arch}"
        target = defines.setdefault("target", arch)
        if platform not in FORMATS or target.removesuffix("-fp16") != arch:
            raise ValueError("-Druntime=native requires a supported native target for this host")
    else:
        raise ValueError(f"unknown test runtime {runtime!r}, expected wasmtime or native")

    compiler = args.compiler.resolve(strict=True)
    options = [f"-D{name}={value}" for name, value in defines.items()]
    with tempfile.TemporaryDirectory(prefix="dewdrop-tests-") as directory:
        work = Path(directory)
        artifact = work / "tests"
        with artifact.open("wb") as output:
            subprocess.run((compiler, "--test", *options, *args.sources), stdout=output, check=True)
        cases = test_cases(artifact.read_bytes(), platform)
        linker = [sys.executable]
        if platform is None:
            linker.append(ROOT / "scripts" / "link_wasm.py")
            executable = work / "test.wasm"
            command = ("wasmtime", "run", "-W", "multi-memory=y", "--dir=.", executable)
        else:
            linker.extend((ROOT / "scripts" / "link_native.py", platform))
            executable = work / ("test.exe" if platform.startswith("windows-") else "test")
            command = (executable,)
        linker.extend((artifact, executable, "--runtime-dew", compiler))
        if args.lockfile:
            linker.extend(("--lockfile", args.lockfile))

        failed = 0
        for _, symbol, description in cases:
            subprocess.run((*linker, "--test-entry", symbol), check=True)
            result = subprocess.run(command, capture_output=True)
            print(f"test {description!r} ... {'FAILED' if result.returncode else 'ok'}", flush=True)
            if result.returncode:
                failed += 1
                sys.stdout.buffer.write(result.stdout)
                sys.stdout.buffer.flush()
                sys.stderr.buffer.write(result.stderr)
                sys.stderr.buffer.flush()
                if not result.stderr:
                    print(f"  test process exited with status {result.returncode}", flush=True)
        print(f"{len(cases) - failed} passed, {failed} failed")
        return int(failed != 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("-D", dest="defines", action="append", default=[], metavar="NAME=VALUE",
                        help="set a feature, target, or test runtime (wasmtime by default, or native)")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--lockfile", type=Path)
    args = parser.parse_intermixed_args()
    try:
        return run_tests(args)
    except subprocess.CalledProcessError as error:
        return error.returncode if error.returncode > 0 else 1
    except (OSError, ValueError, KeyError, struct.error) as error:
        parser.exit(1, f"dewdrop test: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
