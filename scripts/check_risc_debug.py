"""Exercise Linux AArch64 and RV64 source debugging through QEMU user mode."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import platform as system_platform
import re
import subprocess
import tempfile
import time

from check_debug_probe import TIMEOUT, expect, run
from check_native_debug import MAIN, BUMP, SETTINGS, build, cli_check, dap_check
from check_native_runtime import (build_callback_bridge, build_profile, check_arrays, check_callback_bridge,
                                  check_failure, check_tasks, lldb_check)
from check_native_values import VALUES, cli_values, dap_values
from link_native import ROOT
from native_link import C_FLAGS


@contextmanager
def guest(emulator, cpu, program, status, *, workers=None, failure=False):
    if emulator is None:
        yield None
        return
    with tempfile.TemporaryDirectory(prefix="dew-gdb-") as directory:
        socket = Path(directory) / "guest.sock"
        environment = os.environ | ({"DEW_TASK_WORKERS": str(workers), "DEW_TASK_QUEUE": "1"}
                                    if workers is not None else {})
        with subprocess.Popen(
            (emulator, *cpu, "-g", socket, program), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=environment
        ) as process:
            try:
                deadline = time.monotonic() + TIMEOUT
                while not socket.is_socket():
                    if process.poll() is not None:
                        raise AssertionError(process.stderr.read().decode())
                    if time.monotonic() >= deadline:
                        raise TimeoutError(f"{emulator} did not start its debugger endpoint")
                    time.sleep(0.01)
                yield f"process connect -p gdb-remote unix-connect://{socket}"
                stdout, stderr = process.communicate(timeout=TIMEOUT)
                if process.returncode != status:
                    raise AssertionError(f"{emulator} exited with {process.returncode}, wanted {status}: {stderr!r}")
                if failure:
                    expect((stdout, stderr), (b"", b"trap: assertion failed\n"))
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()


def check_artifact(args, program, emulator, cpu, status, cli, dap):
    verified = run(args.dwarfdump, "--verify", program, capture_output=True, text=True)
    if "No errors." not in verified.stdout:
        raise AssertionError(verified.stdout)
    command = (emulator, *cpu, program) if emulator else (program,)
    expect(subprocess.run(command, timeout=TIMEOUT).returncode, status)
    with guest(emulator, cpu, program, status) as connect:
        cli(args.lldb, program, connect)
    with guest(emulator, cpu, program, status) as connect:
        dap(args.adapter, program, connect)


def check_frames(lldb, program, connect):
    disassembly = run(lldb, "--batch", "--no-lldbinit", program, "-o", "disassemble -n bump",
                      capture_output=True, text=True).stdout
    entry = re.search(r"(0x[0-9a-f]+)\]? <\+0>:", disassembly)
    returned = re.search(r"(0x[0-9a-f]+)\]? <\+\d+>:\s+ret(?:\s|$)", disassembly)
    if entry is None or returned is None:
        raise AssertionError(disassembly)
    launch = connect or "process launch --stop-at-entry"
    actions = (*SETTINGS, launch, f"breakpoint set -a {entry[1]}", f"breakpoint set -a {returned[1]}",
               "continue", "thread backtrace", "stepi", "thread backtrace", "continue",
               "thread backtrace", "breakpoint delete 1 2", "continue")
    options = [part for command in actions for part in ("-o", command)]
    result = subprocess.run((lldb, "--batch", "--no-lldbinit", program, *options),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=TIMEOUT)
    output = result.stdout
    rows = re.findall(r"frame #1: .*caller\(input=4\) at main.dew:7:13", output)
    if result.returncode or len(rows) != 3 or "exited with status = 75" not in output:
        raise AssertionError(output)


def check_worker(args, compiler, work, emulator):
    provider = work / "worker.o"
    run(args.clang, "--target=aarch64-linux-gnu", *C_FLAGS, "-DPROBE_WORKERS=1",
        "-fno-omit-frame-pointer", "-funwind-tables", "-c", ROOT / "scripts/native_task_probe.c", "-o", provider)
    program = work / "worker"
    build(compiler, "dew", program, "--debug-runtime", "inspect", "--link-object", provider,
          sources=(ROOT / "fixtures/scoped-task-probe.dew",), platform="linux-aarch64")
    with guest(emulator, (), program, 42, workers=1) as connect:
        launch = (connect, "continue") if connect else ("run",)
        actions = ("settings set target.env-vars DEW_TASK_WORKERS=1 DEW_TASK_QUEUE=1",
                   "breakpoint set --name dh_task_rendezvous", *launch,
                   "@worker-frame", "breakpoint delete 1", "continue")
        lldb_check(args.lldb, program, actions, ("worker-frame",))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build" / "dewdrop")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--qemu-aarch64", default="qemu-aarch64-static")
    parser.add_argument("--qemu-riscv64", default="qemu-riscv64-static")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--native", action="store_true", help="use local Linux process control on AArch64 or RV64")
    args = parser.parse_args()
    targets = (
        ("linux-aarch64", args.qemu_aarch64, (), args.bootstrap, "bootstrap"),
        ("linux-aarch64", args.qemu_aarch64, (), args.compiler, "dew"),
        ("linux-riscv64", args.qemu_riscv64, ("-cpu", "rv64,v=true,vext_spec=v1.0,vlen=128,elen=64"),
         args.bootstrap, "bootstrap"),
    )
    if args.native:
        host = f"{system_platform.system().lower()}-{system_platform.machine()}"
        targets = tuple((target, None, (), compiler, kind) for target, _, _, compiler, kind in targets if target == host)
        if not targets:
            parser.error("--native requires an AArch64 or RV64 Linux host")
    with tempfile.TemporaryDirectory(prefix="dewdrop-risc-debug-") as directory:
        for platform, emulator, cpu, compiler, kind in targets:
            source = Path(directory) / f"{platform}-{kind}-source"
            values = Path(directory) / f"{platform}-{kind}-values"
            build(compiler, kind, source, sources=(MAIN, BUMP), platform=platform)
            build(compiler, kind, values, sources=(VALUES,), platform=platform)
            check_artifact(args, source, emulator, cpu, 75, cli_check, dap_check)
            with guest(emulator, cpu, source, 75) as connect:
                check_frames(args.lldb, source, connect)
            check_artifact(args, values, emulator, cpu, 42, cli_values, dap_values)
            print(f"{platform} {kind}: DWARF, guest exit, stock LLDB and lldb-dap source/value checks passed")
            for fixture, status, check in (("failure.dew", 70, check_failure), ("runtime_values.dew", 42, check_arrays)):
                program = source.with_name(f"{source.stem}-{fixture}")
                build_profile(compiler, kind, program, fixture, platform=platform)
                with guest(emulator, cpu, program, status, failure=status == 70) as connect:
                    check(args.lldb, program, connect)
            if kind == "bootstrap":
                bridge = build_callback_bridge(compiler, args.clang, Path(directory), platform)
                with guest(emulator, cpu, bridge, 42) as connect:
                    check_callback_bridge(args.lldb, bridge, connect)
                print(f"{platform} {kind}: owner callback and indirect bridge unwind passed")
            if platform == "linux-aarch64" and kind == "dew":
                tasks = source.with_name(f"{source.stem}-tasks")
                build_profile(compiler, kind, tasks, "tasks.dew", platform=platform)
                for workers in (0, 1, 2):
                    env = os.environ | {"DEW_TASK_WORKERS": str(workers), "DEW_TASK_QUEUE": "1"}
                    command = (emulator, *cpu, tasks) if emulator else (tasks,)
                    expect(subprocess.run(command, env=env, timeout=TIMEOUT).returncode, 42)
                with guest(emulator, cpu, tasks, 42, workers=0) as connect:
                    check_tasks(args.lldb, tasks, connect)
                check_worker(args, compiler, Path(directory), emulator)
            print(f"{platform} {kind}: checked failure, array relocation and applicable task checks passed")


if __name__ == "__main__":
    main()
