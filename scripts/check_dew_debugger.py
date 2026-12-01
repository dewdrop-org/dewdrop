"""Exercise the Dew-owned DAP service through real native sessions."""

import argparse
import base64
from contextlib import ExitStack, closing, contextmanager
from io import BytesIO
import json
import os
from pathlib import Path
from queue import Empty, Queue
import select
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
from threading import Thread
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch
from uuid import uuid4

from check_debug_probe import DapClient, TIMEOUT, expect, run
from check_native_debug import SOURCES, build
from check_native_values import EXACT, SCALARS, VALUES, VECTORS, dap_variables
from link_native import ROOT
from native_link import C_FLAGS
from self_host_matrix import native_host_arch

sys.path.insert(0, str(ROOT))
from debugger.adapter import Adapter, RequestError
from debugger.evaluate import EvaluationError, Value, evaluate, text
from debugger.protocol import Input, ProtocolError, read_message


@contextmanager
def adapter(expected_exit=0, *, trace_packets=False):
    command = ("-m", "debugger.adapter")
    if trace_packets:
        command = ("-c", """
from debugger import adapter


class TracedAdapter(adapter.Adapter):
    def __init__(self, lldb, writer):
        super().__init__(lldb, writer)
        if not self.debugger.EnableLog("gdb-remote", ["packets", "process"]):
            raise RuntimeError("could not enable LLDB remote packet tracing")


adapter.Adapter = TracedAdapter
adapter.main()
""")
    with subprocess.Popen((sys.executable, *command), stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, cwd=ROOT) as process:
        try:
            yield process, DapClient(process)
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
        expect(process.returncode, expected_exit)


def failure(client, command, message, **arguments):
    sent = client.send(command, **arguments)
    response = client.receive(lambda item: item.get("request_seq") == sent)
    expect(response["success"], False)
    if message not in response.get("message", ""):
        raise AssertionError(response)


def prepare(client, program, *, zero_based=False, command="launch", **options):
    initialized = client.send("initialize", adapterID="dewdrop", linesStartAt1=not zero_based,
                              columnsStartAt1=not zero_based)
    first = client.receive(lambda _: True)
    expect(first["request_seq"], initialized)
    capabilities = first["body"]
    for feature in ("supportsConfigurationDoneRequest", "supportsConditionalBreakpoints", "supportsLogPoints"):
        expect(capabilities.get(feature), True)
    for unsupported in ("supportsSetVariable", "supportsWriteMemoryRequest", "supportsStepBack", "supportsGotoTargetsRequest"):
        expect(capabilities.get(unsupported, False), False)
    launch = client.send(command, program=str(program), **options)
    reply = client.receive(lambda _: True)
    if reply["request_seq"] != launch or not reply["success"]:
        raise AssertionError(reply)
    client.event("initialized")


def breakpoints(client, file, *items):
    specifications = [item if isinstance(item, dict) else {"line": item} for item in items]
    return client.request("setBreakpoints", source={"path": str(SOURCES / file)},
                          breakpoints=specifications)["breakpoints"]


def start(client):
    client.request("configurationDone")
    return client.event("process")


def stopped(client, reason):
    event = client.event("stopped")
    if event["reason"] != reason or not event["allThreadsStopped"]:
        raise AssertionError(f"expected an all-thread {reason} stop, got {event}")
    return event


def request_and_stop(client, command, reason, **arguments):
    number = client.send(command, **arguments)
    response = client.receive(lambda item: item.get("request_seq") == number or item.get("event") == "stopped")
    if response.get("request_seq") != number or not response.get("success"):
        raise AssertionError(response)
    return stopped(client, reason)


def frame(client, thread, function, line, depth=0):
    result = client.request("stackTrace", threadId=thread, startFrame=depth, levels=1)
    current, = result["stackFrames"]
    expect((current["name"], current["line"]), (function, line))
    return current


def expression(client, source, frame_id=None):
    arguments = {"frameId": frame_id} if frame_id is not None else {}
    return client.request("evaluate", expression=source, context="watch", **arguments)["result"]


def finish(client, exit_status):
    expect(client.event("exited")["exitCode"], exit_status)
    client.event("terminated")
    client.request("disconnect")


def output_until_exit(client, status, *, stdout=b"", stderr=b""):
    streams = {"stdout": bytearray(), "stderr": bytearray()}
    event = client.receive(lambda item: item.get("event") in ("output", "exited"))
    while event["event"] == "output":
        body = event["body"]
        if body["category"] in streams:
            data = body.get("data", {}).get("bytes", "")
            streams[body["category"]].extend(base64.b64decode(data, validate=True))
        event = client.receive(lambda item: item.get("event") in ("output", "exited"))
    expect(event["body"]["exitCode"], status)
    expect(streams, {"stdout": stdout, "stderr": stderr})
    client.event("terminated")
    client.request("disconnect")


def source_values(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        point, = breakpoints(client, VALUES.name, 22)
        expect(point["verified"], True)
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]
        first = frame(client, thread, "inspect_values", 22)["id"]
        expect(expression(client, "wide[1]", first), EXACT)

        def inspect(depth):
            current = frame(client, thread, "inspect_values", 23, depth)["id"]
            for name, value in (SCALARS | {"byte_value": "251"}).items():
                expect(expression(client, name, current), value)
            for name, lanes in VECTORS.items():
                for index, value in enumerate(lanes):
                    expected = str(float(value)) if name in ("halves", "promoted") else value
                    expect(expression(client, f"{name}[{index}]", current), expected)
            raw = client.request("evaluate", expression="raw", context="watch", frameId=current)
            expect(raw["type"], "V128")
            expect(expression(client, "raw[3]", current), "192")
            failure(client, "evaluate", "unknown Dew binding 'returned'", expression="returned",
                    context="watch", frameId=current)

        request_and_stop(client, "next", "step", threadId=thread)
        inspect(0)
        request_and_stop(client, "stepIn", "step", threadId=thread)
        frame(client, thread, "clobber", 2)
        inspect(1)
        client.request("continue", threadId=thread)
        finish(client, 42)


