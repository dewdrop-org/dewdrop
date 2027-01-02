#!/usr/bin/env python3
"""Verification gate for the opt-in SSA IR verifier (`--verify-ir`, `--verify-after-each-pass`) and capacity guards.

Exercises:
1. Positive / byte-identical parity on the full self-hosted compiler (`self_host/`) across
   x86_64 (release, debug, release + --debug-info=full), aarch64, riscv64, and wasm32-wasi,
   plus key language/optimization/stdlib fixtures under both `--verify-ir` and `--verify-after-each-pass`.
2. CLI option checks (duplicate `--verify-ir` / `--verify-after-each-pass` rejection, combined
   flags, and `--dump-ir` compatibility).
3. Direct synthetic SSA tape unit tests invoking `verify_ssa_tape` / `verify_ssa_tape_staged`
   from `self_host/00_schema/verify_ir.dew` across every verified invariant (codes 1..24, including
   tombstoned OP_CONST, OOB/unaligned operands, cyclic/dangling aliases, use-before-def,
   dominance, dead producers, invalid branch/edge/phi/select/edge-move/arg-link/match-table/
   OP_DEBUG rows, block backedge metadata, row & edge-move types, post-liveness use-count/
   last-use exactness, post-homing HOME_* tags, and binary SIMD min/max opcodes 595..598).
4. End-to-end compiler fault injection reverting the `op != OP_CONST` guard in
   `self_host/10_frontend/control.dew:prune_control` to prove `--verify-ir` catches it at `finish` and
   `--verify-after-each-pass` pinpoints it immediately at `simplify-control`.
5. Loud capacity-overflow diagnostics and dynamic growth checks (struct fields, enum variants,
   enum payload fields, generic routine specializations, generic type parameters, and
   `private_argument_record` hash-table growth past 512 entries).
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SELF_HOST_DIR = ROOT / "self_host"

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
from check_common import extract_elf64_section  # noqa: E402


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


def assert_compile_parity(
    compiler: Path,
    label: str,
    extra_args: list[str],
    sources: list[Path],
    *,
    verify_flag: str | None = None,
    verify_flags: tuple[str, ...] = ("--verify-ir", "--verify-after-each-pass"),
) -> bytes:
    flags_to_check = (verify_flag,) if verify_flag is not None else verify_flags
    base_cmd = [str(compiler), *extra_args, *[str(s) for s in sources]]
    r_base = run_cmd(base_cmd)
    if r_base.returncode != 0:
        raise AssertionError(f"{label} (baseline) failed rc={r_base.returncode}:\n{r_base.stderr.decode('utf-8', 'replace')}")
    for flag in flags_to_check:
        ver_cmd = [str(compiler), flag, *extra_args, *[str(s) for s in sources]]
        r_ver = run_cmd(ver_cmd)
        if r_ver.returncode != 0:
            raise AssertionError(f"{label} ({flag}) failed rc={r_ver.returncode}:\n{r_ver.stderr.decode('utf-8', 'replace')}")
        if r_ver.stderr:
            raise AssertionError(f"{label} ({flag}) emitted unexpected stderr:\n{r_ver.stderr.decode('utf-8', 'replace')}")
        if r_base.stdout != r_ver.stdout:
            raise AssertionError(
                f"{label}: {flag} changed output bytes ({len(r_base.stdout)} vs {len(r_ver.stdout)})"
            )
    return r_base.stdout


def check_positive_self_host(compiler: Path, *, fast: bool = False) -> dict[str, bytes]:
    sh = self_host_sources()
    # `--verify-after-each-pass` is a strict superset of `--verify-ir` (it verifies after every pass
    # including final verification). Keep `--verify-ir` explicitly exercised on x86_64 (and wasm32
    # in full mode) for CLI flag coverage, avoiding redundant full 140-file self_host compiles.
    if fast:
        configs = [
            ("self_host x86_64 release", ["--target=x86_64", "--os=linux", "--opt=release"], ("--verify-ir", "--verify-after-each-pass")),
            ("self_host x86_64 release+debug-full", ["--target=x86_64", "--os=linux", "--opt=release", "--debug-info=full"], ("--verify-after-each-pass",)),
            ("self_host wasm32-wasi release", ["--target=wasm32-wasi"], ("--verify-after-each-pass",)),
        ]
    else:
        configs = [
            ("self_host x86_64 release", ["--target=x86_64", "--os=linux", "--opt=release"], ("--verify-ir", "--verify-after-each-pass")),
            ("self_host x86_64 debug", ["--target=x86_64", "--os=linux", "--opt=debug"], ("--verify-after-each-pass",)),
            ("self_host x86_64 release+debug-full", ["--target=x86_64", "--os=linux", "--opt=release", "--debug-info=full"], ("--verify-after-each-pass",)),
            ("self_host aarch64 release", ["--target=aarch64", "--os=linux"], ("--verify-after-each-pass",)),
            ("self_host riscv64 release", ["--target=riscv64", "--os=linux"], ("--verify-after-each-pass",)),
            ("self_host wasm32-wasi release", ["--target=wasm32-wasi"], ("--verify-ir", "--verify-after-each-pass")),
        ]
    workers = min(8, os.cpu_count() or 2)
    cached: dict[str, bytes] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [
            (label, pool.submit(assert_compile_parity, compiler, label, args, sh, verify_flags=vflags))
            for label, args, vflags in configs
        ]
        for label, fut in futs:
            cached[label] = fut.result()
    print(f"  [ok] self_host --verify-ir & --verify-after-each-pass parity ({len(configs)} target/mode configs)", flush=True)
    return cached


def check_positive_fixtures(compiler: Path, *, fast: bool = False):
    stdlib_bundle = [
        ROOT / "stdlib/option.dew",
        ROOT / "stdlib/numbers.dew",
        ROOT / "stdlib/arrays.dew",
        ROOT / "stdlib/bytes.dew",
        ROOT / "stdlib/sort.dew",
        ROOT / "fixtures/stdlib.dew",
    ]
    fixture_cases = [
        ("type-namespaced-functions x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/type-namespaced-functions.dew"]),
        ("type-namespaced-functions wasm32-wasi", ["--target=wasm32-wasi"], [ROOT / "fixtures/type-namespaced-functions.dew"]),
        ("type-namespaced-functions debug-full", ["--target=x86_64", "--os=linux", "--opt=release", "--debug-info=full"], [ROOT / "fixtures/type-namespaced-functions.dew"]),
        ("auto-vec-loops x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/auto-vec-loops.dew"]),
        ("simd-loops x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/simd-loops.dew"]),
        ("simd-first-class-ops x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/simd-first-class-ops.dew"]),
        ("simd-first-class-ops x86_64 debug-full", ["--target=x86_64", "--os=linux", "--opt=release", "--debug-info=full"], [ROOT / "fixtures/simd-first-class-ops.dew"]),
        ("simd-first-class-ops aarch64", ["--target=aarch64", "--os=linux"], [ROOT / "fixtures/simd-first-class-ops.dew"]),
        ("simd-first-class-ops riscv64", ["--target=riscv64", "--os=linux"], [ROOT / "fixtures/simd-first-class-ops.dew"]),
        ("simd-first-class-ops wasm32-wasi", ["--target=wasm32-wasi"], [ROOT / "fixtures/simd-first-class-ops.dew"]),
        ("stdlib x86_64", ["--target=x86_64", "--os=linux"], stdlib_bundle),
        ("stdlib wasm32-wasi", ["--target=wasm32-wasi"], stdlib_bundle),
        ("guards x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/guards.dew"]),
        ("loop-carried-branches x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/loop-carried-branches.dew"]),
        ("ir-pruning x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/ir-pruning.dew"]),
        ("return-facts x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/return-facts.dew"]),
        ("match-byte-table x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/match-byte-table.dew"]),
        ("guarded-patterns x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/guarded-patterns.dew"]),
        ("recursive-aggregates x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/recursive-aggregates.dew"]),
        ("shared-mid-end-opts x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/shared-mid-end-opts.dew"]),
        ("shared-mid-end-opts x86_64 debug-full", ["--target=x86_64", "--os=linux", "--opt=release", "--debug-info=full"], [ROOT / "fixtures/shared-mid-end-opts.dew"]),
        ("shared-mid-end-opts aarch64", ["--target=aarch64", "--os=linux"], [ROOT / "fixtures/shared-mid-end-opts.dew"]),
        ("shared-mid-end-opts riscv64", ["--target=riscv64", "--os=linux"], [ROOT / "fixtures/shared-mid-end-opts.dew"]),
        ("shared-mid-end-opts wasm32-wasi", ["--target=wasm32-wasi"], [ROOT / "fixtures/shared-mid-end-opts.dew"]),
        ("shared-mid-end-simd x86_64", ["--target=x86_64", "--os=linux"], [ROOT / "fixtures/shared-mid-end-simd.dew"]),
        ("shared-mid-end-simd aarch64", ["--target=aarch64", "--os=linux"], [ROOT / "fixtures/shared-mid-end-simd.dew"]),
        ("shared-mid-end-simd riscv64", ["--target=riscv64", "--os=linux"], [ROOT / "fixtures/shared-mid-end-simd.dew"]),
        ("shared-mid-end-simd wasm32-wasi", ["--target=wasm32-wasi"], [ROOT / "fixtures/shared-mid-end-simd.dew"]),
    ]
    workers = min(8, os.cpu_count() or 2)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = []
        for idx, (label, args, srcs) in enumerate(fixture_cases):
            vflags = ("--verify-ir", "--verify-after-each-pass") if (not fast or idx < 2) else ("--verify-after-each-pass",)
            futs.append(pool.submit(assert_compile_parity, compiler, label, args, srcs, verify_flags=vflags))
        for fut in futs:
            fut.result()

    # Duplicate --verify-ir / --verify-after-each-pass options must fail cleanly with exit 2 and no stdout.
    dup = run_cmd([str(compiler), "--verify-ir", "--verify-ir", str(ROOT / "fixtures/scalars.dew")])
    if dup.returncode != 2 or dup.stdout or b"duplicate option: --verify-ir" not in dup.stderr:
        raise AssertionError(f"duplicate --verify-ir check failed: rc={dup.returncode} out={len(dup.stdout)} err={dup.stderr!r}")

    dup_each = run_cmd([str(compiler), "--verify-after-each-pass", "--verify-after-each-pass", str(ROOT / "fixtures/scalars.dew")])
    if dup_each.returncode != 2 or dup_each.stdout or b"duplicate option: --verify-after-each-pass" not in dup_each.stderr:
        raise AssertionError(f"duplicate --verify-after-each-pass check failed: rc={dup_each.returncode} out={len(dup_each.stdout)} err={dup_each.stderr!r}")

    # Combined --verify-ir --verify-after-each-pass must succeed cleanly with identical bytes.
    comb = run_cmd([str(compiler), "--verify-ir", "--verify-after-each-pass", str(ROOT / "fixtures/type-namespaced-functions.dew")])
    plain = run_cmd([str(compiler), str(ROOT / "fixtures/type-namespaced-functions.dew")])
    if comb.returncode != 0 or comb.stderr or comb.stdout != plain.stdout:
        raise AssertionError(f"combined --verify-ir --verify-after-each-pass failed: rc={comb.returncode} err={comb.stderr!r}")

    # --dump-ir --verify-ir and --dump-ir --verify-after-each-pass must succeed cleanly and match --dump-ir.
    dump_plain = run_cmd([str(compiler), "--dump-ir", str(ROOT / "fixtures/type-namespaced-functions.dew")])
    dump_ver = run_cmd([str(compiler), "--dump-ir", "--verify-ir", str(ROOT / "fixtures/type-namespaced-functions.dew")])
    dump_each = run_cmd([str(compiler), "--dump-ir", "--verify-after-each-pass", str(ROOT / "fixtures/type-namespaced-functions.dew")])
    if dump_plain.returncode != 0 or dump_ver.returncode != 0 or dump_plain.stdout != dump_ver.stdout:
        raise AssertionError(f"--dump-ir --verify-ir mismatch: rc={dump_ver.returncode} err={dump_ver.stderr!r}")
    if dump_each.returncode != 0 or dump_each.stderr or dump_plain.stdout != dump_each.stdout:
        raise AssertionError(f"--dump-ir --verify-after-each-pass mismatch: rc={dump_each.returncode} err={dump_each.stderr!r}")

    print(f"  [ok] fixture --verify-ir & --verify-after-each-pass parity ({len(fixture_cases)} fixture configs + CLI flags)", flush=True)


SYNTHETIC_UNIT_HARNESS = r"""
type Words = &Array<U32>

fn module_info(module: Words) -> U32 { module[0] + module[1] }
fn row_index(row: U32) -> U32 { row / TAPE_STRIDE }
fn compiler_phase(tag: U32) -> U32 { let _ = tag; 0 }
fn pure_instruction(op: U32) -> Bool { op >= 65 && op < 582 }
fn packed_mem_op(op: U32) -> Bool { op >= OP_PACKED_MEM_FIRST && op <= 594 }
fn native_effect_op(op: U32) -> Bool { op >= 600 && op <= OP_NATIVE_EFFECT_LAST }
fn debug_tape_enabled(tape: Words) -> Bool { (tape[6] & 1073741824u32) != 0 }
fn debug_tape_error(tape: Words, module: Words) -> U32 { let _ = tape; let _ = module; 0 }
fn debug_tape_error_row(tape: Words, module: Words) -> U32 { let _ = tape; let _ = module; 0 }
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
fn tape_row_mask(tape: Words, start: U32, low_mask: U64, high_mask: U64, above: U32) -> U32 {
    var mask = 0u32;
    var row = start;
    var bit = 0u32;
    let end = tape.length;
    while bit < 32u32 && row < end {
        let op = tape[row];
        let hit = if op < 64u32 { ((low_mask >> u32_pair(op, 0u32)) & 1u64) != 0u64 }
            else if op < 128u32 { ((high_mask >> u32_pair(op - 64u32, 0u32)) & 1u64) != 0u64 }
            else { false };
        if hit || op >= above { mask = mask | (1u32 << bit); }
        row = row + TAPE_STRIDE;
        bit = bit + 1u32;
    }
    mask
}
fn copy_code_words(dst: Words, first: U32, src: Words, start: U32, count: U32) -> U32 {
    var i = 0u32;
    while i < count {
        if first + i < dst.length { dst[first + i] = src[start + i]; }
        else { dst.push(src[start + i]); }
        i = i + 1;
    }
    count
}
fn dbg_records_start(dbg: Words) -> U32 {
    if dbg.length < DBG_HDR_WORDS { return dbg.length; }
    DBG_HDR_WORDS + dbg[3] * DBG_SCOPE_STRIDE
}
extern "rt" {
    fn reset_words(arr: Words, len: U32) -> U32 = "ds_bytes_truncate"
}

fn push_row(t: Words, op: U32, a: U32, b: U32, c: U32, ty: U32) -> U32 {
    let row = t.length;
    t.push(op); t.push(a); t.push(b); t.push(c); t.push(0); t.push(0); t.push(ty);
    row
}

fn new_tape(t: Words) -> Unit {
    push_row(t, 0, 0, 0, 0, 0);
}

fn add_edge_move(t: Words, edge: U32, phi: U32, val: U32) -> U32 {
    let mv = push_row(t, OP_EDGE_MOVE, val, 0, 0, phi);
    let tail = t[edge + 5];
    if tail == 0 { t[edge + 3] = mv; } else { t[tail + 2] = mv; }
    t[edge + 5] = mv;
    t[mv + 3] = tail;
    t[mv + 4] = edge;
    t[mv + 5] = t[phi + 1];
    t[phi + 1] = mv;
    mv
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

// 13. OP_SELECT with incompatible arm/result type
fn case_13() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let c = push_row(&t, OP_CONST, 1, 0, 0, TY_BOOL);
    let v = push_row(&t, OP_CONST, 5, 0, 0, TY_U32);
    let sel = push_row(&t, OP_SELECT, v, v, c, TY_F64);
    expect_fail(&t, sel, VERIFY_ERR_BAD_TYPE, sel, 13)
}

// 14. Cyclic OP_EDGE_MOVE list
fn case_14() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let phi = push_row(&t, OP_PHI, 0, blk, 0, TY_U32);
    let c = push_row(&t, OP_CONST, 9, 0, 0, TY_U32);
    let mv = push_row(&t, OP_EDGE_MOVE, c, 28, 0, phi);
    let e = push_row(&t, OP_EDGE, 0, blk, mv, 0);
    t[mv + 4] = e;
    expect_fail(&t, 0, VERIFY_ERR_BAD_MOVE_LIST, e, 14)
}

// 15. Demanded OP_PHI whose owner block is OP_UNREACHABLE
fn case_15() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let dead_blk = push_row(&t, OP_UNREACHABLE, 0, 0, 0, 0);
    let _live_blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let phi = push_row(&t, OP_PHI, 0, dead_blk, 0, TY_U32);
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

fn expect_ok_staged(t: Words, result: U32, stage_flags: U32, code_id: U32) -> U32 {
    let m: Array<U32> = [0, 0];
    let err: Array<U32> = [0, 0, 0];
    if !verify_ssa_tape_staged(t, &m, result, 0, stage_flags, &err) { return 100 + code_id; }
    0
}

fn expect_fail_staged(t: Words, result: U32, stage_flags: U32, want_reason: U32, want_row: U32, code_id: U32) -> U32 {
    let m: Array<U32> = [0, 0];
    let err: Array<U32> = [0, 0, 0];
    if verify_ssa_tape_staged(t, &m, result, 0, stage_flags, &err) { return 200 + code_id; }
    if err[0] != want_reason { return 300 + code_id; }
    if want_row != U32_MAX && err[1] != want_row { return 400 + code_id; }
    0
}

fn expect_ok_staged_imms(t: Words, result: U32, stage_flags: U32, imms: Words, code_id: U32) -> U32 {
    let m: Array<U32> = [0, 0];
    let err: Array<U32> = [0, 0, 0];
    if !verify_ssa_tape_staged_imms(t, &m, result, u32_pair(0u32, stage_flags), imms, &err) { return 100 + code_id; }
    0
}

fn expect_fail_staged_imms(t: Words, result: U32, stage_flags: U32, imms: Words, want_reason: U32, want_row: U32, code_id: U32) -> U32 {
    let m: Array<U32> = [0, 0];
    let err: Array<U32> = [0, 0, 0];
    if verify_ssa_tape_staged_imms(t, &m, result, u32_pair(0u32, stage_flags), imms, &err) { return 200 + code_id; }
    if err[0] != want_reason { return 300 + code_id; }
    if want_row != U32_MAX && err[1] != want_row { return 400 + code_id; }
    0
}

// 19. Non-multiple-of-7 tape length
fn case_19() -> U32 {
    let t: Array<U32> = [0, 0, 0, 0, 0, 0, 0, 1, 2];
    expect_fail(&t, 0, VERIFY_ERR_TAPE_LEN, 0, 19)
}

// 20. Dominance violation: value defined in `yes` arm used in diamond join block
fn case_20() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let cond = push_row(&t, OP_PARAM, 0, 0, 0, TY_BOOL);    // 7
    let x = push_row(&t, OP_PARAM, 1, 0, 0, TY_U32);        // 14
    let _br = push_row(&t, OP_BRANCH, cond, 28, 0, 49);     // 21 -> yes=28, no=49
    let _by = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 28
    let yv = push_row(&t, OP_I32_ADD, x, x, 0, TY_U32);     // 35 (only defined in yes arm!)
    let _ey = push_row(&t, OP_EDGE, 0, 63, 0, 0);           // 42 -> join=63
    let _bn = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 49
    let _en = push_row(&t, OP_EDGE, 0, 63, 0, 0);           // 56 -> join=63
    let _bj = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 63
    let bad = push_row(&t, OP_I32_ADD, yv, x, 0, TY_U32);   // 70 (yv does not dominate join!)
    expect_fail(&t, bad, VERIFY_ERR_DOMINANCE, bad, 20)
}

// 21. Valid dominance: entry-block def used in both arms and diamond join block via OP_PHI + OP_EDGE_MOVE
fn case_21() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let cond = push_row(&t, OP_PARAM, 0, 0, 0, TY_BOOL);    // 7
    let x = push_row(&t, OP_PARAM, 1, 0, 0, TY_U32);        // 14
    let _br = push_row(&t, OP_BRANCH, cond, 28, 0, 49);     // 21
    let _by = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 28
    let yv = push_row(&t, OP_I32_ADD, x, x, 0, TY_U32);     // 35
    let ey = push_row(&t, OP_EDGE, 0, 63, 0, 0);            // 42
    let _bn = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 49
    let en = push_row(&t, OP_EDGE, 0, 63, 0, 0);            // 56
    let bj = push_row(&t, OP_BLOCK, 0, 0, 0, 0);            // 63
    let phi = push_row(&t, OP_PHI, 0, bj, 0, TY_U32);       // 70
    let _my = add_edge_move(&t, ey, phi, yv);               // 77
    let _mn = add_edge_move(&t, en, phi, x);                // 84
    let out = push_row(&t, OP_I32_ADD, phi, x, 0, TY_U32);  // 91
    expect_ok(&t, out, 21)
}

// 22. Dangling undemanded OP_ALIAS pointing out of bounds
fn case_22() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let bad_alias = push_row(&t, OP_ALIAS, 700, 0, 0, TY_U32);
    expect_fail(&t, p, VERIFY_ERR_DANGLING_ALIAS, bad_alias, 22)
}

// 23. Cyclic undemanded OP_ALIAS chain
fn case_23() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);        // 7
    let a1 = push_row(&t, OP_ALIAS, 21, 0, 0, TY_U32);      // 14 -> 21
    let _a2 = push_row(&t, OP_ALIAS, a1, 0, 0, TY_U32);     // 21 -> 14
    expect_fail(&t, p, VERIFY_ERR_DANGLING_ALIAS, a1, 23)
}

// 24. Undemanded OP_ALIAS targeting a non-producer OP_BLOCK row
fn case_24() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let bad_alias = push_row(&t, OP_ALIAS, blk, 0, 0, TY_U32);
    expect_fail(&t, p, VERIFY_ERR_DANGLING_ALIAS, bad_alias, 24)
}

// 25. Irreducible CFG: backward OP_EDGE to a non-dominating sibling OP_BLOCK
fn case_25() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let cond = push_row(&t, OP_PARAM, 0, 0, 0, TY_BOOL);    // 7
    let _br = push_row(&t, OP_BRANCH, cond, 21, 0, 35);     // 14 -> yes=21, no=35
    let by = push_row(&t, OP_BLOCK, 0, 0, 0, 0);            // 21
    let _ey = push_row(&t, OP_EDGE, 0, 49, 0, 0);           // 28 -> join=49
    let _bn = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 35
    let bad_e = push_row(&t, OP_EDGE, 0, by, 0, 0);         // 42 -> backward jump to sibling `by`!
    let _bj = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 49
    expect_fail(&t, 0, VERIFY_ERR_BAD_BLOCK_TARGET, bad_e, 25)
}

// 26. Post-label_control corrupted OP_BLOCK loop backedge metadata
fn case_26() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);        // 7
    let blk = push_row(&t, OP_BLOCK, 0, 21, 0, 0);          // 14: claims backedge at row 21 (not an OP_EDGE!)
    let c = push_row(&t, OP_CONST, 1, 0, 0, TY_U32);        // 21
    let s = push_row(&t, OP_I32_ADD, p, c, 0, TY_U32);      // 28
    expect_fail_staged(&t, s, VERIFY_STAGE_LABELED, VERIFY_ERR_BAD_BLOCK_TARGET, blk, 26)
}

