#!/usr/bin/env python3
"""Build the zero-libc, zero-AST native streaming Dew formatter (`build/dew-fmt`)."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def assemble(src: Path, obj: Path, arch: str) -> None:
    cc = shutil.which("clang") or shutil.which("gcc")
    if not cc:
        raise SystemExit("Need clang or gcc to assemble runtime Linux stubs.")
    target_args = []
    if "clang" in Path(cc).name:
        triple = {"x86_64": "x86_64-unknown-linux-gnu", "aarch64": "aarch64-unknown-linux-gnu"}[arch]
        target_args = [f"--target={triple}"]
    subprocess.run([cc, *target_args, "-c", str(src), "-o", str(obj)], check=True)


def build_fmt(output: Path, compiler: Path, arch: str) -> None:
    if not compiler.exists():
        raise SystemExit(f"Missing {compiler}; run `just self-host` first.")
    linker = shutil.which("ld.lld") or shutil.which("ld")
    if not linker:
        raise SystemExit("Missing ld.lld / ld to link build/dew-fmt.")

    sources = [
        ROOT / "runtime" / "foundation" / "unit.dew",
        ROOT / "runtime" / "foundation" / "native_memory.dew",
        ROOT / "tooling" / "fmt" / "dew_fmt.dew",
    ]
    asm_sources = [
        ROOT / "runtime" / "linux" / f"{arch}.S",
        ROOT / "runtime" / "foundation" / "linux_syscalls.S",
        ROOT / "runtime" / "checked" / "stdlib_io_linux.S",
    ]

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dew-fmt-build-") as work_str:
        work = Path(work_str)
        fmt_obj = work / "dew_fmt.o"
        with fmt_obj.open("wb") as out_fp:
            proc = subprocess.run(
                [str(compiler), f"-Dtarget={arch}", *(str(s) for s in sources)],
                cwd=ROOT,
                stdout=out_fp,
                stderr=subprocess.PIPE,
            )
        if proc.returncode != 0 or proc.stderr:
            sys.stderr.write(proc.stderr.decode("utf-8", errors="replace"))
            raise SystemExit(f"dewdrop-dew failed ({proc.returncode})")

        objs = [fmt_obj]
        for idx, asm in enumerate(asm_sources):
            obj = work / f"asm_{idx}_{asm.stem}.o"
            assemble(asm, obj, arch)
            objs.append(obj)

        tmp_out = work / "dew-fmt"
        subprocess.run(
            [linker, "-static", "--gc-sections", "-o", str(tmp_out), *(str(o) for o in objs)],
            check=True,
        )

        readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
        if readelf:
            from native_link import check_freestanding

            check_freestanding(
                subprocess.check_output((readelf, "-l", "-d", str(tmp_out))),
                subprocess.check_output((readelf, "-sW", str(tmp_out))),
            )

        strip = shutil.which("strip")
        if strip:
            subprocess.run(
                [strip, "-s", "--strip-section-headers",
                 "--remove-section=.eh_frame", "--remove-section=.eh_frame_hdr",
                 "--remove-section=.comment", str(tmp_out)],
                check=False,
            )

        shutil.copy2(tmp_out, output)
        output.chmod(0o755)

    print(f"built zero-libc native formatter {output.relative_to(ROOT)} ({output.stat().st_size} B)")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", default="x86_64", choices=("x86_64", "aarch64"))
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "dew-fmt")
    args = parser.parse_args(argv)
    build_fmt(args.output.resolve(), args.compiler.resolve(), args.arch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
