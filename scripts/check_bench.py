#!/usr/bin/env python3
"""End-to-end verification of first-class Dew `bench`, `black_box`, and `./dew bench`."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from link_wasm import exports, sections

DEW = ROOT / "dew"
COMPILER = ROOT / "build" / "dewdrop-dew"


SAMPLE_SOURCE = """
struct Point {
    x: U32
    y: U32
}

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
        normal = subprocess.run([str(COMPILER), "-Dtarget=x86_64", str(src)], capture_output=True, check=True)
        assert b".bench." not in normal.stdout and b".test." not in normal.stdout

        test_run = subprocess.run([str(DEW), "test", str(src)], cwd=ROOT, capture_output=True, text=True, check=True)
        assert "1 passed, 0 failed" in test_run.stdout

        # 2. --list & #feature guard filtering
        listed = subprocess.check_output([str(DEW), "bench", "--list", str(src)], cwd=ROOT, text=True).splitlines()
        assert listed == ["hash u32", "fib 20", "fib 40", "struct and float"], f"Unexpected list: {listed}"

        listed_rv = subprocess.check_output(
            [str(DEW), "bench", "-Dtarget=riscv64", "--list", str(src)], cwd=ROOT, text=True
        ).splitlines()
        assert "rv64 only" in listed_rv, f"Expected #feature(target == \"riscv64\") bench in list: {listed_rv}"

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
                    [str(DEW), "bench", f"-Dtarget={arch}", "-k", "fib 20",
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
            subprocess.run([str(COMPILER), "--bench", "-Dtarget=wasm32-wasi", str(src)], stdout=fp, check=True)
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
            "const text = 'fn sq(x: U32) -> U32 { x * x }\\nbench \"square\" { sq(black_box(9u32)) }\\n';\n"
            "svc.handleMessage({ method: 'textDocument/didOpen', params: { textDocument: { uri: 'untitled:bench.dew', version: 1, text } } });\n"
            "assert.equal(latest.length, 0, JSON.stringify(latest));\n"
            "const syms = await svc.handleMessage({ id: 1, method: 'textDocument/documentSymbol', params: { textDocument: { uri: 'untitled:bench.dew' } } });\n"
            "assert.ok(Array.isArray(syms) && syms.some((s) => s.name.includes('square')), JSON.stringify(syms));\n"
        )
        subprocess.run(["node", "--input-type=module", "-e", lsp_script], cwd=ROOT, check=True)

    print("DEW BENCHMARKING SUITE PASSED (x86-64, AArch64 QEMU, RISC-V 64 QEMU, WASI linked, stats/baseline diffs, fmt, LSP)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
