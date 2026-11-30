"""Compile and execute the joined first-shelf standard-library fixture."""

import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
LIBRARY = (
    ROOT / "stdlib/numbers.dew",
    ROOT / "stdlib/arrays.dew",
    ROOT / "stdlib/bytes.dew",
    ROOT / "stdlib/sort.dew",
)
FIXTURE = ROOT / "fixtures/stdlib.dew"


def run(command, expected=0, quiet=False):
    completed = subprocess.run(command, cwd=ROOT, capture_output=True)
    if completed.returncode != expected or (quiet and (completed.stdout or completed.stderr)):
        rendered = " ".join(map(str, command))
        raise RuntimeError(
            f"command failed ({completed.returncode}, expected {expected}): {rendered}\n"
            f"stdout: {completed.stdout.decode(errors='replace')}\n"
            f"stderr: {completed.stderr.decode(errors='replace')}"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", default="build/dewdrop")
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--wasm-validate", default="wasm-validate")
    args = parser.parse_args()

    output = ROOT / "build/stdlib"
    output.mkdir(parents=True, exist_ok=True)
    source = output / "joined.dew"
    source.write_text(
        "\n".join(path.read_text(encoding="utf-8") for path in (*LIBRARY, FIXTURE)),
        encoding="utf-8",
        newline="\n",
    )

    native_object = output / "stdlib.x86_64.o"
    native_executable = output / "stdlib"
    wasm = output / "stdlib.wasm"
    run((args.compiler, "x86_64", source, native_object))
    run((sys.executable, "scripts/link_native.py", "linux-x86_64", native_object,
         native_executable, "--zig", args.zig))
    run((args.compiler, "wasm32", source, wasm))
    run((args.wasm_validate, wasm))
    run((native_executable,), expected=42, quiet=True)
    run((sys.executable, "runtime/wasm_host.py", wasm), expected=42, quiet=True)
    print("stdlib fixture passed on Linux x86-64 and Wasm (result 42 on both)")


if __name__ == "__main__":
    main()
