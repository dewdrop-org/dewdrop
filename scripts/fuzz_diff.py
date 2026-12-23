#!/usr/bin/env python3
"""Differential cross-target fuzzer driver for Dewdrop (`tooling/fuzz/`).

Generates deterministic, well-typed, terminating Dew programs via `build/dewfuzz`,
compiles each seed under `--opt=debug` and `--opt=release` with `--verify-ir`,
`--verify-after-each-pass`, and `--verify-clobber` (native targets), and asserts
exact stdout, stderr, and exit-code parity across:
  - x86_64 (native)
  - aarch64 (qemu-aarch64)
  - riscv64 (qemu-riscv64)
  - wasm32-wasi (wasmtime)
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from checked_runtime import compile_checked, demand_groups_for_symbols, wasm_storage
import link_wasm
from native_link import linux_objects


ALL_TARGETS = ("x86_64", "aarch64", "riscv64", "wasm32-wasi")
CHECKSUM_RE = re.compile(rb"^[0-9a-f]{1,16}\n$")
WIDE_WARN_TEXT = "warning: Too many arguments for your chosen target will cause function arguments to spill."


@dataclass(frozen=True)
class BuildConfig:
    name: str
    target: str
    opt: str
    clobber: bool
    os_name: str = "linux"
    extra_flags: tuple[str, ...] = ()
    compile_only: bool = False

    def compiler_flags(self) -> tuple[str, ...]:
        flags = [f"--target={self.target}"]
        if self.target != "wasm32-wasi":
            flags.append(f"--os={self.os_name}")
        flags.extend((f"--opt={self.opt}", "--verify-ir", "--verify-after-each-pass"))
        if self.clobber:
            flags.append("--verify-clobber")
        flags.extend(self.extra_flags)
        return tuple(flags)


@dataclass
class RunResult:
    config: BuildConfig
    stage: str  # "ok", "compile", "link", "exec", "timeout"
    returncode: int
    stdout: bytes
    stderr: bytes
    detail: str = ""


def _only_wide_param_warnings(stderr_text: str) -> bool:
    """Return True if compiler stderr is empty or contains only expected wide-param spill warnings."""
    if not stderr_text.strip():
        return True
    lines = stderr_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if WIDE_WARN_TEXT in line:
            i += 1
            # Skip associated source-snippet lines (`-->`, `|`, caret underlines, blank).
            while i < len(lines):
                sub = lines[i]
                if (
                    sub.lstrip().startswith("-->")
                    or sub.lstrip().startswith("|")
                    or re.match(r"^\s*\d+\s*\|", sub)
                    or not sub.strip()
                ):
                    i += 1
                else:
                    break
            continue
        return False
    return True


def _run_bounded(cmd, *, timeout: float, cwd=ROOT) -> tuple[bool, int, bytes, bytes]:
    """Run subprocess with a hard timeout; returns (timed_out, rc, stdout, stderr)."""
    try:
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            timeout=timeout,
        )
        return False, proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout if isinstance(exc.stdout, bytes) else (exc.stdout or "").encode("utf-8", "replace")
        err = exc.stderr if isinstance(exc.stderr, bytes) else (exc.stderr or "").encode("utf-8", "replace")
        return True, -1, out, err


class RuntimeCache:
    """Builds and caches static native and Wasm runtime artifacts once per fuzz session."""

    def __init__(self, args, work: Path, active_targets: list[str]):
        self.args = args
        self.work = work
        self.native_objs: dict[str, list[Path]] = {}
        self.wasm_rt: Path | None = None
        self.wasm_static: list[tuple[Path, str]] = []

        rt_work = work / "rt-cache"
        rt_work.mkdir(parents=True, exist_ok=True)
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
        writer_groups = demand_groups_for_symbols(
            ("ds_writer_init", "ds_writer_write_hex_u64", "ds_writer_write_byte", "ds_writer_flush")
        )
        for target in active_targets:
            if target == "wasm32-wasi":
                self._prepare_wasm(rt_ns, rt_work)
            else:
                tdir = rt_work / target
                tdir.mkdir(parents=True, exist_ok=True)
                self.native_objs[target] = linux_objects(
                    rt_ns, tdir, target, demand_groups=writer_groups
                )

    def _prepare_wasm(self, rt_ns, rt_work: Path):
        wdir = rt_work / "wasm32-wasi"
        wdir.mkdir(parents=True, exist_ok=True)
        runtime = compile_checked(rt_ns, wdir, "wasm32-wasi", "wasm", wasi=True)
        raw_rt = wdir / "rt.wasm"
        raw_rt.write_bytes(link_wasm.replace_exports(runtime.read_bytes(), link_wasm.runtime_names))
        self.wasm_rt = raw_rt

        bindings = ROOT / "runtime" / "wasm"
        foundation = ROOT / "runtime" / "foundation"
        static_sources = (
            (bindings / "wasi.wat", "os"),
            (bindings / "command.wat", "command"),
            (wasm_storage(wdir, False, None), "checked.host"),
            (foundation / "socket_abi.wat", "socket_abi"),
            (ROOT / "runtime" / "checked" / "stdlib_io_wasi.wat", "stdlib.io"),
        )
        for src, label in static_sources:
            out_bin = wdir / f"{label}.wasm"
            subprocess.run((self.args.wat2wasm, src, "-o", out_bin), cwd=ROOT, check=True, timeout=60)
            self.wasm_static.append((out_bin, label))

    def link_native(self, target: str, obj: Path, exe: Path, timeout: float) -> tuple[bool, int, bytes, bytes]:
        flavor = () if Path(self.args.lld).name.startswith("ld.lld") else ("-flavor", "gnu")
        cmd = [
            self.args.lld,
            *flavor,
            "-static",
            "--build-id=none",
            *map(str, self.native_objs[target]),
            str(obj),
            "-o",
            str(exe),
        ]
        return _run_bounded(cmd, timeout=timeout)

    def link_wasm_wasi(self, raw_wasm: Path, linked_wasm: Path, workdir: Path, timeout: float) -> tuple[bool, int, bytes, bytes]:
        assert self.wasm_rt is not None
        app_bytes = raw_wasm.read_bytes()
        host_wat = workdir / f"{raw_wasm.stem}-host.wat"
        host_wasm = workdir / f"{raw_wasm.stem}-host.wasm"
        host_wat.write_text("\n".join(link_wasm.host_module(app_bytes, False, False)), encoding="utf-8")

        timed_out, rc, out, err = _run_bounded(
            [self.args.wat2wasm, str(host_wat), "-o", str(host_wasm)], timeout=timeout
        )
        if timed_out or rc != 0:
            return timed_out, rc, out, err

        combined = workdir / f"{raw_wasm.stem}-combined.wasm"
        merge_cmd = [
            self.args.wasm_merge,
            str(self.wasm_rt),
            "rt",
            str(raw_wasm),
            "app",
            str(host_wasm),
            "host",
        ]
        for mod_path, label in self.wasm_static:
            merge_cmd.extend((str(mod_path), label))
        merge_cmd.extend((*link_wasm.FEATURES, "--rename-export-conflicts", "-o", str(combined)))
        timed_out, rc, out, err = _run_bounded(merge_cmd, timeout=timeout)
        if timed_out or rc != 0:
            return timed_out, rc, out, err

        selected = {"memory", "_start"}
        combined.write_bytes(
            link_wasm.replace_exports(combined.read_bytes(), lambda name, _: name if name in selected else None)
        )
        opt_cmd = [
            self.args.wasm_opt,
            *link_wasm.FEATURES,
            "--remove-unused-module-elements",
            str(combined),
            "-o",
            str(linked_wasm),
        ]
        return _run_bounded(opt_cmd, timeout=timeout)


def build_configs(active_targets: list[str]) -> list[BuildConfig]:
    configs: list[BuildConfig] = []
    for target in active_targets:
        if target == "x86_64":
            # Exercise debug+clobber, full production release (x86-64-v3 peepholes + pass TV),
            # release+clobber, AND Win64 ABI clobber verification (compile-only).
            configs.append(BuildConfig("x86_64-debug", "x86_64", "debug", True))
            configs.append(BuildConfig("x86_64-release", "x86_64", "release", False, extra_flags=("--validate-passes",)))
            configs.append(BuildConfig("x86_64-release-clobber", "x86_64", "release", True))
            configs.append(
                BuildConfig(
                    "x86_64-win64-clobber",
                    "x86_64",
                    "release",
                    True,
                    os_name="windows",
                    extra_flags=("--debug-info=line",),
                    compile_only=True,
                )
            )
        elif target == "wasm32-wasi":
            configs.append(BuildConfig("wasm32-wasi-debug", "wasm32-wasi", "debug", False))
            configs.append(BuildConfig("wasm32-wasi-release", "wasm32-wasi", "release", False))
        elif target == "riscv64":
            configs.append(BuildConfig("riscv64-debug", "riscv64", "debug", True))
            configs.append(BuildConfig("riscv64-release", "riscv64", "release", True))
            configs.append(
                BuildConfig(
                    "riscv64-rvv-clobber",
                    "riscv64",
                    "release",
                    True,
                    extra_flags=("--rvv",),
                    compile_only=True,
                )
            )
        else:
            # On aarch64, --verify-clobber verifies register clobbers with byte-identical output.
            configs.append(BuildConfig(f"{target}-debug", target, "debug", True))
            configs.append(BuildConfig(f"{target}-release", target, "release", True))
    return configs


def resolve_launchers(args, requested_targets: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    launchers: dict[str, list[str]] = {}
    active: list[str] = []
    for target in requested_targets:
        if target == "x86_64":
            launchers[target] = []
            active.append(target)
        elif target == "aarch64":
            qemu = args.qemu_aarch64
            if qemu and shutil.which(qemu):
                launchers[target] = [qemu]
                active.append(target)
            elif args.require_all_targets:
                raise RuntimeError(f"missing emulator for aarch64 ({qemu})")
            else:
                print(f"[warn] skipping aarch64: emulator {qemu!r} not found", file=sys.stderr)
        elif target == "riscv64":
            qemu = args.qemu_riscv64
            if qemu and shutil.which(qemu):
                launchers[target] = [qemu, "-cpu", "rv64,v=false"]
                active.append(target)
            elif args.require_all_targets:
                raise RuntimeError(f"missing emulator for riscv64 ({qemu})")
            else:
                print(f"[warn] skipping riscv64: emulator {qemu!r} not found", file=sys.stderr)
        elif target == "wasm32-wasi":
            required = (
                ("wasmtime", args.wasmtime),
                ("wat2wasm", args.wat2wasm),
                ("wasm-merge", args.wasm_merge),
                ("wasm-opt", args.wasm_opt),
            )
            missing = [f"{label} ({tool!r})" for label, tool in required if not (tool and shutil.which(tool))]
            if not missing:
                launchers[target] = [args.wasmtime, "run", "-W", "multi-memory=y"]
                active.append(target)
            elif args.require_all_targets:
                raise RuntimeError(f"missing wasm32-wasi tools: {', '.join(missing)}")
            else:
                print(f"[warn] skipping wasm32-wasi: missing {', '.join(missing)}", file=sys.stderr)
        else:
            raise ValueError(f"unsupported target: {target}")
    if not active:
        raise RuntimeError("no executable targets available")
    return active, launchers


def run_one_config(
    args,
    cache: RuntimeCache,
    launchers: dict[str, list[str]],
    seed_dir: Path,
    src_path: Path,
    cfg: BuildConfig,
) -> RunResult:
    obj_ext = ".wasm" if cfg.target == "wasm32-wasi" else ".o"
    obj_path = seed_dir / f"{cfg.name}{obj_ext}"
    compile_cmd = [str(args.compiler), *cfg.compiler_flags(), str(src_path)]
    timed_out, rc, out, err = _run_bounded(compile_cmd, timeout=args.timeout)
    if timed_out:
        return RunResult(cfg, "timeout", -1, out, err, f"compile timed out after {args.timeout}s")
    err_text = err.decode("utf-8", "replace")
    if rc != 0:
        layer = (
            "compiler/pass-tv"
            if "pass translation validation failed" in err_text
            else (
                "compiler/verifier"
                if "IR verification failed" in err_text
                else ("compiler/clobber" if "register clobber detected" in err_text else "compiler")
            )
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


def save_failure(args, seed: int, src_bytes: bytes, reason: str, results: list[RunResult]) -> Path:
    dest = args.save_dir / f"seed_{seed}"
    dest.mkdir(parents=True, exist_ok=True)
    src_file = dest / f"seed_{seed}.dew"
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
        f"  {sys.executable} scripts/fuzz_diff.py --seed {seed} --complexity {args.complexity}"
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
    src_path = seed_dir / f"seed_{seed}.dew"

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
        res = run_one_config(args, cache, launchers, seed_dir, src_path, cfg)
        results.append(res)

    try:
        # Clean per-seed build artifacts immediately to keep disk usage flat on long runs.
        if not args.keep_workdir:
            shutil.rmtree(seed_dir, ignore_errors=True)
    except OSError:
        pass

    for r in results:
        if r.stage != "ok":
            return False, seed, f"{r.config.name}: {r.detail}", src_bytes, results

    expected_trap = args.allow_traps and (seed % 10 == 9)
    exec_results = [r for r in results if not r.config.compile_only]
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
    parser.add_argument("--generator", type=Path, default=ROOT / "build/dewfuzz")
    parser.add_argument("--seed", type=int, default=None, help="Run a single specific seed")
    parser.add_argument("--start-seed", type=int, default=1, help="First seed (default: 1)")
    parser.add_argument("--seeds", type=int, default=None, help="Number of seeds to test")
    parser.add_argument("--default-seeds", type=int, default=15, help=argparse.SUPPRESS)
    parser.add_argument("--minutes", type=float, default=0.0, help="Optional wall-clock budget in minutes (for CI)")
    parser.add_argument("--complexity", type=int, choices=(1, 2, 3), default=2)
    parser.add_argument("--allow-traps", dest="allow_traps", action="store_true", default=True)
    parser.add_argument("--no-traps", dest="allow_traps", action="store_false")
    parser.add_argument("--targets", default=",".join(ALL_TARGETS))
    parser.add_argument("--require-all-targets", action="store_true")
    parser.add_argument("--timeout", type=float, default=10.0, help="Hard timeout in seconds per step (default: 10)")
    parser.add_argument("--jobs", type=int, default=min(4, max(1, os.cpu_count() or 2)))
    parser.add_argument("--save-dir", type=Path, default=ROOT / "build/fuzz-failures")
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

    tmp_ctx = tempfile.TemporaryDirectory(prefix="dewdrop-fuzz-")
    work = Path(tmp_ctx.name)
    try:
        cache = RuntimeCache(args, work, active_targets)
        prep_s = time.monotonic() - t0

        deadline = (time.monotonic() + args.minutes * 60.0) if args.minutes > 0.0 else None
        if args.seeds is not None:
            max_seeds: int | None = args.seeds
        elif deadline is not None:
            max_seeds = None
        else:
            max_seeds = args.default_seeds

        print(
            f"dewfuzz: targets={','.join(active_targets)} ({len(configs)} configs/seed, "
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
