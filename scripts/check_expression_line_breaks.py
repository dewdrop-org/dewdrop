#!/usr/bin/env python3
"""Compare Dew and the Goose oracle on hard and soft expression line breaks."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import tempfile

from self_host_matrix import SELF_HOST_NATIVE_TARGETS, native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]

AMBIGUOUS_MINUS = """pub fn main() -> U32 {
    let value = 42i32
    -2i32
    if value == 42i32 { 42u32 } else { 40u32 }
}
"""

SOFT_AND_COMMENTS = """fn sum(a: U32, b: U32) -> U32 { a + b }
fn identity(value: U32) -> U32 { value }

fn after_operator() -> U32 {
    6u32 *
    7u32
}

fn rhs_precedence() -> U32 {
    2u32 +
    4u32 * 10u32
}

fn grouped() -> U32 {
    (6u32
     * 7u32)
}

fn arguments() -> U32 {
    sum(1u32 + 2u32
        * 20u32,
        1u32)
}

fn after_prefix() -> I32 {
    -
    46i32 + 4i32
}

fn after_group() -> I32 {
    let value = (6i32
                 * 7i32)
    -2i32
    value
}

fn line_comment() -> I32 {
    let value = 42i32 // finish the binding
    -2i32
    value
}

fn multiline_comment() -> I32 {
    let value = 42i32 /* finish the binding
    */ -2i32
    value
}

fn inline_comment() -> I32 {
    47i32 /* same line */ - 5i32
}

fn comment_after_operator() -> U32 {
    6u32 * /* continue the operand
    */ 7u32
}

fn after_logical_operator() -> U32 {
    if true ||
       false && false { 42u32 } else { 0u32 }
}

fn array_and_index() -> U32 {
    let values: Array<U32> = [0u32, 6u32
                                  * 7u32]
    values[0u32
           + 1u32]
}

fn soft_direct_call() -> U32 {
    (identity
     (42u32))
}

fn soft_index() -> U32 {
    let values: Array<U32> = [42u32]
    (values
     [0u32])
}

fn soft_member() -> U32 {
    let values: Array<U32> = [42u32]
    (values
     .len) + 41u32
}

fn soft_is() -> U32 {
    let matched = (1u32
                   is 1u32)
    if matched { 42u32 } else { 0u32 }
}

fn if_is_header() -> U32 {
    if 1u32
       is 1u32 { 42u32 } else { 0u32 }
}

