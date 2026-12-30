#!/usr/bin/env python3
"""Run and compare Dewdrop `--prove-only` against leading formal verification toolchains.

Mirrors `benchmarks/run_benchmarks.py`: measures cold verification wall-clock time
(median, min, max) and peak RSS (MiB via `/usr/bin/time -f %M`) across 34 exact-equivalent
and kernel formal verification benchmarks (31 positive + 3 negative refutations) plus optional
full `self_host/` compiler verification.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
FORMAL_DIR = Path(__file__).resolve().parent
OUT_DIR = ROOT / "build" / "benchmarks" / "formal"

DEW_COMPILER = Path(os.environ.get("DEW_COMPILER", str(ROOT / "build" / "dewdrop-dew")))
DEW_CLI = Path(os.environ.get("DEW_CLI", str(ROOT / "build" / "dew")))

ALL_LANGS = [
    "dew",
    "dew_cli",
    "dew_lean",
    "blood",
    "clever",
    "dafny",
    "verus",
    "kani",
    "lean",
    "leaner",
    "leap",
    "slean",
    "leap_kernel",
    "bee_lean",
    "doppio",
    "rocq",
    "cbmc",
    "frama_c",
]
LANG_LABELS = {
    "dew": "Dewdrop (`--prove-only`)",
    "dew_cli": "Dewdrop (`dew prove`)",
    "dew_lean": "Dewdrop (Lean 4)",
    "blood": "Blood (`blood check`)",
    "clever": "CleverLang (`clever prove`)",
    "dafny": "Dafny",
    "verus": "Verus (Rust)",
    "kani": "Kani (Rust)",
    "lean": "Lean 4",
    "leaner": "Leaner (Lean 4)",
    "leap": "Leap (Lean 4)",
    "slean": "slean (Lean 4)",
    "leap_kernel": "Leap Kernel (Lean 4)",
    "bee_lean": "bee-lean (Lean 4)",
    "doppio": "Doppio (Lean 4)",
    "rocq": "Rocq",
    "cbmc": "CBMC (C)",
    "frama_c": "Frama-C / WP (C)",
}
LABEL_TO_LANG = {v: k for k, v in LANG_LABELS.items()}

CASES = [
    {
        "id": "01_clamp_bounds",
        "category": "contract",
        "desc": "Scalar clamp bounds (`lo <= hi => lo <= r <= hi`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["clampU32_bounds"],
    },
    {
        "id": "02_checked_div_safety",
        "category": "contract",
        "desc": "Division-by-zero safety & quotient bound",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["safeDiv_bound"],
    },
    {
        "id": "03_minmax_relational",
        "category": "contract",
        "desc": "Relational `min_u64`/`max_u64` postconditions",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["minU64_le", "maxU64_ge"],
    },
    {
        "id": "04_array_sum_loop",
        "category": "loop",
        "desc": "Loop invariant, array bounds safety & termination",
        "expect_pass": True,
        "cbmc_unwind": 17,
        "bee_lean_decls": ["sumArray"],
    },
    {
        "id": "05_find_first_loop",
        "category": "loop",
        "desc": "Search loop invariant, early return, termination & result bound",
        "expect_pass": True,
        "cbmc_unwind": 17,
        "bee_lean_decls": ["findFirst"],
    },
    {
        "id": "06_gcd_termination",
        "category": "loop",
        "desc": "Euclidean GCD strict modulo termination (`decreases b`)",
        "expect_pass": True,
        "cbmc_unwind": 16,
        "bee_lean_decls": ["gcdNat"],
    },
    {
        "id": "07_bmc_ascii_disjoint",
        "category": "bmc",
        "desc": "Exhaustive 256-state ASCII digit/letter disjointness",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["ascii_digit_letter_disjoint"],
    },
    {
        "id": "08_bmc_bitmask_cover",
        "category": "bmc",
        "desc": "Exhaustive 4096-state bitmask-cover soundness",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["bitmaskCover_sound"],
    },
    {
        "id": "09_concrete_fib_proof",
        "category": "concrete",
        "desc": "Executable concrete proof unit (`fib_iter(0..30)`)",
        "expect_pass": True,
        "cbmc_unwind": 32,
        "bee_lean_decls": ["fib_checks"],
    },
    {
        "id": "10_neg_bad_postcondition",
        "category": "negative",
        "desc": "Negative: broken postcondition refutation + counterexample",
        "expect_pass": False,
        "cbmc_unwind": None,
        "bee_lean_decls": ["bad_add"],
        "neg_export": {
            "lean_src": (
                "theorem bad_add (a b : UInt32) (ha : a ≤ 100) (hb : b ≤ 100) : a + b ≤ 200 := by\n"
                "  simp only [UInt32.le_iff_toNat_le, UInt32.toNat_add, UInt32.reduceToNat] at ha hb ⊢\n"
                "  have hlt : a.toNat + b.toNat < 4294967296 := by omega\n"
                "  rw [Nat.mod_eq_of_lt hlt]\n"
                "  omega\n"
            ),
            "mutate_from": "200",
            "mutate_to": "50",
        },
    },
    {
        "id": "11_abs_diff_bounds",
        "category": "contract",
        "desc": "Symmetric absolute difference & upper bound (`abs_diff(a, b) == abs_diff(b, a)`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["absDiff_symm_bound"],
    },
    {
        "id": "12_ring_poly_identity",
        "category": "algebra",
        "desc": "Ring/polynomial identity (`(a + b)^2 == a^2 + 2ab + b^2`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["sq_add_identity"],
    },
    {
        "id": "13_bv_xor_swap",
        "category": "bitvec",
        "desc": "Bitvector XOR swap & involution (`((a ^ b) ^ b) == a`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["xor_swap_y", "xor_swap_x"],
    },
    {
        "id": "14_binary_search_bounds",
        "category": "loop",
        "desc": "Binary search loop invariant, overflow-free midpoint & bounds",
        "expect_pass": True,
        "cbmc_unwind": 7,
        "bee_lean_decls": ["bsearchU32"],
    },
    {
        "id": "15_bmc_popcount_bound",
        "category": "bmc",
        "desc": "Exhaustive 256-state 8-bit popcount soundness & complement sum",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["popcount8_sound"],
    },
    {
        "id": "16_concrete_gcd_lcm",
        "category": "concrete",
        "desc": "Concrete executable GCD & LCM specification checks",
        "expect_pass": True,
        "cbmc_unwind": 16,
        "bee_lean_decls": ["gcd_lcm_checks"],
    },
    {
        "id": "17_neg_overflow_midpoint",
        "category": "negative",
        "desc": "Negative: broken `(lo + hi) / 2` midpoint wraparound bug must be refuted",
        "expect_pass": False,
        "cbmc_unwind": None,
        "bee_lean_decls": ["bad_midpoint"],
        "neg_export": {
            "lean_src": (
                "theorem bad_midpoint (lo hi : UInt32) (h : lo ≤ hi) (hhi : hi ≤ 1000000) :\n"
                "    lo ≤ (lo + hi) / 2 ∧ (lo + hi) / 2 ≤ hi := by\n"
                "  simp only [UInt32.le_iff_toNat_le, UInt32.toNat_div, UInt32.toNat_add, UInt32.reduceToNat] at h hhi ⊢\n"
                "  have hlt : lo.toNat + hi.toNat < 4294967296 := by omega\n"
                "  rw [Nat.mod_eq_of_lt hlt]\n"
                "  omega\n"
            ),
            "mutate_from": "1000000",
            "mutate_to": "4294967295",
        },
    },
    {
        "id": "18_neg_oob_index",
        "category": "negative",
        "desc": "Negative: off-by-one index bound (`i <= len => i + 1 <= len`) must be refuted",
        "expect_pass": False,
        "cbmc_unwind": None,
        "bee_lean_decls": ["bad_next_index"],
        "neg_export": {
            "lean_src": (
                "theorem bad_next_index (i len : UInt32) (hi : i ≤ len) (hlen : len ≤ 1000) :\n"
                "    i + 1 ≤ len + 1 := by\n"
                "  simp only [UInt32.le_iff_toNat_le, UInt32.toNat_add, UInt32.reduceToNat] at hi hlen ⊢\n"
                "  have h1 : i.toNat + 1 < 4294967296 := by omega\n"
                "  have h2 : len.toNat + 1 < 4294967296 := by omega\n"
                "  rw [Nat.mod_eq_of_lt h1, Nat.mod_eq_of_lt h2]\n"
                "  omega\n"
            ),
            "mutate_from": "1",
            "mutate_to": "2",
        },
    },
    {
        "id": "19_leap_borrow",
        "category": "contract",
        "desc": "Leap slice: 4-limb 256-bit subtraction carry/borrow equivalence (`borrow_eq_one_iff`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["borrow_eq_one_iff"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "20_leap_enumeration",
        "category": "concrete",
        "desc": "Leap slice: bounded 128-element digit enumeration (`resolve_max_zero`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["resolve_max_zero"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "21_leap_trace",
        "category": "concrete",
        "desc": "Leap slice: KoalaBear repeated squaring trace certificate (`trace_chain`, 258 steps)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["trace_chain"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "22_leap_probe",
        "category": "kernel",
        "desc": "Leap slice: kernel conversion probe-after-miss & repeated-head (`probeAfterMiss`, `probeRepeatedHead`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["probeAfterMiss", "probeRepeatedHead"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "23_leap_tail",
        "category": "kernel",
        "desc": "Leap slice: 2100-deep call-chain tail conversion (`tailEq`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["tailEq"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "24_leap_probe_depth",
        "category": "kernel",
        "desc": "Leap fixture: predecessor-chain conversion depth control (`depthControl`, `depthControlSwapped`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["depthControl", "depthControlSwapped"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "25_leap_same_head",
        "category": "kernel",
        "desc": "Leap regression: exponential 2^13 binary-tree same-head conversion (`checkTree`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["checkTree"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "26_leap_same_head_body",
        "category": "kernel",
        "desc": "Leap regression: structure-projected 2^13 binary-tree same-head conversion (`SameHeadBody.checkBody`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["SameHeadBody.checkBody"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "27_leap_same_head_stuck",
        "category": "kernel",
        "desc": "Leap regression: stuck-recursor 2^13 binary-tree same-head conversion (`checkTree`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["checkTree"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "28_leaner_list_reverse",
        "category": "inductive",
        "desc": "Leaner example: list length & `List.reverse` involution (`reverse_twice`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["reverse_twice"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "29_leaner_nat_parity",
        "category": "algebra",
        "desc": "Leaner tactics (`m13`): inductive parity of consecutive naturals (`n * (n + 1) % 2 = 0`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["consecutive_prod_even"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "30_leaner_mod_linear",
        "category": "contract",
        "desc": "Leaner tactics (`m5`, `m6`): modular congruence (`n % 4 = 3 => n % 2 = 1`) & linear system",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["mod4_implies_mod2", "linear_sum_diff"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "31_leaner_aux_chain",
        "category": "kernel",
        "desc": "Leaner proof terms (`aux32`): 32-deep `as_aux_lemma` auxiliary declaration chain",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["aux_chain_32"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "32_leaner_classical_em",
        "category": "kernel",
        "desc": "Leaner corpus (`classical`): classical excluded middle (`Classical.em` / `Classical.choice`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["em_prop"],
    },
    {
        "id": "33_leaner_wide_inductive",
        "category": "kernel",
        "desc": "Leaner kernel test: 16-parameter & dependent recursive inductive constructors (`Wide`, `DependentWide`)",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": ["wide_eq", "DependentWide"],
        "skip_langs": ["dew_lean"],
    },
    {
        "id": "34_leaner_reduction_rules",
        "category": "kernel",
        "desc": "Leaner kernel test: 8-ary polymorphic, dependent `Fin`, projection & opaque reduction rules",
        "expect_pass": True,
        "cbmc_unwind": None,
        "bee_lean_decls": [
            "rulePoly_nat",
            "rulePoly_bool",
            "ruleDependent_eq",
            "ruleProjection_eq",
            "ruleOpaque_eq",
        ],
        "skip_langs": ["dew_lean"],
    },
]


def _blood_clean_env() -> dict[str, str]:
    env = os.environ.copy()
    # Strip unset mise shims (clang-24 / ld.lld) so Blood uses system clang + linker cleanly.
    clean_dirs = [str(Path.home() / ".local" / "bin"), "/usr/local/bin", "/usr/bin", "/bin"]
    env["PATH"] = ":".join(clean_dirs)
    env["BLOOD_CC"] = os.environ.get("BLOOD_CC", "/usr/bin/clang")
    return env


def _mise_env() -> dict[str, str]:
    env = os.environ.copy()
    cargo_bin = Path.home() / ".cargo" / "bin"
    if cargo_bin.is_dir() and str(cargo_bin) not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = str(cargo_bin) + os.pathsep + env.get("PATH", "")
    mise = shutil.which("mise")
    if not mise:
        return env
    try:
        paths = subprocess.check_output(
            [mise, "-C", str(FORMAL_DIR), "bin-paths"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        ).splitlines()
        extra = [p.strip() for p in paths if p.strip() and Path(p.strip()).is_dir()]
        if extra:
            env["PATH"] = os.pathsep.join(extra) + os.pathsep + env.get("PATH", "")
    except (subprocess.SubprocessError, OSError):
        pass
    return env


def _mise_which(tool: str) -> str | None:
    mise = shutil.which("mise")
    if not mise:
        return None
    try:
        out = subprocess.check_output(
            [mise, "-C", str(FORMAL_DIR), "which", tool],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=10,
        ).strip()
        return out if out and Path(out).exists() else None
    except (subprocess.SubprocessError, OSError):
        return None


def _find_local_tool(rel_globs: list[str]) -> str | None:
    tools_root = ROOT / "build" / "formal-tools"
    if not tools_root.is_dir():
        return None
    for pat in rel_globs:
        for match in sorted(tools_root.glob(pat)):
            if match.is_file() and os.access(match, os.X_OK):
                return str(match)
    return None


def _find_tool(
    env_var: str,
    binary: str,
    local_globs: list[str] | None = None,
    extra_paths: list[Path] | None = None,
) -> str | None:
    override = os.environ.get(env_var)
    if override and Path(override).exists():
        return override
    pinned = _mise_which(binary)
    if pinned:
        return pinned
    found = shutil.which(binary)
    if found:
        return found
    if extra_paths:
        for p in extra_paths:
            if p.is_file() and os.access(p, os.X_OK):
                return str(p)
    if local_globs:
        return _find_local_tool(local_globs)
    return None


def _detect_bee_lean_version(bin_path: str) -> str:
    resolved = Path(bin_path).resolve()
    for parent in [resolved.parent, *list(resolved.parents)[:3]]:
        if (parent / ".git").exists():
            try:
                subj = subprocess.check_output(
                    ["git", "-C", str(parent), "log", "-1", "--format=%s"],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=5,
                ).strip()
                sha = subprocess.check_output(
                    ["git", "-C", str(parent), "rev-parse", "--short", "HEAD"],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=5,
                ).strip()
                if subj.lower().startswith("bee-lean"):
                    return f"{subj} ({sha})" if sha else subj
                if sha:
                    return f"bee-lean ({sha})"
            except (subprocess.SubprocessError, OSError):
                pass
            break
    return "bee-lean"


def _detect_slean_version(bin_path: str, env: dict[str, str]) -> str:
    slean_ver = ""
    lean_ver = ""
    try:
        out = subprocess.check_output(
            [bin_path, "--slean-version"],
            env=env,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=15,
        ).strip()
        if out:
            slean_ver = out.splitlines()[0].strip()
    except (subprocess.SubprocessError, OSError):
        pass
    try:
        out = subprocess.check_output(
            [bin_path, "--version"],
            env=env,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=15,
        ).strip()
        if out:
            first = out.splitlines()[0].strip()
            m = re.search(r"version\s+([0-9]+\.[0-9]+\.[0-9]+[^\s,)]*)", first)
            lean_ver = f"Lean {m.group(1)}" if m else first
    except (subprocess.SubprocessError, OSError):
        pass
    if slean_ver and lean_ver:
        return f"{slean_ver} ({lean_ver})"
    return slean_ver or lean_ver or "slean"


def _detect_leaner_version(bin_path: str, env: dict[str, str]) -> str:
    p = Path(bin_path).resolve()
    leaner_home: Path | None = None
    env_lh = os.environ.get("LEANER_HOME")
    if env_lh and Path(env_lh).is_dir():
        leaner_home = Path(env_lh).resolve()
    elif len(p.parents) >= 4 and (p.parents[3] / "bin" / "leaner").is_file():
        leaner_home = p.parents[3]
    elif (ROOT / "build" / "formal-tools" / "leaner" / "bin" / "leaner").is_file():
        leaner_home = (ROOT / "build" / "formal-tools" / "leaner").resolve()
    elif (Path.home() / ".leaner" / "bin" / "leaner").is_file():
        leaner_home = (Path.home() / ".leaner").resolve()

    run_env = env.copy()
    if leaner_home:
        run_env["LEANER_HOME"] = str(leaner_home)
    launcher = (leaner_home / "bin" / "leaner") if leaner_home else (p.parent / "leaner")
    if launcher.is_file():
        try:
            out = subprocess.check_output(
                [str(launcher), "version"],
                env=run_env,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=15,
            ).strip()
            if out:
                return out.splitlines()[0].strip()
        except (subprocess.SubprocessError, OSError):
            pass
    try:
        out = subprocess.check_output(
            [bin_path, "--version"],
            env=run_env,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=15,
        ).strip()
        if out:
            return f"Leaner ({out.splitlines()[0].strip()})"
    except (subprocess.SubprocessError, OSError):
        pass
    return "Leaner"


def _detect_leap_version(bin_path: str, env: dict[str, str]) -> str:
    leap_home, _ = _resolve_leap_paths(bin_path)
    run_env = env.copy()
    if leap_home:
        run_env["LEAP_HOME"] = str(leap_home)
    leap_cli = (leap_home / "bin" / "leap") if leap_home else None
    if leap_cli and leap_cli.is_file():
        try:
            out = subprocess.check_output(
                [str(leap_cli), "--version"],
                env=run_env,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=15,
            ).strip()
            if out:
                return out.splitlines()[0].strip()
        except (subprocess.SubprocessError, OSError):
            pass
    try:
        out = subprocess.check_output(
            [bin_path, "--version"],
            env=run_env,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=15,
        ).strip()
        if out:
            return out.splitlines()[0].strip()
    except (subprocess.SubprocessError, OSError):
        pass
    return "leap"


def _resolve_leap_paths(bin_path: str) -> tuple[Path | None, Path | None]:
    """Return (leap_home, toolchains_cache_dir) for a Leap `front/bin/lean` binary."""
    p = Path(bin_path).resolve()
    leap_home: Path | None = None
    env_lh = os.environ.get("LEAP_HOME")
    if env_lh and Path(env_lh).is_dir():
        leap_home = Path(env_lh).resolve()
    elif len(p.parents) >= 3 and (p.parents[2] / "toolchains").is_dir():
        leap_home = p.parents[2]
    elif (ROOT / "build" / "formal-tools" / "leap").is_dir():
        leap_home = (ROOT / "build" / "formal-tools" / "leap").resolve()
    elif (Path.home() / ".leap").is_dir():
        leap_home = (Path.home() / ".leap").resolve()

    tc_candidates = []
    if os.environ.get("LEAP_TOOLCHAINS_DIR"):
        tc_candidates.append(Path(os.environ["LEAP_TOOLCHAINS_DIR"]))
    if leap_home:
        tc_candidates.append(leap_home.parent / f"{leap_home.name}-home" / ".cache" / "leap" / "toolchains")
    tc_candidates.append(Path.home() / ".cache" / "leap" / "toolchains")
    toolchains_dir = next((c.resolve() for c in tc_candidates if c.is_dir()), None)
    return leap_home, toolchains_dir


def _detect_leap_kernel_version(bin_path: str) -> str:
    resolved = Path(bin_path).resolve()
    for candidate_repo in [
        resolved.parent,
        *list(resolved.parents)[:4],
        ROOT / "build" / "leap-inspect" / "leap",
    ]:
        if (candidate_repo / ".git").exists() and (candidate_repo / "kernel" / "Cargo.toml").is_file():
            try:
                sha = subprocess.check_output(
                    ["git", "-C", str(candidate_repo), "rev-parse", "--short", "HEAD"],
                    stderr=subprocess.DEVNULL,
                    text=True,
                    timeout=5,
                ).strip()
                if sha:
                    return f"leap-kernel 0.1.0 ({sha})"
            except (subprocess.SubprocessError, OSError):
                pass
            break
    return "leap-kernel 0.1.0"


def _detect_doppio_version(bin_path: str) -> str:
    import hashlib
    try:
        h = hashlib.sha256(Path(bin_path).read_bytes()).hexdigest()
        if h == "ad803a392c206e5ace44983dac0fac5e2b6b59371b280e47b41e69c58fa17bfa":
            return "doppio release-20261224 (x86_64 verified asm)"
        return f"doppio (sha256:{h[:12]})"
    except OSError:
        return "doppio"


def detect_tools(env: dict[str, str]) -> dict[str, dict[str, str | None]]:
    tools: dict[str, dict[str, str | None]] = {
        "dew": {"bin": str(DEW_COMPILER) if DEW_COMPILER.exists() else None, "version": None},
        "dew_cli": {"bin": str(DEW_CLI) if DEW_CLI.exists() else None, "version": None},
        "dew_lean": {"bin": str(DEW_COMPILER) if DEW_COMPILER.exists() else None, "version": None},
        "blood": {
            "bin": _find_tool(
                "BLOOD",
                "blood",
                ["blood/**/blood"],
                extra_paths=[
                    Path.home() / ".local" / "bin" / "blood",
                    Path.home() / ".local" / "blood" / "blood",
                ],
            ),
            "version": None,
        },
        "clever": {
            "bin": _find_tool(
                "CLEVER",
                "clever",
                ["clever/**/bin/clever"],
                extra_paths=[
                    Path.home() / ".clever" / "bin" / "clever",
                    Path.home() / ".local" / "bin" / "clever",
                ],
            ),
            "version": None,
        },
        "dafny": {"bin": _find_tool("DAFNY", "dafny", ["dafny/**/dafny"]), "version": None},
        "verus": {"bin": _find_tool("VERUS", "verus", ["verus/**/verus"]), "version": None},
        "kani": {"bin": _find_tool("KANI", "kani", ["kani/**/kani"]), "version": None},
        "lean": {"bin": _find_tool("LEAN", "lean", ["lean/**/bin/lean"]), "version": None},
        "leaner": {
            "bin": _find_tool(
                "LEANER",
                "leaner-lean",
                ["leaner/current/bin/lean", "leaner/toolchains/*/bin/lean"],
                extra_paths=[
                    ROOT / "build" / "formal-tools" / "leaner" / "current" / "bin" / "lean",
                    Path.home() / ".leaner" / "current" / "bin" / "lean",
                ],
            ),
            "version": None,
        },
        "leap": {
            "bin": _find_tool(
                "LEAP",
                "leap-lean",
                ["leap/front/bin/lean"],
                extra_paths=[
                    ROOT / "build" / "formal-tools" / "leap" / "front" / "bin" / "lean",
                    Path.home() / ".leap" / "front" / "bin" / "lean",
                ],
            ),
            "version": None,
        },
        "slean": {
            "bin": _find_tool(
                "SLEAN",
                "slean",
                ["slean/**/bin/lean", "slean/**/slean"],
                extra_paths=[
                    Path.home() / ".local" / "bin" / "slean",
                    Path.home() / ".local" / "slean" / "bin" / "lean",
                    *sorted(Path.home().glob(".elan/toolchains/*slean*/bin/lean"), reverse=True),
                ],
            ),
            "version": None,
        },
        "leap_kernel": {
            "bin": _find_tool(
                "LEAP_KERNEL",
                "leap-kernel",
                ["leap-kernel/leap-kernel", "leap-kernel/**/leap-kernel"],
                extra_paths=[
                    Path.home() / ".local" / "bin" / "leap-kernel",
                    ROOT / "build" / "formal-tools" / "leap-kernel" / "leap-kernel",
                ],
            ),
            "version": None,
        },
        "bee_lean": {
            "bin": _find_tool(
                "BEE_LEAN",
                "bee-lean",
                ["bee-lean/**/bee-lean", "bee-lean/target/bee-lean"],
                extra_paths=[
                    Path.home() / ".local" / "bin" / "bee-lean",
                    Path.home() / ".local" / "bee-lean" / "target" / "bee-lean",
                ],
            ),
            "version": None,
        },
        "doppio": {
            "bin": _find_tool(
                "DOPPIO",
                "doppio",
                ["doppio/**/doppio", "doppio/doppio"],
                extra_paths=[
                    Path.home() / ".local" / "bin" / "doppio",
                ],
            ),
            "version": None,
        },
        "rocq": {
            "bin": _find_tool(
                "ROCQ",
                "rocq",
                ["rocq/**/bin/rocq"],
                extra_paths=[
                    Path.home() / ".local" / "bin" / "rocq",
                ],
            ),
            "version": None,
        },
        "cbmc": {"bin": _find_tool("CBMC", "cbmc", ["cbmc/**/bin/cbmc"]), "version": None},
        "frama_c": {"bin": _find_tool("FRAMA_C", "frama-c"), "version": None},
    }
    version_flags = {
        "dew": ["--version"],
        "dew_cli": ["--version"],
        "dew_lean": ["--version"],
        "blood": ["--version"],
        "clever": ["--version"],
        "dafny": ["--version"],
        "verus": ["--version"],
        "kani": ["--version"],
        "lean": ["--version"],
        "rocq": ["--version"],
        "cbmc": ["--version"],
        "frama_c": ["-version"],
    }
    for lang, info in tools.items():
        if info["bin"]:
            if lang == "leaner":
                info["version"] = _detect_leaner_version(info["bin"], env)
                continue
            if lang == "leap":
                info["version"] = _detect_leap_version(info["bin"], env)
                continue
            if lang == "leap_kernel":
                info["version"] = _detect_leap_kernel_version(info["bin"])
                continue
            if lang == "slean":
                info["version"] = _detect_slean_version(info["bin"], env)
                continue
            if lang == "bee_lean":
                info["version"] = _detect_bee_lean_version(info["bin"])
                continue
            if lang == "doppio":
                info["version"] = _detect_doppio_version(info["bin"])
                continue
            try:
                ver_env = _blood_clean_env() if lang == "blood" else env
                out = subprocess.check_output(
                    [info["bin"]] + version_flags[lang],
                    env=ver_env,
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=15,
                ).strip()
                if lang == "verus":
                    ver_line = next((ln.strip() for ln in out.splitlines() if "Version:" in ln), out.splitlines()[0] if out else "unknown")
                    info["version"] = f"Verus {ver_line.split('Version:', 1)[-1].strip()}" if "Version:" in ver_line else ver_line
                else:
                    info["version"] = out.splitlines()[0] if out else "unknown"
            except (subprocess.SubprocessError, OSError):
                info["version"] = "unknown"
    return tools


def _find_leanexport(lean_bin: str | None, env: dict[str, str]) -> str | None:
    override = os.environ.get("LEANEXPORT")
    if override and Path(override).exists():
        return override
    if lean_bin:
        sibling = Path(lean_bin).resolve().parent / "leanexport"
        if sibling.is_file() and os.access(sibling, os.X_OK):
            return str(sibling)
    found = shutil.which("leanexport", path=env.get("PATH"))
    if found:
        return found
    return _mise_which("leanexport")


def _mutate_neg_thm_natval(raw_ndjson: str, from_val: str, to_val: str) -> str:
    """Mutate a Nat literal `from_val` -> `to_val` in the final exported theorem's claimed type."""
    lines = raw_ndjson.splitlines()
    exprs: dict[int, dict] = {}
    max_ie = 0
    for ln in lines:
        obj = json.loads(ln)
        if "ie" in obj:
            ie = int(obj["ie"])
            if ie > max_ie:
                max_ie = ie
            exprs[ie] = obj
    last_thm = json.loads(lines[-1])
    if "thm" not in last_thm:
        raise RuntimeError(f"expected final theorem record in leanexport output, got {list(last_thm.keys())}")
    type_root = int(last_thm["thm"]["type"])
    memo: dict[int, int] = {}
    new_lines: list[str] = []

    def clone_replace(eid: int) -> int:
        nonlocal max_ie
        if eid in memo:
            return memo[eid]
        obj = exprs[eid]
        if obj.get("natVal") == from_val:
            max_ie += 1
            nid = max_ie
            new_lines.append(json.dumps({"ie": nid, "natVal": to_val}, separators=(",", ":")))
            memo[eid] = nid
            return nid
        changed = False
        new_obj = dict(obj)
        for k in ("app", "lam", "forallE", "letE", "proj", "mdata"):
            if k in obj:
                sub = dict(obj[k])
                for fk in ("fn", "arg", "type", "body", "value", "expr"):
                    if fk in sub:
                        nv = clone_replace(int(sub[fk]))
                        if nv != sub[fk]:
                            sub[fk] = nv
                            changed = True
                if changed:
                    new_obj[k] = sub
        if not changed:
            memo[eid] = eid
            return eid
        max_ie += 1
        nid = max_ie
        new_obj["ie"] = nid
        new_lines.append(json.dumps(new_obj, separators=(",", ":")))
        memo[eid] = nid
        return nid

    new_type = clone_replace(type_root)
    if new_type == type_root:
        raise RuntimeError(f"failed to locate natVal {from_val} in negative theorem type")
    last_thm["thm"]["type"] = new_type
    out_lines = lines[:-1] + new_lines + [json.dumps(last_thm, separators=(",", ":"))]
    return "\n".join(out_lines) + "\n"