def source_steps(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, zero_based=True, sourceMap=list(source_map))
        group = breakpoints(client, "main.dew", {"line": 5, "column": 12, "condition": "false"},
                            {"line": 5, "column": 12, "logMessage": "Dew total {total + 1u32}"},
                            {"line": 5, "column": 12, "condition": "total == 7", "hitCondition": "%1"})
        expect([(item["line"], item["column"], item["verified"]) for item in group], [(5, 12, True)] * 3)
        locations = client.request("breakpointLocations", source={"path": str(SOURCES / "main.dew")}, line=5)
        if {"line": 5, "column": 12} not in locations["breakpoints"]:
            raise AssertionError(locations)
        start(client)
        result = stopped(client, "breakpoint")
        expect(result["hitBreakpointIds"], [group[2]["id"]])
        expect(client.event("output")["output"], "Dew total 8\n")
        thread = result["threadId"]
        initial = frame(client, thread, "caller", 5)
        expect(expression(client, "total", initial["id"]), "7")
        variables = client.request("scopes", frameId=initial["id"])["scopes"]
        reference = variables[-1]["variablesReference"]
        request_and_stop(client, "next", "step", threadId=thread)
        current = frame(client, thread, "caller", 6)
        expect(expression(client, "total", current["id"]), "8")
        failure(client, "variables", "stale", variablesReference=reference)
        failure(client, "scopes", "stale", frameId=initial["id"])
        failure(client, "evaluate", "function calls", frameId=current["id"], expression="bump(total)")
        failure(client, "setVariable", "unsupported", variablesReference=reference, name="total", value="0")
        failure(client, "stepBack", "unsupported", threadId=thread)
        request_and_stop(client, "stepIn", "step", threadId=thread)
        frame(client, thread, "bump", 1)
        parent = frame(client, thread, "caller", 6, 1)
        expect(expression(client, "total", parent["id"]), "8")
        request_and_stop(client, "stepOut", "step", threadId=thread)
        final = frame(client, thread, "caller", 8)
        expect(expression(client, "bonus == 17u32 && total == 7", final["id"]), "true")
        loaded = client.request("loadedSources")["sources"]
        source = next(item for item in loaded if item["path"] == str(SOURCES / "main.dew"))
        contents = client.request("source", sourceReference=source["sourceReference"])["content"]
        expect(contents, (SOURCES / "main.dew").read_bytes().decode("utf-8"))
        module, = client.request("modules", startModule=0, moduleCount=1)["modules"]
        expect(Path(module["path"]).resolve(), program.resolve())
        expect(breakpoints(client, "main.dew"), [])
        function, = client.request("setFunctionBreakpoints", breakpoints=[{"name": "bump", "condition": "input == 25"}])["breakpoints"]
        expect(function["verified"], True)
        hit = request_and_stop(client, "continue", "breakpoint", threadId=thread)
        expect(hit["hitBreakpointIds"], [function["id"]])
        expect(expression(client, "input", frame(client, thread, "bump", 1)["id"]), "25")
        expect(client.request("setFunctionBreakpoints", breakpoints=[])["breakpoints"], [])
        client.request("continue", threadId=thread)
        finish(client, 75)


def statement_steps(program, source_map=(), *, execute=True):
    source = "statement_steps.dew"
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        point, = breakpoints(client, source, {"line": 7, "column": 5})
        expect((point["verified"], point["column"]), (True, 5))
        locations = client.request("breakpointLocations", source={"path": str(SOURCES / source)}, line=7)
        expect(locations["breakpoints"], [{"line": 7, "column": column} for column in (5, 23, 45, 65)])
        if not execute:
            client.request("disconnect")
            return
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]

        def values_at(function, row, column, variables):
            snapshot = frame(client, thread, function, row)
            expect(snapshot["column"], column)
            expect(client.values(snapshot), variables)

        def step(command, function, row, column, **variables):
            request_and_stop(client, command, "step", threadId=thread)
            values_at(function, row, column, {name: str(value) for name, value in variables.items()})

        values_at("main", 7, 5, {})
        step("next", "main", 7, 23, state=7)
        step("next", "main", 7, 45, state=9)
        step("stepIn", "add", 2, 5, input=9)
        step("stepOut", "main", 7, 65, state=10)
        step("next", "main", 8, 5, state=11)
        step("next", "main", 9, 5, state=11, index=0)
        step("next", "main", 9, 26, state=11, index=0)
        user, = breakpoints(client, source, {"line": 9, "column": 49})
        stopped_at_user = request_and_stop(client, "next", "breakpoint", threadId=thread)
        expect(stopped_at_user["hitBreakpointIds"], [user["id"]])
        values_at("main", 9, 49, {"state": "11", "index": "0"})
        expect(breakpoints(client, source), [])
        step("next", "main", 9, 26, state=11, index=1)
        step("next", "main", 9, 49, state=12, index=1)
        step("next", "main", 10, 5, state=12, index=2)
        step("stepIn", "add", 2, 5, input=12)
        step("stepOut", "main", 13, 5, state=12, index=2, answer=13)
        client.request("continue", threadId=thread)
        finish(client, 42)

    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        points = breakpoints(client, source, {"line": 7, "column": 5}, {"line": 17, "column": 38})
        expect([entry["verified"] for entry in points], [True, True])
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]
        request_and_stop(client, "next", "step", threadId=thread, granularity="line")
        values_at("main", 8, 5, {"state": "11"})
        stop = request_and_stop(client, "continue", "breakpoint", threadId=thread)
        expect(stop["hitBreakpointIds"], [points[1]["id"]])
        values_at("climb", 17, 38, {"input": "3"})
        expect(breakpoints(client, source), [])
        step("next", "climb", 17, 74, input=3, previous=2)
        client.request("continue", threadId=thread)
        finish(client, 42)


def generic_breakpoints(program, source_map=(), *, execute=True, restart=False):
    source = "generic_breakpoints.dew"
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        blank, generic, missing_column = breakpoints(client, source, 5, {"line": 2, "column": 5},
                                                      {"line": 2, "column": 100})
        expect((blank["verified"], blank["line"], generic["verified"]), (False, 5, True))
        expect(missing_column["verified"], False)
        if "no executable Dew location" not in blank.get("message", ""):
            raise AssertionError(blank)
        wrong = client.request("setBreakpoints", source={"path": str(SOURCES / "missing" / source)},
                               breakpoints=[{"line": 2}])["breakpoints"]
        expect(wrong[0]["verified"], False)
        response = client.request("dewdrop/breakpointInstances", breakpointId=generic["id"])
        expect(response["totalInstances"], 2)
        expect([(location["line"], location["column"]) for location in response["instances"]],
               [(2, 5), (2, 5)])
        expect(len({location["id"] for location in response["instances"]}), 2)
        expect(len({tuple(location["parameterTypes"]) for location in response["instances"]}), 2)
        page = client.request("dewdrop/breakpointInstances", breakpointId=generic["id"], start=1, count=1)
        expect(page["instances"], response["instances"][1:])
        if not execute:
            client.request("disconnect")
            return
        original = start(client)["systemProcessId"]
        first = stopped(client, "breakpoint")
        if restart:
            expect(first["hitBreakpointIds"], [generic["id"]])
            expect(expression(client, "input"), "7")
            client.request("restart")
            fresh = client.event("process")["systemProcessId"]
            if fresh == original:
                raise AssertionError("restart reused the Dew process")
            first = stopped(client, "breakpoint")
        thread = first["threadId"]
        expect(first["hitBreakpointIds"], [generic["id"]])
        expect(expression(client, "input"), "7")
        report = client.request("evaluate", context="repl", expression=":breakpoints")["result"]
        expect(report.count("retain("), 2)
        second = request_and_stop(client, "continue", "breakpoint", threadId=thread)
        expect(second["hitBreakpointIds"], [generic["id"]])
        expect(expression(client, "input"), "18446744073709551614")
        expect(breakpoints(client, source), [])
        failure(client, "dewdrop/breakpointInstances", "unknown Dew breakpoint", breakpointId=generic["id"])
        client.request("continue", threadId=thread)
        finish(client, 42)


def late_breakpoint(compiler, work):
    from dwarf_elf import materialize_dwarf

    source = SOURCES / "late_module.dew"
    original = work / "late-original.o"
    raw = run(compiler, "-Dtarget=x86_64", "-Dos=linux", "--opt=debug", "-g", source,
              stdout=subprocess.PIPE).stdout
    original.write_bytes(materialize_dwarf(raw))
    image = work / "late.so"
    run("clang", "-shared", "-nostdlib", "-fuse-ld=lld", original, "-o", image)
    host = work / "module-host"
    run("clang", "-g", "-no-pie", "-rdynamic", SOURCES / "late_module_host.c", "-ldl", "-o", host)
    with adapter() as (_, client):
        prepare(client, host, args=[str(image)])
        pending, = breakpoints(client, source.name, 2)
        expect(pending["verified"], False)
        start(client)
        changed = client.event("breakpoint")
        resolved = changed["breakpoint"]
        expect((changed["reason"], resolved["id"], resolved["verified"], resolved["line"]),
               ("changed", pending["id"], True, 2))
        stop = stopped(client, "breakpoint")
        expect(stop["hitBreakpointIds"], [pending["id"]])
        expect(expression(client, "input"), "4")
        client.request("continue", threadId=stop["threadId"])
        finish(client, 42)


