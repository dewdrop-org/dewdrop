#!/usr/bin/env python3
"""Build `dewdis`: standalone native disassembler (`build/dewdis`) and `dewdis.wasm` (`wasm-js`)."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def read_manifest(path: Path) -> list[Path]:
    files: list[Path] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if not item or item.startswith("#"):
            continue
        files.append(ROOT / item)
    return files


def _is_fresh(outputs: list[Path], inputs: list[Path], extra_dirs: tuple[Path, ...] = ()) -> bool:
    oldest_out: int | None = None
    for out in outputs:
        if not out.is_file():
            return False
        mtime = out.stat().st_mtime_ns
        if oldest_out is None or mtime < oldest_out:
            oldest_out = mtime
    if oldest_out is None:
        return False
    for dep in inputs:
        if dep.exists() and dep.stat().st_mtime_ns > oldest_out:
            return False
    for directory in extra_dirs:
        if not directory.is_dir():
            continue
        for item in directory.rglob("*"):
            if item.is_file() and item.stat().st_mtime_ns > oldest_out:
                return False
    return True


def build_wasm(out_mjs: Path, compiler: Path, validate: bool = True, force: bool = False) -> None:
    from build_language_service import _build_wasm_js

    manifest = ROOT / "tooling" / "dis" / "sources_wasm.txt"
    sources = read_manifest(manifest)
    outputs = [out_mjs, out_mjs.with_suffix(".wasm"), out_mjs.with_suffix(".d.ts")]
    inputs = [compiler, manifest, *sources, Path(__file__).resolve(), ROOT / "scripts" / "link_wasm_js.py"]
    if not force and _is_fresh(outputs, inputs, extra_dirs=(ROOT / "runtime",)):
        return
    out_mjs.parent.mkdir(parents=True, exist_ok=True)
    _build_wasm_js(out_mjs, sources, compiler, validate)


def build_native(output: Path, compiler: Path, target: str, force: bool = False) -> None:
    if not compiler.exists():
        raise SystemExit(f"Missing {compiler}; run `just self-host` first.")
    manifest = ROOT / "tooling" / "dis" / "sources.txt"
    sources = read_manifest(manifest)
    inputs = [compiler, manifest, *sources, Path(__file__).resolve(), ROOT / "scripts" / "link_native.py"]
    if not force and _is_fresh([output], inputs, extra_dirs=(ROOT / "runtime",)):
        return
    os_name, arch = target.split("-", 1) if "-" in target else ("linux", target)
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="dewdis-build-") as work_str:
        work = Path(work_str)
        obj = work / "dewdis.o"
        with obj.open("wb") as fp:
            proc = subprocess.run(
                [str(compiler), f"-Dtarget={arch}", f"-Dos={os_name}", "--opt=release", *(str(s) for s in sources)],
                cwd=ROOT,
                stdout=fp,
                stderr=subprocess.PIPE,
            )
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr.decode("utf-8", errors="replace"))
            raise SystemExit(f"compiling dewdis failed ({proc.returncode})")

        tmp_bin = work / ("dewdis.exe" if os_name == "windows" else "dewdis")
        link = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "link_native.py"),
                target,
                str(obj),
                str(tmp_bin),
                "--runtime-dew",
                str(compiler),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if link.returncode != 0:
            sys.stderr.write(link.stdout)
            sys.stderr.write(link.stderr)
            raise SystemExit(f"linking dewdis failed ({link.returncode})")

        shutil.copy2(tmp_bin, output)
        output.chmod(0o755)

    print(f"built native disassembler {output} ({output.stat().st_size} B)")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--target", default="linux-x86_64")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "dewdis")
    parser.add_argument("--wasm-output", type=Path, default=ROOT / "build" / "language-service" / "dewdis.mjs")
    parser.add_argument("--wasm-only", action="store_true")
    parser.add_argument("--native-only", action="store_true")
    parser.add_argument("--no-validate", action="store_true")
    parser.add_argument("--force", action="store_true", help="rebuild even when outputs appear up to date")
    args = parser.parse_args(argv)

    compiler = args.compiler.resolve()
    if not args.native_only:
        build_wasm(args.wasm_output.resolve(), compiler, validate=not args.no_validate, force=args.force)
    if not args.wasm_only:
        build_native(args.output.resolve(), compiler, args.target, force=args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
