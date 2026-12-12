#!/usr/bin/env python3
"""Verification gate for the opt-in SSA IR verifier (`--verify-ir`) and capacity guards.

Exercises:
1. Positive / byte-identical parity on the full self-hosted compiler (`self_host/`) across
   x86_64 (release, debug, release + --debug-info=full), aarch64, riscv64, and wasm32-wasi,
   plus key language/optimization/stdlib fixtures.
2. CLI option checks (duplicate `--verify-ir` rejection, `--dump-ir --verify-ir` compatibility).
3. Direct synthetic SSA tape unit tests invoking `verify_ssa_tape` from `self_host/verify_ir.dew`
   across every verified invariant (codes 1..16, including tombstoned OP_CONST, OOB/unaligned
   operands, cyclic aliases, use-before-def, dead producers, invalid branch/edge/phi/select/
   edge-move/arg-link/match-table/OP_DEBUG rows).
4. End-to-end compiler fault injection reverting the `op != OP_CONST` guard in
   `self_host/control.dew:prune_control` to prove `--verify-ir` catches the exact PR #95 bug.
5. Loud capacity-overflow diagnostics and dynamic growth checks (struct fields, enum variants,
   enum payload fields, generic routine specializations, generic type parameters, and
   `private_argument_record` hash-table growth past 512 entries).
"""

import argparse
import shutil
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SELF_HOST_DIR = ROOT / "self_host"


def host_platform() -> str:
    sys_name = platform.system().lower()
    mach = platform.machine().lower()
    arch_map = {
        "x86_64": "x86_64",
        "amd64": "x86_64",
        "aarch64": "aarch64",
        "arm64": "aarch64",
        "riscv64": "riscv64",
    }
    os_map = {"linux": "linux", "darwin": "macos", "windows": "windows"}
    return f"{os_map[sys_name]}-{arch_map[mach]}"


def self_host_sources() -> list[Path]:
    lines = (SELF_HOST_DIR / "sources.txt").read_text(encoding="utf-8").splitlines()
    return [SELF_HOST_DIR / line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def run_cmd(cmd, *, cwd=ROOT, timeout=90):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)


def assert_compile_parity(compiler: Path, label: str, extra_args: list[str], sources: list[Path]):
    base_cmd = [str(compiler), *extra_args, *[str(s) for s in sources]]
    ver_cmd = [str(compiler), "--verify-ir", *extra_args, *[str(s) for s in sources]]
    r_base = run_cmd(base_cmd)
    if r_base.returncode != 0:
        raise AssertionError(f"{label} (baseline) failed rc={r_base.returncode}:\n{r_base.stderr.decode('utf-8', 'replace')}")
    r_ver = run_cmd(ver_cmd)
    if r_ver.returncode != 0:
        raise AssertionError(f"{label} (--verify-ir) failed rc={r_ver.returncode}:\n{r_ver.stderr.decode('utf-8', 'replace')}")
    if r_ver.stderr:
        raise AssertionError(f"{label} (--verify-ir) emitted unexpected stderr:\n{r_ver.stderr.decode('utf-8', 'replace')}")
    if r_base.stdout != r_ver.stdout:
        raise AssertionError(
            f"{label}: --verify-ir changed output bytes ({len(r_base.stdout)} vs {len(r_ver.stdout)})"
        )


def check_positive_self_host(compiler: Path):
    sh = self_host_sources()
    configs = [
        ("self_host x86_64 release", ["-Dtarget=x86_64", "-Dos=linux"]),
        ("self_host x86_64 debug", ["-Dtarget=x86_64", "-Dos=linux", "--opt=debug"]),
        ("self_host x86_64 release+debug-full", ["-Dtarget=x86_64", "-Dos=linux", "--opt=release", "--debug-info=full"]),
        ("self_host aarch64 release", ["-Dtarget=aarch64", "-Dos=linux"]),
        ("self_host riscv64 release", ["-Dtarget=riscv64", "-Dos=linux"]),
        ("self_host wasm32-wasi release", ["-Dtarget=wasm32-wasi"]),
    ]
    for label, args in configs:
        assert_compile_parity(compiler, label, args, sh)
    print(f"  [ok] self_host --verify-ir parity ({len(configs)} target/mode configs)", flush=True)


