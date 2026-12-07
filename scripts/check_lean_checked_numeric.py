#!/usr/bin/env python3
"""Bind `proofs/Dewdrop/CheckedNumeric.lean` to the compiled `runtime/checked/numeric.dew`."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def _find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "proofs").is_dir() and (parent / "runtime" / "checked").is_dir():
            return parent
    return here.parents[1]


ROOT = _find_repo_root()
UNIT_DEW = ROOT / "runtime" / "foundation" / "unit.dew"
NUMERIC_DEW = ROOT / "runtime" / "checked" / "numeric.dew"

U32_MAX = 0xFFFFFFFF
INT32_MAX = 0x7FFFFFFF
INT32_MIN = 0x80000000

U64_MAX = 0xFFFFFFFFFFFFFFFF
INT64_MAX = 0x7FFFFFFFFFFFFFFF
INT64_MIN = 0x8000000000000000


def u32(value: int) -> int:
    return value & U32_MAX


def u64(value: int) -> int:
    return value & U64_MAX


def wasm_i32_arg(value: int) -> str:
    bits = u32(value)
    signed = bits - (1 << 32) if bits >= (1 << 31) else bits
    return str(signed)


def wasm_i64_arg(value: int) -> str:
    bits = u64(value)
    signed = bits - (1 << 64) if bits >= (1 << 63) else bits
    return str(signed)


# Minimal freestanding harness compiled directly alongside the unmodified
# `runtime/foundation/unit.dew` and `runtime/checked/numeric.dew`.
# `checked_trap` records the first trap reason and trap count in linear memory
# so both exact return values and exact trap codes are observed from Wasmtime.
HARNESS_DEW = """\
extern "dew.raw" {
    fn load32_at(at: U32) -> U32 = "load32";
    fn store32_at(at: U32, value: U32) -> Unit = "store32";
    fn grow_mem(pages: U32) -> U32 = "memory_grow";
    fn machine_trap() -> Unit = "hardware_trap";
}

fn checked_trap(reason: U32) -> Unit {
    let count = load32_at(0);
    if count == 0 {
        store32_at(4, reason);
    }
    store32_at(0, count + 1);
}

fn init_trap_state() -> Unit {
    let prev = grow_mem(1);
    if prev == 4294967295u32 { machine_trap(); }
    store32_at(0, 0);
    store32_at(4, 0);
}

fn pack_u32_outcome(value: U32) -> U64 {
    let count = load32_at(0);
    if count == 0 {
        u32_pair(value, 0)
    } else {
        u32_pair(load32_at(4), count)
    }
}

export fn probe_div(left: U32, right: U32, signed: U32) -> U64 {
    init_trap_state();
    pack_u32_outcome(dd_div(left, right, signed))
}

export fn probe_rem(left: U32, right: U32, signed: U32) -> U64 {
    init_trap_state();
    pack_u32_outcome(dd_rem(left, right, signed))
}

export fn probe_power(base: U32, exponent: U32, signed: U32) -> U64 {
    init_trap_state();
    pack_u32_outcome(dd_power(base, exponent, signed))
}

export fn probe_power64_status(base: U64, exponent: U64, signed: U32) -> U64 {
    init_trap_state();
    let _ = dd_power64(base, exponent, signed);
    u32_pair(load32_at(4), load32_at(0))
}

export fn probe_power64_value(base: U64, exponent: U64, signed: U32) -> U64 {
    init_trap_state();
    let result = dd_power64(base, exponent, signed);
    if load32_at(0) != 0 { machine_trap(); }
    result
}

export fn probe_numeric_trap(reason: U32) -> U64 {
    init_trap_state();
    pack_u32_outcome(dd_numeric_trap(reason))
}

