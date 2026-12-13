"""Compile, run, and statistically analyze top-level Dew benchmarks (`bench "..." { ... }`)."""

from __future__ import annotations

import argparse
import bisect
from collections import Counter
import ctypes as C
from datetime import datetime, timezone
import json
import math
import mmap
import os
from pathlib import Path
import platform as py_platform
import random
import re
import shutil
import signal
import statistics
import struct
import subprocess
import sys
import tempfile
import time

from cli_common import (
    add_compiler_options,
    add_native_link_options,
    add_target_options,
    build_compiler_flags,
    discover_project_sources,
    expand_sources,
    has_native_link_flags,
    native_link_cli_args,
    parse_defines,
    parse_module_specs,
    resolve_stdlib_sources,
)
from native_link import FORMATS, dewlink_command, global_functions, object_sections, read_string, text_section_names
from link_wasm import exports, sections
from package_link import compiler_source_args, package_artifact, package_lock
from self_host_matrix import native_host_arch, native_host_os
from test_dew import default_compiler, tool_environment

ROOT = Path(__file__).resolve().parents[1]


def bench_project_sources(directory: Path):
    return discover_project_sources(directory, include_tests=True, include_benches=True)


def bench_cases(data: bytes, target_platform: str | None):
    if target_platform is None:
        export_section = next((payload for tag, payload in sections(data) if tag == 7), b"\0")
        names = (name for name, kind, _ in exports(export_section) if kind == 0)
    else:
        names = global_functions(object_sections(data, FORMATS[target_platform][0]))
    cases = []
    for name in names:
        match = re.fullmatch(r"(?:dw_)?\.bench\.([0-9a-f]{8})\.((?:[0-9a-f]{2})*)", name)
        if match:
            offset, label = match.groups()
            description = bytes.fromhex(label).decode("utf-8", errors="backslashreplace")
            cases.append((offset, name, description))
    return sorted(cases)


def percentile(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    k = (len(sorted_vals) - 1) * p
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] * (hi - k) + sorted_vals[hi] * (k - lo)


def summarize_samples(ns_per_op: list[float]) -> dict[str, float]:
    ordered = sorted(ns_per_op)
    med = statistics.median(ordered)
    mad = statistics.median([abs(x - med) for x in ordered])
    mean = statistics.fmean(ordered)
    p95 = percentile(ordered, 0.95)
    iqr = percentile(ordered, 0.75) - percentile(ordered, 0.25)
    ops_per_sec = (1_000_000_000.0 / med) if med > 0.0 else float("inf")
    return {
        "median_ns": med,
        "mad_ns": mad,
        "mean_ns": mean,
        "min_ns": ordered[0],
        "p95_ns": p95,
        "max_ns": ordered[-1],
        "iqr_ns": iqr,
        "ops_per_sec": ops_per_sec,
    }


def mann_whitney_u_pvalue(a: list[float], b: list[float]) -> float:
    """Two-sided Mann-Whitney U p-value (normal approximation with tie correction)."""
    n1, n2 = len(a), len(b)
    if n1 == 0 or n2 == 0:
        return 1.0
    combined = [(v, 0) for v in a] + [(v, 1) for v in b]
    combined.sort(key=lambda item: item[0])
    n = n1 + n2
    rank_sum_a = 0.0
    tie_term = 0.0
    i = 0
    while i < n:
        j = i
        while j + 1 < n and combined[j + 1][0] == combined[i][0]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        count = j - i + 1
        if count > 1:
            tie_term += count * (count * count - 1)
        for k in range(i, j + 1):
            if combined[k][1] == 0:
                rank_sum_a += avg_rank
        i = j + 1
    u1 = rank_sum_a - n1 * (n1 + 1) / 2.0
    u2 = n1 * n2 - u1
    u = min(u1, u2)
    mean_u = n1 * n2 / 2.0
    denom = n * (n - 1)
    if denom == 0:
        return 1.0
    var_u = (n1 * n2 / 12.0) * ((n + 1.0) - tie_term / denom)
    if var_u <= 0.0:
        return 1.0
    z = abs(u - mean_u) / math.sqrt(var_u)
    return math.erfc(z / math.sqrt(2.0))


