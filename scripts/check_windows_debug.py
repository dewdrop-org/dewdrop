"""Check the paired PE/PDB, symbol scopes and unwind for Dew Windows output."""

import argparse
import faulthandler
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from unittest.mock import patch

from build_debug import verify_desktop
from check_debug_bundle import build_package, configure_source_breakpoints, unpack_bundle
from check_debug_probe import TIMEOUT, expect, run
from check_dew_debugger import (adapter, check_attach_wait, check_thread_control, checked_data, checked_failure,
                                checked_lldb_commands, checked_worker_failure, compound_values, editor_loss,
                                expression, failed_attach, finish, frame,
                                generic_breakpoints, hardware_fault, mismatched_attach, output_bytes, prepare,
                                request_and_stop, restart_and_disconnect, run_entry, short_task_steps, source_steps,
                                source_values, start, statement_steps, stopped, task_steps)
from check_native_debug import MAIN, BUMP, SOURCES, cli_check, dap_check
from check_native_runtime import (check_arrays, check_callback_bridge, check_failure, check_instruction_frames,
                                  check_tasks, check_worker_frame)
from check_native_values import VALUES, cli_values, dap_values
from debug_runtime_layout import MAGIC
from native_image import debug_image, pe_columns
from link_native import FORMATS, ROOT
from native_link import C_FLAGS
from self_host_matrix import native_host_arch, native_host_os


FIXTURES = ROOT / "fixtures"
RECORDED_SOURCE = "/dew-debug-fixtures"
SOURCE_MAP = ((RECORDED_SOURCE, FIXTURES.as_posix()),)
SOURCE_SETTINGS = (f'settings set target.source-map "{RECORDED_SOURCE}" "{FIXTURES.as_posix()}"',)
ARCHITECTURES = ("x86_64", "aarch64")


def cases(kind):
    fixtures = {
        "debuggee": (MAIN, BUMP),
        "run-entry": (SOURCES / "entry_run.dew",),
        "launch-settings": (SOURCES / "launch_settings.dew",),
        "source-values": (VALUES,),
        "statement-steps": (SOURCES / "statement_steps.dew",),
        "generic-breakpoints": (SOURCES / "generic_breakpoints.dew",),
        "aggregates": (SOURCES / "aggregates.dew",),
        "checked-values": (SOURCES / "runtime_values.dew",),
        "checked-failure": (SOURCES / "failure.dew",),
    }
    if kind == "dew":
        fixtures["scoped-tasks"] = (SOURCES / "tasks.dew",)
        fixtures["short-tasks"] = (SOURCES / "short_tasks.dew",)
        fixtures["thread-control"] = (SOURCES / "thread_control.dew",)
        fixtures["worker-failure"] = (SOURCES / "worker_failure.dew",)
        fixtures["worker"] = (FIXTURES / "scoped-task-probe.dew",)
    else:
        fixtures["bridge-callback"] = (SOURCES / "bridge_callback.dew",)
        fixtures["attach-wait"] = (SOURCES / "attach_wait.dew",)
        fixtures["output"] = (SOURCES / "output.dew",)
        fixtures["hardware-fault"] = (SOURCES / "hardware_fault.dew",)
    return fixtures


