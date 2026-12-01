"""Qualify the Linux x86-64 inspection runtime through stock LLDB."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from check_debug_probe import TIMEOUT, expect, run
from check_native_debug import SETTINGS, SOURCES, build, cli_start
from debug_runtime_layout import MAGIC
from link_native import FORMATS, ROOT, object_sections
from native_link import C_FLAGS


def lldb_check(lldb, program, actions, checks, *, status=42, settings=()):
    imports = f"import sys; sys.path.insert(0, {str(ROOT / 'scripts')!r}); import check_runtime_lldb"
    commands = (*SETTINGS, *settings, f"script {imports}", *actions)
    commands = [f"script check_runtime_lldb.check(lldb.debugger, {item[1:]!r})" if item.startswith("@") else item
                for item in commands]
    with tempfile.TemporaryDirectory(prefix="dew-lldb-commands-") as directory:
        # Some LLDB builds finish a sequence of -o commands at the first Python script.
        source = Path(directory) / "check.lldb"
        source.write_text("\n".join(commands) + "\n", encoding="utf-8")
        try:
            output = run(lldb, "--no-lldbinit", "--batch", program, "--source", source,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
        except subprocess.CalledProcessError as error:
            raise AssertionError(error.stdout) from error
    expected = [f"DEW RUNTIME CHECK PASSED {name}" for name in checks]
    if (any(marker not in output for marker in expected) or "Traceback (most recent call last)" in output or
            f"exited with status = {status}" not in output):
        raise AssertionError(output)
    return output


def check_instruction_frames(lldb, program, connect=None, *, settings=(), check_start=False):
    point = "breakpoint set --name bump --skip-prologue false"
    if check_start:
        entry = connect or "process launch --stop-at-entry"
        launch = (entry, "image show-unwind -n _start", point, "continue")
    else:
        launch = (point, "run")
    actions = (*launch, "@instruction-frames", "breakpoint delete 1", "continue")
    output = lldb_check(lldb, program, actions, ("instruction-frames",), status=75, settings=settings)
    if check_start and "eh_frame UnwindPlan:" not in output:
        raise AssertionError(output)
    return output


def source_breakpoint(file, line):
    return f'breakpoint set --file "{SOURCES / file}" --line {line}'


def build_profile(compiler, kind, program, source, mode="inspect", *, platform="linux-x86_64"):
    build(compiler, kind, program, "--debug-runtime", mode, sources=(SOURCES / source,), platform=platform)
    object_data = object_sections(program.read_bytes(), FORMATS[platform][0], kind=2)
    expect(MAGIC in object_data[".rodata"][1], mode == "inspect")


def marker_only(compiler, kind, work):
    source = SOURCES / "failure.dew"
    headers = []
    for mode in ("off", "inspect"):
        obj = work / f"{kind}-{mode}.o"
        command = (compiler, "-Dtarget=x86_64", "-Dos=linux", f"--debug-runtime={mode}", source)
        if kind == "bootstrap":
            run(*command, obj)
        else:
            obj.write_bytes(run(*command, stdout=subprocess.PIPE).stdout)
        headers.append(object_sections(obj.read_bytes(), 62))
    release, inspected = headers
    expect(".dew.debug" in release, False)
    expect(inspected[".dew.debug"][1], b"DEWDBG02\x08")
    for section in (".text", ".rela.text", ".symtab", ".strtab"):
        expect(inspected[section][1], release[section][1])
    runtime = "--runtime-bootstrap" if kind == "bootstrap" else "--runtime-dew"
    program = work / f"{kind}-marker-only"
    run(sys.executable, ROOT / "scripts" / "link_native.py", "linux-x86_64", obj, program, runtime, compiler)
    linked = object_sections(program.read_bytes(), 62, kind=2)
    expect(".dew.debug" in linked, False)
    expect(MAGIC in linked[".rodata"][1], True)


def failures(compiler, kind, lldb, work):
    program = work / f"{kind}-failure"
    off = program.with_name(program.name + "-off")
    build_profile(compiler, kind, program, "failure.dew")
    build_profile(compiler, kind, off, "failure.dew", "off")
    check_failure(lldb, program)
    for build_path in (program, off):
        result = subprocess.run((build_path,), capture_output=True, timeout=TIMEOUT)
        expect((result.returncode, result.stdout, result.stderr), (70, b"", b"trap: assertion failed\n"))


def check_failure(lldb, program, connect=None):
    actions = ("breakpoint set --name dd_debug_checked_fault", *cli_start(connect), "@checked-failure", "continue")
    output = lldb_check(lldb, program, actions, ("checked-failure",), status=70)
    # With a remote stub, the test harness collects output from the emulator.
    if not connect and output.index("trap: assertion failed") < output.index("DEW RUNTIME CHECK PASSED checked-failure"):
        raise AssertionError("the checked failure was reported before the debugger stop")


def arrays(compiler, kind, lldb, work):
    program = work / f"{kind}-arrays"
    build_profile(compiler, kind, program, "runtime_values.dew")
    check_arrays(lldb, program)


def check_arrays(lldb, program, connect=None, *, settings=()):
    actions = (
        source_breakpoint("runtime_values.dew", 2), *cli_start(connect), "@array-before", "breakpoint delete 1",
        "breakpoint set --name dd_debug_update_end", "continue", "@array-update", "breakpoint delete 2",
        source_breakpoint("runtime_values.dew", 8), "continue", "@array-after", "continue",
    )
    lldb_check(lldb, program, actions, ("array-before", "array-update", "array-after"), settings=settings)


def roots_and_code(compiler, lldb, work):
    program = work / "root-values"
    build_profile(compiler, "bootstrap", program, "root_values.dew")
    actions = (source_breakpoint("root_values.dew", 12), "run", "@root-and-lease", "continue")
    lldb_check(lldb, program, actions, ("root-and-lease",))


def build_callback_bridge(compiler, clang, work, platform, *options):
    _, arch = platform.split("-", 1)
    flags = ("-march=rv64imafd", "-mabi=lp64d") if arch == "riscv64" else ()
    provider = work / f"{platform}-callback-host.o"
    run(clang, f"--target={arch}-linux-gnu", *flags, *C_FLAGS,
        "-fomit-frame-pointer", "-fno-optimize-sibling-calls", "-funwind-tables",
        "-c", SOURCES / "bridge_callback_host.c", "-o", provider)
    program = work / f"{platform}-callback-bridge"
    build(compiler, "bootstrap", program, "--debug-runtime", "inspect", "--link-object", provider, *options,
          sources=(SOURCES / "bridge_callback.dew",), platform=platform)
    return program


def check_callback_bridge(lldb, program, connect=None, *, settings=(), require_eh_frame=True):
    disassembly = run(lldb, "--no-lldbinit", "--batch", program, "-o", "disassemble -n dd_bridge",
                      capture_output=True, text=True).stdout
    ret = re.search(r"(0x[0-9a-f]+)\]? <\+\d+>:\s+retq?(?:\s|$)", disassembly)
    if ret is None:
        raise AssertionError(disassembly)
    launch = connect or "process launch --stop-at-entry"
    return_point = (f"script target = lldb.debugger.GetSelectedTarget(); "
                    f"point = target.BreakpointCreateBySBAddress(target.ResolveFileAddress({ret[1]})); "
                    'assert point.GetNumLocations() == 1; print("DEW BRIDGE RETURN BREAKPOINT SET")')
    actions = (
        launch, "image show-unwind -n dd_bridge",
        "breakpoint set --name dd_bridge --skip-prologue false", return_point,
        source_breakpoint("bridge_callback.dew", 4), "continue", "@bridge-entry",
        "stepi", "@bridge-prologue", "continue", "@bridge-callback", "continue", "@bridge-return",
        "breakpoint delete 1 2 3", "continue",
    )
    output = lldb_check(lldb, program, actions, ("bridge-entry", "bridge-prologue", "bridge-callback", "bridge-return"),
                        settings=settings)
    if ("\nDEW BRIDGE RETURN BREAKPOINT SET" not in output or
            require_eh_frame and "eh_frame UnwindPlan:" not in output):
        raise AssertionError(output)


def tasks(compiler, lldb, work):
    program = work / "tasks"
    build_profile(compiler, "dew", program, "tasks.dew")
    for workers in range(3):
        environment = os.environ | {"DEW_TASK_WORKERS": str(workers), "DEW_TASK_QUEUE": "1"}
        result = subprocess.run((program,), capture_output=True, timeout=TIMEOUT, env=environment)
        expect((result.returncode, result.stdout, result.stderr), (42, b"", b""))
    check_tasks(lldb, program)


def check_tasks(lldb, program, connect=None, *, settings=()):
    actions = (
        "settings set target.env-vars DEW_TASK_WORKERS=0 DEW_TASK_QUEUE=1",
        "breakpoint set --name debug_task_parent", *cli_start(connect), "@task-updating", "breakpoint delete 1",
        "breakpoint set --name dd_debug_task_announced", "continue", "@task-announced", "breakpoint delete 2",
        "breakpoint set --name dd_debug_task_entry", "continue", "@task-entry", "breakpoint delete 3",
        source_breakpoint("tasks.dew", 3), "continue", "@nested-inline", "breakpoint delete 4",
        "breakpoint set --name dd_debug_task_announced", "continue", "@task-announced", "breakpoint delete 5",
        "breakpoint set --name dd_debug_task_entry", "continue", "@task-entry", "breakpoint delete 6",
        source_breakpoint("tasks.dew", 21), "continue", "@task-history", "continue",
    )
    lldb_check(lldb, program, actions, ("task-updating", "task-announced", "task-entry", "nested-inline", "task-history"),
               settings=settings)


def check_worker_frame(lldb, program, connect=None, *, linux_root=False):
    environment = "settings set target.env-vars DEW_TASK_WORKERS=1 DEW_TASK_QUEUE=1"
    rendezvous = "breakpoint set --name dh_task_rendezvous"
    if linux_root:
        checks = ("worker-create", "worker-frame")
        verify_returns = ()
        worker_breakpoint = 2
        # QEMU user mode can time out when both clone paths hit this PC.
        if connect is None:
            disassembly = run(lldb, "--no-lldbinit", "--batch", program, "-o", "disassemble -n ddf_clone",
                              capture_output=True, text=True).stdout
            returned = re.search(r"\s(?:syscall|svc)\b[^\n]*\n[^\n]*\[(0x[0-9a-f]+)\]", disassembly)
            if returned is None:
                raise AssertionError(disassembly)
            verify_returns = (f"script check_runtime_lldb.check_clone_returns(lldb.debugger, {returned[1]})",)
            checks += ("clone-returns",)
            worker_breakpoint = 3
        actions = (environment, "breakpoint set --name ddf_clone --skip-prologue false", *cli_start(connect),
                   "@worker-create", "breakpoint delete 1", *verify_returns, rendezvous, "continue", "@worker-frame",
                   "image show-unwind -n ddf_clone", f"breakpoint delete {worker_breakpoint}", "continue")
        output = lldb_check(lldb, program, actions, checks)
        if "eh_frame UnwindPlan:" not in output or not re.search(r"\b(?:rip|lr|x30)=\?", output):
            raise AssertionError(output)
        return
    actions = (environment, rendezvous, *cli_start(connect),
               "@worker-frame", "breakpoint delete 1", "continue")
    lldb_check(lldb, program, actions, ("worker-frame",))


def worker_probes(compiler, lldb, clang, work):
    def compile_probe(source, host, name, workers, *flags):
        provider = work / f"{name}.o"
        run(clang, "--target=x86_64-linux-gnu", *C_FLAGS, "-fno-omit-frame-pointer", *flags,
            "-c", ROOT / host, "-o", provider)
        program = work / name
        build(compiler, "dew", program, "--debug-runtime", "inspect", "--link-object", provider,
              sources=(ROOT / source,))
        environment = os.environ | {"DEW_TASK_WORKERS": str(workers), "DEW_TASK_QUEUE": str(workers)}
        result = subprocess.run((program,), capture_output=True, timeout=TIMEOUT, env=environment)
        expect((result.returncode, result.stdout, result.stderr), (42, b"", b""))
        return program

    one = compile_probe("fixtures/scoped-task-probe.dew", "scripts/native_task_probe.c", "one-worker", 1,
                        "-DPROBE_WORKERS=1")
    compile_probe("fixtures/scoped-task-probe.dew", "scripts/native_task_probe.c", "two-workers", 2,
                  "-DPROBE_WORKERS=2")
    compile_probe("fixtures/checked/task-records.dew", "fixtures/checked/task-records.c", "records", 1)
    check_worker_frame(lldb, one, linux_root=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build" / "dewdrop")
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="dewdrop-native-runtime-") as directory:
        work = Path(directory)
        for compiler, kind in ((args.bootstrap.resolve(), "bootstrap"), (args.compiler.resolve(), "dew")):
            program = work / f"{kind}-frames"
            build(compiler, kind, program)
            check_instruction_frames(args.lldb, program, check_start=True)
            print(f"{kind}: caller frames and saved registers passed through every callee instruction")
            marker_only(compiler, kind, work)
            failures(compiler, kind, args.lldb, work)
            arrays(compiler, kind, args.lldb, work)
            print(f"{kind}: pre-exit checked failure, exact arrays, stale references, and interrupted publication passed")
        roots_and_code(args.bootstrap.resolve(), args.lldb, work)
        print("bootstrap: exact root records and read-only code lease inspection passed")
        bridge = build_callback_bridge(args.bootstrap.resolve(), args.clang, work, "linux-x86_64")
        check_callback_bridge(args.lldb, bridge)
        print("bootstrap: owner callback and indirect bridge unwind passed")
        tasks(args.compiler.resolve(), args.lldb, work)
        worker_probes(args.compiler.resolve(), args.lldb, args.clang, work)
        print("dew: zero, one, and two-worker runs, task entry, nested frame contexts, and bounded history passed")


if __name__ == "__main__":
    main()