def bootstrap_median_pct_ci(base: list[float], curr: list[float], resamples: int = 2000) -> tuple[float, float, float]:
    """Return (pct_delta, ci_low_pct, ci_high_pct) of median(curr)/median(base) - 1."""
    base_med = statistics.median(base)
    curr_med = statistics.median(curr)
    if base_med <= 0.0:
        return 0.0, 0.0, 0.0
    delta_pct = (curr_med / base_med - 1.0) * 100.0
    rng = random.Random(0xDEADBEEF)
    nb, nc = len(base), len(curr)
    ratios = []
    for _ in range(resamples):
        sb = [base[rng.randrange(nb)] for _ in range(nb)]
        sc = [curr[rng.randrange(nc)] for _ in range(nc)]
        mb = statistics.median(sb)
        mc = statistics.median(sc)
        if mb > 0.0:
            ratios.append((mc / mb - 1.0) * 100.0)
    ratios.sort()
    return delta_pct, percentile(ratios, 0.025), percentile(ratios, 0.975)


def format_ns(ns: float) -> str:
    if ns < 1_000.0:
        return f"{ns:6.2f} ns" if ns < 100.0 else f"{ns:6.1f} ns"
    if ns < 1_000_000.0:
        return f"{ns / 1_000.0:6.2f} us"
    if ns < 1_000_000_000.0:
        return f"{ns / 1_000_000.0:6.2f} ms"
    return f"{ns / 1_000_000_000.0:6.2f} s "


def format_ops(ops: float) -> str:
    if not math.isfinite(ops):
        return "inf"
    if ops >= 1_000_000_000.0:
        return f"{ops / 1_000_000_000.0:5.2f} G/s"
    if ops >= 1_000_000.0:
        return f"{ops / 1_000_000.0:5.2f} M/s"
    if ops >= 1_000.0:
        return f"{ops / 1_000.0:5.2f} K/s"
    return f"{ops:5.1f} /s "


def format_bytes(count: int) -> str:
    if count < 1024:
        return f"{count} B"
    if count < 1024 * 1024:
        return f"{count / 1024.0:.1f} KiB"
    return f"{count / (1024.0 * 1024.0):.2f} MiB"


def _dew_display_name(symbol: str) -> str:
    return symbol[3:] if symbol.startswith("dw_") else symbol


def _is_special_entry(symbol: str) -> bool:
    return bool(re.fullmatch(r"(?:dw_)?\.(?:bench|test)\.[0-9a-f]{8}\.(?:[0-9a-f]{2})*", symbol))


def package_function_metadata(data: bytes, machine: int) -> dict[str, dict]:
    parts = object_sections(data, machine)
    code_secs = {}
    for sec_name in text_section_names(parts):
        idx = parts[sec_name][0]
        group = sec_name.removeprefix(".text.locality.") if sec_name.startswith(".text.locality.") else None
        code_secs[idx] = (sec_name, group)
    _, strtab = parts[".strtab"]
    _, symtab = parts[".symtab"]
    funcs: dict[str, dict] = {}
    for name_off, info, _, shndx, value, size in struct.iter_unpack("<IBBHQQ", symtab):
        if shndx not in code_secs or (info & 15) != 2 or name_off == 0:
            continue
        name = read_string(strtab, name_off)
        if _is_special_entry(name):
            continue
        sec_name, group = code_secs[shndx]
        funcs[name] = {"group": group, "size": size, "section": sec_name, "offset": value}
    return funcs


def package_call_edges(artifact_path: Path, data: bytes, machine: int, env: dict[str, str]) -> dict[str, set[str]]:
    parts = object_sections(data, machine)
    _, strtab = parts[".strtab"]
    _, symtab = parts[".symtab"]
    symbols = list(struct.iter_unpack("<IBBHQQ", symtab))
    sym_names = [read_string(strtab, s[0]) if s[0] != 0 else "" for s in symbols]
    sec_funcs: dict[int, list[tuple[int, int, str]]] = {}
    for name_off, info, _, shndx, value, size in symbols:
        if (info & 15) == 2 and name_off != 0 and shndx != 0:
            sec_funcs.setdefault(shndx, []).append((value, value + max(size, 1), read_string(strtab, name_off)))
    for entries in sec_funcs.values():
        entries.sort()

    edges: dict[str, set[str]] = {}
    call_reloc_kinds = {62: {4}, 183: {283}, 243: {19}}.get(machine, set())
    for sec_name in text_section_names(parts):
        sec_idx = parts[sec_name][0]
        rela = parts.get(".rela" + sec_name)
        fn_list = sec_funcs.get(sec_idx)
        if not rela or not fn_list:
            continue
        starts = [f[0] for f in fn_list]
        for r_off, r_info, _ in struct.iter_unpack("<QQq", rela[1]):
            if (r_info & 0xFFFFFFFF) not in call_reloc_kinds:
                continue
            target_idx = r_info >> 32
            if target_idx >= len(sym_names) or not sym_names[target_idx]:
                continue
            pos = bisect.bisect_right(starts, r_off) - 1
            if pos >= 0 and fn_list[pos][0] <= r_off < fn_list[pos][1]:
                edges.setdefault(fn_list[pos][2], set()).add(sym_names[target_idx])

    objdump = shutil.which("llvm-objdump", path=env.get("PATH")) or shutil.which("objdump", path=env.get("PATH"))
    if objdump:
        res = subprocess.run((objdump, "-d", "--no-show-raw-insn", str(artifact_path)),
                             capture_output=True, text=True, env=env)
        if res.returncode == 0:
            current = None
            fn_re = re.compile(r"^[0-9a-fA-F]+\s+<([^>]+)>:$")
            call_re = re.compile(r"\b(?:callq?|bl|jal)\b.*<([^+>]+)>")
            for line in res.stdout.splitlines():
                m = fn_re.match(line)
                if m:
                    current = m.group(1)
                    continue
                if current:
                    cm = call_re.search(line)
                    if cm:
                        target = cm.group(1)
                        if target != current:
                            edges.setdefault(current, set()).add(target)
    return edges


