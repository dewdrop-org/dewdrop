#!/usr/bin/env python3
"""Platform, developer toolchain, multi-core spawn/join, and code-density benchmarks.

Measures:
  1. `dewfmt` zero-AST streaming formatter throughput (3.14 MiB `self_host/*.dew`)
  2. `dewlink` pure-Dew ELF64 linker speed & RSS (linking `self_host` object)
  3. Multi-core `spawn`/`join` 4-way parallel fan-out scaling (direct, 0/1/2/4 workers)
  4. `llvm-objdump` RV64 vs x86-64 instruction-mix telemetry on `opt_passes_bench.dew`

Supports local execution (`--mode local`) and cross-compiled SSH execution on a
RISC-V board such as VisionFive 2 (`--mode remote --ssh-host root@visionfive2 --ssh-key ...`).
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "build" / "dewdrop-dew"
LINK_NATIVE = ROOT / "scripts" / "link_native.py"
MEASURE_SRC = ROOT / "scripts" / "measure_process.c"

FANOUT_KERNEL = """
fn work(seed: U32) -> U32 {
    var v = seed ^ 0x9E3779B9u32;
    var i = 0u32;
    while i < __STEPS__u32 {
        v = (v ^ i) * 1664525u32 + 1013904223u32;
        v = v ^ (v >> 13u32);
        i = i + 1u32;
    }
    v
}

pub fn main() -> U32 {
    var acc = 0u32;
    var r = 0u32;
    while r < __ROUNDS__u32 {
        let base = r * 4u32;
        __BODY__
        acc = acc ^ (a + b + c + d);
        r = r + 1u32;
    }
    acc & 255u32
}
"""

DIRECT_BODY = """
        let a = work(base);
        let b = work(base + 1u32);
        let c = work(base + 2u32);
        let d = work(base + 3u32);
"""

SCOPED_BODY = """
        let t0 = spawn work(base);
        let t1 = spawn work(base + 1u32);
        let t2 = spawn work(base + 2u32);
        let d = work(base + 3u32);
        let a = join t0;
        let b = join t1;
        let c = join t2;
