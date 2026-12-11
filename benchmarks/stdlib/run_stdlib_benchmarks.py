#!/usr/bin/env python3
"""Stdlib benchmark harness: Dew vs C vs Zig timing, allocations, peak RSS, and footprint."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
BENCH_DIR = ROOT / "benchmarks" / "stdlib"
BUILD_DIR = ROOT / "build" / "stdlib_benchmarks"
COMPILER = ROOT / "build" / "dewdrop-dew"
LINK_NATIVE = ROOT / "scripts" / "link_native.py"

DEW_STDLIB_FILES = [
    "stdlib/types.dew",
    "stdlib/bytes.dew",
    "stdlib/arrays.dew",
    "stdlib/buffers.dew",
    "stdlib/numbers.dew",
    "stdlib/utf8.dew",
    "stdlib/swar.dew",
    "stdlib/math.dew",
    "stdlib/crypto.dew",
    "stdlib/compress.dew",
    "stdlib/json.dew",
    "stdlib/csv.dew",
    "stdlib/http.dew",
    "stdlib/url.dew",
    "stdlib/glob.dew",
    "stdlib/yaml.dew",
    "stdlib/toml.dew",
    "stdlib/arena.dew",
    "stdlib/time.dew",
    "stdlib/args.dew",
    "stdlib/io.dew",
]

# Benchmarks whose checksums must match identically across Dew, C, and Zig.
EXACT_PARITY_CASES = {
    "bytes_eq_64k",
    "bytes_find_byte_64k",
    "bytes_find_sub_64k",
    "bytes_copy_append_64k",
    "bytes_ascii_lower_64k",
    "utf8_valid_64k",
    "utf8_char_count_64k",
    "crc32_256k",
    "sha256_256k",
    "sha512_256k",
    "blake3_256k",
    "hmac_sha256_64k",
    "pbkdf2_sha256_1k",
    "ct_bytes_equal_64k",
    "adler32_256k",
    "fmt_u64_10k",
    "parse_u64_10k",
    "array_u8_grow_256k",
}


def find_zig() -> str | None:
    mise = shutil.which("mise")
    if mise:
        try:
            out = subprocess.check_output(
                [mise, "-C", str(ROOT / "benchmarks"), "which", "zig"],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            if out and Path(out).is_file():
                return out
        except (subprocess.SubprocessError, OSError):
            pass
    return shutil.which("zig")


def run_with_rss(cmd: list[str], cwd: Path = ROOT) -> tuple[int, str, str, int]:
    """Run cmd via /usr/bin/time -f PEAK_RSS_KIB=%M to get true child peak RSS (KiB)."""
    time_bin = "/usr/bin/time"
    if Path(time_bin).is_file():
        with tempfile.NamedTemporaryFile(prefix="rss-", suffix=".txt", dir=BUILD_DIR, delete=False) as tf:
            rss_file = Path(tf.name)
        try:
            r = subprocess.run(
                [time_bin, "-o", str(rss_file), "-f", "%M", *cmd],
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            rss_txt = rss_file.read_text(encoding="utf-8", errors="replace").strip().splitlines()
            rss = int(rss_txt[-1]) if rss_txt and rss_txt[-1].isdigit() else 0
            return r.returncode, r.stdout, r.stderr, rss
        finally:
            rss_file.unlink(missing_ok=True)
    r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return r.returncode, r.stdout, r.stderr, 0


def text_section_bytes(binary: Path) -> int:
    try:
        out = subprocess.check_output(["size", str(binary)], text=True)
        lines = out.strip().splitlines()
        if len(lines) >= 2:
            return int(lines[1].split()[0])
    except (subprocess.SubprocessError, OSError, ValueError):
        pass
    return 0


def build_dew(src_files: list[Path], out_bin: Path, *, bench_stats: bool = False) -> float:
    obj = out_bin.with_suffix(".o")
    t0 = time.perf_counter()
    with obj.open("wb") as f:
        r = subprocess.run(
            [str(COMPILER), "-Dtarget=x86_64", "-Dos=linux", *[str(p) for p in src_files]],
            cwd=ROOT,
            stdout=f,
            stderr=subprocess.PIPE,
        )
    if r.returncode != 0:
        raise RuntimeError(f"Dew compile failed:\n{r.stderr.decode()}")
    link_cmd = [
        sys.executable,
        str(LINK_NATIVE),
        "linux-x86_64",
        str(obj),
        str(out_bin),
        "--runtime-dew",
        str(COMPILER),
    ]
    if bench_stats:
        link_cmd.append("--bench-stats")
    r2 = subprocess.run(link_cmd, cwd=ROOT, stderr=subprocess.PIPE, stdout=subprocess.PIPE)
    if r2.returncode != 0:
        raise RuntimeError(f"Dew link failed:\n{r2.stderr.decode()}\n{r2.stdout.decode()}")
    return (time.perf_counter() - t0) * 1000.0


def parse_results(stdout: str) -> tuple[dict[str, dict], dict[str, dict]]:
    timings: dict[str, dict] = {}
    allocs: dict[str, dict] = {}
    for line in stdout.splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "RESULT" and len(parts) == 8:
            _, grp, name, chk, batch, med, mn, p95 = parts
            timings[name] = {
                "group": grp,
                "checksum": int(chk),
                "batch": int(batch),
                "median_ns": int(med),
                "min_ns": int(mn),
                "p95_ns": int(p95),
            }
        elif parts[0] == "ALLOCS" and len(parts) == 9:
            _, grp, name, chk, a0, a1, a2, a3, a4 = parts
            allocs[name] = {
                "group": grp,
                "checksum": int(chk),
                "array_allocs": int(a0),
                "slot_expands": int(a1),
                "mmaps": int(a2),
                "slab_reuses": int(a3),
                "bytes_mapped": int(a4),
            }
    return timings, allocs


def measure_footprint() -> dict[str, dict]:
    fp: dict[str, dict] = {}
    with tempfile.TemporaryDirectory(dir=BUILD_DIR) as td:
        tdir = Path(td)
        empty = tdir / "empty.dew"
        empty.write_text("pub fn main() -> U32 { 0u32 }\n", encoding="utf-8")
        hello = tdir / "hello.dew"
        hello.write_text('pub fn main() -> U32 { let _ = write_ln("hello"); 0u32 }\n', encoding="utf-8")

        cases = [
            ("empty_main", [empty]),
            ("hello_io", [ROOT / "stdlib/types.dew", ROOT / "stdlib/bytes.dew", ROOT / "stdlib/io.dew", hello]),
            ("unused_stdlib_all", [*(ROOT / p for p in DEW_STDLIB_FILES), empty]),
        ]
        for label, srcs in cases:
            out_bin = tdir / label
            ms = build_dew(srcs, out_bin)
            raw_sz = out_bin.stat().st_size
            txt_sz = text_section_bytes(out_bin)
            stripped = tdir / f"{label}.stripped"
            shutil.copy2(out_bin, stripped)
            subprocess.run(["strip", str(stripped)], check=False)
            fp[label] = {
                "compile_link_ms": round(ms, 2),
                "binary_bytes": raw_sz,
                "stripped_bytes": stripped.stat().st_size,
                "text_bytes": txt_sz,
            }
    return fp


def fmt_ns(ns: int | None) -> str:
    if ns is None:
        return "-"
    if ns >= 1_000_000:
        return f"{ns / 1e6:.2f} ms"
    if ns >= 1_000:
        return f"{ns / 1e3:.1f} us"
    return f"{ns} ns"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default=None, help="Run only one group")
    ap.add_argument("--skip-peers", action="store_true", help="Skip building/running C and Zig peers")
    ap.add_argument("--skip-footprint", action="store_true", help="Skip footprint measurement")
    ap.add_argument("--save", default=None, help="Save results JSON to build/stdlib_benchmarks/<tag>.json")
    ap.add_argument("--compare", default=None, help="Compare against saved tag in build/stdlib_benchmarks/<tag>.json")
    args = ap.parse_args()

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    dew_srcs = [*(ROOT / p for p in DEW_STDLIB_FILES), BENCH_DIR / "stdlib_bench.dew"]

    dew_bin = BUILD_DIR / "stdlib_bench_dew"
    dew_alloc_bin = BUILD_DIR / "stdlib_bench_dew_allocs"
    print("Building Dew stdlib benchmark (timed + alloc-probe)...", flush=True)
    dew_build_ms = build_dew(dew_srcs, dew_bin, bench_stats=False)
    build_dew(dew_srcs, dew_alloc_bin, bench_stats=True)
    print(f"  Dew built in {dew_build_ms:.1f} ms ({dew_bin.stat().st_size} B, .text={text_section_bytes(dew_bin)} B)", flush=True)

    c_bin = BUILD_DIR / "stdlib_bench_c"
    zig_bin = BUILD_DIR / "stdlib_bench_zig"
    have_c = False
    have_zig = False
    if not args.skip_peers:
        clang = shutil.which("clang") or shutil.which("gcc")
        if clang:
            r = subprocess.run(
                [clang, "-O3", "-march=x86-64-v3", "-fno-math-errno", str(BENCH_DIR / "stdlib_bench.c"), "-o", str(c_bin), "-lz", "-lm"],
                cwd=ROOT,
                stderr=subprocess.PIPE,
                text=True,
            )
            if r.returncode == 0:
                have_c = True
            else:
                print(f"Warning: C build failed:\n{r.stderr}", file=sys.stderr)
        zig = find_zig()
        if zig:
            r = subprocess.run(
                [zig, "build-exe", "-OReleaseFast", "-mcpu=x86_64_v3", str(BENCH_DIR / "stdlib_bench.zig"), f"-femit-bin={zig_bin}"],
                cwd=BUILD_DIR,
                stderr=subprocess.PIPE,
                text=True,
            )
            if r.returncode == 0:
                have_zig = True
            else:
                print(f"Warning: Zig build failed:\n{r.stderr}", file=sys.stderr)

    group_args = ["--group", args.group] if args.group else []

    print("Running Dew alloc probe...", flush=True)
    rc, a_out, a_err, _ = run_with_rss([str(dew_alloc_bin), "--allocs", *group_args])
    if rc != 0:
        print(f"Dew alloc probe failed ({rc}):\n{a_err}", file=sys.stderr)
        return 1
    _, dew_allocs = parse_results(a_out)

    print("Running Dew timed benchmarks...", flush=True)
    rc, d_out, d_err, dew_rss = run_with_rss([str(dew_bin), *group_args])
    if rc != 0:
        print(f"Dew timed run failed ({rc}):\n{d_err}", file=sys.stderr)
        return 1
    dew_timings, _ = parse_results(d_out)

    c_timings: dict[str, dict] = {}
    c_rss = 0
    if have_c:
        print("Running C peer...", flush=True)
        rc, c_out, c_err, c_rss = run_with_rss([str(c_bin), *group_args])
        if rc != 0:
            print(f"C run failed ({rc}):\n{c_err}", file=sys.stderr)
        else:
            c_timings, _ = parse_results(c_out)

    zig_timings: dict[str, dict] = {}
    zig_rss = 0
    if have_zig and not args.group:
        print("Running Zig peer...", flush=True)
        rc, z_out, z_err, zig_rss = run_with_rss([str(zig_bin)])
        if rc != 0:
            print(f"Zig run failed ({rc}):\n{z_err}", file=sys.stderr)
        else:
            zig_timings, _ = parse_results(z_out)
    elif have_zig and args.group:
        rc, z_out, z_err, zig_rss = run_with_rss([str(zig_bin)])
        if rc == 0:
            zig_timings, _ = parse_results(z_out)

    # Verify exact parity checksums
    mismatches = []
    for name in EXACT_PARITY_CASES:
        if name not in dew_timings:
            continue
        dc = dew_timings[name]["checksum"]
        if name in c_timings and c_timings[name]["checksum"] != dc:
            mismatches.append((name, "c", dc, c_timings[name]["checksum"]))
        if name in zig_timings and zig_timings[name]["checksum"] != dc:
            mismatches.append((name, "zig", dc, zig_timings[name]["checksum"]))

    footprint = {} if args.skip_footprint else measure_footprint()

    payload = {
        "rss_kib": {"dew": dew_rss, "c": c_rss, "zig": zig_rss},
        "dew": dew_timings,
        "dew_allocs": dew_allocs,
        "c": c_timings,
        "zig": zig_timings,
        "footprint": footprint,
    }

    if args.save:
        out_path = BUILD_DIR / f"{args.save}.json"
        out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"Saved results to {out_path}")

    base = None
    if args.compare:
        bpath = BUILD_DIR / f"{args.compare}.json"
        if bpath.is_file():
            base = json.loads(bpath.read_text(encoding="utf-8"))

    print()
    print(f"Peak RSS (KiB): Dew={dew_rss}  C={c_rss}  Zig={zig_rss}")
    print()
    hdr = "| Group | Benchmark | Dew med | C med | Dew/C | Zig med | Dew/Zig | Allocs | Expands | Mmaps | Reuses |"
    sep = "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    if base:
        hdr += " vs Base |"
        sep += " ---: |"
    print(hdr)
    print(sep)
    for name, d in dew_timings.items():
        grp = d["group"]
        dm = d["median_ns"]
        cm = c_timings[name]["median_ns"] if name in c_timings else None
        zm = zig_timings[name]["median_ns"] if name in zig_timings else None
        dc_r = f"{dm / cm:.2f}x" if cm and cm > 0 else "-"
        dz_r = f"{dm / zm:.2f}x" if zm and zm > 0 else "-"
        al = dew_allocs.get(name, {})
        row = (
            f"| {grp} | {name} | {fmt_ns(dm)} | {fmt_ns(cm)} | {dc_r} | {fmt_ns(zm)} | {dz_r} "
            f"| {al.get('array_allocs', 0)} | {al.get('slot_expands', 0)} | {al.get('mmaps', 0)} | {al.get('slab_reuses', 0)} |"
        )
        if base:
            bm = base.get("dew", {}).get(name, {}).get("median_ns")
            if bm and dm > 0:
                row += f" {bm / dm:.2f}x |"
            else:
                row += " - |"
        print(row)

    if footprint:
        print("\nFootprint:")
        print("| Case | Compile+Link (ms) | Binary (B) | Stripped (B) | .text (B) |")
        print("| --- | ---: | ---: | ---: | ---: |")
        for k, v in footprint.items():
            print(f"| {k} | {v['compile_link_ms']:.1f} | {v['binary_bytes']} | {v['stripped_bytes']} | {v['text_bytes']} |")

    if mismatches:
        print("\nCHECKSUM MISMATCHES:", file=sys.stderr)
        for name, peer, dc, pc in mismatches:
            print(f"  {name}: dew={dc} vs {peer}={pc}", file=sys.stderr)
        return 1
    print("\nAll exact-parity checksums matched across Dew, C, and Zig!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