def mapped_sources(compiler, kind, work):
    home = work / f"{kind}-sources"
    home.mkdir()
    original = home / "build-machine"
    original.mkdir()
    recorded = home / '"source package"'
    recorded.mkdir()
    local = recorded / 'workspace café "sources"'
    virtual = str(recorded)
    names = ("main.dew", "bump.dew")
    for name in names:
        content = (SOURCES / name).read_bytes().replace(b"\n", b"\r\n")
        (original / name).write_bytes("// café 😀\r\n".encode() + content)
    program = home / "program"
    build(compiler, kind, program, "--debug-prefix-map", f"{original}={virtual}",
          sources=tuple(original / name for name in names))
    original.rename(local)

    with adapter() as (_, client):
        prepare(client, program)
        sources = client.request("loadedSources")["sources"]
        missing = next(source for source in sources if source["path"] == f"{virtual}/main.dew")
        failure(client, "source", "original Dew source is unavailable", sourceReference=missing["sourceReference"])
        unmapped, = client.request("setBreakpoints", source={"sourceReference": missing["sourceReference"]},
                                   breakpoints=[{"line": 8}])["breakpoints"]
        expect(unmapped["verified"], True)
        client.request("disconnect")

    with adapter() as (_, client):
        prepare(client, program, cwd=str(home), sourceMap=[[virtual, str(local.relative_to(home))]])
        caller_source = str(local / "main.dew")
        callee_source = str(local / "bump.dew")
        found = client.request("breakpointLocations", source={"path": caller_source}, line=8)
        expect(found["breakpoints"], [{"line": 8, "column": 13}])
        breakpoint, = client.request("setBreakpoints", source={"path": caller_source},
                                     breakpoints=[{"line": 8}])["breakpoints"]
        expect((breakpoint["verified"], breakpoint["source"]["path"]), (True, caller_source))
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]
        caller = frame(client, thread, "caller", 8)
        expect(caller["source"]["path"], caller_source)
        request_and_stop(client, "stepIn", "step", threadId=thread)
        callee = frame(client, thread, "bump", 3)
        expect(callee["source"]["path"], callee_source)
        expect(expression(client, "input", callee["id"]), "8")
        sources = client.request("loadedSources")["sources"]
        source = next(source for source in sources if source["path"] == callee_source)
        contents = client.request("source", sourceReference=source["sourceReference"])["content"]
        expect(contents, (local / "bump.dew").read_bytes().decode())
        expect(client.request("setBreakpoints", source={"path": f"{virtual}/main.dew"}, breakpoints=[])["breakpoints"], [])
        client.request("continue", threadId=thread)
        finish(client, 75)


def checked_data(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        rows = breakpoints(client, "runtime_values.dew", {"line": 2, "condition": "no_such_value == 1"}, 8)
        expect(len(rows), 2)
        start(client)
        result = stopped(client, "breakpoint")
        if "unknown Dew binding" not in result["description"]:
            raise AssertionError(result)
        thread = result["threadId"]
        item = frame(client, thread, "inspect", 2)
        expect(expression(client, "data[1] + first", item["id"]), "9223372036854775851")
        expect(expression(client, "false && data[999] == 0u64", item["id"]), "false")
        failure(client, "evaluate", "out of bounds", frameId=item["id"], expression="data[2]")
        failure(client, "evaluate", "division by zero", frameId=item["id"], expression="first / 0u64")
        request_and_stop(client, "continue", "breakpoint", threadId=thread)
        item = frame(client, thread, "inspect", 8)
        values = dap_variables(client, item)
        expect(values["data"]["indexedVariables"], 142)
        page = client.request("variables", variablesReference=values["data"]["variablesReference"], start=140, count=2)
        expect([value["value"] for value in page["variables"]], ["18446744073709551614"] * 2)
        client.request("continue", threadId=thread)
        finish(client, 42)


def checked_lldb_commands(lldb, program, settings=()):
    script = (ROOT / "debugger/lldb_commands.py").as_posix()
    commands = ("settings set target.disable-aslr false", *settings, f'command script import "{script}"',
                "breakpoint set --file runtime_values.dew --line 2", "run",
                "dew eval data[1] + first", "dew values", "continue")
    with tempfile.TemporaryDirectory(prefix="dew-lldb-commands-") as directory:
        source = Path(directory) / "check.lldb"
        source.write_text("\n".join(commands) + "\n", encoding="utf-8")
        try:
            output = run(lldb, "--no-lldbinit", "--batch", program, "--source", source,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True).stdout
        except subprocess.CalledProcessError as error:
            raise AssertionError(error.stdout) from error
    for expected in ("(U64) 9223372036854775851", "(Ref<Array>) data = 2 elements", "exited with status = 42"):
        if expected not in output:
            raise AssertionError(output)


def compound_values(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        breakpoints(client, "aggregates.dew", 19)
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]
        item = frame(client, thread, "inspect", 19)
        expect(expression(client, "payload.choice.point.weight", item["id"]), "-9007199254740993")
        expect(expression(client, "payload.serial", item["id"]), "18446744073709551614")
        expect(expression(client, "payload.choice.tag == 1 && payload.choice.marked", item["id"]), "true")
        expect(expression(client, "product.1", item["id"]), "-2.5")
        failure(client, "evaluate", "no field", frameId=item["id"], expression="absent.point.position")
        client.request("continue", threadId=thread)
        finish(client, 42)


def checked_failure(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        expect(client.request("setExceptionBreakpoints", filters=["dewChecked"])["breakpoints"], [{"verified": True}])
        start(client)
        result = stopped(client, "exception")
        thread = result["threadId"]
        info = client.request("exceptionInfo", threadId=thread)
        expect(info["exceptionId"], "dew.checked.38")
        stack = client.request("stackTrace", threadId=thread)["stackFrames"]
        user = next(item for item in stack if item["name"] == "checked_failure")
        expect((user["line"], expression(client, "before", user["id"])), (3, "42"))
        client.request("continue", threadId=thread)
        output_until_exit(client, 70, stderr=b"trap: assertion failed\n")


def checked_worker_failure(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map), env={"DEW_TASK_WORKERS": "1", "DEW_TASK_QUEUE": "1"})
        start(client)
        worker = stopped(client, "exception")["threadId"]
        info = client.request("exceptionInfo", threadId=worker)
        expect(info["exceptionId"], "dew.checked.38")
        stack = client.request("stackTrace", threadId=worker)["stackFrames"]
        user, = (item for item in stack if item["name"] == "debug_worker")
        expect((user["line"], Path(user["source"]["path"])), (8, SOURCES / "worker_failure.dew"))
        expect(expression(client, "snapshot[0]", user["id"]), "42")
        expect(expression(client, "limit", user["id"]), "41")

        task, = client.request("dewdrop/tasks")["tasks"]
        expect((task["id"], task["state"], task["threadId"], task["input"]), ("1", "running", worker, "41"))
        selected = client.request("dewdrop/selectTask", taskId=task["id"])
        expect((selected["threadId"], selected["line"]), (worker, 8))
        expect(expression(client, "snapshot[0]", selected["frameId"]), "42")
        owners = []
        for thread in client.request("threads")["threads"]:
            owner = thread["id"]
            if owner == worker:
                continue
            stack = client.request("stackTrace", threadId=owner)["stackFrames"]
            owners.extend((owner, item) for item in stack if item["name"] == "main")
        (owner, owner_frame), = owners
        expect((owner_frame["line"], expression(client, "snapshot[0]", owner_frame["id"])), (17, "99"))
        failure(client, "exceptionInfo", "Dew exception", threadId=owner)

        client.request("continue", threadId=worker)
        output_until_exit(client, 70, stderr=b"trap: assertion failed\n")


def task_steps(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map), env={"DEW_TASK_WORKERS": "0", "DEW_TASK_QUEUE": "1"})
        breakpoints(client, "tasks.dew", 17)
        start(client)
        thread = stopped(client, "breakpoint")["threadId"]
        parent = frame(client, thread, "main", 17)
        target, = client.request("stepInTargets", frameId=parent["id"])["targets"]
        stopped_task = request_and_stop(client, "stepIn", "step", threadId=thread, targetId=target["id"])
        expect(stopped_task["description"], "spawned Dew task")
        frame(client, thread, "branch", 7)
        task, = client.request("dewdrop/tasks")["tasks"]
        expect((task["id"], task["threadId"], task["state"]), ("1", thread, "running"))
        selected = client.request("dewdrop/selectTask", taskId="1")
        expect((selected["threadId"], selected["line"]), (thread, 7))
        expect(expression(client, "seed"), "23")
        completed = request_and_stop(client, "stepOut", "step", threadId=thread)
        expect(completed["description"], "Dew task completed")
        after, child = client.request("dewdrop/tasks")["tasks"]
        expect((after["state"], after["result"], after["threadId"]), ("completed", "42", None))
        expect((child["parentId"], child["state"], child["result"]), ("1", "joined", "30"))
        failure(client, "dewdrop/selectTask", "no live frame", taskId="1")
        breakpoints(client, "tasks.dew")
        client.request("continue", threadId=thread)
        finish(client, 42)


