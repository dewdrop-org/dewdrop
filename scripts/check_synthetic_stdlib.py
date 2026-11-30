"""Compile, link and run synthetic import consumers on Linux and WASI."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "stdlib"


def run(argv, status=0, **kwargs):
    result = subprocess.run(argv, **kwargs)
    if result.returncode != status:
        raise RuntimeError(f"{argv} returned {result.returncode}, expected {status}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--wasmtime", default="wasmtime")
    parser.add_argument("--wasi-sockets-adapter", type=Path)
    parser.add_argument("modules", nargs="*")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="dewdrop-stdlib-") as directory:
        work = Path(directory)
        names = args.modules or sorted(path.stem for path in FIXTURES.glob("*.dew"))
        for name in names:
            networking = name in {"net", "http"}
            if networking and args.wasi_sockets_adapter is None:
                raise RuntimeError("net and http require --wasi-sockets-adapter with the WASI Preview 1 command adapter")
            link_flags = ("--wasi-sockets-adapter", args.wasi_sockets_adapter.resolve()) if networking else ()
            wasm_flags = ("-S", "inherit-network=y", "-S", "allow-ip-name-lookup=y") if networking else ()
            status = 0 if networking else 42
            source = FIXTURES / f"{name}.dew"
            native = work / name
            obj = native.with_suffix(".o")
            wasm_obj = native.with_suffix(".wasm")
            command = work / f"{name}-wasi.wasm"
            for target, output in (("x86_64", obj), ("wasm32", wasm_obj)):
                with output.open("wb") as artifact:
                    run((compiler, f"--target={target}", source), stdout=artifact)
            run((sys.executable, ROOT / "scripts/link_native.py", "linux-x86_64", obj, native, "--zig", args.zig))
            run((sys.executable, ROOT / "scripts/link_wasm.py", wasm_obj, command, "--zig", args.zig, *link_flags))
            run((native,), status=status, cwd=work, timeout=15)
            run((args.wasmtime, "run", "-W", "multi-memory=y", "--dir=.", *wasm_flags, command), status=status, cwd=work, timeout=15)
            print(f"{name}: passed on Linux x86-64 and WASI", flush=True)

        source = work / "rejected.dew"
        for statement in (
            'import { missing } from "std:missing";',
            'import { table_find } from "std:hash";',
            'import "std:hash";',
        ):
            source.write_text(statement + "\npub fn main() -> I32 { 42 }\n")
            result = run((compiler, source), status=1, capture_output=True)
            if result.stdout or b"at byte" not in result.stderr:
                raise RuntimeError(f"expected an import diagnostic for {statement}")


if __name__ == "__main__":
    main()
