"""Check original Dew source stops in the final Wasmtime command."""

import argparse
import base64
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

from check_dew_debugger import adapter, expression, failure, finish, output_until_exit, prepare, request_and_stop, start, stopped
from link_wasm import ROOT, exports, sections
from wasm_debug import LINK_EXPORT_PREFIX, image_model, source_model
from debugger.wasmtime import HOST_ARGUMENTS, HOST_ENVIRONMENT, VERSION


FIXTURE = ROOT / "fixtures/debug/p0/scalar.dew"
FAILURE = ROOT / "fixtures/debug/native/failure.dew"
MEMORY = ROOT / "fixtures/debug/wasm/memory.dew"
CALLBACK = MEMORY.with_name("callback.dew")
TRAP = MEMORY.with_name("trap.dew")
ROOTS = MEMORY.with_name("root.dew")
LINKED = MEMORY.with_name("linked.dew")
PROVIDER = MEMORY.with_name("provider.dew")
TASKS = ROOT / "fixtures/debug/native/tasks.dew"
MAPPED_SOURCE = "/dew-debug/wasm"


def run(command, **options):
    return subprocess.run(command, cwd=ROOT, check=True, timeout=60, **options)


def build(compiler, bootstrap, output, profile, source=FIXTURE):
    command = [compiler, "-Dtarget=wasm32-wasi", "--opt=debug", f"--debug-info={profile}",
               "--debug-prefix-map", f"{source.parent}={MAPPED_SOURCE}", source]
    if bootstrap:
        run([*command, output])
    else:
        with output.open("wb") as artifact:
            run(command, stdout=artifact)


def check_source_model(object_file):
    sources, routines, _ = source_model(object_file.read_bytes())
    expected = {"bump": ((2, 5), (3, 5)), "caller": ((7, 5), (8, 5), (9, 5)), "main": ((12, 24),)}
    actual = {}
    for routine in routines:
        source = sources[routine.file]
        if source.path != f"{MAPPED_SOURCE}/scalar.dew" or not source.fingerprint:
            raise AssertionError(f"unexpected original Wasm source identity {source}")
        actual[routine.name] = tuple((row.line, row.column) for row in routine.rows)
    if actual != expected:
        raise AssertionError(f"unexpected Dew Wasm source rows {actual}")


def check_source_session(lldb, wasmtime, artifact, profile):
    host_args = (*HOST_ARGUMENTS, str(artifact))
    commands = [
        "settings set target.disable-aslr false",
        f"settings set target.source-map {MAPPED_SOURCE} {shlex.quote(str(FIXTURE.parent))}",
        "breakpoint set -f scalar.dew -l 7", "run " + shlex.join(host_args),
    ]
    caller = r"caller(?:\([^\n]*\))? at scalar\.dew"
    bump = r"bump(?:\([^\n]*\))? at scalar\.dew"
    expected = [f"{caller}:7:5"]
    if profile == "line":
        commands.extend(("next", "step", "bt", "finish"))
        expected.extend((f"{caller}:8:5", f"{bump}:2:5", f"frame #1: .*{caller}:8:5", f"{caller}:9:5"))
    else:
        commands.extend(("frame variable", "next", "step", "frame variable", "frame select 1", "frame variable",
                         "frame select 0", "next", "frame variable", "finish", "frame variable"))
        expected.extend((r"input = 4\b", r"original = <variable not available>",
                         f"{caller}:8:5", f"{bump}:2:5", r"input = 7\b", r"doubled = <variable not available>",
                         f"frame #1: .*{caller}:8:5", r"input = 4\b", r"original = 7\b",
                         r"result = <variable not available>", f"{bump}:3:5", r"doubled = 14\b",
                         f"{caller}:9:5", r"original = 7\b", r"result = 15\b"))
    commands.append("continue")
    expected.append(r"exited with status = 22")
    flags = [value for command in commands for value in ("-o", command)]
    result = run((lldb, "--batch", "--no-lldbinit", wasmtime, *flags),
                 env=os.environ | HOST_ENVIRONMENT, stdout=subprocess.PIPE,
                 stderr=subprocess.STDOUT, text=True)
    remainder = result.stdout
    for pattern in expected:
        match = re.search(pattern, remainder)
        if match is None:
            raise AssertionError(f"Wasmtime source replay missed {pattern!r}\n{result.stdout}")
        remainder = remainder[match.end():]


