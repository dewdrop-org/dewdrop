"""Compare every bootstrap compiler output across two independent builds."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from self_host_matrix import BOOTSTRAP_NATIVE_TARGETS


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_TARGETS = ("wasm32-unknown", "wasm32-wasi", *BOOTSTRAP_NATIVE_TARGETS)


def run(command):
    result = subprocess.run(command, cwd=ROOT, capture_output=True)
    if result.returncode:
        raise RuntimeError(
            f"{' '.join(map(str, command))} exited {result.returncode}: "
            f"{(result.stdout + result.stderr).decode(errors='replace')}"
        )


def check(first, second, source, directory):
    for target in OUTPUT_TARGETS:
        suffix = ".wasm" if target.startswith("wasm32-") else ".o"
        artifacts = []
        for ordinal, compiler in enumerate((first, second), 1):
            artifact = directory / f"build-{ordinal}-{target}{suffix}"
            run((compiler, f"-Dtarget={target}", source, artifact))
            artifacts.append(artifact)
        if artifacts[0].read_bytes() != artifacts[1].read_bytes():
            raise RuntimeError(f"{target}: independently built bootstrap compilers emitted different bytes")
    print(f"Bootstrap output parity passed for {', '.join(OUTPUT_TARGETS)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop")
    parser.add_argument("--goose", default="goose")
    parser.add_argument("--source", type=Path, default=ROOT / "fixtures" / "hard_slice.dw")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-output-parity-") as temporary:
        directory = Path(temporary)
        rebuilt = directory / "dewdrop"
        run((args.goose, "build", "compiler/dewdrop.goose", "-O2", "-o", rebuilt))
        check(args.compiler.resolve(), rebuilt, args.source.resolve(), directory)


if __name__ == "__main__":
    main()
