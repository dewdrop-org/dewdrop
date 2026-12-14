#!/usr/bin/env python3
"""Verify `b'x'` byte character literals across native, Wasm, cross-targets, and negative diagnostics."""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys
import tempfile

from native_link import dewlink_command

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "byte-char-literals.dew"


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
    args = [str(compiler), "--target", target]
    if os_name is not None:
        args.extend(["--os", os_name])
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
    res = build_and_run_native(compiler, tmp, "bchar_native", FIXTURE)
    if res.returncode != 0:
        raise AssertionError(
            f"native fixture failed with exit {res.returncode}\n"
            f"stderr:\n{res.stderr.decode('utf-8', 'replace')}"
        )

    wres = build_and_run_wasm(compiler, tmp, "bchar_wasm", FIXTURE)
    if wres.returncode != 0:
        raise AssertionError(
            f"wasm fixture failed with exit {wres.returncode}\n"
            f"stderr:\n{wres.stderr.decode('utf-8', 'replace')}"
        )

    for arch, qemu in [("aarch64", "qemu-aarch64"), ("riscv64", "qemu-riscv64")]:
        obj = tmp / f"bchar_{arch}.o"
        exe = tmp / f"bchar_{arch}.exe"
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


def check_negative_cases(compiler: pathlib.Path, tmp: pathlib.Path) -> None:
    negatives = [
        ("empty_bchar", "pub fn main() -> U32 { let _ = b''; 0u32 }\n"),
        ("multi_byte_bchar", "pub fn main() -> U32 { let _ = b'ab'; 0u32 }\n"),
        ("unicode_escape_bchar", "pub fn main() -> U32 { let _ = b'\\u{41}'; 0u32 }\n"),
        ("non_ascii_bchar", "pub fn main() -> U32 { let _ = b'\u00e9'; 0u32 }\n"),
        ("bad_escape_bchar", "pub fn main() -> U32 { let _ = b'\\q'; 0u32 }\n"),
        ("short_hex_bchar", "pub fn main() -> U32 { let _ = b'\\x1'; 0u32 }\n"),
        ("bad_hex_bchar", "pub fn main() -> U32 { let _ = b'\\xGG'; 0u32 }\n"),
        ("unterminated_bchar", "pub fn main() -> U32 { let _ = b'a\n; 0u32 }\n"),
        ("type_mismatch_u32", "pub fn main() -> U32 { let x: U32 = b'a'; x }\n"),
        ("match_u32_with_bchar", "pub fn main() -> U32 { match 65u32 { b'A' => 1u32; _ => 0u32 } }\n"),
        ("match_u8_with_char", "pub fn main() -> U32 { match 65u8 { 'A' => 1u32; _ => 0u32 } }\n"),
        ("wide_char_not_supported", "pub fn main() -> U32 { let _ = w'a'; 0u32 }\n"),
    ]
    for name, source in negatives:
        path = tmp / f"neg_{name}.dew"
        path.write_text(source, encoding="utf-8")
        proc = compile_source(compiler, path, expect_ok=False)
        stderr = proc.stderr.decode("utf-8", "replace")
        if "dewdrop:" not in stderr:
            raise AssertionError(f"{name}: expected dewdrop diagnostic, got:\n{stderr}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify b'x' byte character literals.")
    parser.add_argument("--compiler", type=pathlib.Path, required=True)
    args = parser.parse_args()
    compiler = args.compiler.resolve()

    with tempfile.TemporaryDirectory(prefix="dew-byte-char-") as raw_tmp:
        tmp = pathlib.Path(raw_tmp)
        check_positive_fixture(compiler, tmp)
        check_negative_cases(compiler, tmp)

    print("byte character literal (b'x') checks passed")


if __name__ == "__main__":
    main()
