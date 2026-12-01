"""Measure scoped task overhead and the crossover for two independent kernels."""

import argparse
import json
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

from benchmark_retained_tapes import MEASUREMENT, build_monitor, cpu_model
from check_scoped_tasks import ROOT, TIMEOUT, add_task_link_options, compile_source, native_link


KERNEL = """fn kernel(seed: U32) -> U32 {{
    var value = seed
    var i = 0u32
    while i < {steps} {{
        value = (value ^ i) * 1664525 + 1013904223
        i = i + 1
    }}
    value
}}

pub fn main() -> U32 {{
    var checksum = 0u32
    var seed = 0u32
    while seed < {rounds} {{
        {left}
        let right = kernel(seed + 1)
        checksum = checksum + {result} + right
        seed = seed + 1
    }}
    checksum & 255
}}
"""
CONFIGURATIONS = ("direct", "inline", "one_worker", "two_workers")


def sample(monitor, program, workers):
    environment = os.environ.copy()
    environment.update(DEW_TASK_WORKERS=str(workers), DEW_TASK_QUEUE="16")
    result = subprocess.run((monitor, program), env=environment, timeout=TIMEOUT, capture_output=True)
    measurement = MEASUREMENT.search(result.stderr)
    if measurement is None or result.stderr[:measurement.start()]:
        raise RuntimeError(f"benchmark process exited {result.returncode}: {result.stderr!r}")
    return result.returncode, tuple(map(int, measurement.groups()))


def benchmark(args, directory):
    monitor = directory / "measure-process"
    build_monitor(monitor, args.cc)
    report = {"cpu_model": cpu_model(), "samples": args.samples, "measurements": []}
    for steps in (0, 32, 256, 1024, 8192):
        rounds = 100_000 if steps == 0 else min(100_000, 32_000_000 // steps)
        programs = []
        for scoped in (False, True):
            name = "scoped" if scoped else "direct"
            source, obj, program = (directory / (name + extension) for extension in (".dew", ".o", ""))
            source.write_text(KERNEL.format(
                steps=steps, rounds=rounds,
                left="let left = spawn kernel(seed)" if scoped else "let left = kernel(seed)",
                result="join left" if scoped else "left",
            ))
            compile_source(args, source, obj)
            native_link(args, obj, program)
            programs.append(program)
        cases = list(zip((programs[0], programs[1], programs[1], programs[1]), (0, 0, 1, 2)))
        expected, _ = sample(monitor, *cases[0])
        measurements = [[] for _ in cases]
        for _ in range(args.samples):
            for (program, workers), readings in zip(cases, measurements):
                status, measurement = sample(monitor, program, workers)
                if status != expected:
                    raise AssertionError(f"checksum differs with {workers} workers at {steps} steps")
                readings.append(measurement)
        row = {"steps_per_kernel": steps, "pairs": rounds}
        for name, readings in zip(CONFIGURATIONS, measurements):
            row[name] = {
                "median_ns_per_pair": round(statistics.median(ns for ns, _ in readings) / rounds, 1),
                "peak_rss_bytes": max(rss for _, rss in readings),
            }
        report["measurements"].append(row)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--cc", default="cc")
    add_task_link_options(parser)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be positive")
    args.compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="dewdrop-task-benchmark-") as name:
        print(json.dumps(benchmark(args, Path(name)), indent=2))


if __name__ == "__main__":
    main()
