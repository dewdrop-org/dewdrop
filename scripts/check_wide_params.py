#!/usr/bin/env python3
"""End-to-end verification of 7..32 parameter support and target spill warnings."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from native_link import C_FLAGS, LINK_FLAGS, dewlink_command, linux_objects

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build" / "dewdrop-dew"
DEW_CLI = ROOT / "build" / "dew"


def check_x86_bool_abi(work: Path):
    source = ROOT / "fixtures" / "x86-bool-abi.dew"
    host = ROOT / "fixtures" / "x86-bool-abi.S"
    obj = work / "x86-bool-abi.o"
    executable = work / "x86-bool-abi"
    with obj.open("wb") as output:
        subprocess.run((COMPILER, "--target=x86_64", source), cwd=ROOT, stdout=output, check=True)

    clang = shutil.which("clang")
    cc = shutil.which("cc")
    if not clang or not cc:
        raise AssertionError("x86 Bool ABI check requires clang and cc")
    args = SimpleNamespace(
        runtime_dew=COMPILER,
        vectors_enabled="true",
        compiler_host=False,
        clang=clang,
        native_debug_info="none",
        debugger_host=False,
        native_debug_inspect=False,
    )
    runtime_work = work / "bool-runtime"
    runtime_work.mkdir()
    runtime = linux_objects(args, runtime_work, "x86_64")
    subprocess.run(
        (cc, *C_FLAGS, "-march=x86-64", "-fuse-ld=bfd", *LINK_FLAGS,
         *runtime, host, obj, "-o", executable),
        cwd=ROOT,
        check=True,
    )
    result = subprocess.run((executable,), capture_output=True)
    assert result.returncode == 42, (
        f"x86 Bool ABI normalization returned {result.returncode}, "
        f"stdout={result.stdout!r}, stderr={result.stderr!r}"
    )


def build_and_run_native(work: Path, name: str, source: str, arch: str = "x86_64"):
    src = work / f"{name}.dew"
    obj = work / f"{name}.o"
    exe = work / f"{name}_{arch}"
    src.write_text(source, encoding="utf-8")
    with obj.open("wb") as out_fp:
        proc = subprocess.run(
            [str(COMPILER), f"--target={arch}", str(src)],
            cwd=ROOT,
            stdout=out_fp,
            stderr=subprocess.PIPE,
        )
    stderr = proc.stderr.decode("utf-8", errors="replace")
    if proc.returncode != 0:
        return proc.returncode, stderr, None

    platform = f"linux-{arch}"
    link = subprocess.run(
        dewlink_command(platform, obj, exe, "--compiler", COMPILER),
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if link.returncode != 0:
        raise AssertionError(f"dewlink failed for {name} ({arch}):\n{link.stdout}\n{link.stderr}")

    if arch == "x86_64":
        run = subprocess.run([str(exe)], capture_output=True)
        return 0, stderr, run.returncode
    qemu = shutil.which(f"qemu-{arch}") or shutil.which(f"qemu-{arch}-static")
    if qemu:
        cmd = [qemu]
        if arch == "riscv64":
            cmd.extend(["-cpu", "rv64,v=true,vext_spec=v1.0,vlen=128,elen=64"])
        cmd.append(str(exe))
        run = subprocess.run(cmd, capture_output=True)
        return 0, stderr, run.returncode
    return 0, stderr, None


def make_n_param_source(n: int) -> tuple[str, int]:
    params = ", ".join(f"p{i}: U32" for i in range(n))
    terms = " + ".join(f"p{i} * {i + 1}u32" for i in range(n))
    args = ", ".join(str(i + 3) for i in range(n))
    expected = sum((i + 3) * (i + 1) for i in range(n)) % 256
    src = (
        f"fn sum_{n}({params}) -> U32 {{\n"
        f"    ({terms}) % 256u32\n"
        f"}}\n"
        f"pub fn main() -> U32 {{\n"
        f"    sum_{n}({args})\n"
        f"}}\n"
    )
    return src, expected


def main() -> int:
    if not COMPILER.exists():
        raise SystemExit(f"Missing {COMPILER}; run `just self-host` first.")

    with tempfile.TemporaryDirectory(prefix="dew-wide-params-") as tmp_str:
        work = Path(tmp_str)

        # 1. x86-64: 6 params -> NO warning; 7, 12, 32 params -> warning mentioning 6 + exact execution
        src6, exp6 = make_n_param_source(6)
        rc, err, run_rc = build_and_run_native(work, "p6", src6, "x86_64")
        assert rc == 0 and err == "", f"Expected 0 warnings for 6 params on x86-64, got rc={rc} err={err!r}"
        assert run_rc == exp6, f"p6 x86-64 returned {run_rc}, expected {exp6}"

        for n in (7, 9, 12, 32):
            src, exp = make_n_param_source(n)
            rc, err, run_rc = build_and_run_native(work, f"p{n}", src, "x86_64")
            assert rc == 0, f"p{n} x86-64 failed: {err}"
            assert "Please consider using up to 6 parameters for this function" in err, (
                f"Expected x86-64 spill warning (limit 6) for p{n}, got: {err!r}"
            )
            assert run_rc == exp, f"p{n} x86-64 returned {run_rc}, expected {exp}"

        check_x86_bool_abi(work)

        # 2. Mixed types (I32, U64, F64, Bool, U8) + 9 floats (spilling FP too!) + struct return with 8 params
        mixed_src = """
