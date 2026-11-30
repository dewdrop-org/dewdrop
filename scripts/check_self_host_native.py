"""Compare a native Dew compiler's output and record its wall time and peak RSS."""

import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
CASES = ("large-source", "large-module", "forward-calls", "long-expression", "parameters", "foreign-calls")


def prepare(oracle, directory):
    directory.mkdir(parents=True, exist_ok=True)
    large_source = directory / "large-source.dew"
    with large_source.open("wb") as stream:
        # Cross cache windows with each comment. The input never resides in RAM
        # as a single buffer in either the compiler or this test.
        line = b"//" + b"x" * 65535 + b"\r\n"
        for _ in range(512):
            stream.write(line)
        stream.write(b"pub fn main()->U32 { 42 }\n")
    large_module = directory / "large-module.dew"
    with large_module.open("w", newline="\n") as stream:
        for index in range(4096):
            stream.write(f"pub fn symbol_{index}(ignored:U32)->U32 {{ {index} + 98304u32 }}\n")
    (directory / "forward-calls.dew").write_text(
        "pub fn main()->U32 { double() + other() + 1 }\n"
        "fn unused()->U32 { 999 }\n"
        "fn double()->U32 { base() * 2 }\n"
        "pub fn exported(x:U32)->U32 { 127 }\n"
        "fn other()->U32 { base() + 2 }\n"
        "fn base()->U32 { chain_0() }\n"
        + "".join(f"fn chain_{i}()->U32 {{ chain_{i+1}() }}\n" for i in range(18))
        + "fn chain_18()->U32 { 13 }\n"
    )
    (directory / "long-expression.dew").write_text(
        "pub fn main()->U32 { " + " + ".join(f"{n}u32" for n in range(4096)) + " }\n"
    )
    (directory / "parameters.dew").write_text(
        "pub fn direct(a:U32)->U32 { a }\n"
        "pub fn three(a:U32,b:U32,c:U32)->U32 { c+(a*b) }\n"
        "pub fn two(a:U32,b:U32)->U32 { b-a }\n"
        "pub fn six(a:U32,b:U32,c:U32,d:U32,e:U32,f:U32)->U32 { (a+b) + ((c+d)*(e+f)) }\n"
        "pub fn composed(a:U32)->U32 { (a+2) * ((a+3) + (a+4)) }\n"
        "pub fn shared(a:U32)->U32 { (a+5) * (5u32+a) }\n"
        "pub fn duplicate(a:U32)->U32 { (a+5) - (5u32+a) }\n"
        "pub fn divide(a:U32)->U32 { a / 8 }\n"
        "pub fn remainder(a:U32)->U32 { a % 32 }\n"
        "pub fn with_lets(a:U32)->U32 { let b = a+2; let c = b*b; c+b }\n"
    )
    (directory / "foreign-calls.dew").write_text(
        "extern fn load_byte(index:U32)->U32;\n"
        "extern fn combine(a:U32,b:U32,c:U32)->U32;\n"
        "extern fn unused(a:U32)->U32;\n"
        "fn load_private()->U32 { load_byte(3) }\n"
        "pub fn effect(a:U32)->U32 { combine(load_private(), a+2, load_byte(a)) + load_private() }\n"
        "fn known()->U32 { let ignored = load_byte(19); 41 }\n"
        "pub fn use_known()->U32 { known()+1 }\n"
        + "".join(
            f"extern fn host_{i}(x:U32)->U32; pub fn use_{i}(x:U32)->U32 {{ host_{i}(x) }}\n"
            for i in range(140)
        )
    )
    (directory / "rejected.dew").write_text(
        "pub fn main()->U32 { 42 }\nfn bad()->U32 { missing() }\n"
    )
    for name in CASES:
        subprocess.run((oracle, "wasm32", directory / (name + ".dew"), directory / (name + ".wasm")),
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)