def ensure_bee_lean_exports(
    cases: list[dict],
    lean_bin: str | None,
    env: dict[str, str],
    refresh: bool = False,
    export_dir: Path | None = None,
    use_cached_only: bool = False,
) -> Path:
    export_dir = export_dir or (OUT_DIR / "bee_lean")
    export_dir.mkdir(parents=True, exist_ok=True)
    to_build: list[dict] = []
    for case in cases:
        cid = case["id"]
        ndjson = export_dir / f"{cid}.ndjson"
        lean_src = FORMAL_DIR / "lean" / f"{cid}.lean"
        if (
            not refresh
            and ndjson.is_file()
            and ndjson.stat().st_size > 0
            and (use_cached_only or not lean_src.exists() or ndjson.stat().st_mtime >= lean_src.stat().st_mtime)
        ):
            continue
        to_build.append(case)
    if not to_build:
        return export_dir

    leanexport = _find_leanexport(lean_bin, env)
    if not lean_bin or not leanexport:
        raise RuntimeError(
            "generating bee-lean/leap-kernel NDJSON exports requires Lean 4 (`lean`) and `leanexport` "
            "(bundled with Lean >= 4.35; run `mise -C benchmarks/formal install`)"
        )

    print(f"Generating {len(to_build)} NDJSON export(s) via leanexport into {export_dir} ...")
    with tempfile.TemporaryDirectory(prefix="bee-lean-export-") as td:
        tdp = Path(td)
        lean_env = env.copy()
        lean_bin_dir = str(Path(lean_bin).resolve().parent)
        lean_env["PATH"] = lean_bin_dir + os.pathsep + lean_env.get("PATH", "")
        for case in to_build:
            cid = case["id"]
            decls = case.get("bee_lean_decls") or []
            mod = f"Bench_{cid}"
            if case["expect_pass"]:
                lean_src = FORMAL_DIR / "lean" / f"{cid}.lean"
                (tdp / f"{mod}.lean").write_text(lean_src.read_text(encoding="utf-8"), encoding="utf-8")
            else:
                neg_spec = case["neg_export"]
                (tdp / f"{mod}.lean").write_text(neg_spec["lean_src"], encoding="utf-8")
            subprocess.run(
                [lean_bin, "-o", f"{mod}.olean", f"{mod}.lean"],
                cwd=tdp,
                env=lean_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                check=True,
            )
            exp_env = lean_env.copy()
            exp_env["LEAN_PATH"] = str(tdp)
            raw = subprocess.check_output(
                [leanexport, mod, "--"] + decls,
                cwd=tdp,
                env=exp_env,
                text=True,
            )
            if not case["expect_pass"]:
                neg_spec = case["neg_export"]
                raw = _mutate_neg_thm_natval(raw, neg_spec["mutate_from"], neg_spec["mutate_to"])
            tmp_out = export_dir / f".{cid}.ndjson.tmp"
            tmp_out.write_text(raw, encoding="utf-8")
            tmp_out.replace(export_dir / f"{cid}.ndjson")
    return export_dir