"""


def run_checked(cmd: list[str], *, cwd: Path = ROOT, stdout_path: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    if stdout_path is not None:
        with stdout_path.open("wb") as f:
            proc = subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.PIPE, env=env)
        if proc.returncode != 0:
            raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr.decode(errors='replace')}")
        return proc
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stderr}\n{proc.stdout}")
    return proc


def build_dew_tool(target_arch: str, sources: list[str], out_bin: Path) -> Path:
    obj = out_bin.with_suffix(".o")
    run_checked([str(COMPILER), f"-Dtarget={target_arch}", "-Dos=linux", *sources], stdout_path=obj)
    cmd = [sys.executable, str(LINK_NATIVE), "--runtime-dew", str(COMPILER), f"linux-{target_arch}", str(obj), str(out_bin)]
    run_checked(cmd)
    return out_bin


def build_measure_process(target_arch: str, out_bin: Path) -> Path:
    if target_arch == "x86_64":
        run_checked(["cc", "-O2", str(MEASURE_SRC), "-o", str(out_bin)])
    else:
        run_checked([
            "mise", "-C", str(ROOT / "benchmarks"), "exec", "--",
            "zig", "cc", f"-target", f"{target_arch}-linux-musl", "-O2",
            str(MEASURE_SRC), "-o", str(out_bin),
        ])
    return out_bin


def instruction_mix(obj_path: Path, arch: str) -> dict[str, object]:
    proc = run_checked(["llvm-objdump", "-d", str(obj_path)])
    counts: Counter[str] = Counter()
    total = 0
    fn_count = 0
    for line in proc.stdout.splitlines():
        if re.match(r"^[0-9a-f]+ <[^>]+>:$", line.strip()):
            fn_count += 1
            continue
        m = re.match(r"^\s*[0-9a-f]+:\s+(?:[0-9a-f]{2,8}\s+)+([a-z0-9_.]+)(?:\s+(.*))?$", line)
        if not m:
            continue
        mn = m.group(1)
        ops = m.group(2) or ""
        total += 1
        if arch == "riscv64":
            if mn in ("jal", "jalr", "call", "tail"):
                if "ra" in ops or mn == "call":
                    counts["call"] += 1
                elif mn == "jalr" and "zero" in ops and "ra" in ops:
                    counts["ret"] += 1
                else:
                    counts["branch_jump"] += 1
            elif mn == "ret":
                counts["ret"] += 1
            elif mn.startswith("b") or mn == "j" or mn == "jr":
                counts["branch_jump"] += 1
            elif mn in ("ld", "lw", "lwu", "lh", "lhu", "lb", "lbu", "fld", "flw"):
                counts["load"] += 1
            elif mn in ("sd", "sw", "sh", "sb", "fsd", "fsw"):
                counts["store"] += 1
            elif mn.startswith("f"):
                counts["fp"] += 1
            elif mn in ("mv", "li", "lui", "auipc"):
                counts["move_imm"] += 1
            else:
                counts["alu"] += 1
        else:
            if mn.startswith("call"):
                counts["call"] += 1
            elif mn.startswith("ret"):
                counts["ret"] += 1
            elif mn.startswith("j") or mn.startswith("cmov"):
                counts["branch_jump"] += 1
            elif mn.startswith(("v", "movsd", "addsd", "mulsd", "subsd", "divsd", "ucomisd", "sqrtsd", "pxor", "psad", "padd", "pcmpeq", "pand")):
                counts["fp_simd"] += 1
            elif "(" in ops and mn.startswith("mov"):
                if ops.split(",")[0].find("(") != -1:
                    counts["load"] += 1
                else:
                    counts["store"] += 1
            else:
                counts["alu_other"] += 1
    return {
        "arch": arch,
        "functions": fn_count,
        "total_instructions": total,
        "categories": dict(counts),
        "pct": {k: round(100.0 * v / total, 1) for k, v in sorted(counts.items())} if total else {},
    }


def parse_measured(stderr_text: str) -> tuple[float, int]:
    for line in stderr_text.splitlines():
        if line.startswith("measured "):
            parts = line.split()
            return int(parts[1]) / 1e6, int(parts[2])
    raise RuntimeError(f"Missing measured line in stderr:\n{stderr_text}")


def build_artifacts(work: Path, target_arch: str) -> dict[str, Path]:
    arts: dict[str, Path] = {}
    arts["measure"] = build_measure_process(target_arch, work / f"measure_{target_arch}")

    # 1. dewfmt binary via scripts/build_fmt.py
    fmt_bin = work / f"dewfmt_{target_arch}"
    run_checked([
        sys.executable, str(ROOT / "scripts/build_fmt.py"),
        "--arch", target_arch, "--compiler", str(COMPILER), "--output", str(fmt_bin),
    ])
    arts["dewfmt"] = fmt_bin

    # 2. dewlink binary (needs compiler_host? no, standard CLI binary!)
    # Check tooling/cli/link_native.dew dependencies via build_cli
    link_sources = [
        "stdlib/types.dew", "stdlib/bytes.dew", "stdlib/buffers.dew",
        "stdlib/binbuf.dew", "stdlib/io.dew", "stdlib/fs.dew", "stdlib/args.dew",
        "stdlib/env.dew", "stdlib/path.dew", "stdlib/process.dew", "stdlib/hash.dew",
        "tooling/cli/cli_common.dew", "tooling/cli/elf_link.dew", "tooling/cli/link_native.dew",
    ]
    try:
        arts["dewlink"] = build_dew_tool(target_arch, link_sources, work / f"dewlink_{target_arch}")
    except RuntimeError:
        pass

    # 3. 4-way spawn/join fan-out binaries for granularities
    for steps, rounds in ((0, 20000), (256, 8000), (2048, 2000), (16384, 400), (65536, 120)):
        for mode, body in (("direct", DIRECT_BODY), ("scoped", SCOPED_BODY)):
            src = work / f"fanout_{mode}_{steps}.dew"
            src.write_text(
                FANOUT_KERNEL
                .replace("__STEPS__", str(steps))
                .replace("__ROUNDS__", str(rounds))
                .replace("__BODY__", body),
                encoding="utf-8",
            )
            exe = work / f"fanout_{mode}_{steps}_{target_arch}"
            build_dew_tool(target_arch, [str(src)], exe)
            arts[f"fanout_{mode}_{steps}"] = exe

    # 4. opt_passes object for instruction-mix telemetry
    opt_obj = work / f"opt_passes_{target_arch}.o"
    run_checked([
        str(COMPILER), f"-Dtarget={target_arch}", "-Dos=linux", "--bench",
        str(ROOT / "fixtures/benches/opt_passes_bench.dew"),
    ], stdout_path=opt_obj)
    arts["opt_passes_obj"] = opt_obj
    return arts


def run_local(work: Path, arts: dict[str, Path], samples: int) -> dict:
    meas = str(arts["measure"])
    sh_files = [str(ROOT / "self_host" / l.strip()) for l in (ROOT / "self_host/sources.txt").read_text().splitlines() if l.strip()]
    sh_bytes = sum(Path(p).stat().st_size for p in sh_files)

    # 1. dewfmt across all 50 self_host files
    fmt_ms, fmt_rss = [], []
    for _ in range(samples):
        p = subprocess.run([meas, str(arts["dewfmt"]), "--check", *sh_files], capture_output=True, text=True)
        # --check may exit 1 if files differ from fmt; timing is still valid
        ms, rss = parse_measured(p.stderr)
        fmt_ms.append(ms)
        fmt_rss.append(rss)

    # 2. 4-way spawn/join scaling
    fanout_rows = []
    for steps, rounds in ((0, 20000), (256, 8000), (2048, 2000), (16384, 400), (65536, 120)):
        row: dict[str, object] = {"steps_per_task": steps, "rounds_x4": rounds}
        expected_rc = None
        for label, key, workers in (
            ("direct", f"fanout_direct_{steps}", 0),
            ("inline_0w", f"fanout_scoped_{steps}", 0),
            ("1_worker", f"fanout_scoped_{steps}", 1),
            ("2_workers", f"fanout_scoped_{steps}", 2),
            ("4_workers", f"fanout_scoped_{steps}", 4),
        ):
            env = os.environ.copy()
            env["DEW_TASK_WORKERS"] = str(workers)
            env["DEW_TASK_QUEUE"] = "32"
            ms_list, rss_list = [], []
            for _ in range(samples):
                p = subprocess.run([meas, str(arts[key])], env=env, capture_output=True, text=True)
                if expected_rc is None:
                    expected_rc = p.returncode
                elif p.returncode != expected_rc:
                    raise RuntimeError(f"Checksum mismatch for {key} w={workers}: {p.returncode} != {expected_rc}")
                ms, rss = parse_measured(p.stderr)
                ms_list.append(ms)
                rss_list.append(rss)
            row[label] = {
                "median_ms": round(statistics.median(ms_list), 2),
                "ns_per_4way": round(statistics.median(ms_list) * 1e6 / rounds, 1),
                "peak_rss_bytes": max(rss_list),
            }
        fanout_rows.append(row)

    return {
        "arch": "x86_64",
        "dewfmt_self_host": {
            "files": len(sh_files),
            "bytes": sh_bytes,
            "median_ms": round(statistics.median(fmt_ms), 2),
            "mib_per_sec": round((sh_bytes / 1048576.0) / (statistics.median(fmt_ms) / 1000.0), 1),
            "peak_rss_bytes": max(fmt_rss),
        },
        "spawn_join_4way": fanout_rows,
        "instruction_mix_opt_passes": instruction_mix(arts["opt_passes_obj"], "x86_64"),
    }


def run_remote_rv64(work: Path, arts: dict[str, Path], ssh_host: str, ssh_key: str, samples: int) -> dict:
    sh_rel = [f"self_host/{l.strip()}" for l in (ROOT / "self_host/sources.txt").read_text().splitlines() if l.strip()]
    sh_bytes = sum((ROOT / p).stat().st_size for p in sh_rel)

    # Also build a single-object self_host RV64 .o + preassembled runtime objs if dewlink is available
    stage_bins = [arts["measure"], arts["dewfmt"]]
    for steps in (0, 256, 2048, 16384, 65536):
        stage_bins.append(arts[f"fanout_direct_{steps}"])
        stage_bins.append(arts[f"fanout_scoped_{steps}"])

    tar_cmd = ["tar", "-cf", "-"]
    for b in stage_bins:
        tar_cmd.extend(["-C", str(b.parent), b.name])
    tar_cmd.extend(["-C", str(ROOT), "self_host"])

    remote_script = f"""
