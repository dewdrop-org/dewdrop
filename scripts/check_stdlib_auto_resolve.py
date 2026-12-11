#!/usr/bin/env python3
"""End-to-end verification of CLI & dew.json stdlib auto-resolution.

Exercises BOTH the self-hosted native Dew CLI (`build/dew`) and the Python CLI
wrapper (`DEW_USE_PYTHON_CLI=1 ./dew`) across all subcommands and safety rules.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(cmd: list[str], *, cwd: Path, env: dict[str, str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def assert_ok(res: subprocess.CompletedProcess[str], label: str) -> None:
    if res.returncode != 0:
        raise AssertionError(
            f"{label} failed (exit {res.returncode})\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )


def assert_fail(res: subprocess.CompletedProcess[str], label: str) -> None:
    if res.returncode == 0:
        raise AssertionError(
            f"{label} unexpectedly succeeded\nstdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )


def check_cli_mode(mode_name: str, dew_cmd: list[str], base_env: dict[str, str]) -> None:
    print(f"Checking stdlib auto-resolution via {mode_name}...")
    with tempfile.TemporaryDirectory(prefix=f"dew-stdlib-auto-{mode_name}-") as td:
        work = Path(td)

        # 1. Single-file `dew run hello.dew` calling write_ln + map_new with ZERO manual stdlib args
        hello = work / "hello.dew"
        hello.write_text(
            'pub fn main() -> I32 {\n'
            '    let m = map_new();\n'
            '    map_put(&m, 7u64, 42u64);\n'
            '    write_ln("Hello, world!");\n'
            '    if map_get(&m, 7u64, 0u64) == 42u64 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run", str(hello)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: dew run hello.dew")
        assert r.stdout == "Hello, world!\n", f"unexpected stdout: {r.stdout!r}"

        # 2. `dew build`, `dew check`, `dew compile` with ZERO manual stdlib args
        hello_bin = work / "hello_bin"
        r = run([*dew_cmd, "build", "-o", str(hello_bin), str(hello)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: dew build hello.dew")
        exec_r = run([str(hello_bin)], cwd=work, env=base_env)
        assert_ok(exec_r, f"{mode_name}: execute hello_bin")
        assert exec_r.stdout == "Hello, world!\n"

        r = run([*dew_cmd, "check", str(hello)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: dew check hello.dew")

        hello_obj = work / "hello.o"
        r = run([*dew_cmd, "compile", "-o", str(hello_obj), str(hello)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: dew compile hello.dew")
        assert hello_obj.is_file() and hello_obj.stat().st_size > 0

        # 3. `dew test` and `dew bench` using hash, json, fs, flags, process with ZERO manual stdlib args
        multi = work / "multi_stdlib.dew"
        multi.write_text(
            'test "hash + json + fs + flags + process auto-resolve" {\n'
            '    // hash\n'
            '    let m = map_new();\n'
            '    map_put(&m, 1u64, 99u64);\n'
            '    assert(map_get(&m, 1u64, 0u64) == 99u64);\n'
            '    // json\n'
            '    let raw: Array<U8> = [];\n'
            '    bytes_append_string(&raw, "{\\"ok\\":true}");\n'
            '    let toks: Array<U32> = [];\n'
            '    assert(json_parse(&raw, &toks) == 0u32);\n'
            '    // fs (transitive: types, bytes, io, fs)\n'
            '    let cwd_dir = fs_cwd();\n'
            '    assert(cwd_dir.handle >= 0u32);\n'
            '    // flags (transitive: bytes, args, flags)\n'
            '    let fl = flags_new("demo", "demo cli");\n'
            '    flag_bool(&fl, "verbose", \'v\', "verbose output");\n'
            '    assert(!flag_has(&fl, "verbose"));\n'
            '    // process (transitive: types, bytes, io, env, path, fs, process)\n'
            '    assert(process_pid() > 0u32);\n'
            '}\n'
            'bench "auto stdlib hash lookup" {\n'
            '    let m = map_new();\n'
            '    map_put(&m, 7u64, 123u64);\n'
            '    let _ = black_box(map_get(&m, black_box(7u64), 0u64));\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "test", str(multi)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: dew test multi_stdlib.dew")
        assert "1 passed, 0 failed" in r.stdout, f"unexpected test output: {r.stdout!r}"

        r = run(
            [*dew_cmd, "bench", "--samples", "3", "--sample-ms", "5", "--warmup-ms", "5", "--json", str(multi)],
            cwd=work,
            env=base_env,
        )
        assert_ok(r, f"{mode_name}: dew bench multi_stdlib.dew")
        assert '"auto stdlib hash lookup"' in r.stdout, f"unexpected bench output: {r.stdout!r}"

        # 4. `dew.json` "stdlib": ["io", "btree.dew"] transitive expansion (even with --no-auto-stdlib!)
        mf_proj = work / "manifest_proj"
        (mf_proj / "src").mkdir(parents=True)
        (mf_proj / "dew.json").write_text(
            '{\n  "name": "@test/mf",\n  "version": "0.1.0",\n  "stdlib": ["io", "btree.dew"]\n}\n',
            encoding="utf-8",
        )
        (mf_proj / "src" / "main.dew").write_text(
            'pub fn main() -> I32 {\n'
            '    let bt = btree_new();\n'
            '    btree_put(&bt, 10u64, 42u64);\n'
            '    write_ln("from-manifest");\n'
            '    if btree_get(&bt, 10u64, 0u64) == 42u64 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        # Works with --no-auto-stdlib because dew.json explicitly declared ["io", "btree.dew"]
        r = run([*dew_cmd, "run", "--no-auto-stdlib"], cwd=mf_proj, env=base_env)
        assert_ok(r, f"{mode_name}: dew.json stdlib expansion")
        assert r.stdout == "from-manifest\n", f"unexpected manifest run output: {r.stdout!r}"

        # 4b. `dew.json` with unknown stdlib module -> clear error diagnostic
        bad_mf = work / "bad_manifest_proj"
        bad_mf.mkdir()
        (bad_mf / "dew.json").write_text(
            '{"name": "@test/bad", "version": "0.1.0", "stdlib": ["io", "does_not_exist"]}\n',
            encoding="utf-8",
        )
        (bad_mf / "main.dew").write_text("pub fn main() -> I32 { 0 }\n", encoding="utf-8")
        r = run([*dew_cmd, "check"], cwd=bad_mf, env=base_env)
        assert_fail(r, f"{mode_name}: dew.json unknown stdlib module")
        assert "does_not_exist" in r.stderr, f"expected unknown module name in stderr: {r.stderr!r}"

        # 4c. `dew.json` with non-array "stdlib" -> clear error diagnostic
        bad_type_mf = work / "bad_type_manifest_proj"
        bad_type_mf.mkdir()
        (bad_type_mf / "dew.json").write_text(
            '{"name": "@test/badtype", "version": "0.1.0", "stdlib": "io"}\n',
            encoding="utf-8",
        )
        (bad_type_mf / "main.dew").write_text("pub fn main() -> I32 { 0 }\n", encoding="utf-8")
        r = run([*dew_cmd, "check"], cwd=bad_type_mf, env=base_env)
        assert_fail(r, f"{mode_name}: dew.json non-array stdlib")
        assert "stdlib" in r.stderr, f"expected stdlib error in stderr: {r.stderr!r}"

        # 5. User-defined symbols colliding with stdlib names (no false collision!)
        collision = work / "collision.dew"
        collision.write_text(
            'struct Range {\n'
            '    lo: I32\n'
            '    hi: I32\n'
            '}\n'
            'enum Ordering {\n'
            '    Same\n'
            '}\n'
            'fn read_file(x: I32) -> I32 { x + 1 }\n'
            'pub fn main() -> I32 {\n'
            '    let r = Range::{ lo: 1; hi: 5 };\n'
            '    let _ = Ordering::Same;\n'
            '    let v = read_file(r.lo + r.hi);\n'
            '    if v == 7 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run", str(collision)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: user symbol collision avoidance")

        # 6. Explicit stdlib file arguments mixed with auto-resolution (zero duplicates!)
        mixed = work / "mixed.dew"
        mixed.write_text(
            'pub fn main() -> I32 {\n'
            '    let m = map_new();\n'
            '    map_put(&m, 1u64, 5u64);\n'
            '    write_ln("mixed-ok");\n'
            '    if map_get(&m, 1u64, 0u64) == 5u64 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run(
            [
                *dew_cmd,
                "run",
                str(mixed),
                str(ROOT / "stdlib" / "io.dew"),
                str(ROOT / "stdlib" / "bytes.dew"),
                str(ROOT / "stdlib" / "types.dew"),
            ],
            cwd=work,
            env=base_env,
        )
        assert_ok(r, f"{mode_name}: explicit stdlib + auto-resolution deduplication")
        assert r.stdout == "mixed-ok\n"

        # 7. `--no-auto-stdlib` disables auto-resolution across subcommands
        for sub in (["check"], ["compile", "-o", str(work / "fail.o")], ["build", "-o", str(work / "fail_bin")], ["test"]):
            r = run([*dew_cmd, *sub, "--no-auto-stdlib", str(hello)], cwd=work, env=base_env)
            assert_fail(r, f"{mode_name}: dew {' '.join(sub)} --no-auto-stdlib")

        # 8. Comments, string literals, and `freestanding;` do not trigger false auto-includes
        comments_only = work / "comments.dew"
        comments_only.write_text(
            '// write_ln("in line comment") map_new()\n'
            '/* fs_cwd() json_parse() btree_new() */\n'
            'pub fn main() -> I32 {\n'
            '    let s = "write_ln map_new read_file";\n'
            '    if s.len > 0u32 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run", str(comments_only)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: comments/strings ignored")

        # 9. Prelude Option does not pull option.dew; wasi/facet are never auto-included
        opt_prog = work / "opt_prog.dew"
        opt_prog.write_text(
            'pub fn main() -> I32 {\n'
            '    let x: Option<I32> = Option::Some(0);\n'
            '    match x { Option::Some(v) => v; Option::None => 1; }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run", str(opt_prog)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: Option prelude without option.dew")

        # 10. Local variable / struct field named `write` or `request` does not break builds,
        # and `b"..."` / `w"..."` / hex numeric literals (`0xff`) do not falsely pull stdlib
        local_names = work / "local_names.dew"
        local_names.write_text(
            'struct Req { write: I32; request: I32 }\n'
            'fn use_req(write: I32, request: I32) -> I32 {\n'
            '    let r = Req::{ write: write; request: request };\n'
            '    let _ = 0xff;\n'
            '    let _ = w"write_ln map_new";\n'
            '    r.write + r.request\n'
            '}\n'
            'pub fn main() -> I32 {\n'
            '    if use_req(20, 22) == 42 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run", str(local_names)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: local/field names + hex/prefixed literals")

        # 10b. Type-namespaced stdlib calls auto-resolve modules with ZERO free-function references
        # (including lowercase built-in spellings like f64::sqrt / string::starts_with)
        ns_auto = work / "ns_auto.dew"
        ns_auto.write_text(
            'pub fn main() -> I32 {\n'
            '    let xs: Array<U32> = [3u32, 1u32, 2u32];\n'
            '    Array::reverse(&xs);\n'
            '    let m = HashMap::new();\n'
            '    HashMap::put(&m, 1u64, 42u64);\n'
            '    let sq = f64::sqrt(16.0);\n'
            '    let ok_s = string::starts_with("dewdrop", "dew");\n'
            '    let opt: Option<U32> = Option::Some(7u32);\n'
            '    if xs[0u32] == 2u32 && HashMap::get(&m, 1u64, 0u64) == 42u64 && sq == 4.0 && ok_s && Option::unwrap_or(opt, 0u32) == 7u32 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run", str(ns_auto)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: type-namespaced stdlib auto-resolution")

        # 10c. User lowercase built-in override (`fn f64::sqrt`) suppresses math.dew auto-include on `F64::sqrt`
        ns_override = work / "ns_override.dew"
        ns_override.write_text(
            'fn f64::sqrt(x: F64) -> F64 { x + 1.0 }\n'
            'pub fn main() -> I32 {\n'
            '    if F64::sqrt(41.0) == 42.0 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run", str(ns_override)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: lowercase built-in override suppresses stdlib collision")

        # 11. `freestanding;` suppresses stdlib auto-resolution
        fs_file = work / "fs_unit.dew"
        fs_file.write_text(
            'freestanding;\n'
            'pub fn main() -> I32 {\n'
            '    write_ln("must not auto-include io.dew in freestanding");\n'
            '    0\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "check", str(fs_file)], cwd=work, env=base_env)
        assert_fail(r, f"{mode_name}: freestanding; suppresses auto-stdlib")

        # 12. Unsafe/opaque systems modules (ptr, addr, slice, atomic, alloc_foundation) are NOT auto-included,
        # but CAN be explicitly requested via dew.json `"stdlib"` with transitive dep expansion.
        sys_auto = work / "sys_auto.dew"
        sys_auto.write_text(
            'pub fn main() -> I32 {\n'
            '    let p = ptr_null::<U8>();\n'
            '    if ptr_is_null(p) { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "check", str(sys_auto)], cwd=work, env=base_env)
        assert_fail(r, f"{mode_name}: ptr.dew must NOT be auto-included")

        sys_mf = work / "sys_manifest_proj"
        sys_mf.mkdir()
        (sys_mf / "dew.json").write_text(
            '{"name": "@test/sys", "version": "0.1.0", "stdlib": ["alloc_foundation"]}\n',
            encoding="utf-8",
        )
        (sys_mf / "main.dew").write_text(
            'pub fn main() -> I32 {\n'
            '    let p = ptr_null::<U8>();\n'
            '    let a = phys_addr_new(0u64);\n'
            '    if ptr_is_null(p) && phys_addr_raw(a) == 0u64 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "check"], cwd=sys_mf, env=base_env)
        assert_ok(r, f"{mode_name}: explicit dew.json alloc_foundation expands ptr + addr")

        # 13. Path traversal & NUL-byte injection rejected in dew.json
        for idx, bad_json in enumerate((
            '{"name":"@t/a","version":"0.1.0","stdlib":["../../etc/passwd"]}\n',
            '{"name":"@t/b","version":"0.1.0","stdlib":[".."]}\n',
            '{"name":"@t/c","version":"0.1.0","stdlib":["io\\u0000fs"]}\n',
            '{"name":"@t/d","version":"0.1.0","stdlib":[123]}\n',
            '{invalid json\n',
        )):
            bdir = work / f"bad_json_{idx}"
            bdir.mkdir()
            (bdir / "dew.json").write_text(bad_json, encoding="utf-8")
            (bdir / "main.dew").write_text("pub fn main() -> I32 { 0 }\n", encoding="utf-8")
            r = run([*dew_cmd, "check"], cwd=bdir, env=base_env)
            assert_fail(r, f"{mode_name}: reject malformed/traversal dew.json case {idx}")

        # "stdlib": null is treated as absent (valid)
        null_mf = work / "null_mf"
        null_mf.mkdir()
        (null_mf / "dew.json").write_text(
            '{"name":"@t/null","version":"0.1.0","stdlib":null}\n',
            encoding="utf-8",
        )
        (null_mf / "main.dew").write_text("pub fn main() -> I32 { 0 }\n", encoding="utf-8")
        r = run([*dew_cmd, "check"], cwd=null_mf, env=base_env)
        assert_ok(r, f"{mode_name}: dew.json stdlib:null treated as absent")

        # 14. Malicious stdlib/manifest.json with path traversal key is rejected
        evil_std = work / "evil_stdlib"
        evil_std.mkdir()
        (evil_std / "manifest.json").write_text(
            '{"schema":"dew-stdlib-v1","modules":{"../evil":{"auto":true,"deps":[],"exports":["evil_fn"],"private_decls":[]}}}\n',
            encoding="utf-8",
        )
        evil_env = {**base_env, "DEW_STDLIB_DIR": str(evil_std)}
        r = run([*dew_cmd, "check", str(hello)], cwd=work, env=evil_env)
        assert_fail(r, f"{mode_name}: reject path traversal key in stdlib/manifest.json")

        # 15. `dew dump ir` resolves stdlib automatically and honors `--no-auto-stdlib`
        r = run([*dew_cmd, "dump", "ir", "--stdout", str(hello)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: dew dump ir auto-resolves stdlib")
        assert ";; Dewdrop IR v1" in r.stdout

        r = run([*dew_cmd, "dump", "ir", "--no-auto-stdlib", "--stdout", str(hello)], cwd=work, env=base_env)
        assert_fail(r, f"{mode_name}: dew dump ir --no-auto-stdlib")

        # 16. Explicit stdlib/wasi.dew (CLI and dew.json) does NOT collide with auto-resolved stdlib/args.dew on args_get
        wasi_app = work / "wasi_app.dew"
        wasi_app.write_text(
            'pub fn main() -> U32 {\n'
            '    let _ = args_get(0u32, 0u32);\n'
            '    0u32\n'
            '}\n',
            encoding="utf-8",
        )
        r = run(
            [*dew_cmd, "check", "--target", "wasm32-wasi", str(ROOT / "stdlib" / "wasi.dew"), str(wasi_app)],
            cwd=work,
            env=base_env,
        )
        assert_ok(r, f"{mode_name}: explicit stdlib/wasi.dew + args_get() avoids args.dew collision")

        wasi_proj = work / "wasi_proj"
        wasi_proj.mkdir()
        (wasi_proj / "dew.json").write_text(
            '{"name":"@t/wasi","version":"0.1.0","stdlib":["wasi"]}\n',
            encoding="utf-8",
        )
        (wasi_proj / "main.dew").write_text(wasi_app.read_text(encoding="utf-8"), encoding="utf-8")
        r = run([*dew_cmd, "check", "--target", "wasm32-wasi"], cwd=wasi_proj, env=base_env)
        assert_ok(r, f"{mode_name}: dew.json stdlib:[wasi] + args_get() avoids args.dew collision")

        # 17. Float literal followed by operator and stdlib call (`1.0 + binbuf_read_f64_le(...)`)
        float_app = work / "float_app.dew"
        float_app.write_text(
            'pub fn main() -> I32 {\n'
            '    let b = binbuf_new();\n'
            '    let _ = binbuf_write_f64_le(&b, 2.5);\n'
            '    let v = 1.0 + binbuf_read_f64_le(&b, 0u32);\n'
            '    if v > 3.0 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run", str(float_app)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: float literal + binbuf_read_f64_le auto-resolution")

        # 18. Symlinked stdlib file & symlinked DEW_STDLIB_DIR deduplicate cleanly
        sym_stdlib_dir = work / "sym_stdlib"
        os.symlink(ROOT / "stdlib", sym_stdlib_dir)
        sym_io = work / "my_io_link.dew"
        os.symlink(ROOT / "stdlib" / "io.dew", sym_io)
        sym_env = {**base_env, "DEW_STDLIB_DIR": str(sym_stdlib_dir)}
        r = run(
            [*dew_cmd, "run", str(sym_io), str(hello)],
            cwd=work,
            env=sym_env,
        )
        assert_ok(r, f"{mode_name}: symlinked stdlib file & DEW_STDLIB_DIR deduplication")
        assert r.stdout == "Hello, world!\n"

        # 19. User file in `src/stdlib/io.dew` (no manifest.json) is NOT misclassified as official stdlib
        user_std_proj = work / "user_std_proj"
        (user_std_proj / "src" / "stdlib").mkdir(parents=True)
        (user_std_proj / "dew.json").write_text('{"name":"@t/userstd","version":"0.1.0"}\n', encoding="utf-8")
        (user_std_proj / "src" / "stdlib" / "io.dew").write_text(
            'pub fn write_ln(x: I32) -> I32 { x + 1 }\n',
            encoding="utf-8",
        )
        (user_std_proj / "src" / "main.dew").write_text(
            'pub fn main() -> I32 {\n'
            '    if write_ln(41) == 42 { 0 } else { 1 }\n'
            '}\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "run"], cwd=user_std_proj, env=base_env)
        assert_ok(r, f"{mode_name}: user src/stdlib/io.dew not misclassified as Dew stdlib")

        # 20. Decorator arguments (`#feature(write == "1")`) do not trigger stdlib auto-inclusion
        deco_app = work / "deco_app.dew"
        deco_app.write_text(
            '#feature(write == "1")\n'
            'pub fn main() -> I32 { 0 }\n'
            '#feature(write != "1")\n'
            'pub fn main() -> I32 { 0 }\n',
            encoding="utf-8",
        )
        r = run([*dew_cmd, "dump", "ir", "--stdout", str(deco_app)], cwd=work, env=base_env)
        assert_ok(r, f"{mode_name}: #feature(write == \"1\") skips decorator args")
        assert "func write_ln" not in r.stdout, f"decorator arg falsely pulled stdlib/io.dew:\n{r.stdout[:400]}"

        # 21. Explicit stdlib file passed BEFORE user source still finds user's dew.json
        r = run(
            [*dew_cmd, "run", "--no-auto-stdlib", str(ROOT / "stdlib" / "bytes.dew"), str(mf_proj / "src" / "main.dew")],
            cwd=work,
            env=base_env,
        )
        assert_ok(r, f"{mode_name}: explicit stdlib before user source still resolves dew.json stdlib")
        assert r.stdout == "from-manifest\n"

    print(f"  [ok] {mode_name} stdlib auto-resolution checks passed")


def check_installed_layout() -> None:
    print("Checking simulated installed toolchain layout (binary-relative stdlib/ and DEW_STDLIB_DIR)...")
    with tempfile.TemporaryDirectory(prefix="dew-installed-layout-") as td:
        base = Path(td)
        install_dir = base / "toolchain"
        install_dir.mkdir()
        user_dir = base / "user_project"
        user_dir.mkdir()

        # Populate a clean installed layout outside the repo
        shutil.copy2(ROOT / "build" / "dew", install_dir / "dew")
        shutil.copy2(ROOT / "build" / "dewdrop-dew", install_dir / "dewdrop")
        shutil.copy2(ROOT / "build" / "dewlink", install_dir / "dewlink")
        shutil.copy2(ROOT / "build" / "dewtest", install_dir / "dewtest")
        shutil.copytree(ROOT / "runtime", install_dir / "runtime")
        shutil.copytree(ROOT / "stdlib", install_dir / "stdlib")

        app = user_dir / "greet.dew"
        app.write_text(
            'pub fn main() -> I32 {\n'
            '    write_ln("installed-ok");\n'
            '    0\n'
            '}\n',
            encoding="utf-8",
        )

        # Clean environment pointing HOME away from ~/.dewdrop so ONLY binary-relative stdlib/ can resolve!
        clean_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(base / "empty_home"),
        }
        (base / "empty_home").mkdir()

        r1 = run([str(install_dir / "dew"), "run", str(app)], cwd=user_dir, env=clean_env)
        assert_ok(r1, "installed layout: binary-relative stdlib/")
        assert r1.stdout == "installed-ok\n", f"unexpected output: {r1.stdout!r}"

        # Invoke via PATH through a symlink in a separate bin dir (e.g. ~/.local/bin/dew -> /opt/dewdrop/dew)
        symlink_bin = base / "symlink_bin"
        symlink_bin.mkdir()
        os.symlink(install_dir / "dew", symlink_bin / "dew")
        path_env = {
            **clean_env,
            "PATH": f"{symlink_bin}:{clean_env['PATH']}",
        }
        r_sym = run(["dew", "run", str(app)], cwd=user_dir, env=path_env)
        assert_ok(r_sym, "installed layout: PATH + symlinked binary resolves /proc/self/exe stdlib/")
        assert r_sym.stdout == "installed-ok\n", f"unexpected symlink run output: {r_sym.stdout!r}"

        # Move stdlib/ away and verify:
        # (a) program using stdlib fails without DEW_STDLIB_DIR
        # (b) program NOT using stdlib still succeeds gracefully when manifest.json is missing
        # (c) DEW_STDLIB_DIR override restores stdlib resolution
        moved_stdlib = base / "custom_stdlib"
        shutil.move(str(install_dir / "stdlib"), str(moved_stdlib))
        r_missing = run([str(install_dir / "dew"), "check", str(app)], cwd=user_dir, env=clean_env)
        assert_fail(r_missing, "installed layout: missing stdlib without DEW_STDLIB_DIR")

        plain = user_dir / "plain.dew"
        plain.write_text("pub fn main() -> I32 { 0 }\n", encoding="utf-8")
        # Stale dir with io.dew but no manifest.json must NOT crash plain programs
        stale_stdlib = base / "stale_stdlib"
        stale_stdlib.mkdir()
        shutil.copy2(moved_stdlib / "io.dew", stale_stdlib / "io.dew")
        stale_env = {**clean_env, "DEW_STDLIB_DIR": str(stale_stdlib)}
        r_plain_native = run([str(install_dir / "dew"), "check", str(plain)], cwd=user_dir, env=stale_env)
        assert_ok(r_plain_native, "installed layout: missing manifest.json fallback (native)")
        r_plain_py = run(
            [sys.executable, str(ROOT / "dew"), "check", str(plain)],
            cwd=user_dir,
            env={**stale_env, "DEW_USE_PYTHON_CLI": "1"},
        )
        assert_ok(r_plain_py, "installed layout: missing manifest.json fallback (python)")

        env_override = {**clean_env, "DEW_STDLIB_DIR": str(moved_stdlib)}
        r2 = run([str(install_dir / "dew"), "run", str(app)], cwd=user_dir, env=env_override)
        assert_ok(r2, "installed layout: DEW_STDLIB_DIR override")
        assert r2.stdout == "installed-ok\n", f"unexpected output: {r2.stdout!r}"

        # Also test Python CLI with DEW_STDLIB_DIR from outside the repo
        py_env = {**env_override, "DEW_USE_PYTHON_CLI": "1"}
        r3 = run([sys.executable, str(ROOT / "dew"), "check", str(app)], cwd=user_dir, env=py_env)
        assert_ok(r3, "installed layout: Python CLI with DEW_STDLIB_DIR")

    print("  [ok] installed layout & DEW_STDLIB_DIR checks passed")


def main() -> int:
    # 0. Verify stdlib/manifest.json is up to date with stdlib/*.dew
    mf_check = run([sys.executable, str(ROOT / "scripts" / "generate_stdlib_manifest.py"), "--check"], cwd=ROOT, env=os.environ.copy())
    assert_ok(mf_check, "stdlib/manifest.json freshness check")

    native_cli = ROOT / "build" / "dew"
    assert native_cli.is_file(), "build/dew is missing; run `just tools` first"

    env_native = os.environ.copy()
    env_native.pop("DEW_USE_PYTHON_CLI", None)
    check_cli_mode("native-dew", [str(native_cli)], env_native)

    env_py = {**os.environ, "DEW_USE_PYTHON_CLI": "1"}
    check_cli_mode("python-dew", [sys.executable, str(ROOT / "dew")], env_py)

    check_installed_layout()
    print("ALL STDLIB AUTO-RESOLUTION CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
