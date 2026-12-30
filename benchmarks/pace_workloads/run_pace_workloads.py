#!/usr/bin/env python3
"""Benchmark runner for Pace's 12-program suite (Dewdrop vs Pace v0.5.0 vs Clang C vs GCC C).

Workloads imported verbatim from pace-lang/pace (`benchmarks/pace/*.pace`, `benchmarks/c/*.c`,
and `benchmarks/expected.json`):
  lists, floyd, trees, mandelbrot, vecsum, sha256, collatz, sieve, quicksort,
  lru-cache, n-queens, loop.

Methodology:
  - End-to-end process wall time (CLOCK_MONOTONIC) and peak RSS (wait4 ru_maxrss)
    via `scripts/measure_process.c`.
  - Exact SHA-256 stdout verification against Pace's `expected.json` on every single trial.
  - 1 warmup + N measured rounds (default 3), rotated engine order, pinned to logical CPU 4.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
SUITE_DIR = Path(__file__).resolve().parent
BUILD_DIR = ROOT / "build" / "pace_workloads"
DEW_CLI = ROOT / "build" / "dew"
MEASURE_SRC = ROOT / "scripts" / "measure_process.c"
MEASURE_BIN = BUILD_DIR / "measure_process"


def _find_tool(env_var: str, name: str) -> str | None:
    override = os.environ.get(env_var)
    if override and Path(override).is_file():
        return override
    mise = shutil.which("mise")
    if mise and name in ("clang", "rustc", "zig"):
        try:
            out = subprocess.check_output(
                [mise, "-C", str(ROOT / "benchmarks"), "which", name],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            if out and Path(out).is_file():
                return out
        except (subprocess.SubprocessError, OSError):
            pass
    found = shutil.which(name)
    if found:
        return found
    local = Path.home() / ".local" / "bin" / name
    return str(local) if local.is_file() else None


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _tool_version(cmd: list[str]) -> str:
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True, timeout=10)
        return out.strip().splitlines()[0] if out.strip() else "unknown"
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def build_measure(cc: str) -> Path:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    if not MEASURE_BIN.is_file() or MEASURE_BIN.stat().st_mtime < MEASURE_SRC.stat().st_mtime:
        subprocess.run([cc, "-O2", str(MEASURE_SRC), "-o", str(MEASURE_BIN)], cwd=ROOT, check=True)
    return MEASURE_BIN


def build_all(
    cases: list[str],
    engines: list[str],
    pace_bin: str | None,
    clang_bin: str | None,
    gcc_bin: str | None,
) -> dict[str, dict[str, dict]]:
    builds: dict[str, dict[str, dict]] = {e: {} for e in engines}

    if "dew" in engines:
        out_dir = BUILD_DIR / "dew"
        out_dir.mkdir(parents=True, exist_ok=True)
        for case in cases:
            src = SUITE_DIR / "dew" / f"{case}.dew"
            out = out_dir / case
            t0 = time.perf_counter()
            proc = subprocess.run(
                [str(DEW_CLI), "build", "--opt=release", str(src), "-o", str(out)],
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            ms = (time.perf_counter() - t0) * 1000.0
            if proc.returncode != 0:
                raise RuntimeError(f"Dewdrop build failed for {case}:\n{proc.stdout}\n{proc.stderr}")
            builds["dew"][case] = {"compile_ms": round(ms, 2), "binary_bytes": out.stat().st_size, "path": str(out)}

    if "pace" in engines:
        assert pace_bin is not None
        work_dir = BUILD_DIR / "pace_build"
        work_dir.mkdir(parents=True, exist_ok=True)
        out_dir = BUILD_DIR / "pace"
        out_dir.mkdir(parents=True, exist_ok=True)
        for case in cases:
            src = SUITE_DIR / "pace" / f"{case}.pace"
            dst_src = work_dir / f"{case}.pace"
            shutil.copy2(src, dst_src)
            t0 = time.perf_counter()
            proc = subprocess.run(
                [pace_bin, "build", "--release", f"{case}.pace"],
                cwd=work_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            ms = (time.perf_counter() - t0) * 1000.0
            built = work_dir / "build" / case
            if proc.returncode != 0 or not built.is_file():
                raise RuntimeError(f"Pace build failed for {case}:\n{proc.stdout}\n{proc.stderr}")
            out = out_dir / case
            shutil.copy2(built, out)
            builds["pace"][case] = {"compile_ms": round(ms, 2), "binary_bytes": out.stat().st_size, "path": str(out)}

    if "clang" in engines:
        assert clang_bin is not None
        out_dir = BUILD_DIR / "clang"
        out_dir.mkdir(parents=True, exist_ok=True)
        for case in cases:
            src = SUITE_DIR / "c" / f"{case}.c"
            out = out_dir / case
            t0 = time.perf_counter()
            proc = subprocess.run(
                [clang_bin, "-O3", "-march=x86-64-v3", "-ffp-contract=off", "-fno-math-errno", str(src), "-o", str(out)],
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            ms = (time.perf_counter() - t0) * 1000.0
            if proc.returncode != 0:
                raise RuntimeError(f"Clang build failed for {case}:\n{proc.stdout}\n{proc.stderr}")
            builds["clang"][case] = {"compile_ms": round(ms, 2), "binary_bytes": out.stat().st_size, "path": str(out)}

    if "gcc" in engines:
        assert gcc_bin is not None
        out_dir = BUILD_DIR / "gcc"
        out_dir.mkdir(parents=True, exist_ok=True)
        for case in cases:
            src = SUITE_DIR / "c" / f"{case}.c"
            out = out_dir / case
            t0 = time.perf_counter()
            proc = subprocess.run(
                [gcc_bin, "-O3", str(src), "-o", str(out)],
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            ms = (time.perf_counter() - t0) * 1000.0
            if proc.returncode != 0:
                raise RuntimeError(f"GCC build failed for {case}:\n{proc.stdout}\n{proc.stderr}")
            builds["gcc"][case] = {"compile_ms": round(ms, 2), "binary_bytes": out.stat().st_size, "path": str(out)}

    return builds


def measure_one(cmd: list[str], expected_sha256: str, cpu: int | None, timeout_s: int) -> tuple[float, float, str]:
    full_cmd = [str(MEASURE_BIN), *cmd]
    if cpu is not None and shutil.which("taskset"):
        full_cmd = ["taskset", "-c", str(cpu), *full_cmd]
    proc = subprocess.run(
        full_cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout_s,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\n"
            f"stderr={proc.stderr.decode('utf-8', errors='replace')[:400]}"
        )
    digest = hashlib.sha256(proc.stdout.strip()).hexdigest()
    if digest != expected_sha256:
        raise RuntimeError(
            f"SHA-256 mismatch for {' '.join(cmd)}: expected {expected_sha256}, got {digest} "
            f"(stdout={proc.stdout.decode('utf-8', errors='replace').strip()!r})"
        )
    elapsed_ns = None
    rss_bytes = None
    for line in reversed(proc.stderr.decode("utf-8", errors="replace").splitlines()):
        if line.startswith("measured "):
            parts = line.split()
            elapsed_ns = int(parts[1])
            rss_bytes = int(parts[2])
            break
    if elapsed_ns is None or rss_bytes is None:
        raise RuntimeError(f"Failed to parse measure_process output for {' '.join(cmd)}")
    return elapsed_ns / 1e6, rss_bytes / (1024.0 * 1024.0), proc.stdout.decode("utf-8", errors="replace").strip()


def geomean(vals: list[float]) -> float:
    pos = [v for v in vals if v > 0]
    if not pos:
        return 0.0
    return math.exp(sum(math.log(v) for v in pos) / len(pos))


def write_markdown_report(results: dict, out_path: Path) -> None:
    meta = results["meta"]
    engines = meta["engines"]
    cases = meta["cases"]
    expected = results["expected"]
    summary = results["summary"]
    builds = results["builds"]

    labels = {
        "dew": "Dewdrop",
        "pace": f"Pace ({meta['pace_version']})",
        "clang": "Clang C (`-O3 -march=x86-64-v3`)",
        "gcc": "GCC C (`-O3`)",
    }

    totals = {e: sum(summary[c][e]["median_ms"] for c in cases) for e in engines}
    dew_vs_pace = [summary[c]["pace"]["median_ms"] / summary[c]["dew"]["median_ms"] for c in cases if "dew" in engines and "pace" in engines]
    wins_pace = sum(1 for c in cases if "dew" in engines and "pace" in engines and summary[c]["dew"]["median_ms"] < summary[c]["pace"]["median_ms"])
    dew_vs_clang = [summary[c]["dew"]["median_ms"] / summary[c]["clang"]["median_ms"] for c in cases if "dew" in engines and "clang" in engines]

    lines: list[str] = []
    lines.append("# Pace 12-Program Benchmark Results: Dewdrop vs Pace v0.5.0 vs Clang C vs GCC C")
    lines.append("")
    lines.append(
        "Head-to-head measurement of Pace's official 12-program benchmark suite "
        "(imported verbatim from [`pace-lang/pace` `benchmarks/`](https://github.com/pace-lang/pace/tree/main/benchmarks), "
        "documented at [pacelang.dev/docs/guides/benchmarks](https://pacelang.dev/docs/guides/benchmarks/)), "
        "comparing **Dewdrop** (self-hosted static zero-libc ELF64) against **Pace v0.5.0** (C11 + mimalloc), "
        "**Clang C** (`-O3 -march=x86-64-v3`), and **GCC C** (`-O3`)."
    )
    lines.append("")
    if dew_vs_pace:
        gm = geomean(dew_vs_pace)
        tot_ratio = totals["pace"] / totals["dew"]
        if gm >= 1.0:
            lines.append(
                f"**Verdict:** Across Pace's {len(cases)} official benchmarks, **Dewdrop is {gm:.2f}× faster (geomean)** "
                f"and **{tot_ratio:.2f}× faster in total wall time** (`{totals['dew']:,.1f} ms` vs `{totals['pace']:,.1f} ms`) "
                f"than Pace v0.5.0, winning **{wins_pace}/{len(cases)}** cases with 100% SHA-256 stdout parity."
            )
        else:
            lines.append(
                f"**Verdict:** Across Pace's {len(cases)} official benchmarks, **Pace v0.5.0 is {1.0/gm:.2f}× faster (geomean)** "
                f"than Dewdrop (`{totals['pace']:,.1f} ms` vs `{totals['dew']:,.1f} ms` total wall time, Dewdrop wins **{wins_pace}/{len(cases)}**) "
                f"with 100% SHA-256 stdout parity."
            )
        lines.append("")

    lines.append("## Environment & Configuration")
    lines.append("")
    lines.append(f"- **CPU**: `{meta['cpu']}` (pinned to logical CPU `{meta['cpu_pin']}`)")
    lines.append(f"- **Method**: `1` warmup + `{meta['rounds']}` measured rounds per case (rotated engine order), whole-process wall time + peak RSS via `scripts/measure_process.c`, exact SHA-256 stdout verification on every run.")
    lines.append("- **Dewdrop**: Self-hosted `build/dew build --opt=release` (`x86-64-v3`, static zero-libc Linux ELF64)")
    if "pace" in engines:
        lines.append(f"- **Pace**: `{meta['pace_version']}` (`pace build --release`, C11 backend + mimalloc)")
    if "clang" in engines:
        lines.append(f"- **Clang C**: `{meta['clang_version']}` (`-O3 -march=x86-64-v3 -fno-math-errno`)")
    if "gcc" in engines:
        lines.append(f"- **GCC C**: `{meta['gcc_version']}` (`-O3`)")
    lines.append("")

    lines.append("## Median Wall Time (lower is better)")
    lines.append("")
    hdr = ["Case"] + [labels[e] for e in engines]
    if "dew" in engines and "pace" in engines:
        hdr.append("Pace / Dew")
    if "dew" in engines and "clang" in engines:
        hdr.append("Dew / Clang")
    lines.append("| " + " | ".join(hdr) + " |")
    lines.append("| " + " | ".join(["---"] + ["---:"] * (len(hdr) - 1)) + " |")
    for c in cases:
        name = expected[c]["name"]
        row = [f"`{name}`"]
        for e in engines:
            row.append(f"{summary[c][e]['median_ms']:,.2f} ms")
        if "dew" in engines and "pace" in engines:
            r = summary[c]["pace"]["median_ms"] / summary[c]["dew"]["median_ms"]
            row.append(f"{r:.2f}×")
        if "dew" in engines and "clang" in engines:
            r = summary[c]["dew"]["median_ms"] / summary[c]["clang"]["median_ms"]
            row.append(f"{r:.2f}×")
        lines.append("| " + " | ".join(row) + " |")

    tot_row = ["**Total wall time**"] + [f"**{totals[e]:,.1f} ms**" for e in engines]
    if "dew" in engines and "pace" in engines:
        tot_row.append(f"**{totals['pace'] / totals['dew']:.2f}×**")
    if "dew" in engines and "clang" in engines:
        tot_row.append(f"**{totals['dew'] / totals['clang']:.2f}×**")
    lines.append("| " + " | ".join(tot_row) + " |")

    gm_row = ["**Geometric mean ratio**"] + ["—"] * len(engines)
    if "dew" in engines and "pace" in engines:
        gm_row.append(f"**{geomean(dew_vs_pace):.2f}×**")
    if "dew" in engines and "clang" in engines:
        gm_row.append(f"**{geomean(dew_vs_clang):.2f}×**")
    lines.append("| " + " | ".join(gm_row) + " |")
    lines.append("")

    lines.append("## Median Peak RSS (lower is better)")
    lines.append("")
    rss_hdr = ["Case"] + [labels[e] for e in engines]
    lines.append("| " + " | ".join(rss_hdr) + " |")
    lines.append("| " + " | ".join(["---"] + ["---:"] * (len(rss_hdr) - 1)) + " |")
    for c in cases:
        row = [f"`{expected[c]['name']}`"] + [f"{summary[c][e]['median_rss_mib']:.2f} MiB" for e in engines]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    lines.append("## Build Latency & Binary Size")
    lines.append("")
    b_hdr = ["Case"] + [f"{e.capitalize()} Build / Size" for e in engines]
    lines.append("| " + " | ".join(b_hdr) + " |")
    lines.append("| " + " | ".join(["---"] + ["---:"] * (len(b_hdr) - 1)) + " |")
    for c in cases:
        row = [f"`{expected[c]['name']}`"]
        for e in engines:
            b = builds[e][c]
            row.append(f"{b['compile_ms']:.1f} ms / {b['binary_bytes'] / 1024.0:.1f} KiB")
        lines.append("| " + " | ".join(row) + " |")
    med_row = ["**Median**"]
    for e in engines:
        m_ms = statistics.median([builds[e][c]["compile_ms"] for c in cases])
        m_kb = statistics.median([builds[e][c]["binary_bytes"] / 1024.0 for c in cases])
        med_row.append(f"**{m_ms:.1f} ms / {m_kb:.1f} KiB**")
    lines.append("| " + " | ".join(med_row) + " |")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Pace's 12-program benchmark suite comparing Dewdrop, Pace v0.5.0, Clang C, and GCC C.")
    parser.add_argument("--rounds", type=int, default=3, help="Measured rounds per case after 1 warmup (default: 3)")
    parser.add_argument("--cpu", type=int, default=4, help="Logical CPU to pin via taskset -c (default: 4; -1 to disable)")
    parser.add_argument("--timeout", type=int, default=120, help="Per-trial timeout in seconds (default: 120)")
    parser.add_argument("--case", action="append", help="Filter cases (repeatable; default: all 12)")
    parser.add_argument("--engine", action="append", choices=["dew", "pace", "clang", "gcc"], help="Filter engines")
    parser.add_argument("--no-report", action="store_true", help="Do not write benchmarks/pace_workloads/RESULTS.md")
    args = parser.parse_args()

    expected = json.loads((SUITE_DIR / "expected.json").read_text(encoding="utf-8"))
    all_cases = list(expected.keys())
    cases = list(dict.fromkeys(args.case)) if args.case else all_cases

    pace_bin = _find_tool("PACE", "pace")
    clang_bin = _find_tool("CC", "clang")
    gcc_bin = _find_tool("GCC", "gcc")

    if args.engine:
        engines = list(dict.fromkeys(args.engine))
    else:
        engines = ["dew"]
        if pace_bin:
            engines.append("pace")
        if clang_bin:
            engines.append("clang")
        if gcc_bin:
            engines.append("gcc")

    cc_for_measure = clang_bin or gcc_bin or "cc"
    build_measure(cc_for_measure)
    cpu = None if args.cpu < 0 else args.cpu

    print(f"[setup] CPU: {_cpu_model()} (pin={cpu})", flush=True)
    print(f"[setup] Engines: {', '.join(engines)}", flush=True)
    print(f"[setup] Cases ({len(cases)}): {', '.join(cases)}", flush=True)

    builds = build_all(cases, engines, pace_bin, clang_bin, gcc_bin)
    samples: dict[str, dict[str, list[dict]]] = {c: {e: [] for e in engines} for c in cases}
    summary: dict[str, dict[str, dict]] = {c: {} for c in cases}

    for case in cases:
        exp_sha = expected[case]["sha256"]
        print(f"\n=== Case: {expected[case]['name']} ({case}) ===", flush=True)
        # 1 warmup round per engine
        for eng in engines:
            measure_one([builds[eng][case]["path"]], exp_sha, cpu, args.timeout)
        # Measured rounds in rotated order
        for r in range(args.rounds):
            rotated = engines[r % len(engines):] + engines[:r % len(engines)]
            for eng in rotated:
                ms, rss_mib, _ = measure_one([builds[eng][case]["path"]], exp_sha, cpu, args.timeout)
                samples[case][eng].append({"round": r + 1, "ms": round(ms, 3), "rss_mib": round(rss_mib, 3)})
                print(f"  round {r + 1} | {eng:6s} | {ms:9.2f} ms | {rss_mib:6.2f} MiB | SHA-256 OK", flush=True)

        for eng in engines:
            ms_list = [s["ms"] for s in samples[case][eng]]
            rss_list = [s["rss_mib"] for s in samples[case][eng]]
            summary[case][eng] = {
                "median_ms": round(statistics.median(ms_list), 3),
                "min_ms": round(min(ms_list), 3),
                "max_ms": round(max(ms_list), 3),
                "median_rss_mib": round(statistics.median(rss_list), 3),
            }

    results = {
        "meta": {
            "cpu": _cpu_model(),
            "cpu_pin": cpu,
            "rounds": args.rounds,
            "engines": engines,
            "cases": cases,
            "pace_version": _tool_version([pace_bin, "--version"]) if pace_bin else None,
            "clang_version": _tool_version([clang_bin, "--version"]) if clang_bin else None,
            "gcc_version": _tool_version([gcc_bin, "--version"]) if gcc_bin else None,
        },
        "expected": expected,
        "builds": builds,
        "samples": samples,
        "summary": summary,
    }

    json_out = BUILD_DIR / "results.json"
    json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved JSON: {json_out.relative_to(ROOT)}", flush=True)

    if not args.no_report and len(cases) == len(all_cases):
        md_out = SUITE_DIR / "RESULTS.md"
        write_markdown_report(results, md_out)
        print(f"Saved Markdown: {md_out.relative_to(ROOT)}", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
