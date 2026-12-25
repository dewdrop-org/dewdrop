#!/usr/bin/env python3
"""Direct SSA-tape differential fuzzer driver for Dewdrop's polyglot frontend contract.

Generates deterministic, well-formed 7-word SSA tapes directly via `build/dewtapefuzz`,
injects them into the real self-hosted compiler pipeline via `--tape-ir` (bypassing
`parse_body` / Dew expression & statement parsing), compiles each seed under `--opt=debug`
and `--opt=release` with `--verify-ir`, `--verify-after-each-pass`, and `--verify-clobber`,
and asserts exact stdout, stderr, and exit-code parity across:
  - x86_64 (native)
  - aarch64 (qemu-aarch64)
  - riscv64 (qemu-riscv64)
  - wasm32-wasi (wasmtime)

Also verifies the `--tape-ir` CLI/verifier contract (duplicate option rejection, opt-in
gating, standalone 100%-tape `main()`, and malformed-tape rejection at `inject`).
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import resource
import shutil
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from fuzz_diff import (
    ALL_TARGETS,
    CHECKSUM_RE,
    BuildConfig,
    RunResult,
    RuntimeCache,
    _only_wide_param_warnings,
    _run_bounded,
    build_configs,
    resolve_launchers,
)


def run_one_tape_config(
    args,
    cache: RuntimeCache,
    launchers: dict[str, list[str]],
    seed_dir: Path,
    src_path: Path,
    cfg: BuildConfig,
) -> RunResult:
    obj_ext = ".wasm" if cfg.target == "wasm32-wasi" else ".o"
    obj_path = seed_dir / f"{cfg.name}{obj_ext}"
    compile_cmd = [str(args.compiler), "--tape-ir", *cfg.compiler_flags(), str(src_path)]
    timed_out, rc, out, err = _run_bounded(compile_cmd, timeout=args.timeout)
    if timed_out:
        return RunResult(cfg, "timeout", -1, out, err, f"compile timed out after {args.timeout}s")
    err_text = err.decode("utf-8", "replace")
    if rc != 0:
        layer = (
            "compiler/verifier"
            if "IR verification failed" in err_text
            else ("compiler/clobber" if "register clobber detected" in err_text else "compiler")
        )
        return RunResult(cfg, "compile", rc, b"", err, f"{layer} failed (rc={rc})")
    if not _only_wide_param_warnings(err_text):
        return RunResult(cfg, "compile", rc, b"", err, "unexpected compiler stderr diagnostic")
    if cfg.compile_only:
        return RunResult(cfg, "ok", 0, b"", b"", "compile-only ok")
    obj_path.write_bytes(out)

    if cfg.target == "wasm32-wasi":
        exe_path = seed_dir / f"{cfg.name}.command.wasm"
        timed_out, rc, lout, lerr = cache.link_wasm_wasi(obj_path, exe_path, seed_dir, args.timeout)
    else:
        exe_path = seed_dir / f"{cfg.name}.bin"
        timed_out, rc, lout, lerr = cache.link_native(cfg.target, obj_path, exe_path, args.timeout)
    if timed_out:
        return RunResult(cfg, "timeout", -1, lout, lerr, f"link timed out after {args.timeout}s")
    if rc != 0:
        return RunResult(cfg, "link", rc, lout, lerr, f"linker failed (rc={rc})")

    exec_cmd = [*launchers[cfg.target], str(exe_path)]
    timed_out, rc, rout, rerr = _run_bounded(exec_cmd, timeout=args.timeout)
    if timed_out:
        return RunResult(cfg, "timeout", -1, rout, rerr, f"execution timed out after {args.timeout}s")
    return RunResult(cfg, "ok", rc, rout, rerr)


def check_tape_ir_contract(
    args,
    cache: RuntimeCache,
    launchers: dict[str, list[str]],
    configs: list[BuildConfig],
    work: Path,
) -> None:
    cdir = work / "contract"
    cdir.mkdir(parents=True, exist_ok=True)

    # 1. Standalone 100%-direct-SSA-tape `pub fn main() -> U32` (zero Dew expressions):
    #    computes ((19 + 23) ^ 0) = 42 via OP_CONST -> OP_ALIAS chain -> OP_I32_ADD -> OP_RETURN.
    pure_tape_src = cdir / "pure_main.tape.dew"
    pure_tape_src.write_text(
        "pub fn main() -> U32 {\n"
        "    tape_ir 0 0\n"
        "    0 19 0 0 0 0 1\n"       # row 7:  OP_CONST 19 : U32
        "    0 23 0 0 0 0 1\n"       # row 14: OP_CONST 23 : U32
        "    3 7 0 0 0 0 1\n"        # row 21: OP_ALIAS -> row 7
        "    3 21 0 0 0 0 1\n"       # row 28: OP_ALIAS -> row 21
        "    106 28 14 0 0 0 1\n"    # row 35: OP_I32_ADD row28, row14 : U32
        "    25 35 0 0 0 0 0\n"      # row 42: OP_RETURN row35
        "}\n",
        encoding="utf-8",
    )

    # 1a. Duplicate --tape-ir must fail cleanly with exit 2 and no stdout.
    timed_out, rc, out, err = _run_bounded(
        [str(args.compiler), "--tape-ir", "--tape-ir", str(pure_tape_src)],
        timeout=args.timeout,
    )
    if timed_out or rc != 2 or out or b"duplicate option: --tape-ir" not in err:
        raise AssertionError(f"duplicate --tape-ir check failed: rc={rc} out={len(out)} err={err!r}")

    # 1b. Without --tape-ir, `tape_ir` body MUST NOT be accepted as normal Dew syntax.
    timed_out, rc, out, err = _run_bounded(
        [str(args.compiler), str(pure_tape_src)],
        timeout=args.timeout,
    )
    if timed_out or rc == 0 or out:
        raise AssertionError(f"opt-in gate failed: --tape-ir body compiled without flag (rc={rc})")

    # 1c. With --tape-ir, pure-tape `main()` must compile & return exit code 42 on every active config.
    for cfg in configs:
        res = run_one_tape_config(args, cache, launchers, cdir, pure_tape_src, cfg)
        expected_rc = 0 if cfg.compile_only else 42
        if res.stage != "ok" or res.returncode != expected_rc or res.stdout or res.stderr:
            raise AssertionError(
                f"pure-tape main() failed on {cfg.name}: stage={res.stage} rc={res.returncode} "
                f"out={res.stdout!r} err={res.stderr!r} detail={res.detail}"
            )

    # 1d. Regression check for unary OP_I32_EQZ (69) / OP_I64_EQZ (80) across all 4 ISAs (debug+release):
    #     returns eqz32(0) + (eqz32(7) << 1) + (eqz64(0) << 2) + (eqz64(9) << 3) == 1 + 0 + 4 + 0 == 5.
    eqz_src = cdir / "eqz_unary.tape.dew"
    eqz_src.write_text(
        "fn eqz_probe(a: U32, b: U32, c: U64, d: U64) -> U32 {\n"
        "    tape_ir 0 147\n"
        "    1 0 0 0 0 0 1\n"        # 7:   param 0 (U32 = 0)
        "    1 1 0 0 0 0 1\n"        # 14:  param 1 (U32 = 7)
        "    1 2 0 0 0 0 3\n"        # 21:  param 2 (U64 = 0)
        "    1 3 0 0 0 0 3\n"        # 28:  param 3 (U64 = 9)
        "    43 7 0 0 0 0 1\n"       # 35:  black_box(a)
        "    43 14 0 0 0 0 1\n"      # 42:  black_box(b)
        "    43 21 0 0 0 0 3\n"      # 49:  black_box(c)
        "    43 28 0 0 0 0 3\n"      # 56:  black_box(d)
        "    69 35 0 0 0 0 5\n"      # 63:  OP_I32_EQZ(a) -> true (1)
        "    69 42 0 0 0 0 5\n"      # 70:  OP_I32_EQZ(b) -> false (0)
        "    80 49 0 0 0 0 5\n"      # 77:  OP_I64_EQZ(c) -> true (1)
        "    80 56 0 0 0 0 5\n"      # 84:  OP_I64_EQZ(d) -> false (0)
        "    0 1 0 0 0 0 1\n"        # 91:  const 1u32
        "    0 2 0 0 0 0 1\n"        # 98:  const 2u32
        "    0 3 0 0 0 0 1\n"        # 105: const 3u32
        "    116 70 91 0 0 0 1\n"    # 112: (eqz32(b) << 1)
        "    116 77 98 0 0 0 1\n"    # 119: (eqz64(c) << 2)
        "    116 84 105 0 0 0 1\n"   # 126: (eqz64(d) << 3)
        "    106 63 112 0 0 0 1\n"   # 133: eqz32(a) + (eqz32(b) << 1)
        "    106 133 119 0 0 0 1\n"  # 140: + (eqz64(c) << 2)
        "    106 140 126 0 0 0 1\n"  # 147: + (eqz64(d) << 3) == 5
        "}\n"
        "pub fn main() -> U32 { eqz_probe(0u32, 7u32, 0u64, 9u64) }\n",
        encoding="utf-8",
    )
    for cfg in configs:
        res = run_one_tape_config(args, cache, launchers, cdir, eqz_src, cfg)
        expected_rc = 0 if cfg.compile_only else 5
        if res.stage != "ok" or res.returncode != expected_rc or res.stdout or res.stderr:
            raise AssertionError(
                f"OP_I32_EQZ/OP_I64_EQZ regression failed on {cfg.name}: stage={res.stage} "
                f"rc={res.returncode} out={res.stdout!r} err={res.stderr!r} detail={res.detail}"
            )

    # 2. Malformed direct SSA tapes MUST be caught loudly at `inject` by `--tape-ir --verify-ir`:
    bad_cases = [
        (
            "oob_operand",
            "pub fn main() -> U32 {\n"
            "    tape_ir 0 14\n"
            "    0 1 0 0 0 0 1\n"
            "    106 7 700 0 0 0 1\n"
            "}\n",
            b"pass inject",
        ),
        (
            "cyclic_alias",
            "pub fn main() -> U32 {\n"
            "    tape_ir 0 21\n"
            "    3 14 0 0 0 0 1\n"
            "    3 7 0 0 0 0 1\n"
            "    106 7 14 0 0 0 1\n"
            "}\n",
            b"pass inject",
        ),
        (
            "bad_type",
            "pub fn main() -> U32 {\n"
            "    tape_ir 0 21\n"
            "    0 1 0 0 0 0 1\n"
            "    0 2 0 0 0 0 3\n"
            "    106 7 14 0 0 0 1\n"
            "}\n",
            b"pass inject",
        ),
        (
            "cyclic_arg_link",
            "fn helper_trim(unused_a: U32, used_b: U32) -> U32 { used_b + 1u32 }\n"
            "pub fn main() -> U32 {\n"
            "    tape_ir 0 28\n"
            "    0 1 0 0 0 0 1\n"
            "    5 7 21 0 0 0 0\n"
            "    5 7 14 0 0 0 0\n"
            "    4 @helper_trim 14 0 0 0 1\n"
            "}\n",
            b"pass inject",
        ),
    ]
    for name, text, expected_msg in bad_cases:
        bad_path = cdir / f"bad_{name}.tape.dew"
        bad_path.write_text(text, encoding="utf-8")
        timed_out, rc, out, err = _run_bounded(
            [str(args.compiler), "--tape-ir", "--verify-ir", "--target=x86_64", "--os=linux", str(bad_path)],
            timeout=args.timeout,
        )
        if timed_out or rc != 3 or out or b"IR verification failed" not in err or expected_msg not in err:
            raise AssertionError(
                f"malformed tape {name} was not caught at inject: rc={rc} out={len(out)} err={err!r}"
            )


def save_failure(args, seed: int, src_bytes: bytes, reason: str, results: list[RunResult]) -> Path:
    dest = args.save_dir / f"tape_seed_{seed}"
    dest.mkdir(parents=True, exist_ok=True)
    src_file = dest / f"tape_seed_{seed}.dew"
    src_file.write_bytes(src_bytes)

    lines = [
        f"seed: {seed}",
        f"complexity: {args.complexity}",
        f"allow_traps: {args.allow_traps}",
        f"reason: {reason}",
        "",
        "reproduce generator:",
        f"  {args.generator} --seed {seed} --complexity {args.complexity}"
        + (" --allow-traps" if args.allow_traps else ""),
        "reproduce runner:",
        f"  {sys.executable} scripts/tape_fuzz_diff.py --seed {seed} --complexity {args.complexity}"
        + (f" --targets {args.targets}" if args.targets != ",".join(ALL_TARGETS) else "")
        + (" --require-all-targets" if args.require_all_targets else "")
        + ("" if args.allow_traps else " --no-traps"),
        "",
        "results:",
    ]
    for r in results:
        lines.append(
            f"  [{r.config.name}] stage={r.stage} rc={r.returncode} "
            f"stdout={r.stdout!r} stderr={r.stderr!r} detail={r.detail}"
        )
    (dest / "report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dest


def run_seed(
    args,
    cache: RuntimeCache,
    launchers: dict[str, list[str]],
    configs: list[BuildConfig],
    work: Path,
    seed: int,
    check_determinism: bool = False,
) -> tuple[bool, int, str, bytes, list[RunResult]]:
    seed_dir = work / f"seed-{seed}"
    seed_dir.mkdir(parents=True, exist_ok=True)
    src_path = seed_dir / f"tape_seed_{seed}.dew"

    gen_cmd = [str(args.generator), "--seed", str(seed), "--complexity", str(args.complexity)]
    if args.allow_traps:
        gen_cmd.append("--allow-traps")
    timed_out, rc, src_bytes, gen_err = _run_bounded(gen_cmd, timeout=args.timeout)
    if timed_out or rc != 0 or not src_bytes:
        reason = f"generator failed (timed_out={timed_out}, rc={rc}): {gen_err.decode('utf-8', 'replace')}"
        return False, seed, reason, src_bytes, []

    if check_determinism:
        timed_out2, rc2, src_bytes2, gen_err2 = _run_bounded(gen_cmd, timeout=args.timeout)
        if timed_out2 or rc2 != 0 or src_bytes2 != src_bytes:
            reason = f"generator non-deterministic on seed {seed} (rc2={rc2}, err={gen_err2!r})"
            return False, seed, reason, src_bytes, []

    src_path.write_bytes(src_bytes)
    results: list[RunResult] = []
    for cfg in configs:
        res = run_one_tape_config(args, cache, launchers, seed_dir, src_path, cfg)
        results.append(res)

    try:
        if not args.keep_workdir:
            shutil.rmtree(seed_dir, ignore_errors=True)
    except OSError:
        pass

    for r in results:
        if r.stage != "ok":
            return False, seed, f"{r.config.name}: {r.detail}", src_bytes, results

    expected_trap = args.allow_traps and (seed % 10 == 9)
    exec_results = [r for r in results if not r.config.compile_only]
    if not exec_results:
        return True, seed, "", src_bytes, results
    ref = exec_results[0]
    for other in exec_results[1:]:
        if (
            other.returncode != ref.returncode
            or other.stdout != ref.stdout
            or other.stderr != ref.stderr
        ):
            reason = (
                f"differential mismatch between {ref.config.name} "
                f"(rc={ref.returncode}, stdout={ref.stdout!r}, stderr={ref.stderr!r}) "
                f"and {other.config.name} "
                f"(rc={other.returncode}, stdout={other.stdout!r}, stderr={other.stderr!r})"
            )
            return False, seed, reason, src_bytes, results

    if not CHECKSUM_RE.match(ref.stdout):
        return False, seed, f"invalid checksum stdout format: {ref.stdout!r}", src_bytes, results

    if expected_trap:
        if ref.returncode != 70 or not ref.stderr.startswith(b"trap: "):
            return (
                False,
                seed,
                f"trap seed {seed} expected rc=70 and trap stderr, got rc={ref.returncode} stderr={ref.stderr!r}",
                src_bytes,
                results,
            )
    else:
        if ref.returncode < 0 or ref.returncode > 63 or ref.stderr:
            return (
                False,
                seed,
                f"non-trap seed {seed} unexpected rc={ref.returncode} or stderr={ref.stderr!r}",
                src_bytes,
                results,
            )

    return True, seed, ref.stdout.decode("ascii").strip(), src_bytes, results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, default=ROOT / "build/dewdrop-dew")
    parser.add_argument("--generator", type=Path, default=ROOT / "build/dewtapefuzz")
    parser.add_argument("--seed", type=int, default=None, help="Run a single specific seed")
    parser.add_argument("--start-seed", type=int, default=1, help="First seed (default: 1)")
    parser.add_argument("--seeds", type=int, default=None, help="Number of seeds to test")
    parser.add_argument("--default-seeds", type=int, default=20, help=argparse.SUPPRESS)
    parser.add_argument("--minutes", type=float, default=0.0, help="Optional wall-clock budget in minutes")
    parser.add_argument("--complexity", type=int, choices=(1, 2, 3), default=2)
    parser.add_argument("--allow-traps", dest="allow_traps", action="store_true", default=True)
    parser.add_argument("--no-traps", dest="allow_traps", action="store_false")
    parser.add_argument("--skip-contract", action="store_true", help="Skip --tape-ir CLI/verifier contract tests")
    parser.add_argument("--targets", default=",".join(ALL_TARGETS))
    parser.add_argument("--require-all-targets", action="store_true")
    parser.add_argument("--timeout", type=float, default=10.0, help="Hard timeout in seconds per step (default: 10)")
    parser.add_argument("--jobs", type=int, default=min(4, max(1, os.cpu_count() or 2)))
    parser.add_argument("--save-dir", type=Path, default=ROOT / "build/tape-fuzz-failures")
    parser.add_argument("--keep-workdir", action="store_true")
    parser.add_argument("--clang", default=os.environ.get("CLANG", "clang"))
    parser.add_argument("--lld", default=os.environ.get("LLD", "lld"))
    parser.add_argument(
        "--qemu-aarch64",
        default=shutil.which("qemu-aarch64") or shutil.which("qemu-aarch64-static") or "qemu-aarch64-static",
    )
    parser.add_argument(
        "--qemu-riscv64",
        default=shutil.which("qemu-riscv64") or shutil.which("qemu-riscv64-static") or "qemu-riscv64-static",
    )
    parser.add_argument("--wasmtime", default=os.environ.get("WASMTIME", "wasmtime"))
    parser.add_argument("--wat2wasm", default="wat2wasm")
    parser.add_argument("--wasm-merge", default="wasm-merge")
    parser.add_argument("--wasm-opt", default="wasm-opt")
    args = parser.parse_args()

    args.compiler = args.compiler.resolve()
    args.generator = args.generator.resolve()
    if not args.compiler.is_file():
        print(f"error: compiler not found: {args.compiler}", file=sys.stderr)
        return 2
    if not args.generator.is_file():
        print(f"error: generator not found: {args.generator}", file=sys.stderr)
        return 2

    if args.seed is not None:
        if args.seed < 0 or args.seed >= (1 << 64):
            parser.error("--seed must be in 0..2^64-1")
        args.start_seed = args.seed
        args.seeds = 1
        args.minutes = 0.0
    if args.start_seed < 0 or args.start_seed >= (1 << 64):
        parser.error("--start-seed must be in 0..2^64-1")
    if args.seeds is not None and args.seeds < 1:
        parser.error("--seeds must be >= 1")
    if args.default_seeds < 1:
        parser.error("--default-seeds must be >= 1")
    if args.minutes < 0.0:
        parser.error("--minutes must be >= 0")
    if args.timeout <= 0.0:
        parser.error("--timeout must be > 0")
    if args.jobs < 1:
        parser.error("--jobs must be >= 1")

    requested_targets = [t.strip() for t in args.targets.split(",") if t.strip()]
    try:
        active_targets, launchers = resolve_launchers(args, requested_targets)
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    configs = build_configs(active_targets)

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    t0 = time.monotonic()

    tmp_ctx = tempfile.TemporaryDirectory(prefix="dewdrop-tape-fuzz-")
    work = Path(tmp_ctx.name)
    try:
        cache = RuntimeCache(args, work, active_targets)
        prep_s = time.monotonic() - t0

        if not args.skip_contract:
            check_tape_ir_contract(args, cache, launchers, configs, work)

        deadline = (time.monotonic() + args.minutes * 60.0) if args.minutes > 0.0 else None
        if args.seeds is not None:
            max_seeds: int | None = args.seeds
        elif deadline is not None:
            max_seeds = None
        else:
            max_seeds = args.default_seeds

        print(
            f"dewtapefuzz: targets={','.join(active_targets)} ({len(configs)} configs/seed, "
            f"complexity={args.complexity}, traps={'on' if args.allow_traps else 'off'}, "
            f"jobs={args.jobs}, timeout={args.timeout}s, rt_cache={prep_s:.2f}s)",
            flush=True,
        )

        # Verify generator determinism on the first seed before fanning out.
        first_seed = args.start_seed
        ok, seed, info, src_bytes, results = run_seed(
            args, cache, launchers, configs, work, first_seed, check_determinism=True
        )
        seeds_done = 1
        trap_seeds = 1 if (args.allow_traps and first_seed % 10 == 9) else 0
        if not ok:
            saved = save_failure(args, seed, src_bytes, info, results)
            print(f"FAIL seed={seed}: {info}\n  saved repro to {saved}", file=sys.stderr)
            return 1

        next_seed = first_seed + 1

        def has_more() -> bool:
            if max_seeds is not None and (next_seed - first_seed) >= max_seeds:
                return False
            if deadline is not None and time.monotonic() >= deadline:
                return False
            return True

        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            inflight = {}
            while len(inflight) < max(1, args.jobs) and has_more():
                s = next_seed
                next_seed += 1
                inflight[pool.submit(run_seed, args, cache, launchers, configs, work, s, False)] = s

            while inflight:
                for fut in as_completed(list(inflight.keys())):
                    inflight.pop(fut)
                    ok, seed, info, src_bytes, results = fut.result()
                    seeds_done += 1
                    if args.allow_traps and seed % 10 == 9:
                        trap_seeds += 1
                    if not ok:
                        saved = save_failure(args, seed, src_bytes, info, results)
                        print(f"FAIL seed={seed}: {info}\n  saved repro to {saved}", file=sys.stderr)
                        for rem in inflight:
                            rem.cancel()
                        return 1
                    if seeds_done % 10 == 0:
                        elapsed = time.monotonic() - t0
                        print(
                            f"  [{seeds_done} seeds, {seeds_done * len(configs)} runs, "
                            f"{elapsed:.1f}s] last seed={seed} checksum={info}",
                            flush=True,
                        )
                    while len(inflight) < max(1, args.jobs) and has_more():
                        s = next_seed
                        next_seed += 1
                        inflight[pool.submit(run_seed, args, cache, launchers, configs, work, s, False)] = s
                    break

        elapsed = time.monotonic() - t0
        total_runs = seeds_done * len(configs)
        print(
            f"PASS: {seeds_done} seeds ({trap_seeds} trap seeds), "
            f"{total_runs} compiles+executions across {len(active_targets)} targets "
            f"({len(configs)} target/opt configs/seed), 0 mismatches in {elapsed:.2f}s "
            f"({seeds_done / max(elapsed, 0.001):.2f} seeds/s)",
            flush=True,
        )
        return 0
    finally:
        if not args.keep_workdir:
            tmp_ctx.cleanup()
        else:
            print(f"kept workdir: {work}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
