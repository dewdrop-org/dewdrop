"""Verify Dewdrop installers preserve unrelated files across clean install, upgrade, and rollback."""

import argparse
import hashlib
import io
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_NAME = ".dewdrop-manifest"
PS1_VALID_SCOPES = frozenset({
    "alias", "env", "function", "global", "local", "private", "script", "using", "variable", "workflow",
})


def write_archive(path: Path, files: dict[str, tuple[bytes, int]], *, tar_gz: bool, root_dir: str = "dewdrop-pkg") -> None:
    if tar_gz:
        with tarfile.open(path, "w:gz", compresslevel=1) as tf:
            for rel, (data, mode) in sorted(files.items()):
                arcname = f"{root_dir}/{rel}" if root_dir else rel
                info = tarfile.TarInfo(name=arcname)
                info.size = len(data)
                info.mode = mode
                tf.addfile(info, io.BytesIO(data))
    else:
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as zf:
            for rel, (data, mode) in sorted(files.items()):
                arcname = f"{root_dir}/{rel}" if root_dir else rel
                info = zipfile.ZipInfo(arcname)
                info.external_attr = (0o100000 | mode) << 16
                zf.writestr(info, data)


def write_candidate(path: Path, compiler: str, replacement: bytes, *, tar_gz: bool) -> None:
    write_archive(
        path,
        {compiler: (replacement, 0o755)},
        tar_gz=tar_gz,
        root_dir="dewdrop-bad" if tar_gz else "",
    )


def installer_cmd(install_dir: Path | str, *, windows: bool, shell_cmd: list[str] | None = None) -> list[str]:
    if windows:
        return [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(ROOT / "scripts/install.ps1"),
            "-InstallDir", str(install_dir),
            "-NoModifyPath",
            "-Archive",
        ]
    sh = shell_cmd or ["sh"]
    return [*sh, str(ROOT / "scripts/install.sh"), "--dir", str(install_dir), "--no-modify-path", "--archive"]