// 27. Orphaned OP_PHI (owner == 0 with no OP_SELECT producer)
fn case_27() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let _c = push_row(&t, OP_CONST, 5, 0, 0, TY_U32);
    let phi = push_row(&t, OP_PHI, 0, 0, 0, TY_U32);
    expect_fail(&t, phi, VERIFY_ERR_BAD_PHI_OWNER, phi, 27)
}

// 28. Row type inconsistency: OP_I32_ADD taking a TY_U64 operand
fn case_28() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p32 = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let p64 = push_row(&t, OP_PARAM, 1, 0, 0, TY_U64);
    let bad = push_row(&t, OP_I32_ADD, p32, p64, 0, TY_U32);
    expect_fail(&t, bad, VERIFY_ERR_BAD_TYPE, bad, 28)
}

// 29. Demanded value producer with invalid/void type 0
fn case_29() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let bad_c = push_row(&t, OP_CONST, 7, 0, 0, 0);
    expect_fail(&t, bad_c, VERIFY_ERR_BAD_TYPE, bad_c, 29)
}

// 30. OP_EDGE_MOVE -> OP_PHI type mismatch (TY_F64 source into TY_U32 OP_PHI)
fn case_30() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let cond = push_row(&t, OP_PARAM, 0, 0, 0, TY_BOOL);    // 7
    let x = push_row(&t, OP_PARAM, 1, 0, 0, TY_U32);        // 14
    let f = push_row(&t, OP_PARAM, 2, 0, 0, TY_F64);        // 21
    let _br = push_row(&t, OP_BRANCH, cond, 35, 0, 49);     // 28
    let _by = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 35
    let ey = push_row(&t, OP_EDGE, 0, 63, 0, 0);            // 42
    let _bn = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 49
    let en = push_row(&t, OP_EDGE, 0, 63, 0, 0);            // 56
    let bj = push_row(&t, OP_BLOCK, 0, 0, 0, 0);            // 63
    let phi = push_row(&t, OP_PHI, 0, bj, 0, TY_U32);       // 70
    let _my = add_edge_move(&t, ey, phi, f);                // 77: TY_F64 into TY_U32 phi!
    let _mn = add_edge_move(&t, en, phi, x);                // 84
    expect_fail(&t, phi, VERIFY_ERR_BAD_EDGE_TYPE, ey, 30)
}

// 31. OP_EDGE_MOVE -> loop-header OP_PHI type mismatch (TY_U64 source into TY_U32 OP_PHI)
fn case_31() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let x64 = push_row(&t, OP_PARAM, 0, 0, 0, TY_U64);      // 7
    let _e0 = push_row(&t, OP_EDGE, 0, 21, 0, 0);           // 14 -> blk=21
    let blk = push_row(&t, OP_BLOCK, 0, 0, 0, 0);           // 21
    let phi = push_row(&t, OP_PHI, 0, blk, 0, TY_U32);      // 28
    let e_back = push_row(&t, OP_EDGE, 0, blk, 0, 0);       // 35
    let _mv = add_edge_move(&t, e_back, phi, x64);          // 42
    expect_fail(&t, phi, VERIFY_ERR_BAD_EDGE_TYPE, e_back, 31)
}

// 32. Post-liveness exactness: valid exact liveness passes, and zeroed use_count fails
fn case_32() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);        // 7
    let c = push_row(&t, OP_CONST, 42, 0, 0, TY_U32);       // 14
    let s = push_row(&t, OP_I32_ADD, p, c, 0, TY_U32);      // 21
    let end = t.length;                                     // 28
    t[p + 3] = 1; t[p + 4] = s;
    t[c + 3] = 1; t[c + 4] = s;
    t[s + 3] = 1; t[s + 4] = end;
    let st = VERIFY_STAGE_LIVENESS | VERIFY_STAGE_EXACT_LIVENESS;
    let ok = expect_ok_staged(&t, s, st, 32);
    if ok != 0 { return ok; }
    t[p + 3] = 0; // corrupt use_count to 0 while `s` still uses `p`
    expect_fail_staged(&t, s, st, VERIFY_ERR_BAD_USE_COUNT, p, 32)
}

// 33. Post-liveness last_use violation: last_use precedes a live consumer
fn case_33() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);        // 7
    let s1 = push_row(&t, OP_I32_ADD, p, p, 0, TY_U32);     // 14
    let s2 = push_row(&t, OP_I32_ADD, s1, p, 0, TY_U32);    // 21
    let end = t.length;                                     // 28
    t[p + 3] = 3; t[p + 4] = s1; // stale! `s2` (row 21) also uses `p`
    t[s1 + 3] = 1; t[s1 + 4] = s2;
    t[s2 + 3] = 1; t[s2 + 4] = end;
    expect_fail_staged(&t, s2, VERIFY_STAGE_LIVENESS, VERIFY_ERR_BAD_LAST_USE, p, 33)
}

// 34. Post-homing HOME_XMM_TAG assigned to an integer row
fn case_34() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let s = push_row(&t, OP_I32_ADD, p, p, 0, TY_U32);
    t[s + 5] = HOME_XMM_TAG | 2u32;
    let st = VERIFY_STAGE_HOMING | (TARGET_ARCH_X86_64 << VERIFY_STAGE_ARCH_SHIFT);
    expect_fail_staged(&t, s, st, VERIFY_ERR_BAD_HOME, s, 34)
}

// 35. Post-homing valid GP+XMM tags pass, and out-of-range x86_64 GP reg (20) fails
fn case_35() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let f = push_row(&t, OP_PARAM, 1, 0, 0, TY_F64);
    let s = push_row(&t, OP_I32_ADD, p, p, 0, TY_U32);
    let fs = push_row(&t, OP_F64_ADD, f, f, 0, TY_F64);
    let _ret = push_row(&t, OP_RETURN, s, 0, 0, 0);
    t[s + 5] = HOME_GP_TAG | 3u32;
    t[fs + 5] = HOME_XMM_TAG | 4u32;
    let st = VERIFY_STAGE_HOMING | (TARGET_ARCH_X86_64 << VERIFY_STAGE_ARCH_SHIFT);
    let ok = expect_ok_staged(&t, fs, st, 35);
    if ok != 0 { return ok; }
    t[s + 5] = HOME_GP_TAG | 20u32; // invalid x86_64 GP register (>= 16)
    expect_fail_staged(&t, fs, st, VERIFY_ERR_BAD_HOME, s, 35)
}

// 36. Binary SIMD min/max opcode (OP_VEC_SMIN) validates RHS vector type
fn case_36() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let v = push_row(&t, OP_PARAM, 0, 0, 0, TY_I32X4);
    let s = push_row(&t, OP_PARAM, 1, 0, 0, TY_U32);        // scalar U32 (invalid RHS for vec smin!)
    let ok_v = push_row(&t, OP_VEC_SMIN, v, v, 0, TY_I32X4);
    let ok = expect_ok(&t, ok_v, 36);
    if ok != 0 { return ok; }
    let bad_v = push_row(&t, OP_VEC_SMIN, v, s, 0, TY_I32X4);
    expect_fail(&t, bad_v, VERIFY_ERR_BAD_TYPE, bad_v, 36)
}

// 37. VERIFY_STAGE_NORMALIZED rejects surviving OP_ALIAS, OP_BOOL_PROOF, frontend-only ops, and OP_TOMBSTONE
fn case_37() -> U32 {
    let t1: Array<U32> = [];
    new_tape(&t1);
    let p1 = push_row(&t1, OP_PARAM, 0, 0, 0, TY_U32);
    let a1 = push_row(&t1, OP_ALIAS, p1, 0, 0, TY_U32);
    let rc1 = expect_fail_staged(&t1, p1, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_SURVIVING_ALIAS, a1, 37);
    if rc1 != 0 { return rc1; }

    let t2: Array<U32> = [];
    new_tape(&t2);
    let p2 = push_row(&t2, OP_PARAM, 0, 0, 0, TY_BOOL);
    let bp = push_row(&t2, OP_BOOL_PROOF, p2, 0, 0, TY_BOOL);
    let rc2 = expect_fail_staged(&t2, p2, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_SURVIVING_ALIAS, bp, 37);
    if rc2 != 0 { return rc2; }

    let t3: Array<U32> = [];
    new_tape(&t3);
    let p3 = push_row(&t3, OP_PARAM, 0, 0, 0, TY_U32);
    let b3 = push_row(&t3, OP_BINDING, 0, 0, 0, TY_U32);
    let rc3 = expect_fail_staged(&t3, p3, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_SURVIVING_FRONTEND_OP, b3, 37);
    if rc3 != 0 { return rc3; }

    let t4: Array<U32> = [];
    new_tape(&t4);
    let p4 = push_row(&t4, OP_PARAM, 0, 0, 0, TY_U32);
    let lc = push_row(&t4, OP_LOOP_CONTEXT, 0, 0, 0, 0);
    let rc4 = expect_fail_staged(&t4, p4, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_SURVIVING_FRONTEND_OP, lc, 37);
    if rc4 != 0 { return rc4; }

    let t5: Array<U32> = [];
    new_tape(&t5);
    let p5 = push_row(&t5, OP_PARAM, 0, 0, 0, TY_U32);
    let ts = push_row(&t5, OP_TOMBSTONE, 0, 0, 0, 0);
    expect_fail_staged(&t5, p5, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_SURVIVING_FRONTEND_OP, ts, 37)
}

// 38. normalize_tape resolves multi-hop OP_ALIAS/OP_BOOL_PROOF, strips frontend rows, compacts & remaps CFG/call/FMA/header
fn case_38() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let cond = push_row(&t, OP_PARAM, 0, 0, 0, TY_BOOL);
    let x = push_row(&t, OP_PARAM, 1, 0, 0, TY_U32);
    let f = push_row(&t, OP_PARAM, 2, 0, 0, TY_F64);
    let _bdg = push_row(&t, OP_BINDING, 0, 0, 0, TY_U32);
    t[5] = _bdg;
    let a1 = push_row(&t, OP_ALIAS, x, 0, 0, TY_U32);
    let a2 = push_row(&t, OP_ALIAS, a1, 0, 0, TY_U32);
    let bp = push_row(&t, OP_BOOL_PROOF, cond, 0, 0, TY_BOOL);
    let _snap = push_row(&t, OP_MUTABLE_SNAPSHOT, 0, 0, 0, 0);
    let _lc = push_row(&t, OP_LOOP_CONTEXT, 0, 0, 0, 0);
    let _ps = push_row(&t, OP_PATTERN_STATE, 0, 0, 0, 0);
    let _pb = push_row(&t, OP_PATTERN_BINDING, 0, 0, 0, 0);
    let _pl = push_row(&t, OP_PATTERN_SLOT, 0, 0, 0, 0);
    let _gb = push_row(&t, OP_GENERIC_BINDINGS, 0, 0, 0, 0);
    let _ga = push_row(&t, OP_GENERIC_ALIAS, 0, 0, 0, 0);
    let _tf = push_row(&t, OP_TAG_FACT, 0, 0, 0, 0);
    let _rf = push_row(&t, OP_RANGE_FACT, 0, 0, 0, 0);
    let _rs = push_row(&t, OP_RANGE_SCOPE, 0, 0, 0, 0);
    let _ts = push_row(&t, OP_TOMBSTONE, 0, 0, 0, 0);
    let br = push_row(&t, OP_BRANCH, bp, 0, 0, 0);
    let by = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let arg = push_row(&t, OP_ARG_LINK, a2, 0, 0, 0);
    let call = push_row(&t, OP_CALL, 0, arg, 0, TY_U32);
    let ey = push_row(&t, OP_EDGE, 0, 0, 0, 0);
    let bn = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let en = push_row(&t, OP_EDGE, 0, 0, 0, 0);
    let bj = push_row(&t, OP_BLOCK, 0, 0, 0, 0);
    let phi = push_row(&t, OP_PHI, 0, bj, 0, TY_U32);
    let _my = add_edge_move(&t, ey, phi, call);
    let _mn = add_edge_move(&t, en, phi, a2);
    let fma = push_row(&t, OP_F64_FMADD, f, f, f, TY_F64);
    let _use_fma = push_row(&t, OP_BLACK_BOX, fma, 0, 0, TY_F64);
    let res_alias = push_row(&t, OP_ALIAS, phi, 0, 0, TY_U32);
    t[br + 2] = by;
    t[br + 6] = bn;
    t[ey + 2] = bj;
    t[en + 2] = bj;
    let before_len = t.length;
    let new_res = normalize_tape(&t, res_alias);
    if t.length >= before_len { return 538; }
    if t[5] != 28 { return 538; } // OP_PARAM x3 at 7,14,21 -> first body row (OP_BRANCH) compacted to 28
    if t[new_res] != OP_PHI { return 538; }
    expect_ok_staged(&t, new_res, VERIFY_STAGE_NORMALIZED, 38)
}

// 39. normalize_tape preserves cyclic and dangling OP_ALIAS so verify_ir catches them
fn case_39() -> U32 {
    let t1: Array<U32> = [];
    new_tape(&t1);
    let a1 = push_row(&t1, OP_ALIAS, 14, 0, 0, TY_U32);
    let _a2 = push_row(&t1, OP_ALIAS, a1, 0, 0, TY_U32);
    let s1 = push_row(&t1, OP_U32_LOW, a1, 0, 0, TY_U32);
    let r1 = normalize_tape(&t1, s1);
    let rc1 = expect_fail_staged(&t1, r1, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_ALIAS_CYCLE, U32_MAX, 39);
    if rc1 != 0 { return rc1; }

    let t2: Array<U32> = [];
    new_tape(&t2);
    let p2 = push_row(&t2, OP_PARAM, 0, 0, 0, TY_U32);
    let bad = push_row(&t2, OP_ALIAS, 700, 0, 0, TY_U32);
    let r2 = normalize_tape(&t2, bad);
    let rc2 = expect_fail_staged(&t2, r2, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_OOB_OPERAND, t2.length, 39);
    if rc2 != 0 { return rc2; }
    let r3 = normalize_tape(&t2, p2);
    expect_fail_staged(&t2, r3, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_DANGLING_ALIAS, bad, 39)
}

// 40. normalize_tape_with_debug extracts OP_DEBUG into parallel side-table and leaves zero OP_DEBUG / OP_BINDING in tape
fn case_40() -> U32 {
    let t: Array<U32> = [];
    let dbg: Array<U32> = [];
    new_tape(&t);
    t[6] = 1073741824u32;
    let _hdr = push_row(&t, OP_DEBUG, 0, 0, 100, 0);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let scope = push_row(&t, OP_DEBUG, 1, 0, 100, 0);
    let _dead_bdg = push_row(&t, OP_BINDING, 0, 0, 0, TY_U32);
    let live_bdg = push_row(&t, OP_BINDING, 0, 0, 0, TY_U32);
    let a = push_row(&t, OP_ALIAS, p, 0, 0, TY_U32);
    let dbg_bind = push_row(&t, OP_DEBUG, 4, 10, 20, scope);
    t[dbg_bind + 4] = live_bdg;
    t[dbg_bind + 5] = a;
    let out = push_row(&t, OP_I32_ADD, a, p, 0, TY_U32);
    let new_res = normalize_tape_with_debug(&t, out, &dbg);
    // Only p (row 7) and out (row 14) survive in the compacted tape; zero OP_DEBUG / OP_BINDING remain.
    if t.length != 21 || t[7] != OP_PARAM || t[14] != OP_I32_ADD || new_res != 14 { return 540; }
    // Side-table: header [0, 100, 1, 1], 1 scope [0, 100, 0], 1 event record anchored at row 14 (out).
    if dbg.length != 14 || dbg[0] != 0 || dbg[1] != 100 || dbg[2] != 1 || dbg[3] != 1 { return 541; }
    let r0 = dbg_records_start(&dbg);
    if dbg[r0] != 14 || dbg[r0 + 1] != 4 || dbg[r0 + 4] != 1 || dbg[r0 + 5] != 7 || dbg[r0 + 6] != 1 { return 542; }
    let m: Array<U32> = [0, 0];
    let err: Array<U32> = [0, 0, 0];
    if !verify_debug_side_table(&dbg, &t, &m, false, &err) { return 543; }
    expect_ok_staged(&t, new_res, VERIFY_STAGE_NORMALIZED, 40)
}

// 45. VERIFY_STAGE_NORMALIZED and VERIFY_STAGE_NO_DEBUG reject any stray OP_DEBUG row in the tape
fn case_45() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    t[6] = 1073741824u32;
    let hdr = push_row(&t, OP_DEBUG, 0, 0, 100, 0);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let rc1 = expect_fail_staged(&t, p, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_BAD_DEBUG, hdr, 45);
    if rc1 != 0 { return rc1; }
    expect_fail_staged(&t, p, VERIFY_STAGE_NO_DEBUG, VERIFY_ERR_BAD_DEBUG, hdr, 45)
}

// 46. Second normalization shifts rows and remaps existing side-table, and verify_debug_side_table rejects corrupted side-tables
fn case_46() -> U32 {
    let t: Array<U32> = [];
    let dbg: Array<U32> = [];
    new_tape(&t);
    t[6] = 1073741824u32;
    let _hdr = push_row(&t, OP_DEBUG, 0, 0, 100, 0);
    let p = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32);
    let c = push_row(&t, OP_CONST, 1, 0, 0, TY_U32);
    let b = push_row(&t, OP_BINDING, 0, 0, 0, TY_U32);
    let _stmt = push_row(&t, OP_DEBUG, 2, 10, 20, 0);
    let add = push_row(&t, OP_I32_ADD, p, c, 0, TY_U32);
    let _ev = push_row(&t, OP_DEBUG, 4, 20, 30, 0);
    t[_ev + 4] = b;
    t[_ev + 5] = add;
    let res1 = normalize_tape_with_debug(&t, add, &dbg);
    if res1 != 21 || t.length != 28 { return 546; }
    // Rewrite row 14 (const) to OP_TOMBSTONE and point add's rhs to row 7 so pass 2 genuinely compacts row 21 -> 14.
    t[14] = OP_TOMBSTONE;
    t[21 + 2] = 7;
    let res2 = normalize_tape_with_debug(&t, res1, &dbg);
    if res2 != 14 || t.length != 21 { return 546; }
    let r0 = dbg_records_start(&dbg);
    // Statement anchor shifted 21 -> 14; trailing binding anchor shifted 28 -> 21 and value shifted 21 -> 14.
    if dbg[r0] != 14 || dbg[r0 + DBG_REC_STRIDE] != 21 || dbg[r0 + DBG_REC_STRIDE + 5] != 14 { return 546; }
    let m: Array<U32> = [0, 0];
    let err: Array<U32> = [0, 0, 0];
    if !verify_debug_side_table(&dbg, &t, &m, false, &err) { return 547; }
    // Corrupt anchor monotonicity: make second record anchor < first record anchor.
    let saved_a = dbg[r0 + DBG_REC_STRIDE];
    dbg[r0 + DBG_REC_STRIDE] = 7;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 548; }
    dbg[r0 + DBG_REC_STRIDE] = saved_a;
    // Corrupt anchor out-of-bounds.
    dbg[r0 + DBG_REC_STRIDE] = t.length + 7;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 549; }
    dbg[r0 + DBG_REC_STRIDE] = saved_a;
    // Corrupt kind to 1 (scope kind not allowed in records).
    dbg[r0 + 1] = 1;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 550; }
    dbg[r0 + 1] = 2;
    // Corrupt binding_id out of range.
    dbg[r0 + DBG_REC_STRIDE + 4] = 99;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 551; }
    dbg[r0 + DBG_REC_STRIDE + 4] = 1;
    // value == 0 is allowed as unavailable sentinel on binding kinds 3..6, but rejected on kind 12.
    dbg[r0 + DBG_REC_STRIDE + 5] = 0;
    if !verify_debug_side_table(&dbg, &t, &m, false, &err) { return 552; }
    dbg[r0 + DBG_REC_STRIDE + 1] = 12;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 553; }
    dbg[r0 + DBG_REC_STRIDE + 1] = 4;
    // Corrupt value >= anchor: rejected when allow_suppressed == false.
    dbg[r0 + DBG_REC_STRIDE] = 14;
    dbg[r0 + DBG_REC_STRIDE + 5] = 14;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 554; }
    dbg[r0 + DBG_REC_STRIDE] = saved_a;
    // Corrupt misaligned value.
    dbg[r0 + DBG_REC_STRIDE + 5] = 9;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 555; }
    dbg[r0 + DBG_REC_STRIDE + 5] = 14;
    // Corrupt scope_id > num_scopes.
    dbg[r0 + DBG_REC_STRIDE + 6] = 1;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 556; }
    dbg[r0 + DBG_REC_STRIDE + 6] = 0;
    // Corrupt num_scopes with overflowing U32 multiplier (0x55555555 * 3 wraps U32).
    dbg[3] = 0x55555555u32;
    if verify_debug_side_table(&dbg, &t, &m, false, &err) { return 557; }
    dbg[3] = 0;
    0
}

// 41. normalize_tape pins demanded OP_TOMBSTONE for verify_ir, while cascading undemanded tombstone chains
fn case_41() -> U32 {
    // 41a: demanded tombstone must remain pinned so verify_ir catches VERIFY_ERR_TOMBSTONE_REF
    let t1: Array<U32> = [];
    new_tape(&t1);
    let p1 = push_row(&t1, OP_PARAM, 0, 0, 0, TY_U32);
    let ts1 = push_row(&t1, OP_TOMBSTONE, 0, 0, 0, TY_U32);
    let add1 = push_row(&t1, OP_I32_ADD, p1, ts1, 0, TY_U32);
    let r1 = normalize_tape(&t1, add1);
    let rc1 = expect_fail_staged(&t1, r1, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_TOMBSTONE_REF, r1, 41);
    if rc1 != 0 { return rc1; }

    // 41b: undemanded pure chain referencing a tombstone is stripped cleanly and passes VERIFY_STAGE_NORMALIZED
    let t2: Array<U32> = [];
    new_tape(&t2);
    let p2 = push_row(&t2, OP_PARAM, 0, 0, 0, TY_U32);
    let ts2 = push_row(&t2, OP_TOMBSTONE, 0, 0, 0, TY_U32);
    let _dead_pair = push_row(&t2, OP_U32_PAIR, ts2, p2, 0, TY_U64);
    let _dead_low = push_row(&t2, OP_U32_LOW, _dead_pair, 0, 0, TY_U32);
    let r2 = normalize_tape(&t2, p2);
    if t2.length != 14 { return 541; }
    expect_ok_staged(&t2, r2, VERIFY_STAGE_NORMALIZED, 41)
}

