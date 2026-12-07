#!/usr/bin/env python3
"""Build the Dew language service Wasm + ESM + .d.ts bundle via `./dew build -Dtarget=wasm-js`."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANALYSIS_DIR = ROOT / "tooling" / "analysis"
DEFAULT_OUT = ROOT / "build" / "language-service" / "dew-language.mjs"


def read_sources() -> list[Path]:
    sources_txt = ANALYSIS_DIR / "sources.txt"
    files: list[Path] = []
    for line in sources_txt.read_text(encoding="utf-8").splitlines():
        name = line.strip()
        if not name or name.startswith("#"):
            continue
        files.append(ANALYSIS_DIR / name)
    if not files:
        raise SystemExit(f"No source files listed in {sources_txt}")
    return files


def build(out_mjs: Path, validate: bool = True, compiler: Path | None = None) -> None:
    dew_bin = compiler or ROOT / "build" / "dewdrop-dew"
    if not dew_bin.exists():
        raise SystemExit(f"Missing {dew_bin}; run `just self-host` first.")
    out_mjs.parent.mkdir(parents=True, exist_ok=True)
    sources = [str(p) for p in read_sources()]
    cmd = [
        sys.executable, str(ROOT / "dew"),
        "build",
        "--compiler", str(dew_bin),
        "-Dtarget=wasm-js",
        "--no-top-level-await",
        "-o",
        str(out_mjs),
        *sources,
    ]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        raise SystemExit(f"dew build failed with exit code {proc.returncode}")

    wasm_path = out_mjs.with_suffix(".wasm")
    dts_path = out_mjs.with_suffix(".d.ts")
    if validate and shutil.which("wasm-validate"):
        val = subprocess.run(["wasm-validate", str(wasm_path)], capture_output=True, text=True)
        if val.returncode != 0:
            sys.stderr.write(val.stdout)
            sys.stderr.write(val.stderr)
            raise SystemExit(f"wasm-validate failed on {wasm_path}")

    print(
        f"built {out_mjs} ({out_mjs.stat().st_size} B), "
        f"{wasm_path} ({wasm_path.stat().st_size} B), "
        f"{dts_path} ({dts_path.stat().st_size} B)"
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build the Dew language service bundle via wasm-js")
    parser.add_argument("-o", "--output", default=str(DEFAULT_OUT), help="Output .mjs path")
    parser.add_argument("--no-validate", action="store_true", help="Skip wasm-validate")
    args = parser.parse_args(argv)
    build(Path(args.output).resolve(), validate=not args.no_validate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