def _elf_locality_globals(blob: bytes, machine: int) -> dict[str, str]:
    if b".text.locality." not in blob:
        return {}
    out: dict[str, str] = {}
    if blob.startswith(b"\x7fELF\x02\x01\x01"):
        blobs = (blob,)
    elif blob.startswith(b"!<arch>\n"):
        blobs = []
        pos = 8
        while pos + 60 <= len(blob):
            size_field = blob[pos + 48:pos + 58].decode("ascii", errors="ignore").strip()
            if not size_field.isdigit():
                break
            msize = int(size_field)
            member = blob[pos + 60:pos + 60 + msize]
            if member.startswith(b"\x7fELF\x02\x01\x01"):
                blobs.append(member)
            pos += 60 + msize + (msize & 1)
    else:
        return {}
    for member in blobs:
        try:
            parts = object_sections(member, machine)
        except ValueError:
            continue
        loc_secs = {
            parts[name][0]: name.removeprefix(".text.locality.")
            for name in parts if name.startswith(".text.locality.")
        }
        if not loc_secs:
            continue
        _, strtab = parts[".strtab"]
        _, symtab = parts[".symtab"]
        for name_off, info, _, shndx, _, _ in struct.iter_unpack("<IBBHQQ", symtab):
            if shndx in loc_secs and info == 18 and name_off != 0:
                out[read_string(strtab, name_off)] = loc_secs[shndx]
    return out


def external_locality_groups(artifact_bytes: bytes, machine: int, lockfile: Path | None, target_platform: str) -> dict[str, str]:
    parts = object_sections(artifact_bytes, machine)
    if ".dew.extern" not in parts:
        return {}
    fields = parts[".dew.extern"][1].decode("utf-8", errors="ignore").split("\0")
    namespaces = {ns for ns in fields[0:-1:2] if ns and ns != "rt"}
    if not namespaces:
        return {}
    try:
        packages = package_lock(lockfile)
    except ValueError:
        return {}
    result: dict[str, str] = {}
    for ns in namespaces:
        if ns not in packages:
            continue
        try:
            art = package_artifact(packages, ns, target_platform)
            result.update(_elf_locality_globals(art.read_bytes(), machine))
        except (OSError, ValueError):
            continue
    return result


def executable_function_layout(exe_path: Path, machine: int) -> tuple[dict[str, tuple[int, int]], list[tuple[int, int, str]]]:
    data = exe_path.read_bytes()
    parts = object_sections(data, machine, kind=2)
    if ".symtab" not in parts or ".strtab" not in parts:
        return {}, []
    _, strtab = parts[".strtab"]
    _, symtab = parts[".symtab"]
    by_name: dict[str, tuple[int, int]] = {}
    ranges: list[tuple[int, int, str]] = []
    for name_off, info, _, shndx, value, size in struct.iter_unpack("<IBBHQQ", symtab):
        if shndx == 0 or (info & 15) != 2 or name_off == 0 or value == 0:
            continue
        name = read_string(strtab, name_off)
        by_name[name] = (value, size)
        ranges.append((value, value + max(size, 1), name))
    ranges.sort()
    return by_name, ranges


_PERF_EVENT_OPEN_SYSCALL = {
    "x86_64": 298,
    "aarch64": 241,
    "riscv64": 241,
}


