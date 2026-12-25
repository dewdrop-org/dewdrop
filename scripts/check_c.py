#!/usr/bin/env python3
"""C99 conformance, pure-Dew libc, and mixed .c/.dew verification suite."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "c"
CASE_RE = re.compile(r"^c(\d{3})_.*\.(c|dew)$")


def find_qemu(arch: str) -> str | None:
    for name in (f"qemu-{arch}-static", f"qemu-{arch}"):
        p = shutil.which(name)
        if p:
            return p
    return None


def discover_cases() -> list[dict]:
    cases = []
    for p in sorted(FIXTURES.iterdir()):
        if not p.is_file():
            continue
        m = CASE_RE.match(p.name)
        if not m:
            continue
        if p.name.endswith(("_tu_b.c", "_helper.c", "_lib.dew")):
            continue
        meta = {"path": p, "name": p.stem, "mode": "dew-cc", "extra": [], "cflags": [], "args": []}
        lines = p.read_text(encoding="utf-8").splitlines()[:8]
        for ln in lines:
            s = ln.strip()
            if s.startswith("// MODE:"):
                meta["mode"] = s.split(":", 1)[1].strip()
            elif s.startswith("// EXTRA:"):
                for tok in shlex.split(s.split(":", 1)[1].strip()):
                    meta["extra"].append(FIXTURES / tok)
            elif s.startswith("// CFLAGS:"):
                meta["cflags"].extend(shlex.split(s.split(":", 1)[1].strip()))
            elif s.startswith("// ARGS:"):
                meta["args"].extend(shlex.split(s.split(":", 1)[1].strip()))
        cases.append(meta)
    return cases


def check_no_needed(readelf: str | None, elf_path: Path) -> str | None:
    if not readelf:
        return None
    p = subprocess.run([readelf, "-d", str(elf_path)], capture_output=True, text=True, timeout=15)
    if p.returncode != 0:
        return f"readelf failed: {p.stderr.strip()}"
    if "(NEEDED)" in p.stdout:
        return f"unexpected dynamic NEEDED entries:\n{p.stdout}"
    return None


def run_one(case: dict, target: str, dew: str, tmp_root: Path, qemu: str | None, wasmtime: str | None, readelf: str | None) -> tuple[str, str, bool, str]:
    name = case["name"]
    case_dir = tmp_root / f"{target}_{name}"
    case_dir.mkdir(parents=True, exist_ok=True)
    sources = [str(case["path"])] + [str(e) for e in case["extra"]]
    is_wasm = target == "wasm32-wasi"
    ext = ".wasm" if is_wasm else ""
    out_bin = case_dir / f"{name}{ext}"

    if case["mode"] == "dew-build":
        cmd = [dew, "build", "--verify-ir", "--target", target]
        if not is_wasm:
            cmd += ["--os", "linux"]
        cmd += ["-o", str(out_bin)] + sources
    else:
        cmd = [dew, "cc", "--verify-ir", f"--target={target}"]
        if not is_wasm:
            cmd += ["--os=linux"]
        cmd += case["cflags"] + sources + ["-o", str(out_bin)]

    cp = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=60)
    if cp.returncode != 0:
        return (target, name, False, f"compile failed ({cp.returncode}): {' '.join(cmd)}\nstdout: {cp.stdout}\nstderr: {cp.stderr}")

    if not is_wasm and name in ("c001_pp_obj_fn_macros", "c094_libc_malloc_slabs", "c101_libc_printf_formats", "c109_mixed_c_dew_libc", "c110_mixed_dew_cc"):
        err = check_no_needed(readelf, out_bin)
        if err:
            return (target, name, False, err)

    run_args = list(case["args"])
    if is_wasm:
        assert wasmtime is not None
        rcmd = [wasmtime, "run", f"--dir={case_dir}::.", str(out_bin)] + run_args
    elif target == "x86_64":
        rcmd = [str(out_bin)] + run_args
    else:
        assert qemu is not None
        rcmd = [qemu, str(out_bin)] + run_args

    rp = subprocess.run(rcmd, cwd=case_dir, capture_output=True, text=True, timeout=30)
    if rp.returncode != 0:
        return (target, name, False, f"run failed (exit {rp.returncode}): {' '.join(rcmd)}\nstdout: {rp.stdout}\nstderr: {rp.stderr}")
    return (target, name, True, "")


def run_cli_flag_checks(dew: str, tmp_root: Path, readelf: str | None) -> None:
    src = str(FIXTURES / "c001_pp_obj_fn_macros.c")
    # 1. dew cc -E
    pp = subprocess.run([dew, "cc", "-E", src], cwd=ROOT, capture_output=True, text=True, timeout=30)
    if pp.returncode != 0 or "int main" not in pp.stdout:
        raise AssertionError(f"dew cc -E failed: {pp.returncode}\n{pp.stderr}")
    # 2. dew cc -c (relocatable object)
    obj = tmp_root / "obj_test.o"
    oc = subprocess.run([dew, "cc", "-c", src, "-o", str(obj)], cwd=ROOT, capture_output=True, text=True, timeout=30)
    if oc.returncode != 0 or not obj.is_file() or obj.stat().st_size == 0:
        raise AssertionError(f"dew cc -c failed: {oc.returncode}\n{oc.stderr}")
    # 3. dew cc -O0, -O2, -O3, -g
    for flag in ("-O0", "-O2", "-O3", "-g"):
        exe = tmp_root / f"flag_{flag.lstrip('-')}"
        r = subprocess.run([dew, "cc", flag, "--verify-ir", src, "-o", str(exe)], cwd=ROOT, capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            raise AssertionError(f"dew cc {flag} failed:\n{r.stderr}")
        rx = subprocess.run([str(exe)], capture_output=True, text=True, timeout=15)
        if rx.returncode != 0:
            raise AssertionError(f"dew cc {flag} run failed ({rx.returncode})")
    # 4. dew run main.c
    rr = subprocess.run([dew, "run", str(FIXTURES / "c105_libc_time_errno_atexit_argv.c"), "--", "hello", "42"], cwd=ROOT, capture_output=True, text=True, timeout=30)
    if rr.returncode != 0:
        raise AssertionError(f"dew run .c failed ({rr.returncode}):\n{rr.stdout}\n{rr.stderr}")
    # 5. dew check mixed .c + .dew
    ck = subprocess.run([dew, "check", str(FIXTURES / "c107_mixed_c_calls_dew.c"), str(FIXTURES / "c107_mixed_c_calls_dew_lib.dew")], cwd=ROOT, capture_output=True, text=True, timeout=30)
    if ck.returncode != 0:
        raise AssertionError(f"dew check mixed .c+.dew failed ({ck.returncode}):\n{ck.stdout}\n{ck.stderr}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Run Dewdrop C99 conformance suite.")
    ap.add_argument("--dew", default=str(ROOT / "build" / "dew"))
    ap.add_argument("--targets", default="auto", help="Comma-separated targets or 'auto'")
    ap.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 4))
    args = ap.parse_args()

    dew = args.dew
    if not Path(dew).is_file():
        print(f"error: dew binary not found: {dew}", file=sys.stderr)
        return 2

    readelf = shutil.which("readelf") or shutil.which("llvm-readelf")
    if not readelf and os.environ.get("CI"):
        print("error: readelf/llvm-readelf is required in CI for C99 static-link verification", file=sys.stderr)
        return 2
    wasmtime = shutil.which("wasmtime")
    qemu_map = {
        "aarch64": find_qemu("aarch64"),
        "riscv64": find_qemu("riscv64"),
    }

    if args.targets == "auto":
        targets = ["x86_64"]
        if wasmtime:
            targets.append("wasm32-wasi")
        if qemu_map["aarch64"]:
            targets.append("aarch64")
        if qemu_map["riscv64"]:
            targets.append("riscv64")
    else:
        targets = [t.strip() for t in args.targets.split(",") if t.strip()]

    cases = discover_cases()
    if len(cases) < 100:
        print(f"error: expected >= 100 C99 conformance cases, found {len(cases)}", file=sys.stderr)
        return 2

    t0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="dew-check-c-") as td:
        tmp_root = Path(td)
        run_cli_flag_checks(dew, tmp_root, readelf)

        work = []
        for target in targets:
            for c in cases:
                work.append((c, target))

        failures = []
        counts = {t: 0 for t in targets}
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futs = [
                pool.submit(run_one, c, t, dew, tmp_root, qemu_map.get(t), wasmtime, readelf)
                for c, t in work
            ]
            for fut in as_completed(futs):
                target, name, ok, msg = fut.result()
                if ok:
                    counts[target] += 1
                else:
                    failures.append((target, name, msg))

    dt = time.monotonic() - t0
    if failures:
        failures.sort()
        for target, name, msg in failures[:20]:
            print(f"FAIL [{target}] {name}:\n{msg}\n", file=sys.stderr)
        print(f"check-c FAILED: {len(failures)}/{len(work)} failures in {dt:.1f}s", file=sys.stderr)
        return 1

    summary = ", ".join(f"{t}={counts[t]}/{len(cases)}" for t in targets)
    print(f"check-c PASSED: {len(cases)} C99 conformance tests ({summary}) + CLI flag checks in {dt:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
