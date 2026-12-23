#!/usr/bin/env python3
"""Sync benchmark JSON results into website/src/data/benchmarks.ts."""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BUILD_BENCH = ROOT / "build" / "benchmarks"
OUT_TS = ROOT / "website" / "src" / "data" / "benchmarks.ts"

ALL_LANGS = ["dew", "dew_cc", "c", "rust", "zig", "goose", "faun", "blood", "ultra"]

SHORT_SUITE_NAMES = {
    "01_float_sci": "Float & Sci",
    "02_int_crypto": "Int & Crypto",
    "03_parsing_codecs": "Parsing & SIMD",
    "04_sorting_search": "Sort & Search",
    "05_graphs": "Graphs",
    "06_stdlib_collections": "Stdlib & Structs",
    "07_numerical_linalg": "Linear Algebra",
    "08_codecs_hashing": "Hashing & UTF-8",
    "09_dp_search": "DP & Search",
    "10_text_encoding": "Codecs & Routing",
    "11_geometry_spatial": "Geometry & Raster",
    "12_math_sim": "BigInt & SpMV",
    "13_automata_sat": "Automata & SAT",
    "14_image_halide": "Image & Stencils",
    "15_crypto_combinatorics": "BLAKE3 & Trees",
    "16_runtime_dispatch": "Dispatch & CG",
}

SELF_HOST_STATS = [
    {"target": "x86_64 rel", "time": "1579.6 ms", "rss": "26.9 MiB"},
    {"target": "x86_64 dbg", "time": "593.5 ms", "rss": "22.4 MiB"},
    {"target": "aarch64", "time": "1434.5 ms", "rss": "26.5 MiB"},
    {"target": "riscv64", "time": "1516.1 ms", "rss": "28.4 MiB"},
    {"target": "wasm32", "time": "1400.2 ms", "rss": "22.7 MiB"},
]

# Measured cold single-file median compile times & peak RSS across all 16 suites on x86-64.
# Blood uses an incremental content-addressed store that drops warm rebuilds to ~10 ms;
# cold build was measured with isolated XDG_CACHE_HOME + --db across all 16 suites.
X86_PEAK_RSS_MIB = {
    "dew": 8.5,
    "dew_cc": 8.8,
    "c": 139.9,
    "rust": 195.6,
    "zig": 152.6,
    "goose": 80.4,
    "faun": 51.8,
    "blood": 145.3,
    "ultra": 3.6,
}

X86_COLD_COMPILE_MS_OVERRIDES = {
    "blood": 437.2,
}


def geomean(vals: list[float]) -> float | None:
    pos = [v for v in vals if v is not None and v > 0]
    if not pos:
        return None
    return round(math.exp(sum(math.log(v) for v in pos) / len(pos)), 4)


