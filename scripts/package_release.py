"""Archive a Dewdrop compiler and smoke-test the unpacked package."""

import argparse
import ast
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import zipfile



ROOT = Path(__file__).resolve().parents[1]
DEBUG_TOOL_PATHS = (
    "debugger", "editors/vscode", "fixtures/debug", "fixtures/scoped-task-probe.dew", "fixtures/checked/task-records.c",
    "fixtures/checked/task-records.dew", "runtime", "scripts", "docs/dew-debugger.md", "docs/debugging*.md",
    "docs/dewbug.md",
)
WINDOWS_SERVER_FILES = ("lldb-server.exe", "LLVM-LICENSE.txt", "MinGW-w64-LICENSE.txt", "MinGW-w64-runtime-LICENSE.txt")
CLI_MODULES = (
    "bench_dew", "build_self_host", "checked_runtime", "cli_common", "codeview", "debug_runtime_layout", "dew_debug_types",
    "dwarf_elf", "dwarf_macho", "link_checked_desktop", "link_native", "link_wasm", "link_wasm_js",
    "native_link", "package_link", "self_host_matrix", "test_dew", "wasm_debug", "windows_unwind",
)


def cli_module_closure():
    scripts = {p.stem: p for p in (ROOT / "scripts").glob("*.py")}
    discovered = set(CLI_MODULES)
    queue = [ROOT / "dew", *(scripts[m] for m in CLI_MODULES if m in scripts)]
    visited = set()
    while queue:
        path = queue.pop()
        if path in visited:
            continue
        visited.add(path)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            for name in names:
                if name in scripts and name not in discovered:
                    discovered.add(name)
                    queue.append(scripts[name])
    return sorted(discovered)


def add_file(archive, name, data, permissions, seen=None):
    if seen is not None:
        if name in seen:
            return
        seen.add(name)
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | permissions) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, data)


def add_debug_tools(archive, seen):
    names = subprocess.check_output(("git", "ls-files", "-z", "--", *DEBUG_TOOL_PATHS), cwd=ROOT)
    for name in sorted(os.fsdecode(item) for item in names.split(b"\0") if item):
        add_file(archive, name, (ROOT / name).read_bytes(), 0o644, seen)


TOOL_BINARIES = ("dewlink", "dewfmt", "dewbug", "dewtest", "dewbench", "dewpkg")


def add_cli(archive, windows, seen, *, native_cli=None):
    suffix = ".exe" if windows else ""
    if native_cli is not None:
        add_file(archive, f"dew{suffix}", native_cli.read_bytes(), 0o755, seen)
        tool_dir = native_cli.resolve().parent
        for tool in TOOL_BINARIES:
            cand = tool_dir / f"{tool}{suffix}"
            if tool in ("dewfmt", "dewpkg") and not windows and not cand.is_file():
                raise ValueError(f"native CLI package requires {cand}")
            if cand.is_file():
                add_file(archive, f"{tool}{suffix}", cand.read_bytes(), 0o755, seen)
    else:
        add_file(archive, "dew", (ROOT / "dew").read_bytes(), 0o755, seen)
        if windows:
            add_file(archive, "dew.cmd", b'@echo off\r\npython "%~dp0dew" %*\r\n', 0o755, seen)
        for module in cli_module_closure():
            path = f"scripts/{module}.py"
            add_file(archive, path, (ROOT / path).read_bytes(), 0o644, seen)
    for path in sorted((ROOT / "runtime").rglob("*")):
        if path.is_file() and (path.name == "NOTICE.md" or
                               path.suffix in (".dew", ".S", ".inc", ".def", ".wat", ".txt", ".wit", ".json")):
            add_file(archive, path.relative_to(ROOT).as_posix(), path.read_bytes(), 0o644, seen)
    for path in sorted((ROOT / "stdlib").glob("*.dew")):
        add_file(archive, path.relative_to(ROOT).as_posix(), path.read_bytes(), 0o644, seen)