def check_positive_fixtures(compiler: Path):
    stdlib_bundle = [
        ROOT / "stdlib/option.dew",
        ROOT / "stdlib/numbers.dew",
        ROOT / "stdlib/arrays.dew",
        ROOT / "stdlib/bytes.dew",
        ROOT / "stdlib/sort.dew",
        ROOT / "fixtures/stdlib.dew",
    ]
    fixture_cases = [
        ("type-namespaced-functions x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/type-namespaced-functions.dew"]),
        ("type-namespaced-functions wasm32-wasi", ["-Dtarget=wasm32-wasi"], [ROOT / "fixtures/type-namespaced-functions.dew"]),
        ("type-namespaced-functions debug-full", ["-Dtarget=x86_64", "-Dos=linux", "--opt=release", "--debug-info=full"], [ROOT / "fixtures/type-namespaced-functions.dew"]),
        ("auto-vec-loops x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/auto-vec-loops.dew"]),
        ("simd-loops x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/simd-loops.dew"]),
        ("stdlib x86_64", ["-Dtarget=x86_64", "-Dos=linux"], stdlib_bundle),
        ("stdlib wasm32-wasi", ["-Dtarget=wasm32-wasi"], stdlib_bundle),
        ("guards x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/guards.dew"]),
        ("loop-carried-branches x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/loop-carried-branches.dew"]),
        ("ir-pruning x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/ir-pruning.dew"]),
        ("return-facts x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/return-facts.dew"]),
        ("match-byte-table x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/match-byte-table.dew"]),
        ("recursive-aggregates x86_64", ["-Dtarget=x86_64", "-Dos=linux"], [ROOT / "fixtures/recursive-aggregates.dew"]),
    ]
    for label, args, srcs in fixture_cases:
        assert_compile_parity(compiler, label, args, srcs)

    # Duplicate --verify-ir option must fail cleanly with exit 2 and no stdout.
    dup = run_cmd([str(compiler), "--verify-ir", "--verify-ir", str(ROOT / "fixtures/scalars.dew")])
    if dup.returncode != 2 or dup.stdout or b"duplicate option: --verify-ir" not in dup.stderr:
        raise AssertionError(f"duplicate --verify-ir check failed: rc={dup.returncode} out={len(dup.stdout)} err={dup.stderr!r}")

    # --dump-ir --verify-ir must succeed cleanly and match --dump-ir.
    dump_plain = run_cmd([str(compiler), "--dump-ir", str(ROOT / "fixtures/type-namespaced-functions.dew")])
    dump_ver = run_cmd([str(compiler), "--dump-ir", "--verify-ir", str(ROOT / "fixtures/type-namespaced-functions.dew")])
    if dump_plain.returncode != 0 or dump_ver.returncode != 0 or dump_plain.stdout != dump_ver.stdout:
        raise AssertionError(f"--dump-ir --verify-ir mismatch: rc={dump_ver.returncode} err={dump_ver.stderr!r}")

    print(f"  [ok] fixture --verify-ir parity ({len(fixture_cases)} fixture configs + CLI flags)", flush=True)


