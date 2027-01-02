"""A rejected compiler upgrade must leave the previous installation usable."""

import hashlib
import io
import os
import re
from pathlib import Path
import shutil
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


def check_language_skill(install: Path, work: Path) -> None:
    skill = Path("skills/dewdrop-language")
    cli = install / ("dew.exe" if os.name == "nt" else "dew")
    env = {k: v for k, v in os.environ.items() if k.upper() not in (
        "DEW_ROOT", "DEW_INSTALL_DIR", "DEW_STDLIB_DIR", "DEWLINK",
    )}
    examples = 0
    for src in sorted((ROOT / skill).rglob("*")):
        if src.suffix not in {".md", ".yaml"} or not src.is_file():
            continue
        installed = install / src.relative_to(ROOT)
        if installed.read_bytes() != src.read_bytes():
            raise AssertionError(f"installed skill differs from {src}")
        if src.suffix != ".md":
            continue
        for body in re.findall(r"^```dew\n(.*?)^```$", installed.read_text(encoding="utf-8"), re.M | re.S):
            example = work / f"example-{examples}.dew"
            example.write_text(body, encoding="utf-8")
            args = ["prove", "--prove-strict"] if 'proof "' in body else ["test"]
            subprocess.run([cli, *args, example], cwd=work, env=env, check=True, timeout=60)
            examples += 1
    if not examples:
        raise AssertionError("no Dew examples in installed language skill")


def check(archive: Path, work: Path) -> None:
    install = work / "Installed Dew"
    windows = os.name == "nt"
    tar_gz = archive.name.lower().endswith((".tar.gz", ".tgz"))
    if windows:
        installer = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ROOT / "scripts/install.ps1",
                     "-InstallDir", install, "-NoModifyPath", "-Archive"]
    else:
        installer = ["sh", ROOT / "scripts/install.sh", "--dir", install, "--no-modify-path", "--archive"]
    # Never register test packages in the developer's real agent profiles.
    home = work / "User Profile"
    codex = home / "custom codex"
    claude = home / "custom claude"
    legacy = home / ".gemini/antigravity"
    for profile in (codex, claude, legacy, home / ".gemini/antigravity-cli"):
        profile.mkdir(parents=True)
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(codex),
               CLAUDE_CONFIG_DIR=str(claude), DEW_NO_SKILLS="0")
    folders = [home / ".agents", codex, home / ".gemini/config", claude]
    skill = Path("skills/dewdrop-language")
    custom = legacy / skill / "SKILL.md"
    custom.parent.mkdir(parents=True)
    custom.write_text("personal skill", encoding="utf-8")

    skip = "-NoSkills" if windows else "--no-skills"
    subprocess.run([*installer, archive, skip], cwd=work, env=env, check=True)
    if any(os.path.lexists(folder / skill) for folder in folders):
        raise AssertionError("opt-out unexpectedly registered the skill")

    for _ in range(2):
        subprocess.run([*installer, archive], cwd=work, env=env, check=True)
        for folder in folders:
            if not (folder / skill).samefile(install / skill):
                raise AssertionError(f"wrong language skill target under {folder}")
        if custom.read_text(encoding="utf-8") != "personal skill":
            raise AssertionError("overwrote an existing personal skill")
    check_language_skill(install, work)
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
        result = subprocess.run([*installer, candidate], cwd=work, env=env, capture_output=True)
        if result.returncode == 0 or (install / compiler).read_bytes() != original:
            raise AssertionError(f"{name}: failed to retain the previous compiler")
        if not subprocess.check_output([install / compiler, "--target=wasm32-wasi", source]).startswith(b"\0asm"):
            raise AssertionError(f"{name}: restored compiler did not compile")
    if not windows:
        check_unix_checksum_fail_closed(work)


