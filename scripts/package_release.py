"""Archive a Dewdrop compiler (.zip or .tar.gz) and smoke-test the unpacked package."""

import argparse
import ast
import gzip
import hashlib
import io
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
DEBUG_TOOL_PATHS = (
    "debugger", "editors/vscode", "fixtures/debug", "fixtures/scoped-task-probe.dew", "fixtures/checked/task-records.c",
    "fixtures/checked/task-records.dew", "runtime", "scripts", "docs/dew-debugger.md", "docs/debugging*.md",
    "docs/dewbug.md",
)
WINDOWS_SERVER_FILES = ("lldb-server.exe", "LLVM-LICENSE.txt", "MinGW-w64-LICENSE.txt", "MinGW-w64-runtime-LICENSE.txt")
CLI_MODULES = (
    "bench_dew", "build_self_host", "checked_runtime", "cli_common", "codeview", "debug_runtime_layout", "dew_debug_types",
    "dwarf_elf", "dwarf_macho", "link_checked_desktop", "link_native", "link_wasm", "link_wasm_js",
    "native_link", "package_link", "self_host_matrix", "stdlib_resolve", "test_dew", "wasm_debug", "windows_unwind",
)
TOOL_BINARIES = ("dewlink", "dewfmt", "dewbug", "dewtest", "dewbench", "dewdis", "dewpkg")
RUNTIME_SUFFIXES = (".dew", ".S", ".inc", ".def", ".wat", ".txt", ".wit", ".json")


def is_tar_gz(path: Path) -> bool:
    name = path.name.lower()
    return name.endswith(".tar.gz") or name.endswith(".tgz")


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
        with tarfile.open(archive_path, "r:gz") as tf:
            tf.extractall(destination, filter="data")
    else:
        with zipfile.ZipFile(archive_path) as zf:
            zf.extractall(destination)


def cli_module_closure():
    scripts = {p.stem: p for p in (ROOT / "scripts").glob("*.py")}
    discovered = set(CLI_MODULES)
    queue = [ROOT / "dew", *(scripts[m] for m in CLI_MODULES if m in scripts)]
    visited = set()
    while queue:
        path = queue.pop()
        if path in visited:
            continue
        visited.add(path)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            for name in names:
                if name in scripts and name not in discovered:
                    discovered.add(name)
                    queue.append(scripts[name])
    return sorted(discovered)


def add_runtime_and_stdlib(archive: ArchiveWriter) -> None:
    for path in sorted((ROOT / "runtime").rglob("*")):
        if path.is_file() and (path.name == "NOTICE.md" or path.suffix in RUNTIME_SUFFIXES):
            archive.add_bytes(path.relative_to(ROOT).as_posix(), path.read_bytes(), 0o644)
    for path in sorted((ROOT / "stdlib").glob("*.dew")):
        archive.add_bytes(path.relative_to(ROOT).as_posix(), path.read_bytes(), 0o644)
    stdlib_manifest = ROOT / "stdlib" / "manifest.json"
    if not stdlib_manifest.is_file():
        raise FileNotFoundError(f"Missing stdlib manifest: {stdlib_manifest}")
    archive.add_bytes("stdlib/manifest.json", stdlib_manifest.read_bytes(), 0o644)


def add_debug_tools(archive: ArchiveWriter) -> None:
    names = subprocess.check_output(("git", "ls-files", "-z", "--", *DEBUG_TOOL_PATHS), cwd=ROOT)
    for name in sorted(os.fsdecode(item) for item in names.split(b"\0") if item):
        archive.add_bytes(name, (ROOT / name).read_bytes(), 0o644)


def add_cli(archive: ArchiveWriter, windows: bool, *, native_cli=None, allow_missing_dewpkg: bool = False) -> None:
    suffix = ".exe" if windows else ""
    if native_cli is not None:
        archive.add_bytes(f"dew{suffix}", native_cli.read_bytes(), 0o755)
        tool_dir = native_cli.resolve().parent
        for tool in TOOL_BINARIES:
            cand = tool_dir / f"{tool}{suffix}"
            if tool == "dewfmt" and not windows and not cand.is_file():
                raise ValueError(f"native CLI package requires {cand}")
            if tool == "dewpkg" and not windows and not allow_missing_dewpkg and not cand.is_file():
                raise ValueError(f"native CLI package requires {cand}")
            if cand.is_file():
                archive.add_bytes(f"{tool}{suffix}", cand.read_bytes(), 0o755)
    else:
        archive.add_bytes("dew", (ROOT / "dew").read_bytes(), 0o755)
        if windows:
            archive.add_bytes("dew.cmd", b'@echo off\r\npython "%~dp0dew" %*\r\n', 0o755)
        for module in cli_module_closure():
            path = f"scripts/{module}.py"
            archive.add_bytes(path, (ROOT / path).read_bytes(), 0o644)
        archive.add_bytes("scripts/dewbug_runtime.dew", (ROOT / "dewbug/src/runtime.dew").read_bytes(), 0o644)
    add_runtime_and_stdlib(archive)


