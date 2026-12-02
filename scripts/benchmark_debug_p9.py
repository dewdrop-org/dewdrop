"""Phase 9 (T97) performance, memory, and overhead benchmark suite for Dewdrop debugging."""

import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from check_debug_probe import DapClient, TIMEOUT, expect, run
from dwarf_elf import DebugElf
from link_native import object_sections


def percentile(samples, pct):
    ordered = sorted(samples)
    if not ordered:
        return 0.0
    idx = min(len(ordered) - 1, max(0, int((pct / 100.0) * len(ordered) + 0.999999) - 1))
    return ordered[idx]


def summarize(samples):
    return {
        "n": len(samples),
        "min_ms": round(min(samples), 2),
        "median_ms": round(statistics.median(samples), 2),
        "p95_ms": round(percentile(samples, 95), 2),
        "max_ms": round(max(samples), 2),
    }


def build_measurer(work):
    binary = work / "measure_process"
    cc = os.environ.get("CC") or ("clang" if subprocess.run(("which", "clang"), capture_output=True).returncode == 0 else "cc")
    subprocess.run((cc, "-O2", str(ROOT / "scripts/measure_process.c"), "-o", str(binary)), check=True)
    return binary


def run_measured(measurer, cmd, *, cwd=ROOT, stdout_path=None, expected_rc=0):
    """Run cmd through measure_process and return (wall_ms, max_rss_kib)."""
    out_file = open(stdout_path, "wb") if stdout_path else subprocess.DEVNULL
    try:
        proc = subprocess.run([str(measurer), *cmd], cwd=cwd, stdout=out_file, stderr=subprocess.PIPE)
        if proc.returncode != expected_rc:
            raise RuntimeError(
                f"command {cmd} exited {proc.returncode} (expected {expected_rc}): "
                f"{proc.stderr.decode(errors='replace')}"
            )
        lines = [line for line in proc.stderr.decode("utf-8", errors="replace").splitlines() if line.startswith("measured ")]
        if not lines:
            raise RuntimeError(f"missing measured line from measure_process: {proc.stderr!r}")
        _, elapsed_ns, rss_bytes = lines[-1].split()
        return int(elapsed_ns) / 1_000_000.0, int(rss_bytes) // 1024
    finally:
        if stdout_path:
            out_file.close()


def self_host_sources():
    return [ROOT / "self_host" / line.strip()
            for line in (ROOT / "self_host/sources.txt").read_text(encoding="utf-8").splitlines()
            if line.strip()]