struct Pair {
    first: U32
    second: U32
}

fn mix_types(
    a: U32, b: U64, c: U32, d: Bool, e: U8, f: U32,
    g: U32, h: U64, i: F64, j: F64, k: F64, l: F64,
    m: F64, n: F64, o: F64, p: F64, q: F64, r: U32
) -> Pair {
    let base = a + u32_low(b) + c + (if d { 1u32 } else { 0u32 }) + u32_from_u8(e) + f + g + u32_low(h) + r;
    let fsum = if i + j + k + l + m + n + o + p + q == 45.0f64 { 10u32 } else { 0u32 };
    Pair::{ first: base; second: fsum }
}

pub fn main() -> U32 {
    let res = mix_types(
        1u32, 2u64, 3u32, true, 4u8, 5u32,
        6u32, 7u64, 1.0f64, 2.0f64, 3.0f64, 4.0f64,
        5.0f64, 6.0f64, 7.0f64, 8.0f64, 9.0f64, 8u32
    );
    res.first + res.second
}
"""
        # 1+2+3+1+4+5+6+7+8 = 37, fsum = 10 -> total = 47
        rc, err, run_rc = build_and_run_native(work, "mixed", mixed_src, "x86_64")
        assert rc == 0, f"mixed x86-64 failed: {err}"
        assert "Please consider using up to 6 parameters for this function" in err
        assert run_rc == 47, f"mixed x86-64 returned {run_rc}, expected 47"

        # 3. 33 parameters -> must fail cleanly
        src33, _ = make_n_param_source(33)
        rc33, err33, _ = build_and_run_native(work, "p33", src33, "x86_64")
        assert rc33 != 0, "33 parameters must be rejected"

        # 4. AArch64 and RISC-V 64: 8 params -> NO warning; 9 & 32 params + mixed -> warning mentioning 8 (+ QEMU run if available)
        for arch in ("aarch64", "riscv64"):
            src8, exp8 = make_n_param_source(8)
            rc, err, run_rc = build_and_run_native(work, f"p8_{arch}", src8, arch)
            assert rc == 0 and err == "", f"Expected 0 warnings for 8 params on {arch}, got rc={rc} err={err!r}"
            if run_rc is not None:
                assert run_rc == exp8, f"p8 {arch} returned {run_rc}, expected {exp8}"

            for n in (9, 32):
                src, exp = make_n_param_source(n)
                rc, err, run_rc = build_and_run_native(work, f"p{n}_{arch}", src, arch)
                assert rc == 0, f"p{n} {arch} failed: {err}"
                assert "Please consider using up to 8 parameters for this function" in err, (
                    f"Expected {arch} spill warning (limit 8) for p{n}, got: {err!r}"
                )
                if run_rc is not None:
                    assert run_rc == exp, f"p{n} {arch} returned {run_rc}, expected {exp}"

            rc, err, run_rc = build_and_run_native(work, f"mixed_{arch}", mixed_src, arch)
            assert rc == 0, f"mixed {arch} failed: {err}"
            assert "Please consider using up to 8 parameters for this function" in err
            if run_rc is not None:
                assert run_rc == 47, f"mixed {arch} returned {run_rc}, expected 47"

            # Stack-passed (>8) float params used inside a loop (exercises FP register homes dest >= U32_SIGN_BIT)
            float10_src = """