def case_command(lang: str, bin_path: str, case: dict, export_dir: Path | None = None) -> tuple[list[str], Path]:
    cid = case["id"]
    ndjson_dir = export_dir or (OUT_DIR / "bee_lean")
    if lang == "dew":
        src = FORMAL_DIR / "dew" / f"{cid}.dew"
        return [bin_path, "--prove-only", str(src)], src
    if lang == "dew_cli":
        src = FORMAL_DIR / "dew" / f"{cid}.dew"
        return [bin_path, "prove", "--no-auto-stdlib", str(src)], src
    if lang == "dew_lean":
        src = FORMAL_DIR / "lean" / f"{cid}.lean"
        return [bin_path, "--prove-only", "--prove-strict", str(src)], src
    if lang == "blood":
        src = FORMAL_DIR / "blood" / f"{cid}.blood"
        return [bin_path, "check"], src
    if lang == "clever":
        src = FORMAL_DIR / "clever" / f"{cid}.clvr"
        return [bin_path, "prove", str(src)], src
    if lang == "dafny":
        src = FORMAL_DIR / "dafny" / f"{cid}.dfy"
        return [bin_path, "verify", "--verification-time-limit", "30", str(src)], src
    if lang == "verus":
        src = FORMAL_DIR / "verus" / f"{cid}.rs"
        return [bin_path, str(src)], src
    if lang == "kani":
        src = FORMAL_DIR / "kani" / f"{cid}.rs"
        return [bin_path, str(src)], src
    if lang in ("lean", "leaner", "leap", "slean"):
        src = FORMAL_DIR / "lean" / f"{cid}.lean"
        return [bin_path, str(src)], src
    if lang == "leap_kernel":
        src = ndjson_dir / f"{cid}.ndjson"
        return [bin_path], src
    if lang in ("bee_lean", "doppio"):
        src = ndjson_dir / f"{cid}.ndjson"
        return [bin_path, str(src)], src
    if lang == "rocq":
        src = FORMAL_DIR / "rocq" / f"{cid}.v"
        return [bin_path, "compile", "-q", "-noglob", str(src)], src
    if lang == "cbmc":
        src = FORMAL_DIR / "cbmc" / f"{cid}.c"
        cmd = [bin_path, "--bounds-check", "--div-by-zero-check"]
        if case["cbmc_unwind"] is not None:
            cmd += ["--unwind", str(case["cbmc_unwind"]), "--unwinding-assertions"]
        cmd.append(str(src))
        return cmd, src
    if lang == "frama_c":
        src = FORMAL_DIR / "frama_c" / f"{cid}.c"
        return [bin_path, "-wp", "-wp-rte", "-wp-prover", "alt-ergo,z3", str(src)], src
    raise ValueError(f"unknown lang: {lang}")