@contextmanager
def debug_input_gate(channel):
    if sys.platform != "win32":
        os.mkfifo(channel)
        # Holding both ends permits a release byte before the inline case reaches the read.
        try:
            with channel.open("r+b", buffering=0) as gate:
                yield str(channel), lambda: gate.write(b"x")
        finally:
            channel.unlink()
        return

    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateNamedPipeW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                       wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p)
    create.restype = wintypes.HANDLE
    connect = kernel.ConnectNamedPipe
    connect.argtypes = (wintypes.HANDLE, ctypes.c_void_p)
    connect.restype = wintypes.BOOL
    write = kernel.WriteFile
    write.argtypes = (wintypes.HANDLE, ctypes.c_char_p, wintypes.DWORD,
                      ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p)
    write.restype = wintypes.BOOL
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL

    path = rf"\\.\pipe\dew-debug-input-{uuid4().hex}"
    handle = create(path, 2, 1, 1, 4096, 0, 0, None)  # PIPE_ACCESS_OUTBOUND, PIPE_NOWAIT
    if handle in (None, ctypes.c_void_p(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    connected = False

    def release():
        nonlocal connected
        if not connected:
            if not connect(handle, None) and ctypes.get_last_error() != 535:  # ERROR_PIPE_CONNECTED
                raise ctypes.WinError(ctypes.get_last_error())
            connected = True
        written = wintypes.DWORD()
        if not write(handle, b"x", 1, ctypes.byref(written), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return written.value

    try:
        yield path, release
    finally:
        close(handle)


def short_task_steps(program, source_map=()):
    source = "short_tasks.dew"
    for workers in (0, 1, 2):
        channel = program.parent / f"short-task-input-{workers}"
        with debug_input_gate(channel) as (stdin, release), adapter() as (_, client):
            prepare(client, program, stdin=stdin, sourceMap=list(source_map),
                    env={"DEW_TASK_WORKERS": str(workers), "DEW_TASK_QUEUE": "1"})
            breakpoints(client, source, 5)
            start(client)
            owner = stopped(client, "breakpoint")["threadId"]
            initial = frame(client, owner, "main", 5)
            expect(client.request("stepInTargets", frameId=initial["id"])["targets"], [])
            breakpoints(client, source, 7)
            for identity in (1, 2):
                client.request("continue", threadId=owner)
                expect(stopped(client, "breakpoint")["threadId"], owner)
                before = frame(client, owner, "main", 7)
                expect(client.request("stepInTargets", frameId=before["id"])["targets"], [])
                breakpoints(client, source)
                request_and_stop(client, "next", "step", threadId=owner)
                spawn = frame(client, owner, "main", 7)
                target, = client.request("stepInTargets", frameId=spawn["id"])["targets"]
                expect(target["label"], "Enter spawned task tiny")
                child = request_and_stop(client, "stepIn", "step", threadId=owner, targetId=target["id"])
                expect(child["description"], "spawned Dew task")
                thread = child["threadId"]
                expect(thread == owner, workers == 0)
                expect(len(client.request("threads")["threads"]), workers + 1)
                leaf = frame(client, thread, "tiny", 1)
                expect(expression(client, "input", leaf["id"]), str(39 + identity))
                stack = client.request("stackTrace", threadId=thread)["stackFrames"]
                expect(any(item["name"] == "main" for item in stack), workers == 0)
                active = client.request("dewdrop/tasks")["tasks"]
                task, = (task for task in active if task["state"] == "running")
                expect((task["id"], task["threadId"], task["line"]), (str(identity), thread, 7))
                complete = request_and_stop(client, "stepOut", "step", threadId=thread)
                expect(complete["description"], "Dew task completed")
                history = client.request("dewdrop/tasks")["tasks"]
                task, = (task for task in history if task["id"] == str(identity))
                expect((task["result"], task["threadId"]), (str(40 + identity), None))
                expect(release(), 1)
                if identity == 1:
                    breakpoints(client, source, 7)
            client.request("continue", threadId=owner)
            finish(client, 42)


def pause_and_attach(program):
    with adapter() as (_, client):
        prepare(client, program, stopOnEntry=True)
        start(client)
        thread = stopped(client, "entry")["threadId"]
        for _ in range(2):
            client.request("continue", threadId=thread)
            request_and_stop(client, "pause", "pause", threadId=thread)
        client.request("terminate")
        client.event("exited")
        client.event("terminated")
        client.request("disconnect")
    with adapter() as (engine, client):
        grant = "import ctypes,os,sys; ctypes.CDLL(None).prctl(0x59616d61, int(sys.argv[1]), 0, 0, 0); os.execv(sys.argv[2], [sys.argv[2]])"
        with subprocess.Popen((sys.executable, "-c", grant, str(engine.pid), str(program))) as target:
            try:
                prepare(client, program, command="attach", processId=target.pid)
                start(client)
                stopped(client, "entry")
                failure(client, "restart", "launched by this session")
                client.request("disconnect", terminateDebuggee=False)
                client.event("terminated")
                expect(target.poll(), None)
            finally:
                if target.poll() is None:
                    target.terminate()
                    try:
                        target.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        target.kill()
                        target.wait(timeout=TIMEOUT)


def wait_marker(target):
    ready = Queue(maxsize=1)
    stream = os.fdopen(os.dup(target.stdout.fileno()), "rb", buffering=0)

    def read_marker():
        with stream:
            ready.put(stream.read(1))

    Thread(target=read_marker, daemon=True).start()
    try:
        expect(ready.get(timeout=TIMEOUT), b"R")
    except Empty:
        raise TimeoutError("the attach fixture did not enter its host call") from None


@contextmanager
def launch_waiter(engine, program):
    command = (program,)
    owner_thread = None
    if sys.platform == "linux":
        grant = ("import ctypes,os,sys; ctypes.CDLL(None).prctl(0x59616d61, int(sys.argv[1]), 0, 0, 0); "
                 "os.execv(sys.argv[2], [sys.argv[2]])")
        command = (sys.executable, "-c", grant, str(engine.pid), program)
    if sys.platform == "win32":
        import _winapi

        create = _winapi.CreateProcess

        def record_owner(*args, **kwargs):
            nonlocal owner_thread
            process = create(*args, **kwargs)
            owner_thread = process[3]
            return process

        # Popen closes the primary thread handle and discards its ID.
        with patch.object(_winapi, "CreateProcess", record_owner):
            target = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    else:
        target = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        wait_marker(target)
        yield target, owner_thread
    finally:
        try:
            if target.poll() is None:
                target.kill()
            target.wait(timeout=TIMEOUT)
        finally:
            target.stdin.close()
            target.stdout.close()


def check_attach_wait(program, source_map=(), *, running=None, pause=True, trace_packets=False):
    # Close the controller first if attach or stepping fails. Windows can
    # hold a terminated debuggee until the controller handles its exit event.
    with ExitStack() as waiters, adapter(trace_packets=trace_packets) as (engine, client):
        target, thread = waiters.enter_context(launch_waiter(engine, running or program))
        prepare(client, program, command="attach", processId=target.pid, sourceMap=list(source_map))
        point, = breakpoints(client, "attach_wait.dew", 5)
        expect(point["verified"], True)
        start(client)
        stopped(client, "entry")
        threads = [candidate["id"] for candidate in client.request("threads")["threads"]]
        if thread is None:
            owners = []
            for candidate in threads:
                stack = client.request("stackTrace", threadId=candidate)["stackFrames"]
                if any(item["name"] == "dh_attach_wait" for item in stack):
                    owners.append(candidate)
            thread, = owners
        expect(thread in threads, True)
        client.request("continue", threadId=thread)
        if pause:
            paused = request_and_stop(client, "pause", "pause", threadId=thread)
            expect(paused["threadId"], thread)
            client.request("continue", threadId=thread)
        target.stdin.write(b"x")
        target.stdin.flush()
        try:
            event = stopped(client, "breakpoint")
        except TimeoutError:
            messages = [item["body"] for item in client.pending if item.get("event") == "output"]
            print(f"Attach target exit status: {target.poll()}; DAP output: {messages}", file=sys.stderr)
            raise
        expect(event["threadId"], thread)
        expect(event["hitBreakpointIds"], [point["id"]])
        current = frame(client, thread, "main", 5)
        expect(Path(current["source"]["path"]).resolve(), SOURCES / "attach_wait.dew")
        expect(expression(client, "result", current["id"]), "42")
        client.request("disconnect", terminateDebuggee=False)
        client.event("terminated")
        wait_marker(target)
        expect(target.poll(), None)
        target.stdin.write(b"x")
        target.stdin.flush()
        expect(target.wait(timeout=TIMEOUT), 42)


def mismatched_attach(program, unrelated, source_map=()):
    cases = (False, True) if sys.platform in ("linux", "darwin") else (False,)
    for replaced in cases:
        with (tempfile.TemporaryDirectory(prefix="dew-wrong-attach-") as temporary,
              ExitStack() as waiters, adapter() as (engine, client)):
            running = program
            if replaced:
                running = Path(shutil.copy2(program, temporary))
            target, _ = waiters.enter_context(launch_waiter(engine, running))
            if replaced:
                replacement = Path(shutil.copy2(unrelated, Path(temporary) / "replacement"))
                if sys.platform == "darwin":
                    dwarf = Path("Contents/Resources/DWARF")
                    symbols = unrelated.with_name(unrelated.name + ".dSYM") / dwarf / unrelated.name
                    selected = running.with_name(running.name + ".dSYM") / dwarf / running.name
                    selected.parent.mkdir(parents=True)
                    shutil.copy2(symbols, selected)
                else:
                    symbols = unrelated.with_name(unrelated.name + ".debug")
                    if symbols.is_file():
                        shutil.copy2(symbols, temporary)
                replacement.replace(running)
            prepare(client, running if replaced else unrelated, command="attach",
                    processId=target.pid, sourceMap=list(source_map))
            point, = breakpoints(client, "main.dew", 7)
            expect(point["verified"], True)
            failure(client, "configurationDone", "running executable does not match the selected Dew build")
            failure(client, "modules", "no active Dew debug target")
            client.request("disconnect", terminateDebuggee=False)
            expect(target.poll(), None)
            expect(target.communicate(b"xx", timeout=TIMEOUT), (b"R", None))
            expect(target.returncode, 42)


def check_native_thread_stop(client, process_id, expected_threads):
    reported = {thread["id"] for thread in client.request("threads")["threads"]}
    if sys.platform == "win32":
        # DebugBreakProcess can introduce a temporary system thread.
        expect(expected_threads <= reported, True)
    else:
        expect(reported, expected_threads)
    if sys.platform != "linux":
        for thread in expected_threads:
            expect(bool(client.request("stackTrace", threadId=thread, levels=1)["stackFrames"]), True)
        return
    native = Path(f"/proc/{process_id}/task")
    expect({int(task.name) for task in native.iterdir()}, expected_threads)
    for thread_id in expected_threads:
        fields = dict(line.split(":", 1) for line in (native / str(thread_id) / "status").read_text().splitlines())
        if fields["State"].strip()[0] not in "Tt":
            raise AssertionError(f"native thread {thread_id} kept running at an all-thread stop")


def build_thread_fixtures(compiler, clang, work, platform, *options):
    arch = platform.removeprefix("linux-")
    provider = work / "thread-control.o"
    run(clang, f"--target={arch}-linux-gnu", *C_FLAGS, "-fno-omit-frame-pointer", "-funwind-tables",
        "-c", SOURCES / "thread_control_host.c", "-o", provider)
    programs = []
    for fixture in ("thread_control", "worker_failure"):
        program = work / fixture.replace("_", "-")
        build(compiler, "dew", program, "--debug-runtime", "inspect", "--link-object", provider, *options,
              sources=(SOURCES / f"{fixture}.dew",), platform=platform)
        programs.append(program)
    return programs


def check_thread_control(program, source_map=()):
    source = "thread_control.dew"
    for interrupt_step in (True, False):
        channel = program.with_name(f"host-input-{interrupt_step}")
        with debug_input_gate(channel) as (stdin, release), adapter() as (_, client):
            prepare(client, program, stdin=stdin, sourceMap=list(source_map),
                    env={"DEW_TASK_WORKERS": "1", "DEW_TASK_QUEUE": "1"})
            points = breakpoints(client, source, 23, 10) if interrupt_step else breakpoints(client, source, 23)
            expect(all(point["verified"] for point in points), True)
            client.request("configurationDone")
            process_id = client.event("process")["systemProcessId"]
            current = stopped(client, "breakpoint")
            owner = current["threadId"]
            if sys.platform == "linux":
                expect(owner, process_id)
            expect(current["hitBreakpointIds"], [points[0]["id"]])
            task, = client.request("dewdrop/tasks")["tasks"]
            worker = task["threadId"]
            expect(task["state"], "running")
            if owner == worker or worker is None:
                raise AssertionError(f"worker was not scheduled on a separate native thread: {task}")
            threads = {owner, worker}
            check_native_thread_stop(client, process_id, threads)
            failure(client, "next", "other native threads", threadId=owner, singleThread=True)
            failure(client, "continue", "all native threads", threadId=owner, singleThread=True)
            if interrupt_step:
                client.request("next", threadId=owner)
                resumed = client.event("continued")
                expect((resumed["threadId"], resumed["allThreadsContinued"]), (owner, True))
                competing = stopped(client, "breakpoint")
                expect((competing["threadId"], competing["hitBreakpointIds"]), (worker, [points[1]["id"]]))
                check_native_thread_stop(client, process_id, threads)
                waiting = frame(client, worker, "debug_worker", 10)
                expect(expression(client, "received", waiting["id"]), "41")
                expect(breakpoints(client, source), [])
            else:
                request_and_stop(client, "stepIn", "step", threadId=owner)
                frame(client, owner, "owner_wait", 15)
                request_and_stop(client, "stepOut", "step", threadId=owner)
                joined = frame(client, owner, "main", 24)
                expect(expression(client, "published", joined["id"]), "42")
            host_breakpoint, = client.request("setFunctionBreakpoints", breakpoints=[
                {"name": "dh_wait_for_host_input"},
            ])["breakpoints"]
            expect(host_breakpoint["verified"], True)
            client.request("continue", threadId=owner)
            entry = stopped(client, "breakpoint")
            expect((entry["threadId"], entry["hitBreakpointIds"]), (owner, [host_breakpoint["id"]]))
            entry_frames = client.request("stackTrace", threadId=owner)["stackFrames"]
            expect(entry_frames[0]["name"], "dh_wait_for_host_input")
            expect(client.request("setFunctionBreakpoints", breakpoints=[])["breakpoints"], [])
            stopped_threads = client.request("threads")["threads"]
            client.request("continue", threadId=owner)
            marker = client.event("output")
            expect((marker["category"], base64.b64decode(marker["data"]["bytes"])), ("stdout", b"W"))
            expect(client.request("threads")["threads"], stopped_threads)
            failure(client, "stackTrace", "requires a stopped process", threadId=owner)
            request_and_stop(client, "pause", "pause", threadId=owner)
            check_native_thread_stop(client, process_id, threads)
            frames = client.request("stackTrace", threadId=owner)["stackFrames"]
            names = {item["name"] for item in frames}
            # On Windows ARM64, LLDB can omit the C frame inside system I/O.
            system_read = (sys.platform == "win32" and native_host_arch() == "aarch64" and
                           frames and frames[0]["name"] == "NtReadFile")
            blocked = "dh_wait_for_host_input" in names or system_read
            if not blocked:
                raise AssertionError(f"the native owner was not in its blocking host call: {frames}")
            caller, = [item for item in frames if item["name"] == "main"]
            expect((caller["source"]["name"], caller["line"]), (source, 25))
            expect(expression(client, "published", caller["id"]), "42")
            client.request("pause", threadId=owner)
            check_native_thread_stop(client, process_id, threads)
            expect(release(), 1)
            client.request("continue", threadId=owner)
            output_until_exit(client, 42)
            expect([message for message in client.pending if message.get("event") == "stopped"], [])


@contextmanager
def watch_exit(pid):
    if sys.platform == "win32":
        import _winapi

        process = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, pid)
        try:
            yield lambda: _winapi.WaitForSingleObject(process, TIMEOUT * 1000) == _winapi.WAIT_OBJECT_0
        finally:
            _winapi.CloseHandle(process)
        return
    if sys.platform == "darwin":
        with closing(select.kqueue()) as queue:
            event = select.kevent(pid, filter=select.KQ_FILTER_PROC, flags=select.KQ_EV_ADD, fflags=select.KQ_NOTE_EXIT)
            queue.control([event], 0)
            yield lambda: any(ready.fflags & select.KQ_NOTE_EXIT for ready in queue.control(None, 1, TIMEOUT))
        return
    descriptor = os.pidfd_open(pid)
    try:
        yield lambda: bool(select.select([descriptor], [], [], TIMEOUT)[0])
    finally:
        os.close(descriptor)


def restart_and_disconnect(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        point, = breakpoints(client, "main.dew", {"line": 2, "hitCondition": "1"})
        client.request("configurationDone")
        first_pid = client.event("process")["systemProcessId"]
        first = stopped(client, "breakpoint")
        expect(first["hitBreakpointIds"], [point["id"]])
        original = frame(client, first["threadId"], "caller", 2)
        failure(client, "restart", "invalid environment", arguments={"env": {"": "invalid"}})
        expect(expression(client, "input", original["id"]), "4")
        with watch_exit(first_pid) as exited:
            client.request("restart")
            second_pid = client.event("process")["systemProcessId"]
            if second_pid == first_pid or not exited():
                raise AssertionError("restart kept the old native process")
        second = stopped(client, "breakpoint")
        expect(second["hitBreakpointIds"], [point["id"]])
        failure(client, "scopes", "stale", frameId=original["id"])
        current = frame(client, second["threadId"], "caller", 2)
        expect(expression(client, "input", current["id"]), "4")
        with watch_exit(second_pid) as exited:
            client.request("disconnect")
            client.event("terminated")
            if not exited():
                raise AssertionError("disconnect kept the session-owned native process")


def wait_untraced(process_id):
    path = Path(f"/proc/{process_id}/status")
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        fields = dict(line.split(":", 1) for line in path.read_text().splitlines())
        if fields["TracerPid"].strip() == "0" and fields["State"].strip()[0] not in "TtZX":
            return
        time.sleep(0.01)
    raise AssertionError(f"LLDB left test process {process_id} stopped or traced")


def editor_loss(program, source_map=()):
    with adapter() as (engine, client):
        prepare(client, program, stopOnEntry=True, sourceMap=list(source_map))
        pid = start(client)["systemProcessId"]
        stopped(client, "entry")
        with watch_exit(pid) as exited:
            engine.stdin.close()
            expect(engine.wait(timeout=TIMEOUT), 0)
            if not exited():
                raise AssertionError("editor loss kept the session-owned native process")


def run_entry(program, source_map=()):
    with adapter() as (_, client):
        prepare(client, program, stopOnEntry=True, sourceMap=list(source_map))
        start(client)
        thread = stopped(client, "entry")["threadId"]
        current = frame(client, thread, "run", 2)
        expect(Path(current["source"]["path"]), SOURCES / "entry_run.dew")
        if sys.platform == "win32":
            expect(current["column"], 32)
        expect(expression(client, "mode", current["id"]), "0")
        client.request("continue", threadId=thread)
        finish(client, 0)


def controller_loss(program):
    editor_loss(program)
    with adapter(-signal.SIGKILL) as (engine, client):
        prepare(client, program, stopOnEntry=True)
        client.request("configurationDone")
        pid = client.event("process")["systemProcessId"]
        stopped(client, "entry")
        descriptor = os.pidfd_open(pid)
        try:
            engine.kill()
            expect(engine.wait(timeout=TIMEOUT), -signal.SIGKILL)
            wait_untraced(pid)
        finally:
            try:
                signal.pidfd_send_signal(descriptor, signal.SIGKILL)
            except ProcessLookupError:
                pass
            select.select([descriptor], [], [], TIMEOUT)
            os.close(descriptor)


def output_bytes(program):
    with adapter() as (_, client):
        prepare(client, program)
        start(client)
        output_until_exit(client, 42, stdout=b"\x00\xffA")


def hardware_fault(program, source_map=(), *, exception_id="native.4"):
    with adapter() as (_, client):
        prepare(client, program, sourceMap=list(source_map))
        start(client)
        event = stopped(client, "exception")
        thread = event["threadId"]
        info = client.request("exceptionInfo", threadId=thread)
        if exception_id is not None:
            expect(info["exceptionId"], exception_id)
        elif not info["exceptionId"].startswith("native."):
            raise AssertionError(info)
        stack = client.request("stackTrace", threadId=thread)["stackFrames"]
        parent = next(item for item in stack if item["name"] == "main")
        expect((parent["line"], expression(client, "before", parent["id"])), (5, "42"))
        client.request("disconnect", terminateDebuggee=True)


def failed_attach(program):
    with adapter() as (_, client):
        prepare(client, program, command="attach", processId=1 << 28)
        request = client.send("configurationDone")
        response = client.receive(lambda item: item.get("request_seq") == request)
        expect(response["success"], False)
        if not response.get("message"):
            raise AssertionError(response)
        client.request("disconnect")


def models():
    from debugger import macos_process

    identity = "192E9902-2AD3-4CAD-BB3A-EF0123456789"
    raw_uuid = bytes.fromhex(identity.replace("-", ""))

    def process_info(pid, flavor, flags, buffer, size):
        expect((pid, flavor, flags, size), (1729, 17, 0, 56))
        buffer[:len(raw_uuid)] = raw_uuid
        return size

    lookup = Mock(side_effect=process_info)
    with patch.object(macos_process.ctypes, "CDLL", return_value=SimpleNamespace(proc_pidinfo=lookup)):
        expect(macos_process.running_macho_identity(1729), identity)
        rejected = Adapter.__new__(Adapter)
        rejected.inspector = SimpleNamespace(host="macos")
        rejected.pid = 1729
        rejected.attach_identity = "CD63AF16-CF97-43AB-A25C-57080425CCE2"
        rejected.lldb = Mock()
        with patch.object(sys, "platform", "darwin"):
            for response, message in ((process_info, "running executable does not match the selected Dew build"),
                                      (lambda *args: 16, "could not verify the running executable's identity"),
                                      (lambda *args: 56, "could not verify the running executable's identity")):
                lookup.side_effect = response
                try:
                    rejected.attach_process()
                except RequestError as error:
                    expect(str(error), message)
                else:
                    raise AssertionError("an unverified macOS process was accepted for attach")
                expect(rejected.state, "attach-failed")
                rejected.lldb.SBAttachInfo.assert_not_called()

    def state(status, stop_signal=0, *, flags=0, unique_id=37):
        data = bytearray(192)
        struct.pack_into("<4I", data, 0, flags, status, stop_signal, 1729)
        struct.pack_into("<16sQQi", data, 136, raw_uuid, unique_id, 1, 4)
        return bytes(data)

    with (patch.object(macos_process, "process_info", return_value=state(3)) as info,
          patch.object(macos_process.os, "kill") as signal_process,
          patch.object(macos_process.signal, "SIGSTOP", 17)):
        eligible = macos_process.detach_resume_identity(1729, identity)
        expect(eligible, (identity, 37, 4))
        info.assert_called_once_with(1729, 18, 192)
        for snapshot in (state(3), state(4, 17, flags=2), state(4, 17, flags=4),
                         state(4, 17, unique_id=38), state(4, 18)):
            info.return_value = snapshot
            macos_process.resume_detached_process(1729, eligible)
        signal_process.assert_not_called()
        info.return_value = state(4, 17)
        expect(macos_process.detach_resume_identity(1729, identity), None)
        macos_process.resume_detached_process(1729, eligible)
        signal_process.assert_called_once_with(1729, signal.SIGCONT)

    process = MagicMock()
    process.GetStopID.return_value = 14
    session = SimpleNamespace(lldb=SimpleNamespace(eStateStopped=5), process=process, last_stop=13,
                              state="running", writer=Mock(), output=Mock())
    Adapter.report_stop(session)
    expect((session.last_stop, session.state), (13, "running"))
    session.writer.event.assert_not_called()
    session.output.assert_not_called()

    engine = SimpleNamespace(eStopReasonException=1, eStopReasonSignal=2)
    thread = Mock()
    file = thread.GetFrameAtIndex.return_value.GetModule.return_value.GetFileSpec.return_value
    file.GetFilename.return_value = "NTDLL.DLL"
    session = SimpleNamespace(lldb=engine, inspector=SimpleNamespace(host="windows"), pause_pending=None,
                              process=Mock())
    session.process.GetUnixSignals.return_value.GetSignalAsCString.side_effect = {5: "SIGTRAP", 19: "SIGCONT"}.get
    control = Adapter.native_control_stop
    breakpoint = "Exception 0x80000003 encountered at address 0x100000"
    expect(control(session, thread, engine.eStopReasonException, 0, breakpoint, True), "entry")
    expect(control(session, thread, engine.eStopReasonException, 0, breakpoint, False), None)
    expect(control(session, thread, engine.eStopReasonSignal, 5, "signal SIGTRAP", True), "entry")
    session.pause_pending = 42
    expect(control(session, thread, engine.eStopReasonException, 0, breakpoint, False), "pause")
    expect(control(session, thread, engine.eStopReasonException, 0, "Exception 0xc0000005", False), None)
    expect(control(session, thread, engine.eStopReasonSignal, 19, "interrupt", False), "pause")
    expect(control(session, thread, engine.eStopReasonSignal, 19, "signal SIGCONT", False), None)
    expect(control(session, thread, engine.eStopReasonSignal, 5, "signal SIGTRAP", False), None)
    expect(Adapter.native_exception_id(session, 0, "Exception 0xC000001D at 0x100000"), "native.0xc000001d")
    file.GetFilename.return_value = "program.exe"
    expect(control(session, thread, engine.eStopReasonException, 0, breakpoint, False), None)
    expect(control(session, thread, engine.eStopReasonSignal, 5, "signal SIGTRAP", True), None)
    expect(control(session, thread, engine.eStopReasonSignal, 5, "Windows loader breakpoint", True), "entry")
    expect(control(session, thread, engine.eStopReasonSignal, 5, "Windows loader breakpoint", False), None)
    session.inspector.host = "macos"
    session.process = Mock()
    names = {2: "SIGINT", 17: "SIGSTOP", 19: "SIGCONT"}
    session.process.GetUnixSignals.return_value.GetSignalAsCString.side_effect = names.get
    expect(control(session, thread, engine.eStopReasonSignal, 2, "", False), "pause")
    session.pause_pending = None
    expect(control(session, thread, engine.eStopReasonSignal, 17, "", True), "entry")
    expect(control(session, thread, engine.eStopReasonSignal, 19, "", True), None)
    expect(Adapter.native_exception_id(session, 4, "SIGILL"), "native.4")

    with tempfile.TemporaryDirectory(prefix="dew-rejected-stream-") as directory:
        launcher = Mock()
        launcher.AddOpenFileAction.side_effect = (True, True, False)
        redirector = Adapter.__new__(Adapter)
        redirector.launch = SimpleNamespace(stdin=os.devnull)
        redirector.temp = SimpleNamespace(name=directory)
        redirector.launch_count = 1
        redirector.outputs = []
        try:
            redirector.redirect_launch_streams(launcher)
        except RequestError as error:
            expect(str(error), "LLDB could not redirect the Dew debuggee's stderr")
        else:
            raise AssertionError("the adapter accepted a rejected redirection")
        expect(redirector.outputs, [])

    def missing(name):
        raise EvaluationError(f"unknown {name}")

    for sample, expected in (("18446744073709551615u64 + 2u64", "1"), ("-7i64 / 3i64", "-2"),
                             ("-7i64 % 3i64", "-1"), ("2u32 ** 3u32 ** 2u32", "512"),
                             ("true || unknown", "true"), ("1u32 << 33", "2"), ("U32(-1i64)", "4294967295")):
        expect(text(evaluate(sample, missing)), expected)
    with patch("debugger.evaluate.time.monotonic", side_effect=(0.0, 0.1, 0.501)):
        try:
            evaluate("value", lambda _: Value("U32", 42))
        except EvaluationError as error:
            expect(str(error), "Dew evaluation limit exceeded")
        else:
            raise AssertionError("the evaluator accepted a value read past its deadline")
    request = json.dumps({"seq": 1, "type": "request", "command": "initialize", "arguments": {"label": "Dew λ"}},
                         ensure_ascii=False).encode()
    packet = f"Content-Length: {len(request)}\r\n\r\n".encode() + request
    stream = BytesIO(packet + packet)
    expect(read_message(stream)["arguments"]["label"], "Dew λ")
    expect(read_message(stream)["seq"], 1)
    expect(read_message(stream), None)
    with patch("debugger.protocol.os.read", side_effect=[packet[:8], packet[8:37], packet[37:], b""]):
        source = Input(0)
        expect(read_message(source)["arguments"]["label"], "Dew λ")
        expect(read_message(source), None)
    for malformed in (packet[:-1], b"Content-Length: 2000000\r\n\r\n", b"Content-Length: 1\r\nContent-Length: 1\r\n\r\na"):
        try:
            read_message(BytesIO(malformed))
        except ProtocolError:
            continue
        raise AssertionError("malformed DAP framing was accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build/dewdrop")
    parser.add_argument("--lldb", default="lldb")
    args = parser.parse_args()
    models()
    with tempfile.TemporaryDirectory(prefix="dewdrop-dap-check-") as directory:
        work = Path(directory)
        for name, files, test in (("step", ("main.dew", "bump.dew"), source_steps),
                                  ("runtime", ("runtime_values.dew",), checked_data),
                                  ("compound", ("aggregates.dew",), compound_values),
                                  ("failure", ("failure.dew",), checked_failure), ("tasks", ("tasks.dew",), task_steps),
                                  ("pause", ("pause.dew",), pause_and_attach), ("output", ("output.dew",), output_bytes)):
            kind = "bootstrap" if name == "output" else "dew"
            compiler = args.bootstrap if kind == "bootstrap" else args.compiler
            binary = work / name
            build(compiler.resolve(), kind, binary, "--debug-runtime", "inspect", sources=tuple(SOURCES / file for file in files))
            test(binary)
            print(f"Dew DAP {name} passed")
        restart_and_disconnect(work / "step")
        print("Dew DAP restart, fresh process and handles, and owned disconnect passed")
        provider = work / "attach-wait.o"
        run("clang", "--target=x86_64-linux-gnu", *C_FLAGS, "-funwind-tables",
            "-c", SOURCES / "attach_wait_host.c", "-o", provider)
        short_tasks = work / "short-tasks"
        build(args.compiler.resolve(), "dew", short_tasks, "--debug-runtime", "inspect", "--link-object", provider,
              sources=(SOURCES / "short_tasks.dew",))
        short_task_steps(short_tasks)
        print("Dew DAP followed two short children from the same statement with zero, one, and two workers")
        attach = work / "attach-wait"
        recorded = "/dew-attach-fixtures"
        build(args.bootstrap.resolve(), "bootstrap", attach, "--debug-runtime", "inspect", "--link-object", provider,
              "--debug-prefix-map", f"{SOURCES}={recorded}", sources=(SOURCES / "attach_wait.dew",))
        relocated = Path(shutil.copy2(attach, work / "relocated-attach-wait"))
        check_attach_wait(attach, ((recorded, SOURCES.as_posix()),), running=relocated)
        print("Dew DAP attached to a host-call waiter, inspected the mapped Dew local, and detached at the breakpoint")
        mismatched_attach(attach, work / "step")
        print("Dew DAP rejected unrelated and replaced executables and preserved the running target")
        control, worker_failure = build_thread_fixtures(args.compiler.resolve(), "clang", work, "linux-x86_64")
        check_thread_control(control)
        checked_worker_failure(worker_failure)
        print("Dew DAP checked worker failure preserved both owning contexts and reported the failing thread")
        print("Dew DAP worker progress, cross-thread step interruption, and pause inside a host call passed")
        controller_loss(work / "pause")
        print("Dew DAP editor EOF terminated its target; forced Linux controller loss released the trace")
        for compiler, kind in ((args.bootstrap, "bootstrap"), (args.compiler, "dew")):
            values = work / f"{kind}-source-values"
            build(compiler.resolve(), kind, values, sources=(VALUES,))
            source_values(values)
            print(f"Dew DAP {kind} exact scalar, Unit, SIMD, and caller values passed")
            binary = work / f"{kind}-generic-breakpoints"
            build(compiler.resolve(), kind, binary, sources=(SOURCES / "generic_breakpoints.dew",))
            generic_breakpoints(binary)
            print(f"Dew DAP {kind} exact source and generic instance breakpoints passed")
            statements = work / f"{kind}-statement-steps"
            build(compiler.resolve(), kind, statements, "--debug-prefix-map", f"{SOURCES}={recorded}",
                  sources=(SOURCES / "statement_steps.dew",))
            statement_steps(statements, ((recorded, SOURCES.as_posix()),))
            print(f"Dew DAP {kind} mapped same-line statements, loop iterations, and multi-line call stepping passed")
            mapped_sources(compiler.resolve(), kind, work)
            print(f"Dew DAP {kind} rebased source paths, missing-source response, and CRLF reads passed")
        late_breakpoint(args.compiler.resolve(), work)
        print("Dew DAP pending breakpoint resolved when a native module loaded")
        failed_attach(work / "pause")
        host = work / "hardware_fault.o"
        run("clang", "--target=x86_64-linux-gnu", *C_FLAGS, "-funwind-tables",
            "-c", SOURCES / "hardware_fault_host.c", "-o", host)
        program = work / "hardware-fault"
        build(args.compiler.resolve(), "dew", program, "--debug-runtime", "inspect", "--link-object", host,
              sources=(SOURCES / "hardware_fault.dew",))
        hardware_fault(program)
        print("Dew DAP hardware fault and failed attach passed")
        checked_lldb_commands(args.lldb, work / "runtime")
        print("Dew read-only LLDB commands passed")


if __name__ == "__main__":
    main()
