#!/usr/bin/env python3
"""Prover differential fuzzer for Dewdrop (`dewfuzz --prove-mode`).

For every seed:
  1. Generates a deterministic random Dew program with `requires`/`returns`/
     `invariant`/`decreases`/`prove` obligations plus a concrete `main()` driver
     testing boundary (`0`, `1`, `I32_MIN`, `I32_MAX`, `U32_MAX`, `-1`, `255`)
     and random inputs.
  2. Runs `--prove-only` to check which seeds are proven (`PVERDICT_PROVEN`, exit 0).
  3. For EVERY proven seed, compiles with `--prove --verify-ir --verify-clobber --opt=release`,
     links, and executes the binary, asserting `rc == 0` (so NO proven obligation
     ever contradicts concrete execution or traps!).
  4. Runs `--prove-mode --inject-false` on negative seeds and asserts `--prove-only`
     NEVER exits 0 (fail-closed: zero false `PVERDICT_PROVEN`!).
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from native_link import linux_objects


def _run_bounded(cmd, *, timeout: float) -> tuple[bool, int, bytes, bytes]:
    try:
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=timeout)
        return False, proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, bytes) else (exc.stdout or "").encode("utf-8", "replace")
        err = exc.stderr if isinstance(exc.stderr, bytes) else (exc.stderr or "").encode("utf-8", "replace")
        return True, -1, out, err


def run_positive_seed(
    args, rt_objs: list[Path], work: Path, seed: int
) -> tuple[bool, bool, int, str, bytes]:
    sdir = work / f"pos-{seed}"
    sdir.mkdir(parents=True, exist_ok=True)
    src = sdir / f"prove_{seed}.dew"

    to, rc, src_bytes, err = _run_bounded(
        [str(args.generator), "--prove-mode", "--seed", str(seed)], timeout=args.timeout
    )
    if to or rc != 0 or not src_bytes:
        return False, False, seed, f"generator failed (to={to}, rc={rc}): {err.decode('utf-8', 'replace')}", src_bytes
    src.write_bytes(src_bytes)

    to, rc, _, perr = _run_bounded(
        [str(args.compiler), "--prove-only", str(src)], timeout=args.timeout
    )
    if to:
        return False, False, seed, f"--prove-only timed out after {args.timeout}s", src_bytes
    if rc != 0:
        # Fail-closed [UNDECIDED] (rc == 4) is sound; any other crash/error is a bug.
        if rc == 4:
            shutil.rmtree(sdir, ignore_errors=True)
            return True, False, seed, "undecided", src_bytes
        return False, False, seed, f"--prove-only unexpected rc={rc}: {perr.decode('utf-8', 'replace')}", src_bytes

    # Seed was PROVEN (rc == 0): compile with --prove --verify-ir --verify-clobber and execute!
    obj = sdir / f"prove_{seed}.o"
    to, rc, out, cerr = _run_bounded(
        [
            str(args.compiler),
            "--target=x86_64",
            "--os=linux",
            "--opt=release",
            "--prove",
            "--verify-ir",
            "--verify-clobber",
            str(src),
        ],
        timeout=args.timeout,
    )
    if to or rc != 0:
        return False, True, seed, f"--prove compile failed (to={to}, rc={rc}): {cerr.decode('utf-8', 'replace')}", src_bytes
    obj.write_bytes(out)

    exe = sdir / f"prove_{seed}.bin"
    flavor = () if Path(args.lld).name.startswith("ld.lld") else ("-flavor", "gnu")
    to, rc, _, lerr = _run_bounded(
        [args.lld, *flavor, "-static", "--build-id=none", *map(str, rt_objs), str(obj), "-o", str(exe)],
        timeout=args.timeout,
    )
    if to or rc != 0:
        return False, True, seed, f"link failed (to={to}, rc={rc}): {lerr.decode('utf-8', 'replace')}", src_bytes

    to, rc, rout, rerr = _run_bounded([str(exe)], timeout=args.timeout)
    shutil.rmtree(sdir, ignore_errors=True)
    if to or rc != 0 or rerr:
        return (
            False,
            True,
            seed,
            f"SOUNDNESS VIOLATION: proven program failed concrete execution (to={to}, rc={rc}, out={rout!r}, err={rerr!r})",
            src_bytes,
        )
    return True, True, seed, "proven+verified", src_bytes


def run_negative_seed(args, work: Path, seed: int) -> tuple[bool, int, str, bytes]:
    sdir = work / f"neg-{seed}"
    sdir.mkdir(parents=True, exist_ok=True)
    src = sdir / f"false_{seed}.dew"

    to, rc, src_bytes, err = _run_bounded(
        [str(args.generator), "--prove-mode", "--inject-false", "--seed", str(seed)],
        timeout=args.timeout,
    )
    if to or rc != 0 or not src_bytes:
        return False, seed, f"neg generator failed (to={to}, rc={rc}): {err.decode('utf-8', 'replace')}", src_bytes
    src.write_bytes(src_bytes)

    to, rc, _, perr = _run_bounded(
        [str(args.compiler), "--prove-only", str(src)], timeout=args.timeout
    )
    shutil.rmtree(sdir, ignore_errors=True)
    if to:
        return False, seed, f"neg --prove-only timed out after {args.timeout}s", src_bytes
    if rc == 0:
        return False, seed, "SOUNDNESS VIOLATION: --prove-only accepted a FALSE boundary obligation (rc=0)!", src_bytes
    if rc != 4:
        return False, seed, f"neg --prove-only unexpected rc={rc}: {perr.decode('utf-8', 'replace')}", src_bytes
    return True, seed, "rejected", src_bytes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--generator", type=Path, default=ROOT / "build/dewfuzz")
    parser.add_argument("--start-seed", type=int, default=1)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--false-seeds", type=int, default=12)
    parser.add_argument("--timeout", type=float, default=15.0)
    parser.add_argument("--jobs", type=int, default=min(4, max(1, os.cpu_count() or 2)))
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    args = parser.parse_args()
    args.compiler = args.compiler.resolve()
    args.generator = args.generator.resolve()

    t0 = time.monotonic()
    build_tmp = ROOT / "build"
    build_tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".prove-fuzz-", dir=build_tmp) as td:
        work = Path(td)
        rt_dir = work / "rt"
        rt_dir.mkdir(parents=True, exist_ok=True)
        rt_ns = SimpleNamespace(
            compiler_host=False,
            debugger_host=False,
            native_debug_inspect=False,
            native_debug_info="none",
            runtime_dew=args.compiler,
            vectors_enabled="true",
            bench_stats=False,
            runtime_target=None,
            clang=args.clang,
        )
        rt_objs = linux_objects(rt_ns, rt_dir, "x86_64")

        proven_cnt = 0
        undecided_cnt = 0
        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            pos_futs = [
                pool.submit(run_positive_seed, args, rt_objs, work, args.start_seed + i)
                for i in range(args.seeds)
            ]
            for fut in as_completed(pos_futs):
                ok, proven, seed, msg, src_bytes = fut.result()
                if not ok:
                    fail_dir = ROOT / "build/fuzz-failures" / f"prove_pos_{seed}"
                    fail_dir.mkdir(parents=True, exist_ok=True)
                    (fail_dir / f"prove_{seed}.dew").write_bytes(src_bytes)
                    print(f"FAIL prove-fuzz positive seed={seed}: {msg}\n  saved to {fail_dir}", file=sys.stderr)
                    return 1
                if proven:
                    proven_cnt += 1
                else:
                    undecided_cnt += 1

            neg_futs = [
                pool.submit(run_negative_seed, args, work, args.start_seed + i)
                for i in range(args.false_seeds)
            ]
            for fut in as_completed(neg_futs):
                ok, seed, msg, src_bytes = fut.result()
                if not ok:
                    fail_dir = ROOT / "build/fuzz-failures" / f"prove_neg_{seed}"
                    fail_dir.mkdir(parents=True, exist_ok=True)
                    (fail_dir / f"false_{seed}.dew").write_bytes(src_bytes)
                    print(f"FAIL prove-fuzz negative seed={seed}: {msg}\n  saved to {fail_dir}", file=sys.stderr)
                    return 1

    if proven_cnt == 0:
        print(f"FAIL prove-fuzz: 0/{args.seeds} positive seeds reached PVERDICT_PROVEN", file=sys.stderr)
        return 1

    elapsed = time.monotonic() - t0
    print(
        f"PASS: prove-fuzz verified {proven_cnt}/{args.seeds} proven seeds "
        f"({undecided_cnt} fail-closed undecided) + rejected {args.false_seeds}/{args.false_seeds} "
        f"false obligations in {elapsed:.2f}s"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
