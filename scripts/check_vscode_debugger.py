"""Run the Dew extension in an isolated VS Code development window."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from check_native_debug import SOURCES, build
from link_native import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--code", default="code")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    extension = ROOT / "editors/vscode"
    with tempfile.TemporaryDirectory(prefix="dewdrop-vscode-") as directory:
        scratch = Path(directory)
        workspace = scratch / "workspace"
        workspace.mkdir()
        report = scratch / "result.txt"
        source_dir = workspace / "moved sources"
        source_dir.mkdir()
        (source_dir / "pause.dew").write_bytes((SOURCES / "pause.dew").read_bytes())
        build(compiler, "dew", workspace / "attach", "--debug-runtime", "inspect",
              "--debug-prefix-map", f"{SOURCES}=/dew-build/sources",
              sources=(SOURCES / "pause.dew",))
        result = subprocess.run((
            args.code, "--new-window", "--wait", "--disable-workspace-trust", "--skip-welcome",
            f"--user-data-dir={scratch / 'profile'}", f"--extensions-dir={scratch / 'extensions'}",
            f"--extensionDevelopmentPath={extension}", f"--extensionTestsPath={extension / 'test/smoke.js'}",
            workspace,
        ), cwd=ROOT, timeout=90, env=os.environ | {
            "DEW_VSCODE_REPO": str(ROOT), "DEW_VSCODE_REPORT": str(report), "DEW_VSCODE_COMPILER": str(compiler),
        }, capture_output=True, text=True)
        evidence = report.read_text() if report.is_file() else "VS Code test host produced no report"
        if result.returncode or "DEW VSCODE SMOKE PASSED" not in evidence:
            raise AssertionError(f"VS Code status {result.returncode}\n{evidence}\n{result.stdout}{result.stderr}")
        print("VS Code launch, pre-launch build, Dew breakpoint, exact watch, task selection, and mapped attach passed")


if __name__ == "__main__":
    main()