def add_formatter(archive: ArchiveWriter, args, compiler: Path, work: Path) -> None:
    from self_host_matrix import native_host_arch

    if sys.platform.startswith("linux") and not (args.windows or args.launcher or args.formatter_bundle):
        from build_fmt import build_fmt
        formatter = work / "dewfmt"
        build_fmt(formatter, compiler, native_host_arch())
        archive.add_bytes("dewfmt", formatter.read_bytes(), 0o755)
        return

    bundle = args.formatter_bundle
    if bundle is None:
        from build_language_service import build
        bundle = work / "formatter"
        # With an emulator the packaged compiler need not be executable on the build host.
        build(bundle / "dew-language.mjs", validate=False, compiler=None if args.launcher else compiler)
    server = "editors/vscode/server"
    for name in ("dew-language.mjs", "dew-language.wasm"):
        archive.add_bytes(f"{server}/{name}", (bundle / name).read_bytes(), 0o644)
    for name in ("dewdrop.wasm",):
        extra = bundle / name
        if extra.exists():
            archive.add_bytes(f"{server}/{name}", extra.read_bytes(), 0o644)
    for name in ("lsp.mjs", "dew-metadata.mjs", "fmt-cli.mjs", "dewdrop-wasm.mjs", "stdlib-resolve.mjs"):
        src_file = ROOT / server / name
        if src_file.exists():
            archive.add_bytes(f"{server}/{name}", src_file.read_bytes(), 0o644)