def check_unix_checksum_fail_closed(work: Path) -> None:
    """Audit #31: install.sh must compare SHA-256 case-insensitively and fail closed."""
    script = (ROOT / "scripts/install.sh").read_text(encoding="utf-8")
    lib = script.rsplit('\nmain "$@"\n', 1)[0] + "\n"
    lib_path = work / "install_lib.sh"
    lib_path.write_text(lib, encoding="utf-8")
    sample = work / "sample.tar.gz"
    sample.write_bytes(b"dewdrop-checksum-test")
    digest_upper = hashlib.sha256(sample.read_bytes()).hexdigest().upper()

    r_ok = subprocess.run(
        ["sh", "-eu", "-c", f'. "{lib_path}" && verify_sha256 "{sample}" "{digest_upper}"'],
        capture_output=True, text=True,
    )
    if r_ok.returncode != 0:
        raise AssertionError(f"uppercase SHA-256 rejected: {r_ok.stdout} {r_ok.stderr}")

    fakebin = work / "nohash-bin"
    fakebin.mkdir(exist_ok=True)
    for tool in ("tr", "grep", "awk", "basename"):
        resolved = shutil.which(tool)
        if resolved:
            dest = fakebin / tool
            if not dest.exists():
                os.symlink(resolved, dest)
    r_no_tool = subprocess.run(
        ["/bin/sh", "-eu", "-c", f'. "{lib_path}" && verify_sha256 "{sample}" "{digest_upper}"'],
        env=dict(os.environ, PATH=str(fakebin)),
        capture_output=True, text=True,
    )
    if r_no_tool.returncode == 0:
        raise AssertionError("install.sh failed open when no SHA-256 tool was available")

    r_no_asset = subprocess.run(
        ["sh", "-eu", "-c", (
            f'. "{lib_path}"\n'
            'resolve_release_asset() {\n'
            '  ASSET_URL="https://example.invalid/dewdrop.tar.gz"\n'
            '  ASSET_NAME="dewdrop.tar.gz"\n'
            '  CHECKSUM_URL=""\n'
            '  SHA256SUMS_URL=""\n'
            '  return 0\n'
            '}\n'
            f'download_file() {{ cp "{sample}" "$2"; }}\n'
            f'main --dir "{work}/inst-unverified" --no-modify-path\n'
        )],
        capture_output=True, text=True,
    )
    if r_no_asset.returncode == 0:
        raise AssertionError("install.sh failed open when release had no checksum assets")

    # Bug #58: configure_path must shell-quote DEW_INSTALL_DIR and pass `--` to grep -F.
    fake_home = work / "home_58"
    fake_home.mkdir()
    pwned = work / "pwned_58"
    tricky_dir = f"-dir $(touch '{pwned}')"
    test_env = os.environ.copy()
    test_env["HOME"] = str(fake_home)
    test_env["SHELL"] = "/bin/bash"
    test_env["DEW_INSTALL_DIR"] = tricky_dir
    r_path = subprocess.run(
        ["sh", "-eu", "-c", (
            f'. "{lib_path}"\n'
            'PLATFORM_OS="linux"\n'
            'DEW_NO_MODIFY_PATH=0\n'
            'configure_path\n'
            'configure_path\n'
        )],
        env=test_env, capture_output=True, text=True,
    )
    if r_path.returncode != 0:
        raise AssertionError(f"configure_path failed on tricky path: {r_path.stderr}")
    bashrc = (fake_home / ".bashrc").read_text(encoding="utf-8")
    # Sourcing the written .bashrc must NOT execute the $(touch ...) payload and must only add once.
    r_src = subprocess.run(["bash", "-c", f'. "{fake_home}/.bashrc"'], capture_output=True, text=True)
    if r_src.returncode != 0 or pwned.exists():
        raise AssertionError(f"configure_path wrote unescaped command execution into .bashrc:\n{bashrc}")
    if bashrc.count("export PATH=") != 1:
        raise AssertionError(f"configure_path duplicated PATH line on second run:\n{bashrc}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="dew install check ") as tmp:
        check(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
    print("Installer retained the working compiler after a rejected upgrade")