def check_adapter(wasmtime, artifact):
    with adapter() as (_, client):
        prepare(client, artifact, wasmtime=str(wasmtime), sourceMap=[[MAPPED_SOURCE, str(FIXTURE.parent)]], stopOnEntry=True)
        reply = client.request("setBreakpoints", source={"path": str(FIXTURE)}, breakpoints=[{"line": 7}])
        if reply["breakpoints"][0]["verified"]:
            raise AssertionError("Wasm breakpoint must wait for guest JIT registration")
        start(client)
        entry = stopped(client, "entry")
        thread = entry["threadId"]
        stop = request_and_stop(client, "continue", "breakpoint", threadId=thread)
        frames = client.request("stackTrace", threadId=stop["threadId"], levels=1)["stackFrames"]
        current, = frames
        if current["line"] != 7 or current["source"]["path"] != str(FIXTURE):
            raise AssertionError(current)
        if expression(client, "input", current["id"]) != "4":
            raise AssertionError("wrong source argument")
        failure(client, "evaluate", "not available", expression="original", frameId=current["id"])
        memories = client.request("dewdrop/wasmMemories", frameId=current["id"])["memories"]
        names = [[memory["module"], memory["name"]] for memory in memories]
        if names != image_model(artifact.read_bytes())["memories"] or names[0] != ["rt", "memory"]:
            raise AssertionError(memories)
        identity = memories[0]["id"]
        client.request("dewdrop/readWasmMemory", id=identity, offset=0, count=4)
        failure(client, "dewdrop/readWasmMemory", "outside", id=identity, offset=memories[0]["byteLength"], count=1)
        request_and_stop(client, "next", "step", threadId=thread)
        failure(client, "dewdrop/readWasmMemory", "stale", id=identity, offset=0, count=4)
        request_and_stop(client, "stepIn", "step", threadId=thread)
        frames = client.request("stackTrace", threadId=thread, levels=2)["stackFrames"]
        if [frame["line"] for frame in frames] != [2, 8] or expression(client, "original", frames[1]["id"]) != "7":
            raise AssertionError(frames)
        request_and_stop(client, "stepOut", "step", threadId=thread)
        if expression(client, "original + result") != "22":
            raise AssertionError("wrong values after Wasm step out")
        client.request("continue", threadId=thread)
        finish(client, 22)


def check_checked_failure(wasmtime, artifact):
    with adapter() as (_, client):
        prepare(client, artifact, wasmtime=str(wasmtime), sourceMap=[[MAPPED_SOURCE, str(FAILURE.parent)]])
        client.request("setExceptionBreakpoints", filters=["dewChecked"])
        start(client)
        thread = stopped(client, "exception")["threadId"]
        info = client.request("exceptionInfo", threadId=thread)
        stack = client.request("stackTrace", threadId=thread)["stackFrames"]
        if info["exceptionId"] != "dew.checked.38":
            raise AssertionError((info, stack))
        source = next(frame for frame in stack if frame["name"] == "checked_failure")
        if source["line"] != 3 or expression(client, "before", source["id"]) != "42":
            raise AssertionError(source)
        client.request("continue", threadId=thread)
        output_until_exit(client, 70, stderr=b"trap: assertion failed\n")


