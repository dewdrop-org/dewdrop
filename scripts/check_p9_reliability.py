"""Phase 9 reliability suite: DAP protocol faults, metadata/reader fuzzing, cap/cap+1 checks, and session leak tests."""

import argparse
import base64
import io
import json
import os
from pathlib import Path
import random
import resource
import struct
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from check_debug_probe import DapClient, TIMEOUT, expect, run
import debug_runtime_layout as rt_layout
from dew_debug_runtime import InspectionError, MAX_DEPTH, MAX_PAGE, MAX_READ, Runtime
from dew_debug_types import MAX_TYPES, MAX_TYPE_BYTES, decode_aggregate, encode_types, read_type_tables
from dwarf_elf import (
    DebugElf, DebugRecords, MAX_ELF_SECTIONS, MAX_LAYOUTS, MAX_METADATA_BYTES,
    SOURCE_MAGIC, materialize_dwarf, uleb,
)
from native_image import debug_image, decode_debug_sources, mapped_pe_identity, pe_columns
import wasm_debug

from debugger.evaluate import EvaluationError, Value, evaluate, parse
from debugger.inspection import Handles
from debugger.protocol import MAX_FIELDS, MAX_HEADER, MAX_PACKET, ProtocolError, Writer, read_message


def expect_raises(exc_type, fn, label):
    try:
        fn()
    except exc_type:
        return
    except Exception as other:
        raise AssertionError(f"{label}: expected {exc_type.__name__}, got {type(other).__name__}: {other}") from other
    raise AssertionError(f"{label}: expected {exc_type.__name__}, but succeeded")


class ChunkedStream:
    """Byte stream returning at most `step` bytes per readline/read call."""

    def __init__(self, data, step=1, *, forbid_read=False):
        self.buf = memoryview(data)
        self.pos = 0
        self.step = step
        self.forbid_read = forbid_read
        self.read_called = False

    def readline(self, limit):
        if self.pos >= len(self.buf):
            return b""
        end = min(len(self.buf), self.pos + limit)
        nl = bytes(self.buf[self.pos:end]).find(b"\n")
        if nl >= 0:
            end = self.pos + nl + 1
        out = bytes(self.buf[self.pos:end])
        self.pos = end
        return out

    def read(self, count):
        self.read_called = True
        if self.forbid_read:
            raise AssertionError(f"stream.read({count}) must not be called for oversized Content-Length")
        chunks = []
        remaining = count
        while remaining > 0 and self.pos < len(self.buf):
            take = min(remaining, self.step, len(self.buf) - self.pos)
            chunks.append(bytes(self.buf[self.pos:self.pos + take]))
            self.pos += take
            remaining -= take
        return b"".join(chunks)


def frame_raw(payload_bytes, extra_headers=""):
    return f"Content-Length: {len(payload_bytes)}\r\n{extra_headers}\r\n".encode("ascii") + payload_bytes


def frame_json(obj, extra_headers=""):
    return frame_raw(json.dumps(obj, separators=(",", ":")).encode("utf-8"), extra_headers=extra_headers)


