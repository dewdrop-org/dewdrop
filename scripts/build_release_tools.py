#!/usr/bin/env python3
"""Build all standalone native Linux Dewdrop tools for a target architecture."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from native_link import dewlink_command
from self_host_matrix import native_host_arch

LINUX_TOOLS = (
    ("dewlink", "tooling/cli/sources_link.txt"),
    ("dew", "tooling/cli/sources.txt"),
    ("dewtest", "tooling/cli/sources_test.txt"),
    ("dewbench", "tooling/cli/sources_bench.txt"),
    ("dewdis", "tooling/dis/sources.txt"),
)


def read_manifest(rel_path: str) -> list[Path]:
    manifest = ROOT / rel_path
    sources: list[Path] = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        item = line.strip()
        if not item or item.startswith("#"):
            continue
        sources.append(ROOT / item)
    return sources


def elf64_has_sections(binary: Path) -> bool:
    with binary.open("rb") as f:
        hdr = f.read(64)
    if len(hdr) >= 62 and hdr[:5] == b"\x7fELF\x02":
        e_shnum = struct.unpack_from("<H", hdr, 60)[0]
        return e_shnum != 0
    return True


def strip_elf(binary: Path, *, cross: bool) -> None:
    if not elf64_has_sections(binary):
        return
    strip = shutil.which("llvm-strip") if cross else (shutil.which("strip") or shutil.which("llvm-strip"))
    if not strip:
        tool = "llvm-strip" if cross else "strip or llvm-strip"
        raise RuntimeError(f"cannot strip release binary {binary}: {tool} not found on PATH")
    args = [
        strip, "-s",
        "--remove-section=.eh_frame",
        "--remove-section=.eh_frame_hdr",
        "--remove-section=.comment",
    ]
    if "llvm-strip" not in Path(strip).name:
        args.append("--strip-section-headers")
    args.append(str(binary))
    subprocess.run(args, check=True)


def build_linux_tools(
    platform: str,
    compiler: Path,
    out_dir: Path,
    *,
    host_dew: Path | None = None,
    include_dewpkg: bool = True,
    include_dewbug: bool = True,
) -> list[Path]:
    os_name, arch = platform.split("-", 1)
    if os_name != "linux":
        raise ValueError(f"build_release_tools.py only supports linux-* platforms, got {platform}")
    cross = arch != native_host_arch()
    out_dir.mkdir(parents=True, exist_ok=True)
    built: list[Path] = []

    with tempfile.TemporaryDirectory(prefix=f"dew-release-tools-{arch}-") as work_str:
        work = Path(work_str)
        for name, manifest in LINUX_TOOLS:
            sources = read_manifest(manifest)
            obj = work / f"{name}.o"
            with obj.open("wb") as stream:
                proc = subprocess.run(
                    [str(compiler), f"--target={arch}", "--os=linux", *(str(s) for s in sources)],
                    cwd=ROOT,
                    stdout=stream,
                    stderr=subprocess.PIPE,
                )
            if proc.returncode != 0:
                sys.stderr.write(proc.stderr.decode("utf-8", errors="replace"))
                raise RuntimeError(f"compiling {name} for {platform} failed ({proc.returncode})")
            dest = out_dir / name
            subprocess.run(
                dewlink_command(platform, obj, dest, "--compiler", compiler),
                cwd=ROOT,
                check=True,
            )
            strip_elf(dest, cross=cross)
            dest.chmod(0o755)
            built.append(dest)
            print(f"built {name} ({platform}): {dest} ({dest.stat().st_size} B)")

        runner_dew = host_dew
        if runner_dew is None:
            cand = ROOT / "build" / "dew"
            if cand.is_file():
                runner_dew = cand
            elif not cross:
                runner_dew = out_dir / "dew"
            else:
                raise RuntimeError("cross build_release_tools requires --host-dew pointing to a host-executable `dew` binary")

        # Native zero-libc streaming formatter (`dewfmt`) via pure-Dew scripts/dew/build_fmt.dew
        fmt_out = out_dir / "dewfmt"
        subprocess.run(
            [
                str(runner_dew), "run", "--compiler", str(compiler),
                "@scripts/dew/std_deps.rsp", "scripts/dew/build_fmt.dew",
                "--",
                "--arch", arch,
                "--compiler", str(compiler),
                "--output", str(fmt_out),
            ],
            cwd=ROOT,
            check=True,
        )
        fmt_out.chmod(0o755)
        built.append(fmt_out)

        # Native 100% self-hosted debugger (`dewbug`) via pure-Dew scripts/dew/build_dewbug.dew
        if include_dewbug and arch in ("x86_64", "aarch64"):
            dbg_out = out_dir / "dewbug"
            subprocess.run(
                [
                    str(runner_dew), "run", "--compiler", str(compiler),
                    "@scripts/dew/std_deps.rsp", "scripts/dew/build_dewbug.dew",
                    "--",
                    "--platform", platform,
                    "--compiler", str(compiler),
                    "--output", str(dbg_out),
                ],
                cwd=ROOT,
                check=True,
            )
            # build_dewbug.dew already verifies and strips Linux ELF outputs via cli_strip_binary.
            dbg_out.chmod(0o755)
            built.append(dbg_out)

        # Native package installer (`dewpkg`, links host OpenSSL on matching Linux host)
        if include_dewpkg and not cross:
            pkg_sources = read_manifest("tooling/dewpkg/sources.txt")
            pkg_obj = work / "dewpkg.o"
            with pkg_obj.open("wb") as stream:
                proc = subprocess.run(
                    [str(compiler), f"--target={arch}", "--os=linux", *(str(s) for s in pkg_sources)],
                    cwd=ROOT,
                    stdout=stream,
                    stderr=subprocess.PIPE,
                )
            if proc.returncode != 0:
                sys.stderr.write(proc.stderr.decode("utf-8", errors="replace"))
                raise RuntimeError(f"compiling dewpkg for {platform} failed ({proc.returncode})")
            pkg_out = out_dir / "dewpkg"
            subprocess.run(
                dewlink_command(platform, pkg_obj, pkg_out,
                                "--host-tls", "--allow-extern", "libc", "--compiler", compiler),
                cwd=ROOT,
                check=True,
            )
            strip_elf(pkg_out, cross=False)
            pkg_out.chmod(0o755)
            built.append(pkg_out)
            print(f"built dewpkg ({platform}): {pkg_out} ({pkg_out.stat().st_size} B)")

    return built


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("linux-x86_64", "linux-aarch64", "linux-riscv64"))
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--host-dew", type=Path, help="host-executable native `dew` binary")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--no-dewpkg", action="store_true")
    parser.add_argument("--no-dewbug", action="store_true")
    args = parser.parse_args(argv)

    build_linux_tools(
        args.platform,
        args.compiler.resolve(strict=True),
        args.out_dir.resolve(),
        host_dew=args.host_dew.resolve(strict=True) if args.host_dew else None,
        include_dewpkg=not args.no_dewpkg,
        include_dewbug=not args.no_dewbug,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