// 42. Review regression checks: OP_DEFERRED_SLICE row+7 slot preservation, OP_BRANCH +5 clear,
//     and dangling OP_ALIAS -> stripped OP_BINDING never silently healing onto a compacted neighbor.
fn case_42() -> U32 {
    // 42a: OP_DEFERRED_SLICE (words != 0) converts legacy row+7 OP_TOMBSTONE to OP_PLANNER_BARRIER
    let t1: Array<U32> = [];
    new_tape(&t1);
    let p1 = push_row(&t1, OP_PARAM, 0, 0, 0, TY_U64);
    let _dead = push_row(&t1, OP_BINDING, 0, 0, 0, TY_U32);
    let ds = push_row(&t1, OP_DEFERRED_SLICE, p1, 1u32 << 18, 0, TY_U64);
    let _slot = push_row(&t1, OP_TOMBSTONE, 0, 0, 0, 0);
    let r1 = normalize_tape(&t1, ds);
    if r1 != 14 || t1.length != 28 || t1[21] != OP_PLANNER_BARRIER { return 542; }
    let rc1 = expect_ok_staged(&t1, r1, VERIFY_STAGE_NORMALIZED, 42);
    if rc1 != 0 { return rc1; }

    // 42b: OP_BRANCH +5 stale pre-hoist slot is cleared to 0
    let t2: Array<U32> = [];
    new_tape(&t2);
    let c2 = push_row(&t2, OP_PARAM, 0, 0, 0, TY_BOOL);
    let pre = push_row(&t2, OP_TOMBSTONE, 0, 0, 0, 0);
    let br = push_row(&t2, OP_BRANCH, c2, 28, 0, 35);
    t2[br + 5] = pre;
    let _b1 = push_row(&t2, OP_BLOCK, 0, 0, 0, 0);
    let _b2 = push_row(&t2, OP_BLOCK, 0, 0, 0, 0);
    let _ = normalize_tape(&t2, 0);
    if t2[14] != OP_BRANCH || t2[14 + 5] != 0 { return 542; }

    // 42c: malformed OP_ALIAS pointing to stripped OP_BINDING stays dangling (does not heal onto OP_PARAM)
    let t3: Array<U32> = [];
    new_tape(&t3);
    let bad_bdg = push_row(&t3, OP_BINDING, 0, 0, 0, TY_U32);
    let p3 = push_row(&t3, OP_PARAM, 0, 0, 0, TY_U32);
    let bad_a = push_row(&t3, OP_ALIAS, bad_bdg, 0, 0, TY_U32);
    let r3 = normalize_tape(&t3, p3);
    expect_fail_staged(&t3, r3, VERIFY_STAGE_NORMALIZED, VERIFY_ERR_DANGLING_ALIAS, U32_MAX, 42)
}

// 43. Collapsed immediate-encoded opcodes: valid bounds pass, out-of-range immediates & retired opcodes fail
fn case_43() -> U32 {
    // 43a: OP_BYTES_COUNT valid (needle=0 and needle=255) and invalid (needle=256)
    let t1: Array<U32> = [];
    new_tape(&t1);
    let own = push_row(&t1, OP_PARAM, 0, 0, 0, TY_U32);
    let bnd = push_row(&t1, OP_PARAM, 1, 0, 0, TY_U32);
    let bc0 = push_row(&t1, OP_BYTES_COUNT, own, bnd, 0, TY_U32);
    let rc1 = expect_ok(&t1, bc0, 43); if rc1 != 0 { return rc1; }
    let bc255 = push_row(&t1, OP_BYTES_COUNT, own, bnd, 255, TY_U32);
    let rc2 = expect_ok(&t1, bc255, 43); if rc2 != 0 { return rc2; }
    let bc256 = push_row(&t1, OP_BYTES_COUNT, own, bnd, 256, TY_U32);
    let rc3 = expect_fail(&t1, bc256, VERIFY_ERR_BAD_IMMEDIATE, bc256, 43); if rc3 != 0 { return rc3; }

    // 43b: OP_VEC_EXTRACT valid (lane=3 on U32x4=38) and invalid (lane=4)
    let t2: Array<U32> = [];
    new_tape(&t2);
    let s = push_row(&t2, OP_PARAM, 0, 0, 0, TY_U32);
    let v = push_row(&t2, OP_VEC_SPLAT, s, 0, 0, 38);
    let ex_ok = push_row(&t2, OP_VEC_EXTRACT, v, 3, 0, TY_U32);
    let rc4 = expect_ok(&t2, ex_ok, 43); if rc4 != 0 { return rc4; }
    let ex_bad = push_row(&t2, OP_VEC_EXTRACT, v, 4, 0, TY_U32);
    let rc5 = expect_fail(&t2, ex_bad, VERIFY_ERR_BAD_IMMEDIATE, ex_bad, 43); if rc5 != 0 { return rc5; }

    // 43c: OP_VEC_REPLACE valid (lane=3 on U32x4=38) and invalid (lane=4)
    let rp_ok = push_row(&t2, OP_VEC_REPLACE, v, s, 3, 38);
    let rc6 = expect_ok(&t2, rp_ok, 43); if rc6 != 0 { return rc6; }
    let rp_bad = push_row(&t2, OP_VEC_REPLACE, v, s, 4, 38);
    let rc7 = expect_fail(&t2, rp_bad, VERIFY_ERR_BAD_IMMEDIATE, rp_bad, 43); if rc7 != 0 { return rc7; }

    // 43d: OP_VEC_F16_EXTRACT valid (lane=7 on F16x8=41) and invalid (lane=8)
    let t3: Array<U32> = [];
    new_tape(&t3);
    let fv = push_row(&t3, OP_PARAM, 0, 0, 0, TY_F16X8);
    let fex_ok = push_row(&t3, OP_VEC_F16_EXTRACT, fv, 7, 0, TY_F32);
    let rc8 = expect_ok(&t3, fex_ok, 43); if rc8 != 0 { return rc8; }
    let fex_bad = push_row(&t3, OP_VEC_F16_EXTRACT, fv, 8, 0, TY_F32);
    let rc9 = expect_fail(&t3, fex_bad, VERIFY_ERR_BAD_IMMEDIATE, fex_bad, 43); if rc9 != 0 { return rc9; }

    // 43e: retired opcodes (256, 544, 560) are rejected as invalid value producers
    let t4: Array<U32> = [];
    new_tape(&t4);
    let p4 = push_row(&t4, OP_PARAM, 0, 0, 0, TY_U32);
    let old_bc = push_row(&t4, 256, p4, p4, 0, TY_U32);
    let rc10 = expect_fail(&t4, old_bc, VERIFY_ERR_DEAD_PRODUCER, U32_MAX, 43); if rc10 != 0 { return rc10; }
    let old_rep = push_row(&t4, 544, fv, p4, 0, TY_F16X8);
    expect_fail(&t4, old_rep, VERIFY_ERR_DEAD_PRODUCER, U32_MAX, 43)
}

// 44. tape_normalize must NOT remap immediate fields (b on extract, c on bytes.count/replace) as row indices
fn case_44() -> U32 {
    // 44a: OP_BYTES_COUNT with needle=14 (a valid row-aligned address!) after a stripped OP_BINDING
    let t1: Array<U32> = [];
    new_tape(&t1);
    let _dead1 = push_row(&t1, OP_BINDING, 0, 0, 0, TY_U32);
    let own = push_row(&t1, OP_PARAM, 0, 0, 0, TY_U32);
    let bnd = push_row(&t1, OP_PARAM, 1, 0, 0, TY_U32);
    let bc = push_row(&t1, OP_BYTES_COUNT, own, bnd, 14, TY_U32);
    let r1 = normalize_tape(&t1, bc);
    let rc1 = expect_ok_staged(&t1, r1, VERIFY_STAGE_NORMALIZED, 44); if rc1 != 0 { return rc1; }
    if t1[r1] != OP_BYTES_COUNT || t1[r1 + 3] != 14 { return 544; }

    // 44b: OP_VEC_REPLACE (lane=7) + OP_VEC_EXTRACT (lane=7) on U8x16=34 after a stripped OP_BINDING
    let t2: Array<U32> = [];
    new_tape(&t2);
    let _dead2 = push_row(&t2, OP_BINDING, 0, 0, 0, TY_U32);
    let b = push_row(&t2, OP_PARAM, 0, 0, 0, TY_U8);
    let v = push_row(&t2, OP_VEC_SPLAT, b, 0, 0, 34);
    let rp = push_row(&t2, OP_VEC_REPLACE, v, b, 7, 34);
    let ex = push_row(&t2, OP_VEC_EXTRACT, rp, 7, 0, TY_U8);
    let r2 = normalize_tape(&t2, ex);
    let rc2 = expect_ok_staged(&t2, r2, VERIFY_STAGE_NORMALIZED, 44); if rc2 != 0 { return rc2; }
    let rp_new = t2[r2 + 1];
    if t2[r2] != OP_VEC_EXTRACT || t2[r2 + 2] != 7 { return 545; }
    if t2[rp_new] != OP_VEC_REPLACE || t2[rp_new + 3] != 7 { return 546; }

    // 44c: OP_VEC_F16_EXTRACT (lane=7) after a stripped OP_BINDING
    let t3: Array<U32> = [];
    new_tape(&t3);
    let _dead3 = push_row(&t3, OP_BINDING, 0, 0, 0, TY_U32);
    let fv = push_row(&t3, OP_PARAM, 0, 0, 0, TY_F16X8);
    let fex = push_row(&t3, OP_VEC_F16_EXTRACT, fv, 7, 0, TY_F32);
    let r3 = normalize_tape(&t3, fex);
    let rc3 = expect_ok_staged(&t3, r3, VERIFY_STAGE_NORMALIZED, 44); if rc3 != 0 { return rc3; }
    if t3[r3] != OP_VEC_F16_EXTRACT || t3[r3 + 2] != 7 { return 547; }
    0
}

// 47. Unified OP_PHI invariants: reject retired OP_RETIRED_PHI (24), non-zero OP_EDGE[+6],
//     and OP_SELECT-target OP_PHI with non-zero move/owner fields.
fn case_47() -> U32 {
    // 47a: retired opcode 24 is rejected everywhere
    let t1: Array<U32> = [];
    new_tape(&t1);
    let p1 = push_row(&t1, OP_PARAM, 0, 0, 0, TY_U32);
    let old_phi = push_row(&t1, OP_RETIRED_PHI, 0, 0, 0, TY_U32);
    let rc1 = expect_fail(&t1, p1, VERIFY_ERR_SURVIVING_FRONTEND_OP, old_phi, 47);
    if rc1 != 0 { return rc1; }

    // 47b: non-zero OP_EDGE[+6] is rejected
    let t2: Array<U32> = [];
    new_tape(&t2);
    let x2 = push_row(&t2, OP_PARAM, 0, 0, 0, TY_U32);
    let e2 = push_row(&t2, OP_EDGE, x2, 21, 0, 28);
    let bj2 = push_row(&t2, OP_BLOCK, 0, 0, 0, 0);
    let _phi2 = push_row(&t2, OP_PHI, 0, bj2, 0, TY_U32);
    let rc2 = expect_fail(&t2, 0, VERIFY_ERR_BAD_EDGE_TARGET, e2, 47);
    if rc2 != 0 { return rc2; }

    // 47c: Orphaned OP_PHI with non-zero +1 and zero owner block is rejected
    let t3: Array<U32> = [];
    new_tape(&t3);
    let c3 = push_row(&t3, OP_PARAM, 0, 0, 0, TY_BOOL);
    let a3 = push_row(&t3, OP_PARAM, 1, 0, 0, TY_U32);
    let b3 = push_row(&t3, OP_PARAM, 2, 0, 0, TY_U32);
    let sel3 = push_row(&t3, OP_SELECT, a3, b3, c3, TY_U32);
    let phi3 = push_row(&t3, OP_PHI, sel3, 0, 0, TY_U32);
    let rc3 = expect_fail(&t3, phi3, VERIFY_ERR_BAD_PHI_OWNER, phi3, 47);
    if rc3 != 0 { return rc3; }

    // 47d: OP_EDGE_MOVE with mismatched back-link (+4 != owning edge) is rejected
    let t4: Array<U32> = [];
    new_tape(&t4);
    let x4 = push_row(&t4, OP_PARAM, 0, 0, 0, TY_U32);
    let e4 = push_row(&t4, OP_EDGE, 0, 21, 0, 0);
    let bj4 = push_row(&t4, OP_BLOCK, 0, 0, 0, 0);
    let phi4 = push_row(&t4, OP_PHI, 0, bj4, 0, TY_U32);
    let mv4 = add_edge_move(&t4, e4, phi4, x4);
    t4[mv4 + 4] = 0;
    let rc4 = expect_fail(&t4, phi4, VERIFY_ERR_BAD_MOVE_LIST, mv4, 47);
    if rc4 != 0 { return rc4; }

    // 47e: OP_EDGE_MOVE targeting an OP_PHI owned by a different block is rejected
    let t5: Array<U32> = [];
    new_tape(&t5);
    let x5 = push_row(&t5, OP_PARAM, 0, 0, 0, TY_U32);
    let e5 = push_row(&t5, OP_EDGE, 0, 21, 0, 0);
    let bj5 = push_row(&t5, OP_BLOCK, 0, 0, 0, 0);
    let other5 = push_row(&t5, OP_BLOCK, 0, 0, 0, 0);
    let phi5 = push_row(&t5, OP_PHI, 0, other5, 0, TY_U32);
    let _mv5 = add_edge_move(&t5, e5, phi5, x5);
    let rc5 = expect_fail(&t5, phi5, VERIFY_ERR_BAD_PHI_OWNER, phi5, 47);
    if rc5 != 0 { return rc5; }

    // 47f: OP_EDGE with stale doubly-linked tail (+5 != last_mv) or broken prev (+3 != prev_mv) is rejected
    let t6: Array<U32> = [];
    new_tape(&t6);
    let x6 = push_row(&t6, OP_PARAM, 0, 0, 0, TY_U32);
    let e6 = push_row(&t6, OP_EDGE, 0, 21, 0, 0);
    let bj6 = push_row(&t6, OP_BLOCK, 0, 0, 0, 0);
    let phi6 = push_row(&t6, OP_PHI, 0, bj6, 0, TY_U32);
    let mv6 = add_edge_move(&t6, e6, phi6, x6);
    t6[e6 + 5] = 0;
    let rc6 = expect_fail(&t6, phi6, VERIFY_ERR_BAD_MOVE_LIST, e6, 47);
    if rc6 != 0 { return rc6; }
    t6[e6 + 5] = mv6;
    t6[mv6 + 3] = mv6;
    expect_fail(&t6, phi6, VERIFY_ERR_BAD_MOVE_LIST, e6, 47)
}

fn case_48() -> U32 {
    // 48a: OP_VEC_SHUFFLE valid U32x4 mask survives normalize_tape + verify_ssa_tape
    let t: Array<U32> = [];
    new_tape(&t);
    let _dead = push_row(&t, OP_BINDING, 0, 0, 0, TY_U32);
    let va = push_row(&t, OP_PARAM, 0, 0, 0, TY_U32X4);
    let vb = push_row(&t, OP_PARAM, 1, 0, 0, TY_U32X4);
    let sh = push_row(&t, OP_VEC_SHUFFLE, va, vb, 0x00007520u32, TY_U32X4);
    let r = normalize_tape(&t, sh);
    let rc = expect_ok_staged(&t, r, VERIFY_STAGE_NORMALIZED, 48); if rc != 0 { return rc; }
    if t[r] != OP_VEC_SHUFFLE || t[r + 3] != 0x00007520u32 { return 551; }

    // 48b: OP_VEC_SHUFFLE rejects out-of-range lane index (>= 2*lanes) and non-zero high nibbles
    let t2: Array<U32> = [];
    new_tape(&t2);
    let va2 = push_row(&t2, OP_PARAM, 0, 0, 0, TY_U32X4);
    let vb2 = push_row(&t2, OP_PARAM, 1, 0, 0, TY_U32X4);
    let bad_lane = push_row(&t2, OP_VEC_SHUFFLE, va2, vb2, 0x00000008u32, TY_U32X4);
    let rc2 = expect_fail(&t2, bad_lane, VERIFY_ERR_BAD_IMMEDIATE, bad_lane, 48); if rc2 != 0 { return rc2; }
    t2[bad_lane + 3] = 0x00013210u32;
    let rc3 = expect_fail(&t2, bad_lane, VERIFY_ERR_BAD_IMMEDIATE, bad_lane, 48); if rc3 != 0 { return rc3; }

    // 48c: OP_VEC_SHUFFLE on U8x16 requires c == 0 (dynamic swizzle)
    let t3: Array<U32> = [];
    new_tape(&t3);
    let u8a = push_row(&t3, OP_PARAM, 0, 0, 0, TY_U8X16);
    let u8b = push_row(&t3, OP_PARAM, 1, 0, 0, TY_U8X16);
    let sw = push_row(&t3, OP_VEC_SHUFFLE, u8a, u8b, 0, TY_U8X16);
    let rc4 = expect_ok(&t3, sw, 48); if rc4 != 0 { return rc4; }
    t3[sw + 3] = 1;
    let rc5 = expect_fail(&t3, sw, VERIFY_ERR_BAD_IMMEDIATE, sw, 48); if rc5 != 0 { return rc5; }

    // 48d: OP_VEC_SELECT valid 3-arg OP_ARG_LINK list survives normalize_tape; 2-arg rejected
    let t4: Array<U32> = [];
    new_tape(&t4);
    let _dead4 = push_row(&t4, OP_BINDING, 0, 0, 0, TY_U32);
    let m = push_row(&t4, OP_PARAM, 0, 0, 0, TY_U32X4);
    let vt = push_row(&t4, OP_PARAM, 1, 0, 0, TY_U32X4);
    let vf = push_row(&t4, OP_PARAM, 2, 0, 0, TY_U32X4);
    let l2 = push_row(&t4, OP_ARG_LINK, vf, 0, 0, 0);
    let l1 = push_row(&t4, OP_ARG_LINK, vt, l2, 0, 0);
    let l0 = push_row(&t4, OP_ARG_LINK, m, l1, 0, 0);
    let sel = push_row(&t4, OP_VEC_SELECT, 0, l0, 0, TY_U32X4);
    let r4 = normalize_tape(&t4, sel);
    let rc6 = expect_ok_staged(&t4, r4, VERIFY_STAGE_NORMALIZED, 48); if rc6 != 0 { return rc6; }
    if t4[r4] != OP_VEC_SELECT { return 552; }

    let t5: Array<U32> = [];
    new_tape(&t5);
    let m5 = push_row(&t5, OP_PARAM, 0, 0, 0, TY_U32X4);
    let vt5 = push_row(&t5, OP_PARAM, 1, 0, 0, TY_U32X4);
    let b1 = push_row(&t5, OP_ARG_LINK, vt5, 0, 0, 0);
    let b0 = push_row(&t5, OP_ARG_LINK, m5, b1, 0, 0);
    let bad_sel = push_row(&t5, OP_VEC_SELECT, 0, b0, 0, TY_U32X4);
    let rc7 = expect_fail(&t5, bad_sel, VERIFY_ERR_BAD_ARG_LIST, bad_sel, 48); if rc7 != 0 { return rc7; }
    0
}

// 49. #P7: unit OP_EDGE_MOVE targeting non-TY_UNIT OP_PHI is rejected with VERIFY_ERR_BAD_EDGE_TYPE
fn case_49() -> U32 {
    let t1: Array<U32> = [];
    new_tape(&t1);
    let e1 = push_row(&t1, OP_EDGE, 0, 14, 0, 0);
    let blk1 = push_row(&t1, OP_BLOCK, 0, 0, 0, 0);
    let phi1 = push_row(&t1, OP_PHI, 0, blk1, 0, TY_U32);
    let _mv1 = add_edge_move(&t1, e1, phi1, 1);
    let rc1 = expect_fail(&t1, phi1, VERIFY_ERR_BAD_EDGE_TYPE, e1, 49);
    if rc1 != 0 { return rc1; }

    let t2: Array<U32> = [];
    new_tape(&t2);
    let e2 = push_row(&t2, OP_EDGE, 0, 14, 0, 0);
    let blk2 = push_row(&t2, OP_BLOCK, 0, 0, 0, 0);
    let phi2 = push_row(&t2, OP_PHI, 0, blk2, 0, TY_UNIT);
    let _mv2 = add_edge_move(&t2, e2, phi2, 1);
    expect_ok(&t2, phi2, 49)
}

// 50. #P8: OP_EDGE with U32_BIT30 probe flag validates masked move tail (accepts valid, rejects stale/corrupt)
fn case_50() -> U32 {
    let t1: Array<U32> = [];
    new_tape(&t1);
    let x = push_row(&t1, OP_PARAM, 0, 0, 0, TY_U32);
    let e = push_row(&t1, OP_EDGE, 0, 21, 0, 0);
    let bj = push_row(&t1, OP_BLOCK, 0, 0, 0, 0);
    let phi = push_row(&t1, OP_PHI, 0, bj, 0, TY_U32);
    let mv = add_edge_move(&t1, e, phi, x);
    t1[e + 5] = mv | U32_BIT30;
    let rc1 = expect_ok(&t1, phi, 50);
    if rc1 != 0 { return rc1; }
    t1[e + 5] = U32_BIT30;
    let rc2 = expect_fail(&t1, phi, VERIFY_ERR_BAD_MOVE_LIST, e, 50);
    if rc2 != 0 { return rc2; }
    t1[e + 5] = (mv + 1) | U32_BIT30;
    let rc3 = expect_fail(&t1, phi, VERIFY_ERR_BAD_MOVE_LIST, e, 50);
    if rc3 != 0 { return rc3; }
    t1[e + 5] = x | U32_BIT30;
    expect_fail(&t1, phi, VERIFY_ERR_BAD_MOVE_LIST, e, 50)
}

// 51. OP_MEM_LOAD TBAA tag validation (6 << MEM_TBAA_SHIFT passes, 7 << MEM_TBAA_SHIFT fails with VERIFY_ERR_BAD_TYPE)
fn case_51() -> U32 {
    let t1: Array<U32> = [];
    new_tape(&t1);
    let addr1 = push_row(&t1, OP_PARAM, 0, 0, 0, TY_U64);
    let ml_ok = push_row(&t1, OP_MEM_LOAD, addr1, 4u32 | (6u32 << MEM_TBAA_SHIFT), 0, TY_U32);
    let rc1 = expect_ok(&t1, ml_ok, 51);
    if rc1 != 0 { return rc1; }

    let t2: Array<U32> = [];
    new_tape(&t2);
    let addr2 = push_row(&t2, OP_PARAM, 0, 0, 0, TY_U64);
    let ml_bad = push_row(&t2, OP_MEM_LOAD, addr2, 4u32 | (7u32 << MEM_TBAA_SHIFT), 0, TY_U32);
    expect_fail(&t2, ml_bad, VERIFY_ERR_BAD_TYPE, ml_bad, 51)
}