def add_formatter(archive, args, compiler, work, seen):
    from self_host_matrix import native_host_arch

    if sys.platform.startswith("linux") and not (args.windows or args.launcher or args.formatter_bundle):
        from build_fmt import build_fmt
        formatter = work / "dewfmt"
        build_fmt(formatter, compiler, native_host_arch())
        add_file(archive, "dewfmt", formatter.read_bytes(), 0o755, seen)
        return

    bundle = args.formatter_bundle
    if bundle is None:
        from build_language_service import build
        bundle = work / "formatter"
        # With an emulator the packaged compiler need not be executable on the build host.
        build(bundle / "dew-language.mjs", validate=False, compiler=None if args.launcher else compiler)
    server = "editors/vscode/server"
    for name in ("dew-language.mjs", "dew-language.wasm"):
        add_file(archive, f"{server}/{name}", (bundle / name).read_bytes(), 0o644, seen)
    for name in ("dewbug.mjs", "dewbug.wasm", "dewdrop.wasm"):
        extra = bundle / name
        if extra.exists():
            add_file(archive, f"{server}/{name}", extra.read_bytes(), 0o644, seen)
    for name in ("lsp.mjs", "fmt-cli.mjs", "dewdrop-wasm.mjs", "dewbug-wasm.mjs"):
        src_file = ROOT / server / name
        if src_file.exists():
            add_file(archive, f"{server}/{name}", src_file.read_bytes(), 0o644, seen)


