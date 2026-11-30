"""Check scoped tasks on native hosts and the serial WASI backend."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from link_native import FORMATS
from native_link import C_FLAGS
from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]
TIMEOUT = 30
NATIVE_TARGETS = (
    "linux-x86_64", "linux-aarch64", "macos-x86_64", "macos-aarch64",
    "windows-x86_64", "windows-aarch64",
)

REJECT = {
    "call-style-join": "let x = spawn id(3); join(x)",
    "ordinary-join-operand": "let x = 3u32; join x",
    "double-join": "let x = spawn id(3); join x; join x",
    "copy-handle": "let x = spawn id(3); let y = x; join y",
    "escape-handle": "let x = spawn id(3); x",
    "mutable-handle": "var x = spawn id(3); join x",
    "passed-handle": "let x = spawn id(3); id(x)",
    "borrowed-input": "let n = 3u32; let x = spawn id(&n); join x",
    "wrong-arity": "let x = spawn two(3, 4); join x",
    "shadowed-worker": "let id = 1; let x = spawn id(3); join x",
    "conditional-join": "let x = spawn id(3); if seed == 0 { join x; }\njoin x",
    "loop-rejoin": "let x = spawn id(3); var n = seed; while n != 0 { join x; n = n - 1; }\n0",
    "transitive-extern": "let x = spawn indirect(seed); join x",
}

DECLARATIONS = """
extern fn foreign(value: U32) -> U32;
fn id(value: U32) -> U32 { value }
fn two(first: U32, second: U32) -> U32 { first + second }
fn indirect(value: U32) -> U32 { foreign(value) }
"""

TRAP = """fn divide(value: U32) -> U32 { 10 / value }
fn ignore(value: U32) -> U32 {
    let child = spawn divide(value)
    42
}
pub fn main() -> U32 { ignore(0) }
"""

RECURSION_TRAP = """recursive fn descend(remaining: U32) -> U32 {
    if remaining == 0 { return 1; }
    let child = spawn descend(remaining - 1)
    join child
}
pub fn main() -> U32 { descend(256) }
"""


def run(command, expected=0, *, output=None, workers=None, capacity=1):
    environment = os.environ.copy()
    if workers is not None:
        environment["DEW_TASK_WORKERS"] = str(workers)
        environment["DEW_TASK_QUEUE"] = str(capacity)
    result = subprocess.run(command, cwd=ROOT, env=environment, timeout=TIMEOUT,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode != expected:
        raise AssertionError(f"{command} exited {result.returncode}, expected {expected}\n"
                             f"{result.stderr.decode(errors='replace')}")
    if output is not None:
        output.write_bytes(result.stdout)
    return result


def compile_source(args, source, output, target="x86_64", *, system=None):
    os_option = (f"-Dos={system}",) if system else ()
    run((args.compiler, f"-Dtarget={target}", *os_option, source), output=output)


def native_link(args, obj, executable, *extra, target="linux-x86_64"):
    run((sys.executable, "scripts/link_native.py", target, obj, executable,
         "--zig", args.zig, *extra))


def check_wasi(args, directory, sources):
    import wasmtime

    limits = wasmtime.Config()
    limits.consume_fuel = True
    engine = wasmtime.Engine(limits)
    for source, expected in sources:
        module = directory / f"{source.stem}.o.wasm"
        linked = directory / f"{source.stem}.wasi.wasm"
        compile_source(args, source, module, "wasm32-wasi")
        run((sys.executable, "scripts/link_wasm.py", module, linked, "--zig", args.zig))
        config = wasmtime.WasiConfig()
        config.argv = [source.stem]
        store = wasmtime.Store(engine)
        store.set_fuel(20_000_000)
        store.set_wasi(config)
        linker = wasmtime.Linker(engine)
        linker.define_wasi()
        instance = linker.instantiate(store, wasmtime.Module.from_file(engine, linked))
        try:
            instance.exports(store)["_start"](store)
            actual = 0
        except wasmtime.ExitTrap as exit_call:
            actual = exit_call.code
        if actual != expected:
            raise AssertionError(f"{source.name} on WASI exited {actual}, expected {expected}")


def check(args, directory):
    for name, body in REJECT.items():
        source = directory / f"{name}.dew"
        source.write_text(DECLARATIONS + f"pub fn invalid(seed: U32) -> U32 {{\n{body}\n}}\n")
        for target in ("x86_64", "wasm32-wasi"):
            result = run((args.compiler, f"-Dtarget={target}", source), 1)
            if result.stdout or b"invalid source at byte" not in result.stderr:
                raise AssertionError(f"missing source diagnostic for {name} on {target}")

    fixture = ROOT / "fixtures/scoped-tasks.dew"
    trap = directory / "unused-child-trap.dew"
    trap.write_text(TRAP)
    recursion = directory / "child-recursion-trap.dew"
    recursion.write_text(RECURSION_TRAP)
    cases = ((fixture, 42, b""), (trap, 70, b"division by zero"),
             (recursion, 70, b"recursion limit exhausted"))
    for target in args.native_target or NATIVE_TARGETS:
        check_native(args, directory / target, target, cases)
    check_wasi(args, directory, ((source, expected) for source, expected, _ in cases))


def check_native(args, directory, target, cases):
    directory.mkdir()
    system, arch = target.split("-", 1)
    suffix = ".exe" if system == "windows" else ""
    launcher = None
    if system == native_host_os() and arch == native_host_arch():
        launcher = ()
    elif target == "linux-aarch64" and native_host_os() == "linux" and args.qemu_aarch64:
        launcher = (args.qemu_aarch64,)
    elif target == "windows-x86_64" and args.wine:
        launcher = (args.wine,)

    for source, expected, diagnostic in cases:
        obj = directory / f"{source.stem}.o"
        executable = directory / (source.stem + suffix)
        compile_source(args, source, obj, arch, system=system)
        native_link(args, obj, executable, target=target)
        if launcher is None:
            continue
        for workers, capacity in ((0, 1), (1, 1), (2, 1), (2, 16)):
            result = run((*launcher, executable), expected, workers=workers, capacity=capacity)
            if diagnostic not in result.stderr:
                raise AssertionError(f"missing child trap with {workers} workers")

    probe = directory / "probe.o"
    compile_source(args, ROOT / "fixtures/scoped-task-probe.dew", probe, arch, system=system)
    for workers in (1, 2):
        host = directory / f"probe-host-{workers}.o"
        executable = directory / f"probe-{workers}{suffix}"
        cc = (args.cc,) if target == "linux-x86_64" and launcher == () else (
            args.zig, "cc", "-target", FORMATS[target][1],
        )
        run((*cc, *C_FLAGS, f"-DPROBE_WORKERS={workers}", "-c",
             "scripts/native_task_probe.c", "-o", host))
        native_link(args, probe, executable, "--link-object", host, target=target)
        if launcher is None:
            continue
        for _ in range(4):
            run((*launcher, executable), 42, workers=workers, capacity=workers)

    if launcher is None:
        print(f"{target}: linked task fixtures and overlap probes")
    else:
        print(f"{target}: task fixtures and overlap probes passed")



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("build/dewdrop-dew"))
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--wine")
    parser.add_argument("--qemu-aarch64", default=shutil.which("qemu-aarch64") or
                        shutil.which("qemu-aarch64-static"))
    parser.add_argument("--native-target", action="append", choices=NATIVE_TARGETS)
    args = parser.parse_args()
    args.compiler = args.compiler.resolve()
    with tempfile.TemporaryDirectory(prefix="dewdrop-scoped-tasks-") as name:
        check(args, Path(name))
    print("WASI serial task fixtures and task diagnostics passed")


if __name__ == "__main__":
    main()
