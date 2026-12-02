"""Compile probe objects and link cross-platform self-host artifacts in parallel."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys

from self_host_matrix import EXECUTION_PROBES, HOST_PLATFORMS, SELF_HOST_NATIVE_TARGETS


ROOT = Path(__file__).resolve().parents[1]


def run(command, **kwargs):
    subprocess.run(command, cwd=ROOT, check=True, **kwargs)


def stage_platform(compiler, platform, probe_dir, fixtures_dir, artifacts_dir):
    arch = platform.split("-", 1)[1]
    suffix = ".exe" if platform.startswith("windows-") else ".objects" if platform.startswith("macos-") else ""
    link_options = ("--emit-macos-objects",) if platform.startswith("macos-") else ()
    platform_dir = artifacts_dir / platform
    platform_dir.mkdir(parents=True, exist_ok=True)
    run((
        sys.executable, ROOT / "scripts" / "build_self_host.py",
        platform, platform_dir / f"dewdrop{suffix}",
        "--dew-compiler", compiler, *link_options,
    ))
    run((
        sys.executable, ROOT / "scripts" / "link_native.py",
        platform, probe_dir / f"probe.{arch}.o", platform_dir / f"probe{suffix}",
        *link_options,
    ))
    for name in EXECUTION_PROBES:
        run((
            sys.executable, ROOT / "scripts" / "link_native.py",
            platform, fixtures_dir / f"{name}.{arch}.o", platform_dir / f"{name}{suffix}",
            *link_options,
        ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True, help="self-hosted Dew compiler binary")
    parser.add_argument("--fixtures", type=Path, required=True, help="directory containing compiled probe objects")
    parser.add_argument("--artifacts", type=Path, required=True, help="output artifacts directory")
    parser.add_argument("--probe-dir", type=Path, default=ROOT / "build", help="directory for probe.<arch>.o")
    parser.add_argument("--jobs", type=int, default=max(1, os.cpu_count() or 4))
    args = parser.parse_args()

    compiler = args.compiler.resolve()
    fixtures_dir = args.fixtures.resolve()
    artifacts_dir = args.artifacts.resolve()
    probe_dir = args.probe_dir.resolve()
    probe_dir.mkdir(parents=True, exist_ok=True)

    probe_source = ROOT / "fixtures" / "self-host-native.dew"

    def build_probe(target):
        output = probe_dir / f"probe.{target}.o"
        with probe_source.open("rb") as source_file, output.open("wb") as stream:
            run((compiler, f"-Dtarget={target}"), stdin=source_file, stdout=stream)

    with ThreadPoolExecutor(max_workers=min(len(SELF_HOST_NATIVE_TARGETS), args.jobs)) as pool:
        for future in [pool.submit(build_probe, target) for target in SELF_HOST_NATIVE_TARGETS]:
            future.result()

    with ThreadPoolExecutor(max_workers=min(len(HOST_PLATFORMS), args.jobs)) as pool:
        futures = [
            (platform, pool.submit(stage_platform, compiler, platform, probe_dir, fixtures_dir, artifacts_dir))
            for platform in HOST_PLATFORMS
        ]
        for _, future in futures:
            future.result()


if __name__ == "__main__":
    main()
