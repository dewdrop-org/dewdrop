#!/usr/bin/env python3
"""Unified runner for Dewdrop's comprehensive stdlib, optimization-pass, and kernel suites.

Suites (85 benchmarks total):
  collections   - 20 benchmarks: hash_map, string_map, deque, heap_4ary, btree_16,
                  bitset, slotmap, lru_256, dsu, fenwick, bloom, fast_sort,
                  pure_sort, nth_element, bsearch, swar64
  text_codecs   - 20 benchmarks: numbers, bytes, arrays, buffers, binbuf, base64,
                  hex, json, url, interner, byte_trie, random, path, io, types
  systems_alloc - 11 benchmarks: ptr, slice (checked vs unsafe), atomic, bump,
                  object_pool, frame_bitmap, intrusive_list, intrusive_avl,
                  ring_buffer, slab_allocator
  opt_passes    - 24 benchmarks: constant folding, phi folding, PRE products,
                  inlining, dead-borrow retirement, guard elision, hoisted slot
                  probes, counted/multi-array/strided BCE, entry len hoist,
                  branchless cmov, leaf calls, saved-reg pressure, 3-addr ALU,
                  compare-and-branch, byte reduction, F64/weighted reductions,
                  struct scalarization, match jump table, fast self-recursion
  kernels       - 10 benchmarks: sieve, fnv1a+crc32, f64 matmul, nbody,
                  mandelbrot, levenshtein, knapsack, dijkstra, leb128, spectral

Examples:
  python3 scripts/run_dew_benches.py
  python3 scripts/run_dew_benches.py --suites opt_passes --opt-compare
  python3 scripts/run_dew_benches.py --suites collections text_codecs --target wasm32-wasi
  python3 scripts/run_dew_benches.py --save build/bench-baseline.json
  python3 scripts/run_dew_benches.py --compare build/bench-baseline.json
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DEW = ROOT / "dew"

SUITES: dict[str, dict[str, object]] = {
    "collections": {
        "description": "Stdlib collections, sorting, searching, and SWAR (20 benchmarks)",
        "sources": [
            "fixtures/stdlib/benches/collections_bench.dew",
            "stdlib/types.dew",
            "stdlib/swar.dew",
            "stdlib/hash.dew",
            "stdlib/deque.dew",
            "stdlib/heap.dew",
            "stdlib/btree.dew",
            "stdlib/bitset.dew",
            "stdlib/arena.dew",
            "stdlib/lru.dew",
            "stdlib/disjoint_set.dew",
            "stdlib/fenwick.dew",
            "stdlib/bloom.dew",
            "stdlib/fast_sort.dew",
            "stdlib/sort.dew",
        ],
        "modules": [],
    },
    "text_codecs": {
        "description": "Stdlib text, parsing, codecs, buffers, tries, PRNG, path, and in-memory io (20 benchmarks)",
        "sources": [
            "fixtures/stdlib/benches/text_codecs_bench.dew",
            "stdlib/types.dew",
            "stdlib/numbers.dew",
            "stdlib/bytes.dew",
            "stdlib/arrays.dew",
            "stdlib/buffers.dew",
            "stdlib/binbuf.dew",
            "stdlib/base64.dew",
            "stdlib/hex.dew",
            "stdlib/json.dew",
            "stdlib/url.dew",
            "stdlib/trie.dew",
            "stdlib/random.dew",
            "stdlib/path.dew",
            "stdlib/io.dew",
        ],
        "modules": [],
    },
    "systems_alloc": {
        "description": "Native systems & kernel-foundation stdlib: ptr, slice, atomic, allocators (11 benchmarks)",
        "sources": [
            "fixtures/stdlib/benches/systems_alloc_bench.dew",
        ],
        "modules": [
            ("ptr", "stdlib/ptr.dew"),
            ("slice", "stdlib/slice.dew"),
            ("addr", "stdlib/addr.dew"),
            ("atomic", "stdlib/atomic.dew"),
            ("alloc", "stdlib/alloc_foundation.dew"),
        ],
        "native_only": True,
    },
    "opt_passes": {
        "description": "Compiler optimization-pass microbenchmarks isolating self_host passes (24 benchmarks)",
        "sources": [
            "fixtures/benches/opt_passes_bench.dew",
        ],
        "modules": [],
    },
    "kernels": {
        "description": "Portable cross-target algorithmic kernels (10 benchmarks)",
        "sources": [
            "fixtures/benches/kernels_bench.dew",
        ],
        "modules": [],
    },
    "os_io_net": {
        "description": "Zero-libc Linux OS fs, buffered streams, loopback UDP/TCP, and clock syscalls (6 benchmarks)",
        "sources": [
            "fixtures/benches/os_io_net_bench.dew",
            "stdlib/types.dew",
            "stdlib/bytes.dew",
            "stdlib/buffers.dew",
            "stdlib/io.dew",
            "stdlib/fs.dew",
            "stdlib/sockets.dew",
            "stdlib/time.dew",
        ],
        "modules": [],
        "native_only": True,
    },
}


def fmt_ns(ns: float) -> str:
    if ns >= 1_000_000.0:
        return f"{ns / 1_000_000.0:7.2f} ms"
    if ns >= 1_000.0:
        return f"{ns / 1_000.0:7.2f} us"
    return f"{ns:7.1f} ns"


def fmt_rss(rss_bytes: int) -> str:
    if rss_bytes <= 0:
        return "    n/a"
    if rss_bytes >= 1024 * 1024:
        return f"{rss_bytes / (1024.0 * 1024.0):5.2f} MiB"
    return f"{rss_bytes / 1024.0:5.0f} KiB"


def geomean(vals: list[float]) -> float:
    pos = [v for v in vals if v > 0.0]
    if not pos:
        return 1.0
    return math.exp(sum(math.log(v) for v in pos) / len(pos))


def build_dew_bench_cmd(
    suite_name: str,
    *,
    target: str | None,
    opt: str,
    samples: int,
    sample_ms: int,
    warmup_ms: int,
    filter_text: str | None,
    list_only: bool,
    json_out: bool,
) -> list[str]:
    spec = SUITES[suite_name]
    cmd = [str(DEW), "bench"]
    if target:
        cmd.append(f"-Dtarget={target}")
    cmd.append(f"--opt={opt}")
    if list_only:
        cmd.append("--list")
    else:
        cmd.extend([
            "--samples", str(samples),
            "--sample-ms", str(sample_ms),
            "--warmup-ms", str(warmup_ms),
        ])
        if json_out:
            cmd.append("--json")
    if filter_text:
        cmd.extend(["--filter", filter_text])
    for mod_name, mod_path in spec["modules"]:  # type: ignore[index]
        cmd.extend(["--module", mod_name, str(ROOT / mod_path)])
    for src in spec["sources"]:  # type: ignore[index]
        cmd.append(str(ROOT / src))
    return cmd


def run_suite_json(
    suite_name: str,
    *,
    target: str | None,
    opt: str,
    samples: int,
    sample_ms: int,
    warmup_ms: int,
    filter_text: str | None,
) -> dict:
    cmd = build_dew_bench_cmd(
        suite_name,
        target=target,
        opt=opt,
        samples=samples,
        sample_ms=sample_ms,
        warmup_ms=warmup_ms,
        filter_text=filter_text,
        list_only=False,
        json_out=True,
    )
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Suite '{suite_name}' (--opt={opt}, target={target or 'native'}) failed:\n"
            f"{proc.stderr or proc.stdout}"
        )
    return json.loads(proc.stdout)


def print_suite_table(suite_name: str, payload: dict) -> None:
    benches = payload.get("benchmarks", [])
    print(f"\n=== {suite_name} ({len(benches)} benchmarks, target={payload.get('target')}) ===")
    print(f"{'Benchmark':44s} {'Median':>10s} {'+/- MAD':>10s} {'Peak RSS':>10s}")
    print("-" * 78)
    for b in benches:
        print(
            f"{b['name'][:44]:44s} "
            f"{fmt_ns(b['median_ns']):>10s} "
            f"{fmt_ns(b['mad_ns']):>10s} "
            f"{fmt_rss(int(b.get('peak_rss_bytes', 0))):>10s}"
        )


def print_compare_table(
    title: str,
    left_label: str,
    right_label: str,
    left_suites: dict[str, dict],
    right_suites: dict[str, dict],
) -> None:
    print(f"\n=== {title}: {left_label} -> {right_label} ===")
    all_ratios: list[float] = []
    for suite_name, r_payload in right_suites.items():
        l_payload = left_suites.get(suite_name)
        if not l_payload:
            continue
        l_map = {b["name"]: b for b in l_payload.get("benchmarks", [])}
        suite_ratios: list[float] = []
        print(f"\n[{suite_name}]")
        print(f"{'Benchmark':44s} {left_label:>10s} {right_label:>10s} {'Speedup':>9s} {'RSS':>9s}")
        print("-" * 86)
        for rb in r_payload.get("benchmarks", []):
            lb = l_map.get(rb["name"])
            if not lb:
                continue
            ratio = lb["median_ns"] / rb["median_ns"] if rb["median_ns"] > 0 else 0.0
            suite_ratios.append(ratio)
            all_ratios.append(ratio)
            print(
                f"{rb['name'][:44]:44s} "
                f"{fmt_ns(lb['median_ns']):>10s} "
                f"{fmt_ns(rb['median_ns']):>10s} "
                f"{ratio:8.2f}x "
                f"{fmt_rss(int(rb.get('peak_rss_bytes', 0))):>9s}"
            )
        if suite_ratios:
            print(
                f"  -> {suite_name} geomean: {geomean(suite_ratios):.2f}x "
                f"(median {statistics.median(suite_ratios):.2f}x, "
                f"range {min(suite_ratios):.2f}x..{max(suite_ratios):.2f}x)"
            )
    if all_ratios:
        print(
            f"\nOVERALL ({len(all_ratios)} benchmarks): geomean {geomean(all_ratios):.2f}x, "
            f"median {statistics.median(all_ratios):.2f}x, "
            f"range {min(all_ratios):.2f}x..{max(all_ratios):.2f}x"
        )


def parse_args(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Run Dewdrop's comprehensive benchmark suites.")
    ap.add_argument(
        "--suites",
        nargs="+",
        choices=["all", *SUITES.keys()],
        default=["all"],
        help="Benchmark suites to run (default: all).",
    )
    ap.add_argument("--list-suites", action="store_true", help="List available suites and exit.")
    ap.add_argument("--list", action="store_true", help="List individual benchmarks in selected suites.")
    ap.add_argument("--target", default=None, help="Target architecture (e.g. x86_64, aarch64, riscv64, wasm32-wasi).")
    ap.add_argument("--opt", choices=["release", "debug"], default="release", help="Optimization level (default: release).")
    ap.add_argument(
        "--opt-compare",
        action="store_true",
        help="Run selected suites under both --opt=debug and --opt=release to measure optimization pass speedups.",
    )
    ap.add_argument("--samples", type=int, default=12, help="Samples per benchmark (default: 12).")
    ap.add_argument("--sample-ms", type=int, default=12, help="Target ms per sample (default: 12).")
    ap.add_argument("--warmup-ms", type=int, default=15, help="Warmup ms per benchmark (default: 15).")
    ap.add_argument("--filter", default=None, help="Substring filter on benchmark names.")
    ap.add_argument("--save", type=Path, default=None, help="Save combined JSON results to path.")
    ap.add_argument("--compare", type=Path, default=None, help="Compare against a saved JSON baseline.")
    ap.add_argument("--json", action="store_true", help="Emit combined JSON to stdout.")
    return ap.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    if args.list_suites:
        for name, spec in SUITES.items():
            print(f"{name:15s}  {spec['description']}")
        return 0

    if "all" in args.suites:
        is_wasm = bool(args.target and args.target.startswith("wasm"))
        selected = [
            name for name, spec in SUITES.items()
            if not (is_wasm and spec.get("native_only"))
        ]
    else:
        selected = list(dict.fromkeys(args.suites))

    if args.list:
        total = 0
        for name in selected:
            cmd = build_dew_bench_cmd(
                name,
                target=args.target,
                opt=args.opt,
                samples=args.samples,
                sample_ms=args.sample_ms,
                warmup_ms=args.warmup_ms,
                filter_text=args.filter,
                list_only=True,
                json_out=False,
            )
            out = subprocess.check_output(cmd, cwd=ROOT, text=True).splitlines()
            print(f"[{name}] ({len(out)})")
            for line in out:
                print(f"  {line}")
            total += len(out)
        print(f"\nTotal: {total} benchmarks across {len(selected)} suites.")
        return 0

    if args.opt_compare:
        debug_results: dict[str, dict] = {}
        release_results: dict[str, dict] = {}
        for name in selected:
            debug_results[name] = run_suite_json(
                name,
                target=args.target,
                opt="debug",
                samples=args.samples,
                sample_ms=args.sample_ms,
                warmup_ms=args.warmup_ms,
                filter_text=args.filter,
            )
            release_results[name] = run_suite_json(
                name,
                target=args.target,
                opt="release",
                samples=args.samples,
                sample_ms=args.sample_ms,
                warmup_ms=args.warmup_ms,
                filter_text=args.filter,
            )
        combined = {
            "schema": "dew-bench-suite-opt-compare-v1",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "target": args.target or "native",
            "debug": debug_results,
            "release": release_results,
        }
        if args.save:
            args.save.parent.mkdir(parents=True, exist_ok=True)
            args.save.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")
        if args.json:
            print(json.dumps(combined, indent=2))
        else:
            print_compare_table("Optimization Pass Impact", "debug", "release", debug_results, release_results)
        return 0

    results: dict[str, dict] = {}
    for name in selected:
        results[name] = run_suite_json(
            name,
            target=args.target,
            opt=args.opt,
            samples=args.samples,
            sample_ms=args.sample_ms,
            warmup_ms=args.warmup_ms,
            filter_text=args.filter,
        )

    combined = {
        "schema": "dew-bench-suite-v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": args.target or "native",
        "opt": args.opt,
        "suites": results,
    }
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(combined, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(combined, indent=2))
    elif args.compare:
        baseline = json.loads(args.compare.read_text(encoding="utf-8"))
        base_suites = baseline.get("suites", baseline.get("release", {}))
        print_compare_table("Baseline Comparison", "baseline", "current", base_suites, results)
    else:
        for name, payload in results.items():
            print_suite_table(name, payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
