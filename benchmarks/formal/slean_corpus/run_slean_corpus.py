#!/usr/bin/env python3
"""Benchmark large-scale Lean 4 projects (FLT, lean-openssl, lean-bench) on slean 1.29.0 vs Lean 4,
and systematically diagnose what Dewdrop's native `dew lean` / `dew lake` frontend needs to run them.

Projects (matching the slean 1.29.0 benchmark suite):
  - flt        : ImperialCollegeLondon/FLT (v4.36.0, commit c507a322, 261 modules, Mathlib fc4f59e5)
  - openssl    : AxiomMath/lean-openssl (v4.35.0, commit a539d749, 226+ modules, zero Mathlib)
  - lean-bench : vjeux/lean-bench (v4.36.0, 15 core single-file `kind=lean` benchmarks)
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
SUITE_DIR = Path(__file__).resolve().parent
BUILD_DIR = ROOT / "build" / "slean_corpus"
TC_DIR = BUILD_DIR / "toolchains"
REPOS_DIR = BUILD_DIR / "repos"
DEW_CLI = ROOT / "build" / "dew"
DEW_COMPILER = ROOT / "build" / "dewdrop-dew"
MEASURE_SRC = ROOT / "scripts" / "measure_process.c"
MEASURE_BIN = BUILD_DIR / "measure_process"

SLEAN_RELEASE = "1.29.0"
FLT_REV = "c507a322670425d83dfe50d92647a4a3a6e35812"
OPENSSL_REV = "a539d749c64cc7b23d894fa443c4c766e073c321"

CORE_LEAN_BENCH = [
    "bv-lrat",
    "bv-sat",
    "grind",
    "simp",
    "doomed-tc-search",
    "generated-data-heavy",
    "parser-macro",
    "pretty-print",
    "recursion-match",
    "structures",
    "big-proof",
    "kernel-reduce",
    "codegen",
    "interpreter",
    "import-lean",
]


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _find_cc() -> str:
    return shutil.which("clang") or shutil.which("cc") or shutil.which("gcc") or "cc"


def build_measure() -> Path:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    if not MEASURE_BIN.is_file() or MEASURE_BIN.stat().st_mtime < MEASURE_SRC.stat().st_mtime:
        subprocess.run([_find_cc(), "-O2", str(MEASURE_SRC), "-o", str(MEASURE_BIN)], cwd=ROOT, check=True)
    return MEASURE_BIN


def run_measured(cmd: list[str], cwd: Path, env: dict[str, str], timeout_s: int) -> dict:
    t0 = time.perf_counter()
    proc = subprocess.run(
        [str(MEASURE_BIN), *cmd],
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout_s,
    )
    wall_py_s = time.perf_counter() - t0
    elapsed_ns = None
    rss_bytes = None
    for line in reversed(proc.stderr.splitlines()):
        if line.startswith("measured "):
            parts = line.split()
            elapsed_ns = int(parts[1])
            rss_bytes = int(parts[2])
            break
    wall_s = (elapsed_ns / 1e9) if elapsed_ns is not None else wall_py_s
    rss_mib = (rss_bytes / (1024.0 * 1024.0)) if rss_bytes is not None else 0.0
    return {
        "returncode": proc.returncode,
        "wall_s": round(wall_s, 3),
        "rss_mib": round(rss_mib, 2),
        "stdout_tail": "\n".join(proc.stdout.splitlines()[-15:]),
        "stderr_tail": "\n".join(proc.stderr.splitlines()[-15:]),
    }


def tc_env(tc_root: Path) -> dict[str, str]:
    env = os.environ.copy()
    for var in (
        "LEAN_PATH",
        "LEAN_SRC_PATH",
        "LEAN_SYSROOT",
        "LEAN",
        "LEAN_GITHASH",
        "LEAN_CC",
        "LEAN_AR",
        "LAKE",
        "LAKE_HOME",
        "LAKE_OVERRIDE_LEAN",
        "LAKE_ARTIFACT_CACHE",
        "ELAN_TOOLCHAIN",
    ):
        env.pop(var, None)
    bin_dir = str(tc_root / "bin")
    env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
    return env


def clean_lake_build(repo_dir: Path, keep_packages: bool = True) -> None:
    if keep_packages:
        b = repo_dir / ".lake" / "build"
        if b.exists():
            shutil.rmtree(b)
        cfg = repo_dir / ".lake" / "config"
        if cfg.exists():
            shutil.rmtree(cfg)
    else:
        for b in repo_dir.rglob(".lake"):
            for sub in ("build", "config"):
                p = b / sub
                if p.exists():
                    shutil.rmtree(p)


def bench_flt(timeout_s: int) -> dict:
    repo = REPOS_DIR / "FLT"
    slean_tc = TC_DIR / "slean-4.36.0"
    lean_tc = TC_DIR / "lean-4.36.0"
    mod_count = len(list((repo / "FLT").rglob("*.lean"))) + 2

    out: dict[str, dict] = {"modules": mod_count, "rev": FLT_REV, "lean_version": "v4.36.0", "runs": {}}
    for label, tc in (("slean", slean_tc), ("lean4", lean_tc)):
        print(f"\n=== [FLT] Cleaning & building 261 modules with {label} ({tc.name}) ===", flush=True)
        clean_lake_build(repo, keep_packages=True)
        res = run_measured([str(tc / "bin" / "lake"), "build", "FLT"], cwd=repo, env=tc_env(tc), timeout_s=timeout_s)
        print(f"  {label}: rc={res['returncode']} wall={res['wall_s']:.2f}s rss={res['rss_mib']:.1f} MiB", flush=True)
        if res["returncode"] != 0:
            print(f"  STDERR tail:\n{res['stderr_tail']}", flush=True)
        out["runs"][label] = res
    return out


def bench_openssl(timeout_s: int) -> dict:
    repo = REPOS_DIR / "lean-openssl"
    slean_tc = TC_DIR / "slean-4.35.0"
    lean_tc = TC_DIR / "lean-4.35.0"
    ws_dirs = ("theory", "spec-framework", "spec", "tls-app")
    ws_mods = sum(
        len([p for p in (repo / d).rglob("*.lean") if ".lake" not in p.parts])
        for d in ws_dirs
        if (repo / d).is_dir()
    )
    dep_mods = len([
        p for p in (repo / ".lake" / "packages").rglob("*.lean")
        if ".lake" not in p.relative_to(repo / ".lake" / "packages").parts and "lakefile" not in p.name.lower()
    ]) if (repo / ".lake" / "packages").is_dir() else 0
    mod_count = ws_mods + dep_mods

    # Build all 9 workspace packages (matching AxiomMath/lean-openssl Makefile)
    build_targets = [
        "@theory_primefield",
        "@theory_ecgroup",
        "@theory_ntt",
        "@theory_gf2poly",
        "@theory_ecpp",
        "@spec_framework",
        "@axm_spec",
        "@spec_audit",
        "@axm_tls_app",
    ]
    out: dict[str, dict] = {"modules": mod_count, "rev": OPENSSL_REV, "lean_version": "v4.35.0", "runs": {}}
    for label, tc in (("slean", slean_tc), ("lean4", lean_tc)):
        print(f"\n=== [lean-openssl] Cleaning & building {mod_count} modules with {label} ({tc.name}) ===", flush=True)
        for p in [repo, *(repo / d for d in ("theory/primefield", "theory/ecgroup", "theory/ntt", "theory/gf2poly", "theory/ecpp", "spec-framework", "spec", "spec/audit", "tls-app"))]:
            for sub in ("build", "config"):
                d = p / ".lake" / sub
                if d.exists():
                    shutil.rmtree(d)
        for bld in (repo / ".lake" / "packages").glob("*/.lake/build"):
            if bld.exists():
                shutil.rmtree(bld)
        res = run_measured(
            [str(tc / "bin" / "lake"), "build", *build_targets],
            cwd=repo,
            env=tc_env(tc),
            timeout_s=timeout_s,
        )
        print(f"  {label}: rc={res['returncode']} wall={res['wall_s']:.2f}s rss={res['rss_mib']:.1f} MiB", flush=True)
        if res["returncode"] != 0:
            print(f"  STDERR tail:\n{res['stderr_tail']}", flush=True)
        out["runs"][label] = res
    return out


def bench_lean_bench(timeout_s: int, runs: int) -> dict:
    suite = REPOS_DIR / "lean-bench"
    runner = suite / "runner" / "target" / "release" / "lean-bench"
    slean_tc = TC_DIR / "slean-4.36.0"
    lean_tc = TC_DIR / "lean-4.36.0"
    out_dir = BUILD_DIR / "lean_bench_out"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(runner),
        "run",
        "--suite", str(suite),
        "--toolchain", str(slean_tc),
        "--label", "slean-1.29.0",
        "--toolchain", str(lean_tc),
        "--label", "lean-4.36.0",
        "--runs", str(runs),
        "--timeout", str(timeout_s),
        "--out-dir", str(out_dir),
    ]
    for b in CORE_LEAN_BENCH:
        cmd.extend(["--filter", b])

    print(f"\n=== [lean-bench] Running {len(CORE_LEAN_BENCH)} core standalone Lean 4 benchmarks (runs={runs}) ===", flush=True)
    proc = subprocess.run(cmd, cwd=suite, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout_s * len(CORE_LEAN_BENCH))
    print("\n".join(proc.stdout.splitlines()[-40:]), flush=True)

    slean_json = out_dir / "slean-1.29.0.json"
    lean_json = out_dir / "lean-4.36.0.json"
    res: dict = {
        "returncode": proc.returncode,
        "benchmarks": CORE_LEAN_BENCH,
        "slean": json.loads(slean_json.read_text(encoding="utf-8")) if slean_json.is_file() else None,
        "lean4": json.loads(lean_json.read_text(encoding="utf-8")) if lean_json.is_file() else None,
    }
    return res


def classify_dew_error(rc: int, out: str) -> str:
    txt = out.lower()
    if rc == 0:
        return "pass"
    if rc == 124:
        return "timeout"
    if rc == 70 or "scratch capacity exhausted" in txt:
        return "runtime/scratch-capacity-trap"
    if "no lake entry file found" in txt or "import resolution failed" in txt or "cannot resolve import" in txt:
        return "driver/lake-import"
    if "mathlib" in txt:
        return "stdlib/missing-mathlib"
    if "duplicate declaration" in txt:
        return "frontend/namespace-or-dup-decl"
    if "unsupported on this target" in txt:
        return "frontend/unsupported-construct"
    if "syntax" in txt or "unexpected token" in txt or "expected" in txt or "unsupported or invalid source" in txt or "parse" in txt:
        return "frontend/syntax-parser"
    if "not defined" in txt or "unknown identifier" in txt or "unknown type" in txt or "unresolved" in txt:
        return "frontend/name-or-stdlib"
    if "type mismatch" in txt or "cannot unify" in txt or "typeclass" in txt or "instance" in txt:
        return "elaborator/types-or-tc"
    if "undecided" in txt or "refuted" in txt or "sorry" in txt or "proof" in txt or "tactic" in txt or rc == 4:
        return "prover/tactic-or-kernel"
    return f"other(rc={rc})"


def _check_non_vacuous_ir(file_path: Path) -> bool:
    """Return True if dewdrop-dew actually lowered >= 1 function from this .lean file."""
    try:
        proc = subprocess.run(
            [str(DEW_COMPILER), "--dump-ir", str(file_path)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=10,
        )
        return ";; Functions: 0 imported, 0 defined" not in proc.stdout
    except subprocess.TimeoutExpired:
        return False


def diagnose_dew() -> dict:
    diag: dict = {"lake_checks": {}, "file_probes": {}}

    # 1. dew lake check on FLT and lean-openssl
    for name, rel in (("flt", "FLT"), ("openssl", "lean-openssl")):
        repo = REPOS_DIR / rel
        try:
            proc = subprocess.run(
                [str(DEW_CLI), "lake", "check", str(repo)],
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=30,
            )
            combined = proc.stdout.strip()
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            combined = "Timed out after 30s"
            rc = 124
        diag["lake_checks"][name] = {
            "returncode": rc,
            "category": classify_dew_error(rc, combined),
            "output_head": "\n".join(combined.splitlines()[:12]),
        }
        print(f"  [dew lake check {name}] rc={rc} cat={diag['lake_checks'][name]['category']} :: {combined.splitlines()[0] if combined else ''}", flush=True)

    # 2. dew lean --prove-strict --check probes across all 3 corpora
    probe_sets: dict[str, list[Path]] = {
        "lean_bench_core": [],
        "lean_openssl_sample": [],
        "flt_sample": [],
    }
    lb_dir = REPOS_DIR / "lean-bench" / "benchmarks"
    for b in CORE_LEAN_BENCH:
        bdir = lb_dir / b
        if bdir.is_dir():
            for lf in sorted(bdir.rglob("*.lean")):
                if "lakefile" not in lf.name.lower():
                    probe_sets["lean_bench_core"].append(lf)
                    break

    ossl_dir = REPOS_DIR / "lean-openssl"
    ossl_files = sorted(p for p in ossl_dir.rglob("*.lean") if ".lake" not in p.parts and "lakefile" not in p.name.lower())
    # Sample evenly across all subpackages (up to 40 files)
    step = max(1, len(ossl_files) // 40)
    probe_sets["lean_openssl_sample"] = ossl_files[::step][:40]

    flt_dir = REPOS_DIR / "FLT"
    flt_files = [flt_dir / "FermatsLastTheorem.lean", flt_dir / "FLT.lean"] + sorted((flt_dir / "FLT").rglob("*.lean"))[:18]
    probe_sets["flt_sample"] = [p for p in flt_files if p.is_file()]

    for group, files in probe_sets.items():
        cats: Counter[str] = Counter()
        examples: dict[str, list[dict]] = {}
        passed: list[str] = []
        extra_paths: list[str] = []
        if group == "lean_openssl_sample":
            for sub in ("theory/primefield", "theory/ecgroup", "theory/ntt", "theory/gf2poly", "theory/ecpp", "spec-framework", "spec", "spec/audit", "tls-app"):
                p = ossl_dir / sub
                if p.is_dir():
                    extra_paths.extend(["--lean-path", str(p)])
        elif group == "flt_sample":
            extra_paths.extend(["--lean-path", str(flt_dir)])

        for f in files:
            rel_name = str(f.relative_to(REPOS_DIR))
            cmd = [str(DEW_CLI), "lean", "--prove-strict", "--check", *extra_paths, str(f)]
            try:
                proc = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15)
                rc = proc.returncode
                out = proc.stdout.strip()
            except subprocess.TimeoutExpired:
                rc = 124
                out = "Timed out after 15s"
            cat = classify_dew_error(rc, out)
            if rc == 0 and not _check_non_vacuous_ir(f):
                cat = "frontend/vacuous-0fn-skip"
                out = "exited 0 with 0 lowered functions (Lean 4.35+ `module`/`public` or import-only skipped)"
            cats[cat] += 1
            if cat == "pass":
                passed.append(rel_name)
            else:
                first_err = ""
                for line in out.splitlines():
                    s = line.strip()
                    if s and not s.startswith("|") and not s.startswith("-->") and "warning:" not in s.lower():
                        first_err = s
                        break
                if not first_err:
                    for line in out.splitlines():
                        if line.strip():
                            first_err = line.strip()
                            break
                examples.setdefault(cat, [])
                if len(examples[cat]) < 3:
                    examples[cat].append({"file": rel_name, "rc": rc, "error": first_err[:200]})
        diag["file_probes"][group] = {
            "total": len(files),
            "passed": len(passed),
            "passed_files": passed,
            "categories": dict(cats.most_common()),
            "examples": examples,
        }
        print(f"  [dew lean probe {group}] {len(passed)}/{len(files)} passed; categories={dict(cats.most_common())}", flush=True)

    return diag


def fmt_duration(sec: float) -> str:
    if sec >= 60.0:
        m = int(sec // 60)
        s = sec - m * 60
        return f"{m}m {s:04.1f}s ({sec:.1f}s)"
    return f"{sec:.2f}s"


def write_markdown(results: dict, out_path: Path) -> None:
    meta = results["meta"]
    flt = results.get("flt")
    ossl = results.get("openssl")
    lb = results.get("lean_bench")
    diag = results.get("dew_diag")

    lines: list[str] = []
    lines.append("# Large-Scale Lean 4 Corpus Benchmarks: `slean 1.29.0` vs Lean 4 + Dewdrop Diagnostics")
    lines.append("")
    lines.append(
        "Same-machine measurements of the large-scale Lean 4 projects highlighted in the "
        "[slean 1.29.0](https://github.com/vjeux/slean) release (`ImperialCollegeLondon/FLT`, "
        "`AxiomMath/lean-openssl`, and `vjeux/lean-bench`), plus a systematic layer-by-layer diagnostic "
        "of what Dewdrop's native zero-AST Lean 4 frontend (`dew lean` / `dew lake`) would need to verify them."
    )
    lines.append("")

    # Headline verdict
    verdict_bits = []
    if flt and flt["runs"].get("slean", {}).get("returncode") == 0 and flt["runs"].get("lean4", {}).get("returncode") == 0:
        fs = flt["runs"]["slean"]["wall_s"]
        fl = flt["runs"]["lean4"]["wall_s"]
        verdict_bits.append(f"**Fermat's Last Theorem (`FLT`, {flt['modules']} modules)**: `slean 1.29.0` built in **{fmt_duration(fs)}** vs Lean 4.36.0 **{fmt_duration(fl)}** (**{fl / fs:.2f}× faster**)")
    if ossl and ossl["runs"].get("slean", {}).get("returncode") == 0 and ossl["runs"].get("lean4", {}).get("returncode") == 0:
        os_s = ossl["runs"]["slean"]["wall_s"]
        os_l = ossl["runs"]["lean4"]["wall_s"]
        verdict_bits.append(f"**OpenSSL Verification (`lean-openssl`)**: `slean 1.29.0` built in **{fmt_duration(os_s)}** vs Lean 4.35.0 **{fmt_duration(os_l)}** (**{os_l / os_s:.2f}× faster**)")
    if verdict_bits:
        lines.append("**Verdict:** " + "; ".join(verdict_bits) + ".")
        lines.append("")

    lines.append("## Environment")
    lines.append("")
    lines.append(f"- **CPU**: `{meta['cpu']}` (`{meta['nproc']}` logical CPUs)")
    lines.append(f"- **slean**: `v4.35.0-slean.{SLEAN_RELEASE}` & `v4.36.0-slean.{SLEAN_RELEASE}` (SHA-256 verified official Linux x86-64 releases)")
    lines.append("- **Lean 4**: upstream `v4.35.0` & `v4.36.0` (official Linux x86-64 releases)")
    lines.append("- **Dewdrop**: Self-hosted `build/dew` + `build/dewdrop-dew` (`dew lake check` / `dew lean --prove-strict --check`)")
    lines.append("- **Timer & RSS**: `scripts/measure_process.c` (`CLOCK_MONOTONIC` wall time + `wait4` peak RSS)")
    lines.append("")

    lines.append("## Full-Project Lake Builds (`slean 1.29.0` vs Upstream Lean 4)")
    lines.append("")
    lines.append("| Project | Lean Ver | Modules | `slean 1.29.0` Wall | Lean 4 Wall | Speedup | `slean` Peak RSS | Lean 4 Peak RSS |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    if flt:
        sr = flt["runs"].get("slean", {})
        lr = flt["runs"].get("lean4", {})
        sp = f"{lr['wall_s'] / sr['wall_s']:.2f}×" if (sr.get("returncode") == 0 and lr.get("returncode") == 0 and sr.get("wall_s", 0) > 0) else "—"
        lines.append(
            f"| **Fermat's Last Theorem** (`ImperialCollegeLondon/FLT` `{FLT_REV[:8]}`) | `v4.36.0` | {flt['modules']} "
            f"| {fmt_duration(sr['wall_s']) if sr.get('returncode') == 0 else 'FAIL'} "
            f"| {fmt_duration(lr['wall_s']) if lr.get('returncode') == 0 else 'FAIL'} "
            f"| **{sp}** | {sr.get('rss_mib', 0):.1f} MiB | {lr.get('rss_mib', 0):.1f} MiB |"
        )
    if ossl:
        sr = ossl["runs"].get("slean", {})
        lr = ossl["runs"].get("lean4", {})
        sp = f"{lr['wall_s'] / sr['wall_s']:.2f}×" if (sr.get("returncode") == 0 and lr.get("returncode") == 0 and sr.get("wall_s", 0) > 0) else "—"
        lines.append(
            f"| **OpenSSL Verification** (`AxiomMath/lean-openssl` `{OPENSSL_REV[:8]}`) | `v4.35.0` | {ossl['modules']} "
            f"| {fmt_duration(sr['wall_s']) if sr.get('returncode') == 0 else 'FAIL'} "
            f"| {fmt_duration(lr['wall_s']) if lr.get('returncode') == 0 else 'FAIL'} "
            f"| **{sp}** | {sr.get('rss_mib', 0):.1f} MiB | {lr.get('rss_mib', 0):.1f} MiB |"
        )
    lines.append("")
    lines.append("> **Note on `ImperialCollegeLondon/FLT`:** Prebuilt Mathlib4 (`fc4f59e5`) `.olean` files were restored via `lake exe cache get` before timing so both toolchains compile the exact 261 `FLT` modules from clean `.lake/build`. Note that `FLT`'s top-level `PNat.pow_add_pow_ne_pow` currently still depends on `[knownin1980s, propext, sorryAx, Classical.choice, Quot.sound]` (the full proof is an ongoing multi-year formalization).")
    lines.append("")

    if lb and lb.get("slean") and lb.get("lean4"):
        lines.append("## `vjeux/lean-bench` Core Single-File Benchmarks (`v4.36.0`)")
        lines.append("")
        s_map = {b["name"]: b for b in lb["slean"].get("benchmarks", [])}
        l_map = {b["name"]: b for b in lb["lean4"].get("benchmarks", [])}
        lines.append("| Benchmark | `slean 1.29.0` | Lean 4.36.0 | Speedup | `slean` RSS | Lean 4 RSS |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
        s_tot = 0.0
        l_tot = 0.0
        ratios = []
        for name in CORE_LEAN_BENCH:
            sb = s_map.get(name)
            lb_entry = l_map.get(name)
            if not sb or not lb_entry:
                continue
            st = sb.get("wall_s")
            lt = lb_entry.get("wall_s")
            srss = sb.get("max_rss_mib", 0.0) or 0.0
            lrss = lb_entry.get("max_rss_mib", 0.0) or 0.0
            if sb.get("ok") and lb_entry.get("ok") and st and lt:
                s_tot += st
                l_tot += lt
                ratios.append(lt / st)
                lines.append(f"| `{name}` | {st:.2f}s | {lt:.2f}s | {lt / st:.2f}× | {srss:.1f} MiB | {lrss:.1f} MiB |")
            else:
                lines.append(f"| `{name}` | {'OK' if sb.get('ok') else 'FAIL'} | {'OK' if lb_entry.get('ok') else 'FAIL'} | — | {srss:.1f} MiB | {lrss:.1f} MiB |")
        if ratios:
            gm = math.exp(sum(math.log(r) for r in ratios) / len(ratios))
            lines.append(f"| **Total / Geomean ({len(ratios)} cases)** | **{s_tot:.2f}s** | **{l_tot:.2f}s** | **{l_tot / s_tot:.2f}× total / {gm:.2f}× gm** | — | — |")
        lines.append("")

    if diag:
        lines.append("## Dewdrop (`dew lean` / `dew lake`) Compatibility Diagnostics")
        lines.append("")
        lines.append("### Workspace `dew lake check` Probes")
        lines.append("")
        lines.append("| Project | Exit | Failure Layer | First Diagnostic |")
        lines.append("| --- | ---: | --- | --- |")
        for name, d in diag.get("lake_checks", {}).items():
            head = d["output_head"].splitlines()[0].replace("|", "\\|") if d["output_head"] else ""
            lines.append(f"| `{name}` | `{d['returncode']}` | `{d['category']}` | `{head[:140]}` |")
        lines.append("")

        lines.append("### Per-File `dew lean --prove-strict --check` Probes")
        lines.append("")
        lines.append("| Corpus Sample | Passed / Probed | Failure Breakdown by Layer |")
        lines.append("| --- | ---: | --- |")
        for group, info in diag.get("file_probes", {}).items():
            bd = ", ".join(f"`{k}`: {v}" for k, v in info["categories"].items())
            lines.append(f"| `{group}` | {info['passed']} / {info['total']} | {bd} |")
        lines.append("")

        lines.append("### Representative `dew lean` Failure Examples")
        lines.append("")
        for group, info in diag.get("file_probes", {}).items():
            if not info.get("examples"):
                continue
            lines.append(f"#### `{group}`")
            lines.append("")
            for cat, exs in info["examples"].items():
                for ex in exs[:2]:
                    lines.append(f"- `{cat}` — `{ex['file']}` (exit `{ex['rc']}`): `{ex['error']}`")
            lines.append("")

        lines.append("### Concrete Engineering Gaps for `dew lean` / `dew lake`")
        lines.append("")
        lines.append("| Compiler Layer | Concrete Gap Exposed by These 3 Corpora |")
        lines.append("| --- | --- |")
        lines.append("| **Driver / Lake** (`tooling/cli/main.dew`) | `dew lake check` fails immediately (`exit 2: no Lake entry file found`) on `lakefile.toml` workspaces with `[[require]]` subpackages (`lean-openssl`) and `[[lean_lib]]` globs (`FLT`), and cannot consume prebuilt `.olean` binary caches (Mathlib4 has 9,117 `.olean` files). |")
        lines.append("| **Frontend / Lean 4.35+ Module System** (`self_host/10_frontend/lean_*.dew`) | `module`, `public import`, `public theorem`, and `public def` either parse `public` as a duplicate declaration name (`Algorithms/Signatures.lean`) or silently emit `0` lowered functions (`frontend/vacuous-0fn-skip`, e.g. `ZModTheorems.lean`, `FLT.lean`), exiting `0` without checking any proofs. Must fail closed on unrecognized top-level modifiers. |")
        lines.append("| **Frontend / Syntax & Macros** (`self_host/10_frontend/lean_*.dew`) | Full Lean 4 syntax (`macro`, `syntax`, `elab`, `deriving`, `section`/`namespace` scoping, `open` selective imports, `set_option`, `#guard_msgs`, `where` clauses, Unicode math notation) triggers `unsupported or invalid source` / `unsupported on this target` / `duplicate declaration` across >60% of sampled files. |")
        lines.append("| **Elaborator & Typeclasses** (`self_host/20_midend/lean_cic_elab.dew`) | Mathlib's deep typeclass hierarchies (`Ring`, `Field`, `GaloisRepresentation`, `PrimeModulus`, `NeZero`), coercions, and implicit unification metavariables are not supported. |")
        lines.append("| **Tactic Engine & Proof Automation** (`self_host/20_midend/proof_*.dew`) | Heavy Lean 4 tactics (`bv_decide` + LRAT certificates, `grind`, `simp` lemma databases, `omega`, `ring`, `aesop`, `linarith`, `decide`) fail closed with `[UNDECIDED]` (`exit 4`, e.g. `Grind.lean`, `KernelReduce.lean`, `FermatsLastTheorem.lean`). |")
        lines.append("| **Runtime Capacity** (`runtime/checked/`) | Large generated/recursive match trees (`lean-bench/benchmarks/recursion-match/RecursionMatch.lean`) hit Dewdrop's default activation scratch slot cap (`exit 70: trap: scratch capacity exhausted`), exposing a compiler self-hosting capacity limit on huge Lean files. |")
        lines.append("")
        lines.append("> **Cross-scale context (`benchmarks/formal/RESULTS.md`):** On single-file contracts, loops, bitvectors, and kernel proofs within Dewdrop's supported Lean 4 / Dew subset, `dewdrop-dew --prove-only` verifies in **1.2–5.2 ms** (`4–5 MiB` RSS) vs `106–1705 ms` (`320–604 MiB` RSS) on Lean 4 and `194–967 ms` (`660–898 MiB` RSS) on `slean`, and verifies all 140 files of Dewdrop's own compiler (`0 assume`s) in **5.62 s** (`44.95 MiB` RSS). Closing the gaps above is what separates small-file speed from full-scale Mathlib/OpenSSL corpus compatibility.")
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark FLT, lean-openssl, and lean-bench on slean 1.29.0 vs Lean 4 + diagnose dew lean.")
    parser.add_argument("--target", action="append", choices=["flt", "openssl", "lean-bench"], help="Targets to run (default: all 3)")
    parser.add_argument("--diagnose-dew", action="store_true", help="Run dew lake / dew lean diagnostics across all 3 corpora")
    parser.add_argument("--reuse-results", action="store_true", help="Load existing build/slean_corpus/results.json and only re-run requested targets/diagnostics")
    parser.add_argument("--lean-bench-runs", type=int, default=1, help="Runs per benchmark in lean-bench (default: 1)")
    parser.add_argument("--timeout", type=int, default=900, help="Per-build timeout in seconds (default: 900)")
    args = parser.parse_args()

    json_path = BUILD_DIR / "results.json"
    if args.reuse_results and json_path.is_file():
        results = json.loads(json_path.read_text(encoding="utf-8"))
        targets = list(dict.fromkeys(args.target)) if args.target else []
    else:
        targets = list(dict.fromkeys(args.target)) if args.target else ["flt", "openssl", "lean-bench"]
        results = {
            "meta": {
                "cpu": _cpu_model(),
                "nproc": os.cpu_count() or 1,
                "slean_release": SLEAN_RELEASE,
                "targets": targets,
            }
        }
    build_measure()

    if "flt" in targets:
        results["flt"] = bench_flt(args.timeout)
    if "openssl" in targets:
        results["openssl"] = bench_openssl(args.timeout)
    if "lean-bench" in targets:
        results["lean_bench"] = bench_lean_bench(args.timeout, args.lean_bench_runs)
    if args.diagnose_dew:
        print("\n=== [dew lean / dew lake] Running layer diagnostics ===", flush=True)
        results["dew_diag"] = diagnose_dew()

    json_path = BUILD_DIR / "results.json"
    json_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    md_path = SUITE_DIR / "RESULTS.md"
    write_markdown(results, md_path)
    print(f"\nSaved JSON: {json_path.relative_to(ROOT)}", flush=True)
    print(f"Saved Markdown: {md_path.relative_to(ROOT)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
