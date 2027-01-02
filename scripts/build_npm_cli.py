#!/usr/bin/env python3
"""Stage, test, and optionally archive the `@dewlang/cli` npm package."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PKG_SRC = ROOT / "packages" / "cli"
DEFAULT_WASM_DIR = ROOT / "build" / "language-service"
DEFAULT_STAGE_DIR = ROOT / "build" / "npm-cli"

WASM_ARTIFACTS = (
    "dewdrop.wasm",
    "dew-language.mjs",
    "dew-language.wasm",
    "dew-language.d.ts",
    "dewbug.mjs",
    "dewbug.wasm",
    "dewbug.d.ts",
)

SKILL_FILES = (ROOT / "skills/manifest.txt").read_text(encoding="utf-8").splitlines()

PACKAGE_FILES = (
    "package.json",
    "README.md",
    "bin/dew.mjs",
    "bin/dewdrop.mjs",
    "src/compiler.mjs",
    "src/compiler.d.ts",
    "src/format.mjs",
    "src/format.d.ts",
    "src/index.mjs",
    "src/index.d.ts",
)


def normalize_version(raw: str) -> str:
    ver = raw.strip()
    if ver.startswith("v") and len(ver) > 1 and ver[1].isdigit():
        ver = ver[1:]
    if not ver:
        raise ValueError("version must not be empty")
    return ver


def ensure_wasm_artifacts(wasm_dir: Path, validate: bool) -> None:
    missing = [name for name in WASM_ARTIFACTS if not (wasm_dir / name).is_file()]
    if not missing:
        return
    dew_cli = ROOT / "build" / "dew"
    cmd = [
        str(dew_cli), "run",
        "@scripts/dew/std_deps.rsp", "scripts/dew/build_language_service.dew",
        "--", "-o", str(wasm_dir / "dew-language.mjs"),
    ]
    if not validate:
        cmd.append("--no-validate")
    subprocess.run(cmd, cwd=ROOT, check=True)
    still_missing = [name for name in WASM_ARTIFACTS if not (wasm_dir / name).is_file()]
    if still_missing:
        raise RuntimeError(f"Missing Wasm artifacts in {wasm_dir}: {', '.join(still_missing)}")


def write_deterministic_tar_gz(stage_dir: Path, archive_path: Path, root_dir: str) -> None:
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = archive_path.with_name(f".{archive_path.name}.tmp")
    include_relpaths = [
        *PACKAGE_FILES,
        *SKILL_FILES,
        "LICENSE",
        *(f"dist/{name}" for name in WASM_ARTIFACTS),
    ]
    try:
        with tmp_path.open("wb") as raw_fp:
            with gzip.GzipFile(filename="", mode="wb", fileobj=raw_fp, mtime=0) as gz_fp:
                with tarfile.open(fileobj=gz_fp, mode="w", format=tarfile.USTAR_FORMAT) as tf:
                    for rel in sorted(include_relpaths):
                        src = stage_dir / rel
                        data = src.read_bytes()
                        arcname = f"{root_dir}/{rel}" if root_dir else rel
                        info = tarfile.TarInfo(name=arcname)
                        info.size = len(data)
                        info.mtime = 0
                        info.uid = 0
                        info.gid = 0
                        info.uname = ""
                        info.gname = ""
                        info.mode = 0o755 if rel.startswith("bin/") else 0o644
                        tf.addfile(info, fileobj=_BytesReader(data))
        tmp_path.replace(archive_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()


class _BytesReader:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self._pos = 0

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            chunk = self._data[self._pos:]
            self._pos = len(self._data)
            return chunk
        chunk = self._data[self._pos:self._pos + size]
        self._pos += len(chunk)
        return chunk


def write_sha256_sidecar(path: Path) -> str:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_name(f"{path.name}.sha256").write_text(f"{digest}  {path.name}\n", encoding="utf-8")
    return digest


def stage_package(
    stage_dir: Path,
    wasm_dir: Path,
    *,
    version: str | None = None,
    include_tests: bool = True,
) -> None:
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)

    for rel in PACKAGE_FILES:
        src = PKG_SRC / rel
        dst = stage_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if rel.startswith("bin/"):
            dst.chmod(0o755)

    for rel in SKILL_FILES:
        dst = stage_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)

    if include_tests:
        test_src = PKG_SRC / "test" / "cli.test.mjs"
        test_dst = stage_dir / "test" / "cli.test.mjs"
        test_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(test_src, test_dst)

    shutil.copy2(ROOT / "LICENSE", stage_dir / "LICENSE")

    dist_dir = stage_dir / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    for name in WASM_ARTIFACTS:
        shutil.copy2(wasm_dir / name, dist_dir / name)

    if version is not None:
        pkg_json_path = stage_dir / "package.json"
        pkg = json.loads(pkg_json_path.read_text(encoding="utf-8"))
        pkg["version"] = normalize_version(version)
        pkg_json_path.write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")


def run_tests(stage_dir: Path) -> None:
    env = os.environ.copy()
    # Ensure tests exercise the bundled dist/ files, not env overrides.
    for key in ("DEWDROP_COMPILER_WASM", "DEW_LANGUAGE_SERVICE", "DEWDROP_DEWBUG_WASM"):
        env.pop(key, None)
    subprocess.run(
        ["node", "--test", "test/cli.test.mjs"],
        cwd=stage_dir,
        env=env,
        check=True,
        timeout=120,
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wasm-dir", type=Path, default=DEFAULT_WASM_DIR,
                        help="Directory containing dewdrop.wasm, dew-language.*, dewbug.*")
    parser.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR,
                        help="Clean output directory for the staged @dewlang/cli package")
    parser.add_argument("--version", help="Override package.json version (e.g. 0.1.0 or v0.1.0)")
    parser.add_argument("--archive", type=Path,
                        help="Also write a deterministic .tar.gz release archive")
    parser.add_argument("--root-dir", default="dewdrop-wasm32-js",
                        help="Top-level directory name inside --archive (default: dewdrop-wasm32-js)")
    parser.add_argument("--sha256", action="store_true",
                        help="Write a .sha256 sidecar next to --archive")
    parser.add_argument("--npm-pack", action="store_true",
                        help="Verify the staged package with `npm pack --dry-run`")
    parser.add_argument("--skip-tests", action="store_true", help="Skip running Node CLI tests")
    parser.add_argument("--no-validate", action="store_true", help="Skip wasm-validate when building")
    args = parser.parse_args(argv)

    wasm_dir = args.wasm_dir.resolve()
    stage_dir = args.stage_dir.resolve()

    ensure_wasm_artifacts(wasm_dir, validate=not args.no_validate)
    stage_package(stage_dir, wasm_dir, version=args.version, include_tests=not args.skip_tests)

    if not args.skip_tests:
        run_tests(stage_dir)

    if args.npm_pack:
        packed = subprocess.check_output(["npm", "pack", "--dry-run", "--json"], cwd=stage_dir, timeout=60)
        files = {entry["path"] for entry in json.loads(packed)[0]["files"]}
        missing = set(SKILL_FILES) - files
        if missing:
            raise RuntimeError(f"npm package is missing skill files: {sorted(missing)}")

    if args.archive:
        archive_path = args.archive.resolve()
        write_deterministic_tar_gz(stage_dir, archive_path, args.root_dir)
        digest = write_sha256_sidecar(archive_path) if args.sha256 else None
        extra = f" (sha256: {digest[:16]}...)" if digest else ""
        print(f"Built {archive_path} ({archive_path.stat().st_size} B){extra}")
    else:
        print(f"Staged @dewlang/cli in {stage_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
