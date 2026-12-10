"""Build the 100% self-hosted static zero-libc dewbug DAP debugger binary."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", default="linux-x86_64",
                        choices=("linux-x86_64", "linux-aarch64", "macos-aarch64", "macos-x86_64",
                                 "windows-x86_64", "windows-aarch64"))
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--mode", default="dap", choices=("dap", "cli", "test", "inspect_elf", "live_debug"))
    parser.add_argument("--emit-macos-objects", action="store_true",
                        help="stage Mach-O objects for linking with a macOS SDK")
    parser.add_argument("--output", type=Path, default=ROOT / "build/dewbug")
    args = parser.parse_args()

    host, arch = args.platform.split("-", 1)
    sources = [ROOT / line.strip()
               for line in (ROOT / "dewbug/sources.txt").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    if args.mode == "test":
        sources.append(ROOT / "dewbug/tests/self_test.dew")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    use_host = args.mode in ("dap", "live_debug")

    with tempfile.TemporaryDirectory(prefix="dewbug-build-") as directory:
        obj = Path(directory) / "dewbug.o"
        flags = [f"-Dtarget={arch}", f"-Dos={host}", f"-Dmode={args.mode}"]
        if use_host:
            flags.append("-Ddebugger_host=true")
        with obj.open("wb") as out:
            res = subprocess.run([str(args.compiler), *flags, *(str(s) for s in sources)],
                                 cwd=ROOT, stdout=out, stderr=subprocess.PIPE, timeout=60)
        if res.returncode != 0 or res.stderr:
            raise RuntimeError(f"build/dewdrop-dew failed ({res.returncode}): {res.stderr.decode(errors='replace')}")
        link_cmd = [sys.executable, str(ROOT / "scripts/link_native.py"), args.platform,
                    "--runtime-dew", str(args.compiler)]
        if use_host:
            link_cmd.append("--debugger-host")
        if args.emit_macos_objects:
            link_cmd.append("--emit-macos-objects")
        link_cmd.extend((str(obj), str(args.output)))
        subprocess.run(link_cmd, cwd=ROOT, check=True, timeout=60)
        if host == "linux":
            readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
            if readelf:
                from native_link import check_freestanding
                check_freestanding(
                    subprocess.check_output((readelf, "-l", "-d", str(args.output))),
                    subprocess.check_output((readelf, "-sW", str(args.output))),
                )
    if args.emit_macos_objects:
        objs = sorted(args.output.glob("*.obj"))
        total = sum(p.stat().st_size for p in objs)
        print(f"Built 100% self-hosted dewbug Mach-O bundle ({args.platform}, mode={args.mode}): {args.output} ({len(objs)} objects, {total} B)")
    else:
        print(f"Built 100% self-hosted dewbug ({args.platform}, mode={args.mode}): {args.output} ({args.output.stat().st_size} B)")


if __name__ == "__main__":
    main()