def verify_outcome(lang: str, case: dict, rc: int, stdout: str, stderr: str) -> bool:
    expect_pass = case["expect_pass"]
    combined = stdout + "\n" + stderr
    if lang in ("dew", "dew_cli", "dew_lean"):
        if expect_pass:
            return rc == 0 and len(stdout) == 0
        return rc == 4 and ("[REFUTED]" in stderr or "[UNDECIDED]" in stderr)
    if lang == "blood":
        if expect_pass:
            return rc == 0 and "ok: check" in combined
        return rc != 0 and "invalid_const_expression:" in combined and any(
            tok in combined
            for tok in (
                "ensures_violation",
                "requires_violation",
                "assertion_failed",
                "integer_overflow",
                "division_by_zero",
                "bounds_check",
            )
        )
    if lang == "clever":
        if expect_pass:
            return rc == 0 and "FAILED" not in combined and "proven" in combined
        return rc == 4 and "FAILED" in combined
    if lang == "dafny":
        if expect_pass:
            return rc == 0 and "0 errors" in combined
        return rc != 0 and (
            "might not hold" in combined
            or "could not be proved" in combined
            or "assertion violation" in combined
        )
    if lang == "verus":
        if expect_pass:
            return rc == 0 and "0 errors" in combined
        return rc != 0 and "verification results::" in combined and "0 errors" not in combined
    if lang == "cbmc":
        if expect_pass:
            return rc == 0 and "VERIFICATION SUCCESSFUL" in combined
        return rc != 0 and "VERIFICATION FAILED" in combined
    if lang in ("lean", "leaner", "leap", "slean"):
        if expect_pass:
            return rc == 0
        return rc != 0 and "error:" in combined and any(
            tok in combined for tok in ("omega", "could not prove", "unsolved goals", "type mismatch", "tactic")
        )
    if lang == "leap_kernel":
        if expect_pass:
            return rc == 0 and "checked " in stderr
        return rc == 1
    if lang == "bee_lean":
        if expect_pass:
            return rc == 0
        return rc == 1 and "reject:" in stderr
    if lang == "doppio":
        if expect_pass:
            return rc == 0 and "verdict 0" in combined
        return rc != 0 and ("verdict 1" in combined or "verdict 2" in combined)
    if lang == "rocq":
        if expect_pass:
            return rc == 0
        return rc != 0 and "Error:" in combined and any(
            tok in combined for tok in ("Tactic failure", "Cannot solve", "Unable to unify", "incomplete proof", "No applicable tactic")
        )
    if lang == "kani":
        if expect_pass:
            return rc == 0 and ("VERIFICATION:- SUCCESSFUL" in combined or "Complete - 0 failed" in combined)
        return rc != 0 and ("VERIFICATION:- FAILED" in combined or "Failed Checks:" in combined)
    if lang == "frama_c":
        m = re.search(r"Proved goals:\s*(\d+)\s*/\s*(\d+)", combined)
        if not m:
            return False
        proved, total = int(m.group(1)), int(m.group(2))
        if total <= 0:
            return False
        if expect_pass:
            return (
                rc == 0
                and proved == total
                and "Failed" not in combined
                and "Unknown" not in combined
                and "Timeout" not in combined
            )
        return proved < total and ("Failed" in combined or "Unknown" in combined or "Timeout" in combined)
    return (rc == 0) if expect_pass else (rc != 0)


