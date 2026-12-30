#!/usr/bin/env python3
"""Build, checksum-verify, run, and analyze the 5-language Dewdrop benchmark suite."""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import re
import shlex
import shutil
import statistics
import subprocess
import sys
import threading
import time
import tomllib

_WRAPPER_LOCK = threading.Lock()

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "benchmarks"
BUILD_DIR = ROOT / "build" / "benchmarks"


def _mise_which(tool: str) -> str | None:
    mise = shutil.which("mise")
    if not mise:
        return None
    try:
        if tool == "rustc":
            out = subprocess.check_output(
                [mise, "-C", str(BENCH_DIR), "exec", "--", "rustup", "which", "rustc"],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            if out:
                return out
        out = subprocess.check_output(
            [mise, "-C", str(BENCH_DIR), "which", tool],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or None
    except (subprocess.SubprocessError, OSError):
        return None


def _find_tool(env_var: str, tool: str, fallback: str | None = None) -> str:
    override = os.environ.get(env_var)
    if override:
        return override
    pinned = _mise_which(tool)
    if pinned:
        return pinned
    return shutil.which(tool) or (shutil.which(fallback) if fallback else None) or tool


RUSTC = _find_tool("RUSTC", "rustc")
CLANG = _find_tool("CC", "clang", fallback="gcc")
ZIG = _find_tool("ZIG", "zig")
GOOSE = _find_tool("GOOSE", "goose")
FAUN = os.environ.get("FAUN") or shutil.which("faun") or (str(Path.home() / ".local" / "bin" / "faun") if (Path.home() / ".local" / "bin" / "faun").is_file() else "faun")
BLOOD = os.environ.get("BLOOD") or shutil.which("blood") or (str(Path.home() / ".local" / "bin" / "blood") if (Path.home() / ".local" / "bin" / "blood").is_file() else "blood")
ULTRAC = os.environ.get("ULTRAC") or shutil.which("ultrac") or (str(Path.home() / ".local" / "bin" / "ultrac") if (Path.home() / ".local" / "bin" / "ultrac").is_file() else "ultrac")
ULTRA_LIB_DIR = os.environ.get("ULTRA_LIB_PATH") or str(Path.home() / ".local" / "ultralang" / "ultralang-linux-x86_64-glibc" / "lib")
KUJO = os.environ.get("KUJO") or shutil.which("kujo") or (str(Path.home() / ".local" / "bin" / "kujo") if (Path.home() / ".local" / "bin" / "kujo").is_file() else "kujo")
K1 = os.environ.get("K1") or shutil.which("k1") or (str(Path.home() / ".local" / "bin" / "k1") if (Path.home() / ".local" / "bin" / "k1").is_file() else "k1")
CLEVER = (
    os.environ.get("CLEVER")
    or shutil.which("clever")
    or (str(Path.home() / ".clever" / "bin" / "clever") if (Path.home() / ".clever" / "bin" / "clever").is_file() else None)
    or (str(Path.home() / ".local" / "bin" / "clever") if (Path.home() / ".local" / "bin" / "clever").is_file() else "clever")
)
KOVA = (
    os.environ.get("KOVA")
    or shutil.which("kova")
    or (str(ROOT / "build" / "kova-tool" / "kova-linux-x86_64" / "kova") if (ROOT / "build" / "kova-tool" / "kova-linux-x86_64" / "kova").is_file() else None)
    or (str(Path.home() / ".local" / "bin" / "kova") if (Path.home() / ".local" / "bin" / "kova").is_file() else "kova")
)
PACE = (
    os.environ.get("PACE")
    or shutil.which("pace")
    or (str(Path.home() / ".local" / "bin" / "pace") if (Path.home() / ".local" / "bin" / "pace").is_file() else "pace")
)
DEW_COMPILER = ROOT / "build" / "dewdrop-dew"
DEWLINK = ROOT / "build" / "dewlink"
DEW_CLI = ROOT / "build" / "dew"
ALL_LANGS = ["c", "rust", "zig", "goose", "faun", "blood", "ultra", "kujo", "k1", "clever", "kova", "pace", "dew", "dew_cc", "dew_rs", "dew_zig", "dew_k1"]
LANG_LABELS = {
    "c": "C",
    "rust": "Rust",
    "zig": "Zig",
    "goose": "Goose",
    "faun": "Faun",
    "blood": "Blood",
    "ultra": "UltraLang",
    "kujo": "Kujo",
    "k1": "k1",
    "clever": "CleverLang",
    "kova": "Kova",
    "pace": "Pace",
    "dew": "Dewdrop",
    "dew_cc": "Dewdrop C",
    "dew_rs": "Dewdrop Rust",
    "dew_zig": "Dewdrop Zig",
    "dew_k1": "Dewdrop K1",
}
FAUN_SUPPORTED_TARGETS = {"x86_64", "macos-aarch64"}
BLOOD_SUPPORTED_TARGETS = {"x86_64", "macos-aarch64", "aarch64"}
ULTRA_SUPPORTED_TARGETS = {"x86_64", "macos-aarch64", "aarch64", "riscv64"}
KUJO_SUPPORTED_TARGETS = {"x86_64"}
K1_SUPPORTED_TARGETS = {"x86_64"}
CLEVER_SUPPORTED_TARGETS = {"x86_64"}
KOVA_SUPPORTED_TARGETS = {"x86_64", "macos-aarch64", "aarch64"}
PACE_SUPPORTED_TARGETS = {"x86_64"}
DEW_RS_SUPPORTED_TARGETS = {"x86_64"}
DEW_ZIG_SUPPORTED_TARGETS = {"x86_64"}
DEW_K1_SUPPORTED_TARGETS = {"x86_64"}
REPORT_MD_BY_TARGET = {
    "x86_64": "RESULTS.md",
    "aarch64": "RESULTS_AARCH64.md",
    "macos-aarch64": "RESULTS_MACOS_AARCH64.md",
    "riscv64": "RESULTS_RISCV64.md",
}

BASE_DEW_STDLIB = [
    "stdlib/time.dew",
    "stdlib/types.dew",
    "stdlib/bytes.dew",
    "stdlib/io.dew",
    "benchmarks/dew/bench_common.dew",
]

SUITES = [
    {
        "id": "01_float_sci",
        "paired": ["nbody", "mandelbrot", "matmul", "spectral_norm", "raytrace_spheres"],
        "title": "Floating-Point & Scientific Computing",
        "dew_stdlib": [],
    },
    {
        "id": "02_int_crypto",
        "paired": ["sieve", "sha256", "chacha20", "fft"],
        "title": "Integer, Cryptography, Bitwise & DSP",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
    {
        "id": "03_parsing_codecs",
        "paired": ["json_parse", "csv_parse", "base64", "lz_compress", "expr_eval"],
        "title": "Parsing, SIMD JSON, Text & Codecs",
        "dew_stdlib": [
            "stdlib/swar.dew",
            "stdlib/json.dew",
            "stdlib/base64.dew",
            "stdlib/numbers.dew",
        ],
    },
    {
        "id": "04_sorting_search",
        "paired": ["sort_u64", "sort_u32", "binary_search", "string_search"],
        "title": "Sorting & Substring Search",
        "dew_stdlib": [
            "stdlib/sort.dew",
            "stdlib/fast_sort.dew",
            "stdlib/swar.dew",
        ],
    },
    {
        "id": "05_graphs",
        "paired": ["dijkstra", "kruskal_mst", "graph_scc_bfs"],
        "title": "Graph Algorithms",
        "dew_stdlib": [
            "stdlib/heap.dew",
            "stdlib/disjoint_set.dew",
            "stdlib/deque.dew",
            "stdlib/bitset.dew",
            "stdlib/sort.dew",
            "stdlib/fast_sort.dew",
            "stdlib/swar.dew",
            "stdlib/buffers.dew",
        ],
    },
    {
        "id": "06_stdlib_collections",
        "standalone": ["btree_ordered", "lru_cache", "fenwick_tree"],
        "paired": ["hashmap_u64", "hashmap_str", "bitset_ops"],
        "title": "Standard Library & Data Structures",
        "dew_stdlib": [
            "stdlib/hash.dew",
            "stdlib/btree.dew",
            "stdlib/bitset.dew",
            "stdlib/lru.dew",
            "stdlib/fenwick.dew",
            "stdlib/swar.dew",
        ],
    },
    {
        "id": "07_numerical_linalg",
        "paired": ["lu_solve", "conv2d_blur", "prefix_hist", "monte_carlo_pi"],
        "title": "Linear Algebra, Image Filtering & Numerical Simulation",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
    {
        "id": "08_codecs_hashing",
        "paired": ["crc32", "xxhash64", "varint_codec", "utf8_count"],
        "title": "Checksums, Streaming Hashing, Varints & UTF-8",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
    {
        "id": "09_dp_search",
        "paired": ["knapsack_dp", "edit_distance", "nqueens_bt", "astar_grid"],
        "title": "Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/heap.dew"],
    },
    {
        "id": "10_text_encoding",
        "paired": ["huffman_codec", "hex_codec", "glob_match", "ip_cidr_match"],
        "title": "Compression, Hex Codecs, Wildcards & IP Routing",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
    {
        "id": "11_geometry_spatial",
        "paired": ["convex_hull", "aabb_broadphase", "kdtree_nn", "triangle_raster"],
        "title": "Computational Geometry, Spatial Indexing & Rasterization",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew", "stdlib/sort.dew", "stdlib/fast_sort.dew"],
    },
    {
        "id": "12_math_sim",
        "paired": ["bigint_mul", "game_of_life", "sparse_spmv", "bloom_filter"],
        "title": "Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
    {
        "id": "13_automata_sat",
        "paired": ["aho_corasick", "suffix_array", "regex_nfa", "sat_dpll"],
        "title": "Automata, Suffix Arrays, Regex NFA & 3-SAT",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
    {
        "id": "14_image_halide",
        "paired": ["bilateral_grid", "camera_pipe", "nl_means", "jacobi_2d"],
        "title": "Halide Image Pipelines & 2D Stencils",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
    {
        "id": "15_crypto_combinatorics",
        "paired": ["blake3", "bedcov", "gorilla", "fannkuch_redux"],
        "title": "BLAKE3, Interval Trees, Gorilla Compression & Combinatorics",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
    {
        "id": "16_runtime_dispatch",
        "paired": ["richards", "havlak", "conjugate_gradient", "factor_rho"],
        "title": "Schedulers, Loop Nesting, Conjugate Gradient & Factorization",
        "dew_stdlib": ["stdlib/swar.dew", "stdlib/buffers.dew"],
    },
]

def run_cmd(
    cmd: list[str],
    cwd: Path = ROOT,
    stdout_path: Path | None = None,
    timeout_s: int | None = None,
) -> tuple[int, str, str, float]:
    t0 = time.perf_counter()
    effective_timeout = timeout_s if (timeout_s is not None and timeout_s > 0) else None
    try:
        if stdout_path is not None:
            with stdout_path.open("wb") as out_f:
                proc = subprocess.run(cmd, cwd=cwd, stdout=out_f, stderr=subprocess.PIPE, timeout=effective_timeout)
            dt = (time.perf_counter() - t0) * 1000.0
            return proc.returncode, "", proc.stderr.decode("utf-8", errors="replace"), dt
        proc = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=effective_timeout)
        dt = (time.perf_counter() - t0) * 1000.0
        return (
            proc.returncode,
            proc.stdout.decode("utf-8", errors="replace"),
            proc.stderr.decode("utf-8", errors="replace"),
            dt,
        )
    except subprocess.TimeoutExpired as exc:
        dt = (time.perf_counter() - t0) * 1000.0
        out_txt = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err_txt = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        note = f"Timed out after {effective_timeout}s"
        return 124, out_txt, (f"{err_txt}\n{note}" if err_txt else note), dt


def _write_exec_script_if_changed(path: Path, content: str) -> None:
    if path.is_file():
        try:
            if path.read_text(encoding="utf-8") == content:
                return
        except OSError:
            pass
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}.{threading.get_ident()}")
    tmp.write_text(content, encoding="utf-8")
    tmp.chmod(0o755)
    os.replace(tmp, path)


def _cross_cc_wrapper_dir(build_root: Path, zig_target: str, extra_flags: str = "") -> Path:
    bin_dir = build_root / f".{zig_target}-bin"
    zig_bin = shlex.quote(ZIG)
    extra = f" {extra_flags}" if extra_flags else ""
    with _WRAPPER_LOCK:
        bin_dir.mkdir(parents=True, exist_ok=True)
        _write_exec_script_if_changed(bin_dir / "cc", f'#!/bin/sh\nexec {zig_bin} cc -target {zig_target}{extra} "$@"\n')
        _write_exec_script_if_changed(bin_dir / "c++", f'#!/bin/sh\nexec {zig_bin} c++ -target {zig_target}{extra} "$@"\n')
    return bin_dir


def build_c(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    src = BENCH_DIR / "c" / f"{suite_id}.c"
    out = (BUILD_DIR / target / "c" / suite_id) if target != "x86_64" else (BUILD_DIR / "c" / suite_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    if target in ("riscv64", "aarch64"):
        zig_target = f"{target}-linux-musl"
        cmd = [ZIG, "cc", "-target", zig_target, "-O3", "-fno-math-errno", "-I", str(BENCH_DIR / "c"), str(src), "-o", str(out), "-lm"]
    elif target == "macos-aarch64":
        cmd = [ZIG, "cc", "-target", "aarch64-macos", "-mcpu=apple_m1", "-O3", "-fno-math-errno", "-I", str(BENCH_DIR / "c"), str(src), "-o", str(out), "-lm"]
    else:
        cmd = [CLANG, "-O3", "-march=x86-64-v3", "-fno-math-errno", "-I", str(BENCH_DIR / "c"), str(src), "-o", str(out), "-lm"]
    rc, _, err, ms = run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(f"C build failed for {suite_id} ({target}):\n{err}")
    return out, ms, out.stat().st_size


def build_rust(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    src = BENCH_DIR / "rust" / f"{suite_id}.rs"
    out = (BUILD_DIR / target / "rust" / suite_id) if target != "x86_64" else (BUILD_DIR / "rust" / suite_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    if target == "macos-aarch64":
        cmd = [
            RUSTC,
            "--edition=2021",
            "-C", "opt-level=3",
            "-C", "target-cpu=native",
            "-C", "lto=fat",
            "-C", "codegen-units=1",
            str(src),
            "-o", str(out),
        ]
    elif target in ("riscv64", "aarch64"):
        rust_target = "riscv64gc-unknown-linux-musl" if target == "riscv64" else "aarch64-unknown-linux-musl"
        feat = "+crt-static,+neon" if target == "aarch64" else "+crt-static"
        cmd = [
            RUSTC,
            "--edition=2021",
            "-C", "opt-level=3",
            "-C", "lto=fat",
            "-C", "codegen-units=1",
            "--target", rust_target,
            "-C", f"target-feature={feat}",
            "-C", "link-self-contained=yes",
            "-C", "linker-flavor=ld.lld",
            "-C", "linker=rust-lld",
            str(src),
            "-o", str(out),
        ]
    else:
        cmd = [
            RUSTC,
            "--edition=2021",
            "-C", "opt-level=3",
            "-C", "target-cpu=x86-64-v3",
            "-C", "lto=fat",
            "-C", "codegen-units=1",
            str(src),
            "-o", str(out),
        ]
    rc, _, err, ms = run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(f"Rust build failed for {suite_id} ({target}):\n{err}")
    return out, ms, out.stat().st_size


def build_zig(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    src = BENCH_DIR / "zig" / f"{suite_id}.zig"
    out = (BUILD_DIR / target / "zig" / suite_id) if target != "x86_64" else (BUILD_DIR / "zig" / suite_id)
    cache_dir = (BUILD_DIR / target / "zig" / ".zig-cache" / suite_id) if target != "x86_64" else (BUILD_DIR / "zig" / ".zig-cache" / suite_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    if target == "macos-aarch64":
        cmd = [
            ZIG,
            "build-exe",
            "-OReleaseFast",
            "-target", "aarch64-macos",
            "-mcpu=apple_m1",
            "-lc",
            "--cache-dir", str(cache_dir),
            f"-femit-bin={out}",
            str(src),
        ]
    elif target in ("riscv64", "aarch64"):
        cmd = [
            ZIG,
            "build-exe",
            "-OReleaseFast",
            "-target", f"{target}-linux-musl",
            "--cache-dir", str(cache_dir),
            f"-femit-bin={out}",
            str(src),
        ]
    else:
        cmd = [
            ZIG,
            "build-exe",
            "-OReleaseFast",
            "-mcpu=x86_64_v3",
            "--cache-dir", str(cache_dir),
            f"-femit-bin={out}",
            str(src),
        ]
    rc, out_txt, err, ms = run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(f"Zig build failed for {suite_id} ({target}):\n{out_txt}\n{err}")
    return out, ms, out.stat().st_size


def build_goose(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    src = BENCH_DIR / "goose" / f"{suite_id}.goose"
    out = (BUILD_DIR / target / "goose" / suite_id) if target != "x86_64" else (BUILD_DIR / "goose" / suite_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [GOOSE, "build", str(src), "-O2", "-o", str(out)]
    env = os.environ.copy()
    if target in ("riscv64", "aarch64", "macos-aarch64"):
        zig_target = "aarch64-macos" if target == "macos-aarch64" else f"{target}-linux-musl"
        extra_flags = "-mcpu=apple_m1" if target == "macos-aarch64" else ""
        bin_dir = _cross_cc_wrapper_dir(BUILD_DIR / target, zig_target, extra_flags)
        env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
        env["GOOSE_HOME"] = str(BUILD_DIR / target / ".goose-home" / suite_id)
    else:
        bin_dir = BUILD_DIR / ".x86-64-v3-bin"
        cc_bin = shutil.which(CLANG) or CLANG
        cxx_guess = "clang++" if "clang" in Path(cc_bin).name else "g++"
        cxx_bin = shutil.which(cxx_guess) or shutil.which("c++") or cc_bin
        with _WRAPPER_LOCK:
            bin_dir.mkdir(parents=True, exist_ok=True)
            _write_exec_script_if_changed(bin_dir / "cc", f'#!/bin/sh\nexec {shlex.quote(cc_bin)} -march=x86-64-v3 "$@"\n')
            _write_exec_script_if_changed(bin_dir / "c++", f'#!/bin/sh\nexec {shlex.quote(cxx_bin)} -march=x86-64-v3 "$@"\n')
        env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
        env["GOOSE_HOME"] = str(BUILD_DIR / ".goose-home-v3" / suite_id)
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    ms = (time.perf_counter() - t0) * 1000.0
    rc = proc.returncode
    out_txt = proc.stdout.decode("utf-8", errors="replace")
    err = proc.stderr.decode("utf-8", errors="replace")
    if rc != 0:
        raise RuntimeError(f"Goose build failed for {suite_id} ({target}):\n{out_txt}\n{err}")
    return out, ms, out.stat().st_size


def build_faun(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in FAUN_SUPPORTED_TARGETS:
        raise RuntimeError(f"Faun does not support target {target!r} (supported: {sorted(FAUN_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "faun" / f"{suite_id}.fn"
    out = (BUILD_DIR / target / "faun" / suite_id) if target != "x86_64" else (BUILD_DIR / "faun" / suite_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    if target == "macos-aarch64":
        cmd = [FAUN, "build", "--target=aarch64-macos", str(src), "-o", str(out)]
    else:
        cmd = [FAUN, "build", "--target=x86_64-linux", "--level=x86-64-v3", str(src), "-o", str(out)]
    rc, out_txt, err, ms = run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(f"Faun build failed for {suite_id} ({target}):\n{out_txt}\n{err}")
    return out, ms, out.stat().st_size


def _blood_clean_env(target: str) -> dict[str, str]:
    env = os.environ.copy()
    # Strip unset mise shims (clang-24 / ld.lld) so Blood uses system clang + linker cleanly.
    clean_dirs = [str(Path.home() / ".local" / "bin"), "/usr/local/bin", "/usr/bin", "/bin"]
    env["PATH"] = ":".join(clean_dirs)
    env["BLOOD_CC"] = os.environ.get("BLOOD_CC", "/usr/bin/clang")
    if target == "x86_64":
        env["BLOOD_CPU"] = os.environ.get("BLOOD_CPU", "x86-64-v3")
    return env


def build_blood(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in BLOOD_SUPPORTED_TARGETS:
        raise RuntimeError(f"Blood does not support target {target!r} (supported: {sorted(BLOOD_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "blood" / f"{suite_id}.blood"
    common = BENCH_DIR / "blood" / "bench_common.blood"
    base = (BUILD_DIR / target / "blood") if target != "x86_64" else (BUILD_DIR / "blood")
    pkg_dir = base / f"{suite_id}_pkg"
    out = base / suite_id
    pkg_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "package.blood").write_text(
        'Package {\n    name: "bench"\n    src: "."\n    entry: "bench.main"\n    ffi: Ffi {}\n}\n',
        encoding="utf-8",
    )
    shutil.copy2(common, pkg_dir / "bench_common.blood")
    shutil.copy2(src, pkg_dir / f"{suite_id}.blood")
    db_dir = pkg_dir / ".blood_db"
    if db_dir.exists():
        shutil.rmtree(db_dir)
    env = _blood_clean_env(target)
    t0 = time.perf_counter()
    p_load = subprocess.run([BLOOD, "--db", str(db_dir), "load", "."], cwd=pkg_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p_load.returncode != 0:
        raise RuntimeError(
            f"Blood load failed for {suite_id} ({target}):\n"
            f"{p_load.stdout.decode('utf-8', errors='replace')}\n"
            f"{p_load.stderr.decode('utf-8', errors='replace')}"
        )
    cmd = [BLOOD, "--db", str(db_dir), "build", "--release", "--opt", "3", "bench.main", "-o", str(out)]
    if target == "aarch64":
        cmd.extend(["--target", "aarch64-unknown-linux-gnu"])
    p_build = subprocess.run(cmd, cwd=pkg_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ms = (time.perf_counter() - t0) * 1000.0
    if p_build.returncode != 0:
        raise RuntimeError(
            f"Blood build failed for {suite_id} ({target}):\n"
            f"{p_build.stdout.decode('utf-8', errors='replace')}\n"
            f"{p_build.stderr.decode('utf-8', errors='replace')}"
        )
    return out, ms, out.stat().st_size


def build_ultra(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in ULTRA_SUPPORTED_TARGETS:
        raise RuntimeError(f"UltraLang does not support target {target!r} (supported: {sorted(ULTRA_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "ultra" / f"{suite_id}.ultra"
    out = (BUILD_DIR / target / "ultra" / suite_id) if target != "x86_64" else (BUILD_DIR / "ultra" / suite_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    ultra_target = {
        "x86_64": "linux-x86_64",
        "macos-aarch64": "macos-arm64",
        "aarch64": "linux-arm64",
        "riscv64": "linux-riscv64",
    }[target]
    cmd = [ULTRAC, "build", "--native", "--target", ultra_target, "--lib-dir", ULTRA_LIB_DIR, str(src), "-o", str(out)]
    rc, out_txt, err, ms = run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(f"UltraLang build failed for {suite_id} ({target}):\n{out_txt}\n{err}")
    return out, ms, out.stat().st_size


def build_kujo(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in KUJO_SUPPORTED_TARGETS:
        raise RuntimeError(f"Kujo benchmark runner does not support cross-target {target!r} (supported: {sorted(KUJO_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "kujo" / f"{suite_id}.kujo"
    out = (BUILD_DIR / target / "kujo" / suite_id) if target != "x86_64" else (BUILD_DIR / "kujo" / suite_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["KUJO_MODULE_PATH"] = str(BENCH_DIR / "kujo")
    t0 = time.perf_counter()
    proc = subprocess.run([KUJO, "check", str(src)], cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ms = (time.perf_counter() - t0) * 1000.0
    if proc.returncode != 0:
        raise RuntimeError(
            f"Kujo check failed for {suite_id} ({target}):\n"
            f"{proc.stdout.decode('utf-8', errors='replace')}\n"
            f"{proc.stderr.decode('utf-8', errors='replace')}"
        )
    out.write_text(
        f'#!/bin/sh\nexport KUJO_MODULE_PATH="{BENCH_DIR / "kujo"}"\nexec "{KUJO}" run "{src}" "$@"\n',
        encoding="utf-8",
    )
    out.chmod(0o755)
    # Report kujo runtime binary size (shared VM binary) or 0 if not AOT; store 0 so median binary size doesn't misrepresent VM scripts
    return out, ms, 0


def build_k1(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in K1_SUPPORTED_TARGETS:
        raise RuntimeError(f"k1 benchmark runner does not support target {target!r} (supported: {sorted(K1_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "k1" / f"{suite_id}.k1"
    common = BENCH_DIR / "k1" / "bench_common.k1"
    base = (BUILD_DIR / target / "k1") if target != "x86_64" else (BUILD_DIR / "k1")
    pkg_dir = base / f"{suite_id}_pkg"
    out = base / suite_id
    pkg_dir.mkdir(parents=True, exist_ok=True)
    cpu = "x86-64-v3" if target == "x86_64" else "native"
    (pkg_dir / "build.k1").write_text(
        f'fn build(req: k1/build-request): k1/build-config {{\n  req.default | .{{ cpu = "{cpu}" }}\n}}\n',
        encoding="utf-8",
    )
    shutil.copy2(common, pkg_dir / "bench_common.k1")
    shutil.copy2(src, pkg_dir / f"{suite_id}.k1")
    cmd = [K1, "build", "--optimize", "--no-cache", str(pkg_dir)]
    rc, out_txt, err, ms = run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(f"k1 build failed for {suite_id} ({target}):\n{out_txt}\n{err}")
    built = pkg_dir / ".k1-out" / pkg_dir.name
    shutil.copy2(built, out)
    out.chmod(0o755)
    return out, ms, out.stat().st_size


def _clever_cc_wrapper(base: Path, target: str) -> Path:
    cc_bin = shlex.quote(CLANG)
    march = "-march=x86-64-v3 " if target == "x86_64" else ""
    wrapper = base / f".clever-cc-{target}.sh"
    script = (
        "#!/bin/sh\n"
        "is_compile=0\n"
        "for arg in \"$@\"; do\n"
        "  if [ \"$arg\" = \"-c\" ]; then is_compile=1; break; fi\n"
        "done\n"
        "if [ \"$is_compile\" = \"1\" ]; then\n"
        f"  exec {cc_bin} {march}-fno-math-errno \"$@\"\n"
        "else\n"
        f"  exec {cc_bin} {march}-fno-math-errno \"$@\" -lm\n"
        "fi\n"
    )
    with _WRAPPER_LOCK:
        base.mkdir(parents=True, exist_ok=True)
        _write_exec_script_if_changed(wrapper, script)
    return wrapper


def build_clever(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in CLEVER_SUPPORTED_TARGETS:
        raise RuntimeError(f"CleverLang benchmark runner does not support target {target!r} (supported: {sorted(CLEVER_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "clever" / f"{suite_id}.clvr"
    common = BENCH_DIR / "clever" / "bench_common.clvr"
    base = (BUILD_DIR / target / "clever") if target != "x86_64" else (BUILD_DIR / "clever")
    pkg_dir = base / f"{suite_id}_pkg"
    src_dir = pkg_dir / "src"
    out_dir = base / f"{suite_id}_out"
    out = base / suite_id
    src_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "clever.toml").write_text('[package]\nname = "bench"\n', encoding="utf-8")
    shutil.copy2(common, src_dir / "bench_common.clvr")
    shutil.copy2(src, src_dir / "main.clvr")
    cc_wrapper = _clever_cc_wrapper(base, target)
    env = os.environ.copy()
    env["CLEVER_CC"] = str(cc_wrapper)
    cmd = [CLEVER, "build", str(pkg_dir), "--release", "--no-cache", "--no-lock", "--via-c", "-o", str(out_dir)]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ms = (time.perf_counter() - t0) * 1000.0
    if proc.returncode != 0:
        raise RuntimeError(
            f"CleverLang build failed for {suite_id} ({target}):\n"
            f"{proc.stdout.decode('utf-8', errors='replace')}\n"
            f"{proc.stderr.decode('utf-8', errors='replace')}"
        )
    built = out_dir / "bench"
    shutil.copy2(built, out)
    out.chmod(0o755)
    return out, ms, out.stat().st_size


def _ensure_pace_bb_obj(base: Path) -> Path:
    bb_c = base / "pace_bench_bb.c"
    bb_o = base / "pace_bench_bb.o"
    src = (
        "#include <stdint.h>\n"
        'uint64_t bench_bb_u64(uint64_t x) { __asm__ volatile("" : "+r"(x) : : "memory"); return x; }\n'
        'double bench_bb_f64(double x) { __asm__ volatile("" : "+x"(x) : : "memory"); return x; }\n'
    )
    with _WRAPPER_LOCK:
        base.mkdir(parents=True, exist_ok=True)
        if not bb_o.is_file() or not bb_c.is_file() or bb_c.read_text(encoding="utf-8") != src:
            bb_c.write_text(src, encoding="utf-8")
            subprocess.run([CLANG, "-O3", "-march=x86-64-v3", "-c", str(bb_c), "-o", str(bb_o)], cwd=ROOT, check=True)
    return bb_o


def build_pace(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in PACE_SUPPORTED_TARGETS:
        raise RuntimeError(f"Pace benchmark runner does not support target {target!r} (supported: {sorted(PACE_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "pace" / f"{suite_id}.pace"
    common = BENCH_DIR / "pace" / "bench_common.pace"
    base = (BUILD_DIR / target / "pace") if target != "x86_64" else (BUILD_DIR / "pace")
    work_dir = base / f"{suite_id}_work"
    out = base / suite_id
    work_dir.mkdir(parents=True, exist_ok=True)
    bb_obj = _ensure_pace_bb_obj(base)
    combined = work_dir / f"{suite_id}.pace"
    combined.write_text(common.read_text(encoding="utf-8") + "\n" + src.read_text(encoding="utf-8"), encoding="utf-8")
    env = os.environ.copy()
    env["CC"] = CLANG
    env["CFLAGS"] = "-march=x86-64-v3 -fno-math-errno"
    env["LDFLAGS"] = str(bb_obj)
    cmd = [PACE, "build", "--release", f"{suite_id}.pace"]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=work_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ms = (time.perf_counter() - t0) * 1000.0
    built = work_dir / "build" / suite_id
    if proc.returncode != 0 or not built.is_file():
        raise RuntimeError(
            f"Pace build failed for {suite_id} ({target}):\n"
            f"{proc.stdout.decode('utf-8', errors='replace')}\n"
            f"{proc.stderr.decode('utf-8', errors='replace')}"
        )
    shutil.copy2(built, out)
    out.chmod(0o755)
    return out, ms, out.stat().st_size


def build_kova(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in KOVA_SUPPORTED_TARGETS:
        raise RuntimeError(f"Kova benchmark runner does not support target {target!r} (supported: {sorted(KOVA_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "kova" / f"{suite_id}.kova"
    common = BENCH_DIR / "kova" / "bench_common.kova"
    base = (BUILD_DIR / target / "kova") if target != "x86_64" else (BUILD_DIR / "kova")
    pkg_dir = base / f"{suite_id}_pkg"
    src_dir = pkg_dir / "src"
    out_dir = base / f"{suite_id}_out"
    out = base / suite_id
    src_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    (pkg_dir / "kova.toml").write_text('name = "bench"\nversion = "0.1.0"\n', encoding="utf-8")
    shutil.copy2(common, src_dir / "bench_common.kova")
    shutil.copy2(src, src_dir / "main.kova")
    kova_target = {
        "x86_64": "linux-x86_64",
        "aarch64": "linux-arm64",
        "macos-aarch64": "macos-arm64",
    }[target]
    cmd = [KOVA, "build", "--release", "--no-cache", f"--target={kova_target}", f"--out-dir={out_dir}", str(pkg_dir)]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ms = (time.perf_counter() - t0) * 1000.0
    if proc.returncode != 0:
        raise RuntimeError(
            f"Kova build failed for {suite_id} ({target}):\n"
            f"{proc.stdout.decode('utf-8', errors='replace')}\n"
            f"{proc.stderr.decode('utf-8', errors='replace')}"
        )
    built = out_dir / "bench"
    shutil.copy2(built, out)
    out.chmod(0o755)
    return out, ms, out.stat().st_size


def _ensure_pace_bb_obj(base: Path) -> Path:
    bb_c = base / "pace_bench_bb.c"
    bb_o = base / "pace_bench_bb.o"
    src = (
        "#include <stdint.h>\n"
        'uint64_t bench_bb_u64(uint64_t x) { __asm__ volatile("" : "+r"(x) : : "memory"); return x; }\n'
        'double bench_bb_f64(double x) { __asm__ volatile("" : "+x"(x) : : "memory"); return x; }\n'
    )
    with _WRAPPER_LOCK:
        base.mkdir(parents=True, exist_ok=True)
        if not bb_o.is_file() or not bb_c.is_file() or bb_c.read_text(encoding="utf-8") != src:
            bb_c.write_text(src, encoding="utf-8")
            subprocess.run([CLANG, "-O3", "-march=x86-64-v3", "-c", str(bb_c), "-o", str(bb_o)], cwd=ROOT, check=True)
    return bb_o


def build_pace(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    if target not in PACE_SUPPORTED_TARGETS:
        raise RuntimeError(f"Pace benchmark runner does not support target {target!r} (supported: {sorted(PACE_SUPPORTED_TARGETS)})")
    src = BENCH_DIR / "pace" / f"{suite_id}.pace"
    common = BENCH_DIR / "pace" / "bench_common.pace"
    base = (BUILD_DIR / target / "pace") if target != "x86_64" else (BUILD_DIR / "pace")
    work_dir = base / f"{suite_id}_work"
    out = base / suite_id
    work_dir.mkdir(parents=True, exist_ok=True)
    bb_obj = _ensure_pace_bb_obj(base)
    combined = work_dir / f"{suite_id}.pace"
    combined.write_text(common.read_text(encoding="utf-8") + "\n" + src.read_text(encoding="utf-8"), encoding="utf-8")
    env = os.environ.copy()
    env["CC"] = CLANG
    env["CFLAGS"] = "-march=x86-64-v3 -fno-math-errno"
    env["LDFLAGS"] = str(bb_obj)
    cmd = [PACE, "build", "--release", f"{suite_id}.pace"]
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=work_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ms = (time.perf_counter() - t0) * 1000.0
    built = work_dir / "build" / suite_id
    if proc.returncode != 0 or not built.is_file():
        raise RuntimeError(
            f"Pace build failed for {suite_id} ({target}):\n"
            f"{proc.stdout.decode('utf-8', errors='replace')}\n"
            f"{proc.stderr.decode('utf-8', errors='replace')}"
        )
    shutil.copy2(built, out)
    out.chmod(0o755)
    return out, ms, out.stat().st_size


def build_dew(suite_id: str, extra_stdlib: list[str], target: str = "x86_64") -> tuple[Path, float, int]:
    src = BENCH_DIR / "dew" / f"{suite_id}.dew"
    base = (BUILD_DIR / target / "dew") if target != "x86_64" else (BUILD_DIR / "dew")
    obj = base / f"{suite_id}.o"
    base.mkdir(parents=True, exist_ok=True)
    sources = [str(ROOT / s) for s in BASE_DEW_STDLIB] + [str(ROOT / s) for s in extra_stdlib] + [str(src)]
    if target == "macos-aarch64":
        bundle = base / f"{suite_id}.objects"
        if bundle.exists():
            shutil.rmtree(bundle)
        cmd_compile = [str(DEW_COMPILER), "--target=aarch64", "--os=macos", *sources]
        rc, _, err, ms_compile = run_cmd(cmd_compile, stdout_path=obj)
        if rc != 0:
            raise RuntimeError(f"Dew compile failed for {suite_id} ({target}):\n{err}")
        cmd_link = [
            str(DEWLINK), str(obj), "-o", str(bundle),
            "--target", "aarch64", "--os", "macos", "--emit-macos-objects",
            "--compiler", str(DEW_COMPILER),
        ]
        rc, _, err, ms_link = run_cmd(cmd_link)
        if rc != 0:
            raise RuntimeError(f"Dew macOS object-emit failed for {suite_id} ({target}):\n{err}")
        return bundle, ms_compile + ms_link, 0
    out = base / suite_id
    cmd_compile = [str(DEW_COMPILER), f"--target={target}", "--os=linux"]
    if target == "riscv64":
        cmd_compile.append("--no-simd")
    cmd_compile.extend(sources)
    rc, _, err, ms_compile = run_cmd(cmd_compile, stdout_path=obj)
    if rc != 0:
        raise RuntimeError(f"Dew compile failed for {suite_id} ({target}):\n{err}")
    cmd_link = [
        str(DEWLINK),
        str(obj),
        "-o",
        str(out),
        "--target",
        target,
        "--os",
        "linux",
        "--compiler",
        str(DEW_COMPILER),
    ]
    if target == "riscv64":
        cmd_link.append("--no-vectors")
    rc, _, err, ms_link = run_cmd(cmd_link)
    if rc != 0:
        raise RuntimeError(f"Dew link failed for {suite_id} ({target}):\n{err}")
    return out, ms_compile + ms_link, out.stat().st_size


def build_dew_cc(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    src = BENCH_DIR / "c" / f"{suite_id}.c"
    base = (BUILD_DIR / target / "dew_cc") if target != "x86_64" else (BUILD_DIR / "dew_cc")
    base.mkdir(parents=True, exist_ok=True)
    if target == "macos-aarch64":
        obj = base / f"{suite_id}.o"
        bundle = base / f"{suite_id}.objects"
        if bundle.exists():
            shutil.rmtree(bundle)
        cmd_c = [
            str(DEW_CLI), "cc", "-O3", "-c", "--target=aarch64", "--os=macos",
            "-I", str(BENCH_DIR / "c"), str(src), "-o", str(obj),
        ]
        rc, out_txt, err, ms_c = run_cmd(cmd_c)
        if rc != 0:
            raise RuntimeError(f"Dew C compile failed for {suite_id} ({target}):\n{out_txt}\n{err}")
        cmd_l = [
            str(DEWLINK), str(obj), "-o", str(bundle),
            "--target", "aarch64", "--os", "macos", "--emit-macos-objects",
            "--allow-extern", "C",
            "--compiler", str(DEW_COMPILER),
        ]
        rc, out_txt, err, ms_l = run_cmd(cmd_l)
        if rc != 0:
            raise RuntimeError(f"Dew C macOS object-emit failed for {suite_id} ({target}):\n{out_txt}\n{err}")
        return bundle, ms_c + ms_l, 0
    out = base / suite_id
    cmd = [
        str(DEW_CLI), "cc", "-O3", f"--target={target}", "--os=linux",
        "-I", str(BENCH_DIR / "c"),
        str(src), "-o", str(out),
    ]
    rc, out_txt, err, ms = run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(f"Dew C build failed for {suite_id} ({target}):\n{out_txt}\n{err}")
    return out, ms, out.stat().st_size


def _resolve_zig_lib_dir() -> str:
    env_dir = os.environ.get("ZIG_LIB_DIR")
    if env_dir and (Path(env_dir) / "std" / "std.zig").is_file():
        return env_dir
    zig_resolved = shutil.which(ZIG) or ZIG
    resolved_path = Path(zig_resolved).resolve()
    for cand in (resolved_path.parent / "lib", resolved_path.parent.parent / "lib"):
        if (cand / "std" / "std.zig").is_file():
            return str(cand)
    rc, out, _, _ = run_cmd([ZIG, "env"])
    if rc == 0:
        m = re.search(r'\.lib_dir\s*=\s*"([^"]+)"', out)
        if m and (Path(m.group(1)) / "std" / "std.zig").is_file():
            return m.group(1)
    raise RuntimeError(f"Could not locate Zig stdlib directory near {ZIG!r}; set ZIG_LIB_DIR")


def _build_dew_polyglot(
    lang_slug: str,
    label: str,
    srcs: list[Path],
    extra_args: list[str],
    suite_id: str,
    target: str = "x86_64",
) -> tuple[Path, float, int]:
    base = (BUILD_DIR / target / lang_slug) if target != "x86_64" else (BUILD_DIR / lang_slug)
    base.mkdir(parents=True, exist_ok=True)
    if target == "macos-aarch64":
        obj = base / f"{suite_id}.o"
        bundle = base / f"{suite_id}.objects"
        if bundle.exists():
            shutil.rmtree(bundle)
        cmd_c = [
            str(DEW_CLI), "build", "--opt=release", "--emit-obj",
            "--target=aarch64", "--os=macos",
            *extra_args,
            "-o", str(obj),
            *[str(s) for s in srcs],
        ]
        rc, out_txt, err, ms_c = run_cmd(cmd_c)
        if rc != 0:
            raise RuntimeError(f"{label} compile failed for {suite_id} ({target}):\n{out_txt}\n{err}")
        cmd_l = [
            str(DEWLINK), str(obj), "-o", str(bundle),
            "--target", "aarch64", "--os", "macos", "--emit-macos-objects",
            "--compiler", str(DEW_COMPILER),
        ]
        rc, out_txt, err, ms_l = run_cmd(cmd_l)
        if rc != 0:
            raise RuntimeError(f"{label} macOS object-emit failed for {suite_id} ({target}):\n{out_txt}\n{err}")
        return bundle, ms_c + ms_l, 0
    out = base / suite_id
    cmd = [
        str(DEW_CLI), "build", "--opt=release",
        f"--target={target}", "--os=linux",
        *extra_args,
        "-o", str(out),
        *[str(s) for s in srcs],
    ]
    rc, out_txt, err, ms = run_cmd(cmd)
    if rc != 0:
        raise RuntimeError(f"{label} build failed for {suite_id} ({target}):\n{out_txt}\n{err}")
    return out, ms, out.stat().st_size


def build_dew_rs(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    return _build_dew_polyglot(
        "dew_rs", "Dewdrop Rust", [BENCH_DIR / "rust" / f"{suite_id}.rs"], [], suite_id, target
    )


def build_dew_zig(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    zig_lib = _resolve_zig_lib_dir()
    return _build_dew_polyglot(
        "dew_zig",
        "Dewdrop Zig",
        [BENCH_DIR / "zig" / f"{suite_id}.zig"],
        ["--zig-lib-dir", zig_lib],
        suite_id,
        target,
    )


def build_dew_k1(suite_id: str, target: str = "x86_64") -> tuple[Path, float, int]:
    return _build_dew_polyglot(
        "dew_k1",
        "Dewdrop K1",
        [BENCH_DIR / "k1" / "bench_common.k1", BENCH_DIR / "k1" / f"{suite_id}.k1"],
        [],
        suite_id,
        target,
    )


def parse_results(stdout: str) -> list[dict]:
    rows = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("RESULT "):
            continue
        parts = line.split()
        if len(parts) != 8:
            raise ValueError(f"Malformed RESULT line: {line}")
        _, name, variant, chk, batch, med_ns, min_ns, p95_ns = parts
        rows.append(
            {
                "name": name,
                "variant": variant,
                "checksum": int(chk),
                "batch": int(batch),
                "median_ns": int(med_ns),
                "min_ns": int(min_ns),
                "p95_ns": int(p95_ns),
            }
        )
    return rows


def fmt_time(ns: float) -> str:
    if ns >= 1_000_000_000:
        return f"{ns / 1e9:.3f} s"
    if ns >= 1_000_000:
        return f"{ns / 1e6:.3f} ms"
    if ns >= 1_000:
        return f"{ns / 1e3:.2f} us"
    return f"{ns:.1f} ns"


def parse_time_ns(cell: str) -> int:
    s = cell.strip()
    if not s or s == "—" or s == "-":
        return 0
    m = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*(s|ms|us|ns)$", s)
    if not m:
        return 0
    val = float(m.group(1))
    unit = m.group(2)
    scale = {"s": 1e9, "ms": 1e6, "us": 1e3, "ns": 1.0}[unit]
    return max(1, int(round(val * scale)))


_LABEL_TO_LANG: dict[str, str] = {v: k for k, v in LANG_LABELS.items()}
_LABEL_TO_LANG_LOWER: dict[str, str] = {v.lower(): k for k, v in LANG_LABELS.items()}


def _label_to_lang(label: str) -> str | None:
    s = label.strip()
    if s in _LABEL_TO_LANG:
        return _LABEL_TO_LANG[s]
    low = s.lower()
    if low in _LABEL_TO_LANG_LOWER:
        return _LABEL_TO_LANG_LOWER[low]
    if low in LANG_LABELS:
        return low
    return None


def _split_md_row(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def parse_existing_markdown(md_path: Path) -> dict:
    """Parse an existing RESULTS*.md into the in-memory results structure for --merge-existing."""
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    meta: dict = {
        "cpu": "unknown",
        "timing_cpu": None,
        "languages": [],
        "suites": [],
    }
    builds: dict[str, dict[str, dict]] = defaultdict(dict)
    runs: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))

    header_langs: list[str] = []
    suite_by_id = {s["id"]: s for s in SUITES}
    seen_sids: set[str] = set()

    section = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("Languages:"):
            m_langs = re.search(r"Languages:\s*([^.]+)\.", stripped)
            if m_langs:
                for tok in m_langs.group(1).split(","):
                    lang = tok.strip()
                    if lang in ALL_LANGS and lang not in header_langs:
                        header_langs.append(lang)
            i += 1
            continue

        if stripped.startswith("## "):
            section = stripped[3:].strip()
            i += 1
            continue

        if section == "Environment & Compiler Configuration":
            m_cpu = re.match(r"^-\s+\*\*CPU\*\*:\s+`([^`]+)`", stripped)
            if m_cpu:
                meta["cpu"] = m_cpu.group(1)
            else:
                m_ver = re.match(r"^-\s+\*\*([^*]+)\*\*:\s+`([^`]+)`", stripped)
                if m_ver:
                    lang = _label_to_lang(m_ver.group(1))
                    if lang and lang not in ("dew", "dew_cc", "dew_rs", "dew_zig", "dew_k1"):
                        meta[f"{lang}_version"] = m_ver.group(2)
                else:
                    m_pin = re.match(r"^All benchmark processes ran on logical CPU (\d+)\.", stripped)
                    if m_pin:
                        meta["timing_cpu"] = int(m_pin.group(1))
            i += 1
            continue

        if section == "Build Speed & Static Binary Size" and stripped.startswith("|"):
            hdr = _split_md_row(stripped)
            col_langs: dict[int, str] = {}
            for idx, col in enumerate(hdr[1:], start=1):
                lbl = col[:-len(" Build / Size")].strip() if col.endswith(" Build / Size") else col.strip()
                lang = _label_to_lang(lbl)
                if lang:
                    col_langs[idx] = lang
            i += 2  # skip header + separator
            while i < len(lines) and lines[i].strip().startswith("|"):
                cols = _split_md_row(lines[i])
                if cols:
                    sid = cols[0].strip().strip("`")
                    if sid in suite_by_id:
                        seen_sids.add(sid)
                        for idx, lang in col_langs.items():
                            if idx >= len(cols):
                                continue
                            cell = cols[idx].strip()
                            m_b = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*ms\s*/\s*([0-9]+(?:\.[0-9]+)?)\s*KiB$", cell)
                            if m_b:
                                builds[lang][sid] = {
                                    "compile_ms": round(float(m_b.group(1)), 2),
                                    "binary_bytes": int(round(float(m_b.group(2)) * 1024.0)),
                                }
                i += 1
            continue

        m_suite = re.match(r"^.+?\(`([^`]+)`\)$", section)
        if m_suite and stripped.startswith("|"):
            sid = m_suite.group(1)
            if sid in suite_by_id:
                seen_sids.add(sid)
                hdr = _split_md_row(stripped)
                time_cols: dict[int, str] = {}
                ratio_cols: dict[int, str] = {}
                for idx, col in enumerate(hdr[2:], start=2):
                    if col.startswith("Dew / "):
                        lang = _label_to_lang(col[len("Dew / "):])
                        if lang:
                            ratio_cols[idx] = lang
                    else:
                        lang = _label_to_lang(col)
                        if lang:
                            time_cols[idx] = lang
                i += 2  # skip header + separator
                while i < len(lines) and lines[i].strip().startswith("|"):
                    cols = _split_md_row(lines[i])
                    if len(cols) >= 2:
                        name = cols[0].strip().strip("`")
                        variant = cols[1].strip().strip("`")
                        chk_bad = {
                            lang
                            for idx, lang in ratio_cols.items()
                            if idx < len(cols) and cols[idx].strip() == "chk!"
                        }
                        for idx, lang in time_cols.items():
                            if idx >= len(cols):
                                continue
                            med_ns = parse_time_ns(cols[idx])
                            if med_ns > 0:
                                runs[lang][sid].append(
                                    {
                                        "name": name,
                                        "variant": variant,
                                        "checksum": 1 if lang in chk_bad else 0,
                                        "batch": 1,
                                        "median_ns": med_ns,
                                        "min_ns": med_ns,
                                        "p95_ns": med_ns,
                                        "_chk_mismatch": lang in chk_bad,
                                    }
                                )
                    i += 1
                continue

        i += 1

    active_langs = [
        l for l in ALL_LANGS
        if l in header_langs or bool(runs.get(l)) or bool(builds.get(l))
    ]
    meta["languages"] = active_langs
    meta["suites"] = [s for s in SUITES if s["id"] in seen_sids]

    return {
        "meta": meta,
        "builds": {l: dict(builds.get(l, {})) for l in active_langs},
        "runs": {l: {sid: list(rows) for sid, rows in runs.get(l, {}).items()} for l in active_langs},
    }


def merge_existing_results(existing: dict, fresh: dict) -> dict:
    """Merge newly measured results into parsed existing RESULTS*.md data."""
    fresh_langs = set(fresh["meta"]["languages"])
    existing_langs = set(existing["meta"]["languages"])
    merged_langs = [l for l in ALL_LANGS if l in fresh_langs or l in existing_langs]

    fresh_sids = {s["id"] for s in fresh["meta"]["suites"]}
    existing_sids = {s["id"] for s in existing["meta"]["suites"]}
    merged_suites = [s for s in SUITES if s["id"] in fresh_sids or s["id"] in existing_sids]

    merged_meta = dict(existing["meta"])
    merged_meta["target"] = fresh["meta"]["target"]
    if fresh["meta"].get("cpu") and fresh["meta"]["cpu"] != "unknown":
        merged_meta["cpu"] = fresh["meta"]["cpu"]
    if fresh["meta"].get("timing_cpu") is not None:
        merged_meta["timing_cpu"] = fresh["meta"]["timing_cpu"]
    for lang in merged_langs:
        vkey = f"{lang}_version"
        if lang in fresh_langs:
            fval = fresh["meta"].get(vkey)
            if fval and fval != "unknown":
                merged_meta[vkey] = fval
            elif vkey not in merged_meta:
                merged_meta[vkey] = fval or "unknown"
        elif vkey not in merged_meta:
            merged_meta[vkey] = fresh["meta"].get(vkey, "unknown")
    merged_meta["languages"] = merged_langs
    merged_meta["suites"] = merged_suites

    merged_builds: dict[str, dict[str, dict]] = {l: {} for l in merged_langs}
    for lang in merged_langs:
        for sid, binfo in existing["builds"].get(lang, {}).items():
            merged_builds[lang][sid] = dict(binfo)
        if lang in fresh_langs:
            for sid in fresh_sids:
                if sid in fresh["builds"].get(lang, {}):
                    merged_builds[lang][sid] = dict(fresh["builds"][lang][sid])

    # Collect canonical verified checksums from the fresh run so preserved
    # (previously verified) entries match freshly measured entries.
    ref_checksums: dict[tuple[str, str, str], int] = {}
    pref_order = [l for l in ("c", "dew", "dew_cc", *ALL_LANGS) if l in fresh_langs]
    for lang in pref_order:
        for sid, rows in fresh["runs"].get(lang, {}).items():
            for row in rows:
                k = (sid, row["name"], row["variant"])
                if k not in ref_checksums:
                    ref_checksums[k] = row["checksum"]

    merged_runs: dict[str, dict[str, list[dict]]] = {l: {} for l in merged_langs}
    for lang in merged_langs:
        for sid, rows in existing["runs"].get(lang, {}).items():
            out_rows = []
            for row in rows:
                ref_chk = ref_checksums.get((sid, row["name"], row["variant"]), 0)
                chk = (ref_chk ^ 1) if row.get("_chk_mismatch") else ref_chk
                out_rows.append(
                    {
                        "name": row["name"],
                        "variant": row["variant"],
                        "checksum": chk,
                        "batch": row.get("batch", 1),
                        "median_ns": row["median_ns"],
                        "min_ns": row.get("min_ns", row["median_ns"]),
                        "p95_ns": row.get("p95_ns", row["median_ns"]),
                    }
                )
            merged_runs[lang][sid] = out_rows
        if lang in fresh_langs:
            for sid in fresh_sids:
                fresh_rows = fresh["runs"].get(lang, {}).get(sid)
                if fresh_rows:
                    merged_runs[lang][sid] = [dict(r) for r in fresh_rows]

    all_cases: set[tuple[str, str, str]] = set()
    for lang in merged_langs:
        for sid, rows in merged_runs[lang].items():
            for row in rows:
                all_cases.add((sid, row["name"], row["variant"]))
    merged_meta["total_cases"] = len(all_cases)

    return {
        "meta": merged_meta,
        "builds": merged_builds,
        "runs": merged_runs,
        "checksum_warnings": list(fresh.get("checksum_warnings", [])),
    }


def _build_meta_path(target: str) -> Path:
    target_slug = target.replace("-", "_")
    return BUILD_DIR / f"_build_meta_{target_slug}.json"


def _load_build_meta(target: str) -> dict[str, dict]:
    path = _build_meta_path(target)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        entries = data.get("entries", {})
        return entries if isinstance(entries, dict) else {}
    except Exception:
        return {}


def _save_build_meta(target: str, entries: dict[str, dict]) -> None:
    path = _build_meta_path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    merged = _load_build_meta(target)
    merged.update(entries)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps({"target": target, "entries": merged}, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def geomean(vals: list[float]) -> float:
    pos = [v for v in vals if v > 0]
    if not pos:
        return 0.0
    return math.exp(sum(math.log(v) for v in pos) / len(pos))


def verify_checksums(all_results: dict) -> list[str]:
    warnings = []
    for suite in all_results["meta"]["suites"]:
        sid = suite["id"]
        expected = {(name, variant) for name in suite["paired"]
                    for variant in ("idiomatic", "optimized")}
        expected.update((name, "stdlib") for name in suite.get("standalone", []))
        by_algo = defaultdict(dict)
        for lang in all_results["meta"]["languages"]:
            seen = set()
            for row in all_results["runs"][lang].get(sid, []):
                name, variant = row["name"], row["variant"]
                key = (name, variant)
                if key in seen:
                    warnings.append(f"{sid}/{lang}: duplicate {key}")
                seen.add(key)
                by_algo[name][(lang, variant)] = row["checksum"]
            if seen != expected:
                warnings.append(f"{sid}/{lang}: missing {sorted(expected - seen)}, "
                                f"unexpected {sorted(seen - expected)}")
        for name, checksums in by_algo.items():
            if len(set(checksums.values())) > 1:
                warnings.append(f"{sid}/{name}: checksum mismatch {checksums}")

    return warnings


def generate_markdown(data: dict) -> str:
    langs = data["meta"]["languages"]
    suites = data["meta"]["suites"]
    lines = [
        "# Dewdrop Benchmark Results",
        "",
        f"Languages: {', '.join(langs)}. Suites: {', '.join(s['id'] for s in suites)}.",
        "",
        "## Environment & Compiler Configuration",
        "",
        f"- **CPU**: `{data['meta']['cpu']}`",
    ]
    target = data["meta"].get("target", "x86_64")
    if target == "macos-aarch64":
        configs = {
            "c": f"**C**: `{data['meta']['c_version']}` (`zig cc -target aarch64-macos -O3 -fno-math-errno -lm`)",
            "rust": f"**Rust**: `{data['meta']['rust_version']}` (`--edition=2021 -C opt-level=3 -C lto=fat -C codegen-units=1`, native aarch64-apple-darwin)",
            "zig": f"**Zig**: `{data['meta'].get('zig_version', 'unknown')}` (`zig build-exe -target aarch64-macos -OReleaseFast -lc`)",
            "goose": f"**Goose**: `{data['meta']['goose_version']}` (`goose build -O2` via `zig cc -target aarch64-macos`, upstream release)",
            "faun": f"**Faun**: `{data['meta'].get('faun_version', 'unknown')}` (`faun build --target=aarch64-macos`)",
            "blood": f"**Blood**: `{data['meta'].get('blood_version', 'unknown')}` (`blood build --release --opt 3`, native aarch64-apple-darwin)",
            "ultra": f"**UltraLang**: `{data['meta'].get('ultra_version', 'unknown')}` (`ultrac build --native --target macos-arm64`, zero-libc Mach-O)",
            "kujo": f"**Kujo**: `{data['meta'].get('kujo_version', 'unknown')}` (unsupported on this target)",
            "k1": f"**k1**: `{data['meta'].get('k1_version', 'unknown')}` (unsupported on this target)",
            "clever": f"**CleverLang**: `{data['meta'].get('clever_version', 'unknown')}` (unsupported on this target)",
            "kova": f"**Kova**: `{data['meta'].get('kova_version', 'unknown')}` (`kova build --release --no-cache --target=macos-arm64`, custom native backend & linker)",
            "pace": f"**Pace**: `{data['meta'].get('pace_version', 'unknown')}` (unsupported on this target)",
            "dew": "**Dewdrop**: Self-hosted `build/dewdrop-dew --target=aarch64 --os=macos` (128-bit NEON, Mach-O arm64 `-nostdlib -lSystem`)",
            "dew_cc": "**Dewdrop C**: Self-hosted `build/dew cc -O3 --target=aarch64 --os=macos` (direct-to-SSA C99 + pure-Dew libc, Mach-O arm64 `-nostdlib -lSystem`)",
            "dew_rs": "**Dewdrop Rust**: Self-hosted `build/dew build --opt=release --target=aarch64 --os=macos` (direct-to-SSA Rust + `stdlib/rust_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)",
            "dew_zig": "**Dewdrop Zig**: Self-hosted `build/dew build --opt=release --zig-lib-dir <zig/lib> --target=aarch64 --os=macos` (direct-to-SSA Zig 0.17.1 + `stdlib/zig_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)",
            "dew_k1": "**Dewdrop K1**: Self-hosted `build/dew build --opt=release --target=aarch64 --os=macos` (direct-to-SSA K1 + `stdlib/k1_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)",
        }
    elif target == "aarch64":
        configs = {
            "c": f"**C**: `{data['meta']['c_version']}` (`zig cc -target aarch64-linux-musl -O3 -fno-math-errno -lm`)",
            "rust": f"**Rust**: `{data['meta']['rust_version']}` (`--target aarch64-unknown-linux-musl -C opt-level=3 -C lto=fat -C codegen-units=1 -C target-feature=+crt-static`)",
            "zig": f"**Zig**: `{data['meta'].get('zig_version', 'unknown')}` (`zig build-exe -target aarch64-linux-musl -OReleaseFast`)",
            "goose": f"**Goose**: `{data['meta']['goose_version']}` (`goose build -O2` via `zig cc -target aarch64-linux-musl`, upstream release)",
            "faun": f"**Faun**: `{data['meta'].get('faun_version', 'unknown')}` (unsupported on Linux aarch64)",
            "blood": f"**Blood**: `{data['meta'].get('blood_version', 'unknown')}` (`blood build --release --opt 3 --target aarch64-unknown-linux-gnu`)",
            "ultra": f"**UltraLang**: `{data['meta'].get('ultra_version', 'unknown')}` (`ultrac build --native --target linux-arm64`, static zero-libc)",
            "kujo": f"**Kujo**: `{data['meta'].get('kujo_version', 'unknown')}` (unsupported on this target)",
            "k1": f"**k1**: `{data['meta'].get('k1_version', 'unknown')}` (unsupported on this target)",
            "clever": f"**CleverLang**: `{data['meta'].get('clever_version', 'unknown')}` (unsupported on this target)",
            "kova": f"**Kova**: `{data['meta'].get('kova_version', 'unknown')}` (`kova build --release --no-cache --target=linux-arm64`, custom native backend & linker)",
            "pace": f"**Pace**: `{data['meta'].get('pace_version', 'unknown')}` (unsupported on this target)",
            "dew": "**Dewdrop**: Self-hosted `build/dewdrop-dew --target=aarch64 --os=linux` (128-bit NEON, static zero-libc Linux binary)",
            "dew_cc": "**Dewdrop C**: Self-hosted `build/dew cc -O3 --target=aarch64 --os=linux` (direct-to-SSA C99 + pure-Dew libc, static zero-libc Linux binary)",
            "dew_rs": "**Dewdrop Rust**: Self-hosted `build/dew build --opt=release --target=aarch64 --os=linux` (direct-to-SSA Rust + `stdlib/rust_rt.dew`, static zero-libc Linux binary)",
            "dew_zig": "**Dewdrop Zig**: Self-hosted `build/dew build --opt=release --zig-lib-dir <zig/lib> --target=aarch64 --os=linux` (direct-to-SSA Zig 0.17.1 + `stdlib/zig_rt.dew`, static zero-libc Linux binary)",
            "dew_k1": "**Dewdrop K1**: Self-hosted `build/dew build --opt=release --target=aarch64 --os=linux` (direct-to-SSA K1 + `stdlib/k1_rt.dew`, static zero-libc Linux binary)",
        }
    elif target == "riscv64":
        configs = {
            "c": f"**C**: `{data['meta']['c_version']}` (`zig cc -target riscv64-linux-musl -O3 -fno-math-errno -lm`)",
            "rust": f"**Rust**: `{data['meta']['rust_version']}` (`--target riscv64gc-unknown-linux-musl -C opt-level=3 -C lto=fat -C codegen-units=1 -C target-feature=+crt-static`)",
            "zig": f"**Zig**: `{data['meta'].get('zig_version', 'unknown')}` (`zig build-exe -target riscv64-linux-musl -OReleaseFast`)",
            "goose": f"**Goose**: `{data['meta']['goose_version']}` (`goose build -O2` via `zig cc -target riscv64-linux-musl`, upstream release)",
            "faun": f"**Faun**: `{data['meta'].get('faun_version', 'unknown')}` (unsupported on riscv64)",
            "blood": f"**Blood**: `{data['meta'].get('blood_version', 'unknown')}` (unsupported on riscv64)",
            "ultra": f"**UltraLang**: `{data['meta'].get('ultra_version', 'unknown')}` (`ultrac build --native --target linux-riscv64`, static zero-libc RV64)",
            "kujo": f"**Kujo**: `{data['meta'].get('kujo_version', 'unknown')}` (unsupported on this target)",
            "k1": f"**k1**: `{data['meta'].get('k1_version', 'unknown')}` (unsupported on this target)",
            "clever": f"**CleverLang**: `{data['meta'].get('clever_version', 'unknown')}` (unsupported on this target)",
            "kova": f"**Kova**: `{data['meta'].get('kova_version', 'unknown')}` (unsupported on this target)",
            "pace": f"**Pace**: `{data['meta'].get('pace_version', 'unknown')}` (unsupported on this target)",
            "dew": "**Dewdrop**: Self-hosted `build/dewdrop-dew --target=riscv64 --os=linux` (RV64GC, static zero-libc Linux binary)",
            "dew_cc": "**Dewdrop C**: Self-hosted `build/dew cc -O3 --target=riscv64 --os=linux` (direct-to-SSA C99 + pure-Dew libc, static zero-libc Linux binary)",
            "dew_rs": "**Dewdrop Rust**: Self-hosted `build/dew build --opt=release --target=riscv64 --os=linux` (direct-to-SSA Rust + `stdlib/rust_rt.dew`, static zero-libc Linux binary)",
            "dew_zig": "**Dewdrop Zig**: Self-hosted `build/dew build --opt=release --zig-lib-dir <zig/lib> --target=riscv64 --os=linux` (direct-to-SSA Zig 0.17.1 + `stdlib/zig_rt.dew`, static zero-libc Linux binary)",
            "dew_k1": "**Dewdrop K1**: Self-hosted `build/dew build --opt=release --target=riscv64 --os=linux` (direct-to-SSA K1 + `stdlib/k1_rt.dew`, static zero-libc Linux binary)",
        }
    else:
        configs = {
            "c": f"**C**: `{data['meta']['c_version']}` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)",
            "rust": f"**Rust**: `{data['meta']['rust_version']}` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)",
            "zig": f"**Zig**: `{data['meta'].get('zig_version', 'unknown')}` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)",
            "goose": f"**Goose**: `{data['meta']['goose_version']}` (`goose build -O2`, upstream release)",
            "faun": f"**Faun**: `{data['meta'].get('faun_version', 'unknown')}` (`faun build --target=x86_64-linux --level=x86-64-v3`)",
            "blood": f"**Blood**: `{data['meta'].get('blood_version', 'unknown')}` (`blood build --release --opt 3`, `BLOOD_CPU=x86-64-v3`)",
            "ultra": f"**UltraLang**: `{data['meta'].get('ultra_version', 'unknown')}` (`ultrac build --native --target linux-x86_64`, zero-libc, soft-float `std/float64`)",
            "kujo": f"**Kujo**: `{data['meta'].get('kujo_version', 'unknown')}` (`kujo run`, bytecode VM)",
            "k1": f"**k1**: `{data['meta'].get('k1_version', 'unknown')}` (`k1 build --optimize`, `cpu = \"x86-64-v3\"`, LLVM)",
            "clever": f"**CleverLang**: `{data['meta'].get('clever_version', 'unknown')}` (`clever build --release --via-c`, `clang -O3 -march=x86-64-v3 -fno-math-errno`, ThinLTO)",
            "kova": f"**Kova**: `{data['meta'].get('kova_version', 'unknown')}` (`kova build --release --no-cache --target=linux-x86_64`, custom native backend & linker, no LLVM)",
            "pace": f"**Pace**: `{data['meta'].get('pace_version', 'unknown')}` (`pace build --release`, C11 backend via `clang -O3 -march=x86-64-v3 -fno-math-errno`, mimalloc)",
            "dew": "**Dewdrop**: Self-hosted `build/dewdrop-dew --target=x86_64` (x86-64-v3, static zero-libc Linux binary)",
            "dew_cc": "**Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux` (C99 + `<immintrin.h>` AVX2/FMA direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)",
            "dew_rs": "**Dewdrop Rust**: Self-hosted `build/dew build --opt=release --target=x86_64 --os=linux` (direct-to-SSA Rust + `stdlib/rust_rt.dew`, static zero-libc Linux binary)",
            "dew_zig": "**Dewdrop Zig**: Self-hosted `build/dew build --opt=release --zig-lib-dir <zig/lib> --target=x86_64 --os=linux` (direct-to-SSA Zig 0.17.1 + `stdlib/zig_rt.dew`, static zero-libc Linux binary)",
            "dew_k1": "**Dewdrop K1**: Self-hosted `build/dew build --opt=release --target=x86_64 --os=linux` (direct-to-SSA K1 + `stdlib/k1_rt.dew`, static zero-libc Linux binary)",
        }
    lines.extend("- " + configs[lang] for lang in langs)
    lines.append("")

    if data["meta"].get("timing_cpu") is not None:
        lines.append(f"All benchmark processes ran on logical CPU {data['meta']['timing_cpu']}. "
                     "The starting language rotated by one position per suite.")
        lines.append("")

    # Collect per-case lookup
    table: dict[tuple[str, str, str], dict[str, dict]] = {}
    order: list[tuple[str, str, str]] = []

    for suite in suites:
        sid = suite["id"]
        seen = []
        for lang in langs:
            for row in data["runs"].get(lang, {}).get(sid, []):
                key = (sid, row["name"], row["variant"])
                if key not in table:
                    table[key] = {}
                    seen.append(key)
                table[key][lang] = row
        order.extend(seen)

    if "dew" in langs and len(langs) > 1:
        lines.extend(["## Dew runtime against each competitor", "",
                      "Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. "
                      "A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.", "",
                      "| Competitor | Cases | Dew / competitor | Dew wins |",
                      "| --- | ---: | ---: | ---: |"])
        for lang, name in (("c", "Clang C"), ("rust", "Rust"), ("zig", "Zig"), ("goose", "Upstream Goose"), ("faun", "Faun"), ("blood", "Blood"), ("ultra", "UltraLang"), ("kujo", "Kujo"), ("k1", "k1"), ("clever", "CleverLang"), ("kova", "Kova"), ("pace", "Pace"), ("dew_cc", "Dewdrop C (`dew cc`)"), ("dew_rs", "Dewdrop Rust"), ("dew_zig", "Dewdrop Zig"), ("dew_k1", "Dewdrop K1")):
            if lang in langs and order:
                ratios = []
                for key in order:
                    row = table[key]
                    if "dew" not in row or lang not in row:
                        continue
                    d_med = row["dew"]["median_ns"]
                    l_med = row[lang]["median_ns"]
                    if d_med <= 0 or l_med <= 0:
                        continue
                    if row["dew"]["checksum"] != row[lang]["checksum"]:
                        continue
                    ratios.append(d_med / l_med)
                if not ratios:
                    lines.append(f"| {name} | 0 | unavailable | — |")
                else:
                    lines.append(f"| {name} | {len(ratios)} | {geomean(ratios):.4f}× | {sum(r < 1 for r in ratios)} |")
        lines.append("")

    # Summary geomeans relative to C
    lines.append("## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)")
    lines.append("")
    lines.append("| Scope | Cases | " + " | ".join(LANG_LABELS[l] for l in langs) + " |")
    lines.append("| --- | ---: | " + " | ".join("---:" for _ in langs) + " |")

    def add_geomean_row(label: str, keys: list[tuple[str, str, str]]):
        ratios = {l: [] for l in langs}
        c_valid = 0
        for k in keys:
            row = table[k]
            if "c" not in row or row["c"]["median_ns"] <= 0:
                continue
            c_valid += 1
            c_ns = row["c"]["median_ns"]
            c_chk = row["c"]["checksum"]
            for l in langs:
                if l in row and row[l]["median_ns"] > 0 and row[l]["checksum"] == c_chk:
                    ratios[l].append(row[l]["median_ns"] / c_ns)
        if c_valid == 0:
            return
        cols = [f"{geomean(ratios[l]):.2f}x" if l in ratios and ratios[l] else "—" for l in langs]
        lines.append(f"| {label} | {c_valid} | " + " | ".join(cols) + " |")

    add_geomean_row("**All benchmarks**", order)
    add_geomean_row("Idiomatic / Stdlib", [k for k in order if k[2] in ("idiomatic", "stdlib")])
    add_geomean_row("Best-Case Optimized", [k for k in order if k[2] == "optimized"])
    for suite in suites:
        add_geomean_row(suite["title"], [k for k in order if k[0] == suite["id"]])

    # Compile time & binary size summary
    lines.extend([
        "",
        "## Build Speed & Static Binary Size",
        "",
        "| Suite | " + " | ".join(f"{LANG_LABELS[l]} Build / Size" for l in langs) + " |",
        "| --- | " + " | ".join("---" for _ in langs) + " |",
    ])
    for suite in suites:
        sid = suite["id"]
        cells = []
        for l in langs:
            b = data["builds"].get(l, {}).get(sid)
            if b:
                cells.append(f"{b['compile_ms']:.0f} ms / {b['binary_bytes'] / 1024:.1f} KiB")
            else:
                cells.append("—")
        lines.append(f"| `{sid}` | {' | '.join(cells)} |")

    # Detailed tables per suite
    for suite in suites:
        sid = suite["id"]
        suite_keys = [k for k in order if k[0] == sid]
        if not suite_keys:
            continue
        col_langs = [l for l in langs]
        comp_langs = [l for l in langs if l != "dew"]
        hdr_cols = " | ".join(LANG_LABELS[l] for l in col_langs)
        ratio_cols = " | ".join(f"Dew / {LANG_LABELS[l]}" for l in comp_langs)
        align_cols = " | ".join("---:" for _ in range(len(col_langs) + len(comp_langs)))
        lines.extend([
            "",
            f"## {suite['title']} (`{sid}`)",
            "",
            f"| Benchmark | Variant | {hdr_cols} | {ratio_cols} |",
            f"| --- | --- | {align_cols} |",
        ])
        for _, name, variant in suite_keys:
            row = table[(sid, name, variant)]
            d_entry = row.get("dew")
            d_ns = d_entry.get("median_ns", 0) if d_entry else 0
            d_chk = d_entry.get("checksum") if d_entry else None
            time_cells = [fmt_time(row.get(l, {}).get("median_ns", 0)) if row.get(l, {}).get("median_ns", 0) else "—" for l in col_langs]
            ratio_cells = []
            for l in comp_langs:
                l_entry = row.get(l)
                l_ns = l_entry.get("median_ns", 0) if l_entry else 0
                if not (d_ns and l_ns):
                    ratio_cells.append("—")
                elif d_chk != l_entry.get("checksum"):
                    ratio_cells.append("chk!")
                else:
                    ratio_cells.append(f"{d_ns / l_ns:.2f}x")
            lines.append(f"| `{name}` | `{variant}` | {' | '.join(time_cells)} | {' | '.join(ratio_cells)} |")

    # Checksum status
    lines.extend(["", "## Checksum Verification", ""])
    if not data["checksum_warnings"]:
        lines.append(f"Checksum checks passed for the reported cases ({', '.join(langs)}).")
    else:
        for w in data["checksum_warnings"]:
            lines.append(f"- **WARNING**: {w}")

    return "\n".join(lines) + "\n"


def generate_html_report(data: dict) -> str:
    """Theme-adaptive inline HTML dashboard for T3 Code html_render (no external CDN)."""
    payload = json.dumps(data)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif); color: var(--foreground); }}
  .wrap {{ display: flex; flex-direction: column; gap: 14px; }}
  .meta-line {{ font-size: 12px; color: var(--muted-foreground); display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; }}
  .legend {{ display: flex; gap: 14px; flex-wrap: wrap; font-size: 12px; align-items: center; }}
  .dot {{ width: 10px; height: 10px; border-radius: 2px; display: inline-block; margin-right: 5px; vertical-align: middle; }}
  .kpis {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius, 8px); padding: 12px 14px; }}
  .kpi .lbl {{ font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; }}
  .kpi .val {{ font-size: 22px; font-weight: 700; margin-top: 2px; font-family: var(--font-mono, ui-monospace, monospace); }}
  .kpi .sub {{ font-size: 11px; color: var(--muted-foreground); margin-top: 2px; line-height: 1.35; }}
  .panel {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius, 8px); padding: 16px; }}
  .panel h3 {{ margin: 0 0 12px; font-size: 13px; font-weight: 600; display: flex; justify-content: space-between; align-items: center; }}
  .panel h3 span.hint {{ font-size: 11px; font-weight: 400; color: var(--muted-foreground); }}
  .bar-row {{ display: grid; grid-template-columns: 165px 1fr; gap: 10px; align-items: center; margin-bottom: 9px; }}
  .bar-row:last-child {{ margin-bottom: 0; }}
  .bar-label {{ font-size: 12px; font-weight: 500; line-height: 1.25; }}
  .bar-label .sub {{ font-size: 10px; color: var(--muted-foreground); font-family: var(--font-mono, monospace); }}
  .bars {{ display: flex; flex-direction: column; gap: 3px; }}
  .bar-line {{ display: flex; align-items: center; gap: 6px; height: 12px; }}
  .bar-track {{ flex: 1; height: 9px; background: var(--secondary); border-radius: 3px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 3px; min-width: 3px; }}
  .bar-val {{ font-size: 10.5px; color: var(--muted-foreground); font-family: var(--font-mono, monospace); min-width: 78px; text-align: right; }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .sp-row {{ display: grid; grid-template-columns: 122px 1fr 56px; gap: 8px; align-items: center; margin-bottom: 7px; font-size: 11.5px; }}
  .sp-row:last-child {{ margin-bottom: 0; }}
  .sp-name {{ font-family: var(--font-mono, monospace); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .sp-val {{ font-family: var(--font-mono, monospace); font-weight: 600; text-align: right; color: var(--chart-2, #3fb950); }}
  @media (max-width: 600px) {{ .kpis {{ grid-template-columns: repeat(2, 1fr); }} .two-col {{ grid-template-columns: 1fr; }} .bar-row {{ grid-template-columns: 120px 1fr; }} }}
</style>
</head>
<body>
<div class="wrap">
  <div class="meta-line">
    <div class="legend">
      Languages: {', '.join(data['meta']['languages'])} · Suites: {', '.join(s['id'] for s in data['meta']['suites'])}
    </div>
    <span id="metaText"></span>
  </div>
  <div class="kpis" id="kpis"></div>
  <div class="panel">
    <h3>Category Geometric Mean vs C (1.00x) <span class="hint">Log scale · lower is faster · {data["meta"]["total_cases"]} cases</span></h3>
    <div id="catChart"></div>
  </div>
  <div class="two-col">
    <div class="panel">
      <h3>Dewdrop: Idiomatic → Optimized <span class="hint">Top speedups</span></h3>
      <div id="dewSpeedups"></div>
    </div>
    <div class="panel">
      <h3>Dewdrop: Closest Ratios to C <span class="hint">Best cases vs clang -O3</span></h3>
      <div id="dewClosest"></div>
    </div>
  </div>
</div>
<script>
const DATA = {payload};
const COLORS = {{ c: 'var(--chart-1)', rust: 'var(--chart-3)', zig: 'var(--chart-5, #f0a830)', goose: 'var(--chart-4)', faun: 'var(--chart-7, #c678dd)', blood: '#e05263', ultra: '#2bbbad', kujo: '#f59e0b', k1: '#38bdf8', clever: '#8b5cf6', kova: '#10b981', pace: '#06b6d4', dew: 'var(--chart-2)', dew_cc: 'var(--chart-6, #e06c75)', dew_rs: '#e07a5f', dew_zig: '#f4a261', dew_k1: '#2a9d8f' }};
const LABELS = {{ c: 'C', rust: 'Rust', zig: 'Zig', goose: 'Goose', faun: 'Faun', blood: 'Blood', ultra: 'UltraLang', kujo: 'Kujo', k1: 'k1', clever: 'CleverLang', kova: 'Kova', pace: 'Pace', dew: 'Dew', dew_cc: 'Dew C', dew_rs: 'Dew Rust', dew_zig: 'Dew Zig', dew_k1: 'Dew K1' }};
const LANGS = DATA.meta.languages;

function geomean(arr) {{
  const p = arr.filter(x => x > 0);
  if (!p.length) return 0;
  return Math.exp(p.reduce((a,b) => a + Math.log(b), 0) / p.length);
}}
function fmtTime(ns) {{
  if (ns >= 1e9) return (ns/1e9).toFixed(2) + 's';
  if (ns >= 1e6) return (ns/1e6).toFixed(1) + 'ms';
  if (ns >= 1e3) return (ns/1e3).toFixed(0) + 'us';
  return ns.toFixed(0) + 'ns';
}}

const suites = DATA.meta.suites;
const table = {{}};
const order = [];
for (const s of suites) {{
  for (const l of LANGS) {{
    for (const r of ((DATA.runs[l] || {{}})[s.id] || [])) {{
      const k = s.id + '|' + r.name + '|' + r.variant;
      if (!table[k]) {{ table[k] = {{ suite: s.id, name: r.name, variant: r.variant, langs: {{}} }}; order.push(k); }}
      table[k].langs[l] = r;
    }}
  }}
}}

document.getElementById('metaText').textContent =
  `${{DATA.meta.total_cases}} cases · ${{DATA.checksum_warnings.length === 0 ? 'checksums verified' : DATA.checksum_warnings.length + ' warnings'}}`;

function ratiosFor(keys) {{
  const out = Object.fromEntries(LANGS.map(l => [l, []]));
  for (const k of keys) {{
    const row = table[k].langs;
    if (!row.c || !row.c.median_ns) continue;
    for (const l of LANGS) {{
      if (row[l] && row[l].median_ns > 0 && row[l].checksum === row.c.checksum) {{
        out[l].push(row[l].median_ns / row.c.median_ns);
      }}
    }}
  }}
  return Object.fromEntries(LANGS.map(l => [l, geomean(out[l])]));
}}

const overall = ratiosFor(order);
const idio = ratiosFor(order.filter(k => table[k].variant !== 'optimized'));
const opt = ratiosFor(order.filter(k => table[k].variant === 'optimized'));

const totalBuild = {{}}, avgSize = {{}};
for (const l of LANGS) {{
  let ms = 0, sz = 0;
  for (const s of suites) {{
    const b = (DATA.builds[l] || {{}})[s.id];
    if (b) {{ ms += b.compile_ms; sz += b.binary_bytes; }}
  }}
  totalBuild[l] = ms; avgSize[l] = sz / suites.length / 1024;
}}

const kpis = document.getElementById('kpis');
for (const l of LANGS) {{
  const d = document.createElement('div');
  d.className = 'kpi';
  d.innerHTML = `<div class="lbl" style="color:${{COLORS[l]}}">${{LABELS[l]}} Geomean</div>
    <div class="val">${{overall[l] ? overall[l].toFixed(2) + 'x' : '—'}}</div>
    <div class="sub">Idio ${{idio[l] ? idio[l].toFixed(2) + 'x' : '—'}} · Opt ${{opt[l] ? opt[l].toFixed(2) + 'x' : '—'}}<br>Build ${{(totalBuild[l]/1000).toFixed(2)}}s · ${{avgSize[l].toFixed(0)}} KiB</div>`;
  kpis.appendChild(d);
}}

const catChart = document.getElementById('catChart');
if (!LANGS.includes('c')) catChart.parentElement.hidden = true;
const catRows = [
  {{ title: 'All {data["meta"]["total_cases"]} Cases', sub: 'Overall geomean', keys: order }},
  ...DATA.meta.suites.map(s => ({{ title: s.title, sub: s.id, keys: order.filter(k => table[k].suite === s.id) }})),
];
const minL = Math.log10(0.45), maxL = Math.log10(95);
for (const cr of catRows) {{
  const g = ratiosFor(cr.keys);
  const row = document.createElement('div');
  row.className = 'bar-row';
  const bars = LANGS.map(l => {{
    const v = g[l];
    const pct = Math.max(2, Math.min(100, ((Math.log10(Math.max(v, 0.45)) - minL) / (maxL - minL)) * 100));
    return `<div class="bar-line"><div class="bar-track"><div class="bar-fill" style="width:${{pct.toFixed(1)}}%;background:${{COLORS[l]}}"></div></div><span class="bar-val">${{LABELS[l]}} ${{v.toFixed(2)}}x</span></div>`;
  }}).join('');
  row.innerHTML = `<div class="bar-label">${{cr.title}}<div class="sub">${{cr.sub}}</div></div><div class="bars">${{bars}}</div>`;
  catChart.appendChild(row);
}}

// Dewdrop idiomatic -> optimized speedups
const byName = {{}};
for (const k of order) {{
  const it = table[k];
  if (!byName[it.name]) byName[it.name] = {{}};
  byName[it.name][it.variant] = it.langs.dew ? it.langs.dew.median_ns : 0;
}}
const speedups = Object.entries(byName)
  .filter(([,v]) => v.idiomatic && v.optimized && v.idiomatic > v.optimized)
  .map(([name, v]) => ({{ name, ratio: v.idiomatic / v.optimized, from: v.idiomatic, to: v.optimized }}))
  .sort((a,b) => b.ratio - a.ratio)
  .slice(0, 10);
const maxSp = Math.log10(Math.max(...speedups.map(x => x.ratio), 2));
const spEl = document.getElementById('dewSpeedups');
for (const sp of speedups) {{
  const pct = Math.max(8, (Math.log10(sp.ratio) / maxSp) * 100);
  const row = document.createElement('div');
  row.className = 'sp-row';
  row.innerHTML = `<div class="sp-name" title="${{fmtTime(sp.from)}} → ${{fmtTime(sp.to)}}">${{sp.name}}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${{pct.toFixed(1)}}%;background:var(--chart-2)"></div></div>
    <div class="sp-val">${{sp.ratio.toFixed(1)}}x</div>`;
  spEl.appendChild(row);
}}

// Dewdrop closest ratios to C
const closest = order
  .filter(k => table[k].langs.c && table[k].langs.dew && table[k].langs.dew.checksum === table[k].langs.c.checksum)
  .map(k => ({{ label: table[k].name + (table[k].variant === 'optimized' ? ' (opt)' : table[k].variant === 'stdlib' ? ' (std)' : ' (id)'), ratio: table[k].langs.dew.median_ns / table[k].langs.c.median_ns }}))
  .sort((a,b) => a.ratio - b.ratio)
  .slice(0, 10);
const maxCl = Math.max(...closest.map(x => x.ratio), 15);
const clEl = document.getElementById('dewClosest');
for (const cl of closest) {{
  const pct = Math.max(6, (cl.ratio / maxCl) * 100);
  const row = document.createElement('div');
  row.className = 'sp-row';
  row.innerHTML = `<div class="sp-name">${{cl.label}}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${{pct.toFixed(1)}}%;background:var(--chart-1)"></div></div>
    <div class="sp-val" style="color:var(--chart-1)">${{cl.ratio.toFixed(2)}}x</div>`;
  clEl.appendChild(row);
}}
</script>
</body>
</html>
"""


def get_tool_version(cmd: list[str]) -> str:
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=5)
        return proc.stdout.strip().splitlines()[0] if proc.stdout.strip() else "unknown"
    except Exception:
        return "unknown"


def get_cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return "unknown"


def run_remote_suites(
    ssh_host: str,
    ssh_key: str | None,
    ssh_port: int | None,
    cpu: int | None,
    selected_suites: list[dict],
    selected_langs: list[str],
    binaries: dict[tuple[str, str], Path],
    allow_failures: bool = False,
    suite_timeout: int = 180,
) -> tuple[dict[str, dict[str, list[dict]]], str]:
    tar_cmd = ["tar", "-czf", "-"]
    run_entries = []
    for index, suite in enumerate(selected_suites):
        sid = suite["id"]
        offset = index % len(selected_langs) if cpu is not None else 0
        ordered = selected_langs[offset:] + selected_langs[:offset]
        for lang in ordered:
            exe = binaries[(lang, sid)]
            rel = f"{lang}/{sid}"
            tar_cmd.extend(["-C", str(exe.parent.parent), rel])
            run_entries.append((lang, sid, rel))

    run_lines = []
    for lang, sid, rel in run_entries:
        run_lines.append(f'echo "BEGIN {lang} {sid}"')
        inv = f'run_pinned ./{rel}' if cpu is not None else f'run_bounded ./{rel}'
        if allow_failures:
            run_lines.append(
                f'{inv} || {{ _rc=$?; if [ "$_rc" -eq 124 ]; then echo "RUN_TIMEOUT {lang} {sid} {suite_timeout}s"; fi; echo "RUN_ERR {lang} {sid} $_rc"; }}'
            )
        else:
            run_lines.append(
                f'{inv} || {{ _rc=$?; if [ "$_rc" -eq 124 ]; then echo "RUN_TIMEOUT {lang} {sid} {suite_timeout}s"; fi; exit "$_rc"; }}'
            )
        run_lines.append(f'echo "END {lang} {sid}"')

    cpu_idx = cpu if cpu is not None else 0
    pin_candidates = " ".join(str(c) for c in dict.fromkeys([cpu_idx, 7, 6, 5, 4]))
    set_flag = "set -u" if allow_failures else "set -e"
    remote_script = f"""{set_flag}
run_bounded() {{
    if [ "{suite_timeout}" -gt 0 ] && command -v timeout >/dev/null 2>&1; then
        if timeout -k 10 1 true 2>/dev/null; then
            timeout -k 10 "{suite_timeout}" "$@"
            return $?
        elif timeout 1 true 2>/dev/null; then
            timeout "{suite_timeout}" "$@"
            return $?
        fi
    fi
    "$@"
}}
run_pinned() {{
    for _c in {pin_candidates}; do
        if taskset -c "$_c" true 2>/dev/null; then
            run_bounded taskset -c "$_c" "$@"
            return $?
        fi
    done
    run_bounded "$@"
}}
WORK="${{TMPDIR:-/tmp}}/dewdrop-corpus"
GOV_SAVE="$WORK/_saved_govs"
: > "$GOV_SAVE"
for g in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do
    if [ -r "$g" ] && [ -w "$g" ]; then
        printf '%s\t%s\n' "$g" "$(cat "$g" 2>/dev/null)" >> "$GOV_SAVE"
    fi
done
cleanup() {{
    if [ -f "$GOV_SAVE" ]; then
        while IFS='	' read -r _g _v; do
            [ -n "$_g" ] && [ -n "$_v" ] && [ -w "$_g" ] && printf '%s\n' "$_v" > "$_g" 2>/dev/null || true
        done < "$GOV_SAVE"
    fi
    rm -rf "$WORK"
}}
trap cleanup EXIT
for g in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do [ -w "$g" ] && printf '%s\n' performance > "$g" 2>/dev/null || true; done
MODEL=$(lscpu 2>/dev/null | grep -E "Model name:" | tail -n 1 | cut -d: -f2- | xargs || grep -m1 -E "uarch|model name|Hardware|isa" /proc/cpuinfo 2>/dev/null | cut -d: -f2- | xargs || uname -m)
FREQ=$(cat /sys/devices/system/cpu/cpu{cpu_idx}/cpufreq/scaling_cur_freq 2>/dev/null || cat /sys/devices/system/cpu/cpu{cpu_idx}/cpufreq/cpuinfo_max_freq 2>/dev/null || echo n/a)
echo "REMOTE_CPU $MODEL (${{FREQ}} kHz)"
{chr(10).join(run_lines)}
"""
    stage_root = next(iter(binaries.values())).parent.parent
    run_sh = stage_root / "_remote_run.sh"
    run_sh.write_text(remote_script, encoding="utf-8")
    tar_cmd.extend(["-C", str(stage_root), "_remote_run.sh"])

    bootstrap_cmd = 'WORK="${TMPDIR:-/tmp}/dewdrop-corpus"; rm -rf "$WORK" && mkdir -p "$WORK" && cd "$WORK" && tar -xzf - && sh ./_remote_run.sh'
    ssh_cmd = ["ssh", "-o", "ServerAliveInterval=15", "-o", "BatchMode=yes"]
    if ssh_port is not None:
        ssh_cmd.extend(["-p", str(ssh_port)])
    if ssh_key:
        ssh_cmd.extend(["-i", ssh_key, "-o", "IdentitiesOnly=yes"])
    ssh_cmd.extend([ssh_host, bootstrap_cmd])

    p1 = subprocess.Popen(tar_cmd, stdout=subprocess.PIPE)
    p2 = subprocess.Popen(ssh_cmd, stdin=p1.stdout, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    assert p1.stdout is not None and p2.stdout is not None
    p1.stdout.close()

    runs: dict[str, dict[str, list[dict]]] = {l: {} for l in selected_langs}
    remote_cpu = ssh_host
    cur_lang = None
    cur_sid = None
    cur_buf: list[str] = []
    tail_lines: list[str] = []
    for raw_line in p2.stdout:
        line = raw_line.rstrip("\r\n")
        tail_lines.append(line)
        if len(tail_lines) > 40:
            tail_lines.pop(0)
        if line.startswith("REMOTE_CPU "):
            remote_cpu = line[len("REMOTE_CPU "):].strip()
            print(f"  [{ssh_host}] {remote_cpu}", flush=True)
        elif line.startswith("RUN_TIMEOUT "):
            _, tlang, tsid, tdur = line.split()
            print(f"  [{ssh_host}] [TIMEOUT] {tlang:6s} {tsid}: exceeded {tdur}", file=sys.stderr, flush=True)
        elif line.startswith("RUN_ERR "):
            _, elang, esid, erc = line.split()
            print(f"  [{ssh_host}] [RUN ERR] {elang:6s} {esid}: rc={erc}", file=sys.stderr, flush=True)
        elif line.startswith("BEGIN "):
            _, cur_lang, cur_sid = line.split()
            cur_buf = []
        elif line.startswith("END "):
            assert cur_lang is not None and cur_sid is not None
            rows = parse_results("\n".join(cur_buf))
            runs[cur_lang][cur_sid] = rows
            print(f"  [{ssh_host}] {cur_lang:6s} {cur_sid}: {len(rows)} cases", flush=True)
            cur_lang = None
            cur_sid = None
        elif cur_lang is not None:
            cur_buf.append(line)
    err = p2.stderr.read() if p2.stderr else ""
    p2.wait()
    p1.wait()
    if p2.returncode != 0:
        raise RuntimeError(f"Remote execution on {ssh_host} failed ({p2.returncode}):\n{err}\n" + "\n".join(tail_lines))
    return runs, remote_cpu


def run_remote_macos_suites(
    ssh_host: str,
    ssh_key: str | None,
    ssh_port: int | None,
    selected_suites: list[dict],
    selected_langs: list[str],
    binaries: dict[tuple[str, str], Path],
    host_compile_ms: dict[tuple[str, str], float],
    allow_failures: bool = False,
    suite_timeout: int = 180,
) -> tuple[dict[str, dict[str, list[dict]]], str, str, dict[str, dict[str, dict]]]:
    stage = BUILD_DIR / "macos-aarch64"
    tar_cmd = ["tar", "-czf", "-"]
    suite_ids = [s["id"] for s in selected_suites]

    if "rust" in selected_langs:
        rust_src_dir = stage / "rust_src"
        if rust_src_dir.exists():
            shutil.rmtree(rust_src_dir)
        shutil.copytree(BENCH_DIR / "rust", rust_src_dir)
        tar_cmd.extend(["-C", str(stage), "rust_src"])

    if "blood" in selected_langs:
        blood_src_dir = stage / "blood_src"
        if blood_src_dir.exists():
            shutil.rmtree(blood_src_dir)
        shutil.copytree(BENCH_DIR / "blood", blood_src_dir)
        tar_cmd.extend(["-C", str(stage), "blood_src"])

    for lang in selected_langs:
        if lang in ("rust", "blood"):
            continue
        for sid in suite_ids:
            art = binaries[(lang, sid)]
            rel = f"{lang}/{art.name}"
            tar_cmd.extend(["-C", str(art.parent.parent), rel])

    build_lines = [
        'CPU_BRAND=$(sysctl -n machdep.cpu.brand_string)',
        'OS_VER=$(sw_vers -productVersion)',
        'echo "REMOTE_CPU $CPU_BRAND (macOS $OS_VER arm64)"',
        'SDK=$(xcrun --sdk macosx --show-sdk-path)',
        'RUSTC_BIN=$(command -v rustc || echo "$HOME/.cargo/bin/rustc")',
        'if [ -x "$RUSTC_BIN" ]; then echo "REMOTE_RUST $("$RUSTC_BIN" --version | head -n 1)"; fi',
        'BLOOD_BIN=$(command -v blood || echo "$HOME/.local/bin/blood")',
        'if [ ! -x "$BLOOD_BIN" ] && [ -x "$HOME/.blood/bin/blood" ]; then BLOOD_BIN="$HOME/.blood/bin/blood"; fi',
        'if [ -x "$BLOOD_BIN" ]; then echo "REMOTE_BLOOD $("$BLOOD_BIN" --version | head -n 1)"; fi',
        'mkdir -p rust blood',
    ]
    for lang in ("c", "zig", "goose", "faun", "ultra", "kova"):
        if lang in selected_langs:
            build_lines.append(f'chmod +x {lang}/*')

    for sid in suite_ids:
        for obj_lang in ("dew", "dew_cc", "dew_rs", "dew_zig", "dew_k1"):
            if obj_lang in selected_langs:
                build_lines.append(
                    f'python3 -c \'import subprocess, time, os, sys; '
                    f't0=time.perf_counter(); '
                    f'objs=sorted(os.listdir("{obj_lang}/{sid}.objects")); '
                    f'cmd=["clang","--target=arm64-apple-macos12","-isysroot",sys.argv[1],"-nostdlib",*[f"{obj_lang}/{sid}.objects/{{o}}" for o in objs if o.endswith(".obj")],"-lSystem","-o","{obj_lang}/{sid}"]; '
                    f'subprocess.run(cmd, check=True); '
                    f'ms=(time.perf_counter()-t0)*1000.0; '
                    f'sz=os.path.getsize("{obj_lang}/{sid}"); '
                    f'print(f"BUILD {obj_lang} {sid} {{ms:.2f}} {{sz}}", flush=True)\' "$SDK"'
                )
        if "rust" in selected_langs:
            build_lines.append(
                f'python3 -c \'import subprocess, time, os, sys; '
                f't0=time.perf_counter(); '
                f'cmd=[sys.argv[1],"--edition=2021","-C","opt-level=3","-C","target-cpu=native","-C","lto=fat","-C","codegen-units=1","rust_src/{sid}.rs","-o","rust/{sid}"]; '
                f'subprocess.run(cmd, check=True); '
                f'ms=(time.perf_counter()-t0)*1000.0; '
                f'sz=os.path.getsize("rust/{sid}"); '
                f'print(f"BUILD rust {sid} {{ms:.2f}} {{sz}}", flush=True)\' "$RUSTC_BIN"'
            )
        if "blood" in selected_langs:
            build_lines.append(
                f'python3 -c \'import subprocess, time, os, sys, shutil; '
                f'pkg="blood/{sid}_pkg"; os.makedirs(pkg, exist_ok=True); '
                f'open(f"{{pkg}}/package.blood","w").write("Package {{\\n    name: \\"bench\\"\\n    src: \\".\\"\\n    entry: \\"bench.main\\"\\n    ffi: Ffi {{}}\\n}}\\n"); '
                f'shutil.copy2("blood_src/bench_common.blood", f"{{pkg}}/bench_common.blood"); '
                f'shutil.copy2("blood_src/{sid}.blood", f"{{pkg}}/{sid}.blood"); '
                f'benv=os.environ.copy(); benv["BLOOD_CPU"]="apple-m1"; '
                f't0=time.perf_counter(); '
                f'subprocess.run([sys.argv[1],"load","."], cwd=pkg, env=benv, check=True); '
                f'subprocess.run([sys.argv[1],"build","--release","--opt","3","bench.main","-o",os.path.abspath("blood/{sid}")], cwd=pkg, env=benv, check=True); '
                f'ms=(time.perf_counter()-t0)*1000.0; '
                f'sz=os.path.getsize("blood/{sid}"); '
                f'print(f"BUILD blood {sid} {{ms:.2f}} {{sz}}", flush=True)\' "$BLOOD_BIN"'
            )

    run_lines = []
    for index, sid in enumerate(suite_ids):
        offset = index % len(selected_langs)
        ordered = selected_langs[offset:] + selected_langs[:offset]
        for lang in ordered:
            run_lines.append(f'echo "BEGIN {lang} {sid}"')
            if allow_failures:
                run_lines.append(
                    f'run_bounded ./{lang}/{sid} || {{ _rc=$?; if [ "$_rc" -eq 124 ]; then echo "RUN_TIMEOUT {lang} {sid} {suite_timeout}s"; fi; echo "RUN_ERR {lang} {sid} $_rc"; }}'
                )
            else:
                run_lines.append(
                    f'run_bounded ./{lang}/{sid} || {{ _rc=$?; if [ "$_rc" -eq 124 ]; then echo "RUN_TIMEOUT {lang} {sid} {suite_timeout}s"; fi; exit "$_rc"; }}'
                )
            run_lines.append(f'echo "END {lang} {sid}"')

    set_flag = "set -u" if allow_failures else "set -euo pipefail"
    remote_script = f"""
{set_flag}
run_bounded() {{
    if [ "{suite_timeout}" -gt 0 ]; then
        if command -v timeout >/dev/null 2>&1; then
            timeout "{suite_timeout}" "$@"
            return $?
        elif command -v gtimeout >/dev/null 2>&1; then
            gtimeout "{suite_timeout}" "$@"
            return $?
        elif command -v python3 >/dev/null 2>&1; then
            python3 -c 'import subprocess, sys
t = int(sys.argv[1])
try:
    sys.exit(subprocess.run(sys.argv[2:], timeout=t).returncode)
except subprocess.TimeoutExpired:
    sys.exit(124)
' "{suite_timeout}" "$@"
            return $?
        fi
    fi
    "$@"
}}
WORK=$(mktemp -d /tmp/dewdrop-macos-bench.XXXXXX)
cleanup() {{ rm -rf "$WORK"; }}
trap cleanup EXIT
cd "$WORK"
tar -xzf -
{chr(10).join(build_lines)}
{chr(10).join(run_lines)}
"""
    ssh_cmd = ["ssh", "-o", "ServerAliveInterval=15", "-o", "BatchMode=yes"]
    if ssh_port is not None:
        ssh_cmd.extend(["-p", str(ssh_port)])
    if ssh_key:
        ssh_cmd.extend(["-i", ssh_key, "-o", "IdentitiesOnly=yes"])
    ssh_cmd.extend([ssh_host, remote_script])

    p1 = subprocess.Popen(tar_cmd, stdout=subprocess.PIPE)
    p2 = subprocess.Popen(ssh_cmd, stdin=p1.stdout, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1)
    assert p1.stdout is not None and p2.stdout is not None
    p1.stdout.close()

    runs: dict[str, dict[str, list[dict]]] = {l: {} for l in selected_langs}
    remote_builds: dict[str, dict[str, dict]] = {l: {} for l in selected_langs}
    remote_cpu = ssh_host
    remote_rust = "unknown"
    cur_lang = None
    cur_sid = None
    cur_buf: list[str] = []
    tail_lines: list[str] = []
    for raw_line in p2.stdout:
        line = raw_line.rstrip("\r\n")
        tail_lines.append(line)
        if len(tail_lines) > 40:
            tail_lines.pop(0)
        if line.startswith("REMOTE_CPU "):
            remote_cpu = line[len("REMOTE_CPU "):].strip()
            print(f"  [{ssh_host}] {remote_cpu}", flush=True)
        elif line.startswith("REMOTE_RUST "):
            remote_rust = line[len("REMOTE_RUST "):].strip()
            print(f"  [{ssh_host}] {remote_rust}", flush=True)
        elif line.startswith("BUILD "):
            _, blang, bsid, bms, bsz = line.split()
            tot_ms = float(bms) + host_compile_ms.get((blang, bsid), 0.0)
            sz_val = int(bsz)
            remote_builds[blang][bsid] = {"compile_ms": round(tot_ms, 2), "binary_bytes": sz_val}
            print(f"  [{ssh_host}] [BUILD] {blang:6s} {bsid}: {tot_ms:7.1f} ms | {sz_val / 1024:7.1f} KiB", flush=True)
        elif line.startswith("RUN_TIMEOUT "):
            _, tlang, tsid, tdur = line.split()
            print(f"  [{ssh_host}] [TIMEOUT] {tlang:6s} {tsid}: exceeded {tdur}", file=sys.stderr, flush=True)
        elif line.startswith("RUN_ERR "):
            _, elang, esid, erc = line.split()
            print(f"  [{ssh_host}] [RUN ERR] {elang:6s} {esid}: rc={erc}", file=sys.stderr, flush=True)
        elif line.startswith("BEGIN "):
            _, cur_lang, cur_sid = line.split()
            cur_buf = []
        elif line.startswith("END "):
            assert cur_lang is not None and cur_sid is not None
            rows = parse_results("\n".join(cur_buf))
            runs[cur_lang][cur_sid] = rows
            print(f"  [{ssh_host}] {cur_lang:6s} {cur_sid}: {len(rows)} cases", flush=True)
            cur_lang = None
            cur_sid = None
        elif cur_lang is not None:
            cur_buf.append(line)
    err = p2.stderr.read() if p2.stderr else ""
    p2.wait()
    p1.wait()
    if p2.returncode != 0:
        raise RuntimeError(f"Remote macOS execution on {ssh_host} failed ({p2.returncode}):\n{err}\n" + "\n".join(tail_lines))
    return runs, remote_cpu, remote_rust, remote_builds


def main():
    parser = argparse.ArgumentParser(description="Build, verify, and run Dewdrop vs C vs Rust vs Zig vs Goose vs Dewdrop C benchmarks.")
    parser.add_argument("--suite", action="append", choices=[s["id"] for s in SUITES], help="Filter suite IDs (e.g. 01_float_sci)")
    parser.add_argument("--lang", action="append", choices=ALL_LANGS, help="Filter languages")
    parser.add_argument("--target", choices=["x86_64", "aarch64", "macos-aarch64", "riscv64"], default="x86_64", help="Target architecture/platform (default: x86_64)")
    parser.add_argument("--remote", default=None, help="Run compiled binaries over SSH on this remote host (e.g. root@visionfive2)")
    parser.add_argument("--ssh-key", default=None, help="SSH identity file for --remote")
    parser.add_argument("--ssh-port", type=int, default=None, help="SSH port for --remote (e.g. 8022 for Termux)")
    parser.add_argument("--cpu-label", default=None, help="Optional human-readable CPU label override for reports")
    parser.add_argument("--build-only", action="store_true", help="Only compile suites without running")
    parser.add_argument("--skip-build", action="store_true", help="Reuse pre-built binaries and cached build metadata from a prior --build-only pass")
    parser.add_argument("--no-report", action="store_true", help="Skip writing RESULTS*.md and report*.html")
    parser.add_argument("--write-report", action="store_true", help="Write target RESULTS*.md and report*.html even for non-x86_64 targets")
    parser.add_argument("--merge-existing", action="store_true", help="Merge newly measured languages/suites into existing target RESULTS*.md instead of overwriting other columns")
    parser.add_argument("--suite-timeout", type=int, default=180, help="Per-binary safety timeout in seconds (0 to disable; default: 180)")
    parser.add_argument("--allow-checksum-warnings", action="store_true", help="Record warnings and write reports instead of exiting before report generation")
    parser.add_argument("--cpu", type=int, help="Pin timed runs to this Linux logical CPU and rotate language order per suite")
    args = parser.parse_args()
    run_prefix = []
    if args.cpu is not None and not args.remote:
        if not hasattr(os, "sched_getaffinity") or args.cpu not in os.sched_getaffinity(0):
            parser.error(f"CPU {args.cpu} is unavailable in the current process affinity")
        taskset = shutil.which("taskset")
        if taskset is None:
            parser.error("--cpu requires taskset")
        run_prefix = [taskset, "--cpu-list", str(args.cpu)]

    selected_suites = [s for s in SUITES if not args.suite or s["id"] in args.suite]
    if args.lang:
        selected_langs = list(dict.fromkeys(args.lang))
    else:
        optional_bins = {
            "faun": FAUN,
            "blood": BLOOD,
            "ultra": ULTRAC,
            "kujo": KUJO,
            "k1": K1,
            "clever": CLEVER,
            "kova": KOVA,
            "pace": PACE,
        }
        selected_langs = [
            l for l in ALL_LANGS
            if (l != "faun" or args.target in FAUN_SUPPORTED_TARGETS)
            and (l != "blood" or args.target in BLOOD_SUPPORTED_TARGETS)
            and (l != "ultra" or args.target in ULTRA_SUPPORTED_TARGETS)
            and (l != "kujo" or args.target in KUJO_SUPPORTED_TARGETS)
            and (l != "k1" or args.target in K1_SUPPORTED_TARGETS)
            and (l != "clever" or args.target in CLEVER_SUPPORTED_TARGETS)
            and (l != "kova" or args.target in KOVA_SUPPORTED_TARGETS)
            and (l != "pace" or args.target in PACE_SUPPORTED_TARGETS)
            and (l != "dew_rs" or args.target in DEW_RS_SUPPORTED_TARGETS)
            and (l != "dew_zig" or args.target in DEW_ZIG_SUPPORTED_TARGETS)
            and (l != "dew_k1" or args.target in DEW_K1_SUPPORTED_TARGETS)
            and (l not in optional_bins or shutil.which(optional_bins[l]) or Path(optional_bins[l]).is_file())
        ]

    goose_version = get_tool_version([GOOSE, "--version"])
    faun_version = get_tool_version([FAUN, "--version"]) if "faun" in selected_langs else "unknown"
    blood_version = get_tool_version([BLOOD, "--version"]) if "blood" in selected_langs else "unknown"
    ultra_version = "ultralang v0.83.0" if "ultra" in selected_langs else "unknown"
    kujo_version = get_tool_version([KUJO, "--version"]) if "kujo" in selected_langs else "unknown"
    k1_version = get_tool_version([K1, "--version"]) if "k1" in selected_langs else "unknown"
    clever_version = get_tool_version([CLEVER, "--version"]) if "clever" in selected_langs else "unknown"
    kova_version = get_tool_version([KOVA, "--version"]) if "kova" in selected_langs else "unknown"
    pace_version = get_tool_version([PACE, "--version"]) if "pace" in selected_langs else "unknown"
    if "goose" in selected_langs:
        with (ROOT / ".mise.toml").open("rb") as config:
            release = tomllib.load(config).get("tools", {}).get("github:aardappel/goose")
        if release and not goose_version.startswith(f"goose v{release} (runtime "):
            parser.error(f"expected upstream Goose v{release} from .mise.toml, got {goose_version!r} from {GOOSE}")

    BUILD_DIR.mkdir(parents=True, exist_ok=True)

    results = {
        "meta": {
            "target": args.target,
            "cpu": get_cpu_model(),
            "timing_cpu": args.cpu,
            "c_version": get_tool_version([ZIG, "cc", "--version"]) if args.target in ("riscv64", "aarch64", "macos-aarch64") else get_tool_version([CLANG, "--version"]),
            "rust_version": get_tool_version([RUSTC, "--version"]),
            "zig_version": get_tool_version([ZIG, "version"]),
            "goose_version": goose_version,
            "faun_version": faun_version,
            "blood_version": blood_version,
            "ultra_version": ultra_version,
            "kujo_version": kujo_version,
            "k1_version": k1_version,
            "clever_version": clever_version,
            "kova_version": kova_version,
            "pace_version": pace_version,
            "languages": selected_langs,
            "suites": selected_suites,
        },
        "builds": {l: {} for l in selected_langs},
        "runs": {l: {} for l in selected_langs},
        "checksum_warnings": [],
    }

    binaries: dict[tuple[str, str], Path] = {}
    host_compile_ms: dict[tuple[str, str], float] = {}
    is_remote_macos = args.target == "macos-aarch64" and bool(args.remote)

    def _build_one(suite: dict, lang: str) -> tuple[str, str, Path, float, int]:
        sid = suite["id"]
        if lang == "c":
            exe, ms, sz = build_c(sid, args.target)
        elif lang == "rust":
            exe, ms, sz = build_rust(sid, args.target)
        elif lang == "zig":
            exe, ms, sz = build_zig(sid, args.target)
        elif lang == "goose":
            exe, ms, sz = build_goose(sid, args.target)
        elif lang == "faun":
            exe, ms, sz = build_faun(sid, args.target)
        elif lang == "blood":
            exe, ms, sz = build_blood(sid, args.target)
        elif lang == "ultra":
            exe, ms, sz = build_ultra(sid, args.target)
        elif lang == "kujo":
            exe, ms, sz = build_kujo(sid, args.target)
        elif lang == "k1":
            exe, ms, sz = build_k1(sid, args.target)
        elif lang == "clever":
            exe, ms, sz = build_clever(sid, args.target)
        elif lang == "kova":
            exe, ms, sz = build_kova(sid, args.target)
        elif lang == "pace":
            exe, ms, sz = build_pace(sid, args.target)
        elif lang == "dew_cc":
            exe, ms, sz = build_dew_cc(sid, args.target)
        elif lang == "dew_rs":
            exe, ms, sz = build_dew_rs(sid, args.target)
        elif lang == "dew_zig":
            exe, ms, sz = build_dew_zig(sid, args.target)
        elif lang == "dew_k1":
            exe, ms, sz = build_dew_k1(sid, args.target)
        else:
            exe, ms, sz = build_dew(sid, suite["dew_stdlib"], args.target)
        return sid, lang, exe, ms, sz

    build_jobs: list[tuple[dict, str]] = []
    for suite in selected_suites:
        for lang in selected_langs:
            if is_remote_macos and lang in ("rust", "blood"):
                continue
            build_jobs.append((suite, lang))

    cached_meta = _load_build_meta(args.target) if args.skip_build else {}
    build_results: dict[tuple[str, str], tuple[Path, float, int]] = {}
    build_errors: dict[tuple[str, str], Exception] = {}
    jobs_to_build: list[tuple[dict, str]] = []
    for suite, lang in build_jobs:
        sid = suite["id"]
        if args.skip_build:
            entry = cached_meta.get(f"{lang}:{sid}")
            if entry:
                cached_exe = Path(entry["exe"])
                if cached_exe.exists():
                    build_results[(lang, sid)] = (cached_exe, float(entry["compile_ms"]), int(entry["binary_bytes"]))
                    continue
        jobs_to_build.append((suite, lang))

    if jobs_to_build:
        build_workers = min(8, os.cpu_count() or 2)
        with ThreadPoolExecutor(max_workers=build_workers) as pool:
            futs = [
                (suite["id"], lang, pool.submit(_build_one, suite, lang))
                for suite, lang in jobs_to_build
            ]
            for sid, lang, fut in futs:
                try:
                    _, _, exe, ms, sz = fut.result()
                    build_results[(lang, sid)] = (exe, ms, sz)
                except Exception as exc:
                    build_errors[(lang, sid)] = exc

    meta_to_save: dict[str, dict] = {}
    for suite in selected_suites:
        sid = suite["id"]
        reused_all = args.skip_build and all(
            (is_remote_macos and lang in ("rust", "blood")) or (lang, sid) not in {(l, s["id"]) for s, l in jobs_to_build}
            for lang in selected_langs
        )
        hdr_tag = "Reusing pre-built suite" if reused_all else "Building suite"
        print(f"\n=== {hdr_tag}: {sid} ({suite['title']}) [target={args.target}] ===", flush=True)
        for lang in selected_langs:
            if is_remote_macos and lang in ("rust", "blood"):
                print(f"  [DEFER] {lang:6s}: will compile natively on {args.remote}", flush=True)
                continue
            if (lang, sid) in build_errors:
                print(f"  [FAIL] {lang:6s}: {build_errors[(lang, sid)]}", file=sys.stderr, flush=True)
                sys.exit(1)
            exe, ms, sz = build_results[(lang, sid)]
            binaries[(lang, sid)] = exe
            host_compile_ms[(lang, sid)] = ms
            results["builds"][lang][sid] = {"compile_ms": round(ms, 2), "binary_bytes": sz}
            meta_to_save[f"{lang}:{sid}"] = {
                "exe": str(exe),
                "compile_ms": round(ms, 2),
                "binary_bytes": sz,
            }
            sz_str = f"{sz / 1024:7.1f} KiB" if sz > 0 else "  (objects)"
            tag = "CACHE" if (args.skip_build and (suite, lang) not in jobs_to_build) else "OK"
            print(f"  [{tag:5s}] {lang:6s}: {ms:7.1f} ms | {sz_str} -> {exe.relative_to(ROOT)}", flush=True)

    if meta_to_save:
        _save_build_meta(args.target, meta_to_save)

    if args.build_only:
        print("\nBuild-only succeeded.")
        return

    if is_remote_macos:
        print(f"\n=== Linking & running {len(selected_suites)} suites x {len(selected_langs)} langs on {args.remote} ===", flush=True)
        remote_runs, remote_cpu, remote_rust, remote_builds = run_remote_macos_suites(
            args.remote, args.ssh_key, args.ssh_port, selected_suites, selected_langs,
            binaries, host_compile_ms, allow_failures=args.allow_checksum_warnings,
            suite_timeout=args.suite_timeout,
        )
        results["runs"] = remote_runs
        results["meta"]["cpu"] = args.cpu_label or remote_cpu
        if remote_rust != "unknown":
            results["meta"]["rust_version"] = remote_rust
        for blang, bmap in remote_builds.items():
            for bsid, binfo in bmap.items():
                results["builds"][blang][bsid] = binfo
    elif args.remote:
        print(f"\n=== Running {len(selected_suites)} suites x {len(selected_langs)} langs on {args.remote} ===", flush=True)
        remote_runs, remote_cpu = run_remote_suites(
            args.remote, args.ssh_key, args.ssh_port, args.cpu, selected_suites, selected_langs,
            binaries, allow_failures=args.allow_checksum_warnings,
            suite_timeout=args.suite_timeout,
        )
        results["runs"] = remote_runs
        results["meta"]["cpu"] = args.cpu_label or remote_cpu
    else:
        if args.cpu_label:
            results["meta"]["cpu"] = args.cpu_label
        slow_set = {"faun", "ultra", "kujo"}
        aot_langs = [l for l in selected_langs if l not in slow_set]
        slow_langs = [l for l in selected_langs if l in slow_set]
        for phase_langs in (aot_langs, slow_langs):
            if not phase_langs:
                continue
            for index, suite in enumerate(selected_suites):
                sid = suite["id"]
                print(f"\n=== Running suite: {sid} ===", flush=True)
                offset = index % len(phase_langs) if args.cpu is not None else 0
                for lang in phase_langs[offset:] + phase_langs[:offset]:
                    exe = binaries[(lang, sid)]
                    rc, out, err, wall_ms = run_cmd([*run_prefix, str(exe)], timeout_s=args.suite_timeout)
                    if rc != 0:
                        print(f"  [RUN FAIL] {lang} {sid} (rc={rc}):\n{out}\n{err}", file=sys.stderr)
                        if not args.allow_checksum_warnings:
                            sys.exit(1)
                    rows = parse_results(out)
                    results["runs"][lang][sid] = rows
                    print(f"  {lang:6s} ({wall_ms/1000:.2f}s wall): {len(rows)} cases", flush=True)
                    for r in rows:
                        print(
                            f"    {r['name']:20s} [{r['variant']:9s}] chk={r['checksum']:<20d} "
                            f"med={fmt_time(r['median_ns']):>10s} (min={fmt_time(r['min_ns']):>10s}, batch={r['batch']})",
                            flush=True,
                        )

    warnings = verify_checksums(results)
    results["checksum_warnings"] = warnings
    total_cases = sum(len(v) for v in results["runs"].get(selected_langs[0], {}).values())
    results["meta"]["total_cases"] = total_cases

    print("\n=== Checksum Verification ===", flush=True)
    if not warnings:
        print(f"  [PASS] Checksum checks passed for {total_cases} cases ({', '.join(selected_langs)}).", flush=True)
    else:
        for w in warnings:
            print(f"  [WARN] {w}", file=sys.stderr, flush=True)

    filtered = bool(args.lang or args.suite)
    report_dir = BUILD_DIR
    if filtered:
        suite_ids = "+".join(s["id"].split("_", 1)[0] for s in selected_suites)
        report_dir = BUILD_DIR / "filtered" / args.target / "+".join(selected_langs) / suite_ids
        report_dir.mkdir(parents=True, exist_ok=True)
    target_slug = args.target.replace("-", "_")
    json_path = report_dir / (f"results_{target_slug}.json" if args.target != "x86_64" else "results.json")

    should_report = not args.no_report and (args.target == "x86_64" or args.write_report)
    md_name = REPORT_MD_BY_TARGET.get(args.target, f"RESULTS_{target_slug.upper()}.md")
    target_md_path = BENCH_DIR / md_name

    report_data = results
    if args.merge_existing and should_report and (not warnings or args.allow_checksum_warnings):
        if target_md_path.is_file():
            existing_data = parse_existing_markdown(target_md_path)
            report_data = merge_existing_results(existing_data, results)
            print(
                f"\n[merge-existing] Merged {len(selected_langs)} lang(s) x {len(selected_suites)} suite(s) "
                f"into {target_md_path.relative_to(ROOT)} -> {len(report_data['meta']['languages'])} langs total",
                flush=True,
            )
        else:
            print(f"\n[merge-existing] {target_md_path.relative_to(ROOT)} not found; writing fresh report.", flush=True)

    json_path.write_text(json.dumps(report_data, indent=2))
    print(f"\nSaved JSON results to {json_path.relative_to(ROOT)}", flush=True)

    if should_report and (not warnings or args.allow_checksum_warnings):
        md_path = target_md_path if (args.merge_existing or not filtered) else (report_dir / md_name)
        md_path.write_text(generate_markdown(report_data))
        html_name = "report.html" if args.target == "x86_64" else f"report_{target_slug}.html"
        html_path = (BUILD_DIR if args.merge_existing else report_dir) / html_name
        html_path.write_text(generate_html_report(report_data))
        print(f"Saved Markdown report to {md_path.relative_to(ROOT)}", flush=True)
        print(f"Saved HTML report to {html_path.relative_to(ROOT)}", flush=True)

    if warnings and not args.allow_checksum_warnings:
        sys.exit(1)


if __name__ == "__main__":
    main()
