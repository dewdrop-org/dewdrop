#!/usr/bin/env python3
"""Compare labeled Dew compilers on two frozen name-resolution workloads."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import shutil
import statistics
import subprocess
import tempfile

from benchmark_retained_tapes import MEASUREMENT, ROOT, build_monitor, cpu_model


TARGETS = ("x86_64", "wasm32-wasi")
WORKLOADS = ("pinned-self-host", "name-heavy")
ROUTINE_COUNT = 3072
BOOTSTRAP_SAMPLES = 2000
BODY = """pub fn name_case_{index:06d}(input:U32)->U32 {{
    let biased=input + {constant}u32;
    let shifted=biased << 3;
    let packed=shifted ^ biased;
    let low_byte=packed & 255u32;
    let mixed=packed + low_byte;
    let spread=(mixed << 1) ^ shifted;
    let capped=spread & 65535u32;
    let checksum=(capped + mixed) ^ biased;
    checksum + (capped ^ low_byte) + (shifted & 7u32)
}}
"""


def file_evidence(path):
    with path.open("rb") as content:
        return {
            "bytes": os.fstat(content.fileno()).st_size,
            "sha256": hashlib.file_digest(content, "sha256").hexdigest(),
        }


def file_stamp(path):
    state = path.stat()
    return (state.st_dev, state.st_ino, state.st_size, state.st_mtime_ns, state.st_ctime_ns)


def ensure_stable(stamps):
    for path, original in stamps.items():
        if file_stamp(path) != original:
            raise RuntimeError(f"benchmark input changed during the run: {path}")


def source_sets(root, scratch):
    manifest = root / "self_host" / "sources.txt"
    entries = [line.strip() for line in manifest.read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith("#")]
    if not entries or Path(entries[-1]).name != "main.dew" or len(set(entries)) != len(entries):
        raise ValueError(f"unexpected self-host source manifest: {manifest}")
    sources = [Path("self_host") / entry for entry in entries]
    for source in sources:
        if source.is_absolute() or not (root / source).resolve(strict=True).is_relative_to(root):
            raise ValueError(f"manifest entry is outside the frozen source root: {source}")
    synthetic = scratch / "name-heavy.dew"
    with synthetic.open("w", encoding="ascii", newline="\n") as output:
        for index in range(ROUTINE_COUNT):
            output.write(BODY.format(index=index, constant=index % 251 + 1))
    return manifest, {"pinned-self-host": sources, "name-heavy": [synthetic]}


def blocks(labels, count, rng):
    """Randomize each cycle and rotate it to balance compiler positions."""
    for start in range(0, count, len(labels)):
        order = list(labels)
        rng.shuffle(order)
        for offset in range(min(len(order), count - start)):
            yield order[offset:] + order[:offset]


def run_compiler(monitor, compiler, sources, target, root, cpu, output):
    command = [
        "taskset", "--cpu-list", str(cpu), str(monitor), str(compiler), f"-Dtarget={target}", *sources,
    ]
    with output.open("wb") as stdout:
        result = subprocess.run(command, cwd=root, stdout=stdout, stderr=subprocess.PIPE)
    measured = MEASUREMENT.search(result.stderr)
    if result.returncode or measured is None:
        raise RuntimeError(f"{compiler} ({target}) exited with status {result.returncode}: {result.stderr!r}")
    elapsed, rss = map(int, measured.groups())
    if elapsed == 0:
        raise RuntimeError(f"measurement clock returned zero elapsed time for {compiler} ({target})")
    artifact = file_evidence(output)
    if artifact["bytes"] == 0:
        raise RuntimeError(f"{compiler} ({target}) emitted an empty artifact")
    run = {"wall_ns": elapsed, "peak_rss_bytes": rss, "artifact": artifact}
    if diagnostic := result.stderr[:measured.start()]:
        run["stderr"] = diagnostic.decode(errors="replace")
    return run


def median_estimate(values, rng):
    """Report the estimate and a percentile interval resampling complete pairs."""
    estimate = {"median": statistics.median(values), "bootstrap_95": None}
    if len(values) >= 3:
        bootstrap = sorted(
            statistics.median(rng.choices(values, k=len(values))) for _ in range(BOOTSTRAP_SAMPLES)
        )
        lower = BOOTSTRAP_SAMPLES * 25 // 1000
        upper = BOOTSTRAP_SAMPLES * 975 // 1000
        estimate["bootstrap_95"] = [bootstrap[lower], bootstrap[upper]]
    return estimate


def summarize(labels, warmups, samples, rng):
    reference = labels[0]
    summary = {}
    for label in labels:
        timed = [block["runs"][label] for block in samples]
        observed = [block["runs"][label] for block in (*warmups, *samples)]
        artifacts = {
            (run["artifact"]["sha256"], run["artifact"]["bytes"])
            for run in observed
        }
        rss = [run["peak_rss_bytes"] for run in timed]
        summary[label] = {
            "median_wall_ns": statistics.median(run["wall_ns"] for run in timed),
            "median_peak_rss_bytes": statistics.median(rss),
            "max_peak_rss_bytes": max(rss),
            "artifacts": [{"sha256": digest, "bytes": size} for digest, size in sorted(artifacts)],
            "repeat_nondeterminism": len(artifacts) > 1,
        }
    first = summary[reference]
    for label in labels[1:]:
        other = summary[label]
        elapsed = [(block["runs"][reference]["wall_ns"], block["runs"][label]["wall_ns"]) for block in samples]
        other["paired_wall_ns"] = median_estimate([candidate - base for base, candidate in elapsed], rng)
        other["paired_percent"] = median_estimate([(candidate / base - 1) * 100 for base, candidate in elapsed], rng)
        if first["repeat_nondeterminism"] or other["repeat_nondeterminism"]:
            other["output_vs_reference"] = "undetermined"
        elif first["artifacts"] == other["artifacts"]:
            other["output_vs_reference"] = "byte_identical"
        else:
            other["output_vs_reference"] = "different"
    return summary


def print_cell(cell, reference):
    print(f"{cell['workload']}/{cell['target']}", flush=True)
    for label, result in cell["summary"].items():
        details = []
        if label != reference:
            relative = result["paired_percent"]
            details.append(f"{relative['median']:+.2f}% paired")
            if interval := relative["bootstrap_95"]:
                details.append(f"95% bootstrap interval {interval[0]:+.2f}% to {interval[1]:+.2f}%")
            details.append(f"output {result['output_vs_reference']}")
        if result["repeat_nondeterminism"]:
            details.append("repeat output mismatch")
        suffix = f" ({', '.join(details)})" if details else ""
        print(
            f"  {label}: {result['median_wall_ns'] / 1e6:.3f} ms, "
            f"{result['median_peak_rss_bytes'] / 1024:.0f} KiB median peak RSS{suffix}",
            flush=True,
        )
        for artifact in result["artifacts"]:
            print(f"    {artifact['bytes']} bytes, SHA-256 {artifact['sha256']}", flush=True)


def benchmark(args, root, compilers, cpu, workloads, targets):
    order_rng = random.Random(args.seed)
    interval_rng = random.Random(args.seed)
    labels = list(compilers)
    with tempfile.TemporaryDirectory(prefix="dewdrop-name-resolution-") as temporary:
        scratch = Path(temporary)
        monitor = scratch / "measure-process"
        output = scratch / "compiler-output"
        build_monitor(monitor, args.cc)
        manifest, sources = source_sets(root, scratch)
        tracked = {
            *compilers.values(),
            manifest,
            monitor,
            ROOT / "scripts" / "measure_process.c",
            *(root / source for files in sources.values() for source in files),
        }
        if args.json and args.json.resolve() in {path.resolve() for path in tracked}:
            raise ValueError("the JSON report would overwrite a benchmark input")
        stamps = {path: file_stamp(path) for path in tracked}
        evidence = {path: file_evidence(path) for path in tracked}
        report = {
            "schema": 1,
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "source_root": str(root),
            "source_manifest": evidence[manifest],
            "monitor_source": evidence[ROOT / "scripts" / "measure_process.c"],
            "monitor_binary": evidence[monitor],
            "compilers": {label: {"path": str(path), **evidence[path]} for label, path in compilers.items()},
            "reference": labels[0],
            "cpu": cpu,
            "cpu_model": cpu_model(),
            "platform": platform.platform(),
            "seed": args.seed,
            "samples_per_cell": args.samples,
            "warmups_per_cell": args.warmups,
            "bootstrap_samples": BOOTSTRAP_SAMPLES,
            "synthetic_routines": ROUTINE_COUNT,
            "sources": {
                name: [{"argument": str(file), **evidence[root / file]} for file in sources[name]]
                for name in workloads
            },
            "cells": [],
        }
        for workload in workloads:
            for target in targets:
                cell = {"workload": workload, "target": target}
                for phase, count in (("warmups", args.warmups), ("samples", args.samples)):
                    cell[phase] = []
                    for number, order in enumerate(blocks(labels, count, order_rng), start=1):
                        ensure_stable(stamps)
                        runs = {
                            label: run_compiler(monitor, compilers[label], sources[workload], target, root, cpu, output)
                            for label in order
                        }
                        cell[phase].append({"block": number, "order": order, "runs": runs})
                cell["summary"] = summarize(labels, cell["warmups"], cell["samples"], interval_rng)
                report["cells"].append(cell)
                print_cell(cell, labels[0])
        ensure_stable(stamps)
        if any(file_evidence(path) != initial for path, initial in evidence.items()):
            raise RuntimeError("an input file's content changed during the run")
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compilers", nargs="+", metavar="LABEL=PATH", help="first label is the reference")
    parser.add_argument("--source-root", type=Path, required=True, help="frozen tree with self_host/sources.txt")
    parser.add_argument("--cpu", type=int, help="CPU to pin, default is the first available CPU")
    parser.add_argument("--samples", type=int, default=17)
    parser.add_argument("--warmups", type=int, default=3)
    parser.add_argument("--seed", type=int, default=77103)
    parser.add_argument("--workload", choices=WORKLOADS, action="append")
    parser.add_argument("--target", choices=TARGETS, action="append")
    parser.add_argument("--cc", default=os.environ.get("CC", "cc"))
    parser.add_argument("--json", type=Path, help="optional complete report path")
    args = parser.parse_args()
    if len(args.compilers) < 2 or args.samples < 1 or args.warmups < 0:
        parser.error("supply at least two compilers, positive samples and nonnegative warmups")
    if not hasattr(os, "sched_getaffinity") or not shutil.which("taskset"):
        parser.error("CPU pinning requires Linux affinity support and taskset")
    allowed = os.sched_getaffinity(0)
    cpu = args.cpu if args.cpu is not None else min(allowed)
    if cpu not in allowed:
        parser.error(f"CPU {cpu} is outside the current process affinity mask")
    compilers = {}
    for entry in args.compilers:
        label, delimiter, name = entry.partition("=")
        if not label or not delimiter or not name or label in compilers:
            parser.error(f"expected a unique LABEL=PATH compiler argument, got {entry!r}")
        path = Path(name).resolve()
        if not path.is_file() or not os.access(path, os.X_OK):
            parser.error(f"compiler is not an executable file: {path}")
        compilers[label] = path
    try:
        report = benchmark(
            args, args.source_root.resolve(strict=True), compilers, cpu,
            tuple(dict.fromkeys(args.workload or WORKLOADS)), tuple(dict.fromkeys(args.target or TARGETS)),
        )
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"benchmark failed: {error}\n")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return int(any(
        version["repeat_nondeterminism"]
        for cell in report["cells"]
        for version in cell["summary"].values()
    ))


if __name__ == "__main__":
    raise SystemExit(main())
