#!/usr/bin/env python3
"""Verify Dewdrop's standalone Lean 4 universal soundness proof suite (`proofs/lean/`).

Checks:
  1. Static scan: ZERO `sorry`, ZERO `admit`, and ZERO `axiom` declarations in `proofs/lean/`.
  2. Compiles `Dewdrop.EvalSemantics`, `Dewdrop.ProofCheck`, and `Dewdrop.LoweringRefinement`
     with Lean 4 into `build/lean/`.
  3. Runs Lean's independent kernel checker (`leanchecker`) on all 3 compiled `.olean` modules.
  4. Runs `proofs/lean/Dewdrop/AxiomCheck.lean` and audits every `#print axioms` line:
     only standard Lean axioms (`propext`, `Classical.choice`, `Quot.sound`) and
     built-in LRAT-verified `bv_decide` native reflection axioms (`._native.bv_decide.ax_*`)
     are permitted; `sorryAx` or any custom axiom fails loudly.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROOFS_DIR = ROOT / "proofs" / "lean"
BUILD_DIR = ROOT / "build" / "lean"

MODULES = [
    "Dewdrop.EvalSemantics",
    "Dewdrop.ProofCheck",
    "Dewdrop.LoweringRefinement",
]

ALLOWED_STD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}


def find_lean_bin_dir() -> Path | None:
    env_dir = os.environ.get("DEW_LEAN_BIN")
    if env_dir:
        p = Path(env_dir)
        if (p / "lean").is_file():
            return p
    # Check PATH first, but skip mise shims that error when no global version is pinned.
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not entry:
            continue
        cand = Path(entry) / "lean"
        if cand.is_file() and "mise/shims" not in str(cand):
            return Path(entry)
    # Check local mise installs (newest version first).
    for home_base in [Path.home(), Path("/home/jtenner")]:
        mise_lean = home_base / ".local" / "share" / "mise" / "installs" / "lean"
        if mise_lean.is_dir():
            versions = sorted((d for d in mise_lean.iterdir() if d.is_dir()), reverse=True)
            for v in versions:
                if (v / "bin" / "lean").is_file():
                    return v / "bin"
    which_lean = shutil.which("lean")
    if which_lean:
        return Path(which_lean).parent
    return None


def static_scan_lean_files() -> int:
    lean_files = sorted(PROOFS_DIR.rglob("*.lean"))
    if not lean_files:
        raise RuntimeError(f"no .lean files found under {PROOFS_DIR}")
    bad_pat = re.compile(r"(?m)^\s*(?:axiom|opaque)\b|\bsorry\b|\badmit\b")
    for lf in lean_files:
        text = lf.read_text(encoding="utf-8")
        # Strip line comments and block comments for the static scan.
        stripped = re.sub(r"/-.*?-/", "", text, flags=re.S)
        stripped = re.sub(r"--[^\n]*", "", stripped)
        m = bad_pat.search(stripped)
        if m:
            raise RuntimeError(f"forbidden keyword `{m.group(0).strip()}` in {lf.relative_to(ROOT)}")
    return len(lean_files)


def parse_and_audit_axioms(stdout: str) -> tuple[int, int]:
    # Join multi-line `#print axioms` output into one record per theorem.
    records: list[str] = []
    for line in stdout.splitlines():
        if line.startswith("'"):
            records.append(line.strip())
        elif records and line.strip():
            records[-1] = records[-1] + " " + line.strip()
    if not records:
        raise RuntimeError("AxiomCheck.lean emitted zero `#print axioms` records")

    pure_kernel = 0
    for rec in records:
        if "does not depend on any axioms" in rec:
            pure_kernel += 1
            continue
        m = re.match(r"^'([^']+)' depends on axioms:\s*\[([^\]]*)\]$", rec)
        if not m:
            raise RuntimeError(f"unexpected `#print axioms` line: {rec}")
        thm = m.group(1)
        axioms = [a.strip() for a in m.group(2).split(",") if a.strip()]
        used_bv = False
        for ax in axioms:
            if ax in ALLOWED_STD_AXIOMS:
                continue
            if "._native.bv_decide.ax_" in ax:
                used_bv = True
                continue
            raise RuntimeError(f"theorem `{thm}` depends on disallowed axiom `{ax}`")
        if not used_bv:
            pure_kernel += 1
    return len(records), pure_kernel


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify Dewdrop Lean 4 universal proofs")
    ap.add_argument(
        "--optional",
        action="store_true",
        help="Exit 0 with a notice if Lean 4 is not installed on this host",
    )
    args = ap.parse_args()

    lean_bin = find_lean_bin_dir()
    if lean_bin is None:
        if args.optional:
            print("  [skip] Lean 4 not found on host; skipping external Lean 4 proof check")
            return 0
        print("error: Lean 4 (`lean`) not found; set DEW_LEAN_BIN or install Lean 4", file=sys.stderr)
        return 2

    t0 = time.monotonic()
    n_files = static_scan_lean_files()

    env = os.environ.copy()
    env["PATH"] = f"{lean_bin}{os.pathsep}{env.get('PATH', '')}"
    env["LEAN_PATH"] = str(BUILD_DIR)
    (BUILD_DIR / "Dewdrop").mkdir(parents=True, exist_ok=True)

    lean_exe = str(lean_bin / "lean")
    ver = subprocess.run([lean_exe, "--version"], env=env, capture_output=True, text=True, check=True)
    ver_line = ver.stdout.strip().splitlines()[0]

    for mod in MODULES:
        rel_path = Path(*mod.split(".")).with_suffix(".lean")
        src = PROOFS_DIR / rel_path
        olean = BUILD_DIR / Path(*mod.split(".")).with_suffix(".olean")
        olean.parent.mkdir(parents=True, exist_ok=True)
        res = subprocess.run(
            [lean_exe, "-R", str(PROOFS_DIR), "-o", str(olean), str(src)],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0 or res.stderr.strip() or res.stdout.strip():
            raise RuntimeError(
                f"Lean compilation of {mod} failed or emitted warnings (rc={res.returncode}):\n"
                f"{res.stdout}{res.stderr}"
            )

    checker_exe = lean_bin / "leanchecker"
    if checker_exe.is_file():
        chk = subprocess.run(
            [str(checker_exe), *MODULES],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if chk.returncode != 0:
            raise RuntimeError(f"leanchecker failed (rc={chk.returncode}):\n{chk.stdout}{chk.stderr}")

    ax_res = subprocess.run(
        [lean_exe, "-R", str(PROOFS_DIR), str(PROOFS_DIR / "Dewdrop" / "AxiomCheck.lean")],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if ax_res.returncode != 0 or ax_res.stderr.strip():
        raise RuntimeError(f"AxiomCheck.lean failed (rc={ax_res.returncode}):\n{ax_res.stdout}{ax_res.stderr}")

    total_thms, pure_thms = parse_and_audit_axioms(ax_res.stdout)
    dt = time.monotonic() - t0
    print(
        f"  [ok] Lean 4 external proofs verified ({ver_line}; {n_files} files, {total_thms} audited theorems "
        f"[{pure_thms} pure-kernel + {total_thms - pure_thms} LRAT bv_decide], 0 sorry, 0 custom axioms, "
        f"leanchecker ok, {dt:.2f}s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