def sample_bench_hotspots(executable: Path, cwd: Path, env: dict[str, str],
                          sorted_ranges: list[tuple[int, int, str]],
                          max_sample_sec: float = 0.08) -> tuple[dict[str, int], int]:
    """Run a short, isolated PMU cycle-sampling pass on Linux without perturbing timed samples."""
    if not sys.platform.startswith("linux") or not sorted_ranges:
        return {}, 0
    syscall_nr = _PERF_EVENT_OPEN_SYSCALL.get(native_host_arch())
    if syscall_nr is None:
        return {}, 0
    lib = C.CDLL(None, use_errno=True)
    page_size = os.sysconf("SC_PAGE_SIZE")
    ring_pages = 64
    mmap_size = (1 + ring_pages) * page_size
    rd, wr = os.pipe()
    pid = os.fork()
    if pid == 0:
        try:
            os.close(wr)
            os.chdir(cwd)
            devnull = os.open("/dev/null", os.O_WRONLY)
            os.dup2(devnull, 1)
            os.dup2(devnull, 2)
            os.close(devnull)
            os.read(rd, 1)
            os.close(rd)
            os.execve(str(executable), [str(executable)], env)
        except OSError:
            os._exit(127)
    os.close(rd)
    fd = -1
    mm = None
    try:
        attr = bytearray(128)
        struct.pack_into("IIQ", attr, 0, 0, len(attr), 0)  # PERF_TYPE_HARDWARE, CPU_CYCLES
        struct.pack_into("Q", attr, 16, 50000)             # sample_period
        struct.pack_into("Q", attr, 24, 1)                 # PERF_SAMPLE_IP
        struct.pack_into("Q", attr, 40, 1 | 32 | 64 | (1 << 12))  # disabled|excl_kernel|excl_hv|enable_on_exec
        fd = lib.syscall(syscall_nr, (C.c_char * len(attr)).from_buffer(attr), pid, -1, -1, 0)
        if fd < 0:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
            return {}, 0
        mm = mmap.mmap(fd, mmap_size, mmap.PROT_READ | mmap.PROT_WRITE, mmap.MAP_SHARED)
        os.write(wr, b"x")
        os.close(wr)
        wr = -1
        deadline = time.monotonic() + max_sample_sec
        exited = False
        while time.monotonic() < deadline:
            wpid, _ = os.waitpid(pid, os.WNOHANG)
            if wpid == pid:
                exited = True
                break
            time.sleep(0.005)
        if not exited:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)
        data_head = struct.unpack_from("Q", mm, 1024)[0]
        ring_size = ring_pages * page_size
        starts = [r[0] for r in sorted_ranges]
        counts: Counter[str] = Counter()
        pos = 0
        while pos < data_head:
            off = page_size + (pos % ring_size)
            rtype, _, rsize = struct.unpack_from("IHH", mm, off)
            if rsize == 0:
                break
            if rtype == 9:  # PERF_RECORD_SAMPLE
                ip_off = page_size + ((pos + 8) % ring_size)
                ip = struct.unpack_from("Q", mm, ip_off)[0]
                idx = bisect.bisect_right(starts, ip) - 1
                if idx >= 0:
                    lo, hi, name = sorted_ranges[idx]
                    if lo <= ip < hi:
                        counts[name] += 1
            pos += rsize
        total = sum(counts.values())
        return dict(counts), total
    except OSError:
        try:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)
        except OSError:
            pass
        return {}, 0
    finally:
        if wr >= 0:
            try:
                os.close(wr)
            except OSError:
                pass
        if mm is not None:
            mm.close()
        if fd >= 0:
            os.close(fd)


