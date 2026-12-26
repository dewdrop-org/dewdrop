# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, blood, ultra, kujo, k1, clever, kova, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.6 (runtime 7dae532b125a)` (`goose build -O2`, upstream release)
- **Faun**: `faun 0.1.0` (`faun build --target=x86_64-linux --level=x86-64-v3`)
- **Blood**: `blood 0.0.19 (#5e13f0cd, store vintage #c0ae8ad1)` (`blood build --release --opt 3`, `BLOOD_CPU=x86-64-v3`)
- **UltraLang**: `ultralang v0.83.0` (`ultrac build --native --target linux-x86_64`, zero-libc, soft-float `std/float64`)
- **Kujo**: `kujo 1.11.0` (`kujo run`, bytecode VM)
- **k1**: `k1 0.1.0` (`k1 build --optimize`, `cpu = "x86-64-v3"`, LLVM)
- **CleverLang**: `clever 0.4.2 (build cleverlang 356a17f5+dirty, cleverc e725e96, 2026-12-22, std sha256:c7bdb6858a293dea4dbb8ee20e30bd30110873a8e0b319bfce8592a119b0d56e)` (`clever build --release --via-c`, `clang -O3 -march=x86-64-v3 -fno-math-errno`, ThinLTO)
- **Kova**: `kova 0.2.0 (commit d5fbf30f0f47)` (`kova build --release --no-cache --target=linux-x86_64`, custom native backend & linker, no LLVM)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=x86_64` (x86-64-v3, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux` (C99 + `<immintrin.h>` AVX2/FMA direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 0.9830× | 44 |
| Rust | 131 | 0.9460× | 49 |
| Zig | 131 | 0.8943× | 53 |
| Upstream Goose | 131 | 0.9969× | 58 |
| Faun | 131 | 0.4362× | 123 |
| Blood | 131 | 0.9122× | 64 |
| UltraLang | 131 | 0.1679× | 128 |
| Kujo | 131 | 0.0010× | 131 |
| k1 | 131 | 0.9668× | 55 |
| CleverLang | 131 | 0.7880× | 78 |
| Kova | 131 | 0.5434× | 112 |
| Dewdrop C (`dew cc`) | 131 | 0.8850× | 85 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.04x | 1.10x | 0.99x | 2.25x | 1.08x | 5.85x | 970.75x | 1.02x | 1.25x | 1.81x | 0.98x | 1.11x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.19x | 0.96x | 2.12x | 1.01x | 5.32x | 829.81x | 1.00x | 1.25x | 1.73x | 0.93x | 1.02x |
| Best-Case Optimized | 64 | 1.00x | 1.01x | 1.01x | 1.01x | 2.40x | 1.15x | 6.48x | 1144.00x | 1.04x | 1.25x | 1.90x | 1.04x | 1.22x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.24x | 1.76x | 1.09x | 258.69x | 806.98x | 1.08x | 1.30x | 1.72x | 0.76x | 0.82x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.99x | 1.09x | 1.14x | 2.17x | 1.17x | 10.35x | 3458.29x | 1.01x | 1.23x | 2.36x | 1.04x | 1.15x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 0.96x | 1.25x | 1.97x | 1.18x | 2.07x | 910.56x | 0.96x | 1.13x | 1.52x | 1.13x | 1.28x |
| Sorting & Substring Search | 8 | 1.00x | 0.67x | 0.88x | 1.09x | 1.84x | 0.74x | 2.44x | 422.78x | 1.08x | 1.23x | 1.18x | 0.61x | 1.28x |
| Graph Algorithms | 6 | 1.00x | 1.00x | 1.32x | 1.21x | 2.75x | 1.21x | 2.86x | 322.94x | 0.96x | 1.34x | 1.70x | 1.10x | 1.51x |
| Standard Library & Data Structures | 9 | 1.00x | 1.07x | 1.35x | 0.95x | 2.22x | 0.95x | 1.84x | 676.00x | 1.01x | 1.03x | 1.34x | 0.99x | 1.31x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.52x | 0.84x | 3.63x | 1.00x | 23.22x | 2524.38x | 1.11x | 1.61x | 3.53x | 0.84x | 1.18x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.02x | 1.16x | 2.27x | 1.31x | 2.59x | 2180.56x | 1.04x | 1.35x | 1.72x | 1.05x | 1.05x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.96x | 1.02x | 0.21x | 1.88x | 1.10x | 2.44x | 637.34x | 0.98x | 1.14x | 1.36x | 0.82x | 0.83x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.09x | 1.01x | 0.85x | 1.99x | 0.96x | 1.85x | 1055.31x | 1.04x | 1.25x | 1.50x | 0.78x | 0.66x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.03x | 1.12x | 1.10x | 2.13x | 1.16x | 2.55x | 827.11x | 0.99x | 1.24x | 1.74x | 0.65x | 1.41x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.05x | 1.09x | 2.56x | 1.30x | 9.95x | 4089.13x | 1.07x | 1.49x | 2.21x | 0.93x | 0.64x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.03x | 1.00x | 1.00x | 1.83x | 1.00x | 1.84x | 313.95x | 0.95x | 1.13x | 1.31x | 1.28x | 1.16x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.15x | 1.48x | 1.27x | 3.84x | 1.19x | 52.78x | 1964.39x | 1.04x | 1.50x | 4.06x | 1.52x | 1.46x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.00x | 1.01x | 1.15x | 2.32x | 0.96x | 3.11x | 1087.31x | 0.92x | 1.07x | 2.19x | 1.32x | 1.48x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.10x | 1.04x | 1.08x | 2.23x | 1.12x | 6.29x | 267.02x | 1.03x | 1.15x | 1.54x | 1.56x | 1.25x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Kujo Build / Size | k1 Build / Size | CleverLang Build / Size | Kova Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 617 ms / 41.2 KiB | 3371 ms / 1998.7 KiB | 1140 ms / 1219.2 KiB | 1819 ms / 139.8 KiB | 441 ms / 65.0 KiB | 762 ms / 158.5 KiB | 21 ms / 112.1 KiB | 35 ms / 0.0 KiB | 311 ms / 175.7 KiB | 1282 ms / 83.8 KiB | 88 ms / 223.5 KiB | 17 ms / 230.2 KiB | 82 ms / 147.6 KiB |
| `02_int_crypto` | 642 ms / 33.3 KiB | 3096 ms / 1971.9 KiB | 1031 ms / 1191.1 KiB | 1936 ms / 123.4 KiB | 461 ms / 76.9 KiB | 523 ms / 156.3 KiB | 16 ms / 114.9 KiB | 32 ms / 0.0 KiB | 451 ms / 162.4 KiB | 1148 ms / 62.0 KiB | 74 ms / 222.1 KiB | 42 ms / 210.2 KiB | 55 ms / 135.9 KiB |
| `03_parsing_codecs` | 531 ms / 33.7 KiB | 3127 ms / 1990.6 KiB | 2301 ms / 1425.0 KiB | 1571 ms / 115.7 KiB | 314 ms / 82.7 KiB | 579 ms / 180.9 KiB | 7 ms / 68.1 KiB | 32 ms / 0.0 KiB | 704 ms / 185.6 KiB | 1694 ms / 100.6 KiB | 65 ms / 258.8 KiB | 43 ms / 242.2 KiB | 53 ms / 131.8 KiB |
| `04_sorting_search` | 493 ms / 29.6 KiB | 3097 ms / 1983.3 KiB | 1420 ms / 1218.8 KiB | 1514 ms / 112.1 KiB | 228 ms / 64.6 KiB | 678 ms / 217.4 KiB | 8 ms / 51.3 KiB | 36 ms / 0.0 KiB | 356 ms / 173.5 KiB | 3113 ms / 117.5 KiB | 48 ms / 248.7 KiB | 131 ms / 341.4 KiB | 30 ms / 119.8 KiB |
| `05_graphs` | 260 ms / 33.3 KiB | 3016 ms / 1969.4 KiB | 1157 ms / 1231.3 KiB | 1566 ms / 115.1 KiB | 258 ms / 59.4 KiB | 668 ms / 172.6 KiB | 5 ms / 46.3 KiB | 38 ms / 0.0 KiB | 610 ms / 162.3 KiB | 1260 ms / 65.0 KiB | 47 ms / 221.8 KiB | 33 ms / 218.2 KiB | 47 ms / 123.7 KiB |
| `06_stdlib_collections` | 587 ms / 33.7 KiB | 3501 ms / 2002.2 KiB | 1613 ms / 1268.1 KiB | 1689 ms / 115.6 KiB | 305 ms / 106.5 KiB | 717 ms / 193.5 KiB | 8 ms / 63.6 KiB | 37 ms / 0.0 KiB | 510 ms / 188.6 KiB | 1751 ms / 102.8 KiB | 58 ms / 241.9 KiB | 26 ms / 234.2 KiB | 57 ms / 135.8 KiB |
| `07_numerical_linalg` | 547 ms / 33.7 KiB | 3233 ms / 1977.2 KiB | 1024 ms / 1168.8 KiB | 1913 ms / 135.3 KiB | 255 ms / 49.9 KiB | 574 ms / 157.8 KiB | 13 ms / 83.4 KiB | 31 ms / 0.0 KiB | 574 ms / 158.6 KiB | 1242 ms / 64.7 KiB | 49 ms / 228.4 KiB | 28 ms / 206.2 KiB | 49 ms / 127.7 KiB |
| `08_codecs_hashing` | 410 ms / 25.2 KiB | 3005 ms / 1972.7 KiB | 982 ms / 1136.4 KiB | 1611 ms / 111.3 KiB | 238 ms / 45.5 KiB | 574 ms / 150.0 KiB | 6 ms / 47.2 KiB | 30 ms / 0.0 KiB | 507 ms / 150.9 KiB | 1441 ms / 65.9 KiB | 79 ms / 207.5 KiB | 22 ms / 190.2 KiB | 57 ms / 119.6 KiB |
| `09_dp_search` | 623 ms / 33.6 KiB | 3122 ms / 1978.1 KiB | 1149 ms / 1157.5 KiB | 1640 ms / 119.0 KiB | 290 ms / 60.8 KiB | 618 ms / 147.4 KiB | 5 ms / 45.3 KiB | 52 ms / 0.0 KiB | 543 ms / 160.7 KiB | 1159 ms / 65.6 KiB | 35 ms / 216.2 KiB | 17 ms / 198.2 KiB | 38 ms / 123.8 KiB |
| `10_text_encoding` | 490 ms / 38.4 KiB | 3323 ms / 1984.0 KiB | 1299 ms / 1194.4 KiB | 2009 ms / 140.0 KiB | 313 ms / 74.4 KiB | 582 ms / 180.3 KiB | 12 ms / 66.0 KiB | 41 ms / 0.0 KiB | 452 ms / 176.4 KiB | 1467 ms / 100.5 KiB | 62 ms / 242.5 KiB | 53 ms / 222.2 KiB | 63 ms / 128.1 KiB |
| `11_geometry_spatial` | 609 ms / 38.2 KiB | 2991 ms / 1987.3 KiB | 13962 ms / 4138.6 KiB | 1980 ms / 143.5 KiB | 270 ms / 66.4 KiB | 566 ms / 186.5 KiB | 7 ms / 61.2 KiB | 38 ms / 0.0 KiB | 392 ms / 170.7 KiB | 1231 ms / 72.3 KiB | 42 ms / 236.0 KiB | 42 ms / 246.2 KiB | 42 ms / 123.6 KiB |
| `12_math_sim` | 706 ms / 38.0 KiB | 3149 ms / 1980.7 KiB | 1205 ms / 1187.3 KiB | 1518 ms / 115.3 KiB | 278 ms / 65.6 KiB | 541 ms / 160.6 KiB | 14 ms / 95.2 KiB | 32 ms / 0.0 KiB | 452 ms / 174.5 KiB | 1606 ms / 77.3 KiB | 46 ms / 232.1 KiB | 21 ms / 206.2 KiB | 51 ms / 127.7 KiB |
| `13_automata_sat` | 441 ms / 38.2 KiB | 3220 ms / 1988.1 KiB | 988 ms / 1166.8 KiB | 1841 ms / 127.3 KiB | 408 ms / 114.5 KiB | 622 ms / 175.8 KiB | 7 ms / 66.7 KiB | 36 ms / 0.0 KiB | 547 ms / 187.3 KiB | 1624 ms / 94.8 KiB | 42 ms / 241.7 KiB | 20 ms / 226.2 KiB | 37 ms / 128.1 KiB |
| `14_image_halide` | 1182 ms / 102.1 KiB | 3460 ms / 2005.3 KiB | 986 ms / 1188.6 KiB | 1834 ms / 135.8 KiB | 565 ms / 110.0 KiB | 625 ms / 209.9 KiB | 18 ms / 112.4 KiB | 31 ms / 0.0 KiB | 460 ms / 207.7 KiB | 2044 ms / 99.8 KiB | 72 ms / 306.0 KiB | 36 ms / 242.2 KiB | 103 ms / 143.8 KiB |
| `15_crypto_combinatorics` | 608 ms / 37.7 KiB | 3141 ms / 1982.5 KiB | 1444 ms / 1292.9 KiB | 1792 ms / 119.3 KiB | 557 ms / 105.4 KiB | 557 ms / 169.1 KiB | 16 ms / 115.3 KiB | 32 ms / 0.0 KiB | 398 ms / 178.0 KiB | 5819 ms / 96.3 KiB | 65 ms / 262.0 KiB | 28 ms / 242.2 KiB | 58 ms / 143.9 KiB |
| `16_runtime_dispatch` | 599 ms / 42.5 KiB | 3024 ms / 2002.8 KiB | 1514 ms / 1309.4 KiB | 2012 ms / 143.5 KiB | 463 ms / 110.0 KiB | 581 ms / 182.0 KiB | 18 ms / 129.3 KiB | 32 ms / 0.0 KiB | 398 ms / 188.7 KiB | 1661 ms / 135.6 KiB | 123 ms / 289.1 KiB | 42 ms / 282.2 KiB | 62 ms / 144.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.573 ms | 1.940 ms | 1.415 ms | 2.245 ms | 2.594 ms | 1.479 ms | 754.735 ms | 986.330 ms | 1.731 ms | 1.495 ms | 2.519 ms | 2.553 ms | 2.402 ms | 1.62x | 1.32x | 1.80x | 1.14x | 0.98x | 1.73x | 0.00x | 0.00x | 1.47x | 1.71x | 1.01x | 1.06x |
| `nbody` | `optimized` | 1.033 ms | 1.045 ms | 1.065 ms | 1.982 ms | 2.193 ms | 970.16 us | 742.043 ms | 615.654 ms | 1.022 ms | 1.093 ms | 2.368 ms | 1.086 ms | 1.226 ms | 1.05x | 1.04x | 1.02x | 0.55x | 0.50x | 1.12x | 0.00x | 0.00x | 1.06x | 0.99x | 0.46x | 0.89x |
| `mandelbrot` | `idiomatic` | 8.034 ms | 9.440 ms | 9.450 ms | 9.442 ms | 8.703 ms | 9.440 ms | 516.793 ms | 1.618 s | 9.716 ms | 9.000 ms | 9.125 ms | 2.262 ms | 2.266 ms | 0.28x | 0.24x | 0.24x | 0.24x | 0.26x | 0.24x | 0.00x | 0.00x | 0.23x | 0.25x | 0.25x | 1.00x |
| `mandelbrot` | `optimized` | 301.38 us | 327.92 us | 356.63 us | 339.52 us | 555.79 us | 366.91 us | 53.348 ms | 91.423 ms | 325.34 us | 322.74 us | 489.88 us | 312.80 us | 355.36 us | 1.04x | 0.95x | 0.88x | 0.92x | 0.56x | 0.85x | 0.01x | 0.00x | 0.96x | 0.97x | 0.64x | 0.88x |
| `matmul` | `idiomatic` | 1.497 ms | 1.479 ms | 1.490 ms | 1.479 ms | 1.946 ms | 1.600 ms | 54.930 ms | 888.985 ms | 1.474 ms | 1.498 ms | 1.530 ms | 197.04 us | 191.40 us | 0.13x | 0.13x | 0.13x | 0.13x | 0.10x | 0.12x | 0.00x | 0.00x | 0.13x | 0.13x | 0.13x | 1.03x |
| `matmul` | `optimized` | 67.19 us | 72.83 us | 68.83 us | 86.38 us | 358.34 us | 100.29 us | 51.269 ms | 335.381 ms | 93.47 us | 390.24 us | 273.79 us | 67.27 us | 79.48 us | 1.00x | 0.92x | 0.98x | 0.78x | 0.19x | 0.67x | 0.00x | 0.00x | 0.72x | 0.17x | 0.25x | 0.85x |
| `spectral_norm` | `idiomatic` | 6.178 ms | 6.296 ms | 6.356 ms | 6.418 ms | 6.559 ms | 6.519 ms | 1.097 s | 6.434 s | 6.396 ms | 6.477 ms | 6.302 ms | 5.697 ms | 5.767 ms | 0.92x | 0.90x | 0.90x | 0.89x | 0.87x | 0.87x | 0.01x | 0.00x | 0.89x | 0.88x | 0.90x | 0.99x |
| `spectral_norm` | `optimized` | 1.520 ms | 1.519 ms | 1.523 ms | 1.655 ms | 2.216 ms | 1.550 ms | 1.036 s | 2.357 s | 1.535 ms | 1.629 ms | 3.395 ms | 1.535 ms | 1.543 ms | 1.01x | 1.01x | 1.01x | 0.93x | 0.69x | 0.99x | 0.00x | 0.00x | 1.00x | 0.94x | 0.45x | 0.99x |
| `raytrace_spheres` | `idiomatic` | 476.54 us | 520.24 us | 527.17 us | 605.45 us | 719.14 us | 546.74 us | 108.437 ms | 555.777 ms | 524.37 us | 519.49 us | 804.32 us | 521.77 us | 600.95 us | 1.09x | 1.00x | 0.99x | 0.86x | 0.73x | 0.95x | 0.00x | 0.00x | 1.00x | 1.00x | 0.65x | 0.87x |
| `raytrace_spheres` | `optimized` | 139.92 us | 128.46 us | 126.16 us | 188.28 us | 352.89 us | 138.06 us | 62.078 ms | 128.666 ms | 135.13 us | 217.02 us | 300.32 us | 126.75 us | 172.45 us | 0.91x | 0.99x | 1.00x | 0.67x | 0.36x | 0.92x | 0.00x | 0.00x | 0.94x | 0.58x | 0.42x | 0.74x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 702.53 us | 747.15 us | 1.574 ms | 899.66 us | 1.939 ms | 1.334 ms | 2.191 ms | 689.842 ms | 721.50 us | 1.046 ms | 1.518 ms | 576.02 us | 548.35 us | 0.82x | 0.77x | 0.37x | 0.64x | 0.30x | 0.43x | 0.26x | 0.00x | 0.80x | 0.55x | 0.38x | 1.05x |
| `sieve` | `optimized` | 138.27 us | 133.66 us | 135.97 us | 414.40 us | 335.59 us | 204.58 us | 836.06 us | 64.318 ms | 144.12 us | 203.06 us | 348.22 us | 149.14 us | 162.97 us | 1.08x | 1.12x | 1.10x | 0.36x | 0.44x | 0.73x | 0.18x | 0.00x | 1.03x | 0.73x | 0.43x | 0.92x |
| `sha256` | `idiomatic` | 716.15 us | 715.51 us | 695.17 us | 684.31 us | 923.24 us | 749.56 us | 3.413 ms | 12.485 s | 687.22 us | 735.67 us | 987.29 us | 734.54 us | 865.74 us | 1.03x | 1.03x | 1.06x | 1.07x | 0.80x | 0.98x | 0.22x | 0.00x | 1.07x | 1.00x | 0.74x | 0.85x |
| `sha256` | `optimized` | 631.63 us | 634.55 us | 593.13 us | 618.10 us | 812.79 us | 624.24 us | 1.946 ms | 3.221 s | 621.29 us | 639.44 us | 856.59 us | 628.42 us | 1.221 ms | 0.99x | 0.99x | 1.06x | 1.02x | 0.77x | 1.01x | 0.32x | 0.00x | 1.01x | 0.98x | 0.73x | 0.51x |
| `chacha20` | `idiomatic` | 1.244 ms | 1.216 ms | 1.181 ms | 1.198 ms | 3.317 ms | 1.212 ms | 10.294 ms | 27.411 s | 1.265 ms | 1.206 ms | 5.822 ms | 1.556 ms | 1.446 ms | 1.25x | 1.28x | 1.32x | 1.30x | 0.47x | 1.28x | 0.15x | 0.00x | 1.23x | 1.29x | 0.27x | 1.08x |
| `chacha20` | `optimized` | 250.32 us | 250.62 us | 248.16 us | 184.27 us | 1.354 ms | 253.42 us | 3.633 ms | 7.396 s | 249.73 us | 250.79 us | 1.533 ms | 293.78 us | 298.38 us | 1.17x | 1.17x | 1.18x | 1.59x | 0.22x | 1.16x | 0.08x | 0.00x | 1.18x | 1.17x | 0.19x | 0.98x |
| `fft` | `idiomatic` | 128.98 us | 132.54 us | 135.57 us | 116.78 us | 207.40 us | 146.51 us | 7.939 ms | 88.078 ms | 136.27 us | 150.94 us | 233.29 us | 130.33 us | 133.75 us | 1.01x | 0.98x | 0.96x | 1.12x | 0.63x | 0.89x | 0.02x | 0.00x | 0.96x | 0.86x | 0.56x | 0.97x |
| `fft` | `optimized` | 58.47 us | 51.89 us | 60.23 us | 74.74 us | 113.19 us | 65.02 us | 3.768 ms | 66.281 ms | 58.24 us | 117.56 us | 107.88 us | 58.68 us | 59.80 us | 1.00x | 1.13x | 0.97x | 0.79x | 0.52x | 0.90x | 0.02x | 0.00x | 1.01x | 0.50x | 0.54x | 0.98x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.05 us | 58.31 us | 70.28 us | 181.98 us | 145.54 us | 88.54 us | 190.35 us | 83.883 ms | 77.14 us | 86.42 us | 78.62 us | 108.22 us | 107.37 us | 0.92x | 1.86x | 1.54x | 0.59x | 0.74x | 1.22x | 0.57x | 0.00x | 1.40x | 1.25x | 1.38x | 1.01x |
| `json_parse` | `optimized` | 54.01 us | 52.00 us | 51.16 us | 49.84 us | 100.03 us | 56.85 us | 148.71 us | 24.469 ms | 52.30 us | 54.89 us | 58.40 us | 78.17 us | 69.68 us | 1.45x | 1.50x | 1.53x | 1.57x | 0.78x | 1.38x | 0.53x | 0.00x | 1.49x | 1.42x | 1.34x | 1.12x |
| `csv_parse` | `idiomatic` | 432.80 us | 597.18 us | 407.76 us | 449.19 us | 675.14 us | 610.82 us | 769.88 us | 300.883 ms | 474.71 us | 553.12 us | 761.52 us | 370.86 us | 392.51 us | 0.86x | 0.62x | 0.91x | 0.83x | 0.55x | 0.61x | 0.48x | 0.00x | 0.78x | 0.67x | 0.49x | 0.94x |
| `csv_parse` | `optimized` | 217.08 us | 211.79 us | 263.76 us | 377.35 us | 456.86 us | 255.60 us | 715.96 us | 134.786 ms | 204.89 us | 233.05 us | 458.37 us | 275.19 us | 214.86 us | 1.27x | 1.30x | 1.04x | 0.73x | 0.60x | 1.08x | 0.38x | 0.00x | 1.34x | 1.18x | 0.60x | 1.28x |
| `base64` | `idiomatic` | 219.08 us | 273.20 us | 214.83 us | 246.25 us | 449.32 us | 290.19 us | 459.68 us | 389.023 ms | 219.04 us | 296.83 us | 391.07 us | 289.82 us | 207.68 us | 1.32x | 1.06x | 1.35x | 1.18x | 0.65x | 1.00x | 0.63x | 0.00x | 1.32x | 0.98x | 0.74x | 1.40x |
| `base64` | `optimized` | 196.88 us | 204.56 us | 191.99 us | 181.78 us | 353.82 us | 213.06 us | 307.53 us | 320.664 ms | 186.17 us | 209.40 us | 325.11 us | 132.32 us | 194.08 us | 0.67x | 0.65x | 0.69x | 0.73x | 0.37x | 0.62x | 0.43x | 0.00x | 0.71x | 0.63x | 0.41x | 0.68x |
| `lz_compress` | `idiomatic` | 198.50 us | 253.95 us | 197.97 us | 266.19 us | 465.68 us | 277.59 us | 475.31 us | 216.745 ms | 185.06 us | 240.95 us | 349.90 us | 259.47 us | 462.06 us | 1.31x | 1.02x | 1.31x | 0.97x | 0.56x | 0.93x | 0.55x | 0.00x | 1.40x | 1.08x | 0.74x | 0.56x |
| `lz_compress` | `optimized` | 168.73 us | 167.34 us | 166.36 us | 267.32 us | 361.84 us | 177.55 us | 213.99 us | 194.412 ms | 163.61 us | 175.69 us | 253.47 us | 190.67 us | 349.67 us | 1.13x | 1.14x | 1.15x | 0.71x | 0.53x | 1.07x | 0.89x | 0.00x | 1.17x | 1.09x | 0.75x | 0.55x |
| `expr_eval` | `idiomatic` | 248.14 us | 254.85 us | 236.66 us | 334.91 us | 731.87 us | 342.11 us | 548.07 us | 269.111 ms | 236.74 us | 347.72 us | 445.60 us | 361.15 us | 378.81 us | 1.46x | 1.42x | 1.53x | 1.08x | 0.49x | 1.06x | 0.66x | 0.00x | 1.53x | 1.04x | 0.81x | 0.95x |
| `expr_eval` | `optimized` | 196.87 us | 245.85 us | 216.82 us | 245.53 us | 417.53 us | 269.41 us | 484.19 us | 139.484 ms | 245.19 us | 260.05 us | 341.33 us | 244.27 us | 318.65 us | 1.24x | 0.99x | 1.13x | 0.99x | 0.59x | 0.91x | 0.50x | 0.00x | 1.00x | 0.94x | 0.72x | 0.77x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 47.620 ms | 11.271 ms | 40.388 ms | 15.852 ms | 54.134 ms | 7.917 ms | 61.218 ms | 9.608 s | 46.347 ms | 55.604 ms | 29.870 ms | 16.349 ms | 47.692 ms | 0.34x | 1.45x | 0.40x | 1.03x | 0.30x | 2.07x | 0.27x | 0.00x | 0.35x | 0.29x | 0.55x | 0.34x |
| `sort_u64` | `optimized` | 12.534 ms | 10.790 ms | 9.569 ms | 9.355 ms | 16.563 ms | 11.380 ms | 20.874 ms | 4.378 s | 12.931 ms | 14.445 ms | 13.207 ms | 10.214 ms | 11.961 ms | 0.81x | 0.95x | 1.07x | 1.09x | 0.62x | 0.90x | 0.49x | 0.00x | 0.79x | 0.71x | 0.77x | 0.85x |
| `sort_u32` | `idiomatic` | 47.421 ms | 10.999 ms | 37.052 ms | 15.021 ms | 53.752 ms | 6.937 ms | 64.908 ms | 4.306 s | 46.127 ms | 56.225 ms | 29.052 ms | 15.294 ms | 48.154 ms | 0.32x | 1.39x | 0.41x | 1.02x | 0.28x | 2.20x | 0.24x | 0.00x | 0.33x | 0.27x | 0.53x | 0.32x |
| `sort_u32` | `optimized` | 3.218 ms | 3.209 ms | 3.254 ms | 3.215 ms | 7.299 ms | 4.152 ms | 10.113 ms | 4.959 s | 3.741 ms | 4.077 ms | 6.437 ms | 3.419 ms | 5.281 ms | 1.06x | 1.07x | 1.05x | 1.06x | 0.47x | 0.82x | 0.34x | 0.00x | 0.91x | 0.84x | 0.53x | 0.65x |
| `binary_search` | `idiomatic` | 11.420 ms | 10.537 ms | 10.459 ms | 10.271 ms | 15.151 ms | 11.147 ms | 11.981 ms | 6.950 s | 11.249 ms | 10.430 ms | 10.334 ms | 10.621 ms | 11.576 ms | 0.93x | 1.01x | 1.02x | 1.03x | 0.70x | 0.95x | 0.89x | 0.00x | 0.94x | 1.02x | 1.03x | 0.92x |
| `binary_search` | `optimized` | 5.363 ms | 3.966 ms | 3.973 ms | 10.044 ms | 5.346 ms | 10.199 ms | 11.435 ms | 1.431 s | 10.032 ms | 5.061 ms | 5.870 ms | 4.073 ms | 4.587 ms | 0.76x | 1.03x | 1.03x | 0.41x | 0.76x | 0.40x | 0.36x | 0.00x | 0.41x | 0.80x | 0.69x | 0.89x |
| `string_search` | `idiomatic` | 2.759 ms | 3.050 ms | 2.655 ms | 2.202 ms | 6.739 ms | 3.067 ms | 6.455 ms | 1.153 s | 2.446 ms | 3.779 ms | 4.267 ms | 1.364 ms | 7.828 ms | 0.49x | 0.45x | 0.51x | 0.62x | 0.20x | 0.44x | 0.21x | 0.00x | 0.56x | 0.36x | 0.32x | 0.17x |
| `string_search` | `optimized` | 229.13 us | 246.98 us | 248.59 us | 4.224 ms | 2.374 ms | 333.42 us | 5.910 ms | 349.498 ms | 231.21 us | 502.78 us | 685.34 us | 137.88 us | 409.43 us | 0.60x | 0.56x | 0.55x | 0.03x | 0.06x | 0.41x | 0.02x | 0.00x | 0.60x | 0.27x | 0.20x | 0.34x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 487.39 us | 706.89 us | 845.10 us | 1.032 ms | 1.118 ms | 522.90 us | 1.509 ms | 186.738 ms | 504.99 us | 765.90 us | 832.65 us | 782.88 us | 894.22 us | 1.61x | 1.11x | 0.93x | 0.76x | 0.70x | 1.50x | 0.52x | 0.00x | 1.55x | 1.02x | 0.94x | 0.88x |
| `dijkstra` | `optimized` | 361.98 us | 360.67 us | 360.03 us | 542.46 us | 932.65 us | 426.59 us | 1.041 ms | 90.925 ms | 358.67 us | 402.15 us | 671.88 us | 364.29 us | 412.68 us | 1.01x | 1.01x | 1.01x | 0.67x | 0.39x | 0.85x | 0.35x | 0.00x | 1.02x | 0.91x | 0.54x | 0.88x |
| `kruskal_mst` | `idiomatic` | 2.376 ms | 681.62 us | 2.555 ms | 1.433 ms | 4.108 ms | 2.136 ms | 3.422 ms | 250.717 ms | 2.320 ms | 2.888 ms | 1.797 ms | 1.053 ms | 2.466 ms | 0.44x | 1.54x | 0.41x | 0.73x | 0.26x | 0.49x | 0.31x | 0.00x | 0.45x | 0.36x | 0.59x | 0.43x |
| `kruskal_mst` | `optimized` | 198.06 us | 202.48 us | 246.52 us | 207.75 us | 746.67 us | 251.79 us | 491.35 us | 128.567 ms | 197.89 us | 259.11 us | 342.19 us | 215.98 us | 261.90 us | 1.09x | 1.07x | 0.88x | 1.04x | 0.29x | 0.86x | 0.44x | 0.00x | 1.09x | 0.83x | 0.63x | 0.82x |
| `graph_scc_bfs` | `idiomatic` | 260.12 us | 354.98 us | 581.26 us | 388.57 us | 777.08 us | 374.28 us | 1.064 ms | 106.409 ms | 212.01 us | 415.99 us | 514.22 us | 554.32 us | 469.19 us | 2.13x | 1.56x | 0.95x | 1.43x | 0.71x | 1.48x | 0.52x | 0.01x | 2.61x | 1.33x | 1.08x | 1.18x |
| `graph_scc_bfs` | `optimized` | 111.55 us | 187.28 us | 114.19 us | 116.55 us | 423.32 us | 164.74 us | 470.77 us | 46.926 ms | 107.74 us | 145.94 us | 325.38 us | 115.86 us | 254.46 us | 1.04x | 0.62x | 1.01x | 0.99x | 0.27x | 0.70x | 0.25x | 0.00x | 1.08x | 0.79x | 0.36x | 0.46x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.313 ms | 1.823 ms | 4.444 ms | 2.246 ms | 7.507 ms | 1.374 ms | 4.404 ms | 601.500 ms | 2.191 ms | 3.764 ms | 2.423 ms | 2.668 ms | 3.168 ms | 0.81x | 1.46x | 0.60x | 1.19x | 0.36x | 1.94x | 0.61x | 0.00x | 1.22x | 0.71x | 1.10x | 0.84x |
| `hashmap_u64` | `optimized` | 1.050 ms | 1.061 ms | 1.055 ms | 1.060 ms | 3.048 ms | 1.236 ms | 1.618 ms | 409.327 ms | 1.204 ms | 1.268 ms | 1.279 ms | 1.093 ms | 1.239 ms | 1.04x | 1.03x | 1.04x | 1.03x | 0.36x | 0.88x | 0.68x | 0.00x | 0.91x | 0.86x | 0.85x | 0.88x |
| `hashmap_str` | `idiomatic` | 373.63 us | 1.671 ms | 327.33 us | 278.16 us | 2.075 ms | 450.94 us | 1.384 ms | 730.316 ms | 438.01 us | 932.44 us | 573.72 us | 484.60 us | 613.67 us | 1.30x | 0.29x | 1.48x | 1.74x | 0.23x | 1.07x | 0.35x | 0.00x | 1.11x | 0.52x | 0.84x | 0.79x |
| `hashmap_str` | `optimized` | 164.93 us | 154.71 us | 152.23 us | 158.44 us | 338.58 us | 161.18 us | 293.44 us | 424.502 ms | 154.97 us | 119.04 us | 218.87 us | 153.76 us | 169.13 us | 0.93x | 0.99x | 1.01x | 0.97x | 0.45x | 0.95x | 0.52x | 0.00x | 0.99x | 1.29x | 0.70x | 0.91x |
| `btree_ordered` | `stdlib` | 4.176 ms | 3.618 ms | 4.341 ms | 4.083 ms | 8.464 ms | 4.723 ms | 6.924 ms | 1.173 s | 4.865 ms | 2.836 ms | 5.185 ms | 3.709 ms | 4.498 ms | 0.89x | 1.03x | 0.85x | 0.91x | 0.44x | 0.79x | 0.54x | 0.00x | 0.76x | 1.31x | 0.72x | 0.82x |
| `bitset_ops` | `idiomatic` | 734.12 us | 738.38 us | 2.123 ms | 735.83 us | 4.606 ms | 756.72 us | 4.072 ms | 2.392 s | 738.68 us | 757.84 us | 2.941 ms | 540.18 us | 4.050 ms | 0.74x | 0.73x | 0.25x | 0.73x | 0.12x | 0.71x | 0.13x | 0.00x | 0.73x | 0.71x | 0.18x | 0.13x |
| `bitset_ops` | `optimized` | 560.60 us | 557.30 us | 561.39 us | 564.21 us | 596.27 us | 426.48 us | 677.83 us | 363.348 ms | 567.35 us | 575.99 us | 562.91 us | 452.34 us | 570.66 us | 0.81x | 0.81x | 0.81x | 0.80x | 0.76x | 1.06x | 0.67x | 0.00x | 0.80x | 0.79x | 0.80x | 0.79x |
| `lru_cache` | `stdlib` | 596.84 us | 685.25 us | 2.643 ms | 995.05 us | 994.28 us | 866.85 us | 1.211 ms | 302.231 ms | 661.88 us | 751.18 us | 1.345 ms | 1.306 ms | 849.57 us | 2.19x | 1.91x | 0.49x | 1.31x | 1.31x | 1.51x | 1.08x | 0.00x | 1.97x | 1.74x | 0.97x | 1.54x |
| `fenwick_tree` | `stdlib` | 3.628 ms | 2.802 ms | 3.705 ms | 2.973 ms | 2.858 ms | 2.945 ms | 2.848 ms | 999.522 ms | 3.695 ms | 2.150 ms | 2.514 ms | 2.826 ms | 2.515 ms | 0.78x | 1.01x | 0.76x | 0.95x | 0.99x | 0.96x | 0.99x | 0.00x | 0.76x | 1.31x | 1.12x | 1.12x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 105.69 us | 351.50 us | 230.78 us | 102.11 us | 399.30 us | 102.64 us | 25.926 ms | 189.414 ms | 111.69 us | 148.41 us | 823.92 us | 154.21 us | 166.59 us | 1.46x | 0.44x | 0.67x | 1.51x | 0.39x | 1.50x | 0.01x | 0.00x | 1.38x | 1.04x | 0.19x | 0.93x |
| `lu_solve` | `optimized` | 85.44 us | 79.49 us | 68.68 us | 87.29 us | 292.12 us | 85.92 us | 23.663 ms | 142.983 ms | 87.22 us | 125.19 us | 461.30 us | 93.45 us | 97.40 us | 1.09x | 1.18x | 1.36x | 1.07x | 0.32x | 1.09x | 0.00x | 0.00x | 1.07x | 0.75x | 0.20x | 0.96x |
| `conv2d_blur` | `idiomatic` | 258.32 us | 261.86 us | 840.50 us | 150.83 us | 1.995 ms | 157.09 us | 2.907 ms | 1.038 s | 257.91 us | 2.932 ms | 2.207 ms | 176.81 us | 177.30 us | 0.68x | 0.68x | 0.21x | 1.17x | 0.09x | 1.13x | 0.06x | 0.00x | 0.69x | 0.06x | 0.08x | 1.00x |
| `conv2d_blur` | `optimized` | 111.14 us | 105.99 us | 108.31 us | 91.33 us | 421.87 us | 155.07 us | 1.904 ms | 528.742 ms | 119.46 us | 175.91 us | 709.57 us | 96.63 us | 130.09 us | 0.87x | 0.91x | 0.89x | 1.06x | 0.23x | 0.62x | 0.05x | 0.00x | 0.81x | 0.55x | 0.14x | 0.74x |
| `prefix_hist` | `idiomatic` | 121.66 us | 136.71 us | 705.71 us | 135.50 us | 786.18 us | 135.56 us | 1.044 ms | 283.234 ms | 159.52 us | 135.79 us | 209.90 us | 98.40 us | 176.04 us | 0.81x | 0.72x | 0.14x | 0.73x | 0.13x | 0.73x | 0.09x | 0.00x | 0.62x | 0.72x | 0.47x | 0.56x |
| `prefix_hist` | `optimized` | 94.29 us | 94.84 us | 101.80 us | 87.38 us | 238.85 us | 128.45 us | 331.86 us | 123.677 ms | 147.20 us | 118.93 us | 198.90 us | 118.32 us | 125.59 us | 1.25x | 1.25x | 1.16x | 1.35x | 0.50x | 0.92x | 0.36x | 0.00x | 0.80x | 0.99x | 0.59x | 0.94x |
| `monte_carlo_pi` | `idiomatic` | 3.770 ms | 3.147 ms | 3.145 ms | 3.136 ms | 8.936 ms | 3.161 ms | 178.807 ms | 7.308 s | 3.340 ms | 3.166 ms | 5.359 ms | 1.206 ms | 4.257 ms | 0.32x | 0.38x | 0.38x | 0.38x | 0.13x | 0.38x | 0.01x | 0.00x | 0.36x | 0.38x | 0.23x | 0.28x |
| `monte_carlo_pi` | `optimized` | 1.326 ms | 1.334 ms | 1.329 ms | 810.10 us | 2.704 ms | 1.208 ms | 5.980 ms | 6.439 s | 1.413 ms | 1.353 ms | 2.674 ms | 1.048 ms | 1.561 ms | 0.79x | 0.79x | 0.79x | 1.29x | 0.39x | 0.87x | 0.18x | 0.00x | 0.74x | 0.77x | 0.39x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.760 ms | 1.759 ms | 1.760 ms | 1.760 ms | 1.981 ms | 1.771 ms | 2.004 ms | 1.137 s | 1.760 ms | 1.761 ms | 1.982 ms | 1.798 ms | 1.807 ms | 1.02x | 1.02x | 1.02x | 1.02x | 0.91x | 1.02x | 0.90x | 0.00x | 1.02x | 1.02x | 0.91x | 0.99x |
| `crc32` | `optimized` | 319.04 us | 490.35 us | 310.06 us | 439.04 us | 410.60 us | 327.22 us | 625.81 us | 531.436 ms | 316.34 us | 297.16 us | 366.10 us | 325.11 us | 360.55 us | 1.02x | 0.66x | 1.05x | 0.74x | 0.79x | 0.99x | 0.52x | 0.00x | 1.03x | 1.09x | 0.89x | 0.90x |
| `xxhash64` | `idiomatic` | 56.52 us | 228.51 us | 56.28 us | 56.25 us | 393.58 us | 235.61 us | 646.44 us | 1.298 s | 56.33 us | 290.14 us | 348.17 us | 56.52 us | 57.02 us | 1.00x | 0.25x | 1.00x | 1.00x | 0.14x | 0.24x | 0.09x | 0.00x | 1.00x | 0.19x | 0.16x | 0.99x |
| `xxhash64` | `optimized` | 56.40 us | 56.38 us | 56.38 us | 56.23 us | 94.75 us | 72.13 us | 108.38 us | 734.246 ms | 56.41 us | 77.41 us | 61.92 us | 58.59 us | 57.30 us | 1.04x | 1.04x | 1.04x | 1.04x | 0.62x | 0.81x | 0.54x | 0.00x | 1.04x | 0.76x | 0.95x | 1.02x |
| `varint_codec` | `idiomatic` | 1.076 ms | 1.221 ms | 1.115 ms | 1.231 ms | 1.867 ms | 1.251 ms | 1.482 ms | 924.766 ms | 1.077 ms | 1.091 ms | 1.672 ms | 1.266 ms | 1.208 ms | 1.18x | 1.04x | 1.13x | 1.03x | 0.68x | 1.01x | 0.85x | 0.00x | 1.18x | 1.16x | 0.76x | 1.05x |
| `varint_codec` | `optimized` | 842.71 us | 852.95 us | 856.23 us | 770.55 us | 1.489 ms | 861.81 us | 1.354 ms | 511.629 ms | 808.43 us | 863.23 us | 1.349 ms | 901.99 us | 820.86 us | 1.07x | 1.06x | 1.05x | 1.17x | 0.61x | 1.05x | 0.67x | 0.00x | 1.12x | 1.04x | 0.67x | 1.10x |
| `utf8_count` | `idiomatic` | 158.72 us | 188.40 us | 179.00 us | 160.24 us | 454.19 us | 178.97 us | 334.18 us | 123.388 ms | 216.53 us | 218.15 us | 256.65 us | 153.82 us | 148.57 us | 0.97x | 0.82x | 0.86x | 0.96x | 0.34x | 0.86x | 0.46x | 0.00x | 0.71x | 0.71x | 0.60x | 1.04x |
| `utf8_count` | `optimized` | 23.02 us | 22.16 us | 22.82 us | 52.12 us | 109.69 us | 26.43 us | 204.29 us | 90.242 ms | 24.14 us | 26.57 us | 49.02 us | 25.27 us | 26.97 us | 1.10x | 1.14x | 1.11x | 0.48x | 0.23x | 0.96x | 0.12x | 0.00x | 1.05x | 0.95x | 0.52x | 0.94x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.51 us | 294.04 us | 309.66 us | 214.93 us | 777.84 us | 354.98 us | 627.13 us | 163.153 ms | 211.96 us | 429.68 us | 536.49 us | 51.48 us | 49.21 us | 0.18x | 0.18x | 0.17x | 0.24x | 0.07x | 0.15x | 0.08x | 0.00x | 0.24x | 0.12x | 0.10x | 1.05x |
| `knapsack_dp` | `optimized` | 42.42 us | 42.10 us | 40.46 us | 157.94 us | 531.52 us | 52.64 us | 450.01 us | 126.021 ms | 37.42 us | 59.96 us | 146.66 us | 44.38 us | 40.86 us | 1.05x | 1.05x | 1.10x | 0.28x | 0.08x | 0.84x | 0.10x | 0.00x | 1.19x | 0.74x | 0.30x | 1.09x |
| `edit_distance` | `idiomatic` | 550.56 us | 535.83 us | 515.98 us | 529.78 us | 431.51 us | 590.68 us | 1.155 ms | 231.088 ms | 538.53 us | 551.85 us | 334.72 us | 286.90 us | 286.07 us | 0.52x | 0.54x | 0.56x | 0.54x | 0.66x | 0.49x | 0.25x | 0.00x | 0.53x | 0.52x | 0.86x | 1.00x |
| `edit_distance` | `optimized` | 12.25 us | 11.98 us | 12.24 us | 12.25 us | 15.43 us | 12.35 us | 18.00 us | 18.773 ms | 12.18 us | 12.29 us | 14.14 us | 13.21 us | 13.23 us | 1.08x | 1.10x | 1.08x | 1.08x | 0.86x | 1.07x | 0.73x | 0.00x | 1.08x | 1.08x | 0.93x | 1.00x |
| `nqueens_bt` | `idiomatic` | 26.427 ms | 28.659 ms | 27.643 ms | 27.383 ms | 41.474 ms | 27.567 ms | 40.292 ms | 6.696 s | 26.683 ms | 27.232 ms | 28.449 ms | 35.267 ms | 36.122 ms | 1.33x | 1.23x | 1.28x | 1.29x | 0.85x | 1.28x | 0.88x | 0.01x | 1.32x | 1.30x | 1.24x | 0.98x |
| `nqueens_bt` | `optimized` | 1.701 ms | 1.701 ms | 1.887 ms | 2.0 ns | 1.820 ms | 1.825 ms | 2.537 ms | 1.317 s | 1.887 ms | 1.725 ms | 1.986 ms | 2.054 ms | 2.017 ms | 1.21x | 1.21x | 1.09x | 1026906.00x | 1.13x | 1.13x | 0.81x | 0.00x | 1.09x | 1.19x | 1.03x | 1.02x |
| `astar_grid` | `idiomatic` | 1.474 ms | 1.058 ms | 1.634 ms | 1.663 ms | 1.836 ms | 1.490 ms | 4.958 ms | 553.404 ms | 1.737 ms | 1.664 ms | 1.721 ms | 1.519 ms | 2.021 ms | 1.03x | 1.44x | 0.93x | 0.91x | 0.83x | 1.02x | 0.31x | 0.00x | 0.87x | 0.91x | 0.88x | 0.75x |
| `astar_grid` | `optimized` | 892.27 us | 860.46 us | 832.99 us | 992.10 us | 1.903 ms | 969.90 us | 2.016 ms | 296.815 ms | 901.68 us | 1.004 ms | 1.552 ms | 1.013 ms | 972.60 us | 1.14x | 1.18x | 1.22x | 1.02x | 0.53x | 1.04x | 0.50x | 0.00x | 1.12x | 1.01x | 0.65x | 1.04x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.357 ms | 2.487 ms | 2.283 ms | 2.311 ms | 4.068 ms | 2.371 ms | 3.179 ms | 1.624 s | 2.534 ms | 2.848 ms | 3.015 ms | 2.625 ms | 2.707 ms | 1.11x | 1.06x | 1.15x | 1.14x | 0.65x | 1.11x | 0.83x | 0.00x | 1.04x | 0.92x | 0.87x | 0.97x |
| `huffman_codec` | `optimized` | 378.29 us | 431.68 us | 415.38 us | 419.64 us | 592.64 us | 459.75 us | 672.72 us | 530.531 ms | 420.67 us | 471.44 us | 483.02 us | 383.74 us | 508.23 us | 1.01x | 0.89x | 0.92x | 0.91x | 0.65x | 0.83x | 0.57x | 0.00x | 0.91x | 0.81x | 0.79x | 0.76x |
| `hex_codec` | `idiomatic` | 3.205 ms | 3.687 ms | 3.497 ms | 292.62 us | 4.774 ms | 347.77 us | 4.712 ms | 3.553 s | 3.324 ms | 3.496 ms | 4.324 ms | 1.762 ms | 215.87 us | 0.55x | 0.48x | 0.50x | 6.02x | 0.37x | 5.07x | 0.37x | 0.00x | 0.53x | 0.50x | 0.41x | 8.16x |
| `hex_codec` | `optimized` | 391.17 us | 407.41 us | 452.33 us | 389.68 us | 1.260 ms | 404.64 us | 1.083 ms | 1.664 s | 423.60 us | 663.61 us | 685.49 us | 157.32 us | 233.13 us | 0.40x | 0.39x | 0.35x | 0.40x | 0.12x | 0.39x | 0.15x | 0.00x | 0.37x | 0.24x | 0.23x | 0.67x |
| `glob_match` | `idiomatic` | 81.708 ms | 99.722 ms | 65.785 ms | 97.462 ms | 154.750 ms | 109.170 ms | 123.633 ms | 38.474 s | 75.541 ms | 77.763 ms | 112.344 ms | 37.044 ms | 32.518 ms | 0.45x | 0.37x | 0.56x | 0.38x | 0.24x | 0.34x | 0.30x | 0.00x | 0.49x | 0.48x | 0.33x | 1.14x |
| `glob_match` | `optimized` | 1.528 ms | 1.480 ms | 1.357 ms | 1.359 ms | 2.585 ms | 1.457 ms | 1.968 ms | 934.930 ms | 1.326 ms | 1.794 ms | 1.554 ms | 1.552 ms | 1.565 ms | 1.02x | 1.05x | 1.14x | 1.14x | 0.60x | 1.06x | 0.79x | 0.00x | 1.17x | 0.86x | 1.00x | 0.99x |
| `ip_cidr_match` | `idiomatic` | 3.069 ms | 3.316 ms | 3.372 ms | 4.690 ms | 6.444 ms | 4.902 ms | 6.467 ms | 1.833 s | 3.809 ms | 5.197 ms | 5.682 ms | 3.644 ms | 3.615 ms | 1.19x | 1.10x | 1.08x | 0.78x | 0.57x | 0.74x | 0.56x | 0.00x | 0.96x | 0.70x | 0.64x | 1.01x |
| `ip_cidr_match` | `optimized` | 105.84 us | 111.97 us | 105.73 us | 173.55 us | 294.29 us | 283.66 us | 370.04 us | 207.808 ms | 110.09 us | 119.12 us | 265.70 us | 107.05 us | 133.47 us | 1.01x | 0.96x | 1.01x | 0.62x | 0.36x | 0.38x | 0.29x | 0.00x | 0.97x | 0.90x | 0.40x | 0.80x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.366 ms | 1.453 ms | 3.332 ms | 1.748 ms | 4.691 ms | 3.621 ms | 4.426 ms | 1.483 s | 3.244 ms | 4.172 ms | 3.701 ms | 1.836 ms | 3.394 ms | 0.55x | 1.26x | 0.55x | 1.05x | 0.39x | 0.51x | 0.41x | 0.00x | 0.57x | 0.44x | 0.50x | 0.54x |
| `convex_hull` | `optimized` | 209.41 us | 205.63 us | 238.80 us | 222.86 us | 298.85 us | 214.84 us | 275.55 us | 184.799 ms | 210.99 us | 197.04 us | 254.71 us | 52.32 us | 263.90 us | 0.25x | 0.25x | 0.22x | 0.23x | 0.18x | 0.24x | 0.19x | 0.00x | 0.25x | 0.27x | 0.21x | 0.20x |
| `aabb_broadphase` | `idiomatic` | 1.558 ms | 2.237 ms | 1.794 ms | 1.439 ms | 3.231 ms | 2.383 ms | 5.106 ms | 802.412 ms | 1.454 ms | 1.874 ms | 2.462 ms | 273.58 us | 4.960 ms | 0.18x | 0.12x | 0.15x | 0.19x | 0.08x | 0.11x | 0.05x | 0.00x | 0.19x | 0.15x | 0.11x | 0.06x |
| `aabb_broadphase` | `optimized` | 17.11 us | 20.02 us | 19.37 us | 18.55 us | 28.40 us | 18.66 us | 39.27 us | 25.614 ms | 17.76 us | 24.75 us | 30.11 us | 18.93 us | 24.96 us | 1.11x | 0.95x | 0.98x | 1.02x | 0.67x | 1.01x | 0.48x | 0.00x | 1.07x | 0.76x | 0.63x | 0.76x |
| `kdtree_nn` | `idiomatic` | 29.743 ms | 33.773 ms | 29.127 ms | 29.317 ms | 48.141 ms | 30.759 ms | 50.768 ms | 12.514 s | 29.366 ms | 36.858 ms | 36.421 ms | 36.730 ms | 34.173 ms | 1.23x | 1.09x | 1.26x | 1.25x | 0.76x | 1.19x | 0.72x | 0.00x | 1.25x | 1.00x | 1.01x | 1.07x |
| `kdtree_nn` | `optimized` | 1.520 ms | 1.413 ms | 1.549 ms | 1.586 ms | 2.621 ms | 1.363 ms | 2.543 ms | 740.731 ms | 1.545 ms | 1.402 ms | 1.533 ms | 1.458 ms | 1.508 ms | 0.96x | 1.03x | 0.94x | 0.92x | 0.56x | 1.07x | 0.57x | 0.00x | 0.94x | 1.04x | 0.95x | 0.97x |
| `triangle_raster` | `idiomatic` | 996.55 us | 1.646 ms | 1.709 ms | 1.668 ms | 5.440 ms | 1.793 ms | 6.160 ms | 3.032 s | 983.36 us | 2.136 ms | 7.928 ms | 1.009 ms | 2.065 ms | 1.01x | 0.61x | 0.59x | 0.60x | 0.19x | 0.56x | 0.16x | 0.00x | 1.03x | 0.47x | 0.13x | 0.49x |
| `triangle_raster` | `optimized` | 314.48 us | 315.74 us | 306.74 us | 725.40 us | 1.257 ms | 342.21 us | 2.414 ms | 368.412 ms | 301.48 us | 355.16 us | 739.46 us | 333.83 us | 362.44 us | 1.06x | 1.06x | 1.09x | 0.46x | 0.27x | 0.98x | 0.14x | 0.00x | 1.11x | 0.94x | 0.45x | 0.92x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.002 ms | 1.065 ms | 1.004 ms | 998.01 us | 1.832 ms | 1.157 ms | 4.253 ms | 7.955 s | 1.006 ms | 1.063 ms | 2.209 ms | 1.131 ms | 1.255 ms | 1.13x | 1.06x | 1.13x | 1.13x | 0.62x | 0.98x | 0.27x | 0.00x | 1.12x | 1.06x | 0.51x | 0.90x |
| `bigint_mul` | `optimized` | 352.21 us | 348.70 us | 312.70 us | 350.20 us | 980.75 us | 768.45 us | 1.827 ms | 4.818 s | 350.98 us | 734.38 us | 820.58 us | 304.53 us | 290.73 us | 0.86x | 0.87x | 0.97x | 0.87x | 0.31x | 0.40x | 0.17x | 0.00x | 0.87x | 0.41x | 0.37x | 1.05x |
| `game_of_life` | `idiomatic` | 13.311 ms | 25.680 ms | 17.547 ms | 9.859 ms | 24.090 ms | 13.819 ms | 42.593 ms | 10.388 s | 16.348 ms | 27.946 ms | 27.350 ms | 14.836 ms | 579.24 us | 1.11x | 0.58x | 0.85x | 1.50x | 0.62x | 1.07x | 0.35x | 0.00x | 0.91x | 0.53x | 0.54x | 25.61x |
| `game_of_life` | `optimized` | 99.15 us | 94.09 us | 95.17 us | 140.85 us | 354.20 us | 94.01 us | 827.17 us | 1.687 s | 123.73 us | 97.14 us | 364.73 us | 55.94 us | 55.81 us | 0.56x | 0.59x | 0.59x | 0.40x | 0.16x | 0.60x | 0.07x | 0.00x | 0.45x | 0.58x | 0.15x | 1.00x |
| `sparse_spmv` | `idiomatic` | 1.702 ms | 2.775 ms | 1.880 ms | 2.501 ms | 6.246 ms | 2.532 ms | 192.580 ms | 3.000 s | 1.729 ms | 2.930 ms | 4.602 ms | 2.572 ms | 2.138 ms | 1.51x | 0.93x | 1.37x | 1.03x | 0.41x | 1.02x | 0.01x | 0.00x | 1.49x | 0.88x | 0.56x | 1.20x |
| `sparse_spmv` | `optimized` | 546.02 us | 553.36 us | 543.97 us | 720.08 us | 2.754 ms | 928.72 us | 172.964 ms | 1.837 s | 601.35 us | 1.164 ms | 1.132 ms | 569.62 us | 692.26 us | 1.04x | 1.03x | 1.05x | 0.79x | 0.21x | 0.61x | 0.00x | 0.00x | 0.95x | 0.49x | 0.50x | 0.82x |
| `bloom_filter` | `idiomatic` | 1.265 ms | 1.282 ms | 1.208 ms | 1.295 ms | 2.378 ms | 1.402 ms | 2.242 ms | 4.427 s | 1.282 ms | 1.277 ms | 1.764 ms | 639.17 us | 662.48 us | 0.51x | 0.50x | 0.53x | 0.49x | 0.27x | 0.46x | 0.29x | 0.00x | 0.50x | 0.50x | 0.36x | 0.96x |
| `bloom_filter` | `optimized` | 560.43 us | 558.15 us | 675.98 us | 554.55 us | 890.97 us | 644.70 us | 1.443 ms | 1.464 s | 561.04 us | 789.81 us | 1.039 ms | 640.60 us | 790.78 us | 1.14x | 1.15x | 0.95x | 1.16x | 0.72x | 0.99x | 0.44x | 0.00x | 1.14x | 0.81x | 0.62x | 0.81x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 827.18 us | 814.89 us | 996.84 us | 853.42 us | 1.646 ms | 800.10 us | 1.361 ms | 190.737 ms | 770.56 us | 835.29 us | 1.219 ms | 1.023 ms | 1.021 ms | 1.24x | 1.26x | 1.03x | 1.20x | 0.62x | 1.28x | 0.75x | 0.01x | 1.33x | 1.23x | 0.84x | 1.00x |
| `aho_corasick` | `optimized` | 329.65 us | 331.54 us | 311.81 us | 353.23 us | 645.56 us | 316.40 us | 472.45 us | 65.107 ms | 330.56 us | 358.27 us | 352.68 us | 360.13 us | 420.08 us | 1.09x | 1.09x | 1.15x | 1.02x | 0.56x | 1.14x | 0.76x | 0.01x | 1.09x | 1.01x | 1.02x | 0.86x |
| `suffix_array` | `idiomatic` | 530.27 us | 653.32 us | 660.10 us | 589.69 us | 1.153 ms | 560.72 us | 1.908 ms | 329.752 ms | 531.13 us | 659.90 us | 1.175 ms | 821.74 us | 799.20 us | 1.55x | 1.26x | 1.24x | 1.39x | 0.71x | 1.47x | 0.43x | 0.00x | 1.55x | 1.25x | 0.70x | 1.03x |
| `suffix_array` | `optimized` | 411.34 us | 406.26 us | 426.85 us | 406.14 us | 1.041 ms | 461.39 us | 1.103 ms | 204.371 ms | 409.06 us | 641.08 us | 649.83 us | 511.12 us | 558.81 us | 1.24x | 1.26x | 1.20x | 1.26x | 0.49x | 1.11x | 0.46x | 0.00x | 1.25x | 0.80x | 0.79x | 0.91x |
| `regex_nfa` | `idiomatic` | 3.297 ms | 3.388 ms | 2.411 ms | 2.709 ms | 6.769 ms | 2.502 ms | 5.356 ms | 928.449 ms | 2.296 ms | 3.529 ms | 3.287 ms | 6.868 ms | 3.164 ms | 2.08x | 2.03x | 2.85x | 2.54x | 1.01x | 2.75x | 1.28x | 0.01x | 2.99x | 1.95x | 2.09x | 2.17x |
| `regex_nfa` | `optimized` | 506.57 us | 514.42 us | 496.95 us | 504.64 us | 595.76 us | 517.25 us | 640.99 us | 420.425 ms | 501.06 us | 544.37 us | 531.13 us | 513.37 us | 484.73 us | 1.01x | 1.00x | 1.03x | 1.02x | 0.86x | 0.99x | 0.80x | 0.00x | 1.02x | 0.94x | 0.97x | 1.06x |
| `sat_dpll` | `idiomatic` | 5.720 ms | 5.649 ms | 5.820 ms | 5.083 ms | 8.834 ms | 6.315 ms | 10.807 ms | 1.304 s | 6.174 ms | 5.236 ms | 7.102 ms | 5.984 ms | 5.831 ms | 1.05x | 1.06x | 1.03x | 1.18x | 0.68x | 0.95x | 0.55x | 0.00x | 0.97x | 1.14x | 0.84x | 1.03x |
| `sat_dpll` | `optimized` | 1.004 ms | 992.11 us | 945.41 us | 1.127 ms | 1.592 ms | 1.066 ms | 1.460 ms | 126.381 ms | 1.003 ms | 1.209 ms | 1.205 ms | 1.261 ms | 1.123 ms | 1.26x | 1.27x | 1.33x | 1.12x | 0.79x | 1.18x | 0.86x | 0.01x | 1.26x | 1.04x | 1.05x | 1.12x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 574.65 us | 659.38 us | 647.98 us | 661.00 us | 2.009 ms | 614.54 us | 71.734 ms | 1.153 s | 854.30 us | 965.60 us | 2.880 ms | 760.51 us | 827.91 us | 1.32x | 1.15x | 1.17x | 1.15x | 0.38x | 1.24x | 0.01x | 0.00x | 0.89x | 0.79x | 0.26x | 0.92x |
| `bilateral_grid` | `optimized` | 401.79 us | 429.75 us | 712.10 us | 610.31 us | 1.529 ms | 461.35 us | 1.412 ms | 344.324 ms | 442.27 us | 721.13 us | 1.450 ms | 744.06 us | 754.38 us | 1.85x | 1.73x | 1.04x | 1.22x | 0.49x | 1.61x | 0.53x | 0.00x | 1.68x | 1.03x | 0.51x | 0.99x |
| `camera_pipe` | `idiomatic` | 2.157 ms | 1.529 ms | 1.997 ms | 1.712 ms | 5.748 ms | 1.466 ms | 7.689 ms | 2.027 s | 1.595 ms | 2.120 ms | 5.611 ms | 2.468 ms | 2.987 ms | 1.14x | 1.61x | 1.24x | 1.44x | 0.43x | 1.68x | 0.32x | 0.00x | 1.55x | 1.16x | 0.44x | 0.83x |
| `camera_pipe` | `optimized` | 881.16 us | 1.024 ms | 1.662 ms | 1.582 ms | 4.973 ms | 1.448 ms | 5.798 ms | 1.230 s | 991.06 us | 1.820 ms | 3.716 ms | 1.872 ms | 1.742 ms | 2.12x | 1.83x | 1.13x | 1.18x | 0.38x | 1.29x | 0.32x | 0.00x | 1.89x | 1.03x | 0.50x | 1.07x |
| `nl_means` | `idiomatic` | 703.79 us | 1.911 ms | 2.212 ms | 1.903 ms | 5.227 ms | 1.901 ms | 236.610 ms | 5.373 s | 735.31 us | 1.959 ms | 7.024 ms | 2.681 ms | 1.191 ms | 3.81x | 1.40x | 1.21x | 1.41x | 0.51x | 1.41x | 0.01x | 0.00x | 3.65x | 1.37x | 0.38x | 2.25x |
| `nl_means` | `optimized` | 560.29 us | 565.68 us | 575.35 us | 597.28 us | 1.496 ms | 709.39 us | 164.874 ms | 813.982 ms | 541.26 us | 787.42 us | 1.376 ms | 747.74 us | 772.67 us | 1.33x | 1.32x | 1.30x | 1.25x | 0.50x | 1.05x | 0.00x | 0.00x | 1.38x | 0.95x | 0.54x | 0.97x |
| `jacobi_2d` | `idiomatic` | 1.214 ms | 1.271 ms | 2.541 ms | 1.033 ms | 4.184 ms | 996.03 us | 257.307 ms | 3.880 s | 1.280 ms | 1.294 ms | 7.296 ms | 1.012 ms | 1.092 ms | 0.83x | 0.80x | 0.40x | 0.98x | 0.24x | 1.02x | 0.00x | 0.00x | 0.79x | 0.78x | 0.14x | 0.93x |
| `jacobi_2d` | `optimized` | 918.56 us | 948.48 us | 880.63 us | 1.050 ms | 3.197 ms | 967.91 us | 256.356 ms | 2.547 s | 879.16 us | 918.17 us | 2.332 ms | 1.019 ms | 1.189 ms | 1.11x | 1.07x | 1.16x | 0.97x | 0.32x | 1.05x | 0.00x | 0.00x | 1.16x | 1.11x | 0.44x | 0.86x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 293.41 us | 324.07 us | 316.52 us | 438.42 us | 1.202 ms | 349.77 us | 2.418 ms | 6.333 s | 300.55 us | 376.15 us | 2.641 ms | 670.60 us | 507.02 us | 2.29x | 2.07x | 2.12x | 1.53x | 0.56x | 1.92x | 0.28x | 0.00x | 2.23x | 1.78x | 0.25x | 1.32x |
| `blake3` | `optimized` | 72.68 us | 73.16 us | 66.36 us | 255.89 us | 1.125 ms | 105.24 us | 1.277 ms | 1.293 s | 83.61 us | 101.07 us | 647.52 us | 107.28 us | 153.12 us | 1.48x | 1.47x | 1.62x | 0.42x | 0.10x | 1.02x | 0.08x | 0.00x | 1.28x | 1.06x | 0.17x | 0.70x |
| `bedcov` | `idiomatic` | 4.234 ms | 4.271 ms | 4.240 ms | 4.042 ms | 5.806 ms | 4.577 ms | 9.056 ms | 1.089 s | 4.118 ms | 4.633 ms | 6.255 ms | 7.327 ms | 6.851 ms | 1.73x | 1.72x | 1.73x | 1.81x | 1.26x | 1.60x | 0.81x | 0.01x | 1.78x | 1.58x | 1.17x | 1.07x |
| `bedcov` | `optimized` | 3.509 ms | 3.458 ms | 3.423 ms | 3.151 ms | 5.618 ms | 3.309 ms | 6.081 ms | 633.596 ms | 3.510 ms | 3.148 ms | 4.831 ms | 4.223 ms | 5.737 ms | 1.20x | 1.22x | 1.23x | 1.34x | 0.75x | 1.28x | 0.69x | 0.01x | 1.20x | 1.34x | 0.87x | 0.74x |
| `gorilla` | `idiomatic` | 1.251 ms | 1.312 ms | 1.557 ms | 1.024 ms | 2.618 ms | 1.030 ms | 4.171 ms | 2.673 s | 1.278 ms | 1.381 ms | 2.111 ms | 1.362 ms | 1.902 ms | 1.09x | 1.04x | 0.87x | 1.33x | 0.52x | 1.32x | 0.33x | 0.00x | 1.07x | 0.99x | 0.65x | 0.72x |
| `gorilla` | `optimized` | 830.08 us | 855.80 us | 786.19 us | 860.98 us | 1.970 ms | 864.21 us | 2.859 ms | 2.492 s | 823.99 us | 843.71 us | 1.673 ms | 1.038 ms | 1.377 ms | 1.25x | 1.21x | 1.32x | 1.21x | 0.53x | 1.20x | 0.36x | 0.00x | 1.26x | 1.23x | 0.62x | 0.75x |
| `fannkuch_redux` | `idiomatic` | 1.429 ms | 1.210 ms | 1.507 ms | 1.210 ms | 1.745 ms | 811.71 us | 1.694 ms | 166.610 ms | 783.12 us | 1.298 ms | 1.331 ms | 1.326 ms | 1.395 ms | 0.93x | 1.10x | 0.88x | 1.10x | 0.76x | 1.63x | 0.78x | 0.01x | 1.69x | 1.02x | 1.00x | 0.95x |
| `fannkuch_redux` | `optimized` | 873.38 us | 848.84 us | 788.70 us | 828.88 us | 854.09 us | 736.11 us | 1.036 ms | 127.979 ms | 704.99 us | 840.78 us | 911.71 us | 900.90 us | 849.63 us | 1.03x | 1.06x | 1.14x | 1.09x | 1.05x | 1.22x | 0.87x | 0.01x | 1.28x | 1.07x | 0.99x | 1.06x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 763.49 us | 1.253 ms | 805.10 us | 1.101 ms | 4.153 ms | 927.07 us | 3.584 ms | 444.635 ms | 810.93 us | 918.35 us | 1.890 ms | 1.197 ms | 1.035 ms | 1.57x | 0.95x | 1.49x | 1.09x | 0.29x | 1.29x | 0.33x | 0.00x | 1.48x | 1.30x | 0.63x | 1.16x |
| `richards` | `optimized` | 692.40 us | 634.81 us | 584.04 us | 780.95 us | 1.278 ms | 787.82 us | 1.472 ms | 395.914 ms | 704.91 us | 742.87 us | 1.318 ms | 1.326 ms | 951.15 us | 1.92x | 2.09x | 2.27x | 1.70x | 1.04x | 1.68x | 0.90x | 0.00x | 1.88x | 1.79x | 1.01x | 1.39x |
| `havlak` | `idiomatic` | 783.18 us | 952.83 us | 986.71 us | 358.72 us | 1.369 ms | 901.32 us | 3.027 ms | 121.197 ms | 979.44 us | 601.94 us | 927.03 us | 1.645 ms | 853.81 us | 2.10x | 1.73x | 1.67x | 4.59x | 1.20x | 1.82x | 0.54x | 0.01x | 1.68x | 2.73x | 1.77x | 1.93x |
| `havlak` | `optimized` | 370.57 us | 334.56 us | 386.74 us | 413.36 us | 1.173 ms | 415.49 us | 686.94 us | 89.875 ms | 369.10 us | 525.84 us | 664.77 us | 676.24 us | 534.97 us | 1.82x | 2.02x | 1.75x | 1.64x | 0.58x | 1.63x | 0.98x | 0.01x | 1.83x | 1.29x | 1.02x | 1.26x |
| `conjugate_gradient` | `idiomatic` | 1.329 ms | 1.716 ms | 1.517 ms | 1.791 ms | 3.326 ms | 1.629 ms | 141.080 ms | 1.042 s | 1.265 ms | 1.853 ms | 1.721 ms | 2.372 ms | 1.825 ms | 1.79x | 1.38x | 1.56x | 1.32x | 0.71x | 1.46x | 0.02x | 0.00x | 1.87x | 1.28x | 1.38x | 1.30x |
| `conjugate_gradient` | `optimized` | 951.70 us | 937.43 us | 959.24 us | 1.165 ms | 3.040 ms | 1.072 ms | 156.021 ms | 896.161 ms | 921.62 us | 1.462 ms | 1.543 ms | 1.390 ms | 1.086 ms | 1.46x | 1.48x | 1.45x | 1.19x | 0.46x | 1.30x | 0.01x | 0.00x | 1.51x | 0.95x | 0.90x | 1.28x |
| `factor_rho` | `idiomatic` | 2.963 ms | 2.989 ms | 2.960 ms | 3.165 ms | 3.062 ms | 2.966 ms | 3.160 ms | 174.756 ms | 2.934 ms | 2.977 ms | 3.015 ms | 3.368 ms | 3.337 ms | 1.14x | 1.13x | 1.14x | 1.06x | 1.10x | 1.14x | 1.07x | 0.02x | 1.15x | 1.13x | 1.12x | 1.01x |
| `factor_rho` | `optimized` | 1.089 ms | 1.100 ms | 1.076 ms | 1.357 ms | 1.445 ms | 1.079 ms | 2.019 ms | 51.690 ms | 1.079 ms | 1.089 ms | 1.614 ms | 1.095 ms | 1.243 ms | 1.01x | 1.00x | 1.02x | 0.81x | 0.76x | 1.01x | 0.54x | 0.02x | 1.02x | 1.01x | 0.68x | 0.88x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, kujo, k1, clever, kova, dew, dew_cc).
