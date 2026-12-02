"""Compile, run, and statistically analyze top-level Dew benchmarks (`bench "..." { ... }`)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform as py_platform
import random
import re
import shutil
import statistics
import struct
import subprocess
import sys
import tempfile

from link_native import FORMATS, global_functions, object_sections
from link_wasm import exports, sections
from self_host_matrix import native_host_arch, native_host_os
from test_dew import default_compiler, tool_environment

ROOT = Path(__file__).resolve().parents[1]


def bench_project_sources(directory: Path):
    root = next((p for p in (directory, *directory.parents) if (p / "dew.json").is_file()), directory)
    candidates = []
    source = root / "src"
    if source.is_dir():
        candidates.extend(source.rglob("*.dew"))
    else:
        candidates.extend(root.glob("*.dew"))
    for extra in ("benches", "tests"):
        folder = root / extra
        if folder.is_dir():
            candidates.extend(folder.rglob("*.dew"))
    files = sorted({p.relative_to(root) for p in candidates if p.is_file()})
    if not files:
        raise ValueError(f"no Dew sources found in {root}, or supply source paths explicitly")
    return root, files


def bench_cases(data: bytes, target_platform: str | None):
    if target_platform is None:
        export_section = next((payload for tag, payload in sections(data) if tag == 7), b"\0")
        names = (name for name, kind, _ in exports(export_section) if kind == 0)
    else:
        names = global_functions(object_sections(data, FORMATS[target_platform][0]))
    cases = []
    for name in names:
        match = re.fullmatch(r"(?:dw_)?\.bench\.([0-9a-f]{8})\.((?:[0-9a-f]{2})*)", name)
        if match:
            offset, label = match.groups()
            description = bytes.fromhex(label).decode("utf-8", errors="backslashreplace")
            cases.append((offset, name, description))
    return sorted(cases)


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] * (hi - k) + sorted_vals[hi] * (k - lo)


def summarize_samples(ns_per_op: list[float]) -> dict[str, float]:
    ordered = sorted(ns_per_op)
    med = statistics.median(ordered)
    mad = statistics.median([abs(x - med) for x in ordered])
    mean = statistics.fmean(ordered)
    p95 = percentile(ordered, 0.95)
    iqr = percentile(ordered, 0.75) - percentile(ordered, 0.25)
    ops_per_sec = (1_000_000_000.0 / med) if med > 0.0 else float("inf")
    return {
        "median_ns": med,
        "mad_ns": mad,
        "mean_ns": mean,
        "min_ns": ordered[0],
        "p95_ns": p95,
        "max_ns": ordered[-1],
        "iqr_ns": iqr,
        "ops_per_sec": ops_per_sec,
    }


def mann_whitney_u_pvalue(a: list[float], b: list[float]) -> float:
    """Two-sided Mann-Whitney U p-value (normal approximation with tie correction)."""
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0:
        return 1.0
    combined = [(v, 0) for v in a] + [(v, 1) for v in b]
    combined.sort(key=lambda item: item[0])
    n = n1 + n2
    rank_sum_a = 0.0
    tie_term = 0.0
    i = 0
    while i < n:
        j = i
        while j + 1 < n and combined[j + 1][0] == combined[i][0]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        count = j - i + 1
        if count > 1:
            tie_term += count * (count * count - 1)
        for k in range(i, j + 1):
            if combined[k][1] == 0:
                rank_sum_a += avg_rank
        i = j + 1
    u1 = rank_sum_a - n1 * (n1 + 1) / 2.0
    u2 = n1 * n2 - u1
    u = min(u1, u2)
    mean_u = n1 * n2 / 2.0
    denom = n * (n - 1)
    if denom == 0:
        return 1.0
    var_u = (n1 * n2 / 12.0) * ((n + 1.0) - tie_term / denom)
    if var_u <= 0.0:
        return 1.0
    z = abs(u - mean_u) / math.sqrt(var_u)
    return math.erfc(z / math.sqrt(2.0))


def bootstrap_median_pct_ci(base: list[float], curr: list[float], resamples: int = 2000) -> tuple[float, float, float]:
    """Return (pct_delta, ci_low_pct, ci_high_pct) of median(curr)/median(base) - 1."""
    base_med = statistics.median(base)
    curr_med = statistics.median(curr)
    if base_med <= 0.0:
        return 0.0, 0.0, 0.0
    delta_pct = (curr_med / base_med - 1.0) * 100.0
    rng = random.Random(0xDEADBEEF)
    nb, nc = len(base), len(curr)
    ratios = []
    for _ in range(resamples):
        sb = [base[rng.randrange(nb)] for _ in range(nb)]
        sc = [curr[rng.randrange(nc)] for _ in range(nc)]
        mb = statistics.median(sb)
        mc = statistics.median(sc)
        if mb > 0.0:
            ratios.append((mc / mb - 1.0) * 100.0)
    ratios.sort()
    return delta_pct, percentile(ratios, 0.025), percentile(ratios, 0.975)


def format_ns(ns: float) -> str:
    if ns < 1_000.0:
        return f"{ns:6.2f} ns" if ns < 100.0 else f"{ns:6.1f} ns"
    if ns < 1_000_000.0:
        return f"{ns / 1_000.0:6.2f} us"
    if ns < 1_000_000_000.0:
        return f"{ns / 1_000_000.0:6.2f} ms"
    return f"{ns / 1_000_000_000.0:6.2f} s "


def format_ops(ops: float) -> str:
    if not math.isfinite(ops):
        return "inf"
    if ops >= 1_000_000_000.0:
        return f"{ops / 1_000_000_000.0:5.2f} G/s"
    if ops >= 1_000_000.0:
        return f"{ops / 1_000_000.0:5.2f} M/s"
    if ops >= 1_000.0:
        return f"{ops / 1_000.0:5.2f} K/s"
    return f"{ops:5.1f} /s "


def format_bytes(count: int) -> str:
    if count < 1024:
        return f"{count} B"
    if count < 1024 * 1024:
        return f"{count / 1024.0:.1f} KiB"
    return f"{count / (1024.0 * 1024.0):.2f} MiB"


def build_measure_helper(work: Path, env: dict[str, str]) -> Path | None:
    src = ROOT / "scripts" / "measure_process.c"
    cc = shutil.which("clang", path=env.get("PATH")) or shutil.which("cc", path=env.get("PATH")) or shutil.which("gcc", path=env.get("PATH"))
    if not src.is_file() or not cc:
        return None
    helper = work / "measure_process"
    res = subprocess.run((cc, "-O2", str(src), "-o", str(helper)), capture_output=True)
    return helper if res.returncode == 0 else None


def run_with_rusage(command: tuple, cwd: Path, env: dict[str, str], measure_helper: Path | None = None) -> tuple[int, bytes, bytes, int]:
    """Run command capturing stdout, stderr, returncode, and true peak RSS in bytes."""
    if measure_helper is not None:
        res = subprocess.run((str(measure_helper), *command), cwd=cwd, env=env, capture_output=True)
        rss_bytes = 0
        cleaned_err = []
        for line in res.stderr.splitlines(keepends=True):
            m = re.fullmatch(rb"measured (\d+) (\d+)\r?\n?", line)
            if m:
                rss_bytes = int(m.group(2))
            else:
                cleaned_err.append(line)
        return res.returncode, res.stdout, b"".join(cleaned_err), rss_bytes
    proc = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if hasattr(os, "wait4"):
        out_fd, err_fd = proc.stdout, proc.stderr
        assert out_fd is not None and err_fd is not None
        stdout_data = out_fd.read()
        stderr_data = err_fd.read()
        out_fd.close()
        err_fd.close()
        _, status, rusage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        rss_bytes = int(rusage.ru_maxrss * (1 if sys.platform == "darwin" else 1024))
        return proc.returncode, stdout_data, stderr_data, rss_bytes
    stdout_data, stderr_data = proc.communicate()
    return proc.returncode or 0, stdout_data, stderr_data, 0


def parse_bench_line(stdout: bytes) -> tuple[int, int, list[int]]:
    for line in stdout.decode("utf-8", errors="replace").splitlines():
        if line.startswith("DEW_BENCH "):
            fields = line.split()
            if len(fields) >= 4:
                iters = int(fields[1])
                root_bytes = int(fields[2])
                raw_samples = [int(x) for x in fields[3:]]
                return iters, root_bytes, raw_samples
    raise ValueError(f"benchmark process did not emit a DEW_BENCH measurement line (stdout={stdout!r})")


def resolve_runner(defines: dict[str, str]):
    if defines.get("target") == "wasm-wasi":
        defines["target"] = "wasm32-wasi"
    host_arch = native_host_arch()
    host_os = native_host_os()
    default_target = "wasm32-wasi" if defines.get("runtime") in ("wasmtime", "slipstream") else host_arch
    target = defines.setdefault("target", default_target).removesuffix("-fp16")
    runtime = defines.setdefault("runtime", "wasmtime" if target == "wasm32-wasi" else "native")

    if runtime in ("wasmtime", "slipstream"):
        if target != "wasm32-wasi":
            raise ValueError(f"-Druntime={runtime} requires a wasm32-wasi target")
        return None, runtime, target, ()
    if runtime in ("native", "qemu"):
        target_platform = f"{host_os}-{target}"
        if target_platform not in FORMATS:
            raise ValueError(f"unsupported benchmark platform {target_platform!r}")
        if target == host_arch and runtime == "native":
            return target_platform, "native", target, ()
        if host_os == "linux" and target in ("aarch64", "riscv64"):
            qemu = shutil.which(f"qemu-{target}") or shutil.which(f"qemu-{target}-static")
            if not qemu:
                raise ValueError(f"cross-benchmarking {target} requires qemu-{target} or qemu-{target}-static")
            launcher = (qemu, "-cpu", "rv64,v=true,vext_spec=v1.0,vlen=128,elen=64") if target == "riscv64" else (qemu,)
            return target_platform, f"qemu-{target}", target, launcher
        raise ValueError(f"cannot execute {target_platform} benchmarks on {host_os}-{host_arch}")
    raise ValueError(f"unknown bench runtime {runtime!r}, expected native, qemu, wasmtime, or slipstream")


def run_benchmarks(args) -> int:
    defines: dict[str, str] = {}
    for define in args.defines:
        name, sep, value = define.partition("=")
        if not sep:
            raise ValueError(f"expected -Dname=value, got -D{define}")
        if name in defines:
            raise ValueError(f"duplicate feature: {name}")
        defines[name] = value

    target_platform, runner_label, target, launcher = resolve_runner(defines)
    compiler = args.compiler.resolve(strict=True)
    lockfile = args.lockfile.resolve() if args.lockfile else None
    project, sources = (Path.cwd(), args.sources) if args.sources else bench_project_sources(Path.cwd())
    env = tool_environment()
    options = [f"-D{name}={value}" for name, value in defines.items()]
    bench_config = f"{args.samples},{args.sample_ms},{args.warmup_ms}"

    baseline_map: dict[str, dict] = {}
    if args.compare:
        baseline_data = json.loads(args.compare.read_text(encoding="utf-8"))
        for entry in baseline_data.get("benchmarks", []):
            baseline_map[entry["name"]] = entry

    with tempfile.TemporaryDirectory(prefix="dewdrop-bench-") as directory:
        work = Path(directory)
        artifact = work / "benches"
        with artifact.open("wb") as output:
            subprocess.run((compiler, "--bench", *options, *sources), cwd=project, stdout=output, check=True)
        cases = bench_cases(artifact.read_bytes(), target_platform)
        if args.filter:
            needle = args.filter.lower()
            cases = [c for c in cases if needle in c[2].lower()]

        if args.list:
            for _, _, desc in cases:
                print(desc)
            return 0

        if not cases:
            print("No matching Dew benchmarks found.")
            return 0

        linker = [sys.executable]
        if target_platform is None:
            linker.append(str(ROOT / "scripts" / "link_wasm.py"))
            executable = work / "bench.wasm"
            if runner_label == "slipstream":
                command = (env.get("DEW_SLIPSTREAM", "slip"), "run", "--dir=.=.", str(executable))
            else:
                command = ("wasmtime", "run", "-W", "multi-memory=y", "--dir=.", str(executable))
        else:
            linker.extend((str(ROOT / "scripts" / "link_native.py"), target_platform))
            executable = work / ("bench.exe" if target_platform.startswith("windows-") else "bench")
            command = (*launcher, str(executable))
        linker.extend((str(artifact), str(executable), "--runtime-dew", str(compiler), "--bench-config", bench_config))
        if lockfile:
            linker.extend(("--lockfile", str(lockfile)))

        measure_helper = build_measure_helper(work, env)
        results = []
        target_desc = target_platform or "wasm32-wasi"
        if not args.json:
            print(
                f"Dew benchmarks (target={target_desc}, runner={runner_label}, "
                f"samples={args.samples}, sample={args.sample_ms}ms, warmup={args.warmup_ms}ms)\n",
                flush=True,
            )
            name_width = max(20, min(42, max(len(c[2]) for c in cases) + 2))
            hdr = (
                f"{'Benchmark':<{name_width}} {'Median':>10} {'+/- MAD':>11} "
                f"{'Min .. p95':>21} {'Ops/s':>10} {'Root/op':>8} {'Peak RSS':>9}"
            )
            if args.compare:
                hdr += "  Change vs baseline"
            print(hdr, flush=True)
            print("-" * len(hdr), flush=True)

        for _, symbol, description in cases:
            subprocess.run((*linker, "--bench-entry", symbol), cwd=project, env=env, check=True)
            rc, stdout_data, stderr_data, rss_bytes = run_with_rusage(command, project, env, measure_helper)
            if rc != 0:
                sys.stderr.buffer.write(stderr_data)
                sys.stderr.buffer.flush()
                raise RuntimeError(f"benchmark {description!r} failed with exit code {rc}")
            iters, root_bytes, raw_samples = parse_bench_line(stdout_data)
            ns_per_op = [s / iters for s in raw_samples]
            stats = summarize_samples(ns_per_op)
            record = {
                "name": description,
                "iters": iters,
                "root_bytes_per_op": root_bytes,
                "peak_rss_bytes": rss_bytes,
                "samples_ns_per_op": ns_per_op,
                **stats,
            }

            cmp_text = ""
            if args.compare and description in baseline_map:
                base_samples = baseline_map[description].get("samples_ns_per_op", [])
                if base_samples:
                    delta_pct, ci_lo, ci_hi = bootstrap_median_pct_ci(base_samples, ns_per_op)
                    pval = mann_whitney_u_pvalue(base_samples, ns_per_op)
                    if pval < 0.05 and ci_hi < 0.0:
                        verdict = "faster"
                    elif pval < 0.05 and ci_lo > 0.0:
                        verdict = "slower"
                    else:
                        verdict = "no change"
                    record["comparison"] = {
                        "delta_pct": delta_pct,
                        "ci95_low_pct": ci_lo,
                        "ci95_high_pct": ci_hi,
                        "p_value": pval,
                        "verdict": verdict,
                    }
                    p_str = "p<0.001" if pval < 0.001 else f"p={pval:.3f}"
                    sign = "+" if delta_pct > 0 else ""
                    cmp_text = f"  {sign}{delta_pct:.1f}% [{ci_lo:+.1f}%, {ci_hi:+.1f}%] ({p_str}, {verdict})"
            elif args.compare:
                cmp_text = "  (new)"

            results.append(record)
            if not args.json:
                label = description if len(description) <= name_width - 1 else description[: name_width - 2] + "…"
                min_p95 = f"{format_ns(stats['min_ns']).strip()} .. {format_ns(stats['p95_ns']).strip()}"
                print(
                    f"{label:<{name_width}} {format_ns(stats['median_ns']):>10} "
                    f"{'+/- ' + format_ns(stats['mad_ns']).strip():>11} "
                    f"{min_p95:>21} {format_ops(stats['ops_per_sec']):>10} "
                    f"{format_bytes(root_bytes):>8} {format_bytes(rss_bytes):>9}{cmp_text}",
                    flush=True,
                )

    payload = {
        "schema": "dew-bench-v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": target_platform or "wasm32-wasi",
        "runner": runner_label,
        "host": f"{py_platform.system().lower()}-{py_platform.machine().lower()}",
        "config": {"samples": args.samples, "sample_ms": args.sample_ms, "warmup_ms": args.warmup_ms},
        "benchmarks": results,
    }
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if not args.json:
            print(f"\nSaved baseline to {args.save}")
    if args.json:
        print(json.dumps(payload, indent=2))
    return 0


def main(argv=None, *, prog=None):
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("sources", nargs="*", type=Path,
                        help="source files (default: discover sources in the current project)")
    parser.add_argument("-k", "--filter", help="only run benchmarks matching this substring")
    parser.add_argument("--samples", type=int, default=25, help="timed samples per benchmark (default: 25, max: 256)")
    parser.add_argument("--sample-ms", type=int, default=15, help="target duration per sample in ms (default: 15)")
    parser.add_argument("--warmup-ms", type=int, default=20, help="warmup & calibration duration in ms (default: 20)")
    parser.add_argument("--save", type=Path, metavar="FILE", help="save benchmark results and samples as a JSON baseline")
    parser.add_argument("--compare", type=Path, metavar="FILE", help="compare against a saved JSON baseline")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON output")
    parser.add_argument("--list", action="store_true", help="list discovered benchmarks without running them")
    parser.add_argument("-D", dest="defines", action="append", default=[], metavar="NAME=VALUE",
                        help="set a feature or target (e.g. -Dtarget=riscv64, -Dtarget=wasm32-wasi)")
    parser.add_argument("--compiler", type=Path, default=default_compiler())
    parser.add_argument("--lockfile", type=Path)
    args = parser.parse_intermixed_args(argv)
    if args.samples < 1 or args.samples > 256:
        parser.error("--samples must be between 1 and 256")
    if args.sample_ms < 1 or args.warmup_ms < 1:
        parser.error("--sample-ms and --warmup-ms must be positive")
    try:
        return run_benchmarks(args)
    except subprocess.CalledProcessError as error:
        return error.returncode if error.returncode > 0 else 1
    except (OSError, ValueError, KeyError, RuntimeError, struct.error) as error:
        parser.exit(1, f"dew bench: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