// 52. Post-liveness OP_VEC_SHUFFLE: valid 8-lane U16x8 mask 0xFFFF_FFFF passes,
//     while missing `imms` entry fails with VERIFY_ERR_BAD_IMMEDIATE
fn case_52() -> U32 {
    let t: Array<U32> = [];
    new_tape(&t);
    let va = push_row(&t, OP_PARAM, 0, 0, 0, TY_U16X8);
    let vb = push_row(&t, OP_PARAM, 1, 0, 0, TY_U16X8);
    let sh = push_row(&t, OP_VEC_SHUFFLE, va, vb, 0, TY_U16X8);
    let end = t.length;
    t[va + 3] = 1; t[va + 4] = sh;
    t[vb + 3] = 1; t[vb + 4] = sh;
    t[sh + 3] = 1; t[sh + 4] = end;
    let st = VERIFY_STAGE_LIVENESS | VERIFY_STAGE_EXACT_LIVENESS;
    let imms_ok: Array<U32> = [sh, U32_MAX];
    let rc1 = expect_ok_staged_imms(&t, sh, st, &imms_ok, 52);
    if rc1 != 0 { return rc1; }
    let imms_empty: Array<U32> = [];
    expect_fail_staged_imms(&t, sh, st, &imms_empty, VERIFY_ERR_BAD_IMMEDIATE, sh, 52)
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
    rc = case_20(); if rc != 0 { return rc; }
    rc = case_21(); if rc != 0 { return rc; }
    rc = case_22(); if rc != 0 { return rc; }
    rc = case_23(); if rc != 0 { return rc; }
    rc = case_24(); if rc != 0 { return rc; }
    rc = case_25(); if rc != 0 { return rc; }
    rc = case_26(); if rc != 0 { return rc; }
    rc = case_27(); if rc != 0 { return rc; }
    rc = case_28(); if rc != 0 { return rc; }
    rc = case_29(); if rc != 0 { return rc; }
    rc = case_30(); if rc != 0 { return rc; }
    rc = case_31(); if rc != 0 { return rc; }
    rc = case_32(); if rc != 0 { return rc; }
    rc = case_33(); if rc != 0 { return rc; }
    rc = case_34(); if rc != 0 { return rc; }
    rc = case_35(); if rc != 0 { return rc; }
    rc = case_36(); if rc != 0 { return rc; }
    rc = case_37(); if rc != 0 { return rc; }
    rc = case_38(); if rc != 0 { return rc; }
    rc = case_39(); if rc != 0 { return rc; }
    rc = case_40(); if rc != 0 { return rc; }
    rc = case_41(); if rc != 0 { return rc; }
    rc = case_42(); if rc != 0 { return rc; }
    rc = case_43(); if rc != 0 { return rc; }
    rc = case_44(); if rc != 0 { return rc; }
    rc = case_45(); if rc != 0 { return rc; }
    rc = case_46(); if rc != 0 { return rc; }
    rc = case_47(); if rc != 0 { return rc; }
    rc = case_48(); if rc != 0 { return rc; }
    rc = case_49(); if rc != 0 { return rc; }
    rc = case_50(); if rc != 0 { return rc; }
    rc = case_51(); if rc != 0 { return rc; }
    rc = case_52(); if rc != 0 { return rc; }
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
        f"--target={arch}",
        f"--os={os_name}",
        str(SELF_HOST_DIR / "00_schema" / "ir_opcodes.dew"),
        str(SELF_HOST_DIR / "00_schema" / "instruction_tape.dew"),
        str(SELF_HOST_DIR / "00_schema" / "tape_normalize.dew"),
        str(SELF_HOST_DIR / "00_schema" / "verify_ir.dew"),
        str(harness_src),
    ])
    if res.returncode != 0:
        raise AssertionError(
            f"synthetic verify_ir harness failed to compile (rc={res.returncode}):\n"
            f"{res.stderr.decode('utf-8', 'replace')}"
        )
    obj.write_bytes(res.stdout)
    from native_link import dewlink_command
    link_res = run_cmd(dewlink_command(plat, obj, exe, "--compiler", compiler))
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
    print("  [ok] 52/52 synthetic verify_ssa_tape & normalize_tape invariant unit tests passed", flush=True)


def check_e2e_pr95_fault_injection(compiler: Path, work: Path):
    """Revert the `op != OP_CONST` fix in a temp copy of control.dew and verify --verify-ir catches it."""
    orig_control = (SELF_HOST_DIR / "10_frontend" / "control.dew").read_text(encoding="utf-8")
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

    comp = run_cmd([str(compiler), f"--target={arch}", f"--os={os_name}", *[str(s) for s in sources]])
    if comp.returncode != 0:
        raise AssertionError(f"failed to compile faulty compiler: {comp.stderr.decode('utf-8', 'replace')}")
    faulty_obj.write_bytes(comp.stdout)

    from native_link import dewlink_command
    link = run_cmd(dewlink_command(plat, faulty_obj, faulty_bin, "--compiler-host", "--compiler", compiler))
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

    caught = run_cmd([str(faulty_bin), "--verify-ir", f"--target={arch}", f"--os={os_name}", str(repro)])
    stderr_txt = caught.stderr.decode("utf-8", "replace")
    if caught.returncode != 3 or caught.stdout:
        raise AssertionError(
            f"PR #95 fault injection: expected exit 3 and 0 stdout bytes, got rc={caught.returncode}, "
            f"out={len(caught.stdout)} B, stderr:\n{stderr_txt}"
        )
    for expected in ("dewdrop: IR verification failed in `trigger`", "pass finish", "tombstoned/retired producer row"):
        if expected not in stderr_txt:
            raise AssertionError(f"PR #95 fault injection stderr missing {expected!r}:\n{stderr_txt}")

    # With --verify-after-each-pass, the fault must be pinpointed immediately at `simplify-control`.
    caught_each = run_cmd([str(faulty_bin), "--verify-after-each-pass", f"--target={arch}", f"--os={os_name}", str(repro)])
    stderr_each = caught_each.stderr.decode("utf-8", "replace")
    if caught_each.returncode != 3 or caught_each.stdout:
        raise AssertionError(
            f"PR #95 --verify-after-each-pass fault injection: expected exit 3 and 0 stdout bytes, "
            f"got rc={caught_each.returncode}, out={len(caught_each.stdout)} B, stderr:\n{stderr_each}"
        )
    for expected in ("dewdrop: IR verification failed in `trigger`", "pass simplify-control", "tombstoned/retired producer row"):
        if expected not in stderr_each:
            raise AssertionError(f"PR #95 --verify-after-each-pass stderr missing {expected!r}:\n{stderr_each}")

    # Confirm the clean compiler passes the exact same reproducer with both flags.
    clean = run_cmd([str(compiler), "--verify-ir", f"--target={arch}", f"--os={os_name}", str(repro)])
    if clean.returncode != 0 or clean.stderr:
        raise AssertionError(f"clean compiler rejected PR #95 reproducer (--verify-ir): rc={clean.returncode}\n{clean.stderr!r}")
    clean_each = run_cmd([str(compiler), "--verify-after-each-pass", f"--target={arch}", f"--os={os_name}", str(repro)])
    if clean_each.returncode != 0 or clean_each.stderr:
        raise AssertionError(f"clean compiler rejected PR #95 reproducer (--verify-after-each-pass): rc={clean_each.returncode}\n{clean_each.stderr!r}")

    print("  [ok] end-to-end PR #95 fault injection (caught at finish with --verify-ir & simplify-control with --verify-after-each-pass)", flush=True)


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
        "fn invoke_cb(a: &Array<U32>, cb: fn(U32) -> U32, x: U32) -> U32 {\n"
        "    let _ = a;\n"
        "    cb(x)\n"
        "}\n"
        "fn sum_across_indirect(a: &Array<U32>, cb: fn(U32) -> U32, n: U32) -> U32 {\n"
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


def _require_llvm_objdump() -> str:
    env_bin = os.environ.get("LLVM_OBJDUMP") or os.environ.get("OBJDUMP")
    if env_bin:
        resolved = shutil.which(env_bin) or (env_bin if Path(env_bin).is_file() else None)
        if resolved:
            return resolved
        raise AssertionError(f"LLVM_OBJDUMP/OBJDUMP={env_bin!r} not found")
    found = shutil.which("llvm-objdump")
    if not found:
        raise AssertionError("llvm-objdump not found on PATH (set LLVM_OBJDUMP/OBJDUMP or install llvm)")
    return found


def _disasm_symbol(objdump: str, obj: Path, symbol: str) -> str:
    res = run_cmd([objdump, "-d", "--no-show-raw-insn", f"--disassemble-symbols={symbol}", str(obj)], timeout=30)
    if res.returncode != 0:
        raise AssertionError(
            f"{objdump} failed on {obj} ({symbol}): rc={res.returncode}\n"
            f"{res.stderr.decode('utf-8', 'replace')}"
        )
    text = res.stdout.decode("utf-8", "replace")
    if f"<{symbol}>:" not in text:
        raise AssertionError(f"missing symbol {symbol} in {obj}")
    return text


def _extract_innermost_backedge_loop(asm: str, backedge_re: str) -> str:
    """Slice from the target address of the innermost backward loop branch up to that branch."""
    addr_lines: list[tuple[int, str]] = []
    for line in asm.splitlines():
        m = re.match(r"^\s*([0-9a-fA-F]+):\s", line)
        if m:
            addr_lines.append((int(m.group(1), 16), line))
    pat = re.compile(backedge_re)
    best: tuple[int, int, int] | None = None
    for i, (addr, line) in enumerate(addr_lines):
        m = pat.search(line)
        if m:
            tgt = int(m.group(1), 16)
            if tgt <= addr:
                start_idx = next((j for j, (a, _) in enumerate(addr_lines) if a >= tgt), -1)
                if 0 <= start_idx <= i:
                    span = i - start_idx
                    if best is None or span < best[0]:
                        best = (span, start_idx, i)
    if best is None:
        raise AssertionError(f"loop backedge ({backedge_re}) not found in disassembly:\n{asm}")
    _, start_idx, backedge_idx = best
    return "\n".join(line for _, line in addr_lines[start_idx : backedge_idx + 1])


def _read_wasm_uleb(buf: bytes, p: int) -> tuple[int, int]:
    val = 0
    shift = 0
    n = len(buf)
    while True:
        if p >= n:
            raise AssertionError("truncated ULEB128 in Wasm module")
        b = buf[p]
        p += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, p
        shift += 7
        if shift > 63:
            raise AssertionError("overlong ULEB128 in Wasm module")


def _read_wasm_sleb(buf: bytes, p: int) -> tuple[int, int]:
    val = 0
    shift = 0
    n = len(buf)
    while True:
        if p >= n:
            raise AssertionError("truncated SLEB128 in Wasm module")
        b = buf[p]
        p += 1
        val |= (b & 0x7F) << shift
        shift += 7
        if not (b & 0x80):
            if b & 0x40:
                val -= 1 << shift
            return val, p
        if shift > 63:
            raise AssertionError("overlong SLEB128 in Wasm module")


def _parse_wasm_module(
    wasm: bytes,
) -> tuple[list[tuple[int, int]], list[tuple[int, int]], list[tuple[int, int]], list[bytes]]:
    """Parse Type, Import, Function, and Code sections of a Wasm v1 binary."""
    if not wasm.startswith(b"\x00asm\x01\x00\x00\x00"):
        raise AssertionError("output is not a valid Wasm v1 module")
    pos = 8
    types: list[tuple[int, int]] = []
    imp_func_types: list[tuple[int, int]] = []
    def_func_types: list[tuple[int, int]] = []
    bodies: list[bytes] = []
    while pos < len(wasm):
        sid = wasm[pos]
        pos += 1
        slen, pos = _read_wasm_uleb(wasm, pos)
        if pos + slen > len(wasm):
            raise AssertionError(f"truncated Wasm section {sid}")
        sec = wasm[pos : pos + slen]
        pos += slen
        p = 0
        if sid == 1:  # Type section
            cnt, p = _read_wasm_uleb(sec, p)
            for _ in range(cnt):
                if p >= len(sec) or sec[p] != 0x60:
                    raise AssertionError("invalid Wasm functype tag")
                p += 1
                np, p = _read_wasm_uleb(sec, p)
                p += np
                nr, p = _read_wasm_uleb(sec, p)
                p += nr
                types.append((np, nr))
        elif sid == 2:  # Import section
            cnt, p = _read_wasm_uleb(sec, p)
            for _ in range(cnt):
                ml, p = _read_wasm_uleb(sec, p)
                p += ml
                nl, p = _read_wasm_uleb(sec, p)
                p += nl
                kind = sec[p]
                p += 1
                if kind == 0x00:  # func
                    ti, p = _read_wasm_uleb(sec, p)
                    imp_func_types.append(types[ti])
                elif kind == 0x01:  # table
                    p += 1  # elemtype
                    fl = sec[p]
                    p += 1
                    _, p = _read_wasm_uleb(sec, p)
                    if fl & 1:
                        _, p = _read_wasm_uleb(sec, p)
                elif kind == 0x02:  # memory
                    fl = sec[p]
                    p += 1
                    _, p = _read_wasm_uleb(sec, p)
                    if fl & 1:
                        _, p = _read_wasm_uleb(sec, p)
                elif kind == 0x03:  # global
                    p += 2
                else:
                    raise AssertionError(f"unknown Wasm import kind {kind:#x}")
        elif sid == 3:  # Function section
            cnt, p = _read_wasm_uleb(sec, p)
            for _ in range(cnt):
                ti, p = _read_wasm_uleb(sec, p)
                def_func_types.append(types[ti])
        elif sid == 10:  # Code section
            cnt, p = _read_wasm_uleb(sec, p)
            for _ in range(cnt):
                sz, p = _read_wasm_uleb(sec, p)
                if p + sz > len(sec):
                    raise AssertionError("truncated Wasm function body")
                bodies.append(sec[p : p + sz])
                p += sz
    if not bodies:
        raise AssertionError("Wasm module missing code section")
    if len(def_func_types) != len(bodies):
        raise AssertionError(
            f"Wasm function/code count mismatch: {len(def_func_types)} != {len(bodies)}"
        )
    return types, imp_func_types, def_func_types, bodies


def _scan_wasm_body_ops(body: bytes) -> list[tuple[int, int, int]]:
    """Decode a Wasm function body into (offset, opcode, imm) tuples (fail-closed)."""
    p = 0
    local_groups, p = _read_wasm_uleb(body, p)
    for _ in range(local_groups):
        _, p = _read_wasm_uleb(body, p)
        p += 1  # valtype

    ops: list[tuple[int, int, int]] = []
    n = len(body)
    while p < n:
        off = p
        op = body[p]
        p += 1
        imm = 0
        if op in (0x02, 0x03, 0x04):  # block, loop, if (s33 blocktype)
            imm, p = _read_wasm_sleb(body, p)
        elif op in (
            0x0C, 0x0D, 0x10, 0x12,
            0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26,
            0x3F, 0x40, 0xD0, 0xD2,
        ):
            imm, p = _read_wasm_uleb(body, p)
        elif op == 0x0E:  # br_table
            cnt, p = _read_wasm_uleb(body, p)
            for _ in range(cnt + 1):
                _, p = _read_wasm_uleb(body, p)
        elif op in (0x11, 0x13):  # call_indirect, return_call_indirect
            imm, p = _read_wasm_uleb(body, p)
            _, p = _read_wasm_uleb(body, p)
        elif op == 0x1C:  # select t*
            cnt, p = _read_wasm_uleb(body, p)
            p += cnt
        elif 0x28 <= op <= 0x3E:  # memory load/store (flags/align + optional memidx + offset)
            flags, p = _read_wasm_uleb(body, p)
            if flags & 0x40:
                _, p = _read_wasm_uleb(body, p)
            imm, p = _read_wasm_uleb(body, p)
        elif op in (0x41, 0x42):  # i32.const, i64.const
            imm, p = _read_wasm_sleb(body, p)
        elif op == 0x43:  # f32.const
            p += 4
        elif op == 0x44:  # f64.const
            p += 8
        elif op in (0x00, 0x01, 0x05, 0x0B, 0x0F, 0x1A, 0x1B, 0xD1) or (0x45 <= op <= 0xC4):
            pass
        elif op == 0xFC:  # misc prefix
            sub, p = _read_wasm_uleb(body, p)
            imm = sub
            if sub in (8, 10, 12, 14):  # memory.init, memory.copy, table.init, table.copy
                _, p = _read_wasm_uleb(body, p)
                _, p = _read_wasm_uleb(body, p)
            elif sub in (9, 11, 13, 15, 16, 17):  # data.drop, memory.fill, elem.drop, table.grow/size/fill
                _, p = _read_wasm_uleb(body, p)
            elif not (0 <= sub <= 7):
                raise AssertionError(f"unknown Wasm 0xFC subop {sub} at body+{off}")
        elif op == 0xFD:  # simd prefix
            sub, p = _read_wasm_uleb(body, p)
            imm = sub
            if sub <= 11 or sub in (92, 93):  # v128 load/store
                flags, p = _read_wasm_uleb(body, p)
                if flags & 0x40:
                    _, p = _read_wasm_uleb(body, p)
                _, p = _read_wasm_uleb(body, p)
            elif sub in (12, 13):  # v128.const, i8x16.shuffle
                p += 16
            elif 21 <= sub <= 34:  # extract/replace lane
                p += 1
            elif 84 <= sub <= 91:  # v128.load/store lane
                flags, p = _read_wasm_uleb(body, p)
                if flags & 0x40:
                    _, p = _read_wasm_uleb(body, p)
                _, p = _read_wasm_uleb(body, p)
                p += 1
            elif sub > 255:
                raise AssertionError(f"unknown Wasm 0xFD subop {sub} at body+{off}")
        elif op == 0xFE:  # atomic prefix
            sub, p = _read_wasm_uleb(body, p)
            imm = sub
            if sub == 0x03:  # atomic.fence
                p += 1
            else:
                flags, p = _read_wasm_uleb(body, p)
                if flags & 0x40:
                    _, p = _read_wasm_uleb(body, p)
                _, p = _read_wasm_uleb(body, p)
        else:
            raise AssertionError(f"unknown Wasm opcode {op:#x} at body+{off}")
        if p > n:
            raise AssertionError(f"truncated immediate for Wasm opcode {op:#x} at body+{off}")
        ops.append((off, op, imm))
    if not ops or ops[-1][1] != 0x0B:
        raise AssertionError("Wasm function body missing trailing `end` (0x0B)")
    return ops


_WASM_UNARY_OPS = frozenset(
    [0x45, 0x50]
    + list(range(0x67, 0x6A))
    + list(range(0x79, 0x7C))
    + list(range(0x8B, 0x92))
    + list(range(0x99, 0xA0))
    + list(range(0xA7, 0xC5))
)
_WASM_BINARY_OPS = frozenset(
    list(range(0x46, 0x50))
    + list(range(0x51, 0x67))
    + list(range(0x6A, 0x79))
    + list(range(0x7C, 0x8B))
    + list(range(0x92, 0x99))
    + list(range(0xA0, 0xA7))
)


_WASM_SIMD_UNARY = frozenset(
    list(range(0, 11))
    + list(range(15, 21))
    + [21, 22, 24, 25, 27, 29, 31, 33]
    + [77, 83, 92, 93, 94, 95]
    + list(range(96, 101))
    + list(range(103, 107))
    + [116, 117, 122, 124, 125, 126, 127, 128, 129, 131, 132]
    + list(range(135, 139))
    + [148, 160, 161, 163, 164]
    + list(range(167, 171))
    + [192, 193, 195, 196]
    + list(range(199, 203))
    + [224, 225, 227, 236, 237, 239]
    + list(range(248, 256))
)


def _verify_wasm_stack_balance(wasm: bytes, label: str) -> None:
    """Validate operand stack height and block/if/else/end balance for every defined Wasm function."""
    types, imp_ft, def_ft, bodies = _parse_wasm_module(wasm)
    all_ft = imp_ft + def_ft
    for fn_i, body in enumerate(bodies):
        ops = _scan_wasm_body_ops(body)
        _, fn_nr = def_ft[fn_i]
        frames: list[list[object]] = [["func", 0, fn_nr, 0, False]]
        h = 0
        poly = False
        for off, op, imm in ops:
            if not frames:
                raise AssertionError(f"{label} fn#{fn_i}@{off}: instructions after function end")
            base = int(frames[-1][3])

            def pop(k: int) -> None:
                nonlocal h
                if not poly:
                    if h - k < base:
                        raise AssertionError(
                            f"{label} fn#{fn_i}@{off} op={op:#x}: stack underflow (h={h}, pop={k}, base={base})"
                        )
                    h -= k

            def push(k: int) -> None:
                nonlocal h
                if not poly:
                    h += k

            if op in (0x02, 0x03, 0x04):
                if op == 0x04:
                    pop(1)
                if imm == -64:
                    pa, ra = 0, 0
                elif imm < 0:
                    pa, ra = 0, 1
                else:
                    pa, ra = types[imm]
                pop(pa)
                kind = "block" if op == 0x02 else "loop" if op == 0x03 else "if"
                frames.append([kind, pa, ra, h, poly])
                if not poly:
                    h += pa
            elif op == 0x05:  # else
                if frames[-1][0] != "if":
                    raise AssertionError(f"{label} fn#{fn_i}@{off}: `else` without matching `if`")
                pa, ra, b = int(frames[-1][1]), int(frames[-1][2]), int(frames[-1][3])
                if not poly and h != b + ra:
                    raise AssertionError(
                        f"{label} fn#{fn_i}@{off}: if-then height {h - b} != expected {ra}"
                    )
                frames[-1][0] = "else"
                h = b + pa
                poly = bool(frames[-1][4])
            elif op == 0x0B:  # end
                kind, pa_o, ra_o, b_o, opoly_o = frames.pop()
                pa, ra, b = int(pa_o), int(ra_o), int(b_o)
                if not poly and h != b + ra:
                    raise AssertionError(
                        f"{label} fn#{fn_i}@{off}: {kind}-end height {h - b} != expected {ra}"
                    )
                if kind == "if" and pa != ra:
                    raise AssertionError(
                        f"{label} fn#{fn_i}@{off}: `if` without `else` has arity {pa} -> {ra}"
                    )
                h = b + ra
                poly = bool(opoly_o)
            elif op == 0x00:  # unreachable
                poly = True
            elif op == 0x0C:  # br
                tgt = frames[-1 - imm]
                pop(int(tgt[1]) if tgt[0] == "loop" else int(tgt[2]))
                poly = True
            elif op == 0x0D:  # br_if
                pop(1)
                tgt = frames[-1 - imm]
                ar = int(tgt[1]) if tgt[0] == "loop" else int(tgt[2])
                pop(ar)
                push(ar)
            elif op == 0x0E:  # br_table
                pop(1)
                poly = True
            elif op == 0x0F:  # return
                pop(fn_nr)
                poly = True
            elif op == 0x10:  # call
                pa, ra = all_ft[imm]
                pop(pa)
                push(ra)
            elif op == 0x11:  # call_indirect
                pop(1)
                pa, ra = types[imm]
                pop(pa)
                push(ra)
            elif op == 0x12:  # return_call
                pa, _ = all_ft[imm]
                pop(pa)
                poly = True
            elif op == 0x13:  # return_call_indirect
                pop(1)
                pa, _ = types[imm]
                pop(pa)
                poly = True
            elif op == 0x01:
                pass
            elif op == 0x1A:
                pop(1)
            elif op in (0x1B, 0x1C):
                pop(3)
                push(1)
            elif op in (0x20, 0x23, 0x3F, 0x41, 0x42, 0x43, 0x44, 0xD0, 0xD2):
                push(1)
            elif op in (0x21, 0x24):
                pop(1)
            elif op in (0x22, 0x40, 0x25, 0xD1):
                pop(1)
                push(1)
            elif op == 0x26:
                pop(2)
            elif 0x28 <= op <= 0x35:
                pop(1)
                push(1)
            elif 0x36 <= op <= 0x3E:
                pop(2)
            elif op in _WASM_UNARY_OPS:
                pop(1)
                push(1)
            elif op in _WASM_BINARY_OPS:
                pop(2)
                push(1)
            elif op == 0xFC:
                if 0 <= imm <= 7:
                    pop(1)
                    push(1)
                elif imm in (8, 10, 11, 12, 14, 17):
                    pop(3)
                elif imm in (9, 13):
                    pass
                elif imm == 15:
                    pop(2)
                    push(1)
                elif imm == 16:
                    push(1)
            elif op == 0xFD:
                if imm == 12:
                    push(1)
                elif imm == 11 or (88 <= imm <= 91):
                    pop(2)
                elif imm == 82:
                    pop(3)
                    push(1)
                elif imm in _WASM_SIMD_UNARY:
                    pop(1)
                    push(1)
                else:
                    pop(2)
                    push(1)
            else:
                raise AssertionError(
                    f"{label} fn#{fn_i}@{off}: unsupported opcode {op:#x} in operand stack-height check"
                )
        if frames:
            raise AssertionError(f"{label} fn#{fn_i}: unclosed control frames {frames}")


def _extract_innermost_loop_ops(
    ops: list[tuple[int, int, int]],
) -> tuple[int, int, list[tuple[int, int, int]]]:
    """Return (max_loop_depth, loop_op_index, inner_body_ops) for the deepest `loop` in `ops`."""
    stack: list[int] = []
    loop_depth = 0
    loops: list[tuple[int, int]] = []
    for idx, (_, op, imm) in enumerate(ops):
        if op in (0x02, 0x03, 0x04):
            stack.append(op)
            if op == 0x03:
                loop_depth += 1
                if imm == -64:
                    loops.append((loop_depth, idx))
        elif op == 0x0B and stack:
            if stack.pop() == 0x03:
                loop_depth -= 1
    if not loops:
        return 0, -1, []
    max_ld = max(ld for ld, _ in loops)
    lp_idx = [idx for ld, idx in loops if ld == max_ld][-1]
    depth = 1
    inner: list[tuple[int, int, int]] = []
    for i in range(lp_idx + 1, len(ops)):
        op_i = ops[i][1]
        if op_i in (0x02, 0x03, 0x04):
            depth += 1
        elif op_i == 0x0B:
            depth -= 1
            if depth == 0:
                break
        inner.append(ops[i])
    return max_ld, lp_idx, inner


