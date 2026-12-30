#!/usr/bin/env python3
"""Benchmark runner for Kujo's 8-workload suite (Dewdrop vs Kujo v1.12.0-pre vs Kujo v1.11.0 vs Clang C).

Workloads imported verbatim from kujolang/kujo (branch `bench/grace-ichor`,
`benchmarks/grace-ichor/*.kujo`):
  - tail_lcg   : 50,000,000-step LCG scalar loop
  - vec_sum    : 1,000,000-element vector summed 500 times
  - json       : read 7,827,791-byte payload.json (100k objects), validate & count array elements
  - sort       : generate, sort, verify, and checksum 2,000,000 LCG integers
  - collatz    : total Collatz stopping steps for 1..=1,000,000
  - mandelbrot : 2000x2000 Mandelbrot grid, max_iter=200 (strict IEEE-754 non-FMA parity)
  - base64     : 32 MiB Base64 encode + decode roundtrip & page-header checksum
  - sha256     : 64 MiB SHA-256 hex digest

Methodology:
  - End-to-end process wall time (monotonic ns) and peak RSS (ru_maxrss) via
    `scripts/measure_process.c` (same Linux fork/exec/wait4 methodology as Kujo/Grace).
  - Exact stdout checksum verification on every single trial.
  - Rotated engine order per round, pinned to a single logical CPU (`taskset -c`).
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
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
SUITE_DIR = Path(__file__).resolve().parent
BUILD_DIR = ROOT / "build" / "kujo_workloads"
WORK_DIR = BUILD_DIR / "work"
DEW_CLI = ROOT / "build" / "dew"
MEASURE_SRC = ROOT / "scripts" / "measure_process.c"
MEASURE_BIN = BUILD_DIR / "measure_process"

WORKLOADS = [
    ("tail_lcg", "Tail LCG (50M steps)", "1042931114"),
    ("vec_sum", "Vector sum (500 × 1M)", "248998078500"),
    ("json", "JSON count (100k objects, 7.8 MiB)", "100000"),
    ("sort", "Sort (2M integers)", "529663518"),
    ("collatz", "Collatz (1..1M)", "131434424"),
    ("mandelbrot", "Mandelbrot (2000² × 200)", "329048732"),
    ("base64", "Base64 roundtrip (32 MiB)", "33595392"),
    ("sha256", "SHA-256 (64 MiB)", "c46af5afefd58e2679edfeb6c3823706b8796e6494d8c9c76d3d8dfdde43fc11"),
]

EXPECTED = {w: exp for w, _, exp in WORKLOADS}
LABELS = {w: lbl for w, lbl, _ in WORKLOADS}
PAYLOAD_SHA256 = "3e902759134b5aea659e3c8204569a7fd767aaf81e6aa6afe8815b2c10f4c156"
PAYLOAD_BYTES = 7827791


def _find_clang() -> str:
    env_cc = os.environ.get("CC")
    if env_cc:
        return env_cc
    mise = shutil.which("mise")
    if mise:
        try:
            out = subprocess.check_output(
                [mise, "-C", str(ROOT / "benchmarks"), "which", "clang"],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            if out:
                return out
        except (subprocess.SubprocessError, OSError):
            pass
    return shutil.which("clang") or shutil.which("cc") or "clang"


def _find_kujo_v111() -> str | None:
    cand = (
        os.environ.get("KUJO_V111")
        or shutil.which("kujo")
        or (str(Path.home() / ".local" / "bin" / "kujo") if (Path.home() / ".local" / "bin" / "kujo").is_file() else None)
    )
    return cand if cand and Path(cand).is_file() else None


def _find_kujo_v112() -> str | None:
    cand = os.environ.get("KUJO_V112")
    if cand and Path(cand).is_file():
        return cand
    local = ROOT / "build" / "kujo-v1.12-target" / "release" / "kujo"
    if local.is_file():
        return str(local)
    return None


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


def _git_short_rev(repo: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except (subprocess.SubprocessError, OSError):
        return "unknown"


def ensure_payload() -> Path:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    payload = WORK_DIR / "payload.json"
    if payload.is_file() and payload.stat().st_size == PAYLOAD_BYTES:
        digest = hashlib.sha256(payload.read_bytes()).hexdigest()
        if digest == PAYLOAD_SHA256:
            return payload
    parts = ["["]
    for i in range(100000):
        sep = "," if i else ""
        active = "false" if (i % 2) else "true"
        parts.append(f'{sep}{{"id":{i},"name":"user_{i:06d}","score":{(i * 37) % 10000},"active":{active},"tags":["a","b"]}}')
    parts.append("]")
    raw = "".join(parts).encode("utf-8")
    assert len(raw) == PAYLOAD_BYTES, f"payload size mismatch: {len(raw)} != {PAYLOAD_BYTES}"
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == PAYLOAD_SHA256, f"payload sha256 mismatch: {digest} != {PAYLOAD_SHA256}"
    payload.write_bytes(raw)
    return payload


def build_measure(clang: str) -> Path:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    if not MEASURE_BIN.is_file() or MEASURE_BIN.stat().st_mtime < MEASURE_SRC.stat().st_mtime:
        subprocess.run([clang, "-O2", str(MEASURE_SRC), "-o", str(MEASURE_BIN)], cwd=ROOT, check=True)
    return MEASURE_BIN


def build_native(clang: str, selected_workloads: list[str], engines: list[str]) -> dict[str, dict[str, dict]]:
    builds: dict[str, dict[str, dict]] = {"dew": {}, "c": {}}
    if "dew" in engines:
        dew_dir = BUILD_DIR / "dew"
        dew_dir.mkdir(parents=True, exist_ok=True)
        for w in selected_workloads:
            src = SUITE_DIR / "dew" / f"{w}.dew"
            out = dew_dir / w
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
                raise RuntimeError(f"Dewdrop build failed for {w}:\n{proc.stdout}\n{proc.stderr}")
            builds["dew"][w] = {"compile_ms": round(ms, 2), "binary_bytes": out.stat().st_size, "path": str(out)}
    if "c" in engines:
        c_dir = BUILD_DIR / "c"
        c_dir.mkdir(parents=True, exist_ok=True)
        for w in selected_workloads:
            src = SUITE_DIR / "c" / f"{w}.c"
            out = c_dir / w
            t0 = time.perf_counter()
            proc = subprocess.run(
                [clang, "-O3", "-march=x86-64-v3", "-fno-math-errno", str(src), "-o", str(out)],
                cwd=ROOT,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            ms = (time.perf_counter() - t0) * 1000.0
            if proc.returncode != 0:
                raise RuntimeError(f"Clang C build failed for {w}:\n{proc.stdout}\n{proc.stderr}")
            builds["c"][w] = {"compile_ms": round(ms, 2), "binary_bytes": out.stat().st_size, "path": str(out)}
    return builds


def measure_one(cmd: list[str], expected: str, cpu: int | None, timeout_s: int) -> tuple[float, float]:
    full_cmd = [str(MEASURE_BIN), *cmd]
    if cpu is not None and shutil.which("taskset"):
        full_cmd = ["taskset", "-c", str(cpu), *full_cmd]
    proc = subprocess.run(
        full_cmd,
        cwd=WORK_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout_s,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\nstdout={proc.stdout[:200]}\nstderr={proc.stderr[:400]}")
    got = proc.stdout.strip()
    if got != expected:
        raise RuntimeError(f"Checksum mismatch for {' '.join(cmd)}: expected {expected!r}, got {got!r}")
    elapsed_ns = None
    rss_bytes = None
    for line in reversed(proc.stderr.splitlines()):
        if line.startswith("measured "):
            parts = line.split()
            elapsed_ns = int(parts[1])
            rss_bytes = int(parts[2])
            break
    if elapsed_ns is None or rss_bytes is None:
        raise RuntimeError(f"Failed to parse measure_process stderr:\n{proc.stderr}")
    return elapsed_ns / 1e6, rss_bytes / (1024.0 * 1024.0)


def geomean(vals: list[float]) -> float:
    pos = [v for v in vals if v > 0]
    if not pos:
        return 0.0
    return math.exp(sum(math.log(v) for v in pos) / len(pos))


def fmt_ms(ms: float | None) -> str:
    if ms is None:
        return "—"
    if ms >= 10000.0:
        return f"{ms:,.1f} ms"
    return f"{ms:,.2f} ms"


def fmt_mib(mib: float | None) -> str:
    if mib is None:
        return "—"
    return f"{mib:.2f} MiB"


def fmt_ratio(num: float | None, den: float | None) -> str:
    if not num or not den or num <= 0 or den <= 0:
        return "—"
    r = den / num
    if r >= 100.0:
        return f"{r:,.1f}×"
    if r >= 10.0:
        return f"{r:.1f}×"
    return f"{r:.2f}×"


def write_markdown_report(results: dict, out_path: Path) -> None:
    meta = results["meta"]
    engines = meta["engines"]
    workloads = meta["workloads"]
    summary = results["summary"]
    builds = results["builds"]

    eng_labels = {
        "dew": "Dewdrop",
        "c": "Clang C",
        "kujo_v112": f"Kujo v1.12-pre (`{meta['kujo_v112_rev']}`)",
        "kujo_v111": "Kujo v1.11.0 (`--auto-jit`)",
    }

    lines: list[str] = []
    lines.append("# Kujo 8-Workload Benchmark Results: Dewdrop vs Kujo v1.12-pre vs Kujo v1.11.0 vs Clang C")
    lines.append("")
    lines.append(
        "Head-to-head measurement of Kujo's own 8-workload benchmark suite "
        "(imported verbatim from [`kujolang/kujo` `benchmarks/grace-ichor/`](https://github.com/kujolang/kujo/tree/bench/grace-ichor/benchmarks/grace-ichor)) "
        "comparing **Dewdrop** (self-hosted static zero-libc ELF64) against **Kujo v1.12-pre** (`bench/grace-ichor`), "
        "**Kujo v1.11.0** (`--auto-jit` release), and **Clang C** (`-O3 -march=x86-64-v3`)."
    )
    lines.append("")

    # Plain-English verdict
    dew_vs_112 = []
    dew_vs_111 = []
    dew_vs_c = []
    wins_112 = 0
    wins_111 = 0
    for w in workloads:
        d = summary.get(w, {}).get("dew", {}).get("median_ms")
        k12 = summary.get(w, {}).get("kujo_v112", {}).get("median_ms")
        k11 = summary.get(w, {}).get("kujo_v111", {}).get("median_ms")
        c = summary.get(w, {}).get("c", {}).get("median_ms")
        if d and k12:
            dew_vs_112.append(k12 / d)
            if d < k12:
                wins_112 += 1
        if d and k11:
            dew_vs_111.append(k11 / d)
            if d < k11:
                wins_111 += 1
        if d and c:
            dew_vs_c.append(d / c)

    if dew_vs_112:
        gm12 = geomean(dew_vs_112)
        verdict = f"**Verdict:** Across Kujo's {len(workloads)} own workloads, **Dewdrop is {gm12:.1f}× faster (geomean)** than Kujo v1.12-pre (`bench/grace-ichor`), winning **{wins_112}/{len(workloads)}** workloads"
        if dew_vs_111:
            verdict += f", and **{geomean(dew_vs_111):.1f}× faster (geomean)** than Kujo v1.11.0 (`--auto-jit`, winning **{wins_111}/{len(workloads)}**)"
        verdict += "."
        lines.append(verdict)
        lines.append("")

    lines.append("## Environment & Configuration")
    lines.append("")
    lines.append(f"- **CPU**: `{meta['cpu']}` (pinned to logical CPU `{meta['cpu_pin']}`)")
    lines.append(f"- **Rounds**: `{meta['rounds']}` complete processes per engine (rotated order, zero warmups excluded, exact stdout checksum verified every trial)")
    lines.append("- **Timer & RSS**: `scripts/measure_process.c` (`CLOCK_MONOTONIC` wall time + `wait4` `ru_maxrss` peak RSS)")
    lines.append(f"- **Dewdrop**: Self-hosted `build/dew build --opt=release` (`x86-64-v3`, static zero-libc Linux ELF64)")
    if "c" in engines:
        lines.append(f"- **Clang C**: `{meta['clang_version']}` (`-O3 -march=x86-64-v3 -fno-math-errno`)")
    if "kujo_v112" in engines:
        lines.append(f"- **Kujo v1.12-pre**: `{meta['kujo_v112_version']}` (`kujolang/kujo` branch `bench/grace-ichor` commit `{meta['kujo_v112_rev']}`, `kujo run --auto-jit`, checked VM with loop/packed/JSON/affine-reduction optimizations)")
    if "kujo_v111" in engines:
        lines.append(f"- **Kujo v1.11.0**: `{meta['kujo_v111_version']}` (`kujo run --auto-jit`, published release)")
    lines.append(f"- **JSON fixture**: `payload.json` (`{PAYLOAD_BYTES:,}` bytes, SHA-256 `{PAYLOAD_SHA256}`)")
    lines.append("")

    lines.append("## Median Wall Time (lower is better)")
    lines.append("")
    hdr = ["Workload"] + [eng_labels[e] for e in engines]
    if "dew" in engines and "kujo_v112" in engines:
        hdr.append("Kujo v1.12 / Dew")
    if "dew" in engines and "kujo_v111" in engines:
        hdr.append("Kujo v1.11 / Dew")
    if "dew" in engines and "c" in engines:
        hdr.append("Dew / C")
    lines.append("| " + " | ".join(hdr) + " |")
    lines.append("| " + " | ".join(["---"] + ["---:"] * (len(hdr) - 1)) + " |")

    for w in workloads:
        row = [f"`{w}` ({LABELS[w]})"]
        for e in engines:
            row.append(fmt_ms(summary.get(w, {}).get(e, {}).get("median_ms")))
        d = summary.get(w, {}).get("dew", {}).get("median_ms")
        k12 = summary.get(w, {}).get("kujo_v112", {}).get("median_ms")
        k11 = summary.get(w, {}).get("kujo_v111", {}).get("median_ms")
        c = summary.get(w, {}).get("c", {}).get("median_ms")
        if "dew" in engines and "kujo_v112" in engines:
            row.append(fmt_ratio(d, k12))
        if "dew" in engines and "kujo_v111" in engines:
            row.append(fmt_ratio(d, k11))
        if "dew" in engines and "c" in engines:
            row.append(f"{(d / c):.2f}×" if (d and c) else "—")
        lines.append("| " + " | ".join(row) + " |")

    # Geomean summary row
    gm_row = ["**Geometric mean speedup**"] + ["—"] * len(engines)
    if "dew" in engines and "kujo_v112" in engines:
        gm_row.append(f"**{geomean(dew_vs_112):.1f}×**" if dew_vs_112 else "—")
    if "dew" in engines and "kujo_v111" in engines:
        gm_row.append(f"**{geomean(dew_vs_111):.1f}×**" if dew_vs_111 else "—")
    if "dew" in engines and "c" in engines:
        gm_row.append(f"**{geomean(dew_vs_c):.2f}×**" if dew_vs_c else "—")
    lines.append("| " + " | ".join(gm_row) + " |")
    lines.append("")

    lines.append("## Median Peak RSS (lower is better)")
    lines.append("")
    rss_hdr = ["Workload"] + [eng_labels[e] for e in engines]
    lines.append("| " + " | ".join(rss_hdr) + " |")
    lines.append("| " + " | ".join(["---"] + ["---:"] * (len(rss_hdr) - 1)) + " |")
    for w in workloads:
        row = [f"`{w}`"]
        for e in engines:
            row.append(fmt_mib(summary.get(w, {}).get(e, {}).get("median_rss_mib")))
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")

    if "dew" in builds and builds["dew"]:
        lines.append("## Native Build Times & Binary Sizes")
        lines.append("")
        b_hdr = ["Workload", "Dewdrop Build", "Dewdrop Size"]
        if "c" in builds and builds["c"]:
            b_hdr.extend(["Clang C Build", "Clang C Size"])
        lines.append("| " + " | ".join(b_hdr) + " |")
        lines.append("| " + " | ".join(["---"] + ["---:"] * (len(b_hdr) - 1)) + " |")
        for w in workloads:
            db = builds["dew"].get(w)
            row = [
                f"`{w}`",
                f"{db['compile_ms']:.1f} ms" if db else "—",
                f"{db['binary_bytes'] / 1024.0:.1f} KiB" if db else "—",
            ]
            if "c" in builds and builds["c"]:
                cb = builds["c"].get(w)
                row.extend([
                    f"{cb['compile_ms']:.1f} ms" if cb else "—",
                    f"{cb['binary_bytes'] / 1024.0:.1f} KiB" if cb else "—",
                ])
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")

    lines.append("## Notes on Workload Semantics")
    lines.append("")
    lines.append("- **`tail_lcg`**: Dewdrop executes all 50,000,000 LCG loop iterations faithfully without algorithmic jump-ahead (`~52 ms`). Kujo v1.12-pre (`6639896f`) pattern-matches linear affine recurrences in its VM and jumps to the final state in O(log N), while Kujo v1.11.0 executes the loop.")
    lines.append("- **`vec_sum`**: Dewdrop and Clang C both sum all 500 passes × 1,000,000 `u64` elements faithfully (4 GB memory scan). Kujo v1.12-pre hoists the invariant `sum(v)` out of the 500-iteration loop, yet still pays VM array-fill overhead.")
    lines.append("- **`json`**: Dewdrop performs a full validating JSON token-tape parse (`stdlib/json.dew` -> `ds_json_scan`) over the 7.8 MiB file and counts top-level array items (`json_array_len`). Kujo v1.12-pre uses a specialized streaming `len(parse_json(...))` fast-path (`13c90c54`) that skips materializing objects.")
    lines.append("- **`mandelbrot`**: Both Dewdrop and Clang C disable FMA contraction on the outer-loop `ci`/`cr` coordinate calculations so all engines match Kujo's exact IEEE-754 checksum `329048732`.")
    lines.append("- **Startup included**: Every timing is full process launch through exit; Kujo parses and compiles source to bytecode on each run, whereas native Dewdrop and C binaries are AOT-compiled (compile times listed separately above).")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Kujo's 8-workload suite comparing Dewdrop, Kujo v1.12-pre, Kujo v1.11.0, and Clang C.")
    parser.add_argument("--rounds", type=int, default=3, help="Number of timed rounds per engine (default: 3)")
    parser.add_argument("--cpu", type=int, default=4, help="Logical CPU to pin via taskset -c (default: 4; -1 to disable)")
    parser.add_argument("--timeout", type=int, default=180, help="Per-trial timeout in seconds (default: 180)")
    parser.add_argument(
        "--workload",
        action="append",
        choices=[w for w, _, _ in WORKLOADS],
        help="Filter workloads (repeatable; default: all 8)",
    )
    parser.add_argument(
        "--engine",
        action="append",
        choices=["dew", "c", "kujo_v112", "kujo_v111"],
        help="Filter engines (repeatable; default: all available)",
    )
    parser.add_argument("--no-report", action="store_true", help="Do not write benchmarks/kujo_workloads/RESULTS.md")
    args = parser.parse_args()

    clang = _find_clang()
    kujo12 = _find_kujo_v112()
    kujo11 = _find_kujo_v111()

    if args.engine:
        engines = list(dict.fromkeys(args.engine))
    else:
        engines = ["dew", "c"]
        if kujo12:
            engines.append("kujo_v112")
        if kujo11:
            engines.append("kujo_v111")

    if "kujo_v112" in engines and not kujo12:
        raise SystemExit("ERROR: kujo_v112 requested but not found (set KUJO_V112 or build build/kujo-v1.12-target/release/kujo)")
    if "kujo_v111" in engines and not kujo11:
        raise SystemExit("ERROR: kujo_v111 requested but not found (set KUJO_V111 or install kujo)")

    selected_workloads = list(dict.fromkeys(args.workload)) if args.workload else [w for w, _, _ in WORKLOADS]
    cpu = None if args.cpu < 0 else args.cpu

    print(f"[setup] CPU: {_cpu_model()} (pin={cpu})", flush=True)
    print(f"[setup] Engines: {', '.join(engines)}", flush=True)
    print(f"[setup] Workloads: {', '.join(selected_workloads)}", flush=True)

    ensure_payload()
    build_measure(clang)
    builds = build_native(clang, selected_workloads, engines)

    samples: dict[str, dict[str, list[dict]]] = {w: {e: [] for e in engines} for w in selected_workloads}
    summary: dict[str, dict[str, dict]] = {w: {} for w in selected_workloads}

    for w in selected_workloads:
        print(f"\n=== Workload: {w} ({LABELS[w]}) ===", flush=True)
        for r in range(args.rounds):
            rotated = engines[r % len(engines):] + engines[:r % len(engines)]
            for eng in rotated:
                if eng == "dew":
                    cmd = [builds["dew"][w]["path"]]
                elif eng == "c":
                    cmd = [builds["c"][w]["path"]]
                elif eng == "kujo_v112":
                    cmd = [kujo12, "run", "--auto-jit", str(SUITE_DIR / "kujo" / f"{w}.kujo")]
                elif eng == "kujo_v111":
                    cmd = [kujo11, "run", "--auto-jit", str(SUITE_DIR / "kujo" / f"{w}.kujo")]
                else:
                    raise AssertionError(eng)
                ms, rss_mib = measure_one(cmd, EXPECTED[w], cpu, args.timeout)
                samples[w][eng].append({"round": r + 1, "ms": round(ms, 3), "rss_mib": round(rss_mib, 3)})
                print(f"  round {r + 1} | {eng:10s} | {ms:10.2f} ms | {rss_mib:7.2f} MiB | OK", flush=True)

        for eng in engines:
            ms_list = [s["ms"] for s in samples[w][eng]]
            rss_list = [s["rss_mib"] for s in samples[w][eng]]
            summary[w][eng] = {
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
            "workloads": selected_workloads,
            "clang_version": _tool_version([clang, "--version"]),
            "kujo_v112_version": _tool_version([kujo12, "--version"]) if kujo12 else None,
            "kujo_v112_rev": _git_short_rev(ROOT / "build" / "kujo-v1.12-src") if kujo12 else None,
            "kujo_v111_version": _tool_version([kujo11, "--version"]) if kujo11 else None,
        },
        "builds": builds,
        "samples": samples,
        "summary": summary,
    }

    json_out = BUILD_DIR / "results.json"
    json_out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved JSON: {json_out.relative_to(ROOT)}", flush=True)

    if not args.no_report and len(selected_workloads) == len(WORKLOADS):
        md_out = SUITE_DIR / "RESULTS.md"
        write_markdown_report(results, md_out)
        print(f"Saved Markdown: {md_out.relative_to(ROOT)}", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