def run_installer(
    install_dir: Path | str,
    archive: Path,
    work: Path,
    *,
    windows: bool,
    shell_cmd: list[str] | None = None,
    posixly_correct: bool = False,
    no_skills: bool = True,
    extra_env: dict[str, str] | None = None,
    check: bool = False,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    if posixly_correct and not windows:
        env["POSIXLY_CORRECT"] = "1"
    if extra_env:
        env.update(extra_env)
    cmd = [*installer_cmd(install_dir, windows=windows, shell_cmd=shell_cmd), str(archive)]
    if no_skills:
        cmd.append("-NoSkills" if windows else "--no-skills")
    res = subprocess.run(
        cmd,
        cwd=work,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if check and res.returncode != 0:
        raise AssertionError(f"installer failed (rc={res.returncode}): {' '.join(cmd)}\n{combined_output(res)}")
    return res


def combined_output(res: subprocess.CompletedProcess[str]) -> str:
    return (res.stderr or "") + "\n" + (res.stdout or "")


def assert_compiles(install_dir: Path, compiler: str, source: Path, label: str) -> None:
    out = subprocess.check_output([str(install_dir / compiler), "--target=wasm32-wasi", str(source)])
    if not out.startswith(b"\0asm"):
        raise AssertionError(f"{label}: compiler did not emit WebAssembly")


def place_unrelated_markers(install_dir: Path, *, include_symlink: bool) -> dict[str, bytes]:
    markers = {
        "unrelated.marker": b"root marker content\n",
        ".hidden-unrelated": b"dotfile marker content\n",
        "space marker.txt": b"filename with spaces\n",
        "bin/custom-tool": b"#!/bin/sh\necho custom\n",
        "custom/deep/note.txt": b"nested user note\n",
        "runtime/user_extra.txt": b"user file inside runtime\n",
        "stdlib/user_extra.dew": b"// user file inside stdlib\n",
    }
    for rel, content in markers.items():
        path = install_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    if include_symlink:
        link = install_dir / "user-symlink"
        if not link.exists() and not link.is_symlink():
            os.symlink("unrelated.marker", link)
    return markers


def assert_unrelated_markers(install_dir: Path, markers: dict[str, bytes], label: str, *, include_symlink: bool) -> None:
    for rel, expected in markers.items():
        path = install_dir / rel
        if not path.is_file() or path.read_bytes() != expected:
            raise AssertionError(f"{label}: unrelated marker {rel!r} was lost or modified")
    if include_symlink:
        link = install_dir / "user-symlink"
        if not link.is_symlink() or os.readlink(link) != "unrelated.marker":
            raise AssertionError(f"{label}: user symlink was lost or modified")


def assert_no_lock(install_dir: Path, label: str) -> None:
    lock = install_dir.with_name(install_dir.name + ".install-lock")
    if lock.exists() or lock.is_symlink():
        raise AssertionError(f"{label}: stale install lock left behind at {lock}")


def assert_refused(res: subprocess.CompletedProcess[str], needle: str, label: str) -> None:
    out = combined_output(res)
    if res.returncode == 0:
        raise AssertionError(f"{label}: expected refusal ({needle!r}) but exited 0:\n{out}")
    # Normalize line wraps (PowerShell 5.1 ErrorRecord formatting can wrap long lines at 80/120 cols).
    collapsed_ws = re.sub(r"\s+", " ", out).lower()
    stripped_nl = re.sub(r"[\r\n]+", "", out).lower()
    target = needle.lower()
    if target not in collapsed_ws and target not in stripped_nl:
        raise AssertionError(f"{label}: expected diagnostic containing {needle!r}, got:\n{out}")


def check_unmanaged_refusal(archive: Path, work: Path, *, windows: bool, posixly_correct: bool = False) -> None:
    # 1. Root unrelated marker
    unmanaged_root = work / "unmanaged root"
    unmanaged_root.mkdir()
    m_root = unmanaged_root / "unrelated.marker"
    m_root.write_text("keep root\n", encoding="utf-8")
    res = run_installer(unmanaged_root, archive, work, windows=windows, posixly_correct=posixly_correct)
    assert_refused(res, "non-empty unmanaged directory", "unmanaged-root")
    if not m_root.is_file() or m_root.read_text(encoding="utf-8") != "keep root\n":
        raise AssertionError("unmanaged-root: marker lost or modified")
    if sorted(p.name for p in unmanaged_root.iterdir()) != ["unrelated.marker"]:
        raise AssertionError(f"unmanaged-root: dir was mutated: {list(unmanaged_root.iterdir())}")
    assert_no_lock(unmanaged_root, "unmanaged-root")

    # 2. Hidden dotfile marker only
    unmanaged_dot = work / "unmanaged dot"
    unmanaged_dot.mkdir()
    m_dot = unmanaged_dot / ".unrelated-marker"
    m_dot.write_text("keep dot\n", encoding="utf-8")
    res_dot = run_installer(unmanaged_dot, archive, work, windows=windows, posixly_correct=posixly_correct)
    assert_refused(res_dot, "non-empty unmanaged directory", "unmanaged-dot")
    if not m_dot.is_file() or m_dot.read_text(encoding="utf-8") != "keep dot\n":
        raise AssertionError("unmanaged-dot: marker lost or modified")
    assert_no_lock(unmanaged_dot, "unmanaged-dot")

    # 3. Nested directory marker only
    unmanaged_nested = work / "unmanaged nested"
    (unmanaged_nested / "bin").mkdir(parents=True)
    m_nested = unmanaged_nested / "bin" / "keep.txt"
    m_nested.write_text("keep nested\n", encoding="utf-8")
    res_nested = run_installer(unmanaged_nested, archive, work, windows=windows, posixly_correct=posixly_correct)
    assert_refused(res_nested, "non-empty unmanaged directory", "unmanaged-nested")
    if not m_nested.is_file() or m_nested.read_text(encoding="utf-8") != "keep nested\n":
        raise AssertionError("unmanaged-nested: marker lost or modified")
    assert_no_lock(unmanaged_nested, "unmanaged-nested")

    # 4. Existing regular file at destination
    not_a_dir = work / "existing-file"
    not_a_dir.write_text("do not overwrite\n", encoding="utf-8")
    res_file = run_installer(not_a_dir, archive, work, windows=windows, posixly_correct=posixly_correct)
    assert_refused(res_file, "not a directory", "regular-file")
    if not not_a_dir.is_file() or not_a_dir.read_text(encoding="utf-8") != "do not overwrite\n":
        raise AssertionError("regular-file: file lost or modified")
    assert_no_lock(not_a_dir, "regular-file")

    if windows:
        # 5w. Drive root refusal (e.g. C:\)
        res_root = run_installer(Path(work.anchor), archive, work, windows=True)
        assert_refused(res_root, "root directory", "windows-drive-root")
    else:
        # 5u. Broken symlink destination
        broken_link = work / "broken-link"
        os.symlink(work / "does-not-exist", broken_link)
        res_link = run_installer(broken_link, archive, work, windows=False, posixly_correct=posixly_correct)
        assert_refused(res_link, "symlink that does not point to a directory", "broken-link")
        if not broken_link.is_symlink():
            raise AssertionError("broken-link: symlink removed or replaced")
        assert_no_lock(broken_link, "broken-link")

        # 6u. Filesystem root refusal (including repeated-slash & dot-collapse bypass forms)
        for root_expr in ("/", "/.//.", "/tmp/..//.", "/tmp/..//.//."):
            res_slash = run_installer(root_expr, archive, work, windows=False, posixly_correct=posixly_correct)
            assert_refused(res_slash, "directly into '/'", f"root-{root_expr}")

        link_to_root = work / "link-to-root"
        os.symlink("/", link_to_root)
        res_link_root = run_installer(link_to_root, archive, work, windows=False, posixly_correct=posixly_correct)
        assert_refused(res_link_root, "directly into '/'", "symlink-to-root")
        assert_no_lock(link_to_root, "symlink-to-root")


def check_lifecycle_and_preservation(
    compiler_bytes: bytes,
    source: Path,
    work: Path,
    *,
    windows: bool,
    tar_gz: bool,
    shell_cmd: list[str] | None = None,
    posixly_correct: bool = False,
) -> None:
    compiler = "dewdrop.exe" if windows else "dewdrop"
    ext = ".tar.gz" if tar_gz else ".zip"
    label_prefix = "win" if windows else " ".join(shell_cmd or ["sh"])
    if posixly_correct and not windows:
        label_prefix += "+POSIX"

    v1 = work / f"v1{ext}"
    write_archive(v1, {
        compiler: (compiler_bytes, 0o755),
        "LICENSE": (b"MIT v1\n", 0o644),
        "runtime/common.dew": (b"// v1 common\n", 0o644),
        "runtime/obsolete_only/gone.dew": (b"// obsolete only\n", 0o644),
        "runtime/kept_dir/old.dew": (b"// old in kept dir\n", 0o644),
        "stdlib/core.dew": (b"// v1 stdlib\n", 0o644),
        "file_to_dir": (b"v1 regular file\n", 0o644),
    }, tar_gz=tar_gz)

    v2 = work / f"v2{ext}"
    write_archive(v2, {
        compiler: (compiler_bytes, 0o755),
        "LICENSE": (b"MIT v2\n", 0o644),
        "runtime/common.dew": (b"// v2 common\n", 0o644),
        "runtime/new_sub/added.dew": (b"// v2 added\n", 0o644),
        "stdlib/core.dew": (b"// v2 stdlib\n", 0o644),
        "file_to_dir/nested.txt": (b"v2 nested file\n", 0o644),
    }, tar_gz=tar_gz)

    # 1. Clean install into pre-existing empty directory (with spaces; brackets and /.//. normalization on Unix)
    empty_dest = work / ("empty dest [1]" if not windows else "empty dest")
    empty_dest.mkdir()
    install_arg: Path | str = f"{empty_dest}/.//." if not windows else empty_dest
    run_installer(install_arg, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    assert_compiles(empty_dest, compiler, source, f"{label_prefix}:clean-empty")
    manifest_text = (empty_dest / MANIFEST_NAME).read_text(encoding="utf-8")
    if "# dewdrop-install-manifest v1" not in manifest_text or "runtime/common.dew" not in manifest_text:
        raise AssertionError(f"{label_prefix}: manifest missing expected entries:\n{manifest_text}")
    assert_no_lock(empty_dest, f"{label_prefix}:clean-empty")
    if (empty_dest / "..install-lock").exists():
        raise AssertionError(f"{label_prefix}: normalize_install_dir leaked ..install-lock inside empty_dest")

    # Place unrelated files across root, dotfiles, spaces, bin/, runtime/, stdlib/, and obsolete subdir
    markers = place_unrelated_markers(empty_dest, include_symlink=not windows)
    stay_file = empty_dest / "runtime" / "kept_dir" / "user_stay.txt"
    stay_file.write_bytes(b"must survive pruning\n")

    def assert_v1_intact(stage_label: str) -> None:
        if (empty_dest / compiler).read_bytes() != compiler_bytes:
            raise AssertionError(f"{stage_label}: compiler was not preserved/restored")
        if (empty_dest / "LICENSE").read_bytes() != b"MIT v1\n":
            raise AssertionError(f"{stage_label}: LICENSE was not preserved/restored")
        if (empty_dest / "runtime" / "common.dew").read_bytes() != b"// v1 common\n":
            raise AssertionError(f"{stage_label}: runtime/common.dew was not preserved/restored")
        if (empty_dest / "stdlib" / "core.dew").read_bytes() != b"// v1 stdlib\n":
            raise AssertionError(f"{stage_label}: stdlib/core.dew was not preserved/restored")
        if not (empty_dest / "file_to_dir").is_file() or (empty_dest / "file_to_dir").read_bytes() != b"v1 regular file\n":
            raise AssertionError(f"{stage_label}: file_to_dir was not preserved/restored")
        if (empty_dest / "runtime" / "obsolete_only" / "gone.dew").read_bytes() != b"// obsolete only\n":
            raise AssertionError(f"{stage_label}: obsolete managed file was not preserved/restored")
        if (empty_dest / MANIFEST_NAME).read_text(encoding="utf-8") != manifest_text:
            raise AssertionError(f"{stage_label}: {MANIFEST_NAME} content was not preserved/restored")
        if (empty_dest / "runtime" / "new_sub").exists():
            raise AssertionError(f"{stage_label}: newly created runtime/new_sub leaked after rollback")
        assert_compiles(empty_dest, compiler, source, stage_label)
        assert_unrelated_markers(empty_dest, markers, stage_label, include_symlink=not windows)
        if stay_file.read_bytes() != b"must survive pruning\n":
            raise AssertionError(f"{stage_label}: stay_file lost")
        assert_no_lock(empty_dest, stage_label)

    # 2. Rollback on corrupt archive
    corrupt = work / f"corrupt{ext}"
    corrupt.write_bytes(b"not a valid archive payload")
    r_corrupt = run_installer(empty_dest, corrupt, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    if r_corrupt.returncode == 0:
        raise AssertionError(f"{label_prefix}: corrupt archive unexpectedly succeeded")
    assert_v1_intact(f"{label_prefix}:after-corrupt")

    # 3. Unmanaged colliding file refusal on manifest-managed install
    collision_path = empty_dest / "runtime" / "new_sub" / "added.dew"
    collision_path.parent.mkdir(parents=True, exist_ok=True)
    collision_path.write_bytes(b"user unmanaged file colliding with v2\n")
    r_col = run_installer(empty_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_col, "unmanaged existing file", f"{label_prefix}:collision")
    if collision_path.read_bytes() != b"user unmanaged file colliding with v2\n":
        raise AssertionError(f"{label_prefix}: unmanaged colliding file was modified")
    collision_path.unlink()
    collision_path.parent.rmdir()
    assert_v1_intact(f"{label_prefix}:after-collision")

    # 4. Mid-swap rollback (cross-platform!)
    if windows:
        # Hold stdlib/core.dew open without FILE_SHARE_DELETE so Move-Item fails mid-swap
        # after .dewdrop-manifest, obsolete files, dewdrop.exe, file_to_dir\nested.txt, LICENSE, and runtime\* moved.
        with open(empty_dest / "stdlib" / "core.dew", "rb"):
            r_win_mid = run_installer(empty_dest, v2, work, windows=True)
        if r_win_mid.returncode == 0:
            raise AssertionError("win: mid-swap locked-file upgrade unexpectedly succeeded")
        assert_v1_intact("win:after-mid-swap-rollback")
    else:
        # 4a. Fails-after-move (includes obsolete removal, 2-level nested new subdirs, and file->dir transition)
        fail_after = work / f"fail_after{ext}"
        bad_dew = b'#!/bin/sh\ncase "$0" in */stage/dewdrop) echo smoke;; *) exit 1;; esac\n'
        write_archive(fail_after, {
            compiler: (bad_dew, 0o755),
            "LICENSE": (b"MIT BAD\n", 0o644),
            "runtime/new_fail_dir/level2/x.dew": (b"// bad\n", 0o644),
            "file_to_dir/sub.txt": (b"bad dir\n", 0o644),
        }, tar_gz=tar_gz)
        r_fam = run_installer(empty_dest, fail_after, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        if r_fam.returncode == 0:
            raise AssertionError(f"{label_prefix}: fails-after-move unexpectedly succeeded")
        if (empty_dest / "runtime" / "new_fail_dir").exists():
            raise AssertionError(f"{label_prefix}: fails-after-move leaked newly created directory")
        assert_v1_intact(f"{label_prefix}:after-fails-after-move")

        # 4b. Simulated mid-install failure (read-only runtime/ causes mv failure halfway through apply)
        if not (hasattr(os, "geteuid") and os.geteuid() == 0):
            rt_dir = empty_dest / "runtime"
            os.chmod(rt_dir, 0o555)
            try:
                r_mid = run_installer(empty_dest, v2, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
            finally:
                os.chmod(rt_dir, 0o755)
            if r_mid.returncode == 0:
                raise AssertionError(f"{label_prefix}: mid-install failure unexpectedly succeeded")
            assert_v1_intact(f"{label_prefix}:after-mid-fail")

        # 4c. Failed clean install into nonexistent dir vs pre-existing empty dir
        fresh_fail = work / "fresh-fail"
        r_fresh = run_installer(fresh_fail, fail_after, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        if r_fresh.returncode == 0 or fresh_fail.exists():
            raise AssertionError(f"{label_prefix}: failed clean install left directory behind at {fresh_fail}")
        assert_no_lock(fresh_fail, f"{label_prefix}:fresh-fail")

        empty_fail = work / "empty-fail"
        empty_fail.mkdir()
        r_efail = run_installer(empty_fail, fail_after, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        if r_efail.returncode == 0 or not empty_fail.is_dir() or list(empty_fail.iterdir()):
            raise AssertionError(f"{label_prefix}: failed clean install into empty dir did not leave it empty")
        assert_no_lock(empty_fail, f"{label_prefix}:empty-fail")

        # 4d. File->dir rollback when a file appears inside the newly created dir before rollback:
        # must NOT move backed-up regular file into file_to_dir/file_to_dir and must keep backup in lock!
        survive_dest = work / "survive-dir-rollback"
        run_installer(survive_dest, v1, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        bad_blocker = work / f"fail_blocker{ext}"
        blocker_dew = (
            b'#!/bin/sh\n'
            b'case "$0" in\n'
            b'  */stage/dewdrop) echo smoke;;\n'
            b'  *) dir="$(dirname "$0")"; printf keep > "$dir/file_to_dir/keep"; exit 1;;\n'
            b'esac\n'
        )
        write_archive(bad_blocker, {
            compiler: (blocker_dew, 0o755),
            "LICENSE": (b"MIT BAD\n", 0o644),
            "file_to_dir/sub.txt": (b"bad dir\n", 0o644),
        }, tar_gz=tar_gz)
        r_blk = run_installer(survive_dest, bad_blocker, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_blk, "rollback cannot restore", f"{label_prefix}:file-to-dir-blocked-rollback")
        if "backup files preserved" not in combined_output(r_blk).lower():
            raise AssertionError(f"{label_prefix}: missing backup-preserved warning:\n{combined_output(r_blk)}")
        if (survive_dest / "file_to_dir" / "file_to_dir").exists():
            raise AssertionError(f"{label_prefix}: rollback misplaced backed-up file inside surviving directory")
        lock_survive = survive_dest.with_name(survive_dest.name + ".install-lock")
        saved_backup = lock_survive / "backup" / "file_to_dir"
        if not saved_backup.is_file() or saved_backup.read_bytes() != b"v1 regular file\n":
            raise AssertionError(f"{label_prefix}: rollback did not preserve backup in {lock_survive}")
        shutil.rmtree(lock_survive)

    # 5. Successful upgrade v1 -> v2 preserving ALL unrelated files and pruning obsolete managed files
    run_installer(empty_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    assert_compiles(empty_dest, compiler, source, f"{label_prefix}:upgraded-v2")
    if (empty_dest / "LICENSE").read_bytes() != b"MIT v2\n":
        raise AssertionError(f"{label_prefix}: LICENSE not updated to v2")
    if (empty_dest / "runtime" / "common.dew").read_bytes() != b"// v2 common\n":
        raise AssertionError(f"{label_prefix}: runtime/common.dew not updated to v2")
    if (empty_dest / "runtime" / "new_sub" / "added.dew").read_bytes() != b"// v2 added\n":
        raise AssertionError(f"{label_prefix}: runtime/new_sub/added.dew missing in v2")
    if (empty_dest / "file_to_dir" / "nested.txt").read_bytes() != b"v2 nested file\n":
        raise AssertionError(f"{label_prefix}: file_to_dir/nested.txt missing in v2")
    if (empty_dest / "runtime" / "obsolete_only").exists():
        raise AssertionError(f"{label_prefix}: empty obsolete directory was not pruned")
    if (empty_dest / "runtime" / "kept_dir" / "old.dew").exists():
        raise AssertionError(f"{label_prefix}: obsolete managed file was not removed")
    if stay_file.read_bytes() != b"must survive pruning\n":
        raise AssertionError(f"{label_prefix}: user file inside obsolete directory was lost")
    assert_unrelated_markers(empty_dest, markers, f"{label_prefix}:upgraded-v2", include_symlink=not windows)
    assert_no_lock(empty_dest, f"{label_prefix}:upgraded-v2")

    # 6. Directory collision refusal (file_to_dir/ is a directory in v2; v1 has file_to_dir as a regular file)
    r_dir_col = run_installer(empty_dest, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_dir_col, "overwrite directory", f"{label_prefix}:dir-collision")
    if (empty_dest / "LICENSE").read_bytes() != b"MIT v2\n":
        raise AssertionError(f"{label_prefix}: install mutated on directory-collision refusal")
    assert_unrelated_markers(empty_dest, markers, f"{label_prefix}:dir-collision", include_symlink=not windows)
    assert_no_lock(empty_dest, f"{label_prefix}:dir-collision")

    # 7. Malformed .dewdrop-manifest refusal (directory or symlink must fail closed even when dewdrop binary exists)
    bad_manifest_dir = work / "bad-manifest-dir"
    run_installer(bad_manifest_dir, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    (bad_manifest_dir / MANIFEST_NAME).unlink()
    (bad_manifest_dir / MANIFEST_NAME).mkdir()
    r_bm_dir = run_installer(bad_manifest_dir, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_bm_dir, f"invalid '{MANIFEST_NAME}'", f"{label_prefix}:manifest-as-dir")
    if list((bad_manifest_dir / MANIFEST_NAME).iterdir()):
        raise AssertionError(f"{label_prefix}: installer wrote inside directory {MANIFEST_NAME}")
    if (bad_manifest_dir / "LICENSE").read_bytes() != b"MIT v1\n":
        raise AssertionError(f"{label_prefix}: install mutated when {MANIFEST_NAME} was a directory")
    assert_no_lock(bad_manifest_dir, f"{label_prefix}:manifest-as-dir")

    if not windows:
        outside_mf_dir = work / "outside-manifest-dir"
        outside_mf_dir.mkdir()
        (bad_manifest_dir / MANIFEST_NAME).rmdir()
        os.symlink(outside_mf_dir, bad_manifest_dir / MANIFEST_NAME)
        r_bm_symdir = run_installer(bad_manifest_dir, v2, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_bm_symdir, f"invalid '{MANIFEST_NAME}'", f"{label_prefix}:manifest-symlink-dir")
        if list(outside_mf_dir.iterdir()):
            raise AssertionError(f"{label_prefix}: installer wrote through symlinked {MANIFEST_NAME} into {outside_mf_dir}")
        assert_no_lock(bad_manifest_dir, f"{label_prefix}:manifest-symlink-dir")

        outside_mf_file = work / "outside-manifest-file.txt"
        outside_mf_file.write_text("external\n", encoding="utf-8")
        (bad_manifest_dir / MANIFEST_NAME).unlink()
        os.symlink(outside_mf_file, bad_manifest_dir / MANIFEST_NAME)
        r_bm_symfile = run_installer(bad_manifest_dir, v2, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_bm_symfile, f"invalid '{MANIFEST_NAME}'", f"{label_prefix}:manifest-symlink-file")
        if not (bad_manifest_dir / MANIFEST_NAME).is_symlink() or outside_mf_file.read_text(encoding="utf-8") != "external\n":
            raise AssertionError(f"{label_prefix}: symlinked {MANIFEST_NAME} or target was mutated")
        assert_no_lock(bad_manifest_dir, f"{label_prefix}:manifest-symlink-file")

    # 7b. Reject missing, unsupported (v2), or wrong-case (V1) manifest headers
    for hdr_idx, (hdr_label, hdr_content) in enumerate((
        ("v2-header", "# dewdrop-install-manifest v2\nLICENSE\n"),
        ("wrong-case-header", "# dewdrop-install-manifest V1\nLICENSE\n"),
        ("headerless", "victim.txt\n"),
        ("empty-manifest", ""),
    )):
        hdr_dir = work / f"bad-manifest-header-{hdr_idx}"
        hdr_dir.mkdir()
        (hdr_dir / MANIFEST_NAME).write_text(hdr_content, encoding="utf-8")
        victim = hdr_dir / "victim.txt"
        victim.write_text("must not be deleted\n", encoding="utf-8")
        r_hdr = run_installer(hdr_dir, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_hdr, "unsupported or corrupt existing manifest header", f"{label_prefix}:{hdr_label}")
        if not victim.is_file() or victim.read_text(encoding="utf-8") != "must not be deleted\n":
            raise AssertionError(f"{label_prefix}:{hdr_label}: unrelated file was deleted or modified")
        assert_no_lock(hdr_dir, f"{label_prefix}:{hdr_label}")

    # 8a. Legacy pre-manifest collision refusal (only dewdrop/dewdrop.exe has established ownership)
    v2_lean = work / f"v2_lean{ext}"
    write_archive(v2_lean, {
        compiler: (compiler_bytes, 0o755),
        "LICENSE": (b"MIT v2 lean\n", 0o644),
        "stdlib/lean/Std/Data/HashMap.lean": (b"-- v2 shipped HashMap\n", 0o644),
    }, tar_gz=tar_gz)
    legacy_col_dest = work / "legacy collision dest"
    legacy_col_dest.mkdir()
    legacy_compiler_sentinel = b"legacy old dewdrop compiler sentinel\n"
    (legacy_col_dest / compiler).write_bytes(legacy_compiler_sentinel)
    if not windows:
        os.chmod(legacy_col_dest / compiler, 0o755)
    legacy_col_markers = place_unrelated_markers(legacy_col_dest, include_symlink=not windows)
    user_hashmap = legacy_col_dest / "stdlib" / "lean" / "Std" / "Data" / "HashMap.lean"
    user_hashmap.parent.mkdir(parents=True, exist_ok=True)
    user_hashmap.write_bytes(b"-- user-owned HashMap.lean\n")
    r_leg_col = run_installer(
        legacy_col_dest, v2_lean, work,
        windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct,
    )
    assert_refused(r_leg_col, "legacy pre-manifest upgrade", f"{label_prefix}:legacy-collision")
    if (legacy_col_dest / compiler).read_bytes() != legacy_compiler_sentinel:
        raise AssertionError(f"{label_prefix}: legacy collision mutated compiler")
    if (legacy_col_dest / "LICENSE").exists():
        raise AssertionError(f"{label_prefix}: legacy collision unexpectedly installed LICENSE")
    if user_hashmap.read_bytes() != b"-- user-owned HashMap.lean\n":
        raise AssertionError(f"{label_prefix}: legacy collision overwrote user HashMap.lean")
    if (legacy_col_dest / MANIFEST_NAME).exists():
        raise AssertionError(f"{label_prefix}: legacy collision wrote {MANIFEST_NAME}")
    assert_unrelated_markers(legacy_col_dest, legacy_col_markers, f"{label_prefix}:legacy-collision", include_symlink=not windows)
    assert_no_lock(legacy_col_dest, f"{label_prefix}:legacy-collision")

    # 8b. Successful legacy pre-manifest migration (compiler-only legacy dir + unrelated markers, no colliding files)
    legacy_dest = work / "legacy dest"
    legacy_dest.mkdir()
    (legacy_dest / compiler).write_bytes(compiler_bytes)
    if not windows:
        os.chmod(legacy_dest / compiler, 0o755)
    legacy_markers = place_unrelated_markers(legacy_dest, include_symlink=not windows)
    run_installer(legacy_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    assert_compiles(legacy_dest, compiler, source, f"{label_prefix}:legacy-upgrade")
    if not (legacy_dest / MANIFEST_NAME).is_file():
        raise AssertionError(f"{label_prefix}: legacy upgrade did not write {MANIFEST_NAME}")
    if (legacy_dest / "LICENSE").read_bytes() != b"MIT v2\n":
        raise AssertionError(f"{label_prefix}: legacy upgrade did not install LICENSE")
    if (legacy_dest / "runtime" / "common.dew").read_bytes() != b"// v2 common\n":
        raise AssertionError(f"{label_prefix}: legacy upgrade did not install runtime/common.dew")
    assert_unrelated_markers(legacy_dest, legacy_markers, f"{label_prefix}:legacy-upgrade", include_symlink=not windows)
    assert_no_lock(legacy_dest, f"{label_prefix}:legacy-upgrade")

    # 8c. Hard link vs true case-only rename handling
    case_probe = work / "CaseSensitivityProbe"
    case_probe.write_bytes(b"p")
    is_case_sensitive_fs = not (work / "casesensitivityprobe").exists()
    case_probe.unlink()

    case_v1 = work / f"case_v1{ext}"
    write_archive(case_v1, {
        compiler: (compiler_bytes, 0o755),
        "stdlib/lean/TEST.lean": (b"-- v1 TEST.lean\n", 0o644),
    }, tar_gz=tar_gz)
    case_v2 = work / f"case_v2{ext}"
    write_archive(case_v2, {
        compiler: (compiler_bytes, 0o755),
        "stdlib/lean/Test.lean": (b"-- v2 Test.lean\n", 0o644),
    }, tar_gz=tar_gz)

    if is_case_sensitive_fs:
        # Case-sensitive FS: unmanaged hard link MUST NOT be mistaken for a case-only rename!
        hl_dest = work / "hardlink-case-dest"
        run_installer(hl_dest, case_v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        hl_manifest = (hl_dest / MANIFEST_NAME).read_text(encoding="utf-8")
        orig_upper = hl_dest / "stdlib" / "lean" / "TEST.lean"
        user_hardlink = hl_dest / "stdlib" / "lean" / "Test.lean"
        os.link(orig_upper, user_hardlink)
        r_hl = run_installer(hl_dest, case_v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_hl, "unmanaged hard link", f"{label_prefix}:hardlink-case-collision")
        if not orig_upper.is_file() or orig_upper.read_bytes() != b"-- v1 TEST.lean\n":
            raise AssertionError(f"{label_prefix}: hard-link rollback did not restore stdlib/lean/TEST.lean")
        if not user_hardlink.is_file() or user_hardlink.read_bytes() != b"-- v1 TEST.lean\n":
            raise AssertionError(f"{label_prefix}: hard-link refusal lost or modified unmanaged stdlib/lean/Test.lean")
        if (hl_dest / MANIFEST_NAME).read_text(encoding="utf-8") != hl_manifest:
            raise AssertionError(f"{label_prefix}: hard-link rollback did not restore {MANIFEST_NAME}")
        assert_compiles(hl_dest, compiler, source, f"{label_prefix}:after-hardlink-rollback")
        assert_no_lock(hl_dest, f"{label_prefix}:hardlink-case-collision")

        if not windows:
            # Also verify the true case-only rename path succeeds when moving the obsolete file
            # removes the case alias (simulating case-insensitive APFS unlink semantics).
            sim_dest = work / "sim-case-rename-dest"
            run_installer(sim_dest, case_v1, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
            os.link(sim_dest / "stdlib" / "lean" / "TEST.lean", sim_dest / "stdlib" / "lean" / "Test.lean")
            script_text = (ROOT / "scripts/install.sh").read_text(encoding="utf-8")
            lib_text = script_text.rsplit('\nmain "$@"\n', 1)[0] + "\n"
            sim_lib = work / "sim_case_lib.sh"
            sim_lib.write_text(lib_text, encoding="utf-8")
            sh_exec = shell_cmd or ["sh"]
            sim_env = os.environ.copy()
            if posixly_correct:
                sim_env["POSIXLY_CORRECT"] = "1"
            r_sim = subprocess.run(
                [
                    *sh_exec, "-eu", "-c",
                    (
                        f'. "{sim_lib}"\n'
                        'orig_backup_managed_file() {\n'
                        '  bmf_rel="$1"\n'
                        '  bmf_src="$DEW_INSTALL_DIR/$bmf_rel"\n'
                        '  bmf_dst="$backup_dir/$bmf_rel"\n'
                        '  mkdir -p -- "$(dirname -- "$bmf_dst")"\n'
                        '  printf "%s\\n" "$bmf_rel" >> "$backed_up_list"\n'
                        '  mv -- "$bmf_src" "$bmf_dst"\n'
                        '}\n'
                        'backup_managed_file() {\n'
                        '  orig_backup_managed_file "$1"\n'
                        '  if [ "$1" = "stdlib/lean/TEST.lean" ]; then\n'
                        '    rm -f -- "$DEW_INSTALL_DIR/stdlib/lean/Test.lean"\n'
                        '  fi\n'
                        '}\n'
                        f'main --dir "{sim_dest}" --no-modify-path --no-skills --archive "{case_v2}"\n'
                    ),
                ],
                cwd=work, env=sim_env, capture_output=True, text=True,
            )
            if r_sim.returncode != 0:
                raise AssertionError(f"{label_prefix}: simulated case-only rename failed:\n{r_sim.stderr}\n{r_sim.stdout}")
            if (sim_dest / "stdlib" / "lean" / "TEST.lean").exists():
                raise AssertionError(f"{label_prefix}: old uppercase file survived simulated case-only rename")
            if (sim_dest / "stdlib" / "lean" / "Test.lean").read_bytes() != b"-- v2 Test.lean\n":
                raise AssertionError(f"{label_prefix}: new case-only renamed file missing or wrong content")
            if "stdlib/lean/Test.lean" not in (sim_dest / MANIFEST_NAME).read_text(encoding="utf-8"):
                raise AssertionError(f"{label_prefix}: manifest missing renamed stdlib/lean/Test.lean")
            assert_no_lock(sim_dest, f"{label_prefix}:sim-case-rename")
    else:
        # Case-insensitive FS (Windows NTFS / macOS APFS): true case-only rename must succeed cleanly!
        ci_dest = work / "case-insensitive-rename-dest"
        run_installer(ci_dest, case_v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        run_installer(ci_dest, case_v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        lean_dir = ci_dest / "stdlib" / "lean"
        names = [p.name for p in lean_dir.iterdir()]
        if names != ["Test.lean"]:
            raise AssertionError(f"{label_prefix}: case-only rename did not update filename casing: {names}")
        if (lean_dir / "Test.lean").read_bytes() != b"-- v2 Test.lean\n":
            raise AssertionError(f"{label_prefix}: case-only rename did not update file content")
        if "stdlib/lean/Test.lean" not in (ci_dest / MANIFEST_NAME).read_text(encoding="utf-8"):
            raise AssertionError(f"{label_prefix}: case-only rename did not update {MANIFEST_NAME}")
        assert_no_lock(ci_dest, f"{label_prefix}:case-insensitive-rename")

    # 8d. Verify ONLY tools and skills shipped in the archive (must NOT execute an unrelated
    # user 'dew' / 'dew.exe' or link an unshipped user skills/dewdrop-language/SKILL.md).
    unshipped_dest = work / "unshipped-dew-dest"
    run_installer(unshipped_dest, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    dew_name = "dew.exe" if windows else "dew"
    unrelated_dew = unshipped_dest / dew_name
    dew_invoked_marker = work / "unrelated_dew_invoked.marker"
    if dew_invoked_marker.exists():
        dew_invoked_marker.unlink()
    unshipped_skill = unshipped_dest / "skills" / "dewdrop-language" / "SKILL.md"
    unshipped_skill.parent.mkdir(parents=True, exist_ok=True)
    unshipped_skill.write_bytes(b"user-owned unshipped skill\n")
    fake_profile = work / "unshipped-profile"
    fake_codex = fake_profile / ".codex"
    fake_codex.mkdir(parents=True, exist_ok=True)
    unshipped_env = {
        "HOME": str(fake_profile),
        "USERPROFILE": str(fake_profile),
        "CODEX_HOME": str(fake_codex),
        "CLAUDE_CONFIG_DIR": str(fake_profile / ".claude"),
        "DEW_NO_SKILLS": "0",
    }
    if windows:
        unrelated_dew_bytes = b"unrelated user dew.exe payload (not a valid PE)\n"
        unrelated_dew.write_bytes(unrelated_dew_bytes)
    else:
        unrelated_dew_bytes = f'#!/bin/sh\nprintf invoked > "{dew_invoked_marker}"\nexit 1\n'.encode("utf-8")
        unrelated_dew.write_bytes(unrelated_dew_bytes)
        os.chmod(unrelated_dew, 0o755)
    run_installer(
        unshipped_dest, v2, work,
        windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct,
        no_skills=False, extra_env=unshipped_env, check=True,
    )
    if unrelated_dew.read_bytes() != unrelated_dew_bytes:
        raise AssertionError(f"{label_prefix}: compiler-only upgrade modified unrelated {dew_name}")
    if not windows and dew_invoked_marker.exists():
        raise AssertionError(f"{label_prefix}: installer executed unrelated user {dew_name} not shipped in archive")
    if unshipped_skill.read_bytes() != b"user-owned unshipped skill\n":
        raise AssertionError(f"{label_prefix}: compiler-only upgrade modified unrelated user skill")
    if os.path.lexists(fake_profile / ".agents" / "skills" / "dewdrop-language") or os.path.lexists(fake_codex / "skills" / "dewdrop-language"):
        raise AssertionError(f"{label_prefix}: compiler-only upgrade linked an unshipped user skill into agent profile")
    assert_compiles(unshipped_dest, compiler, source, f"{label_prefix}:unshipped-dew")
    assert_no_lock(unshipped_dest, f"{label_prefix}:unshipped-dew")
    if not windows:
        # Also test a compiled non-#! binary (copy of `false`) as an unrelated `dew` executable.
        false_bin = shutil.which("false")
        if false_bin:
            false_bytes = Path(false_bin).read_bytes()
            unrelated_dew.write_bytes(false_bytes)
            os.chmod(unrelated_dew, 0o755)
            run_installer(
                unshipped_dest, v2, work,
                windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True,
            )
            if unrelated_dew.read_bytes() != false_bytes:
                raise AssertionError(f"{label_prefix}: compiler-only upgrade modified unrelated binary dew")
            assert_no_lock(unshipped_dest, f"{label_prefix}:unshipped-false-dew")
        # Conversely, when an archive *does* ship 'dew', verify_installation must still validate and reject a script 'dew'.
        shipped_bad_dew = work / f"shipped_bad_dew{ext}"
        write_archive(shipped_bad_dew, {
            compiler: (compiler_bytes, 0o755),
            "dew": (b"#!/bin/sh\necho fake\n", 0o755),
        }, tar_gz=tar_gz)
        bad_dew_dest = work / "shipped-bad-dew-dest"
        r_bad_dew = run_installer(bad_dew_dest, shipped_bad_dew, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
        assert_refused(r_bad_dew, "is a script instead of a compiled dew binary", f"{label_prefix}:shipped-script-dew")
        assert_no_lock(bad_dew_dest, f"{label_prefix}:shipped-script-dew")

    # 9. Non-vacuous symlink / junction ancestor refusal (outside_dir is empty; target file MUST NOT be created!)
    sym_anc_dest = work / "symlink-ancestor"
    run_installer(sym_anc_dest, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    outside_dir = work / "outside-target"
    outside_dir.mkdir()
    link_anc = sym_anc_dest / "runtime" / "new_sub"
    if windows:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link_anc), str(outside_dir)], check=True, capture_output=True)
    else:
        os.symlink(outside_dir, link_anc)
    r_sym_anc = run_installer(sym_anc_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_sym_anc, "symlinked directory", f"{label_prefix}:symlink-ancestor-new")
    if (outside_dir / "added.dew").exists():
        raise AssertionError(f"{label_prefix}: installer wrote through symlinked/junction ancestor into {outside_dir}")
    assert_no_lock(sym_anc_dest, f"{label_prefix}:symlink-ancestor-new")

    # Also test symlinked/junction ancestor of an OBSOLETE managed file!
    obs_anc_dest = work / "symlink-obsolete-ancestor"
    run_installer(obs_anc_dest, v1, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
    outside_obs = work / "outside-obsolete"
    outside_obs.mkdir()
    outside_gone = outside_obs / "gone.dew"
    outside_gone.write_text("outside precious file\n", encoding="utf-8")
    shutil.rmtree(obs_anc_dest / "runtime" / "obsolete_only")
    if windows:
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(obs_anc_dest / "runtime" / "obsolete_only"), str(outside_obs)],
            check=True, capture_output=True,
        )
    else:
        os.symlink(outside_obs, obs_anc_dest / "runtime" / "obsolete_only")
    r_obs_anc = run_installer(obs_anc_dest, v2, work, windows=windows, shell_cmd=shell_cmd, posixly_correct=posixly_correct)
    assert_refused(r_obs_anc, "symlinked directory", f"{label_prefix}:symlink-ancestor-obsolete")
    if not outside_gone.is_file() or outside_gone.read_text(encoding="utf-8") != "outside precious file\n":
        raise AssertionError(f"{label_prefix}: installer deleted or modified file through obsolete symlinked ancestor")
    assert_no_lock(obs_anc_dest, f"{label_prefix}:symlink-ancestor-obsolete")

    if not windows:
        # 10. Reject unsafe archive member names: CR, LF, leading '#', and case-variant .DEWDROP-MANIFEST
        # (including Turkish UTF-8 locale to verify ASCII case-folding of 'I' in MANIFEST).
        for idx, (bad_name, expected_msg, extra_env) in enumerate((
            ("note\r", "carriage return", None),
            ("bad\nname", "embedded newline", None),
            ("#readme", "unsafe relative path", None),
            (".DEWDROP-MANIFEST", "reserved manifest path", None),
            (".DEWDROP-MANIFEST", "reserved manifest path", {"LC_ALL": "tr_TR.UTF-8"}),
        )):
            bad_arc = work / f"bad_name_{idx}{ext}"
            write_archive(bad_arc, {
                compiler: (compiler_bytes, 0o755),
                bad_name: (b"payload\n", 0o644),
            }, tar_gz=tar_gz)
            bad_target = work / f"bad_target_{idx}"
            r_bad_name = run_installer(
                bad_target, bad_arc, work,
                windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, extra_env=extra_env,
            )
            assert_refused(r_bad_name, expected_msg, f"{label_prefix}:unsafe-name-{idx}-{bad_name!r}")
            if bad_target.exists():
                raise AssertionError(f"{label_prefix}: unsafe archive name {bad_name!r} created destination")
            assert_no_lock(bad_target, f"{label_prefix}:unsafe-name-{idx}-{bad_name!r}")

        # 11. Symlinked install root pointing to a real directory
        real_target = work / "symlink-target"
        real_target.mkdir()
        link_dest = work / "symlink-dest"
        os.symlink(real_target, link_dest)
        run_installer(link_dest, v1, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        if not link_dest.is_symlink():
            raise AssertionError(f"{label_prefix}: install replaced symlink destination with a directory")
        (real_target / "target-marker.txt").write_text("keep through symlink\n", encoding="utf-8")
        run_installer(link_dest, v2, work, windows=False, shell_cmd=shell_cmd, posixly_correct=posixly_correct, check=True)
        if not link_dest.is_symlink():
            raise AssertionError(f"{label_prefix}: upgrade replaced symlink destination with a directory")
        if (real_target / "target-marker.txt").read_text(encoding="utf-8") != "keep through symlink\n":
            raise AssertionError(f"{label_prefix}: marker lost through symlinked install dir")
        assert_no_lock(link_dest, f"{label_prefix}:symlink-dest")


def validate_ps1_syntax(ps1_text: str) -> None:
    """Fallback PowerShell lexer/syntax check (balanced delimiters, strings, and unbraced $var: traps)."""
    n = len(ps1_text)
    i = 0
    line = 1
    stack: list[tuple[str, int]] = []
    matching = {"{": "}", "(": ")", "[": "]"}
    closing = {"}": "{", ")": "(", "]": "["}

    def scan_dq_string(start: int, start_line: int, *, here: bool) -> tuple[int, int]:
        pos = start
        cur_line = start_line
        if here and ps1_text.startswith('"@', pos) and (
            pos + 2 == n or ps1_text[pos + 2] in "\r\n \t;)|}"
        ):
            return pos + 2, cur_line
        while pos < n:
            ch = ps1_text[pos]
            if here:
                if ch == "\n":
                    cur_line += 1
                    if ps1_text.startswith('"@', pos + 1) and (
                        pos + 3 == n or ps1_text[pos + 3] in "\r\n \t;)|}"
                    ):
                        return pos + 3, cur_line
                    pos += 1
                    continue
            else:
                if ch == '"':
                    if pos + 1 < n and ps1_text[pos + 1] == '"':
                        pos += 2
                        continue
                    return pos + 1, cur_line
                if ch == "\n":
                    cur_line += 1
            if ch == "`":
                if pos + 1 < n and ps1_text[pos + 1] == "\n":
                    cur_line += 1
                pos += 2
                continue
            if ch == "$":
                if pos + 1 < n and ps1_text[pos + 1] == "(":
                    # Subexpression $(...) inside double-quoted string.
                    pos, cur_line = scan_code(pos + 2, cur_line, stop_at_paren=True)
                    continue
                if pos + 1 < n and ps1_text[pos + 1] == "{":
                    end_brace = ps1_text.find("}", pos + 2)
                    if end_brace < 0:
                        raise AssertionError(f"install.ps1:{cur_line}: unterminated ${{...}} variable in double-quoted string")
                    cur_line += ps1_text[pos + 2:end_brace].count("\n")
                    pos = end_brace + 1
                    continue
                m = re.match(r"\$([A-Za-z_][A-Za-z0-9_]*):", ps1_text[pos:])
                if m:
                    var_name = m.group(1)
                    after_colon = pos + m.end()
                    next_ch = ps1_text[after_colon] if after_colon < n else ""
                    if var_name.lower() not in PS1_VALID_SCOPES or not (next_ch.isalnum() or next_ch in "_?"):
                        snippet = ps1_text[pos:min(n, pos + 32)].splitlines()[0]
                        raise AssertionError(
                            f"install.ps1:{cur_line}: unbraced '${var_name}:' in double-quoted string "
                            f"(PowerShell InvalidVariableReferenceWithDrive; use '${{{var_name}}}:'): {snippet!r}"
                        )
            pos += 1
        raise AssertionError(f"install.ps1:{start_line}: unterminated double-quoted string")

    def scan_code(start: int, start_line: int, *, stop_at_paren: bool) -> tuple[int, int]:
        pos = start
        cur_line = start_line
        base_depth = len(stack)
        while pos < n:
            ch = ps1_text[pos]
            if ch == "\n":
                cur_line += 1
                pos += 1
                continue
            if ps1_text.startswith("<#", pos):
                end_blk = ps1_text.find("#>", pos + 2)
                if end_blk < 0:
                    raise AssertionError(f"install.ps1:{cur_line}: unterminated block comment <#")
                cur_line += ps1_text[pos + 2:end_blk].count("\n")
                pos = end_blk + 2
                continue
            if ch == "#":
                nl = ps1_text.find("\n", pos)
                pos = n if nl < 0 else nl
                continue
            if ps1_text.startswith("@'\n", pos) or ps1_text.startswith("@'\r\n", pos):
                nl = ps1_text.find("\n", pos)
                end_hs = ps1_text.find("\n'@", nl)
                if end_hs < 0:
                    raise AssertionError(f"install.ps1:{cur_line}: unterminated single-quoted here-string")
                cur_line += ps1_text[pos:end_hs + 1].count("\n")
                pos = end_hs + 3
                continue
            if ps1_text.startswith('@"\n', pos) or ps1_text.startswith('@"\r\n', pos):
                nl = ps1_text.find("\n", pos)
                pos, cur_line = scan_dq_string(nl + 1, cur_line + 1, here=True)
                continue
            if ch == "'":
                pos += 1
                while pos < n:
                    if ps1_text[pos] == "\n":
                        cur_line += 1
                    if ps1_text[pos] == "'":
                        if pos + 1 < n and ps1_text[pos + 1] == "'":
                            pos += 2
                            continue
                        pos += 1
                        break
                    pos += 1
                else:
                    raise AssertionError(f"install.ps1:{cur_line}: unterminated single-quoted string")
                continue
            if ch == '"':
                pos, cur_line = scan_dq_string(pos + 1, cur_line, here=False)
                continue
            if ch == "`":
                if pos + 1 < n and ps1_text[pos + 1] == "\n":
                    cur_line += 1
                pos += 2
                continue
            if ch in matching:
                stack.append((ch, cur_line))
                pos += 1
                continue
            if ch in closing:
                if stop_at_paren and ch == ")" and len(stack) == base_depth:
                    return pos + 1, cur_line
                if not stack or stack[-1][0] != closing[ch]:
                    raise AssertionError(f"install.ps1:{cur_line}: unmatched closing delimiter {ch!r}")
                stack.pop()
                pos += 1
                continue
            pos += 1
        if stop_at_paren:
            raise AssertionError(f"install.ps1:{start_line}: unterminated $(...) subexpression")
        return pos, cur_line

    scan_code(i, line, stop_at_paren=False)
    if stack:
        opener, open_line = stack[-1]
        raise AssertionError(f"install.ps1:{open_line}: unclosed delimiter {opener!r}")


def check_ps1_syntax_and_guards() -> None:
    """Validate scripts/install.ps1 syntax and guard against wholesale destination wipes."""
    ps1_path = ROOT / "scripts/install.ps1"
    ps1 = ps1_path.read_text(encoding="utf-8")

    # Always run the Python PowerShell lexer/syntax check (catches delimiter errors and unbraced $var:).
    validate_ps1_syntax(ps1)

    # Also run real PowerShell AST parsing whenever pwsh or powershell is available.
    ps_bin = shutil.which("pwsh") or shutil.which("powershell")
    if ps_bin:
        res = subprocess.run(
            [
                ps_bin, "-NoProfile", "-Command",
                "$err = $null; [System.Management.Automation.Language.Parser]::ParseFile($env:DEW_PS1_PATH, [ref]$null, [ref]$err) | Out-Null; "
                "if ($err -and $err.Count -gt 0) { $err | ForEach-Object { Write-Error $_.Message }; exit 1 }",
            ],
            env={**os.environ, "DEW_PS1_PATH": str(ps1_path)},
            capture_output=True, text=True,
        )
        if res.returncode != 0:
            raise AssertionError(f"{ps_bin} syntax check failed for install.ps1:\n{res.stderr}")

    # Guard against reintroducing wholesale destination moves or recursive destination wipes.
    for pat in (
        r"Move-Item\s+-LiteralPath\s+\$InstallDir\b",
        r"Remove-Item\s+-LiteralPath\s+\$InstallDir\b.*-Recurse",
    ):
        if re.search(pat, ps1):
            raise AssertionError(f"install.ps1 contains forbidden wholesale destination operation: {pat}")

    # Focused structural invariants (manifest tracking, non-recursive dir removal, finally rollback).
    for needle in (
        ".dewdrop-manifest",
        "[System.IO.Directory]::Delete(",
        "} finally {",
        "OrdinalIgnoreCase",
    ):
        if needle not in ps1:
            raise AssertionError(f"install.ps1 is missing expected preservation/rollback construct: {needle!r}")


def _decode_partial(data: str | bytes | None) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data


def _peek_proc_status(proc: subprocess.Popen[str]) -> str:
    if proc.returncode is not None:
        return f"exited({proc.returncode})"
    if hasattr(os, "waitid") and hasattr(os, "WNOWAIT"):
        try:
            si = os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)
        except OSError as e:
            return f"waitid-error({e})"
        if si is None:
            return "running"
        return f"zombie(code={si.si_code}, status={si.si_status})"
    return f"poll({proc.poll()!r})"


def _list_pgrp_processes(pgid: int) -> str:
    try:
        res = subprocess.run(
            ["ps", "-A", "-o", "pid=", "-o", "ppid=", "-o", "pgid=", "-o", "stat=", "-o", "comm="],
            capture_output=True,
            text=True,
            errors="replace",
            env={**os.environ, "COLUMNS": "512"},
            timeout=2.0,
        )
    except (OSError, subprocess.SubprocessError) as e:
        return f"<ps-unavailable: {e}>"
    if res.returncode != 0:
        return f"<ps-rc={res.returncode}>"
    pgid_s = str(pgid)
    matches = [ln.strip() for ln in res.stdout.splitlines() if len(ln.split()) >= 3 and ln.split()[2] == pgid_s]
    return repr(matches)


def _describe_path(
    path: Path,
    *,
    list_dir: bool = False,
    text_limit: int = 0,
    compiler_bytes: bytes | None = None,
    sig_dew: bytes | None = None,
) -> str:
    try:
        st = path.lstat()
        mode = st.st_mode
        if stat.S_ISLNK(mode):
            return f"symlink({os.readlink(path)!r})"
        if stat.S_ISDIR(mode):
            if list_dir:
                return f"dir(entries={sorted(p.name for p in path.iterdir())!r})"
            return "dir"
        if stat.S_ISREG(mode):
            if text_limit > 0:
                with path.open("rb") as f:
                    raw = f.read(text_limit)
                return repr(raw.decode("utf-8", errors="replace"))
            if compiler_bytes is not None and sig_dew is not None:
                read_len = max(len(sig_dew), 64)
                with path.open("rb") as f:
                    head = f.read(read_len)
                if st.st_size == len(sig_dew) and head == sig_dew:
                    kind = "v2-stub"
                elif st.st_size == len(compiler_bytes) and head[:64] == compiler_bytes[:64]:
                    kind = "v1-compiler"
                else:
                    kind = "other"
                return f"file(size={st.st_size}, kind={kind})"
            return f"file(size={st.st_size})"
        return f"mode={oct(mode)}"
    except FileNotFoundError:
        return "absent"
    except OSError as e:
        return f"<error: {e}>"


def _snapshot_signal_timeout_state(
    dest: Path,
    compiler_bytes: bytes,
    sig_dew: bytes,
    proc: subprocess.Popen[str],
) -> str:
    pgrp = _list_pgrp_processes(proc.pid)
    status = _peek_proc_status(proc)
    lock = _describe_path(dest.with_name(dest.name + ".install-lock"), list_dir=True)
    manifest = _describe_path(dest / MANIFEST_NAME, text_limit=4096)
    dewdrop = _describe_path(dest / "dewdrop", compiler_bytes=compiler_bytes, sig_dew=sig_dew)
    return (
        f"proc={status}, pgrp={pgrp}, lock={lock}, manifest={manifest}, dewdrop={dewdrop}"
    )


def check_signal_rollback(
    compiler_bytes: bytes,
    source: Path,
    work: Path,
    shell_cmd: list[str],
) -> None:
    """Verify SIGINT and SIGTERM during post-move verification roll back promptly without hanging."""
    label_prefix = " ".join(shell_cmd)
    v1 = work / "sig_v1.tar.gz"
    write_archive(v1, {
        "dewdrop": (compiler_bytes, 0o755),
        "LICENSE": (b"MIT sig v1\n", 0o644),
        "runtime/obsolete/old.dew": (b"// old\n", 0o644),
        "file_to_dir": (b"sig v1 file\n", 0o644),
    }, tar_gz=True)

    dest = work / "sig-dest"
    run_installer(dest, v1, work, windows=False, shell_cmd=shell_cmd, posixly_correct=True, check=True)
    orig_manifest = (dest / MANIFEST_NAME).read_text(encoding="utf-8")
    markers = place_unrelated_markers(dest, include_symlink=True)

    for sig in (signal.SIGINT, signal.SIGTERM):
        ready = work / f"ready_{sig.name}"
        ready_tmp = work / f"ready_{sig.name}.tmp"
        for marker in (ready, ready_tmp):
            marker.unlink(missing_ok=True)
        sig_arc = work / f"sig_{sig.name}.tar.gz"
        stub_code = (
            "import os, signal, sys\n"
            "if sys.argv[1].endswith('/stage/dewdrop'):\n"
            "    sys.stdout.write('smoke\\n')\n"
            "    sys.exit(0)\n"
            "sigs = (signal.SIGINT, signal.SIGTERM, signal.SIGALRM)\n"
            "for s in sigs:\n"
            "    signal.signal(s, signal.SIG_DFL)\n"
            "if hasattr(signal, 'pthread_sigmask'):\n"
            "    signal.pthread_sigmask(signal.SIG_UNBLOCK, sigs)\n"
            "signal.alarm(30)\n"
            "ready, tmp = sys.argv[2], sys.argv[3]\n"
            "with open(tmp, 'wb') as f:\n"
            "    f.write(b'ready\\n')\n"
            "os.replace(tmp, ready)\n"
            "signal.pause()\n"
            "sys.exit(1)\n"
        )
        sig_dew = (
            "#!/bin/sh\n"
            f"exec {shlex.quote(sys.executable)} -I -c {shlex.quote(stub_code)} \"$0\" "
            f"{shlex.quote(str(ready))} {shlex.quote(str(ready_tmp))}\n"
        ).encode("utf-8")
        write_archive(sig_arc, {
            "dewdrop": (sig_dew, 0o755),
            "LICENSE": (b"MIT sig BAD\n", 0o644),
            "runtime/deep/nested/new.dew": (b"// bad\n", 0o644),
            "file_to_dir/sub.txt": (b"bad dir\n", 0o644),
        }, tar_gz=True)

        env = os.environ.copy()
        env["POSIXLY_CORRECT"] = "1"
        proc = subprocess.Popen(
            [*installer_cmd(dest, windows=False, shell_cmd=shell_cmd), str(sig_arc), "--no-skills"],
            cwd=work,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            start_new_session=True,
        )
        try:
            deadline = time.monotonic() + 10.0
            while not ready.exists():
                if proc.poll() is not None:
                    out, err = proc.communicate(timeout=2)
                    raise AssertionError(
                        f"{label_prefix}:{sig.name}: installer exited before post-move verify (rc={proc.returncode}):\n{err}\n{out}"
                    )
                if time.monotonic() > deadline:
                    raise AssertionError(f"{label_prefix}:{sig.name}: timed out waiting for post-move verify")
                time.sleep(0.02)

            os.killpg(proc.pid, sig)
            try:
                out, err = proc.communicate(timeout=10.0)
            except subprocess.TimeoutExpired as exc:
                diag = _snapshot_signal_timeout_state(dest, compiler_bytes, sig_dew, proc)
                post_out: str | bytes | None = None
                post_err: str | bytes | None = None
                cleanup_note = ""
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except OSError as kill_exc:
                    cleanup_note += f", killpg_error={kill_exc!r}"
                try:
                    post_out, post_err = proc.communicate(timeout=5.0)
                except subprocess.TimeoutExpired as cleanup_exc:
                    cleanup_note += f", post_kill_cleanup_error={cleanup_exc!r}"
                    if cleanup_exc.stdout is not None:
                        post_out = cleanup_exc.stdout
                    if cleanup_exc.stderr is not None:
                        post_err = cleanup_exc.stderr
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                except Exception as cleanup_exc:
                    cleanup_note += f", post_kill_cleanup_error={cleanup_exc!r}"
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                out_text = _decode_partial(post_out) or _decode_partial(exc.stdout)
                err_text = _decode_partial(post_err) or _decode_partial(exc.stderr)
                raise AssertionError(
                    f"{label_prefix}:{sig.name}: installer hung during signal-triggered rollback: "
                    f"{diag}{cleanup_note}\n"
                    f"--- stdout ---\n{out_text}\n"
                    f"--- stderr ---\n{err_text}"
                ) from exc
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                try:
                    proc.wait(timeout=5.0)
                except subprocess.TimeoutExpired:
                    pass

        if proc.returncode == 0:
            raise AssertionError(f"{label_prefix}:{sig.name}: interrupted upgrade unexpectedly exited 0")
        if (dest / "dewdrop").read_bytes() != compiler_bytes:
            raise AssertionError(f"{label_prefix}:{sig.name}: compiler not restored after signal rollback")
        if (dest / "LICENSE").read_bytes() != b"MIT sig v1\n":
            raise AssertionError(f"{label_prefix}:{sig.name}: LICENSE not restored after signal rollback")
        if not (dest / "file_to_dir").is_file() or (dest / "file_to_dir").read_bytes() != b"sig v1 file\n":
            raise AssertionError(f"{label_prefix}:{sig.name}: file_to_dir not restored after signal rollback")
        if (dest / "runtime" / "obsolete" / "old.dew").read_bytes() != b"// old\n":
            raise AssertionError(f"{label_prefix}:{sig.name}: obsolete file not restored after signal rollback")
        if (dest / "runtime" / "deep").exists():
            raise AssertionError(f"{label_prefix}:{sig.name}: 2-level nested new dir leaked after signal rollback")
        if (dest / MANIFEST_NAME).read_text(encoding="utf-8") != orig_manifest:
            raise AssertionError(f"{label_prefix}:{sig.name}: manifest not restored after signal rollback")
        assert_compiles(dest, "dewdrop", source, f"{label_prefix}:{sig.name}")
        assert_unrelated_markers(dest, markers, f"{label_prefix}:{sig.name}", include_symlink=True)
        assert_no_lock(dest, f"{label_prefix}:{sig.name}")


def check_unix_shells(compiler_bytes: bytes, source: Path, work: Path) -> None:
    install_sh = ROOT / "scripts/install.sh"
    shells: list[list[str]] = [["sh"]]
    if shutil.which("dash"):
        shells.append(["dash"])
    if shutil.which("bash"):
        shells.append(["bash"])
        shells.append(["bash", "--posix"])
    if shutil.which("busybox"):
        shells.append(["busybox", "sh"])

    for sh in shells:
        syn = subprocess.run([*sh, "-n", str(install_sh)], capture_output=True, text=True)
        if syn.returncode != 0:
            raise AssertionError(f"syntax check failed under {sh}: {syn.stderr}")

    # Exercise SIGINT/SIGTERM rollback across every available POSIX shell (including busybox sh).
    for idx, sh in enumerate(shells):
        sig_work = work / f"sig-{idx}"
        sig_work.mkdir()
        check_signal_rollback(compiler_bytes, source, sig_work, sh)

    # Exercise flat .zip layout (no top-level root_dir, matching PR CI) under POSIXLY_CORRECT=1.
    flat_work = work / "flat-zip"
    flat_work.mkdir()
    flat_zip = flat_work / "dewdrop-flat.zip"
    write_archive(
        flat_zip,
        {"dewdrop": (compiler_bytes, 0o755), "LICENSE": (b"MIT flat\n", 0o644)},
        tar_gz=False,
        root_dir="",
    )
    flat_dest = flat_work / "flat-dest"
    run_installer(flat_dest, flat_zip, flat_work, windows=False, posixly_correct=True, check=True)
    assert_compiles(flat_dest, "dewdrop", source, "flat-zip")
    if not (flat_dest / MANIFEST_NAME).is_file():
        raise AssertionError("flat-zip: missing manifest")

    # Run full .tar.gz lifecycle under each alternate POSIX shell available.
    for sh in shells[1:]:
        sub = work / ("shell-" + "-".join(sh).replace("--", ""))
        sub.mkdir()
        check_lifecycle_and_preservation(
            compiler_bytes, source, sub, windows=False, tar_gz=True, shell_cmd=sh, posixly_correct=True
        )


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


def check(archive: Path, work: Path, *, expect_skill: bool = True) -> None:
    install = work / "Installed Dew"
    windows = os.name == "nt"
    tar_gz = archive.name.lower().endswith((".tar.gz", ".tgz"))
    posix_strict = not windows

    # Never register test packages in the developer's real agent profiles.
    home = work / "User Profile"
    codex = home / "custom codex"
    claude = home / "custom claude"
    legacy = home / ".gemini/antigravity"
    for profile in (codex, claude, legacy, home / ".gemini/antigravity-cli"):
        profile.mkdir(parents=True)
    skill_env = {
        "HOME": str(home),
        "USERPROFILE": str(home),
        "CODEX_HOME": str(codex),
        "CLAUDE_CONFIG_DIR": str(claude),
        "DEW_NO_SKILLS": "0",
    }
    folders = [home / ".agents", codex, home / ".gemini/config", claude]
    skill = Path("skills/dewdrop-language")
    custom = legacy / skill / "SKILL.md"
    custom.parent.mkdir(parents=True)
    custom.write_text("personal skill", encoding="utf-8")

    run_installer(
        install, archive, work,
        windows=windows, posixly_correct=posix_strict, no_skills=True, extra_env=skill_env, check=True,
    )
    if any(os.path.lexists(folder / skill) for folder in folders):
        raise AssertionError("opt-out unexpectedly registered the skill")

    if expect_skill:
        for _ in range(2):
            run_installer(
                install, archive, work,
                windows=windows, posixly_correct=posix_strict, no_skills=False, extra_env=skill_env, check=True,
            )
            for folder in folders:
                if not (folder / skill).samefile(install / skill):
                    raise AssertionError(f"wrong language skill target under {folder}")
            if custom.read_text(encoding="utf-8") != "personal skill":
                raise AssertionError("overwrote an existing personal skill")
        check_language_skill(install, work)

    compiler = "dewdrop.exe" if windows else "dewdrop"
    original = (install / compiler).read_bytes()
    original_manifest = (install / MANIFEST_NAME).read_text(encoding="utf-8")
    source = work / "smoke.dew"
    source.write_text("pub fn main() -> U32 { 42 }\n", encoding="utf-8")

    # Preserve unrelated markers across the existing upgrade-rejection test cases too.
    markers = place_unrelated_markers(install, include_symlink=not windows)
    ext = ".tar.gz" if tar_gz else ".zip"
    for name in (["broken"] if windows else ["broken", "fails-after-move"]):
        candidate = work / f"{name}{ext}"
        replacement = b"not an executable" if name == "broken" else (
            b'#!/bin/sh\ncase "$0" in */stage/dewdrop) echo smoke;; *) exit 1;; esac\n'
        )
        write_candidate(candidate, compiler, replacement, tar_gz=tar_gz)
        result = run_installer(
            install, candidate, work,
            windows=windows, posixly_correct=posix_strict, no_skills=False, extra_env=skill_env,
        )
        if result.returncode == 0 or (install / compiler).read_bytes() != original:
            raise AssertionError(f"{name}: failed to retain the previous compiler")
        if (install / MANIFEST_NAME).read_text(encoding="utf-8") != original_manifest:
            raise AssertionError(f"{name}: failed to retain the previous {MANIFEST_NAME}")
        if expect_skill:
            for folder in folders:
                if not (folder / skill).samefile(install / skill):
                    raise AssertionError(f"{name}: skill link broken after rejected upgrade under {folder}")
        assert_compiles(install, compiler, source, name)
        assert_unrelated_markers(install, markers, name, include_symlink=not windows)
        assert_no_lock(install, name)

    unmanaged_work = work / "unmanaged"
    unmanaged_work.mkdir()
    check_unmanaged_refusal(archive, unmanaged_work, windows=windows, posixly_correct=posix_strict)

    lifecycle_work = work / "lifecycle"
    lifecycle_work.mkdir()
    check_lifecycle_and_preservation(
        original, source, lifecycle_work, windows=windows, tar_gz=tar_gz, posixly_correct=posix_strict
    )

    check_ps1_syntax_and_guards()

    if not windows:
        shells_work = work / "shells"
        shells_work.mkdir()
        check_unix_shells(original, source, shells_work)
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, help="path to release .tar.gz or .zip archive")
    parser.add_argument("--compiler", type=Path, help="build a temporary test archive from this compiler binary")
    args = parser.parse_args()
    if bool(args.archive) == bool(args.compiler):
        parser.error("pass either an archive path or --compiler PATH")

    with tempfile.TemporaryDirectory(prefix="dew install check ") as tmp:
        work = Path(tmp)
        if args.archive:
            archive = args.archive.resolve(strict=True)
        else:
            compiler = args.compiler.resolve(strict=True)
            windows = os.name == "nt"
            comp_name = "dewdrop.exe" if windows else "dewdrop"
            archive = work / ("dewdrop-test.zip" if windows else "dewdrop-test.tar.gz")
            write_archive(
                archive,
                {
                    comp_name: (compiler.read_bytes(), 0o755),
                    "LICENSE": ((ROOT / "LICENSE").read_bytes(), 0o644),
                },
                tar_gz=not windows,
            )
        check(archive, work, expect_skill=bool(args.archive))
    print("Installer preserved unrelated files across clean install, upgrade, and rollback")


if __name__ == "__main__":
    main()
