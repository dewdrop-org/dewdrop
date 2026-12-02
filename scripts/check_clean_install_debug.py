"""Verify clean-install packaging and end-to-end debugging from an extracted release archive."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from check_debug_probe import DapClient, TIMEOUT, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()

    print("Running Phase 9 clean-install release archive check...")
    with tempfile.TemporaryDirectory(prefix="dew-clean-install-") as directory:
        root_tmp = Path(directory)
        archive_path = root_tmp / "dewdrop-debug-tools.zip"
        install_dir = root_tmp / "installed"
        user_dir = root_tmp / "user-project"
        user_dir.mkdir(parents=True)

        # 1. Build the release archive with --with-debug-tools
        subprocess.run(
            (sys.executable, str(ROOT / "scripts/package_release.py"),
             str(args.compiler.resolve()), str(archive_path), "--with-debug-tools"),
            cwd=ROOT, check=True, timeout=120,
        )

        # 2. Extract into an isolated install directory outside the git checkout
        with ZipFile(archive_path) as archive:
            expect(archive.testzip(), None)
            names = set(archive.namelist())
            for required in (
                "dewdrop", "LICENSE", "debugger/adapter.py", "debugger/protocol.py",
                "scripts/build_debug.py", "scripts/check_debug_bundle.py",
                "editors/vscode/package.json", "docs/dew-debugger.md",
            ):
                if required not in names:
                    raise AssertionError(f"clean-install archive missing required file: {required}")
            archive.extractall(install_dir)
        installed_compiler = install_dir / "dewdrop"
        installed_compiler.chmod(0o755)

        # Build a clean environment that does NOT point PYTHONPATH at the repo checkout
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        if "PYTHONPATH" in env:
            parts = [p for p in env["PYTHONPATH"].split(os.pathsep) if p and Path(p).resolve() != ROOT.resolve()]
            env["PYTHONPATH"] = os.pathsep.join(parts)

        # 3. Verify --check-engine from the extracted install directory
        engine = subprocess.run(
            (sys.executable, "-m", "debugger.adapter", "--check-engine"),
            cwd=install_dir, env=env, check=True, capture_output=True, text=True, timeout=30,
        )
        assert "lldb version 23.1.3" in engine.stdout, f"unexpected engine version: {engine.stdout!r}"
        print(f"  [ok] Extracted --check-engine: {engine.stdout.strip()}")

        # 4. Run the shipped check_debug_bundle.py from the extracted install directory
        subprocess.run(
            (sys.executable, "-u", "scripts/check_debug_bundle.py", "--compiler", "./dewdrop"),
            cwd=install_dir, env=env, check=True, timeout=180,
        )
        print("  [ok] Extracted scripts/check_debug_bundle.py passed")

        # 5. Build and debug a brand-new external user project using only the installed archive
        user_src = user_dir / "hello.dew"
        user_src.write_text(
            "fn add_pair(a: U32, b: U32) -> U32 {\n"
            "    let sum: U32 = a + b\n"
            "    sum\n"
            "}\n"
            "\n"
            "pub fn main() -> U32 {\n"
            "    let arr: Array<U32> = [10u32, 20u32, 30u32]\n"
            "    let total: U32 = add_pair(arr[0], arr[2])\n"
            "    total + 2u32\n"
            "}\n",
            encoding="utf-8",
        )
        user_bin = user_dir / "hello"
        subprocess.run(
            (sys.executable, str(install_dir / "scripts/build_debug.py"),
             "--compiler", str(installed_compiler), "--platform", "linux-x86_64",
             "--source", str(user_src), "--debug-runtime", "inspect",
             "--output", str(user_bin)),
            cwd=user_dir, env=env, check=True, timeout=60,
        )

        # Launch DAP from the extracted install_dir against the external user binary
        with subprocess.Popen(
            (sys.executable, "-m", "debugger.adapter"),
            cwd=install_dir, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        ) as proc:
            client = DapClient(proc)
            try:
                client.request("initialize", adapterID="dewdrop", linesStartAt1=True, columnsStartAt1=True)
                client.request("launch", program=str(user_bin), cwd=str(user_dir), stopOnEntry=False)
                client.event("initialized")
                bps = client.request("setBreakpoints", source={"path": str(user_src)}, breakpoints=[{"line": 8}])["breakpoints"]
                expect((bps[0]["verified"], bps[0]["line"]), (True, 8))
                client.request("configurationDone")
                stopped = client.event("stopped")
                expect(stopped["reason"], "breakpoint")
                tid = stopped["threadId"]
                frame = client.request("stackTrace", threadId=tid, levels=2)["stackFrames"][0]
                expect((Path(frame["source"]["path"]).resolve(), frame["line"]), (user_src.resolve(), 8))
                val = client.request("evaluate", expression="arr[0] + arr[2]", context="watch", frameId=frame["id"])
                expect(val["result"], "40")
                client.request("continue", threadId=tid)
                client.event("continued")
                expect(client.event("exited")["exitCode"], 42)
                client.event("terminated")
                client.request("disconnect")
            finally:
                proc.stdin.close()
                expect(proc.wait(timeout=TIMEOUT), 0)
        print("  [ok] External user project build and live DAP session passed from clean install")

    print("Phase 9 clean-install release archive check PASSED.")


if __name__ == "__main__":
    main()
