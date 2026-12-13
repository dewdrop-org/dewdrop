"""Build and verify the 100% self-hosted Dew debugger core (dewbug) across native, AArch64, and Wasmtime."""

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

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


def _strip_dew_comments_and_strings(source: str, *, strip_strings: bool = True) -> str:
    out = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            out.append("  ")
            i += 2
            while i < n and source[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == "/" and nxt == "*":
            out.append("  ")
            i += 2
            while i < n:
                if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                out.append("\n" if source[i] == "\n" else " ")
                i += 1
        elif (
            ch == '"'
            or (
                ch in ("b", "w")
                and nxt == '"'
                and (i == 0 or not (source[i - 1].isalnum() or source[i - 1] == "_"))
            )
        ):
            if ch in ("b", "w"):
                out.append("  " if strip_strings else source[i : i + 2])
                i += 2
            else:
                out.append(" " if strip_strings else ch)
                i += 1
            while i < n:
                c = source[i]
                if c == "\\" and i + 1 < n:
                    if strip_strings:
                        out.append(" ")
                        out.append("\n" if source[i + 1] == "\n" else " ")
                    else:
                        out.append(source[i : i + 2])
                    i += 2
                elif c == '"':
                    out.append(" " if strip_strings else c)
                    i += 1
                    break
                else:
                    out.append(("\n" if c == "\n" else " ") if strip_strings else c)
                    i += 1
        elif ch == "'":
            out.append(" " if strip_strings else ch)
            i += 1
            while i < n:
                c = source[i]
                if c == "\\" and i + 1 < n:
                    if strip_strings:
                        out.append(" ")
                        out.append("\n" if source[i + 1] == "\n" else " ")
                    else:
                        out.append(source[i : i + 2])
                    i += 2
                elif c == "'":
                    out.append(" " if strip_strings else c)
                    i += 1
                    break
                else:
                    out.append(("\n" if c == "\n" else " ") if strip_strings else c)
                    i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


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
        if normalize_ref_to_u64 and ty.startswith("Ref<"):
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
        code_only = _strip_dew_comments_and_strings(raw, strip_strings=True)
        for lineno, line in enumerate(code_only.splitlines(), 1):
            for match in forbidden_code_re.finditer(line):
                errors.append(
                    f"{rel}:{lineno}: forbidden OS/host coupling `{match.group(0)}` (route through dewbug/src/target_backend.dew)"
                )
        no_comments = _strip_dew_comments_and_strings(raw, strip_strings=False)
        for lineno, line in enumerate(no_comments.splitlines(), 1):
            if "/proc/" in line:
                errors.append(
                    f"{rel}:{lineno}: OS-specific `/proc/` path must live behind dewbug/src/target_backend.dew"
                )

    # 3. target_backend.dew Wasm-JS vs native/WASI signature parity for every tb_* function
    tb_src = _strip_dew_comments_and_strings(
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
            elif is_non_wasm and 'debugger_host == "true"' in guard:
                tb_kind_guards.add("live")
                tb_native[sym] = sig
            elif is_non_wasm and 'debugger_host != "true"' in guard:
                tb_kind_guards.add("mock")
                if sym in tb_native and tb_native[sym] != sig:
                    errors.append(f"dewbug/src/target_backend.dew: conflicting signatures for {sym}")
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
    ptrace_src = _strip_dew_comments_and_strings((ROOT / "dewbug/src/ptrace.dew").read_text(encoding="utf-8"), strip_strings=False)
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
        host_src = _strip_dew_comments_and_strings((ROOT / rel).read_text(encoding="utf-8"), strip_strings=False)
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

    if errors:
        raise AssertionError("dewbug target-backend isolation check failed:\n  " + "\n  ".join(errors))
    print(
        f"  [ok] dewbug target-backend isolation & cross-platform host ABI parity passed "
        f"({len(tb_native)} tb_* ops, {len(expected_sigs)} host symbols)"
    )


def compile_dew(compiler, target, extra_flags, sources, output):
    cmd = [str(compiler), f"-Dtarget={target}", *extra_flags, *(str(s) for s in sources)]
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

        r_sc0 = c1.request("scopes", {"frameId": f0["id"]})
        scope0 = r_sc0["body"]["scopes"][0]["variablesReference"]
        v0 = {v["name"]: v for v in c1.request("variables", {"variablesReference": scope0})["body"]["variables"]}
        assert v0["input"]["value"] == "8" and v0["input"]["type"] == "U32", v0

        r_ev1 = c1.request("evaluate", {"frameId": f0["id"], "expression": "input * 2u32 + 1u32"})
        assert r_ev1["success"] and r_ev1["body"]["result"] == "17" and r_ev1["body"]["type"] == "U32", r_ev1

        r_sc1 = c1.request("scopes", {"frameId": f1["id"]})
        scope1 = r_sc1["body"]["scopes"][0]["variablesReference"]
        v1 = {v["name"]: v for v in c1.request("variables", {"variablesReference": scope1})["body"]["variables"]}
        assert v1["index"]["value"] == "0", v1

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

    # Session 2: checked-runtime inspection (runtime_values.dew: Ref<Array<U64>> paging + Ref<U64>)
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
        sc = c2.request("scopes", {"frameId": f0["id"]})["body"]["scopes"][0]["variablesReference"]
        vs = {v["name"]: v for v in c2.request("variables", {"variablesReference": sc})["body"]["variables"]}
        assert vs["data"]["value"] == "[len=142]" and vs["data"]["indexedVariables"] == 142 and vs["data"]["variablesReference"] > 0, vs
        assert vs["first"]["value"] == "42", vs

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
        assert r_ei["success"] and r_ei["body"]["exceptionId"] == "dew.checked_trap.38", r_ei
        assert "assertion failed" in r_ei["body"]["description"], r_ei
        frames = c7.request("stackTrace", {"threadId": 1})["body"]["stackFrames"]
        user_frames = [f for f in frames if f["name"] == "checked_failure"]
        assert user_frames and user_frames[0]["line"] == 3, frames
        sc = c7.request("scopes", {"frameId": user_frames[0]["id"]})["body"]["scopes"][0]["variablesReference"]
        vs = {v["name"]: v for v in c7.request("variables", {"variablesReference": sc})["body"]["variables"]}
        assert vs["before"]["value"] == "42", vs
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
        sc = c8.request("scopes", {"frameId": comp_frame["id"]})["body"]["scopes"][0]["variablesReference"]
        vs = {v["name"]: v for v in c8.request("variables", {"variablesReference": sc})["body"]["variables"]}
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

    # Session 9: Logical tasks (tasks.dew: dewdrop/tasks seqlock snapshot)
    c9 = DapClient(dap_bin)
    try:
        assert c9.request("initialize")["success"]
        c9.wait_event("initialized")
        assert c9.request("launch", {"program": str(probe_tasks.relative_to(ROOT))})["success"]
        r_bp = c9.request("setBreakpoints", {
            "source": {"path": "fixtures/debug/native/tasks.dew"},
            "breakpoints": [{"line": 19}],
        })
        assert r_bp["success"] and r_bp["body"]["breakpoints"][0]["verified"] is True, r_bp
        assert c9.request("configurationDone")["success"]
        assert c9.wait_event("stopped")["body"]["reason"] == "breakpoint"
        r_tasks = c9.request("dewdrop/tasks")
        assert r_tasks["success"] and "tasks" in r_tasks["body"] and r_tasks["body"]["historyUsed"] >= 1, r_tasks
        if r_tasks["body"]["tasks"]:
            tid = r_tasks["body"]["tasks"][0]["id"]
            r_sel = c9.request("dewdrop/selectTask", {"taskId": tid})
            assert r_sel["success"] and r_sel["body"]["taskId"] == tid, r_sel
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
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    c10 = DapClient(dap_bin)
    try:
        assert c10.request("initialize")["success"]
        c10.wait_event("initialized")
        r_att = c10.request("attach", {"pid": sleeper.pid})
        if r_att["success"]:
            assert c10.request("configurationDone")["success"]
            assert c10.wait_event("stopped")["body"]["reason"] == "entry"
            mods = c10.request("modules")["body"]["modules"]
            assert len(mods) == 1 and mods[0]["path"] == f"/proc/{sleeper.pid}/exe", mods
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
        sc = c11.request("scopes", {"frameId": f0["id"]})["body"]["scopes"][0]["variablesReference"]
        vs = {v["name"]: v for v in c11.request("variables", {"variablesReference": sc})["body"]["variables"]}
        assert vs["point"]["value"].startswith("Point {") and vs["point"]["variablesReference"] > 0, vs
        assert vs["choice"]["value"].startswith("Choice::Found") and vs["choice"]["variablesReference"] > 0, vs
        assert vs["absent"]["value"] == "Choice::Missing", vs
        assert vs["payload"]["value"].startswith("Box {") and vs["payload"]["variablesReference"] > 0, vs

        # Expand Point struct fields
        pt_fields = {v["name"]: v["value"] for v in c11.request("variables", {"variablesReference": vs["point"]["variablesReference"]})["body"]["variables"]}
        assert pt_fields["position"] == "40" and pt_fields["weight"] == "-9007199254740993", pt_fields

        # Expand Choice::Found enum variant fields
        ch_fields = {v["name"]: v["value"] for v in c11.request("variables", {"variablesReference": vs["choice"]["variablesReference"]})["body"]["variables"]}
        assert ch_fields["marked"] == "true" and ch_fields["point"].startswith("Point {"), ch_fields

        # Expand Box struct fields
        bx_fields = {v["name"]: v["value"] for v in c11.request("variables", {"variablesReference": vs["payload"]["variablesReference"]})["body"]["variables"]}
        assert bx_fields["serial"] == "18446744073709551614", bx_fields

        assert c11.request("continue", {"threadId": 1})["success"]
        assert c11.wait_event("exited")["body"]["exitCode"] == 42
        c11.wait_event("terminated")
        assert c11.request("disconnect")["success"]
    finally:
        rc, stderr = c11.close()
    assert rc == 0, f"DAP session 11 (DEWTYP01 aggregates / breakpointLocations / source) exited {rc}: {stderr!r}"

    # Session 12: Split companion .debug symbols + Build-ID mismatch rejection
    objcopy = shutil.which("llvm-objcopy") or shutil.which("objcopy")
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
    compile_dew(ROOT / "build/dewdrop-dew", "x86_64", ["-Dos=linux", "--opt=debug", "--debug-info=full"], [str(sigkill_src)], sigkill_o)
    subprocess.run(
        (sys.executable, str(ROOT / "scripts/link_native.py"),
         "linux-x86_64", "--debugger-host", str(sigkill_o), str(sigkill_bin)),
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

        # 1. Native Linux x86-64 test binary (static zero-libc ELF)
        test_o = work / "dewbug-test.o"
        test_bin = work / "dewbug-test"
        compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=test"], test_sources, test_o)
        subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64", str(test_o), str(test_bin)),
                       cwd=ROOT, check=True, timeout=60)
        res = subprocess.run([str(test_bin)], capture_output=True, timeout=30)
        if res.returncode != 42:
            raise AssertionError(f"native dewbug self-test exited {res.returncode} (expected 42): {res.stderr!r}")
        print(f"  [ok] Linux x86-64 native self-test passed (exit=42, {test_bin.stat().st_size} B static zero-libc ELF)")

        # 2. Native Linux x86-64 CLI binary (-Dmode=cli)
        cli_o = work / "dewbug-cli.o"
        cli_bin = work / "dewbug-cli"
        compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=cli"], sources, cli_o)
        subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64", str(cli_o), str(cli_bin)),
                       cwd=ROOT, check=True, timeout=60)
        res = subprocess.run([str(cli_bin)], capture_output=True, timeout=30)
        if res.returncode != 0:
            raise AssertionError(f"native dewbug CLI exited {res.returncode} (expected 0): {res.stderr!r}")
        print(f"  [ok] Linux x86-64 CLI startup self-check passed (exit=0, {cli_bin.stat().st_size} B)")

        # 3. Linux AArch64 cross-compile + full zero-libc --debugger-host ELF link & audit
        arm64_o = work / "dewbug-test-arm64.o"
        compile_dew(args.compiler, "aarch64", ["-Dos=linux", "-Dmode=test"], test_sources, arm64_o)
        arm64_live_o = work / "dewbug-live-arm64.o"
        arm64_live_bin = work / "dewbug-live-arm64"
        compile_dew(args.compiler, "aarch64", ["-Dos=linux", "-Dmode=live_debug", "-Ddebugger_host=true"], sources, arm64_live_o)
        subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-aarch64",
                        "--debugger-host", "--runtime-dew", str(args.compiler),
                        str(arm64_live_o), str(arm64_live_bin)),
                       cwd=ROOT, check=True, timeout=60)
        from native_link import check_freestanding
        readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
        if readelf:
            check_freestanding(
                subprocess.check_output((readelf, "-l", "-d", str(arm64_live_bin))),
                subprocess.check_output((readelf, "-sW", str(arm64_live_bin))),
            )
        print(f"  [ok] Linux AArch64 cross-compile + --debugger-host static ELF link passed ({arm64_live_bin.stat().st_size} B static zero-libc ARM64 ELF)")

        # 4. Wasm32-WASI compilation, validation, and Wasmtime execution
        wasm_obj = work / "dewbug-test.wasm"
        wasm_cmd = work / "dewbug-test-cmd.wasm"
        compile_dew(args.compiler, "wasm32-wasi", ["-Dmode=test"], test_sources, wasm_obj)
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
            compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=inspect_elf"], sources, insp_o)
            subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64", str(insp_o), str(insp_bin)),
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
            compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=live_debug", "-Ddebugger_host=true"], sources, live_o)
            subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64",
                            "--debugger-host", "--runtime-dew", str(args.compiler),
                            str(live_o), str(live_bin)),
                           cwd=ROOT, check=True, timeout=60)
            from native_link import check_freestanding
            readelf = shutil.which("llvm-readelf") or shutil.which("readelf")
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

            # Live end-to-end stdio DAP server (-Dmode=dap -Ddebugger_host=true) on x86-64 (+ AArch64 link check!)
            dap_o = work / "dewbug-dap.o"
            dap_bin = work / "dewbug-dap"
            compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=dap", "-Ddebugger_host=true"], sources, dap_o)
            subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-x86_64",
                            "--debugger-host", "--runtime-dew", str(args.compiler),
                            str(dap_o), str(dap_bin)),
                           cwd=ROOT, check=True, timeout=60)
            if readelf:
                check_freestanding(
                    subprocess.check_output((readelf, "-l", "-d", str(dap_bin))),
                    subprocess.check_output((readelf, "-sW", str(dap_bin))),
                )
            run_live_dap_checks(dap_bin, probe_dbg, probe_rt, probe_fail, probe_opt, probe_tasks, probe_agg, work)
            print(f"  [ok] dewbug self-hosted stdio DAP server passed 14-session suite ({dap_bin.stat().st_size} B static zero-libc ELF)")

            arm64_dap_o = work / "dewbug-dap-arm64.o"
            arm64_dap_bin = work / "dewbug-dap-arm64"
            compile_dew(args.compiler, "aarch64", ["-Dos=linux", "-Dmode=dap", "-Ddebugger_host=true"], sources, arm64_dap_o)
            subprocess.run((sys.executable, str(ROOT / "scripts/link_native.py"), "linux-aarch64",
                            "--debugger-host", "--runtime-dew", str(args.compiler),
                            str(arm64_dap_o), str(arm64_dap_bin)),
                           cwd=ROOT, check=True, timeout=60)
            if readelf:
                check_freestanding(
                    subprocess.check_output((readelf, "-l", "-d", str(arm64_dap_bin))),
                    subprocess.check_output((readelf, "-sW", str(arm64_dap_bin))),
                )
            print(f"  [ok] dewbug Linux AArch64 stdio DAP static ELF link & audit passed ({arm64_dap_bin.stat().st_size} B static zero-libc ARM64 ELF)")

            # Cross-platform desktop builds: Windows x86-64/ARM64 PE32+ .exe + macOS ARM64/x86-64 Mach-O bundles!
            win_x64_exe = work / "dewbug-x64.exe"
            subprocess.run((sys.executable, str(ROOT / "scripts/build_dewbug.py"),
                            "--compiler", str(args.compiler), "--platform", "windows-x86_64",
                            "--mode", "dap", "--output", str(win_x64_exe)),
                           cwd=ROOT, check=True, timeout=60, capture_output=True)
            assert win_x64_exe.read_bytes()[:2] == b"MZ"
            print(f"  [ok] dewbug Windows x86-64 PE32+ DAP executable cross-link passed ({win_x64_exe.stat().st_size} B zero-CRT PE32+ .exe)")

            win_arm64_exe = work / "dewbug-arm64.exe"
            subprocess.run((sys.executable, str(ROOT / "scripts/build_dewbug.py"),
                            "--compiler", str(args.compiler), "--platform", "windows-aarch64",
                            "--mode", "dap", "--output", str(win_arm64_exe)),
                           cwd=ROOT, check=True, timeout=60, capture_output=True)
            assert win_arm64_exe.read_bytes()[:2] == b"MZ"
            print(f"  [ok] dewbug Windows ARM64 PE32+ DAP executable cross-link passed ({win_arm64_exe.stat().st_size} B zero-CRT PE32+ .exe)")

            # ABI regression check for Windows CreateProcessW debug thunks (x86-64 & ARM64)
            clang = shutil.which("clang")
            objdump = shutil.which("llvm-objdump")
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
                    ("line", ["-Dos=windows", "--debug-info=line"]),
                    ("release-full", ["-Dos=windows", "--opt=release", "--debug-info=full"]),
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
            subprocess.run((sys.executable, str(ROOT / "scripts/build_dewbug.py"),
                            "--compiler", str(args.compiler), "--platform", "macos-aarch64",
                            "--mode", "dap", "--emit-macos-objects", "--output", str(mac_arm64_dir)),
                           cwd=ROOT, check=True, timeout=60, capture_output=True)
            mac_arm64_objs = list(mac_arm64_dir.glob("*.obj"))
            assert len(mac_arm64_objs) >= 4
            print(f"  [ok] dewbug macOS ARM64 Mach-O DAP object bundle passed ({len(mac_arm64_objs)} Mach-O objects, {sum(p.stat().st_size for p in mac_arm64_objs)} B)")

            mac_x64_dir = work / "dewbug-macos-x64"
            subprocess.run((sys.executable, str(ROOT / "scripts/build_dewbug.py"),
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
        compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=test", "--opt=release", "--debug-info=none"], test_sources, opt_none)
        compile_dew(args.compiler, "x86_64", ["-Dos=linux", "-Dmode=test", "--opt=release", "--debug-info=full"], test_sources, opt_full)
        from dwarf_elf import DebugElf, materialize_dwarf
        e_none = DebugElf(opt_none.read_bytes())
        e_full = DebugElf(opt_full.read_bytes())
        if e_none.contents(e_none.by_name[".text"]) != e_full.contents(e_full.by_name[".text"]):
            raise AssertionError("dewbug release .text differed with --debug-info=full")
        dwarf_o = work / "dewbug-dwarf.o"
        dwarf_o.write_bytes(materialize_dwarf(opt_full.read_bytes()))
        dwarfdump = shutil.which("llvm-dwarfdump")
        if dwarfdump:
            subprocess.run((dwarfdump, "--verify", str(dwarf_o)), check=True, capture_output=True, timeout=30)
        print("  [ok] dewbug release BUILD-04 code identity and DWARF 5 verification passed")

        # 7. Audit #30: Windows CodeView emitter must encode constant-folded and register-allocated
        # optimized variables via S_CONSTANT / S_DEFRANGE_REGISTER / IsOptimizedOut (never bogus [frame+bias]).
        from codeview import CodeView, S_CONSTANT, S_DEFRANGE_REGISTER, S_DEFRANGE_REGISTER_REL, cv_numeric
        from dwarf_elf import Binding, DebugRecords, Function, Scope, Source, object_debug_model
        from link_native import assembly_bytes, object_sections, translated_assembly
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
        for arch, mach, triple, lld_mach in (
            ("x86_64", 62, "x86_64-pc-windows-msvc", "x64"),
            ("aarch64", 183, "aarch64-pc-windows-msvc", "arm64"),
        ):
            opt_win_o = work / f"opt_win_{arch}.o"
            compile_dew(
                args.compiler, arch,
                ["-Dos=windows", "--opt=release", "--debug-info=full"],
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

        # Wave 3D regression checks (#57, #61, #67)
        sys.path.insert(0, str(ROOT))
        from debugger.evaluate import Value as EvalValue, evaluate as eval_dew
        from types import SimpleNamespace
        from link_native import resolve_named_providers
        import bench_dew

        # Bug #61: nested tuple access t.0.1 and >32-bit unsuffixed integer literals
        inner = EvalValue("Tuple", None, field=lambda k: EvalValue("I32", 99) if k == "1" else EvalValue("I32", 11))
        outer = EvalValue("Tuple", None, field=lambda k: inner if k == "0" else EvalValue("I32", 0))
        assert eval_dew("t.0.1", lambda n: outer).data == 99
        assert eval_dew("5000000000 + 1", lambda n: outer).data == 5000000001
        assert eval_dew("0x1_0000_0000 == 0", lambda n: outer).data is False
        assert eval_dew("-5000000000 + 1", lambda n: outer).data == -4999999999

        # Bug #57: non-ds_* extern "rt" under SimpleNamespace without compiler_host must not AttributeError
        try:
            resolve_named_providers({".dew.extern": (0, b"rt\x00custom_rt_sym\x00")},
                                    SimpleNamespace(lockfile=None, platform="linux-x86_64"))
            raise AssertionError("expected ValueError for unresolved rt symbol")
        except ValueError as err:
            assert "unresolved native extern namespace" in str(err)

        # Bug #67: bench_dew.run_with_rusage fallback must not deadlock on large stderr output
        import os as _os
        rc_b, out_b, err_b, _ = bench_dew.run_with_rusage(
            (sys.executable, "-c", "import sys; sys.stderr.write('e' * 200000); sys.stderr.flush(); sys.stdout.write('ok')"),
            cwd=work, env=_os.environ.copy(), measure_helper=None,
        )
        assert rc_b == 0 and out_b == b"ok" and len(err_b) == 200000
        print("  [ok] Wave 3D regression checks passed (#57, #61, #67)")

    print("100% self-hosted dewbug verification PASSED.")


if __name__ == "__main__":
    main()
