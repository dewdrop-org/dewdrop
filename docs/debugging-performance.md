# Dewdrop Debugging Performance, Resource Limits, and Overhead (P9 / T97)

This report records real measured compiler, runtime, and interactive debugger metrics for the Dewdrop debugging stack on Linux x86-64, together with enforced boundedness limits per Section 14 of `dewdrop-debugging-plan.pdf`.

## 1. Measurement Environment

| Field | Value |
| --- | --- |
| Host OS / Kernel | Linux 7.2.15-4-omarchy (`x86_64`) |
| CPU | AMD Ryzen 7 8845HS w/ Radeon 780M Graphics (8 cores / 16 threads) |
| Compiler under test | `build/dewdrop-dew` (`feat/ll-dew-b`, measured at `eef6be813df4`) |
| Native debugger engine | Pinned LLVM/LLDB `23.1.3` (`python3 -m debugger.adapter --check-engine`) |
| Wasm host | Wasmtime `39.0.0` |
| Python runtime | CPython `3.14.4` (venv) |
| Per-process RSS helper | `scripts/measure_process.c` (`wait4` from a minimal C parent so Python resident pages do not contaminate child peak RSS) |
| Benchmark script | `scripts/benchmark_debug_p9.py` |
| Repetitions | Compiler & runtime execution: 1 warmup + 7 measured runs; interactive launch: 7; pauses: 10; steps, 100-child pages, and error reads: 15 |

## 2. Compiler Build Overhead (`self_host/`, 35 files, `linux-x86_64`)

Measured by compiling all 35 files in `self_host/sources.txt` with `build/dewdrop-dew -Dtarget=x86_64 -Dos=linux`, plus full native linking and DWARF materialization via `scripts/build_self_host.py`:

| Mode | Flags | Compile Wall Median | Compile Wall p95 | Wall Ratio vs Release | Peak RSS Median | RSS Ratio vs Release | `.text` Bytes | `.dew.debug` Bytes | Linked `.debug_*` Bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `release_none` | `--opt=release --debug-info=none --debug-runtime=off` | 144.8 ms | 146.3 ms | 1.00x | 1,860 KiB | 1.00x | 678,666 B | 0 B | 0 B |
| `release_full` | `--opt=release --debug-info=full --debug-runtime=off` | 237.1 ms | 238.2 ms | 1.64x | 5,932 KiB | 3.19x | 678,666 B | 1,561,747 B | 671,941 B |
| `debug_full` | `--opt=debug --debug-info=full --debug-runtime=off` | 193.0 ms | 193.8 ms | 1.33x | 5,860 KiB | 3.15x | 850,122 B | 1,421,929 B | 732,583 B |
| `debug_full_inspect` | `--opt=debug --debug-info=full --debug-runtime=inspect` | 194.1 ms | 195.3 ms | 1.34x | 5,852 KiB | 3.15x | 850,122 B | 1,421,929 B | 733,585 B |

Key observations:

- **Release code identity (`BUILD-04`):** `release_none` and `release_full` emit **678,666 bytes** of `.text` with zero byte difference.
- **Compiler wall time (`<= 2.0x` initial target):** Passes across all debug modes (`1.33x`–`1.64x`).
- **Compiler peak RSS (`<= 2.0x` initial target — over budget on ratio, bounded in absolute size):** The release baseline uses only **1.82 MiB** peak RSS (`1,860 KiB`). Accumulating the ~1.42–1.56 MiB uncompressed `.dew.debug` side-table in memory brings full-metadata compile peak RSS to **5.71–5.79 MiB** (`3.15x`–`3.19x` the ultra-compact release baseline). This exceeds the initial `2.0x` relative RSS target while remaining small and linear (~5.8 MiB for the entire 35-file compiler). Streaming or compacting `.dew.debug` chunks is tracked as a future optimization if tighter compiler RSS is needed.

## 3. Interactive DAP Latency Budgets (T97)

All five interactive budgets from Section 14.1 of `dewdrop-debugging-plan.pdf` pass with wide headroom on Linux x86-64:

| Metric | Repetitions | Median | p95 | Max | Target Budget | Verdict |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Small-program launch to first user stop | 7 | 56.86 ms | 57.64 ms | 57.64 ms | `<= 2000 ms` | **PASS** (34.7x headroom) |
| Pause latency on executing loop | 10 | 102.16 ms | 103.24 ms | 103.24 ms | `p95 <= 500 ms` | **PASS** (4.8x headroom) |
| Ordinary source step (`next`) overhead | 15 | 22.26 ms | 22.65 ms | 22.65 ms | `p95 <= 250 ms` | **PASS** (11.0x headroom) |
| First value page read (100 simple children) | 15 | 0.32 ms | 0.48 ms | 0.48 ms | `p95 <= 250 ms` | **PASS** (520x headroom) |
| Failed or blocked inspection error time | 15 | 0.10 ms | 0.26 ms | 0.26 ms | `<= 1000 ms` | **PASS** (3,800x headroom) |

Note on 100-child array pagination: `debugger/inspection.py` and `debugger/adapter.py` batch contiguous checked-array variable page reads through a single `Runtime.checked_page(context, layouts, key, handle, start, count)` memory transfer rather than issuing per-element `ReadMemory` round-trips, keeping a 100-element page read under 0.5 ms p95.

