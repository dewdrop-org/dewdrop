"""Compile and execute the joined first-shelf standard-library fixture."""

import argparse
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
LIBRARY = (
    ROOT / "stdlib/option.dew",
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


def compile_dew(compiler, target, sources, output):
    with output.open("wb") as output_file:
        completed = subprocess.run(
            (compiler, f"--target={target}", *sources),
            cwd=ROOT,
            stdout=output_file,
            stderr=subprocess.PIPE,
        )
    if completed.returncode or completed.stderr:
        raise RuntimeError(
            f"Dew compiler failed for {target} ({completed.returncode})\n"
            f"stderr: {completed.stderr.decode(errors='replace')}"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--wasm-validate", default="wasm-validate")
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    output = ROOT / "build/stdlib"
    output.mkdir(parents=True, exist_ok=True)
    sources = (*LIBRARY, FIXTURE)

    native_object = output / "stdlib.x86_64.o"
    native_executable = output / "stdlib"
    wasm = output / "stdlib.wasm"
    compile_dew(compiler, "x86_64", sources, native_object)
    from native_link import dewlink_command
    run(dewlink_command("linux-x86_64", native_object, native_executable, "--compiler", compiler))
    compile_dew(compiler, "wasm32-unknown", sources, wasm)
    run((args.wasm_validate, wasm))
    run((native_executable,), expected=42, quiet=True)
    run((sys.executable, "runtime/wasm_host.py", wasm), expected=42, quiet=True)
    print("stdlib fixture passed on Linux x86-64 and Wasm (result 42 on both)")


if __name__ == "__main__":
    main()
