#!/usr/bin/env python3
"""Verify unary `&T` reference type syntax across native, Wasm, cross-targets, and diagnostics."""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys
import tempfile

from native_link import dewlink_command

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "unary-ref-types.dew"


def run(cmd: list[str], *, cwd: pathlib.Path = ROOT, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, check=False, timeout=60)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed ({proc.returncode}): {cmd}\n"
            f"stdout:\n{proc.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc


def compile_source(
    compiler: pathlib.Path,
    src_path: pathlib.Path,
    *,
    target: str = "x86_64",
    os_name: str | None = "linux",
    expect_ok: bool = True,
) -> subprocess.CompletedProcess:
    args = [str(compiler), f"--target={target}"]
    if os_name is not None:
        args.append(f"--os={os_name}")
    args.append(str(src_path))
    proc = run(args, check=False)
    if expect_ok and proc.returncode != 0:
        raise AssertionError(
            f"expected compile success for {src_path} ({target}), got {proc.returncode}\n"
            f"stderr:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    if not expect_ok and proc.returncode == 0:
        raise AssertionError(f"expected compile failure for {src_path} ({target}), but compilation succeeded")
    return proc


def build_and_run_native(compiler: pathlib.Path, tmp: pathlib.Path, name: str, src_path: pathlib.Path) -> subprocess.CompletedProcess:
    obj = tmp / f"{name}.o"
    exe = tmp / f"{name}.exe"
    proc = compile_source(compiler, src_path, target="x86_64", os_name="linux", expect_ok=True)
    obj.write_bytes(proc.stdout)
    run(dewlink_command("linux-x86_64", obj, exe, "--compiler", compiler))
    return run([str(exe)], check=False)


def build_and_run_wasm(compiler: pathlib.Path, tmp: pathlib.Path, name: str, src_path: pathlib.Path) -> subprocess.CompletedProcess:
    wasm_obj = tmp / f"{name}.wasm"
    wasm_cmd = tmp / f"{name}-cmd.wasm"
    proc = compile_source(compiler, src_path, target="wasm32-wasi", os_name=None, expect_ok=True)
    wasm_obj.write_bytes(proc.stdout)
    run([sys.executable, str(ROOT / "scripts" / "link_wasm.py"), str(wasm_obj), str(wasm_cmd)])
    wasmtime = shutil.which("wasmtime")
    if wasmtime:
        return run([wasmtime, str(wasm_cmd)], check=False)
    # Fallback to Python wasmtime module
    code = (
        "import sys, wasmtime\n"
        "cfg = wasmtime.Config(); cfg.wasm_multi_memory = True\n"
        "engine = wasmtime.Engine(cfg)\n"
        "linker = wasmtime.Linker(engine); linker.define_wasi()\n"
        "store = wasmtime.Store(engine)\n"
        "wasi = wasmtime.WasiConfig(); store.set_wasi(wasi)\n"
        "mod = wasmtime.Module.from_file(engine, sys.argv[1])\n"
        "inst = linker.instantiate(store, mod)\n"
        "try:\n"
        "    inst.exports(store)['_start'](store)\n"
        "except wasmtime.ExitTrap as e:\n"
        "    sys.exit(e.code)\n"
        "except wasmtime.Trap as e:\n"
        "    sys.stderr.write(str(e) + '\\n')\n"
        "    sys.exit(70)\n"
    )
    return run([sys.executable, "-c", code, str(wasm_cmd)], check=False)


def check_positive_fixture(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    # 1. Native Linux x86-64
    res = build_and_run_native(compiler, tmp, "unary_ref_native", FIXTURE)
    if res.returncode != 0:
        raise AssertionError(
            f"native fixture failed with exit {res.returncode}\n"
            f"stderr:\n{res.stderr.decode('utf-8', 'replace')}"
        )

    # 2. Wasmtime (wasm32-wasi)
    wres = build_and_run_wasm(compiler, tmp, "unary_ref_wasm", FIXTURE)
    if wres.returncode != 0:
        raise AssertionError(
            f"wasm fixture failed with exit {wres.returncode}\n"
            f"stderr:\n{wres.stderr.decode('utf-8', 'replace')}"
        )

    # 3. Cross-compile AArch64 and RV64 (and run under QEMU if available)
    for arch, qemu in [("aarch64", "qemu-aarch64"), ("riscv64", "qemu-riscv64")]:
        obj = tmp / f"unary_ref_{arch}.o"
        exe = tmp / f"unary_ref_{arch}.exe"
        proc = compile_source(compiler, FIXTURE, target=arch, os_name="linux", expect_ok=True)
        obj.write_bytes(proc.stdout)
        run(dewlink_command(f"linux-{arch}", obj, exe, "--compiler", compiler))
        qemu_bin = shutil.which(qemu)
        if qemu_bin:
            qres = run([qemu_bin, str(exe)], check=False)
            if qres.returncode != 0:
                raise AssertionError(
                    f"{arch} fixture failed under {qemu} with exit {qres.returncode}\n"
                    f"stderr:\n{qres.stderr.decode('utf-8', 'replace')}"
                )


def check_ref_syntax_removed(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    """Verify legacy `Ref<T>` syntax and `Ref::` namespace are rejected."""
    removed_cases = [
        ("legacy_ref_scalar", "fn f(r: Ref<U32>) -> U32 { ref_get(r) }\npub fn main() -> U32 { 0u32 }\n", "unknown type"),
        ("legacy_ref_array", "fn f(xs: Ref<Array<U32>>) -> U32 { xs.len }\npub fn main() -> U32 { 0u32 }\n", "unknown type"),
        ("legacy_ref_struct", "struct Point { x: U32 }\nfn f(p: Ref<Point>) -> U32 { p.x }\npub fn main() -> U32 { 0u32 }\n", "unknown type"),
        ("legacy_ref_alias", "type Words = Ref<Array<U32>>\npub fn main() -> U32 { 0u32 }\n", "unknown type"),
        ("legacy_ref_namespace", "fn Ref::foo(xs: &Array<U32>) -> U32 { xs.len }\npub fn main() -> U32 { 0u32 }\n", None),
    ]
    for name, source, expect_substr in removed_cases:
        path = tmp / f"removed_{name}.dew"
        path.write_text(source, encoding="utf-8")
        proc = compile_source(compiler, path, expect_ok=False)
        stderr = proc.stderr.decode("utf-8", "replace")
        if "dewdrop:" not in stderr or "-->" not in stderr or "^" not in stderr:
            raise AssertionError(f"{name}: expected formatted dewdrop diagnostic, got:\n{stderr}")
        if expect_substr and expect_substr not in stderr.lower():
            raise AssertionError(f"{name}: expected {expect_substr!r} in stderr, got:\n{stderr}")


def check_stale_ref_traps(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    """Verify generational checked trap semantics (exit 70) are preserved for `&T`."""
    cases = [
        (
            "stale_elem_ref",
            """
fn dangle_elem() -> &U32 {
    let local_arr: Array<U32> = [42u32];
    &local_arr[0u32]
}
pub fn main() -> U32 {
    let stale: &U32 = dangle_elem();
    ref_get(stale)
}
""",
        ),
        (
            "stale_array_view",
            """
fn dangle_view() -> &Array<U32> {
    let local_arr: Array<U32> = [42u32];
    &local_arr
}
pub fn main() -> U32 {
    let stale: &Array<U32> = dangle_view();
    stale[0u32]
}
""",
        ),
    ]
    for name, source in cases:
        path = tmp / f"{name}.dew"
        path.write_text(source, encoding="utf-8")
        res = build_and_run_native(compiler, tmp, name, path)
        if res.returncode != 70:
            raise AssertionError(
                f"{name}: expected native trap exit 70, got {res.returncode}\n"
                f"stderr:\n{res.stderr.decode('utf-8', 'replace')}"
            )
        wres = build_and_run_wasm(compiler, tmp, f"{name}_w", path)
        if wres.returncode == 0:
            raise AssertionError(f"{name}: expected Wasm trap (nonzero exit), got 0")


def check_negative_cases(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    """Verify invalid `&T` forms are rejected cleanly."""
    negatives = [
        ("nested_and_and", "fn f(x: &&U32) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
        ("nested_amp_space_amp", "fn f(x: & &U32) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
        ("multi_enum_ref", "enum Color { Red; Blue }\nfn f(c: &Color) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
        ("fixed_array_ref", "fn f(b: &[U8; 16]) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
        ("unit_ref", "fn f(u: &Unit) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
        ("empty_tuple_ref", "fn f(u: &()) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
        ("missing_type_param", "fn f(x: &) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
        ("missing_type_let", "pub fn main() -> U32 { let x: & = 0u32; 0u32 }\n", None),
        ("unknown_type_after_amp", "fn f(x: &NoSuchType) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", "unknown type"),
        ("export_amp_param", "export fn bad(x: &Array<U32>) -> U32 { 0u32 }\n", None),
        ("extern_amp_param", 'extern "host" { fn bad(x: &U32) -> U32 = "bad" }\npub fn main() -> U32 { 0u32 }\n', None),
        ("sizeof_amp_u32", "pub fn main() -> U32 { let _ = sizeof::<&U32>(); 0u32 }\n", None),
        ("fnptr_amp_param", "fn f(cb: fn(&U32) -> U32) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
        ("fnptr_amp_ret", "fn f(cb: fn(U32) -> &U32) -> U32 { 0u32 }\npub fn main() -> U32 { 0u32 }\n", None),
    ]
    for name, source, expect_substr in negatives:
        path = tmp / f"neg_{name}.dew"
        path.write_text(source, encoding="utf-8")
        proc = compile_source(compiler, path, expect_ok=False)
        stderr = proc.stderr.decode("utf-8", "replace")
        if "dewdrop:" not in stderr or "-->" not in stderr or "^" not in stderr:
            raise AssertionError(f"{name}: expected formatted dewdrop diagnostic, got:\n{stderr}")
        if expect_substr and expect_substr not in stderr.lower():
            raise AssertionError(f"{name}: expected {expect_substr!r} in stderr, got:\n{stderr}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify unary &T reference type syntax.")
    parser.add_argument("--compiler", type=pathlib.Path, required=True)
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    with tempfile.TemporaryDirectory(prefix="dew-unary-ref-") as raw_tmp:
        tmp = pathlib.Path(raw_tmp)
        check_positive_fixture(compiler, tmp)
        check_ref_syntax_removed(compiler, tmp)
        check_stale_ref_traps(compiler, tmp)
        check_negative_cases(compiler, tmp)

    print("unary &T reference type checks passed")


if __name__ == "__main__":
    main()