def test_protocol_unit():
    # Partial byte-by-byte read & combined multi-message chunk (DAP-01)
    m1 = {"seq": 1, "type": "request", "command": "initialize", "arguments": {"adapterID": "dewdrop"}}
    m2 = {"seq": 2, "type": "request", "command": "threads"}
    combined = frame_json(m1) + frame_json(m2)
    stream = ChunkedStream(combined, step=1)
    expect(read_message(stream), m1)
    expect(read_message(stream), m2)
    expect(read_message(stream), None)

    # Cap and cap+1: MAX_PACKET (1 MiB) accepted, MAX_PACKET + 1 rejected BEFORE stream.read()
    prefix = b'{"seq":1,"type":"request","command":"evaluate","arguments":{"expression":"'
    suffix = b'"}}'
    pad_len = MAX_PACKET - len(prefix) - len(suffix)
    at_cap = frame_raw(prefix + (b"a" * pad_len) + suffix)
    msg = read_message(ChunkedStream(at_cap, step=4096))
    expect(len(msg["arguments"]["expression"]), pad_len)

    over_cap_hdr = f"Content-Length: {MAX_PACKET + 1}\r\n\r\n".encode("ascii")
    over_stream = ChunkedStream(over_cap_hdr, forbid_read=True)
    expect_raises(ProtocolError, lambda: read_message(over_stream), "Content-Length MAX_PACKET+1")
    expect(over_stream.read_called, False)

    # Oversized 10-digit Content-Length also rejected before read
    huge_stream = ChunkedStream(b"Content-Length: 9999999999\r\n\r\n", forbid_read=True)
    expect_raises(ProtocolError, lambda: read_message(huge_stream), "huge Content-Length")
    expect(huge_stream.read_called, False)

    # Zero / negative / malformed Content-Length
    for bad in (
        b"Content-Length: 0\r\n\r\n",
        b"Content-Length: -5\r\n\r\n",
        b"Content-Length: abc\r\n\r\n",
        b"Content-Type: application/json\r\n\r\n{}",
        b"Content-Length: 2\n\n{}",
        b"Content-Length: 2\r\nContent-Length: 2\r\n\r\n{}",
        b": value\r\nContent-Length: 2\r\n\r\n{}",
        b"X-Bad-\xff: 1\r\nContent-Length: 2\r\n\r\n{}",
        b"Content-Length: 10\r\n\r\n{",  # truncated body
        b"Content-Length: 5\r\n",       # truncated header
    ):
        expect_raises(ProtocolError, lambda data=bad: read_message(ChunkedStream(data)), f"bad framing {bad!r}")

    # Header cap and cap+1 (MAX_HEADER = 8192)
    base_hdr = b"Content-Length: 45\r\n\r\n"
    body45 = b'{"seq":1,"type":"request","command":"threads"}'
    assert len(body45) == 46
    base_hdr = b"Content-Length: 46\r\n\r\n"
    pad_hdr_name = b"X-Pad: "
    exact_fill = MAX_HEADER - len(base_hdr) - len(pad_hdr_name) - 2
    ok_hdr = pad_hdr_name + (b"x" * exact_fill) + b"\r\n" + base_hdr + body45
    expect(read_message(ChunkedStream(ok_hdr))["command"], "threads")
    over_hdr = pad_hdr_name + (b"x" * (exact_fill + 1)) + b"\r\n" + base_hdr + body45
    expect_raises(ProtocolError, lambda: read_message(ChunkedStream(over_hdr)), "MAX_HEADER+1")

    # Header fields cap and cap+1 (MAX_FIELDS = 32)
    extra_ok = "".join(f"X-F{i}: 1\r\n" for i in range(MAX_FIELDS - 1))
    expect(read_message(ChunkedStream(frame_json(m2, extra_headers=extra_ok)))["command"], "threads")
    extra_bad = "".join(f"X-F{i}: 1\r\n" for i in range(MAX_FIELDS))
    expect_raises(ProtocolError, lambda: read_message(ChunkedStream(frame_json(m2, extra_headers=extra_bad))), "MAX_FIELDS+1")

    # Malformed UTF-8, invalid JSON, deeply nested JSON, invalid request envelopes
    for payload in (
        b"\xff\xfe\xfd",
        b"{not json",
        b"[" * 4000 + b"]" * 4000,
        b"[]",
        json.dumps({"seq": 1, "type": "event", "command": "threads"}).encode(),
        json.dumps({"seq": 0, "type": "request", "command": "threads"}).encode(),
        json.dumps({"seq": True, "type": "request", "command": "threads"}).encode(),
        json.dumps({"seq": 1, "type": "request", "command": ""}).encode(),
        json.dumps({"seq": 1, "type": "request", "command": "a" * 129}).encode(),
        json.dumps({"seq": 1, "type": "request", "command": "threads", "arguments": []}).encode(),
    ):
        expect_raises(ProtocolError, lambda p=payload: read_message(ChunkedStream(frame_raw(p))), "bad payload")

    # Writer rejects response > MAX_PACKET
    sink = io.BytesIO()
    writer = Writer(sink)
    expect_raises(ProtocolError, lambda: writer.write({"type": "event", "event": "output", "body": {"output": "x" * MAX_PACKET}}),
                  "Writer MAX_PACKET+1")
    print("  [ok] DAP protocol unit tests and cap/cap+1 bounds")


def dap_send_expect_fail(client, command, **arguments):
    seq = client.send(command, **arguments)
    response = client.receive(lambda message: message.get("request_seq") == seq)
    if response.get("success", True):
        raise AssertionError(f"DAP {command!r} unexpectedly succeeded: {response}")
    if not response.get("message"):
        raise AssertionError(f"DAP {command!r} failed without a diagnostic message: {response}")
    return response["message"]


def build_p9_fixtures(compiler, bootstrap, work):
    src_dir = work / "src"
    src_dir.mkdir(parents=True, exist_ok=True)
    # 1. Fixture with checked array of 120 elements (for pagination + batch reads) and scalar locals
    arr_src = src_dir / "p9_probe.dew"
    arr_src.write_text(
        "fn helper(n: U32) -> U32 {\n"
        "    let doubled: U32 = n * 2u32\n"
        "    doubled + 1u32\n"
        "}\n"
        "\n"
        "pub fn main() -> U32 {\n"
        "    let items: Array<U32> = [7u32]\n"
        "    var i: U32 = 1u32\n"
        "    while i < 120u32 {\n"
        "        items.push(i * 3u32 + 7u32)\n"
        "        i = i + 1u32\n"
        "    }\n"
        "    let head: U32 = helper(items[10])\n"
        "    let tail: U32 = items[119]\n"
        "    head + tail\n"
        "}\n",
        encoding="utf-8",
    )
    arr_bin = work / "p9_probe"
    run(sys.executable, ROOT / "scripts/build_debug.py",
        "--compiler", compiler, "--platform", "linux-x86_64",
        "--source", arr_src, "--debug-runtime", "inspect",
        "--output", arr_bin)

    # 2. Raw binary stdout fixture (DAP-07)
    bin_src = ROOT / "fixtures/debug/native/output.dew"
    bin_prog = work / "p9_binary_stdout"
    run(sys.executable, ROOT / "scripts/build_debug.py",
        "--compiler", bootstrap, "--compiler-kind", "bootstrap", "--platform", "linux-x86_64",
        "--source", bin_src, "--debug-runtime", "inspect",
        "--output", bin_prog)
    return arr_src, arr_bin, bin_src, bin_prog