def check_cli_failure(lldb, wasmtime, artifact):
    commands = ["settings set target.disable-aslr false",
                f"command script import {shlex.quote(str(ROOT / 'debugger/lldb_commands.py'))}",
                f"dew wasm {shlex.quote(str(artifact))}", "breakpoint set --name dd_debug_checked_fault",
                "run " + shlex.join((*HOST_ARGUMENTS, str(artifact))), "dew failure", "dew memories", "continue"]
    flags = [value for command in commands for value in ("-o", command)]
    result = run((lldb, "--batch", "--no-lldbinit", wasmtime, *flags), env=os.environ | HOST_ENVIRONMENT,
                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for value in ("Dew checked failure 38: assertion failed", "rt:memory", "exited with status = 70"):
        if value not in result.stdout:
            raise AssertionError(result.stdout)


def check_independent_memories(wasmtime, artifact):
    with adapter() as (_, client):
        prepare(client, artifact, wasmtime=str(wasmtime), sourceMap=[[MAPPED_SOURCE, str(MEMORY.parent)]])
        client.request("setBreakpoints", source={"path": str(MEMORY)}, breakpoints=[{"line": 5}])
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]

        def selected(line):
            frame, = client.request("stackTrace", threadId=thread, levels=1)["stackFrames"]
            if frame["line"] != line:
                raise AssertionError(frame)
            memories = client.request("dewdrop/wasmMemories", frameId=frame["id"])["memories"]
            return frame, {memory["module"]: memory for memory in memories if memory["name"] == "data"}

        def word(memory, offset):
            data = client.request("dewdrop/readWasmMemory", id=memory["id"], offset=offset, count=4)["data"]
            return int.from_bytes(base64.b64decode(data, validate=True), "little")

        _, memories = selected(5)
        first, second = memories["first"], memories["second"]
        if first["index"] == second["index"] or word(first, 0) != 21 or word(second, 0) != 28:
            raise AssertionError(memories)
        failure(client, "dewdrop/readWasmMemory", "outside", id=first["id"], offset=65536, count=4)
        request_and_stop(client, "next", "step", threadId=thread)
        frame, grown = selected(6)
        failure(client, "dewdrop/readWasmMemory", "stale", id=first["id"], offset=0, count=4)
        first_after, second_after = grown["first"], grown["second"]
        if (first["index"] != first_after["index"] or first_after["byteLength"] != 131072 or
                second_after["byteLength"] != 65536 or word(first_after, 65536) != 14 or
                word(second_after, 0) != 28 or expression(client, "grown", frame["id"]) != "14"):
            raise AssertionError(grown)
        client.request("continue", threadId=thread)
        finish(client, 42)


def check_serial_tasks(wasmtime, artifact):
    with adapter() as (_, client):
        prepare(client, artifact, wasmtime=str(wasmtime), sourceMap=[[MAPPED_SOURCE, str(TASKS.parent)]])
        client.request("setBreakpoints", source={"path": str(TASKS)}, breakpoints=[{"line": 17}])
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]

        def frame(line):
            selected, = client.request("stackTrace", threadId=thread, levels=1)["stackFrames"]
            if selected["line"] != line or selected["source"]["path"] != str(TASKS):
                raise AssertionError(selected)
            return selected

        def enter(line):
            target, = client.request("stepInTargets", frameId=frame(line)["id"])["targets"]
            stop = request_and_stop(client, "stepIn", "step", threadId=thread, targetId=target["id"])
            if stop.get("description") != "spawned Dew task":
                raise AssertionError(stop)

        def states():
            records = client.request("dewdrop/tasks")["tasks"]
            return [(task["id"], task["parentId"], task["state"]) for task in records]

        enter(17)
        frame(7)
        if states() != [("1", "0", "running")]:
            raise AssertionError(states())
        request_and_stop(client, "next", "step", threadId=thread)
        enter(8)
        frame(2)
        if states() != [("1", "0", "running"), ("2", "1", "running")]:
            raise AssertionError(states())
        parent = client.request("dewdrop/selectTask", taskId="1")
        if (parent["line"] != 8 or parent["source"]["path"] != str(TASKS) or
                expression(client, "values[0]", parent["frameId"]) != "12"):
            raise AssertionError(parent)
        running = client.request("dewdrop/tasks")["tasks"]
        if [record["input"] for record in running] != ["23", "23"]:
            raise AssertionError(running)
        stop = request_and_stop(client, "stepOut", "step", threadId=thread)
        if stop.get("description") != "Dew task completed" or states() != [("1", "0", "running"), ("2", "1", "completed")]:
            raise AssertionError((stop, states()))
        completed = client.request("dewdrop/tasks")["tasks"][1]
        if completed["result"] != "30":
            raise AssertionError(completed)
        failure(client, "dewdrop/selectTask", "no live frame", taskId="2")
        client.request("setBreakpoints", source={"path": str(TASKS)}, breakpoints=[{"line": 18}])
        request_and_stop(client, "continue", "breakpoint", threadId=thread)
        frame(18)
        if states() != [("1", "0", "completed"), ("2", "1", "joined")]:
            raise AssertionError(states())
        client.request("setBreakpoints", source={"path": str(TASKS)}, breakpoints=[{"line": 21}])
        client.request("continue", threadId=thread)
        event = client.receive(lambda item: item.get("event") in ("stopped", "exited"), timeout=55)
        if event.get("event") != "stopped" or event["body"]["reason"] != "breakpoint":
            raise AssertionError(event)
        frame(21)
        history = client.request("dewdrop/tasks")
        if (history["droppedHistory"] != "136" or len(history["tasks"]) != 128 or
                history["tasks"][-1]["id"] != "263" or any(task["state"] != "joined" for task in history["tasks"])):
            raise AssertionError(history)
        client.request("continue", threadId=thread)
        finish(client, 42)


