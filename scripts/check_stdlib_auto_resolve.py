#!/usr/bin/env python3
"""End-to-end verification of CLI & dew.json stdlib auto-resolution.

Exercises BOTH the self-hosted native Dew CLI (`build/dew`) and the Python CLI
wrapper (`DEW_USE_PYTHON_CLI=1 ./dew`) across all subcommands and safety rules.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import stdlib_resolve as py_sr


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
            '    let m = HashMap::<U64, U64>::new();\n'
            '    m.put(7u64, 42u64);\n'
            '    write_ln("Hello, world!");\n'
            '    if m.get(7u64, 0u64) == 42u64 { 0 } else { 1 }\n'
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
            '    let m = HashMap::<U64, U64>::new();\n'
            '    m.put(1u64, 99u64);\n'
            '    assert(m.get(1u64, 0u64) == 99u64);\n'
            '    // json\n'
            '    let raw: Array<U8> = [];\n'
            '    bytes_append_string(&raw, "{\\"ok\\":true}");\n'
            '    let toks: Array<U32> = [];\n'
            '    assert(json_parse(&raw, &toks) == 0u32);\n'
            '    // fs (transitive: types, bytes, io, fs)\n'
            '    let cwd_dir = fs_cwd();\n'
            '    assert(cwd_dir.handle >= 0u32);\n'
            '    // flags (transitive: bytes, args, flags)\n'
            '    let fl = Flags::new("demo", "demo cli");\n'
            '    fl.bool_flag("verbose", \'v\', "verbose output");\n'
            '    assert(!fl.has("verbose"));\n'
            '    // process (transitive: types, bytes, io, env, path, fs, process)\n'
            '    assert(process_pid() > 0u32);\n'
            '}\n'
            'bench "auto stdlib hash lookup" {\n'
            '    let m = HashMap::<U64, U64>::new();\n'
            '    m.put(7u64, 123u64);\n'
            '    let _ = black_box(m.get(black_box(7u64), 0u64));\n'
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
            '    let bt = BTreeMap::<U64, U64>::new();\n'
            '    bt.put(10u64, 42u64);\n'
            '    write_ln("from-manifest");\n'
            '    if bt.get(10u64, 0u64) == 42u64 { 0 } else { 1 }\n'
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
            '    let m = HashMap::<U64, U64>::new();\n'
            '    m.put(1u64, 5u64);\n'
            '    write_ln("mixed-ok");\n'
            '    if m.get(1u64, 0u64) == 5u64 { 0 } else { 1 }\n'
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
            '    let m = HashMap::<U64, U64>::new();\n'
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
            '    let b = BinBuf::new();\n'
            '    let _ = b.write_f64_le(2.5);\n'
            '    let v = 1.0 + b.read_f64_le(0u32);\n'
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


def check_rules_sync() -> None:
    print("Checking canonical stdlib resolver rules sync across JSON, Python, and JS...")
    rules_path = ROOT / "tooling" / "common" / "stdlib_resolver_rules.json"
    canonical = json.loads(rules_path.read_text(encoding="utf-8"))
    assert py_sr.EMBEDDED_RESOLVER_RULES == canonical, (
        "scripts/stdlib_resolve.py EMBEDDED_RESOLVER_RULES drifted from tooling/common/stdlib_resolver_rules.json"
    )
    assert py_sr.load_resolver_rules() == canonical
    print("  [ok] canonical rules JSON == Python mirror (JS LSP uses Wasm scanner directly)")


def check_cross_resolver_parity(native_cli: Path, base_env: dict[str, str]) -> None:
    """Run identical test cases across Native Dew CLI, Python, and Wasm-LSP resolvers."""
    print("Checking cross-resolver parity (Dew CLI == Python == Wasm LSP)...")
    node = shutil.which("node")
    assert node is not None, "node is required for cross-resolver parity checks"
    std_dir = (ROOT / "stdlib").resolve()
    wasm_mod = ROOT / "build" / "language-service" / "dew-language.mjs"
    has_wasm = wasm_mod.is_file()

    # Each case: (label, files_dict, expected_stems, extra_opts)
    # extra_opts may include: dew_json, auto_stdlib (default True), extra_cli_stdlib (list[str])
    cases: list[tuple[str, dict[str, str], list[str], dict]] = [
        (
            "builtin types uppercase (U32, I64, F64, String, Array, Option, Bool)",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let a = U32::clz(8u32);\n"
                    "    let b = I64::checked_add(1i64, 2i64);\n"
                    "    let c = F64::sqrt(16.0);\n"
                    "    let d = String::starts_with(\"dew\", \"d\");\n"
                    "    let xs: Array<U32> = [1u32, 2u32];\n"
                    "    Array::reverse(&xs);\n"
                    "    let opt: Option<U32> = Option::Some(1u32);\n"
                    "    let e = Option::is_some(opt);\n"
                    "    let f: Bool = true;\n"
                    "    if a > 0u32 && c > 0.0 && d && e && f { 0 } else { 1 }\n"
                    "}\n"
                ),
            },
            ["arrays", "bytes", "math", "numbers", "option"],
            {},
        ),
        (
            "lowercase primitive aliases (u32, i64, f64, string, bool)",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let a = u32::clz(8u32);\n"
                    "    let b = i64::checked_add(1i64, 2i64);\n"
                    "    let c = f64::sqrt(9.0);\n"
                    "    let d = string::contains(\"dewdrop\", \"dew\");\n"
                    "    let e: bool = true;\n"
                    "    if a > 0u32 && c > 0.0 && d && e { 0 } else { 1 }\n"
                    "}\n"
                ),
            },
            ["bytes", "math", "numbers"],
            {},
        ),
        (
            "Type::method static and Type::method::<T> generic calls",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let m = HashMap::<U64, U64>::new();\n"
                    "    let xs: Array<U32> = [3u32, 1u32];\n"
                    "    Array::reverse::<U32>(&xs);\n"
                    "    let _ = U32::clamp::<U32>(1u32, 0u32, 2u32);\n"
                    "    0\n"
                    "}\n"
                ),
            },
            ["arrays", "hash", "types"],
            {},
        ),
        (
            "Type::<T>::method generic type-qualified calls with nested type arg",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let xs: Array<U32> = [1u32];\n"
                    "    Array::<&HashMap>::reverse(&xs);\n"
                    "    0\n"
                    "}\n"
                ),
            },
            ["arrays", "hash"],
            {},
        ),
        (
            "dot-calls: chained calls and &T stdlib receiver",
            {
                "main.dew": (
                    "fn read_buf(d: &Dir) -> U32 {\n"
                    "    d.handle\n"
                    "}\n"
                    "pub fn main() -> I32 {\n"
                    "    let n = HashMap::<U64, U64>::new().len();\n"
                    "    if n == 0u32 { 0 } else { 1 }\n"
                    "}\n"
                ),
            },
            ["bytes", "types", "io", "fs", "hash"],
            {},
        ),
        (
            "dot-calls on local/builtin receivers must NOT pull unrelated stdlib",
            {
                "main.dew": (
                    "struct Local { x: I32 }\n"
                    "pub fn main() -> I32 {\n"
                    "    let p = Local::{ x: 1 };\n"
                    "    let _ = p.write(1);\n"
                    "    let _ = p.read_file().map_new();\n"
                    "    0\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "spawn Type::method uppercase and lowercase",
            {
                "main.dew": (
                    "pub fn main() -> U32 {\n"
                    "    let t1 = spawn U32::clz(7u32);\n"
                    "    let t2 = spawn u32::checked_add(1u32);\n"
                    "    join t1 + join t2\n"
                    "}\n"
                ),
            },
            ["math", "numbers"],
            {},
        ),
        (
            "spawn x.method does NOT pull unrelated stdlib",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let write = 1;\n"
                    "    let _ = spawn write.read_file(1);\n"
                    "    0\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "shadowing: user fn f64::sqrt suppresses math.dew on F64::sqrt",
            {
                "main.dew": (
                    "fn f64::sqrt(x: F64) -> F64 { x + 1.0 }\n"
                    "pub fn main() -> I32 {\n"
                    "    if F64::sqrt(41.0) == 42.0 { 0 } else { 1 }\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "shadowing: extern fn f64::sqrt and export fn string::starts_with canonicalize",
            {
                "main.dew": (
                    "extern \"C\" fn f64::sqrt(x: F64) -> F64;\n"
                    "export fn string::starts_with(a: String, b: String) -> Bool { true }\n"
                    "pub fn main() -> I32 {\n"
                    "    let _ = F64::sqrt(4.0);\n"
                    "    let _ = String::starts_with(\"a\", \"a\");\n"
                    "    0\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "shadowing: let mut, static mut, for loop var, params, fields, decorators",
            {
                "main.dew": (
                    "static mut write: I32 = 0;\n"
                    "struct Boxed { read_file: I32 }\n"
                    "#feature(map_new == \"1\")\n"
                    "pub fn demo(flags_new: I32) -> I32 {\n"
                    "    let mut fs_cwd = 1;\n"
                    "    let xs: Array<I32> = [1, 2];\n"
                    "    for process_pid in xs {\n"
                    "        let _ = process_pid + fs_cwd + write + flags_new;\n"
                    "    }\n"
                    "    let b = Boxed::{ read_file: 1 };\n"
                    "    b.read_file\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "shadowing: cross-file user decl suppresses stdlib in another file",
            {
                "a.dew": (
                    "pub fn main() -> I32 {\n"
                    "    write_ln(\"custom\");\n"
                    "    0\n"
                    "}\n"
                ),
                "b.dew": (
                    "pub fn write_ln(s: String) -> Unit {}\n"
                ),
            },
            [],
            {},
        ),
        (
            "shadowing: freestanding; suppresses all auto-resolution",
            {
                "main.dew": (
                    "freestanding;\n"
                    "pub fn main() -> I32 {\n"
                    "    let _ = HashMap::<U64, U64>::new();\n"
                    "    let _ = f64::sqrt(4.0);\n"
                    "    0\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "transitive dependencies from stdlib/manifest.json (process)",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    if process_pid() > 0u32 { 0 } else { 1 }\n"
                    "}\n"
                ),
            },
            ["bytes", "env", "types", "io", "fs", "path", "process"],
            {},
        ),
        (
            "transitive dependencies via dew.json stdlib with --no-auto-stdlib",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let _ = BTreeMap::<U64, U64>::new();\n"
                    "    0\n"
                    "}\n"
                ),
            },
            ["types", "btree"],
            {
                "dew_json": '{"name":"@test/p","version":"0.1.0","stdlib":["btree.dew"]}\n',
                "auto_stdlib": False,
            },
        ),
        (
            "explicit CLI stdlib/fs.dew expands missing transitive deps without duplicating fs",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let _ = fs_cwd();\n"
                    "    0\n"
                    "}\n"
                ),
            },
            ["bytes", "types", "io"],
            {"extra_cli_stdlib": ["fs"]},
        ),
        (
            "non-auto systems module (ptr) is NOT auto-included",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let p = ptr_null::<U8>();\n"
                    "    0\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "prelude Option::Some without stdlib method pulls nothing",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let x: Option<I32> = Option::Some(0);\n"
                    "    match x { Option::Some(v) => v; Option::None => 1; }\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "option.dew auto-resolves standalone without pulling types.dew",
            {
                "main.dew": (
                    "pub fn main() -> I32 {\n"
                    "    let nested: Option<Option<U32>> = Option::Some(Option::Some(42u32));\n"
                    "    let flat = Option::flatten(nested);\n"
                    "    if option_unwrap_or(flat, 0u32) == 42u32 { 0 } else { 1 }\n"
                    "}\n"
                ),
            },
            ["option"],
            {},
        ),
        (
            "user-shadowed enum Option blocks option.dew auto-resolution",
            {
                "main.dew": (
                    "enum Option<t> { Custom(t) }\n"
                    "pub fn main() -> I32 {\n"
                    "    let x: Option<I32> = Option::Custom(0);\n"
                    "    let _ = Option::is_some;\n"
                    "    match x { Option::Custom(v) => v }\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "user-shadowed enum Option also blocks option_* free-function auto-resolution",
            {
                "main.dew": (
                    "enum Option<t> { Custom(t) }\n"
                    "pub fn main() -> I32 {\n"
                    "    let x: Option<I32> = Option::Custom(0);\n"
                    "    let _ = option_unwrap_or;\n"
                    "    match x { Option::Custom(v) => v }\n"
                    "}\n"
                ),
            },
            [],
            {},
        ),
        (
            "user Option:: extension method does not block option.dew auto-resolution",
            {
                "main.dew": (
                    "fn Option::custom_ext<t>(opt: Option<t>) -> Bool { opt is Option::Some(_) }\n"
                    "pub fn main() -> I32 {\n"
                    "    let x: Option<U32> = Option::Some(42u32);\n"
                    "    if Option::custom_ext(x) && Option::unwrap_or(x, 0u32) == 42u32 { 0 } else { 1 }\n"
                    "}\n"
                ),
            },
            ["option"],
            {},
        ),
    ]

    with tempfile.TemporaryDirectory(prefix="dew-stdlib-parity-") as td:
        root_tmp = Path(td)
        js_specs = []
        py_results: dict[str, list[str]] = {}
        dew_results: dict[str, list[str]] = {}

        for idx, (label, files_map, expected, opts) in enumerate(cases):
            cdir = root_tmp / f"case_{idx:02d}"
            cdir.mkdir()
            if "dew_json" in opts:
                (cdir / "dew.json").write_text(opts["dew_json"], encoding="utf-8")

            src_paths: list[Path] = []
            for mod in opts.get("extra_cli_stdlib", ()):
                src_paths.append(std_dir / f"{mod}.dew")
            for rel, content in files_map.items():
                p = cdir / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
                src_paths.append(p)

            auto_stdlib = opts.get("auto_stdlib", True)

            # 1. Python resolver
            resolved_py = py_sr.resolve_stdlib_sources(
                cdir,
                src_paths,
                auto_stdlib=auto_stdlib,
                discovered=False,
                stdlib_dir=std_dir,
            )
            added_py = [p.stem for p in resolved_py[len(src_paths):]]
            py_results[label] = added_py

            # 2. Native Dew CLI (`build/dew resolve-stdlib`)
            dew_args = [str(native_cli), "resolve-stdlib"]
            if not auto_stdlib:
                dew_args.append("--no-auto-stdlib")
            dew_args.extend(str(p) for p in src_paths)
            r_dew = run(dew_args, cwd=cdir, env=base_env)
            assert_ok(r_dew, f"native dew resolve-stdlib ({label})")
            added_dew = [Path(line).stem for line in r_dew.stdout.splitlines() if line.strip()]
            dew_results[label] = added_dew

            js_specs.append({
                "label": label,
                "autoStdlib": auto_stdlib,
                "files": [
                    {"fsPath": str(p), "text": p.read_text(encoding="utf-8")}
                    for p in src_paths
                ],
                "targetFsPath": str(src_paths[-1]),
                "workspaceDir": str(cdir),
            })

        # 3. VS Code Wasm-backed LSP resolver in one fast Node run (when dew-language.mjs is built)
        wasm_results: dict[str, list[str]] = {}
        if has_wasm:
            js_driver = (
                f"import path from 'node:path';\n"
                f"import {{ resolveStdlibFiles }} from {json.dumps((ROOT / 'editors' / 'vscode' / 'server' / 'stdlib-resolve.mjs').as_uri())};\n"
                f"const stdDir = {json.dumps(str(std_dir))};\n"
                f"const specs = {json.dumps(js_specs)};\n"
                f"const mod = await import({json.dumps(wasm_mod.as_uri())});\n"
                f"const engine = await mod.instantiate();\n"
                f"const out = {{}};\n"
                f"for (const s of specs) {{\n"
                f"  const wasmPaths = resolveStdlibFiles(s.files, {{ targetFsPath: s.targetFsPath, workspaceDir: s.workspaceDir, autoStdlib: s.autoStdlib, engine, stdlibDir: stdDir }});\n"
                f"  out[s.label] = wasmPaths.map((p) => path.basename(p, '.dew'));\n"
                f"}}\n"
                f"process.stdout.write(JSON.stringify(out));\n"
            )
            r_js = run([node, "--input-type=module", "-e", js_driver], cwd=ROOT, env=base_env)
            assert_ok(r_js, "Wasm LSP cross-resolver parity driver")
            wasm_results = json.loads(r_js.stdout)

        for label, _, expected, _ in cases:
            got_dew = dew_results[label]
            got_py = py_results[label]
            assert got_dew == got_py, f"[{label}] Dew CLI != Python: dew={got_dew} py={got_py}"
            if has_wasm:
                got_wasm = wasm_results[label]
                assert got_dew == got_wasm, f"[{label}] Dew CLI != Wasm LSP: dew={got_dew} wasm={got_wasm}"
            assert got_dew == expected, f"[{label}] resolved modules mismatch: got {got_dew}, expected {expected}"

    mode_desc = "3/3 resolvers (Dew CLI, Python, Wasm LSP)" if has_wasm else "2/2 resolvers (Dew CLI, Python; build language-service for Wasm)"
    print(f"  [ok] cross-resolver parity passed ({len(cases)} cases across {mode_desc})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=None, help="Path to self-hosted Dew compiler binary (DEW_COMPILER)")
    args = parser.parse_args(argv)

    base_env = os.environ.copy()
    if args.compiler:
        base_env["DEW_COMPILER"] = str(Path(args.compiler).resolve())

    # 0. Verify stdlib/manifest.json is up to date with stdlib/*.dew and rules tables match
    mf_check = run([sys.executable, str(ROOT / "scripts" / "generate_stdlib_manifest.py"), "--check"], cwd=ROOT, env=base_env)
    assert_ok(mf_check, "stdlib/manifest.json freshness check")
    check_rules_sync()

    native_cli = ROOT / "build" / "dew"
    assert native_cli.is_file(), "build/dew is missing; run `just tools` first"

    env_native = base_env.copy()
    env_native.pop("DEW_USE_PYTHON_CLI", None)
    check_cross_resolver_parity(native_cli, env_native)
    check_cli_mode("native-dew", [str(native_cli)], env_native)

    env_py = {**base_env, "DEW_USE_PYTHON_CLI": "1"}
    check_cli_mode("python-dew", [sys.executable, str(ROOT / "dew")], env_py)

    check_installed_layout()
    print("ALL STDLIB AUTO-RESOLUTION CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