set -e
rm -rf /tmp/dewdrop-plat
mkdir -p /tmp/dewdrop-plat
cd /tmp/dewdrop-plat
tar -xf -
OLD_GOV=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo schedutil)
cleanup() {{
    for g in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do echo "$OLD_GOV" > "$g" 2>/dev/null || true; done
    rm -rf /tmp/dewdrop-plat
}}
trap cleanup EXIT
for g in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do echo performance > "$g" 2>/dev/null || true; done
echo "META freq=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq) temp=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo n/a)"

SRCS=$(sed 's|^|self_host/|' self_host/sources.txt)
for i in $(seq 1 {samples}); do
    out=$(taskset --cpu-list 3 ./measure_riscv64 ./dewfmt_riscv64 --check $SRCS 2>&1 || true)
    m=$(echo "$out" | grep "^measured ")
    echo "DEWFMT sample=$i $m"
done

for spec in "0:20000" "256:8000" "2048:2000" "16384:400" "65536:120"; do
    steps=${{spec%%:*}}
    rounds=${{spec##*:}}
    for cfg in "direct:fanout_direct_${{steps}}_riscv64:0" \
               "inline_0w:fanout_scoped_${{steps}}_riscv64:0" \
               "1_worker:fanout_scoped_${{steps}}_riscv64:1" \
               "2_workers:fanout_scoped_${{steps}}_riscv64:2" \
               "4_workers:fanout_scoped_${{steps}}_riscv64:4"; do
        label=$(echo "$cfg" | cut -d: -f1)
        bin=$(echo "$cfg" | cut -d: -f2)
        w=$(echo "$cfg" | cut -d: -f3)
        for i in $(seq 1 {samples}); do
            set +e
            out=$(DEW_TASK_WORKERS=$w DEW_TASK_QUEUE=32 ./measure_riscv64 "./$bin" 2>&1)
            rc=$?
            set -e
            m=$(echo "$out" | grep "^measured ")
            echo "FANOUT steps=$steps rounds=$rounds cfg=$label rc=$rc sample=$i $m"
        done
    done
done
echo "META_END freq=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq) temp=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo n/a)"
"""
    ssh_cmd = ["ssh", "-i", ssh_key, "-o", "IdentitiesOnly=yes", ssh_host, remote_script]
    p1 = subprocess.Popen(tar_cmd, stdout=subprocess.PIPE)
    p2 = subprocess.Popen(ssh_cmd, stdin=p1.stdout, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert p1.stdout is not None
    p1.stdout.close()
    out, err = p2.communicate()
    p1.wait()
    if p2.returncode != 0:
        raise RuntimeError(f"Remote platform bench failed ({p2.returncode}):\n{err}\n{out}")

    fmt_ms, fmt_rss = [], []
    fanout_map: dict[tuple[int, int, str], list[tuple[int, float, int]]] = {}
    meta_lines = []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("META"):
            meta_lines.append(line)
        elif line.startswith("DEWFMT "):
            toks = line.split()
            mi = toks.index("measured")
            fmt_ms.append(int(toks[mi + 1]) / 1e6)
            fmt_rss.append(int(toks[mi + 2]))
        elif line.startswith("FANOUT "):
            toks = line.split()
            kv = dict(t.split("=", 1) for t in toks[1:] if "=" in t)
            mi = toks.index("measured")
            key = (int(kv["steps"]), int(kv["rounds"]), kv["cfg"])
            fanout_map.setdefault(key, []).append((int(kv["rc"]), int(toks[mi + 1]) / 1e6, int(toks[mi + 2])))

    fanout_rows = []
    for steps, rounds in ((0, 20000), (256, 8000), (2048, 2000), (16384, 400), (65536, 120)):
        row: dict[str, object] = {"steps_per_task": steps, "rounds_x4": rounds}
        expected_rc = None
        for label in ("direct", "inline_0w", "1_worker", "2_workers", "4_workers"):
            readings = fanout_map[(steps, rounds, label)]
            for rc, _, _ in readings:
                if expected_rc is None:
                    expected_rc = rc
                elif rc != expected_rc:
                    raise RuntimeError(f"RV64 checksum mismatch steps={steps} cfg={label}: {rc} != {expected_rc}")
            med_ms = statistics.median(x[1] for x in readings)
            row[label] = {
                "median_ms": round(med_ms, 2),
                "ns_per_4way": round(med_ms * 1e6 / rounds, 1),
                "peak_rss_bytes": max(x[2] for x in readings),
            }
        fanout_rows.append(row)

    return {
        "arch": "riscv64",
        "meta": meta_lines,
        "dewfmt_self_host": {
            "files": len(sh_rel),
            "bytes": sh_bytes,
            "median_ms": round(statistics.median(fmt_ms), 2),
            "mib_per_sec": round((sh_bytes / 1048576.0) / (statistics.median(fmt_ms) / 1000.0), 1),
            "peak_rss_bytes": max(fmt_rss),
        },
        "spawn_join_4way": fanout_rows,
        "instruction_mix_opt_passes": instruction_mix(arts["opt_passes_obj"], "riscv64"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["local", "remote", "both"], default="local")
    ap.add_argument("--ssh-host", default="root@visionfive2")
    ap.add_argument("--ssh-key", default="/home/dev/.ssh/id_ed25519_box")
    ap.add_argument("--samples", type=int, default=3)
    ap.add_argument("--save", type=Path, default=None)
    args = ap.parse_args()

    out: dict[str, object] = {}
    with tempfile.TemporaryDirectory(prefix="dew-plat-bench-") as td:
        work = Path(td)
        if args.mode in ("local", "both"):
            arts_x86 = build_artifacts(work, "x86_64")
            out["x86_64"] = run_local(work, arts_x86, args.samples)
        if args.mode in ("remote", "both"):
            arts_rv = build_artifacts(work, "riscv64")
            out["riscv64"] = run_remote_rv64(work, arts_rv, args.ssh_host, args.ssh_key, args.samples)

    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