def detect_locality_warnings(bench_sym: str, pkg_funcs: dict[str, dict], call_edges: dict[str, set[str]],
                             ext_groups: dict[str, str], exe_by_name: dict[str, tuple[int, int]],
                             samples: dict[str, int], total_samples: int) -> list[dict]:
    if total_samples < 20:
        return []
    min_share = 0.02
    max_cluster_bytes = 24576
    hot = {sym for sym, cnt in samples.items() if cnt / total_samples >= min_share}
    warnings: list[dict] = []
    seen_pairs: set[tuple[str, str]] = set()

    def consider_pkg_pair(a: str, b: str, relation: str):
        if a == b or a not in pkg_funcs or b not in pkg_funcs:
            return
        if a not in hot or b not in hot:
            return
        if a not in exe_by_name or b not in exe_by_name:
            return
        key = (a, b) if a < b else (b, a)
        if key in seen_pairs:
            return
        ga, gb = pkg_funcs[a]["group"], pkg_funcs[b]["group"]
        if ga is not None and ga == gb:
            return
        addr_a, size_a = exe_by_name[a]
        addr_b, size_b = exe_by_name[b]
        page_dist = abs((addr_a >> 12) - (addr_b >> 12))
        if page_dist == 0:
            return
        combined = size_a + size_b
        if combined > max_cluster_bytes:
            return
        seen_pairs.add(key)
        da, db = _dew_display_name(a), _dew_display_name(b)
        if ga and not gb:
            hint = f'add `#locality("{ga}")` to `{db}`'
            suggested = ga
        elif gb and not ga:
            hint = f'add `#locality("{gb}")` to `{da}`'
            suggested = gb
        else:
            hint = f'add `#locality("<group>")` to both `{da}` and `{db}`'
            suggested = None
        warnings.append({
            "caller": da,
            "callee": db,
            "relation": relation,
            "page_distance": page_dist,
            "byte_distance": abs(addr_a - addr_b),
            "combined_bytes": combined,
            "hot_share": (samples[a] + samples[b]) / total_samples,
            "suggested_group": suggested,
            "hint": hint,
        })

    # 1. Direct hot call edges between current-package functions
    for caller in sorted(hot):
        if caller not in pkg_funcs:
            continue
        for callee in sorted(call_edges.get(caller, ())):
            if callee in pkg_funcs:
                consider_pkg_pair(caller, callee, "call")
            elif callee in ext_groups and callee in hot and caller in exe_by_name and callee in exe_by_name:
                # Cross-package opportunity: only suggest annotating the current-package caller
                ext_group = ext_groups[callee]
                if pkg_funcs[caller]["group"] == ext_group:
                    continue
                addr_a, size_a = exe_by_name[caller]
                addr_b, size_b = exe_by_name[callee]
                page_dist = abs((addr_a >> 12) - (addr_b >> 12))
                if page_dist == 0 or size_a + size_b > max_cluster_bytes:
                    continue
                key = (caller, callee)
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                da = _dew_display_name(caller)
                warnings.append({
                    "caller": da,
                    "callee": callee,
                    "relation": "external_call",
                    "page_distance": page_dist,
                    "byte_distance": abs(addr_a - addr_b),
                    "combined_bytes": size_a + size_b,
                    "hot_share": (samples[caller] + samples[callee]) / total_samples,
                    "suggested_group": ext_group,
                    "hint": f'add `#locality("{ext_group}")` to `{da}` to co-locate with external `{callee}`',
                })

    # 2. Co-hot current-package callees invoked from the same hot caller (including bench entry)
    for caller in sorted(hot | {bench_sym}):
        callees = sorted(c for c in call_edges.get(caller, ()) if c in pkg_funcs and c in hot)
        for i in range(len(callees)):
            for j in range(i + 1, len(callees)):
                consider_pkg_pair(callees[i], callees[j], "co_hot")

    warnings.sort(key=lambda w: (-w["hot_share"], -w["page_distance"], w["caller"], w["callee"]))
    return warnings[:5]


def build_measure_helper(work: Path, env: dict[str, str]) -> Path | None:
    src = ROOT / "scripts" / "measure_process.c"
    cc = shutil.which("clang", path=env.get("PATH")) or shutil.which("cc", path=env.get("PATH")) or shutil.which("gcc", path=env.get("PATH"))
    if not src.is_file() or not cc:
        return None
    helper = work / "measure_process"
    res = subprocess.run((cc, "-O2", str(src), "-o", str(helper)), capture_output=True)
    return helper if res.returncode == 0 else None


def run_with_rusage(command: tuple, cwd: Path, env: dict[str, str], measure_helper: Path | None = None) -> tuple[int, bytes, bytes, int]:
    """Run command capturing stdout, stderr, returncode, and true peak RSS in bytes."""
    if measure_helper is not None:
        res = subprocess.run((str(measure_helper), *command), cwd=cwd, env=env, capture_output=True)
        rss_bytes = 0
        cleaned_err = []
        for line in res.stderr.splitlines(keepends=True):
            m = re.fullmatch(rb"measured (\d+) (\d+)\r?\n?", line)
            if m:
                rss_bytes = int(m.group(2))
            else:
                cleaned_err.append(line)
        return res.returncode, res.stdout, b"".join(cleaned_err), rss_bytes
    proc = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if hasattr(os, "wait4"):
        import selectors
        out_fd, err_fd = proc.stdout, proc.stderr
        assert out_fd is not None and err_fd is not None
        sel = selectors.DefaultSelector()
        out_chunks: list[bytes] = []
        err_chunks: list[bytes] = []
        sel.register(out_fd, selectors.EVENT_READ, out_chunks)
        sel.register(err_fd, selectors.EVENT_READ, err_chunks)
        try:
            while sel.get_map():
                for key, _ in sel.select():
                    chunk = os.read(key.fd, 65536)
                    if chunk:
                        key.data.append(chunk)
                    else:
                        sel.unregister(key.fileobj)
        finally:
            sel.close()
            out_fd.close()
            err_fd.close()
        _, status, rusage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        rss_bytes = int(rusage.ru_maxrss * (1 if sys.platform == "darwin" else 1024))
        return proc.returncode, b"".join(out_chunks), b"".join(err_chunks), rss_bytes
    stdout_data, stderr_data = proc.communicate()
    return proc.returncode or 0, stdout_data, stderr_data, 0