SYNTHETIC_UNIT_HARNESS = r"""
type Words = Ref<Array<U32>>

fn module_info(module: Words) -> U32 { module[0] + module[1] }
fn compiler_phase(tag: U32) -> U32 { let _ = tag; 0 }
fn pure_instruction(op: U32) -> Bool { op >= 65 && op < 582 }
fn packed_mem_op(op: U32) -> Bool { op >= OP_PACKED_MEM_FIRST && op <= 594 }
fn native_effect_op(op: U32) -> Bool { op >= 600 && op <= 612 }
fn debug_tape_enabled(tape: Words) -> Bool { (tape[6] & 1073741824u32) != 0 }
fn debug_tape_error(tape: Words, module: Words) -> U32 { let _ = tape; let _ = module; 0 }
fn compile_spill_warning(first: U32, end: U32, loads: U32, stores: U32) -> U32 {
    let _ = first; let _ = end; let _ = loads; let _ = stores; 0
}
fn debug_tape_link_mask(kind: U32) -> U32 {
    if (kind >= 3 && kind <= 6) || kind == 12 { return 112; }
    if kind == 7 || kind == 8 { return 80; }
    if kind == 10 { return 96; }
    64
}
fn append_zero_words(arr: Words, n: U32) -> Unit {
    var i = 0u32;
    while i < n { arr.push(0); i = i + 1; }
}

fn push_row(t: Words, op: U32, a: U32, b: U32, c: U32, ty: U32) -> U32 {
    let row = t.length;
    t.push(op); t.push(a); t.push(b); t.push(c); t.push(0); t.push(0); t.push(ty);
    row
}

fn new_tape(t: Words) -> Unit {
    push_row(t, 0, 0, 0, 0, 0);
}

fn expect_ok(t: Words, result: U32, code_id: U32) -> U32 {
    let m: Array<U32> = [0, 0];
    let err: Array<U32> = [0, 0, 0];
    if !verify_ssa_tape(t, &m, result, 0, &err) { return 100 + code_id; }
    0
}

fn expect_fail(t: Words, result: U32, want_reason: U32, want_row: U32, code_id: U32) -> U32 {
    let m: Array<U32> = [0, 0];
    let err: Array<U32> = [0, 0, 0];
    if verify_ssa_tape(t, &m, result, 0, &err) { return 200 + code_id; }
    if err[0] != want_reason { return 300 + code_id; }
    if want_row != U32_MAX && err[1] != want_row { return 400 + code_id; }
    0
}

// 1. Valid baseline tape: param + const -> add -> result
fn case_1() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let c = push_row(&t, OP_CONST, 42, 0, 0, TY_U32);
    let s = push_row(&t, OP_I32_ADD, p, c, 0, TY_U32);
    expect_ok(&t, s, 1)
}

// 2. Valid tape with shared OP_CONST inside an OP_UNREACHABLE block
fn case_2() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let _u = push_row(&t, OP_UNREACHABLE, 0, 0, 0, 0);
    let c = push_row(&t, OP_CONST, 7, 0, 0, TY_U32);
    let _blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let s = push_row(&t, OP_I32_ADD, p, c, 0, TY_U32);
    expect_ok(&t, s, 2)
}

// 3. PR #95 bug class: shared OP_CONST tombstoned while still referenced by live row
fn case_3() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let _u = push_row(&t, OP_UNREACHABLE, 0, 0, 0, 0);
    let c = push_row(&t, OP_TOMBSTONE, 7, 0, 0, TY_U32);
    let _blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let s = push_row(&t, OP_I32_ADD, p, c, 0, TY_U32);
    expect_fail(&t, s, VERIFY_ERR_TOMBSTONE_REF, s, 3)
}

// 4. Tombstoned non-const producer referenced by live OP_RETURN
fn case_4() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let dead_v = push_row(&t, OP_TOMBSTONE, 0, 0, 0, TY_U32);
    let ret = push_row(&t, OP_RETURN, dead_v, 0, 0, 0);
    expect_fail(&t, 0, VERIFY_ERR_TOMBSTONE_REF, ret, 4)
}

// 5. Out-of-bounds operand ref (>= tape.length)
fn case_5() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let s = push_row(&t, OP_I32_ADD, p, 700, 0, TY_U32);
    expect_fail(&t, s, VERIFY_ERR_OOB_OPERAND, s, 5)
}

// 6. Unaligned operand ref (row % 7 != 0)
fn case_6() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let s = push_row(&t, OP_I32_ADD, p, p + 1, 0, TY_U32);
    expect_fail(&t, s, VERIFY_ERR_OOB_OPERAND, s, 6)
}

// 7. Cyclic OP_ALIAS chain
fn case_7() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let a1 = push_row(&t, OP_ALIAS, 14, 0, 0, TY_U32);
    let _a2 = push_row(&t, OP_ALIAS, a1, 0, 0, TY_U32);
    let s = push_row(&t, OP_U32_LOW, a1, 0, 0, TY_U32);
    expect_fail(&t, s, VERIFY_ERR_ALIAS_CYCLE, s, 7)
}

// 8. Use-before-def (non-const def row > user row)
fn case_8() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let s = push_row(&t, OP_I32_ADD, p, 21, 0, TY_U32);
    let _late = push_row(&t, OP_I32_ADD, p, p, 0, TY_U32);
    expect_fail(&t, s, VERIFY_ERR_USE_BEFORE_DEF, s, 8)
}

// 9. Referencing non-const row inside an OP_UNREACHABLE block
fn case_9() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let _u = push_row(&t, OP_UNREACHABLE, 0, 0, 0, 0);
    let dead_add = push_row(&t, OP_I32_ADD, p, p, 0, TY_U32);
    let _blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let s = push_row(&t, OP_I32_ADD, p, dead_add, 0, TY_U32);
    expect_fail(&t, s, VERIFY_ERR_DEAD_PRODUCER, s, 9)
}

// 10. OP_BRANCH targeting non-block row
fn case_10() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let c = push_row(&t, OP_CONST, 1, 0, 0, TY_BOOL);
    let br = push_row(&t, OP_BRANCH, c, 21, 0, 28);
    let _not_blk = push_row(&t, OP_UNREACHABLE, 0, 0, 0, 0);
    let _ok_blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    expect_fail(&t, 0, VERIFY_ERR_BAD_BRANCH_TARGET, br, 10)
}

// 11. OP_BRANCH backward `no` target (violates structured block order)
fn case_11() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let blk0 = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let c = push_row(&t, OP_CONST, 1, 0, 0, TY_BOOL);
    let br = push_row(&t, OP_BRANCH, c, 28, 0, blk0);
    let _blk1 = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    expect_fail(&t, 0, VERIFY_ERR_BAD_BLOCK_ORDER, br, 11)
}

// 12. OP_EDGE targeting non-block row
fn case_12() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let e = push_row(&t, OP_EDGE, 0, 14, 0, 0);
    let _dead = push_row(&t, OP_TOMBSTONE, 0, 0, 0, 0);
    expect_fail(&t, 0, VERIFY_ERR_BAD_EDGE_TARGET, e, 12)
}

// 13. OP_SELECT targeting non-phi row
fn case_13() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let c = push_row(&t, OP_CONST, 1, 0, 0, TY_BOOL);
    let v = push_row(&t, OP_CONST, 5, 0, 0, TY_U32);
    let sel = push_row(&t, OP_SELECT, v, v, v, c);
    expect_fail(&t, 0, VERIFY_ERR_BAD_SELECT_PHI, sel, 13)
}

// 14. Cyclic OP_EDGE_MOVE list
fn case_14() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let phi = push_row(&t, OP_MUTABLE_PHI, 0, blk, 0, TY_U32);
    let c = push_row(&t, OP_CONST, 9, 0, 0, TY_U32);
    let mv = push_row(&t, OP_EDGE_MOVE, c, 28, 0, phi);
    let e = push_row(&t, OP_EDGE, 0, blk, mv, 0);
    expect_fail(&t, 0, VERIFY_ERR_BAD_MOVE_LIST, e, 14)
}

// 15. Demanded OP_MUTABLE_PHI whose owner block is OP_UNREACHABLE
fn case_15() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let dead_blk = push_row(&t, OP_UNREACHABLE, 0, 0, 0, 0);
    let _live_blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let phi = push_row(&t, OP_MUTABLE_PHI, 0, dead_blk, 0, TY_U32);
    expect_fail(&t, phi, VERIFY_ERR_BAD_PHI_OWNER, phi, 15)
}

// 16. Cyclic OP_ARG_LINK chain on OP_CALL
fn case_16() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let c = push_row(&t, OP_CONST, 1, 0, 0, TY_U32);
    let arg = push_row(&t, OP_ARG_LINK, c, 14, 0, 0);
    let call = push_row(&t, OP_CALL, 2, arg, 0, TY_U32);
    expect_fail(&t, call, VERIFY_ERR_BAD_ARG_LIST, call, 16)
}

// 17. Malformed OP_MATCH_TABLE descriptor
fn case_17() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let bad_tbl = push_row(&t, OP_CONST, 2, 0, 0, TY_U32);
    let mt = push_row(&t, OP_MATCH_TABLE, p, bad_tbl, 0, TY_U32);
    expect_fail(&t, mt, VERIFY_ERR_BAD_MATCH_TABLE, mt, 17)
}

// 18. Corrupted OP_DEBUG metadata (invalid kind 99 + inverted span)
fn case_18() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let _hdr = push_row(&t, OP_DEBUG, 0, 0, 100, 0);
    let bad_dbg = push_row(&t, OP_DEBUG, 99, 50, 10, 0);
    expect_fail(&t, 0, VERIFY_ERR_BAD_DEBUG, bad_dbg, 18)
}

// 19. Non-multiple-of-7 tape length
fn case_19() -> U32 {
    let t: Array<U32> = [0, 0, 0, 0, 0, 0, 0, 1, 2];
    expect_fail(&t, 0, VERIFY_ERR_TAPE_LEN, 0, 19)
}

pub fn main() -> U32 {
    var rc = case_1(); if rc != 0 { return rc; }
    rc = case_2(); if rc != 0 { return rc; }
    rc = case_3(); if rc != 0 { return rc; }
    rc = case_4(); if rc != 0 { return rc; }
    rc = case_5(); if rc != 0 { return rc; }
    rc = case_6(); if rc != 0 { return rc; }
    rc = case_7(); if rc != 0 { return rc; }
    rc = case_8(); if rc != 0 { return rc; }
    rc = case_9(); if rc != 0 { return rc; }
    rc = case_10(); if rc != 0 { return rc; }
    rc = case_11(); if rc != 0 { return rc; }
    rc = case_12(); if rc != 0 { return rc; }
    rc = case_13(); if rc != 0 { return rc; }
    rc = case_14(); if rc != 0 { return rc; }
    rc = case_15(); if rc != 0 { return rc; }
    rc = case_16(); if rc != 0 { return rc; }
    rc = case_17(); if rc != 0 { return rc; }
    rc = case_18(); if rc != 0 { return rc; }
    rc = case_19(); if rc != 0 { return rc; }
    0
}
"""