def measure_command(
    cmd: list[str],
    lang: str,
    case: dict,
    runs: int,
    warmup: int,
    timeout_s: int,
    env: dict[str, str],
    src_path: Path | None = None,
) -> dict:
    usr_time = shutil.which("/usr/bin/time") or ("/usr/bin/time" if Path("/usr/bin/time").exists() else None)
    is_darwin = platform.system() == "Darwin"

    def _run_once() -> tuple[float, float | None, int, str, str]:
        with tempfile.TemporaryDirectory(prefix="formal-cold-") as td:
            run_cmd_args = list(cmd)
            run_cwd = ROOT
            run_env_local = env
            stdin_file = None
            if lang == "blood":
                pkg_dir = Path(td) / "pkg"
                db_dir = Path(td) / "db"
                pkg_dir.mkdir(parents=True, exist_ok=True)
                (pkg_dir / "package.blood").write_text(
                    'Package {\n    name: "bench"\n    src: "."\n    caps: []\n}\n',
                    encoding="utf-8",
                )
                b_src = FORMAL_DIR / "blood" / f"{case['id']}.blood"
                shutil.copy2(b_src, pkg_dir / b_src.name)
                run_cmd_args = [run_cmd_args[0], "--db", str(db_dir), "check"]
                run_cwd = pkg_dir
                run_env_local = _blood_clean_env()
            elif lang == "clever":
                cache_dir = Path(td) / "cache"
                cache_dir.mkdir(parents=True, exist_ok=True)
                out_manifest = Path(td) / "out.proofs.json"
                run_cmd_args = run_cmd_args + ["--cache", str(cache_dir), "-o", str(out_manifest)]
            elif lang == "leap":
                leap_home, tc_dir = _resolve_leap_paths(run_cmd_args[0])
                cold_home = Path(td) / "home"
                cold_cache = cold_home / ".cache" / "leap"
                cold_cache.mkdir(parents=True, exist_ok=True)
                if tc_dir and tc_dir.is_dir():
                    os.symlink(tc_dir, cold_cache / "toolchains")
                run_env_local = env.copy()
                run_env_local["HOME"] = str(cold_home)
                if leap_home:
                    run_env_local["LEAP_HOME"] = str(leap_home)
            elif lang == "leap_kernel":
                assert src_path is not None
                stdin_file = src_path.open("rb")
            elif lang == "rocq":
                r_src = Path(run_cmd_args[-1]).resolve()
                link_v = Path(td) / f"Bench_{case['id']}.v"
                out_vo = Path(td) / f"Bench_{case['id']}.vo"
                os.symlink(r_src, link_v)
                run_cmd_args = run_cmd_args[:-1] + ["-o", str(out_vo), str(link_v)]
            try:
                if usr_time and not is_darwin:
                    full_cmd = [usr_time, "-f", "__RSS_KIB__=%M"] + run_cmd_args
                    t0 = time.perf_counter()
                    proc = subprocess.run(
                        full_cmd,
                        cwd=run_cwd,
                        env=run_env_local,
                        stdin=stdin_file,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        timeout=timeout_s,
                        check=False,
                    )
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                    rss_mib: float | None = None
                    stderr_clean_lines = []
                    for line in proc.stderr.splitlines():
                        if line.startswith("__RSS_KIB__="):
                            try:
                                rss_mib = int(line.split("=", 1)[1].strip()) / 1024.0
                            except ValueError:
                                pass
                        else:
                            stderr_clean_lines.append(line)
                    return dt_ms, rss_mib, proc.returncode, proc.stdout, "\n".join(stderr_clean_lines)
                elif usr_time and is_darwin:
                    full_cmd = [usr_time, "-l"] + run_cmd_args
                    t0 = time.perf_counter()
                    proc = subprocess.run(
                        full_cmd,
                        cwd=run_cwd,
                        env=run_env_local,
                        stdin=stdin_file,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        timeout=timeout_s,
                        check=False,
                    )
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                    rss_mib = None
                    stderr_clean_lines = []
                    for line in proc.stderr.splitlines():
                        m_rss = re.search(r"(\d+)\s+maximum resident set size", line)
                        if m_rss:
                            rss_mib = int(m_rss.group(1)) / (1024.0 * 1024.0)
                        else:
                            stderr_clean_lines.append(line)
                    return dt_ms, rss_mib, proc.returncode, proc.stdout, "\n".join(stderr_clean_lines)
                else:
                    # Fallback (e.g., DietPi Linux without /usr/bin/time): use Popen + wait4 for exact ru_maxrss.
                    t0 = time.perf_counter()
                    p = subprocess.Popen(
                        run_cmd_args,
                        cwd=run_cwd,
                        env=run_env_local,
                        stdin=stdin_file,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                    )
                    out_b = bytearray()
                    err_b = bytearray()
                    import selectors
                    sel = selectors.DefaultSelector()
                    assert p.stdout is not None and p.stderr is not None
                    sel.register(p.stdout, selectors.EVENT_READ, out_b)
                    sel.register(p.stderr, selectors.EVENT_READ, err_b)
                    deadline = t0 + timeout_s
                    while sel.get_map():
                        rem = deadline - time.perf_counter()
                        if rem <= 0:
                            p.kill()
                            p.wait()
                            raise subprocess.TimeoutExpired(run_cmd_args, timeout_s)
                        for key, _ in sel.select(timeout=min(rem, 0.25)):
                            chunk = os.read(key.fileobj.fileno(), 65536)
                            if not chunk:
                                sel.unregister(key.fileobj)
                            else:
                                key.data.extend(chunk)
                    sel.close()
                    _, status, rusage = os.wait4(p.pid, 0)
                    dt_ms = (time.perf_counter() - t0) * 1000.0
                    rc = os.waitstatus_to_exitcode(status)
                    rss_mib = (rusage.ru_maxrss / (1024.0 * 1024.0)) if is_darwin else (rusage.ru_maxrss / 1024.0)
                    return dt_ms, rss_mib, rc, out_b.decode("utf-8", "replace"), err_b.decode("utf-8", "replace")
            finally:
                if stdin_file is not None:
                    stdin_file.close()

    try:
        for _ in range(warmup):
            _, _, rc, out, err = _run_once()
            if not verify_outcome(lang, case, rc, out, err):
                return {
                    "status": "wrong_verdict",
                    "rc": rc,
                    "detail": (err or out).strip()[:240],
                }
        times_ms: list[float] = []
        rss_mibs: list[float] = []
        for _ in range(runs):
            dt_ms, rss_mib, rc, out, err = _run_once()
            if not verify_outcome(lang, case, rc, out, err):
                return {
                    "status": "wrong_verdict",
                    "rc": rc,
                    "detail": (err or out).strip()[:240],
                }
            times_ms.append(dt_ms)
            if rss_mib is not None:
                rss_mibs.append(rss_mib)
        return {
            "status": "ok",
            "median_ms": round(statistics.median(times_ms), 3),
            "min_ms": round(min(times_ms), 3),
            "max_ms": round(max(times_ms), 3),
            "rss_mib": round(statistics.median(rss_mibs), 2) if rss_mibs else None,
            "samples": runs,
        }
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "timeout_s": timeout_s}