def bench_compiler_overhead(measurer, compiler, work, reps=7):
    sources = [str(p) for p in self_host_sources()]
    modes = [
        ("release_none", ["--opt=release", "--debug-info=none", "--debug-runtime=off"]),
        ("release_full", ["--opt=release", "--debug-info=full", "--debug-runtime=off"]),
        ("debug_full", ["--opt=debug", "--debug-info=full", "--debug-runtime=off"]),
        ("debug_full_inspect", ["--opt=debug", "--debug-info=full", "--debug-runtime=inspect"]),
    ]
    results = {}
    for name, flags in modes:
        obj_path = work / f"self_host_{name}.o"
        cmd = [str(compiler), "-Dtarget=x86_64", "-Dos=linux", *flags, *sources]
        # Warmup
        run_measured(measurer, cmd, stdout_path=obj_path)
        walls = []
        rss_vals = []
        for _ in range(reps):
            w, r = run_measured(measurer, cmd, stdout_path=obj_path)
            walls.append(w)
            rss_vals.append(r)
        obj_bytes = obj_path.read_bytes()
        elf = DebugElf(obj_bytes)
        text_bytes = elf.sections[elf.by_name[".text"]][5]
        dew_debug_bytes = elf.sections[elf.by_name[".dew.debug"]][5] if ".dew.debug" in elf.by_name else 0

        # Also measure full linked self-host binary via scripts/build_self_host.py
        bin_path = work / f"dewdrop_{name}"
        opt_val = "release" if name.startswith("release") else "debug"
        dbg_val = "none" if name == "release_none" else "full"
        rt_val = "inspect" if name.endswith("inspect") else "off"
        link_cmd = [
            sys.executable, str(ROOT / "scripts/build_self_host.py"),
            "--dew-compiler", str(compiler),
            "--opt", opt_val, "--debug-info", dbg_val,
            "--debug-runtime", rt_val,
            "linux-x86_64", str(bin_path),
        ]
        link_wall, _ = run_measured(measurer, link_cmd)
        bin_bytes = bin_path.read_bytes()
        sections = object_sections(bin_bytes, 62, kind=2)
        linked_text = len(sections.get(".text", (0, b""))[1])
        linked_debug = sum(len(data) for sec_name, (_, data) in sections.items() if sec_name.startswith(".debug"))
        results[name] = {
            "flags": flags,
            "compile_wall": summarize(walls),
            "compile_rss_kib_median": int(statistics.median(rss_vals)),
            "compile_rss_kib_max": max(rss_vals),
            "obj_bytes": len(obj_bytes),
            "obj_text_bytes": text_bytes,
            "obj_dew_debug_bytes": dew_debug_bytes,
            "full_build_wall_ms": round(link_wall, 2),
            "binary_bytes": len(bin_bytes),
            "binary_text_bytes": linked_text,
            "binary_debug_bytes": linked_debug,
            "binary_path": str(bin_path),
        }

    base_wall = results["release_none"]["compile_wall"]["median_ms"]
    base_rss = results["release_none"]["compile_rss_kib_median"]
    for name, entry in results.items():
        entry["compile_wall_ratio_vs_release"] = round(entry["compile_wall"]["median_ms"] / base_wall, 3)
        entry["compile_rss_ratio_vs_release"] = round(entry["compile_rss_kib_median"] / base_rss, 3)
    return results


def bench_runtime_execution(measurer, compiler, compiler_builds, work, reps=7):
    # 1. Self-host compiler workload: compile all 35 self_host/*.dew files with each built compiler
    sources = [str(p) for p in self_host_sources()]
    compiler_exec = {}
    for name in ("release_none", "release_full", "debug_full", "debug_full_inspect"):
        bin_path = compiler_builds[name]["binary_path"]
        out_obj = work / f"exec_{name}.o"
        cmd = [bin_path, "-Dtarget=x86_64", "-Dos=linux", *sources]
        run_measured(measurer, cmd, stdout_path=out_obj)
        walls = []
        rss = []
        for _ in range(reps):
            w, r = run_measured(measurer, cmd, stdout_path=out_obj)
            walls.append(w)
            rss.append(r)
        compiler_exec[name] = {
            "wall": summarize(walls),
            "rss_kib_median": int(statistics.median(rss)),
        }
    base_c = compiler_exec["release_none"]["wall"]["median_ms"]
    for entry in compiler_exec.values():
        entry["ratio_vs_release"] = round(entry["wall"]["median_ms"] / base_c, 3)

    # 2. Standalone checked-array compute workload (1M loop iterations + array operations)
    workload_src = work / "bench_workload.dew"
    workload_src.write_text(
        "fn work_pass(rounds: U32) -> U32 {\n"
        "    let arr: Array<U32> = [1u32, 2u32, 3u32, 4u32]\n"
        "    var i: U32 = 0u32\n"
        "    while i < 200u32 {\n"
        "        arr.push(i * 7u32 + 3u32)\n"
        "        i = i + 1u32\n"
        "    }\n"
        "    var acc: U32 = 0u32\n"
        "    var r: U32 = 0u32\n"
        "    while r < rounds {\n"
        "        var j: U32 = 0u32\n"
        "        while j < 200u32 {\n"
        "            acc = acc + arr[j]\n"
        "            j = j + 1u32\n"
        "        }\n"
        "        r = r + 1u32\n"
        "    }\n"
        "    acc & 127u32\n"
        "}\n"
        "\n"
        "pub fn main() -> U32 {\n"
        "    work_pass(5000u32)\n"
        "}\n",
        encoding="utf-8",
    )
    app_exec = {}
    for name, opt, dbg, rt in (
        ("release_full_off", "release", "full", "off"),
        ("release_full_inspect", "release", "full", "inspect"),
        ("debug_full_inspect", "debug", "full", "inspect"),
    ):
        bin_path = work / f"workload_{name}"
        run(sys.executable, ROOT / "scripts/build_debug.py",
            "--compiler", compiler, "--platform", "linux-x86_64",
            "--source", workload_src, "--opt", opt, "--debug-info", dbg,
            "--debug-runtime", rt, "--output", bin_path)
        proc = subprocess.run([str(bin_path)], capture_output=True)
        exit_code = proc.returncode
        walls = []
        rss = []
        for _ in range(reps):
            w, r = run_measured(measurer, [str(bin_path)], expected_rc=exit_code)
            walls.append(w)
            rss.append(r)
        app_exec[name] = {
            "exit_code": exit_code,
            "wall": summarize(walls),
            "rss_kib_median": int(statistics.median(rss)),
        }
    base_a = app_exec["release_full_off"]["wall"]["median_ms"]
    for entry in app_exec.values():
        entry["ratio_vs_release"] = round(entry["wall"]["median_ms"] / base_a, 3)

    return {"self_host_compile_full": compiler_exec, "checked_array_loop": app_exec}


