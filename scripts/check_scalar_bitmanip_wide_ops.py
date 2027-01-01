#!/usr/bin/env python3
"""Verify PR-13 first-class scalar bit-manip, math & wide-arithmetic IR opcodes across all 4 targets."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from checked_runtime import add_runtime_selection
from native_link import assemble_linux, linux_objects


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures/scalar-bitmanip-wide-ops.dew"
RV64_ZBB_RE = re.compile(r"\b(clzw?|ctzw?|cpopw?|rev8|minu?|maxu?|andn|orn|xnor|rolw?|rorw?|roriw?|sext\.[bh]|zext\.h|orc\.b)\b")


def run(cmd: list[str], *, expected: int = 0, timeout: int = 90) -> subprocess.CompletedProcess[bytes]:
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=timeout)
    if res.returncode != expected:
        raise AssertionError(
            f"{' '.join(cmd)} exited {res.returncode} (expected {expected})\n"
            f"stdout:\n{res.stdout.decode('utf-8', 'replace')}\n"
            f"stderr:\n{res.stderr.decode('utf-8', 'replace')}"
        )
    return res


def check_ir_dump(compiler: str) -> None:
    ir = run([compiler, "--dump-ir", "--target=x86_64", "--os=linux", str(FIXTURE)]).stdout.decode("utf-8")
    assert "raw." not in ir, f"Unexpected opaque raw.* call in IR dump:\n{ir}"
    expected_snippets = {
        "ir_popcnt32": "u32.popcnt $1",
        "ir_popcnt64": "u64.popcnt $1",
        "ir_ctz32": "u32.ctz $1",
        "ir_ctz64": "u64.ctz $1",
        "ir_clz32": "u32.clz $1",
        "ir_clz64": "u64.clz $1",
        "ir_bswap32": "u32.bswap $1",
        "ir_bswap64": "u64.bswap $1",
        "ir_min_s32": "i32.min_s $1, $2",
        "ir_min_u32": "u32.min_u $1, $2",
        "ir_max_s32": "i32.max_s $1, $2",
        "ir_max_u32": "u32.max_u $1, $2",
        "ir_min_s64": "i64.min_s $1, $2",
        "ir_min_u64": "u64.min_u $1, $2",
        "ir_max_s64": "i64.max_s $1, $2",
        "ir_max_u64": "u64.max_u $1, $2",
        "ir_abs_i32": "i32.abs $1",
        "ir_abs_i32_branchless": "i32.abs $1",
        "ir_abs_i64": "i64.abs $1",
        "ir_abs_f32": "f32.abs $1",
        "ir_abs_f64": "f64.abs $1",
        "ir_mul_wide_u64": "u64.mul_wide_u $1, $2",
        "ir_mul_wide_i64": "i64.mul_wide_s $1, $2",
        "ir_add_carry_u32": "u32.add_carry $1, $2",
        "ir_add_carry_u64": "u64.add_carry $1, $2",
        "cse_comm_mul_wide": "u64.const 0",
        "cse_comm_add_carry": "u64.const 0",
        "cse_comm_min_u64": "u64.const 0",
        "range_clz32_le32": "bool.const true",
        "range_clz64_le64": "bool.const true",
        "range_ctz64_le64": "bool.const true",
        "range_popcnt64_le64": "bool.const true",
        "range_carry64_le1": "bool.const true",
        "range_min_u32_bound": "bool.const true",
    }
    blocks: dict[str, str] = {}
    cur_fn: str | None = None
    buf: list[str] = []
    for line in ir.splitlines():
        if line.startswith("func ") and line.endswith(":"):
            if cur_fn is not None:
                blocks[cur_fn] = "\n".join(buf)
            cur_fn = line[5:-1]
            buf = []
        elif cur_fn is not None:
            buf.append(line)
    if cur_fn is not None:
        blocks[cur_fn] = "\n".join(buf)

    for fn, snippet in expected_snippets.items():
        body = blocks.get(fn, "")
        assert snippet in body, f"func {fn} missing `{snippet}` in IR dump:\n{body}"
    # fold_const_all must not retain any scalar bitmanip/wide-arith opcodes!
    fc = blocks.get("fold_const_all", "")
    for forbidden in (".clz", ".ctz", ".popcnt", ".bswap", ".min_", ".max_", ".abs", ".mul_wide", ".add_carry"):
        assert forbidden not in fc, f"fold_const_all failed to constant-fold `{forbidden}`:\n{fc}"
    print(f"  [ok] IR dump verified ({len(expected_snippets)} first-class ops, folding, commutative CSE, range proofs)")


def check_text_identity(objcopy: str, work: Path, label: str, rel_obj: Path, dbg_obj: Path) -> None:
    rel_bin = work / f"{label}-rel.bin"
    dbg_bin = work / f"{label}-dbg.bin"
    run([objcopy, "--only-section=.text", "-O", "binary", str(rel_obj), str(rel_bin)])
    run([objcopy, "--only-section=.text", "-O", "binary", str(dbg_obj), str(dbg_bin)])
    assert rel_bin.read_bytes() == dbg_bin.read_bytes(), (
        f"{label}: --opt=release and --opt=release --debug-info=full .text differ!"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler", default=str(ROOT / "build/dewdrop-dew"))
    parser.add_argument("--clang", default=shutil.which("clang") or "clang")
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument("--objdump", default=shutil.which("llvm-objdump") or "llvm-objdump")
    parser.add_argument("--objcopy", default=shutil.which("llvm-objcopy") or "llvm-objcopy")
    parser.add_argument("--qemu-aarch64", default=shutil.which("qemu-aarch64") or shutil.which("qemu-aarch64-static") or "qemu-aarch64-static")
    parser.add_argument("--qemu-riscv64", default=shutil.which("qemu-riscv64") or shutil.which("qemu-riscv64-static") or "qemu-riscv64-static")
    parser.add_argument("--wasmtime", default=shutil.which("wasmtime") or "wasmtime")
    add_runtime_selection(parser)
    args = parser.parse_args()
    args.compiler_host = False
    args.runtime_dew = Path(args.compiler)

    check_ir_dump(args.compiler)

    with tempfile.TemporaryDirectory(prefix="dew-pr13-") as td:
        work = Path(td)

        def run_native(name: str, target: str, extra: list[str], runner: list[str]) -> Path:
            obj = work / f"{name}.o"
            dbg_obj = work / f"{name}-dbg.o"
            exe = work / f"{name}.exe"
            obj.write_bytes(
                run([args.compiler, "--verify-after-each-pass", f"--target={target}", "--os=linux", *extra, str(FIXTURE)]).stdout
            )
            dbg_obj.write_bytes(
                run([args.compiler, f"--target={target}", "--os=linux", "--opt=release", "--debug-info=full", *extra, str(FIXTURE)]).stdout
            )
            check_text_identity(args.objcopy, work, name, obj, dbg_obj)
            rt_dir = work / f"rt-{target}"
            rt_dir.mkdir(exist_ok=True)
            shared = linux_objects(args, rt_dir, target)
            pr_dir = work / f"pr-{name}"
            pr_dir.mkdir(exist_ok=True)
            probes = assemble_linux(args.clang, target, pr_dir, ())
            run([args.lld, "-flavor", "gnu", "-static", "--build-id=none", *map(str, shared), *map(str, probes), str(obj), "-o", str(exe)])
            run([*runner, str(exe)], expected=42, timeout=30)
            print(f"  [ok] {name}: --verify-after-each-pass + debug .text identity + execution exit 42")
            return obj

        x86_v3_obj = run_native("x86_64-v3", "x86_64", [], [])
        x86_nov3_obj = run_native("x86_64-nov3", "x86_64", ["--no-simd"], [])
        arm_obj = run_native("aarch64", "aarch64", [], [args.qemu_aarch64])
        rv_zbb_obj = run_native("rv64-zbb", "riscv64", [], [args.qemu_riscv64, "-cpu", "rv64,v=false"])
        rv_gc_obj = run_native("rv64-nozbb", "riscv64", ["--no-zbb"], [args.qemu_riscv64, "-cpu", "rv64,v=false,zbb=false"])

        # x86-64 disassembly check
        x86_dis = run([args.objdump, "-d", str(x86_v3_obj)]).stdout.decode("utf-8")
        for mn in ("lzcnt", "tzcnt", "popcnt", "bswap", "cmov", "mulxq", "imulq", "adcq"):
            assert re.search(rf"\b{mn}", x86_dis), f"x86_64-v3 missing `{mn}`"
        # Verify fused_mul_acc_ct uses 4 mulxq (zero redundant imul) + fused adcq
        m_fn = re.search(r"<dw_fused_mul_acc_ct>:(.*?)(?:\n\n|\Z)", x86_dis, re.S)
        assert m_fn is not None, "x86_64-v3 missing dw_fused_mul_acc_ct"
        fn_body = m_fn.group(1)
        assert len(re.findall(r"\bmulxq\b", fn_body)) == 4, f"expected 4 fused mulxq in dw_fused_mul_acc_ct:\n{fn_body}"
        assert not re.search(r"\bimul", fn_body), f"unexpected redundant imul in dw_fused_mul_acc_ct:\n{fn_body}"
        assert len(re.findall(r"\badcq\b", fn_body)) == 3, f"expected 3 fused adcq in dw_fused_mul_acc_ct:\n{fn_body}"
        m_sq = re.search(r"<dw_fused_fe_sq_chain_ct>:(.*?)(?:\n\n|\Z)", x86_dis, re.S)
        assert m_sq is not None, "x86_64-v3 missing dw_fused_fe_sq_chain_ct"
        sq_body = m_sq.group(1)
        assert len(re.findall(r"\bmulxq\b", sq_body)) == 3, f"expected 3 fused mulxq in dw_fused_fe_sq_chain_ct:\n{sq_body}"
        assert len(re.findall(r"\badcq\b", sq_body)) == 3, f"expected 3 fused adcq in dw_fused_fe_sq_chain_ct:\n{sq_body}"
        assert not re.search(r"\bsetb\b", sq_body), f"unexpected unfused setb in dw_fused_fe_sq_chain_ct:\n{sq_body}"
        m_bs = re.search(r"<dw_builtin_bswap_ct>:(.*?)(?:\n\n|\Z)", x86_dis, re.S)
        assert m_bs is not None, "x86_64-v3 missing dw_builtin_bswap_ct"
        assert "bswapq" in m_bs.group(1) and "bswapl" in m_bs.group(1), f"dw_builtin_bswap_ct missing bswapq/bswapl:\n{m_bs.group(1)}"
        x86_nov3_dis = run([args.objdump, "-d", str(x86_nov3_obj)]).stdout.decode("utf-8")
        for mn in ("mulq", "imulq", "adcq"):
            assert re.search(rf"\b{mn}", x86_nov3_dis), f"x86_64 --no-simd missing `{mn}`"
        for v3_mn in ("lzcnt", "tzcnt", "popcnt", "mulxq"):
            assert not re.search(rf"\t{v3_mn}", x86_nov3_dis), f"x86_64 --no-simd leaked `{v3_mn}`"
        print("  [ok] x86-64 v3 emits fused mulxq+adcq (zero redundant imul), lzcnt/tzcnt/popcnt/bswap/cmov; --no-simd emits mulq+adcq and leaks zero v3 ops")

        # AArch64 disassembly check (regression check for arm_popcnt64_reg sabal -> cnt bug!)
        arm_dis = run([args.objdump, "-d", str(arm_obj)]).stdout.decode("utf-8")
        for mn in ("cnt", "addv", "clz", "rbit", "rev", "csel", "umulh", "smulh", "fabs"):
            assert re.search(rf"\b{mn}\b", arm_dis), f"aarch64 missing `{mn}`"
        assert not re.search(r"\bsabal\b", arm_dis), "aarch64 disassembly contains `sabal` (arm_popcnt64_reg regression!)"
        print("  [ok] AArch64 emits cnt+addv (zero sabal!), clz, rbit, rev, csel, umulh, smulh, fabs")

        # RV64 Zbb vs pure RV64GC disassembly check
        zbb_dis = run([args.objdump, "-d", "--mattr=+m,+a,+f,+d,+c,+zba,+zbb", str(rv_zbb_obj)]).stdout.decode("utf-8")
        gc_dis = run([args.objdump, "-d", "--mattr=+m,+a,+f,+d,+c,+zba,+zbb", str(rv_gc_obj)]).stdout.decode("utf-8")
        for mn in ("clz", "clzw", "ctz", "ctzw", "cpop", "cpopw", "rev8", "min", "minu", "max", "maxu", "mulhu", "mulh", "fabs.s", "fabs.d"):
            assert re.search(rf"\b{re.escape(mn)}\b", zbb_dis), f"rv64 Zbb missing `{mn}`"
        m = RV64_ZBB_RE.search(gc_dis)
        assert m is None, f"rv64 --no-zbb leaked Zbb instruction `{m.group(0)}`"
        print("  [ok] RV64 Zbb emits clz/ctz/cpop/rev8/min/max/mulhu/mulh/fabs and --no-zbb leaks zero Zbb ops")

        # Wasm32 (wasm32-wasi) + wasmtime
        wasm_raw = work / "scalar.raw.wasm"
        wasm_linked = work / "scalar.wasm"
        wasm_raw.write_bytes(
            run([args.compiler, "--verify-after-each-pass", "--target=wasm32-wasi", str(FIXTURE)]).stdout
        )
        wasm_objdump = shutil.which("wasm-objdump")
        if wasm_objdump:
            wasm_dis = run([wasm_objdump, "-d", str(wasm_raw)]).stdout.decode("utf-8")
            for wop in ("i32.clz", "i64.clz", "i32.ctz", "i64.ctz", "i32.popcnt", "i64.popcnt", "f32.abs", "f64.abs"):
                assert re.search(rf"\b{re.escape(wop)}\b", wasm_dis), f"wasm32 missing `{wop}`"
        run([sys.executable, str(ROOT / "scripts/link_wasm.py"), "--runtime-dew", args.compiler, str(wasm_raw), str(wasm_linked)])
        run([args.wasmtime, str(wasm_linked)], expected=42, timeout=30)
        print("  [ok] wasm32-wasi (wasmtime): --verify-after-each-pass + native wasm ops + execution exit 42")

    print("scalar-bitmanip-wide-ops: ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
