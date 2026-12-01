"""Qualify stock LLDB and lldb-dap on the P0 Dew x86-64 DWARF fixture."""

import argparse
from contextlib import ExitStack
import io
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import subprocess
import sys
import tempfile
import threading
import time

from link_native import ROOT


FIXTURE = ROOT / "fixtures" / "debug" / "p0"
TIMEOUT = 15


def run(*command, **kwargs):
    if sys.platform != "win32":
        return subprocess.run(command, check=True, cwd=ROOT, timeout=TIMEOUT, **kwargs)
    if kwargs.pop("capture_output", False):
        if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
            raise ValueError("capture_output cannot be combined with stdout or stderr")
        kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    with ExitStack() as resources:
        captures = {}
        # A server that keeps an inherited pipe open can prevent Windows
        # subprocess.run from returning after it kills the timed-out client.
        for name in ("stdout", "stderr"):
            if kwargs.get(name) == subprocess.PIPE:
                captures[name] = kwargs[name] = resources.enter_context(tempfile.TemporaryFile())
        try:
            result = subprocess.run(command, cwd=ROOT, timeout=TIMEOUT, **kwargs)
        except subprocess.TimeoutExpired as error:
            for name, capture in captures.items():
                capture.seek(0)
                setattr(error, name, capture.read())
            raise
        text = any(kwargs.get(key) for key in ("text", "universal_newlines", "encoding", "errors"))
        for name, capture in captures.items():
            capture.seek(0)
            if text:
                capture = resources.enter_context(io.TextIOWrapper(
                    capture, encoding=kwargs.get("encoding"), errors=kwargs.get("errors")))
            setattr(result, name, capture.read())
        result.check_returncode()
        return result


def cli_check(lldb, program):
    commands = (
        "settings set target.disable-aslr false",
        "breakpoint set -f scalar.dew -l 7", "run", "frame variable",
        "next", "frame variable", "step", "thread backtrace", "frame variable",
        "frame select 1", "frame variable", "frame select 0", "next", "frame variable",
        "finish", "next", "frame variable", "continue",
    )
    flags = [item for command in commands for item in ("-o", command)]
    result = run(lldb, "--no-lldbinit", "--batch", program, *flags, stdout=subprocess.PIPE, text=True)
    expected = (
        r"frame #0: .*caller\(input=4\) at scalar.dew:7:",
        r"original = <variable not available>",
        r"frame #0: .*caller\(input=4\) at scalar.dew:8:",
        r"original = 7",
        r"frame #0: .*bump\(input=7\) at scalar.dew:2:",
        r"frame #1: .*caller\(input=4\) at scalar.dew:8:",
        r"doubled = <variable not available>",
        r"frame #1: .*caller\(input=4\) at scalar.dew:8:",
        r"original = 7",
        r"frame #0: .*bump\(input=7\) at scalar.dew:3:",
        r"doubled = 14",
        r"stop reason = step out",
        r"frame #0: .*caller\(input=4\) at scalar.dew:8:",
        r"frame #0: .*caller\(input=<unavailable>\) at scalar.dew:9:",
        r"result = 15",
        r"exited with status = 22",
    )
    remaining = result.stdout
    for pattern in expected:
        match = re.search(pattern, remaining)
        if match is None:
            raise AssertionError(f"LLDB output missing {pattern!r}:\n{result.stdout}")
        remaining = remaining[match.end():]
    print("LLDB source stops, scalar locations, caller frame and steps passed")


class DapClient:
    def __init__(self, process):
        self.process = process
        self.messages = Queue()
        self.pending = []
        self.seq = 0
        # The reader must not lock Popen's stream while the parent closes it.
        stream = os.fdopen(os.dup(process.stdout.fileno()), "rb")
        threading.Thread(target=self.read_messages, args=(stream,), daemon=True).start()

    def read_messages(self, stream):
        try:
            with stream:
                while first_line := stream.readline():
                    headers = {}
                    line = first_line
                    while line != b"\r\n":
                        name, value = line.decode("ascii").split(":", 1)
                        headers[name.lower()] = value.strip()
                        line = stream.readline()
                    length = int(headers["content-length"])
                    if not 0 < length <= 1024 * 1024:
                        raise ValueError(f"unexpected DAP payload size {length}")
                    self.messages.put(json.loads(stream.read(length)))
            self.messages.put(EOFError("lldb-dap closed stdout"))
        except Exception as error:
            self.messages.put(error)

    def receive(self, matches, *, timeout=TIMEOUT):
        for index, message in enumerate(self.pending):
            if matches(message):
                return self.pending.pop(index)
        deadline = time.monotonic() + timeout
        while True:
            try:
                message = self.messages.get(timeout=max(0, deadline - time.monotonic()))
            except Empty:
                received = [message.get("event", message.get("command")) for message in self.pending]
                raise TimeoutError(f"missing DAP message, received {received}") from None
            if isinstance(message, Exception):
                raise message
            if matches(message):
                return message
            if time.monotonic() >= deadline:
                raise TimeoutError("missing DAP message")
            self.pending.append(message)

    def send(self, command, **arguments):
        self.seq += 1
        payload = json.dumps({
            "seq": self.seq, "type": "request", "command": command, "arguments": arguments,
        }).encode()
        self.process.stdin.write(f"Content-Length: {len(payload)}\r\n\r\n".encode() + payload)
        self.process.stdin.flush()
        return self.seq

    def response(self, seq):
        reply = self.receive(lambda message: message.get("request_seq") == seq)
        if not reply["success"]:
            raise AssertionError(f"DAP request {seq}: {reply}")
        return reply.get("body", {})

    def request(self, command, **arguments):
        return self.response(self.send(command, **arguments))

    def event(self, name):
        return self.receive(lambda message: message.get("event") == name).get("body", {})

    def values(self, frame):
        values = {}
        for scope in self.request("scopes", frameId=frame["id"])["scopes"]:
            if scope["name"] in ("Locals", "Arguments"):
                variables = self.request("variables", variablesReference=scope["variablesReference"])
                values.update((item["name"], item["value"]) for item in variables["variables"])
        return values


