"""Stage Mach-O debug fixtures and verify their SDK link, dSYMs and source stops."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from build_debug import package, verify_desktop
from build_self_host import write_debug_source_package
from check_debug_bundle import configure_source_breakpoints, unpack_bundle
from check_debug_probe import TIMEOUT, expect, run
from check_dew_debugger import (adapter, check_attach_wait, check_thread_control, checked_data, checked_failure,
                                checked_lldb_commands, checked_worker_failure, compound_values, editor_loss, failed_attach, failure,
                                generic_breakpoints, hardware_fault,
                                mismatched_attach, output_bytes, restart_and_disconnect, run_entry, short_task_steps,
                                source_steps, source_values, statement_steps, task_steps)
from check_native_debug import MAIN, BUMP, SOURCES, cli_check, dap_check
from check_native_runtime import (check_arrays, check_callback_bridge, check_failure, check_instruction_frames,
                                  check_tasks, check_worker_frame)
from check_native_values import VALUES, cli_values, dap_values
from debug_runtime_layout import MAGIC
from link_checked_desktop import link_macos_objects, macos_sdk, sign_macos_debug_target
from link_native import FORMATS, ROOT
from native_image import debug_image
from native_link import C_FLAGS
from self_host_matrix import native_host_arch, native_host_os


ARCHITECTURES = ("x86_64", "aarch64")
FIXTURES = ROOT / "fixtures"
RECORDED_SOURCE = "/dew-debug-fixtures"
SOURCE_MAP = ((RECORDED_SOURCE, FIXTURES.as_posix()),)
SOURCE_SETTINGS = (f'settings set target.source-map "{RECORDED_SOURCE}" "{FIXTURES.as_posix()}"',)


def cases(kind):
    fixtures = {
        "debuggee": (MAIN, BUMP),
        "run-entry": (SOURCES / "entry_run.dew",),
        "source-values": (VALUES,),
        "statement-steps": (SOURCES / "statement_steps.dew",),
        "generic-breakpoints": (SOURCES / "generic_breakpoints.dew",),
        "aggregates": (SOURCES / "aggregates.dew",),
        "checked-values": (SOURCES / "runtime_values.dew",),
        "checked-failure": (SOURCES / "failure.dew",),
    }
    if kind == "bootstrap":
        fixtures["bridge-callback"] = (SOURCES / "bridge_callback.dew",)
        fixtures["attach-wait"] = (SOURCES / "attach_wait.dew",)
        fixtures["output"] = (SOURCES / "output.dew",)
        fixtures["hardware-fault"] = (SOURCES / "hardware_fault.dew",)
    else:
        fixtures["scoped-tasks"] = (SOURCES / "tasks.dew",)
        fixtures["short-tasks"] = (SOURCES / "short_tasks.dew",)
        fixtures["thread-control"] = (SOURCES / "thread_control.dew",)
        fixtures["worker-failure"] = (SOURCES / "worker_failure.dew",)
        fixtures["worker"] = (FIXTURES / "scoped-task-probe.dew",)
    return fixtures


def stage(args, compiler, kind, arch, directory):
    target = f"macos-{arch}"
    directory.mkdir(parents=True)
    flags = (f"-Dtarget={arch}", "-Dos=macos", "--opt=debug", "--debug-info=full", "--debug-runtime=inspect",
             "--debug-prefix-map", f"{FIXTURES}={RECORDED_SOURCE}")
    with tempfile.TemporaryDirectory(prefix="dew-macho-build-") as temporary:
        work = Path(temporary)
        artifact = work / "application.o"
        for name, sources in cases(kind).items():
            if kind == "bootstrap":
                package, mapping = work / "package.dew", work / "package.sources"
                write_debug_source_package(sources, package, mapping)
                run(compiler, *flags, "--debug-source-map", mapping, package, artifact)
            else:
                with artifact.open("wb") as output:
                    run(compiler, *flags, *sources, stdout=output)
            objects = directory / f"{name}.objects"
            run(sys.executable, ROOT / "scripts/link_native.py", target, artifact, objects,
                f"--runtime-{kind}", compiler, "--emit-macos-objects", "--clang", args.clang)
            if name in ("attach-wait", "hardware-fault", "short-tasks", "thread-control", "worker-failure"):
                host = {"short-tasks": "attach_wait", "worker-failure": "thread_control"}.get(name, name.replace("-", "_"))
                frame_flags = ("-fno-omit-frame-pointer",) if host == "thread_control" else ()
                run(args.clang, f"--target={arch}-apple-macos12", *C_FLAGS, *frame_flags, "-funwind-tables",
                    "-c", SOURCES / f"{host}_host.c", "-o", objects / "provider.obj")
            elif name == "bridge-callback":
                run(args.clang, f"--target={arch}-apple-macos12", *C_FLAGS, "-fomit-frame-pointer",
                    "-fno-optimize-sibling-calls", "-funwind-tables",
                    "-c", SOURCES / "bridge_callback_host.c", "-o", objects / "provider.obj")
            elif name == "worker":
                run(args.clang, f"--target={arch}-apple-macos12", *C_FLAGS, "-DPROBE_WORKERS=1",
                    "-fno-omit-frame-pointer", "-funwind-tables",
                    "-c", ROOT / "scripts/native_task_probe.c", "-o", objects / "provider.obj")


def verify_dwarf(args, path):
    verified = run(args.dwarfdump, "--verify", path, capture_output=True, text=True)
    if "No errors." not in verified.stdout:
        raise AssertionError(verified.stdout)


def link_case(args, arch, objects, program, native):
    verify_dwarf(args, objects / "program.obj")
    verify_dwarf(args, objects / "runtime.obj")
    symbols = program.with_name(program.name + ".dSYM")
    with tempfile.TemporaryDirectory(prefix="dew-macho-inputs-", dir=program.parent) as temporary:
        work = Path(temporary)
        inputs = [Path(shutil.copy2(obj, work)) for obj in sorted(objects.glob("*.obj"))]
        if native:
            link_macos_objects(args, arch, macos_sdk(args.macos_sdk), inputs, program)
            sign_macos_debug_target(program, work, args.codesign)
        else:
            # The cross-link witness uses dynamic lookup for unavailable SDK libraries.
            linker_arch = "arm64" if arch == "aarch64" else arch
            run(args.ld64, "-arch", linker_arch, "-platform_version", "macos", "12.0", "12.0",
                "-undefined", "dynamic_lookup", "-o", program, *inputs)
        run(args.dsymutil, program, "-o", symbols)
    verify_desktop(args, program, "macos", FORMATS[f"macos-{arch}"][0])
    verify_dwarf(args, symbols)
    if MAGIC not in program.read_bytes():
        raise AssertionError(f"{program.name} has no linked Mach-O inspection descriptor")
    return symbols


def static_stops(args, program, *commands):
    companion = program.with_name(program.name + ".dSYM") / "Contents" / "Resources" / "DWARF" / program.name
    load = f'target symbols add "{companion.as_posix()}"'
    flags = [item for command in (load, *SOURCE_SETTINGS, *commands) for item in ("-o", command)]
    result = run(args.lldb, "--no-lldbinit", "--batch", program, *flags, capture_output=True, text=True).stdout
    if "no locations" in result:
        raise AssertionError(result)
    return result


def reject_unrelated_symbols(program, unrelated, directory):
    directory.mkdir()
    executable = Path(shutil.copy2(program, directory))
    companion = executable.with_name(executable.name + ".dSYM") / "Contents" / "Resources" / "DWARF" / executable.name
    companion.parent.mkdir(parents=True)
    symbols = unrelated.with_name(unrelated.name + ".dSYM") / "Contents" / "Resources" / "DWARF" / unrelated.name
    shutil.copy2(symbols, companion)
    with adapter() as (_, client):
        client.request("initialize", adapterID="dewdrop")
        failure(client, "launch", "dSYM UUID does not match", program=str(executable))


def check(args, work, artifacts, kind, arch, native):
    programs = {}
    for name in cases(kind):
        program = work / name
        symbols = link_case(args, arch, artifacts / f"{name}.objects", program, native)
        programs[name] = program
        if name == "debuggee":
            values = run(args.dwarfdump, "--debug-info", "--name=total", symbols,
                         capture_output=True, text=True).stdout
            if values.count("DW_TAG_variable") != 2 or values.count("DW_OP_fbreg") < 2:
                raise AssertionError(values)
            archive = work / f"{name}.zip"
            package(archive, program, symbols)
            program.unlink()
            shutil.rmtree(symbols)
            target = f"macos-{arch}"
            programs[name] = unpack_bundle(archive, work / "extracted", target)
            verify_desktop(args, programs[name], "macos", FORMATS[target][0])
            if native:
                run(args.codesign, "--verify", "--strict", programs[name])
    program = programs["debuggee"]
    unwind = run(args.dwarfdump, "--eh-frame", program, capture_output=True, text=True).stdout
    if "FDE" not in unwind or "DW_CFA_def_cfa" not in unwind:
        raise AssertionError(unwind)
    lines = static_stops(args, program, "breakpoint set -f main.dew -l 7", "breakpoint set -f bump.dew -l 2")
    for position in ("main.dew:7:13", "bump.dew:2:5"):
        if f" at {position}" not in lines:
            raise AssertionError(lines)
    configure_source_breakpoints(program, SOURCE_MAP, execute=native)
    entry = programs["run-entry"]
    static_stops(args, entry, "breakpoint set -n dw_run", "breakpoint set -f entry_run.dew -l 2")
    reject_unrelated_symbols(program, programs["checked-values"], work / "wrong symbols")
    scalar_program = programs["source-values"]
    stops = static_stops(args, scalar_program, "breakpoint set -f values.dew -l 23")
    if " at values.dew:23" not in stops:
        raise AssertionError(stops)
    statement_steps(programs["statement-steps"], SOURCE_MAP, execute=native)
    generic_breakpoints(programs["generic-breakpoints"], SOURCE_MAP, execute=native)
    aggregates = programs["aggregates"]
    if not debug_image(aggregates.read_bytes())[2]:
        raise AssertionError("the aggregate type table is absent from the linked Mach-O")
    stops = static_stops(args, aggregates, "breakpoint set -f aggregates.dew -l 19", "breakpoint list 1")
    if " at aggregates.dew:19" not in stops:
        raise AssertionError(stops)
    if kind == "bootstrap":
        callback = programs["bridge-callback"]
        attach = programs["attach-wait"]
        fault = programs["hardware-fault"]
        static_stops(args, callback, "breakpoint set -n dd_bridge", "breakpoint set -f bridge_callback.dew -l 4")
        static_stops(args, attach, "breakpoint set -n dh_attach_wait", "breakpoint set -f attach_wait.dew -l 5")
        static_stops(args, fault, "breakpoint set -n dh_user_fault", "breakpoint set -f hardware_fault.dew -l 5")
    else:
        tasks = programs["scoped-tasks"]
        worker = programs["worker"]
        short = programs["short-tasks"]
        static_stops(args, tasks, "breakpoint set -n dd_debug_task_entry", "breakpoint set -f tasks.dew -l 3")
        static_stops(args, worker, "breakpoint set -n dh_task_rendezvous")
        static_stops(args, short, "breakpoint set -f short_tasks.dew -l 7", "breakpoint set -n dd_debug_task_entry")
        control = programs["thread-control"]
        static_stops(args, control, "breakpoint set -f thread_control.dew -l 23", "breakpoint set -n dh_wait_for_host_input")
        worker_failure = programs["worker-failure"]
        static_stops(args, worker_failure, "breakpoint set -f worker_failure.dew -l 8",
                     "breakpoint set -n dd_debug_checked_fault")
    if native:
        cli_check(args.lldb, program, settings=SOURCE_SETTINGS)
        dap_check(args.adapter, program, settings=SOURCE_SETTINGS)
        check_instruction_frames(args.lldb, program, settings=SOURCE_SETTINGS)
        source_steps(program, SOURCE_MAP)
        cli_values(args.lldb, scalar_program, settings=SOURCE_SETTINGS)
        dap_values(args.adapter, scalar_program, settings=SOURCE_SETTINGS)
        source_values(scalar_program, SOURCE_MAP)
        compound_values(aggregates, SOURCE_MAP)
        run_entry(entry, SOURCE_MAP)
        restart_and_disconnect(program, SOURCE_MAP)
        editor_loss(program, SOURCE_MAP)
        check_arrays(args.lldb, programs["checked-values"], settings=SOURCE_SETTINGS)
        checked_lldb_commands(args.lldb, programs["checked-values"], SOURCE_SETTINGS)
        checked_data(programs["checked-values"], SOURCE_MAP)
        check_failure(args.lldb, programs["checked-failure"])
        checked_failure(programs["checked-failure"], SOURCE_MAP)
        if kind == "bootstrap":
            check_callback_bridge(args.lldb, callback, settings=SOURCE_SETTINGS, require_eh_frame=False)
            failed_attach(program)
            mismatched_attach(attach, program, SOURCE_MAP)
            relocated = work / "running executable"
            shutil.copy2(attach, relocated)
            check_attach_wait(attach, SOURCE_MAP, running=relocated)
            output_bytes(programs["output"])
            hardware_fault(fault, SOURCE_MAP, exception_id=None)
        else:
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
    print(f"macos-{arch} {kind}: Mach-O DWARF, dSYM UUID, unwind and mapped source stops passed"
          + ("; native signing, LLDB and DAP execution passed" if native else " (cross-link only)"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", default=ROOT / "build/dewdrop", type=Path)
    parser.add_argument("--compiler", default=ROOT / "build/dewdrop-dew", type=Path)
    parser.add_argument("--arch", choices=ARCHITECTURES, action="append")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--output", type=Path, help="build Mach-O object fixtures into a new directory")
    mode.add_argument("--verify-artifacts", type=Path, help="check fixtures produced by --output")
    parser.add_argument("--native", action="store_true", help="require process execution on a matching macOS host")
    parser.add_argument("--macos-sdk", type=Path)
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--codesign", default="codesign")
    parser.add_argument("--ld64", default="ld64.lld")
    parser.add_argument("--dsymutil", default="dsymutil")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    args = parser.parse_args()
    host_arch = native_host_arch()
    native = host_arch if native_host_os() == "macos" and host_arch in ARCHITECTURES else None
    if args.native and (args.output or not native or args.arch and any(arch != native for arch in args.arch)):
        parser.error("--native requires a matching macOS host and an execution test")
    arches = args.arch or ((native,) if args.native else ARCHITECTURES)
    compilers = {"bootstrap": args.bootstrap, "dew": args.compiler}
    if args.output:
        output = args.output.resolve()
        if output.exists():
            parser.error("--output must be a new directory")
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".dew-macho-stage-", dir=output.parent) as temporary:
            staged = Path(temporary) / "artifacts"
            for arch in arches:
                for kind, compiler in compilers.items():
                    stage(args, compiler.resolve(), kind, arch, staged / f"macos-{arch}" / kind)
            staged.rename(output)
        print(f"macOS debug acceptance objects written to {output}")
        return
    for arch in arches:
        for kind, compiler in compilers.items():
            with tempfile.TemporaryDirectory(prefix="dew-macho-check-") as temporary:
                work = Path(temporary)
                if args.verify_artifacts:
                    artifacts = args.verify_artifacts / f"macos-{arch}" / kind
                else:
                    artifacts = work / "artifacts"
                    stage(args, compiler.resolve(), kind, arch, artifacts)
                check(args, work, artifacts, kind, arch, native == arch)


if __name__ == "__main__":
    main()