def test_protocol_live(dewbug_bin, arr_src, arr_bin, bin_prog):
    command = (str(dewbug_bin),)
    # Session A: state transitions, unsupported commands (DAP-10), stale/opaque handles (DAP-05/11),
    # pagination (DAP-06), repeated pause (DAP-12), 0-based coordinates (DAP-08)
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        client = DapClient(proc)
        try:
            # Request before initialize must fail cleanly
            dap_send_expect_fail(client, "threads")
            dap_send_expect_fail(client, "launch", program=str(arr_bin))
            # Unsupported pathFormat rejected
            dap_send_expect_fail(client, "initialize", adapterID="dewdrop", pathFormat="uri")

            # Valid initialize with 0-based lines & columns (DAP-08)
            caps = client.request("initialize", adapterID="dewdrop", linesStartAt1=False, columnsStartAt1=False)
            client.event("initialized")
            for forbidden in (
                "supportsSetVariable", "supportsSetExpression", "supportsWriteMemoryRequest",
                "supportsStepBack", "supportsGotoTargetsRequest", "supportsRestartFrame",
                "supportsDataBreakpoints",
            ):
                if caps.get(forbidden):
                    raise AssertionError(f"unsupported capability advertised true: {forbidden}")

            # Duplicate initialize rejected
            dap_send_expect_fail(client, "initialize", adapterID="dewdrop")

            # Unsupported mutation / reverse / goto / restartFrame / watchpoint / cancel requests rejected (DAP-10)
            for unsupported in (
                "setVariable", "setExpression", "writeMemory", "reverseContinue",
                "stepBack", "goto", "restartFrame", "setDataBreakpoints", "cancel",
            ):
                dap_send_expect_fail(client, unsupported)

            # Launch & duplicate launch rejected
            client.request("launch", program=str(arr_bin), stopOnEntry=False)
            dap_send_expect_fail(client, "launch", program=str(arr_bin))

            # Stack/variables before launch/stop rejected
            dap_send_expect_fail(client, "stackTrace", threadId=1)
            dap_send_expect_fail(client, "variables", variablesReference=1)

            # 0-based breakpoint on line 12 (0-based = 1-based line 13: `let head: U32 = helper(items[10])`)
            bps = client.request("setBreakpoints", source={"path": str(arr_src)}, breakpoints=[{"line": 12}])["breakpoints"]
            expect(len(bps), 1)
            expect((bps[0]["verified"], bps[0]["line"]), (True, 12))
            if bps[0]["column"] < 0:
                raise AssertionError(f"negative 0-based column: {bps[0]}")

            client.request("configurationDone")
            stopped = client.event("stopped")
            expect((stopped["reason"], stopped["allThreadsStopped"]), ("breakpoint", True))
            tid = stopped["threadId"]

            # Repeated pause while already stopped is a clean no-op (DAP-12)
            client.request("pause", threadId=tid)

            frames = client.request("stackTrace", threadId=tid, levels=4)["stackFrames"]
            expect(frames[0]["line"], 12)  # 0-based line 12 == 1-based line 13
            frame_id = frames[0]["id"]

            # Opaque handle & wrong-kind handle rejection (DAP-11)
            dap_send_expect_fail(client, "scopes", frameId=999999)
            dap_send_expect_fail(client, "scopes", frameId=-1)
            dap_send_expect_fail(client, "variables", variablesReference=frame_id)  # wrong kind
            dap_send_expect_fail(client, "variables", variablesReference=999999)
            dap_send_expect_fail(client, "source", sourceReference=999999)

            scopes = client.request("scopes", frameId=frame_id)["scopes"]
            locals_scope = next(s for s in scopes if s["name"] == "Locals")
            locals_ref = locals_scope["variablesReference"]
            dap_send_expect_fail(client, "scopes", frameId=locals_ref)  # wrong kind

            # Inspect checked array pagination & exact indexedVariables (DAP-06)
            local_vars = client.request("variables", variablesReference=locals_ref)["variables"]
            items_var = next(v for v in local_vars if v["name"] == "items")
            expect(items_var["indexedVariables"], 120)
            arr_ref = items_var["variablesReference"]
            assert arr_ref > 0

            # Page 1: first 100 elements (uses batched checked_page)
            page1 = client.request("variables", variablesReference=arr_ref, start=0, count=100)["variables"]
            expect(len(page1), 100)
            expect((page1[0]["name"], page1[0]["value"]), ("[0]", "7"))
            expect((page1[10]["name"], page1[10]["value"]), ("[10]", "37"))
            expect((page1[99]["name"], page1[99]["value"]), ("[99]", "304"))

            # Page 2: remaining 20 elements
            page2 = client.request("variables", variablesReference=arr_ref, start=100, count=100)["variables"]
            expect(len(page2), 20)
            expect((page2[0]["name"], page2[0]["value"]), ("[100]", "307"))
            expect((page2[19]["name"], page2[19]["value"]), ("[119]", "364"))

            # Out-of-range start returns empty slice; negative start/count rejected
            expect(client.request("variables", variablesReference=arr_ref, start=200, count=10)["variables"], [])
            dap_send_expect_fail(client, "variables", variablesReference=arr_ref, start=-1, count=5)
            dap_send_expect_fail(client, "variables", variablesReference=arr_ref, start=0, count=-1)

            # Unsupported mutations still rejected while stopped (DAP-10)
            dap_send_expect_fail(client, "setVariable", variablesReference=locals_ref, name="i", value="0")
            dap_send_expect_fail(client, "reverseContinue", threadId=tid)

            # Step over -> old frameId and variablesReference must become stale (DAP-05)
            client.request("next", threadId=tid)
            client.event("continued")
            stopped2 = client.event("stopped")
            expect(stopped2["reason"], "step")
            dap_send_expect_fail(client, "scopes", frameId=frame_id)
            dap_send_expect_fail(client, "variables", variablesReference=locals_ref)
            dap_send_expect_fail(client, "variables", variablesReference=arr_ref)

            # Continue to exit
            client.request("continue", threadId=tid)
            client.event("continued")
            exited = client.event("exited")
            # helper(items[10]=37)=75; items[119]=364; 75+364 = 439 -> 439 & 255 = 183
            expect(exited["exitCode"], (75 + 364) & 0xFF)
            client.event("terminated")
            client.request("disconnect")
        finally:
            proc.stdin.close()
            expect(proc.wait(timeout=TIMEOUT), 0)

    # Session B: Binary stdout isolation (DAP-07)
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        client = DapClient(proc)
        try:
            client.request("initialize", adapterID="dewdrop")
            client.event("initialized")
            client.request("launch", program=str(bin_prog), stopOnEntry=False)
            client.request("configurationDone")
            captured = bytearray()
            while True:
                msg = client.receive(lambda message: message.get("type") == "event")
                ev = msg.get("event")
                if ev == "output" and msg["body"].get("category") == "stdout":
                    data = msg["body"].get("data")
                    if data and data.get("encoding") == "base64":
                        captured.extend(base64.b64decode(data["bytes"]))
                elif ev == "exited":
                    expect(msg["body"]["exitCode"], 42)
                elif ev == "terminated":
                    break
            expect(bytes(captured), bytes([0, 255, 65]))
            client.request("disconnect")
        finally:
            proc.stdin.close()
            expect(proc.wait(timeout=TIMEOUT), 0)

    # Session C: Malformed framing sent directly to live adapter -> clean exit code 2, no leftover temp dirs
    before_temps = {p.name for p in Path(tempfile.gettempdir()).glob("dewdrop-debug-session-*")}
    proc = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    proc.stdin.write(f"Content-Length: {MAX_PACKET + 1}\r\n\r\n".encode("ascii"))
    proc.stdin.close()
    rc = proc.wait(timeout=TIMEOUT)
    stderr_text = proc.stderr.read().decode("utf-8", errors="replace")
    proc.stdout.close()
    proc.stderr.close()
    expect(rc, 2)
    after_temps = {p.name for p in Path(tempfile.gettempdir()).glob("dewdrop-debug-session-*")}
    expect(after_temps - before_temps, set())
    print("  [ok] Live DAP protocol fault suite (T55-T61, DAP-01..DAP-12)")


