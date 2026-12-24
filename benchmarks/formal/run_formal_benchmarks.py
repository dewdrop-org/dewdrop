#!/usr/bin/env python3
"""Run and compare Dewdrop `--prove-only` against leading formal verification toolchains.

Mirrors `benchmarks/run_benchmarks.py`: measures cold verification wall-clock time
(median, min, max) and peak RSS (MiB via `/usr/bin/time -f %M`) across 10 exact-equivalent
formal verification benchmarks (9 positive + 1 negative refutation) plus optional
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
import time

ROOT = Path(__file__).resolve().parents[2]
FORMAL_DIR = Path(__file__).resolve().parent
OUT_DIR = ROOT / "build" / "benchmarks" / "formal"

DEW_COMPILER = ROOT / "build" / "dewdrop-dew"
DEW_CLI = ROOT / "build" / "dew"

ALL_LANGS = ["dew", "dew_cli", "dafny", "verus", "kani", "lean", "cbmc", "frama_c"]
LANG_LABELS = {
    "dew": "Dewdrop (`--prove-only`)",
    "dew_cli": "Dewdrop (`dew prove`)",
    "dafny": "Dafny",
    "verus": "Verus (Rust)",
    "kani": "Kani (Rust)",
    "lean": "Lean 4",
    "cbmc": "CBMC (C)",
    "frama_c": "Frama-C / WP (C)",
}

CASES = [
    {
        "id": "01_clamp_bounds",
        "category": "contract",
        "desc": "Scalar clamp bounds (`lo <= hi => lo <= r <= hi`)",
        "expect_pass": True,
        "cbmc_unwind": None,
    },
    {
        "id": "02_checked_div_safety",
        "category": "contract",
        "desc": "Division-by-zero safety & quotient bound",
        "expect_pass": True,
        "cbmc_unwind": None,
    },
    {
        "id": "03_minmax_relational",
        "category": "contract",
        "desc": "Relational `min_u64`/`max_u64` postconditions",
        "expect_pass": True,
        "cbmc_unwind": None,
    },
    {
        "id": "04_array_sum_loop",
        "category": "loop",
        "desc": "Loop invariant, array bounds safety & termination",
        "expect_pass": True,
        "cbmc_unwind": 17,
    },
    {
        "id": "05_find_first_loop",
        "category": "loop",
        "desc": "Search loop invariant, early return, termination & result bound",
        "expect_pass": True,
        "cbmc_unwind": 17,
    },
    {
        "id": "06_gcd_termination",
        "category": "loop",
        "desc": "Euclidean GCD strict modulo termination (`decreases b`)",
        "expect_pass": True,
        "cbmc_unwind": 16,
    },
    {
        "id": "07_bmc_ascii_disjoint",
        "category": "bmc",
        "desc": "Exhaustive 256-state ASCII digit/letter disjointness",
        "expect_pass": True,
        "cbmc_unwind": None,
    },
    {
        "id": "08_bmc_bitmask_cover",
        "category": "bmc",
        "desc": "Exhaustive 4096-state bitmask-cover soundness",
        "expect_pass": True,
        "cbmc_unwind": None,
    },
    {
        "id": "09_concrete_fib_proof",
        "category": "concrete",
        "desc": "Executable concrete proof unit (`fib_iter(0..30)`)",
        "expect_pass": True,
        "cbmc_unwind": 32,
    },
    {
        "id": "10_neg_bad_postcondition",
        "category": "negative",
        "desc": "Negative: broken postcondition refutation + counterexample",
        "expect_pass": False,
        "cbmc_unwind": None,
    },
]


def _mise_env() -> dict[str, str]:
    env = os.environ.copy()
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


def _find_tool(env_var: str, binary: str, local_globs: list[str] | None = None) -> str | None:
    override = os.environ.get(env_var)
    if override and Path(override).exists():
        return override
    pinned = _mise_which(binary)
    if pinned:
        return pinned
    found = shutil.which(binary)
    if found:
        return found
    if local_globs:
        return _find_local_tool(local_globs)
    return None


def detect_tools(env: dict[str, str]) -> dict[str, dict[str, str | None]]:
    tools: dict[str, dict[str, str | None]] = {
        "dew": {"bin": str(DEW_COMPILER) if DEW_COMPILER.exists() else None, "version": None},
        "dew_cli": {"bin": str(DEW_CLI) if DEW_CLI.exists() else None, "version": None},
        "dafny": {"bin": _find_tool("DAFNY", "dafny", ["dafny/**/dafny"]), "version": None},
        "verus": {"bin": _find_tool("VERUS", "verus", ["verus/**/verus"]), "version": None},
        "kani": {"bin": _find_tool("KANI", "kani", ["kani/**/kani"]), "version": None},
        "lean": {"bin": _find_tool("LEAN", "lean", ["lean/**/bin/lean"]), "version": None},
        "cbmc": {"bin": _find_tool("CBMC", "cbmc", ["cbmc/**/bin/cbmc"]), "version": None},
        "frama_c": {"bin": _find_tool("FRAMA_C", "frama-c"), "version": None},
    }
    version_flags = {
        "dew": ["--version"],
        "dew_cli": ["--version"],
        "dafny": ["--version"],
        "verus": ["--version"],
        "kani": ["--version"],
        "lean": ["--version"],
        "cbmc": ["--version"],
        "frama_c": ["-version"],
    }
    for lang, info in tools.items():
        if info["bin"]:
            try:
                out = subprocess.check_output(
                    [info["bin"]] + version_flags[lang],
                    env=env,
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


def case_command(lang: str, bin_path: str, case: dict) -> tuple[list[str], Path]:
    cid = case["id"]
    if lang == "dew":
        src = FORMAL_DIR / "dew" / f"{cid}.dew"
        return [bin_path, "--prove-only", "--prove-strict", str(src)], src
    if lang == "dew_cli":
        src = FORMAL_DIR / "dew" / f"{cid}.dew"
        return [bin_path, "prove", "--prove-strict", "--no-auto-stdlib", str(src)], src
    if lang == "dafny":
        src = FORMAL_DIR / "dafny" / f"{cid}.dfy"
        return [bin_path, "verify", "--verification-time-limit", "30", str(src)], src
    if lang == "verus":
        src = FORMAL_DIR / "verus" / f"{cid}.rs"
        return [bin_path, str(src)], src
    if lang == "kani":
        src = FORMAL_DIR / "kani" / f"{cid}.rs"
        return [bin_path, str(src)], src
    if lang == "lean":
        src = FORMAL_DIR / "lean" / f"{cid}.lean"
        return [bin_path, str(src)], src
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
    if lang in ("dew", "dew_cli"):
        if expect_pass:
            return rc == 0 and len(stdout) == 0
        return rc == 4 and "[REFUTED]" in stderr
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
    if lang == "lean":
        if expect_pass:
            return rc == 0
        return rc != 0 and "error:" in combined and any(
            tok in combined for tok in ("omega", "could not prove", "unsolved goals", "type mismatch", "tactic")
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
) -> dict:
    usr_time = shutil.which("/usr/bin/time") or ("/usr/bin/time" if Path("/usr/bin/time").exists() else None)

    def _run_once() -> tuple[float, float | None, int, str, str]:
        if usr_time:
            full_cmd = [usr_time, "-f", "__RSS_KIB__=%M"] + cmd
        else:
            full_cmd = cmd
        t0 = time.perf_counter()
        proc = subprocess.run(
            full_cmd,
            cwd=ROOT,
            env=env,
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
            if not entry:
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
    ap.add_argument("--report", action="store_true", help="write benchmarks/formal/RESULTS.md and build/benchmarks/formal/results.json")
    ap.add_argument("--list", action="store_true", help="list benchmarks and detected toolchains, then exit")
    args = ap.parse_args()

    run_env = _mise_env()
    tools = detect_tools(run_env)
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

    measurements: dict[str, dict[str, dict]] = {}
    any_fail = False
    for lang in active_langs:
        bin_path = tools[lang]["bin"]
        assert bin_path is not None
        print(f"\n=== {LANG_LABELS[lang]} ({tools[lang]['version'] or bin_path}) ===")
        measurements[lang] = {}
        for case in selected_cases:
            cmd, src = case_command(lang, bin_path, case)
            if not src.exists():
                measurements[lang][case["id"]] = {"status": "missing"}
                continue
            res = measure_command(cmd, lang, case, runs=args.runs, warmup=args.warmup, timeout_s=args.timeout, env=run_env)
            measurements[lang][case["id"]] = res
            if res["status"] == "ok":
                rss_s = f"  RSS={res['rss_mib']:5.2f} MiB" if res.get("rss_mib") is not None else ""
                print(f"  {case['id']:<26} median={res['median_ms']:7.2f} ms (min={res['min_ms']:6.2f}, max={res['max_ms']:6.2f}){rss_s}")
            else:
                any_fail = True
                print(f"  {case['id']:<26} FAILED ({res['status']}): {res.get('detail', '')}")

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

    payload = {
        "host": {
            "os": f"{platform.system().lower()}-{platform.machine()}",
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "config": {"runs": args.runs, "warmup": args.warmup, "timeout_s": args.timeout},
        "tools": tools,
        "cases": selected_cases,
        "measurements": measurements,
        "self_host_prove_only": sh_result,
    }

    if args.report:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / "results.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        md = render_markdown(payload, active_langs, tools)
        (FORMAL_DIR / "RESULTS.md").write_text(md, encoding="utf-8")
        print(f"\nWrote {FORMAL_DIR / 'RESULTS.md'} and {OUT_DIR / 'results.json'}")

    return 1 if any_fail else 0


if __name__ == "__main__":
    sys.exit(main())
