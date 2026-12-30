# Kujo 8-Workload Benchmark Results: Dewdrop vs Kujo v1.12-pre vs Kujo v1.11.0 vs Clang C

Head-to-head measurement of Kujo's own 8-workload benchmark suite (imported verbatim from [`kujolang/kujo` `benchmarks/grace-ichor/`](https://github.com/kujolang/kujo/tree/bench/grace-ichor/benchmarks/grace-ichor)) comparing **Dewdrop** (self-hosted static zero-libc ELF64) against **Kujo v1.12-pre** (`bench/grace-ichor`), **Kujo v1.11.0** (`--auto-jit` release), and **Clang C** (`-O3 -march=x86-64-v3`).

**Verdict:** Across Kujo's 8 own workloads, **Dewdrop is 2.1× faster (geomean)** than Kujo v1.12-pre (`bench/grace-ichor`), winning **4/8** workloads, and **7.9× faster (geomean)** than Kujo v1.11.0 (`--auto-jit`, winning **6/8**).

## Environment & Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics` (pinned to logical CPU `4`)
- **Rounds**: `3` complete processes per engine (rotated order, zero warmups excluded, exact stdout checksum verified every trial)
- **Timer & RSS**: `scripts/measure_process.c` (`CLOCK_MONOTONIC` wall time + `wait4` `ru_maxrss` peak RSS)
- **Dewdrop**: Self-hosted `build/dew build --opt=release` (`x86-64-v3`, static zero-libc Linux ELF64)
- **Clang C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno`)
- **Kujo v1.12-pre**: `kujo 1.11.0` (`kujolang/kujo` branch `bench/grace-ichor` commit `e1d28a2`, `kujo run --auto-jit`, checked VM with loop/packed/JSON/affine-reduction optimizations)
- **Kujo v1.11.0**: `kujo 1.11.0` (`kujo run --auto-jit`, published release)
- **JSON fixture**: `payload.json` (`7,827,791` bytes, SHA-256 `3e902759134b5aea659e3c8204569a7fd767aaf81e6aa6afe8815b2c10f4c156`)

## Median Wall Time (lower is better)

| Workload | Dewdrop | Clang C | Kujo v1.12-pre (`e1d28a2`) | Kujo v1.11.0 (`--auto-jit`) | Kujo v1.12 / Dew | Kujo v1.11 / Dew | Dew / C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `tail_lcg` (Tail LCG (50M steps)) | 53.45 ms | 5.78 ms | 2.77 ms | 536.70 ms | 0.05× | 10.0× | 9.25× |
| `vec_sum` (Vector sum (500 × 1M)) | 37.20 ms | 41.22 ms | 66.46 ms | 1,955.56 ms | 1.79× | 52.6× | 0.90× |
| `json` (JSON count (100k objects, 7.8 MiB)) | 31.09 ms | 14.53 ms | 19.78 ms | 234.20 ms | 0.64× | 7.53× | 2.14× |
| `sort` (Sort (2M integers)) | 24.52 ms | 16.72 ms | 876.22 ms | 1,046.99 ms | 35.7× | 42.7× | 1.47× |
| `collatz` (Collatz (1..1M)) | 100.49 ms | 88.40 ms | 4,158.48 ms | 1,012.71 ms | 41.4× | 10.1× | 1.14× |
| `mandelbrot` (Mandelbrot (2000² × 200)) | 738.89 ms | 737.18 ms | 13,319.3 ms | 13,991.7 ms | 18.0× | 18.9× | 1.00× |
| `base64` (Base64 roundtrip (32 MiB)) | 147.57 ms | 67.15 ms | 94.61 ms | 120.73 ms | 0.64× | 0.82× | 2.20× |
| `sha256` (SHA-256 (64 MiB)) | 209.21 ms | 218.39 ms | 93.69 ms | 121.89 ms | 0.45× | 0.58× | 0.96× |
| **Geometric mean speedup** | — | — | — | — | **2.1×** | **7.9×** | **1.68×** |

## Median Peak RSS (lower is better)

| Workload | Dewdrop | Clang C | Kujo v1.12-pre (`e1d28a2`) | Kujo v1.11.0 (`--auto-jit`) |
| --- | ---: | ---: | ---: | ---: |
| `tail_lcg` | 0.68 MiB | 1.76 MiB | 13.43 MiB | 17.32 MiB |
| `vec_sum` | 7.77 MiB | 9.12 MiB | 16.96 MiB | 276.90 MiB |
| `json` | 24.79 MiB | 9.00 MiB | 20.04 MiB | 224.46 MiB |
| `sort` | 15.42 MiB | 16.75 MiB | 28.29 MiB | 552.13 MiB |
| `collatz` | 0.67 MiB | 1.76 MiB | 13.75 MiB | 18.30 MiB |
| `mandelbrot` | 0.66 MiB | 1.80 MiB | 13.54 MiB | 29.18 MiB |
| `base64` | 106.78 MiB | 108.25 MiB | 112.35 MiB | 111.98 MiB |
| `sha256` | 64.17 MiB | 65.50 MiB | 133.67 MiB | 133.36 MiB |

## Native Build Times & Binary Sizes

| Workload | Dewdrop Build | Dewdrop Size | Clang C Build | Clang C Size |
| --- | ---: | ---: | ---: | ---: |
| `tail_lcg` | 11.4 ms | 153.6 KiB | 53.6 ms | 16.3 KiB |
| `vec_sum` | 12.2 ms | 153.6 KiB | 63.7 ms | 16.4 KiB |
| `json` | 15.0 ms | 173.8 KiB | 85.2 ms | 16.7 KiB |
| `sort` | 12.3 ms | 252.7 KiB | 74.5 ms | 16.5 KiB |
| `collatz` | 11.0 ms | 153.6 KiB | 63.6 ms | 16.3 KiB |
| `mandelbrot` | 11.8 ms | 153.6 KiB | 62.2 ms | 16.3 KiB |
| `base64` | 11.0 ms | 165.7 KiB | 227.9 ms | 24.5 KiB |
| `sha256` | 29.0 ms | 181.6 KiB | 75.1 ms | 16.6 KiB |

## Notes on Workload Semantics

- **`tail_lcg`**: Dewdrop executes all 50,000,000 LCG loop iterations faithfully without algorithmic jump-ahead (`~52 ms`). Kujo v1.12-pre (`6639896f`) pattern-matches linear affine recurrences in its VM and jumps to the final state in O(log N), while Kujo v1.11.0 executes the loop.
- **`vec_sum`**: Dewdrop and Clang C both sum all 500 passes × 1,000,000 `u64` elements faithfully (4 GB memory scan). Kujo v1.12-pre hoists the invariant `sum(v)` out of the 500-iteration loop, yet still pays VM array-fill overhead.
- **`json`**: Dewdrop performs a full validating JSON token-tape parse (`stdlib/json.dew` -> `ds_json_scan`) over the 7.8 MiB file and counts top-level array items (`json_array_len`). Kujo v1.12-pre uses a specialized streaming `len(parse_json(...))` fast-path (`13c90c54`) that skips materializing objects.
- **`mandelbrot`**: Both Dewdrop and Clang C disable FMA contraction on the outer-loop `ci`/`cr` coordinate calculations so all engines match Kujo's exact IEEE-754 checksum `329048732`.
- **Startup included**: Every timing is full process launch through exit; Kujo parses and compiles source to bytecode on each run, whereas native Dewdrop and C binaries are AOT-compiled (compile times listed separately above).

## Cross-Check on Dewdrop's 16 Algorithmic Suites (131 Cases)

To compare both directions on the same Ryzen 7 8845HS (pinned CPU 4), Kujo `v1.12-pre` (`bench/grace-ichor`, commit `e1d28a2`) was also run across all 16 suites / 131 cases in [`benchmarks/kujo/`](../kujo/) (`131/131` checksums verified):

| Engine | Cases | Geomean vs Clang C | Geomean vs Dewdrop | Dewdrop Wins | Avg `kujo check` |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Dewdrop** (`build/dewdrop-dew`) | 131 | **1.05×** | 1.00× | — | — |
| **Kujo v1.11.0** (`kujo run`, [`benchmarks/RESULTS.md`](../RESULTS.md)) | 131 | 983.4× | 940.5× slower | **131 / 131** | 32.9 ms |
| **Kujo v1.12-pre** (`bench/grace-ichor` `e1d28a2`, `kujo run`) | 131 | 1,021.6× | 977.1× slower | **131 / 131** | 6.9 ms |

Kujo `v1.12-pre` speeds up `kujo check` by **~4.8×** (`32.9 ms -> 6.9 ms`) and improves `13_automata_sat` (`-11.4%`) and `16_runtime_dispatch` (`-10.1%`), while general bytecode-loop workloads across the 131-case suite average **3.9% slower** than `v1.11.0` (`1,021.6×` vs `983.4×` relative to C). Dewdrop wins all **131 / 131** algorithmic cases by **~977× geomean** against Kujo `v1.12-pre`.
