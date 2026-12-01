"""Archive a Dewdrop compiler and smoke-test the unpacked package."""

import argparse
from pathlib import Path
import stat
import subprocess
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def add_file(archive, name, data, permissions):
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | permissions) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, data)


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
