#!/usr/bin/env python3
"""Verify linked Linux x86-64 compiler-host hot paths and scratch storage."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

from native_link import (
    COMPILER_HOT_PATHS,
    FORMATS,
    ROOT,
    assemble_linux,
    global_functions,
    linux_objects,
    object_sections,
    undefined_symbols,
)

FALLBACK_REMAP = {
    "__real_dd_array": "probe_dd_array_fallback",
    "__real_dh_source_brace_special": "probe_brace_fallback",
}
REQUIRED_WRAPPERS = {"__wrap_dd_array", "__wrap_dh_source_brace_special"}
WITNESS_SOURCES = (
    ROOT / "fixtures/runtime-hot-paths.c",
    ROOT / "fixtures/runtime-hot-paths-x86_64.S",
)


def rewrite_hot_object(objcopy, hot, output):
    """Redirect only the cold-tail jumps and fail if any expected symbol drifted."""
    machine = FORMATS["linux-x86_64"][0]
    parts = object_sections(hot.read_bytes(), machine)
    missing_wraps = sorted(REQUIRED_WRAPPERS - global_functions(parts))
    missing_reals = sorted(set(FALLBACK_REMAP) - undefined_symbols(parts))
    if missing_wraps or missing_reals:
        raise AssertionError(
            f"{hot.name} missing expected symbols: wraps={missing_wraps}, reals={missing_reals}"
        )
    subprocess.run(
        [objcopy, *(f"--redefine-sym={src}={dst}" for src, dst in FALLBACK_REMAP.items()), hot, output],
        cwd=ROOT,
        check=True,
        timeout=30,
    )
    after = undefined_symbols(object_sections(output.read_bytes(), machine))
    if (set(FALLBACK_REMAP) & after) or not (set(FALLBACK_REMAP.values()) <= after):
        raise AssertionError(f"{objcopy} did not rewrite expected fallback symbols in {output.name}")


def run_variant(args, work, witness_objs, runner, *, tasks):
    label = "tasks" if tasks else "serial"
    sub = work / label
    sub.mkdir()
    objects = linux_objects(args, sub, "x86_64", tasks=tasks)
    hot = next(obj for obj in objects if obj.name == "x86_64-compiler_hot_paths.o")
    witnessed_hot = sub / "witnessed-hot.o"
    rewrite_hot_object(args.objcopy, hot, witnessed_hot)
    objects[objects.index(hot)] = witnessed_hot
    executable = sub / "runtime-hot-paths"
    flavor = () if Path(args.lld).name.startswith("ld.lld") else ("-flavor", "gnu")
    subprocess.run(
        [
            args.lld, *flavor, "-static", "-z", "noexecstack", "--build-id=none",
            *(f"--wrap={name}" for name in COMPILER_HOT_PATHS),
            *objects, *witness_objs, "-o", executable,
        ],
        cwd=ROOT,
        check=True,
        timeout=30,
    )
    result = subprocess.run([*runner, executable], cwd=ROOT, capture_output=True, timeout=30)
    if (result.returncode, result.stdout, result.stderr) != (42, b"", b""):
        raise AssertionError(
            f"runtime hot-paths probe ({label}) failed: exit {result.returncode}, "
            f"stdout={result.stdout!r}, stderr={result.stderr.decode(errors='replace')!r}"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--objcopy", default=os.environ.get("LLVM_OBJCOPY", "llvm-objcopy"))
    args = parser.parse_args()
    runner = ()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        qemu = shutil.which("qemu-x86_64") or shutil.which("qemu-x86_64-static")
        if not qemu:
            parser.error("qemu-x86_64 or qemu-x86_64-static is required to run the Linux x86-64 probe")
        runner = (qemu, "-cpu", "max")

    args.runtime_dew = args.compiler.resolve()
    args.compiler_host = True
    args.vectors_enabled = "true"
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="runtime-hot-paths-") as directory:
        work = Path(directory)
        witness_objs = assemble_linux(args.clang, "x86_64", work, WITNESS_SOURCES)
        for tasks in (False, True):
            run_variant(args, work, witness_objs, runner, tasks=tasks)

    print("Verified slot 255 inline 32-word cap, word-33 growth, inline byte reuse, and arena0 integrity (serial, tasks owner-thread)")
    print("Verified dirty 256 KiB class-4 word-to-byte slab reuse, cap=2, clean release zeroing, and neighbor guards (serial, tasks owner-thread)")
    print("Verified dh_source_brace_special (256 byte values, lengths 0..64 at guard page, split windows, U32_MAX, ABI)")


if __name__ == "__main__":
    main()