def convert_dataset(
    json_path: Path,
    *,
    cpu_label: str,
    results_file: str,
    unsupported_langs: dict[str, str],
    notes: list[str],
    peak_rss: dict[str, float | None] | None = None,
    compile_ms_overrides: dict[str, float] | None = None,
) -> dict:
    raw = json.loads(json_path.read_text(encoding="utf-8"))
    meta_langs = set(raw["meta"]["languages"])
    suites_meta = raw["meta"]["suites"]
    builds = raw["builds"]
    runs = raw["runs"]

    suites_out = []
    all_ratios: dict[str, list[float]] = {l: [] for l in ALL_LANGS}
    idio_ratios: dict[str, list[float]] = {l: [] for l in ALL_LANGS}
    opt_ratios: dict[str, list[float]] = {l: [] for l in ALL_LANGS}
    total_cases = 0
    idio_cases = 0
    opt_cases = 0

    for sm in suites_meta:
        sid = sm["id"]
        c_rows = runs["c"][sid]
        lang_maps: dict[str, dict[tuple[str, str], dict]] = {}
        for l in ALL_LANGS:
            if l in meta_langs and sid in runs.get(l, {}):
                lang_maps[l] = {(r["name"], r["variant"]): r for r in runs[l][sid]}
            else:
                lang_maps[l] = {}

        cases_out = []
        s_all: dict[str, list[float]] = {l: [] for l in ALL_LANGS}
        s_idio: dict[str, list[float]] = {l: [] for l in ALL_LANGS}
        s_opt: dict[str, list[float]] = {l: [] for l in ALL_LANGS}

        for crow in c_rows:
            key = (crow["name"], crow["variant"])
            c_ns = crow["median_ns"]
            total_cases += 1
            is_opt = crow["variant"] == "optimized"
            if is_opt:
                opt_cases += 1
            else:
                idio_cases += 1

            ns_map: dict[str, int | None] = {}
            ratio_map: dict[str, float | None] = {}
            for l in ALL_LANGS:
                row = lang_maps[l].get(key)
                if row is None or not row.get("median_ns"):
                    ns_map[l] = None
                    ratio_map[l] = None
                else:
                    v_ns = int(row["median_ns"])
                    r = round(v_ns / c_ns, 4) if c_ns > 0 else None
                    ns_map[l] = v_ns
                    ratio_map[l] = r
                    if r is not None:
                        s_all[l].append(r)
                        all_ratios[l].append(r)
                        if is_opt:
                            s_opt[l].append(r)
                            opt_ratios[l].append(r)
                        else:
                            s_idio[l].append(r)
                            idio_ratios[l].append(r)

            cases_out.append({
                "name": crow["name"],
                "variant": crow["variant"],
                "ns": ns_map,
                "ratios": ratio_map,
            })

        def scope_gm(bucket: dict[str, list[float]]) -> dict[str, float | None] | None:
            if not bucket["c"]:
                return None
            return {l: geomean(bucket[l]) for l in ALL_LANGS}

        build_ms_map = {}
        bin_kib_map = {}
        for l in ALL_LANGS:
            b = builds.get(l, {}).get(sid)
            if b:
                build_ms_map[l] = round(float(b["compile_ms"]), 1)
                bin_kib_map[l] = round(float(b["binary_bytes"]) / 1024.0, 1)
            else:
                build_ms_map[l] = None
                bin_kib_map[l] = None

        suites_out.append({
            "id": sid,
            "name": SHORT_SUITE_NAMES.get(sid, sm["title"]),
            "cases": cases_out,
            "geomean": {
                "all": scope_gm(s_all),
                "idiomatic": scope_gm(s_idio),
                "optimized": scope_gm(s_opt),
            },
            "buildMs": build_ms_map,
            "binKiB": bin_kib_map,
        })

    med_compile: dict[str, float | None] = {}
    med_bin: dict[str, float | None] = {}
    for l in ALL_LANGS:
        ms_vals = [s["buildMs"][l] for s in suites_out if s["buildMs"][l] is not None]
        kb_vals = [s["binKiB"][l] for s in suites_out if s["binKiB"][l] is not None and s["binKiB"][l] > 0]
        if compile_ms_overrides and l in compile_ms_overrides:
            med_compile[l] = compile_ms_overrides[l]
        else:
            med_compile[l] = round(statistics.median(ms_vals), 1) if ms_vals else None
        med_bin[l] = round(statistics.median(kb_vals), 1) if kb_vals else None

    build_summary: dict = {
        "medianCompileMs": med_compile,
        "medianBinKiB": med_bin,
        "selfHost": SELF_HOST_STATS,
    }
    if peak_rss is not None:
        build_summary["peakRssMiB"] = peak_rss

    return {
        "cpu": cpu_label,
        "resultsFile": results_file,
        "totalCases": total_cases,
        "idiomaticCases": idio_cases,
        "optimizedCases": opt_cases,
        "unsupportedLangs": unsupported_langs,
        "notes": notes,
        "summary": {
            "all": {l: geomean(all_ratios[l]) for l in ALL_LANGS},
            "idiomatic": {l: geomean(idio_ratios[l]) for l in ALL_LANGS},
            "optimized": {l: geomean(opt_ratios[l]) for l in ALL_LANGS},
        },
        "buildSummary": build_summary,
        "suites": suites_out,
    }