def windows_peak_rss(process):
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                    ("peak_working_set", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
                    ("quota_peak_paged", ctypes.c_size_t), ("quota_paged", ctypes.c_size_t),
                    ("quota_peak_non_paged", ctypes.c_size_t), ("quota_non_paged", ctypes.c_size_t),
                    ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t)]

    counters = Counters()
    counters.size = ctypes.sizeof(counters)
    query = ctypes.WinDLL("kernel32", use_last_error=True).K32GetProcessMemoryInfo
    query.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    query.restype = wintypes.BOOL
    if not query(int(process._handle), ctypes.byref(counters), counters.size):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters.peak_working_set


def run(command, source, output, monitor):
    with source.open("rb") as stdin, output.open("wb") as stdout, tempfile.TemporaryFile() as stderr:
        start = time.perf_counter_ns()
        process = subprocess.Popen((monitor, *command) if monitor else command,
                                   stdin=stdin, stdout=stdout, stderr=stderr, start_new_session=bool(monitor))
        try:
            process.wait(timeout=60)
            rss = 0 if monitor else windows_peak_rss(process)
        except BaseException:
            if process.poll() is None:
                if monitor:
                    os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                process.wait()
            raise
        elapsed = time.perf_counter_ns() - start
        stderr.seek(0)
        diagnostic = stderr.read()
        if monitor:
            timing = re.search(rb"\nmeasured (\d+) (\d+)\n$", diagnostic)
            if timing is None:
                raise RuntimeError(f"measuring launcher failed with {process.returncode}: {diagnostic!r}")
            elapsed, rss = map(int, timing.groups())
            diagnostic = diagnostic[:timing.start()]
        return process.returncode, elapsed, rss, diagnostic


def check(compiler, directory, samples, output_path, launcher=()):
    report = {}
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-check-") as tmp:
        actual = Path(tmp) / "output.wasm"
        monitor = None
        if os.name == "posix":
            monitor = Path(tmp) / "measure-process"
            subprocess.run((os.environ.get("CC", "cc"), "-O2", "-Wall", "-Wextra", "-Werror",
                            ROOT / "scripts" / "measure_process.c", "-o", monitor), check=True)
        for name in CASES:
            source = directory / (name + ".dew")
            expected = (directory / (name + ".wasm")).read_bytes()
            measurements = []
            for _ in range(samples):
                status, elapsed, rss, diagnostic = run((*launcher, compiler), source, actual, monitor)
                if status != 0 or actual.read_bytes() != expected:
                    raise RuntimeError(f"{name}: compiler status {status}, diagnostic {diagnostic!r}, "
                                       f"expected {len(expected)} artifact bytes")
                measurements.append((elapsed, rss))
            report[name] = {
                "input_bytes": source.stat().st_size,
                "output_bytes": len(expected),
                "median_ms": round(statistics.median(t for t, _ in measurements) / 1e6, 3),
                "max_rss_bytes": max(rss for _, rss in measurements),
                "samples": len(measurements),
            }
        rejected = directory / "rejected.dew"
        expected_position = f"byte {rejected.read_bytes().index(b'missing')}\n".encode()
        status, _, _, diagnostic = run((*launcher, compiler), rejected, actual, monitor)
        if status != 1 or actual.stat().st_size or expected_position not in diagnostic:
            raise RuntimeError(f"invalid module produced status {status} and {diagnostic!r}")
    result = json.dumps(report, indent=2)
    print(result)
    if output_path:
        output_path.write_text(result + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracle", type=Path, help="use this compiler to prepare the test cases")
    parser.add_argument("--compiler", type=Path, help="check this native executable")
    parser.add_argument("--fixtures", type=Path, help="persist prepared fixtures or use existing fixtures")
    parser.add_argument("--launcher", action="append", default=[], help="prefix the test executable command")
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.samples < 1 or not (args.oracle or args.compiler):
        parser.error("specify --oracle or --compiler and at least one sample")
    if not args.fixtures and not (args.oracle and args.compiler):
        parser.error("specify --fixtures when preparing and testing separately")
    with ExitStack() as stack:
        directory = (args.fixtures.resolve() if args.fixtures else
                     Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="dewdrop-self-host-cases-"))))
        if args.oracle:
            prepare(args.oracle.resolve(), directory)
        if args.compiler:
            check(args.compiler.resolve(), directory, args.samples, args.report, args.launcher)


if __name__ == "__main__":
    main()