def parse_bench_line(stdout: bytes) -> tuple[int, int, list[int]]:
    for line in stdout.decode("utf-8", errors="replace").splitlines():
        if line.startswith("DEW_BENCH "):
            fields = line.split()
            if len(fields) >= 4:
                iters = int(fields[1])
                root_bytes = int(fields[2])
                raw_samples = [int(x) for x in fields[3:]]
                return iters, root_bytes, raw_samples
    raise ValueError(f"benchmark process did not emit a DEW_BENCH measurement line (stdout={stdout!r})")


def resolve_runner(defines: dict[str, str], *, require_execution: bool = True):
    if defines.get("target") == "wasm-wasi":
        defines["target"] = "wasm32-wasi"
    host_arch = native_host_arch()
    host_os = native_host_os()
    default_target = "wasm32-wasi" if defines.get("runtime") in ("wasmtime", "slipstream") else host_arch
    target = defines.setdefault("target", default_target).removesuffix("-fp16")
    runtime = defines.setdefault("runtime", "wasmtime" if target == "wasm32-wasi" else "native")

    if runtime in ("wasmtime", "slipstream"):
        if target != "wasm32-wasi":
            raise ValueError(f"-Druntime={runtime} requires a wasm32-wasi target")
        return None, runtime, target, ()
    if runtime in ("native", "qemu"):
        target_platform = f"{host_os}-{target}"
        if target_platform not in FORMATS:
            raise ValueError(f"unsupported benchmark platform {target_platform!r}")
        if not require_execution:
            return target_platform, "list-only", target, ()
        if target == host_arch and runtime == "native":
            return target_platform, "native", target, ()
        if host_os == "linux" and target in ("aarch64", "riscv64"):
            qemu = shutil.which(f"qemu-{target}") or shutil.which(f"qemu-{target}-static")
            if not qemu:
                raise ValueError(f"cross-benchmarking {target} requires qemu-{target} or qemu-{target}-static")
            launcher = (qemu, "-cpu", "rv64,v=true,vext_spec=v1.0,vlen=128,elen=64") if target == "riscv64" else (qemu,)
            return target_platform, f"qemu-{target}", target, launcher
        raise ValueError(f"cannot execute {target_platform} benchmarks on {host_os}-{host_arch}")
    raise ValueError(f"unknown bench runtime {runtime!r}, expected native, qemu, wasmtime, or slipstream")


