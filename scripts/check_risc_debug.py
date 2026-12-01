"""Stage and exercise Linux AArch64 and RV64 debug fixtures."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

from build_debug import verify_linux
from check_debug_bundle import configure_source_breakpoints
from check_debug_probe import TIMEOUT, expect, run
from check_dew_debugger import (build_thread_control, check_attach_wait, checked_data, checked_failure,
                                check_thread_control, compound_values, generic_breakpoints, hardware_fault,
                                mismatched_attach, output_bytes, restart_and_disconnect, short_task_steps,
                                source_steps, source_values, statement_steps, task_steps)
from check_native_debug import MAIN, BUMP, SETTINGS, SOURCES, build, cli_check, dap_check
from check_native_runtime import (build_callback_bridge, check_arrays, check_callback_bridge,
                                  check_failure, check_tasks, check_worker_frame, lldb_check,
                                  source_breakpoint)
from check_native_values import VALUES, cli_values, dap_values
from link_native import FORMATS, ROOT, object_sections
from native_link import C_FLAGS
from self_host_matrix import native_host_arch, native_host_os


FIXTURES = ROOT / "fixtures"
RECORDED_SOURCE = "/dew-debug-fixtures"
SOURCE_OPTIONS = ("--debug-prefix-map", f"{FIXTURES}={RECORDED_SOURCE}")
SOURCE_MAP = ((RECORDED_SOURCE, FIXTURES.as_posix()),)
SOURCE_SETTINGS = (f'settings set target.source-map "{RECORDED_SOURCE}" "{FIXTURES.as_posix()}"',)
CONTROL_CASES = ("attach_wait", "hardware_fault", "output")
DAP_FIXTURES = ("statement_steps", "generic_breakpoints", "aggregates")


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


def check_artifact(args, target, program, emulator, cpu, status, cli, dap):
    companion = program.with_suffix(".debug")
    machine = FORMATS[target][0]
    executable = object_sections(program.read_bytes(), machine, kind=2)
    if executable.get(".note.gnu.build-id", (None, b""))[1] != verify_linux(companion, machine):
        raise ValueError(f"{program.name} split DWARF build ID does not match the executable")
    if ".debug_info" in executable:
        raise AssertionError(f"{program.name} still contains its unsplit debug information")
    verified = run(args.dwarfdump, "--verify", companion, capture_output=True, text=True)
    if "No errors." not in verified.stdout:
        raise AssertionError(verified.stdout)
    command = (emulator, *cpu, program) if emulator else (program,)
    expect(subprocess.run(command, timeout=TIMEOUT).returncode, status)
    with guest(emulator, cpu, program, status) as connect:
        cli(args.lldb, program, connect, settings=SOURCE_SETTINGS)
    with guest(emulator, cpu, program, status) as connect:
        dap(args.adapter, program, connect, settings=SOURCE_SETTINGS)


def check_frames(lldb, program, connect):
    disassembly = run(lldb, "--batch", "--no-lldbinit", program, "-o", "disassemble -n bump",
                      capture_output=True, text=True).stdout
    entry = re.search(r"(0x[0-9a-f]+)\]? <\+0>:", disassembly)
    returned = re.search(r"(0x[0-9a-f]+)\]? <\+\d+>:\s+ret(?:\s|$)", disassembly)
    if entry is None or returned is None:
        raise AssertionError(disassembly)
    launch = connect or "process launch --stop-at-entry"
    actions = (*SETTINGS, *SOURCE_SETTINGS, launch, "image show-unwind -n _start",
               f"breakpoint set -a {entry[1]}", f"breakpoint set -a {returned[1]}",
               "continue", "thread backtrace", "stepi", "thread backtrace", "continue",
               "thread backtrace", "breakpoint delete 1 2", "continue")
    options = [part for command in actions for part in ("-o", command)]
    result = subprocess.run((lldb, "--batch", "--no-lldbinit", program, *options),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=TIMEOUT)
    output = result.stdout
    rows = re.findall(r"frame #1: .*caller\(input=4\) at main.dew:7:13", output)
    if (result.returncode or len(rows) != 3 or "eh_frame UnwindPlan:" not in output or
            "exited with status = 75" not in output):
        raise AssertionError(output)


def check_code_publish(lldb, program, connect):
    disassembly = run(lldb, "--no-lldbinit", "--batch", program, "-o", "disassemble -n dd_os_publish",
                      capture_output=True, text=True).stdout
    returned = re.search(r"(0x[0-9a-f]+)\]? <\+\d+>:\s+ret(?:\s|$)", disassembly)
    if returned is None:
        raise AssertionError(disassembly)
    launch = connect or "process launch --stop-at-entry"
    actions = (
        launch, "image show-unwind -n dd_os_publish",
        f"breakpoint set --address {returned[1]}", "continue", "@commit-return", "breakpoint disable 1",
        "breakpoint set --name dd_os_publish --skip-prologue false", source_breakpoint("root_values.dew", 12),
        "continue", "@publish-entry", "breakpoint enable 1",
        "stepi", "@publish-prologue", "continue", "@publish-return",
        "continue", "@root-and-lease", "breakpoint delete 1 2 3", "continue",
    )
    checks = ("commit-return", "publish-entry", "publish-prologue", "publish-return", "root-and-lease")
    output = lldb_check(lldb, program, actions, checks, settings=SOURCE_SETTINGS)
    if "eh_frame UnwindPlan:" not in output:
        raise AssertionError(output)


def stage(args, target, compiler, kind, work):
    work.mkdir(parents=True)
    for name, sources in (("source", (MAIN, BUMP)), ("values", (VALUES,))):
        build(compiler, kind, work / name, "--directory", *SOURCE_OPTIONS, sources=sources, platform=target)
    for name in ("failure", "runtime_values"):
        build(compiler, kind, work / name, "--debug-runtime", "inspect", *SOURCE_OPTIONS,
              sources=(SOURCES / f"{name}.dew",), platform=target)
    for name in DAP_FIXTURES:
        options = ("--debug-runtime", "inspect") if name == "aggregates" else ()
        build(compiler, kind, work / name, *options, *SOURCE_OPTIONS,
              sources=(SOURCES / f"{name}.dew",), platform=target)
    if target == "linux-riscv64":
        build(compiler, kind, work / "root_values", "--debug-runtime", "inspect", *SOURCE_OPTIONS,
              sources=(SOURCES / "root_values.dew",), platform=target)
    with tempfile.TemporaryDirectory(prefix="dew-risc-provider-", dir=work) as temporary:
        scratch = Path(temporary)
        if kind == "bootstrap":
            callback = build_callback_bridge(compiler, args.clang, scratch, target, *SOURCE_OPTIONS)
            callback.rename(work / "bridge-callback")
            arch = target.removeprefix("linux-")
            flags = ("-march=rv64imafd", "-mabi=lp64d") if arch == "riscv64" else ()
            for name in CONTROL_CASES:
                options = ()
                if name != "output":
                    provider = scratch / f"{name}.o"
                    run(args.clang, f"--target={arch}-linux-gnu", *flags, *C_FLAGS,
                        "-fno-optimize-sibling-calls", "-funwind-tables",
                        "-c", SOURCES / f"{name}_host.c", "-o", provider)
                    options = ("--link-object", provider)
                build(compiler, kind, work / name, "--debug-runtime", "inspect", *SOURCE_OPTIONS, *options,
                      sources=(SOURCES / f"{name}.dew",), platform=target)
        else:
            build(compiler, kind, work / "tasks", "--debug-runtime", "inspect", *SOURCE_OPTIONS,
                  sources=(SOURCES / "tasks.dew",), platform=target)
            provider = scratch / "worker.o"
            run(args.clang, "--target=aarch64-linux-gnu", *C_FLAGS, "-DPROBE_WORKERS=1", "-fno-omit-frame-pointer",
                "-funwind-tables", "-c", ROOT / "scripts/native_task_probe.c", "-o", provider)
            build(compiler, kind, work / "worker", "--debug-runtime", "inspect", "--link-object", provider,
                  *SOURCE_OPTIONS, sources=(FIXTURES / "scoped-task-probe.dew",), platform=target)
            control = build_thread_control(compiler, args.clang, scratch, target, *SOURCE_OPTIONS)
            control.rename(work / "thread-control")
            input_provider = scratch / "task-input.o"
            run(args.clang, "--target=aarch64-linux-gnu", *C_FLAGS, "-funwind-tables",
                "-c", SOURCES / "attach_wait_host.c", "-o", input_provider)
            build(compiler, kind, work / "short_tasks", "--debug-runtime", "inspect", *SOURCE_OPTIONS,
                  "--link-object", input_provider, sources=(SOURCES / "short_tasks.dew",), platform=target)


def check(args, target, kind, work, emulator, cpu):
    source, values = (work / name / name for name in ("source", "values"))
    # Artifact transfer may drop executable permissions. Restore them in the replay copy.
    cases = (("bridge-callback", *CONTROL_CASES) if kind == "bootstrap"
             else ("tasks", "worker", "thread-control", "short_tasks"))
    if target == "linux-riscv64":
        cases += ("root_values",)
    for program in (source, values, *(work / name for name in ("failure", "runtime_values", *DAP_FIXTURES, *cases))):
        program.chmod(0o755)
    check_artifact(args, target, source, emulator, cpu, 75, cli_check, dap_check)
    if emulator is None:
        configure_source_breakpoints(source, SOURCE_MAP, execute=True)
        for description, test, program in (
            ("exact scalar, Unit, SIMD and caller values", source_values, values),
            ("conditions, logpoints and source steps", source_steps, source),
            ("same-line statement steps", statement_steps, work / "statement_steps"),
            ("generic and exact source breakpoints", generic_breakpoints, work / "generic_breakpoints"),
            ("restart and process ownership", restart_and_disconnect, source),
            ("bounded array inspection and evaluation", checked_data, work / "runtime_values"),
            ("aggregate and variant inspection", compound_values, work / "aggregates"),
        ):
            test(program, SOURCE_MAP)
            print(f"{target} {kind}: Dew DAP {description} passed")
    with guest(emulator, cpu, source, 75) as connect:
        check_frames(args.lldb, source, connect)
    check_artifact(args, target, values, emulator, cpu, 42, cli_values, dap_values)
    print(f"{target} {kind}: split DWARF, exit, stock LLDB and lldb-dap source/value checks passed")
    with guest(emulator, cpu, work / "failure", 70, failure=True) as connect:
        check_failure(args.lldb, work / "failure", connect)
    if emulator is None:
        checked_failure(work / "failure", SOURCE_MAP)
    with guest(emulator, cpu, work / "runtime_values", 42) as connect:
        check_arrays(args.lldb, work / "runtime_values", connect, settings=SOURCE_SETTINGS)
    if kind == "bootstrap":
        if emulator is None:
            attach = work / "attach_wait"
            check_attach_wait(attach, SOURCE_MAP)
            mismatched_attach(attach, source, SOURCE_MAP)
            output_bytes(work / "output")
            hardware_fault(work / "hardware_fault", SOURCE_MAP)
            print(f"{target} {kind}: local attach, pause, detach, native fault and binary output checks passed")
        with guest(emulator, cpu, work / "bridge-callback", 42) as connect:
            check_callback_bridge(args.lldb, work / "bridge-callback", connect, settings=SOURCE_SETTINGS)
        print(f"{target} {kind}: owner callback and indirect bridge unwind passed")
        if target == "linux-riscv64":
            with guest(emulator, cpu, work / "root_values", 42) as connect:
                check_code_publish(args.lldb, work / "root_values", connect)
            print(f"{target} {kind}: code publication unwind and read-only lease inspection passed")
    else:
        tasks, worker = work / "tasks", work / "worker"
        for workers in (0, 1, 2):
            env = os.environ | {"DEW_TASK_WORKERS": str(workers), "DEW_TASK_QUEUE": "1"}
            command = (emulator, *cpu, tasks) if emulator else (tasks,)
            expect(subprocess.run(command, env=env, timeout=TIMEOUT).returncode, 42)
        with guest(emulator, cpu, tasks, 42, workers=0) as connect:
            check_tasks(args.lldb, tasks, connect, settings=SOURCE_SETTINGS)
        with guest(emulator, cpu, worker, 42, workers=1) as connect:
            check_worker_frame(args.lldb, worker, connect, linux_root=True)
        if emulator is None:
            check_thread_control(work / "thread-control", SOURCE_MAP)
            print(f"{target} {kind}: local DAP worker interruption, stepping and host-call pause passed")
            task_steps(tasks, SOURCE_MAP)
            short_task_steps(work / "short_tasks", SOURCE_MAP)
            print(f"{target} {kind}: Dew DAP task entry, history and short-child stops with zero, one and two workers passed")
    print(f"{target} {kind}: checked failure, array relocation and applicable task checks passed")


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
    parser.add_argument("--arch", choices=("aarch64", "riscv64"), action="append")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="build the Linux RISC fixtures into a new directory")
    mode.add_argument("--verify-artifacts", type=Path, help="check fixtures produced by --output")
    parser.add_argument("--native", action="store_true", help="use local Linux process control on AArch64 or RV64")
    args = parser.parse_args()
    targets = (
        ("linux-aarch64", args.qemu_aarch64, (), args.bootstrap, "bootstrap"),
        ("linux-aarch64", args.qemu_aarch64, (), args.compiler, "dew"),
        ("linux-riscv64", args.qemu_riscv64, ("-cpu", "rv64,v=true,vext_spec=v1.0,vlen=128,elen=64"),
         args.bootstrap, "bootstrap"),
    )
    if args.arch:
        targets = tuple(entry for entry in targets if entry[0].removeprefix("linux-") in args.arch)
    if args.native:
        arch = native_host_arch()
        host = f"{native_host_os()}-{arch}"
        targets = tuple((target, None, (), compiler, kind) for target, _, _, compiler, kind in targets if target == host)
        if not targets or args.output or any(requested != arch for requested in (args.arch or ())):
            parser.error("--native requires a matching AArch64 or RV64 Linux host and an execution test")
    if args.output:
        output = args.output.resolve()
        if output.exists():
            parser.error("--output must be a new directory")
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".dew-risc-stage-", dir=output.parent) as temporary:
            staged = Path(temporary) / "artifacts"
            for target, _, _, compiler, kind in targets:
                stage(args, target, compiler, kind, staged / target / kind)
            staged.rename(output)
        print(f"Linux RISC debug fixtures written to {output}")
        return
    with tempfile.TemporaryDirectory(prefix="dewdrop-risc-debug-") as directory:
        for target, emulator, cpu, compiler, kind in targets:
            work = Path(directory) / target / kind
            if args.verify_artifacts:
                shutil.copytree(args.verify_artifacts / target / kind, work)
            else:
                stage(args, target, compiler, kind, work)
            check(args, target, kind, work, emulator, cpu)


if __name__ == "__main__":
    main()
