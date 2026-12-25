"""Exercise Dew test declarations and the test runner."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build" / "dewdrop-dew"
CLI = ROOT / "build" / "dew"


def tool_environment():
    env = os.environ.copy()
    tool_dir = ROOT / "build"
    env["PATH"] = str(tool_dir) + os.pathsep + env.get("PATH", "")
    return env

APP = b"""pub fn main() -> U32 { 42 }
pub fn run(mode: U32) -> U32 { mode + 1 }
fn twice(value: U32) -> U32 { value * 2 }
"""


def check(work):
    app = work / "app.dew"
    app.write_bytes(APP)
    first = work / "app with tests.dew"
    first.write_bytes(APP + br'''
test "twice \x22n\x22" {
    let items: Array<U32> = [twice(21)]
    assert(items[0] == 42)
}
test "traps" { assert(false) }
#feature(extra == "yes" && runtime == "wasmtime" && target == "wasm32-wasi")
test "wasmtime" { assert(twice(5) == 10) }
#feature(extra == "yes" && runtime == "slipstream" && target == "wasm32-wasi")
test "slipstream" { assert(twice(5) == 10) }
#feature(extra == "yes" && runtime == "native" && target == "x86_64")
test "native" { assert(twice(5) == 10) }
#feature(extra == "no")
test "inactive" { missing_function() }
''')
    second = work / "more.dew"
    second.write_text('test "twice \\"n\\"" { assert(twice(3) == 6); return; }\n'
                      'test "unicode: é" { assert(main() == 42 && run(1) == 2) }\n', encoding="utf-8")
    bad = work / "bad.dew"
    bad.write_text('test "bad body" { missing_function() }\n', encoding="ascii")
    malformed = work / "malformed.dew"
    malformed.write_bytes(br'test "bad \q" {}')

    for target in ("x86_64", "wasm32-wasi"):
        flag = f"--target={target}"
        regular = subprocess.check_output((COMPILER, flag, app))
        assert subprocess.check_output((COMPILER, flag, first, second, bad)) == regular
        result = subprocess.run((COMPILER, "--test", flag, first, bad), capture_output=True)
        assert result.returncode == 1 and not result.stdout and b"bad.dew" in result.stderr, result

    configurations = [
        ("native", ()),
        ("wasmtime", ("--target=wasm32-wasi",)),
        ("wasmtime", ("--runner=wasmtime",)),
        ("wasmtime", ("--runner=wasmtime", "--target=wasm-wasi")),
        ("native", ("--runner=native",)),
        ("native", ("--target=x86_64",)),
    ]
    if shutil.which(os.environ.get("DEW_SLIPSTREAM", "slip")):
        configurations.append(("slipstream", ("--runner=slipstream", "--target=wasm-wasi")))
    def check_configuration(config):
        runtime, flags = config
        command = (COMPILER, "test", *flags, "-Fextra=yes")
        result = subprocess.run((*command, first, second), capture_output=True)
        assert result.returncode == 1, result
        assert result.stdout.decode().splitlines() == [
            'test \'twice "n"\' ... ok',
            "test 'traps' ... FAILED",
            f"test {runtime!r} ... ok",
            'test \'twice "n"\' ... ok',
            "test 'unicode: é' ... ok",
            "4 passed, 1 failed",
        ], result
        assert b"assertion failed" in result.stderr, result

        result = subprocess.run((*command, app, second), capture_output=True)
        assert (result.returncode, result.stdout.decode().splitlines()[-1]) == (0, "2 passed, 0 failed"), result

    negative_cases = (
        (("--runner=unknown",), b"unknown test runtime"),
        (("--runner=wasmtime", "--runner=native"), b"duplicate option: --runner"),
        (("--runner=wasmtime", "--target=x86_64"), b"requires a wasm32-wasi target"),
        (("--runner=native", "--target=wasm32-wasi"), b"requires a supported native target"),
    )

    def check_negative(case):
        flags, diagnostic = case
        result = subprocess.run((COMPILER, "test", *flags, app), capture_output=True)
        assert result.returncode == 1 and not result.stdout and diagnostic in result.stderr, result

    workers = min(len(configurations), max(1, os.cpu_count() or 4))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(check_configuration, cfg) for cfg in configurations]
        futures.extend(pool.submit(check_negative, case) for case in negative_cases)
        for future in futures:
            future.result()

    result = subprocess.run((COMPILER, malformed), capture_output=True)
    assert result.returncode == 1, result

    project = work / "project"
    source = project / "src"
    tests = project / "tests"
    source.mkdir(parents=True)
    tests.mkdir()
    (project / "dew.json").write_text('{"name":"@fixture/project","version":"1.0.0"}')
    (source / "math.dew").write_text("fn double(n: U32) -> U32 { n * 2 }")
    (tests / "math_test.dew").write_text(
        '#feature(runtime == "native")\ntest "discovered test" { assert(double(21) == 42) }'
    )
    for command in ((COMPILER, "test"), (CLI, "test")):
        result = subprocess.run(command, cwd=tests, capture_output=True)
        assert (result.returncode, result.stdout.splitlines(), result.stderr) == (
            0, [b"test 'discovered test' ... ok", b"1 passed, 0 failed"], b"",
        ), result

    archive = work / "dewdrop.zip"
    pkg_res = subprocess.run((sys.executable, ROOT / "scripts" / "package_release.py", COMPILER, archive,
                              "--native-cli", CLI, "--allow-missing-dewpkg"),
                             capture_output=True)
    if pkg_res.returncode != 0:
        raise RuntimeError(
            f"package_release.py failed ({pkg_res.returncode}):\n"
            f"stdout: {pkg_res.stdout.decode(errors='replace')}\n"
            f"stderr: {pkg_res.stderr.decode(errors='replace')}"
        )
    release = work / "release"
    release.mkdir(parents=True, exist_ok=True)
    release_real = os.path.realpath(release)
    with zipfile.ZipFile(archive) as packaged:
        members = packaged.infolist()
        for info in members:
            name = info.filename
            if not name or os.path.isabs(name) or name.startswith(("/", "\\")) or (len(name) >= 2 and name[1] == ":"):
                raise ValueError(f"Unsafe zip member path: {name!r}")
            norm_name = name.replace("\\", "/")
            parts = PurePosixPath(norm_name).parts
            if ".." in parts:
                raise ValueError(f"Unsafe zip member traversal: {name!r}")
            if ((info.external_attr >> 16) & 0o170000) == 0o120000:
                raise ValueError(f"Unsafe symlink zip member: {name!r}")
            target = os.path.realpath(os.path.join(release_real, norm_name))
            if os.path.commonpath([release_real, target]) != release_real:
                raise ValueError(f"Zip member escapes destination: {name!r}")
        packaged.extractall(release, members=members)
    binary = release / "dewdrop"
    binary.chmod(0o755)
    linker = release / "dewlink"
    assert linker.is_file(), f"packaged release is missing {linker}"
    linker.chmod(0o755)
    env = tool_environment()
    env.pop("DEWLINK", None)
    env["HOME"] = str(work / "home")
    env["XDG_CACHE_HOME"] = str(work / "cache")
    result = subprocess.run((binary, "test"), cwd=project, env=env, capture_output=True)
    assert (result.returncode, result.stdout.splitlines(), result.stderr) == (
        0, [b"test 'discovered test' ... ok", b"1 passed, 0 failed"], b"",
    ), result


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="check-dew-tests-") as directory:
        check(Path(directory))
    print("Dew test declarations and runner passed on native and WASI")
