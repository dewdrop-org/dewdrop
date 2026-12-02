"""Shared target and fixture matrix for self-host parity checks."""

import argparse
import platform


HOST_PLATFORMS = (
    "linux-x86_64",
    "linux-aarch64",
    "linux-riscv64",
    "macos-aarch64",
    "macos-x86_64",
    "windows-x86_64",
)
SELF_HOST_NATIVE_TARGETS = ("x86_64", "aarch64", "riscv64")
BOOTSTRAP_NATIVE_TARGETS = SELF_HOST_NATIVE_TARGETS
EXECUTION_PROBES = (
    "simd-lanes",
    "simd-loops",
    "nested-aggregates",
    "generic-types",
    "generic-functions",
    "growable-arrays",
    "dot-calls",
    "package-sources",
    "guarded-patterns",
    "recursive-aggregates",
    "return-facts",
    "generic-matrix",
    "pattern-edges",
    "recursion-limits",
    "loop-carried-branches",
)


def native_host_arch():
    arch = platform.machine().lower()
    return {"amd64": "x86_64", "arm64": "aarch64"}.get(arch, arch)


def native_host_os():
    return {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}.get(platform.system(), "unknown")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "selection",
        choices=("host-platforms", "self-host-native-targets", "bootstrap-native-targets", "execution-probes"),
    )
    args = parser.parse_args()
    values = {
        "host-platforms": HOST_PLATFORMS,
        "self-host-native-targets": SELF_HOST_NATIVE_TARGETS,
        "bootstrap-native-targets": BOOTSTRAP_NATIVE_TARGETS,
        "execution-probes": EXECUTION_PROBES,
    }[args.selection]
    print(" ".join(values))


if __name__ == "__main__":
    main()
