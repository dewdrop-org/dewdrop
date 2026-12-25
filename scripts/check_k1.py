#!/usr/bin/env python3
"""Verify Dewdrop's zero-AST direct-to-SSA state-machine K1 frontend (`fixtures/k1/`)."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

EXPECTED = {
    "control_flow.k1": "control_flow OK: fib=55 w=55 r=55 l=37 bits=10 sc=13",
    "types_and_match.k1": "types_and_match OK: m=13 cw=60 area=190 opt=10",
    "collections_and_ptrs.k1": "collections_and_ptrs OK: w=300 arr=17 cnt=120 root=6",
    "tag_index.k1": "tag_index OK: sum=11846256",
}


def run_cmd(cmd: list[str], cwd: Path, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Dewdrop K1 frontend fixtures.")
    parser.add_argument("--dew", default="build/dew", help="Path to dew CLI binary")
    parser.add_argument("--compiler", default="build/dewdrop-dew", help="Path to dewdrop-dew compiler")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parent.parent
    dew = str((repo / args.dew).resolve()) if not os.path.isabs(args.dew) else args.dew
    fixtures_dir = repo / "fixtures" / "k1"
    fixtures = sorted(fixtures_dir.glob("*.k1"))
    if not fixtures:
        print("FAIL: no fixtures found under fixtures/k1/", file=sys.stderr)
        return 1

    with tempfile.TemporaryDirectory(prefix="dew-k1-check-") as td:
        tmp = Path(td)
        for fx in fixtures:
            name = fx.name
            out_bin = tmp / fx.stem
            # 1. Compile with --verify-ir to native executable
            res = run_cmd([dew, "build", "--verify-ir", "-o", str(out_bin), str(fx)], cwd=repo)
            if res.returncode != 0:
                print(f"FAIL: build {name} (rc={res.returncode})\n{res.stderr}{res.stdout}", file=sys.stderr)
                return 1
            # 2. Execute and check exact stdout + exit 0
            exec_res = run_cmd([str(out_bin)], cwd=repo)
            if exec_res.returncode != 0:
                print(f"FAIL: run {name} (rc={exec_res.returncode})\n{exec_res.stderr}{exec_res.stdout}", file=sys.stderr)
                return 1
            got = exec_res.stdout.strip()
            exp = EXPECTED.get(name)
            if exp is not None and got != exp:
                print(f"FAIL: output mismatch for {name}\n  expected: {exp!r}\n  got:      {got!r}", file=sys.stderr)
                return 1
            # 3. Also verify wasm32-wasi codegen with --verify-ir
            out_wasm = tmp / f"{fx.stem}.wasm"
            wres = run_cmd(
                [dew, "build", "--target", "wasm32-wasi", "--verify-ir", "-o", str(out_wasm), str(fx)],
                cwd=repo,
            )
            if wres.returncode != 0:
                print(f"FAIL: wasm32-wasi build {name} (rc={wres.returncode})\n{wres.stderr}{wres.stdout}", file=sys.stderr)
                return 1
            print(f"PASS: {name} -> {got} (native + wasm32-wasi + --verify-ir)")

    print(f"check-k1 PASSED ({len(fixtures)} fixtures)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