def _find_first_if_prev_op(
    inner_ops: list[tuple[int, int, int]],
    blocktype: int,
) -> tuple[int, int]:
    """Return (idx, prev_opcode) for the first `if <blocktype>` inside `inner_ops`, or (-1, -1)."""
    for i, (_, op_i, imm_i) in enumerate(inner_ops):
        if op_i == 0x04 and imm_i == blocktype:
            return i, (inner_ops[i - 1][1] if i > 0 else -1)
    return -1, -1


def _check_wasm_loop_bounds_counts(
    wasm: bytes,
    label: str,
    expect_indirect: int,
    expect_elided: int,
    expect_pos_def_call: bool = False,
    expect_nested_refresh: bool = False,
) -> None:
    """Assert stack balance, indirect-call loop i32.lt_u preservation, and positive elision."""
    _verify_wasm_stack_balance(wasm, label)
    _, imp_ft, _, bodies = _parse_wasm_module(wasm)
    n_imp = len(imp_ft)
    indirect_checked = 0
    positive_elided = 0
    nested_refreshed = 0
    for fn_i, body in enumerate(bodies):
        ops = _scan_wasm_body_ops(body)
        max_ld, lp_idx, inner_ops = _extract_innermost_loop_ops(ops)
        if lp_idx < 0:
            continue
        has_call_indirect = any(op in (0x11, 0x13) for _, op, _ in ops)
        if_idx, prev_op = _find_first_if_prev_op(inner_ops, -1)
        if if_idx < 1:
            raise AssertionError(f"{label} defined fn #{fn_i}: missing `if i32` inside innermost loop")
        if has_call_indirect:
            indirect_checked += 1
            if prev_op != 0x49:
                raise AssertionError(
                    f"{label} defined fn #{fn_i}: indirect-call loop elided i32.lt_u (0x49) before `if i32` "
                    f"(prev_op={prev_op:#x})"
                )
            if expect_nested_refresh and max_ld >= 2:
                # Verify every nested indirect-call loop with call_indirect before the inner loop
                # reloads the exact len_home local via `i32.load offset=0; local.set/tee <len_loc>`.
                ci_indices = [i for i, (_, op, _) in enumerate(ops[:lp_idx]) if op == 0x11]
                if ci_indices:
                    if if_idx < 2 or inner_ops[if_idx - 2][1] != 0x20:
                        raise AssertionError(
                            f"{label} defined fn #{fn_i}: expected `local.get <len_loc>` before `i32.lt_u` "
                            f"in nested loop"
                        )
                    len_loc = inner_ops[if_idx - 2][2]
                    between = ops[ci_indices[-1] + 1 : lp_idx]
                    reloaded = any(
                        between[k][1] == 0x28
                        and between[k][2] == 0
                        and between[k + 1][1] in (0x21, 0x22)
                        and between[k + 1][2] == len_loc
                        for k in range(len(between) - 1)
                    )
                    if not reloaded:
                        raise AssertionError(
                            f"{label} defined fn #{fn_i}: len_home local {len_loc} not reloaded via "
                            f"`i32.load 0; local.set/tee {len_loc}` after `call_indirect`"
                        )
                    nested_refreshed += 1
        else:
            positive_elided += 1
            if prev_op == 0x49:
                raise AssertionError(
                    f"{label} defined fn #{fn_i}: positive elision control kept unexpected i32.lt_u (0x49) "
                    f"before `if i32`"
                )
            if prev_op != 0x20:
                raise AssertionError(
                    f"{label} defined fn #{fn_i}: positive elision control expected `local.get` (0x20) "
                    f"slot guard before `if i32`, got {prev_op:#x}"
                )
            if expect_pos_def_call:
                def_calls = [imm for _, op, imm in ops if op == 0x10 and imm >= n_imp]
                if not def_calls:
                    raise AssertionError(
                        f"{label} defined fn #{fn_i}: expected non-inlined defined-function call (0x10) in positive control"
                    )
    if indirect_checked != expect_indirect:
        raise AssertionError(
            f"{label}: expected {expect_indirect} indirect-call loop functions, found {indirect_checked}"
        )
    if positive_elided != expect_elided:
        raise AssertionError(
            f"{label}: expected {expect_elided} positive elision loop functions, found {positive_elided}"
        )
    if expect_nested_refresh and nested_refreshed < 1:
        raise AssertionError(
            f"{label}: expected nested indirect-call loop with post-call len_home reload before inner loop"
        )


