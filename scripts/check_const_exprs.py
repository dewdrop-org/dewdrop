#!/usr/bin/env python3
"""End-to-end verification of compile-time constant expressions in global `const`."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from native_link import dewlink_command

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build" / "dewdrop-dew"
DEW_CLI = ROOT / "build" / "dew"
FIXTURE = ROOT / "fixtures" / "const-exprs.dew"


def compile_source(work: Path, name: str, files: dict[str, str], target: str = "x86_64"):
    sub = work / name
    sub.mkdir(parents=True, exist_ok=True)
    paths = []
    for fname, content in files.items():
        p = sub / fname
        p.write_text(content, encoding="utf-8")
        paths.append(str(p))
    obj = sub / f"{name}.out"
    with obj.open("wb") as out_fp:
        proc = subprocess.run(
            [str(COMPILER), f"--target={target}", *paths],
            cwd=ROOT,
            stdout=out_fp,
            stderr=subprocess.PIPE,
        )
    return proc.returncode, proc.stderr.decode("utf-8", errors="replace"), obj


def run_positive_fixture(work: Path) -> None:
    # 1. Native Linux x86-64 compile + link + execute
    obj = work / "const-exprs.o"
    exe = work / "const-exprs"
    with obj.open("wb") as out_fp:
        proc = subprocess.run(
            [str(COMPILER), "--target=x86_64", str(FIXTURE)],
            cwd=ROOT,
            stdout=out_fp,
            stderr=subprocess.PIPE,
        )
    assert proc.returncode == 0, f"x86-64 compile failed:\n{proc.stderr.decode()}"
    link = subprocess.run(
        dewlink_command("linux-x86_64", obj, exe, "--compiler", COMPILER),
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert link.returncode == 0, f"dewlink failed:\n{link.stdout}\n{link.stderr}"
    run = subprocess.run([str(exe)], capture_output=True)
    assert run.returncode == 42, f"const-exprs native returned {run.returncode}, expected 42"

    # 2. Wasm32-WASI compile + execute via wasmtime if present
    wasm_out = work / "const-exprs.wasm"
    build_w = subprocess.run(
        [str(DEW_CLI), "build", "--target=wasm32-wasi", "-o", str(wasm_out), str(FIXTURE)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert build_w.returncode == 0, f"wasm32-wasi build failed:\n{build_w.stdout}\n{build_w.stderr}"
    wasmtime = shutil.which("wasmtime")
    if wasmtime:
        wrun = subprocess.run([wasmtime, str(wasm_out)], capture_output=True, text=True)
        assert wrun.returncode == 42, (
            f"wasmtime returned rc={wrun.returncode}, stdout={wrun.stdout!r}, stderr={wrun.stderr!r}"
        )

    # 3. Cross-file local const visibility: same-file ok, other-file rejected
    rc_ok, err_ok, _ = compile_source(
        work,
        "local_ok",
        {
            "a.dew": "local const BASE: U32 = 10\nlocal const NEXT: U32 = BASE * 2 + 1\nfn a_val() -> U32 { NEXT }\n",
            "b.dew": "local const BASE: U32 = 100\nlocal const NEXT: U32 = BASE + 5\npub fn main() -> U32 { a_val() + NEXT }\n",
        },
    )
    assert rc_ok == 0, f"same-file local const exprs should compile, got: {err_ok}"

    rc_bad, err_bad, _ = compile_source(
        work,
        "local_bad",
        {
            "a.dew": "local const SECRET: U32 = 7\n",
            "b.dew": "const LEAK: U32 = SECRET + 1\npub fn main() -> U32 { LEAK }\n",
        },
    )
    assert rc_bad != 0, "cross-file reference to local const in const expr must be rejected"


def run_negative_cases(work: Path) -> None:
    cases = [
        ("u32_add_ovf", "const X: U32 = 0xFFFF_FFFF + 1\npub fn main() -> U32 { X }\n"),
        ("u32_sub_unf", "const X: U32 = 0 - 1\npub fn main() -> U32 { X }\n"),
        ("u32_mul_ovf", "const X: U32 = 0x10000 * 0x10000\npub fn main() -> U32 { X }\n"),
        ("u8_add_ovf", "const X: U8 = 200 + 100\npub fn main() -> U32 { u32_from_u8(X) }\n"),
        ("u64_add_ovf", "const X: U64 = 0xFFFF_FFFF_FFFF_FFFF + 1\npub fn main() -> U32 { u32_low(X) }\n"),
        ("u64_mul_ovf", "const X: U64 = 0x1_0000_0000 * 0x1_0000_0000\npub fn main() -> U32 { u32_low(X) }\n"),
        ("i32_add_ovf", "const X: I32 = 2147483647 + 1\npub fn main() -> U32 { 0 }\n"),
        ("i32_sub_ovf", "const X: I32 = -2147483648 - 1\npub fn main() -> U32 { 0 }\n"),
        ("i32_mul_ovf", "const X: I32 = 100000 * 100000\npub fn main() -> U32 { 0 }\n"),
        ("i64_add_ovf", "const X: I64 = 9223372036854775807 + 1\npub fn main() -> U32 { 0 }\n"),
        ("i64_sub_ovf", "const X: I64 = -9223372036854775808 - 1\npub fn main() -> U32 { 0 }\n"),
        ("i64_mul_min_neg1", "const MIN: I64 = -9223372036854775808\nconst X: I64 = MIN * -1\npub fn main() -> U32 { 0 }\n"),
        ("neg_i32_min", "const MIN: I32 = -2147483648\nconst X: I32 = -MIN\npub fn main() -> U32 { 0 }\n"),
        ("neg_unsigned", "const A: U32 = 1\nconst X: U32 = -A\npub fn main() -> U32 { X }\n"),
        ("shift_u8_8", "const X: U8 = 1 << 8\npub fn main() -> U32 { u32_from_u8(X) }\n"),
        ("shift_u32_32", "const X: U32 = 1 << 32\npub fn main() -> U32 { X }\n"),
        ("shift_u64_64", "const X: U64 = 1 >> 64\npub fn main() -> U32 { u32_low(X) }\n"),
        ("shift_neg", "const X: I32 = 1 << -1\npub fn main() -> U32 { 0 }\n"),
        ("div_zero", "const X: U32 = 10 / 0\npub fn main() -> U32 { X }\n"),
        ("rem_zero", "const X: I32 = 10 % 0\npub fn main() -> U32 { 0 }\n"),
        ("div_min_neg1", "const X: I32 = -2147483648 / -1\npub fn main() -> U32 { 0 }\n"),
        ("type_mismatch_u32_u64", "const X = 1u32 + 2u64\npub fn main() -> U32 { 0 }\n"),
        ("type_mismatch_u32_i32", "const X = 1u32 + 1i32\npub fn main() -> U32 { 0 }\n"),
        ("type_mismatch_unsuf_u32", "const X = 1 + 2u32\npub fn main() -> U32 { 0 }\n"),
        ("cycle_direct", "const A: U32 = A + 1\npub fn main() -> U32 { A }\n"),
        ("cycle_mutual", "const A: U32 = B + 1\nconst B: U32 = A + 1\npub fn main() -> U32 { A }\n"),
        ("not_bool", "const X: Bool = ~true\npub fn main() -> U32 { 0 }\n"),
        ("float_add", "const X: F64 = 1.0 + 2.0\npub fn main() -> U32 { 0 }\n"),
    ]
    for name, src in cases:
        rc, _err, _ = compile_source(work, f"neg_{name}", {"test.dew": src})
        assert rc != 0, f"negative const-expr case `{name}` unexpectedly compiled!\n{src}"


def main() -> int:
    if not COMPILER.exists():
        raise SystemExit(f"Missing {COMPILER}; run `just self-host` first.")
    with tempfile.TemporaryDirectory(prefix="dew-const-exprs-") as tmp_str:
        work = Path(tmp_str)
        run_positive_fixture(work)
        run_negative_cases(work)
    print("DEW CONST EXPRESSION TESTS PASSED (native x86-64, wasm32, local visibility, 28 negative overflow/shift/cycle/type checks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
