#!/usr/bin/env python3
"""Regression guard for self-host compile time, peak RSS, dd_copy calls, and w=0/default parity.

Checks:
1. Zero `dd_copy` call sites in the compiled self-hosted compiler binary (via llvm-objdump / objdump).
2. Byte-identical output between `DEW_TASK_WORKERS=0` (single-threaded) and default parallel compilation
   of the full `self_host/` source tree.
3. Peak RSS ceilings for both single-threaded (`w=0`) and default parallel self-compile (deterministic
   guard against staging/slab regressions such as unbounded `defer_tapes_buf` growth).
4. Calibrated self-compile latency ceilings (`--max-1t-ms`, `--max-par-ms`) with CI-safe defaults.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def load_self_host_sources() -> list[str]:
    manifest = ROOT / "self_host" / "sources.txt"
    return [
        f"self_host/{line.strip()}"
        for line in manifest.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def check_zero_dd_copy(compiler: Path) -> int:
    objdump = shutil.which("llvm-objdump") or shutil.which("objdump")
    if not objdump:
        raise AssertionError("Neither llvm-objdump nor objdump found on PATH")
    sym_re = re.compile(r"^[0-9a-fA-F]+\s+<?([^>.\s][^>:\s]*)>?:$")
    call_re = re.compile(r"\b(?:callq?|bl|jal|jalr)\b.*(?:<|[\s,])(?:_|__wrap_|__real_)?dd_copy(?=@|>|\+|\s|$)")
    symbol_count = 0
    has_expected_symbol = False
    hits: list[str] = []
    proc = subprocess.Popen(
        [objdump, "-d", "--no-show-raw-insn", str(compiler)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdout is not None and proc.stderr is not None
    try:
        for line in proc.stdout:
            if line.endswith(":\n") or line.endswith(":"):
                m = sym_re.match(line.rstrip("\r\n"))
                if m:
                    symbol_count += 1
                    if not has_expected_symbol:
                        sym = m.group(1)
                        norm = sym[1:] if sym.startswith("_") else sym
                        if norm in ("main", "start", "dw_main") or norm.startswith("dw_"):
                            has_expected_symbol = True
            elif "dd_copy" in line and call_re.search(line):
                hits.append(line.strip())
    finally:
        proc.stdout.close()
        stderr_txt = proc.stderr.read()
        proc.stderr.close()
        rc = proc.wait()
    if rc != 0:
        raise AssertionError(f"{objdump} failed ({rc}):\n{stderr_txt}")
    if symbol_count == 0 or not has_expected_symbol:
        raise AssertionError(
            f"Cannot audit dd_copy calls in {compiler}: binary appears stripped or lacks function symbols "
            f"(found {symbol_count} non-section symbol(s)); pass an unstripped compiler binary"
        )
    if hits:
        sample = "\n  ".join(hits[:10])
        raise AssertionError(f"Found {len(hits)} unintended dd_copy call site(s) in {compiler}:\n  {sample}")
    return 0


def _build_measure_helper(tmp_dir: Path) -> Path | None:
    """Compile scripts/measure_process.c into a small native helper binary to avoid Python RSS pollution."""
    src = ROOT / "scripts" / "measure_process.c"
    cc = os.environ.get("CC") or shutil.which("cc") or shutil.which("clang") or shutil.which("gcc")
    if not src.is_file() or not cc:
        return None
    out = tmp_dir / "measure_process"
    res = subprocess.run(
        [cc, "-O2", str(src), "-o", str(out)],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if res.returncode != 0 or not out.is_file():
        return None
    return out


def measure_compile(
    compiler: Path,
    sources: list[str],
    target: str,
    os_name: str,
    workers_env: str | None,
    samples: int,
    *,
    allow_no_rss: bool = False,
    measure_helper: Path | None = None,
) -> tuple[float, float, float, float, bytes]:
    env = os.environ.copy()
    if workers_env is None:
        env.pop("DEW_TASK_WORKERS", None)
    else:
        env["DEW_TASK_WORKERS"] = workers_env

    time_bin = shutil.which("/usr/bin/time") or shutil.which("time")
    use_gnu_time = False
    if time_bin:
        probe = subprocess.run([time_bin, "-f", "RSS=%M", "true"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        use_gnu_time = probe.returncode == 0 and "RSS=" in probe.stderr

    owned_tmp: tempfile.TemporaryDirectory[str] | None = None
    helper_bin = measure_helper
    if not use_gnu_time and helper_bin is None:
        owned_tmp = tempfile.TemporaryDirectory(prefix="dewdrop-measure-")
        helper_bin = _build_measure_helper(Path(owned_tmp.name))

    try:
        use_helper = (not use_gnu_time) and (helper_bin is not None)
        if not use_gnu_time and not use_helper and not allow_no_rss:
            raise AssertionError(
                "Peak RSS measurement unavailable: GNU `time -f RSS=%M` not found and compiling "
                "scripts/measure_process.c failed (install GNU time or a C compiler, or pass "
                "--allow-no-rss to skip RSS budget checks)"
            )

        totals: list[float] = []
        analyzes: list[float] = []
        emits: list[float] = []
        rss_mib: list[float] = []
        last_out = b""

        base_cmd = [str(compiler), f"--target={target}", f"--os={os_name}", "--time-passes", *sources]
        if use_gnu_time:
            assert time_bin is not None
            cmd = [time_bin, "-f", "RSS=%M", *base_cmd]
        elif use_helper:
            assert helper_bin is not None
            cmd = [str(helper_bin), *base_cmd]
        else:
            cmd = base_cmd

        for idx in range(samples):
            capture_out = idx == 0
            proc = subprocess.run(
                cmd,
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE if capture_out else subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                check=True,
            )
            if capture_out:
                last_out = proc.stdout
            err = proc.stderr.decode("utf-8", errors="replace")
            if use_gnu_time:
                m_rss = re.search(r"RSS=(\d+)", err)
                if not m_rss:
                    raise AssertionError(f"Missing RSS= output from {time_bin}:\n{err}")
                rss_mib.append(int(m_rss.group(1)) / 1024.0)
            elif use_helper:
                m_meas = re.search(r"measured\s+(\d+)\s+(\d+)", err)
                if not m_meas:
                    raise AssertionError(f"Missing `measured <ns> <bytes>` output from {helper_bin}:\n{err}")
                rss_bytes = int(m_meas.group(2))
                if rss_bytes <= 0:
                    if not allow_no_rss:
                        raise AssertionError(
                            "measure_process returned non-positive RSS; install GNU time or pass --allow-no-rss"
                        )
                else:
                    rss_mib.append(rss_bytes / (1024.0 * 1024.0))

            m_tot = re.search(r"total:\s+([\d.]+)\s+ms", err)
            m_an = re.search(r"analyze:\s+([\d.]+)\s+ms", err)
            m_em = re.search(r"emit:\s+([\d.]+)\s+ms", err)
            if not (m_tot and m_an and m_em):
                raise AssertionError(f"Missing --time-passes output:\n{err}")
            totals.append(float(m_tot.group(1)))
            analyzes.append(float(m_an.group(1)))
            emits.append(float(m_em.group(1)))

        med_rss = statistics.median(rss_mib) if rss_mib else -1.0
        return (
            statistics.median(totals),
            statistics.median(analyzes),
            statistics.median(emits),
            med_rss,
            last_out,
        )
    finally:
        if owned_tmp is not None:
            owned_tmp.cleanup()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build" / "dewdrop-dew")
    parser.add_argument("--target", default="x86_64")
    parser.add_argument("--os", dest="os_name", default="linux")
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--max-1t-ms", type=float, default=22000.0)
    parser.add_argument("--max-par-ms", type=float, default=13500.0)
    parser.add_argument("--max-rss-1t-mib", type=float, default=100.0)
    parser.add_argument("--max-rss-par-mib", type=float, default=100.0)
    parser.add_argument(
        "--allow-no-rss",
        action="store_true",
        help="allow skipping peak RSS budget checks when GNU time and scripts/measure_process.c are unavailable",
    )
    args = parser.parse_args()

    compiler = args.compiler if args.compiler.is_absolute() else (ROOT / args.compiler)
    if not compiler.exists():
        raise AssertionError(f"Compiler binary not found: {compiler}")

    sources = load_self_host_sources()
    dd_copy_sites = check_zero_dd_copy(compiler)

    with tempfile.TemporaryDirectory(prefix="dewdrop-measure-") as tmp_dir:
        helper_bin = _build_measure_helper(Path(tmp_dir))
        t1_tot, t1_an, t1_em, rss_1t, out_1t = measure_compile(
            compiler,
            sources,
            args.target,
            args.os_name,
            "0",
            args.samples,
            allow_no_rss=args.allow_no_rss,
            measure_helper=helper_bin,
        )
        tp_tot, tp_an, tp_em, rss_par, out_par = measure_compile(
            compiler,
            sources,
            args.target,
            args.os_name,
            None,
            args.samples,
            allow_no_rss=args.allow_no_rss,
            measure_helper=helper_bin,
        )

    if out_1t != out_par:
        raise AssertionError(
            f"Non-deterministic output between DEW_TASK_WORKERS=0 ({len(out_1t)} bytes) "
            f"and default ({len(out_par)} bytes)"
        )

    print(
        f"compile-budget ({args.target}-{args.os_name}, {args.samples} samples): "
        f"dd_copy={dd_copy_sites}, parity={len(out_1t)} bytes"
    )
    print(
        f"  w=0     : total={t1_tot:7.1f} ms (analyze={t1_an:5.1f}, emit={t1_em:6.1f}) "
        f"rss={rss_1t:5.2f} MiB  [budget: <={args.max_1t_ms:.0f} ms, <={args.max_rss_1t_mib:.1f} MiB]"
    )
    print(
        f"  default : total={tp_tot:7.1f} ms (analyze={tp_an:5.1f}, emit={tp_em:6.1f}) "
        f"rss={rss_par:5.2f} MiB  [budget: <={args.max_par_ms:.0f} ms, <={args.max_rss_par_mib:.1f} MiB]"
    )

    failures: list[str] = []
    if t1_tot > args.max_1t_ms:
        failures.append(f"w=0 compile time {t1_tot:.1f} ms exceeded budget {args.max_1t_ms:.1f} ms")
    if tp_tot > args.max_par_ms:
        failures.append(f"default compile time {tp_tot:.1f} ms exceeded budget {args.max_par_ms:.1f} ms")
    if rss_1t < 0.0:
        if not args.allow_no_rss:
            failures.append("w=0 peak RSS was not measured (pass --allow-no-rss to bypass)")
    elif rss_1t > args.max_rss_1t_mib:
        failures.append(f"w=0 peak RSS {rss_1t:.2f} MiB exceeded budget {args.max_rss_1t_mib:.2f} MiB")
    if rss_par < 0.0:
        if not args.allow_no_rss:
            failures.append("default peak RSS was not measured (pass --allow-no-rss to bypass)")
    elif rss_par > args.max_rss_par_mib:
        failures.append(f"default peak RSS {rss_par:.2f} MiB exceeded budget {args.max_rss_par_mib:.2f} MiB")

    if failures:
        for msg in failures:
            print(f"FAIL: {msg}", file=sys.stderr)
        return 1

    print("compile-budget checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