fn sum_10_f64_loop(
    n: U32,
    a0: F64, a1: F64, a2: F64, a3: F64, a4: F64,
    a5: F64, a6: F64, a7: F64, a8: F64, a9: F64
) -> F64 {
    var acc = 0.0;
    var i = 0u32;
    while i < n {
        acc = acc + a0 + a1 + a2 + a3 + a4 + a5 + a6 + a7 + a8 + a9;
        i = i + 1u32;
    }
    acc
}

pub fn main() -> U32 {
    let s = sum_10_f64_loop(black_box(4u32), 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0);
    if s == 220.0 { 42u32 } else { 1u32 }
}
"""
            rc, err, run_rc = build_and_run_native(work, f"float10_{arch}", float10_src, arch)
            assert rc == 0, f"float10 {arch} failed: {err}"
            assert "Please consider using up to 8 parameters for this function" in err
            if run_rc is not None:
                assert run_rc == 42, f"float10 {arch} returned {run_rc}, expected 42"

        # 5. Per-register-class (GP vs FP) zero-warning checks + small-struct RO_AGG alongside &State
        mixed_fit_x86 = """
fn fit_6gp_8fp(
    a: U32, b: U32, c: U32, d: U32, e: U32, f: U32,
    x0: F64, x1: F64, x2: F64, x3: F64, x4: F64, x5: F64, x6: F64, x7: F64
) -> U32 {
    let g = a + b + c + d + e + f;
    let s = x0 + x1 + x2 + x3 + x4 + x5 + x6 + x7;
    if s == 36.0 { g } else { 0u32 }
}

pub fn main() -> U32 {
    fit_6gp_8fp(1u32, 2u32, 3u32, 4u32, 5u32, 27u32, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0)
}
"""
        rc, err, run_rc = build_and_run_native(work, "fit_6gp_8fp", mixed_fit_x86, "x86_64")
        assert rc == 0 and err == "", f"Expected 0 warnings for 6 GP + 8 FP on x86-64, got rc={rc} err={err!r}"
        assert run_rc == 42, f"fit_6gp_8fp returned {run_rc}, expected 42"

        fp9_x86 = """
fn spill_9fp(
    n: U32,
    x0: F64, x1: F64, x2: F64, x3: F64, x4: F64, x5: F64, x6: F64, x7: F64, x8: F64
) -> U32 {
    if x0 + x1 + x2 + x3 + x4 + x5 + x6 + x7 + x8 == 45.0 { n } else { 0u32 }
}

pub fn main() -> U32 {
    spill_9fp(42u32, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0)
}
"""
        rc, err, run_rc = build_and_run_native(work, "fp9_x86", fp9_x86, "x86_64")
        assert rc == 0, f"fp9_x86 failed: {err}"
        assert "Please consider using up to 8 parameters for this function" in err, (
            f"Expected FP limit 8 warning for 1 GP + 9 FP on x86-64, got: {err!r}"
        )
        assert run_rc == 42, f"fp9_x86 returned {run_rc}, expected 42"

        mixed_fit_8_8 = """
