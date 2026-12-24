#!/usr/bin/env python3
"""Reproducible ELF64 static linker benchmark suite comparing:
  - dewlink       (Dewdrop pure-Dew zero-libc ELF64 linker, single-threaded)
  - mold 3.1.0    (default multi-threaded + single-threaded --threads=1)
  - ld.lld        (LLVM LLD default multi-threaded + single-threaded --threads=1)
  - ld.bfd        (GNU Binutils ld.bfd, single-threaded)

Every linker receives the EXACT same pre-compiled ELF64 `.o` object files and
must produce a verified, runnable Linux x86-64 static executable before timing.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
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
LINKER_DIR = ROOT / "benchmarks" / "linker"
BUILD_DIR = ROOT / "build" / "benchmarks" / "linker"
WORKLOADS_DIR = BUILD_DIR / "workloads"
DEW_COMPILER = ROOT / "build" / "dewdrop-dew"
DEWLINK = ROOT / "build" / "dewlink"
MEASURE_BIN = ROOT / "build" / "measure_process"


def find_tool(name: str, fallback: str | None = None) -> str | None:
    p = shutil.which(name)
    if p:
        return p
    local = Path.home() / ".local" / "bin" / name
    if local.is_file():
        return str(local)
    if fallback:
        return shutil.which(fallback)
    return None


def tool_version(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=5)
        for line in r.stdout.splitlines():
            if line.strip():
                return line.strip()
    except Exception:
        pass
    return "unknown"


def get_cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return "unknown"


def ensure_measure_process() -> Path | None:
    if MEASURE_BIN.is_file():
        return MEASURE_BIN
    src = ROOT / "scripts" / "measure_process.c"
    cc = find_tool("cc") or find_tool("clang") or find_tool("gcc")
    if not src.is_file() or not cc:
        return None
    MEASURE_BIN.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([cc, "-O2", str(src), "-o", str(MEASURE_BIN)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return MEASURE_BIN if r.returncode == 0 else None


def assemble_linux_stubs(out_dir: Path, compiler_host: bool) -> list[Path]:
    cc = find_tool("clang") or find_tool("gcc") or find_tool("cc")
    assert cc is not None, "Need clang/gcc to assemble runtime/linux/*.S"
    asm_files = [
        ROOT / "runtime" / "linux" / "x86_64.S",
        ROOT / "runtime" / "linux" / "entries.S",
    ]
    if compiler_host:
        asm_files.extend([
            ROOT / "runtime" / "linux" / "compiler_io.S",
            ROOT / "runtime" / "linux" / "compiler_hot_paths.S",
        ])
    objs: list[Path] = []
    for src in asm_files:
        obj = out_dir / (src.stem + ".o")
        if not obj.is_file():
            r = subprocess.run(
                [cc, "-c", "-x", "assembler-with-cpp", str(src), "-o", str(obj)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if r.returncode != 0:
                raise RuntimeError(f"Failed assembling {src}:\n{r.stderr.decode()}")
        objs.append(obj)
    return objs


def compile_dew_runtime_obj(out_obj: Path, compiler_host: bool) -> Path:
    if out_obj.is_file():
        return out_obj
    srcs = [
        "runtime/foundation/unit.dew",
        "runtime/foundation/native_memory.dew",
        "runtime/checked/trap.dew",
        "runtime/checked/memory.dew",
        "runtime/checked/arena.dew",
        "runtime/checked/refs.dew",
        "runtime/checked/array.dew",
        "runtime/checked/bytes.dew",
        "runtime/checked/string.dew",
        "runtime/checked/native.dew",
        "runtime/checked/linux.dew",
    ]
    if compiler_host:
        srcs.extend([
            "runtime/driver/compiler_core.dew",
            "runtime/driver/tape_store.dew",
            "runtime/driver/scanner.dew",
            "runtime/driver/cli_options.dew",
            "runtime/driver/linux.dew",
            "runtime/driver/test_command.dew",
        ])
    else:
        srcs.extend([
            "runtime/checked/stdlib_io_linux.dew",
            "runtime/checked/files.dew",
        ])
    # Filter to existing files in case a module name differs, or use dewlink's own runtime cache if available
    existing = [str(ROOT / s) for s in srcs if (ROOT / s).is_file()]
    with out_obj.open("wb") as fh:
        r = subprocess.run(
            [str(DEW_COMPILER), "--target=x86_64", "--os=linux", "--freestanding", *existing],
            stdout=fh,
            stderr=subprocess.PIPE,
        )
    if r.returncode != 0:
        out_obj.unlink(missing_ok=True)
        raise RuntimeError(f"Failed compiling Dew runtime:\n{r.stderr.decode()}")
    return out_obj


def capture_dewlink_objects(wdir: Path, dewlink_args: list[str]) -> list[Path]:
    """Ask dewlink (via DEW_USE_EXTERNAL_LLD=1 --lld capture wrapper) for the exact .o list it links."""
    manifest = wdir / "objs_manifest.json"
    if manifest.is_file():
        return [wdir / name for name in json.loads(manifest.read_text(encoding="utf-8"))]
    cap_sh = wdir / "_capture_lld.sh"
    cap_out = wdir / "_captured_args.txt"
    cap_sh.write_text(
        "#!/bin/sh\n"
        f'printf "%s\\n" "$@" > "{cap_out}"\n'
        "exit 0\n",
        encoding="utf-8",
    )
    cap_sh.chmod(0o755)
    env = os.environ.copy()
    env["DEW_USE_EXTERNAL_LLD"] = "1"
    probe_out = wdir / "_probe_out"
    cmd = [str(DEWLINK), *dewlink_args, "--lld", str(cap_sh), "-o", str(probe_out)]
    r = subprocess.run(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if not cap_out.is_file():
        raise RuntimeError(f"Failed capturing dewlink objects (rc={r.returncode}):\n{r.stderr.decode()}")
    raw_args = cap_out.read_text(encoding="utf-8").splitlines()
    copied: list[str] = []
    obj_dir = wdir / "o"
    obj_dir.mkdir(parents=True, exist_ok=True)
    idx = 0
    for a in raw_args:
        if a.endswith(".o") and Path(a).is_file():
            # Skip optional --wrap fast-path assembly wrappers when linking raw objects with --os none
            raw_bytes = Path(a).read_bytes()
            if b"__real_" in raw_bytes and b"__wrap_" in raw_bytes:
                continue
            dst_name = f"o/{idx:02d}_{Path(a).name}"
            shutil.copy2(a, wdir / dst_name)
            copied.append(dst_name)
            idx += 1
    cap_sh.unlink(missing_ok=True)
    cap_out.unlink(missing_ok=True)
    probe_out.unlink(missing_ok=True)
    if not copied:
        raise RuntimeError(f"No .o files captured from dewlink args: {raw_args}")
    manifest.write_text(json.dumps(copied, indent=2) + "\n", encoding="utf-8")
    return [wdir / name for name in copied]


def prepare_dew_hello(wdir: Path) -> dict:
    wdir.mkdir(parents=True, exist_ok=True)
    src = wdir / "hello.dew"
    src.write_text(
        'pub fn main() -> I32 {\n'
        '    let w = Writer::stdout();\n'
        '    let _ = w.write_str("hello dewlink\\n");\n'
        '    let _ = w.flush();\n'
        '    0\n'
        '}\n',
        encoding="utf-8",
    )
    user_obj = wdir / "hello.o"
    if not user_obj.is_file():
        with user_obj.open("wb") as fh:
            r = subprocess.run(
                [str(DEW_COMPILER), "--target=x86_64", "--os=linux", str(ROOT / "stdlib/types.dew"), str(ROOT / "stdlib/bytes.dew"), str(ROOT / "stdlib/io.dew"), str(src)],
                stdout=fh,
                stderr=subprocess.PIPE,
            )
        if r.returncode != 0:
            user_obj.unlink(missing_ok=True)
            raise RuntimeError(f"hello.dew compile failed:\n{r.stderr.decode()}")
    objs = capture_dewlink_objects(
        wdir,
        [str(user_obj), "--target", "x86_64", "--os", "linux", "--compiler", str(DEW_COMPILER)],
    )
    return {
        "id": "small_dew_hello",
        "tier": "Small",
        "desc": "Real Dewdrop Hello World (`hello.o` + checked runtime + Linux stubs)",
        "objs": objs,
        "verify_args": [],
        "verify_rc": 0,
        "verify_stdout": b"hello dewlink\n",
    }


def prepare_dew_selfhost(wdir: Path) -> dict:
    wdir.mkdir(parents=True, exist_ok=True)
    user_obj = wdir / "self_host.o"
    if not user_obj.is_file():
        sources_txt = (ROOT / "self_host" / "sources.txt").read_text(encoding="utf-8")
        srcs = [str(ROOT / "self_host" / line.strip()) for line in sources_txt.splitlines() if line.strip()]
        with user_obj.open("wb") as fh:
            r = subprocess.run(
                [str(DEW_COMPILER), "--target=x86_64", "--os=linux", *srcs],
                stdout=fh,
                stderr=subprocess.PIPE,
            )
        if r.returncode != 0:
            user_obj.unlink(missing_ok=True)
            raise RuntimeError(f"self_host compile failed:\n{r.stderr.decode()}")
    objs = capture_dewlink_objects(
        wdir,
        ["--compiler-host", "--target", "x86_64", "--os", "linux", "--compiler", str(DEW_COMPILER), str(user_obj)],
    )
    return {
        "id": "large_dew_selfhost",
        "tier": "Large",
        "desc": "Real 99-file Self-Hosted Dewdrop Compiler (`self_host.o` + compiler-host runtime)",
        "objs": objs,
        "verify_args": ["--version"],
        "verify_rc": 0,
        "verify_stdout_contains": b"dewdrop",
    }


def prepare_synthetic_c_objs(
    wdir: Path,
    wid: str,
    tier: str,
    num_objs: int,
    fns_per_obj: int,
    data_words_per_obj: int,
    desc: str,
) -> dict:
    wdir.mkdir(parents=True, exist_ok=True)
    marker = wdir / ".ready"
    obj_dir = wdir / "o"
    obj_dir.mkdir(parents=True, exist_ok=True)
    expected_tag = f"v1:{num_objs}:{fns_per_obj}:{data_words_per_obj}"
    cc = find_tool("clang") or find_tool("gcc") or find_tool("cc")
    assert cc is not None, "Need clang/gcc to compile ELF benchmark objects"

    if not marker.is_file() or marker.read_text(encoding="utf-8").strip() != expected_tag:
        print(f"[prep] Generating & compiling {wid} ({num_objs + 1} objs, {num_objs * fns_per_obj} fns) ...", flush=True)
        t0 = time.perf_counter()
        srcs: list[tuple[Path, Path]] = []

        entry_c = wdir / "entry.c"
        entry_c.write_text(
            "extern long fn_0_0(long x);\n"
            "static void sys_exit(long code) {\n"
            '    __asm__ volatile("syscall" :: "a"(60), "D"(code) : "rcx", "r11", "memory");\n'
            "    __builtin_unreachable();\n"
            "}\n"
            "void _start(void) {\n"
            "    long v = fn_0_0(7);\n"
            "    sys_exit(v != 0 ? 0 : 1);\n"
            "}\n",
            encoding="utf-8",
        )
        srcs.append((entry_c, obj_dir / "entry.o"))

        for i in range(num_objs):
            c_path = wdir / f"m{i:04d}.c"
            nxt = (i + 1) % num_objs
            lines = [f"extern long fn_{nxt}_0(long x);"]
            if data_words_per_obj > 0:
                vals = ",".join(str(((i * 131 + k * 17) & 0xFFFF) + 1) for k in range(data_words_per_obj))
                lines.append(f"static const long ro_{i}[{data_words_per_obj}] = {{{vals}}};")
                lines.append(f"static long rw_{i}[16] = {{{','.join(str(i + k + 1) for k in range(16))}}};")
            for f in range(fns_per_obj - 1, -1, -1):
                if data_words_per_obj > 0:
                    idx_expr = f"(unsigned long)(x + {f}) % {data_words_per_obj}"
                    tab_expr = f"ro_{i}[{idx_expr}] + rw_{i}[(x + {f}) & 15]"
                else:
                    tab_expr = f"{i + f + 1}"
                if f == fns_per_obj - 1:
                    if i == num_objs - 1:
                        body = f"return x + ({tab_expr});"
                    else:
                        body = f"return fn_{nxt}_0(x + 1) + ({tab_expr});"
                else:
                    body = f"return fn_{i}_{f+1}(x + 1) + ({tab_expr});"
                lines.append(f"__attribute__((noinline)) long fn_{i}_{f}(long x) {{ {body} }}")
            c_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            srcs.append((c_path, obj_dir / f"m{i:04d}.o"))

        def _compile(pair: tuple[Path, Path]) -> None:
            c_p, o_p = pair
            r = subprocess.run(
                [cc, "-O1", "-ffreestanding", "-fno-pic", "-fno-pie", "-fno-stack-protector", "-c", str(c_p), "-o", str(o_p)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            if r.returncode != 0:
                raise RuntimeError(f"Compile failed for {c_p}:\n{r.stderr.decode()}")

        with ThreadPoolExecutor(max_workers=min(16, os.cpu_count() or 4)) as ex:
            list(ex.map(_compile, srcs))
        marker.write_text(expected_tag + "\n", encoding="utf-8")
        print(f"[prep] {wid} ready in {time.perf_counter() - t0:.2f}s", flush=True)

    objs = [obj_dir / "entry.o"] + [obj_dir / f"m{i:04d}.o" for i in range(num_objs)]
    return {
        "id": wid,
        "tier": tier,
        "desc": desc,
        "objs": objs,
        "verify_args": [],
        "verify_rc": 0,
    }


def run_measured(cmd: list[str], cwd: Path, measure: Path | None) -> tuple[int, float, int | None, str]:
    if measure:
        r = subprocess.run([str(measure), *cmd], cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        err = r.stderr.decode("utf-8", errors="replace")
        ms = 0.0
        rss_kib = None
        for line in err.splitlines():
            if line.startswith("measured "):
                parts = line.split()
                if len(parts) >= 3:
                    ms = int(parts[1]) / 1e6
                    rss_kib = int(parts[2]) // 1024
        if ms > 0.0:
            return r.returncode, ms, rss_kib, err
    t0 = time.perf_counter()
    r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    ms = (time.perf_counter() - t0) * 1000.0
    return r.returncode, ms, None, r.stderr.decode("utf-8", errors="replace")


def geomean(vals: list[float]) -> float:
    pos = [v for v in vals if v > 0]
    if not pos:
        return 0.0
    return math.exp(sum(math.log(v) for v in pos) / len(pos))


def main() -> None:
    ap = argparse.ArgumentParser(description="Benchmark dewlink vs mold 3.1.0 vs ld.lld vs ld.bfd")
    ap.add_argument("--runs", type=int, default=11, help="Timed runs per linker per workload (default: 11)")
    ap.add_argument("--warmup", type=int, default=2, help="Warmup runs per linker per workload (default: 2)")
    ap.add_argument("--no-report", action="store_true", help="Skip overwriting benchmarks/linker/RESULTS.md")
    ap.add_argument("--out-json", type=Path, default=BUILD_DIR / "linker_results.json")
    ap.add_argument("--out-md", type=Path, default=LINKER_DIR / "RESULTS.md")
    args = ap.parse_args()

    mold_bin = find_tool("mold")
    lld_bin = find_tool("ld.lld")
    bfd_bin = find_tool("ld.bfd")
    measure = ensure_measure_process()
    assert DEWLINK.is_file(), f"Missing {DEWLINK}"

    linkers = [
        {
            "id": "dewlink",
            "label": "dewlink",
            "version": tool_version([str(DEWLINK), "--version"]),
            "build_cmd": lambda objs, out: [str(DEWLINK), "--os", "none", "--target", "x86_64", *objs, "-o", str(out)],
        },
    ]
    if mold_bin:
        mold_ver = tool_version([mold_bin, "--version"])
        linkers.extend([
            {
                "id": "mold",
                "label": "mold 3.1.0",
                "version": mold_ver,
                "build_cmd": lambda objs, out, _m=mold_bin: [_m, "-static", "-nostdlib", "-e", "_start", "-o", str(out), *objs],
            },
            {
                "id": "mold_1t",
                "label": "mold (1T)",
                "version": mold_ver,
                "build_cmd": lambda objs, out, _m=mold_bin: [_m, "--threads=1", "-static", "-nostdlib", "-e", "_start", "-o", str(out), *objs],
            },
        ])
    else:
        print("[warn] mold not found on PATH; skipping mold columns", file=sys.stderr, flush=True)
    if lld_bin:
        lld_ver = tool_version([lld_bin, "--version"])
        linkers.extend([
            {
                "id": "lld",
                "label": "ld.lld",
                "version": lld_ver,
                "build_cmd": lambda objs, out, _l=lld_bin: [_l, "-static", "-nostdlib", "-e", "_start", "-o", str(out), *objs],
            },
            {
                "id": "lld_1t",
                "label": "ld.lld (1T)",
                "version": lld_ver,
                "build_cmd": lambda objs, out, _l=lld_bin: [_l, "--threads=1", "-static", "-nostdlib", "-e", "_start", "-o", str(out), *objs],
            },
        ])
    else:
        print("[warn] ld.lld not found on PATH; skipping ld.lld columns", file=sys.stderr, flush=True)
    if bfd_bin:
        linkers.append({
            "id": "ld_bfd",
            "label": "GNU ld.bfd",
            "version": tool_version([bfd_bin, "--version"]),
            "build_cmd": lambda objs, out, _b=bfd_bin: [_b, "-static", "-nostdlib", "-e", "_start", "-o", str(out), *objs],
        })

    workloads = [
        prepare_synthetic_c_objs(WORKLOADS_DIR / "tiny_2_objs", "tiny_2_objs", "Small", 1, 2, 0, "Minimal 2-object static ELF (2 functions)"),
        prepare_dew_hello(WORKLOADS_DIR / "small_dew_hello"),
        prepare_synthetic_c_objs(WORKLOADS_DIR / "small_20_objs", "small_20_objs", "Small", 20, 20, 32, "20 objects, 400 functions + rodata/data"),
        prepare_synthetic_c_objs(WORKLOADS_DIR / "medium_200_objs", "medium_200_objs", "Medium", 200, 40, 64, "200 objects, 8,000 functions + cross-TU calls"),
        prepare_dew_selfhost(WORKLOADS_DIR / "large_dew_selfhost"),
        prepare_synthetic_c_objs(WORKLOADS_DIR / "large_500_objs", "large_500_objs", "Large", 500, 50, 128, "500 objects, 25,000 functions + relocations"),
        prepare_synthetic_c_objs(WORKLOADS_DIR / "xlarge_1500_objs", "xlarge_1500_objs", "Large", 1500, 60, 512, "1,500 objects, 90,000 functions + 6 MiB rodata"),
    ]

    out_dir = BUILD_DIR / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)

    results = {
        "meta": {
            "cpu": get_cpu_model(),
            "cpus": os.cpu_count(),
            "runs": args.runs,
            "warmup": args.warmup,
            "linkers": {lk["id"]: {"label": lk["label"], "version": lk["version"]} for lk in linkers},
        },
        "workloads": [],
    }

    for wl in workloads:
        wid = wl["id"]
        # Use relative paths from workload dir so 1,500-obj command lines stay compact
        wdir = wl["objs"][0].parent
        if wdir.name == "o":
            wdir = wdir.parent
        rel_objs = [str(p.relative_to(wdir)) for p in wl["objs"]]
        total_in_bytes = sum(p.stat().st_size for p in wl["objs"])
        print(f"\n=== {wid} [{wl['tier']}] ({len(rel_objs)} objs, {total_in_bytes / 1024:.1f} KiB input) ===", flush=True)

        active_linkers = []
        wl_entry = {
            "id": wid,
            "tier": wl["tier"],
            "desc": wl["desc"],
            "obj_count": len(rel_objs),
            "input_bytes": total_in_bytes,
            "results": {},
        }

        # 1. Verify every linker produces a working executable
        for lk in linkers:
            out_bin = out_dir / f"{wid}_{lk['id']}"
            out_bin.unlink(missing_ok=True)
            cmd = lk["build_cmd"](rel_objs, out_bin)
            rc, _, _, err = run_measured(cmd, wdir, None)
            if rc != 0 or not out_bin.is_file():
                print(f"  [SKIP] {lk['label']:11s}: link failed (rc={rc}): {err.strip()[:200]}", flush=True)
                continue
            vrun = subprocess.run([str(out_bin), *wl.get("verify_args", [])], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            ok = vrun.returncode == wl["verify_rc"]
            if "verify_stdout" in wl:
                ok = ok and (vrun.stdout == wl["verify_stdout"])
            if "verify_stdout_contains" in wl:
                ok = ok and (wl["verify_stdout_contains"] in vrun.stdout)
            if not ok:
                print(f"  [FAIL] {lk['label']:11s}: runtime verify failed (rc={vrun.returncode})", flush=True)
                continue
            active_linkers.append(lk)

        # 2. Warmup
        for lk in active_linkers:
            out_bin = out_dir / f"{wid}_{lk['id']}"
            cmd = lk["build_cmd"](rel_objs, out_bin)
            for _ in range(args.warmup):
                out_bin.unlink(missing_ok=True)
                subprocess.run(cmd, cwd=wdir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

        # 3. Rotated timed runs + peak RSS via measure_process
        samples: dict[str, list[float]] = {lk["id"]: [] for lk in active_linkers}
        rss_samples: dict[str, list[int]] = {lk["id"]: [] for lk in active_linkers}
        out_sizes: dict[str, int] = {}

        for r_idx in range(args.runs):
            order = active_linkers[r_idx % len(active_linkers):] + active_linkers[:r_idx % len(active_linkers)]
            for lk in order:
                out_bin = out_dir / f"{wid}_{lk['id']}"
                out_bin.unlink(missing_ok=True)
                cmd = lk["build_cmd"](rel_objs, out_bin)
                rc, ms, rss_kib, _ = run_measured(cmd, wdir, measure)
                if rc != 0:
                    raise RuntimeError(f"Linker {lk['id']} failed on {wid} run {r_idx}")
                samples[lk["id"]].append(ms)
                if rss_kib is not None:
                    rss_samples[lk["id"]].append(rss_kib)
                out_sizes[lk["id"]] = out_bin.stat().st_size

        for lk in active_linkers:
            lid = lk["id"]
            arr = sorted(samples[lid])
            med = statistics.median(arr)
            p95 = arr[int((len(arr) - 1) * 0.95)]
            rss_med = int(statistics.median(rss_samples[lid])) if rss_samples[lid] else None
            wl_entry["results"][lid] = {
                "median_ms": round(med, 2),
                "min_ms": round(arr[0], 2),
                "p95_ms": round(p95, 2),
                "rss_kib": rss_med,
                "output_bytes": out_sizes[lid],
            }
            rss_s = f"{rss_med / 1024:5.1f} MiB" if rss_med is not None else "  n/a"
            print(
                f"  [time] {lk['label']:11s}: {med:7.2f} ms (min {arr[0]:6.2f}) | "
                f"RSS {rss_s} | out {out_sizes[lid] / 1024:8.1f} KiB",
                flush=True,
            )

        results["workloads"].append(wl_entry)

    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    # Compute geomeans across all / Small / Large
    def ratio_gm(tier_filter: set[str] | None, num_id: str, den_id: str) -> float:
        ratios = []
        for w in results["workloads"]:
            if tier_filter and w["tier"] not in tier_filter:
                continue
            r = w["results"]
            if num_id in r and den_id in r and r[den_id]["median_ms"] > 0:
                ratios.append(r[num_id]["median_ms"] / r[den_id]["median_ms"])
        return geomean(ratios)

    lines = [
        "# Linker Benchmark Results: `dewlink` vs `mold v3.1.0` vs `ld.lld` vs `ld.bfd`",
        "",
        f"- **CPU**: `{results['meta']['cpu']}` ({results['meta']['cpus']} logical CPUs)",
        f"- **Runs**: `{args.runs}` timed runs per linker (rotated order, `{args.warmup}` warmups); peak RSS via `scripts/measure_process.c`.",
        "- **Methodology**: Every linker links the **exact same pre-compiled ELF64 `.o` files** (`-static -nostdlib -e _start` vs `dewlink --os none --target x86_64`) and every produced executable is executed and verified before timing.",
        "",
        "## Linker Versions",
        "",
    ]
    for lk in linkers:
        lines.append(f"- **{lk['label']}**: `{lk['version']}`")
    lines.extend([
        "",
        "## Geometric Mean Ratio (`dewlink` / competitor, lower means `dewlink` is faster)",
        "",
        "| Scope | vs `mold 3.1.0` | vs `mold (1T)` | vs `ld.lld` | vs `ld.lld (1T)` | vs `GNU ld.bfd` |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ])
    for scope_lbl, tf in [("All workloads", None), ("Small", {"Small"}), ("Medium & Large", {"Medium", "Large"})]:
        cols = []
        for cid in ("mold", "mold_1t", "lld", "lld_1t", "ld_bfd"):
            g = ratio_gm(tf, "dewlink", cid)
            cols.append(f"{g:.2f}×" if g > 0 else "—")
        lines.append(f"| **{scope_lbl}** | " + " | ".join(cols) + " |")

    lines.extend([
        "",
        "## Wall Time by Workload (Median ms)",
        "",
        "| Tier | Workload | Objects | Input Size | `dewlink` | `mold 3.1.0` | `mold (1T)` | `ld.lld` | `ld.lld (1T)` | `ld.bfd` | `dewlink` / `mold` | `dewlink` / `lld` |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for w in results["workloads"]:
        r = w["results"]
        in_str = f"{w['input_bytes'] / 1024:.1f} KiB" if w["input_bytes"] < 1024 * 1024 else f"{w['input_bytes'] / (1024 * 1024):.2f} MiB"
        fmt_ms = lambda lid: f"{r[lid]['median_ms']:.2f} ms" if lid in r else "—"
        dm = f"{r['dewlink']['median_ms'] / r['mold']['median_ms']:.2f}×" if ("dewlink" in r and "mold" in r) else "—"
        dl = f"{r['dewlink']['median_ms'] / r['lld']['median_ms']:.2f}×" if ("dewlink" in r and "lld" in r) else "—"
        lines.append(
            f"| {w['tier']} | `{w['id']}` | {w['obj_count']} | {in_str} | "
            f"{fmt_ms('dewlink')} | {fmt_ms('mold')} | {fmt_ms('mold_1t')} | "
            f"{fmt_ms('lld')} | {fmt_ms('lld_1t')} | {fmt_ms('ld_bfd')} | {dm} | {dl} |"
        )

    lines.extend([
        "",
        "## Peak RSS (MiB) & Output Binary Size (KiB)",
        "",
        "| Workload | `dewlink` RSS / Out | `mold 3.1.0` RSS / Out | `ld.lld` RSS / Out | `ld.bfd` RSS / Out |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for w in results["workloads"]:
        r = w["results"]
        def fmt_ro(lid: str) -> str:
            if lid not in r:
                return "—"
            rss = f"{r[lid]['rss_kib'] / 1024:.1f} MiB" if r[lid].get("rss_kib") is not None else "n/a"
            out_kb = r[lid]["output_bytes"] / 1024.0
            out_s = f"{out_kb:.1f} KiB" if out_kb < 1024.0 else f"{out_kb / 1024.0:.2f} MiB"
            return f"{rss} / {out_s}"
        lines.append(f"| `{w['id']}` | {fmt_ro('dewlink')} | {fmt_ro('mold')} | {fmt_ro('lld')} | {fmt_ro('ld_bfd')} |")

    if not args.no_report:
        args.out_md.parent.mkdir(parents=True, exist_ok=True)
        args.out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nSaved {args.out_json} and {args.out_md}", flush=True)
    else:
        print(f"\nSaved {args.out_json}", flush=True)


if __name__ == "__main__":
    main()
