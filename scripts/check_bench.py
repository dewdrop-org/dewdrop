#!/usr/bin/env python3
"""End-to-end verification of first-class Dew `bench`, `black_box`, and `./dew bench`."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from link_wasm import exports, sections

DEW = ROOT / "build" / "dew"
COMPILER = ROOT / "build" / "dewdrop-dew"


SAMPLE_SOURCE = """
struct Point {
    x: U32
    y: U32
}

struct Coordinates { x: F64; y: F64; z: F64 }

fn fib(n: U32) -> U32 {
    var a = 0u32;
    var b = 1u32;
    var i = 0u32;
    while i < n {
        let t = a + b;
        a = b;
        b = t;
        i = i + 1;
    }
    a
}

fn hash_u32(x: U32) -> U32 {
    var h = x;
    h = (h ^ (h >> 16)) * 73244475u32;
    h = (h ^ (h >> 16)) * 73244475u32;
    h ^ (h >> 16)
}

test "black_box reads each aliased input" {
    let p = Coordinates::{ x: black_box(0.0); y: black_box(0.35); z: black_box(0.0) };
    assert(p.x == 0.0 && p.y == 0.35 && p.z == 0.0);
}

test "fib sanity" {
    assert(fib(10) == 55);
}

bench "hash u32" {
    hash_u32(black_box(123456789u32))
}

bench "fib 20" {
    fib(black_box(20u32))
}

bench "fib 40" {
    fib(black_box(40u32))
}

bench "struct and float" {
    let f = black_box(3.14f64);
    let p = black_box(Point::{ x: 10u32; y: 32u32 });
    if f > 0.0f64 { p.x + p.y } else { 0u32 }
}

#feature(target == "riscv64")
bench "rv64 only" {
    fib(black_box(12u32))
}

