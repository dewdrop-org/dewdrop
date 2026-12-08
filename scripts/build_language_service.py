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


def read_manifest(base_dir: Path, manifest_name: str) -> list[Path]:
    sources_txt = base_dir / manifest_name
    files: list[Path] = []
    for line in sources_txt.read_text(encoding="utf-8").splitlines():
        name = line.strip()
        if not name or name.startswith("#"):
            continue
        files.append(base_dir / name)
    if not files:
        raise SystemExit(f"No source files listed in {sources_txt}")
    return files


def read_sources() -> list[Path]:
    return read_manifest(ANALYSIS_DIR, "sources.txt")


def _build_wasm_js(out_mjs: Path, sources: list[Path], dew_bin: Path, validate: bool) -> None:
    cmd = [
        sys.executable, str(ROOT / "dew"),
        "build",
        "--compiler", str(dew_bin),
        "-Dtarget=wasm-js",
        "--no-top-level-await",
        "-o",
        str(out_mjs),
        *[str(p) for p in sources],
    ]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout)
        sys.stderr.write(proc.stderr)
        raise SystemExit(f"dew build failed with exit code {proc.returncode}")

    wasm_path = out_mjs.with_suffix(".wasm")
    dts_path = out_mjs.with_suffix(".d.ts")
    if shutil.which("wasm-opt"):
        opt_tmp = out_mjs.with_suffix(".opt.wasm")
        opt = subprocess.run(
            [
                "wasm-opt", "-O3",
                "--enable-bulk-memory", "--enable-multimemory", "--enable-simd", "--enable-multivalue",
                str(wasm_path), "-o", str(opt_tmp),
            ],
            capture_output=True,
            text=True,
        )
        if opt.returncode == 0 and opt_tmp.exists():
            opt_tmp.replace(wasm_path)
        elif opt_tmp.exists():
            opt_tmp.unlink()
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


def _build_compiler_wasm(out_dir: Path, dew_bin: Path) -> None:
    self_sources = read_manifest(ROOT / "self_host", "sources.txt")
    obj_path = out_dir / ".dewdrop.obj.wasm"
    out_wasm = out_dir / "dewdrop.wasm"
    try:
        comp = subprocess.run(
            [str(dew_bin), "-Dtarget=wasm32-wasi", *[str(p) for p in self_sources]],
            cwd=ROOT,
            capture_output=True,
        )
        if comp.returncode != 0:
            sys.stderr.write(comp.stderr.decode("utf-8", errors="replace"))
            raise SystemExit(f"compiling self_host to wasm32-wasi failed with exit code {comp.returncode}")
        obj_path.write_bytes(comp.stdout)

        dewlink = ROOT / "build" / "dewlink"
        if dewlink.exists():
            link_cmd = [
                str(dewlink),
                "--compiler-host",
                "--target", "wasm32-wasi",
                "--compiler", str(dew_bin),
                str(obj_path),
                "-o", str(out_wasm),
            ]
        else:
            link_cmd = [
                sys.executable, str(ROOT / "scripts" / "link_wasm.py"),
                str(obj_path), str(out_wasm),
                "--compiler-host",
                "--runtime-dew", str(dew_bin),
            ]
        link = subprocess.run(link_cmd, cwd=ROOT, capture_output=True, text=True)
        if link.returncode != 0:
            sys.stderr.write(link.stdout)
            sys.stderr.write(link.stderr)
            raise SystemExit(f"linking dewdrop.wasm failed with exit code {link.returncode}")
    finally:
        if obj_path.exists():
            obj_path.unlink()
    print(f"built {out_wasm} ({out_wasm.stat().st_size} B)")


def build(out_mjs: Path, validate: bool = True, compiler: Path | None = None) -> None:
    dew_bin = compiler or ROOT / "build" / "dewdrop-dew"
    if not dew_bin.exists():
        raise SystemExit(f"Missing {dew_bin}; run `just self-host` first.")
    out_mjs.parent.mkdir(parents=True, exist_ok=True)
    _build_wasm_js(out_mjs, read_sources(), dew_bin, validate)
    dewbug_manifest = ROOT / "dewbug" / "sources_wasm.txt"
    if dewbug_manifest.exists():
        _build_wasm_js(
            out_mjs.parent / "dewbug.mjs",
            read_manifest(ROOT, "dewbug/sources_wasm.txt"),
            dew_bin,
            validate,
        )
    dewdis_manifest = ROOT / "tooling" / "dis" / "sources_wasm.txt"
    if dewdis_manifest.exists():
        _build_wasm_js(
            out_mjs.parent / "dewdis.mjs",
            read_manifest(ROOT, "tooling/dis/sources_wasm.txt"),
            dew_bin,
            validate,
        )
    if (ROOT / "self_host" / "sources.txt").exists():
        _build_compiler_wasm(out_mjs.parent, dew_bin)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build the Dew language service bundle via wasm-js")
    parser.add_argument("-o", "--output", default=str(DEFAULT_OUT), help="Output .mjs path")
    parser.add_argument("--no-validate", action="store_true", help="Skip wasm-validate")
    args = parser.parse_args(argv)
    build(Path(args.output).resolve(), validate=not args.no_validate)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