def check_callback(wasmtime, artifact):
    with adapter() as (_, client):
        prepare(client, artifact, wasmtime=str(wasmtime), sourceMap=[[MAPPED_SOURCE, str(CALLBACK.parent)]])
        client.request("setBreakpoints", source={"path": str(CALLBACK)}, breakpoints=[{"line": 6}])
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]
        stack = client.request("stackTrace", threadId=thread)["stackFrames"]
        callback, caller = stack[0], next(frame for frame in stack if frame["name"] == "main")
        if (callback["name"] != "on_event" or callback["line"] != 6 or caller["line"] != 11 or
                expression(client, "result", callback["id"]) != "42"):
            raise AssertionError(stack)
        client.request("continue", threadId=thread)
        finish(client, 42)


def check_hardware_trap(wasmtime, artifact):
    with adapter() as (_, client):
        prepare(client, artifact, wasmtime=str(wasmtime), sourceMap=[[MAPPED_SOURCE, str(TRAP.parent)]])
        start(client)
        thread = stopped(client, "exception")["threadId"]
        info = client.request("exceptionInfo", threadId=thread)
        frames = client.request("stackTrace", threadId=thread)["stackFrames"]
        if info["exceptionId"] != "native.4" or not any(frame["name"] == "main" and frame["line"] == 4 for frame in frames):
            raise AssertionError((info, frames))
        client.request("continue", threadId=thread)
        finish(client, 134)


def check_root(wasmtime, artifact):
    with adapter() as (_, client):
        prepare(client, artifact, wasmtime=str(wasmtime), sourceMap=[[MAPPED_SOURCE, str(ROOTS.parent)]])
        client.request("setBreakpoints", source={"path": str(ROOTS)}, breakpoints=[{"line": 8}])
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]
        active, = client.request("stackTrace", threadId=thread, levels=1)["stackFrames"]
        if expression(client, "item.value", active["id"]) != "14":
            raise AssertionError(active)
        client.request("continue", threadId=thread)
        finish(client, 42)