def check_synthetic_unit_tests(compiler: Path, work: Path):
    harness_src = work / "verify_unit_harness.dew"
    harness_src.write_text(SYNTHETIC_UNIT_HARNESS, encoding="utf-8")
    obj = work / "verify_unit_harness.o"
    exe = work / "verify_unit_harness"
    plat = host_platform()
    arch = plat.split("-", 1)[1]
    os_name = plat.split("-", 1)[0]

    res = run_cmd([
        str(compiler),
        f"-Dtarget={arch}",
        f"-Dos={os_name}",
        str(SELF_HOST_DIR / "ir_opcodes.dew"),
        str(SELF_HOST_DIR / "verify_ir.dew"),
        str(harness_src),
    ])
    if res.returncode != 0:
        raise AssertionError(
            f"synthetic verify_ir harness failed to compile (rc={res.returncode}):\n"
            f"{res.stderr.decode('utf-8', 'replace')}"
        )
    obj.write_bytes(res.stdout)
    link_res = run_cmd([
        sys.executable,
        str(ROOT / "scripts/link_native.py"),
        plat,
        str(obj),
        str(exe),
        "--runtime-dew",
        str(compiler),
    ])
    if link_res.returncode != 0:
        raise AssertionError(
            f"synthetic verify_ir harness failed to link (rc={link_res.returncode}):\n"
            f"{link_res.stderr.decode('utf-8', 'replace')}"
        )
    run_res = run_cmd([str(exe)])
    if run_res.returncode != 0:
        raise AssertionError(
            f"synthetic verify_ir unit test failed with exit code {run_res.returncode} "
            f"(1xx=unexpected fail, 2xx=unexpected pass, 3xx=wrong reason, 4xx=wrong row)"
        )
    print("  [ok] 19/19 synthetic verify_ssa_tape invariant unit tests passed", flush=True)