def smoke_cli_project(cli_cmd, windows):
    with tempfile.TemporaryDirectory(prefix="dew-user-project-") as directory:
        project = Path(directory)
        source = project / "hello.dew"
        example = 'pub fn main()->U32 {42}\n\ntest "answer" {assert(main()==42)}\n'
        source.write_text(example, encoding="ascii")
        subprocess.run((*cli_cmd, "fmt", source.name), cwd=project, check=True, timeout=60)
        if source.read_text(encoding="ascii") == example:
            raise RuntimeError("packaged formatter left the unformatted example unchanged")
        subprocess.run((*cli_cmd, "fmt", "--check", source.name), cwd=project, check=True, timeout=60)
        tests = subprocess.check_output((*cli_cmd, "test", source.name), cwd=project, timeout=120)
        if b"1 passed, 0 failed" not in tests:
            raise RuntimeError(f"packaged test runner did not run the example: {tests!r}")
        binary = project / ("hello.exe" if windows else "hello")
        subprocess.run((*cli_cmd, "build", "-o", binary.name, source.name), cwd=project, check=True, timeout=120)
        if subprocess.run((binary,), cwd=project, timeout=30).returncode != 42:
            raise RuntimeError("packaged native example did not return 42")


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
        seen = set()
        with zipfile.ZipFile(pending, "w") as archive:
            add_file(archive, name, compiler.read_bytes(), 0o755, seen)
            add_file(archive, "LICENSE", (ROOT / "LICENSE").read_bytes(), 0o644, seen)
            if not args.wasi:
                add_cli(archive, args.windows, seen, native_cli=args.native_cli)
                pkg_name = "dewpkg.exe" if args.windows else "dewpkg"
                if args.dewpkg:
                    add_file(archive, pkg_name, args.dewpkg.read_bytes(), 0o755, seen)
                elif sys.platform.startswith("linux") and not (args.windows or args.native_cli or args.launcher) and args.compiler_kind == "dew":
                    from self_host_matrix import native_host_arch
                    platform = f"linux-{native_host_arch()}"
                    sources = (ROOT / "tooling/dewpkg/sources.txt").read_text().splitlines()
                    obj = work / "dewpkg.o"
                    with obj.open("wb") as stream:
                        subprocess.run([compiler, f"-Dtarget={native_host_arch()}", "-Dos=linux", *sources],
                                       cwd=ROOT, stdout=stream, check=True)
                    tool = work / pkg_name
                    subprocess.run([sys.executable, ROOT / "scripts/link_native.py", platform, obj, tool,
                                    "--host-tls", "--allow-extern", "libc", "--runtime-dew", compiler], check=True)
                    subprocess.run(["strip", "-s", tool], check=True)
                    add_file(archive, pkg_name, tool.read_bytes(), 0o755, seen)
                if args.native_cli is None and args.compiler_kind == "dew":
                    add_formatter(archive, args, compiler, work, seen)
            if args.with_debug_tools:
                add_debug_tools(archive, seen)
            if args.windows_debug_server:
                for filename in WINDOWS_SERVER_FILES:
                    path = args.windows_debug_server / filename
                    add_file(archive, f"debugger/llvm/{filename}", path.read_bytes(), 0o644, seen)
        extracted = work / "extracted"
        with zipfile.ZipFile(pending) as archive:
            archive.extractall(extracted)
        binary = extracted / name
        binary.chmod(0o755)
        source = extracted / "smoke.dew"
        source.write_text("pub fn main() -> U32 { 42 }\n", encoding="ascii")
        artifact = extracted / "smoke.wasm"
        if args.wasi:
            command = (args.wasmtime, "run", "-W", "multi-memory=y", "--dir=.", binary, source.name)
        else:
            command = (*args.launcher, binary, "-Dtarget=wasm32-wasi", source)
        if args.compiler_kind == "bootstrap":
            command = (*command, artifact.name)
        result = subprocess.run(command, cwd=extracted, capture_output=True, timeout=60)
        if result.returncode or result.stderr:
            raise RuntimeError(f"packaged compiler smoke failed with status {result.returncode}: {result.stderr!r}")
        wasm = artifact.read_bytes() if args.compiler_kind == "bootstrap" else result.stdout
        if not wasm.startswith(b"\0asm\x01\0\0\0"):
            raise RuntimeError("packaged compiler smoke did not emit WebAssembly")
        if not args.wasi:
            installer = extracted / pkg_name
            if installer.is_file():
                installer.chmod(0o755)
                subprocess.run((*args.launcher, installer, "--help"), cwd=work, stdout=subprocess.DEVNULL,
                               timeout=30, check=True)
            suffix = ".exe" if (args.native_cli and args.windows) else ""
            cli = extracted / f"dew{suffix}"
            cli.chmod(0o755)
            formatter = extracted / "dewfmt"
            if formatter.is_file():
                formatter.chmod(0o755)
            if args.native_cli:
                for tool in TOOL_BINARIES:
                    tpath = extracted / f"{tool}{suffix}"
                    if tpath.is_file():
                        tpath.chmod(0o755)
            cli_cmd = (cli,) if args.native_cli else (sys.executable, cli)
            for subcmd, expected in (
                (("--help",), b"usage: dew"),
                (("test", "--help"), b"usage: dew test"),
                (("bench", "--help"), b"usage: dew bench"),
                (("build", "--help"), b"usage: dew build"),
            ):
                result = subprocess.run((*cli_cmd, *subcmd), cwd=work,
                                        capture_output=True, timeout=60)
                if result.returncode or result.stderr or expected not in result.stdout:
                    raise RuntimeError(f"packaged dew {' '.join(subcmd)} failed with status {result.returncode}: "
                                       f"{result.stderr!r}")
            if args.compiler_kind == "dew" and not args.launcher:
                smoke_cli_project(cli_cmd, args.windows)
        pending.replace(output)
    print(f"Built and smoke-tested {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compiler-kind", choices=("dew", "bootstrap"), default="dew",
                        help="compiler driver to invoke for the package smoke test (default: dew)")
    format_ = parser.add_mutually_exclusive_group()
    format_.add_argument("--wasi", action="store_true")
    format_.add_argument("--windows", action="store_true")
    parser.add_argument("--native-cli", type=Path,
                        help="bundle a native zero-libc Dew CLI binary as `dew` instead of Python scripts")
    parser.add_argument("--dewpkg", type=Path, help="prebuilt dewpkg for the target platform")
    parser.add_argument("--formatter-bundle", type=Path,
                        help="directory with the prebuilt portable dew-language.mjs and .wasm")
    parser.add_argument("--with-debug-tools", action="store_true",
                        help="include the native debugger, editor extension, runtime sources and debug fixtures")
    parser.add_argument("--windows-debug-server", type=Path,
                        help="include a Windows LLDB server built by scripts/build_windows_debug_server.sh")
    parser.add_argument("--wasmtime", default="wasmtime")
    parser.add_argument("--launcher", action="append", default=[], help="native emulator command prefix")
    args = parser.parse_args()
    if args.wasi and args.with_debug_tools:
        parser.error("--with-debug-tools requires a native compiler package")
    if args.windows_debug_server and not (args.windows and args.with_debug_tools):
        parser.error("--windows-debug-server requires --windows and --with-debug-tools")
    package(args)


if __name__ == "__main__":
    main()
