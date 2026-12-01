"""Run the Dew extension in an isolated VS Code development window."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from check_debug_probe import run
from check_native_debug import SOURCES, build
from link_native import ROOT
from native_link import C_FLAGS
from self_host_matrix import native_host_arch, native_host_os


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    host, arch = native_host_os(), native_host_arch()
    windows = host == "windows"
    parser.add_argument("--code", default="code")
    parser.add_argument("--compiler", type=Path,
                        default=ROOT / ("build/dewdrop-dew.exe" if windows else "build/dewdrop-dew"))
    parser.add_argument("--timeout", type=int, default=90, help="editor timeout in seconds (default: 90)")
    parser.add_argument("--event-timeout", type=int, default=20, help="debug event timeout in seconds (default: 20)")
    args = parser.parse_args()
    if min(args.timeout, args.event_timeout) < 1:
        parser.error("--timeout and --event-timeout must be positive")
    if (host, arch) != ("windows", "x86_64") and (host not in ("linux", "macos") or arch not in ("x86_64", "aarch64")):
        parser.error("the VS Code smoke test requires Linux or macOS x86-64 or AArch64, or Windows x86-64")
    compiler = args.compiler.resolve()
    extension = ROOT / "editors/vscode"
    with tempfile.TemporaryDirectory(prefix="dewdrop-vscode-") as directory:
        scratch = Path(directory).resolve()
        workspace = scratch / "workspace"
        workspace.mkdir()
        report = scratch / "result.txt"
        source_dir = workspace / "moved sources"
        source_dir.mkdir()
        attach_source = SOURCES / "attach_wait.dew"
        (source_dir / attach_source.name).write_bytes(attach_source.read_bytes())
        provider = scratch / "attach_wait_host.o"
        triple = f"{arch}-" + {"linux": "linux-gnu", "macos": "apple-macos12", "windows": "windows-gnu"}[host]
        run(os.environ.get("CLANG", "clang"), f"--target={triple}", *C_FLAGS,
            "-c", SOURCES / "attach_wait_host.c", "-o", provider)
        attach_output = workspace / "attach"
        attach_program = attach_output
        delivery = ()
        if host != "linux":
            attach_program /= "attach.exe" if windows else "attach"
            delivery = ("--directory",)
        build(compiler, "dew", attach_output, "--debug-runtime", "inspect",
              "--debug-prefix-map", f"{SOURCES}=/dew-build/sources", "--link-object", provider, *delivery,
              sources=(attach_source,), platform=f"{host}-{arch}")
        command = (
            args.code, "--new-window", "--wait", "--disable-workspace-trust", "--skip-welcome",
            f"--user-data-dir={scratch / 'profile'}", f"--extensions-dir={scratch / 'extensions'}",
            f"--extensionDevelopmentPath={extension}", f"--extensionTestsPath={extension / 'test/smoke.js'}",
            workspace,
        )
        env = os.environ | {
            "DEW_VSCODE_REPO": str(ROOT), "DEW_VSCODE_REPORT": str(report), "DEW_VSCODE_COMPILER": str(compiler),
            "DEW_VSCODE_EVENT_TIMEOUT": str(args.event_timeout), "DEW_VSCODE_PYTHON": sys.executable,
            "DEW_VSCODE_ATTACH_PROGRAM": str(attach_program),
        }
        try:
            result = subprocess.run(command, cwd=ROOT, timeout=args.timeout, env=env, capture_output=True, text=True)
        except subprocess.TimeoutExpired as error:
            evidence = report.read_text() if report.is_file() else "VS Code test host produced no report"
            output = (error.stdout or b"") + (error.stderr or b"")
            raise AssertionError(f"{error}\n{evidence}\n{output.decode(errors='replace')}") from None
        evidence = report.read_text() if report.is_file() else "VS Code test host produced no report"
        if result.returncode or "DEW VSCODE SMOKE PASSED" not in evidence:
            raise AssertionError(f"VS Code status {result.returncode}\n{evidence}\n{result.stdout}{result.stderr}")
        print(evidence, end="")


if __name__ == "__main__":
    main()