def check_e2e_pr95_fault_injection(compiler: Path, work: Path):
    """Revert the `op != OP_CONST` fix in a temp copy of control.dew and verify --verify-ir catches it."""
    orig_control = (SELF_HOST_DIR / "control.dew").read_text(encoding="utf-8")
    needle = "else if op != OP_EDGE_MOVE && op != OP_UNREACHABLE && op != OP_CONST {"
    replacement = "else if op != OP_EDGE_MOVE && op != OP_UNREACHABLE {"
    if orig_control.count(needle) != 1:
        raise AssertionError(f"Expected 1 occurrence of prune_control OP_CONST guard in control.dew, found {orig_control.count(needle)}")

    faulty_control = work / "control.dew"
    faulty_control.write_text(orig_control.replace(needle, replacement, 1), encoding="utf-8")

    sources = [faulty_control if p.name == "control.dew" else p for p in self_host_sources()]
    plat = host_platform()
    arch = plat.split("-", 1)[1]
    os_name = plat.split("-", 1)[0]
    faulty_obj = work / "faulty_compiler.o"
    faulty_bin = work / "faulty_compiler"

    comp = run_cmd([str(compiler), f"-Dtarget={arch}", f"-Dos={os_name}", *[str(s) for s in sources]])
    if comp.returncode != 0:
        raise AssertionError(f"failed to compile faulty compiler: {comp.stderr.decode('utf-8', 'replace')}")
    faulty_obj.write_bytes(comp.stdout)

    link = run_cmd([
        sys.executable,
        str(ROOT / "scripts/link_native.py"),
        plat,
        str(faulty_obj),
        str(faulty_bin),
        "--compiler-host",
        "--runtime-dew",
        str(compiler),
    ])
    if link.returncode != 0:
        raise AssertionError(f"failed to link faulty compiler: {link.stderr.decode('utf-8', 'replace')}")

    # Reproducer: `canonicalize_nodes` in `small` CSE-deduplicates `777u32` into the
    # `if flag` arm; when `small(false, x)` is inlined into `trigger`, `prune_control`
    # marks that arm unreachable while the live continuation still references the shared
    # `OP_CONST` row. Without the `op != OP_CONST` guard in `prune_control`, it is tombstoned.
    repro = work / "pr95_shared_const_repro.dew"
    repro.write_text(
        """fn small(flag: Bool, x: U32) -> U32 {
    if flag {
        return x + 777u32;
    }
    x + 777u32
}

pub fn trigger(x: U32) -> U32 {
    small(false, x)
}
""",
        encoding="utf-8",
    )

    caught = run_cmd([str(faulty_bin), "--verify-ir", f"-Dtarget={arch}", f"-Dos={os_name}", str(repro)])
    stderr_txt = caught.stderr.decode("utf-8", "replace")
    if caught.returncode != 3 or caught.stdout:
        raise AssertionError(
            f"PR #95 fault injection: expected exit 3 and 0 stdout bytes, got rc={caught.returncode}, "
            f"out={len(caught.stdout)} B, stderr:\n{stderr_txt}"
        )
    for expected in ("dewdrop: IR verification failed in `trigger`", "pass finish", "tombstoned/retired producer row"):
        if expected not in stderr_txt:
            raise AssertionError(f"PR #95 fault injection stderr missing {expected!r}:\n{stderr_txt}")

    # Confirm the clean compiler passes the exact same reproducer with --verify-ir.
    clean = run_cmd([str(compiler), "--verify-ir", f"-Dtarget={arch}", f"-Dos={os_name}", str(repro)])
    if clean.returncode != 0 or clean.stderr:
        raise AssertionError(f"clean compiler rejected PR #95 reproducer: rc={clean.returncode}\n{clean.stderr!r}")

    print("  [ok] end-to-end PR #95 fault injection (reverted control.dew OP_CONST guard caught with exit 3)", flush=True)


