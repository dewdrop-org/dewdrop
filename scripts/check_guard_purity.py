#!/usr/bin/env python3
"""Check native guard purity with the ordinary self-hosted compiler."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import tempfile

from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Case:
    name: str
    params: str
    condition: str
    helpers: str = ""

    def source(self, guard):
        statement = f"guard {self.condition} return 7u32" if guard else f"if {self.condition} {{ return 7u32 }}"
        return f"freestanding;\n{self.helpers}pub fn check({self.params}) -> U32 {{\n    {statement}\n    3u32\n}}\n"


POINTER = "predicate: fn(U32) -> Bool, value: U32"
INDIRECT = f"fn predicate_call({POINTER}) -> Bool {{ predicate(value) }}\n"
FENCE = "fn fence_helper(value: U32) -> Bool { unsafe { memory_fence(4u32); value == 0u32 } }\n"
LOOP = """fn loop_helper(value: U32) -> Bool {
    var remaining = value
    while remaining > 1u32 { remaining = remaining >> 1u32 }
    remaining == 0u32
}
"""
CASES = (
    Case("indirect", POINTER, "predicate(value)"),
    Case("indirect-helper", POINTER, "predicate_call(predicate, value)", INDIRECT),
    Case("transitive-indirect", POINTER, "forward_predicate(predicate, value)",
         INDIRECT + f"fn forward_predicate({POINTER}) -> Bool {{ predicate_call(predicate, value) }}\n"),
    Case("volatile-read", "address: USize", "unsafe { raw_read_volatile::<U32>(address) == 0u32 }"),
    Case("native-fence-helper", "value: U32", "fence_helper(value)", FENCE),
    Case("transitive-native-fence", "value: U32", "forward_fence(value)",
         FENCE + "fn forward_fence(value: U32) -> Bool { fence_helper(value) }\n"),
    Case("loop-helper", "value: U32", "loop_helper(value)", LOOP),
)

PURE = """fn is_zero(value: U32) -> Bool { value == 0u32 }
fn pure_predicate(value: U32) -> Bool { is_zero(value + 1u32) }
fn checked(value: U32) -> U32 {
    guard pure_predicate(value) return 11u32
    31u32
}
fn is_empty(values: Ref<Array<U32>>) -> Bool { values.length == 0u32 }
fn length_checked(values: Ref<Array<U32>>) -> U32 {
    guard is_empty(values) return 11u32
    31u32
}
pub fn main() -> U32 {
    let values: Array<U32> = [7u32]
    if checked(4294967295u32) == 11u32 && checked(0u32) == 31u32 {
        return length_checked(&values) + 11u32
    }
    1u32
}
"""


def compile_source(compiler, arch, path, options):
    return subprocess.run([compiler, f"--target={arch}", "--os=linux", *options, path],
                          cwd=ROOT, capture_output=True, timeout=30)


def check(compiler, arch, directory):
    for options in ([], ["--no-optimize"]):
        profile = "unoptimized" if options else "optimized"
        pure = directory / "pure.dew"
        pure.write_text(PURE, encoding="ascii")
        compiled = compile_source(compiler, arch, pure, options)
        if compiled.returncode or compiled.stderr or not compiled.stdout.startswith(b"\x7fELF"):
            raise AssertionError(f"{profile} pure guard returned {compiled.returncode}: {compiled.stderr!r}")
        artifact = directory / "pure.o"
        artifact.write_bytes(compiled.stdout)
        executable = directory / "pure"
        from native_link import dewlink_command
        subprocess.run(dewlink_command(f"linux-{arch}", artifact, executable, "--compiler", compiler),
                       cwd=ROOT, timeout=30, check=True)
        result = subprocess.run([executable], capture_output=True, timeout=5)
        if result.returncode != 42:
            raise AssertionError(f"{profile} pure guard returned {result.returncode}, expected 42")
        for case in CASES:
            path = directory / f"{case.name}.dew"
            path.write_text(case.source(False), encoding="ascii")
            control = compile_source(compiler, arch, path, options)
            if control.returncode or control.stderr or not control.stdout.startswith(b"\x7fELF"):
                raise AssertionError(f"{profile} {case.name} ordinary condition failed: {control.stderr!r}")
            path.write_text(case.source(True), encoding="ascii")
            rejected = compile_source(compiler, arch, path, options)
            line = case.source(True).splitlines().index(f"    guard {case.condition} return 7u32") + 1
            # The guard expression parser reports its starting cursor, the
            # separator immediately after `guard`.
            location = f"{path.name}:{line}:10".encode()
            if rejected.returncode != 1 or rejected.stdout or location not in rejected.stderr:
                raise AssertionError(f"{profile} {case.name} guard returned {rejected.returncode}: {rejected.stderr!r}")
        print(f"{profile} pure guards returned 42 and {len(CASES)} inadmissible guard cases rejected", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux":
        parser.error("this guard purity gate runs native Linux programs")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="check-guard-purity-", dir=build) as directory:
        check(args.compiler.resolve(), arch, Path(directory))


if __name__ == "__main__":
    main()