def mutate_bytes(rng, seed_bytes):
    buf = bytearray(seed_bytes)
    if not buf:
        return bytes(rng.getrandbits(8) for _ in range(rng.randint(1, 32)))
    mode = rng.randint(0, 5)
    if mode == 0:  # truncate
        return bytes(buf[:rng.randint(0, max(0, len(buf) - 1))])
    if mode == 1:  # flip 1-8 random bytes
        for _ in range(rng.randint(1, 8)):
            buf[rng.randrange(len(buf))] ^= rng.randint(1, 255)
    elif mode == 2:  # splice extreme integer values (0, 0xFF, 0x7FFFFFFF)
        pos = rng.randrange(max(1, len(buf) - 4))
        val = rng.choice((0, 0xFFFFFFFF, 0x7FFFFFFF, 0x80000000, 0x00010000))
        if pos + 4 <= len(buf):
            struct.pack_into("<I", buf, pos, val)
    elif mode == 3:  # delete slice
        a = rng.randrange(len(buf))
        b = min(len(buf), a + rng.randint(1, max(1, len(buf) // 4)))
        del buf[a:b]
    elif mode == 4:  # append garbage
        buf.extend(rng.randbytes(rng.randint(1, 64)))
    else:  # completely random small payload
        return rng.randbytes(rng.randint(0, 128))
    return bytes(buf)


def test_metadata_and_reader_fuzzing(compiler, work):
    rng = random.Random(20261201)

    # Compile a real native .o and real Wasm debug module as fuzz seeds
    seed_src = ROOT / "fixtures/debug/native/optimized.dew"
    obj_path = work / "fuzz_seed.o"
    with obj_path.open("wb") as out:
        result = subprocess.run(
            (str(compiler), "-Dtarget=x86_64", "--opt=release", "--debug-info=full", str(seed_src)),
            cwd=ROOT, stdout=out, stderr=subprocess.PIPE, timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(f"failed to build fuzz seed .o: {result.stderr.decode(errors='replace')}")
    obj_bytes = obj_path.read_bytes()
    elf = DebugElf(obj_bytes)
    dew_debug_bytes = bytes(elf.contents(elf.by_name[".dew.debug"]))
    dwarf_obj_bytes = materialize_dwarf(obj_bytes)

    # 1. dwarf_elf.py cap/cap+1 + 400 fuzz mutations
    expect_raises(ValueError, lambda: DebugRecords(b"DEWDBG02\x02" + b"\x00" * MAX_METADATA_BYTES),
                  "DebugRecords MAX_METADATA_BYTES+1")
    # MAX_LAYOUTS cap and cap+1
    def build_layout_stream(n):
        out = bytearray(b"DEWDBG02\x02")
        # 1 source
        out.append(1)
        out.extend(struct.pack("<I", 5) + b"a.dew" + struct.pack("<Q", 1))
        # 1 function record with n layout records (tag 8)
        out.append(2)
        out.extend(struct.pack("<IIII", 0, 1, 0, 1))
        out.extend(struct.pack("<I", 4) + b"main")
        for key in range(1, n + 1):
            out.append(8)
            out.extend(struct.pack("<III", key, 1, 4))  # struct, size 4
            out.extend(struct.pack("<I", 1) + b"S")
            out.extend(struct.pack("<I", 1))            # 1 form
            out.extend(struct.pack("<I", 0))            # empty form name
            out.extend(struct.pack("<I", 1))            # 1 field
            out.extend(struct.pack("<I", 1) + b"x")
            out.extend(struct.pack("<IIIII", 0, 7, 4, 0, 0))
        return bytes(out)

    rec_ok = DebugRecords(build_layout_stream(MAX_LAYOUTS))
    rec_ok.sources()
    rec_ok.function({0: "dw_main"})
    expect(len(rec_ok.layouts), MAX_LAYOUTS)

    rec_over = DebugRecords(build_layout_stream(MAX_LAYOUTS + 1))
    rec_over.sources()
    expect_raises(ValueError, lambda: rec_over.function({0: "dw_main"}), "DebugRecords MAX_LAYOUTS+1")

    for i in range(200):
        mutated_obj = mutate_bytes(rng, obj_bytes)
        try:
            materialize_dwarf(mutated_obj)
        except ValueError:
            pass
    for i in range(200):
        mutated_dbg = mutate_bytes(rng, dew_debug_bytes)
        try:
            rec = DebugRecords(mutated_dbg)
            rec.sources()
            while rec.offset < len(rec.data):
                rec.function({0: "dw_main"})
        except ValueError:
            pass

    # 2. dew_debug_types.py cap/cap+1 + 300 fuzz mutations
    expect_raises(ValueError, lambda: read_type_tables(b"DEWTYP01" + b"\x00" * MAX_TYPE_BYTES), "MAX_TYPE_BYTES+1")
    ok_types = {str(i): {"name": f"T{i}", "kind": 1, "size": 4,
                         "forms": [{"name": "", "fields": [{"name": "a", "offset": 0, "encoding": 7, "size": 4, "type": 0, "indirect": False}]}]}
                for i in range(1, MAX_TYPES + 1)}
    encoded_ok = encode_types("0123456789abcdef", ok_types)
    decoded_ok = read_type_tables(encoded_ok)
    expect(len(decoded_ok["0123456789abcdef"]), MAX_TYPES)
    over_types = dict(ok_types)
    over_types[str(MAX_TYPES + 1)] = ok_types["1"]
    over_raw = encode_types("0123456789abcdef", over_types)
    expect_raises(ValueError, lambda: read_type_tables(over_raw), "MAX_TYPES+1")

    # Nesting depth > 128 rejected
    cyclic = {"1": {"name": "Cycle", "kind": 1, "size": 4,
                    "forms": [{"name": "", "fields": [{"name": "next", "offset": 0, "encoding": 0, "size": 4, "type": 1, "indirect": True}]}]}}
    expect_raises(ValueError, lambda: decode_aggregate(cyclic, 1, b"\x01\x00\x00\x00", indirect=lambda k, h: b"\x01\x00\x00\x00"),
                  "decode_aggregate cycle > 128")
    for _ in range(300):
        mutated = mutate_bytes(rng, encoded_ok[:512])
        try:
            read_type_tables(mutated)
        except ValueError:
            pass

    # 3. native_image.py cap/cap+1 + 300 fuzz mutations
    expect_raises(ValueError, lambda: decode_debug_sources(SOURCE_MAGIC + b"\x00" * (16 * 1024 * 1024)), "DEWSRC01 > 16 MiB")
    expect_raises(ValueError, lambda: decode_debug_sources(SOURCE_MAGIC + struct.pack("<I", 65537)), "DEWSRC01 count > 65536")
    valid_src_tbl = SOURCE_MAGIC + struct.pack("<I", 1) + struct.pack("<QI", 12345, 5) + b"a.dew"
    expect(decode_debug_sources(valid_src_tbl), {"a.dew": 12345})
    for _ in range(150):
        try:
            decode_debug_sources(mutate_bytes(rng, valid_src_tbl))
        except ValueError:
            pass
    for _ in range(150):
        mutated = mutate_bytes(rng, dwarf_obj_bytes[:1024])
        try:
            debug_image(mutated)
        except ValueError:
            pass
        try:
            pe_columns(mutated)
        except (ValueError, struct.error):
            pass

    # 4. dew_debug_runtime.py synthetic memory fuzzing + depth cap + corruption checks
    base = 0x100000
    owner_addr = base + 0x1000
    state_addr = base + 0x4000
    fault_addr = base + 0x20000
    storage_addr = base + 0x21000
    mem = bytearray(0x30000)

    def write_u32(addr, val):
        struct.pack_into("<I", mem, addr - base, val)

    def write_u64(addr, val):
        struct.pack_into("<Q", mem, addr - base, val)

    header = rt_layout.HEADER.pack(
        rt_layout.MAGIC, rt_layout.DESCRIPTOR_BYTES, rt_layout.VERSION, rt_layout.ABI,
        8, 1, rt_layout.FEATURE_OWNER | rt_layout.FEATURE_TASKS, owner_addr, state_addr, fault_addr,
    )
    table = rt_layout.TABLE.pack(*rt_layout.LAYOUT.values())
    mem[0:len(header)] = header
    mem[len(header):len(header) + len(table)] = table
    # Set up owner tid=7, boundary=0x7fff0000, scratch top=1 with valid growable array of 4 U32s
    write_u64(state_addr + rt_layout.LAYOUT["state_owner_tid"], 7)
    write_u64(state_addr + rt_layout.LAYOUT["state_owner_boundary"], 0x7fff0000)
    write_u32(owner_addr + rt_layout.LAYOUT["context_scratch_top"], 1)
    slot0 = owner_addr + rt_layout.LAYOUT["scratch_slots"]
    write_u32(slot0 + rt_layout.LAYOUT["slot_length"], 4)
    write_u32(slot0 + rt_layout.LAYOUT["slot_capacity"], 4)
    write_u64(slot0 + rt_layout.LAYOUT["slot_address"], storage_addr)
    write_u64(slot0 + rt_layout.LAYOUT["slot_extent"], 16)
    write_u32(slot0 + rt_layout.LAYOUT["slot_generation"], (1 << 31) | 1)  # growable, serial 1
    write_u32(slot0 + rt_layout.LAYOUT["slot_identity"], ((1 << 8) | 0) ^ 0xFFFFFFFF)
    for i in range(4):
        write_u32(storage_addr + i * 4, 10 + i)

    def reader(addr, count):
        off = addr - base
        if off < 0 or off + count > len(mem):
            raise OSError("unmapped")
        return bytes(mem[off:off + count])

    rt = Runtime(reader, base)
    expect(rt.context(7, 0x7ffe0000), owner_addr)
    expect_raises(InspectionError, lambda: rt.context(8, 0x7ffe0000), "wrong thread context")
    expect_raises(InspectionError, lambda: rt.bytes(base, MAX_READ + 1), "Runtime MAX_READ+1")
    arr_layouts = {"1": {"name": "", "kind": 4, "size": 4,
                         "forms": [{"name": "", "fields": [{"name": "0", "offset": 0, "encoding": 7, "size": 4, "type": 0, "indirect": False}]}]}}
    length, vals = rt.checked_page(owner_addr, arr_layouts, 1, 0, 0, 4)
    expect((length, vals), (4, [10, 11, 12, 13]))
    expect_raises(InspectionError, lambda: rt.checked_page(owner_addr, arr_layouts, 1, 0, 0, MAX_PAGE + 1), "Runtime MAX_PAGE+1")

    # Cyclic checked struct depth > MAX_DEPTH cleanly raises InspectionError (no RecursionError)
    write_u32(owner_addr + rt_layout.LAYOUT["context_scratch_top"], 2)
    slot1 = owner_addr + rt_layout.LAYOUT["scratch_slots"] + rt_layout.LAYOUT["slot_size"]
    struct_storage = storage_addr + 0x100
    write_u32(slot1 + rt_layout.LAYOUT["slot_length"], 1)
    write_u32(slot1 + rt_layout.LAYOUT["slot_capacity"], 1)
    write_u64(slot1 + rt_layout.LAYOUT["slot_address"], struct_storage)
    write_u64(slot1 + rt_layout.LAYOUT["slot_extent"], 4)
    write_u32(slot1 + rt_layout.LAYOUT["slot_generation"], 1)  # non-growable, serial 1
    write_u32(slot1 + rt_layout.LAYOUT["slot_identity"], ((1 << 8) | 1) ^ 0xFFFFFFFF)
    write_u32(struct_storage, 1)  # points back to handle 1
    cyclic_struct = {"2": {"name": "Cycle", "kind": 1, "size": 4,
                           "forms": [{"name": "", "fields": [{"name": "self", "offset": 0, "encoding": 258, "size": 4, "type": 2, "indirect": False}]}]}}
    expect_raises(InspectionError, lambda: rt.value(owner_addr, cyclic_struct, 2, 1), "Runtime MAX_DEPTH+1 cycle")
    write_u32(owner_addr + rt_layout.LAYOUT["context_scratch_top"], 1)

    # Fuzz 300 corrupted runtime snapshots
    clean_mem = bytes(mem)
    for _ in range(300):
        fuzzed = bytearray(clean_mem)
        # Corrupt descriptor, state, or slot region
        region = rng.choice((0, state_addr - base, owner_addr - base))
        for _ in range(rng.randint(1, 12)):
            pos = region + rng.randrange(0, 256)
            if pos < len(fuzzed):
                fuzzed[pos] ^= rng.randint(1, 255)

        def fuzzed_reader(addr, count, data=fuzzed):
            off = addr - base
            if off < 0 or off + count > len(data):
                raise OSError("unmapped")
            return bytes(data[off:off + count])

        try:
            frt = Runtime(fuzzed_reader, base)
            frt.tasks()
            ctx = frt.context(7, 0x7ffe0000)
            frt.checked_page(ctx, arr_layouts, 1, 0, 0, 4)
        except InspectionError:
            pass

    # 5. wasm_debug.py cap/cap+1 + 300 fuzz mutations
    wasm_path = work / "fuzz_seed.wasm"
    with wasm_path.open("wb") as out:
        res = subprocess.run(
            (str(compiler), "-Dtarget=wasm32-wasi", "--opt=debug", "--debug-info=full",
             str(ROOT / "fixtures/debug/p0/scalar.dew")),
            cwd=ROOT, stdout=out, stderr=subprocess.PIPE, timeout=60,
        )
        if res.returncode != 0:
            raise RuntimeError(f"failed to build Wasm fuzz seed: {res.stderr.decode(errors='replace')}")
    wasm_bytes = wasm_path.read_bytes()
    expect(wasm_debug.source_model(wasm_bytes) is not None, True)

    # Huge ULEB count in dew.debug.sources fails in O(1) without hanging
    bad_wasm_payload = uleb(1) + uleb(0xFFFFFFFF)
    bad_wasm = wasm_debug.HEADER + wasm_debug.custom_section(wasm_debug.SOURCE_SECTION, bad_wasm_payload)
    t0 = time.monotonic()
    expect_raises(ValueError, lambda: wasm_debug.source_model(bad_wasm), "Wasm huge source_count")
    assert time.monotonic() - t0 < 0.2, "huge Wasm count was not rejected in O(1)"

    # Deeply nested JSON in dew.debug.image rejected cleanly
    deep_json = b"[" * 4000 + b"]" * 4000
    bad_img = wasm_debug.HEADER + wasm_debug.custom_section(wasm_debug.IMAGE_SECTION, deep_json)
    expect_raises(ValueError, lambda: wasm_debug.image_model(bad_img), "Wasm deep image JSON")
    over_img = wasm_debug.HEADER + wasm_debug.custom_section(wasm_debug.IMAGE_SECTION, b" " * (1024 * 1024 + 1))
    expect_raises(ValueError, lambda: wasm_debug.image_model(over_img), "Wasm image > 1 MiB")

    for _ in range(300):
        mutated = mutate_bytes(rng, wasm_bytes)
        for fn in (wasm_debug.source_model, wasm_debug.image_model, wasm_debug.code_bodies):
            try:
                fn(mutated)
            except ValueError:
                pass

    # 6. debugger/evaluate.py cap/cap+1 + 300 fuzzed expressions
    expect(parse(" " * 4095 + "1")[0], "literal")
    expect_raises(EvaluationError, lambda: parse(" " * 4096 + "1"), "evaluate length > 4096")
    # Token limit: 256 tokens ok (`1+1+...`), 257 rejected
    expect_raises(EvaluationError, lambda: parse("+".join(["1"] * 129)), "evaluate > 256 tokens")
    # Nesting limit: 32 parens ok, 33 rejected
    expect(evaluate("(" * 32 + "1" + ")" * 32, lambda _: Value("U32", 0)).data, 1)
    expect_raises(EvaluationError, lambda: parse("(" * 33 + "1" + ")" * 33), "evaluate nesting > 32")
    # Target calls forbidden
    expect_raises(EvaluationError, lambda: evaluate("helper(1)", lambda _: Value("U32", 0)), "target call rejected")
    # Division by zero / signed overflow / negative exponent / type mismatch
    env = {"x": Value("I32", -(1 << 31)), "y": Value("I32", -1), "z": Value("U32", 0)}
    expect(evaluate("x % y", lambda k: env[k]).data, 0)
    for expr in ("z / 0u32", "x / y", "2i32 ** -1i32", "x + z", "1 < 2 < 3", "1 == true"):
        expect_raises(EvaluationError, lambda e=expr: evaluate(e, lambda k: env[k]), f"eval error {expr}")
    alphabet = ["x", "y", "z", "0", "1", "2u32", "+", "-", "*", "/", "%", "**", "<<", ">>",
                "==", "!=", "<", "&&", "||", "!", "(", ")", ".", "[", "]", "true", "false", "u64(", "foo("]
    for _ in range(300):
        expr = " ".join(rng.choice(alphabet) for _ in range(rng.randint(1, 20)))
        try:
            evaluate(expr, lambda k: env.get(k, Value("U32", 5)))
        except EvaluationError:
            pass

    # 7. Handles cap & cap+1 (8192 accepted, 8193 rejected)
    handles = Handles()
    for i in range(8192):
        handles.put("frame", i)
    expect_raises(InspectionError, lambda: handles.put("frame", 8192), "Handles 8193")
    handles.clear()
    expect(handles.put("frame", 0), 8193)
    print("  [ok] Metadata/reader/evaluator fuzzing and cap/cap+1 bounds (T94-T95)")


def test_repeated_sessions_leaks(dewbug_bin, arr_src, arr_bin, sessions=10):
    command = (str(dewbug_bin),)
    tmp_root = Path(tempfile.gettempdir())
    before_temps = {p.name for p in tmp_root.glob("dewdrop-debug-session-*")}
    before_fds = len(os.listdir("/proc/self/fd"))
    pid_list = []

    for iteration in range(sessions):
        with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            client = DapClient(proc)
            try:
                client.request("initialize", adapterID="dewdrop")
                client.event("initialized")
                client.request("launch", program=str(arr_bin), stopOnEntry=False)
                proc_ev = client.event("process")
                pid_list.append(proc_ev["systemProcessId"])
                bps = client.request("setBreakpoints", source={"path": str(arr_src)}, breakpoints=[{"line": 13}])["breakpoints"]
                expect(bps[0]["verified"], True)
                client.request("configurationDone")
                stopped = client.event("stopped")
                expect(stopped["reason"], "breakpoint")
                tid = stopped["threadId"]
                frame = client.request("stackTrace", threadId=tid, levels=2)["stackFrames"][0]
                val = client.request("evaluate", expression="i", context="watch", frameId=frame["id"])
                expect(val["result"], "120")
                scopes = client.request("scopes", frameId=frame["id"])["scopes"]
                locals_ref = next(s for s in scopes if s["name"] == "Locals")["variablesReference"]
                items_var = next(v for v in client.request("variables", variablesReference=locals_ref)["variables"] if v["name"] == "items")
                elem10 = client.request("variables", variablesReference=items_var["variablesReference"], start=10, count=1)["variables"][0]
                expect((elem10["name"], elem10["value"]), ("[10]", "37"))
                client.request("continue", threadId=tid)
                client.event("continued")
                expect(client.event("exited")["exitCode"], (75 + 364) & 0xFF)
                client.event("terminated")
                client.request("disconnect")
            finally:
                proc.stdin.close()
                expect(proc.wait(timeout=TIMEOUT), 0)

    # Give the kernel a brief moment to reap any zombie child entries
    time.sleep(0.05)
    after_temps = {p.name for p in tmp_root.glob("dewdrop-debug-session-*")}
    leaked_temps = after_temps - before_temps
    if leaked_temps:
        raise AssertionError(f"leaked session temp directories: {sorted(leaked_temps)}")
    after_fds = len(os.listdir("/proc/self/fd"))
    if after_fds > before_fds + 2:
        raise AssertionError(f"leaked file descriptors in harness: before={before_fds}, after={after_fds}")
    for pid in pid_list:
        if Path(f"/proc/{pid}").exists():
            # Ensure PID was not left alive as a child of ours
            try:
                cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
            except OSError:
                continue
            if b"p9_probe" in cmdline:
                raise AssertionError(f"orphan debuggee process still alive: pid={pid}")
    rss_kib = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    print(f"  [ok] Repeated-session leak check ({sessions} sessions, 0 leaked temps/PIDs/FDs, peak child RSS={rss_kib / 1024:.1f} MiB)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--bootstrap", type=Path, default=ROOT / "build/dewdrop")
    parser.add_argument("--dewbug", type=Path, default=ROOT / "build/dewbug")
    parser.add_argument("--sessions", type=int, default=10)
    args = parser.parse_args()
    dewbug_bin = args.dewbug.resolve()
    if not dewbug_bin.is_file():
        run(sys.executable, ROOT / "scripts/build_dewbug.py", "--compiler", args.compiler, "--output", dewbug_bin)

    print(f"Running Phase 9 reliability, fuzzing, and leak suite (adapter={dewbug_bin.name})...")
    test_protocol_unit()
    with tempfile.TemporaryDirectory(prefix="dew-p9-reliability-") as directory:
        work = Path(directory)
        arr_src, arr_bin, _, bin_prog = build_p9_fixtures(args.compiler, args.bootstrap, work)
        test_protocol_live(dewbug_bin, arr_src, arr_bin, bin_prog)
        test_metadata_and_reader_fuzzing(args.compiler, work)
        test_repeated_sessions_leaks(dewbug_bin, arr_src, arr_bin, sessions=args.sessions)
    print("Phase 9 reliability, fuzzing, and leak suite PASSED.")


if __name__ == "__main__":
    main()