fn fit_8gp_8fp(
    a: U32, b: U32, c: U32, d: U32, e: U32, f: U32, g: U32, h: U32,
    x0: F64, x1: F64, x2: F64, x3: F64, x4: F64, x5: F64, x6: F64, x7: F64
) -> U32 {
    let gs = a + b + c + d + e + f + g + h;
    let fs = x0 + x1 + x2 + x3 + x4 + x5 + x6 + x7;
    if fs == 36.0 { gs } else { 0u32 }
}

pub fn main() -> U32 {
    fit_8gp_8fp(1u32, 2u32, 3u32, 4u32, 5u32, 6u32, 7u32, 14u32, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0)
}
"""
        for arch in ("aarch64", "riscv64"):
            rc, err, run_rc = build_and_run_native(work, f"fit_8_8_{arch}", mixed_fit_8_8, arch)
            assert rc == 0 and err == "", f"Expected 0 warnings for 8 GP + 8 FP on {arch}, got rc={rc} err={err!r}"
            if run_rc is not None:
                assert run_rc == 42, f"fit_8_8_{arch} returned {run_rc}, expected 42"

        # Small-struct passing alongside disjoint `&State` (zero-copy RO_AGG) + same-type aliasing safety
        small_struct_src = """
struct Bounds {
    mut lo: U32
    hi: U32
}

struct State {
    mut acc: U32
    mut count: U32
}

recursive fn apply_bounds(b: Bounds, st: &State, reps: U32) -> Unit {
    if reps == 0u32 { return; }
    st.acc = st.acc + (b.hi - b.lo);
    st.count = st.count + 1u32;
    apply_bounds(b, st, reps - 1u32);
}

fn alias_same_type(b: Bounds, r: &Bounds) -> U32 {
    r.lo = 99u32;
    b.lo
}