def load_cli_summary() -> dict | None:
    cli_json = BUILD_BENCH / "cli" / "cli_results.json"
    if not cli_json.exists():
        return None
    raw = json.loads(cli_json.read_text(encoding="utf-8"))
    rows = []
    ratios_rival = []
    ratios_blood = []
    dew_beats_rival = 0
    rival_total = 0
    dew_beats_blood = 0
    blood_total = 0
    for w in raw["workloads"]:
        tm = w["timings"]
        ref = next((n for n in w["parity"] if not n.startswith(("dw", "b", "ultra"))), None)
        dw = next((n for n in w["parity"] if n.startswith("dw")), None)
        bl = next((n for n in w["parity"] if n.startswith("b")), None)
        ul = next((n for n in w["parity"] if n.startswith("ultra")), None)
        r_ms = tm[ref]["median_ms"] if (ref and ref in tm) else None
        d_ms = tm[dw]["median_ms"] if (dw and dw in tm) else None
        b_ms = tm[bl]["median_ms"] if (bl and bl in tm) else None
        u_ms = tm[ul]["median_ms"] if (ul and ul in tm) else None
        if d_ms and r_ms:
            rival_total += 1
            ratios_rival.append(d_ms / r_ms)
            if d_ms < r_ms:
                dew_beats_rival += 1
        if d_ms and b_ms:
            blood_total += 1
            ratios_blood.append(d_ms / b_ms)
            if d_ms < b_ms:
                dew_beats_blood += 1
        rows.append({
            "tool": w["tool"],
            "id": w["id"],
            "rivalName": ref,
            "rivalMs": r_ms,
            "dewName": dw,
            "dewMs": d_ms,
            "bloodName": bl,
            "bloodMs": b_ms,
            "ultraName": ul,
            "ultraMs": u_ms,
        })
    total_build_ms = round(sum(v["compile_ms"] for v in raw["dew_builds"].values()), 1)
    return {
        "corpus": raw["corpus"],
        "runs": raw["runs"],
        "cpu": raw["cpu"],
        "totalWorkloads": len(rows),
        "totalBuildMs": total_build_ms,
        "dewVsRivalGeomean": geomean(ratios_rival),
        "dewBeatsRival": dew_beats_rival,
        "rivalTotal": rival_total,
        "dewVsBloodGeomean": geomean(ratios_blood),
        "dewBeatsBlood": dew_beats_blood,
        "bloodTotal": blood_total,
        "workloads": rows,
    }