def smoke_cli_project(cli_cmd, windows: bool) -> None:
    with tempfile.TemporaryDirectory(prefix="dew-user-project-") as directory:
        project = Path(directory)
        source = project / "hello.dew"
        example = 'pub fn main()->U32 {42}\n\ntest "answer" {assert(main()==42)}\n'
        source.write_text(example, encoding="ascii")
        subprocess.run((*cli_cmd, "fmt", source.name), cwd=project, check=True, timeout=60)
        if source.read_text(encoding="ascii") == example:
            raise RuntimeError("packaged formatter left the unformatted example unchanged")
        subprocess.run((*cli_cmd, "fmt", "--check", source.name), cwd=project, check=True, timeout=60)
        tests = subprocess.check_output((*cli_cmd, "test", source.name), cwd=project, timeout=120)
        if b"1 passed, 0 failed" not in tests:
            raise RuntimeError(f"packaged test runner did not run the example: {tests!r}")
        binary = project / ("hello.exe" if windows else "hello")
        subprocess.run((*cli_cmd, "build", "-o", binary.name, source.name), cwd=project, check=True, timeout=120)
        if subprocess.run((binary,), cwd=project, timeout=30).returncode != 42:
            raise RuntimeError("packaged native example did not return 42")
        # Also verify out-of-the-box stdlib auto-resolution from the installed archive
        stdlib_src = project / "greet.dew"
        stdlib_src.write_text('pub fn main() -> I32 {\n    write_ln("hello-stdlib");\n    0\n}\n', encoding="ascii")
        greet_bin = project / ("greet.exe" if windows else "greet")
        subprocess.run((*cli_cmd, "build", "-o", greet_bin.name, stdlib_src.name), cwd=project, check=True, timeout=120)
        greet_out = subprocess.check_output((greet_bin,), cwd=project, timeout=30)
        if b"hello-stdlib" not in greet_out:
            raise RuntimeError(f"packaged stdlib auto-resolution binary produced unexpected output: {greet_out!r}")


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
            archive.add_bytes(name, compiler.read_bytes(), 0o755)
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
                add_cli(
                    archive,
                    args.windows,
                    native_cli=args.native_cli,
                    allow_missing_dewpkg=args.allow_missing_dewpkg,
                )
                pkg_name = "dewpkg.exe" if args.windows else "dewpkg"
                if args.dewpkg:
                    archive.add_bytes(pkg_name, args.dewpkg.read_bytes(), 0o755)
                elif (
                    sys.platform.startswith("linux")
                    and not (args.windows or args.native_cli or args.launcher or args.allow_missing_dewpkg)
                    and args.compiler_kind == "dew"
                ):
                    from self_host_matrix import native_host_arch
                    platform = f"linux-{native_host_arch()}"
                    sources = (ROOT / "tooling/dewpkg/sources.txt").read_text().splitlines()
                    obj = work / "dewpkg.o"
                    with obj.open("wb") as stream:
                        subprocess.run([compiler, f"-Dtarget={native_host_arch()}", "-Dos=linux", *sources],
                                       cwd=ROOT, stdout=stream, check=True)
                    tool = work / pkg_name
                    subprocess.run([sys.executable, ROOT / "scripts/link_native.py", platform, obj, tool,
                                    "--host-tls", "--allow-extern", "libc", "--runtime-dew", compiler], check=True)
                    subprocess.run(["strip", "-s", tool], check=True)
                    archive.add_bytes(pkg_name, tool.read_bytes(), 0o755)
                for extra_bin in args.extra_bin:
                    extra_path = extra_bin.resolve(strict=True)
                    archive.add_bytes(extra_path.name, extra_path.read_bytes(), 0o755)
                if args.native_cli is None and args.compiler_kind == "dew":
                    add_formatter(archive, args, compiler, work)
            if args.with_debug_tools:
                add_debug_tools(archive)
            if args.windows_debug_server:
                for filename in WINDOWS_SERVER_FILES:
                    path = args.windows_debug_server / filename
                    archive.add_bytes(f"debugger/llvm/{filename}", path.read_bytes(), 0o644)

        extracted_base = work / "extracted"
        extract_archive(pending, extracted_base)
        extracted = extracted_base / root_dir if root_dir else extracted_base
        if not (extracted / "LICENSE").is_file():
            raise RuntimeError("packaged archive is missing LICENSE")

        binary = extracted / name
        binary.chmod(0o755)
        source = extracted / "smoke.dew"
        source.write_text("pub fn main() -> U32 { 42 }\n", encoding="ascii")
        artifact = extracted / "smoke.wasm"
        if args.wasi:
            command = (args.wasmtime, "run", "-W", "multi-memory=y", "--dir=.", binary, source.name)
        else:
            command = (*args.launcher, binary, "-Dtarget=wasm32-wasi", source)
        if args.compiler_kind == "bootstrap":
            command = (*command, artifact.name)
        result = subprocess.run(command, cwd=extracted, capture_output=True, timeout=60)
        if result.returncode or result.stderr:
            raise RuntimeError(f"packaged compiler smoke failed with status {result.returncode}: {result.stderr!r}")
        wasm = artifact.read_bytes() if args.compiler_kind == "bootstrap" else result.stdout
        if not wasm.startswith(b"\0asm\x01\0\0\0"):
            raise RuntimeError("packaged compiler smoke did not emit WebAssembly")
        if not args.wasi:
            installer = extracted / pkg_name
            if installer.is_file():
                installer.chmod(0o755)
                subprocess.run((*args.launcher, installer, "--help"), cwd=work, stdout=subprocess.DEVNULL,
                               timeout=30, check=True)
            suffix = ".exe" if (args.native_cli and args.windows) else ""
            cli = extracted / f"dew{suffix}"
            cli.chmod(0o755)
            formatter = extracted / "dewfmt"
            if formatter.is_file():
                formatter.chmod(0o755)
            if args.native_cli:
                for tool in TOOL_BINARIES:
                    tpath = extracted / f"{tool}{suffix}"
                    if tpath.is_file():
                        tpath.chmod(0o755)
            cli_cmd = (*args.launcher, cli) if args.native_cli else (sys.executable, cli)
            if args.native_cli and args.launcher:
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
                    tpath = extracted / f"{tool}{suffix}"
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
            if args.compiler_kind == "dew" and not args.launcher:
                exe_suffix = ".exe" if args.windows else ""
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
    parser.add_argument("--compiler-kind", choices=("dew", "bootstrap"), default="dew",
                        help="compiler driver to invoke for the package smoke test (default: dew)")
    format_ = parser.add_mutually_exclusive_group()
    format_.add_argument("--wasi", action="store_true")
    format_.add_argument("--windows", action="store_true")
    parser.add_argument("--root-dir", default="",
                        help="optional top-level directory prefix inside the archive (e.g. dewdrop-linux-x86_64)")
    parser.add_argument("--wasi-bundle", type=Path,
                        help="with --wasi, also bundle dew-language.wasm, dewbug.wasm, runtime/, and stdlib/")
    parser.add_argument("--native-cli", type=Path,
                        help="bundle a native zero-libc Dew CLI binary as `dew` instead of Python scripts")
    parser.add_argument("--allow-missing-dewpkg", action="store_true",
                        help="do not fail or auto-build dewpkg when absent (for cross-arch Linux builds)")
    parser.add_argument("--extra-bin", type=Path, action="append", default=[],
                        help="additional executable binary to include at the package root (repeatable)")
    parser.add_argument("--dewpkg", type=Path, help="prebuilt dewpkg for the target platform")
    parser.add_argument("--formatter-bundle", type=Path,
                        help="directory with the prebuilt portable dew-language.mjs and .wasm")
    parser.add_argument("--with-debug-tools", action="store_true",
                        help="include the native debugger, editor extension, runtime sources and debug fixtures")
    parser.add_argument("--windows-debug-server", type=Path,
                        help="include a Windows LLDB server built by scripts/build_windows_debug_server.sh")
    parser.add_argument("--sha256", action="store_true",
                        help="write a <output>.sha256 checksum file alongside the archive")
    parser.add_argument("--wasmtime", default="wasmtime")
    parser.add_argument("--launcher", action="append", default=[], help="native emulator command prefix")
    args = parser.parse_args()
    if args.wasi and args.with_debug_tools:
        parser.error("--with-debug-tools requires a native compiler package")
    if args.wasi_bundle and not args.wasi:
        parser.error("--wasi-bundle requires --wasi")
    if args.windows_debug_server and not (args.windows and args.with_debug_tools):
        parser.error("--windows-debug-server requires --windows and --with-debug-tools")
    package(args)


if __name__ == "__main__":
    main()
