"""Check scoped tasks on native hosts and the serial WASI backend."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from checked_runtime import add_runtime_selection
from link_checked_desktop import add_desktop_options, link_macos_objects, macos_sdk
from native_link import C_FLAGS
from self_host_matrix import native_host_arch, native_host_os


ROOT = Path(__file__).resolve().parents[1]
TIMEOUT = 30
NATIVE_TARGETS = (
    "linux-x86_64", "linux-aarch64", "linux-riscv64", "macos-x86_64", "macos-aarch64",
    "windows-x86_64", "windows-aarch64",
)
DESKTOP_TARGETS = NATIVE_TARGETS[3:]
TASK_CASES = (
    ("scoped-tasks", 42, b""),
    ("unused-child-trap", 70, b"trap: division by zero\n"),
    ("child-recursion-trap", 70, b"trap: recursion limit exhausted\n"),
)
PROBE_NAMES = ("probe-1", "probe-2", "task-records")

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
        diagnostic = (result.stdout + result.stderr)[-4096:].decode(errors="replace")
        raise AssertionError(f"{command} exited {result.returncode}, expected {expected}\n"
                             f"{diagnostic}")
    if output is not None:
        output.write_bytes(result.stdout)
    return result


def compile_source(args, source, output, target="x86_64", *, system=None):
    os_option = (f"-Dos={system}",) if system else ()
    run((args.compiler, f"-Dtarget={target}", *os_option, source), output=output)


def task_runtime_options(args):
    options = [f"-Dvectors_enabled={args.vectors_enabled}"]
    if args.runtime_bootstrap is not None:
        options.extend(("--runtime-bootstrap", args.runtime_bootstrap.resolve()))
    if args.runtime_dew is not None:
        options.extend(("--runtime-dew", args.runtime_dew.resolve()))
    return options


def add_task_link_options(parser):
    add_runtime_selection(parser)
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    add_desktop_options(parser)


def native_link(args, obj, executable, *extra, target="linux-x86_64"):
    sdk = ("--macos-sdk", args.macos_sdk.resolve()) if args.macos_sdk and target.startswith("macos-") else ()
    run((sys.executable, "scripts/link_native.py", target, obj, executable,
         "--clang", args.clang, "--lld", args.lld, "--llvm-dlltool", args.llvm_dlltool,
         *sdk, *task_runtime_options(args), *extra))


def check_wasi(args, directory, sources):
    import wasmtime

    limits = wasmtime.Config()
    limits.consume_fuel = True
    limits.wasm_multi_memory = True
    engine = wasmtime.Engine(limits)
    for source, expected in sources:
        module = directory / f"{source.stem}.o.wasm"
        linked = directory / f"{source.stem}.wasi.wasm"
        compile_source(args, source, module, "wasm32-wasi")
        run((sys.executable, "scripts/link_wasm.py", module, linked, *task_runtime_options(args)))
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


def task_sources(directory):
    fixture = ROOT / "fixtures/scoped-tasks.dew"
    trap = directory / "unused-child-trap.dew"
    trap.write_text(TRAP)
    recursion = directory / "child-recursion-trap.dew"
    recursion.write_text(RECURSION_TRAP)
    return (fixture, trap, recursion)


def build_native(args, directory, target, sources, *, stage_mac=False):
    system, arch = target.split("-", 1)
    suffix = ".exe" if system == "windows" else ""
    triple = f"{arch}-apple-macos12" if system == "macos" else f"{arch}-{system}-gnu"
    cc = (args.clang, f"--target={triple}") + (("-march=rv64imafd", "-mabi=lp64d") if arch == "riscv64" else ())

    def link(obj, name, host=None):
        if stage_mac:
            bundle = directory / f"{name}.objects"
            native_link(args, obj, bundle, "--emit-macos-objects", target=target)
            if host is not None:
                shutil.copyfile(host, bundle / "probe_host.obj")
        else:
            extra = ("--link-object", host) if host is not None else ()
            native_link(args, obj, directory / (name + suffix), *extra, target=target)

    directory.mkdir()
    with tempfile.TemporaryDirectory(prefix="dewdrop-task-objects-") as scratch:
        work = Path(scratch)
        for source in sources:
            obj = work / f"{source.stem}.o"
            compile_source(args, source, obj, arch, system=system)
            link(obj, source.stem)

        probe = work / "probe.o"
        compile_source(args, ROOT / "fixtures/scoped-task-probe.dew", probe, arch, system=system)
        for workers in (1, 2):
            host = work / f"probe-host-{workers}.o"
            run((*cc, *C_FLAGS, f"-DPROBE_WORKERS={workers}", "-c",
                 ROOT / "scripts/native_task_probe.c", "-o", host))
            link(probe, f"probe-{workers}", host)

        records = work / "task-records.o"
        record_host = work / "task-records-host.o"
        compile_source(args, ROOT / "fixtures/checked/task-records.dew", records, arch, system=system)
        run((*cc, *C_FLAGS, "-c", ROOT / "fixtures/checked/task-records.c", "-o", record_host))
        link(records, "task-records", record_host)


def verify_native(directory, target, launcher=()):
    suffix = ".exe" if target.startswith("windows-") else ""
    for name, expected, diagnostic in TASK_CASES:
        executable = directory / (name + suffix)
        for workers, capacity in ((0, 1), (1, 1), (2, 1), (2, 16)):
            result = run((*launcher, executable), expected, workers=workers, capacity=capacity)
            if result.stdout or result.stderr != diagnostic:
                raise AssertionError(f"{name} diagnostic mismatch with {workers} workers: {result.stderr!r}")
    for name, workers in zip(PROBE_NAMES, (1, 2, 1), strict=True):
        for _ in range(4):
            run((*launcher, directory / (name + suffix)), 42, workers=workers, capacity=workers)
    print(f"{target}: task fixtures, overlap probes and 64-record probe passed")


def check(args, directory):
    for name, body in REJECT.items():
        source = directory / f"{name}.dew"
        source.write_text(DECLARATIONS + f"pub fn invalid(seed: U32) -> U32 {{\n{body}\n}}\n")
        for target in ("x86_64", "wasm32-wasi"):
            result = run((args.compiler, f"-Dtarget={target}", source), 1)
            if (result.stdout or b"unsupported or invalid source\n" not in result.stderr
                    or b"--> " not in result.stderr or b"^\n" not in result.stderr):
                raise AssertionError(f"missing source diagnostic for {name} on {target}")

    sources = task_sources(directory)
    host = f"{native_host_os()}-{native_host_arch()}"
    targets = tuple(args.native_target or NATIVE_TARGETS)
    stage_flags = {
        target: target.startswith("macos-") and native_host_os() != "macos" and args.macos_sdk is None
        for target in targets
    }
    workers = min(len(targets) + 1, max(1, os.cpu_count() or 4))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        build_futures = {
            target: pool.submit(build_native, args, directory / target, target, sources,
                                stage_mac=stage_flags[target])
            for target in targets
        }
        wasi_future = pool.submit(
            check_wasi, args, directory,
            tuple((source, expected) for source, (_, expected, _) in zip(sources, TASK_CASES, strict=True))
        )
        for target in targets:
            build_futures[target].result()
            if target == host:
                verify_native(directory / target, target)
            elif target == "linux-aarch64" and native_host_os() == "linux" and args.qemu_aarch64:
                verify_native(directory / target, target, (args.qemu_aarch64,))
            elif target == "linux-riscv64" and native_host_os() == "linux" and args.qemu_riscv64:
                verify_native(directory / target, target,
                              (args.qemu_riscv64, "-cpu", "rv64,v=true,vext_spec=v1.0,vlen=128,elen=64"))
            elif target == "windows-x86_64" and args.wine:
                verify_native(directory / target, target, (args.wine,))
            elif stage_flags[target]:
                print(f"{target}: compiled Mach-O task objects. Linking requires --macos-sdk or macOS.")
            else:
                print(f"{target}: linked task fixtures, overlap probes and 64-record probe")
        wasi_future.result()
    print("WASI serial task fixtures and task diagnostics passed")


def build_desktop(args):
    targets = tuple(args.native_target or DESKTOP_TARGETS)
    if any(target not in DESKTOP_TARGETS for target in targets):
        raise ValueError("--build-desktop requires macOS or Windows targets")
    output = args.build_desktop.resolve()
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="dewdrop-task-sources-") as scratch:
        sources = task_sources(Path(scratch))
        workers = min(len(targets), max(1, os.cpu_count() or 4))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [
                (target, target.startswith("macos-"),
                 pool.submit(build_native, args, output / target, target, sources,
                             stage_mac=target.startswith("macos-")))
                for target in targets
            ]
            for target, stage_mac, future in futures:
                future.result()
                print(f"{target}: {'compiled Mach-O objects' if stage_mac else 'linked PE executables'}")


def verify_desktop(args):
    system, arch = native_host_os(), native_host_arch()
    target = f"{system}-{arch}"
    if target not in DESKTOP_TARGETS:
        raise ValueError("--verify-desktop requires a native macOS or Windows host")
    directory = args.verify_desktop.resolve() / target
    if system == "windows":
        verify_native(directory, target)
        return

    sdk = macos_sdk(args.macos_sdk)
    with tempfile.TemporaryDirectory(prefix="dewdrop-task-binaries-") as scratch:
        output = Path(scratch)
        task_names = tuple(name for name, _, _ in TASK_CASES)
        for name in (*task_names, *PROBE_NAMES):
            bundle = directory / f"{name}.objects"
            objects = sorted(bundle.glob("*.obj"))
            if not objects:
                raise FileNotFoundError(f"missing object bundle: {bundle}")
            link_macos_objects(args, arch, sdk, objects, output / name)
        verify_native(output, target)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=Path("build/dewdrop-dew"))
    add_task_link_options(parser)
    parser.add_argument("--wine")
    parser.add_argument("--qemu-aarch64", default=shutil.which("qemu-aarch64") or
                        shutil.which("qemu-aarch64-static"))
    parser.add_argument("--qemu-riscv64", default=shutil.which("qemu-riscv64") or
                        shutil.which("qemu-riscv64-static"))
    parser.add_argument("--native-target", action="append", choices=NATIVE_TARGETS)
    desktop = parser.add_mutually_exclusive_group()
    desktop.add_argument("--build-desktop", type=Path, metavar="DIRECTORY",
                         help="stage desktop task fixtures for validation on native CI runners")
    desktop.add_argument("--verify-desktop", type=Path, metavar="DIRECTORY",
                         help="validate staged task fixtures on the current desktop host")
    args = parser.parse_args()
    args.compiler = args.compiler.resolve()
    if args.build_desktop is not None:
        build_desktop(args)
    elif args.verify_desktop is not None:
        verify_desktop(args)
    else:
        with tempfile.TemporaryDirectory(prefix="dewdrop-scoped-tasks-") as name:
            check(args, Path(name))


if __name__ == "__main__":
    main()
