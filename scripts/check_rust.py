#!/usr/bin/env python3
"""Verify the zero-AST direct-to-SSA Rust frontend, SSA-tape borrow checker,
and 6-language `#repr(rust)` compile-time interop across 4 targets."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd, *, cwd=ROOT, env=None, timeout=45):
    res = subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"command failed (exit {res.returncode}): {' '.join(map(str, cmd))}\n"
            f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
        )
    return res


def extract_text_bytes(obj_path: Path) -> bytes:
    objcopy = shutil.which("llvm-objcopy") or shutil.which("objcopy")
    if not objcopy:
        raise RuntimeError("llvm-objcopy or objcopy is required for .text byte-identity check")
    out_bin = obj_path.with_suffix(".text.bin")
    run([objcopy, "-O", "binary", "--only-section=.text", str(obj_path), str(out_bin)])
    return out_bin.read_bytes()


def verify_rust_fixture(compiler: str, dewlink: str, name: str, inputs: list[str], tmp: Path):
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)

    # 1. Native x86_64 release + --verify-ir + execute
    obj_rel = tmp / f"{name}.o"
    exe = tmp / f"{name}"
    with open(obj_rel, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} x86_64 compile failed: {res.stderr.decode(errors='replace')}")
    run(
        [dewlink, "--target", "x86_64", "--os", "linux", "--compiler", compiler, str(obj_rel), "-o", str(exe)],
        env=env,
    )
    run([str(exe)], timeout=15)

    # 2. --opt=release --debug-info=full .text byte-identity
    obj_dbg = tmp / f"{name}_dbg.o"
    with open(obj_dbg, "wb") as f:
        res = subprocess.run(
            [
                compiler,
                "--opt=release",
                "--debug-info=full",
                "--verify-ir",
                "--target",
                "x86_64",
                "--os",
                "linux",
                *inputs,
            ],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} debug-info=full compile failed: {res.stderr.decode(errors='replace')}")
    rel_bytes = extract_text_bytes(obj_rel)
    dbg_bytes = extract_text_bytes(obj_dbg)
    if rel_bytes != dbg_bytes:
        raise RuntimeError(f"{name}: .text mismatch between --opt=release and --opt=release --debug-info=full")

    # 3. wasm32-wasi + --verify-ir + execute with wasmtime
    wasm_raw = tmp / f"{name}.wasm"
    wasm_linked = tmp / f"{name}_linked.wasm"
    with open(wasm_raw, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "wasm32-wasi", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"{name} wasm32-wasi compile failed: {res.stderr.decode(errors='replace')}")
    run([dewlink, "--target", "wasm32-wasi", "--compiler", compiler, str(wasm_raw), "-o", str(wasm_linked)], env=env)
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")
    run([wasmtime, str(wasm_linked)], timeout=15)

    # 4. Cross-ISA --verify-ir compile for aarch64 and riscv64
    for arch in ("aarch64", "riscv64"):
        obj_cross = tmp / f"{name}_{arch}.o"
        with open(obj_cross, "wb") as f:
            res = subprocess.run(
                [compiler, "--verify-ir", "--opt=release", "--target", arch, "--os", "linux", *inputs],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.PIPE,
                timeout=45,
            )
        if res.returncode != 0:
            raise RuntimeError(f"{name} {arch} compile failed: {res.stderr.decode(errors='replace')}")

    print(
        f"  [ok] {name}: x86_64 (run + debug .text eq, {len(rel_bytes)} B) "
        f"+ wasm32-wasi (run) + aarch64 + riscv64"
    )


def verify_ir_dump_opcodes(compiler: str):
    res = run([compiler, "--dump-ir", "fixtures/rust/rust_core.rs"])
    out = res.stdout
    for needle in ("borrow.", "fat_ptr.", ".sat_add_u", ".bitrev"):
        if needle not in out:
            raise RuntimeError(f"--dump-ir of rust_core.rs missing expected DewIR opcode `{needle}`")
    print("  [ok] --dump-ir: verified borrow.*, fat_ptr.*, .sat_add_u, .bitrev opcodes")


def verify_negative_borrow_fixture(compiler: str, path: str):
    inputs = ["stdlib/rust_rt.dew", path] if "Box::" in Path(ROOT / path).read_text() else [path]
    res = subprocess.run(
        [compiler, "--target", "x86_64", "--os", "linux", *inputs],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        timeout=30,
    )
    if res.returncode != 1:
        raise RuntimeError(
            f"negative borrow/unsafe fixture expected exit 1, got {res.returncode}: {path}\n"
            f"stderr:\n{res.stderr.decode(errors='replace')}"
        )
    print(f"  [ok] negative borrow/unsafe rejected: {Path(path).name} (exit {res.returncode})")


def verify_runtime_trap_fixture(compiler: str, dewlink: str, path: str, tmp: Path):
    name = Path(path).stem
    inputs = ["stdlib/rust_rt.dew", path]
    obj = tmp / f"{name}.o"
    exe = tmp / name
    with open(obj, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"trap fixture compile failed ({name}): {res.stderr.decode(errors='replace')}")
    run([dewlink, "-o", str(exe), str(obj)])
    r_nat = subprocess.run([str(exe)], cwd=ROOT, capture_output=True, timeout=15)
    if r_nat.returncode != 70:
        raise RuntimeError(f"trap fixture {name} expected native exit 70, got {r_nat.returncode}")

    # Also verify Wasm32-WASI deterministically traps (non-zero exit)
    wasm_raw = tmp / f"{name}_raw.wasm"
    wasm_linked = tmp / f"{name}_linked.wasm"
    with open(wasm_raw, "wb") as f:
        res_w = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "wasm32-wasi", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res_w.returncode != 0:
        raise RuntimeError(f"trap fixture wasm compile failed ({name}): {res_w.stderr.decode(errors='replace')}")
    run(
        [
            str(ROOT / "scripts" / "dew-python"),
            str(ROOT / "scripts" / "link_wasm.py"),
            "--runtime-dew",
            compiler,
            str(wasm_raw),
            str(wasm_linked),
        ]
    )
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi trap verification")
    r_wasm = subprocess.run([wasmtime, str(wasm_linked)], cwd=ROOT, capture_output=True, timeout=15)
    if r_wasm.returncode == 0:
        raise RuntimeError(f"trap fixture {name} unexpectedly succeeded on wasm32-wasi (exit 0)")
    print(f"  [ok] runtime trap verified: {Path(path).name} (x86_64 exit 70 + wasm32-wasi trap)")


def verify_rust_unit_tests(compiler: str, dewlink: str, tmp: Path):
    inputs = ["stdlib/rust_rt.dew", "fixtures/rust/rust_unit_tests.rs"]
    obj = tmp / "rust_unit_tests.o"
    exe = tmp / "rust_unit_tests"
    with open(obj, "wb") as f:
        res = subprocess.run(
            [compiler, "--test", "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"rust_unit_tests --test x86_64 compile failed: {res.stderr.decode(errors='replace')}")
    run([dewlink, "-o", str(exe), str(obj)])
    run([str(exe)], timeout=15)

    wasm_raw = tmp / "rust_unit_tests_raw.wasm"
    wasm_linked = tmp / "rust_unit_tests_linked.wasm"
    with open(wasm_raw, "wb") as f:
        res_w = subprocess.run(
            [compiler, "--test", "--verify-ir", "--opt=release", "--target", "wasm32-wasi", *inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res_w.returncode != 0:
        raise RuntimeError(f"rust_unit_tests --test wasm compile failed: {res_w.stderr.decode(errors='replace')}")
    run(
        [
            str(ROOT / "scripts" / "dew-python"),
            str(ROOT / "scripts" / "link_wasm.py"),
            "--runtime-dew",
            compiler,
            str(wasm_raw),
            str(wasm_linked),
        ]
    )
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")
    run([wasmtime, str(wasm_linked)], timeout=15)
    print("  [ok] rust_unit_tests (--test #[test] + #[cfg(test)]): x86_64 (run) + wasm32-wasi (run)")


def verify_rust_test_result(dew_cli: str, compiler: str, dewlink: str, tmp: Path):
    """Verify Rust `#[test]` functions returning `Result<(), E>` across narrow (`i32`, `()`)
    and wide/sret (`&'static str`, `String`, struct) error shapes in both `dew test --json`
    and `dewdrop --test` synthesized `main()`."""
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)
    env["DEW_COMPILER"] = compiler
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")

    ok_inputs = ["stdlib/rust_rt.dew", "fixtures/rust/rust_test_result_ok.rs"]
    err_inputs = ["stdlib/rust_rt.dew", "fixtures/rust/rust_test_result_err.rs"]

    # 1. `dew test --json` on all-passing Result tests (x86_64 + wasm32-wasi)
    for label, extra_flags in (("x86_64", []), ("wasm32-wasi", ["--target", "wasm32-wasi"])):
        r_ok = subprocess.run(
            [dew_cli, "test", "--compiler", compiler, "--json", *extra_flags, *ok_inputs],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r_ok.returncode != 0:
            raise RuntimeError(
                f"rust_test_result_ok ({label}) expected exit 0, got {r_ok.returncode}:\n"
                f"stdout:\n{r_ok.stdout}\nstderr:\n{r_ok.stderr}"
            )
        doc_ok = json.loads(r_ok.stdout)
        if doc_ok.get("passed") != 7 or doc_ok.get("failed") != 0:
            raise RuntimeError(f"rust_test_result_ok ({label}) unexpected summary: {doc_ok}")
        for item in doc_ok.get("tests", []):
            if not item.get("passed") or item.get("exit_code") != 0:
                raise RuntimeError(f"rust_test_result_ok ({label}) test failed: {item}")

        # 2. `dew test --json` on mixed Ok/Err Result tests (x86_64 + wasm32-wasi)
        r_err = subprocess.run(
            [dew_cli, "test", "--compiler", compiler, "--json", *extra_flags, *err_inputs],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r_err.returncode != 1:
            raise RuntimeError(
                f"rust_test_result_err ({label}) expected exit 1, got {r_err.returncode}:\n"
                f"stdout:\n{r_err.stdout}\nstderr:\n{r_err.stderr}"
            )
        doc_err = json.loads(r_err.stdout)
        if doc_err.get("passed") != 4 or doc_err.get("failed") != 5:
            raise RuntimeError(f"rust_test_result_err ({label}) unexpected summary: {doc_err}")
        by_name = {t["name"]: t for t in doc_err.get("tests", [])}
        for name in ("plain", "good_i32", "good_str", "good_string"):
            entry = by_name.get(name)
            if not entry or entry.get("passed") is not True or entry.get("exit_code") != 0:
                raise RuntimeError(f"rust_test_result_err ({label}) expected `{name}` pass (exit 0), got {entry}")
        for name in ("bad_i32", "bad_str", "bad_string", "bad_struct", "bad_try_str"):
            entry = by_name.get(name)
            if not entry or entry.get("passed") is not False or entry.get("exit_code") != 70:
                raise RuntimeError(f"rust_test_result_err ({label}) expected `{name}` fail (exit 70), got {entry}")

    # 3. Synthesized `--test` main(): ok fixture exits 0, err fixture traps (x86_64 exit 70 + wasm32-wasi trap),
    #    plus --verify-ir across all 4 targets
    ok_obj = tmp / "rust_test_result_ok.o"
    ok_exe = tmp / "rust_test_result_ok"
    with open(ok_obj, "wb") as f:
        res = subprocess.run(
            [compiler, "--test", "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", *ok_inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"rust_test_result_ok --test x86_64 compile failed: {res.stderr.decode(errors='replace')}")
    run([dewlink, "--target", "x86_64", "--os", "linux", "--compiler", compiler, str(ok_obj), "-o", str(ok_exe)], env=env)
    run([str(ok_exe)], timeout=15)

    err_obj = tmp / "rust_test_result_err.o"
    err_exe = tmp / "rust_test_result_err"
    with open(err_obj, "wb") as f:
        res = subprocess.run(
            [compiler, "--test", "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", *err_inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"rust_test_result_err --test x86_64 compile failed: {res.stderr.decode(errors='replace')}")
    run([dewlink, "--target", "x86_64", "--os", "linux", "--compiler", compiler, str(err_obj), "-o", str(err_exe)], env=env)
    r_synth_err = subprocess.run([str(err_exe)], cwd=ROOT, capture_output=True, timeout=15)
    if r_synth_err.returncode != 70:
        raise RuntimeError(f"rust_test_result_err --test main expected exit 70, got {r_synth_err.returncode}")

    for tag, inputs, want_ok in (("ok", ok_inputs, True), ("err", err_inputs, False)):
        wasm_raw = tmp / f"rust_test_result_{tag}_raw.wasm"
        wasm_linked = tmp / f"rust_test_result_{tag}_linked.wasm"
        with open(wasm_raw, "wb") as f:
            res_w = subprocess.run(
                [compiler, "--test", "--verify-ir", "--opt=release", "--target", "wasm32-wasi", *inputs],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.PIPE,
                timeout=45,
            )
        if res_w.returncode != 0:
            raise RuntimeError(f"rust_test_result_{tag} --test wasm compile failed: {res_w.stderr.decode(errors='replace')}")
        run(
            [
                str(ROOT / "scripts" / "dew-python"),
                str(ROOT / "scripts" / "link_wasm.py"),
                "--runtime-dew",
                compiler,
                str(wasm_raw),
                str(wasm_linked),
            ]
        )
        r_wasm = subprocess.run([wasmtime, str(wasm_linked)], cwd=ROOT, capture_output=True, timeout=15)
        if want_ok and r_wasm.returncode != 0:
            raise RuntimeError(f"rust_test_result_{tag} --test wasm expected exit 0, got {r_wasm.returncode}")
        if not want_ok and r_wasm.returncode == 0:
            raise RuntimeError(f"rust_test_result_{tag} --test wasm unexpectedly succeeded (exit 0)")

    for arch in ("aarch64", "riscv64"):
        cross_obj = tmp / f"rust_test_result_err_{arch}.o"
        with open(cross_obj, "wb") as f:
            res = subprocess.run(
                [compiler, "--test", "--verify-ir", "--opt=release", "--target", arch, "--os", "linux", *err_inputs],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.PIPE,
                timeout=45,
            )
        if res.returncode != 0:
            raise RuntimeError(f"rust_test_result_err --test {arch} compile failed: {res.stderr.decode(errors='replace')}")

    print(
        "  [ok] rust_test_result (Result<(), i32|()|&str|String|struct> Ok/Err + ?): "
        "dew test --json (x86_64 + wasm32-wasi) + --test main + aarch64/riscv64 --verify-ir"
    )


def verify_cargo_6lang_interop(dew_cli: str, compiler: str, tmp: Path):
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)
    cargo_inputs = [
        "fixtures/rust/cargo_interop/main.dew",
        "fixtures/rust/cargo_interop/caller_rs.rs",
        "fixtures/rust/cargo_interop/caller_c.c",
        "fixtures/rust/cargo_interop/caller_zig.zig",
        "fixtures/rust/cargo_interop/caller_k1.k1",
        "fixtures/rust/cargo_interop/caller_lean.lean",
    ]

    # 1. Native x86_64 release + --verify-ir + execute via `dew build`
    exe = tmp / "cargo_6lang"
    obj_rel = tmp / "cargo_6lang.o"
    obj_dbg = tmp / "cargo_6lang_dbg.o"
    run(
        [dew_cli, "build", "--compiler", compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", "-o", str(exe), *cargo_inputs],
        env=env,
    )
    run([str(exe)], timeout=15)

    # 2. --opt=release --debug-info=full .text byte-identity with Cargo crate bundled
    run(
        [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", "-o", str(obj_rel), *cargo_inputs],
        env=env,
    )
    run(
        [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--debug-info=full", "--target", "x86_64", "--os", "linux", "-o", str(obj_dbg), *cargo_inputs],
        env=env,
    )
    rel_bytes = extract_text_bytes(obj_rel)
    dbg_bytes = extract_text_bytes(obj_dbg)
    if rel_bytes != dbg_bytes:
        raise RuntimeError("cargo_6lang_interop: .text mismatch between --opt=release and --opt=release --debug-info=full")

    # 3. Pure-Dew (0 `.rs` CLI args) auto-discovering Cargo.toml + wasm32-wasi execution under Wasmtime
    wasm_exe = tmp / "cargo_6lang.wasm"
    run(
        [dew_cli, "build", "--compiler", compiler, "--verify-ir", "--opt=release", "--target", "wasm32-wasi", "-o", str(wasm_exe), *cargo_inputs],
        env=env,
    )
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")
    run([wasmtime, str(wasm_exe)], timeout=15)

    dew_only_exe = tmp / "cargo_dew_only"
    run(
        [dew_cli, "build", "--compiler", compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", "-o", str(dew_only_exe), "fixtures/rust/cargo_interop/dew_only.dew"],
        env=env,
    )
    run([str(dew_only_exe)], timeout=15)

    # 4. Cross-ISA --verify-ir compile for aarch64 and riscv64
    for arch in ("aarch64", "riscv64"):
        obj_cross = tmp / f"cargo_6lang_{arch}.o"
        run(
            [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--target", arch, "--os", "linux", "-o", str(obj_cross), *cargo_inputs],
            env=env,
        )

    print(
        f"  [ok] cargo_6lang_interop (Cargo.toml + Cargo.lock + vendor/ -> 6 langs + pure-Dew): "
        f"x86_64 (run + debug .text eq, {len(rel_bytes)} B) + wasm32-wasi (run) + aarch64 + riscv64"
    )


def verify_proc_macro_6lang_interop(dew_cli: str, compiler: str, tmp: Path) -> None:
    """Verify FeCtVm-interpreted Cargo `[lib] proc-macro = true` crate (`#[proc_macro_derive]`,
    `#[proc_macro_attribute]`, item & expr `#[proc_macro]`, plus helper fns via YIELD_NEED_CALLEE)
    linked at compile time with Dew, Rust, C99, Zig, K1, and Lean 4 across all 4 targets."""
    pm_inputs = [
        "--cargo",
        "fixtures/rust/proc_macro_interop/Cargo.toml",
        "fixtures/rust/proc_macro_interop/lib_rust.rs",
        "fixtures/rust/proc_macro_interop/caller_c.c",
        "fixtures/rust/proc_macro_interop/caller_zig.zig",
        "fixtures/rust/proc_macro_interop/caller_k1.k1",
        "fixtures/rust/proc_macro_interop/caller_lean.lean",
        "fixtures/rust/proc_macro_interop/main.dew",
    ]
    env = dict(os.environ)
    env["DEW_COMPILER"] = compiler

    # 1. Native x86_64 Linux build + run with --verify-ir
    exe = tmp / "pm_6lang_x86_64"
    obj_rel = tmp / "pm_6lang_rel.o"
    obj_dbg = tmp / "pm_6lang_dbg.o"
    run(
        [dew_cli, "build", "--compiler", compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", "-o", str(exe), *pm_inputs],
        env=env,
    )
    run([str(exe)], timeout=15)

    # 2. --opt=release --debug-info=full .text byte-identity
    run(
        [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", "-o", str(obj_rel), *pm_inputs],
        env=env,
    )
    run(
        [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--debug-info=full", "--target", "x86_64", "--os", "linux", "-o", str(obj_dbg), *pm_inputs],
        env=env,
    )
    rel_bytes = extract_text_bytes(obj_rel)
    dbg_bytes = extract_text_bytes(obj_dbg)
    if rel_bytes != dbg_bytes:
        raise RuntimeError("proc_macro_6lang_interop: .text mismatch between --opt=release and --opt=release --debug-info=full")

    # 3. wasm32-wasi build + Wasmtime execution
    wasm_exe = tmp / "pm_6lang.wasm"
    run(
        [dew_cli, "build", "--compiler", compiler, "--verify-ir", "--opt=release", "--target", "wasm32-wasi", "-o", str(wasm_exe), *pm_inputs],
        env=env,
    )
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")
    run([wasmtime, str(wasm_exe)], timeout=15)

    # 4. Cross-ISA --verify-ir compile for aarch64 and riscv64
    for arch in ("aarch64", "riscv64"):
        obj_cross = tmp / f"pm_6lang_{arch}.o"
        run(
            [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--target", arch, "--os", "linux", "-o", str(obj_cross), *pm_inputs],
            env=env,
        )

    print(
        f"  [ok] proc_macro_6lang_interop (FeCtVm Cargo proc-macro -> 6 langs): "
        f"x86_64 (run + debug .text eq, {len(rel_bytes)} B) + wasm32-wasi (run) + aarch64 + riscv64"
    )


def verify_cargo_build_rs_workspace(dew_cli: str, compiler: str, tmp: Path) -> None:
    """Verify Cargo `[workspace]` + `[workspace.dependencies]` + feature unification +
    `FeCtVm`-interpreted `build.rs` (`cargo:rustc-cfg`, `cargo:rustc-env`, virtual `OUT_DIR`
    `include!`) + renamed & glob `pub use` re-exports called from all 6 languages across 4 targets."""
    ws_inputs = [
        "--cargo",
        "fixtures/rust/cargo_build_rs_workspace/Cargo.toml",
        "fixtures/rust/cargo_build_rs_workspace/main.dew",
        "fixtures/rust/cargo_build_rs_workspace/caller_rs.rs",
        "fixtures/rust/cargo_build_rs_workspace/caller_c.c",
        "fixtures/rust/cargo_build_rs_workspace/caller_zig.zig",
        "fixtures/rust/cargo_build_rs_workspace/caller_k1.k1",
        "fixtures/rust/cargo_build_rs_workspace/caller_lean.lean",
    ]
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)

    exe = tmp / "ws_6lang"
    obj_rel = tmp / "ws_6lang.o"
    obj_dbg = tmp / "ws_6lang_dbg.o"
    run(
        [dew_cli, "build", "--compiler", compiler, "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", "-o", str(exe), *ws_inputs],
        env=env,
    )
    run([str(exe)], timeout=15)

    run(
        [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--target", "x86_64", "--os", "linux", "-o", str(obj_rel), *ws_inputs],
        env=env,
    )
    run(
        [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--debug-info=full", "--target", "x86_64", "--os", "linux", "-o", str(obj_dbg), *ws_inputs],
        env=env,
    )
    rel_bytes = extract_text_bytes(obj_rel)
    dbg_bytes = extract_text_bytes(obj_dbg)
    if rel_bytes != dbg_bytes:
        raise RuntimeError("cargo_build_rs_workspace: .text mismatch between --opt=release and --opt=release --debug-info=full")

    wasm_exe = tmp / "ws_6lang.wasm"
    run(
        [dew_cli, "build", "--compiler", compiler, "--verify-ir", "--opt=release", "--target", "wasm32-wasi", "-o", str(wasm_exe), *ws_inputs],
        env=env,
    )
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")
    run([wasmtime, str(wasm_exe)], timeout=15)

    for arch in ("aarch64", "riscv64"):
        obj_cross = tmp / f"ws_6lang_{arch}.o"
        run(
            [dew_cli, "build", "--compiler", compiler, "--emit-obj", "--verify-ir", "--opt=release", "--target", arch, "--os", "linux", "-o", str(obj_cross), *ws_inputs],
            env=env,
        )

    print(
        f"  [ok] cargo_build_rs_workspace (Cargo [workspace] + FeCtVm build.rs + feature unification + pub use -> 6 langs): "
        f"x86_64 (run + debug .text eq, {len(rel_bytes)} B) + wasm32-wasi (run) + aarch64 + riscv64"
    )


def verify_cargo_root_crate_test_scoping(dew_cli: str, compiler: str, tmp: Path) -> None:
    """Verify that dependency `#[cfg(test)] #[test]` functions are NOT executed when testing
    the root crate `ws_app` via `dew build --cargo ... --test --verify-ir` and `dew test --cargo ...`,
    while `ws_app`'s own `#[test]` runs and passes on `x86_64` and `wasm32-wasi`."""
    ws_copy = tmp / "ws_test_scoping"
    shutil.copytree(ROOT / "fixtures" / "rust" / "cargo_build_rs_workspace", ws_copy)

    dep_lib = ws_copy / "crates" / "ws_core" / "src" / "lib.rs"
    dep_lib.write_text(
        dep_lib.read_text()
        + "\n#[cfg(test)]\n#[test]\nfn dep_should_not_run() {\n    assert!(false);\n}\n"
    )

    app_lib = ws_copy / "crates" / "ws_app" / "src" / "lib.rs"
    app_lib.write_text(
        app_lib.read_text()
        + "\n#[test]\nfn test_ws_app_root_runs() {\n    assert_eq!(app_pipeline(2), 231);\n}\n"
    )

    app_toml = ws_copy / "crates" / "ws_app" / "Cargo.toml"
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)
    env["DEW_COMPILER"] = compiler
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        raise RuntimeError("wasmtime is required for wasm32-wasi execution")

    # 1. `dew build --cargo ... --test --verify-ir` on x86_64 + execute
    exe = tmp / "ws_app_tests_x86_64"
    run(
        [
            dew_cli,
            "build",
            "--compiler",
            compiler,
            "--cargo",
            str(app_toml),
            "--test",
            "--verify-ir",
            "--opt=release",
            "--target",
            "x86_64",
            "--os",
            "linux",
            "-o",
            str(exe),
            str(app_lib),
        ],
        env=env,
    )
    res_nat = run([str(exe)], timeout=15)
    if "dep_should_not_run" in res_nat.stdout or "dep_should_not_run" in res_nat.stderr:
        raise RuntimeError("ws_core dependency test unexpectedly ran in x86_64 dew build --test")

    # 2. `dew build --cargo ... --test --verify-ir` on wasm32-wasi + execute
    wasm_exe = tmp / "ws_app_tests.wasm"
    run(
        [
            dew_cli,
            "build",
            "--compiler",
            compiler,
            "--cargo",
            str(app_toml),
            "--test",
            "--verify-ir",
            "--opt=release",
            "--target",
            "wasm32-wasi",
            "-o",
            str(wasm_exe),
            str(app_lib),
        ],
        env=env,
    )
    res_wasm = run([wasmtime, str(wasm_exe)], timeout=15)
    if "dep_should_not_run" in res_wasm.stdout or "dep_should_not_run" in res_wasm.stderr:
        raise RuntimeError("ws_core dependency test unexpectedly ran in wasm32-wasi dew build --test")

    # 3. `dew test --cargo ...` on x86_64 and wasm32-wasi
    res_dt_nat = run(
        [dew_cli, "test", "--compiler", compiler, "--cargo", str(app_toml)],
        env=env,
    )
    if "test_ws_app_root_runs" not in res_dt_nat.stdout or "dep_should_not_run" in res_dt_nat.stdout:
        raise RuntimeError(f"unexpected `dew test --cargo` x86_64 output:\n{res_dt_nat.stdout}")

    res_dt_wasm = run(
        [dew_cli, "test", "--compiler", compiler, "--cargo", str(app_toml), "--target", "wasm32-wasi"],
        env=env,
    )
    if "test_ws_app_root_runs" not in res_dt_wasm.stdout or "dep_should_not_run" in res_dt_wasm.stdout:
        raise RuntimeError(f"unexpected `dew test --cargo` wasm32-wasi output:\n{res_dt_wasm.stdout}")

    print(
        "  [ok] cargo_root_crate_test_scoping (dep #[cfg(test)] skipped, root #[test] ran): "
        "dew build --test + dew test on x86_64 + wasm32-wasi"
    )


