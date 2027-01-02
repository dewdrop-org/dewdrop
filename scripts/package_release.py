"""Archive a Dewdrop compiler (.zip or .tar.gz) and smoke-test the unpacked native package.

Every distributed native archive contains ONLY compiled Dewdrop binaries (never Python
or Node/JS CLI wrappers), runtime sources, stdlib sources, agent skills, and LICENSE.
"""

import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
TOOL_BINARIES = ("dewlink", "dewfmt", "dewbug", "dewtest", "dewbench", "dewdis", "dewpkg")
REQUIRED_TOOLS = ("dewlink", "dewfmt", "dewtest")
RUNTIME_SUFFIXES = (".dew", ".S", ".inc", ".def", ".wat", ".txt", ".wit", ".json")
STDLIB_SUFFIXES = (".dew", ".json", ".h", ".lean")
FORBIDDEN_ARCHIVE_SUFFIXES = (".py", ".pyc", ".pyo", ".cmd", ".bat", ".mjs", ".js")
NATIVE_MAGICS = (
    b"\x7fELF",               # Linux / ELF
    b"MZ",                    # Windows PE/COFF
    b"\xcf\xfa\xed\xfe",      # Mach-O 64-bit LE
    b"\xce\xfa\xed\xfe",      # Mach-O 32-bit LE
    b"\xfe\xed\xfa\xcf",      # Mach-O 64-bit BE
    b"\xfe\xed\xfa\xce",      # Mach-O 32-bit BE
    b"\xca\xfe\xba\xbe",      # Mach-O fat binary
    b"\xbe\xba\xfe\xca",      # Mach-O fat binary (swapped)
)


def is_tar_gz(path: Path) -> bool:
    name = path.name.lower()
    return name.endswith(".tar.gz") or name.endswith(".tgz")


def assert_native_executable(path: Path, data: bytes) -> None:
    if data.startswith(b"#!"):
        raise ValueError(f"distributed binary {path} is a script (#!), must be a compiled Dew binary")
    if not any(data.startswith(magic) for magic in NATIVE_MAGICS):
        raise ValueError(f"distributed binary {path} does not have a valid ELF/Mach-O/PE header")


class ArchiveWriter:
    """Deterministic .zip or .tar.gz archive writer with optional top-level root folder."""

    def __init__(self, path: Path, *, tar_gz: bool, root_dir: str = "") -> None:
        self.path = path
        self.tar_gz = tar_gz
        self.root_dir = root_dir.strip("/")
        self._seen: set[str] = set()
        self._zip = None
        self._raw = None
        self._gz = None
        self._tar = None

    def __enter__(self) -> "ArchiveWriter":
        if self.tar_gz:
            self._raw = self.path.open("wb")
            self._gz = gzip.GzipFile(filename="", mode="wb", fileobj=self._raw, mtime=0)
            self._tar = tarfile.open(fileobj=self._gz, mode="w", format=tarfile.USTAR_FORMAT)
        else:
            self._zip = zipfile.ZipFile(self.path, "w")
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.tar_gz:
            if self._tar is not None:
                self._tar.close()
            if self._gz is not None:
                self._gz.close()
            if self._raw is not None:
                self._raw.close()
        elif self._zip is not None:
            self._zip.close()

    def add_bytes(self, name: str, data: bytes, permissions: int) -> None:
        rel = name.lstrip("/")
        if rel in self._seen:
            return
        self._seen.add(rel)
        arcname = f"{self.root_dir}/{rel}" if self.root_dir else rel
        if self.tar_gz:
            info = tarfile.TarInfo(name=arcname)
            info.size = len(data)
            info.mtime = 0
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.mode = permissions
            self._tar.addfile(info, fileobj=io.BytesIO(data))
        else:
            info = zipfile.ZipInfo(arcname, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | permissions) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            self._zip.writestr(info, data)