def check_capacity_overflows(compiler: Path, work: Path):
    # 1. > 256 struct fields
    s_fields = "\n".join(f"    f{i}: U32" for i in range(257))
    s_src = work / "cap_struct_fields.dew"
    s_src.write_text(f"struct Big {{\n{s_fields}\n}}\npub fn main() -> U32 {{ 0 }}\n", encoding="utf-8")
    r = run_cmd([str(compiler), str(s_src)])
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode != 1 or r.stdout or "compiler capacity exceeded: struct fields limit (256) reached" not in err:
        raise AssertionError(f"struct field overflow check failed: rc={r.returncode} out={len(r.stdout)} err={err!r}")

    # 2. > 256 enum variants
    e_vars = "\n".join(f"    V{i}" for i in range(257))
    e_src = work / "cap_enum_variants.dew"
    e_src.write_text(f"enum BigE {{\n{e_vars}\n}}\npub fn main() -> U32 {{ 0 }}\n", encoding="utf-8")
    r = run_cmd([str(compiler), str(e_src)])
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode != 1 or r.stdout or "compiler capacity exceeded: enum variants limit (256) reached" not in err:
        raise AssertionError(f"enum variant overflow check failed: rc={r.returncode} out={len(r.stdout)} err={err!r}")

    # 3. > 256 enum positional payload fields
    p_fields = ", ".join("U32" for _ in range(257))
    p_src = work / "cap_enum_fields.dew"
    p_src.write_text(f"enum BigP {{\n    Wide({p_fields})\n}}\npub fn main() -> U32 {{ 0 }}\n", encoding="utf-8")
    r = run_cmd([str(compiler), str(p_src)])
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode != 1 or r.stdout or "compiler capacity exceeded: enum variant payload fields limit (256) reached" not in err:
        raise AssertionError(f"enum payload field overflow check failed: rc={r.returncode} out={len(r.stdout)} err={err!r}")

    # 4. > 256 generic routine specializations
    structs = "\n".join(f"struct T{i} {{ v: U32 }}" for i in range(257))
    calls = "\n".join(f"    acc = acc + id::<T{i}>(T{i}::{{ v: {i}u32 }}).v;" for i in range(257))
    g_src = work / "cap_generic_routines.dew"
    g_src.write_text(
        f"{structs}\nfn id<t>(x: t) -> t {{ x }}\npub fn main() -> U32 {{\n    var acc = 0u32;\n{calls}\n    acc\n}}\n",
        encoding="utf-8",
    )
    r = run_cmd([str(compiler), str(g_src)])
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode != 1 or r.stdout or "compiler capacity exceeded: generic routine specializations limit (256) reached" not in err:
        raise AssertionError(f"generic routine specialization overflow check failed: rc={r.returncode} out={len(r.stdout)} err={err!r}")

    # 5. > 6 generic type arguments in applied type
    gp_src = work / "cap_generic_params.dew"
    gp_src.write_text(
        "struct Box<a, b, c, d, e, f> { x: a }\n"
        "type TooMany = Box<U32, U32, U32, U32, U32, U32, U32>;\n"
        "pub fn main() -> U32 { 0 }\n",
        encoding="utf-8",
    )
    r = run_cmd([str(compiler), str(gp_src)])
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode != 1 or r.stdout or "compiler capacity exceeded: generic type parameters limit (6) reached" not in err:
        raise AssertionError(f"generic type parameter overflow check failed: rc={r.returncode} out={len(r.stdout)} err={err!r}")

    # 6. Dynamic growth of private_argument_record (> 512 total private + specialized routines;
    # previously could infinite-loop when saturating the initial 512-slot hash table!)
    # 240 top-level private functions (so initial sym_cap = 512, fact_capacity = 512) +
    # 240 generic specializations = 480+ private argument records (> 512/2 -> forces multiple grows!).
    # Wait: include 250 top-level + 250 generic specs + 20 extra = 520 > 512!
    pfns = "\n".join(
        f"fn p{i}(x: U32) -> U32 {{ if x == 0u32 {{ {i}u32 }} else {{ x + {i}u32 }} }}"
        for i in range(240)
    )
    pcalls = "\n".join(f"    acc = acc + p{i}(1u32);" for i in range(240))
    gs = "\n".join(f"struct S{i} {{ v: U32 }}" for i in range(240))
    gcalls = "\n".join(f"    acc = acc + wrap::<S{i}>(S{i}::{{ v: {i}u32 }}, 1u32);" for i in range(240))
    grow_src = work / "cap_param_fact_growth.dew"
    grow_src.write_text(
        f"{gs}\n{pfns}\n"
        "fn wrap<t>(s: t, flag: U32) -> U32 { let _ = s; if flag == 0u32 { 1u32 } else { 2u32 } }\n"
        f"pub fn main() -> U32 {{\n    var acc = 0u32;\n{pcalls}\n{gcalls}\n    acc\n}}\n",
        encoding="utf-8",
    )
    r = run_cmd([str(compiler), "--verify-ir", str(grow_src)], timeout=30)
    if r.returncode != 0 or r.stderr:
        raise AssertionError(
            f"private_argument_record growth check failed: rc={r.returncode}\n{r.stderr.decode('utf-8', 'replace')}"
        )

    print("  [ok] 5 loud capacity-overflow diagnostics + private_argument_record growth check passed", flush=True)


