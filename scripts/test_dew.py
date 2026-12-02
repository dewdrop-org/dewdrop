"""Compile and run top-level Dew tests."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from link_native import FORMATS, global_functions, object_sections
from link_wasm import exports, sections
from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]


def default_compiler():
    suffix = ".exe" if os.name == "nt" else ""
    packaged = ROOT / f"dewdrop{suffix}"
    return packaged if packaged.is_file() else ROOT / "build" / f"dewdrop-dew{suffix}"


def project_sources(directory):
    root = next((path for path in (directory, *directory.parents) if (path / "dew.json").is_file()), directory)
    source = root / "src"
    paths = source.rglob("*.dew") if source.is_dir() else root.glob("*.dew")
    files = sorted(path.relative_to(root) for path in (*paths, *(root / "tests").rglob("*.dew")) if path.is_file())
    if not files:
        raise ValueError(f"no Dew sources found in {root}, or supply source paths explicitly")
    return root, files


def tool_environment():
    env = os.environ.copy()
    if (ROOT / ".mise.toml").is_file() and shutil.which("mise"):
        result = subprocess.run(("mise", "env", "--json"), cwd=ROOT, capture_output=True, text=True)
        if result.returncode == 0:
            env["PATH"] = json.loads(result.stdout).get("PATH", env.get("PATH", os.defpath))
    return env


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

    # Accept the short WASI spelling used by the CLI and pass the canonical
    # target to the compiler so target guards see the same value.
    wasi2 = False
    if defines.get("target") == "wasm-wasi":
        defines["target"] = "wasm32-wasi"
    elif defines.get("target") in ("wasm32-wasip2", "wasm-wasip2", "wasi2"):
        defines["target"] = "wasm32-wasi"
        wasi2 = True
    arch = native_host_arch()
    default_target = "wasm32-wasi" if defines.get("runtime") in ("wasmtime", "slipstream") else arch
    target = defines.setdefault("target", default_target).removesuffix("-fp16")
    runtime = defines.setdefault("runtime", "wasmtime" if target == "wasm32-wasi" else "native")
    if runtime in ("wasmtime", "slipstream"):
        platform = None
        if target != "wasm32-wasi":
            raise ValueError(f"-Druntime={runtime} requires a wasm32-wasi target")
    elif runtime == "native":
        platform = f"{native_host_os()}-{arch}"
        if platform not in FORMATS or target != arch:
            raise ValueError("-Druntime=native requires a supported native target for this host")
    else:
        raise ValueError(f"unknown test runtime {runtime!r}, expected wasmtime, slipstream or native")

    compiler = args.compiler.resolve(strict=True)
    lockfile = args.lockfile.resolve() if args.lockfile else None
    project, sources = (Path.cwd(), args.sources) if args.sources else project_sources(Path.cwd())
    env = tool_environment()
    options = [f"-D{name}={value}" for name, value in defines.items()]
    with tempfile.TemporaryDirectory(prefix="dewdrop-tests-") as directory:
        work = Path(directory)
        artifact = work / "tests"
        with artifact.open("wb") as output:
            subprocess.run((compiler, "--test", *options, *sources), cwd=project, stdout=output, check=True)
        cases = test_cases(artifact.read_bytes(), platform)
        linker = [sys.executable]
        if platform is None:
            linker.append(ROOT / "scripts" / "link_wasm.py")
            if wasi2:
                linker.append("--wasi2")
            executable = work / "test.wasm"
            if runtime == "slipstream":
                command = (env.get("DEW_SLIPSTREAM", "slip"), "run", "--dir=.=.", executable)
            elif wasi2:
                command = ("wasmtime", "run", "-W", "multi-memory=y", "--dir=.",
                           "-S", "inherit-network=y", "-S", "allow-ip-name-lookup=y", executable)
            else:
                command = ("wasmtime", "run", "-W", "multi-memory=y", "--dir=.", executable)
        else:
            linker.extend((ROOT / "scripts" / "link_native.py", platform))
            executable = work / ("test.exe" if platform.startswith("windows-") else "test")
            command = (executable,)
        linker.extend((artifact, executable, "--runtime-dew", compiler))
        if lockfile:
            linker.extend(("--lockfile", lockfile))

        failed = 0
        for _, symbol, description in cases:
            subprocess.run((*linker, "--test-entry", symbol), cwd=project, env=env, check=True)
            result = subprocess.run(command, cwd=project, env=env, capture_output=True)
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


def main(argv=None, *, prog=None):
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("sources", nargs="*", type=Path,
                        help="source files (default: discover sources in the current project)")
    parser.add_argument("-D", dest="defines", action="append", default=[], metavar="NAME=VALUE",
                        help="set a feature or target, or choose a runner (native by default, wasmtime for WASI, "
                             "or slipstream)")
    parser.add_argument("--compiler", type=Path, default=default_compiler())
    parser.add_argument("--lockfile", type=Path)
    args = parser.parse_intermixed_args(argv)
    try:
        return run_tests(args)
    except subprocess.CalledProcessError as error:
        return error.returncode if error.returncode > 0 else 1
    except (OSError, ValueError, KeyError, struct.error) as error:
        parser.exit(1, f"dew test: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
