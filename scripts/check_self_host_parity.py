"""Run the complete native self-host output-parity matrix."""

import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--execution-probe-directory", type=Path, required=True)
    parser.add_argument("--execution-probe-suffix", default="")
    parser.add_argument("--launcher", action="append", default=[])
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    command = [
        sys.executable,
        str(ROOT / "scripts" / "check_self_host_native.py"),
        "--compiler", str(args.compiler.resolve()),
        "--fixtures", str(args.fixtures.resolve()),
        "--rebuild",
        "--rebuild-native-all",
        "--probe", str(args.probe.resolve()),
        "--execution-probe-directory", str(args.execution_probe_directory.resolve()),
        "--execution-probe-suffix", args.execution_probe_suffix,
        "--samples", str(args.samples),
        "--report", str(args.report.resolve()),
    ]
    for launcher in args.launcher:
        command.extend(("--launcher", launcher))
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
