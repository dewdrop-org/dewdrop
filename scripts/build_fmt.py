#!/usr/bin/env python3
"""Build the zero-libc, zero-AST native streaming Dew formatter (`build/dewfmt`)."""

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
        triple = {
            "x86_64": "x86_64-unknown-linux-gnu",
            "aarch64": "aarch64-unknown-linux-gnu",
            "riscv64": "riscv64-unknown-linux-gnu",
        }[arch]
        target_args = [f"--target={triple}"]
        if arch == "riscv64":
            target_args.extend(["-march=rv64imafd", "-mabi=lp64d"])
    subprocess.run([cc, *target_args, "-c", str(src), "-o", str(obj)], check=True)


def build_fmt(output: Path, compiler: Path, arch: str) -> None:
    if not compiler.exists():
        raise SystemExit(f"Missing {compiler}; run `just self-host` first.")
    lld = shutil.which("lld")
    ld_lld = shutil.which("ld.lld")
    ld_cmd = [ld_lld] if ld_lld else ([lld, "-flavor", "gnu"] if lld else ([shutil.which("ld")] if shutil.which("ld") else []))
    if not ld_cmd:
        raise SystemExit("Missing lld / ld.lld / ld to link build/dewfmt.")

    sources = [
        ROOT / "runtime" / "foundation" / "unit.dew",
        ROOT / "runtime" / "foundation" / "native_memory.dew",
        ROOT / "tooling" / "common" / "syntax_lex.dew",
        ROOT / "tooling" / "fmt" / "format_core.dew",
        ROOT / "tooling" / "fmt" / "dew_fmt.dew",
    ]
    asm_sources = [
        ROOT / "runtime" / "linux" / f"{arch}.S",
        ROOT / "runtime" / "foundation" / "linux_syscalls.S",
        ROOT / "runtime" / "checked" / "stdlib_io_linux.S",
    ]

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dewfmt-build-") as work_str:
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

        tmp_out = work / "dewfmt"
        subprocess.run(
            [*ld_cmd, "-static", "--gc-sections", "-o", str(tmp_out), *(str(o) for o in objs)],
            check=True,
        )

        readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
        if readelf:
            from native_link import check_freestanding

            check_freestanding(
                subprocess.check_output((readelf, "-l", "-d", str(tmp_out))),
                subprocess.check_output((readelf, "-sW", str(tmp_out))),
            )

        strip = shutil.which("llvm-strip") or shutil.which("strip")
        if strip:
            strip_args = [
                strip, "-s",
                "--remove-section=.eh_frame", "--remove-section=.eh_frame_hdr",
                "--remove-section=.comment",
            ]
            if "llvm-strip" not in Path(strip).name:
                strip_args.append("--strip-section-headers")
            strip_args.append(str(tmp_out))
            subprocess.run(strip_args, check=False)

        shutil.copy2(tmp_out, output)
        output.chmod(0o755)

    try:
        label = output.relative_to(ROOT)
    except ValueError:
        label = output
    print(f"built zero-libc native formatter {label} ({output.stat().st_size} B)")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", default="x86_64", choices=("x86_64", "aarch64", "riscv64"))
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "dewfmt")
    args = parser.parse_args(argv)
    build_fmt(args.output.resolve(), args.compiler.resolve(), args.arch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