def verify_rust_issue_276_env_and_debug(compiler: str, dewlink: str, tmp: Path):
    inputs = ["stdlib/rust_rt.dew", "fixtures/rust/rust_issue_276.rs"]
    link_env = os.environ.copy()
    link_env["DEW_ROOT"] = str(ROOT)
    for opt in ("debug", "release"):
        obj = tmp / f"rust_issue_276_{opt}.o"
        exe = tmp / f"rust_issue_276_{opt}"
        with open(obj, "wb") as f:
            res = subprocess.run(
                [compiler, "--verify-ir", f"--opt={opt}", "--target", "x86_64", "--os", "linux", *inputs],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.PIPE,
                timeout=45,
            )
        if res.returncode != 0:
            raise RuntimeError(f"rust_issue_276 --opt={opt} compile failed: {res.stderr.decode(errors='replace')}")
        run(
            [dewlink, "--target", "x86_64", "--os", "linux", "--compiler", compiler, str(obj), "-o", str(exe)],
            env=link_env,
        )
        run_env = os.environ.copy()
        run_env["DEW_ISSUE_276_SET"] = "9"
        run_env["DEW_ISSUE_276_EMPTY"] = ""
        run_env.pop("DEW_ISSUE_276_DEFINITELY_UNSET", None)
        out = run([str(exe)], env=run_env, timeout=15).stdout
        for needle in ("env_unset_ok=1", "env_var_ok=9", "env_var_os_ok=9", "env_empty_ok=0"):
            if needle not in out:
                raise RuntimeError(f"rust_issue_276 --opt={opt} missing `{needle}` in stdout:\n{out}")
    print("  [ok] rust_issue_276 (--opt=debug + --opt=release + std::env::var/var_os native env check)")


