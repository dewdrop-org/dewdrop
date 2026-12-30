# Pace 12-Program Benchmark Results: Dewdrop vs Pace v0.5.0 vs Clang C vs GCC C

Head-to-head measurement of Pace's official 12-program benchmark suite (imported verbatim from [`pace-lang/pace` `benchmarks/`](https://github.com/pace-lang/pace/tree/main/benchmarks), documented at [pacelang.dev/docs/guides/benchmarks](https://pacelang.dev/docs/guides/benchmarks/)), comparing **Dewdrop** (self-hosted static zero-libc ELF64) against **Pace v0.5.0** (C11 + mimalloc), **Clang C** (`-O3 -march=x86-64-v3`), and **GCC C** (`-O3`).

**Verdict:** Across Pace's 12 official benchmarks, **Pace v0.5.0 is 1.38× faster (geomean)** than Dewdrop (`1,558.7 ms` vs `2,233.3 ms` total wall time, Dewdrop wins **1/12**) with 100% SHA-256 stdout parity.

## Environment & Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics` (pinned to logical CPU `4`)
- **Method**: `1` warmup + `3` measured rounds per case (rotated engine order), whole-process wall time + peak RSS via `scripts/measure_process.c`, exact SHA-256 stdout verification on every run.
- **Dewdrop**: Self-hosted `build/dew build --opt=release` (`x86-64-v3`, static zero-libc Linux ELF64)
- **Pace**: `pace 0.5.0` (`pace build --release`, C11 backend + mimalloc)
- **Clang C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno`)
- **GCC C**: `gcc (GCC) 16.2.1 20260810` (`-O3`)

## Median Wall Time (lower is better)

| Case | Dewdrop | Pace (pace 0.5.0) | Clang C (`-O3 -march=x86-64-v3`) | GCC C (`-O3`) | Pace / Dew | Dew / Clang |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `lists` | 529.22 ms | 399.30 ms | 273.57 ms | 363.43 ms | 0.75× | 1.93× |
| `floyd` | 51.20 ms | 118.66 ms | 124.40 ms | 189.13 ms | 2.32× | 0.41× |
| `trees` | 557.65 ms | 118.61 ms | 588.36 ms | 478.86 ms | 0.21× | 0.95× |
| `mandelbrot` | 237.81 ms | 232.67 ms | 231.12 ms | 220.38 ms | 0.98× | 1.03× |
| `vecsum` | 39.20 ms | 37.61 ms | 42.38 ms | 58.73 ms | 0.96× | 0.93× |
| `sha256` | 153.48 ms | 104.78 ms | 104.67 ms | 104.50 ms | 0.68× | 1.47× |
| `collatz` | 99.47 ms | 89.04 ms | 88.32 ms | 103.11 ms | 0.90× | 1.13× |
| `sieve` | 257.54 ms | 242.31 ms | 261.94 ms | 249.08 ms | 0.94× | 0.98× |
| `quicksort` | 148.68 ms | 126.92 ms | 135.34 ms | 131.02 ms | 0.85× | 1.10× |
| `lru cache` | 71.67 ms | 52.41 ms | 50.70 ms | 53.03 ms | 0.73× | 1.41× |
| `n-queens` | 32.55 ms | 24.71 ms | 24.00 ms | 20.59 ms | 0.76× | 1.36× |
| `loop` | 54.77 ms | 11.63 ms | 5.92 ms | 54.95 ms | 0.21× | 9.25× |
| **Total wall time** | **2,233.3 ms** | **1,558.7 ms** | **1,930.7 ms** | **2,026.8 ms** | **0.70×** | **1.16×** |
| **Geometric mean ratio** | — | — | — | — | **0.72×** | **1.30×** |

## Median Peak RSS (lower is better)

| Case | Dewdrop | Pace (pace 0.5.0) | Clang C (`-O3 -march=x86-64-v3`) | GCC C (`-O3`) |
| --- | ---: | ---: | ---: | ---: |
| `lists` | 7.77 MiB | 12.61 MiB | 9.48 MiB | 9.48 MiB |
| `floyd` | 3.89 MiB | 8.61 MiB | 5.51 MiB | 5.51 MiB |
| `trees` | 4.14 MiB | 12.61 MiB | 17.76 MiB | 17.76 MiB |
| `mandelbrot` | 0.68 MiB | 2.56 MiB | 1.76 MiB | 1.76 MiB |
| `vecsum` | 7.77 MiB | 12.64 MiB | 9.38 MiB | 9.38 MiB |
| `sha256` | 32.14 MiB | 38.61 MiB | 33.76 MiB | 33.76 MiB |
| `collatz` | 0.68 MiB | 2.51 MiB | 1.76 MiB | 1.76 MiB |
| `sieve` | 47.77 MiB | 52.42 MiB | 49.25 MiB | 49.25 MiB |
| `quicksort` | 15.39 MiB | 18.59 MiB | 17.01 MiB | 16.95 MiB |
| `lru cache` | 0.77 MiB | 6.66 MiB | 2.63 MiB | 2.63 MiB |
| `n-queens` | 0.67 MiB | 2.56 MiB | 1.76 MiB | 1.82 MiB |
| `loop` | 0.66 MiB | 2.55 MiB | 1.76 MiB | 1.76 MiB |

## Build Latency & Binary Size

| Case | Dew Build / Size | Pace Build / Size | Clang Build / Size | Gcc Build / Size |
| --- | ---: | ---: | ---: | ---: |
| `lists` | 17.3 ms / 153.6 KiB | 113.2 ms / 179.1 KiB | 67.1 ms / 16.4 KiB | 42.0 ms / 15.7 KiB |
| `floyd` | 17.4 ms / 153.6 KiB | 107.6 ms / 179.1 KiB | 69.4 ms / 16.4 KiB | 49.5 ms / 15.7 KiB |
| `trees` | 18.1 ms / 157.6 KiB | 105.0 ms / 179.1 KiB | 69.9 ms / 16.5 KiB | 141.2 ms / 20.0 KiB |
| `mandelbrot` | 14.7 ms / 153.6 KiB | 106.0 ms / 175.1 KiB | 65.8 ms / 16.3 KiB | 38.9 ms / 15.6 KiB |
| `vecsum` | 16.3 ms / 153.6 KiB | 107.7 ms / 179.1 KiB | 64.9 ms / 16.4 KiB | 38.1 ms / 15.7 KiB |
| `sha256` | 18.7 ms / 153.6 KiB | 112.4 ms / 179.1 KiB | 75.7 ms / 16.4 KiB | 63.5 ms / 15.8 KiB |
| `collatz` | 16.3 ms / 153.6 KiB | 105.7 ms / 175.1 KiB | 59.0 ms / 16.3 KiB | 39.9 ms / 15.6 KiB |
| `sieve` | 16.5 ms / 153.6 KiB | 105.9 ms / 179.1 KiB | 70.6 ms / 16.4 KiB | 50.7 ms / 15.7 KiB |
| `quicksort` | 14.7 ms / 153.6 KiB | 107.1 ms / 179.1 KiB | 73.4 ms / 16.4 KiB | 54.1 ms / 15.7 KiB |
| `lru cache` | 14.2 ms / 157.6 KiB | 104.7 ms / 179.1 KiB | 89.7 ms / 16.4 KiB | 55.2 ms / 15.7 KiB |
| `n-queens` | 11.8 ms / 153.6 KiB | 104.1 ms / 175.1 KiB | 75.1 ms / 16.4 KiB | 66.3 ms / 15.6 KiB |
| `loop` | 11.4 ms / 153.6 KiB | 110.4 ms / 175.1 KiB | 56.4 ms / 16.3 KiB | 31.9 ms / 15.6 KiB |
| **Median** | **16.3 ms / 153.6 KiB** | **106.6 ms / 179.1 KiB** | **69.7 ms / 16.4 KiB** | **50.1 ms / 15.7 KiB** |

## Cross-Check on Dewdrop's 16 Algorithmic Suites (131 Cases)

On the same Ryzen 7 8845HS (pinned CPU 4), Pace `v0.5.0` (`pace build --release` with `CC=clang CFLAGS="-march=x86-64-v3 -fno-math-errno"`) was also added to all 16 suites / 131 cases in [`benchmarks/pace/`](../pace/) and merged into [`benchmarks/RESULTS.md`](../RESULTS.md) (`131/131` checksums verified):

| Engine | Cases | All vs C | Idiomatic vs C | Optimized vs C | Median Build / Size |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Dewdrop** (`build/dewdrop-dew`) | 131 | **1.05×** | **0.98×** | **1.12×** | **31 ms / 209 KiB** |
| **Pace v0.5.0** (`pace build --release`) | 131 | 1.14× | 1.03× | 1.26× | 159 ms / 218 KiB |
| **Clang C** (`-O3 -march=x86-64-v3`) | 131 | 1.00× | 1.00× | 1.00× | 615 ms / 36 KiB |

Across all 131 algorithmic cases, **Dewdrop is 1.09× faster (geomean)** than Pace v0.5.0 (`Dew / Pace = 0.9186×`, winning **64/131** cases) and builds **5.1× faster** with zero libc.