def stage(compiler, kind, target, directory, clang):
    directory.mkdir(parents=True)
    mapping = f"{FIXTURES}={RECORDED_SOURCE}"
    arch = target.removeprefix("windows-")
    with tempfile.TemporaryDirectory(prefix="dew-windows-build-") as temporary:
        work = Path(temporary)
        for name, sources in cases(kind).items():
            options = ()
            if name == "worker":
                provider = work / "worker.obj"
                run(clang, f"--target={arch}-windows-gnu", *C_FLAGS, "-DPROBE_WORKERS=1",
                    "-fno-omit-frame-pointer", "-funwind-tables",
                    "-c", ROOT / "scripts/native_task_probe.c", "-o", provider)
                options = ("--link-object", provider)
            elif name in ("attach-wait", "bridge-callback", "hardware-fault", "launch-settings", "short-tasks",
                          "thread-control", "worker-failure"):
                provider = work / f"{name}.obj"
                host = {"short-tasks": "attach_wait", "worker-failure": "thread_control"}.get(name, name.replace("-", "_"))
                frame_flags = (("-fno-omit-frame-pointer", "-g", "-gcodeview", f"-fdebug-prefix-map={mapping}")
                               if host == "thread_control" else ())
                run(clang, f"--target={arch}-windows-gnu", *C_FLAGS, *frame_flags, "-fno-optimize-sibling-calls",
                    "-funwind-tables", "-c", SOURCES / f"{host}_host.c", "-o", provider)
                options = ("--link-object", provider)
            build_package(compiler, kind, target, directory / f"{name}.zip", sources, "--bundle",
                          "--debug-prefix-map", mapping, *options)
        repeat = work / "debuggee.zip"
        build_package(compiler, kind, target, repeat, (MAIN, BUMP), "--bundle", "--debug-prefix-map", mapping)
        if repeat.read_bytes() != (directory / repeat.name).read_bytes():
            raise AssertionError("Windows debug bundle changed across temporary build paths")


def lldb(args, program, *commands):
    options = [part for command in commands for part in ("-o", command)]
    return run(args.lldb, "--batch", "--no-lldbinit", program, *options, capture_output=True, text=True).stdout


def launch_settings(program):
    inherited = {"DEW_DEBUG_UPDATE": "x", "DEW_DEBUG_REMOVE": "r"}
    overrides = {"dew_debug_update": "y", "DeW_DeBuG_ReMoVe": None, "dew_debug_add": "a"}
    with (
        tempfile.TemporaryDirectory(prefix="dew launch café ") as temporary,
        patch.dict(os.environ, inherited),
        adapter() as (_, client),
    ):
        cwd = Path(temporary)
        (cwd / "working directory.txt").write_bytes(b"c")
        stdin = cwd / "input with spaces.txt"
        stdin.write_bytes(b"i")
        prepare(client, program, args=["callback-trap"], cwd=str(cwd), stdin=str(stdin), stopOnEntry=True,
                sourceMap=list(SOURCE_MAP), env=overrides)
        start(client)
        thread = stopped(client, "entry")["threadId"]
        initial = frame(client, thread, "run", 4)
        expect(Path(initial["source"]["path"]), SOURCES / "launch_settings.dew")
        expect(expression(client, "mode", initial["id"]), "2")
        request_and_stop(client, "next", "step", threadId=thread)
        current = frame(client, thread, "run", 5)
        expect(expression(client, "observed", current["id"]), "42")
        client.request("continue", threadId=thread)
        finish(client, 0)


