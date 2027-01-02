#!/usr/bin/env python3
"""Verify that release archives bundle stdlib/lean/ and resolve imports outside the repo."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXE_SUFFIX = ".exe" if os.name == "nt" else ""


def expected_stdlib_lean_files() -> dict[str, bytes]:
    lean_root = ROOT / "stdlib" / "lean"
    if not lean_root.is_dir():
        raise RuntimeError(f"missing stdlib/lean directory at {lean_root}")
    files = {
        path.relative_to(ROOT).as_posix(): path.read_bytes()
        for path in sorted(lean_root.rglob("*.lean"))
        if path.is_file()
    }
    if not files:
        raise RuntimeError(f"no .lean files found under {lean_root}")
    return files


def module_name_for_rel(rel_posix: str) -> str:
    prefix = "stdlib/lean/"
    suffix = ".lean"
    if not rel_posix.startswith(prefix) or not rel_posix.endswith(suffix):
        raise ValueError(f"unexpected stdlib/lean relative path: {rel_posix!r}")
    return rel_posix[len(prefix):-len(suffix)].replace("/", ".")


def read_archive_files(archive: Path) -> dict[str, bytes]:
    if archive.name.lower().endswith((".tar.gz", ".tgz")):
        with tarfile.open(archive, "r:gz") as tf:
            out: dict[str, bytes] = {}
            for member in tf.getmembers():
                if member.isfile():
                    fh = tf.extractfile(member)
                    assert fh is not None
                    out[member.name] = fh.read()
            return out
    with zipfile.ZipFile(archive) as zf:
        return {
            name: zf.read(name)
            for name in zf.namelist()
            if not name.endswith("/")
        }


def assert_archive_contains_stdlib_lean(
    archive: Path, expected: dict[str, bytes], *, root_dir: str
) -> None:
    norm_root = root_dir.strip("/")
    prefix = f"{norm_root}/" if norm_root else ""
    archived = read_archive_files(archive)
    missing = [rel for rel in expected if f"{prefix}{rel}" not in archived]
    if missing:
        raise AssertionError(
            f"{archive.name}: missing {len(missing)}/{len(expected)} stdlib/lean files "
            f"(first 5: {missing[:5]})"
        )
    mismatched = [
        rel for rel, content in expected.items() if archived[f"{prefix}{rel}"] != content
    ]
    if mismatched:
        raise AssertionError(
            f"{archive.name}: byte mismatch for stdlib/lean files: {mismatched[:5]}"
        )


def run_package_release(
    compiler: Path,
    dew_cli: Path,
    output: Path,
    *,
    root_dir: str = "",
    allow_missing_dewpkg: bool = False,
) -> None:
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "package_release.py"),
        str(compiler),
        str(output),
        "--native-cli",
        str(dew_cli),
    ]
    if root_dir:
        cmd.extend(["--root-dir", root_dir])
    if os.name == "nt":
        cmd.append("--windows")
    if allow_missing_dewpkg:
        cmd.append("--allow-missing-dewpkg")
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        raise AssertionError(
            f"package_release.py failed ({res.returncode}) for {output.name}:\n"
            f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )


def clean_user_env(isolated_home: Path) -> dict[str, str]:
    drop = {"DEWLINK", "DEW_ROOT", "DEW_STDLIB_DIR", "DEW_INSTALL_DIR", "LEAN_PATH", "DEW_LEAN_CACHE_DIR"}
    env = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    env["HOME"] = str(isolated_home)
    env["USERPROFILE"] = str(isolated_home)
    env["XDG_CACHE_HOME"] = str(isolated_home / ".cache")
    return env


def verify_extracted_lean_resolution(
    archive: Path, expected: dict[str, bytes], *, root_dir: str
) -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import package_release

    with tempfile.TemporaryDirectory(prefix="dew-b10-extract-") as ext_dir_str, \
         tempfile.TemporaryDirectory(prefix="dew-b10-user-") as user_dir_str, \
         tempfile.TemporaryDirectory(prefix="dew-b10-home-") as home_dir_str:
        env = clean_user_env(Path(home_dir_str))
        ext_dir = Path(ext_dir_str)
        user_dir = Path(user_dir_str)
        package_release.extract_archive(archive, ext_dir)
        norm_root = root_dir.strip("/")
        pkg_root = ext_dir / norm_root if norm_root else ext_dir
        dew_bin = pkg_root / f"dew{EXE_SUFFIX}"
        if os.name != "nt":
            for tool in ("dew", "dewdrop", "dewlink", "dewfmt", "dewbug", "dewtest", "dewbench", "dewdis", "dewpkg"):
                tpath = pkg_root / tool
                if tpath.is_file():
                    tpath.chmod(0o755)

        # 1. Exact Issue #295 B10 HashMap verification outside repo checkout with zero extra paths.
        hashmap_src = user_dir / "hashmap_repro.lean"
        hashmap_src.write_text(
            "import Std.Data.HashMap\n"
            "def foo (h d : UInt64) : UInt64 := Std.HashMap.bucketIndex h d\n",
            encoding="ascii",
        )
        res = subprocess.run(
            [str(dew_bin), "lean", "--prove-strict", hashmap_src.name],
            cwd=user_dir,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if res.returncode != 0:
            raise AssertionError(
                f"packaged dew lean --prove-strict failed on HashMap repro ({res.returncode}):\n"
                f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
            )

        # 1b. Compile and run a native Lean executable importing Std.Data.HashMap outside the repo.
        run_src = user_dir / "hashmap_exec.lean"
        run_src.write_text(
            "import Std.Data.HashMap\n"
            "def foo (h d : UInt64) : UInt64 := Std.HashMap.bucketIndex h d\n"
            "def main : UInt32 :=\n"
            "  if foo 100 16 == 4 && foo 9 0 == 0 then 42 else 1\n",
            encoding="ascii",
        )
        run_bin = user_dir / ("hashmap_exec.exe" if os.name == "nt" else "hashmap_exec")
        build_res = subprocess.run(
            [str(dew_bin), "lean", "--prove-strict", "-o", run_bin.name, run_src.name],
            cwd=user_dir,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if build_res.returncode != 0:
            raise AssertionError(
                f"packaged dew lean native build failed ({build_res.returncode}):\n"
                f"stdout:\n{build_res.stdout}\nstderr:\n{build_res.stderr}"
            )
        exec_res = subprocess.run([str(run_bin)], cwd=user_dir, env=env, timeout=30)
        if exec_res.returncode != 42:
            raise AssertionError(
                f"packaged Lean HashMap native executable returned {exec_res.returncode}, expected 42"
            )

        # 2. Verify all bundled stdlib/lean/ modules resolve via packaged dew lean --prove-strict.
        for rel in sorted(expected):
            mod = module_name_for_rel(rel)
            probe = user_dir / f"import_{mod.replace('.', '_')}.lean"
            probe.write_text(
                f"import {mod}\n"
                f"theorem check_mod_resolves : True := trivial\n",
                encoding="ascii",
            )
            mres = subprocess.run(
                [str(dew_bin), "lean", "--prove-strict", probe.name],
                cwd=user_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
            )
            if mres.returncode != 0:
                raise AssertionError(
                    f"packaged dew lean --prove-strict failed importing {mod} ({mres.returncode}):\n"
                    f"stdout:\n{mres.stdout}\nstderr:\n{mres.stderr}"
                )

        # 3. Hermeticity check: deleting stdlib/lean from the extracted archive must fail resolution
        #    (proving imports came from the extracted archive, never from the repo checkout).
        shutil.rmtree(pkg_root / "stdlib" / "lean")
        neg = subprocess.run(
            [str(dew_bin), "lean", "--prove-strict", hashmap_src.name],
            cwd=user_dir,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if neg.returncode != 1 or "lean import not found" not in (neg.stdout + neg.stderr):
            raise AssertionError(
                "expected packaged dew lean --prove-strict to fail with exit 1 ('lean import not found') after deleting extracted stdlib/lean, "
                f"got rc={neg.returncode}\nstdout:\n{neg.stdout}\nstderr:\n{neg.stderr}"
            )


def verify_inventory_guard_rejects_omitted_lean(work: Path) -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    import package_release

    if not hasattr(package_release, "verify_archive_stdlib_lean"):
        raise AssertionError("package_release.py is missing verify_archive_stdlib_lean")

    for name, tar_gz, root_dir, include_partial in (
        ("empty-lean.tar.gz", True, "dewdrop-linux-x86_64", False),
        ("incomplete.tar.gz", True, "dewdrop-linux-x86_64", True),
        ("incomplete.zip", False, "dewdrop-windows-x86_64", True),
        ("incomplete-flat.zip", False, "", False),
    ):
        archive = work / name
        with package_release.ArchiveWriter(archive, tar_gz=tar_gz, root_dir=root_dir) as writer:
            writer.add_bytes("LICENSE", b"MIT\n", 0o644)
            writer.add_bytes("stdlib/manifest.json", b"{}\n", 0o644)
            if include_partial:
                writer.add_bytes("stdlib/lean/Init.lean", b"-- partial\n", 0o644)
        try:
            package_release.verify_archive_stdlib_lean(archive, root_dir=root_dir)
        except RuntimeError as exc:
            if "stdlib/lean" not in str(exc):
                raise AssertionError(f"unexpected error message for {name}: {exc}") from exc
        else:
            raise AssertionError(f"verify_archive_stdlib_lean failed to reject {name}")


    # Also verify a 0-byte truncated stdlib/lean member is rejected fail-closed.
    zero_byte_archive = work / "zero-byte-lean.tar.gz"
    expected_rel = package_release.expected_stdlib_lean_paths()
    with package_release.ArchiveWriter(zero_byte_archive, tar_gz=True, root_dir="dewdrop-linux-x86_64") as writer:
        writer.add_bytes("LICENSE", b"MIT\n", 0o644)
        writer.add_bytes("stdlib/manifest.json", b"{}\n", 0o644)
        for idx, rel in enumerate(expected_rel):
            writer.add_bytes(rel, b"" if idx == 0 else (ROOT / rel).read_bytes(), 0o644)
    try:
        package_release.verify_archive_stdlib_lean(zero_byte_archive, root_dir="dewdrop-linux-x86_64")
    except RuntimeError as exc:
        if "stdlib/lean" not in str(exc):
            raise AssertionError(f"unexpected error message for zero-byte-lean.tar.gz: {exc}") from exc
    else:
        raise AssertionError("verify_archive_stdlib_lean failed to reject 0-byte stdlib/lean member")

    # Also verify WASI bundle archive includes all stdlib/lean sources and passes purity.
    wasi_bundle = work / "dewdrop-wasm32-wasi.tar.gz"
    with package_release.ArchiveWriter(wasi_bundle, tar_gz=True, root_dir="dewdrop-wasm32-wasi") as writer:
        writer.add_bytes("dewdrop.wasm", b"\0asm\x01\0\0\0", 0o755)
        writer.add_bytes("LICENSE", (ROOT / "LICENSE").read_bytes(), 0o644)
        package_release.add_runtime_and_stdlib(writer)
    package_release.verify_archive_purity(wasi_bundle, wasi=True, root_dir="dewdrop-wasm32-wasi")
    package_release.verify_archive_stdlib_lean(wasi_bundle, root_dir="dewdrop-wasm32-wasi")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compiler",
        type=Path,
        default=ROOT / "build" / f"dewdrop-dew{EXE_SUFFIX}",
        help="Path to the self-hosted dewdrop compiler binary.",
    )
    parser.add_argument(
        "--dew",
        type=Path,
        default=ROOT / "build" / f"dew{EXE_SUFFIX}",
        help="Path to the compiled native dew CLI binary.",
    )
    parser.add_argument(
        "--allow-missing-dewpkg",
        action="store_true",
        help="Pass --allow-missing-dewpkg to package_release.py.",
    )
    args = parser.parse_args(argv)

    compiler = args.compiler.resolve(strict=True)
    dew_cli = args.dew.resolve(strict=True)
    allow_missing_dewpkg = args.allow_missing_dewpkg or not (dew_cli.parent / f"dewpkg{EXE_SUFFIX}").is_file()
    expected = expected_stdlib_lean_files()

    with tempfile.TemporaryDirectory(prefix="dew-b10-archives-") as work_str:
        work = Path(work_str)
        tar_archive = work / "dewdrop-linux-x86_64.tar.gz"
        zip_rooted = work / "dewdrop-windows-x86_64.zip"
        zip_flat = work / "dewdrop-flat.zip"

        run_package_release(
            compiler,
            dew_cli,
            tar_archive,
            root_dir="dewdrop-linux-x86_64",
            allow_missing_dewpkg=allow_missing_dewpkg,
        )
        assert_archive_contains_stdlib_lean(tar_archive, expected, root_dir="dewdrop-linux-x86_64")

        run_package_release(
            compiler,
            dew_cli,
            zip_rooted,
            root_dir="dewdrop-windows-x86_64",
            allow_missing_dewpkg=allow_missing_dewpkg,
        )
        assert_archive_contains_stdlib_lean(zip_rooted, expected, root_dir="dewdrop-windows-x86_64")

        run_package_release(
            compiler,
            dew_cli,
            zip_flat,
            root_dir="",
            allow_missing_dewpkg=allow_missing_dewpkg,
        )
        assert_archive_contains_stdlib_lean(zip_flat, expected, root_dir="")

        verify_extracted_lean_resolution(tar_archive, expected, root_dir="dewdrop-linux-x86_64")
        verify_inventory_guard_rejects_omitted_lean(work)

    print(
        f"check_release_lean_stdlib: PASSED "
        f"({len(expected)} stdlib/lean modules verified across .tar.gz, rooted .zip, flat .zip, "
        f"extracted out-of-checkout resolution, and fail-closed inventory guard)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
