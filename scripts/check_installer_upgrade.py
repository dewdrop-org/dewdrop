"""A rejected compiler upgrade must leave the previous installation usable."""

import io
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def write_candidate(path: Path, compiler: str, replacement: bytes, *, tar_gz: bool) -> None:
    if tar_gz:
        with tarfile.open(path, "w:gz") as tf:
            info = tarfile.TarInfo(name=f"dewdrop-bad/{compiler}")
            info.size = len(replacement)
            info.mode = 0o755
            tf.addfile(info, io.BytesIO(replacement))
    else:
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(compiler, replacement)


def check(archive: Path, work: Path) -> None:
    install = work / "Installed Dew"
    windows = os.name == "nt"
    tar_gz = archive.name.lower().endswith((".tar.gz", ".tgz"))
    if windows:
        installer = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ROOT / "scripts/install.ps1",
                     "-InstallDir", install, "-NoModifyPath", "-Archive"]
    else:
        installer = ["sh", ROOT / "scripts/install.sh", "--dir", install, "--no-modify-path", "--archive"]
    subprocess.run([*installer, archive], cwd=work, check=True)
    compiler = "dewdrop.exe" if windows else "dewdrop"
    original = (install / compiler).read_bytes()
    source = work / "smoke.dew"
    source.write_text("pub fn main() -> U32 { 42 }\n")
    ext = ".tar.gz" if tar_gz else ".zip"
    for name in (["broken"] if windows else ["broken", "fails-after-move"]):
        candidate = work / f"{name}{ext}"
        replacement = b"not an executable" if name == "broken" else (
            b'#!/bin/sh\ncase "$0" in */stage/dewdrop) echo smoke;; *) exit 1;; esac\n'
        )
        write_candidate(candidate, compiler, replacement, tar_gz=tar_gz)
        result = subprocess.run([*installer, candidate], cwd=work, capture_output=True)
        if result.returncode == 0 or (install / compiler).read_bytes() != original:
            raise AssertionError(f"{name}: failed to retain the previous compiler")
        if not subprocess.check_output([install / compiler, "-Dtarget=wasm32-wasi", source]).startswith(b"\0asm"):
            raise AssertionError(f"{name}: restored compiler did not compile")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="dew install check ") as tmp:
        check(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
    print("Installer retained the working compiler after a rejected upgrade")
