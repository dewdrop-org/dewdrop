"""Archive a Dewdrop compiler and smoke-test the unpacked package."""

import argparse
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
CLI_MODULES = (
    "checked_runtime", "link_checked_desktop", "link_native", "link_wasm",
    "native_link", "package_link", "self_host_matrix", "test_dew",
)


def add_file(archive, name, data, permissions):
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | permissions) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, data)


def add_cli(archive, windows):
    add_file(archive, "dew", (ROOT / "dew").read_bytes(), 0o755)
    if windows:
        add_file(archive, "dew.cmd", b'@echo off\r\npython "%~dp0dew" %*\r\n', 0o755)
    for module in CLI_MODULES:
        path = f"scripts/{module}.py"
        add_file(archive, path, (ROOT / path).read_bytes(), 0o644)
    for path in sorted((ROOT / "runtime").rglob("*")):
        if path.is_file() and (path.name == "NOTICE.md" or
                               path.suffix in (".dew", ".S", ".inc", ".def", ".wat", ".txt", ".wit", ".json")):
            add_file(archive, path.relative_to(ROOT).as_posix(), path.read_bytes(), 0o644)
    for path in sorted((ROOT / "stdlib").glob("*.dew")):
        add_file(archive, path.relative_to(ROOT).as_posix(), path.read_bytes(), 0o644)


def package(args):
    compiler = args.compiler.resolve(strict=True)
    output = args.output.resolve()
    if output == compiler or (output.exists() and output.samefile(compiler)):
        raise ValueError("package output aliases the compiler")
    name = "dewdrop.wasm" if args.wasi else "dewdrop.exe" if args.windows else "dewdrop"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dewdrop-package-", dir=output.parent) as directory:
        work = Path(directory)
        pending = work / "package.zip"
        with zipfile.ZipFile(pending, "w") as archive:
            add_file(archive, name, compiler.read_bytes(), 0o755)
            add_file(archive, "LICENSE", (ROOT / "LICENSE").read_bytes(), 0o644)
            if not args.wasi:
                add_cli(archive, args.windows)
        extracted = work / "extracted"
        with zipfile.ZipFile(pending) as archive:
            archive.extractall(extracted)
        binary = extracted / name
        binary.chmod(0o755)
        source = extracted / "smoke.dew"
        source.write_text("pub fn main() -> U32 { 42 }\n", encoding="ascii")
        if args.wasi:
            command = (args.wasmtime, "run", "-W", "multi-memory=y", "--dir=.", binary, source.name)
        else:
            command = (*args.launcher, binary, "-Dtarget=wasm32-wasi", source)
        result = subprocess.run(command, cwd=extracted, capture_output=True, timeout=60)
        if result.returncode or result.stderr or not result.stdout.startswith(b"\0asm\x01\0\0\0"):
            raise RuntimeError(f"packaged compiler smoke failed with status {result.returncode}: {result.stderr!r}")
        if not args.wasi:
            cli = extracted / "dew"
            cli.chmod(0o755)
            result = subprocess.run((sys.executable, cli, "test", "--help"), cwd=work,
                                    capture_output=True, timeout=60)
            if result.returncode or result.stderr or b"usage: dew test" not in result.stdout:
                raise RuntimeError(f"packaged test command help failed with status {result.returncode}: "
                                   f"{result.stderr!r}")
        pending.replace(output)
    print(f"Built and smoke-tested {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("output", type=Path)
    format_ = parser.add_mutually_exclusive_group()
    format_.add_argument("--wasi", action="store_true")
    format_.add_argument("--windows", action="store_true")
    parser.add_argument("--wasmtime", default="wasmtime")
    parser.add_argument("--launcher", action="append", default=[], help="native emulator command prefix")
    args = parser.parse_args()
    package(args)


if __name__ == "__main__":
    main()