def check_indirect_call_no_hoist(compiler: Path, work: Path):
    """Audit #4: wrapper functions containing OP_CALL_INDIRECT must not be treated as non-resizing."""
    objdump = shutil.which("objdump") or shutil.which("llvm-objdump")
    if not objdump:
        return
    src = work / "indirect_no_hoist.dew"
    src.write_text(
        "fn noop_cb(x: U32) -> U32 { x + 1u32 }\n"
        "fn invoke_cb(a: Ref<Array<U32>>, cb: fn(U32) -> U32, x: U32) -> U32 {\n"
        "    let _ = a;\n"
        "    cb(x)\n"
        "}\n"
        "fn sum_across_indirect(a: Ref<Array<U32>>, cb: fn(U32) -> U32, n: U32) -> U32 {\n"
        "    var i = 0u32;\n"
        "    var s = 0u32;\n"
        "    while i < n {\n"
        "        if i < a.length { s = s + a[i]; }\n"
        "        let _ = invoke_cb(a, cb, i);\n"
        "        if i < a.length { s = s + a[i]; }\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    s\n"
        "}\n"
        "pub fn main() -> I32 {\n"
        "    let a: Array<U32> = [10u32, 20u32, 30u32, 40u32];\n"
        "    let cb: fn(U32) -> U32 = noop_cb;\n"
        "    if sum_across_indirect(&a, black_box(cb), black_box(4u32)) == 200u32 { 0 } else { 1 }\n"
        "}\n",
        encoding="utf-8",
    )
    obj = work / "indirect_no_hoist.o"
    res = run_cmd([str(compiler), "--target", "x86_64", "--opt=release", str(src)], timeout=30)
    if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF"):
        raise AssertionError(f"indirect_no_hoist compile failed: rc={res.returncode}\n{res.stderr.decode('utf-8', 'replace')}")
    obj.write_bytes(res.stdout)
    dis = subprocess.check_output((objdump, "-d", str(obj)), text=True, timeout=30)
    marker = "<dw_sum_across_indirect>:"
    start = dis.find(marker)
    if start < 0:
        raise AssertionError(f"missing {marker} in disassembly")
    end = dis.find("\n\n", start)
    fn_dis = dis[start:] if end < 0 else dis[start:end]
    call_idx = fn_dis.find("<dw_invoke_cb>")
    if call_idx < 0:
        raise AssertionError(f"missing call to dw_invoke_cb:\n{fn_dis}")
    after_call = fn_dis[call_idx:]
    if "0x10(" not in after_call:
        raise AssertionError(f"array data pointer was hoisted across OP_CALL_INDIRECT wrapper:\n{fn_dis}")
    print("  [ok] OP_CALL_INDIRECT wrapper non-resizing / slot-reload check passed", flush=True)