def check(args, kind, artifacts, work, target, execute):
    programs = {}
    for name in cases(kind):
        program = unpack_bundle(artifacts / f"{name}.zip", work / name, target)
        verify_desktop(args, program, "windows", FORMATS[target][0])
        image = program.read_bytes()
        if MAGIC not in image:
            raise AssertionError(f"{name} has no linked PE inspection descriptor")
        if not pe_columns(image):
            raise AssertionError(f"{name} has no linked Dew statement columns")
        programs[name] = program
    program = programs["debuggee"]
    pdb = run(args.pdbutil, "dump", "-summary", "-symbols", "-types", "-l", program.with_suffix(".pdb"),
              capture_output=True, text=True).stdout
    unwind = run(args.readobj, "--unwind", program, capture_output=True, text=True).stdout
    for symbol in ("S_DEFRANGE_REGISTER_REL", "S_LOCAL", "main.dew", "bump.dew", "Has IDs: true"):
        if symbol not in pdb:
            raise AssertionError(f"missing {symbol} in the linked Dew PDB")
    if "RuntimeFunction" not in unwind or ("PUSH_NONVOL" not in unwind and "Prologue [" not in unwind):
        raise AssertionError("the linked PE has no generated runtime unwind records")
    startup = lldb(args, program, "disassemble -n mainCRTStartup",
                   "breakpoint set --name dd_debug_windows_main --skip-prologue false")
    entry = re.search(r"Breakpoint 1: .*address = (0x[0-9a-f]+)", startup)
    calls = re.findall(r"\b(?:callq?|bl)\s+(0x[0-9a-f]+)", startup)
    if entry is None or int(entry[1], 16) not in {int(address, 16) for address in calls}:
        raise AssertionError(f"Windows startup does not enter the Dew inspection wrapper:\n{startup}")
    lines = lldb(args, program, "breakpoint set -f main.dew -l 7", "breakpoint set -f bump.dew -l 2",
                 "breakpoint set -n bump --skip-prologue false")
    for position in ("main.dew:7", "bump.dew:2", "bump.dew:1"):
        if f" at {position}" not in lines:
            raise AssertionError(lines)
    address = re.search(r"Breakpoint 1: .*address = (0x[0-9a-f]+)", lines)
    if address is None:
        raise AssertionError(lines)
    scopes = lldb(args, program, f"image lookup -v -a {address[1]}")
    if scopes.count('name = "total"') != 2 or 'name = "input"' not in scopes or "DW_OP_breg" not in scopes:
        raise AssertionError(scopes)
    configure_source_breakpoints(program, SOURCE_MAP, execute=execute)
    entry = programs["run-entry"]
    stops = lldb(args, entry, "breakpoint set -f entry_run.dew -l 2", "breakpoint list 1")
    if "entry_run.dew:2" not in stops or "no locations" in stops:
        raise AssertionError(stops)
    launch = programs["launch-settings"]
    stops = lldb(args, launch, "breakpoint set -f launch_settings.dew -l 5", "breakpoint list 1")
    if "launch_settings.dew:5" not in stops or "no locations" in stops:
        raise AssertionError(stops)
    scalar_program = programs["source-values"]
    records = run(args.pdbutil, "dump", "-types", scalar_program.with_suffix(".pdb"),
                  capture_output=True, text=True).stdout
    for kind_name, type_name in (("LF_ENUM", "Unit"), ("LF_STRUCTURE", "V128"), ("LF_STRUCTURE", "F16x8")):
        if not re.search(rf"{kind_name} .*`{type_name}`", records):
            raise AssertionError(f"missing {kind_name} for {type_name} in the linked Dew PDB")
    stops = lldb(args, scalar_program, "breakpoint set -f values.dew -l 23")
    if " at values.dew:23" not in stops:
        raise AssertionError(stops)
    statement_steps(programs["statement-steps"], SOURCE_MAP, execute=execute)
    generic_breakpoints(programs["generic-breakpoints"], SOURCE_MAP, execute=execute, restart=True)
    aggregates = programs["aggregates"]
    if not debug_image(aggregates.read_bytes())[2]:
        raise AssertionError("the aggregate type table is absent from the linked PE")
    stops = lldb(args, aggregates, "breakpoint set -f aggregates.dew -l 19", "breakpoint list 1")
    if " at aggregates.dew:19" not in stops:
        raise AssertionError(stops)
    if execute:
        print(f"{target} {kind}: checking native instruction unwind and Dew source and value behavior")
        check_instruction_frames(args.lldb, program, settings=SOURCE_SETTINGS)
        source_steps(program, SOURCE_MAP)
        cli_values(args.lldb, scalar_program, settings=SOURCE_SETTINGS, windows=True)
        dap_values(args.adapter, scalar_program, settings=SOURCE_SETTINGS, windows=True)
        source_values(scalar_program, SOURCE_MAP)
        compound_values(aggregates, SOURCE_MAP)
        run_entry(entry, SOURCE_MAP)
        print(f"{target} {kind}: checking native arguments, environment, working directory and redirected input")
        launch_settings(launch)
        print(f"{target} {kind}: checking native restart, disconnect and editor loss")
        restart_and_disconnect(program, SOURCE_MAP)
        editor_loss(program, SOURCE_MAP)
    values = programs["checked-values"]
    if not debug_image(values.read_bytes())[2]:
        raise AssertionError("the checked type table is absent from the linked PE")
    if execute:
        checked_lldb_commands(args.lldb, values, SOURCE_SETTINGS)
    mismatched = work / "wrong-symbols"
    mismatched.mkdir()
    alien_program = mismatched / program.name
    shutil.copyfile(program, alien_program)
    shutil.copyfile(values.with_suffix(".pdb"), alien_program.with_suffix(".pdb"))
    try:
        verify_desktop(args, alien_program, "windows", FORMATS[target][0])
    except ValueError as error:
        expect(str(error), "PDB GUID and age do not match the linked Dew executable")
    else:
        raise AssertionError("bundle verification accepted an unrelated PDB")
    rejected = lldb(args, alien_program, "breakpoint set -f main.dew -l 7")
    if "no locations" not in rejected:
        raise AssertionError(rejected)
    if kind == "dew":
        tasks = programs["scoped-tasks"]
        stops = lldb(args, tasks, "breakpoint set -f tasks.dew -l 3", "breakpoint set -n dd_debug_task_entry",
                     "breakpoint list 1")
        if "no locations" in stops or "tasks.dew" not in stops or "Breakpoint 2:" not in stops:
            raise AssertionError(stops)
        worker = programs["worker"]
        stop = lldb(args, worker, "breakpoint set -n dh_task_rendezvous")
        if "no locations" in stop or "Breakpoint 1:" not in stop:
            raise AssertionError(stop)
        short = programs["short-tasks"]
        stops = lldb(args, short, "breakpoint set -f short_tasks.dew -l 7", "breakpoint set -n dd_debug_task_entry",
                     "breakpoint list 1")
        if "no locations" in stops or "short_tasks.dew:7" not in stops or "Breakpoint 2:" not in stops:
            raise AssertionError(stops)
        control = programs["thread-control"]
        stops = lldb(args, control, "breakpoint set -f thread_control.dew -l 23", "breakpoint list 1",
                     "breakpoint set -n dh_wait_for_host_input")
        if "no locations" in stops or "thread_control.dew:23" not in stops:
            raise AssertionError(stops)
        worker_failure = programs["worker-failure"]
        stops = lldb(args, worker_failure, "breakpoint set -f worker_failure.dew -l 8", "breakpoint list 1",
                     "breakpoint set -n dd_debug_checked_fault")
        if "no locations" in stops or "worker_failure.dew:8" not in stops:
            raise AssertionError(stops)
        if execute:
            for workers in (0, 1, 2):
                env = os.environ | {"DEW_TASK_WORKERS": str(workers), "DEW_TASK_QUEUE": "1"}
                result = subprocess.run((tasks,), env=env, timeout=TIMEOUT, capture_output=True)
                expect((result.returncode, result.stdout, result.stderr), (42, b"", b""))
            check_tasks(args.lldb, tasks, settings=SOURCE_SETTINGS)
            check_worker_frame(args.lldb, worker)
            task_steps(tasks, SOURCE_MAP)
            short_task_steps(short, SOURCE_MAP)
            check_thread_control(control, SOURCE_MAP)
            checked_worker_failure(worker_failure, SOURCE_MAP)
    else:
        callback = programs["bridge-callback"]
        stops = lldb(args, callback, "breakpoint set -n dd_bridge --skip-prologue false",
                     "breakpoint set -f bridge_callback.dew -l 4")
        bridge = re.search(r"Breakpoint 1: .*address = (0x[0-9a-f]+)", stops)
        if bridge is None or "bridge_callback.dew:4" not in stops:
            raise AssertionError(stops)
        unwind = run(args.readobj, "--unwind", callback, capture_output=True, text=True).stdout
        starts = re.findall(r"(?:StartAddress|Function):[^\n]*?(0x[0-9a-fA-F]+)", unwind)
        if int(bridge[1], 16) not in {int(address, 16) for address in starts}:
            raise AssertionError("the Windows callback bridge has no linked unwind record")
        attach = programs["attach-wait"]
        stops = lldb(args, attach, "breakpoint set -n dh_attach_wait", "breakpoint set -f attach_wait.dew -l 5")
        if "no locations" in stops or "attach_wait.dew:5" not in stops:
            raise AssertionError(stops)
        fault = programs["hardware-fault"]
        stops = lldb(args, fault, "breakpoint set -n dh_user_fault", "breakpoint set -f hardware_fault.dew -l 5")
        if "no locations" in stops or "hardware_fault.dew:5" not in stops:
            raise AssertionError(stops)
        if execute:
            check_callback_bridge(args.lldb, callback, settings=SOURCE_SETTINGS, require_eh_frame=False)
            failed_attach(program)
            mismatched_attach(attach, program, SOURCE_MAP)
            print(f"{target} {kind}: checking native attach and detach during host I/O")
            check_attach_wait(attach, SOURCE_MAP, pause=False, trace_packets=True)
            print(f"{target} {kind}: checking native pause and resume during host I/O")
            check_attach_wait(attach, SOURCE_MAP, trace_packets=True)
            output_bytes(programs["output"])
            hardware_fault(fault, SOURCE_MAP, exception_id="native.0xc000001d")
    if execute:
        cli_check(args.lldb, program, columns=False, settings=SOURCE_SETTINGS)
        dap_check(args.adapter, program, settings=SOURCE_SETTINGS)
        check_arrays(args.lldb, values, settings=SOURCE_SETTINGS)
        checked_data(values, SOURCE_MAP)
        check_failure(args.lldb, programs["checked-failure"])
        checked_failure(programs["checked-failure"], SOURCE_MAP)
    print(f"{target} {kind}: PDB ID, source stops, local scopes, checked descriptor and PE unwind passed"
          + ("; native checked inspection passed" if execute else " (cross-link only)"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    windows = native_host_os() == "windows"
    executable = ".exe" if windows else ""
    parser.add_argument("--bootstrap", default=ROOT / f"build/dewdrop{executable}", type=Path)
    parser.add_argument("--compiler", default=ROOT / f"build/dewdrop-dew{executable}", type=Path)
    parser.add_argument("--arch", choices=ARCHITECTURES, action="append")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="build portable debug bundles into a new directory")
    mode.add_argument("--verify-artifacts", type=Path, help="check bundles produced by --output")
    parser.add_argument("--native", action="store_true", help="require process execution on a matching Windows host")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    parser.add_argument("--pdbutil", default="llvm-pdbutil")
    parser.add_argument("--readobj", default="llvm-readobj")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"), help="compiler for the fixture providers")
    args = parser.parse_args()
    host_arch = native_host_arch()
    native = host_arch if windows and host_arch in ARCHITECTURES else None
    if args.native and (args.output or not native or args.arch and any(arch != native for arch in args.arch)):
        parser.error("--native requires a matching Windows host and an execution test")
    arches = args.arch or ((native,) if args.native else ARCHITECTURES)
    compilers = {"bootstrap": args.bootstrap, "dew": args.compiler}
    if args.output:
        output = args.output.resolve()
        if output.exists():
            parser.error("--output must be a new directory")
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".dew-windows-stage-", dir=output.parent) as temporary:
            staged = Path(temporary) / "artifacts"
            for arch in arches:
                target = f"windows-{arch}"
                for kind, compiler in compilers.items():
                    stage(compiler, kind, target, staged / target / kind, args.clang)
            staged.rename(output)
        print(f"Windows debug acceptance bundles written to {output}")
        return
    for arch in arches:
        target = f"windows-{arch}"
        for kind, compiler in compilers.items():
            with tempfile.TemporaryDirectory(prefix="dew-windows-debug-") as temporary:
                work = Path(temporary)
                if args.verify_artifacts:
                    artifacts = args.verify_artifacts / target / kind
                else:
                    artifacts = work / "artifacts"
                    stage(compiler, kind, target, artifacts, args.clang)
                execute = native == arch
                if execute:
                    faulthandler.dump_traceback_later(90, repeat=True)
                try:
                    check(args, kind, artifacts, work, target, execute)
                finally:
                    if execute:
                        faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    main()