def extract_archive(archive_path: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    if is_tar_gz(archive_path):
        dest_real = os.path.realpath(destination)
        with tarfile.open(archive_path, "r:gz") as tf:
            if hasattr(tarfile, "data_filter"):
                tf.extractall(destination, filter="data")
            else:
                members = tf.getmembers()
                for m in members:
                    name = m.name
                    if not name or os.path.isabs(name) or name.startswith(("/", "\\")) or (len(name) >= 2 and name[1] == ":"):
                        raise ValueError(f"Unsafe tar member path: {name!r}")
                    norm_name = name.replace("\\", "/")
                    if ".." in PurePosixPath(norm_name).parts:
                        raise ValueError(f"Unsafe tar member traversal: {name!r}")
                    if m.issym() or m.islnk() or m.isdev() or m.isfifo():
                        raise ValueError(f"Unsafe special tar member: {name!r}")
                    target = os.path.realpath(os.path.join(dest_real, norm_name))
                    if os.path.commonpath([dest_real, target]) != dest_real:
                        raise ValueError(f"Tar member escapes destination: {name!r}")
                tf.extractall(destination, members=members)
    else:
        dest_real = os.path.realpath(destination)
        with zipfile.ZipFile(archive_path) as zf:
            members = zf.infolist()
            for info in members:
                name = info.filename
                if not name or os.path.isabs(name) or name.startswith(("/", "\\")) or (len(name) >= 2 and name[1] == ":"):
                    raise ValueError(f"Unsafe zip member path: {name!r}")
                norm_name = name.replace("\\", "/")
                parts = PurePosixPath(norm_name).parts
                if ".." in parts:
                    raise ValueError(f"Unsafe zip member traversal: {name!r}")
                if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                    raise ValueError(f"Unsafe symlink zip member: {name!r}")
                target = os.path.realpath(os.path.join(dest_real, norm_name))
                if os.path.commonpath([dest_real, target]) != dest_real:
                    raise ValueError(f"Zip member escapes destination: {name!r}")
            zf.extractall(destination, members=members)


def verify_archive_purity(archive_path: Path, *, wasi: bool, root_dir: str) -> None:
    """Assert that the produced release archive contains zero Python/JS/script endpoints."""
    prefix = f"{root_dir}/" if root_dir else ""
    if is_tar_gz(archive_path):
        with tarfile.open(archive_path, "r:gz") as tf:
            names = [m.name for m in tf.getmembers() if m.isfile()]
    else:
        with zipfile.ZipFile(archive_path) as zf:
            names = [n for n in zf.namelist() if not n.endswith("/")]
    for full in names:
        rel = full[len(prefix):] if prefix and full.startswith(prefix) else full
        lower = rel.lower()
        if rel.startswith("scripts/"):
            raise RuntimeError(f"release archive must not bundle scripts/: found {full}")
        if not wasi and lower.endswith(FORBIDDEN_ARCHIVE_SUFFIXES):
            raise RuntimeError(f"native release archive must not contain non-Dew endpoint {full}")
        if wasi and lower.endswith((".py", ".pyc", ".pyo", ".cmd", ".bat")):
            raise RuntimeError(f"WASI release archive must not contain Python/script file {full}")


def expected_stdlib_lean_paths() -> list[str]:
    lean_root = ROOT / "stdlib" / "lean"
    if not lean_root.is_dir():
        return []
    return [
        path.relative_to(ROOT).as_posix()
        for path in sorted(lean_root.rglob("*.lean"))
        if path.is_file()
    ]


def verify_archive_stdlib_lean(archive_path: Path, *, root_dir: str) -> None:
    """Assert that every bundled stdlib/lean/*.lean source is present in the archive."""
    expected_rel = expected_stdlib_lean_paths()
    if not expected_rel:
        raise RuntimeError(f"no bundled Lean stdlib sources found under {ROOT / 'stdlib' / 'lean'}")
    norm_root = root_dir.strip("/")
    prefix = f"{norm_root}/" if norm_root else ""
    if is_tar_gz(archive_path):
        with tarfile.open(archive_path, "r:gz") as tf:
            archived = {m.name for m in tf.getmembers() if m.isfile() and m.size > 0}
    else:
        with zipfile.ZipFile(archive_path) as zf:
            archived = {info.filename for info in zf.infolist() if not info.is_dir() and info.file_size > 0}
    missing = [rel for rel in expected_rel if f"{prefix}{rel}" not in archived]
    if missing:
        preview = ", ".join(missing[:5])
        more = f" (+{len(missing) - 5} more)" if len(missing) > 5 else ""
        raise RuntimeError(
            f"release archive is missing {len(missing)}/{len(expected_rel)} stdlib/lean sources: "
            f"{preview}{more}"
        )


def add_runtime_and_stdlib(archive: ArchiveWriter) -> None:
    for rel in (ROOT / "skills/manifest.txt").read_text(encoding="utf-8").splitlines():
        archive.add_bytes(rel, (ROOT / rel).read_bytes(), 0o644)
    for path in sorted((ROOT / "runtime").rglob("*")):
        if path.is_file() and (path.name == "NOTICE.md" or path.suffix in RUNTIME_SUFFIXES):
            archive.add_bytes(path.relative_to(ROOT).as_posix(), path.read_bytes(), 0o644)
    for path in sorted((ROOT / "stdlib").rglob("*")):
        if path.is_file() and path.suffix in STDLIB_SUFFIXES:
            archive.add_bytes(path.relative_to(ROOT).as_posix(), path.read_bytes(), 0o644)
    stdlib_manifest = ROOT / "stdlib" / "manifest.json"
    if not stdlib_manifest.is_file():
        raise FileNotFoundError(f"Missing stdlib manifest: {stdlib_manifest}")
    archive.add_bytes("stdlib/manifest.json", stdlib_manifest.read_bytes(), 0o644)
    if not expected_stdlib_lean_paths():
        raise FileNotFoundError(f"Missing bundled Lean stdlib sources under {ROOT / 'stdlib' / 'lean'}")


def add_native_cli(
    archive: ArchiveWriter,
    windows: bool,
    native_cli: Path,
    *,
    allow_missing_dewpkg: bool = False,
    skip_names: set[str] | frozenset[str] = frozenset(),
) -> None:
    suffix = ".exe" if windows else ""
    cli_path = native_cli.resolve(strict=True)
    cli_name = f"dew{suffix}"
    if cli_name not in skip_names:
        cli_bytes = cli_path.read_bytes()
        assert_native_executable(cli_path, cli_bytes)
        archive.add_bytes(cli_name, cli_bytes, 0o755)

    tool_dir = cli_path.parent
    for tool in TOOL_BINARIES:
        tool_name = f"{tool}{suffix}"
        if tool_name in skip_names:
            continue
        cand = tool_dir / tool_name
        if tool in REQUIRED_TOOLS and not cand.is_file():
            raise ValueError(f"native CLI package requires compiled binary {cand}")
        if tool == "dewpkg" and not windows and not allow_missing_dewpkg and not cand.is_file():
            raise ValueError(f"native CLI package requires compiled binary {cand}")
        if cand.is_file():
            data = cand.read_bytes()
            assert_native_executable(cand, data)
            archive.add_bytes(tool_name, data, 0o755)
    add_runtime_and_stdlib(archive)


def smoke_cli_project(cli_cmd, windows: bool) -> None:
    clean_env = {
        k: v for k, v in os.environ.items()
        if k.upper() not in ("DEWLINK", "DEW_ROOT", "DEW_STDLIB_DIR", "DEW_INSTALL_DIR", "LEAN_PATH", "DEW_LEAN_CACHE_DIR")
    }
    with tempfile.TemporaryDirectory(prefix="dew-user-project-") as directory:
        project = Path(directory)
        source = project / "hello.dew"
        example = 'pub fn main()->U32 {42}\n\ntest "answer" {assert(main()==42)}\n'
        source.write_text(example, encoding="ascii")
        subprocess.run((*cli_cmd, "fmt", source.name), cwd=project, env=clean_env, check=True, timeout=60)
        if source.read_text(encoding="ascii") == example:
            raise RuntimeError("packaged formatter left the unformatted example unchanged")
        subprocess.run((*cli_cmd, "fmt", "--check", source.name), cwd=project, env=clean_env, check=True, timeout=60)
        tests = subprocess.check_output((*cli_cmd, "test", source.name), cwd=project, env=clean_env, timeout=120)
        if b"1 passed, 0 failed" not in tests:
            raise RuntimeError(f"packaged test runner did not run the example: {tests!r}")
        binary = project / ("hello.exe" if windows else "hello")
        subprocess.run((*cli_cmd, "build", "-o", binary.name, source.name), cwd=project, env=clean_env, check=True, timeout=120)
        if subprocess.run((binary,), cwd=project, env=clean_env, timeout=30).returncode != 42:
            raise RuntimeError("packaged native example did not return 42")
        # Also verify out-of-the-box stdlib auto-resolution from the installed archive
        stdlib_src = project / "greet.dew"
        stdlib_src.write_text('pub fn main() -> I32 {\n    write_ln("hello-stdlib");\n    0\n}\n', encoding="ascii")
        greet_bin = project / ("greet.exe" if windows else "greet")
        subprocess.run((*cli_cmd, "build", "-o", greet_bin.name, stdlib_src.name), cwd=project, env=clean_env, check=True, timeout=120)
        greet_out = subprocess.check_output((greet_bin,), cwd=project, env=clean_env, timeout=30)
        if b"hello-stdlib" not in greet_out:
            raise RuntimeError(f"packaged stdlib auto-resolution binary produced unexpected output: {greet_out!r}")
        # Verify out-of-the-box stdlib/lean auto-resolution from the installed archive
        lean_src = project / "hashmap_smoke.lean"
        lean_src.write_text(
            "import Std.Data.HashMap\n"
            "def foo (h d : UInt64) : UInt64 := Std.HashMap.bucketIndex h d\n",
            encoding="ascii",
        )
        lean_res = subprocess.run(
            (*cli_cmd, "lean", "--prove-strict", lean_src.name),
            cwd=project,
            env=clean_env,
            capture_output=True,
            timeout=120,
        )
        if lean_res.returncode != 0:
            raise RuntimeError(
                f"packaged dew lean --prove-strict stdlib/lean smoke failed ({lean_res.returncode}): "
                f"stdout={lean_res.stdout.decode('utf-8', 'replace')!r} "
                f"stderr={lean_res.stderr.decode('utf-8', 'replace')!r}"
            )


def package(args) -> None:
    compiler = args.compiler.resolve(strict=True)
    output = args.output.resolve()
    if output == compiler or (output.exists() and output.samefile(compiler)):
        raise ValueError("package output aliases the compiler")
    tar_gz = is_tar_gz(output)
    root_dir = (args.root_dir or "").strip("/")
    name = "dewdrop.wasm" if args.wasi else "dewdrop.exe" if args.windows else "dewdrop"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dewdrop-package-", dir=output.parent) as directory:
        work = Path(directory)
        pending = work / ("package.tar.gz" if tar_gz else "package.zip")
        with ArchiveWriter(pending, tar_gz=tar_gz, root_dir=root_dir) as archive:
            compiler_bytes = compiler.read_bytes()
            if not args.wasi:
                assert_native_executable(compiler, compiler_bytes)
            archive.add_bytes(name, compiler_bytes, 0o755)
            archive.add_bytes("LICENSE", (ROOT / "LICENSE").read_bytes(), 0o644)
            if args.wasi:
                if args.wasi_bundle:
                    bundle = args.wasi_bundle.resolve(strict=True)
                    for extra_wasm in ("dew-language.wasm", "dewbug.wasm"):
                        cand = bundle / extra_wasm
                        if cand.is_file():
                            archive.add_bytes(extra_wasm, cand.read_bytes(), 0o644)
                    add_runtime_and_stdlib(archive)
            else:
                explicit_names: set[str] = set()
                pkg_name = "dewpkg.exe" if args.windows else "dewpkg"
                if args.dewpkg:
                    pkg_path = args.dewpkg.resolve(strict=True)
                    pkg_bytes = pkg_path.read_bytes()
                    assert_native_executable(pkg_path, pkg_bytes)
                    archive.add_bytes(pkg_name, pkg_bytes, 0o755)
                    explicit_names.add(pkg_name)
                for extra_bin in args.extra_bin:
                    extra_path = extra_bin.resolve(strict=True)
                    extra_bytes = extra_path.read_bytes()
                    assert_native_executable(extra_path, extra_bytes)
                    archive.add_bytes(extra_path.name, extra_bytes, 0o755)
                    explicit_names.add(extra_path.name)
                add_native_cli(
                    archive,
                    args.windows,
                    args.native_cli,
                    allow_missing_dewpkg=args.allow_missing_dewpkg,
                    skip_names=explicit_names,
                )

        verify_archive_purity(pending, wasi=args.wasi, root_dir=root_dir)
        if not args.wasi or args.wasi_bundle:
            verify_archive_stdlib_lean(pending, root_dir=root_dir)

        extracted_base = work / "extracted"
        extract_archive(pending, extracted_base)
        extracted = extracted_base / root_dir if root_dir else extracted_base
        if not (extracted / "LICENSE").is_file():
            raise RuntimeError("packaged archive is missing LICENSE")

        binary = extracted / name
        binary.chmod(0o755)
        source = extracted / "smoke.dew"
        source.write_text("pub fn main() -> U32 { 42 }\n", encoding="ascii")
        if args.wasi:
            command = (args.wasmtime, "run", "-W", "multi-memory=y", "--dir=.", binary, source.name)
        else:
            command = (*args.launcher, binary, "--target=wasm32-wasi", source)
        result = subprocess.run(command, cwd=extracted, capture_output=True, timeout=60)
        if result.returncode or result.stderr:
            raise RuntimeError(f"packaged compiler smoke failed with status {result.returncode}: {result.stderr!r}")
        wasm = result.stdout
        if not wasm.startswith(b"\0asm\x01\0\0\0"):
            raise RuntimeError("packaged compiler smoke did not emit WebAssembly")

        if not args.wasi:
            exe_suffix = ".exe" if args.windows else ""
            installer = extracted / f"dewpkg{exe_suffix}"
            if installer.is_file():
                installer.chmod(0o755)
                subprocess.run((*args.launcher, installer, "--help"), cwd=work, stdout=subprocess.DEVNULL,
                               timeout=30, check=True)
            cli = extracted / f"dew{exe_suffix}"
            cli.chmod(0o755)
            for tool in TOOL_BINARIES:
                tpath = extracted / f"{tool}{exe_suffix}"
                if tpath.is_file():
                    tpath.chmod(0o755)
            cli_cmd = (*args.launcher, cli)
            if args.launcher:
                # Under user-mode emulation (e.g. qemu-riscv64 without binfmt_misc),
                # `dew test`/`dew bench` cannot execve a foreign-arch sibling binary
                # directly; verify each packaged binary under the launcher instead.
                checks = [
                    ((*cli_cmd, "--help"), b"usage: dew", "dew --help"),
                    ((*cli_cmd, "build", "--help"), b"usage: dew build", "dew build --help"),
                ]
                for tool, expected in (
                    ("dewtest", b"usage: dew test"),
                    ("dewbench", b"usage: dew bench"),
                    ("dewfmt", b"usage:"),
                    ("dewlink", b"usage:"),
                    ("dewdis", b"usage: dewdis"),
                ):
                    tpath = extracted / f"{tool}{exe_suffix}"
                    if tpath.is_file():
                        checks.append(((*args.launcher, tpath, "--help"), expected, f"{tool} --help"))
                for cmd, expected, label in checks:
                    result = subprocess.run(cmd, cwd=work, capture_output=True, timeout=60)
                    if result.returncode or result.stderr or expected not in result.stdout:
                        raise RuntimeError(f"packaged {label} failed with status {result.returncode}: "
                                           f"{result.stderr!r}")
            else:
                for subcmd, expected in (
                    (("--help",), b"usage: dew"),
                    (("test", "--help"), b"usage: dew test"),
                    (("bench", "--help"), b"usage: dew bench"),
                    (("build", "--help"), b"usage: dew build"),
                ):
                    result = subprocess.run((*cli_cmd, *subcmd), cwd=work,
                                            capture_output=True, timeout=60)
                    if result.returncode or result.stderr or expected not in result.stdout:
                        raise RuntimeError(f"packaged dew {' '.join(subcmd)} failed with status {result.returncode}: "
                                           f"{result.stderr!r}")
                dis_bin = extracted / f"dewdis{exe_suffix}"
                if dis_bin.is_file():
                    dis_bin.chmod(0o755)
                    dis_res = subprocess.run((dis_bin, "--help"), cwd=work, capture_output=True, timeout=30)
                    if dis_res.returncode or dis_res.stderr or b"usage: dewdis" not in dis_res.stdout:
                        raise RuntimeError(f"packaged dewdis --help failed with status {dis_res.returncode}: "
                                           f"{dis_res.stderr!r}")
                    dis_wasm = work / "smoke-dis.wasm"
                    dis_wasm.write_bytes(wasm)
                    wat_res = subprocess.run((dis_bin, dis_wasm), cwd=work, capture_output=True, timeout=30)
                    if (
                        wat_res.returncode
                        or wat_res.stderr
                        or b"(module" not in wat_res.stdout
                        or b'(export "main"' not in wat_res.stdout
                    ):
                        raise RuntimeError(f"packaged dewdis wasm smoke failed with status {wat_res.returncode}: "
                                           f"{wat_res.stderr!r}")
                smoke_cli_project(cli_cmd, args.windows)

        pending.replace(output)
        if args.sha256:
            digest = hashlib.sha256(output.read_bytes()).hexdigest()
            output.with_name(f"{output.name}.sha256").write_text(f"{digest}  {output.name}\n", encoding="utf-8")
    print(f"Built and smoke-tested {output}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("output", type=Path)
    format_ = parser.add_mutually_exclusive_group()
    format_.add_argument("--wasi", action="store_true")
    format_.add_argument("--windows", action="store_true")
    parser.add_argument("--root-dir", default="",
                        help="optional top-level directory prefix inside the archive (e.g. dewdrop-linux-x86_64)")
    parser.add_argument("--wasi-bundle", type=Path,
                        help="with --wasi, also bundle dew-language.wasm, dewbug.wasm, runtime/, and stdlib/")
    parser.add_argument("--native-cli", type=Path,
                        help="path to the compiled native Dew CLI binary (`dew` / `dew.exe`) and sibling tools")
    parser.add_argument("--allow-missing-dewpkg", action="store_true",
                        help="do not fail when dewpkg is absent (for cross-arch Linux, macOS, or Windows builds)")
    parser.add_argument("--extra-bin", type=Path, action="append", default=[],
                        help="additional compiled executable binary to include at the package root (repeatable)")
    parser.add_argument("--dewpkg", type=Path, help="prebuilt dewpkg for the target platform")
    parser.add_argument("--sha256", action="store_true",
                        help="write a <output>.sha256 checksum file alongside the archive")
    parser.add_argument("--wasmtime", default="wasmtime")
    parser.add_argument("--launcher", action="append", default=[], help="native emulator command prefix")
    args = parser.parse_args()
    if args.wasi_bundle and not args.wasi:
        parser.error("--wasi-bundle requires --wasi")
    if not args.wasi and args.native_cli is None:
        parser.error("--native-cli is required for native packages (Python CLI packaging has been removed)")
    package(args)


if __name__ == "__main__":
    main()
