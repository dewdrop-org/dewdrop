#!/usr/bin/env python3
"""C99 conformance, pure-Dew libc, and mixed .c/.dew verification suite."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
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


def resolve_compiler_for_dew(dew: str, compiler_arg: str | None) -> Path:
    if compiler_arg:
        comp = Path(compiler_arg).resolve()
        if not comp.is_file():
            raise AssertionError(f"compiler binary not found: {comp}")
        return comp
    dew_path = Path(dew).resolve()
    suffix = dew_path.suffix
    for cand in (
        dew_path.with_name("dewdrop-dew" + suffix),
        dew_path.with_name("dewdrop" + suffix),
    ):
        if cand.is_file():
            return cand
    raise AssertionError(
        f"compiler binary not found next to {dew_path} (pass --compiler explicitly if located elsewhere)"
    )


def run_wide_param_branch_refine_checks(compiler: Path, tmp_root: Path) -> None:
    """Regression checks for 33-param 160-branch K_CORE branch-refinement walks."""
    analyze_re = re.compile(r"analyze:\s+([0-9]+(?:\.[0-9]+)?)\s*ms")
    params33 = ", ".join(f"unsigned p{i}" for i in range(33))

    def gen_branch_repro(
        nparams: int,
        nbranches: int,
        extra_decl: str = "",
        body_prefix: str = "",
        assert_line: str = '__CPROVER_assert(p0 == p0, "ok");',
    ) -> str:
        params = ", ".join(f"unsigned p{i}" for i in range(nparams))
        lines = ["unsigned g;"]
        if extra_decl:
            lines.append(extra_decl)
        lines.append(f"unsigned check({params}) {{")
        if body_prefix:
            lines.append(body_prefix)
        lines.append(f"    {assert_line}")
        for n in range(1, nbranches + 1):
            lines.append(f"    if (g < {n}u) return p1;")
        lines.append(f"    return p{nparams - 1};")
        lines.append("}")
        return "\n".join(lines) + "\n"

    def run_prove(src_path: Path, expect_rc: int, extra_flags: tuple[str, ...] = ("--time-passes",)) -> subprocess.CompletedProcess[str]:
        res = subprocess.run(
            [
                str(compiler),
                "--target=x86_64",
                "--os=linux",
                "--prove-only",
                "--prove-strict",
                *extra_flags,
                str(src_path),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if res.returncode != expect_rc:
            raise AssertionError(
                f"{src_path.name}: expected rc={expect_rc}, got rc={res.returncode}\n"
                f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}"
            )
        if expect_rc == 4 and "proof verification failed" not in res.stderr:
            raise AssertionError(
                f"{src_path.name}: expected proof verification failure diagnostic, got:\n{res.stderr}"
            )
        return res

    def run_analyze_ms(src_path: Path) -> float:
        res = run_prove(src_path, 0, ("--time-passes",))
        m = analyze_re.search(res.stderr)
        if not m:
            raise AssertionError(f"{src_path.name}: missing analyze timing in stderr:\n{res.stderr}")
        return float(m.group(1))

    def run_kcore_facts(src_path: Path) -> int:
        res = run_prove(src_path, 0, ("--prove-report=json",))
        try:
            report = json.loads(res.stderr)
        except json.JSONDecodeError as exc:
            raise AssertionError(f"{src_path.name}: invalid prove-report JSON: {exc}\n{res.stderr}") from exc
        for fn_rec in report.get("functions", []):
            if fn_rec.get("name") == "check":
                return int(fn_rec["k_core_facts"])
        raise AssertionError(f"{src_path.name}: missing `check` entry in prove-report JSON:\n{res.stderr}")

    pos32 = tmp_root / "wide32_160br.c"
    pos33 = tmp_root / "wide33_160br.c"
    pos33_store = tmp_root / "wide33_160br_store.c"
    pos32.write_text(gen_branch_repro(32, 160), encoding="utf-8")
    pos33.write_text(gen_branch_repro(33, 160), encoding="utf-8")
    pos33_store.write_text(
        gen_branch_repro(33, 160, extra_decl="unsigned g2;", body_prefix="    g2 = p0;"),
        encoding="utf-8",
    )

    # One warm-up pass followed by 3 interleaved timed runs (median reduces transient load noise).
    for path in (pos32, pos33, pos33_store):
        run_analyze_ms(path)
    t32_samples: list[float] = []
    t33_samples: list[float] = []
    t33s_samples: list[float] = []
    for _ in range(3):
        t32_samples.append(run_analyze_ms(pos32))
        t33_samples.append(run_analyze_ms(pos33))
        t33s_samples.append(run_analyze_ms(pos33_store))
    t32 = sorted(t32_samples)[1]
    t33 = sorted(t33_samples)[1]
    t33s = sorted(t33s_samples)[1]

    # Guard against O(|wl|^2) blowup in K_CORE branch-refinement dependency walks using a
    # fixed floor (60/80 ms) plus relative bound (12x/15x the 32-parameter control); before
    # indexing visited rows, 33-param 160-branch took ~68-120x the 32-param control (>170 ms).
    limit33 = max(60.0, t32 * 12.0)
    limit33s = max(80.0, t32 * 15.0)
    if t33 > limit33:
        raise AssertionError(
            f"33-param 160-branch analyze regressed: {t33:.3f} ms > {limit33:.3f} ms "
            f"(32-param control={t32:.3f} ms)"
        )
    if t33s > limit33s:
        raise AssertionError(
            f"33-param 160-branch (with store) analyze regressed: {t33s:.3f} ms > {limit33s:.3f} ms "
            f"(32-param control={t32:.3f} ms)"
        )

    # Non-vacuous K_CORE certification vs conservative suppression checks via --prove-report=json.
    p0_br = tmp_root / "wide33_160br_p0_br.c"
    p32_br = tmp_root / "wide33_160br_p32_br.c"
    sink_p0 = tmp_root / "wide33_160br_sink_p0.c"
    sink_p32 = tmp_root / "wide33_160br_sink_p32.c"
    cap200 = tmp_root / "wide33_200br_cap.c"
    p0_br.write_text(gen_branch_repro(33, 160, body_prefix="    if (p0 == 0u) { g = 1u; }"), encoding="utf-8")
    p32_br.write_text(gen_branch_repro(33, 160, body_prefix="    if (p32 == 0u) { g = 1u; }"), encoding="utf-8")
    sink_decl = 'static void sink_u32(unsigned v) { __CPROVER_assert(v == v, "ok"); g = v; }'
    sink_p0.write_text(gen_branch_repro(33, 160, extra_decl=sink_decl, body_prefix="    sink_u32(p0);"), encoding="utf-8")
    sink_p32.write_text(gen_branch_repro(33, 160, extra_decl=sink_decl, body_prefix="    sink_u32(p32);"), encoding="utf-8")
    cap200.write_text(gen_branch_repro(33, 200), encoding="utf-8")

    kf_pos33 = run_kcore_facts(pos33)
    kf_pos33_store = run_kcore_facts(pos33_store)
    kf_p0_br = run_kcore_facts(p0_br)
    kf_p32_br = run_kcore_facts(p32_br)
    kf_sink_p0 = run_kcore_facts(sink_p0)
    kf_sink_p32 = run_kcore_facts(sink_p32)
    kf_cap200 = run_kcore_facts(cap200)

    if kf_pos33 < 500 or kf_pos33_store < 500:
        raise AssertionError(
            f"expected K_CORE branch refinements on clean 33-param 160-branch inputs "
            f"(got pos33={kf_pos33}, pos33_store={kf_pos33_store})"
        )
    if kf_p0_br < 500 or kf_p32_br >= 250 or (kf_p0_br - kf_p32_br) < 400:
        raise AssertionError(
            f"p32-controlled branched store did not suppress K_CORE branch refinement "
            f"(p0_br={kf_p0_br}, p32_br={kf_p32_br})"
        )
    if kf_sink_p0 < 500 or kf_sink_p32 >= 250 or (kf_sink_p0 - kf_sink_p32) < 400:
        raise AssertionError(
            f"mutating call capturing p32 did not suppress K_CORE branch refinement "
            f"(sink_p0={kf_sink_p0}, sink_p32={kf_sink_p32})"
        )
    if kf_cap200 >= 300:
        raise AssertionError(
            f"200-branch (> PCHK_OCCURS_CAP=512) case did not conservatively suppress K_CORE "
            f"branch refinement (got k_core_facts={kf_cap200})"
        )

    # Paired positive (rc=0) / negative (rc=4) C99 assertion controls where the unmutated
    # baseline genuinely passes and only the off-by-one or p32-clobber mutation fails.
    def write_pair_case(name: str, head_block: str) -> Path:
        p = tmp_root / name
        p.write_text(
            "\n".join(
                [
                    "unsigned g;",
                    f"unsigned check({params33}) {{",
                    head_block,
                    *[f"    if (g < {n}u) return p1;" for n in range(2, 161)],
                    "    return p32;",
                    "}",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        return p

    run_prove(
        write_pair_case(
            "wide33_160br_pair_iv_ok.c",
            '    unsigned v = g;\n    if (v < 1u) {\n        __CPROVER_assert(v == 0u, "ok");\n        return p1;\n    }',
        ),
        0,
        (),
    )
    run_prove(
        write_pair_case(
            "wide33_160br_pair_iv_offbyone.c",
            '    unsigned v = g;\n    if (v < 2u) {\n        __CPROVER_assert(v == 0u, "off-by-one");\n        return p1;\n    }',
        ),
        4,
        (),
    )
    run_prove(
        write_pair_case(
            "wide33_160br_pair_clobber_ok.c",
            '    unsigned x = p0;\n    if (x < 1u) {\n        __CPROVER_assert(x == 0u, "ok");\n        return p1;\n    }',
        ),
        0,
        (),
    )
    run_prove(
        write_pair_case(
            "wide33_160br_pair_clobber_bad.c",
            '    unsigned x = p0;\n    if (x < 1u) {\n        x = p32;\n        __CPROVER_assert(x == 0u, "clobbered");\n        return p1;\n    }',
        ),
        4,
        (),
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Run Dewdrop C99 conformance suite.")
    ap.add_argument("--dew", default=str(ROOT / "build" / "dew"))
    ap.add_argument("--compiler", default=None, help="Optional dewdrop compiler binary (defaults to sibling of --dew)")
    ap.add_argument("--targets", default="auto", help="Comma-separated targets or 'auto'")
    ap.add_argument("--jobs", type=int, default=min(8, os.cpu_count() or 4))
    args = ap.parse_args()

    dew = args.dew
    if not Path(dew).is_file():
        print(f"error: dew binary not found: {dew}", file=sys.stderr)
        return 2
    compiler = resolve_compiler_for_dew(dew, args.compiler)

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
        run_wide_param_branch_refine_checks(compiler, tmp_root)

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