def expect(actual, expected):
    if actual != expected:
        raise AssertionError(f"expected {expected!r}, got {actual!r}")


def dap_check(adapter, program):
    with subprocess.Popen((adapter,), stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=ROOT) as process:
        client = DapClient(process)
        try:
            client.request("initialize", adapterID="lldb-dap", linesStartAt1=True, columnsStartAt1=True)
            launch = client.send(
                "launch", program=str(program), cwd=str(ROOT), disableASLR=False, stopOnEntry=False,
                initCommands=["settings set target.disable-aslr false", "settings set symbols.enable-external-lookup false"],
            )
            client.event("initialized")
            reply = client.request(
                "setBreakpoints", source={"path": str(FIXTURE / "scalar.dew")},
                breakpoints=[{"line": 7}],
            )
            expect(reply["breakpoints"][0]["verified"], True)
            expect(reply["breakpoints"][0]["line"], 7)
            client.request("configurationDone")
            client.response(launch)
            stopped = client.event("stopped")
            expect(stopped["reason"], "breakpoint")
            thread = stopped["threadId"]

            def frames(*locations):
                stack = client.request("stackTrace", threadId=thread)["stackFrames"]
                for frame, (function, line) in zip(stack[:len(locations)], locations, strict=True):
                    expect(frame["name"].split("(")[0], function)
                    expect(frame["line"], line)
                    expect(Path(frame["source"]["path"]).resolve(), FIXTURE / "scalar.dew")
                return stack

            def step(command):
                client.request(command, threadId=thread)
                expect(client.event("stopped")["reason"], "step")

            def unavailable(values, name):
                rendered = values.get(name, "")
                if rendered and "unavailable" not in rendered and "not available" not in rendered:
                    raise AssertionError(f"{name} unexpectedly has a value: {rendered!r}")

            values = client.values(frames(("caller", 7))[0])
            expect(values["input"], "4")
            unavailable(values, "original")
            step("next")
            values = client.values(frames(("caller", 8))[0])
            expect(values["original"], "7")
            unavailable(values, "result")
            step("stepIn")
            stack = frames(("bump", 2), ("caller", 8))
            values = client.values(stack[0])
            expect(values["input"], "7")
            unavailable(values, "doubled")
            expect(client.values(stack[1])["original"], "7")
            step("next")
            expect(client.values(frames(("bump", 3))[0])["doubled"], "14")
            step("stepOut")
            frames(("caller", 8))
            step("next")
            expect(client.values(frames(("caller", 9))[0])["result"], "15")
            client.request("continue", threadId=thread)
            expect(client.event("exited")["exitCode"], 22)
            client.event("terminated")
            client.request("disconnect")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
    print("lldb-dap source stops, scalar locations, caller frame and steps passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "build" / "debug-p0" / "scalar-check")
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--lldb", default="lldb")
    parser.add_argument("--adapter", default="lldb-dap")
    parser.add_argument("--dwarfdump", default="llvm-dwarfdump")
    args = parser.parse_args()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    app = output / "scalar.o"
    metadata = output / "scalar-dwarf.o"
    program = output / "scalar"
    run(args.compiler.resolve(), "-Dtarget=x86_64", "-Dos=linux", FIXTURE / "scalar.dew", app)
    run(args.clang, "-c", FIXTURE / "scalar-dwarf.S", "-o", metadata)
    run(sys.executable, ROOT / "scripts" / "link_native.py", "linux-x86_64", app, program,
        "--runtime-bootstrap", args.compiler.resolve(), "--link-object", metadata)
    run(args.dwarfdump, "--verify", program)
    cli_check(args.lldb, program)
    dap_check(args.adapter, program)


if __name__ == "__main__":
    main()