export fn probe_assert(ok: U32) -> U64 {
    init_trap_state();
    pack_u32_outcome(dd_assert(ok))
}
"""


@dataclass(frozen=True)
class Outcome:
    kind: str  # "ok" or "trap"
    value: int

    def lean_term(self) -> str:
        if self.kind == "ok":
            return f".ok {self.value}"
        if self.kind == "trap":
            return f".trap {self.value}"
        raise ValueError(f"unknown outcome kind: {self.kind!r}")


DIV_CASES = [
    # Unsigned normal & boundaries
    ("u_normal", 10, 3, 0),
    ("u_exact", 42, 7, 0),
    ("u_zero_lhs", 0, 5, 0),
    ("u_lt", 7, 10, 0),
    ("u_max_by_2", U32_MAX, 2, 0),
    ("u_max_by_msb", U32_MAX, INT32_MIN, 0),
    ("u_max_by_3", U32_MAX - 1, 3, 0),
    ("u_msb_by_max_no_trap", INT32_MIN, U32_MAX, 0),
    ("u_msb_by_msb", INT32_MIN, INT32_MIN, 0),
    # Unsigned divide-by-zero traps (code 34)
    ("u_div_zero", 10, 0, 0),
    ("u_zero_div_zero", 0, 0, 0),
    ("u_msb_div_zero", INT32_MIN, 0, 0),
    # Signed normal & all four sign combinations
    ("s_pos_pos", 10, 3, 1),
    ("s_pos_pos_exact", 9, 3, 1),
    ("s_zero_pos", 0, 5, 1),
    ("s_zero_neg", 0, u32(-5), 1),
    ("s_neg_neg", u32(-10), u32(-3), 1),
    ("s_neg_neg_exact", u32(-9), u32(-3), 1),
    ("s_neg_one_neg_one", u32(-1), u32(-1), 1),
    ("s_neg_pos", u32(-10), 3, 1),
    ("s_neg_pos_exact", u32(-9), 3, 1),
    ("s_neg_one_by_2", u32(-1), 2, 1),
    ("s_pos_neg", 10, u32(-3), 1),
    ("s_pos_neg_exact", 9, u32(-3), 1),
    ("s_one_by_neg_2", 1, u32(-2), 1),
    # Signed INT32_MIN & INT32_MAX edge cases
    ("s_int32_min_by_1", INT32_MIN, 1, 1),
    ("s_int32_min_by_2", INT32_MIN, 2, 1),
    ("s_int32_min_by_neg_2", INT32_MIN, u32(-2), 1),
    ("s_int32_min_by_3", INT32_MIN, 3, 1),
    ("s_int32_min_by_neg_3", INT32_MIN, u32(-3), 1),
    ("s_int32_min_by_int32_min", INT32_MIN, INT32_MIN, 1),
    ("s_int32_max_by_neg_1", INT32_MAX, u32(-1), 1),
    ("s_int32_max_by_int32_min", INT32_MAX, INT32_MIN, 1),
    # Signed traps: right == 0 (code 34) and INT32_MIN / -1 (code 35)
    ("s_div_zero_pos", 10, 0, 1),
    ("s_div_zero_neg", u32(-10), 0, 1),
    ("s_div_zero_int32_min", INT32_MIN, 0, 1),
    ("s_int32_min_overflow", INT32_MIN, u32(-1), 1),
    ("s_int32_min_overflow_flag7", INT32_MIN, u32(-1), 7),
]

REM_CASES = [
    # Unsigned normal & boundaries
    ("u_normal", 10, 3, 0),
    ("u_exact", 42, 7, 0),
    ("u_lt", 3, 10, 0),
    ("u_msb_mod_max", INT32_MIN, U32_MAX, 0),
    ("u_max_mod_msb", U32_MAX, INT32_MIN, 0),
    ("u_max_mod_10", U32_MAX, 10, 0),
    # Unsigned rem-by-zero traps (code 34)
    ("u_rem_zero", 10, 0, 0),
    ("u_zero_rem_zero", 0, 0, 0),
    # Signed all four sign combinations
    ("s_pos_pos", 10, 3, 1),
    ("s_pos_pos_exact", 9, 3, 1),
    ("s_neg_neg", u32(-10), u32(-3), 1),
    ("s_neg_neg_exact", u32(-9), u32(-3), 1),
    ("s_neg_one_neg_two", u32(-1), u32(-2), 1),
    ("s_neg_pos", u32(-10), 3, 1),
    ("s_neg_pos_exact", u32(-9), 3, 1),
    ("s_neg_one_two", u32(-1), 2, 1),
    ("s_pos_neg", 10, u32(-3), 1),
    ("s_pos_neg_exact", 9, u32(-3), 1),
    ("s_one_neg_two", 1, u32(-2), 1),
    # Signed INT32_MIN & INT32_MAX boundaries (INT32_MIN % -1 == 0, NO trap!)
    ("s_int32_min_mod_neg_1_no_trap", INT32_MIN, u32(-1), 1),
    ("s_int32_min_mod_neg_1_flag5", INT32_MIN, u32(-1), 5),
    ("s_int32_min_mod_3", INT32_MIN, 3, 1),
    ("s_int32_min_mod_neg_3", INT32_MIN, u32(-3), 1),
    ("s_int32_min_mod_2", INT32_MIN, 2, 1),
    ("s_int32_min_mod_int32_min", INT32_MIN, INT32_MIN, 1),
    ("s_int32_max_mod_neg_1", INT32_MAX, u32(-1), 1),
    ("s_int32_max_mod_int32_min", INT32_MAX, INT32_MIN, 1),
    # Signed rem-by-zero traps (code 34)
    ("s_rem_zero_pos", 10, 0, 1),
    ("s_rem_zero_neg", u32(-10), 0, 1),
    ("s_rem_zero_int32_min", INT32_MIN, 0, 1),
]

POWER32_CASES = [
    # Unsigned
    ("u_zero_zero", 0, 0, 0),
    ("u_zero_five", 0, 5, 0),
    ("u_two_zero", 2, 0, 0),
    ("u_three_five", 3, 5, 0),
    ("u_three_25_wrap", 3, 25, 0),
    ("u_two_31", 2, 31, 0),
    ("u_two_32_zero", 2, 32, 0),
    ("u_one_max", 1, U32_MAX, 0),
    ("u_three_msb_no_trap", 3, INT32_MIN, 0),
    ("u_two_msb_no_trap", 2, INT32_MIN, 0),
    ("u_five_max_no_trap", 5, U32_MAX, 0),
    # Signed non-trapping
    ("s_zero_zero", 0, 0, 1),
    ("s_two_zero", 2, 0, 1),
    ("s_three_five", 3, 5, 1),
    ("s_three_25_wrap", 3, 25, 1),
    ("s_two_31", 2, 31, 1),
    ("s_two_32_zero", 2, 32, 1),
    ("s_neg_three_cubed", u32(-3), 3, 1),
    ("s_neg_three_fourth", u32(-3), 4, 1),
    # Signed negative exponent traps (code 40)
    ("s_neg_exp_minus_1", 2, u32(-1), 1),
    ("s_neg_exp_int32_min", 3, INT32_MIN, 1),
    ("s_neg_exp_minus_5_zero_base", 0, u32(-5), 1),
    ("s_neg_exp_flag3", 5, u32(-1), 3),
]

POWER64_CASES = [
    # Unsigned
    ("u_zero_zero", 0, 0, 0),
    ("u_zero_seven", 0, 7, 0),
    ("u_two_zero", 2, 0, 0),
    ("u_three_five", 3, 5, 0),
    ("u_three_40", 3, 40, 0),
    ("u_two_63", 2, 63, 0),
    ("u_two_64_zero", 2, 64, 0),
    ("u_five_30_wrap", 5, 30, 0),
    ("u_three_msb_no_trap", 3, INT64_MIN, 0),
    ("u_two_msb_no_trap", 2, INT64_MIN, 0),
    ("u_five_max_no_trap", 5, U64_MAX, 0),
    # Signed non-trapping
    ("s_zero_zero", 0, 0, 1),
    ("s_three_40", 3, 40, 1),
    ("s_two_63", 2, 63, 1),
    ("s_two_64_zero", 2, 64, 1),
    ("s_neg_three_cubed", u64(-3), 3, 1),
    # Signed negative exponent traps (code 40)
    ("s_neg_exp_minus_1", 2, u64(-1), 1),
    ("s_neg_exp_int64_min", 3, INT64_MIN, 1),
    ("s_neg_exp_minus_7", 0, u64(-7), 1),
    ("s_neg_exp_flag2", 7, INT64_MIN, 2),
]

NUMERIC_TRAP_CASES = [
    ("reason_0", 0),
    ("reason_1", 1),
    ("reason_2", 2),
    ("reason_3", 3),
    ("reason_4", 4),
    ("reason_5", 5),
    ("reason_6", 6),
    ("reason_99", 99),
    ("reason_max", U32_MAX),
]

ASSERT_CASES = [
    ("zero_traps", 0),
    ("one_ok", 1),
    ("forty_two_ok", 42),
    ("msb_ok", INT32_MIN),
    ("max_ok", U32_MAX),
]


def lean_env() -> dict[str, str]:
    env = os.environ.copy()
    if shutil.which("lake", path=env.get("PATH")) is None:
        toolchain_bin = ROOT / "build" / "lean-toolchains" / "lean-4.36.0-linux" / "bin"
        if (toolchain_bin / "lake").is_file():
            env["PATH"] = f"{env.get('PATH', '')}{os.pathsep}{toolchain_bin}"
    return env


def compile_numeric_wasm(compiler: Path, stage: Path) -> Path:
    harness = stage / "checked_numeric_harness.dew"
    harness.write_text(HARNESS_DEW, encoding="utf-8")
    wasm = stage / "checked_numeric.wasm"
    result = subprocess.run(
        [
            str(compiler),
            "-Dtarget=wasm32-unknown",
            str(UNIT_DEW),
            str(NUMERIC_DEW),
            str(harness),
        ],
        cwd=ROOT,
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"failed to compile {NUMERIC_DEW} to wasm32-unknown:\n{result.stderr.decode('utf-8', 'replace')}"
        )
    if not result.stdout.startswith(b"\0asm"):
        raise RuntimeError(f"{compiler} did not emit a valid Wasm module")
    wasm.write_bytes(result.stdout)
    return wasm


def invoke_wasm_u64(wasmtime_bin: str, wasm: Path, export_name: str, args: list[str]) -> int:
    result = subprocess.run(
        [wasmtime_bin, "--invoke", export_name, str(wasm), *args],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"wasmtime --invoke {export_name} {args} failed (rc={result.returncode}):\n{result.stderr}"
        )
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if len(lines) != 1:
        raise RuntimeError(f"expected single numeric output from {export_name} {args}, got {result.stdout!r}")
    raw = int(lines[0])
    if not (-(1 << 63) <= raw < (1 << 64)):
        raise RuntimeError(f"unexpected i64 output {raw} from {export_name} {args}")
    return u64(raw)


def unpack_u32_outcome(packed: int, label: str) -> Outcome:
    lo = packed & U32_MAX
    count = (packed >> 32) & U32_MAX
    if count == 0:
        return Outcome("ok", lo)
    if count == 1:
        return Outcome("trap", lo)
    raise RuntimeError(f"{label}: expected trap count 0 or 1, observed {count}")


def probe_u32_fn(wasmtime_bin: str, wasm: Path, export_name: str, args: list[str], label: str) -> Outcome:
    packed = invoke_wasm_u64(wasmtime_bin, wasm, export_name, args)
    return unpack_u32_outcome(packed, label)


def probe_power64(wasmtime_bin: str, wasm: Path, base: int, exponent: int, signed: int, label: str) -> Outcome:
    args = [wasm_i64_arg(base), wasm_i64_arg(exponent), wasm_i32_arg(signed)]
    status = invoke_wasm_u64(wasmtime_bin, wasm, "probe_power64_status", args)
    reason = status & U32_MAX
    count = (status >> 32) & U32_MAX
    if count == 1:
        return Outcome("trap", reason)
    if count != 0:
        raise RuntimeError(f"{label}: expected trap count 0 or 1, observed {count}")
    value = invoke_wasm_u64(wasmtime_bin, wasm, "probe_power64_value", args)
    return Outcome("ok", value)


def run_check(compiler: Path, wasmtime_bin: str, stage: Path) -> None:
    wasm = compile_numeric_wasm(compiler, stage)

    lines = [
        "import Dewdrop.CheckedNumeric",
        "import Dewdrop.AxiomAudit",
        "",
        "namespace Dewdrop.CheckedNumericWitness",
        "open Dewdrop.CheckedNumeric",
        "",
    ]

    counts = {
        "dd_div": 0,
        "dd_rem": 0,
        "dd_power": 0,
        "dd_power64": 0,
        "dd_numeric_trap": 0,
        "dd_assert": 0,
    }
    observed_traps: set[int] = set()
    ok_count = 0
    trap_count = 0

    def record(outcome: Outcome) -> None:
        nonlocal ok_count, trap_count
        if outcome.kind == "ok":
            ok_count += 1
        else:
            trap_count += 1
            observed_traps.add(outcome.value)

    for name, left, right, signed in DIV_CASES:
        outcome = probe_u32_fn(
            wasmtime_bin,
            wasm,
            "probe_div",
            [wasm_i32_arg(left), wasm_i32_arg(right), wasm_i32_arg(signed)],
            f"dd_div/{name}",
        )
        record(outcome)
        lines.append(
            f"theorem div_{name} : dd_div {left} {right} {signed} = {outcome.lean_term()} := by decide +kernel"
        )
        counts["dd_div"] += 1

    for name, left, right, signed in REM_CASES:
        outcome = probe_u32_fn(
            wasmtime_bin,
            wasm,
            "probe_rem",
            [wasm_i32_arg(left), wasm_i32_arg(right), wasm_i32_arg(signed)],
            f"dd_rem/{name}",
        )
        record(outcome)
        lines.append(
            f"theorem rem_{name} : dd_rem {left} {right} {signed} = {outcome.lean_term()} := by decide +kernel"
        )
        counts["dd_rem"] += 1

    for name, base, exponent, signed in POWER32_CASES:
        outcome = probe_u32_fn(
            wasmtime_bin,
            wasm,
            "probe_power",
            [wasm_i32_arg(base), wasm_i32_arg(exponent), wasm_i32_arg(signed)],
            f"dd_power/{name}",
        )
        record(outcome)
        lines.append(
            f"theorem power_{name} : dd_power {base} {exponent} {signed} = {outcome.lean_term()} := by decide +kernel"
        )
        counts["dd_power"] += 1

    for name, base, exponent, signed in POWER64_CASES:
        outcome = probe_power64(wasmtime_bin, wasm, base, exponent, signed, f"dd_power64/{name}")
        record(outcome)
        lines.append(
            f"theorem power64_{name} : dd_power64 {base} {exponent} {signed} = {outcome.lean_term()} := by decide +kernel"
        )
        counts["dd_power64"] += 1

    for name, reason in NUMERIC_TRAP_CASES:
        outcome = probe_u32_fn(
            wasmtime_bin,
            wasm,
            "probe_numeric_trap",
            [wasm_i32_arg(reason)],
            f"dd_numeric_trap/{name}",
        )
        record(outcome)
        lines.append(
            f"theorem numeric_trap_{name} : dd_numeric_trap {reason} = {outcome.lean_term()} := by decide +kernel"
        )
        counts["dd_numeric_trap"] += 1

    for name, ok in ASSERT_CASES:
        outcome = probe_u32_fn(
            wasmtime_bin,
            wasm,
            "probe_assert",
            [wasm_i32_arg(ok)],
            f"dd_assert/{name}",
        )
        record(outcome)
        lines.append(
            f"theorem assert_{name} : dd_assert {ok} = {outcome.lean_term()} := by decide +kernel"
        )
        counts["dd_assert"] += 1

    expected_traps = {34, 35, 36, 37, 38, 39, 40}
    if observed_traps != expected_traps:
        raise RuntimeError(
            f"expected to exercise trap codes {sorted(expected_traps)}, observed {sorted(observed_traps)}"
        )

    lines.extend([
        "",
        "end Dewdrop.CheckedNumericWitness",
        "",
        "#audit_dewdrop_proofs Dewdrop.CheckedNumericWitness",
    ])

    witness = stage / "CheckedNumericWitness.lean"
    witness.write_text("\n".join(lines) + "\n", encoding="utf-8")

    checked = subprocess.run(
        ["lake", "env", "lean", "-DwarningAsError=true", str(witness)],
        cwd=ROOT / "proofs",
        env=lean_env(),
        capture_output=True,
        text=True,
    )
    if checked.stdout:
        print(checked.stdout, end="")
    if checked.stderr:
        print(checked.stderr, end="")
    if checked.returncode != 0:
        raise RuntimeError(f"Lean verification failed for {witness} (rc={checked.returncode})")

    total = sum(counts.values())
    breakdown = ", ".join(f"{fn}={n}" for fn, n in counts.items())
    print(
        f"Checked numeric runtime: verified {total} Wasmtime outcomes "
        f"({ok_count} ok, {trap_count} trap; {breakdown}) against Dewdrop.CheckedNumeric"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--wasmtime", default=os.environ.get("WASMTIME", "wasmtime"))
    args = parser.parse_args()

    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="lean-checked-numeric-") as directory:
        run_check(args.compiler.resolve(), args.wasmtime, Path(directory))


if __name__ == "__main__":
    main()