def check_indirect_call_bounds_and_tape_index(compiler: Path, work: Path) -> None:
    """Verify OP_CALL_INDIRECT bounds-check preservation and TIDX_STRAIGHT_SCAN_LOW straight-line scan."""
    from native_link import dewlink_command

    objdump = _require_llvm_objdump()
    bounds_fixture = ROOT / "fixtures" / "indirect-call-bounds.dew"
    tidx_fixture = ROOT / "fixtures" / "tape-index-straight-scan.dew"
    indirect_after_fns = (
        "dw_indirect_after_dom_access",
        "dw_indirect_after_branch_assert",
        "dw_indirect_after_minlen",
    )
    indirect_loop_fns = (
        "dw_indirect_in_loop_widened",
        "dw_indirect_in_loop_len_guard",
    )

    # 1. x86_64: verify in-loop bounds check survives OP_CALL_INDIRECT (after call & widened/guarded loops)
    #    and positive elision remains active; link & run on Linux x86_64 hosts.
    x86_obj = work / "indirect_call_bounds.x86_64.o"
    r_x86 = run_cmd([str(compiler), "--target=x86_64", "--os=linux", "--verify-ir", str(bounds_fixture)], timeout=30)
    if r_x86.returncode != 0 or not r_x86.stdout.startswith(b"\x7fELF"):
        raise AssertionError(
            f"x86_64 indirect-call-bounds compile failed: rc={r_x86.returncode}\n"
            f"{r_x86.stderr.decode('utf-8', 'replace')}"
        )
    x86_obj.write_bytes(r_x86.stdout)
    for sym in indirect_after_fns:
        asm = _disasm_symbol(objdump, x86_obj, sym)
        call_m = re.search(r"\bcallq?\s+\*", asm)
        if not call_m:
            raise AssertionError(f"x86_64 {sym} missing indirect call:\n{asm}")
        loop_body = _extract_innermost_backedge_loop(asm[call_m.end() :], r"\bjb\s+0x([0-9a-fA-F]+)")
        if not re.search(r"\bjae\s+0x[0-9a-fA-F]+", loop_body):
            raise AssertionError(f"x86_64 {sym} elided loop bounds check after OP_CALL_INDIRECT:\n{loop_body}")
    for sym in indirect_loop_fns:
        asm = _disasm_symbol(objdump, x86_obj, sym)
        if not re.search(r"\bcallq?\s+\*", asm):
            raise AssertionError(f"x86_64 {sym} missing indirect call:\n{asm}")
        loop_body = _extract_innermost_backedge_loop(asm, r"\bjb\s+0x([0-9a-fA-F]+)")
        if not re.search(r"\bjae\s+0x[0-9a-fA-F]+", loop_body):
            raise AssertionError(f"x86_64 {sym} elided inner loop bounds check:\n{loop_body}")
    for pos_sym in ("dw_positive_minlen_elide", "dw_positive_dom_access_elide"):
        asm = _disasm_symbol(objdump, x86_obj, pos_sym)
        loop_body = _extract_innermost_backedge_loop(asm, r"\bjb\s+0x([0-9a-fA-F]+)")
        if re.search(r"\bjae\s+0x[0-9a-fA-F]+", loop_body):
            raise AssertionError(f"x86_64 {pos_sym} kept unexpected bounds check inside loop:\n{loop_body}")
    x86_ran = False
    plat = host_platform()
    if plat == "linux-x86_64":
        x86_exe = work / "indirect_call_bounds.x86_64"
        lnk = run_cmd(dewlink_command("linux-x86_64", x86_obj, x86_exe, "--compiler", compiler), timeout=30)
        if lnk.returncode != 0:
            raise AssertionError(f"x86_64 indirect-call-bounds link failed:\n{lnk.stderr.decode('utf-8', 'replace')}")
        ev = run_cmd([str(x86_exe)], timeout=15)
        if ev.returncode != 0:
            raise AssertionError(f"x86_64 indirect-call-bounds runtime failed (rc={ev.returncode}, expected 0)")
        x86_ran = True

    # 2. aarch64: verify post-indirect-call and nested-loop bodies keep b.hs bounds branch, positive cases stay elided.
    arm_obj = work / "indirect_call_bounds.aarch64.o"
    r_arm = run_cmd([str(compiler), "--target=aarch64", "--os=linux", "--verify-ir", str(bounds_fixture)], timeout=30)
    if r_arm.returncode != 0 or not r_arm.stdout.startswith(b"\x7fELF"):
        raise AssertionError(
            f"aarch64 indirect-call-bounds compile failed: rc={r_arm.returncode}\n"
            f"{r_arm.stderr.decode('utf-8', 'replace')}"
        )
    arm_obj.write_bytes(r_arm.stdout)
    for sym in indirect_after_fns:
        asm = _disasm_symbol(objdump, arm_obj, sym)
        call_m = re.search(r"\bblr\s+", asm)
        if not call_m:
            raise AssertionError(f"aarch64 {sym} missing indirect call `blr`:\n{asm}")
        loop_body = _extract_innermost_backedge_loop(asm[call_m.end() :], r"\bb\.lo\s+0x([0-9a-fA-F]+)")
        if not re.search(r"\bb\.hs\s+0x[0-9a-fA-F]+", loop_body):
            raise AssertionError(f"aarch64 {sym} elided loop bounds check after OP_CALL_INDIRECT:\n{loop_body}")
    for sym in indirect_loop_fns:
        asm = _disasm_symbol(objdump, arm_obj, sym)
        if not re.search(r"\bblr\s+", asm):
            raise AssertionError(f"aarch64 {sym} missing indirect call `blr`:\n{asm}")
        loop_body = _extract_innermost_backedge_loop(asm, r"\bb\.lo\s+0x([0-9a-fA-F]+)")
        if not re.search(r"\bb\.hs\s+0x[0-9a-fA-F]+", loop_body):
            raise AssertionError(f"aarch64 {sym} elided inner loop bounds check:\n{loop_body}")
    for pos_sym in ("dw_positive_minlen_elide", "dw_positive_dom_access_elide"):
        asm = _disasm_symbol(objdump, arm_obj, pos_sym)
        loop_body = _extract_innermost_backedge_loop(asm, r"\bb\.lo\s+0x([0-9a-fA-F]+)")
        if re.search(r"\bb\.hs\s+0x[0-9a-fA-F]+", loop_body):
            raise AssertionError(f"aarch64 {pos_sym} kept unexpected bounds check inside loop:\n{loop_body}")

    # 3. riscv64: verify post-indirect-call and nested-loop bltu bodies keep bgeu bounds check, positive cases stay elided.
    rv_obj = work / "indirect_call_bounds.riscv64.o"
    r_rv = run_cmd([str(compiler), "--target=riscv64", "--os=linux", "--verify-ir", str(bounds_fixture)], timeout=30)
    if r_rv.returncode != 0 or not r_rv.stdout.startswith(b"\x7fELF"):
        raise AssertionError(
            f"riscv64 indirect-call-bounds compile failed: rc={r_rv.returncode}\n"
            f"{r_rv.stderr.decode('utf-8', 'replace')}"
        )
    rv_obj.write_bytes(r_rv.stdout)
    for sym in indirect_after_fns:
        asm = _disasm_symbol(objdump, rv_obj, sym)
        call_m = re.search(r"\bjalr\s+(?!ra\b)[a-z0-9]+\b", asm)
        if not call_m:
            raise AssertionError(f"riscv64 {sym} missing indirect call `jalr <reg>`:\n{asm}")
        loop_body = _extract_innermost_backedge_loop(asm[call_m.end() :], r"\bbltu\s+[^,]+,\s*[^,]+,\s*0x([0-9a-fA-F]+)")
        if not re.search(r"\bbgeu\s+", loop_body):
            raise AssertionError(f"riscv64 {sym} elided loop bounds check after OP_CALL_INDIRECT:\n{loop_body}")
    for sym in indirect_loop_fns:
        asm = _disasm_symbol(objdump, rv_obj, sym)
        if not re.search(r"\bjalr\s+(?!ra\b)[a-z0-9]+\b", asm):
            raise AssertionError(f"riscv64 {sym} missing indirect call `jalr <reg>`:\n{asm}")
        loop_body = _extract_innermost_backedge_loop(asm, r"\bbltu\s+[^,]+,\s*[^,]+,\s*0x([0-9a-fA-F]+)")
        if not re.search(r"\bbgeu\s+", loop_body):
            raise AssertionError(f"riscv64 {sym} elided inner loop bounds check:\n{loop_body}")
    for pos_sym in ("dw_positive_minlen_elide", "dw_positive_dom_access_elide"):
        asm = _disasm_symbol(objdump, rv_obj, pos_sym)
        loop_body = _extract_innermost_backedge_loop(asm, r"\bbltu\s+[^,]+,\s*[^,]+,\s*0x([0-9a-fA-F]+)")
        if re.search(r"\bbgeu\s+", loop_body):
            raise AssertionError(f"riscv64 {pos_sym} kept unexpected bounds check inside loop:\n{loop_body}")

    # 4. wasm32-wasi & wasm32-unknown: verify stack balance + in-loop unsigned bounds compare
    #    (i32.lt_u = 0x49 before `if i32`) on ALL 5 indirect-call functions in
    #    fixtures/indirect-call-bounds.dew (including `indirect_in_loop_len_guard` with
    #    post-call len_home reload), both positive elision controls, Proof A/B/C & loop-widening
    #    siblings, `#noinline` total-leaf Proof B control, indirect-call wrappers, by-value
    #    struct-Holder alias, packed_get_u8/packed_set_u8/u32 stack-balance + vloc preservation
    #    + benign push elision, and optional wasm-validate.
    wasm_validated = False
    wasm_validate = shutil.which("wasm-validate")

    def _run_opt_wasm_validate(wpath: Path) -> None:
        nonlocal wasm_validated
        if wasm_validate:
            vr = run_cmd([wasm_validate, str(wpath)], timeout=15)
            if vr.returncode != 0:
                raise AssertionError(
                    f"wasm-validate failed on {wpath}:\n{vr.stderr.decode('utf-8', 'replace')}"
                )
            wasm_validated = True

    for wtarget in ("wasm32-wasi", "wasm32-unknown"):
        r_wasm = run_cmd([str(compiler), f"--target={wtarget}", "--verify-ir", str(bounds_fixture)], timeout=30)
        if r_wasm.returncode != 0 or not r_wasm.stdout.startswith(b"\x00asm"):
            raise AssertionError(
                f"{wtarget} indirect-call-bounds compile failed: rc={r_wasm.returncode}\n"
                f"{r_wasm.stderr.decode('utf-8', 'replace')}"
            )
        wasm_path = work / f"indirect_call_bounds.{wtarget}.wasm"
        wasm_path.write_bytes(r_wasm.stdout)
        _check_wasm_loop_bounds_counts(
            r_wasm.stdout,
            f"{wtarget} indirect-call-bounds",
            expect_indirect=5,
            expect_elided=2,
            expect_nested_refresh=True,
        )
        _run_opt_wasm_validate(wasm_path)

    # Sibling Wasm Proof A/B/C, loop-widening, and `#noinline` total-leaf Proof B positive control.
    wasm_siblings = work / "wasm_indirect_proof_siblings.dew"
    wasm_siblings.write_text(
        "fn cb_inc(x: U32) -> U32 { x + 1u32 }\n"
        "#noinline\n"
        "fn leaf_mix(x: U32) -> U32 { (x ^ 3u32) + 1u32 }\n"
        "// Proof A: top-level assert(idx < a.length) invalidated by OP_CALL_INDIRECT before loop.\n"
        "pub fn neg_proof_a(a: &Array<U32>, f: fn(U32) -> U32, idx: U32, n: U32) -> U32 {\n"
        "    assert(idx < a.length);\n"
        "    let _ = f(idx);\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        acc = acc + a[idx];\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "// Proof B: transitive idx < lim <= a.length guard invalidated by OP_CALL_INDIRECT before loop.\n"
        "pub fn neg_proof_b(a: &Array<U32>, f: fn(U32) -> U32, idx: U32, lim: U32, n: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    if lim <= a.length {\n"
        "        if idx < lim {\n"
        "            let _ = f(lim);\n"
        "            var i = 0u32;\n"
        "            while i < n {\n"
        "                acc = acc + a[idx];\n"
        "                i = i + 1u32;\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "// Proof C: constant min-len guard invalidated by OP_CALL_INDIRECT before loop.\n"
        "pub fn neg_proof_c(a: &Array<U32>, f: fn(U32) -> U32, n: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    if 4u32 <= a.length {\n"
        "        let _ = f(n);\n"
        "        var i = 0u32;\n"
        "        while i < n {\n"
        "            acc = acc + a[2u32];\n"
        "            i = i + 1u32;\n"
        "        }\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "// Loop widening: len read before outer loop, OP_CALL_INDIRECT after inner loop.\n"
        "pub fn neg_loop_widen(a: &Array<U32>, f: fn(U32) -> U32, m: U32) -> U32 {\n"
        "    let k = a.length;\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < k {\n"
        "        var j = 0u32;\n"
        "        while j < m {\n"
        "            acc = acc + a[i];\n"
        "            j = j + 1u32;\n"
        "        }\n"
        "        let _ = f(i);\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "// Positive control: non-inlined total-leaf call in Proof B shape must still elide inner bounds check.\n"
        "pub fn pos_total_leaf_proof_b(a: &Array<U32>, idx: U32, lim: U32, m: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    if lim <= a.length {\n"
        "        if idx < lim {\n"
        "            let t = leaf_mix(lim);\n"
        "            var j = 0u32;\n"
        "            while j < m {\n"
        "                acc = acc + a[idx] + t;\n"
        "                j = j + 1u32;\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let a: Array<U32> = [10u32, 20u32, 30u32, 40u32];\n"
        "    let cb: fn(U32) -> U32 = cb_inc;\n"
        "    let r = neg_proof_a(&a, cb, 1u32, 2u32)\n"
        "        + neg_proof_b(&a, cb, 1u32, 3u32, 2u32)\n"
        "        + neg_proof_c(&a, cb, 2u32)\n"
        "        + neg_loop_widen(&a, cb, 2u32)\n"
        "        + pos_total_leaf_proof_b(&a, 1u32, 3u32, 2u32);\n"
        "    if r == 0u32 { 1u32 } else { 0u32 }\n"
        "}\n",
        encoding="utf-8",
    )
    for wtarget in ("wasm32-wasi", "wasm32-unknown"):
        r_sib = run_cmd([str(compiler), f"--target={wtarget}", "--verify-ir", str(wasm_siblings)], timeout=30)
        if r_sib.returncode != 0 or not r_sib.stdout.startswith(b"\x00asm"):
            raise AssertionError(
                f"{wtarget} wasm_indirect_proof_siblings compile failed: rc={r_sib.returncode}\n"
                f"{r_sib.stderr.decode('utf-8', 'replace')}"
            )
        _check_wasm_loop_bounds_counts(
            r_sib.stdout,
            f"{wtarget} wasm_indirect_proof_siblings",
            expect_indirect=4,
            expect_elided=1,
            expect_pos_def_call=True,
        )
        sib_path = work / f"wasm_indirect_proof_siblings.{wtarget}.wasm"
        sib_path.write_bytes(r_sib.stdout)
        _run_opt_wasm_validate(sib_path)

    # Non-vacuous `#noinline` wrappers around OP_CALL_INDIRECT (exercises DECL_NATIVE_EFFECT_BIT
    # in both scalar-only nested-loop and pre-loop Proof A shapes, with defined 0x10 call and no 0x11).
    wasm_wrap = work / "wasm_indirect_wrapper.dew"
    wasm_wrap.write_text(
        "fn cb1(x: U32) -> U32 { x + 1u32 }\n"
        "fn cb2(x: U32) -> U32 { x + 2u32 }\n"
        "#noinline\n"
        "fn invoke_hidden(x: U32) -> U32 {\n"
        "    let cb: fn(U32) -> U32 = if x == 0u32 { cb1 } else { cb2 };\n"
        "    cb(x)\n"
        "}\n"
        "#noinline\n"
        "fn invoke_cb(f: fn(U32) -> U32, x: U32) -> U32 { f(x) }\n"
        "pub fn neg_scalar_wrapper(a: &Array<U32>, m: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < a.length {\n"
        "        let _ = invoke_hidden(i);\n"
        "        var j = 0u32;\n"
        "        while j < m {\n"
        "            acc = acc + a[i];\n"
        "            j = j + 1u32;\n"
        "        }\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn neg_preloop_wrapper(a: &Array<U32>, f: fn(U32) -> U32, idx: U32, m: U32) -> U32 {\n"
        "    assert(idx < a.length);\n"
        "    let _ = invoke_cb(f, idx);\n"
        "    var acc = 0u32;\n"
        "    var j = 0u32;\n"
        "    while j < m {\n"
        "        acc = acc + a[idx];\n"
        "        j = j + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let a: Array<U32> = [10u32, 20u32, 30u32, 40u32];\n"
        "    let cb: fn(U32) -> U32 = cb1;\n"
        "    let r = neg_scalar_wrapper(&a, 2u32) + neg_preloop_wrapper(&a, cb, 1u32, 2u32);\n"
        "    if r == 0u32 { 1u32 } else { 0u32 }\n"
        "}\n",
        encoding="utf-8",
    )
    for wtarget in ("wasm32-wasi", "wasm32-unknown"):
        r_wrap = run_cmd([str(compiler), f"--target={wtarget}", "--verify-ir", str(wasm_wrap)], timeout=30)
        if r_wrap.returncode != 0 or not r_wrap.stdout.startswith(b"\x00asm"):
            raise AssertionError(
                f"{wtarget} wasm_indirect_wrapper compile failed: rc={r_wrap.returncode}\n"
                f"{r_wrap.stderr.decode('utf-8', 'replace')}"
            )
        _verify_wasm_stack_balance(r_wrap.stdout, f"{wtarget} wasm_indirect_wrapper")
        _, imp_ft, _, bodies = _parse_wasm_module(r_wrap.stdout)
        n_imp = len(imp_ft)
        wrap_checked = 0
        for fn_i, body in enumerate(bodies):
            ops = _scan_wasm_body_ops(body)
            _, lp_idx, inner_ops = _extract_innermost_loop_ops(ops)
            if lp_idx < 0:
                continue
            if any(op in (0x11, 0x13) for _, op, _ in ops):
                raise AssertionError(
                    f"{wtarget} wasm_indirect_wrapper fn#{fn_i}: wrapper was unexpectedly inlined (found 0x11/0x13)"
                )
            if not any(op == 0x10 and imm >= n_imp for _, op, imm in ops):
                raise AssertionError(
                    f"{wtarget} wasm_indirect_wrapper fn#{fn_i}: missing defined-function call (0x10) to wrapper"
                )
            if_idx, prev_op = _find_first_if_prev_op(inner_ops, -1)
            if if_idx < 1 or prev_op != 0x49:
                raise AssertionError(
                    f"{wtarget} wasm_indirect_wrapper fn#{fn_i}: elided i32.lt_u (0x49) before `if i32` "
                    f"(prev_op={prev_op:#x})"
                )
            wrap_checked += 1
        if wrap_checked != 2:
            raise AssertionError(f"expected 2 loop functions in {wtarget} wasm_indirect_wrapper, found {wrap_checked}")
        wrap_path = work / f"wasm_indirect_wrapper.{wtarget}.wasm"
        wrap_path.write_bytes(r_wrap.stdout)
        _run_opt_wasm_validate(wrap_path)

    # Struct-parameter alias regressions (wasm_handles_disjoint p1_arr/p2_arr guards):
    # (1) two-param by-value Holder under distinct_refs, (2) fresh local array stored into
    # mut field of by-value MutHolder param (f1 && p2_arr), (3) fresh local array stored into
    # mut field of &MutHolder param in a nested loop (f1 && p2_arr with nominal_ref).
    wasm_holder = work / "wasm_holder_alias.dew"
    wasm_holder.write_text(
        "struct Holder { xs: &Array<U32>; }\n"
        "struct MutHolder { mut xs: &Array<U32>; }\n"
        "#noinline\n"
        "fn shrink_h(h: Holder) -> Unit {\n"
        "    h.xs.truncate(0u32);\n"
        "}\n"
        "#noinline\n"
        "fn shrink_mh(h: MutHolder) -> Unit {\n"
        "    h.xs.truncate(0u32);\n"
        "}\n"
        "#noinline\n"
        "fn shrink_mh_ref(h: &MutHolder) -> Unit {\n"
        "    h.xs.truncate(0u32);\n"
        "}\n"
        "#noinline\n"
        "fn target_holder(a: &Array<U32>, h: Holder, idx: U32, m: U32) -> U32 {\n"
        "    assert(idx < a.length);\n"
        "    shrink_h(h);\n"
        "    var acc = 0u32;\n"
        "    var j = 0u32;\n"
        "    while j < m {\n"
        "        acc = acc + a[idx];\n"
        "        j = j + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn target_local_holder(h: MutHolder, idx: U32, m: U32) -> U32 {\n"
        "    let a: Array<U32> = [10u32, 20u32, 30u32, 40u32];\n"
        "    h.xs = &a;\n"
        "    var acc = 0u32;\n"
        "    if idx < a.length {\n"
        "        shrink_mh(h);\n"
        "        var j = 0u32;\n"
        "        while j < m {\n"
        "            acc = acc + a[idx];\n"
        "            j = j + 1u32;\n"
        "        }\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn target_local_holder_ref(h: &MutHolder, m: U32) -> U32 {\n"
        "    let a: Array<U32> = [10u32, 20u32, 30u32, 40u32];\n"
        "    h.xs = &a;\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < a.length {\n"
        "        shrink_mh_ref(h);\n"
        "        var j = 0u32;\n"
        "        while j < m {\n"
        "            acc = acc + a[i];\n"
        "            j = j + 1u32;\n"
        "        }\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn run_holder(m: U32) -> U32 {\n"
        "    let a: Array<U32> = [10u32, 20u32, 30u32, 40u32];\n"
        "    let h = Holder::{ xs: &a; };\n"
        "    let mh = MutHolder::{ xs: &a; };\n"
        "    target_holder(&a, h, 1u32, m)\n"
        "        + target_local_holder(mh, 1u32, m)\n"
        "        + target_local_holder_ref(&mh, m)\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    if run_holder(0u32) == 0u32 { 0u32 } else { 1u32 }\n"
        "}\n",
        encoding="utf-8",
    )
    for wtarget in ("wasm32-wasi", "wasm32-unknown"):
        r_hold = run_cmd([str(compiler), f"--target={wtarget}", "--verify-ir", str(wasm_holder)], timeout=30)
        if r_hold.returncode != 0 or not r_hold.stdout.startswith(b"\x00asm"):
            raise AssertionError(
                f"{wtarget} wasm_holder_alias compile failed: rc={r_hold.returncode}\n"
                f"{r_hold.stderr.decode('utf-8', 'replace')}"
            )
        _verify_wasm_stack_balance(r_hold.stdout, f"{wtarget} wasm_holder_alias")
        _, imp_ft, _, bodies = _parse_wasm_module(r_hold.stdout)
        n_imp = len(imp_ft)
        holder_checked = 0
        for fn_i, body in enumerate(bodies):
            ops = _scan_wasm_body_ops(body)
            _, lp_idx, inner_ops = _extract_innermost_loop_ops(ops)
            if lp_idx < 0:
                continue
            if not any(op == 0x10 and imm >= n_imp for _, op, imm in ops):
                raise AssertionError(
                    f"{wtarget} wasm_holder_alias fn#{fn_i}: missing defined-function call (0x10) to shrink helper"
                )
            if_idx, prev_op = _find_first_if_prev_op(inner_ops, -1)
            if if_idx < 1 or prev_op != 0x49:
                raise AssertionError(
                    f"{wtarget} wasm_holder_alias fn#{fn_i}: elided i32.lt_u (0x49) across struct Holder "
                    f"shrink call (prev_op={prev_op:#x})"
                )
            holder_checked += 1
        if holder_checked != 3:
            raise AssertionError(f"expected 3 loop functions in {wtarget} wasm_holder_alias, found {holder_checked}")
        hold_path = work / f"wasm_holder_alias.{wtarget}.wasm"
        hold_path.write_bytes(r_hold.stdout)
        _run_opt_wasm_validate(hold_path)

    # Packed scalar (packed_get_u8 / packed_set_u8 / packed_set_u32): stack-balance,
    # vloc preservation against tmp32 clobber, bounds preservation after OP_CALL_INDIRECT,
    # and elision preservation across benign non-shrinking a.push().
    wasm_packed = work / "wasm_packed_scalar_bounds.dew"
    wasm_packed.write_text(
        "fn cb_inc(x: U32) -> U32 { x + 1u32 }\n"
        "// Ensure rt.view_get and rt.numeric_trap are imported for packed-scalar slow-path fallback.\n"
        "#noinline\n"
        "fn import_rt(a: &Array<U64>, b: &Array<U32>, n: U32) -> U32 {\n"
        "    assert(n < a.length && n < b.length);\n"
        "    u32_low(a[n]) + b[n]\n"
        "}\n"
        "pub fn neg_packed_get_u8(a: &Array<U64>, f: fn(U32) -> U32, n: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    if 4u32 <= a.length {\n"
        "        let _ = f(n);\n"
        "        var i = 0u32;\n"
        "        while i < n {\n"
        "            acc = acc + u32_from_u8(packed_get_u8(a, 0u32));\n"
        "            i = i + 1u32;\n"
        "        }\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn neg_packed_set_u8(a: &Array<U64>, f: fn(U32) -> U32, n: U32, v: U8) -> Unit {\n"
        "    if 4u32 <= a.length {\n"
        "        let _ = f(n);\n"
        "        var i = 0u32;\n"
        "        while i < n {\n"
        "            packed_set_u8(a, 0u32, v);\n"
        "            i = i + 1u32;\n"
        "        }\n"
        "    }\n"
        "}\n"
        "pub fn neg_packed_set_u32(a: &Array<U64>, f: fn(U32) -> U32, n: U32, v: U32) -> Unit {\n"
        "    if 4u32 <= a.length {\n"
        "        let _ = f(n);\n"
        "        var i = 0u32;\n"
        "        while i < n {\n"
        "            packed_set_u32(a, 0u32, v ^ i);\n"
        "            i = i + 1u32;\n"
        "        }\n"
        "    }\n"
        "}\n"
        "pub fn pos_packed_get_u8_after_push(a: &Array<U64>, n: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    if 4u32 <= a.length {\n"
        "        a.push(99u64);\n"
        "        var i = 0u32;\n"
        "        while i < n {\n"
        "            acc = acc + u32_from_u8(packed_get_u8(a, 0u32));\n"
        "            i = i + 1u32;\n"
        "        }\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn main() -> U32 {\n"
        "    let a: Array<U64> = [1u64, 2u64, 3u64, 4u64];\n"
        "    let b: Array<U32> = [1u32, 2u32];\n"
        "    let cb: fn(U32) -> U32 = cb_inc;\n"
        "    let _ = import_rt(&a, &b, 0u32);\n"
        "    neg_packed_set_u8(&a, cb, 2u32, 7u8);\n"
        "    neg_packed_set_u32(&a, cb, 2u32, 9u32);\n"
        "    let r = neg_packed_get_u8(&a, cb, 2u32) + pos_packed_get_u8_after_push(&a, 2u32);\n"
        "    if r == 0u32 { 1u32 } else { 0u32 }\n"
        "}\n",
        encoding="utf-8",
    )
    for wtarget in ("wasm32-wasi", "wasm32-unknown"):
        r_pk = run_cmd([str(compiler), f"--target={wtarget}", "--verify-ir", str(wasm_packed)], timeout=30)
        if r_pk.returncode != 0 or not r_pk.stdout.startswith(b"\x00asm"):
            raise AssertionError(
                f"{wtarget} wasm_packed_scalar_bounds compile failed: rc={r_pk.returncode}\n"
                f"{r_pk.stderr.decode('utf-8', 'replace')}"
            )
        _verify_wasm_stack_balance(r_pk.stdout, f"{wtarget} wasm_packed_scalar_bounds")
        _, _, _, bodies = _parse_wasm_module(r_pk.stdout)
        pk_get_u8_checked = 0
        pk_set_u8_checked = 0
        pk_set_u32_checked = 0
        pk_push_elided = 0
        for fn_i, body in enumerate(bodies):
            ops = _scan_wasm_body_ops(body)
            _, lp_idx, inner_ops = _extract_innermost_loop_ops(ops)
            if lp_idx < 0:
                continue
            has_ind = any(op in (0x11, 0x13) for _, op, _ in ops)
            has_load8 = any(op == 0x2D for _, op, _ in inner_ops)
            has_store8 = any(op == 0x3A for _, op, _ in inner_ops)
            has_store32 = any(op == 0x36 for _, op, _ in inner_ops)
            if has_ind and has_load8:
                if_idx, _ = _find_first_if_prev_op(inner_ops, -1)
                if if_idx < 0:
                    raise AssertionError(f"{wtarget} neg_packed_get_u8 fn#{fn_i}: missing `if i32`")
                then_ops = inner_ops[if_idx + 1 :]
                else_pos = next((k for k, (_, op, _) in enumerate(then_ops) if op == 0x05), len(then_ops))
                then_ops = then_ops[:else_pos]
                if not any(
                    then_ops[k][1] == 0x04 and then_ops[k][2] == -64 and k > 0 and then_ops[k - 1][1] == 0x4F
                    for k in range(len(then_ops))
                ):
                    raise AssertionError(
                        f"{wtarget} neg_packed_get_u8 fn#{fn_i}: missing i32.ge_u (0x4F) bounds guard inside `if i32`"
                    )
                pk_get_u8_checked += 1
            elif has_ind and has_store8:
                if_idx, _ = _find_first_if_prev_op(inner_ops, -64)
                if if_idx < 0:
                    raise AssertionError(f"{wtarget} neg_packed_set_u8 fn#{fn_i}: missing `if void`")
                pre_sets = [imm for _, op, imm in inner_ops[:if_idx] if op == 0x21]
                if not pre_sets:
                    raise AssertionError(
                        f"{wtarget} neg_packed_set_u8 fn#{fn_i}: expected vloc `local.set` before `if void`"
                    )
                vloc = pre_sets[-1]
                then_ops = inner_ops[if_idx + 1 :]
                else_pos = next((k for k, (_, op, _) in enumerate(then_ops) if op == 0x05), len(then_ops))
                then_ops = then_ops[:else_pos]
                if not any(
                    then_ops[k][1] == 0x04 and then_ops[k][2] == -64 and k > 0 and then_ops[k - 1][1] == 0x4F
                    for k in range(len(then_ops))
                ):
                    raise AssertionError(
                        f"{wtarget} neg_packed_set_u8 fn#{fn_i}: missing i32.ge_u (0x4F) bounds guard inside `if void`"
                    )
                st_idx = next((k for k, (_, op, _) in enumerate(then_ops) if op == 0x3A), -1)
                if st_idx < 1 or then_ops[st_idx - 1][1] != 0x20 or then_ops[st_idx - 1][2] != vloc:
                    raise AssertionError(
                        f"{wtarget} neg_packed_set_u8 fn#{fn_i}: i32.store8 does not read saved vloc {vloc}"
                    )
                if any(op in (0x21, 0x22) and imm == vloc for _, op, imm in then_ops[:st_idx]):
                    raise AssertionError(
                        f"{wtarget} neg_packed_set_u8 fn#{fn_i}: bounds check clobbered vloc {vloc} before i32.store8"
                    )
                pk_set_u8_checked += 1
            elif has_ind and has_store32:
                if_idx, _ = _find_first_if_prev_op(inner_ops, -64)
                if if_idx < 0:
                    raise AssertionError(f"{wtarget} neg_packed_set_u32 fn#{fn_i}: missing `if void`")
                then_ops = inner_ops[if_idx + 1 :]
                else_pos = next((k for k, (_, op, _) in enumerate(then_ops) if op == 0x05), len(then_ops))
                then_ops = then_ops[:else_pos]
                trap_preds = [
                    then_ops[k - 1][1]
                    for k in range(1, len(then_ops))
                    if then_ops[k][1] == 0x04 and then_ops[k][2] == -64
                ]
                if 0x49 not in trap_preds or 0x4B not in trap_preds:
                    raise AssertionError(
                        f"{wtarget} neg_packed_set_u32 fn#{fn_i}: missing i32.lt_u/i32.gt_u bounds guards "
                        f"(got {[hex(x) for x in trap_preds]})"
                    )
                pk_set_u32_checked += 1
            elif (not has_ind) and has_load8:
                if_idx, _ = _find_first_if_prev_op(inner_ops, -1)
                if if_idx < 0:
                    raise AssertionError(f"{wtarget} pos_packed_get_u8_after_push fn#{fn_i}: missing `if i32`")
                then_ops = inner_ops[if_idx + 1 :]
                else_pos = next((k for k, (_, op, _) in enumerate(then_ops) if op == 0x05), len(then_ops))
                then_ops = then_ops[:else_pos]
                if any(op == 0x04 for _, op, _ in then_ops):
                    raise AssertionError(
                        f"{wtarget} pos_packed_get_u8_after_push fn#{fn_i}: benign non-shrinking push "
                        f"unexpectedly kept bounds trap inside `if i32`"
                    )
                pk_push_elided += 1
        if (pk_get_u8_checked, pk_set_u8_checked, pk_set_u32_checked, pk_push_elided) != (1, 1, 1, 1):
            raise AssertionError(
                f"{wtarget} wasm_packed_scalar_bounds unexpected counts: "
                f"get_u8={pk_get_u8_checked} set_u8={pk_set_u8_checked} "
                f"set_u32={pk_set_u32_checked} push_elided={pk_push_elided}"
            )
        pk_path = work / f"wasm_packed_scalar_bounds.{wtarget}.wasm"
        pk_path.write_bytes(r_pk.stdout)
        _run_opt_wasm_validate(pk_path)

    # 5. Straight-line tape_index_build_it (TIDX_STRAIGHT_SCAN_LOW) unit test via minimal schema+tape_index slice.
    tidx_ran = False
    if plat.startswith("linux-"):
        arch = plat.split("-", 1)[1]
        tidx_lines = (SELF_HOST_DIR / "20_midend" / "tape_index.dew").read_text(encoding="utf-8").splitlines()
        end_idx = next((i for i, l in enumerate(tidx_lines) if l.startswith("fn tape_index_build_xmm_it(")), -1)
        if end_idx < 0:
            raise AssertionError("could not locate tape_index_build_xmm_it in self_host/20_midend/tape_index.dew")
        tidx_slice = work / "tape_index_core.dew"
        tidx_slice.write_text("\n".join(tidx_lines[:end_idx]) + "\n", encoding="utf-8")
        tidx_stubs = work / "tape_index_stubs.dew"
        tidx_stubs.write_text(
            "const TAPE_OP_SCALAR_LIMIT: U32 = 64\n"
            "const ACTIVE_MEMORY_OP_MASK: U64 = 7701951700992\n"
            "const NORM_LINK_MASK2_LOW: U64 = 9252941257856525832u64\n"
            "const NORM_LINK_MASK6_LOW: U64 = 1153064728881420320u64\n"
            "fn compiler_phase(tag: U32) -> U32 { returns(r => r == 0u32); let _ = tag; 0u32 }\n"
            "fn sl_sort_u32(arr: Words, n: U32) -> Unit { prove n <= U32_MAX; let _ = arr; let _ = n; }\n"
            "fn binary_instruction(op: U32) -> Bool { returns(r => r || !r); op >= 65u32 && op < 582u32 }\n",
            encoding="utf-8",
        )
        tidx_obj = work / "tape_index_straight_scan.o"
        tidx_exe = work / "tape_index_straight_scan"
        r_tidx = run_cmd(
            [
                str(compiler),
                f"--target={arch}",
                "--os=linux",
                "--verify-ir",
                str(SELF_HOST_DIR / "00_schema" / "ir_opcodes.dew"),
                str(SELF_HOST_DIR / "00_schema" / "module_table.dew"),
                str(SELF_HOST_DIR / "00_schema" / "native_bytes.dew"),
                str(SELF_HOST_DIR / "00_schema" / "tape_core.dew"),
                str(SELF_HOST_DIR / "00_schema" / "instruction_tape.dew"),
                str(tidx_slice),
                str(tidx_stubs),
                str(tidx_fixture),
            ],
            timeout=30,
        )
        if r_tidx.returncode != 0 or not r_tidx.stdout.startswith(b"\x7fELF"):
            raise AssertionError(
                f"tape-index-straight-scan compile failed: rc={r_tidx.returncode}\n"
                f"{r_tidx.stderr.decode('utf-8', 'replace')}"
            )
        tidx_obj.write_bytes(r_tidx.stdout)
        lnk_t = run_cmd(
            dewlink_command(plat, tidx_obj, tidx_exe, "--compiler", compiler, "--compiler-host"),
            timeout=30,
        )
        if lnk_t.returncode != 0:
            raise AssertionError(
                f"tape-index-straight-scan link failed:\n{lnk_t.stderr.decode('utf-8', 'replace')}"
            )
        ev_t = run_cmd([str(tidx_exe)], timeout=15)
        if ev_t.returncode != 0:
            raise AssertionError(
                f"tape-index-straight-scan failed with bitmask rc={ev_t.returncode} ({ev_t.returncode:#010b}, expected 0)"
            )
        tidx_ran = True

    x86_note = "x86_64+run" if x86_ran else "x86_64"
    wasm_note = "wasm32+validate" if wasm_validated else "wasm32(no wasm-validate)"
    tidx_note = "tape_index+run" if tidx_ran else "tape_index(skipped non-linux)"
    print(
        f"  [ok] OP_CALL_INDIRECT bounds preservation & TIDX_STRAIGHT_SCAN_LOW check passed "
        f"({x86_note}, aarch64, riscv64, {wasm_note}, {tidx_note})",
        flush=True,
    )