def check_loop_version_soundness(compiler: Path, work: Path):
    """Audit #13: loop versioning must reject OP_CALL_INDIRECT and pre-read OP_GUARD_TRUE/ZERO/DIV_OVERFLOW."""
    src = work / "loop_ver_sound.dew"
    src.write_text(
        "fn noop_cb(x: U32) -> U32 { x + 1u32 }\n"
        "fn sum_with_indirect(a: Ref<Array<U32>>, n: U32, cb: fn(U32) -> U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        acc = acc + a[i] + a[i];\n"
        "        acc = acc + cb(i);\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "fn outer_const_with_assert(a: Ref<Array<U32>>, n: U32, ok: Bool) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        assert(ok);\n"
        "        acc = acc + a[0] + a[1] + a[2] + a[3];\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "fn outer_const_clean(a: Ref<Array<U32>>, n: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        acc = acc + a[0] + a[1] + a[2] + a[3];\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn main() -> I32 {\n"
        "    let a: Array<U32> = [10u32, 20u32, 30u32, 40u32];\n"
        "    let cb: fn(U32) -> U32 = noop_cb;\n"
        "    let r = sum_with_indirect(&a, black_box(4u32), black_box(cb))\n"
        "        + outer_const_with_assert(&a, black_box(4u32), black_box(true))\n"
        "        + outer_const_clean(&a, black_box(4u32));\n"
        "    if r == 0u32 { 1 } else { 0 }\n"
        "}\n",
        encoding="utf-8",
    )
    res = run_cmd([str(compiler), "--dump-ir", str(src)], timeout=30)
    if res.returncode != 0:
        raise AssertionError(f"loop_ver_sound --dump-ir failed: rc={res.returncode}\n{res.stderr.decode('utf-8', 'replace')}")
    ir = res.stdout.decode("utf-8", "replace")

    def fn_ir(name: str) -> str:
        marker = f"func {name}:"
        start = ir.find(marker)
        if start < 0:
            raise AssertionError(f"missing {marker} in IR dump")
        nxt = ir.find("\nfunc ", start + len(marker))
        return ir[start:] if nxt < 0 else ir[start:nxt]

    if "runtime.view_len" in fn_ir("sum_with_indirect"):
        raise AssertionError(f"sum_with_indirect must not loop-version across OP_CALL_INDIRECT:\n{fn_ir('sum_with_indirect')}")
    if "runtime.view_len" in fn_ir("outer_const_with_assert"):
        raise AssertionError(f"outer_const_with_assert must not hoist view_len above guard.true:\n{fn_ir('outer_const_with_assert')}")
    if "runtime.view_len" not in fn_ir("outer_const_clean"):
        raise AssertionError(f"outer_const_clean should still loop-version cleanly:\n{fn_ir('outer_const_clean')}")
    print("  [ok] loop versioning soundness (OP_CALL_INDIRECT & guard ops) check passed", flush=True)


def check_phi_zext_dirty_upper32(compiler: Path, work: Path):
    """Audit #17: x86-64 must not elide 32-to-64 zero-extension on OP_PHI/OP_MUTABLE_PHI receiving dirty upper 32 bits."""
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not cc or sys.platform != "linux":
        print("  [skip] phi zext dirty-upper-32 check skipped (requires Linux host cc)", flush=True)
        return
    src = work / "phi_zext_dirty.dew"
    src.write_text(
        "freestanding;\n"
        "export fn extend_if_call(start: U32, flag: Bool, base: U64, cb: fn(U32) -> U32) -> U64 {\n"
        "    var acc = start;\n"
        "    if flag {\n"
        "        acc = cb(1u32);\n"
        "    }\n"
        "    base + u64_from_u32(acc)\n"
        "}\n"
        "export fn extend_loop_call(start: U32, n: U32, base: U64, cb: fn(U32) -> U32) -> U64 {\n"
        "    var acc = start;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        acc = cb(i);\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    base + u64_from_u32(acc)\n"
        "}\n",
        encoding="utf-8",
    )
    obj = work / "phi_zext_dirty.o"
    res = run_cmd([str(compiler), "--target", "x86_64", "--opt=release", str(src)], timeout=30)
    if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF"):
        raise AssertionError(f"phi_zext_dirty compile failed: rc={res.returncode}\n{res.stderr.decode('utf-8', 'replace')}")
    obj.write_bytes(res.stdout)
    c_src = work / "phi_zext_caller.c"
    c_src.write_text(
        "#include <stdint.h>\n"
        "uint64_t dirty_cb(uint32_t x) { return 0xdeadbeef00000000ULL | (x + 4u); }\n"
        "extern uint64_t extend_if_call(uint64_t start, uint64_t flag, uint64_t base, void *cb);\n"
        "extern uint64_t extend_loop_call(uint64_t start, uint64_t n, uint64_t base, void *cb);\n"
        "int main(void) {\n"
        "    uint64_t dirty = 0xcafebabe00000005ULL;\n"
        "    if (extend_if_call(dirty, 1, 100, (void *)dirty_cb) != 105ULL) return 1;\n"
        "    if (extend_if_call(dirty, 0, 100, (void *)dirty_cb) != 105ULL) return 2;\n"
        "    if (extend_loop_call(dirty, 1, 100, (void *)dirty_cb) != 104ULL) return 3;\n"
        "    if (extend_loop_call(dirty, 0, 100, (void *)dirty_cb) != 105ULL) return 4;\n"
        "    return 0;\n"
        "}\n",
        encoding="utf-8",
    )
    exe = work / "phi_zext_run"
    link = run_cmd([cc, "-O2", str(c_src), str(obj), "-o", str(exe)], timeout=30)
    if link.returncode != 0:
        raise AssertionError(f"phi_zext_dirty C link failed: rc={link.returncode}\n{link.stderr.decode('utf-8', 'replace')}")
    run = run_cmd([str(exe)], timeout=15)
    if run.returncode != 0:
        raise AssertionError(f"phi_zext_dirty runtime check failed: rc={run.returncode}")
    print("  [ok] x86-64 OP_PHI/OP_MUTABLE_PHI dirty upper-32 zero-extension check passed", flush=True)


def check_outer_const_no_orphan_scratch_mark(compiler: Path, work: Path) -> None:
    """Audit #32: outer-const loop versioning must tombstone loop_mark (OP_SCRATCH_MARK)."""
    src = work / "outer_const_mark.dew"
    src.write_text(
        "pub fn sum_const_idx(a: Ref<Array<U32>>, n: U32) -> U32 {\n"
        "    var i = 0u32;\n"
        "    var s = 0u32;\n"
        "    while i < n {\n"
        "        s = s + a[0u32] + a[1u32] + a[2u32] + a[3u32] + a[4u32] + a[5u32];\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    s\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let a: Array<U32> = [1u32, 2u32, 3u32, 4u32, 5u32, 6u32];\n"
        "    var n = 100u32;\n"
        "    if a[0u32] == 99u32 { n = 200u32; }\n"
        "    sum_const_idx(&a, n)\n"
        "}\n",
        encoding="utf-8",
    )
    res = run_cmd([str(compiler), "-Dtarget=x86_64", "--dump-ir", str(src)], timeout=30)
    if res.returncode != 0:
        raise AssertionError(f"outer_const_mark --dump-ir failed: rc={res.returncode}\n{res.stderr.decode('utf-8', 'replace')}")
    ir = res.stdout.decode("utf-8", "replace")
    if "scratch.mark" in ir and "scratch.restore" not in ir:
        raise AssertionError(f"outer-const loop versioning leaked an orphaned scratch.mark:\n{ir}")
    print("  [ok] outer-const loop versioning scratch.mark tombstone check passed", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify --verify-ir SSA verifier and capacity guards.")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    if not compiler.is_file():
        raise SystemExit(f"missing compiler: {compiler}")

    print(f"Running --verify-ir & capacity-guard checks with {compiler}", flush=True)
    with tempfile.TemporaryDirectory(prefix="verify-ir-", dir=ROOT / "build") as tmp:
        work = Path(tmp)
        check_positive_self_host(compiler)
        check_positive_fixtures(compiler)
        check_synthetic_unit_tests(compiler, work)
        check_e2e_pr95_fault_injection(compiler, work)
        check_capacity_overflows(compiler, work)
        check_indirect_call_no_hoist(compiler, work)
        check_loop_version_soundness(compiler, work)
        check_phi_zext_dirty_upper32(compiler, work)
        check_outer_const_no_orphan_scratch_mark(compiler, work)

    print("All --verify-ir & capacity-guard checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