def check_linked_provider(wasmtime, artifact):
    with adapter() as (_, client):
        prepare(client, artifact, wasmtime=str(wasmtime), sourceMap=[[MAPPED_SOURCE, str(LINKED.parent)]])
        client.request("setBreakpoints", source={"path": str(LINKED)}, breakpoints=[{"line": 5}])
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]
        request_and_stop(client, "stepIn", "step", threadId=thread)
        current, = client.request("stackTrace", threadId=thread, levels=1)["stackFrames"]
        if (current["source"]["path"] != str(PROVIDER) or current["line"] != 2 or
                expression(client, "input", current["id"]) != "14"):
            raise AssertionError(current)
        request_and_stop(client, "next", "step", threadId=thread)
        current, = client.request("stackTrace", threadId=thread, levels=1)["stackFrames"]
        if current["line"] != 3 or expression(client, "output", current["id"]) != "42":
            raise AssertionError(current)
        client.request("continue", threadId=thread)
        finish(client, 42)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build/dewdrop")
    parser.add_argument("--wasmtime", type=Path, required=True, help="path to the pinned Wasmtime executable")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    args = parser.parse_args()
    wasmtime = args.wasmtime.resolve()
    version = run((wasmtime, "--version"), capture_output=True, text=True).stdout.strip()
    if version != VERSION:
        parser.error(f"expected {VERSION}, found {version!r}")
    with tempfile.TemporaryDirectory(prefix="dew-wasm-debug-") as directory:
        work = Path(directory)
        providers = []
        for namespace, source in (("first", "grow.wat"), ("second", "read.wat")):
            provider = work / f"{namespace}.wasm"
            run(("wat2wasm", MEMORY.with_name(source), "-o", provider))
            providers.extend(("--link-module", namespace, provider))
        for compiler, bootstrap in ((args.bootstrap, True), (args.compiler, False)):
            for profile in ("line", "full"):
                object_file = work / f"{compiler.name}-{profile}.object.wasm"
                artifact = work / f"{compiler.name}-{profile}.wasm"
                build(compiler.resolve(), bootstrap, object_file, profile)
                check_source_model(object_file)
                run((sys.executable, ROOT / "scripts/link_wasm.py", object_file, artifact, "--debug-dwarf"))
                run(("wasm-validate", artifact))
                run((args.dwarfdump, "--verify", artifact))
                image_model(artifact.read_bytes())
                if any(name.startswith(LINK_EXPORT_PREFIX) for kind, data in sections(artifact.read_bytes()) if kind == 7
                       for name, _, _ in exports(data)):
                    raise AssertionError("temporary Wasm debug exports escaped the final link")
                check_source_session(args.lldb, wasmtime, artifact, profile)
                print(f"{compiler.name} {profile}: final WASI source stops, frames and stepping passed" +
                      (" with scalar inspection" if profile == "full" else ""))
                if profile == "full":
                    check_adapter(wasmtime, artifact)
                    print(f"{compiler.name}: Dew DAP Wasmtime launch, source steps and read-only inspection passed")
            object_file = work / f"{compiler.name}-failure.object.wasm"
            artifact = work / f"{compiler.name}-failure.wasm"
            build(compiler.resolve(), bootstrap, object_file, "full", FAILURE)
            run((sys.executable, ROOT / "scripts/link_wasm.py", object_file, artifact, "--debug-dwarf"))
            check_checked_failure(wasmtime, artifact)
            check_cli_failure(args.lldb, wasmtime, artifact)
            print(f"{compiler.name}: Wasmtime checked failure code, live stack and exit diagnostic passed")
            object_file = work / f"{compiler.name}-memory.object.wasm"
            artifact = work / f"{compiler.name}-memory.wasm"
            build(compiler.resolve(), bootstrap, object_file, "full", MEMORY)
            run((sys.executable, ROOT / "scripts/link_wasm.py", object_file, artifact, "--debug-dwarf", *providers))
            check_independent_memories(wasmtime, artifact)
            print(f"{compiler.name}: distinct linked memories, foreign call, growth and continuation passed")
        object_file = work / "serial.object.wasm"
        artifact = work / "serial.wasm"
        build(args.compiler.resolve(), False, object_file, "full", TASKS)
        run((sys.executable, ROOT / "scripts/link_wasm.py", object_file, artifact, "--debug-dwarf"))
        check_serial_tasks(wasmtime, artifact)
        print("Dew serial tasks: parent and child IDs, entry, selection, completion and join passed")
        for source, options, inspect in ((CALLBACK, ("--fixture-host",), check_callback),
                                         (TRAP, providers, check_hardware_trap)):
            object_file = work / f"{source.stem}.object.wasm"
            artifact = work / f"{source.stem}.wasm"
            build(args.bootstrap.resolve(), True, object_file, "full", source)
            run((sys.executable, ROOT / "scripts/link_wasm.py", object_file, artifact, "--debug-dwarf", *options))
            inspect(wasmtime, artifact)
        provider = work / "dew-provider.wasm"
        build(args.compiler.resolve(), False, provider, "full", PROVIDER)
        object_file = work / "root.object.wasm"
        artifact = work / "root.wasm"
        build(args.bootstrap.resolve(), True, object_file, "full", ROOTS)
        run((sys.executable, ROOT / "scripts/link_wasm.py", object_file, artifact, "--debug-dwarf", "--link-module", "probe", provider))
        check_root(wasmtime, artifact)
        print("Wasmtime callback, hardware trap and typed root-memory inspection passed")
        object_file = work / "linked.object.wasm"
        artifact = work / "linked.wasm"
        build(args.compiler.resolve(), False, object_file, "full", LINKED)
        run((sys.executable, ROOT / "scripts/link_wasm.py", object_file, artifact, "--debug-dwarf", "--link-module", "probe", provider))
        run((args.dwarfdump, "--verify", artifact))
        check_linked_provider(wasmtime, artifact)
        print("Wasmtime cross-module Dew source and checked final provider offsets passed")


if __name__ == "__main__":
    main()