def check_loop_version_soundness(compiler: Path, work: Path):
    """Audit #13: loop versioning must reject OP_CALL_INDIRECT and pre-read OP_GUARD_TRUE/ZERO/DIV_OVERFLOW."""
    src = work / "loop_ver_sound.dew"
    src.write_text(
        "fn noop_cb(x: U32) -> U32 { x + 1u32 }\n"
        "fn sum_with_indirect(a: &Array<U32>, n: U32, cb: fn(U32) -> U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        acc = acc + a[i] + a[i];\n"
        "        acc = acc + cb(i);\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "fn outer_const_with_assert(a: &Array<U32>, n: U32, ok: Bool) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        assert(ok);\n"
        "        acc = acc + a[0] + a[1] + a[2] + a[3];\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "fn outer_const_clean(a: &Array<U32>, n: U32) -> U32 {\n"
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
    """Audit #17: x86-64 must not elide 32-to-64 zero-extension on OP_PHI receiving dirty upper 32 bits."""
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
    print("  [ok] x86-64 OP_PHI dirty upper-32 zero-extension check passed", flush=True)


def check_x86_shared_phi_cmov_remat(compiler: Path, work: Path):
    """Wave 5: fused CMOV diamond must not clobber shared OP_PHI register before rematerializing an arm."""
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
        return
    cc = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    if not cc:
        return
    src = work / "shared_phi_cmov_remat.dew"
    src.write_text(
        "freestanding;\n"
        "export fn cmov_remat_shared(n: U64, seed: U64, k0: U64, k1: U64, k2: U64, k3: U64) -> U64 {\n"
        "    var acc = seed;\n"
        "    var p = k0;\n"
        "    var a = k1;\n"
        "    var b = k2;\n"
        "    var c = k3;\n"
        "    var d = seed ^ 0x55aa55aau64;\n"
        "    var e = k0 + k1;\n"
        "    var f = k2 + k3;\n"
        "    var i = 0u64;\n"
        "    while i < n {\n"
        "        let t1 = p + 13u64;\n"
        "        let t2 = p + 29u64;\n"
        "        let alt = (a ^ b) + c;\n"
        "        let alt2 = (d ^ e) + f;\n"
        "        let cond1 = ((i + a) & 1u64) != 0u64;\n"
        "        let v1 = if cond1 { t1 } else { alt };\n"
        "        let cond2 = ((i + b) & 1u64) != 0u64;\n"
        "        let v2 = if cond2 { alt2 } else { t2 };\n"
        "        acc = acc + v1 * 3u64 + v2 * 5u64 + a + b + c + d + e + f;\n"
        "        p = v1 ^ (v2 >> 1u64);\n"
        "        a = a + 7u64;\n"
        "        b = b + 11u64;\n"
        "        c = c ^ v1;\n"
        "        d = d + 17u64;\n"
        "        e = e ^ v2;\n"
        "        f = f + 19u64;\n"
        "        i = i + 1u64;\n"
        "    }\n"
        "    var j = 0u64;\n"
        "    while j < n {\n"
        "        let t3 = p + 31u64;\n"
        "        let alt3 = (acc ^ d) + e;\n"
        "        let cond3 = ((j + c) & 1u64) != 0u64;\n"
        "        let v3 = if cond3 { t3 } else { alt3 };\n"
        "        acc = acc + v3 * 7u64 + j;\n"
        "        p = v3 + 1u64;\n"
        "        j = j + 1u64;\n"
        "    }\n"
        "    acc ^ p\n"
        "}\n",
        encoding="utf-8",
    )
    obj = work / "shared_phi_cmov_remat.o"
    res = run_cmd([str(compiler), "--target", "x86_64", "--opt=release", str(src)], timeout=30)
    if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF"):
        raise AssertionError(f"shared_phi_cmov_remat compile failed: rc={res.returncode}\n{res.stderr.decode('utf-8', 'replace')}")
    obj.write_bytes(res.stdout)
    c_src = work / "shared_phi_cmov_caller.c"
    c_src.write_text(
        "#include <stdint.h>\n"
        "extern uint64_t cmov_remat_shared(uint64_t n, uint64_t seed, uint64_t k0, uint64_t k1, uint64_t k2, uint64_t k3);\n"
        "static uint64_t ref(uint64_t n, uint64_t seed, uint64_t k0, uint64_t k1, uint64_t k2, uint64_t k3) {\n"
        "    uint64_t acc = seed, p = k0, a = k1, b = k2, c = k3;\n"
        "    uint64_t d = seed ^ 0x55aa55aaULL, e = k0 + k1, f = k2 + k3;\n"
        "    for (uint64_t i = 0; i < n; i++) {\n"
        "        uint64_t t1 = p + 13ULL, t2 = p + 29ULL;\n"
        "        uint64_t alt = (a ^ b) + c, alt2 = (d ^ e) + f;\n"
        "        uint64_t v1 = (((i + a) & 1ULL) != 0ULL) ? t1 : alt;\n"
        "        uint64_t v2 = (((i + b) & 1ULL) != 0ULL) ? alt2 : t2;\n"
        "        acc = acc + v1 * 3ULL + v2 * 5ULL + a + b + c + d + e + f;\n"
        "        p = v1 ^ (v2 >> 1ULL);\n"
        "        a += 7ULL; b += 11ULL; c ^= v1; d += 17ULL; e ^= v2; f += 19ULL;\n"
        "    }\n"
        "    for (uint64_t j = 0; j < n; j++) {\n"
        "        uint64_t t3 = p + 31ULL;\n"
        "        uint64_t alt3 = (acc ^ d) + e;\n"
        "        uint64_t v3 = (((j + c) & 1ULL) != 0ULL) ? t3 : alt3;\n"
        "        acc = acc + v3 * 7ULL + j;\n"
        "        p = v3 + 1ULL;\n"
        "    }\n"
        "    return acc ^ p;\n"
        "}\n"
        "int main(void) {\n"
        "    for (uint64_t n = 0; n <= 16; n++) {\n"
        "        uint64_t got = cmov_remat_shared(n, 100 + n, 7 + n * 3, 11 + n, 19 + n * 5, 23 + n * 7);\n"
        "        uint64_t exp = ref(n, 100 + n, 7 + n * 3, 11 + n, 19 + n * 5, 23 + n * 7);\n"
        "        if (got != exp) return (int)(n + 1);\n"
        "    }\n"
        "    return 0;\n"
        "}\n",
        encoding="utf-8",
    )
    exe = work / "shared_phi_cmov_run"
    link = run_cmd([cc, "-O2", str(c_src), str(obj), "-o", str(exe)], timeout=30)
    if link.returncode != 0:
        raise AssertionError(f"shared_phi_cmov_remat C link failed: rc={link.returncode}\n{link.stderr.decode('utf-8', 'replace')}")
    run = run_cmd([str(exe)], timeout=15)
    if run.returncode != 0:
        raise AssertionError(f"shared_phi_cmov_remat runtime check failed: rc={run.returncode}")
    print("  [ok] x86-64 shared OP_PHI CMOV rematerialization check passed", flush=True)


def check_outer_const_no_orphan_scratch_mark(compiler: Path, work: Path) -> None:
    """Audit #32: outer-const loop versioning must tombstone loop_mark (OP_SCRATCH_MARK)."""
    src = work / "outer_const_mark.dew"
    src.write_text(
        "pub fn sum_const_idx(a: &Array<U32>, n: U32) -> U32 {\n"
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
    res = run_cmd([str(compiler), "--target=x86_64", "--dump-ir", str(src)], timeout=30)
    if res.returncode != 0:
        raise AssertionError(f"outer_const_mark --dump-ir failed: rc={res.returncode}\n{res.stderr.decode('utf-8', 'replace')}")
    ir = res.stdout.decode("utf-8", "replace")
    if "scratch.mark" in ir and "scratch.restore" not in ir:
        raise AssertionError(f"outer-const loop versioning leaked an orphaned scratch.mark:\n{ir}")
    print("  [ok] outer-const loop versioning scratch.mark tombstone check passed", flush=True)


def check_release_debug_text_identity(
    compiler: Path,
    work: Path,
    *,
    cached_self_host: dict[str, bytes] | None = None,
) -> None:
    """PR-11: --opt=release --debug-info=full/line must emit byte-identical .text to --opt=release."""
    sources = [str(p) for p in self_host_sources()]
    cached = cached_self_host or {}
    base_bytes = cached.get("self_host x86_64 release")
    if base_bytes is None:
        base = run_cmd([str(compiler), "--target=x86_64", "--os=linux", "--opt=release", *sources], timeout=120)
        if base.returncode != 0:
            raise AssertionError(f"self_host release build failed: {base.stderr.decode('utf-8', 'replace')}")
        base_bytes = base.stdout
    base_text = extract_elf64_section(base_bytes, b".text")
    for mode in ("full", "line"):
        dbg_bytes = cached.get("self_host x86_64 release+debug-full") if mode == "full" else None
        if dbg_bytes is None:
            dbg = run_cmd(
                [str(compiler), "--target=x86_64", "--os=linux", "--opt=release", f"--debug-info={mode}", *sources],
                timeout=120,
            )
            if dbg.returncode != 0:
                raise AssertionError(f"self_host release --debug-info={mode} failed: {dbg.stderr.decode('utf-8', 'replace')}")
            dbg_bytes = dbg.stdout
        dbg_text = extract_elf64_section(dbg_bytes, b".text")
        if dbg_text != base_text:
            raise AssertionError(
                f"self_host x86_64 .text diverged for --debug-info={mode}: "
                f"none={len(base_text)}B vs {mode}={len(dbg_text)}B"
            )

    # Multi-feature fixture across x86_64, aarch64, riscv64
    fixture = work / "debug_text_identity.dew"
    fixture.write_text(
        "fn helper(x: U32, y: U32) -> U32 {\n"
        "    let sum = x + y;\n"
        "    if sum > 10u32 { sum * 3u32 - 1u32 } else { sum + 7u32 }\n"
        "}\n"
        "fn loop_work(a: &Array<U32>, n: U32) -> U32 {\n"
        "    var acc = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < n {\n"
        "        let v = a[i];\n"
        "        acc = acc + helper(v, i);\n"
        "        i = i + 1u32;\n"
        "    }\n"
        "    acc\n"
        "}\n"
        "pub fn main() -> I32 {\n"
        "    let a: Array<U32> = [1u32, 2u32, 3u32, 4u32, 5u32, 6u32, 7u32, 8u32];\n"
        "    let r = loop_work(&a, black_box(8u32));\n"
        "    if r == 0u32 { 1 } else { 0 }\n"
        "}\n",
        encoding="utf-8",
    )

    def _check_target(target: str) -> None:
        r0 = run_cmd([str(compiler), f"--target={target}", "--opt=release", str(fixture)], timeout=30)
        r1 = run_cmd([str(compiler), f"--target={target}", "--opt=release", "--debug-info=full", str(fixture)], timeout=30)
        if r0.returncode != 0 or r1.returncode != 0:
            raise AssertionError(f"debug_text_identity failed on {target}: rc0={r0.returncode}, rc1={r1.returncode}")
        t0 = extract_elf64_section(r0.stdout, b".text")
        t1 = extract_elf64_section(r1.stdout, b".text")
        if t0 != t1:
            raise AssertionError(f"fixture {target} .text diverged under --debug-info=full: {len(t0)}B vs {len(t1)}B")

    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
        futs = [pool.submit(_check_target, target) for target in ("x86_64", "aarch64", "riscv64")]
        for fut in futs:
            fut.result()
    print(f"  [ok] release --debug-info=full/line .text byte-identity check passed (self_host x86_64={len(base_text)}B + x86_64/aarch64/riscv64)", flush=True)


def check_wide_string_struct_verify_ir(compiler: Path, work: Path) -> None:
    """Verify --verify-ir accepts 64-bit String fields stored/loaded via OP_U32_LOW/HIGH/PAIR."""
    src = work / "wide_string_struct.dew"
    src.write_text(
        "struct S { s: String }\n"
        "pub fn main() -> U32 {\n"
        "    let x = S::{ s: \"hello\" };\n"
        "    x.s.len\n"
        "}\n",
        encoding="utf-8",
    )
    for target in ("x86_64", "aarch64", "riscv64"):
        res = run_cmd(
            [str(compiler), f"--target={target}", "--os=linux", "--verify-after-each-pass", str(src)],
            timeout=30,
        )
        if res.returncode != 0:
            raise AssertionError(
                f"wide_string_struct --verify-after-each-pass failed on {target}: rc={res.returncode}\n"
                f"{res.stderr.decode('utf-8', 'replace')}"
            )
    print("  [ok] 64-bit String struct field --verify-after-each-pass check passed (x86_64, aarch64, riscv64)", flush=True)


def check_thread_bool_no_orphan_block(compiler: Path, work: Path) -> None:
    """Regression (seed 120): native_thread_bool_branches must not orphan a branch target block."""
    src = work / "thread_bool_no_orphan.dew"
    src.write_text(
        "fn sdiv_i64(a: I64, b: I64) -> I64 {\n"
        "    if b == 0i64 || (a == (-9223372036854775808i64) && b == (-1i64)) { a ^ b } else { a / b }\n"
        "}\n"
        "fn work_fn(p: I64, flag: Bool) -> I64 {\n"
        "    let c = 5845660186323434159i64;\n"
        "    let x = sdiv_i64(p, c);\n"
        "    if flag { sdiv_i64(x, c) } else { x ^ 1i64 }\n"
        "}\n"
        "pub fn main() -> I32 {\n"
        "    let v = work_fn(black_box(10383i64), black_box(true));\n"
        "    if v == 0i64 { 0 } else { 1 }\n"
        "}\n",
        encoding="utf-8",
    )
    for target in ("x86_64", "aarch64", "riscv64"):
        res = run_cmd(
            [str(compiler), f"--target={target}", "--os=linux", "--opt=release", "--verify-after-each-pass", str(src)],
            timeout=30,
        )
        if res.returncode != 0:
            raise AssertionError(
                f"thread_bool_no_orphan --verify-after-each-pass failed on {target}: rc={res.returncode}\n"
                f"{res.stderr.decode('utf-8', 'replace')}"
            )
    print("  [ok] thread-branches orphan-block guard --verify-after-each-pass check passed (x86_64, aarch64, riscv64)", flush=True)


def check_wasm_dead_tee_consumer(compiler: Path, work: Path) -> None:
    """Regression (seed 139): immediate_tee_consumer must ignore dead rows (used == 0) in Wasm32."""
    wasmtime = shutil.which("wasmtime")
    if not wasmtime:
        return
    src = work / "wasm_dead_tee_consumer.dew"
    src.write_text(
        "freestanding;\n"
        "fn id_i32(x: I32) -> I32 { black_box(x) }\n"
        "export fn main() -> I32 {\n"
        "    let i0 = -id_i32(0i32);\n"
        "    let i1 = 1943152388i32 >> (i0 & 31i32);\n"
        "    if (i1 ^ i0) == 1943152388i32 { 0 } else { 1 }\n"
        "}\n",
        encoding="utf-8",
    )
    for opt in ("debug", "release"):
        out_wasm = work / f"wasm_dead_tee_{opt}.wasm"
        res = run_cmd(
            [str(compiler), "--target=wasm32-unknown", f"--opt={opt}", str(src)],
            timeout=30,
        )
        if res.returncode != 0 or not res.stdout.startswith(b"\x00asm"):
            raise AssertionError(
                f"wasm_dead_tee_consumer ({opt}) compile failed: rc={res.returncode}\n"
                f"{res.stderr.decode('utf-8', 'replace')}"
            )
        out_wasm.write_bytes(res.stdout)
        run = run_cmd([wasmtime, "-O", "memory-reservation=67108864", "-O", "memory-guard-size=0", "--invoke", "main", str(out_wasm)], timeout=15)
        out = run.stdout.decode("utf-8", "replace").strip()
        if run.returncode != 0 or out != "0":
            raise AssertionError(
                f"wasm_dead_tee_consumer ({opt}) wrong result under wasmtime: rc={run.returncode} out={out!r} "
                f"err={run.stderr.decode('utf-8', 'replace')!r}"
            )
    print("  [ok] Wasm32 immediate_tee_consumer dead-row regression check passed (debug, release)", flush=True)


def _resolve_optional_objdump() -> str | None:
    """Resolve LLVM_OBJDUMP/OBJDUMP or llvm-objdump; fail loudly on bad explicit env or missing tool in CI."""
    env_bin = os.environ.get("LLVM_OBJDUMP") or os.environ.get("OBJDUMP")
    if env_bin:
        resolved = shutil.which(env_bin) or (env_bin if Path(env_bin).is_file() else None)
        if resolved:
            return resolved
        raise AssertionError(f"LLVM_OBJDUMP/OBJDUMP={env_bin!r} not found")
    found = shutil.which("llvm-objdump")
    if found:
        return found
    if os.environ.get("CI"):
        raise AssertionError("llvm-objdump not found on PATH in CI (set LLVM_OBJDUMP or OBJDUMP)")
    return None


def _elf64_aarch64_func_words(data: bytes) -> dict[str, list[int]]:
    """Extract per-STT_FUNC .text 32-bit LE instruction words from an ELF64 AArch64 object."""
    if len(data) < 64 or data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise AssertionError("expected 64-bit little-endian ELF object")
    e_machine = int.from_bytes(data[18:20], "little")
    if e_machine != 183:  # EM_AARCH64
        raise AssertionError(f"expected EM_AARCH64 (183), got e_machine={e_machine}")
    text_bytes = extract_elf64_section(data, b".text")
    if not text_bytes or len(text_bytes) % 4 != 0:
        raise AssertionError(f"missing or misaligned .text section ({len(text_bytes)} bytes)")
    symtab = extract_elf64_section(data, b".symtab")
    strtab = extract_elf64_section(data, b".strtab")

    e_shoff = int.from_bytes(data[40:48], "little")
    e_shentsize = int.from_bytes(data[58:60], "little")
    e_shnum = int.from_bytes(data[60:62], "little")
    e_shstrndx = int.from_bytes(data[62:64], "little")
    shstr_hdr = e_shoff + e_shstrndx * e_shentsize
    shstr_off = int.from_bytes(data[shstr_hdr + 24 : shstr_hdr + 32], "little")
    shstr_size = int.from_bytes(data[shstr_hdr + 32 : shstr_hdr + 40], "little")
    shstr = data[shstr_off : shstr_off + shstr_size]
    text_idx = -1
    sym_entsize = 0
    for i in range(e_shnum):
        hdr = e_shoff + i * e_shentsize
        sh_name = int.from_bytes(data[hdr : hdr + 4], "little")
        if sh_name >= len(shstr):
            continue
        end = shstr.find(b"\x00", sh_name)
        name = shstr[sh_name:end] if end >= 0 else shstr[sh_name:]
        if name == b".text":
            text_idx = i
        elif name == b".symtab":
            sym_entsize = int.from_bytes(data[hdr + 56 : hdr + 64], "little")
    if text_idx < 0:
        raise AssertionError("ELF64 .text section index not found")
    if sym_entsize < 24 or len(symtab) < sym_entsize or len(symtab) % sym_entsize != 0:
        raise AssertionError(f"invalid ELF64 .symtab (size={len(symtab)}, entsize={sym_entsize})")

    all_words = list(struct.unpack(f"<{len(text_bytes) // 4}I", text_bytes))
    funcs: list[tuple[int, int, str]] = []
    for pos in range(0, len(symtab), sym_entsize):
        st_name, st_info, _other, st_shndx, st_value, st_size = struct.unpack_from("<IBBHQQ", symtab, pos)
        if st_shndx == text_idx and (st_info & 0xF) == 2 and st_name < len(strtab):  # STT_FUNC
            end = strtab.find(b"\x00", st_name)
            sym_name = (strtab[st_name:end] if end >= 0 else strtab[st_name:]).decode("utf-8", "replace")
            if sym_name:
                funcs.append((st_value, st_size, sym_name))
    funcs.sort(key=lambda item: item[0])
    by_sym: dict[str, list[int]] = {}
    for idx, (start, size, sym_name) in enumerate(funcs):
        end = start + size if size > 0 else (funcs[idx + 1][0] if idx + 1 < len(funcs) else len(text_bytes))
        if start % 4 != 0 or end % 4 != 0 or end > len(text_bytes) or end <= start:
            raise AssertionError(f"bad .text bounds for STT_FUNC {sym_name}: [{start}, {end})")
        by_sym[sym_name] = all_words[start // 4 : end // 4]
    return by_sym


def check_aarch64_win_va_arg(compiler: Path, work: Path) -> None:
    """Regression: Windows ARM64 OP_VA_ARG must emit add x17, x16, #8 (0x91002211), not add x17, x8, #8."""
    ldr_x16_x0 = 0xF9400010        # ldr x16, [x0]
    add_x17_x16_8 = 0x91002211     # add x17, x16, #8
    bad_add_x17_x8_8 = 0x91002111  # add x17, x8, #8 (buggy Rn=8)
    str_x17_x0 = 0xF9000011        # str x17, [x0]
    mov_x0_x16 = 0xAA1003E0        # mov x0, x16
    add_w17_w16_8 = 0x11002211     # add w17, w16, #8 (Linux AAPCS64 GP va_arg)
    add_w17_w16_16 = 0x11004211    # add w17, w16, #16 (Linux AAPCS64 FP va_arg)
    add_x17_x0_8 = 0x91002011      # add x17, x0, #8 (Linux AAPCS64 stack va_arg)

    dew_src = work / "aarch64_win_va_arg.dew"
    dew_src.write_text(
        "#repr(C)\n"
        "struct VaListBuf { w0: U64; w1: U64; w2: U64; w3: U64; }\n"
        "export fn sum2(tag: I32, ...) -> I32 {\n"
        "    var ap: VaListBuf = zeroed;\n"
        "    unsafe { va_start(addr_of_mut(ap)); }\n"
        "    let a = unsafe { va_arg::<I32>(addr_of_mut(ap)) };\n"
        "    let b = unsafe { va_arg::<I32>(addr_of_mut(ap)) };\n"
        "    unsafe { va_end(addr_of_mut(ap)); }\n"
        "    a + b\n"
        "}\n"
        "export fn sum_mixed(tag: I32, ...) -> I32 {\n"
        "    var ap: VaListBuf = zeroed;\n"
        "    var ap2: VaListBuf = zeroed;\n"
        "    unsafe { va_start(addr_of_mut(ap)); }\n"
        "    unsafe { va_copy(addr_of_mut(ap2), addr_of_mut(ap)); }\n"
        "    let a = unsafe { va_arg::<I32>(addr_of_mut(ap)) };\n"
        "    let d = unsafe { va_arg::<F64>(addr_of_mut(ap)) };\n"
        "    let a2 = unsafe { va_arg::<I32>(addr_of_mut(ap2)) };\n"
        "    unsafe { va_end(addr_of_mut(ap2)); }\n"
        "    unsafe { va_end(addr_of_mut(ap)); }\n"
        "    if d > 0.0f64 { a + a2 } else { a - a2 }\n"
        "}\n",
        encoding="utf-8",
    )
    c_src = work / "aarch64_win_va_arg.c"
    c_src.write_text(
        "typedef char *my_va_list;\n"
        "int sum2(int tag, ...) {\n"
        "    my_va_list ap;\n"
        "    __builtin_va_start(ap, tag);\n"
        "    int a = __builtin_va_arg(ap, int);\n"
        "    int b = __builtin_va_arg(ap, int);\n"
        "    __builtin_va_end(ap);\n"
        "    return a + b;\n"
        "}\n"
        "double sum_mixed(int tag, ...) {\n"
        "    my_va_list ap, ap2;\n"
        "    __builtin_va_start(ap, tag);\n"
        "    __builtin_va_copy(ap2, ap);\n"
        "    int a = __builtin_va_arg(ap, int);\n"
        "    double d = __builtin_va_arg(ap, double);\n"
        "    int a2 = __builtin_va_arg(ap2, int);\n"
        "    __builtin_va_end(ap2);\n"
        "    __builtin_va_end(ap);\n"
        "    return d + (double)(a + a2);\n"
        "}\n",
        encoding="utf-8",
    )

    objdump = _resolve_optional_objdump()
    dewdis = ROOT / "build" / "dewdis"
    dewdis_bin = str(dewdis) if dewdis.is_file() else None
    expected_counts = {"dw_sum2": 2, "dw_sum_mixed": 3}

    # Note: `-g` is passed because PLATFORM_FLAG_WIN_ABI (which enables arm_win)
    # is currently gated on `-g` in runtime/driver/options.dew:1277 (tracked separately in #299).
    for lang, src in (("dew", dew_src), ("c", c_src)):
        for opt in ("release", "debug"):
            opt_label = f"--opt={opt} -g"
            res = run_cmd(
                [
                    str(compiler), "--target=aarch64", "--os=windows",
                    f"--opt={opt}", "-g", "--verify-after-each-pass", "--verify-clobber",
                    str(src),
                ],
                timeout=30,
            )
            if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF"):
                raise AssertionError(
                    f"aarch64_win_va_arg ({lang} {opt_label}) compile failed: rc={res.returncode}\n"
                    f"{res.stderr.decode('utf-8', 'replace')}"
                )
            by_sym = _elf64_aarch64_func_words(res.stdout)
            for sym, count in expected_counts.items():
                if sym not in by_sym:
                    raise AssertionError(f"aarch64_win_va_arg ({lang} {opt_label}): missing {sym} in {sorted(by_sym)}")
                words = by_sym[sym]
                if bad_add_x17_x8_8 in words:
                    raise AssertionError(
                        f"aarch64_win_va_arg ({lang} {opt_label}) {sym}: emitted buggy add x17, x8, #8 (0x91002111)"
                    )
                got = words.count(add_x17_x16_8)
                if got != count:
                    raise AssertionError(
                        f"aarch64_win_va_arg ({lang} {opt_label}) {sym}: expected {count}x 0x91002211, got {got}"
                    )
                seq = [w for w in words if w in (ldr_x16_x0, add_x17_x16_8, str_x17_x0, mov_x0_x16)]
                want_seq = [ldr_x16_x0, add_x17_x16_8, str_x17_x0, mov_x0_x16] * count
                if seq != want_seq:
                    raise AssertionError(
                        f"aarch64_win_va_arg ({lang} {opt_label}) {sym}: unexpected va_arg sequence:\n"
                        f"  got:  {[f'0x{w:08x}' for w in seq]}\n"
                        f"  want: {[f'0x{w:08x}' for w in want_seq]}"
                    )

            obj = work / f"aarch64_win_va_arg_{lang}_{opt}.o"
            obj.write_bytes(res.stdout)
            total_expected = sum(expected_counts.values())
            if objdump:
                dis = subprocess.check_output((objdump, "-d", str(obj)), text=True, timeout=30)
                good_hits = re.findall(r"\b91002211\b.*\badd\s+x17,\s*x16,\s*#(?:0x8|8)\b", dis, re.IGNORECASE)
                bad_hits = re.findall(r"\b91002111\b|\badd\s+x17,\s*x8,\s*#(?:0x8|8)\b", dis, re.IGNORECASE)
                if bad_hits or len(good_hits) != total_expected:
                    raise AssertionError(
                        f"aarch64_win_va_arg ({lang} {opt_label}) objdump mismatch: "
                        f"good={len(good_hits)} bad={len(bad_hits)}\n{dis}"
                    )
            if dewdis_bin:
                dis = subprocess.check_output((dewdis_bin, str(obj)), text=True, timeout=30)
                good_hits = re.findall(r"\badd\s+x17,\s*x16,\s*#(?:0x8|8)\b", dis, re.IGNORECASE)
                bad_hits = re.findall(r"\badd\s+x17,\s*x8,\s*#(?:0x8|8)\b", dis, re.IGNORECASE)
                if bad_hits or len(good_hits) != total_expected:
                    raise AssertionError(
                        f"aarch64_win_va_arg ({lang} {opt_label}) dewdis mismatch: "
                        f"good={len(good_hits)} bad={len(bad_hits)}\n{dis}"
                    )

    # Confirm Linux AArch64 AAPCS64 va_arg codegen remains unaffected.
    lin_res = run_cmd(
        [
            str(compiler), "--target=aarch64", "--os=linux",
            "--opt=release", "-g", "--verify-after-each-pass", "--verify-clobber",
            str(dew_src),
        ],
        timeout=30,
    )
    if lin_res.returncode != 0 or not lin_res.stdout.startswith(b"\x7fELF"):
        raise AssertionError(
            f"aarch64_win_va_arg (linux --opt=release -g) compile failed: rc={lin_res.returncode}\n"
            f"{lin_res.stderr.decode('utf-8', 'replace')}"
        )
    lin_syms = _elf64_aarch64_func_words(lin_res.stdout)
    for sym in ("dw_sum2", "dw_sum_mixed"):
        if sym not in lin_syms:
            raise AssertionError(f"aarch64_win_va_arg (linux --opt=release -g): missing {sym} in {sorted(lin_syms)}")
        words = lin_syms[sym]
        if bad_add_x17_x8_8 in words or add_x17_x16_8 in words:
            raise AssertionError(f"aarch64_win_va_arg (linux --opt=release -g) {sym}: unexpected Windows va_arg add")
    if lin_syms["dw_sum2"].count(add_w17_w16_8) != 2 or lin_syms["dw_sum2"].count(add_x17_x0_8) != 2:
        raise AssertionError("aarch64_win_va_arg (linux --opt=release -g) dw_sum2: unexpected AAPCS64 va_arg counts")
    if (
        lin_syms["dw_sum_mixed"].count(add_w17_w16_8) != 2
        or lin_syms["dw_sum_mixed"].count(add_w17_w16_16) != 1
        or lin_syms["dw_sum_mixed"].count(add_x17_x0_8) != 3
    ):
        raise AssertionError("aarch64_win_va_arg (linux --opt=release -g) dw_sum_mixed: unexpected AAPCS64 va_arg counts")
    print(
        "  [ok] Windows ARM64 OP_VA_ARG encoding & schedule regression check passed "
        "(--opt=release -g / --opt=debug -g for Dew & C + Linux ARM64 AAPCS64 intact)",
        flush=True,
    )


def check_aarch64_bitnot_shifted_fusion(compiler: Path, work: Path) -> None:
    """Regression (seed 621): AArch64 shifted-ALU fusion must not override rv_bitnot_info (eon/bic/orn)."""
    src = work / "aarch64_bitnot_shift.dew"
    src.write_text(
        "export fn compute(i0: I32, i1: I32) -> I32 {\n"
        "    (((-1i32) ^ i1) ^ (i0 << 9i32))\n"
        "}\n"
        "pub fn main() -> I32 {\n"
        "    let got = compute(black_box(1i32), black_box(0x7fff0001i32));\n"
        "    let want = ((-1i32) ^ 0x7fff0001i32) ^ (1i32 << 9i32);\n"
        "    if got == want { 0 } else { 1 }\n"
        "}\n",
        encoding="utf-8",
    )
    obj = work / "aarch64_bitnot_shift.o"
    res = run_cmd(
        [str(compiler), "--target=aarch64", "--os=linux", "--opt=release", "--verify-after-each-pass", str(src)],
        timeout=30,
    )
    if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF"):
        raise AssertionError(
            f"aarch64_bitnot_shift compile failed: rc={res.returncode}\n"
            f"{res.stderr.decode('utf-8', 'replace')}"
        )
    obj.write_bytes(res.stdout)
    objdump = shutil.which("llvm-objdump")
    if objdump:
        dis = subprocess.check_output((objdump, "-d", str(obj)), text=True, timeout=30)
        marker = "<dw_compute>:"
        start = dis.find(marker)
        if start < 0:
            raise AssertionError(f"missing {marker} in aarch64 disassembly")
        end = dis.find("\n\n", start)
        fn_dis = dis[start:] if end < 0 else dis[start:end]
        if "\teon\t" not in fn_dis:
            raise AssertionError(f"expected `eon` in AArch64 dw_compute disassembly:\n{fn_dis}")
    qemu = shutil.which("qemu-aarch64-static") or shutil.which("qemu-aarch64")
    if qemu:
        from native_link import dewlink_command
        exe = work / "aarch64_bitnot_shift"
        link = run_cmd(dewlink_command("linux-aarch64", obj, exe, "--compiler", compiler), timeout=30)
        if link.returncode != 0:
            raise AssertionError(f"linking aarch64_bitnot_shift failed:\n{link.stderr.decode('utf-8', 'replace')}")
        run = run_cmd([qemu, str(exe)], timeout=15)
        if run.returncode != 0:
            raise AssertionError(f"aarch64_bitnot_shift wrong runtime result under QEMU: rc={run.returncode}")
    print("  [ok] AArch64 bitnot vs shifted-ALU fusion regression check passed", flush=True)


def check_aarch64_2phi_cmov_forwarded_pred(compiler: Path, work: Path) -> None:
    """Regression (seed 865): arm_try_cmov_two_phi_diamond must not clobber a forwarded pred in w0."""
    src = work / "aarch64_2phi_fwd_pred.dew"
    src.write_text(
        "export fn f_wide(a0: I32, a1: I64, a2: U32, a3: U64, a4: F64, a5: Bool, a6: I32, a7: U64, a8: I64, a9: U32) -> U64 {\n"
        "    var i0 = a0 + a6;\n"
        "    let u0 = a2 + a9;\n"
        "    var u1 = a2 ^ a9;\n"
        "    let b1 = (a9 & 1u32) == 0u32;\n"
        "    if (b1 || false) {\n"
        "        let _ = a5;\n"
        "    } else {\n"
        "        u1 = 730u32 ^ u0;\n"
        "        i0 = i32_from_i64_trunc(-7164225153033700219i64);\n"
        "    }\n"
        "    u64_from_u32(u32_from_i32_bits(i0)) ^ (u64_from_u32(u1) << 32u64) ^ a3 ^ a7 ^ u64_from_i64_bits(a1 ^ a8) ^ u64_from_u32(if a4 > 0.0 { 1u32 } else { 0u32 })\n"
        "}\n"
        "pub fn main() -> I32 {\n"
        "    let got = f_wide(black_box(10i32), 0i64, black_box(5u32), 0u64, 0.0, false, black_box(20i32), 0u64, 0i64, black_box(3u32));\n"
        "    let want_i0 = u32_from_i32_bits(i32_from_i64_trunc(-7164225153033700219i64));\n"
        "    let want_u1 = 730u32 ^ (5u32 + 3u32);\n"
        "    let want = u64_from_u32(want_i0) ^ (u64_from_u32(want_u1) << 32u64);\n"
        "    if got == want { 0 } else { 1 }\n"
        "}\n",
        encoding="utf-8",
    )
    obj = work / "aarch64_2phi_fwd_pred.o"
    res = run_cmd(
        [str(compiler), "--target=aarch64", "--os=linux", "--opt=release", "--verify-after-each-pass", str(src)],
        timeout=30,
    )
    if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF"):
        raise AssertionError(
            f"aarch64_2phi_fwd_pred compile failed: rc={res.returncode}\n"
            f"{res.stderr.decode('utf-8', 'replace')}"
        )
    obj.write_bytes(res.stdout)
    qemu = shutil.which("qemu-aarch64-static") or shutil.which("qemu-aarch64")
    if qemu:
        from native_link import dewlink_command
        exe = work / "aarch64_2phi_fwd_pred"
        link = run_cmd(dewlink_command("linux-aarch64", obj, exe, "--compiler", compiler), timeout=30)
        if link.returncode != 0:
            raise AssertionError(f"linking aarch64_2phi_fwd_pred failed:\n{link.stderr.decode('utf-8', 'replace')}")
        run = run_cmd([qemu, str(exe)], timeout=15)
        if run.returncode != 0:
            raise AssertionError(f"aarch64_2phi_fwd_pred wrong runtime result under QEMU: rc={run.returncode}")
    print("  [ok] AArch64 2-phi CSEL diamond forwarded-predicate regression check passed", flush=True)


def check_rv64_select_same_arm(compiler: Path, work: Path) -> None:
    """Regression (seed 1011): RV64 FP/GP OP_SELECT must not emit a +8 branch over an elided self-copy."""
    src = work / "rv64_select_same_arm.dew"
    src.write_text(
        "fn pick<t>(c: Bool, a: t, b: t) -> t { if c { a } else { b } }\n"
        "export fn check_sel(b0: Bool, b1: Bool, x: F64) -> U32 {\n"
        "    var f = x;\n"
        "    var out = 0u32;\n"
        "    var i = 0u32;\n"
        "    while i < 2u32 {\n"
        "        i = i + 1u32;\n"
        "        f = pick(b0 && true, if false { -1.0 } else { f }, f);\n"
        "        if b1 { out = out + 10u32; } else { out = out + 1u32; }\n"
        "    }\n"
        "    if f == x { out } else { 999u32 }\n"
        "}\n"
        "pub fn main() -> I32 {\n"
        "    if check_sel(black_box(true), black_box(false), black_box(1.5)) == 2u32 { 0 } else { 1 }\n"
        "}\n",
        encoding="utf-8",
    )
    obj = work / "rv64_select_same_arm.o"
    res = run_cmd(
        [str(compiler), "--target=riscv64", "--os=linux", "--opt=release", "--verify-after-each-pass", str(src)],
        timeout=30,
    )
    if res.returncode != 0 or not res.stdout.startswith(b"\x7fELF"):
        raise AssertionError(
            f"rv64_select_same_arm compile failed: rc={res.returncode}\n"
            f"{res.stderr.decode('utf-8', 'replace')}"
        )
    obj.write_bytes(res.stdout)
    qemu = shutil.which("qemu-riscv64-static") or shutil.which("qemu-riscv64")
    if qemu:
        from native_link import dewlink_command
        exe = work / "rv64_select_same_arm"
        link = run_cmd(dewlink_command("linux-riscv64", obj, exe, "--compiler", compiler), timeout=30)
        if link.returncode != 0:
            raise AssertionError(f"linking rv64_select_same_arm failed:\n{link.stderr.decode('utf-8', 'replace')}")
        run = run_cmd([qemu, str(exe)], timeout=15)
        if run.returncode != 0:
            raise AssertionError(f"rv64_select_same_arm wrong runtime result under QEMU: rc={run.returncode}")
    print("  [ok] RV64 identical-arm OP_SELECT regression check passed", flush=True)


def check_audit10x_compiler_regressions(compiler: Path, work: Path) -> None:
    """Regressions from the 10x audit: #1 (BCE Proof 1b n==0), #5 (addr_of task),
    #6 (peel_unrolled_prefix 2-row fold), and #8 (OP_BYTES_LITERAL-only Wasm data)."""
    from native_link import dewlink_command

    # #1 (Critical): arr[(x + i) & (n - 1)] with n == 0 must NOT elide bounds check (must trap 70).
    for name, body in (
        (
            "audit10x_oob_param",
            "pub fn oob_loop(arr: &Array<U32>, n: U32, x: U32) -> U32 {\n"
            "    guard arr.length < 1 return 0;\n"
            "    guard n > arr.length return 0;\n"
            "    var acc = arr[0];\n"
            "    var i: U32 = 0;\n"
            "    while i < 4 { acc = acc + arr[(x + i) & (n - 1)]; i = i + 1; }\n"
            "    acc\n"
            "}\n"
            "pub fn main() -> I32 {\n"
            "    let a: Array<U32> = [11u32, 22u32];\n"
            "    if oob_loop(&a, black_box(0u32), black_box(2u32)) == 123456789u32 { 1 } else { 0 }\n"
            "}\n",
        ),
        (
            "audit10x_oob_sub",
            "pub fn oob_loop2(arr: &Array<U32>, x: U32) -> U32 {\n"
            "    guard arr.length < 2 return 0;\n"
            "    let n = arr.length - 2;\n"
            "    var acc = arr[0];\n"
            "    var i: U32 = 0;\n"
            "    while i < 4 { acc = acc + arr[(x + i) & (n - 1)]; i = i + 1; }\n"
            "    acc\n"
            "}\n"
            "pub fn main() -> I32 {\n"
            "    let a: Array<U32> = [11u32, 22u32];\n"
            "    if oob_loop2(&a, black_box(2u32)) == 123456789u32 { 1 } else { 0 }\n"
            "}\n",
        ),
    ):
        src = work / f"{name}.dew"
        obj = work / f"{name}.o"
        exe = work / name
        src.write_text(body, encoding="utf-8")
        res = run_cmd([str(compiler), "--target=x86_64", "--os=linux", "--opt=release", "--verify-ir", str(src)], timeout=30)
        if res.returncode != 0:
            raise AssertionError(f"{name} compile failed:\n{res.stderr.decode('utf-8', 'replace')}")
        obj.write_bytes(res.stdout)
        link = run_cmd(dewlink_command("linux-x86_64", obj, exe, "--compiler", compiler), timeout=30)
        if link.returncode != 0:
            raise AssertionError(f"{name} link failed:\n{link.stderr.decode('utf-8', 'replace')}")
        run = run_cmd([str(exe)], timeout=15)
        if run.returncode != 70:
            raise AssertionError(f"{name} failed to trap OOB (rc={run.returncode}, expected 70)")

    # #5 (High): addr_of / addr_of_mut on spawn task bindings must be rejected at compile time.
    for expr in ("addr_of_mut(t)", "addr_of(t)"):
        src = work / f"audit10x_{expr.split('(')[0]}.dew"
        src.write_text(
            "fn work(x: U32) -> U32 { x + 1 }\n"
            "pub fn main() -> I32 {\n"
            "    let t = spawn work(41u32);\n"
            f"    let p = {expr};\n"
            "    if p != 0usize { 0 } else { 1 }\n"
            "}\n",
            encoding="utf-8",
        )
        res = run_cmd([str(compiler), "--target=x86_64", "--os=linux", str(src)], timeout=30)
        if res.returncode == 0:
            raise AssertionError(f"{expr} on spawn task unexpectedly compiled cleanly")

    # #6 (High): peel_unrolled_prefix 2-row folded add must pass --verify-after-each-pass and return 82.
    peel_src = work / "audit10x_peel.dew"
    peel_obj = work / "audit10x_peel.o"
    peel_exe = work / "audit10x_peel"
    peel_src.write_text(
        "pub fn f(x: U32) -> U32 {\n"
        "    var s: U32 = x;\n"
        "    var i: U32 = 1;\n"
        "    while i < 10 { s = s + 3; s = s + i; i = i + 1; }\n"
        "    s\n"
        "}\n"
        "pub fn main() -> I32 { if f(black_box(10u32)) == 82u32 { 0 } else { 1 } }\n",
        encoding="utf-8",
    )
    res = run_cmd([str(compiler), "--target=x86_64", "--os=linux", "--opt=release", "--verify-after-each-pass", str(peel_src)], timeout=30)
    if res.returncode != 0:
        raise AssertionError(f"audit10x_peel compile failed:\n{res.stderr.decode('utf-8', 'replace')}")
    peel_obj.write_bytes(res.stdout)
    link = run_cmd(dewlink_command("linux-x86_64", peel_obj, peel_exe, "--compiler", compiler), timeout=30)
    if link.returncode != 0:
        raise AssertionError(f"audit10x_peel link failed:\n{link.stderr.decode('utf-8', 'replace')}")
    run = run_cmd([str(peel_exe)], timeout=15)
    if run.returncode != 0:
        raise AssertionError(f"audit10x_peel wrong runtime result: rc={run.returncode}")

    # #8 (High): OP_BYTES_LITERAL-only checked Wasm must emit Section 11 (data segment).
    wasm_src = work / "audit10x_wasm_lit.dew"
    wasm_src.write_text('pub fn get_lit() -> String { "hello" }\npub fn main() -> I32 { let _ = get_lit(); 0 }\n', encoding="utf-8")
    res = run_cmd([str(compiler), "--target=wasm32-unknown", "--os=unknown", str(wasm_src)], timeout=30)
    if res.returncode != 0 or not res.stdout.startswith(b"\x00asm"):
        raise AssertionError(f"audit10x_wasm_lit compile failed:\n{res.stderr.decode('utf-8', 'replace')}")
    wb = res.stdout
    wi = 8
    sec_ids = []
    while wi < len(wb):
        sid = wb[wi]
        wi += 1
        sz = 0
        sh = 0
        while True:
            v = wb[wi]
            wi += 1
            sz |= (v & 0x7F) << sh
            sh += 7
            if not (v & 0x80):
                break
        sec_ids.append(sid)
        wi += sz
    if 11 not in sec_ids:
        raise AssertionError(f"audit10x_wasm_lit missing data section (sections={sec_ids})")

    # Wave B/C (#7, #20, #21, #31):
    # - #21: 64-bit sh_tab CSE must distinguish constants differing in upper 32 bits!
    # - #31: Linux checked runtime --stats on non-compiler-host binary must exit 0 (no OOB PJIT munmap trap 70)!
    bc_src = work / "audit_wave_bc_reg.dew"
    bc_obj = work / "audit_wave_bc_reg.o"
    bc_exe = work / "audit_wave_bc_reg"
    bc_src.write_text(
        "fn sh_tab_hi32_cse(x: U64) -> U64 {\n"
        "    let a = (x + 0x0000_0001_0000_0004u64) << 1u64;\n"
        "    let b = (x + 0x0000_0000_0000_0004u64) << 1u64;\n"
        "    a - b\n"
        "}\n"
        "pub fn main() -> I32 {\n"
        "    let d = sh_tab_hi32_cse(black_box(7u64));\n"
        "    if d != 0x0000_0002_0000_0000u64 { return 3; }\n"
        "    0\n"
        "}\n",
        encoding="utf-8",
    )
    res = run_cmd([str(compiler), "--target=x86_64", "--os=linux", "--opt=release", "--verify-after-each-pass", str(bc_src)], timeout=30)
    if res.returncode != 0:
        raise AssertionError(f"audit_wave_bc_reg compile failed:\n{res.stderr.decode('utf-8', 'replace')}")
    bc_obj.write_bytes(res.stdout)
    link = run_cmd(dewlink_command("linux-x86_64", bc_obj, bc_exe, "--compiler", compiler), timeout=30)
    if link.returncode != 0:
        raise AssertionError(f"audit_wave_bc_reg link failed:\n{link.stderr.decode('utf-8', 'replace')}")
    run_bc = run_cmd([str(bc_exe)], timeout=15)
    if run_bc.returncode != 0:
        raise AssertionError(f"audit_wave_bc_reg failed (rc={run_bc.returncode}, expected 0)")
    run_stats = run_cmd([str(bc_exe), "--stats"], timeout=15)
    if run_stats.returncode != 0:
        raise AssertionError(f"audit_wave_bc_reg --stats failed (rc={run_stats.returncode}, expected 0 — #31 regression)")

    # - #7: negative long long -> unsigned long long -> double must stay positive (~1.844e19), never -1.0!
    # - #20: 64-bit C99 enum constant must preserve all 64 bits at runtime (matching _Static_assert)!
    c_src = work / "audit_wave_bc_c99.c"
    c_obj = work / "audit_wave_bc_c99.o"
    c_exe = work / "audit_wave_bc_c99"
    c_src.write_text(
        "enum BigEnum { BIG_U64 = 0x100000001ULL };\n"
        "_Static_assert(BIG_U64 == 0x100000001ULL, \"64-bit enum const\");\n"
        "double neg_i64_to_u64_f64(long long x) {\n"
        "    unsigned long long u = (unsigned long long)x;\n"
        "    return (double)u;\n"
        "}\n"
        "int main(void) {\n"
        "    volatile long long v = -1LL;\n"
        "    double f = neg_i64_to_u64_f64(v);\n"
        "    if (f < 1.0e18) return 2;\n"
        "    unsigned long long e = (unsigned long long)BIG_U64;\n"
        "    if (e != 0x100000001ULL) return 3;\n"
        "    return 0;\n"
        "}\n",
        encoding="utf-8",
    )
    res_c = run_cmd([str(compiler), "--target=x86_64", "--os=linux", "--opt=release", "--verify-after-each-pass", str(c_src)], timeout=30)
    if res_c.returncode != 0:
        raise AssertionError(f"audit_wave_bc_c99 compile failed:\n{res_c.stderr.decode('utf-8', 'replace')}")
    c_obj.write_bytes(res_c.stdout)
    link_c = run_cmd(dewlink_command("linux-x86_64", c_obj, c_exe, "--compiler", compiler), timeout=30)
    if link_c.returncode != 0:
        raise AssertionError(f"audit_wave_bc_c99 link failed:\n{link_c.stderr.decode('utf-8', 'replace')}")
    run_c = run_cmd([str(c_exe)], timeout=15)
    if run_c.returncode != 0:
        raise AssertionError(f"audit_wave_bc_c99 failed (rc={run_c.returncode}, expected 0 — #7/#20 regression)")

    print("  [ok] 10x audit compiler regression checks passed (#1, #5, #6, #7, #8, #20, #21, #31)", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify --verify-ir SSA verifier and capacity guards.")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Tier 0 fast mode: check x86_64 release + release/debug-full + wasm32-wasi self_host parity and all unit/regression checks (skip aarch64/riscv64/debug full self_host rebuilds and PR #95 compiler re-bootstrap)",
    )
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    if not compiler.is_file():
        raise SystemExit(f"missing compiler: {compiler}")

    print(f"Running --verify-ir & capacity-guard checks with {compiler}", flush=True)
    with tempfile.TemporaryDirectory(prefix="verify-ir-", dir=ROOT / "build") as tmp:
        work = Path(tmp)
        cached_self_host = check_positive_self_host(compiler, fast=args.fast)
        check_positive_fixtures(compiler, fast=args.fast)

        sub_checks: list[tuple[str, object]] = [
            ("synthetic", lambda d: check_synthetic_unit_tests(compiler, d)),
            ("capacity", lambda d: check_capacity_overflows(compiler, d)),
            ("indirect_call", lambda d: check_indirect_call_no_hoist(compiler, d)),
            ("indirect_bounds_tidx", lambda d: check_indirect_call_bounds_and_tape_index(compiler, d)),
            ("loop_version", lambda d: check_loop_version_soundness(compiler, d)),
            ("phi_zext", lambda d: check_phi_zext_dirty_upper32(compiler, d)),
            ("shared_phi_cmov_remat", lambda d: check_x86_shared_phi_cmov_remat(compiler, d)),
            ("outer_const", lambda d: check_outer_const_no_orphan_scratch_mark(compiler, d)),
            ("debug_text_id", lambda d: check_release_debug_text_identity(compiler, d, cached_self_host=cached_self_host)),
            ("wide_string", lambda d: check_wide_string_struct_verify_ir(compiler, d)),
            ("thread_bool", lambda d: check_thread_bool_no_orphan_block(compiler, d)),
            ("wasm_tee", lambda d: check_wasm_dead_tee_consumer(compiler, d)),
            ("aarch64_win_va_arg", lambda d: check_aarch64_win_va_arg(compiler, d)),
            ("aarch64_bitnot", lambda d: check_aarch64_bitnot_shifted_fusion(compiler, d)),
            ("aarch64_cmov", lambda d: check_aarch64_2phi_cmov_forwarded_pred(compiler, d)),
            ("rv64_select", lambda d: check_rv64_select_same_arm(compiler, d)),
            ("audit10x", lambda d: check_audit10x_compiler_regressions(compiler, d)),
        ]
        if not args.fast:
            sub_checks.insert(1, ("pr95_fault", lambda d: check_e2e_pr95_fault_injection(compiler, d)))

        workers = min(6, os.cpu_count() or 2)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = []
            for name, fn in sub_checks:
                sub_dir = work / f"sub_{name}"
                sub_dir.mkdir(parents=True, exist_ok=True)
                futs.append(pool.submit(fn, sub_dir))
            for fut in futs:
                fut.result()

    print("All --verify-ir & capacity-guard checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