def load_self_host_sources() -> list[str]:
    manifest = ROOT / "self_host" / "sources.txt"
    return [
        str(ROOT / "self_host" / line.strip())
        for line in manifest.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def measure_self_host_prove_only(bin_path: str, runs: int, warmup: int, env: dict[str, str]) -> dict:
    srcs = load_self_host_sources()
    n_files = len(srcs)
    dummy_case = {"id": f"self_host_{n_files}_files", "expect_pass": True}
    res = measure_command([bin_path, "--prove-only", "--prove-strict"] + srcs, "dew", dummy_case, runs=runs, warmup=warmup, timeout_s=60, env=env)
    res["file_count"] = n_files
    return res


def parse_existing_results_md(md_path: Path) -> tuple[dict[str, str], dict[str, dict[str, dict]], dict | None]:
    """Parse previously recorded verifier versions, per-case latency/RSS, and scale benchmark from RESULTS.md."""
    versions: dict[str, str] = {}
    measurements: dict[str, dict[str, dict]] = {}
    self_host: dict | None = None
    if not md_path.is_file():
        return versions, measurements, self_host
    section = ""
    lat_cols: list[str | None] = []
    for raw_line in md_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("## Toolchains"):
            section = "tools"
            continue
        if line.startswith("## Verification Latency"):
            section = "lat"
            lat_cols = []
            continue
        if line.startswith("## Scale Benchmark"):
            section = "scale"
            continue
        if line.startswith("## "):
            section = ""
            continue
        if section == "scale":
            m_sh = re.search(
                r"\((\d+)\s+files,.*?\*\*([0-9.]+)\s*ms\*\*\s+median\s+\(min\s+([0-9.]+)\s*ms,\s+max\s+([0-9.]+)\s*ms\)(?:,\s+peak\s+RSS\s+\*\*([0-9.]+)\s*MiB\*\*)?",
                line,
            )
            if m_sh:
                self_host = {
                    "status": "ok",
                    "file_count": int(m_sh.group(1)),
                    "median_ms": float(m_sh.group(2)),
                    "min_ms": float(m_sh.group(3)),
                    "max_ms": float(m_sh.group(4)),
                    "rss_mib": float(m_sh.group(5)) if m_sh.group(5) else None,
                }
            continue
        if not line.startswith("|"):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", c) for c in cols):
            continue
        if section == "tools" and len(cols) >= 3 and cols[0] != "Verifier":
            lang = LABEL_TO_LANG.get(cols[0])
            if lang and cols[1] == "measured":
                ver = cols[2].strip("`")
                if ver and ver != "—":
                    versions[lang] = ver
        elif section == "lat" and len(cols) >= 3:
            if cols[0] == "Benchmark":
                lat_cols = [LABEL_TO_LANG.get(h) for h in cols[2:]]
                continue
            cid = cols[0].strip("`")
            for idx, lang in enumerate(lat_cols):
                if not lang or idx + 2 >= len(cols):
                    continue
                m = re.search(r"\*\*([0-9.]+)\s*ms\*\*(?:\s*\(([0-9.]+)\s*MiB\))?", cols[idx + 2])
                if m:
                    measurements.setdefault(lang, {})[cid] = {
                        "status": "ok",
                        "median_ms": float(m.group(1)),
                        "rss_mib": float(m.group(2)) if m.group(2) else None,
                    }
    return versions, measurements, self_host


def render_markdown(results: dict, active_langs: list[str], tools: dict) -> str:
    lines: list[str] = []
    lines.append("# Dewdrop Formal Verification Benchmarks")
    lines.append("")
    lines.append(
        f"Measured on `{results['host']['machine']}` ({results['host']['os']}), "
        f"`{results['config']['runs']}` runs after `{results['config']['warmup']}` warmup "
        f"(cold CLI process invocation, prove-only mode with zero codegen where supported)."
    )
    lines.append("")
    lines.append("## Toolchains")
    lines.append("")
    lines.append("| Verifier | Status | Version |")
    lines.append("| --- | --- | --- |")
    for lang in ALL_LANGS:
        info = tools[lang]
        status = "measured" if lang in active_langs else ("available (skipped)" if info["bin"] else "not installed")
        ver = info["version"] or "—"
        lines.append(f"| {LANG_LABELS[lang]} | {status} | `{ver}` |")
    lines.append("")

    lines.append("## Verification Latency (median ms) & Peak RSS (MiB)")
    lines.append("")
    header = "| Benchmark | Class | " + " | ".join(LANG_LABELS[l] for l in active_langs) + " |"
    sep = "| --- | --- | " + " | ".join(["---:"] * len(active_langs)) + " |"
    lines.append(header)
    lines.append(sep)
    for case in results["cases"]:
        cid = case["id"]
        row = [f"`{cid}`", case["category"]]
        for lang in active_langs:
            entry = results["measurements"].get(lang, {}).get(cid)
            if not entry or entry["status"] == "missing":
                row.append("—")
            elif entry["status"] == "ok":
                rss = f" ({entry['rss_mib']:.2f} MiB)" if entry.get("rss_mib") is not None else ""
                row.append(f"**{entry['median_ms']:.2f} ms**{rss}")
            else:
                row.append(f"`{entry['status']}`")
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    if "dew" in active_langs and len(active_langs) > 1:
        lines.append("## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)")
        lines.append("")
        lines.append("| Verifier | Geo-mean time vs Dewdrop | Cases compared |")
        lines.append("| --- | ---: | ---: |")
        dew_m = results["measurements"].get("dew", {})
        for lang in active_langs:
            if lang == "dew":
                continue
            ratios = []
            for case in results["cases"]:
                cid = case["id"]
                d = dew_m.get(cid)
                o = results["measurements"].get(lang, {}).get(cid)
                if d and o and d["status"] == "ok" and o["status"] == "ok" and d["median_ms"] > 0:
                    ratios.append(o["median_ms"] / d["median_ms"])
            if ratios:
                gmean = math.exp(sum(math.log(r) for r in ratios) / len(ratios))
                lines.append(f"| {LANG_LABELS[lang]} | {gmean:.2f}x | {len(ratios)}/{len(results['cases'])} |")
        lines.append("")

    if results.get("self_host_prove_only"):
        sh = results["self_host_prove_only"]
        n_files = sh.get("file_count") or len(load_self_host_sources())
        lines.append(f"## Scale Benchmark: Full `self_host/` Compiler ({n_files} files, 0 `assume`s)")
        lines.append("")
        if sh["status"] == "ok":
            rss_s = f", peak RSS **{sh['rss_mib']:.2f} MiB**" if sh.get("rss_mib") is not None else ""
            lines.append(
                f"- `dewdrop-dew --prove-only --prove-strict` ({n_files} files, zero emitted bytes): "
                f"**{sh['median_ms']:.2f} ms** median (min {sh['min_ms']:.2f} ms, max {sh['max_ms']:.2f} ms){rss_s}"
            )
        else:
            lines.append(f"- `dewdrop-dew --prove-only --prove-strict`: `{sh['status']}`")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lang", action="append", choices=ALL_LANGS, help="verifier(s) to run (default: all installed)")
    ap.add_argument("--case", action="append", help="filter benchmark case id(s) by substring")
    ap.add_argument("--runs", type=int, default=7, help="measured runs per case (default: 7)")
    ap.add_argument("--warmup", type=int, default=1, help="warmup runs per case (default: 1)")
    ap.add_argument("--timeout", type=int, default=60, help="per-run timeout in seconds (default: 60)")
    ap.add_argument("--include-self-host", action="store_true", help="also benchmark full self_host --prove-only --prove-strict")
    ap.add_argument("--refresh-exports", action="store_true", help="force regenerating cached bee-lean/leap-kernel NDJSON exports")
    ap.add_argument("--ndjson-dir", type=Path, default=None, help="directory containing cached leanexport .ndjson files")
    ap.add_argument("--use-cached-exports", action="store_true", help="reuse existing .ndjson files without invoking leanexport")
    ap.add_argument(
        "--merge-existing",
        action="store_true",
        help="when writing RESULTS.md, preserve columns for verifiers not installed in this run",
    )
    ap.add_argument("--report", action="store_true", help="write markdown report and JSON results")
    ap.add_argument("--report-md", type=Path, default=None, help="override output markdown report path (default: benchmarks/formal/RESULTS.md)")
    ap.add_argument("--report-json", type=Path, default=None, help="override output JSON path (default: build/benchmarks/formal/results.json)")
    ap.add_argument("--list", action="store_true", help="list benchmarks and detected toolchains, then exit")
    args = ap.parse_args()

    export_dir = args.ndjson_dir or (
        Path(os.environ["FORMAL_NDJSON_DIR"]) if os.environ.get("FORMAL_NDJSON_DIR") else (OUT_DIR / "bee_lean")
    )

    run_env = _mise_env()
    tools = detect_tools(run_env)
    if tools.get("lean", {}).get("bin") and not run_env.get("CLEVER_LEAN"):
        run_env["CLEVER_LEAN"] = tools["lean"]["bin"]
    selected_cases = CASES
    if args.case:
        selected_cases = [c for c in CASES if any(f in c["id"] for f in args.case)]
        if not selected_cases:
            print(f"no cases matched {args.case}", file=sys.stderr)
            return 2

    if args.list:
        print("Detected verifiers:")
        for lang in ALL_LANGS:
            info = tools[lang]
            print(f"  {lang:<8} {info['bin'] or 'not installed':<45} {info['version'] or ''}")
        print("\nBenchmark cases:")
        for c in selected_cases:
            tag = "PASS" if c["expect_pass"] else "REFUTE"
            print(f"  {c['id']:<26} [{c['category']:<8} {tag:<6}] {c['desc']}")
        return 0

    requested_langs = args.lang if args.lang else ALL_LANGS
    active_langs: list[str] = []
    for lang in requested_langs:
        if tools[lang]["bin"]:
            active_langs.append(lang)
        elif args.lang:
            print(f"error: requested verifier '{lang}' is not installed", file=sys.stderr)
            return 2
    if not active_langs:
        print("error: no formal verifiers detected (build dewdrop with `just self-host && just dew`)", file=sys.stderr)
        return 2

    if any(l in active_langs for l in ("leap_kernel", "bee_lean", "doppio")):
        try:
            export_dir = ensure_bee_lean_exports(
                selected_cases,
                tools["lean"]["bin"],
                run_env,
                refresh=args.refresh_exports,
                export_dir=export_dir,
                use_cached_only=args.use_cached_exports,
            )
        except (RuntimeError, subprocess.SubprocessError) as exc:
            print(f"error preparing leap-kernel/bee-lean/doppio exports: {exc}", file=sys.stderr)
            return 2

    measurements: dict[str, dict[str, dict]] = {}
    any_fail = False
    for lang in active_langs:
        bin_path = tools[lang]["bin"]
        assert bin_path is not None
        print(f"\n=== {LANG_LABELS[lang]} ({tools[lang]['version'] or bin_path}) ===", flush=True)
        measurements[lang] = {}
        for case in selected_cases:
            if lang in case.get("skip_langs", ()):
                measurements[lang][case["id"]] = {"status": "missing"}
                continue
            cmd, src = case_command(lang, bin_path, case, export_dir=export_dir)
            if not src.exists():
                measurements[lang][case["id"]] = {"status": "missing"}
                continue
            res = measure_command(
                cmd,
                lang,
                case,
                runs=args.runs,
                warmup=args.warmup,
                timeout_s=args.timeout,
                env=run_env,
                src_path=src,
            )
            measurements[lang][case["id"]] = res
            if res["status"] == "ok":
                rss_s = f"  RSS={res['rss_mib']:5.2f} MiB" if res.get("rss_mib") is not None else ""
                print(f"  {case['id']:<26} median={res['median_ms']:7.2f} ms (min={res['min_ms']:6.2f}, max={res['max_ms']:6.2f}){rss_s}", flush=True)
            else:
                any_fail = True
                print(f"  {case['id']:<26} FAILED ({res['status']}): {res.get('detail', '')}", flush=True)

    sh_result = None
    if args.include_self_host and tools["dew"]["bin"]:
        n_files = len(load_self_host_sources())
        sh_label = f"self_host_{n_files}_files"
        print(f"\n=== Full self_host/ compiler ({n_files} files, --prove-only --prove-strict) ===")
        sh_result = measure_self_host_prove_only(tools["dew"]["bin"], runs=max(3, min(args.runs, 5)), warmup=1, env=run_env)
        if sh_result["status"] == "ok":
            rss_s = f"  RSS={sh_result['rss_mib']:5.2f} MiB" if sh_result.get("rss_mib") is not None else ""
            print(f"  {sh_label:<26} median={sh_result['median_ms']:7.2f} ms (min={sh_result['min_ms']:6.2f}, max={sh_result['max_ms']:.2f}){rss_s}")
        else:
            any_fail = True
            print(f"  {sh_label} FAILED: {sh_result}")

    report_langs = list(active_langs)
    report_tools = {k: dict(v) for k, v in tools.items()}
    report_measurements = {k: dict(v) for k, v in measurements.items()}
    report_md_path = args.report_md or (FORMAL_DIR / "RESULTS.md")
    report_json_path = args.report_json or (OUT_DIR / "results.json")
    report_cases = list(selected_cases)
    if args.merge_existing:
        prev_versions, prev_measurements, prev_self_host = parse_existing_results_md(report_md_path)
        for lang, prev_cases in prev_measurements.items():
            if not prev_cases:
                continue
            if lang not in report_measurements:
                report_measurements[lang] = prev_cases
            else:
                merged = dict(prev_cases)
                merged.update(report_measurements[lang])
                report_measurements[lang] = merged
            if lang in prev_versions and (
                not report_tools[lang].get("version") or report_tools[lang]["version"] == "unknown"
                or (lang not in active_langs)
            ):
                report_tools[lang]["version"] = prev_versions[lang]
        if sh_result is None and prev_self_host is not None:
            sh_result = prev_self_host
        report_langs = [lang for lang in ALL_LANGS if lang in report_measurements]
        if args.case:
            report_cases = list(CASES)

    payload = {
        "host": {
            "os": f"{platform.system().lower()}-{platform.machine()}",
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "config": {"runs": args.runs, "warmup": args.warmup, "timeout_s": args.timeout},
        "tools": report_tools,
        "cases": report_cases,
        "measurements": report_measurements,
        "self_host_prove_only": sh_result,
    }

    if args.report:
        report_json_path.parent.mkdir(parents=True, exist_ok=True)
        report_md_path.parent.mkdir(parents=True, exist_ok=True)
        report_json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        md = render_markdown(payload, report_langs, report_tools)
        report_md_path.write_text(md, encoding="utf-8")
        print(f"\nWrote {report_md_path} and {report_json_path}")

    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main())