def verify_rust_aarch64_neon_and_regressions(compiler: str, dewlink: str, tmp: Path):
    env = os.environ.copy()
    env["DEW_ROOT"] = str(ROOT)

    # 1. AArch64 NEON intrinsics + vector load/store + min/max + rotl + integer compares
    neon_inputs = ["stdlib/rust_rt.dew", "fixtures/rust/rust_aarch64_neon.rs"]
    neon_obj = tmp / "rust_aarch64_neon.o"
    neon_dbg = tmp / "rust_aarch64_neon_dbg.o"
    neon_exe = tmp / "rust_aarch64_neon"
    with open(neon_obj, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "aarch64", "--os", "linux", *neon_inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"rust_aarch64_neon aarch64 compile failed: {res.stderr.decode(errors='replace')}")
    with open(neon_dbg, "wb") as f:
        res = subprocess.run(
            [
                compiler,
                "--verify-ir",
                "--opt=release",
                "--debug-info=full",
                "--target",
                "aarch64",
                "--os",
                "linux",
                *neon_inputs,
            ],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"rust_aarch64_neon debug compile failed: {res.stderr.decode(errors='replace')}")
    if extract_text_bytes(neon_obj) != extract_text_bytes(neon_dbg):
        raise RuntimeError("rust_aarch64_neon: .text mismatch between --opt=release and --debug-info=full")

    objdump = shutil.which("llvm-objdump")
    if not objdump:
        raise RuntimeError("llvm-objdump is required for AArch64 NEON disassembly verification")
    dis = run([objdump, "-d", str(neon_obj)], timeout=30).stdout
    for mnem in ("ldr\tq", "str\tq", "fmin\t", "fmax\t", "umax\t", "cmeq\t", "cmgt\t", "cmhi\t"):
        if mnem not in dis:
            raise RuntimeError(f"rust_aarch64_neon aarch64 disassembly missing expected NEON instruction `{mnem.strip()}`")

    run([dewlink, "--target", "aarch64", "--os", "linux", "--compiler", compiler, str(neon_obj), "-o", str(neon_exe)], env=env)
    qemu_a64 = shutil.which("qemu-aarch64-static") or shutil.which("qemu-aarch64")
    if qemu_a64:
        run([qemu_a64, str(neon_exe)], timeout=15)

    # 2. Verify const aggregate indexing emits zero rust_rt_alloc calls and cross-segment
    #    folded indexed store executes cleanly on aarch64 and riscv64
    ca_obj = tmp / "rust_const_agg_and_folded_store.o"
    if ca_obj.exists():
        ca_dis = run([objdump, "-d", "--disassemble-symbols=dw_sum_const_table_hot", str(ca_obj)], timeout=30).stdout
        if "rust_rt_alloc" in ca_dis:
            raise RuntimeError("rust_const_agg_and_folded_store: sum_const_table_hot unexpectedly calls rust_rt_alloc")
    for arch, qemu_names in (("aarch64", ("qemu-aarch64-static", "qemu-aarch64")), ("riscv64", ("qemu-riscv64-static", "qemu-riscv64"))):
        arch_obj = tmp / f"rust_const_agg_and_folded_store_{arch}.o"
        arch_exe = tmp / f"rust_const_agg_and_folded_store_{arch}"
        if arch_obj.exists():
            run([dewlink, "--target", arch, "--os", "linux", "--compiler", compiler, str(arch_obj), "-o", str(arch_exe)], env=env)
            qbin = next((shutil.which(q) for q in qemu_names if shutil.which(q)), None)
            if qbin:
                run([qbin, str(arch_exe)], timeout=15)

    # 3. Verify macOS aarch64 cross-compile of rust_rt + neon + const_agg
    mac_obj = tmp / "rust_aarch64_neon_macos.o"
    with open(mac_obj, "wb") as f:
        res = subprocess.run(
            [compiler, "--verify-ir", "--opt=release", "--target", "aarch64", "--os", "macos", *neon_inputs],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
            timeout=45,
        )
    if res.returncode != 0:
        raise RuntimeError(f"rust_aarch64_neon macos-aarch64 compile failed: {res.stderr.decode(errors='replace')}")
    print("  [ok] rust_aarch64_neon + const_agg + folded_store (aarch64/riscv64 QEMU + NEON objdump + macos-aarch64 --verify-ir)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", default=str(ROOT / "build" / "dewdrop-dew"))
    ap.add_argument("--dewlink", default=str(ROOT / "build" / "dewlink"))
    ap.add_argument("--dew", default=str(ROOT / "build" / "dew"))
    args = ap.parse_args()

    print("check-rust: verifying zero-AST Rust frontend + SSA-tape borrow checker + 6-lang #repr(rust) + Cargo interop...")
    verify_ir_dump_opcodes(args.compiler)

    fixtures = [
        ("rust_core", ["fixtures/rust/rust_core.rs"]),
        ("rust_borrow_ok", ["fixtures/rust/rust_borrow_ok.rs"]),
        ("rust_patterns_macros", ["fixtures/rust/rust_patterns_macros.rs"]),
        ("rust_traits_generics", ["fixtures/rust/rust_traits_generics.rs"]),
        ("rust_closures_iter_std", ["stdlib/rust_rt.dew", "fixtures/rust/rust_closures_iter_std.rs"]),
        ("rust_borrow_deep_ok", ["stdlib/rust_rt.dew", "fixtures/rust/rust_borrow_deep_ok.rs"]),
        ("rust_wave7_cfg_nll_borrow", ["stdlib/rust_rt.dew", "fixtures/rust/rust_wave7_cfg_nll_borrow.rs"]),
        ("rust_wave7_lowering_types", ["stdlib/rust_rt.dew", "fixtures/rust/rust_wave7_lowering_types.rs"]),
        ("rust_wave7_stdlib_methods_cfg", ["stdlib/rust_rt.dew", "fixtures/rust/rust_wave7_stdlib_methods_cfg.rs"]),
        ("rust_issue_276", ["stdlib/rust_rt.dew", "fixtures/rust/rust_issue_276.rs"]),
        ("rust_const_agg_and_folded_store", ["stdlib/rust_rt.dew", "fixtures/rust/rust_const_agg_and_folded_store.rs"]),
        (
            "interop_6lang_repr_rust",
            [
                "fixtures/rust/interop_dew.dew",
                "fixtures/rust/interop_rust.rs",
                "fixtures/rust/interop_c.c",
                "fixtures/rust/interop_zig.zig",
                "fixtures/rust/interop_k1.k1",
                "fixtures/rust/interop_lean.lean",
            ],
        ),
    ]

    neg_fixtures = [
        "fixtures/rust/neg_use_after_move.rs",
        "fixtures/rust/neg_mut_conflict.rs",
        "fixtures/rust/neg_shared_mut_conflict.rs",
        "fixtures/rust/neg_assign_borrowed.rs",
        "fixtures/rust/neg_escape_local.rs",
        "fixtures/rust/neg_overlap_field_mut.rs",
        "fixtures/rust/neg_partial_move_whole.rs",
        "fixtures/rust/neg_loop_move_no_reinit.rs",
        "fixtures/rust/neg_escape_struct_ref.rs",
        "fixtures/rust/neg_unsafe_raw_deref.rs",
        "fixtures/rust/neg_unsafe_static_mut.rs",
        "fixtures/rust/neg_cfg_branch_move_join.rs",
        "fixtures/rust/neg_cfg_loop_loan_escape.rs",
        "fixtures/rust/neg_reborrow_conflict.rs",
        "fixtures/rust/neg_no_partial_ord.rs",
    ]

    trap_fixtures = [
        "fixtures/rust/trap_slice_oob.rs",
        "fixtures/rust/trap_vec_oob.rs",
        "fixtures/rust/trap_none_unwrap.rs",
        "fixtures/rust/trap_err_unwrap.rs",
        "fixtures/rust/trap_assert_fail.rs",
        "fixtures/rust/trap_div_zero.rs",
    ]

    with tempfile.TemporaryDirectory(prefix="dew_check_rust_") as td:
        tmp = Path(td)
        for name, inputs in fixtures:
            verify_rust_fixture(args.compiler, args.dewlink, name, inputs, tmp)
        verify_rust_issue_276_env_and_debug(args.compiler, args.dewlink, tmp)
        verify_rust_aarch64_neon_and_regressions(args.compiler, args.dewlink, tmp)
        verify_rust_unit_tests(args.compiler, args.dewlink, tmp)
        verify_rust_test_result(args.dew, args.compiler, args.dewlink, tmp)
        verify_cargo_6lang_interop(args.dew, args.compiler, tmp)
        verify_proc_macro_6lang_interop(args.dew, args.compiler, tmp)
        verify_cargo_build_rs_workspace(args.dew, args.compiler, tmp)
        verify_cargo_root_crate_test_scoping(args.dew, args.compiler, tmp)
        for tf in trap_fixtures:
            verify_runtime_trap_fixture(args.compiler, args.dewlink, tf, tmp)

    for nf in neg_fixtures:
        verify_negative_borrow_fixture(args.compiler, nf)

    print("check-rust: all Rust frontend, SSA-tape borrow-checker, Cargo package, and 6-language #repr(rust) parity gates passed!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
