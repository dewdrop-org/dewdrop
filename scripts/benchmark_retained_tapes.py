"""Measure native Dew compiler scaling for modules with retained routine tapes."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
MEASUREMENT = re.compile(rb"\nmeasured (\d+) (\d+)\n$")
BODY = (
    "pub fn retained_{index:06d}(value:U32)->U32 {{ "
    "let shifted=value << 1; "
    "let mixed=(shifted + {constant}u32) ^ value; "
    "mixed + (value & 255u32) }}\n"
)


def cpu_model():
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()
    except OSError:
        pass
    return platform.processor()


def generate_module(path, count):
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for index in range(count):
            # Vary the literal without changing the routine's tape shape.
            stream.write(BODY.format(index=index, constant=index % 251 + 1))


def build_monitor(output, cc):
    subprocess.run(
        (cc, "-O2", "-Wall", "-Wextra", "-Werror", ROOT / "scripts" / "measure_process.c", "-o", output),
        check=True,
    )


def run_compiler(monitor, compiler, source, artifact, target, cpu):
    command = [str(monitor), str(compiler), f"-Dtarget={target}", str(source)]
    if cpu is not None:
        command = ["taskset", "--cpu-list", str(cpu), *command]
    with artifact.open("wb") as stdout:
        result = subprocess.run(command, stdout=stdout, stderr=subprocess.PIPE, cwd=ROOT, check=False)
    match = MEASUREMENT.search(result.stderr)
    if match is None:
        raise RuntimeError(f"measurement wrapper failed with status {result.returncode}: {result.stderr!r}")
    diagnostic = result.stderr[:match.start()]
    if result.returncode or diagnostic:
        raise RuntimeError(f"compiler failed with status {result.returncode}: {diagnostic!r}")
    elapsed_ns, peak_rss_bytes = map(int, match.groups())
    return elapsed_ns, peak_rss_bytes


def git_head():
    result = subprocess.run(
        ("git", "rev-parse", "HEAD"), cwd=ROOT, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def benchmark(compiler, counts, samples, warmups, target, cpu, cc, fixture_directory=None):
    if cpu is not None:
        if not hasattr(os, "sched_getaffinity") or cpu not in os.sched_getaffinity(0):
            raise ValueError(f"CPU {cpu} is not available in this process's affinity mask")
        if shutil.which("taskset") is None:
            raise RuntimeError("--cpu requires taskset")

    compiler = compiler.resolve()
    if not compiler.is_file():
        raise FileNotFoundError(compiler)
    compiler_digest = hashlib.sha256(compiler.read_bytes()).hexdigest()
    report = {
        "schema": 1,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": git_head(),
        "compiler": str(compiler),
        "compiler_sha256": compiler_digest,
        "target": target,
        "cpu": cpu,
        "cpu_model": cpu_model(),
        "platform": platform.platform(),
        "samples_per_count": samples,
        "warmups_per_count": warmups,
        "generator": {
            "description": "public input-dependent routines retained for emission",
            "body_template": BODY,
        },
        "measurements": [],
    }

    with tempfile.TemporaryDirectory(prefix="dewdrop-retained-tapes-") as temporary:
        scratch = Path(temporary)
        monitor = scratch / "measure-process"
        artifact = scratch / ("artifact.wasm" if target.startswith("wasm32-") else "artifact.o")
        build_monitor(monitor, cc)
        fixture_root = fixture_directory.resolve() if fixture_directory else scratch / "fixtures"
        fixture_root.mkdir(parents=True, exist_ok=True)
        for count in counts:
            source = fixture_root / f"retained-{count}.dew"
            generate_module(source, count)
            for _ in range(warmups):
                run_compiler(monitor, compiler, source, artifact, target, cpu)
            raw = []
            expected_digest = None
            output_bytes = None
            for sample in range(samples):
                elapsed_ns, peak_rss_bytes = run_compiler(
                    monitor, compiler, source, artifact, target, cpu
                )
                digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
                if expected_digest is None:
                    expected_digest = digest
                    output_bytes = artifact.stat().st_size
                elif digest != expected_digest or artifact.stat().st_size != output_bytes:
                    raise RuntimeError(f"nondeterministic artifact at {count} routines")
                raw.append(
                    {
                        "sample": sample + 1,
                        "wall_ns": elapsed_ns,
                        "peak_rss_bytes": peak_rss_bytes,
                    }
                )
            times = [item["wall_ns"] for item in raw]
            rss = [item["peak_rss_bytes"] for item in raw]
            report["measurements"].append(
                {
                    "routine_count": count,
                    "input_bytes": source.stat().st_size,
                    "output_bytes": output_bytes,
                    "output_sha256": expected_digest,
                    "median_wall_ns": int(statistics.median(times)),
                    "min_wall_ns": min(times),
                    "max_wall_ns": max(times),
                    "max_peak_rss_bytes": max(rss),
                    "raw_samples": raw,
                }
            )
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    return report


def parse_counts(value):
    try:
        counts = [int(item) for item in value.split(",")]
    except ValueError as error:
        raise argparse.ArgumentTypeError("counts must be comma-separated integers") from error
    if not counts or any(count < 0 for count in counts) or len(set(counts)) != len(counts):
        raise argparse.ArgumentTypeError("counts must be distinct non-negative integers")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--counts", type=parse_counts, default=parse_counts("0,256,512,1024,2048,4096,8192"))
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--target", choices=("wasm32-unknown", "wasm32-wasi", "x86_64", "aarch64"),
                        default="wasm32-unknown")
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--cc", default=os.environ.get("CC", "cc"))
    parser.add_argument("--fixture-directory", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.samples < 1 or args.warmups < 0:
        parser.error("--samples must be positive and --warmups must be non-negative")
    report = benchmark(
        args.compiler,
        args.counts,
        args.samples,
        args.warmups,
        args.target,
        args.cpu,
        args.cc,
        args.fixture_directory,
    )
    encoded = json.dumps(report, indent=2) + "\n"
    print(encoded, end="")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")


if __name__ == "__main__":
    main()