def bench_interactive_dap(compiler, work, launch_reps=7, step_reps=15, pause_reps=10):
    # Build probe binary with 120-element checked array and loop for stepping
    probe_src = work / "dap_bench_probe.dew"
    probe_src.write_text(
        "pub fn main() -> U32 {\n"
        "    let items: Array<U32> = [7u32]\n"
        "    var i: U32 = 1u32\n"
        "    while i < 120u32 {\n"
        "        items.push(i * 3u32 + 7u32)\n"
        "        i = i + 1u32\n"
        "    }\n"
        "    var acc: U32 = 0u32\n"
        "    var step: U32 = 0u32\n"
        "    while step < 30u32 {\n"
        "        acc = acc + items[step]\n"
        "        step = step + 1u32\n"
        "    }\n"
        "    acc & 127u32\n"
        "}\n",
        encoding="utf-8",
    )
    probe_bin = work / "dap_bench_probe"
    run(sys.executable, ROOT / "scripts/build_debug.py",
        "--compiler", compiler, "--platform", "linux-x86_64",
        "--source", probe_src, "--debug-runtime", "inspect",
        "--output", probe_bin)

    # Build spin-loop binary for pause latency
    spin_src = work / "dap_bench_spin.dew"
    spin_src.write_text(
        "pub fn main() -> U32 {\n"
        "    var i: U64 = 0u64\n"
        "    while i < 50000000000u64 {\n"
        "        i = i + 1u64\n"
        "    }\n"
        "    0u32\n"
        "}\n",
        encoding="utf-8",
    )
    spin_bin = work / "dap_bench_spin"
    run(sys.executable, ROOT / "scripts/build_debug.py",
        "--compiler", compiler, "--platform", "linux-x86_64",
        "--source", spin_src, "--debug-runtime", "inspect",
        "--output", spin_bin)

    adapter_cmd = (sys.executable, "-m", "debugger.adapter")

    # 1. Small-program debug launch latency (configurationDone -> first stopped)
    launch_ms = []
    for _ in range(launch_reps):
        with subprocess.Popen(adapter_cmd, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            client = DapClient(proc)
            try:
                client.request("initialize", adapterID="dewdrop")
                client.request("launch", program=str(probe_bin), stopOnEntry=False)
                client.event("initialized")
                bps = client.request("setBreakpoints", source={"path": str(probe_src)}, breakpoints=[{"line": 10}])["breakpoints"]
                expect(bps[0]["verified"], True)
                t0 = time.perf_counter()
                client.request("configurationDone")
                stopped = client.event("stopped")
                launch_ms.append((time.perf_counter() - t0) * 1000.0)
                expect(stopped["reason"], "breakpoint")
                client.request("disconnect", terminateDebuggee=True)
            finally:
                proc.stdin.close()
                expect(proc.wait(timeout=TIMEOUT), 0)

    # 2. Step latency, 100-child first value page latency, and failed inspection latency
    step_ms = []
    page100_ms = []
    failed_inspect_ms = []
    with subprocess.Popen(adapter_cmd, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        client = DapClient(proc)
        try:
            client.request("initialize", adapterID="dewdrop")
            client.request("launch", program=str(probe_bin), stopOnEntry=False)
            client.event("initialized")
            bps = client.request("setBreakpoints", source={"path": str(probe_src)}, breakpoints=[{"line": 11}])["breakpoints"]
            expect(bps[0]["verified"], True)
            client.request("configurationDone")
            stopped = client.event("stopped")
            tid = stopped["threadId"]
            # Clear breakpoint so `next` steps cleanly without re-hitting it
            client.request("setBreakpoints", source={"path": str(probe_src)}, breakpoints=[])

            frame = client.request("stackTrace", threadId=tid, levels=2)["stackFrames"][0]
            scopes = client.request("scopes", frameId=frame["id"])["scopes"]
            locals_ref = next(s["variablesReference"] for s in scopes if s["name"] == "Locals")
            local_vars = client.request("variables", variablesReference=locals_ref)["variables"]
            arr_ref = next(v["variablesReference"] for v in local_vars if v["name"] == "items")

            # Measure first value page read for 100 simple children
            for _ in range(step_reps):
                t0 = time.perf_counter()
                page = client.request("variables", variablesReference=arr_ref, start=0, count=100)["variables"]
                page100_ms.append((time.perf_counter() - t0) * 1000.0)
                expect(len(page), 100)
                expect(page[0]["value"], "7")
                expect(page[99]["value"], "304")

            # Measure failed/blocked inspection error time (invalid handle, OOB index, unknown binding)
            for idx in range(step_reps):
                t0 = time.perf_counter()
                if idx % 3 == 0:
                    seq = client.send("variables", variablesReference=999999)
                elif idx % 3 == 1:
                    seq = client.send("evaluate", expression="items[999]", context="watch", frameId=frame["id"])
                else:
                    seq = client.send("evaluate", expression="nonexistent_var + 1u32", context="watch", frameId=frame["id"])
                reply = client.receive(lambda m: m.get("request_seq") == seq)
                failed_inspect_ms.append((time.perf_counter() - t0) * 1000.0)
                expect(reply["success"], False)

            # Measure ordinary source step latency
            for _ in range(step_reps):
                t0 = time.perf_counter()
                client.request("next", threadId=tid)
                client.event("continued")
                ev = client.event("stopped")
                step_ms.append((time.perf_counter() - t0) * 1000.0)
                expect(ev["reason"], "step")

            client.request("disconnect", terminateDebuggee=True)
        finally:
            proc.stdin.close()
            expect(proc.wait(timeout=TIMEOUT), 0)

    # 3. Pause latency on executing loop
    pause_ms = []
    with subprocess.Popen(adapter_cmd, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        client = DapClient(proc)
        try:
            client.request("initialize", adapterID="dewdrop")
            client.request("launch", program=str(spin_bin), stopOnEntry=True)
            client.event("initialized")
            client.request("configurationDone")
            entry = client.event("stopped")
            tid = entry["threadId"]
            for _ in range(pause_reps):
                client.request("continue", threadId=tid)
                client.event("continued")
                time.sleep(0.03)
                t0 = time.perf_counter()
                client.request("pause", threadId=tid)
                ev = client.event("stopped")
                pause_ms.append((time.perf_counter() - t0) * 1000.0)
                expect(ev["reason"], "pause")
            client.request("disconnect", terminateDebuggee=True)
        finally:
            proc.stdin.close()
            expect(proc.wait(timeout=TIMEOUT), 0)

    return {
        "launch_to_first_stop": {**summarize(launch_ms), "budget_ms": 2000},
        "pause_executing_loop": {**summarize(pause_ms), "budget_p95_ms": 500},
        "source_step_next": {**summarize(step_ms), "budget_p95_ms": 250},
        "first_value_page_100_children": {**summarize(page100_ms), "budget_p95_ms": 250},
        "failed_inspection_error": {**summarize(failed_inspect_ms), "budget_ms": 1000},
    }


def environment_info():
    commit = subprocess.check_output(("git", "rev-parse", "--short=12", "HEAD"), cwd=ROOT, text=True).strip()
    lldb_ver = subprocess.check_output((sys.executable, "-m", "debugger.adapter", "--check-engine"), cwd=ROOT, text=True).strip()
    cpu_model = "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {
        "commit": commit,
        "os": platform.platform(),
        "machine": platform.machine(),
        "cpu_model": cpu_model,
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "lldb": lldb_ver,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--reps", type=int, default=7)
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()

    env = environment_info()
    print(f"Benchmarking Dewdrop P9 debug metrics on {env['cpu_model']} ({env['machine']}, commit {env['commit']})")
    with tempfile.TemporaryDirectory(prefix="dew-p9-bench-") as directory:
        work = Path(directory)
        measurer = build_measurer(work)
        compiler_overhead = bench_compiler_overhead(measurer, args.compiler, work, reps=args.reps)
        runtime_exec = bench_runtime_execution(measurer, args.compiler, compiler_overhead, work, reps=args.reps)
        interactive = bench_interactive_dap(args.compiler, work)

    # Strip temporary binary paths before reporting
    for entry in compiler_overhead.values():
        entry.pop("binary_path", None)

    report = {
        "environment": env,
        "compiler_self_host_overhead": compiler_overhead,
        "runtime_execution_overhead": runtime_exec,
        "interactive_dap_latency": interactive,
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print("\n=== Compiler Build Overhead (35-file self_host/ on linux-x86_64) ===")
    for name, entry in compiler_overhead.items():
        print(
            f"  {name:20s} wall={entry['compile_wall']['median_ms']:6.1f} ms "
            f"(p95={entry['compile_wall']['p95_ms']:6.1f}, {entry['compile_wall_ratio_vs_release']:.2f}x) "
            f"rss={entry['compile_rss_kib_median']:6d} KiB ({entry['compile_rss_ratio_vs_release']:.2f}x) "
            f"text={entry['obj_text_bytes']:7d} B dew_dbg={entry['obj_dew_debug_bytes']:7d} B "
            f"dwarf={entry['binary_debug_bytes']:8d} B"
        )

    print("\n=== Interactive DAP Latency Budgets (T97) ===")
    for name, entry in interactive.items():
        budget = entry.get("budget_p95_ms") or entry.get("budget_ms")
        status = "PASS" if entry["p95_ms"] <= budget else "OVER"
        print(
            f"  {name:32s} median={entry['median_ms']:6.2f} ms  p95={entry['p95_ms']:6.2f} ms  "
            f"max={entry['max_ms']:6.2f} ms  budget<={budget} ms [{status}]"
        )

    print("\n=== Runtime Execution Overhead ===")
    for group, entries in runtime_exec.items():
        print(f"  [{group}]")
        for name, entry in entries.items():
            print(
                f"    {name:20s} median={entry['wall']['median_ms']:6.2f} ms "
                f"(p95={entry['wall']['p95_ms']:6.2f}, {entry['ratio_vs_release']:.2f}x) "
                f"rss={entry['rss_kib_median']:6d} KiB"
            )

    # Assert interactive budgets pass
    assert interactive["launch_to_first_stop"]["p95_ms"] <= 2000, "launch latency exceeded 2s budget"
    assert interactive["pause_executing_loop"]["p95_ms"] <= 500, "pause p95 latency exceeded 500ms budget"
    assert interactive["source_step_next"]["p95_ms"] <= 250, "step p95 latency exceeded 250ms budget"
    assert interactive["first_value_page_100_children"]["p95_ms"] <= 250, "100-child page p95 latency exceeded 250ms budget"
    assert interactive["failed_inspection_error"]["p95_ms"] <= 1000, "failed inspection exceeded 1s budget"
    print("\nAll interactive P9 latency budgets PASSED.")


if __name__ == "__main__":
    main()
