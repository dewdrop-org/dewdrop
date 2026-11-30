"""Compile and execute the joined first-shelf standard-library fixture."""

import argparse
import hashlib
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


def compile_self_host(compiler, target, sources, output):
    with output.open("wb") as output_file:
        completed = subprocess.run(
            (compiler, f"-Dtarget={target}", *sources),
            cwd=ROOT,
            stdout=output_file,
            stderr=subprocess.PIPE,
        )
    if completed.returncode or completed.stderr:
        raise RuntimeError(
            f"Dew self-host failed for {target} ({completed.returncode})\n"
            f"stderr: {completed.stderr.decode(errors='replace')}"
        )


def parity_description(bootstrap, self_host):
    expected = bootstrap.read_bytes()
    actual = self_host.read_bytes()
    if actual == expected:
        return f"{bootstrap.suffix}: byte-identical ({len(actual)} bytes)"
    digest = lambda data: hashlib.sha256(data).hexdigest()
    return (
        f"{bootstrap.suffix}: DIFFERENT; "
        f"bootstrap {len(expected)} bytes {digest(expected)}, "
        f"self-host {len(actual)} bytes {digest(actual)}"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", default="build/dewdrop")
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--wasm-validate", default="wasm-validate")
    parser.add_argument("--self-host", help="Dew compiler executable to check for byte parity")
    args = parser.parse_args()

    output = ROOT / "build/stdlib"
    output.mkdir(parents=True, exist_ok=True)
    sources = (*LIBRARY, FIXTURE)
    source = output / "joined.dew"
    source.write_text(
        "\n".join(path.read_text(encoding="utf-8") for path in sources),
        encoding="utf-8",
        newline="\n",
    )

    native_object = output / "stdlib.x86_64.o"
    native_executable = output / "stdlib"
    wasm = output / "stdlib.wasm"
    run((args.compiler, "-Dtarget=x86_64", source, native_object))
    run((sys.executable, "scripts/link_native.py", "linux-x86_64", native_object,
         native_executable, "--zig", args.zig))
    run((args.compiler, "-Dtarget=wasm32-unknown", source, wasm))
    run((args.wasm_validate, wasm))
    run((native_executable,), expected=42, quiet=True)
    run((sys.executable, "runtime/wasm_host.py", wasm), expected=42, quiet=True)
    print("stdlib fixture passed on Linux x86-64 and Wasm (result 42 on both)")

    if args.self_host:
        self_object = output / "stdlib.self-host.x86_64.o"
        self_executable = output / "stdlib-self-host"
        self_wasm = output / "stdlib.self-host.wasm"
        compile_self_host(args.self_host, "x86_64", sources, self_object)
        compile_self_host(args.self_host, "wasm32-unknown", sources, self_wasm)
        run((sys.executable, "scripts/link_native.py", "linux-x86_64", self_object,
             self_executable, "--zig", args.zig))
        run((args.wasm_validate, self_wasm))
        run((self_executable,), expected=42, quiet=True)
        run((sys.executable, "runtime/wasm_host.py", self_wasm), expected=42, quiet=True)
        print("Dew self-host fixture passed on Linux x86-64 and Wasm (result 42 on both)")
        print("artifact parity probe: " + parity_description(native_object, self_object))
        print("artifact parity probe: " + parity_description(wasm, self_wasm))


if __name__ == "__main__":
    main()