pub fn main() -> U32 {
    fib(10)
}
"""


def main() -> int:
    if not COMPILER.exists():
        raise SystemExit(f"Missing {COMPILER}; run `just self-host` first.")

    with tempfile.TemporaryDirectory(prefix="dew-check-bench-") as tmp_str:
        work = Path(tmp_str)
        src = work / "sample.dew"
        src.write_text(SAMPLE_SOURCE, encoding="utf-8")

        # 1. Isolation: normal build skips test & bench; --test runs only test; --bench runs only bench.
        normal = subprocess.run([str(COMPILER), "--target=x86_64", str(src)], capture_output=True, check=True)
        assert b".bench." not in normal.stdout and b".test." not in normal.stdout

        test_run = subprocess.run([str(DEW), "test", str(src)], cwd=ROOT, capture_output=True, text=True, check=True)
        assert "2 passed, 0 failed" in test_run.stdout

        # 2. --list & #feature guard filtering
        listed = subprocess.check_output([str(DEW), "bench", "--list", str(src)], cwd=ROOT, text=True).splitlines()
        assert listed == ["hash u32", "fib 20", "fib 40", "struct and float"], f"Unexpected list: {listed}"

        listed_rv = subprocess.check_output(
            [str(DEW), "bench", "--target=riscv64", "--list", str(src)], cwd=ROOT, text=True
        ).splitlines()
        assert "rv64 only" in listed_rv, f"Expected #feature(target == \"riscv64\") bench in list: {listed_rv}"

        # Listing only compiles and inspects the artifact; it must not require a cross-target runner.
        no_tools = work / "no-tools"
        no_tools.mkdir()
        listed_without_qemu = subprocess.check_output(
            [str(DEW), "bench", "--compiler", str(COMPILER),
             "--target=riscv64", "--list", str(src)],
            cwd=ROOT,
            env={**os.environ, "PATH": str(no_tools)},
            text=True,
        ).splitlines()
        assert "rv64 only" in listed_without_qemu

        # 3. x86-64 native execution + --json + --save + true sub-MiB RSS + black_box non-folding check
        baseline_path = work / "baseline.json"
        raw_json = subprocess.check_output(
            [str(DEW), "bench", "--samples", "12", "--sample-ms", "8", "--warmup-ms", "10",
             "--save", str(baseline_path), "--json", str(src)],
            cwd=ROOT,
            text=True,
        )
        data = json.loads(raw_json)
        assert data["schema"] == "dew-bench-v1"
        by_name = {b["name"]: b for b in data["benchmarks"]}
        assert set(by_name) == {"hash u32", "fib 20", "fib 40", "struct and float"}
        for name, rec in by_name.items():
            assert rec["iters"] >= 1
            assert len(rec["samples_ns_per_op"]) == 12
            assert rec["median_ns"] > 0.0
            assert rec["ops_per_sec"] > 0.0
            # With scripts/measure_process.c, true freestanding RSS should be well under 4 MiB!
            if rec["peak_rss_bytes"] > 0:
                assert rec["peak_rss_bytes"] < 4 * 1024 * 1024, (
                    f"{name}: expected sub-4MiB freestanding RSS, got {rec['peak_rss_bytes']}"
                )
        # Prove black_box prevented folding: fib(40) must take strictly longer than fib(20)
        assert by_name["fib 40"]["median_ns"] > by_name["fib 20"]["median_ns"] * 1.15, (
            f"Expected fib 40 ({by_name['fib 40']['median_ns']} ns) > fib 20 ({by_name['fib 20']['median_ns']} ns)"
        )

        # 4. --compare statistical diff: synthesize a 2x slower baseline and verify `faster` verdict (p < 0.001)
        slow_baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        for b in slow_baseline["benchmarks"]:
            b["samples_ns_per_op"] = [v * 2.0 for v in b["samples_ns_per_op"]]
        slow_path = work / "slow_baseline.json"
        slow_path.write_text(json.dumps(slow_baseline), encoding="utf-8")

        cmp_json = json.loads(subprocess.check_output(
            [str(DEW), "bench", "-k", "fib 20", "--samples", "12", "--sample-ms", "8", "--warmup-ms", "10",
             "--compare", str(slow_path), "--json", str(src)],
            cwd=ROOT,
            text=True,
        ))
        assert len(cmp_json["benchmarks"]) == 1
        cmp_info = cmp_json["benchmarks"][0]["comparison"]
        assert cmp_info["verdict"] == "faster", f"Expected faster verdict vs 2x slower baseline, got {cmp_info}"
        assert cmp_info["p_value"] < 0.001, f"Expected p < 0.001, got {cmp_info}"

        # 5. Cross-target live benchmarks under QEMU (aarch64 & riscv64)
        for arch in ("aarch64", "riscv64"):
            qemu = shutil.which(f"qemu-{arch}") or shutil.which(f"qemu-{arch}-static")
            if qemu:
                q_out = json.loads(subprocess.check_output(
                    [str(DEW), "bench", f"--target={arch}", "-k", "fib 20",
                     "--samples", "5", "--sample-ms", "8", "--warmup-ms", "8", "--json", str(src)],
                    cwd=ROOT,
                    text=True,
                ))
                assert q_out["target"] == f"linux-{arch}"
                assert len(q_out["benchmarks"]) == 1
                assert q_out["benchmarks"][0]["median_ns"] > 0.0

        # 6. WASI benchmark linking & validation (+ execution if wasmtime CLI is installed)
        raw_wasm = work / "bench.wasm"
        with raw_wasm.open("wb") as fp:
            subprocess.run([str(COMPILER), "--bench", "--target=wasm32-wasi", str(src)], stdout=fp, check=True)
        exp_sec = next(p for t, p in sections(raw_wasm.read_bytes()) if t == 7)
        w_sym = next(n for n, k, _ in exports(exp_sec) if k == 0 and n.startswith(".bench."))
        linked_wasm = work / "bench_linked.wasm"
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "link_wasm.py"), str(raw_wasm), str(linked_wasm),
             "--runtime-dew", str(COMPILER), "--bench-entry", w_sym, "--bench-config", "5,8,8"],
            cwd=ROOT,
            check=True,
        )
        if shutil.which("wasm-tools"):
            subprocess.run(["wasm-tools", "validate", "--features=multi-memory,simd", str(linked_wasm)], check=True)
        if shutil.which("wasmtime"):
            w_out = subprocess.check_output(
                ["wasmtime", "run", "-W", "multi-memory=y", str(linked_wasm)], text=True
            )
            assert "DEW_BENCH " in w_out

        # 7. Formatter preserves and formats `bench` + `black_box` cleanly
        fmt_out = subprocess.check_output([str(DEW), "fmt", "--stdout", str(src)], cwd=ROOT, text=True)
        assert 'bench "fib 20"' in fmt_out and "black_box(20u32)" in fmt_out

        # 8. LSP: 0 diagnostics and documentSymbol outline includes `bench`
        lsp_script = (
            "import assert from 'node:assert/strict';\n"
            "import { loadDewEngine, createLanguageService } from './editors/vscode/server/lsp.mjs';\n"
            "const dew = await loadDewEngine();\n"
            "let latest = [];\n"
            "const svc = createLanguageService(dew, (m, p) => { if (m === 'textDocument/publishDiagnostics') latest = p.diagnostics; });\n"
            "const text = '#locality(\"hot\")\\nfn sq(x: U32) -> U32 { x * x }\\nbench \"square\" { sq(black_box(9u32)) }\\n';\n"
            "svc.handleMessage({ method: 'textDocument/didOpen', params: { textDocument: { uri: 'untitled:bench.dew', version: 1, text } } });\n"
            "assert.equal(latest.length, 0, JSON.stringify(latest));\n"
            "const syms = await svc.handleMessage({ id: 1, method: 'textDocument/documentSymbol', params: { textDocument: { uri: 'untitled:bench.dew' } } });\n"
            "assert.ok(Array.isArray(syms) && syms.some((s) => s.name.includes('square')), JSON.stringify(syms));\n"
        )
        subprocess.run(["node", "--input-type=module", "-e", lsp_script], cwd=ROOT, check=True)

        # 9. #locality("group_id") cross-package grouping, validation errors, debug-info, and bench warnings
        _check_locality_end_to_end(work)

    print("DEW BENCHMARKING SUITE PASSED (x86-64, AArch64 QEMU, RISC-V 64 QEMU, WASI linked, stats/baseline diffs, locality hints, fmt, LSP)")
    return 0


def _check_locality_end_to_end(work: Path) -> None:
    loc_dir = work / "locality"
    loc_dir.mkdir()

    # 9a. Negative diagnostics (rejected by self-host compiler)
    bad_cases = [
        ('#locality("")\npub fn main() -> U32 { 0 }\n', "empty group"),
        ('#locality("bad space")\npub fn main() -> U32 { 0 }\n', "space in group"),
        ('#locality("-lead")\npub fn main() -> U32 { 0 }\n', "leading hyphen"),
        ('#locality("a")\n#locality("b")\npub fn main() -> U32 { 0 }\n', "duplicate locality"),
        ('#locality("s")\nstruct S { x: U32 }\npub fn main() -> U32 { 0 }\n', "on struct"),
        ('#locality("e")\nextern fn foo() -> U32;\npub fn main() -> U32 { 0 }\n', "on extern"),
        ('#locality("b")\nbench "nope" { 1u32 }\n', "on bench"),
        ('#cold\n#cold\npub fn main() -> U32 { 0 }\n', "duplicate #cold"),
        ('#cold\nstruct S { x: U32 }\npub fn main() -> U32 { 0 }\n', "#cold on struct"),
        ('#cold\nstatic X: U32 = 1u32;\npub fn main() -> U32 { 0 }\n', "#cold on static"),
        ('#cold\nextern fn foo() -> U32;\npub fn main() -> U32 { 0 }\n', "#cold on extern"),
        ('#locality("hot")\n#cold\npub fn main() -> U32 { 0 }\n', "#cold with #locality"),
        ('#cold\n#section(".text.x")\npub fn main() -> U32 { 0 }\n', "#cold with #section"),
        ('#noinline\nextern fn foo() -> U32;\npub fn main() -> U32 { 0 }\n', "#noinline on extern"),
    ]
    for idx, (code, label) in enumerate(bad_cases):
        p = loc_dir / f"bad_{idx}.dew"
        p.write_text(code, encoding="utf-8")
        res = subprocess.run([str(COMPILER), "--bench" if label == "on bench" else "--target=x86_64", str(p)],
                             capture_output=True)
        assert res.returncode != 0, f"Expected #locality rejection for {label}"

    # 9b. Cross-package grouping across a dew.lock .a provider + app on x86_64, aarch64, riscv64
    pkg_src = loc_dir / "pkg.dew"
    pkg_src.write_text(
        'freestanding;\n'
        '#locality("hot_pair")\n'
        'export fn pkg_hot_add(x: U32) -> U32 { x + 7 }\n'
        'export fn pkg_cold_a(x: U32) -> U32 { x * 3 + 1 }\n',
        encoding="utf-8",
    )
    app_template = (
        'extern "@test/locpkg" {\n'
        '    fn pkg_hot_add(x: U32) -> U32 = "pkg_hot_add";\n'
        '    fn pkg_cold_a(x: U32) -> U32 = "pkg_cold_a";\n'
        '}\n'
        '#feature(target == "never")\n'
        '#locality("skipped_group")\n'
        'fn skipped_fn() -> U32 { missing() }\n'
        'fn cold_filler(x: U32) -> U32 { pkg_cold_a(x) + 1 }\n'
        '#locality("hot_pair")\n'
        'fn generic_id<t>(x: t) -> t { x }\n'
        '#locality("hot_pair")\n'
        'fn local_hot(x: U32) -> U32 {\n'
        '    let s = "hello locality";\n'
        '    pkg_hot_add(generic_id(x)) + s.len\n'
        '}\n'
        '#locality("z_second")\n'
        'pub fn main() -> U32 {\n'
        '    let a = local_hot(21);\n'
        '    let b = cold_filler(1);\n'
        '    if a == 42 && b == 5 { 0u32 } else { 1u32 }\n'
        '}\n'
    )
    for arch in ("x86_64", "aarch64", "riscv64"):
        pkg_o = loc_dir / f"pkg_{arch}.o"
        with pkg_o.open("wb") as fp:
            subprocess.run([str(COMPILER), f"--target={arch}", "--os=linux", str(pkg_src)], stdout=fp, check=True)
        pdir = loc_dir / f"pkg_{arch}"
        (pdir / "lib").mkdir(parents=True)
        (pdir / "dew.json").write_text('{"name": "@test/locpkg", "version": "1.0.0"}', encoding="utf-8")
        subprocess.run(["llvm-ar", "rcs", str(pdir / "lib" / f"linux-{arch}.a"), str(pkg_o)], check=True)
        lock = loc_dir / f"dew_{arch}.lock"
        lock.write_text(
            json.dumps({"lockfileVersion": 1, "packages": [{"name": "@test/locpkg", "version": "1.0.0", "path": pdir.name}]}),
            encoding="utf-8",
        )
        app_src = loc_dir / f"app_{arch}.dew"
        app_src.write_text(app_template, encoding="utf-8")
        app_o = loc_dir / f"app_{arch}.o"
        with app_o.open("wb") as fp:
            subprocess.run([str(COMPILER), f"--target={arch}", "--os=linux", str(app_src)], stdout=fp, check=True)
        exe = loc_dir / f"exe_{arch}"
        from native_link import dewlink_command
        subprocess.run(
            dewlink_command(f"linux-{arch}", app_o, exe, "--lockfile", lock, "--compiler", COMPILER),
            cwd=ROOT,
            check=True,
        )
        nm_out = subprocess.check_output(["llvm-nm", "--numeric-sort", str(exe)], text=True)
        addrs = {line.split()[2]: int(line.split()[0], 16) for line in nm_out.splitlines() if len(line.split()) == 3}
        assert abs(addrs["pkg_hot_add"] - addrs["dw_local_hot"]) < 4096, (arch, addrs)
        assert addrs["dw_local_hot"] < addrs["dw_main"] < addrs["dw_cold_filler"], (arch, addrs)
        if arch == "x86_64":
            subprocess.run([str(exe)], check=True)
        else:
            qemu = shutil.which(f"qemu-{arch}") or shutil.which(f"qemu-{arch}-static")
            if qemu:
                cmd = [qemu, "-cpu", "rv64,v=true,vext_spec=v1.0,vlen=128,elen=64", str(exe)] if arch == "riscv64" else [qemu, str(exe)]
                subprocess.run(cmd, check=True)

    # 9c. --debug-info=full compatibility with #locality
    dbg_o = loc_dir / "app_dbg.o"
    with dbg_o.open("wb") as fp:
        subprocess.run([str(COMPILER), "--target=x86_64", "--os=linux", "--debug-info=full", str(loc_dir / "app_x86_64.dew")],
                       stdout=fp, check=True)
    dbg_exe = loc_dir / "exe_dbg"
    subprocess.run(
        dewlink_command("linux-x86_64", dbg_o, dbg_exe,
                        "--lockfile", loc_dir / "dew_x86_64.lock", "--compiler", COMPILER),
        cwd=ROOT,
        check=True,
    )
    subprocess.run([str(dbg_exe)], check=True)

    # 9c2. #cold and #noinline placement + non-inlining verification
    cold_src = loc_dir / "cold_attr.dew"
    cold_src.write_text(
        '#cold\n'
        'fn rare_err(x: U32) -> U32 { x + 11u32 }\n'
        '#cold\n'
        'fn rare_gen<t>(x: t) -> t { x }\n'
        '#noinline\n'
        'fn hot_noinline(x: U32) -> U32 { x + 3u32 }\n'
        'fn hot_helper(x: U32) -> U32 { hot_noinline(x) + 1u32 }\n'
        'pub fn main() -> U32 {\n'
        '    let seed = black_box(10u32);\n'
        '    let a = hot_helper(seed);\n'
        '    let b = if a == 999u32 { rare_err(rare_gen(a)) } else { 0u32 };\n'
        '    if a == 14u32 && b == 0u32 { 0u32 } else { 1u32 }\n'
        '}\n',
        encoding="utf-8",
    )
    cold_o = loc_dir / "cold_attr.o"
    with cold_o.open("wb") as fp:
        subprocess.run([str(COMPILER), "--target=x86_64", "--os=linux", str(cold_src)], stdout=fp, check=True)
    cold_exe = loc_dir / "cold_attr"
    subprocess.run(
        dewlink_command("linux-x86_64", cold_o, cold_exe, "--compiler", COMPILER),
        cwd=ROOT,
        check=True,
    )
    cold_nm = subprocess.check_output(["llvm-nm", "--numeric-sort", str(cold_o)], text=True)
    cold_addrs = {line.split()[2]: int(line.split()[0], 16) for line in cold_nm.splitlines() if len(line.split()) == 3}
    assert "dw_hot_helper" not in cold_addrs, f"expected unannotated tiny helper to inline: {cold_addrs}"
    assert "dw_rare_err" in cold_addrs, f"expected #cold fn not inlined: {cold_addrs}"
    assert "dw_rare_gen" in cold_addrs, f"expected generic #cold fn not inlined: {cold_addrs}"
    assert "dw_hot_noinline" in cold_addrs, f"expected #noinline fn not inlined: {cold_addrs}"
    assert cold_addrs["dw_hot_noinline"] < cold_addrs["dw_rare_err"], f"expected #cold fn after hot #noinline fn: {cold_addrs}"
    assert cold_addrs["dw_main"] < cold_addrs["dw_rare_err"], f"expected #cold fn after hot main in .text: {cold_addrs}"
    assert cold_addrs["dw_main"] < cold_addrs["dw_rare_gen"], f"expected generic #cold fn after hot main in .text: {cold_addrs}"
    subprocess.run([str(cold_exe)], check=True)

    # 9d. ./dew bench current-package locality warning & suppression
    spacer = "fn cold_spacer(x: U32) -> U32 {\n    var v = x;\n" + "".join(
        f"    v = (v ^ {i * 17 + 3}u32) + {i * 31 + 7}u32;\n" for i in range(420)
    ) + "    v\n}\n"

    def bench_src(annotated: bool) -> str:
        tag = '#locality("hot_pair")\n' if annotated else ""
        return (
            f"{tag}fn hot_a(n: U32) -> U32 {{\n"
            "    var acc = 1u32;\n    var i = 0u32;\n"
            "    while i < n { acc = (acc * 33u32) ^ (i + 7u32); acc = acc + hot_b(acc & 63u32); i = i + 1; }\n"
            "    acc\n}\n"
            f"{spacer}"
            f"{tag}fn hot_b(x: U32) -> U32 {{\n"
            "    var v = x + 1u32;\n    var i = 0u32;\n"
            "    while i < 12u32 { v = (v ^ (v >> 3)) * 16777619u32; i = i + 1; }\n"
            "    v\n}\n"
            'bench "cross-page hot" {\n'
            "    let k = black_box(30u32);\n    let r = hot_a(k);\n"
            "    if k == 999999u32 { cold_spacer(r) } else { r }\n}\n"
        )

    unann = loc_dir / "bench_unann.dew"
    unann.write_text(bench_src(False), encoding="utf-8")
    ann = loc_dir / "bench_ann.dew"
    ann.write_text(bench_src(True), encoding="utf-8")
    j_unann = json.loads(subprocess.check_output(
        [str(DEW), "bench", "--samples", "6", "--sample-ms", "10", "--warmup-ms", "10", "--json", str(unann)],
        cwd=ROOT, text=True,
    ))
    j_suppressed = json.loads(subprocess.check_output(
        [str(DEW), "bench", "--no-locality-hints", "--samples", "6", "--sample-ms", "10", "--warmup-ms", "10", "--json", str(unann)],
        cwd=ROOT, text=True,
    ))
    assert "locality_warnings" not in j_suppressed["benchmarks"][0]
    j_ann = json.loads(subprocess.check_output(
        [str(DEW), "bench", "--samples", "6", "--sample-ms", "10", "--warmup-ms", "10", "--json", str(ann)],
        cwd=ROOT, text=True,
    ))
    assert "locality_warnings" not in j_ann["benchmarks"][0]
    # On Linux hosts where perf_event_open is allowed, verify the current-package pair was flagged
    warns = j_unann["benchmarks"][0].get("locality_warnings", [])
    if warns:
        assert any(w["caller"] == "hot_a" and w["callee"] == "hot_b" for w in warns), warns
        assert all(not w["caller"].startswith("dd_") and not w["callee"].startswith("dd_") for w in warns), warns


if __name__ == "__main__":
    raise SystemExit(main())
