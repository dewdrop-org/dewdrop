#!/usr/bin/env python3
"""Compare the linked Linux x86-64 short-name wrapper and Dew implementation."""

import argparse
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

from native_link import COMPILER_HOT_PATHS, ROOT, assemble_linux, linux_objects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    args = parser.parse_args()
    runner = ()
    if platform.system() != "Linux" or platform.machine().lower() not in ("x86_64", "amd64"):
        qemu = shutil.which("qemu-x86_64") or shutil.which("qemu-x86_64-static")
        if not qemu:
            parser.error("qemu-x86_64 or qemu-x86_64-static is required to run the Linux x86-64 probe")
        runner = (qemu, "-cpu", "max")

    args.runtime_dew = args.compiler.resolve()
    args.runtime_bootstrap = None
    args.compiler_host = True
    args.vectors_enabled = "true"
    with tempfile.TemporaryDirectory(dir=ROOT / "build", prefix="short-name-key-") as directory:
        work = Path(directory)
        objects = linux_objects(args, work, "x86_64")
        witness = assemble_linux(args.clang, "x86_64", work, (ROOT / "fixtures/proofs/short-name-key.c",))
        executable = work / "short-name-key"
        wraps = [f"--wrap={name}" for name in COMPILER_HOT_PATHS]
        # Count the wrapper's cold tail calls. The original Dew entry remains
        # callable through the linker's __real_dh_source_short_key_portable.
        wraps.append("--wrap=dh_source_short_key_portable")
        subprocess.run([args.lld, "-flavor", "gnu", "-static", "-z", "noexecstack",
                        "--build-id=none", *wraps, *objects, *witness, "-o", executable],
                       check=True, timeout=30)
        result = subprocess.run([*runner, executable], capture_output=True, timeout=15)
        if (result.returncode, result.stdout, result.stderr) != (42, b"", b""):
            raise AssertionError(f"short-name key witness failed: {result}")

    print("Linked x86 short keys matched the portable entry at lengths 1–8, split windows, and EOF.")


if __name__ == "__main__":
    main()
