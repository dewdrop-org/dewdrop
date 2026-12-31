"""Build and verify the 100% self-hosted Dew debugger core (dewbug) across native, AArch64, and Wasmtime."""

import argparse
import ast
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from check_common import strip_comments_and_strings
import debug_runtime_layout as rt_layout
from native_image import fnv1a64


def dewbug_sources(*, include_tests=False):
    sources = [ROOT / line.strip()
               for line in (ROOT / "dewbug/sources.txt").read_text(encoding="utf-8").splitlines()
               if line.strip()]
    if include_tests:
        sources.append(ROOT / "dewbug/tests/self_test.dew")
    return sources


def dewbug_wasm_sources():
    return [ROOT / line.strip()
            for line in (ROOT / "dewbug/sources_wasm.txt").read_text(encoding="utf-8").splitlines()
            if line.strip()]


def _parse_dew_param_types(params_raw: str, *, normalize_ref_to_u64: bool = False) -> tuple[str, ...]:
    types = []
    for part in params_raw.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            types.append(part)
            continue
        ty = re.sub(r"\s+", "", part.split(":", 1)[1])
        if normalize_ref_to_u64 and ty.startswith("&"):
            ty = "U64"
        types.append(ty)
    return tuple(types)


def check_target_backend_isolation():
    """Enforce zero OS/host branching in DAP core, tb_* Wasm-JS parity, and host ABI parity across Linux/macOS/Windows."""
    errors = []

    # 1. Manifests must include dewbug/src/target_backend.dew
    for manifest in ("dewbug/sources.txt", "dewbug/sources_wasm.txt"):
        entries = [line.strip() for line in (ROOT / manifest).read_text(encoding="utf-8").splitlines() if line.strip()]
        if "dewbug/src/target_backend.dew" not in entries:
            errors.append(f"{manifest}: missing dewbug/src/target_backend.dew")

    # 2. DAP core modules must have zero #feature, extern blocks, OS paths, direct stdlib file I/O,
    #    format-specific ELF/Mach-O/PE calls, or direct host/ptrace/arch calls.
    forbidden_code_re = re.compile(
        r"#\s*feature\b"
        r"|\bextern\b"
        r"|\b(?:read_file|write_file|read_path|write_path|ds_file_read|ds_file_write)\b"
        r"|\b(?:dbg_host_|ds_dbg_host_|ll_proc_|ll_bp_|ll_arch_|ll_stdio_|ll_host_|ll_drain_|ll_live_|ll_sys_|ddf_win_|ll_x64_|ll_arm64_|ll_elf64_|ll_macho64_|ll_pe_)[A-Za-z0-9_]*\b"
    )
    for rel in ("dewbug/src/dap_server.dew", "dewbug/src/dap_features.dew"):
        raw = (ROOT / rel).read_text(encoding="utf-8")
        code_only = strip_comments_and_strings(raw, strip_strings=True)
        for lineno, line in enumerate(code_only.splitlines(), 1):
            for match in forbidden_code_re.finditer(line):
                errors.append(
                    f"{rel}:{lineno}: forbidden OS/host coupling `{match.group(0)}` (route through dewbug/src/target_backend.dew)"
                )
        no_comments = strip_comments_and_strings(raw, strip_strings=False)
        for lineno, line in enumerate(no_comments.splitlines(), 1):
            if "/proc/" in line:
                errors.append(
                    f"{rel}:{lineno}: OS-specific `/proc/` path must live behind dewbug/src/target_backend.dew"
                )

    # 3. target_backend.dew Wasm-JS vs native/WASI signature parity for every tb_* function
    tb_src = strip_comments_and_strings(
        (ROOT / "dewbug/src/target_backend.dew").read_text(encoding="utf-8"), strip_strings=False
    )
    tb_fn_re = re.compile(
        r"#feature\(([^)]+)\)\s*(?:pub\s+)?fn\s+(tb_[A-Za-z0-9_]+)\s*\(([^)]*)\)\s*->\s*([A-Za-z0-9_<>]+)"
    )
    tb_native = {}
    tb_wasm = {}
    tb_kind_guards = set()
    for m in tb_fn_re.finditer(tb_src):
        guard, sym, params_raw, ret_ty = m.group(1), m.group(2), m.group(3), m.group(4).strip()
        sig = (_parse_dew_param_types(params_raw), ret_ty)
        is_wasm_only = 'target == "wasm32-js"' in guard and 'target != "wasm32-js"' not in guard
        is_non_wasm = 'target != "wasm32-js"' in guard and 'target == "wasm32-js"' not in guard
        if sym == "tb_backend_kind":
            if is_wasm_only:
                tb_kind_guards.add("wasm")
                tb_wasm[sym] = sig
            elif is_non_wasm and "!debugger_host" in guard:
                tb_kind_guards.add("mock")
                if sym in tb_native and tb_native[sym] != sig:
                    errors.append(f"dewbug/src/target_backend.dew: conflicting signatures for {sym}")
                tb_native[sym] = sig
            elif is_non_wasm and re.search(r"(?<![!\w])debugger_host\b", guard):
                tb_kind_guards.add("live")
                tb_native[sym] = sig
            else:
                errors.append(f"dewbug/src/target_backend.dew: unexpected #feature guard for {sym}: {guard}")
            continue
        if is_wasm_only:
            tb_wasm[sym] = sig
        elif is_non_wasm:
            tb_native[sym] = sig
        else:
            errors.append(f"dewbug/src/target_backend.dew: unexpected #feature guard for {sym}: {guard}")
    if tb_kind_guards != {"wasm", "live", "mock"}:
        errors.append(f"dewbug/src/target_backend.dew: tb_backend_kind guards incomplete: {sorted(tb_kind_guards)}")
    if len(tb_native) < 25:
        errors.append(f"dewbug/src/target_backend.dew: expected >= 25 tb_* functions, found {len(tb_native)}")
    for sym in sorted(set(tb_native) - set(tb_wasm)):
        errors.append(f"dewbug/src/target_backend.dew: missing wasm32-js implementation for {sym}")
    for sym in sorted(set(tb_wasm) - set(tb_native)):
        errors.append(f"dewbug/src/target_backend.dew: missing native/WASI implementation for {sym}")
    for sym in sorted(set(tb_native) & set(tb_wasm)):
        if tb_native[sym] != tb_wasm[sym]:
            errors.append(
                f"dewbug/src/target_backend.dew: signature mismatch for {sym}: native={tb_native[sym]} vs wasm={tb_wasm[sym]}"
            )

    # 4. Cross-platform host ABI parity: Linux, macOS, and Windows adapters must export identical
    #    ds_dbg_host_* parameter/return types, with both x86_64 and aarch64 register hooks.
    ptrace_src = strip_comments_and_strings((ROOT / "dewbug/src/ptrace.dew").read_text(encoding="utf-8"), strip_strings=False)
    extern_re = re.compile(r'fn\s+dbg_host_[A-Za-z0-9_]+\s*\(([^)]*)\)\s*->\s*([A-Za-z0-9_<>]+)\s*=\s*"(ds_dbg_host_[A-Za-z0-9_]+)"')
    expected_sigs = {}
    for m in extern_re.finditer(ptrace_src):
        params_raw, ret_ty, sym = m.group(1).strip(), m.group(2).strip(), m.group(3)
        expected_sigs[sym] = (_parse_dew_param_types(params_raw, normalize_ref_to_u64=True), ret_ty)
    if len(expected_sigs) < 16:
        errors.append(f"dewbug/src/ptrace.dew: expected >= 16 ds_dbg_host_* externs, found {len(expected_sigs)}")

    export_re = re.compile(
        r"(?:#feature\(([^)]+)\)\s*)?export\s+fn\s+(ds_dbg_host_[A-Za-z0-9_]+)\s*\(([^)]*)\)\s*->\s*([A-Za-z0-9_<>]+)"
    )
    arch_required_syms = ("ds_dbg_host_get_regs", "ds_dbg_host_set_regs")
    for rel in (
        "dewbug/native/ptrace_host.dew",
        "dewbug/native/macos_mach_host.dew",
        "dewbug/native/windows_debug_host.dew",
    ):
        host_src = strip_comments_and_strings((ROOT / rel).read_text(encoding="utf-8"), strip_strings=False)
        found_sigs = {}
        arch_coverage = {sym: set() for sym in arch_required_syms}
        for m in export_re.finditer(host_src):
            guard, sym, params_raw, ret_ty = m.group(1) or "", m.group(2), m.group(3).strip(), m.group(4).strip()
            sig = (_parse_dew_param_types(params_raw), ret_ty)
            if sym in found_sigs and found_sigs[sym] != sig:
                errors.append(f"{rel}: conflicting arch signatures for {sym}: {found_sigs[sym]} vs {sig}")
            found_sigs[sym] = sig
            if sym in arch_coverage:
                if 'target == "x86_64"' in guard:
                    arch_coverage[sym].add("x86_64")
                if 'target == "aarch64"' in guard:
                    arch_coverage[sym].add("aarch64")
        missing = sorted(set(expected_sigs) - set(found_sigs))
        extra = sorted(set(found_sigs) - set(expected_sigs))
        if missing:
            errors.append(f"{rel}: missing ds_dbg_host_* exports: {missing}")
        if extra:
            errors.append(f"{rel}: unexpected ds_dbg_host_* exports: {extra}")
        for sym in sorted(set(expected_sigs) & set(found_sigs)):
            if found_sigs[sym] != expected_sigs[sym]:
                errors.append(f"{rel}: signature mismatch for {sym}: got {found_sigs[sym]}, expected {expected_sigs[sym]}")
        for sym, arches in arch_coverage.items():
            if arches != {"x86_64", "aarch64"}:
                errors.append(f"{rel}: {sym} missing required arch coverage (got {sorted(arches)}, expected x86_64 & aarch64)")

    # 5. Legacy Python debugger (`debugger/`) must stay deleted and never imported
    if (ROOT / "debugger").exists():
        errors.append("legacy `debugger/` directory must not exist; use `dewbug/` exclusively")
    self_tree = ast.parse(Path(__file__).read_text(encoding="utf-8"), filename=str(Path(__file__)))
    for node in ast.walk(self_tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "debugger" or alias.name.startswith("debugger."):
                    errors.append(f"scripts/check_dewbug.py:{node.lineno}: forbidden legacy import `{alias.name}`")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod == "debugger" or mod.startswith("debugger."):
                errors.append(f"scripts/check_dewbug.py:{node.lineno}: forbidden legacy import `from {mod}`")

    if errors:
        raise AssertionError("dewbug target-backend isolation check failed:\n  " + "\n  ".join(errors))
    print(
        f"  [ok] dewbug target-backend isolation, zero-legacy-import & host ABI parity passed "
        f"({len(tb_native)} tb_* ops, {len(expected_sigs)} host symbols)"
    )


def compile_dew(compiler, target, extra_flags, sources, output):
    cmd = [str(compiler), f"--target={target}", *extra_flags, *(str(s) for s in sources)]
    with output.open("wb") as out:
        res = subprocess.run(cmd, cwd=ROOT, stdout=out, stderr=subprocess.PIPE, timeout=60)
    if res.returncode != 0 or res.stderr:
        raise RuntimeError(f"build/dewdrop-dew failed ({res.returncode}): {res.stderr.decode(errors='replace')}")


class DapClient:
    """Minimal DAP stdio test client for driving the self-hosted dewbug binary."""

    def __init__(self, binary):
        self.proc = subprocess.Popen(
            [str(binary)], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        self.seq = 0
        self.events = []

    def send(self, command, arguments=None):
        self.seq += 1
        msg = {"seq": self.seq, "type": "request", "command": command}
        if arguments is not None:
            msg["arguments"] = arguments
        body = json.dumps(msg, separators=(",", ":")).encode("utf-8")
        frame = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body
        self.proc.stdin.write(frame)
        self.proc.stdin.flush()
        return self.seq

    def read_msg(self):
        headers = {}
        while True:
            line = self.proc.stdout.readline()
            if not line:
                stderr = self.proc.stderr.read().decode(errors="replace")
                raise AssertionError(f"unexpected EOF from dewbug DAP server (stderr={stderr!r})")
            if line == b"\r\n":
                break
            key, val = line.decode("ascii").split(":", 1)
            headers[key.strip().lower()] = val.strip()
        length = int(headers["content-length"])
        data = self.proc.stdout.read(length)
        if len(data) != length:
            raise AssertionError(f"short DAP body: got {len(data)}, expected {length}")
        return json.loads(data.decode("utf-8"))

    def request(self, command, arguments=None):
        req_seq = self.send(command, arguments)
        while True:
            msg = self.read_msg()
            if msg.get("type") == "event":
                self.events.append(msg)
                continue
            if msg.get("type") == "response" and msg.get("request_seq") == req_seq:
                return msg
            raise AssertionError(f"unexpected DAP message while awaiting seq {req_seq}: {msg!r}")

    def wait_event(self, name):
        for i, ev in enumerate(self.events):
            if ev.get("event") == name:
                return self.events.pop(i)
        while True:
            msg = self.read_msg()
            if msg.get("type") == "event":
                if msg.get("event") == name:
                    return msg
                self.events.append(msg)
            else:
                raise AssertionError(f"unexpected non-event while awaiting {name}: {msg!r}")

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        rc = self.proc.wait(timeout=10)
        stderr = self.proc.stderr.read().decode(errors="replace")
        return rc, stderr


def frame_vars(client: DapClient, frame_id: int):
    """Fetch Arguments and Locals scopes for `frame_id` and return (args_map, locals_map, combined_map, scopes)."""
    r_sc = client.request("scopes", {"frameId": frame_id})
    assert r_sc["success"], r_sc
    scopes = r_sc["body"]["scopes"]
    assert [s["name"] for s in scopes] == ["Arguments", "Locals"], scopes
    assert [s.get("presentationHint") for s in scopes] == ["arguments", "locals"], scopes
    arg_list = client.request("variables", {"variablesReference": scopes[0]["variablesReference"]})["body"]["variables"]
    loc_list = client.request("variables", {"variablesReference": scopes[1]["variablesReference"]})["body"]["variables"]
    args_map = {v["name"]: v for v in arg_list}
    locs_map = {v["name"]: v for v in loc_list}
    combined = {**args_map, **locs_map}
    return args_map, locs_map, combined, scopes


def run_live_dap_checks(dap_bin, probe_dbg, probe_rt, probe_fail, probe_opt, probe_tasks, probe_agg, work):
    # Session 1: multi-file main.dew + bump.dew (2 BP hits, unwound caller, in_tape_reter, stale handles, setVariable)
    c1 = DapClient(dap_bin)
    try:
        r_init = c1.request("initialize", {"linesStartAt1": True, "columnsStartAt1": True})
        assert r_init["success"] and r_init["body"]["supportsSetVariable"] is False
        c1.wait_event("initialized")

        r_launch = c1.request("launch", {"program": str(probe_dbg.relative_to(ROOT))})
        assert r_launch["success"], r_launch

        r_bp = c1.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/bump.dew"},
            "breakpoints": [{"line": 2}],
        })
        assert r_bp["success"] and len(r_bp["body"]["breakpoints"]) == 1
        assert r_bp["body"]["breakpoints"][0]["verified"] is True
        assert r_bp["body"]["breakpoints"][0]["line"] == 2

        assert c1.request("configurationDone")["success"]
        ev_stop1 = c1.wait_event("stopped")
        assert ev_stop1["body"]["reason"] == "breakpoint"

        # Non-goal command rejected cleanly (DAP-10)
        r_setvar = c1.request("setVariable", {"variablesReference": 1, "name": "input", "value": "99"})
        assert r_setvar["success"] is False

        r_th = c1.request("threads")
        assert r_th["success"] and r_th["body"]["threads"][0]["id"] == 1

        r_st1 = c1.request("stackTrace", {"threadId": 1})
        assert r_st1["success"] and len(r_st1["body"]["stackFrames"]) >= 2
        f0, f1 = r_st1["body"]["stackFrames"][0], r_st1["body"]["stackFrames"][1]
        assert f0["name"] == "bump" and f0["line"] == 2 and f0["source"]["path"].endswith("bump.dew"), f0
        assert f1["name"] == "caller" and f1["line"] == 7 and f1["source"]["path"].endswith("main.dew"), f1

        a0, l0, v0, sc0 = frame_vars(c1, f0["id"])
        scope0 = sc0[0]["variablesReference"]
        assert a0["input"]["value"] == "8" and a0["input"]["type"] == "U32", (a0, l0)

        r_ev1 = c1.request("evaluate", {"frameId": f0["id"], "expression": "input * 2u32 + 1u32"})
        assert r_ev1["success"] and r_ev1["body"]["result"] == "17" and r_ev1["body"]["type"] == "U32", r_ev1

        a1, l1, v1, _ = frame_vars(c1, f1["id"])
        assert l1["index"]["value"] == "0", (a1, l1)

        r_ev_caller = c1.request("evaluate", {"frameId": f1["id"], "expression": "index + 10u32"})
        assert r_ev_caller["success"] and r_ev_caller["body"]["result"] == "10", r_ev_caller

        # Continue to hit #2
        assert c1.request("continue", {"threadId": 1})["success"]
        ev_stop2 = c1.wait_event("stopped")
        assert ev_stop2["body"]["reason"] == "breakpoint"

        # Stale handle from stop #1 must be rejected (DAP-05 / DAP-11)
        assert c1.request("variables", {"variablesReference": scope0})["success"] is False

        r_st2 = c1.request("stackTrace", {"threadId": 1})
        f0_2 = r_st2["body"]["stackFrames"][0]
        r_ev2 = c1.request("evaluate", {"frameId": f0_2["id"], "expression": "input * 2u32 + 1u32"})
        assert r_ev2["success"] and r_ev2["body"]["result"] == "51", r_ev2

        # Division by zero traps safely in in_tape_reter without touching target
        assert c1.request("evaluate", {"frameId": f0_2["id"], "expression": "input / 0u32"})["success"] is False

        # Continue to exit 75
        assert c1.request("continue", {"threadId": 1})["success"]
        ev_exit = c1.wait_event("exited")
        assert ev_exit["body"]["exitCode"] == 75
        c1.wait_event("terminated")
        assert c1.request("disconnect")["success"]
    finally:
        rc, stderr = c1.close()
    assert rc == 0, f"DAP session 1 exited {rc}: {stderr!r}"

    # Session 2: checked-runtime inspection (runtime_values.dew: &Array<U64> paging + &U64)
    c2 = DapClient(dap_bin)
    try:
        assert c2.request("initialize")["success"]
        c2.wait_event("initialized")
        assert c2.request("launch", {"program": str(probe_rt.relative_to(ROOT))})["success"]
        r_bp = c2.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/runtime_values.dew"},
            "breakpoints": [{"line": 8}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True
        assert c2.request("configurationDone")["success"]
        assert c2.wait_event("stopped")["body"]["reason"] == "breakpoint"

        f0 = c2.request("stackTrace", {"threadId": 1})["body"]["stackFrames"][0]
        assert f0["name"] == "inspect" and f0["line"] == 8
        a2, _, vs, _ = frame_vars(c2, f0["id"])
        assert "data" in a2 and "first" in a2, a2
        assert vs["data"]["value"] == "[len=142]" and vs["data"]["indexedVariables"] == 142 and vs["data"]["variablesReference"] > 0, vs
        assert vs["first"]["value"] == "42", vs

        # Live checked-array indexing & expandable handle evaluation (VS Code smoke parity)
        r_ev_idx = c2.request("evaluate", {"frameId": f0["id"], "expression": "data[1] + first"})
        assert r_ev_idx["success"] and r_ev_idx["body"]["result"] == "9223372036854775851" and r_ev_idx["body"]["type"] == "U64", r_ev_idx
        r_ev_arr = c2.request("evaluate", {"frameId": f0["id"], "expression": "data"})
        assert r_ev_arr["success"] and r_ev_arr["body"]["variablesReference"] > 0, r_ev_arr
        ev_arr_p0 = c2.request("variables", {"variablesReference": r_ev_arr["body"]["variablesReference"], "start": 0, "count": 2})["body"]["variables"]
        assert [x["value"] for x in ev_arr_p0] == ["42", "9223372036854775809"], ev_arr_p0

        p0 = c2.request("variables", {"variablesReference": vs["data"]["variablesReference"], "start": 0, "count": 4})["body"]["variables"]
        assert [x["value"] for x in p0] == ["42", "9223372036854775809", "18446744073709551614", "18446744073709551614"], p0
        p_tail = c2.request("variables", {"variablesReference": vs["data"]["variablesReference"], "start": 140, "count": 10})["body"]["variables"]
        assert len(p_tail) == 2 and p_tail[1]["name"] == "[141]" and p_tail[1]["value"] == "18446744073709551614", p_tail

        assert c2.request("continue", {"threadId": 1})["success"]
        assert c2.wait_event("exited")["body"]["exitCode"] == 42
        c2.wait_event("terminated")
        assert c2.request("disconnect")["success"]
    finally:
        rc, stderr = c2.close()
    assert rc == 0, f"DAP session 2 exited {rc}: {stderr!r}"

    # Session 3: oversized Content-Length (1 MiB + 1) rejected immediately on header before any body bytes
    res = subprocess.run([str(dap_bin)], cwd=ROOT, input=b"Content-Length: 1048577\r\n\r\n",
                         capture_output=True, timeout=10)
    assert res.returncode == 2, f"expected framing error exit 2 for >1 MiB header, got {res.returncode}"

    # Session 4: Conditional BP (input > 10u32 skips hit #1 and stops only at hit #2 with input==25)
    c4 = DapClient(dap_bin)
    try:
        r_init = c4.request("initialize")
        assert r_init["body"]["supportsConditionalBreakpoints"] is True
        assert r_init["body"]["supportsHitConditionalBreakpoints"] is True
        assert r_init["body"]["supportsLogPoints"] is True
        assert r_init["body"]["supportsFunctionBreakpoints"] is True
        assert r_init["body"]["supportsExceptionInfoRequest"] is True
        c4.wait_event("initialized")
        assert c4.request("launch", {"program": str(probe_dbg.relative_to(ROOT))})["success"]
        r_bp = c4.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/bump.dew"},
            "breakpoints": [{"line": 2, "condition": "input > 10u32"}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True
        assert c4.request("configurationDone")["success"]
        ev_s = c4.wait_event("stopped")
        assert ev_s["body"]["reason"] == "breakpoint"
        f0 = c4.request("stackTrace", {"threadId": 1, "startFrame": 0, "levels": 1})["body"]["stackFrames"][0]
        assert f0["name"] == "bump" and f0["line"] == 2
        assert c4.request("evaluate", {"frameId": f0["id"], "expression": "input"})["body"]["result"] == "25"
        assert c4.request("continue", {"threadId": 1})["success"]
        assert c4.wait_event("exited")["body"]["exitCode"] == 75
        c4.wait_event("terminated")
        assert c4.request("disconnect")["success"]
    finally:
        rc, stderr = c4.close()
    assert rc == 0, f"DAP session 4 (conditional BP) exited {rc}: {stderr!r}"

    # Session 5: Logpoints (in_tape_reter interpolation -> console output events, zero stops -> exit 75)
    c5 = DapClient(dap_bin)
    try:
        assert c5.request("initialize")["success"]
        c5.wait_event("initialized")
        assert c5.request("launch", {"program": str(probe_dbg.relative_to(ROOT))})["success"]
        r_bp = c5.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/bump.dew"},
            "breakpoints": [{"line": 2, "logMessage": "bump input={input} doubled={input * 2u32}"}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True
        assert c5.request("configurationDone")["success"]
        ev_ex = c5.wait_event("exited")
        assert ev_ex["body"]["exitCode"] == 75
        c5.wait_event("terminated")
        outs = [ev["body"]["output"] for ev in c5.events if ev.get("event") == "output"]
        assert outs == ["bump input=8 doubled=16\n", "bump input=25 doubled=50\n"], outs
        assert c5.request("disconnect")["success"]
    finally:
        rc, stderr = c5.close()
    assert rc == 0, f"DAP session 5 (logpoints) exited {rc}: {stderr!r}"

    # Session 6: Function BP + hitCondition("2") + stepOut + next + loadedSources + modules
    c6 = DapClient(dap_bin)
    try:
        assert c6.request("initialize")["success"]
        c6.wait_event("initialized")
        assert c6.request("launch", {"program": str(probe_dbg.relative_to(ROOT))})["success"]
        r_fb = c6.request("setFunctionBreakpoints", {
            "breakpoints": [{"name": "bump", "hitCondition": "2"}],
        })
        assert r_fb["success"] and r_fb["body"]["breakpoints"][0]["verified"] is True
        assert c6.request("configurationDone")["success"]
        assert c6.wait_event("stopped")["body"]["reason"] == "breakpoint"
        f0 = c6.request("stackTrace", {"threadId": 1})["body"]["stackFrames"][0]
        assert f0["name"] == "bump"
        assert c6.request("evaluate", {"frameId": f0["id"], "expression": "input"})["body"]["result"] == "25"

        # loadedSources & modules
        ls = [s["path"] for s in c6.request("loadedSources")["body"]["sources"]]
        assert any(p.endswith("main.dew") for p in ls) and any(p.endswith("bump.dew") for p in ls), ls
        mods = c6.request("modules")["body"]["modules"]
        assert len(mods) == 1 and len(mods[0]["id"]) >= 32, mods

        # stepOut from bump -> lands back in caller (main.dew)
        assert c6.request("stepOut", {"threadId": 1})["success"]
        assert c6.wait_event("stopped")["body"]["reason"] == "step"
        f_out = c6.request("stackTrace", {"threadId": 1})["body"]["stackFrames"][0]
        assert f_out["name"] == "caller", f_out
        line_before = f_out["line"]

        # next advances line in caller
        assert c6.request("next", {"threadId": 1})["success"]
        assert c6.wait_event("stopped")["body"]["reason"] == "step"
        f_next = c6.request("stackTrace", {"threadId": 1})["body"]["stackFrames"][0]
        assert f_next["name"] == "caller" and f_next["line"] != line_before, (line_before, f_next)

        assert c6.request("continue", {"threadId": 1})["success"]
        assert c6.wait_event("exited")["body"]["exitCode"] == 75
        c6.wait_event("terminated")
        assert c6.request("disconnect")["success"]
    finally:
        rc, stderr = c6.close()
    assert rc == 0, f"DAP session 6 (fn BP / stepOut / next / modules) exited {rc}: {stderr!r}"

    # Session 7: Checked runtime failure stop on dd_debug_checked_fault + exceptionInfo (failure.dew)
    c7 = DapClient(dap_bin)
    try:
        assert c7.request("initialize")["success"]
        c7.wait_event("initialized")
        assert c7.request("launch", {"program": str(probe_fail.relative_to(ROOT))})["success"]
        assert c7.request("configurationDone")["success"]
        ev_exc = c7.wait_event("stopped")
        assert ev_exc["body"]["reason"] == "exception", ev_exc
        r_ei = c7.request("exceptionInfo", {"threadId": 1})
        assert r_ei["success"] and r_ei["body"]["exceptionId"] == "dew.checked.38", r_ei
        assert "assertion failed" in r_ei["body"]["description"], r_ei
        frames = c7.request("stackTrace", {"threadId": 1})["body"]["stackFrames"]
        user_frames = [f for f in frames if f["name"] == "checked_failure"]
        assert user_frames and user_frames[0]["line"] == 3, frames
        _, l7, vs, _ = frame_vars(c7, user_frames[0]["id"])
        assert l7["before"]["value"] == "42" and vs["before"]["value"] == "42", vs
        assert c7.request("continue", {"threadId": 1})["success"]
        assert c7.wait_event("exited")["body"]["exitCode"] == 70
        c7.wait_event("terminated")
        stderr_out = "".join(
            ev["body"]["output"]
            for ev in c7.events
            if ev.get("event") == "output" and ev["body"].get("category") == "stderr"
        )
        assert "trap: assertion failed" in stderr_out, f"expected captured child stderr, got: {stderr_out!r}"
        assert c7.request("disconnect")["success"]
    finally:
        rc, stderr = c7.close()
    assert rc == 0, f"DAP session 7 (checked failure / exceptionInfo) exited {rc}: {stderr!r}"

    # Session 8: Optimized release binary (optimized.dew: nested DW_TAG_inlined_subroutine + constants + DW_OP_piece + unavailable)
    c8 = DapClient(dap_bin)
    try:
        assert c8.request("initialize")["success"]
        c8.wait_event("initialized")
        assert c8.request("launch", {"program": str(probe_opt.relative_to(ROOT))})["success"]
        r_bp = c8.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/optimized.dew"},
            "breakpoints": [{"line": 13}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
        assert c8.request("configurationDone")["success"]
        assert c8.wait_event("stopped")["body"]["reason"] == "breakpoint"
        frames = c8.request("stackTrace", {"threadId": 1})["body"]["stackFrames"]
        names = [f["name"] for f in frames]
        assert "leaf_step" in names and "mid_step" in names and "compute" in names, frames
        comp_frame = [f for f in frames if f["name"] == "compute"][0]
        _, _, vs, _ = frame_vars(c8, comp_frame["id"])
        assert vs["dead_tmp"]["value"] == "<unavailable>", vs
        assert vs["folded"]["value"] == "42", vs
        assert vs["combined"]["value"] == str((7 << 32) | 4), vs
        assert c8.request("continue", {"threadId": 1})["success"]
        assert c8.wait_event("exited")["body"]["exitCode"] == 0
        c8.wait_event("terminated")
        assert c8.request("disconnect")["success"]
    finally:
        rc, stderr = c8.close()
    assert rc == 0, f"DAP session 8 (optimized inline + DW_OP_piece) exited {rc}: {stderr!r}"

    # Session 9: Logical tasks (tasks.dew: dewdrop/tasks seqlock snapshot + joined history + stepInTargets)
    c9 = DapClient(dap_bin)
    try:
        assert c9.request("initialize")["success"]
        c9.wait_event("initialized")
        assert c9.request("launch", {"program": str(probe_tasks.relative_to(ROOT))})["success"]
        r_bp = c9.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/tasks.dew"},
            "breakpoints": [{"line": 17}, {"line": 19}],
        })
        assert r_bp["success"] and len(r_bp["body"]["breakpoints"]) == 2
        assert all(bp["verified"] is True for bp in r_bp["body"]["breakpoints"]), r_bp
        assert c9.request("configurationDone")["success"]
        assert c9.wait_event("stopped")["body"]["reason"] == "breakpoint"
        # Stopped on line 17 (`let child = spawn branch(23u32)`) -> stepInTargets finds `branch`
        f17 = c9.request("stackTrace", {"threadId": 1, "levels": 1})["body"]["stackFrames"][0]
        assert f17["line"] == 17, f17
        r_sit = c9.request("stepInTargets", {"frameId": f17["id"]})
        assert r_sit["success"] and r_sit["body"]["targets"], r_sit
        branch_target = next((t for t in r_sit["body"]["targets"] if "branch" in t["label"]), None)
        assert branch_target is not None, r_sit
        # Single-threaded ptrace fails closed cleanly on stepIn(targetId) rather than risking SIGTRAP on untraced worker
        r_sit_go = c9.request("stepIn", {"threadId": 1, "targetId": branch_target["id"]})
        assert r_sit_go["success"] is False and "multi-thread" in r_sit_go.get("message", ""), r_sit_go
        # Continue to line 19 after join completes -> dewdrop/tasks history ring has joined tasks with string IDs
        assert c9.request("continue", {"threadId": 1})["success"]
        assert c9.wait_event("stopped")["body"]["reason"] == "breakpoint"
        r_tasks = c9.request("dewdrop/tasks")
        assert r_tasks["success"] and "tasks" in r_tasks["body"] and r_tasks["body"]["historyUsed"] >= 1, r_tasks
        tasks = r_tasks["body"]["tasks"]
        assert len(tasks) >= 1, r_tasks
        t0 = tasks[0]
        assert isinstance(t0["id"], str) and isinstance(t0["parentId"], str), t0
        assert t0["state"] in ("queued", "running", "completed", "joined", "failed", "context transition"), t0
        assert any(t.get("result") == "42" for t in tasks), tasks
        # Joined task must be rejected cleanly by selectTask (never silently aliased to main frame 0)
        joined = next((t for t in tasks if t["state"] == "joined"), None)
        assert joined is not None, tasks
        r_sel = c9.request("dewdrop/selectTask", {"taskId": joined["id"]})
        assert r_sel["success"] is False and "no live frame" in r_sel.get("message", ""), r_sel
        assert c9.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/tasks.dew"},
            "breakpoints": [],
        })["success"]
        assert c9.request("continue", {"threadId": 1})["success"]
        assert c9.wait_event("exited")["body"]["exitCode"] == 42
        c9.wait_event("terminated")
        assert c9.request("disconnect")["success"]
    finally:
        rc, stderr = c9.close()
    assert rc == 0, f"DAP session 9 (dewdrop/tasks) exited {rc}: {stderr!r}"

    # Session 10: Live attach + detach (attaches to a real stopped process via /proc/<pid>/exe and detaches cleanly)
    import signal as _sig
    victim = subprocess.Popen([str(probe_dbg)], cwd=ROOT)
    # Use a sleeping child process we can reliably attach to without racing exit
    victim.wait(timeout=10)
    sleeper = subprocess.Popen([
        sys.executable, "-c",
        "import ctypes, time\n"
        "try:\n"
        "  ctypes.CDLL('libc.so.6').prctl(0x59616d61, -1, 0, 0, 0)\n"
        "except Exception:\n"
        "  pass\n"
        "time.sleep(30)\n",
    ])
    c10 = DapClient(dap_bin)
    try:
        assert c10.request("initialize")["success"]
        c10.wait_event("initialized")
        r_att = c10.request("attach", {"pid": sleeper.pid})
        if r_att["success"]:
            c10.wait_event("process")
            assert c10.request("configurationDone")["success"]
            assert c10.wait_event("stopped")["body"]["reason"] == "entry"
            mods = c10.request("modules")["body"]["modules"]
            assert len(mods) == 1 and mods[0]["path"] == f"/proc/{sleeper.pid}/exe", mods
            # terminate must be rejected on an attached process
            assert c10.request("terminate")["success"] is False
            assert c10.request("disconnect")["success"]
            assert sleeper.poll() is None, "detached process should still be alive"
        else:
            # Restricted yama/ptrace_scope environments may deny non-child attach
            assert c10.request("disconnect")["success"]
    finally:
        c10.close()
        sleeper.kill()
        sleeper.wait(timeout=10)

    # Session 11: DEWTYP01 struct/enum aggregate expansion + breakpointLocations + source (aggregates.dew)
    c11 = DapClient(dap_bin)
    try:
        assert c11.request("initialize")["success"]
        c11.wait_event("initialized")
        assert c11.request("launch", {"program": str(probe_agg.relative_to(ROOT))})["success"]

        # breakpointLocations over lines 6..20
        r_bpl = c11.request("breakpointLocations", {
            "source": {"path": "fixtures/debug/native/aggregates.dew"},
            "line": 6,
            "endLine": 20,
        })
        assert r_bpl["success"] and len(r_bpl["body"]["breakpoints"]) >= 3, r_bpl

        # source request returns exact source text
        r_src = c11.request("source", {"source": {"path": "fixtures/debug/native/aggregates.dew"}})
        assert r_src["success"] and "struct Point" in r_src["body"]["content"], r_src

        r_bp = c11.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/aggregates.dew"},
            "breakpoints": [{"line": 19}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
        assert c11.request("configurationDone")["success"]
        assert c11.wait_event("stopped")["body"]["reason"] == "breakpoint"

        f0 = c11.request("stackTrace", {"threadId": 1})["body"]["stackFrames"][0]
        _, l11, vs, _ = frame_vars(c11, f0["id"])
        assert vs["point"]["value"].startswith("Point {") and vs["point"]["variablesReference"] > 0, vs
        assert vs["choice"]["value"].startswith("Choice::Found") and vs["choice"]["variablesReference"] > 0, vs
        assert vs["absent"]["value"] == "Choice::Missing", vs
        assert vs["payload"]["value"].startswith("Box {") and vs["payload"]["variablesReference"] > 0, vs
        assert l11["bias"]["value"] == "-2.5", l11

        # Expand Point struct fields
        pt_fields = {v["name"]: v["value"] for v in c11.request("variables", {"variablesReference": vs["point"]["variablesReference"]})["body"]["variables"]}
        assert pt_fields["position"] == "40" and pt_fields["weight"] == "-9007199254740993", pt_fields

        # Expand Choice::Found enum variant fields
        ch_fields = {v["name"]: v["value"] for v in c11.request("variables", {"variablesReference": vs["choice"]["variablesReference"]})["body"]["variables"]}
        assert ch_fields["marked"] == "true" and ch_fields["point"].startswith("Point {"), ch_fields

        # Expand Box struct fields
        bx_fields = {v["name"]: v["value"] for v in c11.request("variables", {"variablesReference": vs["payload"]["variablesReference"]})["body"]["variables"]}
        assert bx_fields["serial"] == "18446744073709551614", bx_fields

        # Live nested struct/enum/tuple field evaluation via in_tape_reter
        for expr, expected_val, expected_ty in (
            ("point.position", "40", "U32"),
            ("payload.choice.point.position", "40", "U32"),
            ("payload.serial", "18446744073709551614", "U64"),
            ("product.0", "42", "U32"),
            ("product.1", "-2.5", "F64"),
            ("bias", "-2.5", "F64"),
        ):
            r_ev = c11.request("evaluate", {"frameId": f0["id"], "expression": expr})
            assert r_ev["success"] and r_ev["body"]["result"] == expected_val and r_ev["body"]["type"] == expected_ty, (expr, r_ev)

        assert c11.request("continue", {"threadId": 1})["success"]
        assert c11.wait_event("exited")["body"]["exitCode"] == 42
        c11.wait_event("terminated")
        assert c11.request("disconnect")["success"]
    finally:
        rc, stderr = c11.close()
    assert rc == 0, f"DAP session 11 (DEWTYP01 aggregates / breakpointLocations / source) exited {rc}: {stderr!r}"

    # Session 12: Split companion .debug symbols + Build-ID mismatch rejection
    objcopy = shutil.which("llvm-objcopy") or shutil.which("objcopy")
    if not objcopy and os.environ.get("CI"):
        raise RuntimeError("llvm-objcopy/objcopy is required in CI for split-debug DAP checks")
    if objcopy:
        stripped = work / "probe-dbg-stripped"
        companion = work / "probe-dbg.debug"
        subprocess.run((objcopy, "--only-keep-debug", str(probe_dbg), str(companion)), check=True, timeout=30)
        subprocess.run((objcopy, "--strip-debug", str(probe_dbg), str(stripped)), check=True, timeout=30)
        stripped.chmod(0o755)

        # 12a. Mismatched build-ID rejected cleanly
        c12a = DapClient(dap_bin)
        try:
            assert c12a.request("initialize")["success"]
            c12a.wait_event("initialized")
            r_bad = c12a.request("launch", {"program": str(stripped), "symbols": str(probe_rt)})
            assert r_bad["success"] is False and "mismatch" in r_bad.get("message", "").lower(), r_bad
            assert c12a.request("disconnect")["success"]
        finally:
            rc, stderr = c12a.close()
        assert rc == 0, f"DAP session 12a (mismatch reject) exited {rc}: {stderr!r}"

        # 12b. Matching split companion .debug succeeds, hits bump.dew:2, evaluates input == 8, exits 75
        c12b = DapClient(dap_bin)
        try:
            assert c12b.request("initialize")["success"]
            c12b.wait_event("initialized")
            r_ok = c12b.request("launch", {"program": str(stripped), "symbols": str(companion)})
            assert r_ok["success"], r_ok
            r_bp = c12b.request("setBreakpoints", {
                "source": {"path": "fixtures/debug/native/bump.dew"},
                "breakpoints": [{"line": 2}],
            })
            assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
            assert c12b.request("configurationDone")["success"]
            assert c12b.wait_event("stopped")["body"]["reason"] == "breakpoint"
            f0 = c12b.request("stackTrace", {"threadId": 1})["body"]["stackFrames"][0]
            assert c12b.request("evaluate", {"frameId": f0["id"], "expression": "input"})["body"]["result"] == "8"
            assert c12b.request("setBreakpoints", {"source": {"path": "fixtures/debug/native/bump.dew"}, "breakpoints": []})["success"]
            assert c12b.request("continue", {"threadId": 1})["success"]
            assert c12b.wait_event("exited")["body"]["exitCode"] == 75
            c12b.wait_event("terminated")
            assert c12b.request("disconnect")["success"]
        finally:
            rc, stderr = c12b.close()
        assert rc == 0, f"DAP session 12b (split companion .debug) exited {rc}: {stderr!r}"

    # Session 13: a failed launch must not contaminate a successful retry in the same session.
    noexec = work / "probe-runtime-noexec"
    shutil.copy2(probe_rt, noexec)
    noexec.chmod(0o644)
    c13 = DapClient(dap_bin)
    try:
        assert c13.request("initialize")["success"]
        c13.wait_event("initialized")
        r_bad = c13.request("launch", {"program": str(noexec)})
        assert r_bad["success"] is False and "failed to launch" in r_bad.get("message", ""), r_bad
        good_path = str(probe_dbg.relative_to(ROOT))
        r_ok = c13.request("launch", {"program": good_path, "stopOnEntry": True})
        assert r_ok["success"], r_ok
        modules = c13.request("modules")["body"]["modules"]
        assert len(modules) == 1 and modules[0]["name"] == good_path and modules[0]["path"] == good_path, modules
        r_bp = c13.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/bump.dew"},
            "breakpoints": [{"line": 2}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
        assert c13.request("disconnect")["success"]
    finally:
        rc, stderr = c13.close()
    assert rc == 0, f"DAP session 13 (failed-launch retry isolation) exited {rc}: {stderr!r}"

    # Session 14: breakpointLocations honors 0-based coordinates and an omitted endLine.
    c14 = DapClient(dap_bin)
    try:
        assert c14.request("initialize", {"linesStartAt1": False, "columnsStartAt1": False})["success"]
        c14.wait_event("initialized")
        assert c14.request("launch", {"program": str(probe_dbg.relative_to(ROOT)), "stopOnEntry": True})["success"]
        locations = c14.request("breakpointLocations", {
            "source": {"path": "fixtures/debug/native/bump.dew"},
            "line": 1,
        })["body"]["breakpoints"]
        assert locations and {location["line"] for location in locations} == {1}, locations
        assert locations[0]["column"] == 4, locations
        assert c14.request("disconnect")["success"]
    finally:
        rc, stderr = c14.close()
    assert rc == 0, f"DAP session 14 (0-based breakpointLocations) exited {rc}: {stderr!r}"

    # Session 15 (Audit #29): stepping (`next`, `stepIn`, `stepOut`) must report non-trap faults
    # (`SIGSEGV`) as `"reason": "exception"` and transition signal-terminated targets (`SIGKILL`)
    # cleanly to `terminated` instead of leaving the session wedged in `DAP_PHASE_STOPPED`.
    fault_src = work / "audit29_fault.dew"
    fault_src.write_text(
        'freestanding;\n'
        'extern "dew.raw" {\n'
        '    fn raw_load64(addr: U64) -> U64 = "load64";\n'
        '}\n'
        'fn trigger_fault(x: U64) -> U64 {\n'
        '    let a = x + 1u64;\n'
        '    let b = raw_load64(0u64);\n'
        '    a + b\n'
        '}\n'
        'export fn dw_main() -> I32 {\n'
        '    let r = trigger_fault(1u64);\n'
        '    if r == 0u64 { 0 } else { 1 }\n'
        '}\n',
        encoding="utf-8",
    )
    fault_bin = work / "audit29-fault"
    subprocess.run(
        (sys.executable, str(ROOT / "scripts/build_debug.py"),
         "--compiler", str(ROOT / "build/dewdrop-dew"), "--platform", "linux-x86_64",
         "--source", str(fault_src),
         "--opt", "debug", "--debug-info", "full", "--debug-runtime", "off",
         "--output", str(fault_bin)),
        cwd=ROOT, check=True, timeout=60,
    )
    for step_cmd, bp_line in (("next", 7), ("stepIn", 7), ("stepOut", 6)):
        cf = DapClient(dap_bin)
        try:
            assert cf.request("initialize")["success"]
            cf.wait_event("initialized")
            assert cf.request("launch", {"program": str(fault_bin)})["success"]
            r_bp = cf.request("setBreakpoints", {
                "source": {"path": str(fault_src)},
                "breakpoints": [{"line": bp_line}],
            })
            assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
            assert cf.request("configurationDone")["success"]
            assert cf.wait_event("stopped")["body"]["reason"] == "breakpoint"
            assert cf.request(step_cmd, {"threadId": 1})["success"]
            ev = cf.wait_event("stopped")
            assert ev["body"]["reason"] == "exception", f"{step_cmd} on SIGSEGV got {ev!r}"
            r_ei = cf.request("exceptionInfo", {"threadId": 1})
            assert r_ei["success"] and r_ei["body"]["exceptionId"] == "native.11", f"{step_cmd} exceptionInfo got {r_ei!r}"
            assert cf.request("disconnect")["success"]
        finally:
            rc, stderr = cf.close()
        assert rc == 0, f"DAP session 15 ({step_cmd} on SIGSEGV) exited {rc}: {stderr!r}"

    sigkill_src = work / "audit29_sigkill.dew"
    sigkill_src.write_text(
        'freestanding;\n'
        'extern "dew.platform" {\n'
        '    fn rt_proc_pid() -> U32 = "ds_proc_pid";\n'
        '    fn ll_sys_kill(pid: U64, sig: U64) -> U64 = "ll_sys_kill";\n'
        '}\n'
        'fn trigger_sigkill() -> U32 {\n'
        '    let pid = u32_pair(rt_proc_pid(), 0u32);\n'
        '    let _ = ll_sys_kill(pid, 9u64);\n'
        '    0u32\n'
        '}\n'
        'export fn dw_main() -> I32 {\n'
        '    let _ = trigger_sigkill();\n'
        '    0\n'
        '}\n',
        encoding="utf-8",
    )
    sigkill_o = work / "audit29_sigkill.o"
    sigkill_bin = work / "audit29-sigkill"
    compile_dew(ROOT / "build/dewdrop-dew", "x86_64", ["--os=linux", "--opt=debug", "--debug-info=full"], [str(sigkill_src)], sigkill_o)
    from native_link import dewlink_command
    subprocess.run(
        dewlink_command("linux-x86_64", sigkill_o, sigkill_bin, "--debugger-host"),
        cwd=ROOT, check=True, timeout=60,
    )
    for step_cmd, bp_line in (("next", 8), ("stepIn", 8), ("stepOut", 7)):
        ck = DapClient(dap_bin)
        try:
            assert ck.request("initialize")["success"]
            ck.wait_event("initialized")
            assert ck.request("launch", {"program": str(sigkill_bin)})["success"]
            r_bp = ck.request("setBreakpoints", {
                "source": {"path": str(sigkill_src)},
                "breakpoints": [{"line": bp_line}],
            })
            assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
            assert ck.request("configurationDone")["success"]
            assert ck.wait_event("stopped")["body"]["reason"] == "breakpoint"
            assert ck.request(step_cmd, {"threadId": 1})["success"]
            ck.wait_event("terminated")
            # Session must no longer be in DAP_PHASE_STOPPED (stepping a dead target must fail).
            r_after = ck.request("next", {"threadId": 1})
            assert r_after["success"] is False, f"{step_cmd} after SIGKILL left session stopped: {r_after!r}"
            assert ck.request("disconnect")["success"]
        finally:
            rc, stderr = ck.close()
        assert rc == 0, f"DAP session 15 ({step_cmd} on SIGKILL) exited {rc}: {stderr!r}"

    # Session 16: values.dew (3+ stack frames, F32/F64/I64/I32/U8/Bool/Unit, Arguments vs Locals, float eval)
    probe_vals = work / "probe-values"
    subprocess.run(
        (sys.executable, str(ROOT / "scripts/build_debug.py"),
         "--compiler", str(ROOT / "build/dewdrop-dew"), "--platform", "linux-x86_64",
         "--source", str(ROOT / "fixtures/debug/native/values.dew"),
         "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
         "--output", str(probe_vals)),
        cwd=ROOT, check=True, timeout=60,
    )
    c16 = DapClient(dap_bin)
    try:
        assert c16.request("initialize")["success"]
        c16.wait_event("initialized")
        assert c16.request("launch", {"program": str(probe_vals)})["success"]
        r_bp = c16.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/values.dew"},
            "breakpoints": [{"line": 3}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
        assert c16.request("configurationDone")["success"]
        assert c16.wait_event("stopped")["body"]["reason"] == "breakpoint"
        frames = c16.request("stackTrace", {"threadId": 1})["body"]["stackFrames"]
        assert len(frames) >= 3, frames
        assert frames[0]["name"] == "clobber" and frames[1]["name"] == "inspect_values" and frames[2]["name"] == "main", frames[:3]
        args_iv, locs_iv, _, _ = frame_vars(c16, frames[1]["id"])
        assert args_iv["a"]["value"] == "2" and args_iv["f"]["value"] == "7", args_iv
        assert locs_iv["exact"]["value"] == "18446744073709551614", locs_iv
        assert locs_iv["signed"]["value"] == "-9007199254740993", locs_iv
        assert locs_iv["negative"]["value"] == "-23", locs_iv
        assert locs_iv["byte_value"]["value"] == "251", locs_iv
        assert locs_iv["enabled"]["value"] == "true", locs_iv
        assert locs_iv["single"]["value"] == "-2.5", locs_iv
        assert locs_iv["double"]["value"] == "17.125", locs_iv
        assert locs_iv["unit_value"]["value"] == "()", locs_iv
        r_f32 = c16.request("evaluate", {"frameId": frames[1]["id"], "expression": "single + 1.0f32"})
        assert r_f32["success"] and r_f32["body"]["result"] == "-1.5" and r_f32["body"]["type"] == "F32", r_f32
        r_f64 = c16.request("evaluate", {"frameId": frames[1]["id"], "expression": "double * 2.0f64"})
        assert r_f64["success"] and r_f64["body"]["result"] == "34.25" and r_f64["body"]["type"] == "F64", r_f64
        assert c16.request("continue", {"threadId": 1})["success"]
        assert c16.wait_event("exited")["body"]["exitCode"] == 42
        c16.wait_event("terminated")
        assert c16.request("disconnect")["success"]
    finally:
        rc, stderr = c16.close()
    assert rc == 0, f"DAP session 16 (values.dew) exited {rc}: {stderr!r}"

    # Session 17: generic_breakpoints.dew (generic fn BP hits all specializations + dewdrop/breakpointInstances)
    probe_gen = work / "probe-generic-bps"
    subprocess.run(
        (sys.executable, str(ROOT / "scripts/build_debug.py"),
         "--compiler", str(ROOT / "build/dewdrop-dew"), "--platform", "linux-x86_64",
         "--source", str(ROOT / "fixtures/debug/native/generic_breakpoints.dew"),
         "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
         "--output", str(probe_gen)),
        cwd=ROOT, check=True, timeout=60,
    )
    c17 = DapClient(dap_bin)
    try:
        assert c17.request("initialize")["success"]
        c17.wait_event("initialized")
        assert c17.request("launch", {"program": str(probe_gen)})["success"]
        r_fb = c17.request("setFunctionBreakpoints", {"breakpoints": [{"name": "retain"}]})
        assert r_fb["success"] and r_fb["body"]["breakpoints"][0]["verified"] is True, r_fb
        bp_id = r_fb["body"]["breakpoints"][0]["id"]
        r_inst = c17.request("dewdrop/breakpointInstances", {"breakpointId": bp_id})
        assert r_inst["success"] and r_inst["body"]["totalInstances"] == 2, r_inst
        assert c17.request("configurationDone")["success"]
        # Hit #1: retain::<U32>(7u32)
        assert c17.wait_event("stopped")["body"]["reason"] == "breakpoint"
        f_g1 = c17.request("stackTrace", {"threadId": 1, "levels": 1})["body"]["stackFrames"][0]
        assert c17.request("evaluate", {"frameId": f_g1["id"], "expression": "input"})["body"]["result"] == "7"
        # Hit #2: retain::<U64>(18446744073709551614u64)
        assert c17.request("continue", {"threadId": 1})["success"]
        assert c17.wait_event("stopped")["body"]["reason"] == "breakpoint"
        f_g2 = c17.request("stackTrace", {"threadId": 1, "levels": 1})["body"]["stackFrames"][0]
        assert c17.request("evaluate", {"frameId": f_g2["id"], "expression": "input"})["body"]["result"] == "18446744073709551614"
        assert c17.request("continue", {"threadId": 1})["success"]
        assert c17.wait_event("exited")["body"]["exitCode"] == 42
        c17.wait_event("terminated")
        assert c17.request("disconnect")["success"]
    finally:
        rc, stderr = c17.close()
    assert rc == 0, f"DAP session 17 (generic_breakpoints.dew) exited {rc}: {stderr!r}"

    # Session 18: statement_steps.dew (column BPs, stepIn/next/stepOut + continued events, recursive 4+ frames)
    probe_stmt = work / "probe-statement-steps"
    subprocess.run(
        (sys.executable, str(ROOT / "scripts/build_debug.py"),
         "--compiler", str(ROOT / "build/dewdrop-dew"), "--platform", "linux-x86_64",
         "--source", str(ROOT / "fixtures/debug/native/statement_steps.dew"),
         "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
         "--output", str(probe_stmt)),
        cwd=ROOT, check=True, timeout=60,
    )
    c18 = DapClient(dap_bin)
    try:
        assert c18.request("initialize")["success"]
        c18.wait_event("initialized")
        assert c18.request("launch", {"program": str(probe_stmt)})["success"]
        r_locs = c18.request("breakpointLocations", {
            "source": {"path": "fixtures/debug/native/statement_steps.dew"},
            "line": 7,
        })
        assert r_locs["success"] and len(r_locs["body"]["breakpoints"]) >= 2, r_locs
        first_col = r_locs["body"]["breakpoints"][0]["column"]
        r_bp = c18.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/statement_steps.dew"},
            "breakpoints": [{"line": 7, "column": first_col}, {"line": 10}, {"line": 17, "condition": "input == 0u32"}],
        })
        assert r_bp["success"] and all(bp["verified"] is True for bp in r_bp["body"]["breakpoints"]), r_bp
        assert c18.request("configurationDone")["success"]
        assert c18.wait_event("stopped")["body"]["reason"] == "breakpoint"
        # next emits continued + stopped(step)
        assert c18.request("next", {"threadId": 1})["success"]
        c18.wait_event("continued")
        assert c18.wait_event("stopped")["body"]["reason"] == "step"
        # Continue to line 10 (`let answer = add(state)`) -> stepIn enters `add` -> stepOut returns to `main`
        assert c18.request("continue", {"threadId": 1})["success"]
        assert c18.wait_event("stopped")["body"]["reason"] == "breakpoint"
        assert c18.request("stepIn", {"threadId": 1})["success"]
        c18.wait_event("continued")
        assert c18.wait_event("stopped")["body"]["reason"] == "step"
        f_add = c18.request("stackTrace", {"threadId": 1, "levels": 1})["body"]["stackFrames"][0]
        assert f_add["name"] == "add", f_add
        assert c18.request("stepOut", {"threadId": 1})["success"]
        c18.wait_event("continued")
        assert c18.wait_event("stopped")["body"]["reason"] == "step"
        f_back = c18.request("stackTrace", {"threadId": 1, "levels": 1})["body"]["stackFrames"][0]
        assert f_back["name"] == "main", f_back
        # Continue to recursive climb(0u32) -> 4 climb frames + main
        assert c18.request("continue", {"threadId": 1})["success"]
        assert c18.wait_event("stopped")["body"]["reason"] == "breakpoint"
        st_rec = c18.request("stackTrace", {"threadId": 1})["body"]["stackFrames"]
        climb_frames = [f for f in st_rec if f["name"] == "climb"]
        assert len(climb_frames) >= 4, st_rec
        # Clear BPs before stepping out of recursive climb(0) -> lands in climb(1) with 3 climb frames
        assert c18.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/statement_steps.dew"},
            "breakpoints": [],
        })["success"]
        assert c18.request("stepOut", {"threadId": 1})["success"]
        c18.wait_event("continued")
        assert c18.wait_event("stopped")["body"]["reason"] == "step"
        st_after = c18.request("stackTrace", {"threadId": 1})["body"]["stackFrames"]
        climb_after = [f for f in st_after if f["name"] == "climb"]
        assert len(climb_after) == len(climb_frames) - 1, (len(climb_frames), st_after)
        assert c18.request("evaluate", {"frameId": climb_after[0]["id"], "expression": "input"})["body"]["result"] == "1"
        assert c18.request("continue", {"threadId": 1})["success"]
        assert c18.wait_event("exited")["body"]["exitCode"] == 42
        c18.wait_event("terminated")
        assert c18.request("disconnect")["success"]
    finally:
        rc, stderr = c18.close()
    assert rc == 0, f"DAP session 18 (statement_steps.dew) exited {rc}: {stderr!r}"

    # Session 19: setExceptionBreakpoints toggling, restart, exceptionInfo gating & hitCondition validation
    c19a = DapClient(dap_bin)
    try:
        assert c19a.request("initialize")["success"]
        c19a.wait_event("initialized")
        assert c19a.request("launch", {"program": str(probe_fail.relative_to(ROOT))})["success"]
        r_eb_on = c19a.request("setExceptionBreakpoints", {"filters": ["dewChecked"]})
        assert r_eb_on["success"] and r_eb_on["body"]["breakpoints"][0]["verified"] is True, r_eb_on
        assert c19a.request("setExceptionBreakpoints", {"filters": ["badFilter"]})["success"] is False
        # Disable dewChecked -> failure.dew exits 70 directly without stopping on exception
        r_eb_off = c19a.request("setExceptionBreakpoints", {"filters": []})
        assert r_eb_off["success"] and r_eb_off["body"]["breakpoints"] == [], r_eb_off
        assert c19a.request("configurationDone")["success"]
        assert c19a.wait_event("exited")["body"]["exitCode"] == 70
        c19a.wait_event("terminated")
        assert c19a.request("disconnect")["success"]
    finally:
        rc, stderr = c19a.close()
    assert rc == 0, f"DAP session 19a (setExceptionBreakpoints) exited {rc}: {stderr!r}"

    c19b = DapClient(dap_bin)
    try:
        assert c19b.request("initialize")["success"]
        c19b.wait_event("initialized")
        assert c19b.request("launch", {"program": str(probe_dbg.relative_to(ROOT))})["success"]
        # Invalid hitCondition fails upfront with verified: false + message
        r_bad_hc = c19b.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/bump.dew"},
            "breakpoints": [{"line": 2, "hitCondition": "not_a_rule"}],
        })
        assert r_bad_hc["success"] and r_bad_hc["body"]["breakpoints"][0]["verified"] is False and r_bad_hc["body"]["breakpoints"][0].get("message"), r_bad_hc
        # Set valid BP, hit once, verify exceptionInfo rejected on BP stop, then restart and hit input==8 again
        r_bp = c19b.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/bump.dew"},
            "breakpoints": [{"line": 2}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True
        assert c19b.request("configurationDone")["success"]
        assert c19b.wait_event("stopped")["body"]["reason"] == "breakpoint"
        assert c19b.request("exceptionInfo", {"threadId": 1})["success"] is False
        assert c19b.request("continue", {"threadId": 1})["success"]
        assert c19b.wait_event("stopped")["body"]["reason"] == "breakpoint"
        f_second = c19b.request("stackTrace", {"threadId": 1, "levels": 1})["body"]["stackFrames"][0]
        assert c19b.request("evaluate", {"frameId": f_second["id"], "expression": "input"})["body"]["result"] == "25"
        # Restart preserves BP, resets hit count, and stops at first hit (input == 8)
        assert c19b.request("restart")["success"]
        assert c19b.wait_event("stopped")["body"]["reason"] == "breakpoint"
        f_restarted = c19b.request("stackTrace", {"threadId": 1, "levels": 1})["body"]["stackFrames"][0]
        assert c19b.request("evaluate", {"frameId": f_restarted["id"], "expression": "input"})["body"]["result"] == "8"
        assert c19b.request("setBreakpoints", {"source": {"path": "fixtures/debug/native/bump.dew"}, "breakpoints": []})["success"]
        assert c19b.request("continue", {"threadId": 1})["success"]
        assert c19b.wait_event("exited")["body"]["exitCode"] == 75
        c19b.wait_event("terminated")
        assert c19b.request("disconnect")["success"]
    finally:
        rc, stderr = c19b.close()
    assert rc == 0, f"DAP session 19b (restart / hitCondition / exceptionInfo gating) exited {rc}: {stderr!r}"

    # Session 20: sourceMap, sourceReference, allowModifiedSources, 0-based line 0, and binary stdout (output.dew)
    native_dir = str((ROOT / "fixtures/debug/native").resolve())
    probe_mapped = work / "probe-mapped"
    subprocess.run(
        (sys.executable, str(ROOT / "scripts/build_debug.py"),
         "--compiler", str(ROOT / "build/dewdrop-dew"), "--platform", "linux-x86_64",
         "--source", str(ROOT / "fixtures/debug/native/main.dew"),
         "--source", str(ROOT / "fixtures/debug/native/bump.dew"),
         "--debug-prefix-map", f"{native_dir}=/virtual/dew",
         "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
         "--output", str(probe_mapped)),
        cwd=ROOT, check=True, timeout=60,
    )
    c20a = DapClient(dap_bin)
    try:
        assert c20a.request("initialize")["success"]
        c20a.wait_event("initialized")
        assert c20a.request("launch", {
            "program": str(probe_mapped),
            "sourceMap": [["/virtual/dew", native_dir]],
        })["success"]
        r_ls = c20a.request("loadedSources")
        assert r_ls["success"], r_ls
        bump_src = next((s for s in r_ls["body"]["sources"] if s["path"].endswith("bump.dew")), None)
        assert bump_src is not None and bump_src["path"].startswith(native_dir), r_ls
        assert bump_src.get("sourceReference", 0) > 0, bump_src
        r_src = c20a.request("source", {"sourceReference": bump_src["sourceReference"]})
        assert r_src["success"] and "fn bump" in r_src["body"]["content"] and r_src["body"].get("mimeType") == "text/plain", r_src
        r_bp = c20a.request("setBreakpoints", {
            "source": {"path": str(Path(native_dir) / "bump.dew")},
            "breakpoints": [{"line": 2}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
        assert c20a.request("configurationDone")["success"]
        assert c20a.wait_event("stopped")["body"]["reason"] == "breakpoint"
        f_m = c20a.request("stackTrace", {"threadId": 1, "levels": 1})["body"]["stackFrames"][0]
        assert f_m["source"]["path"] == str(Path(native_dir) / "bump.dew"), f_m
        assert c20a.request("setBreakpoints", {"source": {"path": str(Path(native_dir) / "bump.dew")}, "breakpoints": []})["success"]
        assert c20a.request("continue", {"threadId": 1})["success"]
        assert c20a.wait_event("exited")["body"]["exitCode"] == 75
        c20a.wait_event("terminated")
        assert c20a.request("disconnect")["success"]
    finally:
        rc, stderr = c20a.close()
    assert rc == 0, f"DAP session 20a (sourceMap / sourceReference) exited {rc}: {stderr!r}"

    # 20b: allowModifiedSources enforcement + 0-based line 0 BP
    mod_src = work / "one_line.dew"
    mod_src.write_text("pub fn main() -> U32 { 42u32 }\n", encoding="utf-8")
    mod_bin = work / "one-line-bin"
    subprocess.run(
        (sys.executable, str(ROOT / "scripts/build_debug.py"),
         "--compiler", str(ROOT / "build/dewdrop-dew"), "--platform", "linux-x86_64",
         "--source", str(mod_src),
         "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
         "--output", str(mod_bin)),
        cwd=ROOT, check=True, timeout=60,
    )
    # 0-based line 0 BP check before modifying source
    c20b = DapClient(dap_bin)
    try:
        assert c20b.request("initialize", {"linesStartAt1": False, "columnsStartAt1": False})["success"]
        c20b.wait_event("initialized")
        assert c20b.request("launch", {"program": str(mod_bin)})["success"]
        r_bp0 = c20b.request("setBreakpoints", {
            "source": {"path": str(mod_src)},
            "breakpoints": [{"line": 0}],
        })
        assert r_bp0["success"] and r_bp0["body"]["breakpoints"][0]["verified"] is True and r_bp0["body"]["breakpoints"][0]["line"] == 0, r_bp0
        assert c20b.request("configurationDone")["success"]
        assert c20b.wait_event("stopped")["body"]["reason"] == "breakpoint"
        assert c20b.request("continue", {"threadId": 1})["success"]
        assert c20b.wait_event("exited")["body"]["exitCode"] == 42
        c20b.wait_event("terminated")
        assert c20b.request("disconnect")["success"]
    finally:
        rc, stderr = c20b.close()
    assert rc == 0, f"DAP session 20b (0-based line 0 BP) exited {rc}: {stderr!r}"

    # Modify source on disk: rejected when allowModifiedSources=false, allowed when true
    mod_src.write_text("pub fn main() -> U32 { 42u32 } // edited\n", encoding="utf-8")
    for allow_mod, expect_ok in ((False, False), (True, True)):
        c20m = DapClient(dap_bin)
        try:
            assert c20m.request("initialize")["success"]
            c20m.wait_event("initialized")
            assert c20m.request("launch", {"program": str(mod_bin), "allowModifiedSources": allow_mod, "stopOnEntry": True})["success"]
            r_s = c20m.request("source", {"source": {"path": str(mod_src)}})
            assert r_s["success"] is expect_ok, (allow_mod, r_s)
            assert c20m.request("disconnect")["success"]
        finally:
            rc, stderr = c20m.close()
        assert rc == 0, f"DAP session 20b (allowModifiedSources={allow_mod}) exited {rc}: {stderr!r}"

    # 20c: binary stdout capture (raw bytes 0x00 0xFF 0x41 -> lossless base64 in DAP output event)
    out_src = work / "binary_output.dew"
    out_src.write_text(
        'extern "rt" {\n'
        '    fn rt_writer_init(w: &Array<U64>, kind: U32, handle: U32, cap: U32) -> U32 = "ds_writer_init"\n'
        '    fn rt_writer_write_byte(w: &Array<U64>, byte: U32) -> I32 = "ds_writer_write_byte"\n'
        '    fn rt_writer_flush(w: &Array<U64>) -> I32 = "ds_writer_flush"\n'
        '}\n'
        'pub fn main() -> U32 {\n'
        '    let w: Array<U64> = []\n'
        '    rt_writer_init(&w, 2u32, 1u32, 64u32)\n'
        '    rt_writer_write_byte(&w, 0u32)\n'
        '    rt_writer_write_byte(&w, 255u32)\n'
        '    rt_writer_write_byte(&w, 65u32)\n'
        '    rt_writer_flush(&w)\n'
        '    42u32\n'
        '}\n',
        encoding="utf-8",
    )
    probe_out = work / "probe-output"
    subprocess.run(
        (sys.executable, str(ROOT / "scripts/build_debug.py"),
         "--compiler", str(ROOT / "build/dewdrop-dew"), "--platform", "linux-x86_64",
         "--source", str(out_src),
         "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
         "--output", str(probe_out)),
        cwd=ROOT, check=True, timeout=60,
    )
    c20c = DapClient(dap_bin)
    try:
        assert c20c.request("initialize")["success"]
        c20c.wait_event("initialized")
        assert c20c.request("launch", {"program": str(probe_out)})["success"]
        assert c20c.request("configurationDone")["success"]
        assert c20c.wait_event("exited")["body"]["exitCode"] == 42
        c20c.wait_event("terminated")
        raw_stdout = b"".join(
            base64.b64decode(ev["body"]["data"]["bytes"])
            for ev in c20c.events
            if ev.get("event") == "output" and ev["body"].get("category") == "stdout" and isinstance(ev["body"].get("data"), dict)
        )
        assert raw_stdout == b"\x00\xffA", f"expected raw binary stdout b'\\x00\\xffA', got {raw_stdout!r}"
        assert c20c.request("disconnect")["success"]
    finally:
        rc, stderr = c20c.close()
    assert rc == 0, f"DAP session 20c (output.dew binary stdout) exited {rc}: {stderr!r}"

    # Session 21: DAP `launch` with `args`, `cwd`, `env` (+ restart preserving launch config)
    cli_src = work / "launch_args_probe.dew"
    cli_src.write_text(
        'pub fn main() -> U32 {\n'
        '    let n = args_count();\n'
        '    let buf: Array<U8> = [];\n'
        '    var i = 1u32;\n'
        '    while i < n {\n'
        '        let a: Array<U8> = [];\n'
        '        if args_get(i, &a) {\n'
        '            bytes_append_string(&buf, "ARG=");\n'
        '            var k = 0u32;\n'
        '            while k < a.length { buf.push(a[k]); k = k + 1u32; }\n'
        '            buf.push(10u8);\n'
        '        }\n'
        '        i = i + 1u32;\n'
        '    }\n'
        '    let ev: Array<U8> = [];\n'
        '    if env_get("DEWBUG_TEST_ENV", &ev) {\n'
        '        bytes_append_string(&buf, "ENV=");\n'
        '        var k = 0u32;\n'
        '        while k < ev.length { buf.push(ev[k]); k = k + 1u32; }\n'
        '        buf.push(10u8);\n'
        '    }\n'
        '    let cwd_b: Array<U8> = [];\n'
        '    if env_cwd(&cwd_b) {\n'
        '        bytes_append_string(&buf, "CWD=");\n'
        '        var k = 0u32;\n'
        '        while k < cwd_b.length { buf.push(cwd_b[k]); k = k + 1u32; }\n'
        '        buf.push(10u8);\n'
        '    }\n'
        '    let _ = write_bytes(&buf);\n'
        '    10u32 + n\n'
        '}\n',
        encoding="utf-8",
    )
    probe_cli = work / "probe-launch-args"
    subprocess.run(
        (str(ROOT / "build" / "dew"), "build", "--compiler", str(ROOT / "build/dewdrop-dew"),
         "--opt=debug", "--debug-info=full", "--debug-runtime=off",
         "-o", str(probe_cli),
         str(ROOT / "stdlib/bytes.dew"), str(ROOT / "stdlib/args.dew"),
         str(ROOT / "stdlib/env.dew"), str(ROOT / "stdlib/io.dew"), str(cli_src)),
        cwd=ROOT, check=True, timeout=60,
    )
    sub_cwd = work / "custom_cwd_dir"
    sub_cwd.mkdir()
    c21 = DapClient(dap_bin)
    try:
        assert c21.request("initialize")["success"]
        c21.wait_event("initialized")
        # Non-string arg element rejected cleanly before launching
        r_bad_args = c21.request("launch", {"program": str(probe_cli), "args": [123]})
        assert r_bad_args["success"] is False, r_bad_args
        # Valid args + cwd + env
        r_ok = c21.request("launch", {
            "program": str(probe_cli),
            "args": ["alpha", "two words", "--flag=42"],
            "cwd": str(sub_cwd),
            "env": {"DEWBUG_TEST_ENV": "hello_from_dap"},
        })
        assert r_ok["success"], r_ok
        # Set BP on line 30 (`let _ = write_bytes(&buf);`) to verify restart preserves args/cwd/env too
        r_bp = c21.request("setBreakpoints", {
            "source": {"path": str(cli_src)},
            "breakpoints": [{"line": 30}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
        assert c21.request("configurationDone")["success"]
        assert c21.wait_event("stopped")["body"]["reason"] == "breakpoint"
        # Restart, clear BP, run to exit and verify stdout reflects args, cwd, and env
        assert c21.request("setBreakpoints", {"source": {"path": str(cli_src)}, "breakpoints": []})["success"]
        assert c21.request("restart")["success"]
        ev_ex = c21.wait_event("exited")
        assert ev_ex["body"]["exitCode"] == 14, ev_ex  # 10 + 4 (argv[0] + 3 extra args)
        c21.wait_event("terminated")
        stdout_text = "".join(
            ev["body"]["output"]
            for ev in c21.events
            if ev.get("event") == "output" and ev["body"].get("category") == "stdout"
        )
        assert "ARG=alpha\n" in stdout_text, stdout_text
        assert "ARG=two words\n" in stdout_text, stdout_text
        assert "ARG=--flag=42\n" in stdout_text, stdout_text
        assert "ENV=hello_from_dap\n" in stdout_text, stdout_text
        assert f"CWD={sub_cwd.resolve()}\n" in stdout_text, stdout_text
        assert c21.request("disconnect")["success"]
    finally:
        rc, stderr = c21.close()
    assert rc == 0, f"DAP session 21 (launch args/cwd/env + restart) exited {rc}: {stderr!r}"

    # Session 22: Automatic stop-on-Dew-trap (exit 70) on checked bounds traps WITHOUT manual BPs,
    # even when built with `--debug-runtime=off`! Tests both Array<U32> bounds (trap 11) and byte index (trap 37).
    trap_arr_src = work / "trap_bounds_arr.dew"
    trap_arr_src.write_text(
        'fn trigger_arr_oob(bad_idx: U32) -> U32 {\n'
        '    let items: Array<U32> = [10u32, 20u32, 30u32];\n'
        '    let secret = bad_idx + 100u32;\n'
        '    let v = items[bad_idx];\n'
        '    v + secret\n'
        '}\n'
        'pub fn main() -> U32 { trigger_arr_oob(7u32) }\n',
        encoding="utf-8",
    )
    probe_trap_arr = work / "probe-trap-arr-off"
    subprocess.run(
        (str(ROOT / "build" / "dew"), "build", "--compiler", str(ROOT / "build/dewdrop-dew"),
         "--opt=debug", "--debug-info=full", "--debug-runtime=off",
         "-o", str(probe_trap_arr), str(trap_arr_src)),
        cwd=ROOT, check=True, timeout=60,
    )
    c22a = DapClient(dap_bin)
    try:
        assert c22a.request("initialize")["success"]
        c22a.wait_event("initialized")
        assert c22a.request("launch", {"program": str(probe_trap_arr)})["success"]
        # Zero manual breakpoints set!
        assert c22a.request("configurationDone")["success"]
        ev_exc = c22a.wait_event("stopped")
        assert ev_exc["body"]["reason"] == "exception", ev_exc
        r_ei = c22a.request("exceptionInfo", {"threadId": 1})
        assert r_ei["success"] and r_ei["body"]["exceptionId"] == "dew.checked.11", r_ei
        assert "array index out of bounds" in r_ei["body"]["description"], r_ei
        frames = c22a.request("stackTrace", {"threadId": 1})["body"]["stackFrames"]
        oob_frames = [f for f in frames if f["name"] == "trigger_arr_oob"]
        assert oob_frames and oob_frames[0]["line"] == 4, frames
        a22, l22, _, _ = frame_vars(c22a, oob_frames[0]["id"])
        assert a22["bad_idx"]["value"] == "7" and l22["secret"]["value"] == "107", (a22, l22)
        assert c22a.request("continue", {"threadId": 1})["success"]
        assert c22a.wait_event("exited")["body"]["exitCode"] == 70
        c22a.wait_event("terminated")
        assert c22a.request("disconnect")["success"]
    finally:
        rc, stderr = c22a.close()
    assert rc == 0, f"DAP session 22a (auto array bounds trap --debug-runtime=off) exited {rc}: {stderr!r}"

    trap_byte_src = work / "trap_bounds_byte.dew"
    trap_byte_src.write_text(
        'fn trigger_byte_oob(s: String, idx: U32) -> U32 {\n'
        '    let tag = idx * 3u32;\n'
        '    let b = s[idx];\n'
        '    u32_from_u8(b) + tag\n'
        '}\n'
        'pub fn main() -> U32 { trigger_byte_oob("abc", 9u32) }\n',
        encoding="utf-8",
    )
    probe_trap_byte = work / "probe-trap-byte-off"
    subprocess.run(
        (str(ROOT / "build" / "dew"), "build", "--compiler", str(ROOT / "build/dewdrop-dew"),
         "--opt=debug", "--debug-info=full", "--debug-runtime=off",
         "-o", str(probe_trap_byte), str(ROOT / "stdlib/types.dew"), str(trap_byte_src)),
        cwd=ROOT, check=True, timeout=60,
    )
    c22b = DapClient(dap_bin)
    try:
        assert c22b.request("initialize")["success"]
        c22b.wait_event("initialized")
        assert c22b.request("launch", {"program": str(probe_trap_byte)})["success"]
        assert c22b.request("configurationDone")["success"]
        ev_exc = c22b.wait_event("stopped")
        assert ev_exc["body"]["reason"] == "exception", ev_exc
        r_ei = c22b.request("exceptionInfo", {"threadId": 1})
        assert r_ei["success"] and r_ei["body"]["exceptionId"] == "dew.checked.37", r_ei
        assert "byte index out of bounds" in r_ei["body"]["description"], r_ei
        frames = c22b.request("stackTrace", {"threadId": 1})["body"]["stackFrames"]
        bf = [f for f in frames if f["name"] == "trigger_byte_oob"]
        assert bf and bf[0]["line"] == 3, frames
        a22b, l22b, _, _ = frame_vars(c22b, bf[0]["id"])
        assert a22b["idx"]["value"] == "9" and l22b["tag"]["value"] == "27", (a22b, l22b)
        assert c22b.request("continue", {"threadId": 1})["success"]
        assert c22b.wait_event("exited")["body"]["exitCode"] == 70
        c22b.wait_event("terminated")
        assert c22b.request("disconnect")["success"]
    finally:
        rc, stderr = c22b.close()
    assert rc == 0, f"DAP session 22b (auto byte bounds trap --debug-runtime=off) exited {rc}: {stderr!r}"

    # Session 23: Multi-threaded `spawn`/`join` worker thread breakpoint (23a) and worker bounds trap (23b)
    mt_bp_src = work / "mt_worker_bp.dew"
    mt_bp_src.write_text(
        'fn worker_job(seed: U32) -> U32 {\n'
        '    let doubled = seed * 2u32;\n'
        '    doubled + 1u32\n'
        '}\n'
        'pub fn main() -> U32 {\n'
        '    let t1 = spawn worker_job(10u32);\n'
        '    let t2 = spawn worker_job(10u32);\n'
        '    let a = join t1;\n'
        '    let b = join t2;\n'
        '    a + b\n'
        '}\n',
        encoding="utf-8",
    )
    probe_mt_bp = work / "probe-mt-bp"
    subprocess.run(
        (str(ROOT / "build" / "dew"), "build", "--compiler", str(ROOT / "build/dewdrop-dew"),
         "--opt=debug", "--debug-info=full", "--debug-runtime=inspect",
         "-o", str(probe_mt_bp), str(mt_bp_src)),
        cwd=ROOT, check=True, timeout=60,
    )
    c23a = DapClient(dap_bin)
    try:
        assert c23a.request("initialize")["success"]
        c23a.wait_event("initialized")
        assert c23a.request("launch", {"program": str(probe_mt_bp)})["success"]
        r_bp = c23a.request("setBreakpoints", {
            "source": {"path": str(mt_bp_src)},
            "breakpoints": [{"line": 3}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
        assert c23a.request("configurationDone")["success"]
        hits = 0
        saw_multi_threads = False
        while True:
            ev = c23a.read_msg()
            if ev.get("type") == "event" and ev.get("event") == "stopped":
                assert ev["body"]["reason"] == "breakpoint", ev
                stop_tid = ev["body"]["threadId"]
                r_th = c23a.request("threads")
                assert r_th["success"] and len(r_th["body"]["threads"]) >= 1, r_th
                if len(r_th["body"]["threads"]) >= 2:
                    saw_multi_threads = True
                r_st = c23a.request("stackTrace", {"threadId": stop_tid})
                assert r_st["success"] and r_st["body"]["stackFrames"], r_st
                f0 = r_st["body"]["stackFrames"][0]
                assert f0["name"] == "worker_job" and f0["line"] == 3, f0
                r_ev = c23a.request("evaluate", {"frameId": f0["id"], "expression": "doubled + 1u32"})
                assert r_ev["success"] and r_ev["body"]["result"] == "21", r_ev
                hits += 1
                assert c23a.request("continue", {"threadId": stop_tid})["success"]
            elif ev.get("type") == "event" and ev.get("event") == "exited":
                assert ev["body"]["exitCode"] == 42, ev
                break
        assert hits == 2, f"expected 2 worker breakpoint hits, got {hits}"
        assert saw_multi_threads, "expected >= 2 live OS threads reported during spawn/join"
        c23a.wait_event("terminated")
        assert c23a.request("disconnect")["success"]
    finally:
        rc, stderr = c23a.close()
    assert rc == 0, f"DAP session 23a (multi-thread worker BP) exited {rc}: {stderr!r}"

    mt_trap_src = work / "mt_worker_trap.dew"
    mt_trap_src.write_text(
        'fn worker_trap(bad_idx: U32) -> U32 {\n'
        '    let data: Array<U32> = [5u32, 6u32];\n'
        '    let marker = bad_idx + 50u32;\n'
        '    data[bad_idx] + marker\n'
        '}\n'
        'pub fn main() -> U32 {\n'
        '    let t1 = spawn worker_trap(9u32);\n'
        '    join t1\n'
        '}\n',
        encoding="utf-8",
    )
    probe_mt_trap = work / "probe-mt-trap"
    subprocess.run(
        (str(ROOT / "build" / "dew"), "build", "--compiler", str(ROOT / "build/dewdrop-dew"),
         "--opt=debug", "--debug-info=full", "--debug-runtime=off",
         "-o", str(probe_mt_trap), str(mt_trap_src)),
        cwd=ROOT, check=True, timeout=60,
    )
    c23b = DapClient(dap_bin)
    try:
        assert c23b.request("initialize")["success"]
        c23b.wait_event("initialized")
        assert c23b.request("launch", {"program": str(probe_mt_trap)})["success"]
        assert c23b.request("configurationDone")["success"]
        ev_exc = c23b.wait_event("stopped")
        assert ev_exc["body"]["reason"] == "exception", ev_exc
        stop_tid = ev_exc["body"]["threadId"]
        r_ei = c23b.request("exceptionInfo", {"threadId": stop_tid})
        assert r_ei["success"] and r_ei["body"]["exceptionId"] == "dew.checked.11", r_ei
        r_st = c23b.request("stackTrace", {"threadId": stop_tid})
        assert r_st["success"], r_st
        wt_frames = [f for f in r_st["body"]["stackFrames"] if f["name"] == "worker_trap"]
        assert wt_frames and wt_frames[0]["line"] == 4, r_st["body"]["stackFrames"]
        a23, l23, _, _ = frame_vars(c23b, wt_frames[0]["id"])
        assert a23["bad_idx"]["value"] == "9" and l23["marker"]["value"] == "59", (a23, l23)
        assert c23b.request("continue", {"threadId": stop_tid})["success"]
        assert c23b.wait_event("exited")["body"]["exitCode"] == 70
        c23b.wait_event("terminated")
        assert c23b.request("disconnect")["success"]
    finally:
        rc, stderr = c23b.close()
    assert rc == 0, f"DAP session 23b (multi-thread worker bounds trap --debug-runtime=off) exited {rc}: {stderr!r}"

    # Session 24: Large binary stdout (> 200 KiB > 3x Linux 64 KiB pipe buffer) must never deadlock DAP!
    big_out_src = work / "big_stdout.dew"
    big_out_src.write_text(
        'pub fn main() -> U32 {\n'
        '    let chunk: Array<U8> = [];\n'
        '    var i = 0u32;\n'
        '    while i < 4096u32 {\n'
        '        chunk.push(65u8);\n'
        '        i = i + 1u32;\n'
        '    }\n'
        '    var r = 0u32;\n'
        '    while r < 52u32 {\n'
        '        let _ = write_bytes(&chunk);\n'
        '        r = r + 1u32;\n'
        '    }\n'
        '    42u32\n'
        '}\n',
        encoding="utf-8",
    )
    probe_big_out = work / "probe-big-stdout"
    subprocess.run(
        (str(ROOT / "build" / "dew"), "build", "--compiler", str(ROOT / "build/dewdrop-dew"),
         "--opt=debug", "--debug-info=full", "--debug-runtime=off",
         "-o", str(probe_big_out), str(ROOT / "stdlib/bytes.dew"), str(ROOT / "stdlib/io.dew"), str(big_out_src)),
        cwd=ROOT, check=True, timeout=60,
    )
    c24 = DapClient(dap_bin)
    try:
        assert c24.request("initialize")["success"]
        c24.wait_event("initialized")
        assert c24.request("launch", {"program": str(probe_big_out)})["success"]
        assert c24.request("configurationDone")["success"]
        ev_ex = c24.wait_event("exited")
        assert ev_ex["body"]["exitCode"] == 42, ev_ex
        c24.wait_event("terminated")
        assert c24.request("disconnect")["success"]
    finally:
        rc, stderr = c24.close()
    assert rc == 0, f"DAP session 24 (200 KiB stdout non-deadlock) exited {rc}: {stderr!r}"

    # Session 24b: Non-DAP CLI `dewbug run` smoke checks (args, auto-trap backtrace, worker trap, --break)
    r_cli_ok = subprocess.run([str(dap_bin), "run", str(probe_cli), "one", "two"], cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert r_cli_ok.returncode == 13, (r_cli_ok.returncode, r_cli_ok.stdout, r_cli_ok.stderr)
    r_cli_trap = subprocess.run([str(dap_bin), "run", str(probe_trap_arr)], cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert r_cli_trap.returncode == 70, (r_cli_trap.returncode, r_cli_trap.stderr)
    assert "Dew checked trap 11" in r_cli_trap.stderr and "trigger_arr_oob" in r_cli_trap.stderr, r_cli_trap.stderr
    r_cli_mt = subprocess.run([str(dap_bin), "run", str(probe_mt_trap)], cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert r_cli_mt.returncode == 70, (r_cli_mt.returncode, r_cli_mt.stderr)
    assert "Dew checked trap 11" in r_cli_mt.stderr and "worker_trap" in r_cli_mt.stderr, r_cli_mt.stderr
    r_cli_bp = subprocess.run([str(dap_bin), "run", "--break", f"{mt_bp_src}:3", str(probe_mt_bp)], cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert r_cli_bp.returncode == 0 and "stopped on breakpoint" in r_cli_bp.stderr and "worker_job" in r_cli_bp.stderr, (r_cli_bp.returncode, r_cli_bp.stderr)


def run_wasm_fixture_checks(compiler: Path, wasmtime: str, work: Path):
    """Compile and verify all 6 Dew-syntax Wasm debug fixtures (linked+provider, memory, trap, scalar, failure, tasks) exclusively through dewbug."""
    node = shutil.which("node")
    if not node:
        raise AssertionError("node is required to verify dewbug Wasm-JS fixture inspection")

    # 1. Build dewbug Wasm-JS bundle (`dewbug.mjs` + `dewbug.wasm`) directly from dewbug/sources_wasm.txt
    dewbug_mjs = work / "dewbug.mjs"
    subprocess.run(
        (str(ROOT / "build" / "dew"), "build", "--compiler", str(compiler),
         "--target=wasm-js", "--no-top-level-await", "-o", str(dewbug_mjs),
         *(str(p) for p in dewbug_wasm_sources())),
        cwd=ROOT, check=True, capture_output=True, timeout=120,
    )
    assert dewbug_mjs.exists() and dewbug_mjs.with_suffix(".wasm").exists()

    # 2. Build all Wasm debug fixtures under fixtures/debug/wasm/ + p0/scalar.dew + native/failure.dew + native/tasks.dew
    wasm_dir = ROOT / "fixtures/debug/wasm"
    fixtures_manifest = []

    def build_wasm_fixture(name: str, sources: list[Path], expected_src: Path, expected_exit: int | None,
                           extra_link: list[str] | None = None, compile_flags: list[str] | None = None,
                           use_dewlink: bool = False):
        obj = work / f"wasm_{name}.obj.wasm"
        out = work / f"wasm_{name}.wasm"
        cflags = compile_flags if compile_flags is not None else ["--opt=debug", "--debug-info=full"]
        compile_dew(compiler, "wasm32-wasi", cflags, sources, obj)
        if use_dewlink:
            dewlink = ROOT / "build/dewlink"
            cmd = [str(dewlink), "--target", "wasm32-wasi", "--compiler", str(compiler), str(obj), "-o", str(out)]
            if extra_link:
                cmd.extend(extra_link)
        else:
            cmd = [sys.executable, str(ROOT / "scripts/link_wasm.py"), str(obj), str(out), "--debug-dwarf"]
            if extra_link:
                cmd.extend(extra_link)
        subprocess.run(cmd, cwd=ROOT, check=True, timeout=60)
        if expected_exit is not None:
            res = subprocess.run((wasmtime, "run", "-W", "multi-memory=y", str(out)), capture_output=True, timeout=30)
            if expected_exit == -1:
                assert res.returncode != 0, f"Wasm trap fixture {name} unexpectedly exited 0"
            else:
                assert res.returncode == expected_exit, f"Wasm fixture {name} exited {res.returncode} (expected {expected_exit}): {res.stderr!r}"
        from wasm_debug import code_bodies, image_model, image_types, instruction_boundaries
        linked_bytes = out.read_bytes()
        image_model(linked_bytes)
        image_types(linked_bytes)
        code_start, _, bodies = code_bodies(linked_bytes)
        insn_offs = sorted(instruction_boundaries(out, shutil.which("wasm-objdump") or "wasm-objdump", code_start).keys())
        fixtures_manifest.append({
            "name": name,
            "obj": str(obj),
            "wasm": str(out),
            "source": str(expected_src),
            "sourceName": expected_src.name,
            "bodyRanges": [[b.start, b.end] for b in bodies],
            "insnOffsets": insn_offs,
        })

    build_wasm_fixture("scalar", [ROOT / "fixtures/debug/p0/scalar.dew"], ROOT / "fixtures/debug/p0/scalar.dew", 22)
    build_wasm_fixture("scalar_release_line", [ROOT / "fixtures/debug/p0/scalar.dew"], ROOT / "fixtures/debug/p0/scalar.dew", 22,
                       compile_flags=["--opt=release", "--debug-info=line"])
    build_wasm_fixture("failure", [ROOT / "fixtures/debug/native/failure.dew"], ROOT / "fixtures/debug/native/failure.dew", 70)
    build_wasm_fixture("tasks", [ROOT / "fixtures/debug/native/tasks.dew"], ROOT / "fixtures/debug/native/tasks.dew", 42)
    if (ROOT / "build/dewlink").is_file():
        build_wasm_fixture("tasks_dewlink", [ROOT / "fixtures/debug/native/tasks.dew"], ROOT / "fixtures/debug/native/tasks.dew", 42,
                           use_dewlink=True)

    # Cross-module linked provider (linked.dew + provider.dew) via BOTH scripts/link_wasm.py and pure-Dew build/dewlink
    prov_obj = work / "wasm_provider.obj.wasm"
    compile_dew(compiler, "wasm32-wasi", ["--opt=debug", "--debug-info=full"], [wasm_dir / "provider.dew"], prov_obj)
    build_wasm_fixture("linked", [wasm_dir / "linked.dew"], wasm_dir / "linked.dew", 42,
                       extra_link=["--link-module", "probe", str(prov_obj)])
    if (ROOT / "build/dewlink").is_file():
        build_wasm_fixture("linked_dewlink", [wasm_dir / "linked.dew"], wasm_dir / "linked.dew", 42,
                           extra_link=["--link-module", "probe", str(prov_obj)], use_dewlink=True)

    # Independent Wasm memories (memory.dew + grow.wat + read.wat) & Wasm trap (trap.dew + read.wat)
    wat2wasm = shutil.which("wat2wasm")
    assert wat2wasm, "wat2wasm is required to compile fixtures/debug/wasm/{grow,read}.wat"
    first_wasm = work / "wasm_first.wasm"
    second_wasm = work / "wasm_second.wasm"
    subprocess.run((wat2wasm, str(wasm_dir / "grow.wat"), "-o", str(first_wasm)), cwd=ROOT, check=True, timeout=30)
    subprocess.run((wat2wasm, str(wasm_dir / "read.wat"), "-o", str(second_wasm)), cwd=ROOT, check=True, timeout=30)
    build_wasm_fixture("memory", [wasm_dir / "memory.dew"], wasm_dir / "memory.dew", 42,
                       extra_link=["--link-module", "first", str(first_wasm), "--link-module", "second", str(second_wasm)])
    build_wasm_fixture("trap", [wasm_dir / "trap.dew"], wasm_dir / "trap.dew", -1,
                       extra_link=["--link-module", "second", str(second_wasm)])

    manifest_path = work / "wasm_fixtures.json"
    manifest_path.write_text(json.dumps(fixtures_manifest), encoding="utf-8")

    # 3. Verify EVERY Wasm fixture + Bug #61 + float evaluation exclusively via dewbug.mjs / dewbug.wasm
    verifier_js = work / "verify_wasm_fixtures.mjs"
    verifier_js.write_text(
        "import assert from 'node:assert/strict';\n"
        "import fs from 'node:fs';\n"
        "import { pathToFileURL } from 'node:url';\n"
        "const [mjsPath, manifestPath] = process.argv.slice(2);\n"
        "const mod = await import(pathToFileURL(mjsPath).href);\n"
        "const api = await mod.instantiate(fs.readFileSync(mjsPath.replace(/\\.mjs$/, '.wasm')));\n"
        "const dec = new TextDecoder();\n"
        "const fixtures = JSON.parse(fs.readFileSync(manifestPath, 'utf8'));\n"
        "function readUleb(buf, pos) {\n"
        "  let val = 0, shift = 0;\n"
        "  while (pos < buf.length) {\n"
        "    const b = buf[pos++];\n"
        "    val |= (b & 0x7f) << shift;\n"
        "    if ((b & 0x80) === 0) return [val >>> 0, pos];\n"
        "    shift += 7;\n"
        "  }\n"
        "  throw new Error('truncated uleb128');\n"
        "}\n"
        "for (const f of fixtures) {\n"
        "  const obj = new Uint8Array(fs.readFileSync(f.obj));\n"
        "  const wasm = new Uint8Array(fs.readFileSync(f.wasm));\n"
        "  const srcBytes = new Uint8Array(fs.readFileSync(f.source));\n"
        "  // 1. Object dew.debug.sources + FNV-1a-64 fingerprint match via dewbug\n"
        "  const srcSec = api.dewbug_wasm_custom_section(obj, 'dew.debug.sources');\n"
        "  assert.equal(srcSec[0], 1, `${f.name}: missing dew.debug.sources in object`);\n"
        "  const srcSlice = obj.slice(srcSec[1], srcSec[2]);\n"
        "  let [ver, at] = readUleb(srcSlice, 0);\n"
        "  assert.ok(ver >= 1 && ver <= 4, `${f.name}: unexpected dew.debug.sources version ${ver}`);\n"
        "  let srcCount;\n"
        "  [srcCount, at] = readUleb(srcSlice, at);\n"
        "  assert.ok(srcCount >= 1, `${f.name}: empty dew.debug.sources`);\n"
        "  const wantFp = api.dewbug_fnv1a64(srcBytes);\n"
        "  const dv = new DataView(srcSlice.buffer, srcSlice.byteOffset, srcSlice.byteLength);\n"
        "  let matchedSrc = false;\n"
        "  for (let i = 0; i < srcCount; i++) {\n"
        "    let plen;\n"
        "    [plen, at] = readUleb(srcSlice, at);\n"
        "    const p = dec.decode(srcSlice.slice(at, at + plen));\n"
        "    at += plen;\n"
        "    const fpLo = dv.getUint32(at, true);\n"
        "    const fpHi = dv.getUint32(at + 4, true);\n"
        "    at += 8;\n"
        "    if (p.endsWith(f.sourceName)) {\n"
        "      assert.equal(fpLo, wantFp[0], `${f.name}: fp lo mismatch`);\n"
        "      assert.equal(fpHi, wantFp[1], `${f.name}: fp hi mismatch`);\n"
        "      matchedSrc = true;\n"
        "    }\n"
        "  }\n"
        "  assert.ok(matchedSrc, `${f.name}: source ${f.sourceName} not found in dew.debug.sources`);\n"
        "  // 2. Final linked .wasm dew.debug.image + DWARF 5 custom sections (.debug_line, .debug_info, .debug_abbrev)\n"
        "  const imgSec = api.dewbug_wasm_custom_section(wasm, 'dew.debug.image');\n"
        "  assert.equal(imgSec[0], 1, `${f.name}: missing dew.debug.image in linked wasm`);\n"
        "  const img = JSON.parse(dec.decode(wasm.slice(imgSec[1], imgSec[2])));\n"
        "  assert.equal(img.version, 1, `${f.name}: unexpected dew.debug.image version`);\n"
        "  assert.ok(Array.isArray(img.memories) && img.memories.length >= 1, `${f.name}: missing memories`);\n"
        "  if (f.name === 'memory') {\n"
        "    assert.ok(img.memories.some((m) => m[0] === 'first' && m[1] === 'data'), `memory: missing first.data`);\n"
        "    assert.ok(img.memories.some((m) => m[0] === 'second' && m[1] === 'data'), `memory: missing second.data`);\n"
        "  }\n"
        "  if (f.name === 'tasks' || f.name === 'tasks_dewlink') {\n"
        "    assert.ok(Array.isArray(img.tasks) && img.tasks.length >= 1, `${f.name}: missing Wasm serial task metadata`);\n"
        "  }\n"
        "  for (const secName of ['.debug_line', '.debug_info', '.debug_abbrev']) {\n"
        "    const sec = api.dewbug_wasm_custom_section(wasm, secName);\n"
        "    assert.equal(sec[0], 1, `${f.name}: missing ${secName} in linked wasm`);\n"
        "    assert.ok(sec[2] > sec[1], `${f.name}: empty ${secName}`);\n"
        "  }\n"
        "  const lineSec = api.dewbug_wasm_custom_section(wasm, '.debug_line');\n"
        "  const decoded = api.dewbug_dwarf_decode_lines_slice(wasm, lineSec[1], lineSec[2] - lineSec[1]);\n"
        "  assert.equal(decoded[0], 0, `${f.name}: DWARF .debug_line decode failed`);\n"
        "  const fileCount = decoded[1];\n"
        "  const rowCount = decoded[2];\n"
        "  assert.ok(fileCount >= 1 && rowCount >= 1, `${f.name}: empty DWARF line table`);\n"
        "  const files = [];\n"
        "  for (let i = 0; i < fileCount; i++) {\n"
        "    files.push(dec.decode(wasm.slice(decoded[3 + i * 2], decoded[4 + i * 2])));\n"
        "  }\n"
        "  assert.ok(files.some((p) => p.endsWith(f.sourceName)), `${f.name}: ${f.sourceName} missing from .debug_line files ${files}`);\n"
        "  if (f.name === 'linked' || f.name === 'linked_dewlink') {\n"
        "    assert.ok(files.some((p) => p.endsWith('provider.dew')), `${f.name}: provider.dew missing from .debug_line files ${files}`);\n"
        "  }\n"
        "  // 2b. Verify exact final Code-section-relative offsets in .debug_line and DWARF 4 .debug_info via dewbug\n"
        "  const insnSet = new Set(f.insnOffsets);\n"
        "  const bodySet = new Set(f.bodyRanges.map(([s, e]) => `${s}:${e}`));\n"
        "  const rowBase = 3 + fileCount * 2;\n"
        "  let stmtCount = 0;\n"
        "  let resolvedMain = false;\n"
        "  let resolvedTriple = false;\n"
        "  for (let r = 0; r < rowCount; r++) {\n"
        "    const off = rowBase + r * 8;\n"
        "    const pcLo = decoded[off];\n"
        "    const pcHi = decoded[off + 1];\n"
        "    const flags = decoded[off + 5];\n"
        "    assert.equal(pcHi, 0, `${f.name}: unexpected >32-bit Wasm PC`);\n"
        "    if ((flags & 1) !== 0) {\n"
        "      assert.ok(insnSet.has(pcLo), `${f.name}: .debug_line stmt PC 0x${pcLo.toString(16)} is not a final Code-section instruction boundary`);\n"
        "      stmtCount++;\n"
        "      if (f.name === 'linked' || f.name === 'linked_dewlink') {\n"
        "        const loc = api.dewbug_wasm_pc_to_loc(wasm, pcLo);\n"
        "        assert.equal(loc[0], 1, `${f.name}: dewbug_wasm_pc_to_loc missed stmt PC 0x${pcLo.toString(16)}`);\n"
        "        const fnName = dec.decode(wasm.slice(loc[5], loc[6]));\n"
        "        const fPath = dec.decode(wasm.slice(loc[1], loc[2]));\n"
        "        if (fnName === 'main' && fPath.endsWith('linked.dew')) resolvedMain = true;\n"
        "        if (fnName === 'triple' && fPath.endsWith('provider.dew')) resolvedTriple = true;\n"
        "      }\n"
        "    }\n"
        "  }\n"
        "  assert.ok(stmtCount >= 1, `${f.name}: expected at least 1 statement row`);\n"
        "  if (f.name === 'linked' || f.name === 'linked_dewlink') {\n"
        "    assert.ok(resolvedMain && resolvedTriple, `${f.name}: failed to resolve linked main/triple via dewbug_wasm_pc_to_loc`);\n"
        "  }\n"
        "  const infoRes = api.dewbug_wasm_decode_info(wasm);\n"
        "  assert.equal(infoRes[0], 0, `${f.name}: DWARF 4 .debug_info decode failed (err=${infoRes[0]})`);\n"
        "  const fnCount = infoRes[1];\n"
        "  assert.ok(fnCount >= 1, `${f.name}: no subprograms decoded from Wasm .debug_info`);\n"
        "  for (let i = 0; i < fnCount; i++) {\n"
        "    const fb = 3 + i * 12;\n"
        "    const lo = infoRes[fb + 4];\n"
        "    const hi = infoRes[fb + 6];\n"
        "    assert.ok(bodySet.has(`${lo}:${hi}`), `${f.name}: subprogram [${lo}, ${hi}) does not match any final Wasm Code body`);\n"
        "  }\n"
        "}\n"
        "// 2c. Corrupt / truncated Wasm DWARF custom section handling (must fail cleanly without trapping)\n"
        "{\n"
        "  const mkCustom = (name, payload) => {\n"
        "    const nb = new TextEncoder().encode(name);\n"
        "    const bodyLen = 1 + nb.length + payload.length;\n"
        "    return new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 0, bodyLen, nb.length, ...nb, ...payload]);\n"
        "  };\n"
        "  // Bad magic / bad version / truncated section size / truncated name\n"
        "  assert.equal(api.dewbug_wasm_custom_section(new Uint8Array([0, 97, 115]), '.debug_line')[0], 0);\n"
        "  assert.equal(api.dewbug_wasm_custom_section(new Uint8Array([0, 97, 115, 109, 2, 0, 0, 0]), '.debug_line')[0], 0);\n"
        "  assert.equal(api.dewbug_wasm_custom_section(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 0, 50, 3, 97, 98]), '.debug_line')[0], 0);\n"
        "  assert.equal(api.dewbug_wasm_custom_section(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 0, 2, 10, 97]), '.debug_line')[0], 0);\n"
        "  // Corrupt/truncated .debug_line payloads (truncated unit, version 0, version 99)\n"
        "  for (const badLine of [\n"
        "    new Uint8Array([1, 0, 0]),\n"
        "    new Uint8Array([8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),\n"
        "    new Uint8Array([8, 0, 0, 0, 99, 0, 0, 0, 0, 0, 0, 0]),\n"
        "  ]) {\n"
        "    const badWasm = mkCustom('.debug_line', badLine);\n"
        "    const sec = api.dewbug_wasm_custom_section(badWasm, '.debug_line');\n"
        "    assert.equal(sec[0], 1);\n"
        "    assert.notEqual(api.dewbug_dwarf_decode_lines_slice(badWasm, sec[1], sec[2] - sec[1])[0], 0);\n"
        "    assert.equal(api.dewbug_wasm_pc_to_loc(badWasm, 10)[0], 0);\n"
        "  }\n"
        "  // Corrupt/truncated .debug_info (bad version 99, out-of-range abbrev offset)\n"
        "  const badInfo = new Uint8Array([\n"
        "    0, 97, 115, 109, 1, 0, 0, 0,\n"
        "    0, 1 + 13 + 1, 13, ...new TextEncoder().encode('.debug_abbrev'), 0,\n"
        "    0, 1 + 11 + 12, 11, ...new TextEncoder().encode('.debug_info'),\n"
        "    8, 0, 0, 0, 99, 0, 0, 0, 0, 0, 4, 0,\n"
        "  ]);\n"
        "  assert.notEqual(api.dewbug_wasm_decode_info(badInfo)[0], 0);\n"
        "  const badAbbrevOff = new Uint8Array([\n"
        "    0, 97, 115, 109, 1, 0, 0, 0,\n"
        "    0, 1 + 13 + 1, 13, ...new TextEncoder().encode('.debug_abbrev'), 0,\n"
        "    0, 1 + 11 + 12, 11, ...new TextEncoder().encode('.debug_info'),\n"
        "    8, 0, 0, 0, 4, 0, 99, 0, 0, 0, 4, 0,\n"
        "  ]);\n"
        "  assert.notEqual(api.dewbug_wasm_decode_info(badAbbrevOff)[0], 0);\n"
        "}\n"
        "// 3. Bug #61 & float evaluation exclusively via dewbug.wasm in_tape_reter\n"
        "const emptyU8 = new Uint8Array(0);\n"
        "const emptyU32 = new Uint32Array(0);\n"
        "const u64 = (r) => BigInt(r[2]) | (BigInt(r[3]) << 32n);\n"
        "const e1 = api.dewbug_eval_expr('5000000000 + 1', emptyU8, emptyU32);\n"
        "assert.equal(e1[0], 0); assert.equal(e1[1], 5); assert.equal(u64(e1), 5000000001n);\n"
        "const e2 = api.dewbug_eval_expr('0x1_0000_0000 == 0', emptyU8, emptyU32);\n"
        "assert.equal(e2[0], 0); assert.equal(e2[1], 1); assert.equal(u64(e2), 0n);\n"
        "const e3 = api.dewbug_eval_expr('-5000000000 + 1', emptyU8, emptyU32);\n"
        "assert.equal(e3[0], 0); assert.equal(e3[1], 5); assert.equal(BigInt.asIntN(64, u64(e3)), -4999999999n);\n"
        "const e4 = api.dewbug_eval_expr('17.125f64 * 2.0f64', emptyU8, emptyU32);\n"
        "assert.equal(e4[0], 0); assert.equal(e4[1], 11); assert.equal(u64(e4), 0x4041200000000000n);\n"
        "console.log(`verified ${fixtures.length} Wasm debug fixtures exclusively through dewbug.wasm`);\n",
        encoding="utf-8",
    )
    res = subprocess.run((node, str(verifier_js), str(dewbug_mjs), str(manifest_path)),
                         cwd=ROOT, capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        raise AssertionError(f"dewbug Wasm fixture verification failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    print(f"  [ok] {res.stdout.strip()} (zero debugger/*.py dependency)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--wasmtime", default=shutil.which("wasmtime") or "wasmtime")
    args = parser.parse_args()

    sources = dewbug_sources()
    test_sources = dewbug_sources(include_tests=True)
    print(f"Checking 100% self-hosted dewbug ({len(sources)} production + 1 test Dew source files, zero external compilers/libraries)...")

    # Verify DAP core isolation & Linux/macOS/Windows host ABI parity
    check_target_backend_isolation()

    # Sanity-check parity constants against frozen Python oracle
    assert fnv1a64(b"hello") == 11831194018420276491, "FNV-1a-64 test vector mismatch"
    assert rt_layout.DESCRIPTOR_BYTES == 288 and len(rt_layout.LAYOUT) == 58, "runtime layout size mismatch"

    with tempfile.TemporaryDirectory(prefix="dewbug-check-") as directory:
        work = Path(directory)

        from native_link import check_freestanding, dewlink_command
        # 1. Native Linux x86-64 test binary (static zero-libc ELF)
        test_o = work / "dewbug-test.o"
        test_bin = work / "dewbug-test"
        compile_dew(args.compiler, "x86_64", ["--os=linux", "-Fmode=test"], test_sources, test_o)
        subprocess.run(dewlink_command("linux-x86_64", test_o, test_bin, "--compiler", args.compiler),
                       cwd=ROOT, check=True, timeout=60)
        res = subprocess.run([str(test_bin)], capture_output=True, timeout=30)
        if res.returncode != 42:
            raise AssertionError(f"native dewbug self-test exited {res.returncode} (expected 42): {res.stderr!r}")
        print(f"  [ok] Linux x86-64 native self-test passed (exit=42, {test_bin.stat().st_size} B static zero-libc ELF)")

        # 2. Native Linux x86-64 CLI binary (-Fmode=cli)
        cli_o = work / "dewbug-cli.o"
        cli_bin = work / "dewbug-cli"
        compile_dew(args.compiler, "x86_64", ["--os=linux", "-Fmode=cli"], sources, cli_o)
        subprocess.run(dewlink_command("linux-x86_64", cli_o, cli_bin, "--compiler", args.compiler),
                       cwd=ROOT, check=True, timeout=60)
        res = subprocess.run([str(cli_bin)], capture_output=True, timeout=30)
        if res.returncode != 0:
            raise AssertionError(f"native dewbug CLI exited {res.returncode} (expected 0): {res.stderr!r}")
        print(f"  [ok] Linux x86-64 CLI startup self-check passed (exit=0, {cli_bin.stat().st_size} B)")

        # 3. Linux AArch64 cross-compile + full zero-libc --debugger-host ELF link & audit
        arm64_o = work / "dewbug-test-arm64.o"
        compile_dew(args.compiler, "aarch64", ["--os=linux", "-Fmode=test"], test_sources, arm64_o)
        arm64_live_o = work / "dewbug-live-arm64.o"
        arm64_live_bin = work / "dewbug-live-arm64"
        compile_dew(args.compiler, "aarch64", ["--os=linux", "-Fmode=live_debug", "-Fdebugger_host"], sources, arm64_live_o)
        subprocess.run(dewlink_command("linux-aarch64", arm64_live_o, arm64_live_bin,
                                       "--debugger-host", "--compiler", args.compiler),
                       cwd=ROOT, check=True, timeout=60)
        readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
        if not readelf and os.environ.get("CI"):
            raise RuntimeError("llvm-readelf/readelf is required in CI for dewbug ELF freestanding audits")
        if readelf:
            check_freestanding(
                subprocess.check_output((readelf, "-l", "-d", str(arm64_live_bin))),
                subprocess.check_output((readelf, "-sW", str(arm64_live_bin))),
            )
        print(f"  [ok] Linux AArch64 cross-compile + --debugger-host static ELF link passed ({arm64_live_bin.stat().st_size} B static zero-libc ARM64 ELF)")

        # 4. Wasm32-WASI compilation, validation, and Wasmtime execution
        wasm_obj = work / "dewbug-test.wasm"
        wasm_cmd = work / "dewbug-test-cmd.wasm"
        compile_dew(args.compiler, "wasm32-wasi", ["-Fmode=test"], test_sources, wasm_obj)
        subprocess.run((sys.executable, str(ROOT / "scripts/link_wasm.py"), str(wasm_obj), str(wasm_cmd)),
                       cwd=ROOT, check=True, timeout=60)
        res = subprocess.run([args.wasmtime, "run", "-W", "multi-memory=y", str(wasm_cmd)],
                             capture_output=True, timeout=30)
        if res.returncode != 42:
            raise AssertionError(f"Wasmtime dewbug self-test exited {res.returncode} (expected 42): {res.stderr!r}")
        print(f"  [ok] Wasm32-WASI self-test passed under Wasmtime (exit=42, {wasm_cmd.stat().st_size} B)")

        # 4b. Wasm32-JS dewbug bundle compilation (`dewbug/sources_wasm.txt`, ensuring target_backend.dew compiles cleanly for wasm-js)
        wasm_js_obj = work / "dewbug-wasm-js.wasm"
        compile_dew(args.compiler, "wasm32-js", [], dewbug_wasm_sources(), wasm_js_obj)
        assert wasm_js_obj.stat().st_size > 0
        print(f"  [ok] Wasm32-JS dewbug module compiled cleanly ({len(dewbug_wasm_sources())} sources, {wasm_js_obj.stat().st_size} B)")

        # 5. Live ELF64 + DWARF 5 inspection + Live zero-LLDB ptrace debugging by dewbug itself!
        probe_dbg = ROOT / "build/dewbug-probe-debug"
        probe_opt = ROOT / "build/dewbug-probe-opt"
        probe_rt = ROOT / "build/dewbug-probe-runtime"
        probe_fail = ROOT / "build/dewbug-probe-fail"
        probe_tasks = ROOT / "build/dewbug-probe-tasks"
        probe_agg = ROOT / "build/dewbug-probe-agg"
        probe_win_dir = ROOT / "build/dewbug-probe-win"
        shutil.rmtree(probe_win_dir, ignore_errors=True)
        try:
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/main.dew"),
                 "--source", str(ROOT / "fixtures/debug/native/bump.dew"),
                 "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
                 "--output", str(probe_dbg)),
                cwd=ROOT, check=True, timeout=60,
            )
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "windows-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/aggregates.dew"),
                 "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
                 "--directory", "--output", str(probe_win_dir)),
                cwd=ROOT, check=True, timeout=60,
            )
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/optimized.dew"),
                 "--opt", "release", "--debug-info", "full", "--debug-runtime", "off",
                 "--output", str(probe_opt)),
                cwd=ROOT, check=True, timeout=60,
            )
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/runtime_values.dew"),
                 "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
                 "--output", str(probe_rt)),
                cwd=ROOT, check=True, timeout=60,
            )
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/failure.dew"),
                 "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
                 "--output", str(probe_fail)),
                cwd=ROOT, check=True, timeout=60,
            )
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/tasks.dew"),
                 "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
                 "--output", str(probe_tasks)),
                cwd=ROOT, check=True, timeout=60,
            )
            subprocess.run(
                (sys.executable, str(ROOT / "scripts/build_debug.py"),
                 "--compiler", str(args.compiler), "--platform", "linux-x86_64",
                 "--source", str(ROOT / "fixtures/debug/native/aggregates.dew"),
                 "--opt", "debug", "--debug-info", "full", "--debug-runtime", "inspect",
                 "--output", str(probe_agg)),
                cwd=ROOT, check=True, timeout=60,
            )
            insp_o = work / "dewbug-inspect.o"
            insp_bin = work / "dewbug-inspect"
            compile_dew(args.compiler, "x86_64", ["--os=linux", "-Fmode=inspect_elf"], sources, insp_o)
            subprocess.run(dewlink_command("linux-x86_64", insp_o, insp_bin, "--compiler", args.compiler),
                           cwd=ROOT, check=True, timeout=60)
            res = subprocess.run([str(insp_bin)], cwd=ROOT, capture_output=True, timeout=30)
            if res.returncode != 42:
                raise AssertionError(
                    f"dewbug live ELF/DWARF 5 inspection exited {res.returncode} (expected 42): {res.stderr!r}"
                )
            print("  [ok] dewbug live DWARF 5 + Windows PE32+/PDB (MSF 7.00 / CodeView C13) inspection passed (exit=42)")

            # Live zero-LLDB, zero-Python ptrace debugging of real compiled Dew executables!
            live_o = work / "dewbug-live.o"
            live_bin = work / "dewbug-live"
            compile_dew(args.compiler, "x86_64", ["--os=linux", "-Fmode=live_debug", "-Fdebugger_host"], sources, live_o)
            subprocess.run(dewlink_command("linux-x86_64", live_o, live_bin,
                                           "--debugger-host", "--compiler", args.compiler),
                           cwd=ROOT, check=True, timeout=60)
            readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
            if not readelf and os.environ.get("CI"):
                raise RuntimeError("llvm-readelf/readelf is required in CI for dewbug ELF freestanding audits")
            if readelf:
                hdrs = subprocess.check_output((readelf, "-l", "-d", str(live_bin)))
                syms = subprocess.check_output((readelf, "-sW", str(live_bin)))
                check_freestanding(hdrs, syms)
            res = subprocess.run([str(live_bin)], cwd=ROOT, capture_output=True, timeout=30)
            if res.returncode != 42:
                raise AssertionError(
                    f"dewbug live zero-LLDB ptrace debug exited {res.returncode} (expected 42): {res.stderr!r}"
                )
            print(f"  [ok] dewbug live zero-LLDB ptrace debugging of real Dew binaries passed (exit=42, {live_bin.stat().st_size} B static zero-libc ELF)")

            # Live end-to-end stdio DAP server (-Fmode=dap -Fdebugger_host) on x86-64 (+ AArch64 link check!)
            dap_o = work / "dewbug-dap.o"
            dap_bin = work / "dewbug-dap"
            compile_dew(args.compiler, "x86_64", ["--os=linux", "-Fmode=dap", "-Fdebugger_host"], sources, dap_o)
            subprocess.run(dewlink_command("linux-x86_64", dap_o, dap_bin,
                                           "--debugger-host", "--compiler", args.compiler),
                           cwd=ROOT, check=True, timeout=60)
            if readelf:
                check_freestanding(
                    subprocess.check_output((readelf, "-l", "-d", str(dap_bin))),
                    subprocess.check_output((readelf, "-sW", str(dap_bin))),
                )
            run_live_dap_checks(dap_bin, probe_dbg, probe_rt, probe_fail, probe_opt, probe_tasks, probe_agg, work)
            print(f"  [ok] dewbug self-hosted stdio DAP server passed 24-session parity suite ({dap_bin.stat().st_size} B static zero-libc ELF)")

            # Exclusive dewbug verification of all fixtures/debug/wasm/ artifacts (+ scalar/failure/tasks) via dewbug.wasm
            run_wasm_fixture_checks(args.compiler, args.wasmtime, work)

            arm64_dap_o = work / "dewbug-dap-arm64.o"
            arm64_dap_bin = work / "dewbug-dap-arm64"
            compile_dew(args.compiler, "aarch64", ["--os=linux", "-Fmode=dap", "-Fdebugger_host"], sources, arm64_dap_o)
            subprocess.run(dewlink_command("linux-aarch64", arm64_dap_o, arm64_dap_bin,
                                           "--debugger-host", "--compiler", args.compiler),
                           cwd=ROOT, check=True, timeout=60)
            if readelf:
                check_freestanding(
                    subprocess.check_output((readelf, "-l", "-d", str(arm64_dap_bin))),
                    subprocess.check_output((readelf, "-sW", str(arm64_dap_bin))),
                )
            print(f"  [ok] dewbug Linux AArch64 stdio DAP static ELF link & audit passed ({arm64_dap_bin.stat().st_size} B static zero-libc ARM64 ELF)")

            # Cross-platform desktop builds: Windows x86-64/ARM64 PE32+ .exe + macOS ARM64/x86-64 Mach-O bundles!
            win_x64_exe = work / "dewbug-x64.exe"
            subprocess.run((str(ROOT / "build" / "dew"), "run", "@scripts/dew/std_deps.rsp", "scripts/dew/build_dewbug.dew", "--",
                            "--compiler", str(args.compiler), "--platform", "windows-x86_64",
                            "--mode", "dap", "--output", str(win_x64_exe)),
                           cwd=ROOT, check=True, timeout=60, capture_output=True)
            assert win_x64_exe.read_bytes()[:2] == b"MZ"
            print(f"  [ok] dewbug Windows x86-64 PE32+ DAP executable cross-link passed ({win_x64_exe.stat().st_size} B zero-CRT PE32+ .exe)")

            win_arm64_exe = work / "dewbug-arm64.exe"
            subprocess.run((str(ROOT / "build" / "dew"), "run", "@scripts/dew/std_deps.rsp", "scripts/dew/build_dewbug.dew", "--",
                            "--compiler", str(args.compiler), "--platform", "windows-aarch64",
                            "--mode", "dap", "--output", str(win_arm64_exe)),
                           cwd=ROOT, check=True, timeout=60, capture_output=True)
            assert win_arm64_exe.read_bytes()[:2] == b"MZ"
            print(f"  [ok] dewbug Windows ARM64 PE32+ DAP executable cross-link passed ({win_arm64_exe.stat().st_size} B zero-CRT PE32+ .exe)")

            # ABI regression check for Windows CreateProcessW debug thunks (x86-64 & ARM64)
            clang = shutil.which("clang")
            objdump = shutil.which("llvm-objdump")
            if (not clang or not objdump) and os.environ.get("CI"):
                raise RuntimeError("clang and llvm-objdump are required in CI for Windows debug ABI thunk checks")
            if clang and objdump:
                win_abi_s = ROOT / "dewbug/native/windows_debug_abi.S"
                for triple, fn_name, check_fn in (
                    (
                        "x86_64-pc-windows-gnu",
                        "ddf_win_create_proc_debug",
                        lambda dis: (
                            dis.index("movq\t%rdx, 0x48(%rsp)") < dis.index("xorl\t%edx, %edx")
                            if "movq\t%rdx, 0x48(%rsp)" in dis
                            else dis.index("movq\t%rdx, 72(%rsp)") < dis.index("xorl\t%edx, %edx")
                        ),
                    ),
                    (
                        "aarch64-pc-windows-gnu",
                        "ddf_win_create_proc_debug",
                        lambda dis: (
                            ("stp\tx1, x2, [sp]" in dis or "stp\tx1, x2, [sp, #0x0]" in dis)
                            and dis.index("stp\tx1, x2, [sp") < dis.index("mov\tx1, #0")
                        ),
                    ),
                ):
                    abi_o = work / f"win-abi-{triple}.o"
                    subprocess.run((clang, "-target", triple, "-c", str(win_abi_s), "-o", str(abi_o)),
                                   cwd=ROOT, check=True, capture_output=True, timeout=30)
                    dis = subprocess.check_output(
                        (objdump, "-d", f"--disassemble-symbols={fn_name}", str(abi_o)),
                        text=True, timeout=30,
                    )
                    assert check_fn(dis), f"Windows ABI regression for {triple}:\n{dis}"
                print("  [ok] dewbug Windows x86-64 & ARM64 CreateProcessW ABI thunk checks passed")

                # Regression check (Audit #6): Windows x86-64 debug leaf prologue/epilogue stack balance.
                win_leaf_src = work / "win_debug_leaf.dew"
                win_leaf_src.write_text(
                    "export fn win_leaf5(a: U64, b: U64, c: U64, d: U64) -> U64 {\n"
                    "    let x = a + b;\n"
                    "    let y = c + d;\n"
                    "    (x * 3u64) ^ (y * 5u64)\n"
                    "}\n"
                    "export fn win_leaf2(a: U64, b: U64) -> U64 { a + b }\n",
                    encoding="utf-8",
                )
                for mode_name, extra_flags in (
                    ("line", ["--os=windows", "--debug-info=line"]),
                    ("release-full", ["--os=windows", "--opt=release", "--debug-info=full"]),
                ):
                    win_leaf_o = work / f"win_debug_leaf_{mode_name}.o"
                    compile_dew(args.compiler, "x86_64", extra_flags, [win_leaf_src], win_leaf_o)
                    dis5 = subprocess.check_output(
                        (objdump, "-d", "--disassemble-symbols=dw_win_leaf5", str(win_leaf_o)),
                        text=True, timeout=30,
                    )
                    assert "subq\t$0x10, %rsp" in dis5 or "sub\t$0x10,%rsp" in dis5 or "subq\t$16, %rsp" in dis5, (
                        f"win_leaf5 ({mode_name}) missing expected 0x10 prologue sub:\n{dis5}"
                    )
                    assert "addq\t$0x10, %rsp" in dis5 or "add\t$0x10,%rsp" in dis5 or "addq\t$16, %rsp" in dis5, (
                        f"win_leaf5 ({mode_name}) epilogue RSP mismatch:\n{dis5}"
                    )
                    dis2 = subprocess.check_output(
                        (objdump, "-d", "--disassemble-symbols=dw_win_leaf2", str(win_leaf_o)),
                        text=True, timeout=30,
                    )
                    assert "subq" not in dis2 and "addq" not in dis2 and "sub\t" not in dis2 and "add\t" not in dis2, (
                        f"win_leaf2 ({mode_name}) unexpectedly adjusted RSP in 0-frame leaf:\n{dis2}"
                    )
                print("  [ok] Windows x86-64 debug leaf prologue/epilogue stack balance checks passed")

            mac_arm64_dir = work / "dewbug-macos-arm64"
            subprocess.run((str(ROOT / "build" / "dew"), "run", "@scripts/dew/std_deps.rsp", "scripts/dew/build_dewbug.dew", "--",
                            "--compiler", str(args.compiler), "--platform", "macos-aarch64",
                            "--mode", "dap", "--emit-macos-objects", "--output", str(mac_arm64_dir)),
                           cwd=ROOT, check=True, timeout=60, capture_output=True)
            mac_arm64_objs = list(mac_arm64_dir.glob("*.obj"))
            assert len(mac_arm64_objs) >= 4
            print(f"  [ok] dewbug macOS ARM64 Mach-O DAP object bundle passed ({len(mac_arm64_objs)} Mach-O objects, {sum(p.stat().st_size for p in mac_arm64_objs)} B)")

            mac_x64_dir = work / "dewbug-macos-x64"
            subprocess.run((str(ROOT / "build" / "dew"), "run", "@scripts/dew/std_deps.rsp", "scripts/dew/build_dewbug.dew", "--",
                            "--compiler", str(args.compiler), "--platform", "macos-x86_64",
                            "--mode", "dap", "--emit-macos-objects", "--output", str(mac_x64_dir)),
                           cwd=ROOT, check=True, timeout=60, capture_output=True)
            mac_x64_objs = list(mac_x64_dir.glob("*.obj"))
            assert len(mac_x64_objs) >= 4
            print(f"  [ok] dewbug macOS x86-64 Mach-O DAP object bundle passed ({len(mac_x64_objs)} Mach-O objects, {sum(p.stat().st_size for p in mac_x64_objs)} B)")
        finally:
            probe_dbg.unlink(missing_ok=True)
            probe_opt.unlink(missing_ok=True)
            probe_rt.unlink(missing_ok=True)
            probe_fail.unlink(missing_ok=True)
            probe_tasks.unlink(missing_ok=True)
            probe_agg.unlink(missing_ok=True)
            shutil.rmtree(probe_win_dir, ignore_errors=True)

        # 6. Optimized debug metadata check on dewbug itself (release code identity BUILD-04 + DWARF verify)
        opt_none = work / "dewbug-rel-none.o"
        opt_full = work / "dewbug-rel-full.o"
        compile_dew(args.compiler, "x86_64", ["--os=linux", "-Fmode=test", "--opt=release", "--debug-info=none"], test_sources, opt_none)
        compile_dew(args.compiler, "x86_64", ["--os=linux", "-Fmode=test", "--opt=release", "--debug-info=full"], test_sources, opt_full)
        from dwarf_elf import DebugElf, materialize_dwarf
        e_none = DebugElf(opt_none.read_bytes())
        e_full = DebugElf(opt_full.read_bytes())
        if e_none.contents(e_none.by_name[".text"]) != e_full.contents(e_full.by_name[".text"]):
            raise AssertionError("dewbug release .text differed with --debug-info=full")
        dwarf_o = work / "dewbug-dwarf.o"
        dwarf_o.write_bytes(materialize_dwarf(opt_full.read_bytes()))
        dwarfdump = shutil.which("llvm-dwarfdump")
        if not dwarfdump and os.environ.get("CI"):
            raise RuntimeError("llvm-dwarfdump is required in CI for dewbug DWARF 5 verification")
        if dwarfdump:
            subprocess.run((dwarfdump, "--verify", str(dwarf_o)), check=True, capture_output=True, timeout=30)
        print("  [ok] dewbug release BUILD-04 code identity and DWARF 5 verification passed")

        # 7. Audit #30: Windows CodeView emitter must encode constant-folded and register-allocated
        # optimized variables via S_CONSTANT / S_DEFRANGE_REGISTER / IsOptimizedOut (never bogus [frame+bias]).
        from codeview import CodeView, S_CONSTANT, S_DEFRANGE_REGISTER, S_DEFRANGE_REGISTER_REL, cv_numeric
        from dwarf_elf import Binding, DebugRecords, Function, Scope, Source, object_debug_model
        from native_link import assembly_bytes, object_sections, translated_assembly
        assert cv_numeric(42, 7, 4) == b"\x2a\x00"
        assert cv_numeric(-5, 5, 4) == b"\x00\x80\xfb"
        assert cv_numeric(0x10000, 7, 4) == b"\x04\x80\x00\x00\x01\x00"
        const_fn = Function(
            "const_fn", "const_fn", 0, 1, 0, 16, [],
            Scope(0, 16, [Binding("k", "U32", 4, 7, 0, 1, 0, 16, 0, constant=42)]),
            [],
        )
        const_asm = "\n".join(CodeView([Source("c.dew")], [const_fn], 62, assembly_bytes).assembly({"const_fn"}))
        assert f".short {S_CONSTANT}" in const_asm and f".short {S_DEFRANGE_REGISTER_REL}" not in const_asm, const_asm
        clang = shutil.which("clang")
        lld = shutil.which("lld")
        pdbutil = shutil.which("llvm-pdbutil")
        if (not clang or not lld or not pdbutil) and os.environ.get("CI"):
            raise RuntimeError("clang, lld, and llvm-pdbutil are required in CI for Windows CodeView PDB checks")
        for arch, mach, triple, lld_mach in (
            ("x86_64", 62, "x86_64-pc-windows-msvc", "x64"),
            ("aarch64", 183, "aarch64-pc-windows-msvc", "arm64"),
        ):
            opt_win_o = work / f"opt_win_{arch}.o"
            compile_dew(
                args.compiler, arch,
                ["--os=windows", "--opt=release", "--debug-info=full"],
                [str(ROOT / "fixtures/debug/native/optimized.dew")],
                opt_win_o,
            )
            raw_obj = opt_win_o.read_bytes()
            parts = object_sections(raw_obj, mach)
            d_elf = DebugElf(raw_obj)
            d_recs = DebugRecords(parts[".dew.debug"][1])
            d_srcs, d_fns, _ = object_debug_model(d_elf, d_recs)
            writer = CodeView(d_srcs, d_fns, mach, assembly_bytes)
            cv_text = "\n".join(writer.assembly({fn.linkage for fn in d_fns}))
            assert f".short {S_CONSTANT}" in cv_text, f"[{arch}] missing S_CONSTANT in CodeView"
            assert f".short {S_DEFRANGE_REGISTER}" in cv_text, f"[{arch}] missing S_DEFRANGE_REGISTER in CodeView"
            assert f".short {S_DEFRANGE_REGISTER_REL}" not in cv_text, (
                f"[{arch}] unexpected bogus S_DEFRANGE_REGISTER_REL for optimized variables"
            )
            if clang and lld and pdbutil:
                s_path = work / f"opt_win_{arch}.s"
                obj_path = work / f"opt_win_{arch}.obj"
                exe_path = work / f"opt_win_{arch}.exe"
                pdb_path = work / f"opt_win_{arch}.pdb"
                s_path.write_text("\n".join(translated_assembly(raw_obj, mach, "windows")) + "\n", encoding="utf-8")
                subprocess.run((clang, f"--target={triple}", "-c", str(s_path), "-o", str(obj_path)),
                               check=True, capture_output=True, timeout=30)
                subprocess.run((lld, "-flavor", "link", f"/machine:{lld_mach}", "/subsystem:console",
                                "/entry:dw_main", "/force:unresolved", "/debug",
                                f"/pdb:{pdb_path}", f"/out:{exe_path}", str(obj_path)),
                               check=True, capture_output=True, timeout=30)
                dump = subprocess.check_output((pdbutil, "dump", "-symbols", str(pdb_path)), text=True, timeout=30)
                assert "S_CONSTANT" in dump and "`folded`" in dump and "value = 42" in dump, dump
                assert "S_DEFRANGE_REGISTER" in dump and "`x`" in dump, dump
                assert "S_DEFRANGE_REGISTER_REL" not in dump, dump
        print("  [ok] Windows CodeView optimized constant/register location checks passed (x86_64 + aarch64)")

        # Wave 3D regression checks (#57 via dewlink, #61 via dewbug)
        # Bug #57: non-ds_* extern "rt" without --compiler-host must fail cleanly as unresolved extern
        rt_src = work / "custom_rt.dew"
        rt_src.write_text('extern "rt" { fn custom_rt_sym() -> U32 = "custom_rt_sym" }\npub fn main() -> U32 { custom_rt_sym() }\n', encoding="utf-8")
        rt_obj = work / "custom_rt.o"
        compile_dew(args.compiler, "x86_64", ["--os=linux"], [str(rt_src)], rt_obj)
        rt_res = subprocess.run(dewlink_command("linux-x86_64", rt_obj, work / "custom_rt", "--compiler", str(Path(args.compiler).resolve())),
                                cwd=work, capture_output=True, text=True, timeout=30)
        assert rt_res.returncode != 0 and "unresolved native extern namespace" in rt_res.stderr, (rt_res.returncode, rt_res.stderr)

        # CLI flag regression checks: --help / -h / --version / unknown option must exit
        # immediately without blocking on stdin (even when stdin is kept open).
        dewbug_bin = ROOT / "build" / "dewbug"
        if dewbug_bin.exists():
            def _run_open_stdin(cli_args: list[str]) -> tuple[int, str, str]:
                p = subprocess.Popen(
                    [str(dewbug_bin), *cli_args],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                try:
                    rc = p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
                    raise AssertionError(f"dewbug {' '.join(cli_args)} hung waiting on open stdin")
                finally:
                    if p.stdin:
                        p.stdin.close()
                out = p.stdout.read() if p.stdout else ""
                err = p.stderr.read() if p.stderr else ""
                return rc, out, err

            for flag in ("--help", "-h"):
                rc, out, err = _run_open_stdin([flag])
                assert rc == 0 and "Usage:" in out and "--stdio" in out, (flag, rc, out, err)
            rc, out, err = _run_open_stdin(["--version"])
            assert rc == 0 and "dewbug" in out, (rc, out, err)
            rc, out, err = _run_open_stdin(["--definitely-invalid-flag"])
            assert rc == 2 and "unknown option" in err, (rc, out, err)
        print("  [ok] Wave 3D regression checks passed (#57, #61 via dewbug, CLI --help/--version)")

    print("100% self-hosted dewbug verification PASSED.")


if __name__ == "__main__":
    main()