def run_benchmarks(args) -> int:
    defines, wasi2 = parse_defines(
        args.defines,
        target=getattr(args, "target", None),
        os_name=getattr(args, "os_name", None),
        runner=getattr(args, "runner", None),
    )

    target_platform, runner_label, target, launcher = resolve_runner(
        defines, require_execution=not args.list
    )
    compiler = (args.compiler or default_compiler()).resolve(strict=True)
    lockfile = args.lockfile.resolve() if args.lockfile else None
    if target_platform is None and has_native_link_flags(args):
        raise ValueError("native linking flags require a native benchmark target")
    raw_sources = expand_sources(args.sources) if args.sources else []
    discovered = not raw_sources
    project, sources = (Path.cwd(), raw_sources) if raw_sources else bench_project_sources(Path.cwd())
    sources = resolve_stdlib_sources(
        project,
        sources,
        auto_stdlib=not getattr(args, "no_auto_stdlib", False),
        discovered=discovered,
    )
    env = tool_environment()
    options = build_compiler_flags(args, defines)
    module_sources = parse_module_specs(getattr(args, "module_sources", ()))
    bench_config = f"{args.samples},{args.sample_ms},{args.warmup_ms}"

    baseline_map: dict[str, dict] = {}
    if args.compare:
        baseline_data = json.loads(args.compare.read_text(encoding="utf-8"))
        for entry in baseline_data.get("benchmarks", []):
            baseline_map[entry["name"]] = entry

    with tempfile.TemporaryDirectory(prefix="dewdrop-bench-") as directory:
        work = Path(directory)
        artifact = work / "benches"
        source_args = compiler_source_args(project, sources, module_sources)
        with artifact.open("wb") as output:
            subprocess.run((compiler, "--bench", *options, *source_args), cwd=project, stdout=output, check=True)
        cases = bench_cases(artifact.read_bytes(), target_platform)
        if args.filter:
            needle = args.filter.lower()
            cases = [c for c in cases if needle in c[2].lower()]

        if args.list:
            for _, _, desc in cases:
                print(desc)
            return 0

        if not cases:
            print("No matching Dew benchmarks found.")
            return 0

        if target_platform is None:
            linker = [sys.executable, str(ROOT / "scripts" / "link_wasm.py")]
            if wasi2:
                linker.append("--wasi2")
            executable = work / "bench.wasm"
            if runner_label == "slipstream":
                command = (env.get("DEW_SLIPSTREAM", "slip"), "run", "--dir=.=.", str(executable))
            elif wasi2:
                command = ("wasmtime", "run", "-W", "multi-memory=y", "--dir=.",
                           "-S", "inherit-network=y", "-S", "allow-ip-name-lookup=y", str(executable))
            else:
                command = ("wasmtime", "run", "-W", "multi-memory=y", "--dir=.", str(executable))
            linker.extend((str(artifact), str(executable), "--runtime-dew", str(compiler), "--bench-config", bench_config))
            if lockfile:
                linker.extend(("--lockfile", str(lockfile)))
        else:
            executable = work / ("bench.exe" if target_platform.startswith("windows-") else "bench")
            command = (*launcher, str(executable))
            linker = dewlink_command(target_platform, artifact, executable, "--runtime-dew", compiler,
                                     "--bench-config", bench_config,
                                     *native_link_cli_args(args, resolve_paths=True), root=ROOT)

        measure_helper = build_measure_helper(work, env)
        results = []
        all_warnings: list[tuple[str, list[dict]]] = []
        check_locality = (
            not getattr(args, "no_locality_hints", False)
            and target_platform is not None
            and target_platform.startswith("linux-")
            and runner_label == "native"
        )
        pkg_funcs: dict[str, dict] = {}
        call_edges: dict[str, set[str]] = {}
        ext_groups: dict[str, str] = {}
        if check_locality:
            machine = FORMATS[target_platform][0]
            art_bytes = artifact.read_bytes()
            pkg_funcs = package_function_metadata(art_bytes, machine)
            call_edges = package_call_edges(artifact, art_bytes, machine, env)
            ext_groups = external_locality_groups(art_bytes, machine, lockfile, target_platform)
        target_desc = target_platform or "wasm32-wasi"
        if not args.json:
            print(
                f"Dew benchmarks (target={target_desc}, runner={runner_label}, "
                f"samples={args.samples}, sample={args.sample_ms}ms, warmup={args.warmup_ms}ms)\n",
                flush=True,
            )
            name_width = max(20, min(42, max(len(c[2]) for c in cases) + 2))
            hdr = (
                f"{'Benchmark':<{name_width}} {'Median':>10} {'+/- MAD':>11} "
                f"{'Min .. p95':>21} {'Ops/s':>10} {'Root/op':>8} {'Peak RSS':>9}"
            )
            if args.compare:
                hdr += "  Change vs baseline"
            print(hdr, flush=True)
            print("-" * len(hdr), flush=True)

        for _, symbol, description in cases:
            subprocess.run((*linker, "--bench-entry", symbol), cwd=project, env=env, check=True)
            rc, stdout_data, stderr_data, rss_bytes = run_with_rusage(command, project, env, measure_helper)
            if rc != 0:
                sys.stderr.buffer.write(stderr_data)
                sys.stderr.buffer.flush()
                raise RuntimeError(f"benchmark {description!r} failed with exit code {rc}")
            iters, root_bytes, raw_samples = parse_bench_line(stdout_data)
            ns_per_op = [s / iters for s in raw_samples]
            stats = summarize_samples(ns_per_op)
            record = {
                "name": description,
                "iters": iters,
                "root_bytes_per_op": root_bytes,
                "peak_rss_bytes": rss_bytes,
                "samples_ns_per_op": ns_per_op,
                **stats,
            }

            cmp_text = ""
            if args.compare and description in baseline_map:
                base_samples = baseline_map[description].get("samples_ns_per_op", [])
                if base_samples:
                    delta_pct, ci_lo, ci_hi = bootstrap_median_pct_ci(base_samples, ns_per_op)
                    pval = mann_whitney_u_pvalue(base_samples, ns_per_op)
                    if pval < 0.05 and ci_hi < 0.0:
                        verdict = "faster"
                    elif pval < 0.05 and ci_lo > 0.0:
                        verdict = "slower"
                    else:
                        verdict = "no change"
                    record["comparison"] = {
                        "delta_pct": delta_pct,
                        "ci95_low_pct": ci_lo,
                        "ci95_high_pct": ci_hi,
                        "p_value": pval,
                        "verdict": verdict,
                    }
                    p_str = "p<0.001" if pval < 0.001 else f"p={pval:.3f}"
                    sign = "+" if delta_pct > 0 else ""
                    cmp_text = f"  {sign}{delta_pct:.1f}% [{ci_lo:+.1f}%, {ci_hi:+.1f}%] ({p_str}, {verdict})"
            elif args.compare:
                cmp_text = "  (new)"

            if check_locality and pkg_funcs:
                machine = FORMATS[target_platform][0]
                exe_by_name, exe_ranges = executable_function_layout(executable, machine)
                samples, total_samples = sample_bench_hotspots(executable, project, env, exe_ranges)
                loc_warnings = detect_locality_warnings(
                    symbol, pkg_funcs, call_edges, ext_groups, exe_by_name, samples, total_samples
                )
                if loc_warnings:
                    record["locality_warnings"] = loc_warnings
                    all_warnings.append((description, loc_warnings))

            results.append(record)
            if not args.json:
                label = description if len(description) <= name_width - 1 else description[: name_width - 2] + "…"
                min_p95 = f"{format_ns(stats['min_ns']).strip()} .. {format_ns(stats['p95_ns']).strip()}"
                print(
                    f"{label:<{name_width}} {format_ns(stats['median_ns']):>10} "
                    f"{'+/- ' + format_ns(stats['mad_ns']).strip():>11} "
                    f"{min_p95:>21} {format_ops(stats['ops_per_sec']):>10} "
                    f"{format_bytes(root_bytes):>8} {format_bytes(rss_bytes):>9}{cmp_text}",
                    flush=True,
                )

        if not args.json and all_warnings:
            print()
            for bench_name, warns in all_warnings:
                print(f'warning: locality opportunity in benchmark "{bench_name}"')
                for w in warns:
                    pages = "1 page" if w["page_distance"] == 1 else f'{w["page_distance"]} pages'
                    rel = f'`{w["caller"]}` -> `{w["callee"]}`' if w["relation"] != "co_hot" else f'`{w["caller"]}` and `{w["callee"]}`'
                    print(
                        f'  hot {rel} cross {pages} ({format_bytes(w["byte_distance"])} apart; '
                        f'combined {format_bytes(w["combined_bytes"])})'
                    )
                    print(f'  hint: {w["hint"]}')

    payload = {
        "schema": "dew-bench-v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "target": target_platform or "wasm32-wasi",
        "runner": runner_label,
        "host": f"{py_platform.system().lower()}-{py_platform.machine().lower()}",
        "config": {"samples": args.samples, "sample_ms": args.sample_ms, "warmup_ms": args.warmup_ms},
        "benchmarks": results,
    }
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if not args.json:
            print(f"\nSaved baseline to {args.save}")
    if args.json:
        print(json.dumps(payload, indent=2))
    return 0


