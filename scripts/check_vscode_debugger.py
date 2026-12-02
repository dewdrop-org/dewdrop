"""Run the Dew extension in an isolated VS Code development window."""

import argparse
from contextlib import suppress
import os
from pathlib import Path
import plistlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

from check_debug_probe import run
from check_dew_debugger import check_attach_wait
from check_native_debug import SOURCES, build
from link_native import ROOT
from native_link import C_FLAGS
from self_host_matrix import native_host_arch, native_host_os


PASSED = "DEW VSCODE SMOKE PASSED\n"


def macos_editor_binary(command):
    path = Path(shutil.which(command) or command).resolve()
    if path.parts[-5:] == ("Contents", "Resources", "app", "bin", "code"):
        contents = path.parents[3]
    elif path.parent.name == "MacOS" and path.parents[1].name == "Contents":
        contents = path.parents[1]
    else:
        return None
    with (contents / "Info.plist").open("rb") as manifest:
        name = plistlib.load(manifest)["CFBundleExecutable"]
    if not name or Path(name).name != name:
        raise ValueError("invalid macOS editor executable name")
    executable = contents / "MacOS" / name
    if not executable.is_file():
        raise FileNotFoundError(f"macOS editor executable is missing: {executable}")
    return executable


def wait_macos_editor(command, env, output, report, timeout):
    deadline = time.monotonic() + timeout
    # Start the packaged editor itself in a private process group. The VS Code
    # CLI can otherwise stay alive waiting for its window after the test ends.
    with subprocess.Popen(command, cwd=ROOT, env=env, stdout=output, stderr=subprocess.STDOUT,
                          start_new_session=True) as editor:
        try:
            while editor.poll() is None:
                if report.is_file() and report.read_text(encoding="utf-8").endswith(PASSED):
                    try:
                        editor.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        print("VS Code test host finished. Closing its isolated editor window.", flush=True)
                        return
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                time.sleep(min(0.1, remaining))
            if editor.returncode:
                raise subprocess.CalledProcessError(editor.returncode, command)
        finally:
            if editor.poll() is None:
                with suppress(ProcessLookupError):
                    os.killpg(editor.pid, signal.SIGTERM)
                try:
                    editor.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    with suppress(ProcessLookupError):
                        os.killpg(editor.pid, signal.SIGKILL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    host, arch = native_host_os(), native_host_arch()
    windows = host == "windows"
    parser.add_argument("--code", default="code")
    parser.add_argument("--compiler", type=Path,
                        default=ROOT / ("build/dewdrop-dew.exe" if windows else "build/dewdrop-dew"))
    parser.add_argument("--timeout", type=int, default=90, help="editor timeout in seconds (default: 90)")
    parser.add_argument("--event-timeout", type=int, default=20, help="debug event timeout in seconds (default: 20)")
    parser.add_argument("--wasmtime", type=Path, help="also replay the Wasmtime launch and build workflow on Linux x86-64")
    args = parser.parse_args()
    if min(args.timeout, args.event_timeout) < 1:
        parser.error("--timeout and --event-timeout must be positive")
    if (host, arch) != ("windows", "x86_64") and (host not in ("linux", "macos") or arch not in ("x86_64", "aarch64")):
        parser.error("the VS Code smoke test requires Linux or macOS x86-64 or AArch64, or Windows x86-64")
    if args.wasmtime and (host, arch) != ("linux", "x86_64"):
        parser.error("the Wasmtime editor replay requires Linux x86-64")
    compiler = args.compiler.resolve()
    extension = ROOT / "editors/vscode"
    with tempfile.TemporaryDirectory(prefix="dewdrop-vscode-", ignore_cleanup_errors=windows) as directory:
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
        macos_editor = macos_editor_binary(args.code) if host == "macos" else None
        launcher = ((macos_editor, "--force-disable-user-env") if macos_editor else (args.code, "--wait"))
        command = (*launcher, "--new-window", "--disable-workspace-trust", "--skip-welcome",
            f"--user-data-dir={scratch / 'profile'}", f"--extensions-dir={scratch / 'extensions'}",
            f"--extensionDevelopmentPath={extension}", f"--extensionTestsPath={extension / 'test/smoke.js'}",
            workspace,
        )
        env = os.environ | {
            "DEW_VSCODE_REPO": str(ROOT), "DEW_VSCODE_REPORT": str(report), "DEW_VSCODE_COMPILER": str(compiler),
            "DEW_VSCODE_EVENT_TIMEOUT": str(args.event_timeout), "DEW_VSCODE_PYTHON": sys.executable,
            "DEW_VSCODE_ATTACH_PROGRAM": str(attach_program),
        }
        if args.wasmtime:
            env["DEW_VSCODE_WASMTIME"] = str(args.wasmtime.resolve(strict=True))
        debugserver_log = scratch / "debugserver.log"
        if host == "macos":
            # Compare the exact editor binary in a headless session first.
            logging = {"LLDB_DEBUGSERVER_LOG_FILE": str(debugserver_log), "LLDB_DEBUGSERVER_LOG_FLAGS": "0x200e"}
            with patch.dict(os.environ, logging):
                try:
                    check_attach_wait(attach_program, (("/dew-build/sources", SOURCES.as_posix()),), pause=False)
                except (AssertionError, OSError, TimeoutError, subprocess.SubprocessError):
                    print_debugserver_log(debugserver_log)
                    raise
            print("Dew headless attach and detach of the editor fixture passed")
            debugserver_log.unlink(missing_ok=True)
            env.update(logging)
        # The editor starts descendants that can keep an output pipe open
        # after its launcher exits. A file lets the wait honor its deadline.
        with tempfile.TemporaryFile() as output:
            failed = None
            try:
                if macos_editor:
                    wait_macos_editor(command, env, output, report, args.timeout)
                else:
                    subprocess.run(command, cwd=ROOT, timeout=args.timeout, env=env, check=True,
                                   stdout=output, stderr=subprocess.STDOUT)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                failed = str(error)
            evidence = report.read_text(encoding="utf-8") if report.is_file() else "VS Code test host produced no report"
            if failed or not evidence.endswith(PASSED):
                output.seek(0)
                details = output.read().decode("utf-8", errors="replace")
                print_debugserver_log(debugserver_log)
                raise AssertionError(f"{failed or 'VS Code exited without a passing report'}\n{evidence}\n{details}")
        print(evidence, end="")


def print_debugserver_log(path):
    if path.is_file():
        print("\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-140:]), flush=True)


if __name__ == "__main__":
    main()
