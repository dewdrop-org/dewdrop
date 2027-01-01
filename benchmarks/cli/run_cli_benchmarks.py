#!/usr/bin/env python3
"""Reproducible CLI tools benchmark suite comparing Dewdrop (dw*), Blood (b*),
UltraLang (ultra*), Kujo (kujo-*), Kova (kjq), and system rivals (rg, fd, jq, diff, wc, sed,
sort, du, sha256sum, gawk) on the exact deterministic cli-suite-corpus-v3 corpus.

Every workload enforces an upfront SHA-256 stdout + exit-code parity gate against
the reference system tool before recording pinned, rotated timings and peak RSS.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
CLI_DIR = ROOT / "benchmarks" / "cli"
DEW_CLI_DIR = CLI_DIR / "dew"
BUILD_CLI_DIR = ROOT / "build" / "benchmarks" / "cli"
CORPUS_DIR = BUILD_CLI_DIR / "corpus"
DEW_BIN_DIR = BUILD_CLI_DIR / "dew"
BLOOD_BIN_DIR = BUILD_CLI_DIR / "blood"
ULTRA_BIN_DIR = BUILD_CLI_DIR / "ultra"
KUJO_BIN_DIR = BUILD_CLI_DIR / "kujo"
KOVA_BIN_DIR = BUILD_CLI_DIR / "kova"
EXT_CACHE_DIR = Path(os.environ.get("DEW_BENCH_EXT_DIR", str(Path.home() / ".cache" / "dewdrop-bench-ext")))
DEW_TOOL = ROOT / "build" / "dew"
MEASURE_BIN = ROOT / "build" / "measure_process"
CORPUS_VERSION = "cli-suite-corpus-v3"

ALL_TOOLS = [
    "grep",
    "fd",
    "jq",
    "diff",
    "wc",
    "sed",
    "sort",
    "du",
    "hash",
    "awk",
]


def _lcg_gen(s1: int, s2: int):
    while True:
        s1 = (s1 * 251 + 11) % 32749
        s2 = (s2 * 241 + 7) % 32719
        yield s1 * 32719 + s2


def generate_corpus(corpus_dir: Path, force: bool = False) -> None:
    marker = corpus_dir / ".complete"
    if not force and marker.is_file() and CORPUS_VERSION in marker.read_text(encoding="utf-8"):
        return
    corpus_dir.mkdir(parents=True, exist_ok=True)
    print(f"[corpus] Generating {CORPUS_VERSION} in {corpus_dir} ...", flush=True)
    t0 = time.perf_counter()

    # 1. log50m.txt (500,000 lines)
    words = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa", "lambda", "mu")
    g = _lcg_gen(7, 11)
    with (corpus_dir / "log50m.txt").open("wb") as fh:
        buf: list[str] = []
        for i in range(500_000):
            r = next(g)
            m = r % 20
            lvl = "ERROR" if m == 0 else ("WARN" if m == 1 else ("DEBUG" if m == 2 else "INFO"))
            suffix = " NEEDLE_A\n" if (i % 997 == 0) else "\n"
            buf.append(
                f"2026-12-10T12:{(i // 60) % 60:02d}:{i % 60:02d}Z "
                f"level={lvl} svc=svc-{r % 32:02d} host=node-{r % 128:03d} "
                f"req={i % 10_000_000:07d} ms={r % 900 + 1:03d} "
                f"trace={r:08x} msg={words[r % 12]}{suffix}"
            )
            if len(buf) >= 10_000:
                fh.write("".join(buf).encode("ascii"))
                buf.clear()
        if buf:
            fh.write("".join(buf).encode("ascii"))

    # 2. events.ndjson & array15m.json (100,000 events)
    levels = ("info", "warn", "error", "debug")
    g = _lcg_gen(23, 17)
    with (corpus_dir / "events.ndjson").open("wb") as f_nd, (corpus_dir / "array15m.json").open("wb") as f_arr:
        f_arr.write(b"[")
        nd_buf: list[str] = []
        arr_buf: list[str] = []
        for i in range(1, 100_001):
            r = next(g)
            st = 500 if (r % 10 == 0) else (404 if (r % 5 == 0) else 200)
            ok = "true" if st == 200 else "false"
            line = (
                f'{{"id":{i},"level":"{levels[r % 4]}","status":{st},"ms":{r % 900 + 1},'
                f'"user":"u{r % 99999:05d}","path":"/api/v1/items/{r % 5000}",'
                f'"shard":{r % 64},"ok":{ok},"message":"request {i} completed"}}'
            )
            nd_buf.append(line + "\n")
            arr_buf.append(("," if i > 1 else "") + line)
            if len(nd_buf) >= 5_000:
                f_nd.write("".join(nd_buf).encode("ascii"))
                f_arr.write("".join(arr_buf).encode("ascii"))
                nd_buf.clear()
                arr_buf.clear()
        if nd_buf:
            f_nd.write("".join(nd_buf).encode("ascii"))
            f_arr.write("".join(arr_buf).encode("ascii"))
        f_arr.write(b"]\n")

    # 3. rows500k.tsv & rows500k.csv
    regions = ("us-east", "us-west", "eu-west", "eu-central", "ap-south")
    g = _lcg_gen(41, 29)
    with (corpus_dir / "rows500k.tsv").open("wb") as f_tsv, (corpus_dir / "rows500k.csv").open("wb") as f_csv:
        f_csv.write(b"id,region,bytes,ms,status\n")
        tb: list[str] = []
        cb: list[str] = []
        for i in range(1, 500_001):
            r = next(g)
            reg = regions[r % 5]
            st = 500 if (r % 10 == 0) else 200
            b_val = r % 100_000
            m_val = r % 2000
            tb.append(f"{i}\t{reg}\t{b_val}\t{m_val}\t{st}\n")
            cb.append(f"{i},{reg},{b_val},{m_val},{st}\n")
            if len(tb) >= 10_000:
                f_tsv.write("".join(tb).encode("ascii"))
                f_csv.write("".join(cb).encode("ascii"))
                tb.clear()
                cb.clear()
        if tb:
            f_tsv.write("".join(tb).encode("ascii"))
            f_csv.write("".join(cb).encode("ascii"))

    # 4. tree/ (100 x 100 files)
    tree_dir = corpus_dir / "tree"
    if tree_dir.exists():
        shutil.rmtree(tree_dir)
    for d in range(100):
        ddir = tree_dir / f"d{d:02d}"
        ddir.mkdir(parents=True, exist_ok=True)
        for f in range(100):
            idx = d * 100 + f
            m = idx % 10
            ext = "log" if m <= 3 else ("txt" if m <= 6 else ("blood" if m <= 8 else "json"))
            body = f"alpha beta gamma\nNEEDLE_A file {idx}\n" if (idx % 37 == 0) else f"alpha beta gamma delta {idx}\n"
            (ddir / f"file_{f:03d}.{ext}").write_bytes(body.encode("ascii"))

    # 5. old50k.txt & new50k.txt
    with (corpus_dir / "old50k.txt").open("wb") as f_old, (corpus_dir / "new50k.txt").open("wb") as f_new:
        ob: list[str] = []
        nb: list[str] = []
        for i in range(1, 50_001):
            line = f"base line {i:06d} value={(i * 37) % 1000}"
            ob.append(line + "\n")
            if i % 97 == 0:
                nb.append(line + " CHANGED\n")
            elif i % 4999 != 0:
                nb.append(line + "\n")
            if i % 1000 == 0:
                nb.append(f"inserted line {i:06d}\n")
        f_old.write("".join(ob).encode("ascii"))
        f_new.write("".join(nb).encode("ascii"))

    # 6. nums500k.txt
    g = _lcg_gen(53, 31)
    with (corpus_dir / "nums500k.txt").open("wb") as fh:
        nb = [f"{(next(g) % 100_001) - 50_000}\n" for _ in range(500_000)]
        fh.write("".join(nb).encode("ascii"))

    marker.write_text(f"{CORPUS_VERSION}\n", encoding="utf-8")
    print(f"[corpus] Done in {time.perf_counter() - t0:.2f}s", flush=True)


def ensure_measure_process() -> Path | None:
    if MEASURE_BIN.is_file():
        return MEASURE_BIN
    src = ROOT / "scripts" / "measure_process.c"
    cc = shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    if not src.is_file() or not cc:
        return None
    MEASURE_BIN.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run([cc, "-O2", str(src), "-o", str(MEASURE_BIN)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return MEASURE_BIN if res.returncode == 0 else None


def build_dew_cli(tool: str) -> tuple[Path, float, int]:
    """Build benchmarks/cli/dew/dw<tool>.dew -> build/benchmarks/cli/dew/dw<tool>."""
    name = f"dw{tool}"
    src_file = DEW_CLI_DIR / f"{name}.dew"
    src_dir = DEW_CLI_DIR / name
    out = DEW_BIN_DIR / name
    DEW_BIN_DIR.mkdir(parents=True, exist_ok=True)
    if src_dir.is_dir():
        dew_files = sorted(str(p) for p in src_dir.glob("*.dew"))
    elif src_file.is_file():
        dew_files = [str(src_file)]
    else:
        raise FileNotFoundError(f"Missing Dewdrop CLI source: {src_file} or {src_dir}")
    cmd = [str(DEW_TOOL), "build", "--opt=release", "-o", str(out), *dew_files]
    t0 = time.perf_counter()
    res = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    ms = (time.perf_counter() - t0) * 1000.0
    if res.returncode != 0:
        raise RuntimeError(
            f"dew build failed for {name}:\n"
            f"{res.stdout.decode('utf-8', errors='replace')}\n"
            f"{res.stderr.decode('utf-8', errors='replace')}"
        )
    return out, ms, out.stat().st_size


def build_external_clis(force: bool = False) -> None:
    """Build native CLI binaries for Blood, UltraLang, and Kujo when their sources live in EXT_CACHE_DIR."""
    # 1. Blood native CLI apps (bgrep, bfd, bjq, bdiff, bwc, bsed, bsort, bdu, bhash, bawk)
    blood_src = EXT_CACHE_DIR / "blood-src"
    blood_bin = shutil.which("blood") or str(Path.home() / ".local" / "bin" / "blood")
    if blood_src.is_dir() and Path(blood_bin).is_file():
        BLOOD_BIN_DIR.mkdir(parents=True, exist_ok=True)
        b_env = os.environ.copy()
        b_env["PATH"] = ":".join([str(Path.home() / ".local" / "bin"), "/usr/local/bin", "/usr/bin", "/bin"])
        b_env["BLOOD_CC"] = os.environ.get("BLOOD_CC", "/usr/bin/clang")
        b_env["BLOOD_CPU"] = os.environ.get("BLOOD_CPU", "x86-64-v3")
        blood_apps = [
            ("bgrep", "bgrep", "bgrep.main"),
            ("bfd", "bfd", "bfd.main"),
            ("bjq", "bjq", "bjq.main"),
            ("bdiff", "bdiff", "bdiff.main"),
            ("bwc", "bwc", "bwc.main"),
            ("bsed", "bsed", "bsed.main"),
            ("bsort", "bsort", "bsort.main"),
            ("bdu", "bdu", "bdu.main"),
            ("bhash", "bhash", "bhash.main"),
            ("bawk2", "bawk", "bawk2.main"),
        ]
        loaded = False
        for app_dir, out_name, entry in blood_apps:
            out_path = BLOOD_BIN_DIR / out_name
            if not force and out_path.is_file():
                continue
            if not loaded:
                subprocess.run([blood_bin, "load", "."], cwd=blood_src, env=b_env, check=False)
                loaded = True
            res = subprocess.run(
                [blood_bin, "build", "--release", "--opt", "3", entry, "-o", str(out_path)],
                cwd=blood_src, env=b_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            if res.returncode == 0:
                print(f"[ext-build] {out_name}: {out_path.stat().st_size / 1024:.1f} KiB", flush=True)
            else:
                print(f"[ext-build] {out_name} failed: {res.stderr.decode('utf-8', errors='replace')[:200]}", file=sys.stderr, flush=True)

    # 2. UltraLang native CLI examples
    ultra_src = EXT_CACHE_DIR / "ultra-src" / "examples"
    ultrac_bin = shutil.which("ultrac") or str(Path.home() / ".local" / "bin" / "ultrac")
    ultra_lib = os.environ.get("ULTRA_LIB_PATH") or (str(Path.home() / ".local" / "ultralang" / "v0.89" / "lib") if (Path.home() / ".local" / "ultralang" / "v0.89" / "lib").is_dir() else str(Path.home() / ".local" / "ultralang" / "ultralang-linux-x86_64-glibc" / "lib"))
    if ultra_src.is_dir() and Path(ultrac_bin).is_file():
        ULTRA_BIN_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("ultragrep", "ultrafind", "ultrajq", "ultradiff", "ultrawc", "ultrased", "ultrasort", "ultrashasum", "ultraawk"):
            src_dir = ultra_src / name
            out_path = ULTRA_BIN_DIR / name
            if not src_dir.is_dir() or (not force and out_path.is_file()):
                continue
            res = subprocess.run(
                [ultrac_bin, "build", "--target", "linux-x86_64", "--lib-dir", ultra_lib, str(src_dir), "-o", str(out_path)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            )
            if res.returncode == 0:
                print(f"[ext-build] {name}: {out_path.stat().st_size / 1024:.1f} KiB", flush=True)
            else:
                print(f"[ext-build] {name} failed: {res.stderr.decode('utf-8', errors='replace')[:200]}", file=sys.stderr, flush=True)

    # 3. Kujo native CLI binaries (rg, fd, du, awk, jq)
    kujo_src = EXT_CACHE_DIR / "kujo-src"
    kujo_bins = ("rg", "fd", "du", "awk", "jq")
    if kujo_src.is_dir() and (force or any(not (KUJO_BIN_DIR / f"kujo-{b}").is_file() for b in kujo_bins)):
        KUJO_BIN_DIR.mkdir(parents=True, exist_ok=True)
        kujo_target = EXT_CACHE_DIR / "kujo-target"
        k_env = os.environ.copy()
        k_env["CARGO_TARGET_DIR"] = str(kujo_target)
        mise = shutil.which("mise")
        cargo_cmd = (
            [mise, "x", "rust@1.100.1", "--", "cargo"] if mise else ["cargo"]
        ) + [
            "build", "--locked", "--release", "--no-default-features",
            "--features", "runtime-network,utility-tools,search-rg,find-fd",
            "--bin", "rg", "--bin", "fd", "--bin", "du", "--bin", "awk", "--bin", "jq",
        ]
        res = subprocess.run(cargo_cmd, cwd=kujo_src, env=k_env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res.returncode == 0:
            for b in kujo_bins:
                src_b = kujo_target / "release" / b
                dst_b = KUJO_BIN_DIR / f"kujo-{b}"
                if src_b.is_file():
                    shutil.copy2(src_b, dst_b)
                    print(f"[ext-build] kujo-{b}: {dst_b.stat().st_size / 1024:.1f} KiB", flush=True)
        else:
            print(f"[ext-build] kujo CLIs failed: {res.stderr.decode('utf-8', errors='replace')[-300:]}", file=sys.stderr, flush=True)

    kjq_src = EXT_CACHE_DIR / "kjq-src"
    kova_bin = (
        os.environ.get("KOVA")
        or shutil.which("kova")
        or (str(ROOT / "build" / "kova-tool" / "kova-linux-x86_64" / "kova") if (ROOT / "build" / "kova-tool" / "kova-linux-x86_64" / "kova").is_file() else None)
        or str(Path.home() / ".local" / "bin" / "kova")
    )
    if kjq_src.is_dir() and Path(kova_bin).is_file() and (force or not (KOVA_BIN_DIR / "kjq").is_file()):
        KOVA_BIN_DIR.mkdir(parents=True, exist_ok=True)
        res = subprocess.run(
            [kova_bin, "build", "--release", "--no-cache", f"--out-dir={KOVA_BIN_DIR}", str(kjq_src)],
            cwd=kjq_src, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        if res.returncode == 0 and (KOVA_BIN_DIR / "kjq").is_file():
            print(f"[ext-build] kjq: {(KOVA_BIN_DIR / 'kjq').stat().st_size / 1024:.1f} KiB", flush=True)
        else:
            print(f"[ext-build] kjq failed: {res.stderr.decode('utf-8', errors='replace')[-300:]}", file=sys.stderr, flush=True)


def workload_specs(corpus: Path, dew_bins: dict[str, Path]) -> list[dict]:
    """Define all 10 CLI tool lanes and their exact workloads + candidates."""
    log = str(corpus / "log50m.txt")
    tree = str(corpus / "tree")
    nd = str(corpus / "events.ndjson")
    arr = str(corpus / "array15m.json")
    tsv = str(corpus / "rows500k.tsv")
    csv = str(corpus / "rows500k.csv")
    old50k = str(corpus / "old50k.txt")
    new50k = str(corpus / "new50k.txt")
    nums = str(corpus / "nums500k.txt")
    batch_files = [log, nd, arr, tsv, csv, old50k, new50k]

    def b(name: str) -> str | None:
        p = BLOOD_BIN_DIR / name
        return str(p) if p.is_file() else None

    def u(name: str) -> str | None:
        p = ULTRA_BIN_DIR / name
        return str(p) if p.is_file() else None

    def k(name: str) -> str | None:
        p = KUJO_BIN_DIR / name
        return str(p) if p.is_file() else None

    def kv(name: str) -> str | None:
        p = KOVA_BIN_DIR / name
        if p.is_file():
            return str(p)
        return shutil.which(name)

    def d(tool: str) -> str | None:
        p = dew_bins.get(tool)
        return str(p) if p and p.is_file() else None

    def sys_bin(name: str) -> str | None:
        return shutil.which(name)

    def make_cands(entries: list[tuple[str, str | None, list[str]]]) -> list[dict]:
        return [{"name": nm, "argv": [exe, *argv]} for nm, exe, argv in entries if exe]

    return [
        # 1. grep
        {
            "tool": "grep", "id": "log_count", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("rg", sys_bin("rg"), ["-c", "ERROR", log]),
                ("dwgrep", d("grep"), ["-c", "ERROR", log]),
                ("bgrep", b("bgrep"), ["-c", "ERROR", log]),
                ("ultragrep", u("ultragrep"), ["-c", "ERROR", log]),
                ("kujo-rg", k("kujo-rg"), ["-c", "ERROR", log]),
            ]),
        },
        {
            "tool": "grep", "id": "tree_count", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("rg", sys_bin("rg"), ["-c", "--sort", "path", "NEEDLE_A", tree]),
                ("dwgrep", d("grep"), ["-c", "--sort", "path", "NEEDLE_A", tree]),
                ("bgrep", b("bgrep"), ["-c", "--sort", "path", "NEEDLE_A", tree]),
                ("kujo-rg", k("kujo-rg"), ["-c", "--sort", "path", "NEEDLE_A", tree]),
            ]),
        },
        # 2. fd
        {
            "tool": "fd", "id": "tree_ext", "verify": "sorted", "expect_rc": 0,
            "cands": make_cands([
                ("fd", sys_bin("fd"), ["-t", "f", "-e", "log", ".", tree]),
                ("dwfd", d("fd"), ["-t", "f", "-e", "log", ".", tree]),
                ("bfd", b("bfd"), ["-t", "f", "-e", "log", ".", tree]),
                ("ultrafind", u("ultrafind"), [tree, "-type", "f", "-name", "*.log"]),
                ("kujo-fd", k("kujo-fd"), ["-t", "f", "-e", "log", ".", tree]),
            ]),
        },
        {
            "tool": "fd", "id": "tree_match", "verify": "sorted", "expect_rc": 0,
            "cands": make_cands([
                ("fd", sys_bin("fd"), ["-t", "f", "file_07", tree]),
                ("dwfd", d("fd"), ["-t", "f", "file_07", tree]),
                ("bfd", b("bfd"), ["-t", "f", "file_07", tree]),
                ("ultrafind", u("ultrafind"), [tree, "-type", "f", "-name", "*file_07*"]),
                ("kujo-fd", k("kujo-fd"), ["-t", "f", "file_07", tree]),
            ]),
        },
        # 3. jq
        {
            "tool": "jq", "id": "ndjson_levels", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("jq", sys_bin("jq"), ["-r", ".level", nd]),
                ("dwjq", d("jq"), ["-r", ".level", nd]),
                ("bjq", b("bjq"), ["-r", ".level", nd]),
                ("ultrajq", u("ultrajq"), ["-r", ".level", nd]),
                ("kujo-jq", k("kujo-jq"), ["-r", ".level", nd]),
                ("kjq", kv("kjq"), ["-r", ".level", nd]),
            ]),
        },
        {
            "tool": "jq", "id": "ndjson_select", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("jq", sys_bin("jq"), ["-c", "select(.status >= 400) | {id, level, ms}", nd]),
                ("dwjq", d("jq"), ["-c", "select(.status >= 400) | {id, level, ms}", nd]),
                ("bjq", b("bjq"), ["-c", "select(.status >= 400) | {id, level, ms}", nd]),
                ("kujo-jq", k("kujo-jq"), ["-c", "select(.status >= 400) | {id, level, ms}", nd]),
                ("kjq", kv("kjq"), ["-c", "select(.status >= 400) | {id, level, ms}", nd]),
            ]),
        },
        {
            "tool": "jq", "id": "json_array_select", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("jq", sys_bin("jq"), ["-r", ".[] | select(.status >= 500) | .id", arr]),
                ("dwjq", d("jq"), ["-r", ".[] | select(.status >= 500) | .id", arr]),
                ("bjq", b("bjq"), ["-r", ".[] | select(.status >= 500) | .id", arr]),
                ("kujo-jq", k("kujo-jq"), ["-r", ".[] | select(.status >= 500) | .id", arr]),
                ("kjq", kv("kjq"), ["-r", ".[] | select(.status >= 500) | .id", arr]),
            ]),
        },
        # 4. diff
        {
            "tool": "diff", "id": "unified50k", "verify": "exact", "expect_rc": 1,
            "cands": make_cands([
                ("diff", sys_bin("diff"), ["-u", "--label", "old", "--label", "new", old50k, new50k]),
                ("dwdiff", d("diff"), ["-u", "--label", "old", "--label", "new", old50k, new50k]),
                ("bdiff", b("bdiff"), ["-u", "--label", "old", "--label", "new", old50k, new50k]),
                ("ultradiff", u("ultradiff"), ["-u", "-L", "old", "-L", "new", old50k, new50k]),
            ]),
        },
        # 5. wc
        {
            "tool": "wc", "id": "log_lines", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("wc", sys_bin("wc"), ["-l", log]),
                ("dwwc", d("wc"), ["-l", log]),
                ("bwc", b("bwc"), ["-l", log]),
                ("ultrawc", u("ultrawc"), ["-l", log]),
            ]),
        },
        {
            "tool": "wc", "id": "log_chars", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("wc", sys_bin("wc"), ["-m", log]),
                ("dwwc", d("wc"), ["-m", log]),
                ("bwc", b("bwc"), ["-m", log]),
                ("ultrawc", u("ultrawc"), ["-m", log]),
            ]),
        },
        {
            "tool": "wc", "id": "tsv_words", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("wc", sys_bin("wc"), ["-w", tsv]),
                ("dwwc", d("wc"), ["-w", tsv]),
                ("bwc", b("bwc"), ["-w", tsv]),
                ("ultrawc", u("ultrawc"), ["-w", tsv]),
            ]),
        },
        # 6. sed
        {
            "tool": "sed", "id": "log_sub", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sed", sys_bin("sed"), ["s/ERROR/FATAL/g", log]),
                ("dwsed", d("sed"), ["s/ERROR/FATAL/g", log]),
                ("bsed", b("bsed"), ["s/ERROR/FATAL/g", log]),
                ("ultrased", u("ultrased"), ["s/ERROR/FATAL/g", log]),
            ]),
        },
        {
            "tool": "sed", "id": "log_delete", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sed", sys_bin("sed"), ["/DEBUG/d", log]),
                ("dwsed", d("sed"), ["/DEBUG/d", log]),
                ("bsed", b("bsed"), ["/DEBUG/d", log]),
                ("ultrased", u("ultrased"), ["/DEBUG/d", log]),
            ]),
        },
        {
            "tool": "sed", "id": "log_filter", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sed", sys_bin("sed"), ["-n", "/ERROR/p", log]),
                ("dwsed", d("sed"), ["-n", "/ERROR/p", log]),
                ("bsed", b("bsed"), ["-n", "/ERROR/p", log]),
                ("ultrased", u("ultrased"), ["-n", "/ERROR/p", log]),
            ]),
        },
        {
            "tool": "sed", "id": "log_ere_multi", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sed", sys_bin("sed"), ["-E", "-e", r"s/svc-([0-9]+)/S\1/", "-e", "1,250000s/INFO/OK/", "-e", "/DEBUG/d", log]),
                ("dwsed", d("sed"), ["-E", "-e", r"s/svc-([0-9]+)/S\1/", "-e", "1,250000s/INFO/OK/", "-e", "/DEBUG/d", log]),
                ("bsed", b("bsed"), ["-E", "-e", r"s/svc-([0-9]+)/S\1/", "-e", "1,250000s/INFO/OK/", "-e", "/DEBUG/d", log]),
                ("ultrased", u("ultrased"), ["-E", "-e", r"s/svc-([0-9]+)/S\1/", "-e", "1,250000s/INFO/OK/", "-e", "/DEBUG/d", log]),
            ]),
        },
        # 7. sort
        {
            "tool": "sort", "id": "lex_1t", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sort", sys_bin("sort"), ["--parallel=1", log]),
                ("dwsort", d("sort"), ["--parallel=1", log]),
                ("bsort", b("bsort"), ["--parallel=1", log]),
                ("ultrasort", u("ultrasort"), [log]),
            ]),
        },
        {
            "tool": "sort", "id": "numeric_1t", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sort", sys_bin("sort"), ["--parallel=1", "-n", nums]),
                ("dwsort", d("sort"), ["--parallel=1", "-n", nums]),
                ("bsort", b("bsort"), ["--parallel=1", "-n", nums]),
                ("ultrasort", u("ultrasort"), ["-n", nums]),
            ]),
        },
        {
            "tool": "sort", "id": "unique_1t", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sort", sys_bin("sort"), ["--parallel=1", "-u", nums]),
                ("dwsort", d("sort"), ["--parallel=1", "-u", nums]),
                ("bsort", b("bsort"), ["--parallel=1", "-u", nums]),
                ("ultrasort", u("ultrasort"), ["-u", nums]),
            ]),
        },
        {
            "tool": "sort", "id": "reverse_1t", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sort", sys_bin("sort"), ["--parallel=1", "-r", nums]),
                ("dwsort", d("sort"), ["--parallel=1", "-r", nums]),
                ("bsort", b("bsort"), ["--parallel=1", "-r", nums]),
                ("ultrasort", u("ultrasort"), ["-r", nums]),
            ]),
        },
        # 8. du
        {
            "tool": "du", "id": "tree_sb_1t", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("du", sys_bin("du"), ["-sb", tree]),
                ("dwdu", d("du"), ["-j", "1", "-sb", tree]),
                ("bdu", b("bdu"), ["-j", "1", "-sb", tree]),
                ("kujo-du", k("kujo-du"), ["-sb", tree]),
            ]),
        },
        {
            "tool": "du", "id": "tree_sk_1t", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("du", sys_bin("du"), ["-sk", tree]),
                ("dwdu", d("du"), ["-j", "1", "-sk", tree]),
                ("bdu", b("bdu"), ["-j", "1", "-sk", tree]),
                ("kujo-du", k("kujo-du"), ["-sk", tree]),
            ]),
        },
        {
            "tool": "du", "id": "tree_b_1t", "verify": "sorted", "expect_rc": 0,
            "cands": make_cands([
                ("du", sys_bin("du"), ["-b", tree]),
                ("dwdu", d("du"), ["-j", "1", "-b", tree]),
                ("bdu", b("bdu"), ["-j", "1", "-b", tree]),
                ("kujo-du", k("kujo-du"), ["-b", tree]),
            ]),
        },
        # 9. hash
        {
            "tool": "hash", "id": "sha256_log50m", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sha256sum", sys_bin("sha256sum"), [log]),
                ("dwhash", d("hash"), ["--sha256", log]),
                ("bhash", b("bhash"), ["--sha256", log]),
                ("ultrashasum", u("ultrashasum"), ["-a", "256", log]),
            ]),
        },
        {
            "tool": "hash", "id": "sha256_batch", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("sha256sum", sys_bin("sha256sum"), batch_files),
                ("dwhash", d("hash"), ["--sha256", *batch_files]),
                ("bhash", b("bhash"), ["--sha256", *batch_files]),
                ("ultrashasum", u("ultrashasum"), ["-a", "256", *batch_files]),
            ]),
        },
        {
            "tool": "hash", "id": "blake3_log50m", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("bhash", b("bhash"), ["--blake3", log]),
                ("dwhash", d("hash"), ["--blake3", log]),
            ]),
        },
        # 10. awk
        {
            "tool": "awk", "id": "tsv_sum", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("gawk", sys_bin("gawk"), ["-F", "\t", '{s+=$3} END{printf "%.0f\\n", s}', tsv]),
                ("dwawk", d("awk"), ["-F", "\t", '{s+=$3} END{printf "%.0f\\n", s}', tsv]),
                ("bawk", b("bawk"), ["-F", "\t", '{s+=$3} END{printf "%.0f\\n", s}', tsv]),
                ("ultraawk", u("ultraawk"), ["-F", "\t", '{s+=$3} END{printf "%.0f\\n", s}', tsv]),
                ("kujo-awk", k("kujo-awk"), ["-F", "\t", '{s+=$3} END{printf "%.0f\\n", s}', tsv]),
            ]),
        },
        {
            "tool": "awk", "id": "csv_errors", "verify": "exact", "expect_rc": 0,
            "cands": make_cands([
                ("gawk", sys_bin("gawk"), ["-F,", "NR>1 && $5==500 {n++} END{print n}", csv]),
                ("dwawk", d("awk"), ["-F,", "NR>1 && $5==500 {n++} END{print n}", csv]),
                ("bawk", b("bawk"), ["-F,", "NR>1 && $5==500 {n++} END{print n}", csv]),
                ("ultraawk", u("ultraawk"), ["-F,", "NR>1 && $5==500 {n++} END{print n}", csv]),
                ("kujo-awk", k("kujo-awk"), ["-F,", "NR>1 && $5==500 {n++} END{print n}", csv]),
            ]),
        },
    ]


def hash_output(data: bytes, sort_lines: bool) -> str:
    if sort_lines:
        lines = data.splitlines(keepends=False)
        lines.sort()
        data = b"".join(l + b"\n" for l in lines)
    return hashlib.sha256(data).hexdigest()


def run_once(argv: list[str], env: dict[str, str], pin_prefix: list[str], measure: Path | None) -> tuple[int, float, int | None]:
    if measure:
        cmd = [*pin_prefix, str(measure), *argv]
        res = subprocess.run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        ms = 0.0
        rss_kib = None
        err = res.stderr.decode("utf-8", errors="replace")
        for line in err.splitlines():
            if line.startswith("measured "):
                parts = line.split()
                if len(parts) >= 3:
                    ms = int(parts[1]) / 1e6
                    rss_kib = int(parts[2]) // 1024
        if ms > 0.0:
            return res.returncode, ms, rss_kib
    t0 = time.perf_counter()
    res = subprocess.run([*pin_prefix, *argv], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ms = (time.perf_counter() - t0) * 1000.0
    return res.returncode, ms, None


def render_results_markdown(results: dict) -> str:
    corpus = results.get("corpus", CORPUS_VERSION)
    runs = results.get("runs", 7)
    cpu = results.get("cpu")
    dew_builds = results.get("dew_builds") or {}
    total_build_ms = round(sum(float(v.get("compile_ms", 0.0)) for v in dew_builds.values()), 1)
    lines = [
        "# Dewdrop CLI Tools Benchmark Results",
        "",
        f"Corpus: `{corpus}` · Runs: `{runs}` (pinned CPU `{cpu}`), `LC_ALL=C`, upfront SHA-256 stdout + exit-code parity gate · Total Dewdrop build: `{total_build_ms:.1f} ms`.",
        "",
        "| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Kujo (`kujo-*`) | Kova (`kjq`) | Dew / Rival | Dew / Blood |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    rss_lines = [
        "",
        "## Peak RSS (MiB)",
        "",
        "| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Kujo (`kujo-*`) | Kova (`kjq`) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for w in results.get("workloads", []):
        tm = w.get("timings") or {}
        if not tm:
            continue
        parity = w.get("parity") or {}
        ref_name = next((n for n in parity if not n.startswith(("dw", "b", "ultra", "kujo-")) and n != "kjq"), None)
        dw_name = next((n for n in parity if n.startswith("dw")), None)
        bl_name = next((n for n in parity if n.startswith("b")), None)
        ul_name = next((n for n in parity if n.startswith("ultra")), None)
        kj_name = next((n for n in parity if n.startswith("kujo-")), None)
        kv_name = next((n for n in parity if n == "kjq"), None)
        fmt = lambda n: f"{tm[n]['median_ms']:.2f} ms" if (n and n in tm) else "—"
        fmt_rss = lambda n: f"{tm[n]['rss_kib'] / 1024.0:.1f} MiB" if (n and n in tm and tm[n].get("rss_kib") is not None) else "—"
        r_ms = tm[ref_name]["median_ms"] if (ref_name and ref_name in tm) else None
        d_ms = tm[dw_name]["median_ms"] if (dw_name and dw_name in tm) else None
        b_ms = tm[bl_name]["median_ms"] if (bl_name and bl_name in tm) else None
        dr = f"{d_ms / r_ms:.2f}×" if (d_ms and r_ms) else "—"
        db = f"{d_ms / b_ms:.2f}×" if (d_ms and b_ms) else "—"
        lines.append(f"| `{w['tool']}` | `{w['id']}` | {fmt(ref_name)} ({ref_name or '—'}) | {fmt(dw_name)} | {fmt(bl_name)} | {fmt(ul_name)} | {fmt(kj_name)} | {fmt(kv_name)} | {dr} | {db} |")
        rss_lines.append(f"| `{w['tool']}` | `{w['id']}` | {fmt_rss(ref_name)} ({ref_name or '—'}) | {fmt_rss(dw_name)} | {fmt_rss(bl_name)} | {fmt_rss(ul_name)} | {fmt_rss(kj_name)} | {fmt_rss(kv_name)} |")
    lines.extend(rss_lines)
    if dew_builds:
        lines.extend([
            "",
            "## Dewdrop Build Times & Static Binary Sizes",
            "",
            "| Tool | Binary | Build Time | Static Size |",
            "| --- | --- | ---: | ---: |",
        ])
        for tool in ALL_TOOLS:
            if tool not in dew_builds:
                continue
            b = dew_builds[tool]
            c_ms = float(b.get("compile_ms", 0.0))
            sz_kib = float(b.get("binary_bytes", 0)) / 1024.0
            lines.append(f"| `{tool}` | `dw{tool}` | {c_ms:.1f} ms | {sz_kib:.1f} KiB |")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Dewdrop vs Blood vs UltraLang vs System CLI benchmarks")
    ap.add_argument("--generate-corpus", action="store_true", help="Only generate/verify corpus and exit")
    ap.add_argument("--tool", action="append", choices=ALL_TOOLS, help="Specific tool lane(s) to run")
    ap.add_argument("--runs", type=int, default=7, help="Timed runs per candidate (default: 7)")
    ap.add_argument("--warmup", type=int, default=2, help="Warmup runs per candidate (default: 2)")
    ap.add_argument("--cpu", type=int, default=None, help="Pin timed runs to this logical CPU via taskset")
    ap.add_argument("--verify-only", action="store_true", help="Only run parity verification without timing")
    ap.add_argument("--skip-build", action="store_true", help="Reuse prebuilt build/benchmarks/cli/dew/dw* binaries")
    ap.add_argument("--build-external", action="store_true", help="Build missing Blood/UltraLang/Kujo native CLI binaries from DEW_BENCH_EXT_DIR")
    ap.add_argument("--rebuild-external", action="store_true", help="Force rebuild Blood/UltraLang/Kujo native CLI binaries from DEW_BENCH_EXT_DIR")
    ap.add_argument("--out-json", type=Path, default=BUILD_CLI_DIR / "cli_results.json")
    ap.add_argument("--out-md", type=Path, default=CLI_DIR / "RESULTS.md")
    args = ap.parse_args()

    generate_corpus(CORPUS_DIR)
    if args.generate_corpus:
        return

    if args.build_external or args.rebuild_external:
        build_external_clis(force=args.rebuild_external)

    selected_tools = args.tool or ALL_TOOLS
    dew_bins: dict[str, Path] = {}
    dew_builds: dict[str, dict] = {}
    for t in selected_tools:
        if args.skip_build and (DEW_BIN_DIR / f"dw{t}").is_file():
            p = DEW_BIN_DIR / f"dw{t}"
            dew_bins[t] = p
            dew_builds[t] = {"compile_ms": 0.0, "binary_bytes": p.stat().st_size}
            continue
        try:
            exe, ms, sz = build_dew_cli(t)
            dew_bins[t] = exe
            dew_builds[t] = {"compile_ms": round(ms, 1), "binary_bytes": sz}
            print(f"[build] dw{t}: {ms:.1f} ms | {sz / 1024:.1f} KiB", flush=True)
        except Exception as exc:
            print(f"[build] dw{t} SKIPPED/FAILED: {exc}", file=sys.stderr, flush=True)

    env = os.environ.copy()
    env["LC_ALL"] = "C"
    pin_prefix = ["taskset", "-c", str(args.cpu)] if args.cpu is not None and shutil.which("taskset") else []
    measure = ensure_measure_process()

    all_wls = [w for w in workload_specs(CORPUS_DIR, dew_bins) if w["tool"] in selected_tools]
    results = {"corpus": CORPUS_VERSION, "runs": args.runs, "cpu": args.cpu, "dew_builds": dew_builds, "workloads": []}
    any_dew_fail = False

    for wl in all_wls:
        cands = wl["cands"]
        if not cands:
            continue
        sort_lines = wl["verify"] == "sorted"
        expect_rc = wl["expect_rc"]
        ref_sha = None
        parity = {}
        passing_cands = []
        parity_ms: dict[str, float] = {}
        print(f"\n=== {wl['tool']}/{wl['id']} ({len(cands)} candidates) ===", flush=True)
        for idx, c in enumerate(cands):
            t0 = time.perf_counter()
            proc = subprocess.run(c["argv"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            p_ms = (time.perf_counter() - t0) * 1000.0
            parity_ms[c["name"]] = p_ms
            sha = hash_output(proc.stdout, sort_lines)
            ok = proc.returncode == expect_rc
            if idx == 0:
                ref_sha = sha
            else:
                ok = ok and (sha == ref_sha)
            parity[c["name"]] = {"rc": proc.returncode, "sha256": sha[:16], "ok": ok, "bytes": len(proc.stdout)}
            status = "OK" if ok else f"MISMATCH (rc={proc.returncode} vs {expect_rc}, sha={sha[:12]} vs {(ref_sha or '')[:12]})"
            print(f"  [parity] {c['name']:12s}: {status} ({len(proc.stdout)} B)", flush=True)
            if ok:
                passing_cands.append(c)
            elif c["name"].startswith("dw"):
                any_dew_fail = True
                if proc.stderr:
                    print(f"           stderr: {proc.stderr.decode('utf-8', errors='replace')[:300]}", flush=True)

        timings = {}
        if not args.verify_only and passing_cands:
            fast_cands = [c for c in passing_cands if parity_ms.get(c["name"], 0.0) <= 5000.0]
            slow_cands = [c for c in passing_cands if parity_ms.get(c["name"], 0.0) > 5000.0]
            for c in fast_cands:
                for _ in range(args.warmup):
                    run_once(c["argv"], env, pin_prefix, None)
            samples: dict[str, list[float]] = {c["name"]: [] for c in passing_cands}
            rss_map: dict[str, int | None] = {c["name"]: None for c in passing_cands}
            for r_idx in range(args.runs):
                if not fast_cands:
                    break
                order = fast_cands[r_idx % len(fast_cands):] + fast_cands[:r_idx % len(fast_cands)]
                for c in order:
                    t0 = time.perf_counter()
                    subprocess.run([*pin_prefix, *c["argv"]], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    samples[c["name"]].append((time.perf_counter() - t0) * 1000.0)
            for c in fast_cands:
                _, _, rss_kib = run_once(c["argv"], env, pin_prefix, measure)
                rss_map[c["name"]] = rss_kib
            for c in slow_cands:
                _, ms_one, rss_kib = run_once(c["argv"], env, pin_prefix, measure)
                samples[c["name"]].append(ms_one)
                rss_map[c["name"]] = rss_kib
            for c in passing_cands:
                arr_ms = sorted(samples[c["name"]])
                med = statistics.median(arr_ms)
                timings[c["name"]] = {
                    "median_ms": round(med, 2),
                    "min_ms": round(arr_ms[0], 2),
                    "p95_ms": round(arr_ms[int((len(arr_ms) - 1) * 0.95)], 2),
                    "runs": len(arr_ms),
                    "rss_kib": rss_map[c["name"]],
                }
                rss_s = f" · {rss_map[c['name']] / 1024:.1f} MiB" if rss_map[c["name"]] else ""
                note = " [1-run slow cap]" if c in slow_cands else ""
                print(f"  [time]   {c['name']:12s}: {med:7.2f} ms (min {arr_ms[0]:.2f}){rss_s}{note}", flush=True)

        results["workloads"].append({
            "tool": wl["tool"],
            "id": wl["id"],
            "verify": wl["verify"],
            "parity": parity,
            "timings": timings,
        })

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if not args.verify_only:
        args.out_md.write_text(render_results_markdown(results), encoding="utf-8")
        print(f"\nSaved {args.out_json} and {args.out_md}", flush=True)

    if any_dew_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