## 4. Debug-Runtime Execution Overhead

### 4.1 Full 35-file `self_host/` compilation executed by each built compiler

| Built Compiler Variant | Wall Median | Wall p95 | Ratio vs Release | Peak RSS Median |
| --- | ---: | ---: | ---: | ---: |
| `release_none` (`--opt=release --debug-info=none --debug-runtime=off`) | 250.09 ms | 252.89 ms | 1.00x | 1,972 KiB |
| `release_full` (`--opt=release --debug-info=full --debug-runtime=off`) | 246.76 ms | 252.58 ms | 0.99x | 1,908 KiB |
| `debug_full` (`--opt=debug --debug-info=full --debug-runtime=off`) | 257.72 ms | 259.55 ms | 1.03x | 2,284 KiB |
| `debug_full_inspect` (`--opt=debug --debug-info=full --debug-runtime=inspect`) | 287.71 ms | 298.80 ms | 1.15x | 2,172 KiB |

### 4.2 Standalone checked-array loop (`1,000,000` indexed reads + `200` pushes)

| Variant | Wall Median | Wall p95 | Ratio vs Release | Peak RSS Median |
| --- | ---: | ---: | ---: | ---: |
| `release_full_off` (`--opt=release --debug-info=full --debug-runtime=off`) | 11.99 ms | 12.84 ms | 1.00x | 680 KiB |
| `release_full_inspect` (`--opt=release --debug-info=full --debug-runtime=inspect`) | 11.85 ms | 12.53 ms | 0.99x | 680 KiB |
| `debug_full_inspect` (`--opt=debug --debug-info=full --debug-runtime=inspect`) | 12.54 ms | 12.81 ms | 1.05x | 676 KiB |

## 5. Enforced Resource Limits & Boundedness (Section 14.3 / T94–T96)

Every parser, metadata reader, runtime inspector, expression evaluator, and DAP transport enforces explicit caps tested at both `cap` and `cap + 1` in `scripts/check_p9_reliability.py`:

| Component | Limit | Cap Value | Behavior on `cap + 1` |
| --- | --- | ---: | --- |
| `debugger/protocol.py` | DAP packet size (`MAX_PACKET`) | 1 MiB (1,048,576 B) | Rejected with `ProtocolError` **before** calling `stream.read()` |
| `debugger/protocol.py` | DAP header size (`MAX_HEADER`) | 8 KiB (8,192 B) | Rejected with `ProtocolError` |
| `debugger/protocol.py` | DAP header fields (`MAX_FIELDS`) | 32 fields | Rejected with `ProtocolError` |
| `debugger/adapter.py` | Pending request queue | 128 requests | Bounded `Queue(maxsize=128)` backpressure |
| `debugger/adapter.py` | Source read cap (`source` / `step_targets`) | 512 KiB | Rejected with `RequestError` |
| `debugger/adapter.py` | Breakpoint list / source handles / variable page | 128 / 4,096 / 256 | Rejected or capped cleanly |
| `debugger/inspection.py` | Live opaque handles (`Handles`) | 8,192 per stop | Rejected with `InspectionError`, cleared on resume |
| `debugger/inspection.py` | Target memory read budget per request | 1 MiB / 4,096 reads (16 KiB / 64 reads in `evaluate`) | Rejected with `InspectionError` |
| `debugger/evaluate.py` | Expression length / tokens / nesting / ops / time | 4,096 chars / 256 tokens / depth 32 / 512 ops / 500 ms | Rejected with `EvaluationError` |
| `scripts/dwarf_elf.py` | Native debug metadata (`MAX_METADATA_BYTES`) | 16 MiB | Rejected with `ValueError` |
| `scripts/dwarf_elf.py` | Decoded type layouts (`MAX_LAYOUTS`) / ELF sections | 4,096 / 65,536 | Rejected with `ValueError` |
| `scripts/dew_debug_types.py` | `DEWTYP01` unit size / decoded types / aggregate decode | 16 MiB / 4,096 types / depth 128 / 4,096 nodes | Rejected with `ValueError` |
| `scripts/dew_debug_runtime.py` | Single read / array page / value recursion (`MAX_DEPTH`) | 64 KiB / 256 items / depth 32 | Rejected with `InspectionError` |
| `scripts/native_image.py` | `DEWSRC01` & `DEWCOL01` unit size / source count | 16 MiB / 65,536 | Rejected with `ValueError` |
| `scripts/wasm_debug.py` | `dew.debug.sources` / `dew.debug.image` / ULEB loop counts | 16 MiB / 1 MiB / bounded by remaining bytes | Rejected in O(1) with `ValueError` |

## 6. Reproducing These Measurements

```sh
python3 -u scripts/benchmark_debug_p9.py --json build/p9-benchmark.json
python3 -u scripts/check_p9_reliability.py
python3 -u scripts/check_clean_install_debug.py
```

Non-Linux-x86-64 performance measurements (Linux AArch64, Linux RV64, macOS Intel/AArch64, Windows x86-64/AArch64, Wasmtime 39.0.0) remain **undecided** until executed on matching runners.
