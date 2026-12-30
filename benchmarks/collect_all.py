#!/usr/bin/env python3
"""Single-entrypoint orchestrator for multi-machine Dewdrop benchmark collection.

Builds all selected targets first (so local cross-compilation never perturbs
timed runs), then executes local pinned x86-64 benchmarks and remote targets
(RISC-V Linux, Apple Silicon macOS, and optional Linux AArch64) in parallel
across separate physical machines, updating each platform's RESULTS*.md, JSON
output, and a combined cross-machine summary.

Example:
    python3 benchmarks/collect_all.py \
        --riscv-ssh root@visionfive2 \
        --mac-ssh jtenner@Joshuas-MacBook-Air.local \
        --ssh-key ~/.ssh/id_ed25519_box
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import math
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT / "benchmarks"
BUILD_DIR = ROOT / "build" / "benchmarks"
RUN_BENCH = BENCH_DIR / "run_benchmarks.py"

sys.path.insert(0, str(BENCH_DIR))
import run_benchmarks as rb  # noqa: E402


def geomean(vals: list[float]) -> float:
    pos = [v for v in vals if v > 0]
    if not pos:
        return 0.0
    return math.exp(sum(math.log(v) for v in pos) / len(pos))


def default_x86_cpu() -> int | None:
    if hasattr(os, "sched_getaffinity"):
        aff = sorted(os.sched_getaffinity(0))
        if 4 in aff:
            return 4
        if aff:
            return aff[-1]
    return None


def ensure_compiler_tools(dry_run: bool) -> None:
    just_bin = shutil.which("just")
    if not just_bin:
        missing = [p for p in (rb.DEW_COMPILER, rb.DEWLINK, rb.DEW_CLI) if not p.is_file()]
        if missing:
            raise RuntimeError(
                "just not found on PATH and required binaries are missing: "
                + ", ".join(str(p.relative_to(ROOT)) for p in missing)
            )
        print("[build] `just` not on PATH; reusing existing build/dewdrop-dew, build/dewlink, build/dew", flush=True)
        return

    for recipe in ("self-host", "dewlink", "dew"):
        cmd = [just_bin, recipe]
        print(f"[build] $ {' '.join(shlex.quote(c) for c in cmd)}", flush=True)
        if dry_run:
            continue
        res = subprocess.run(cmd, cwd=ROOT)
        if res.returncode != 0:
            raise RuntimeError(f"`just {recipe}` failed with exit code {res.returncode}")


def result_json_path(target: str, selected_suites: list[dict], selected_langs: list[str], filtered: bool) -> Path:
    report_dir = BUILD_DIR
    if filtered:
        suite_ids = "+".join(s["id"].split("_", 1)[0] for s in selected_suites)
        report_dir = BUILD_DIR / "filtered" / target / "+".join(selected_langs) / suite_ids
    target_slug = target.replace("-", "_")
    return report_dir / (f"results_{target_slug}.json" if target != "x86_64" else "results.json")


def run_job(job: dict, dry_run: bool) -> dict:
    name = job["name"]
    cmd = job["cmd"]
    quoted = " ".join(shlex.quote(c) for c in cmd)
    print(f"\n[{name}] $ {quoted}", flush=True)
    if dry_run:
        return {"name": name, "target": job["target"], "returncode": 0, "duration_s": 0.0, "json_path": str(job["json_path"]), "dry_run": True}

    t0 = time.perf_counter()
    if job.get("stream"):
        res = subprocess.run(cmd, cwd=ROOT)
        rc = res.returncode
        log_path = None
    else:
        log_dir = BUILD_DIR / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / f"{job['target'].replace('-', '_')}.log"
        with log_path.open("w", encoding="utf-8") as fh:
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
            assert proc.stdout is not None
            for line in proc.stdout:
                fh.write(line)
                if line.startswith(("===", "  [", "Saved ")):
                    print(f"[{name}] {line.rstrip()}", flush=True)
            rc = proc.wait()
    dt = time.perf_counter() - t0
    return {
        "name": name,
        "target": job["target"],
        "returncode": rc,
        "duration_s": round(dt, 2),
        "json_path": str(job["json_path"]),
        "log_path": str(log_path) if log_path else None,
    }


def summarize_target(json_path: Path) -> dict | None:
    if not json_path.is_file():
        return None
    data = json.loads(json_path.read_text(encoding="utf-8"))
    langs = data["meta"]["languages"]
    suites = data["meta"]["suites"]
    table: dict[tuple[str, str, str], dict[str, dict]] = {}
    order: list[tuple[str, str, str]] = []
    for s in suites:
        sid = s["id"]
        for l in langs:
            for r in data["runs"].get(l, {}).get(sid, []):
                k = (sid, r["name"], r["variant"])
                if k not in table:
                    table[k] = {}
                    order.append(k)
                table[k][l] = r

    vs_c: dict[str, float] = {}
    verified_counts: dict[str, int] = {}
    for l in langs:
        ratios = []
        for k in order:
            row = table[k]
            if "c" not in row or l not in row:
                continue
            if row["c"]["median_ns"] <= 0 or row[l]["median_ns"] <= 0:
                continue
            if row[l]["checksum"] != row["c"]["checksum"]:
                continue
            ratios.append(row[l]["median_ns"] / row["c"]["median_ns"])
        vs_c[l] = round(geomean(ratios), 4) if ratios else 0.0
        verified_counts[l] = len(ratios)

    builds: dict[str, dict] = {}
    for l in langs:
        ms = sum(data["builds"].get(l, {}).get(s["id"], {}).get("compile_ms", 0.0) for s in suites)
        sz = sum(data["builds"].get(l, {}).get(s["id"], {}).get("binary_bytes", 0) for s in suites)
        builds[l] = {
            "total_compile_ms": round(ms, 1),
            "avg_binary_kib": round(sz / max(1, len(suites)) / 1024.0, 1),
        }

    return {
        "target": data["meta"]["target"],
        "cpu": data["meta"]["cpu"],
        "languages": langs,
        "total_cases": len(order),
        "checksum_warnings": len(data.get("checksum_warnings", [])),
        "vs_c_geomean": vs_c,
        "verified_counts": verified_counts,
        "builds": builds,
        "json_path": str(json_path.resolve().relative_to(ROOT)),
    }


def write_combined_html(summaries: list[dict], out_path: Path) -> None:
    payload = json.dumps(summaries)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif); color: var(--foreground); }}
  .wrap {{ display: flex; flex-direction: column; gap: 14px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: var(--radius, 8px); padding: 14px 16px; }}
  .card h3 {{ margin: 0 0 10px; font-size: 13px; font-weight: 600; display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; }}
  .hint {{ font-size: 11px; font-weight: 400; color: var(--muted-foreground); }}
  .legend {{ display: flex; gap: 12px; flex-wrap: wrap; font-size: 11px; color: var(--muted-foreground); margin-bottom: 10px; }}
  .leg-item {{ display: inline-flex; align-items: center; gap: 5px; }}
  .dot {{ width: 9px; height: 9px; border-radius: 2px; display: inline-block; }}
  .group {{ margin-bottom: 12px; }}
  .group:last-child {{ margin-bottom: 0; }}
  .g-hdr {{ font-size: 11.5px; font-weight: 600; margin-bottom: 5px; display: flex; justify-content: space-between; gap: 8px; }}
  .g-hdr span {{ color: var(--muted-foreground); font-weight: 400; font-size: 11px; }}
  .bar-row {{ display: grid; grid-template-columns: 72px 1fr 60px; gap: 8px; align-items: center; margin-bottom: 4px; }}
  .b-lbl {{ font-size: 11px; color: var(--muted-foreground); }}
  .track {{ height: 10px; background: var(--secondary); border-radius: 3px; position: relative; overflow: hidden; }}
  .fill {{ height: 100%; border-radius: 3px; }}
  .ref-line {{ position: absolute; top: 0; bottom: 0; width: 1px; background: var(--foreground); opacity: 0.4; }}
  .b-val {{ font-size: 11px; font-family: var(--font-mono, ui-monospace, monospace); text-align: right; font-weight: 600; }}
  .tbl-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 11.5px; }}
  th, td {{ padding: 6px 8px; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }}
  th:first-child, td:first-child {{ text-align: left; }}
  th {{ font-size: 10.5px; color: var(--muted-foreground); text-transform: uppercase; }}
  td.mono {{ font-family: var(--font-mono, ui-monospace, monospace); }}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h3><span>Multi-Machine Runtime Geomean vs Clang C (1.00x)</span> <span class="hint">Log scale · lower is faster</span></h3>
    <div class="legend" id="legend"></div>
    <div id="bars"></div>
  </div>
  <div class="card">
    <h3><span>Build Speed &amp; Binary Size Summary</span> <span class="hint">Total compile+link time across selected suites / avg binary KiB</span></h3>
    <div class="tbl-wrap"><table id="buildTable"></table></div>
  </div>
</div>
<script>
const SUMMARIES = {payload};
const COLORS = {{ c: 'var(--chart-1)', rust: 'var(--chart-3)', zig: 'var(--chart-5, #f0a830)', goose: 'var(--chart-4)', faun: 'var(--chart-7, #c678dd)', blood: '#e05263', ultra: '#2bbbad', kujo: '#f59e0b', k1: '#38bdf8', clever: '#8b5cf6', kova: '#10b981', pace: '#06b6d4', dew: 'var(--chart-2)', dew_cc: 'var(--chart-6, #e06c75)', dew_rs: '#e07a5f', dew_zig: '#f4a261', dew_k1: '#2a9d8f' }};
const LABELS = {{ c: 'C (Clang)', rust: 'Rust', zig: 'Zig', goose: 'Goose', faun: 'Faun', blood: 'Blood', ultra: 'UltraLang', kujo: 'Kujo', k1: 'k1', clever: 'CleverLang', kova: 'Kova', pace: 'Pace', dew: 'Dewdrop', dew_cc: 'Dewdrop C', dew_rs: 'Dewdrop Rust', dew_zig: 'Dewdrop Zig', dew_k1: 'Dewdrop K1' }};
const ALL = ['c', 'rust', 'zig', 'goose', 'faun', 'blood', 'ultra', 'kujo', 'k1', 'clever', 'kova', 'pace', 'dew', 'dew_cc', 'dew_rs', 'dew_zig', 'dew_k1'];
const langs = ALL.filter(l => SUMMARIES.some(s => s.languages.includes(l)));
document.getElementById('legend').innerHTML = langs.map(l => `<span class="leg-item"><span class="dot" style="background:${{COLORS[l]}}"></span>${{LABELS[l]}}</span>`).join('');
const maxV = Math.max(2.0, ...SUMMARIES.flatMap(s => langs.map(l => s.vs_c_geomean[l] || 0))) * 1.15;
const minL = Math.log10(0.5), maxL = Math.log10(maxV);
const refPct = ((Math.log10(1.0) - minL) / (maxL - minL)) * 100;
const barsEl = document.getElementById('bars');
for (const s of SUMMARIES) {{
  const g = document.createElement('div');
  g.className = 'group';
  const rows = langs.filter(l => s.vs_c_geomean[l] > 0).map(l => {{
    const v = s.vs_c_geomean[l];
    const pct = Math.max(3, Math.min(100, ((Math.log10(v) - minL) / (maxL - minL)) * 100));
    return `<div class="bar-row"><div class="b-lbl">${{LABELS[l]}}</div><div class="track"><div class="fill" style="width:${{pct.toFixed(1)}}%;background:${{COLORS[l]}}"></div><div class="ref-line" style="left:${{refPct.toFixed(1)}}%"></div></div><div class="b-val">${{v.toFixed(2)}}x</div></div>`;
  }}).join('');
  g.innerHTML = `<div class="g-hdr">${{s.target}} — ${{s.cpu}}<span>${{s.total_cases}} cases · ${{s.checksum_warnings}} warnings</span></div>${{rows}}`;
  barsEl.appendChild(g);
}}
const bt = document.getElementById('buildTable');
bt.innerHTML = `<thead><tr><th>Target</th>${{langs.map(l => `<th>${{LABELS[l]}}</th>`).join('')}}</tr></thead><tbody>` +
  SUMMARIES.map(s => `<tr><td class="mono">${{s.target}}</td>${{langs.map(l => {{
    const b = s.builds[l];
    return b ? `<td class="mono">${{(b.total_compile_ms/1000).toFixed(2)}}s / ${{b.avg_binary_kib.toFixed(0)}} KiB</td>` : '<td class="mono">—</td>';
  }}).join('')}}</tr>`).join('') + '</tbody>';
</script>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Orchestrate Dewdrop 11-language algorithmic, native CLI, and ELF64 linker benchmark collection.",
    )
    parser.add_argument("--x86", dest="run_x86", action="store_true", default=True, help="Run local x86-64 Linux benchmarks (default: enabled)")
    parser.add_argument("--no-x86", dest="run_x86", action="store_false", help="Skip local x86-64 Linux benchmarks")
    parser.add_argument("--x86-cpu", type=int, default=default_x86_cpu(), help="Logical CPU to pin local x86-64 runs (default: 4 if available)")

    parser.add_argument("--ssh-key", default=None, help="Default SSH private key path used for remote hosts unless overridden")

    parser.add_argument("--riscv-ssh", default=None, help="SSH destination for RISC-V Linux machine (e.g. root@visionfive2)")
    parser.add_argument("--riscv-ssh-key", default=None, help="SSH private key for --riscv-ssh (overrides --ssh-key)")
    parser.add_argument("--riscv-ssh-port", type=int, default=None, help="SSH port for --riscv-ssh")
    parser.add_argument("--riscv-cpu", type=int, default=3, help="Logical CPU to pin RISC-V remote runs (default: 3)")
    parser.add_argument("--riscv-cpu-label", default=None, help="Optional CPU label override for RISC-V report")

    parser.add_argument("--mac-ssh", default=None, help="SSH destination for Apple Silicon macOS machine (e.g. jtenner@Joshuas-MacBook-Air.local)")
    parser.add_argument("--mac-ssh-key", default=None, help="SSH private key for --mac-ssh (overrides --ssh-key)")
    parser.add_argument("--mac-ssh-port", type=int, default=None, help="SSH port for --mac-ssh")
    parser.add_argument("--mac-cpu-label", default=None, help="Optional CPU label override for macOS report")

    parser.add_argument("--aarch64-ssh", default=None, help="Optional SSH destination for Linux AArch64 machine (e.g. Android Termux or ARM64 board)")
    parser.add_argument("--aarch64-ssh-key", default=None, help="SSH private key for --aarch64-ssh (overrides --ssh-key)")
    parser.add_argument("--aarch64-ssh-port", type=int, default=None, help="SSH port for --aarch64-ssh (e.g. 8022)")
    parser.add_argument("--aarch64-cpu", type=int, default=7, help="Logical CPU to pin Linux AArch64 remote runs (default: 7)")
    parser.add_argument("--aarch64-cpu-label", default=None, help="Optional CPU label override for Linux AArch64 report")

    parser.add_argument("--lang", action="append", choices=rb.ALL_LANGS, help="Filter languages (repeatable; default: all supported)")
    parser.add_argument("--suite", action="append", choices=[s["id"] for s in rb.SUITES], help="Filter suites (repeatable; default: all 16)")
    parser.add_argument("--with-cli", action="store_true", help="Also run the native CLI benchmark suite (dw*, b*, ultra*, kujo-* vs system rivals)")
    parser.add_argument("--with-linker", action="store_true", help="Also run the ELF64 linker benchmark suite (dewlink vs mold vs ld.lld vs ld.bfd)")
    parser.add_argument("--all-suites", action="store_true", help="Run algorithmic + native CLI + linker benchmark suites")
    parser.add_argument("--skip-build", action="store_true", help="Skip rebuilding self-host, dewlink, and dew before benchmarking")
    parser.add_argument("--merge-existing", action="store_true", help="Merge newly measured languages/suites into existing target RESULTS*.md instead of overwriting other columns")
    parser.add_argument("--suite-timeout", type=int, default=None, help="Per-binary safety timeout in seconds passed to run_benchmarks.py (0 to disable; default: 180)")
    parser.add_argument("--sequential", action="store_true", help="Run local and remote targets sequentially instead of overlapping physical machines")
    parser.add_argument("--allow-checksum-warnings", action="store_true", help="Allow checksum warnings and still write reports (default: fail strictly on checksum mismatches)")
    parser.add_argument("--strict-checksums", action="store_true", help="Deprecated no-op (strict checksum enforcement is now the default)")
    parser.add_argument("--dry-run", action="store_true", help="Print the orchestration plan without executing")

    args = parser.parse_args()

    selected_suites = [s for s in rb.SUITES if not args.suite or s["id"] in args.suite]
    selected_langs = list(dict.fromkeys(args.lang or rb.ALL_LANGS))
    filtered = bool(args.lang or args.suite)

    common_flags: list[str] = ["--write-report"]
    if args.merge_existing:
        common_flags.append("--merge-existing")
    if args.suite_timeout is not None:
        common_flags.extend(["--suite-timeout", str(args.suite_timeout)])
    if args.allow_checksum_warnings and not args.strict_checksums:
        common_flags.append("--allow-checksum-warnings")
    for lang in args.lang or []:
        common_flags.extend(["--lang", lang])
    for suite in args.suite or []:
        common_flags.extend(["--suite", suite])

    local_job: dict | None = None
    remote_jobs: list[dict] = []

    if args.run_x86:
        cmd = [sys.executable, str(RUN_BENCH), "--target", "x86_64", *common_flags]
        if args.x86_cpu is not None:
            cmd.extend(["--cpu", str(args.x86_cpu)])
        local_job = {
            "name": "x86_64",
            "target": "x86_64",
            "cmd": cmd,
            "stream": True,
            "json_path": result_json_path("x86_64", selected_suites, selected_langs, filtered),
        }

    def add_remote(name: str, target: str, host: str | None, key: str | None, port: int | None, cpu: int | None, cpu_label: str | None) -> None:
        if not host:
            return
        eff_key = key or args.ssh_key
        cmd = [sys.executable, str(RUN_BENCH), "--target", target, "--remote", host, *common_flags]
        if eff_key:
            cmd.extend(["--ssh-key", os.path.expanduser(eff_key)])
        if port is not None:
            cmd.extend(["--ssh-port", str(port)])
        if cpu is not None:
            cmd.extend(["--cpu", str(cpu)])
        if cpu_label:
            cmd.extend(["--cpu-label", cpu_label])
        remote_jobs.append({
            "name": name,
            "target": target,
            "cmd": cmd,
            "stream": args.sequential,
            "json_path": result_json_path(target, selected_suites, selected_langs, filtered),
        })

    add_remote("riscv64", "riscv64", args.riscv_ssh, args.riscv_ssh_key, args.riscv_ssh_port, args.riscv_cpu, args.riscv_cpu_label)
    add_remote("macos-aarch64", "macos-aarch64", args.mac_ssh, args.mac_ssh_key, args.mac_ssh_port, None, args.mac_cpu_label)
    add_remote("aarch64", "aarch64", args.aarch64_ssh, args.aarch64_ssh_key, args.aarch64_ssh_port, args.aarch64_cpu, args.aarch64_cpu_label)

    if args.all_suites:
        args.with_cli = True
        args.with_linker = True

    if local_job is None and not remote_jobs and not args.with_cli and not args.with_linker:
        parser.error("No targets selected (enable --x86 or pass at least one of --riscv-ssh, --mac-ssh, --aarch64-ssh, --with-cli, --with-linker)")

    if not args.skip_build:
        ensure_compiler_tools(args.dry_run)

    outcomes: list[dict] = []
    overlap_local_and_remote = (local_job is not None and bool(remote_jobs) and not args.sequential)

    if overlap_local_and_remote:
        # Phase 1: pre-build local x86-64 and all remote targets while nothing is timing,
        # eliminating local cross-compilation CPU contention during x86-64 timing.
        assert local_job is not None
        all_jobs = [local_job, *remote_jobs]
        print("\n=== Phase 1: Pre-building all targets before timed runs ===", flush=True)
        failed_build_targets: set[str] = set()
        for job in all_jobs:
            build_job = {
                "name": f"{job['name']}:build",
                "target": job["target"],
                "cmd": [*job["cmd"], "--build-only"],
                "stream": True,
                "json_path": job["json_path"],
            }
            res = run_job(build_job, args.dry_run)
            if res["returncode"] != 0:
                failed_build_targets.add(job["target"])
                outcomes.append({
                    "name": job["name"],
                    "target": job["target"],
                    "returncode": res["returncode"],
                    "duration_s": res["duration_s"],
                    "json_path": str(job["json_path"]),
                    "log_path": res.get("log_path"),
                })

        # Phase 2: run local pinned x86-64 and remote physical machines concurrently
        # using --skip-build so zero local compilation occurs during timing.
        run_jobs = [
            {
                **job,
                "cmd": [*job["cmd"], "--skip-build"],
                "stream": False if job is not local_job else True,
            }
            for job in all_jobs
            if job["target"] not in failed_build_targets
        ]
        if run_jobs:
            print(f"\n=== Phase 2: Executing {len(run_jobs)} targets in parallel across physical machines ===", flush=True)
            if args.dry_run:
                for job in run_jobs:
                    outcomes.append(run_job(job, True))
            else:
                with ThreadPoolExecutor(max_workers=len(run_jobs)) as pool:
                    futs = {pool.submit(run_job, job, False): job for job in run_jobs}
                    for fut in as_completed(futs):
                        outcomes.append(fut.result())
    else:
        if local_job is not None:
            outcomes.append(run_job(local_job, args.dry_run))

        if remote_jobs:
            if args.sequential or args.dry_run or len(remote_jobs) == 1:
                for job in remote_jobs:
                    outcomes.append(run_job(job, args.dry_run))
            else:
                with ThreadPoolExecutor(max_workers=len(remote_jobs)) as pool:
                    futs = {pool.submit(run_job, job, False): job for job in remote_jobs}
                    for fut in as_completed(futs):
                        outcomes.append(fut.result())

    extra_rc = 0
    if args.with_cli:
        cli_cmd = [sys.executable, str(BENCH_DIR / "cli" / "run_cli_benchmarks.py"), "--build-external"]
        if args.x86_cpu is not None:
            cli_cmd.extend(["--cpu", str(args.x86_cpu)])
        print(f"\n[cli] $ {' '.join(shlex.quote(c) for c in cli_cmd)}", flush=True)
        if not args.dry_run:
            res = subprocess.run(cli_cmd, cwd=ROOT)
            if res.returncode != 0:
                extra_rc = 1

    if args.with_linker:
        lk_cmd = [sys.executable, str(BENCH_DIR / "linker" / "run_linker_benchmarks.py")]
        print(f"\n[linker] $ {' '.join(shlex.quote(c) for c in lk_cmd)}", flush=True)
        if not args.dry_run:
            res = subprocess.run(lk_cmd, cwd=ROOT)
            if res.returncode != 0:
                extra_rc = 1

    if args.dry_run:
        print("\nDry run complete.")
        return 0

    order_index = {t: i for i, t in enumerate(("x86_64", "macos-aarch64", "aarch64", "riscv64"))}
    outcomes.sort(key=lambda o: order_index.get(o["target"], 99))

    summaries: list[dict] = []
    had_failure = False
    print("\n================ Multi-Machine Benchmark Summary ================")
    for out in outcomes:
        rc = out["returncode"]
        if rc != 0:
            had_failure = True
        s = summarize_target(Path(out["json_path"]))
        if s is not None:
            summaries.append(s)
            ratios_str = "  ".join(
                f"{rb.LANG_LABELS[l]}={s['vs_c_geomean'][l]:.2f}x"
                for l in s["languages"]
                if s["vs_c_geomean"].get(l, 0) > 0
            )
            print(
                f"  {s['target']:14s} ({out['duration_s']:6.1f}s) | {s['cpu']} | "
                f"warnings={s['checksum_warnings']} | {ratios_str}"
            )
        else:
            print(f"  {out['target']:14s} ({out['duration_s']:6.1f}s) | FAILED (rc={rc})")

    if summaries:
        summary_dir = BUILD_DIR / "filtered" if filtered else BUILD_DIR
        summary_dir.mkdir(parents=True, exist_ok=True)
        summary_json = summary_dir / "collection_summary.json"
        summary_html = summary_dir / "report_all.html"
        summary_json.write_text(json.dumps({"outcomes": outcomes, "summaries": summaries}, indent=2), encoding="utf-8")
        write_combined_html(summaries, summary_html)
        print(f"\nSaved combined summary JSON to {summary_json.relative_to(ROOT)}")
        print(f"Saved combined summary HTML to {summary_html.relative_to(ROOT)}")

    return 1 if (had_failure or extra_rc != 0) else 0


if __name__ == "__main__":
    raise SystemExit(main())
