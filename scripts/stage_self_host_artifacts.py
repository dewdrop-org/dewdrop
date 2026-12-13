"""Compile probe objects and link cross-platform self-host artifacts in parallel."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys

from check_desktop_runtime import STDLIB_SMOKE_NAME, STDLIB_SMOKE_SOURCES
from check_self_host_native import PACKAGE_CASE, fixture_profile, package_sources
from native_link import dewlink_command
from self_host_matrix import EXECUTION_PROBES, HOST_PLATFORMS, SELF_HOST_NATIVE_TARGETS, native_host_os


ROOT = Path(__file__).resolve().parents[1]


def run(command, **kwargs):
    subprocess.run(command, cwd=ROOT, check=True, **kwargs)


def stage_platform(compiler, platform, probe_dir, fixtures_dir, artifacts_dir):
    os_name, arch = platform.split("-", 1)
    suffix = ".exe" if platform.startswith("windows-") else ".objects" if platform.startswith("macos-") else ""
    link_options = ("--emit-macos-objects",) if platform.startswith("macos-") else ()
    platform_dir = artifacts_dir / platform
    platform_dir.mkdir(parents=True, exist_ok=True)
    run((
        sys.executable, ROOT / "scripts" / "build_self_host.py",
        platform, platform_dir / f"dewdrop{suffix}",
        "--dew-compiler", compiler, *link_options,
    ))
    probe_obj = probe_dir / f"probe.{arch}.o"
    if os_name != native_host_os():
        probe_obj = probe_dir / f"probe.{platform}.o"
        with (ROOT / "fixtures" / "self-host-native.dew").open("rb") as source_file, probe_obj.open("wb") as stream:
            run((compiler, f"-Dtarget={arch}", f"-Dos={os_name}"), stdin=source_file, stdout=stream)
    run(dewlink_command(platform, probe_obj, platform_dir / f"probe{suffix}",
                        "--compiler", compiler, *link_options))
    for name in EXECUTION_PROBES:
        obj = fixtures_dir / f"{name}.{arch}.o"
        if os_name != native_host_os():
            obj = probe_dir / f"{name}.{platform}.o"
            if name == PACKAGE_CASE:
                package = package_sources(fixtures_dir / PACKAGE_CASE)
                with obj.open("wb") as stream:
                    run((compiler, f"-Dtarget={arch}", f"-Dos={os_name}", *package), stdout=stream)
            else:
                with (fixtures_dir / f"{name}.dew").open("rb") as source_file, obj.open("wb") as stream:
                    run((compiler, fixture_profile(name, arch), f"-Dos={os_name}"), stdin=source_file, stdout=stream)
        run(dewlink_command(platform, obj, platform_dir / f"{name}{suffix}",
                            "--compiler", compiler, *link_options))
    smoke_obj = probe_dir / f"{STDLIB_SMOKE_NAME}.{platform}.o"
    with smoke_obj.open("wb") as stream:
        run((compiler, f"-Dtarget={arch}", f"-Dos={os_name}", *(ROOT / s for s in STDLIB_SMOKE_SOURCES)), stdout=stream)
    run(dewlink_command(platform, smoke_obj, platform_dir / f"{STDLIB_SMOKE_NAME}{suffix}",
                        "--compiler", compiler, *link_options))
    if os_name in ("macos", "windows"):
        dis_sources = [ROOT / line.strip() for line in (ROOT / "tooling/dis/sources.txt").read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith("#")]
        dis_obj = probe_dir / f"dewdis.{platform}.o"
        with dis_obj.open("wb") as stream:
            run((compiler, f"-Dtarget={arch}", f"-Dos={os_name}", *dis_sources), stdout=stream)
        run(dewlink_command(platform, dis_obj, platform_dir / f"dewdis{suffix}",
                            "--compiler", compiler, *link_options))
    link_sources = [ROOT / line.strip() for line in (ROOT / "tooling/cli/sources_link.txt").read_text(encoding="utf-8").splitlines() if line.strip() and not line.strip().startswith("#")]
    link_obj = probe_dir / f"dewlink.{platform}.o"
    with link_obj.open("wb") as stream:
        run((compiler, f"-Dtarget={arch}", f"-Dos={os_name}", *link_sources), stdout=stream)
    run(dewlink_command(platform, link_obj, platform_dir / f"dewlink{suffix}",
                        "--compiler", compiler, *link_options))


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