pub fn main() -> U32 {
    var st = State::{ acc: 0u32; count: 0u32 };
    let b1 = Bounds::{ lo: 10u32; hi: 25u32 };
    let b2 = Bounds::{ lo: 5u32; hi: 23u32 };
    apply_bounds(b1, &st, 1u32);
    apply_bounds(b2, &st, 1u32);
    var aliased = Bounds::{ lo: 7u32; hi: 10u32 };
    let orig = alias_same_type(aliased, &aliased);
    // st.acc = 15 + 18 = 33, st.count = 2, orig = 7 -> 33 + 2 + 7 = 42
    st.acc + st.count + orig
}
"""
        rc, err, run_rc = build_and_run_native(work, "small_struct", small_struct_src, "x86_64")
        assert rc == 0 and err == "", f"small_struct failed: rc={rc} err={err!r}"
        assert run_rc == 42, f"small_struct returned {run_rc}, expected 42"
        # Verify non-inlined apply_bounds received zero-copy RO_AGG (0 copy/region ops before its calls)
        # while same-type alias_same_type preserved its defensive copy (1 object.copy/object.region).
        ir_dump = subprocess.run(
            [str(DEW_CLI), "dump", "ir", str(work / "small_struct.dew")],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert ir_dump.returncode == 0, f"dump ir failed: {ir_dump.stderr}"
        main_ir = ir_dump.stdout.split("func main:")[1] if "func main:" in ir_dump.stdout else ir_dump.stdout
        assert main_ir.count("call.direct apply_bounds") == 2, f"Expected 2 direct apply_bounds calls:\n{main_ir}"
        copy_ops = main_ir.count("object.copy") + main_ir.count("object.region")
        assert copy_ops == 1, f"Expected exactly 1 defensive copy (for aliased same-type call, 0 for disjoint apply_bounds), got {copy_ops}:\n{main_ir}"

        # 6. wasm32-js: 32 params + mixed struct return -> NO spill warning, wasm-validate + Node execution
        wasm_src = (
            "struct Pair { first: U32; second: U32 }\n"
            + "pub fn sum32(" + ", ".join(f"p{i}: U32" for i in range(32)) + ") -> U32 {\n"
            + "    " + " + ".join(f"p{i} * {i + 1}u32" for i in range(32)) + "\n"
            + "}\n"
            + "pub fn make8(a: U32, b: U32, c: U32, d: U32, e: U32, f: U32, g: U32, h: U32) -> Pair {\n"
            + "    Pair::{ first: a + b + c + d; second: e + f + g + h }\n"
            + "}\n"
        )
        wasm_dew = work / "wide_wasm.dew"
        wasm_mjs = work / "wide_wasm.mjs"
        wasm_dew.write_text(wasm_src, encoding="utf-8")
        proc = subprocess.run(
            [str(DEW_CLI), "build", "--target=wasm-js", "-o", str(wasm_mjs), str(wasm_dew)],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, f"wasm-js build failed:\n{proc.stdout}\n{proc.stderr}"
        assert proc.stderr == "", f"Wasm target should not emit register spill warning, got: {proc.stderr!r}"
        if shutil.which("wasm-validate"):
            subprocess.run(["wasm-validate", str(wasm_mjs.with_suffix(".wasm"))], check=True)
        node_check = (
            f"import {{ sum32, make8 }} from {wasm_mjs.as_uri()!r};\n"
            "import assert from 'node:assert/strict';\n"
            "const args = Array.from({ length: 32 }, (_, i) => i + 1);\n"
            "const exp = args.reduce((acc, v, i) => acc + v * (i + 1), 0);\n"
            "assert.equal(sum32(...args), exp);\n"
            "assert.deepEqual(make8(1, 2, 3, 4, 5, 6, 7, 8), { first: 10, second: 26 });\n"
        )
        subprocess.run(["node", "--input-type=module", "-e", node_check], check=True)

        # 6. LSP W001 & E015 diagnostic verification
        lsp_check = (
            "import assert from 'node:assert/strict';\n"
            "import { loadDewEngine, createLanguageService } from './editors/vscode/server/lsp.mjs';\n"
            "const dew = await loadDewEngine();\n"
            "let latest = [];\n"
            "const svc = createLanguageService(dew, (m, p) => { if (m === 'textDocument/publishDiagnostics') latest = p.diagnostics; });\n"
            "const mk = (n) => `pub fn f(${Array.from({length:n}, (_,i)=>`a${i}: U32`).join(', ')}) -> U32 { 0 }\\n`;\n"
            "svc.handleMessage({ method: 'textDocument/didOpen', params: { textDocument: { uri: 'untitled:p6.dew', version: 1, text: mk(6) } } });\n"
            "assert.equal(latest.length, 0);\n"
            "svc.handleMessage({ method: 'textDocument/didOpen', params: { textDocument: { uri: 'untitled:mix.dew', version: 1, text: 'pub fn f(a: U32, b: U32, c: U32, d: U32, x: F64, y: F64, z: F64) -> F64 { 0.0 }\\n' } } });\n"
            "assert.equal(latest.length, 0);\n"
            "svc.handleMessage({ method: 'textDocument/didOpen', params: { textDocument: { uri: 'untitled:p7.dew', version: 1, text: mk(7) } } });\n"
            "assert.ok(latest.some((d) => d.code === 'W001' && d.severity === 2 && d.message.includes('up to 6 parameters')));\n"
            "svc.handleMessage({ method: 'textDocument/didOpen', params: { textDocument: { uri: 'untitled:p33.dew', version: 1, text: mk(33) } } });\n"
            "assert.ok(latest.some((d) => d.code === 'E015' && d.severity === 1));\n"
        )
        subprocess.run(["node", "--input-type=module", "-e", lsp_check], cwd=ROOT, check=True)

    arm_note = "executed under qemu-aarch64" if (shutil.which("qemu-aarch64") or shutil.which("qemu-aarch64-static")) else "compiled & linked (no qemu-aarch64 installed)"
    rv_note = "executed under qemu-riscv64" if (shutil.which("qemu-riscv64") or shutil.which("qemu-riscv64-static")) else "compiled & linked (no qemu-riscv64 installed)"
    print(f"DEW WIDE PARAMETERS (6..32) + SPILL WARNING TESTS PASSED (x86-64 executed, AArch64 {arm_note}, RISC-V 64 {rv_note}, wasm-js executed, LSP W001/E015 verified)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