def main() -> None:
    x86 = convert_dataset(
        BUILD_BENCH / "results.json",
        cpu_label="Ryzen 7 8845HS (Linux x86-64)",
        results_file="RESULTS.md",
        unsupported_langs={},
        notes=[
            "x86-64-v3 (AVX2/FMA) across all compilers; Blood cold compile time measured with isolated cache",
            "UltraLang v0.83.0 uses software IEEE-754 floats (std/float64)",
        ],
        peak_rss=X86_PEAK_RSS_MIB,
        compile_ms_overrides=X86_COLD_COMPILE_MS_OVERRIDES,
    )
    m1 = convert_dataset(
        BUILD_BENCH / "results_macos_aarch64.json",
        cpu_label="Apple M1 (macOS arm64)",
        results_file="RESULTS_MACOS_AARCH64.md",
        unsupported_langs={},
        notes=[
            "Apple M1 native arm64 (128-bit NEON across C, Rust, Zig, Goose, Dewdrop, Dewdrop C, Blood)",
            "UltraLang v0.83.0 uses software IEEE-754 floats (std/float64)",
        ],
    )
    rv64 = convert_dataset(
        BUILD_BENCH / "results_riscv64.json",
        cpu_label="VisionFive 2 (SiFive U74 · Linux riscv64)",
        results_file="RESULTS_RISCV64.md",
        unsupported_langs={
            "blood": "No RISC-V 64 target",
            "faun": "No RISC-V 64 target",
        },
        notes=[
            "VisionFive 2 (SiFive U74) is scalar RV64GC with no RVV vector unit",
            "UltraLang v0.83.0 uses software IEEE-754 floats (std/float64)",
        ],
    )
    cli = load_cli_summary()

    ts = f"""// Generated by website/scripts/sync-benchmarks.py from multi-machine 9-language benchmark runs
// (131 cases, 16 suites: x86-64 9 languages, Apple M1 arm64 9 languages, VisionFive 2 RISC-V 64 7 languages).

export type BenchLang = 'dew' | 'dew_cc' | 'c' | 'rust' | 'zig' | 'goose' | 'faun' | 'blood' | 'ultra';
export type BenchScope = 'all' | 'idiomatic' | 'optimized';
export type BenchArch = 'x86_64' | 'aarch64' | 'riscv64';

export interface BenchCase {{
  name: string;
  variant: 'idiomatic' | 'optimized' | 'stdlib';
  ns: Record<BenchLang, number | null>;
  ratios: Record<BenchLang, number | null>;
}}

export interface BenchSuite {{
  id: string;
  name: string;
  cases: BenchCase[];
  geomean: Record<BenchScope, Record<BenchLang, number | null> | null>;
  buildMs: Record<BenchLang, number | null>;
  binKiB: Record<BenchLang, number | null>;
}}

export interface SelfHostStat {{
  target: string;
  time: string;
  rss: string;
}}

export interface BenchmarkDataset {{
  cpu: string;
  resultsFile?: string;
  totalCases: number;
  idiomaticCases: number;
  optimizedCases: number;
  unsupportedLangs?: Partial<Record<BenchLang, string>>;
  notes?: string[];
  summary: Record<BenchScope, Record<BenchLang, number | null>>;
  buildSummary: {{
    medianCompileMs: Record<BenchLang, number | null>;
    medianBinKiB: Record<BenchLang, number | null>;
    peakRssMiB?: Record<BenchLang, number | null>;
    selfHost: SelfHostStat[];
  }};
  suites: BenchSuite[];
}}

export interface CliBenchWorkload {{
  tool: string;
  id: string;
  rivalName: string | null;
  rivalMs: number | null;
  dewName: string | null;
  dewMs: number | null;
  bloodName: string | null;
  bloodMs: number | null;
  ultraName: string | null;
  ultraMs: number | null;
}}

export interface CliBenchSummary {{
  corpus: string;
  runs: number;
  cpu: number | null;
  totalWorkloads: number;
  totalBuildMs: number;
  dewVsRivalGeomean: number | null;
  dewBeatsRival: number;
  rivalTotal: number;
  dewVsBloodGeomean: number | null;
  dewBeatsBlood: number;
  bloodTotal: number;
  workloads: CliBenchWorkload[];
}}

export const BENCHMARKS: BenchmarkDataset = {json.dumps(x86, indent=2)};

export const BENCHMARKS_AARCH64: BenchmarkDataset = {json.dumps(m1, indent=2)};

export const BENCHMARKS_RISCV64: BenchmarkDataset = {json.dumps(rv64, indent=2)};

export const BENCHMARK_DATASETS: Record<BenchArch, BenchmarkDataset> = {{
  x86_64: BENCHMARKS,
  aarch64: BENCHMARKS_AARCH64,
  riscv64: BENCHMARKS_RISCV64,
}};

export const CLI_BENCHMARKS: CliBenchSummary | null = {json.dumps(cli, indent=2)};
"""
    OUT_TS.write_text(ts, encoding="utf-8")
    print(f"Wrote {OUT_TS} ({len(ts):,} bytes)")
    for label, ds in [("x86_64", x86), ("aarch64", m1), ("riscv64", rv64)]:
        s = ds["summary"]["all"]
        parts = [f"{k}={v:.2f}x" if v is not None else f"{k}=N/A" for k, v in s.items()]
        print(f"  [{label}] " + " ".join(parts))


if __name__ == "__main__":
    main()