def main(argv=None, *, prog=None):
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("sources", nargs="*", type=Path,
                        help="source files or @response-files (default: discover project sources)")
    parser.add_argument("-k", "--filter", help="only run benchmarks matching this substring")
    parser.add_argument("--samples", type=int, default=25, help="timed samples per benchmark (default: 25, max: 256)")
    parser.add_argument("--sample-ms", type=int, default=15, help="target duration per sample in ms (default: 15)")
    parser.add_argument("--warmup-ms", type=int, default=20, help="warmup & calibration duration in ms (default: 20)")
    parser.add_argument("-o", "--output", "--save", dest="save", type=Path, metavar="FILE",
                        help="save benchmark results and samples as a JSON baseline")
    parser.add_argument("--compare", type=Path, metavar="FILE", help="compare against a saved JSON baseline")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON output")
    parser.add_argument("--list", action="store_true", help="list discovered benchmarks without running them")
    parser.add_argument("--no-locality-hints", action="store_true",
                        help="disable post-run current-package #locality suggestion warnings")
    add_target_options(parser, with_runner=True)
    add_compiler_options(parser, default_compiler=default_compiler())
    add_native_link_options(parser, include_macos_sdk=False)
    args = parser.parse_intermixed_args(argv)
    if args.samples < 1 or args.samples > 256:
        parser.error("--samples must be between 1 and 256")
    if args.sample_ms < 1 or args.warmup_ms < 1:
        parser.error("--sample-ms and --warmup-ms must be positive")
    try:
        return run_benchmarks(args)
    except subprocess.CalledProcessError as error:
        return error.returncode if error.returncode > 0 else 1
    except (OSError, ValueError, KeyError, RuntimeError, struct.error) as error:
        parser.exit(1, f"dew bench: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
