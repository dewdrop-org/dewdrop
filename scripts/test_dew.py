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

from cli_common import (
    add_compiler_options,
    add_native_link_options,
    add_target_options,
    build_compiler_flags,
    discover_project_sources,
    expand_sources,
    has_native_link_flags,
    native_link_cli_args,
    parse_defines,
    parse_module_specs,
    resolve_stdlib_sources,
)
from link_native import FORMATS, global_functions, object_sections
from link_wasm import exports, sections
from package_link import compiler_source_args
from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]


def default_compiler():
    suffix = ".exe" if os.name == "nt" else ""
    packaged = ROOT / f"dewdrop{suffix}"
    return packaged if packaged.is_file() else ROOT / "build" / f"dewdrop-dew{suffix}"


def project_sources(directory):
    return discover_project_sources(directory, include_tests=True)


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
    defines, wasi2 = parse_defines(
        args.defines,
        target=getattr(args, "target", None),
        os_name=getattr(args, "os_name", None),
        runner=getattr(args, "runner", None),
    )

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

    compiler = (args.compiler or default_compiler()).resolve(strict=True)
    if platform is None and has_native_link_flags(args):
        raise ValueError("native linking flags require -Druntime=native")
    raw_sources = expand_sources(args.sources) if args.sources else []
    discovered = not raw_sources
    project, sources = (Path.cwd(), raw_sources) if raw_sources else project_sources(Path.cwd())
    sources = resolve_stdlib_sources(
        project,
        sources,
        auto_stdlib=not getattr(args, "no_auto_stdlib", False),
        discovered=discovered,
    )
    env = tool_environment()
    options = build_compiler_flags(args, defines)
    module_sources = parse_module_specs(getattr(args, "module_sources", ()))
    with tempfile.TemporaryDirectory(prefix="dewdrop-tests-") as directory:
        work = Path(directory)
        artifact = work / "tests"
        source_args = compiler_source_args(project, sources, module_sources)
        with artifact.open("wb") as output:
            subprocess.run((compiler, "--test", *options, *source_args), cwd=project, stdout=output, check=True)
        cases = test_cases(artifact.read_bytes(), platform)
        if getattr(args, "filter", None):
            needle = args.filter.lower()
            cases = [c for c in cases if needle in c[2].lower()]
        if getattr(args, "list", False):
            if getattr(args, "json", False):
                print(json.dumps({"tests": [c[2] for c in cases]}, indent=2))
            else:
                for _, _, description in cases:
                    print(description)
            return 0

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
        if platform is None:
            if getattr(args, "lockfile", None):
                linker.extend(("--lockfile", str(args.lockfile.resolve())))
        else:
            linker.extend(native_link_cli_args(args, resolve_paths=True))

        failed = 0
        json_results = []
        emit_json = getattr(args, "json", False)
        for _, symbol, description in cases:
            subprocess.run((*linker, "--test-entry", symbol), cwd=project, env=env, check=True)
            result = subprocess.run(command, cwd=project, env=env, capture_output=True)
            passed = result.returncode == 0
            if not passed:
                failed += 1
            if emit_json:
                json_results.append({
                    "name": description,
                    "passed": passed,
                    "exit_code": result.returncode,
                    "stdout": result.stdout.decode("utf-8", errors="replace"),
                    "stderr": result.stderr.decode("utf-8", errors="replace"),
                })
            else:
                print(f"test {description!r} ... {'ok' if passed else 'FAILED'}", flush=True)
                if not passed:
                    sys.stdout.buffer.write(result.stdout)
                    sys.stdout.buffer.flush()
                    sys.stderr.buffer.write(result.stderr)
                    sys.stderr.buffer.flush()
                    if not result.stderr:
                        print(f"  test process exited with status {result.returncode}", flush=True)
        if emit_json:
            print(json.dumps({
                "schema": "dew-test-v1",
                "target": platform or ("wasm32-wasip2" if wasi2 else "wasm32-wasi"),
                "runner": runtime,
                "passed": len(cases) - failed,
                "failed": failed,
                "tests": json_results,
            }, indent=2))
        else:
            print(f"{len(cases) - failed} passed, {failed} failed")
        return int(failed != 0)


def main(argv=None, *, prog=None):
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("sources", nargs="*", type=Path,
                        help="source files or @response-files (default: discover project sources)")
    parser.add_argument("-k", "--filter", help="only run tests matching this substring")
    parser.add_argument("--list", action="store_true", help="list discovered tests without running them")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON results")
    add_target_options(parser, with_runner=True)
    add_compiler_options(parser, default_compiler=default_compiler())
    add_native_link_options(parser, include_macos_sdk=False)
    args = parser.parse_intermixed_args(argv)
    try:
        return run_tests(args)
    except subprocess.CalledProcessError as error:
        return error.returncode if error.returncode > 0 else 1
    except (OSError, ValueError, KeyError, struct.error) as error:
        parser.exit(1, f"dew test: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