pub fn main() -> U32 {
    if after_operator() != 42u32 { return 11u32 }
    if rhs_precedence() != 42u32 { return 12u32 }
    if grouped() != 42u32 { return 13u32 }
    if arguments() != 42u32 { return 14u32 }
    if after_prefix() != -42i32 { return 15u32 }
    if after_group() != 42i32 { return 16u32 }
    if line_comment() != 42i32 { return 17u32 }
    if multiline_comment() != 42i32 { return 18u32 }
    if inline_comment() != 42i32 { return 19u32 }
    if comment_after_operator() != 42u32 { return 20u32 }
    if after_logical_operator() != 42u32 { return 21u32 }
    if array_and_index() != 42u32 { return 22u32 }
    if soft_direct_call() != 42u32 { return 23u32 }
    if soft_index() != 42u32 { return 24u32 }
    if soft_member() != 42u32 { return 25u32 }
    if soft_is() != 42u32 { return 26u32 }
    if if_is_header() != 42u32 { return 27u32 }
    42u32
}
"""


def probe(result, expression):
    return f"pub fn probe() -> {result} {{\n    {expression}\n}}\n"


REJECTIONS = (
    ("outer-multiply", probe("U32", "6u32\n    * 7u32"), 3, 5, "*"),
    ("multiply-after-rhs", probe("U32", "2u32 + 4u32\n    * 10u32"), 3, 5, "*"),
    ("multiply-after-prefix", probe("I32", "-6i32\n    * 7i32"), 3, 5, "*"),
    ("multiply-after-group", probe("U32", "(6u32)\n    * 7u32"), 3, 5, "*"),
    ("multiply-after-comment", probe("U32", "6u32 /* comment\n    */ * 7u32"), 3, 8, "*"),
    ("multiply-after-logical-rhs", probe("U32", "let value = false || 2u32 + 4u32 == 6u32\n    * 7u32\n    42u32"),
     3, 5, "*"),
    ("hard-is", probe("U32", "let matched = 1u32\n    is 1u32\n    42u32"), 3, 5, "is"),
    ("hard-direct-call", "fn identity(value: U32) -> U32 { value }\n" + probe("U32", "identity\n    (42u32)"),
     3, 5, "identity"),
    ("hard-index", probe("U32", "let values: Array<U32> = [42u32]\n    let value: U32 = values\n    [0u32]\n    value"),
     3, 9, "value"),
    ("hard-member", probe("U32", "let values: Array<U32> = [42u32]\n    values\n    .len"), 4, 5, "."),
)

BOUND_CALL_SETUP = """fn increment(value: U32) -> U32 { value + 1u32 }
pub fn main() -> U32 {
    let handler: fn(U32) -> U32 = fn_ptr(increment)
"""

SOFT_BOUND_CALL = BOUND_CALL_SETUP + """    (handler
     (41u32))
}
"""

HARD_BOUND_CALL = BOUND_CALL_SETUP + """    let value: U32 = handler
    (41u32)
    value
}
"""


@dataclass(frozen=True)
class Compiler:
    name: str
    path: Path
    bootstrap: bool

    def compile(self, source, artifact, arch):
        flags = (f"-Dtarget={arch}", "-Dos=linux")
        argv = (self.path, *flags, source)
        if self.bootstrap:
            result = invoke((*argv, artifact))
        else:
            result = invoke(argv)
            artifact.write_bytes(result.stdout)
        if result.returncode != 0 or not artifact.is_file() or artifact.read_bytes()[:4] != b"\x7fELF":
            diagnostic = result.stdout if self.bootstrap else result.stderr
            raise AssertionError(f"{self.name} {source.name}: native compilation failed: {diagnostic!r}")

    def reject(self, source, arch, line, column, token=None, message=None):
        flags = (f"-Dtarget={arch}", "-Dos=linux")
        if self.bootstrap:
            result = invoke((self.path, *flags, "--check", source))
            diagnostic = result.stdout
            location = f"line {line}:{column}:".encode()
            reported_token = f"(at `{token}`)".encode() in diagnostic
        else:
            result = invoke((self.path, *flags, source))
            diagnostic = result.stderr
            location = f"{source.name}:{line}:{column}\n".encode()
            reported_token = not result.stdout
        if (result.returncode != 1 or location not in diagnostic or not reported_token
                or (message is not None and message not in diagnostic)):
            raise AssertionError(f"{self.name} {source.name}: expected rejection at {line}:{column}, "
                                 f"got exit {result.returncode} and diagnostic {diagnostic!r}")


def invoke(argv, timeout=30):
    return subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=timeout)


def compile_and_run(compiler, source, work, arch):
    name = f"{source.stem}-{compiler.name}"
    artifact, executable = work / f"{name}.o", work / name
    compiler.compile(source, artifact, arch)
    runtime = "--runtime-bootstrap" if compiler.bootstrap else "--runtime-dew"
    linked = invoke((sys.executable, ROOT / "scripts/link_native.py", f"linux-{arch}",
                     artifact, executable, runtime, compiler.path), timeout=60)
    if linked.returncode != 0:
        raise AssertionError(f"{name}: native link failed: {linked.stderr!r}")
    run = invoke((executable,), timeout=8)
    if (run.returncode, run.stdout, run.stderr) != (42, b"", b""):
        raise AssertionError(f"{name}: expected native exit 42, got exit {run.returncode}, "
                             f"stdout {run.stdout!r}, stderr {run.stderr!r}")


def check(compilers, work, arch):
    oracle, self_hosted = compilers
    for newline, suffix in ((b"\n", "lf"), (b"\r\n", "crlf")):
        for fixture, contents in (("ambiguous-minus", AMBIGUOUS_MINUS), ("continuations", SOFT_AND_COMMENTS)):
            source = work / f"{fixture}-{suffix}.dew"
            source.write_bytes(contents.encode("ascii").replace(b"\n", newline))
            for compiler in compilers:
                compile_and_run(compiler, source, work, arch)
            print(f"{fixture} {suffix.upper()}: Goose and self-hosted executables exited 42", flush=True)
        for name, contents, line, column, token in REJECTIONS:
            source = work / f"{name}-{suffix}.dew"
            source.write_bytes(contents.encode("ascii").replace(b"\n", newline))
            for compiler in compilers:
                compiler.reject(source, arch, line, column, token)
        print(f"{suffix.upper()}: both compilers rejected all {len(REJECTIONS)} hard breaks", flush=True)

        soft = work / f"soft-bound-call-{suffix}.dew"
        hard = work / f"hard-bound-call-{suffix}.dew"
        soft.write_bytes(SOFT_BOUND_CALL.encode("ascii").replace(b"\n", newline))
        hard.write_bytes(HARD_BOUND_CALL.encode("ascii").replace(b"\n", newline))
        compile_and_run(self_hosted, soft, work, arch)
        self_hosted.reject(hard, arch, 4, 9)
        for variant in (soft, hard):
            oracle.reject(variant, arch, 3, 18, "fn", b"unknown type")
        print(f"{suffix.upper()}: self-hosted bound-call continuation checked; Goose lacks fn pointer types",
              flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--oracle", type=Path, default=ROOT / "build/dewdrop")
    args = parser.parse_args()
    arch = native_host_arch()
    if native_host_os() != "linux" or arch not in SELF_HOST_NATIVE_TARGETS:
        parser.error("the native line-break regression requires a supported Linux host")
    compilers = (Compiler("goose", args.oracle.resolve(strict=True), True),
                 Compiler("self-hosted", args.compiler.resolve(strict=True), False))
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build, prefix="expression-line-breaks-") as directory:
        check(compilers, Path(directory), arch)


if __name__ == "__main__":
    main()
