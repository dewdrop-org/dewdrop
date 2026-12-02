"""Build the 100% self-hosted static zero-libc ll-dew-b DAP debugger binary."""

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
    parser.add_argument("--platform", default="linux-x86_64", choices=("linux-x86_64", "linux-aarch64"))
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--mode", default="dap", choices=("dap", "cli", "test", "inspect_elf", "live_debug"))
    parser.add_argument("--output", type=Path, default=ROOT / "build/ll-dew-b")
    args = parser.parse_args()

    arch = args.platform.split("-", 1)[1]
    sources = [ROOT / line.strip()
               for line in (ROOT / "ll-dew-b/sources.txt").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    use_host = args.mode in ("dap", "live_debug")

    with tempfile.TemporaryDirectory(prefix="ll-dew-b-build-") as directory:
        obj = Path(directory) / "ll-dew-b.o"
        flags = [f"-Dtarget={arch}", "-Dos=linux", f"-Dmode={args.mode}"]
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
        link_cmd.extend((str(obj), str(args.output)))
        subprocess.run(link_cmd, cwd=ROOT, check=True, timeout=60)
        readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
        if readelf:
            from native_link import check_freestanding
            check_freestanding(
                subprocess.check_output((readelf, "-l", "-d", str(args.output))),
                subprocess.check_output((readelf, "-sW", str(args.output))),
            )
    print(f"Built 100% self-hosted ll-dew-b ({args.platform}, mode={args.mode}): {args.output} ({args.output.stat().st_size} B static zero-libc ELF)")


if __name__ == "__main__":
    main()
