"""Exercise Dew test declarations and the test runner."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
import json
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


def check_polyglot_dew_tests(work):
    """End-to-end `dew test` discovery & execution for Rust, Cargo, Zig, K1, and mixed suites."""
    poly = work / "polyglot"
    poly.mkdir(parents=True, exist_ok=True)
    env = tool_environment()
    env["DEW_ROOT"] = str(ROOT)

    wasm_flags = ("--target", "wasm32-wasi", "--runner", "wasmtime")

    # 1. Standalone Rust #[test] file (with fn main() + #[cfg(test)] passing & failing tests)
    rs_file = poly / "rs_standalone.rs"
    rs_file.write_text(
        "fn add(a: i32, b: i32) -> i32 { a + b }\n"
        "fn main() { let _ = add(1, 2); }\n"
        "#[cfg(test)]\n"
        "mod tests {\n"
        "    use super::*;\n"
        "    #[test]\n"
        "    fn rs_pass_add() {\n"
        "        assert_eq!(add(20, 22), 42);\n"
        "    }\n"
        "    #[test]\n"
        "    fn rs_fail_check() {\n"
        "        assert_eq!(add(1, 1), 99);\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    for label, extra in (("native", ()), ("wasm32-wasi", wasm_flags)):
        r_list = subprocess.run(
            (CLI, "test", *extra, "--list", rs_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_list.returncode == 0, (label, r_list)
        assert r_list.stdout.splitlines() == ["rs_pass_add", "rs_fail_check"], (label, r_list.stdout)

        r_all = subprocess.run(
            (CLI, "test", *extra, rs_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_all.returncode == 1, (label, r_all)
        lines = r_all.stdout.splitlines()
        assert "test 'rs_pass_add' ... ok" in lines, (label, lines)
        assert "test 'rs_fail_check' ... FAILED" in lines, (label, lines)
        assert lines[-1] == "1 passed, 1 failed", (label, lines)

        r_filt = subprocess.run(
            (CLI, "test", *extra, "-k", "rs_pass", rs_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_filt.returncode == 0, (label, r_filt)
        assert r_filt.stdout.splitlines() == [
            "test 'rs_pass_add' ... ok",
            "1 passed, 0 failed",
        ], (label, r_filt.stdout)

        r_json = subprocess.run(
            (CLI, "test", *extra, "--json", rs_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_json.returncode == 1, (label, r_json)
        doc = json.loads(r_json.stdout)
        assert doc["schema"] == "dew-test-v1" and doc["passed"] == 1 and doc["failed"] == 1, (label, doc)
        assert [(t["name"], t["passed"]) for t in doc["tests"]] == [
            ("rs_pass_add", True),
            ("rs_fail_check", False),
        ], (label, doc)

    # 2. Cargo crate (--cargo Cargo.toml + auto-detected Cargo.toml + [dev-dependencies] + out-of-line mod)
    cargo_root = poly / "cargo_suite"
    dep_dir = cargo_root / "helper"
    dev_dir = cargo_root / "devhelp"
    app_dir = cargo_root / "app"
    (dep_dir / "src").mkdir(parents=True)
    (dev_dir / "src").mkdir(parents=True)
    (app_dir / "src").mkdir(parents=True)

    (dep_dir / "Cargo.toml").write_text(
        '[package]\nname = "helper"\nversion = "0.1.0"\nedition = "2021"\n',
        encoding="utf-8",
    )
    (dep_dir / "src" / "lib.rs").write_text(
        "pub fn triple(x: i32) -> i32 { x * 3 }\n",
        encoding="utf-8",
    )
    (dev_dir / "Cargo.toml").write_text(
        '[package]\nname = "devhelp"\nversion = "0.1.0"\nedition = "2021"\n',
        encoding="utf-8",
    )
    (dev_dir / "src" / "lib.rs").write_text(
        "pub fn expected_answer() -> i32 { 42 }\n",
        encoding="utf-8",
    )
    (app_dir / "Cargo.toml").write_text(
        '[package]\nname = "app"\nversion = "0.1.0"\nedition = "2021"\n\n'
        '[dependencies]\nhelper = { path = "../helper" }\n\n'
        '[dev-dependencies]\ndevhelp = { path = "../devhelp" }\n',
        encoding="utf-8",
    )
    (app_dir / "src" / "extra.rs").write_text(
        "pub fn offset() -> i32 { 6 }\n",
        encoding="utf-8",
    )
    (app_dir / "src" / "lib.rs").write_text(
        "mod extra;\n"
        "pub fn compute(n: i32) -> i32 { helper::triple(n) + extra::offset() }\n"
        "#[cfg(test)]\n"
        "mod tests {\n"
        "    use super::*;\n"
        "    #[test]\n"
        "    fn cargo_dep_and_devdep() {\n"
        "        assert_eq!(compute(12), devhelp::expected_answer());\n"
        "    }\n"
        "    #[test]\n"
        "    fn cargo_mod_only() {\n"
        "        assert_eq!(extra::offset(), 6);\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    for label, extra in (("native", ()), ("wasm32-wasi", wasm_flags)):
        r_cargo = subprocess.run(
            (CLI, "test", *extra, "--cargo", app_dir / "Cargo.toml"),
            cwd=poly, env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_cargo.returncode == 0, (label, r_cargo)
        assert r_cargo.stdout.splitlines() == [
            "test 'cargo_dep_and_devdep' ... ok",
            "test 'cargo_mod_only' ... ok",
            "2 passed, 0 failed",
        ], (label, r_cargo.stdout)

    # Auto-detect Cargo.toml in cwd with zero arguments
    r_auto = subprocess.run(
        (CLI, "test"),
        cwd=app_dir, env=env, capture_output=True, text=True, timeout=60,
    )
    assert r_auto.returncode == 0, r_auto
    assert r_auto.stdout.splitlines() == [
        "test 'cargo_dep_and_devdep' ... ok",
        "test 'cargo_mod_only' ... ok",
        "2 passed, 0 failed",
    ], r_auto.stdout

    # 3. Zig `test "..."` file (passing + SkipZigTest + error-returning failure + anonymous test)
    zig_file = poly / "zig_tests.zig"
    zig_file.write_text(
        'fn mul(a: i64, b: i64) i64 { return a * b; }\n'
        'test "zig pass math" {\n'
        '    if (mul(6, 7) != 42) return error.BadMath;\n'
        '}\n'
        'test "zig skip ok" {\n'
        '    return error.SkipZigTest;\n'
        '}\n'
        'test "zig fail err" {\n'
        '    return error.Boom;\n'
        '}\n'
        'test {\n'
        '    if (mul(2, 3) != 6) return error.Wrong;\n'
        '}\n',
        encoding="utf-8",
    )
    for label, extra in (("native", ()), ("wasm32-wasi", wasm_flags)):
        r_zl = subprocess.run(
            (CLI, "test", *extra, "--list", zig_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_zl.returncode == 0, (label, r_zl)
        assert r_zl.stdout.splitlines() == [
            "zig pass math",
            "zig skip ok",
            "zig fail err",
            "test",
        ], (label, r_zl.stdout)

        r_zr = subprocess.run(
            (CLI, "test", *extra, zig_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_zr.returncode == 1, (label, r_zr)
        zlines = r_zr.stdout.splitlines()
        assert "test 'zig pass math' ... ok" in zlines, (label, zlines)
        assert "test 'zig skip ok' ... ok" in zlines, (label, zlines)
        assert "test 'zig fail err' ... FAILED" in zlines, (label, zlines)
        assert "test 'test' ... ok" in zlines, (label, zlines)
        assert zlines[-1] == "3 passed, 1 failed", (label, zlines)

        r_zf = subprocess.run(
            (CLI, "test", *extra, "-k", "pass", "--json", zig_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_zf.returncode == 0, (label, r_zf)
        zdoc = json.loads(r_zf.stdout)
        assert zdoc["passed"] == 1 and zdoc["failed"] == 0, (label, zdoc)
        assert zdoc["tests"][0]["name"] == "zig pass math", (label, zdoc)

    # 4. K1 `@test` file (passing + failing + @test:static excluded from runtime list)
    k1_file = poly / "k1_tests.k1"
    k1_file.write_text(
        "fn sq(x: i64): i64 { x * x }\n"
        "@test\n"
        "fn k1_pass_sq() {\n"
        "  assert(sq(7) == 49)\n"
        "}\n"
        "@test\n"
        "fn k1_fail_assert() {\n"
        "  assert(sq(3) == 10)\n"
        "}\n"
        "@test:static\n"
        "fn k1_static_only() {\n"
        "  assert(sq(2) == 4)\n"
        "}\n",
        encoding="utf-8",
    )
    for label, extra in (("native", ()), ("wasm32-wasi", wasm_flags)):
        r_kl = subprocess.run(
            (CLI, "test", *extra, "--list", k1_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_kl.returncode == 0, (label, r_kl)
        assert r_kl.stdout.splitlines() == ["k1_pass_sq", "k1_fail_assert"], (label, r_kl.stdout)

        r_kr = subprocess.run(
            (CLI, "test", *extra, k1_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_kr.returncode == 1, (label, r_kr)
        klines = r_kr.stdout.splitlines()
        assert "test 'k1_pass_sq' ... ok" in klines, (label, klines)
        assert "test 'k1_fail_assert' ... FAILED" in klines, (label, klines)
        assert klines[-1] == "1 passed, 1 failed", (label, klines)

        r_kf = subprocess.run(
            (CLI, "test", *extra, "-k", "k1_pass", "--json", k1_file),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_kf.returncode == 0, (label, r_kf)
        kdoc = json.loads(r_kf.stdout)
        assert kdoc["passed"] == 1 and kdoc["failed"] == 0, (label, kdoc)
        assert kdoc["tests"][0]["name"] == "k1_pass_sq", (label, kdoc)

    # 5. Mixed multi-language invocation: Dew + Rust + Zig + K1 compiled & run in ONE `dew test` command!
    mix_dew = poly / "mix_dew.dew"
    mix_dew.write_text(
        'fn dew_helper(x: U32) -> U32 { x + 1u32 }\n'
        'test "mix_dew_ok" { assert(dew_helper(41u32) == 42u32); }\n',
        encoding="utf-8",
    )
    mix_rs = poly / "mix_rs.rs"
    mix_rs.write_text(
        'fn rs_helper(x: i32) -> i32 { x * 2 }\n'
        '#[test]\n'
        'fn mix_rs_ok() { assert_eq!(rs_helper(21), 42); }\n',
        encoding="utf-8",
    )
    mix_zig = poly / "mix_zig.zig"
    mix_zig.write_text(
        'fn zig_helper(x: i64) i64 { return x + 2; }\n'
        'test "mix_zig_ok" { if (zig_helper(40) != 42) return error.Fail; }\n',
        encoding="utf-8",
    )
    mix_k1 = poly / "mix_k1.k1"
    mix_k1.write_text(
        'fn k1_helper(x: i64): i64 { x - 8 }\n'
        '@test\n'
        'fn mix_k1_ok() { assert(k1_helper(50) == 42) }\n',
        encoding="utf-8",
    )
    for label, extra in (("native", ()), ("wasm32-wasi", wasm_flags)):
        r_ml = subprocess.run(
            (CLI, "test", *extra, "--list", mix_dew, mix_rs, mix_zig, mix_k1),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_ml.returncode == 0, (label, r_ml)
        listed = r_ml.stdout.splitlines()
        assert sorted(listed) == ["mix_dew_ok", "mix_k1_ok", "mix_rs_ok", "mix_zig_ok"], (label, listed)

        r_mr = subprocess.run(
            (CLI, "test", *extra, mix_dew, mix_rs, mix_zig, mix_k1),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_mr.returncode == 0, (label, r_mr)
        mlines = r_mr.stdout.splitlines()
        for expected in ("mix_dew_ok", "mix_k1_ok", "mix_rs_ok", "mix_zig_ok"):
            assert f"test '{expected}' ... ok" in mlines, (label, mlines)
        assert mlines[-1] == "4 passed, 0 failed", (label, mlines)

        r_mj = subprocess.run(
            (CLI, "test", *extra, "-k", "zig_ok", "--json", mix_dew, mix_rs, mix_zig, mix_k1),
            env=env, capture_output=True, text=True, timeout=60,
        )
        assert r_mj.returncode == 0, (label, r_mj)
        mdoc = json.loads(r_mj.stdout)
        assert mdoc["passed"] == 1 and mdoc["failed"] == 0, (label, mdoc)
        assert mdoc["tests"][0]["name"] == "mix_zig_ok", (label, mdoc)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="check-dew-tests-") as directory:
        check(Path(directory))
        check_polyglot_dew_tests(Path(directory))
    print("Dew test declarations and runner passed on native and WASI (Dew + Rust + Cargo + Zig + K1 + mixed)")
