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
| Clang C | 131 | 0.9706× | 46 |
| Rust | 131 | 0.9258× | 51 |
| Zig | 131 | 0.8828× | 55 |
| Upstream Goose | 131 | 0.9909× | 59 |
| Faun | 131 | 0.4302× | 126 |
| Blood | 131 | 0.8983× | 67 |
| UltraLang | 131 | 0.1649× | 128 |
| Kujo | 131 | 0.0010× | 131 |
| k1 | 131 | 0.9640× | 47 |
| CleverLang | 131 | 0.7776× | 81 |
| Kova | 131 | 0.5325× | 116 |
| Dewdrop C (`dew cc`) | 131 | 0.8988× | 87 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.05x | 1.10x | 0.98x | 2.26x | 1.08x | 5.88x | 959.63x | 1.01x | 1.25x | 1.82x | 0.97x | 1.08x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.09x | 1.19x | 0.96x | 2.12x | 1.01x | 5.33x | 819.39x | 0.99x | 1.23x | 1.74x | 0.91x | 0.97x |
| Best-Case Optimized | 64 | 1.00x | 1.01x | 1.01x | 1.00x | 2.41x | 1.16x | 6.52x | 1132.22x | 1.02x | 1.27x | 1.91x | 1.04x | 1.20x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.24x | 1.75x | 1.09x | 257.08x | 816.02x | 1.06x | 1.29x | 1.74x | 0.75x | 0.82x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.06x | 1.10x | 1.16x | 2.20x | 1.21x | 10.46x | 3495.52x | 1.02x | 1.24x | 2.39x | 1.03x | 1.16x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 0.97x | 1.26x | 1.99x | 1.19x | 2.08x | 920.95x | 0.97x | 1.13x | 1.58x | 1.12x | 1.31x |
| Sorting & Substring Search | 8 | 1.00x | 0.77x | 0.96x | 1.17x | 1.97x | 0.76x | 2.56x | 428.59x | 1.08x | 1.31x | 1.37x | 0.67x | 1.33x |
| Graph Algorithms | 6 | 1.00x | 0.97x | 1.20x | 1.03x | 2.75x | 1.26x | 2.94x | 297.41x | 0.99x | 1.38x | 1.71x | 1.10x | 1.51x |
| Standard Library & Data Structures | 9 | 1.00x | 1.06x | 1.34x | 0.95x | 2.15x | 0.94x | 1.82x | 640.53x | 0.99x | 1.05x | 1.38x | 0.98x | 1.06x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.12x | 1.52x | 0.83x | 3.60x | 0.98x | 23.21x | 2595.18x | 0.99x | 1.36x | 3.38x | 0.83x | 1.17x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.31x | 1.02x | 1.16x | 2.28x | 1.31x | 2.59x | 2002.04x | 1.04x | 1.35x | 1.66x | 1.04x | 1.04x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.96x | 1.03x | 0.21x | 1.89x | 1.10x | 2.46x | 638.34x | 0.99x | 1.15x | 1.38x | 0.82x | 0.84x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.07x | 1.01x | 0.80x | 1.99x | 0.95x | 1.86x | 1024.98x | 0.99x | 1.33x | 1.50x | 0.84x | 0.66x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.11x | 1.10x | 2.03x | 1.15x | 2.52x | 794.09x | 0.98x | 1.22x | 1.72x | 0.64x | 1.28x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.05x | 1.10x | 2.57x | 1.29x | 9.99x | 4078.65x | 1.07x | 1.49x | 2.24x | 0.93x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.02x | 0.99x | 1.00x | 1.83x | 1.00x | 1.86x | 316.92x | 0.96x | 1.13x | 1.30x | 1.24x | 1.16x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.10x | 1.46x | 1.28x | 3.83x | 1.17x | 52.78x | 1943.30x | 1.04x | 1.51x | 4.07x | 1.36x | 1.44x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.05x | 1.01x | 1.16x | 2.28x | 0.96x | 3.10x | 1098.57x | 0.92x | 1.07x | 2.02x | 1.30x | 1.24x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.13x | 1.04x | 1.08x | 2.28x | 1.11x | 6.28x | 267.27x | 1.03x | 1.15x | 1.56x | 1.35x | 1.25x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Kujo Build / Size | k1 Build / Size | CleverLang Build / Size | Kova Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 606 ms / 41.2 KiB | 3287 ms / 1998.7 KiB | 1170 ms / 1219.1 KiB | 1844 ms / 139.8 KiB | 449 ms / 65.0 KiB | 550 ms / 158.5 KiB | 18 ms / 112.1 KiB | 33 ms / 0.0 KiB | 324 ms / 175.6 KiB | 1328 ms / 83.8 KiB | 40 ms / 223.5 KiB | 817 ms / 226.2 KiB | 703 ms / 143.6 KiB |
| `02_int_crypto` | 644 ms / 33.3 KiB | 2950 ms / 1971.8 KiB | 1089 ms / 1191.0 KiB | 1895 ms / 123.4 KiB | 428 ms / 76.9 KiB | 554 ms / 156.3 KiB | 16 ms / 114.9 KiB | 38 ms / 0.0 KiB | 482 ms / 162.3 KiB | 1246 ms / 62.0 KiB | 39 ms / 222.1 KiB | 53 ms / 206.2 KiB | 56 ms / 131.9 KiB |
| `03_parsing_codecs` | 717 ms / 33.7 KiB | 3220 ms / 1990.6 KiB | 2405 ms / 1425.0 KiB | 1500 ms / 115.7 KiB | 312 ms / 82.7 KiB | 510 ms / 180.9 KiB | 7 ms / 68.1 KiB | 28 ms / 0.0 KiB | 714 ms / 185.5 KiB | 1720 ms / 100.6 KiB | 37 ms / 258.8 KiB | 55 ms / 238.2 KiB | 46 ms / 127.8 KiB |
| `04_sorting_search` | 493 ms / 29.6 KiB | 3210 ms / 1983.2 KiB | 1533 ms / 1218.8 KiB | 1664 ms / 112.1 KiB | 235 ms / 64.6 KiB | 1091 ms / 217.4 KiB | 5 ms / 51.3 KiB | 31 ms / 0.0 KiB | 420 ms / 173.4 KiB | 3235 ms / 117.5 KiB | 35 ms / 248.7 KiB | 224 ms / 333.4 KiB | 50 ms / 119.8 KiB |
| `05_graphs` | 272 ms / 33.3 KiB | 2956 ms / 1969.3 KiB | 1188 ms / 1231.3 KiB | 1561 ms / 115.1 KiB | 232 ms / 59.4 KiB | 671 ms / 172.6 KiB | 7 ms / 46.3 KiB | 37 ms / 0.0 KiB | 572 ms / 162.3 KiB | 1354 ms / 65.0 KiB | 32 ms / 221.8 KiB | 27 ms / 214.2 KiB | 63 ms / 119.7 KiB |
| `06_stdlib_collections` | 562 ms / 33.7 KiB | 3573 ms / 2002.1 KiB | 1634 ms / 1268.0 KiB | 1700 ms / 115.6 KiB | 369 ms / 106.5 KiB | 668 ms / 193.5 KiB | 10 ms / 63.6 KiB | 33 ms / 0.0 KiB | 528 ms / 188.6 KiB | 1651 ms / 102.8 KiB | 47 ms / 241.9 KiB | 34 ms / 234.2 KiB | 58 ms / 131.8 KiB |
| `07_numerical_linalg` | 532 ms / 33.7 KiB | 3038 ms / 1977.2 KiB | 1104 ms / 1168.7 KiB | 1770 ms / 135.3 KiB | 259 ms / 49.9 KiB | 562 ms / 157.8 KiB | 12 ms / 83.4 KiB | 30 ms / 0.0 KiB | 538 ms / 158.5 KiB | 1208 ms / 64.7 KiB | 42 ms / 228.4 KiB | 27 ms / 202.2 KiB | 46 ms / 123.7 KiB |
| `08_codecs_hashing` | 466 ms / 25.2 KiB | 2918 ms / 1972.7 KiB | 796 ms / 1136.3 KiB | 1519 ms / 111.3 KiB | 201 ms / 45.5 KiB | 505 ms / 150.0 KiB | 5 ms / 47.2 KiB | 30 ms / 0.0 KiB | 459 ms / 150.9 KiB | 1326 ms / 65.9 KiB | 27 ms / 207.5 KiB | 19 ms / 186.2 KiB | 40 ms / 115.6 KiB |
| `09_dp_search` | 508 ms / 33.6 KiB | 3077 ms / 1978.0 KiB | 988 ms / 1157.4 KiB | 1767 ms / 119.0 KiB | 252 ms / 60.8 KiB | 538 ms / 147.4 KiB | 5 ms / 45.3 KiB | 31 ms / 0.0 KiB | 538 ms / 160.7 KiB | 1132 ms / 65.6 KiB | 29 ms / 216.2 KiB | 27 ms / 190.2 KiB | 44 ms / 119.8 KiB |
| `10_text_encoding` | 409 ms / 38.4 KiB | 3278 ms / 1983.9 KiB | 1225 ms / 1194.3 KiB | 1847 ms / 140.0 KiB | 276 ms / 74.4 KiB | 542 ms / 180.3 KiB | 9 ms / 66.0 KiB | 34 ms / 0.0 KiB | 408 ms / 176.3 KiB | 1476 ms / 100.5 KiB | 38 ms / 242.5 KiB | 30 ms / 218.2 KiB | 43 ms / 124.1 KiB |
| `11_geometry_spatial` | 637 ms / 38.2 KiB | 3241 ms / 1987.3 KiB | 13827 ms / 4138.6 KiB | 2075 ms / 143.5 KiB | 243 ms / 66.4 KiB | 604 ms / 186.5 KiB | 7 ms / 61.2 KiB | 31 ms / 0.0 KiB | 435 ms / 170.6 KiB | 1401 ms / 72.3 KiB | 38 ms / 236.0 KiB | 41 ms / 242.2 KiB | 52 ms / 119.6 KiB |
| `12_math_sim` | 591 ms / 38.0 KiB | 3244 ms / 1980.7 KiB | 1089 ms / 1187.2 KiB | 1511 ms / 115.3 KiB | 290 ms / 65.6 KiB | 560 ms / 160.6 KiB | 20 ms / 95.2 KiB | 36 ms / 0.0 KiB | 444 ms / 174.5 KiB | 1488 ms / 77.3 KiB | 35 ms / 232.1 KiB | 24 ms / 202.2 KiB | 46 ms / 123.7 KiB |
| `13_automata_sat` | 437 ms / 38.2 KiB | 3135 ms / 1988.1 KiB | 988 ms / 1166.8 KiB | 1774 ms / 127.3 KiB | 425 ms / 114.5 KiB | 552 ms / 175.8 KiB | 8 ms / 66.7 KiB | 36 ms / 0.0 KiB | 471 ms / 187.2 KiB | 1660 ms / 94.8 KiB | 38 ms / 241.7 KiB | 24 ms / 222.2 KiB | 50 ms / 124.1 KiB |
| `14_image_halide` | 1178 ms / 102.1 KiB | 3383 ms / 2005.3 KiB | 992 ms / 1188.5 KiB | 1798 ms / 135.8 KiB | 601 ms / 110.0 KiB | 608 ms / 209.9 KiB | 17 ms / 112.4 KiB | 31 ms / 0.0 KiB | 442 ms / 207.7 KiB | 2225 ms / 99.8 KiB | 61 ms / 306.0 KiB | 52 ms / 242.2 KiB | 115 ms / 139.8 KiB |
| `15_crypto_combinatorics` | 614 ms / 37.7 KiB | 3315 ms / 1982.4 KiB | 1491 ms / 1292.9 KiB | 1787 ms / 119.3 KiB | 524 ms / 105.4 KiB | 538 ms / 169.1 KiB | 22 ms / 115.3 KiB | 37 ms / 0.0 KiB | 446 ms / 177.9 KiB | 5814 ms / 96.3 KiB | 44 ms / 262.0 KiB | 47 ms / 238.2 KiB | 74 ms / 143.9 KiB |
| `16_runtime_dispatch` | 653 ms / 42.5 KiB | 3043 ms / 2002.7 KiB | 1483 ms / 1309.3 KiB | 2071 ms / 143.5 KiB | 414 ms / 110.0 KiB | 602 ms / 182.0 KiB | 17 ms / 129.3 KiB | 31 ms / 0.0 KiB | 380 ms / 188.6 KiB | 1603 ms / 135.6 KiB | 69 ms / 289.1 KiB | 38 ms / 278.2 KiB | 54 ms / 140.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.579 ms | 1.947 ms | 1.416 ms | 2.258 ms | 2.582 ms | 1.486 ms | 752.597 ms | 957.185 ms | 1.730 ms | 1.521 ms | 2.537 ms | 2.564 ms | 2.406 ms | 1.62x | 1.32x | 1.81x | 1.14x | 0.99x | 1.73x | 0.00x | 0.00x | 1.48x | 1.69x | 1.01x | 1.07x |
| `nbody` | `optimized` | 1.054 ms | 1.046 ms | 1.070 ms | 1.991 ms | 2.195 ms | 975.10 us | 740.597 ms | 616.617 ms | 1.001 ms | 1.098 ms | 2.363 ms | 1.084 ms | 1.233 ms | 1.03x | 1.04x | 1.01x | 0.54x | 0.49x | 1.11x | 0.00x | 0.00x | 1.08x | 0.99x | 0.46x | 0.88x |
| `mandelbrot` | `idiomatic` | 8.109 ms | 9.532 ms | 9.511 ms | 9.504 ms | 8.693 ms | 9.479 ms | 516.160 ms | 1.755 s | 9.485 ms | 9.042 ms | 9.120 ms | 2.264 ms | 2.265 ms | 0.28x | 0.24x | 0.24x | 0.24x | 0.26x | 0.24x | 0.00x | 0.00x | 0.24x | 0.25x | 0.25x | 1.00x |
| `mandelbrot` | `optimized` | 303.44 us | 329.50 us | 358.10 us | 341.49 us | 556.37 us | 367.43 us | 52.949 ms | 90.808 ms | 320.02 us | 324.20 us | 489.58 us | 314.90 us | 356.00 us | 1.04x | 0.96x | 0.88x | 0.92x | 0.57x | 0.86x | 0.01x | 0.00x | 0.98x | 0.97x | 0.64x | 0.88x |
| `matmul` | `idiomatic` | 1.509 ms | 1.496 ms | 1.496 ms | 1.487 ms | 1.961 ms | 1.647 ms | 54.826 ms | 855.302 ms | 1.476 ms | 1.508 ms | 1.664 ms | 192.11 us | 192.22 us | 0.13x | 0.13x | 0.13x | 0.13x | 0.10x | 0.12x | 0.00x | 0.00x | 0.13x | 0.13x | 0.12x | 1.00x |
| `matmul` | `optimized` | 67.50 us | 73.59 us | 70.10 us | 86.92 us | 355.34 us | 98.75 us | 51.657 ms | 322.355 ms | 91.83 us | 389.70 us | 280.48 us | 67.43 us | 79.93 us | 1.00x | 0.92x | 0.96x | 0.78x | 0.19x | 0.68x | 0.00x | 0.00x | 0.73x | 0.17x | 0.24x | 0.84x |
| `spectral_norm` | `idiomatic` | 6.211 ms | 6.323 ms | 6.403 ms | 6.445 ms | 6.583 ms | 6.343 ms | 1.093 s | 6.591 s | 6.384 ms | 6.492 ms | 6.348 ms | 5.722 ms | 5.740 ms | 0.92x | 0.90x | 0.89x | 0.89x | 0.87x | 0.90x | 0.01x | 0.00x | 0.90x | 0.88x | 0.90x | 1.00x |
| `spectral_norm` | `optimized` | 1.527 ms | 1.527 ms | 1.527 ms | 1.663 ms | 2.208 ms | 1.529 ms | 1.039 s | 2.615 s | 1.526 ms | 1.638 ms | 3.402 ms | 1.566 ms | 1.542 ms | 1.03x | 1.03x | 1.03x | 0.94x | 0.71x | 1.02x | 0.00x | 0.00x | 1.03x | 0.96x | 0.46x | 1.02x |
| `raytrace_spheres` | `idiomatic` | 477.35 us | 522.59 us | 530.41 us | 606.08 us | 717.77 us | 540.01 us | 108.703 ms | 554.156 ms | 521.08 us | 519.53 us | 806.21 us | 524.39 us | 612.17 us | 1.10x | 1.00x | 0.99x | 0.87x | 0.73x | 0.97x | 0.00x | 0.00x | 1.01x | 1.01x | 0.65x | 0.86x |
| `raytrace_spheres` | `optimized` | 138.99 us | 128.75 us | 126.27 us | 188.50 us | 352.64 us | 138.10 us | 62.147 ms | 138.721 ms | 135.29 us | 217.63 us | 302.52 us | 126.95 us | 176.29 us | 0.91x | 0.99x | 1.01x | 0.67x | 0.36x | 0.92x | 0.00x | 0.00x | 0.94x | 0.58x | 0.42x | 0.72x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 693.54 us | 1.078 ms | 1.578 ms | 903.99 us | 1.935 ms | 1.340 ms | 2.197 ms | 649.965 ms | 699.51 us | 1.050 ms | 1.504 ms | 575.91 us | 532.23 us | 0.83x | 0.53x | 0.36x | 0.64x | 0.30x | 0.43x | 0.26x | 0.00x | 0.82x | 0.55x | 0.38x | 1.08x |
| `sieve` | `optimized` | 136.83 us | 135.46 us | 136.60 us | 416.91 us | 337.87 us | 222.33 us | 830.17 us | 64.135 ms | 143.02 us | 200.34 us | 350.18 us | 149.62 us | 160.74 us | 1.09x | 1.10x | 1.10x | 0.36x | 0.44x | 0.67x | 0.18x | 0.00x | 1.05x | 0.75x | 0.43x | 0.93x |
| `sha256` | `idiomatic` | 713.95 us | 715.40 us | 693.89 us | 683.94 us | 922.49 us | 751.41 us | 3.419 ms | 12.430 s | 685.78 us | 736.15 us | 991.14 us | 736.64 us | 875.35 us | 1.03x | 1.03x | 1.06x | 1.08x | 0.80x | 0.98x | 0.22x | 0.00x | 1.07x | 1.00x | 0.74x | 0.84x |
| `sha256` | `optimized` | 626.53 us | 635.54 us | 595.69 us | 619.37 us | 810.59 us | 626.50 us | 1.952 ms | 3.266 s | 613.00 us | 637.20 us | 872.50 us | 628.03 us | 1.226 ms | 1.00x | 0.99x | 1.05x | 1.01x | 0.77x | 1.00x | 0.32x | 0.00x | 1.02x | 0.99x | 0.72x | 0.51x |
| `chacha20` | `idiomatic` | 1.241 ms | 1.215 ms | 1.184 ms | 1.201 ms | 3.278 ms | 1.209 ms | 10.318 ms | 27.700 s | 1.268 ms | 1.212 ms | 5.915 ms | 1.536 ms | 1.451 ms | 1.24x | 1.26x | 1.30x | 1.28x | 0.47x | 1.27x | 0.15x | 0.00x | 1.21x | 1.27x | 0.26x | 1.06x |
| `chacha20` | `optimized` | 251.73 us | 251.01 us | 249.36 us | 184.33 us | 1.355 ms | 254.11 us | 3.636 ms | 7.293 s | 250.68 us | 251.90 us | 1.542 ms | 267.31 us | 313.20 us | 1.06x | 1.06x | 1.07x | 1.45x | 0.20x | 1.05x | 0.07x | 0.00x | 1.07x | 1.06x | 0.17x | 0.85x |
| `fft` | `idiomatic` | 128.91 us | 134.29 us | 132.93 us | 117.78 us | 208.30 us | 149.05 us | 7.941 ms | 88.366 ms | 138.95 us | 152.44 us | 229.17 us | 129.62 us | 135.53 us | 1.01x | 0.97x | 0.98x | 1.10x | 0.62x | 0.87x | 0.02x | 0.00x | 0.93x | 0.85x | 0.57x | 0.96x |
| `fft` | `optimized` | 55.77 us | 53.98 us | 57.39 us | 75.44 us | 113.75 us | 66.86 us | 3.764 ms | 70.341 ms | 59.78 us | 118.34 us | 105.11 us | 57.66 us | 56.66 us | 1.03x | 1.07x | 1.00x | 0.76x | 0.51x | 0.86x | 0.02x | 0.00x | 0.96x | 0.49x | 0.55x | 1.02x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 116.89 us | 58.78 us | 67.28 us | 180.95 us | 146.67 us | 88.67 us | 191.16 us | 82.408 ms | 76.24 us | 86.63 us | 79.99 us | 108.56 us | 108.07 us | 0.93x | 1.85x | 1.61x | 0.60x | 0.74x | 1.22x | 0.57x | 0.00x | 1.42x | 1.25x | 1.36x | 1.00x |
| `json_parse` | `optimized` | 54.05 us | 52.03 us | 50.35 us | 49.30 us | 100.87 us | 56.85 us | 148.72 us | 27.140 ms | 52.55 us | 55.21 us | 58.85 us | 78.56 us | 69.97 us | 1.45x | 1.51x | 1.56x | 1.59x | 0.78x | 1.38x | 0.53x | 0.00x | 1.49x | 1.42x | 1.33x | 1.12x |
| `csv_parse` | `idiomatic` | 404.11 us | 455.50 us | 440.27 us | 455.94 us | 687.73 us | 611.26 us | 767.15 us | 312.410 ms | 458.81 us | 556.38 us | 764.25 us | 367.04 us | 430.51 us | 0.91x | 0.81x | 0.83x | 0.81x | 0.53x | 0.60x | 0.48x | 0.00x | 0.80x | 0.66x | 0.48x | 0.85x |
| `csv_parse` | `optimized` | 217.95 us | 212.77 us | 264.22 us | 377.97 us | 458.98 us | 254.67 us | 711.32 us | 153.131 ms | 206.11 us | 231.99 us | 460.65 us | 248.85 us | 216.06 us | 1.14x | 1.17x | 0.94x | 0.66x | 0.54x | 0.98x | 0.35x | 0.00x | 1.21x | 1.07x | 0.54x | 1.15x |
| `base64` | `idiomatic` | 219.00 us | 274.55 us | 214.50 us | 245.88 us | 451.47 us | 290.84 us | 461.77 us | 381.637 ms | 220.06 us | 297.73 us | 394.11 us | 284.02 us | 207.60 us | 1.30x | 1.03x | 1.32x | 1.16x | 0.63x | 0.98x | 0.62x | 0.00x | 1.29x | 0.95x | 0.72x | 1.37x |
| `base64` | `optimized` | 197.19 us | 196.87 us | 191.82 us | 181.49 us | 352.77 us | 213.35 us | 307.42 us | 301.684 ms | 187.62 us | 210.82 us | 324.36 us | 132.02 us | 194.42 us | 0.67x | 0.67x | 0.69x | 0.73x | 0.37x | 0.62x | 0.43x | 0.00x | 0.70x | 0.63x | 0.41x | 0.68x |
| `lz_compress` | `idiomatic` | 189.24 us | 248.58 us | 198.79 us | 265.05 us | 465.96 us | 278.22 us | 476.36 us | 206.411 ms | 186.15 us | 241.25 us | 351.07 us | 260.40 us | 463.36 us | 1.38x | 1.05x | 1.31x | 0.98x | 0.56x | 0.94x | 0.55x | 0.00x | 1.40x | 1.08x | 0.74x | 0.56x |
| `lz_compress` | `optimized` | 169.31 us | 167.08 us | 168.36 us | 265.98 us | 360.53 us | 178.55 us | 213.79 us | 197.903 ms | 164.00 us | 175.70 us | 318.06 us | 187.57 us | 349.80 us | 1.11x | 1.12x | 1.11x | 0.71x | 0.52x | 1.05x | 0.88x | 0.00x | 1.14x | 1.07x | 0.59x | 0.54x |
| `expr_eval` | `idiomatic` | 252.47 us | 288.15 us | 236.22 us | 324.93 us | 732.53 us | 343.35 us | 548.42 us | 271.178 ms | 237.10 us | 348.70 us | 448.50 us | 355.06 us | 380.00 us | 1.41x | 1.23x | 1.50x | 1.09x | 0.48x | 1.03x | 0.65x | 0.00x | 1.50x | 1.02x | 0.79x | 0.93x |
| `expr_eval` | `optimized` | 198.76 us | 239.34 us | 212.22 us | 247.04 us | 415.89 us | 270.10 us | 485.36 us | 124.267 ms | 243.62 us | 232.57 us | 343.48 us | 244.23 us | 316.96 us | 1.23x | 1.02x | 1.15x | 0.99x | 0.59x | 0.90x | 0.50x | 0.00x | 1.00x | 1.05x | 0.71x | 0.77x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 46.891 ms | 11.230 ms | 40.329 ms | 16.043 ms | 54.177 ms | 8.013 ms | 61.080 ms | 9.543 s | 45.526 ms | 56.033 ms | 30.425 ms | 16.199 ms | 47.574 ms | 0.35x | 1.44x | 0.40x | 1.01x | 0.30x | 2.02x | 0.27x | 0.00x | 0.36x | 0.29x | 0.53x | 0.34x |
| `sort_u64` | `optimized` | 10.532 ms | 14.430 ms | 11.217 ms | 9.456 ms | 16.499 ms | 11.033 ms | 19.641 ms | 4.384 s | 9.368 ms | 14.646 ms | 14.202 ms | 10.305 ms | 12.072 ms | 0.98x | 0.71x | 0.92x | 1.09x | 0.62x | 0.93x | 0.52x | 0.00x | 1.10x | 0.70x | 0.73x | 0.85x |
| `sort_u32` | `idiomatic` | 46.352 ms | 11.181 ms | 36.834 ms | 15.091 ms | 53.872 ms | 6.856 ms | 64.516 ms | 4.077 s | 45.517 ms | 55.989 ms | 29.455 ms | 15.317 ms | 48.209 ms | 0.33x | 1.37x | 0.42x | 1.01x | 0.28x | 2.23x | 0.24x | 0.00x | 0.34x | 0.27x | 0.52x | 0.32x |
| `sort_u32` | `optimized` | 3.237 ms | 3.227 ms | 3.254 ms | 3.305 ms | 7.149 ms | 3.528 ms | 9.864 ms | 5.021 s | 3.398 ms | 4.066 ms | 6.477 ms | 4.009 ms | 4.879 ms | 1.24x | 1.24x | 1.23x | 1.21x | 0.56x | 1.14x | 0.41x | 0.00x | 1.18x | 0.99x | 0.62x | 0.82x |
| `binary_search` | `idiomatic` | 10.155 ms | 10.378 ms | 10.470 ms | 10.151 ms | 15.188 ms | 10.503 ms | 11.121 ms | 7.202 s | 10.289 ms | 10.273 ms | 14.701 ms | 10.501 ms | 10.903 ms | 1.03x | 1.01x | 1.00x | 1.03x | 0.69x | 1.00x | 0.94x | 0.00x | 1.02x | 1.02x | 0.71x | 0.96x |
| `binary_search` | `optimized` | 3.990 ms | 3.966 ms | 4.064 ms | 9.976 ms | 5.505 ms | 10.083 ms | 11.238 ms | 1.273 s | 9.915 ms | 4.936 ms | 7.013 ms | 4.010 ms | 4.062 ms | 1.01x | 1.01x | 0.99x | 0.40x | 0.73x | 0.40x | 0.36x | 0.00x | 0.40x | 0.81x | 0.57x | 0.99x |
| `string_search` | `idiomatic` | 2.788 ms | 3.906 ms | 2.612 ms | 2.196 ms | 6.739 ms | 3.071 ms | 6.481 ms | 860.492 ms | 2.427 ms | 3.759 ms | 4.334 ms | 1.367 ms | 7.772 ms | 0.49x | 0.35x | 0.52x | 0.62x | 0.20x | 0.45x | 0.21x | 0.00x | 0.56x | 0.36x | 0.32x | 0.18x |
| `string_search` | `optimized` | 240.65 us | 254.42 us | 249.65 us | 4.232 ms | 2.366 ms | 334.32 us | 5.940 ms | 339.456 ms | 230.47 us | 502.06 us | 693.52 us | 137.26 us | 415.50 us | 0.57x | 0.54x | 0.55x | 0.03x | 0.06x | 0.41x | 0.02x | 0.00x | 0.60x | 0.27x | 0.20x | 0.33x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 492.22 us | 697.49 us | 846.53 us | 828.57 us | 1.102 ms | 525.61 us | 1.493 ms | 177.859 ms | 505.59 us | 769.55 us | 838.00 us | 768.45 us | 894.97 us | 1.56x | 1.10x | 0.91x | 0.93x | 0.70x | 1.46x | 0.51x | 0.00x | 1.52x | 1.00x | 0.92x | 0.86x |
| `dijkstra` | `optimized` | 362.87 us | 360.66 us | 361.81 us | 391.44 us | 925.85 us | 431.09 us | 1.037 ms | 79.647 ms | 360.25 us | 399.30 us | 667.81 us | 362.85 us | 410.79 us | 1.00x | 1.01x | 1.00x | 0.93x | 0.39x | 0.84x | 0.35x | 0.00x | 1.01x | 0.91x | 0.54x | 0.88x |
| `kruskal_mst` | `idiomatic` | 2.386 ms | 679.29 us | 2.399 ms | 944.17 us | 4.041 ms | 2.149 ms | 3.427 ms | 249.819 ms | 2.324 ms | 2.898 ms | 1.813 ms | 1.047 ms | 2.478 ms | 0.44x | 1.54x | 0.44x | 1.11x | 0.26x | 0.49x | 0.31x | 0.00x | 0.45x | 0.36x | 0.58x | 0.42x |
| `kruskal_mst` | `optimized` | 196.33 us | 195.38 us | 199.56 us | 207.54 us | 732.92 us | 248.64 us | 535.89 us | 117.006 ms | 193.63 us | 259.44 us | 344.19 us | 218.10 us | 261.91 us | 1.11x | 1.12x | 1.09x | 1.05x | 0.30x | 0.88x | 0.41x | 0.00x | 1.13x | 0.84x | 0.63x | 0.83x |
| `graph_scc_bfs` | `idiomatic` | 256.34 us | 356.22 us | 468.10 us | 373.99 us | 772.34 us | 376.60 us | 1.122 ms | 97.747 ms | 246.66 us | 410.56 us | 511.15 us | 566.00 us | 477.53 us | 2.21x | 1.59x | 1.21x | 1.51x | 0.73x | 1.50x | 0.50x | 0.01x | 2.29x | 1.38x | 1.11x | 1.19x |
| `graph_scc_bfs` | `optimized` | 108.89 us | 162.98 us | 99.13 us | 115.64 us | 433.13 us | 208.52 us | 472.34 us | 39.935 ms | 108.51 us | 171.83 us | 331.24 us | 116.92 us | 247.83 us | 1.07x | 0.72x | 1.18x | 1.01x | 0.27x | 0.56x | 0.25x | 0.00x | 1.08x | 0.68x | 0.35x | 0.47x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.262 ms | 1.806 ms | 4.466 ms | 2.243 ms | 5.534 ms | 1.376 ms | 4.113 ms | 577.771 ms | 2.204 ms | 3.762 ms | 2.445 ms | 2.684 ms | 3.152 ms | 0.82x | 1.49x | 0.60x | 1.20x | 0.49x | 1.95x | 0.65x | 0.00x | 1.22x | 0.71x | 1.10x | 0.85x |
| `hashmap_u64` | `optimized` | 1.044 ms | 1.050 ms | 1.045 ms | 1.059 ms | 3.036 ms | 1.244 ms | 1.617 ms | 376.653 ms | 1.054 ms | 1.269 ms | 1.300 ms | 1.105 ms | 1.238 ms | 1.06x | 1.05x | 1.06x | 1.04x | 0.36x | 0.89x | 0.68x | 0.00x | 1.05x | 0.87x | 0.85x | 0.89x |
| `hashmap_str` | `idiomatic` | 374.26 us | 1.642 ms | 323.41 us | 278.39 us | 2.054 ms | 451.36 us | 1.375 ms | 680.036 ms | 429.60 us | 933.80 us | 644.57 us | 446.74 us | 614.83 us | 1.19x | 0.27x | 1.38x | 1.60x | 0.22x | 0.99x | 0.32x | 0.00x | 1.04x | 0.48x | 0.69x | 0.73x |
| `hashmap_str` | `optimized` | 164.87 us | 157.89 us | 145.58 us | 162.58 us | 339.84 us | 161.28 us | 293.55 us | 376.367 ms | 149.01 us | 136.28 us | 212.99 us | 154.18 us | 168.10 us | 0.94x | 0.98x | 1.06x | 0.95x | 0.45x | 0.96x | 0.53x | 0.00x | 1.03x | 1.13x | 0.72x | 0.92x |
| `btree_ordered` | `stdlib` | 4.162 ms | 3.568 ms | 4.338 ms | 4.056 ms | 8.444 ms | 4.746 ms | 6.887 ms | 1.151 s | 4.836 ms | 2.818 ms | 5.313 ms | 3.967 ms | 4.657 ms | 0.95x | 1.11x | 0.91x | 0.98x | 0.47x | 0.84x | 0.58x | 0.00x | 0.82x | 1.41x | 0.75x | 0.85x |
| `bitset_ops` | `idiomatic` | 736.00 us | 762.57 us | 2.125 ms | 728.43 us | 4.613 ms | 758.10 us | 4.070 ms | 2.269 s | 737.37 us | 756.59 us | 2.936 ms | 538.70 us | 570.40 us | 0.73x | 0.71x | 0.25x | 0.74x | 0.12x | 0.71x | 0.13x | 0.00x | 0.73x | 0.71x | 0.18x | 0.94x |
| `bitset_ops` | `optimized` | 563.46 us | 564.86 us | 563.68 us | 566.03 us | 601.08 us | 421.68 us | 680.32 us | 347.794 ms | 567.67 us | 578.07 us | 566.86 us | 454.01 us | 567.02 us | 0.81x | 0.80x | 0.81x | 0.80x | 0.76x | 1.08x | 0.67x | 0.00x | 0.80x | 0.79x | 0.80x | 0.80x |
| `lru_cache` | `stdlib` | 598.31 us | 669.05 us | 2.631 ms | 944.21 us | 998.94 us | 865.76 us | 1.208 ms | 281.671 ms | 663.55 us | 748.26 us | 1.577 ms | 1.260 ms | 844.61 us | 2.11x | 1.88x | 0.48x | 1.33x | 1.26x | 1.46x | 1.04x | 0.00x | 1.90x | 1.68x | 0.80x | 1.49x |
| `fenwick_tree` | `stdlib` | 3.640 ms | 2.563 ms | 3.727 ms | 2.843 ms | 2.871 ms | 2.802 ms | 2.838 ms | 1.006 s | 3.639 ms | 2.123 ms | 2.382 ms | 2.706 ms | 2.523 ms | 0.74x | 1.06x | 0.73x | 0.95x | 0.94x | 0.97x | 0.95x | 0.00x | 0.74x | 1.27x | 1.14x | 1.07x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.51 us | 341.28 us | 231.45 us | 102.76 us | 398.91 us | 109.94 us | 25.957 ms | 191.459 ms | 108.89 us | 111.32 us | 813.86 us | 154.30 us | 165.78 us | 1.45x | 0.45x | 0.67x | 1.50x | 0.39x | 1.40x | 0.01x | 0.00x | 1.42x | 1.39x | 0.19x | 0.93x |
| `lu_solve` | `optimized` | 86.37 us | 79.53 us | 68.87 us | 85.62 us | 294.88 us | 83.75 us | 23.759 ms | 166.284 ms | 86.06 us | 95.53 us | 352.25 us | 93.65 us | 98.02 us | 1.08x | 1.18x | 1.36x | 1.09x | 0.32x | 1.12x | 0.00x | 0.00x | 1.09x | 0.98x | 0.27x | 0.96x |
| `conv2d_blur` | `idiomatic` | 262.99 us | 262.30 us | 843.13 us | 149.29 us | 1.992 ms | 154.35 us | 2.955 ms | 1.096 s | 254.26 us | 1.528 ms | 2.186 ms | 172.45 us | 178.59 us | 0.66x | 0.66x | 0.20x | 1.16x | 0.09x | 1.12x | 0.06x | 0.00x | 0.68x | 0.11x | 0.08x | 0.97x |
| `conv2d_blur` | `optimized` | 112.43 us | 104.11 us | 109.79 us | 91.43 us | 421.37 us | 150.45 us | 1.905 ms | 556.503 ms | 109.28 us | 169.31 us | 710.62 us | 95.18 us | 131.86 us | 0.85x | 0.91x | 0.87x | 1.04x | 0.23x | 0.63x | 0.05x | 0.00x | 0.87x | 0.56x | 0.13x | 0.72x |
| `prefix_hist` | `idiomatic` | 122.64 us | 136.10 us | 706.61 us | 135.42 us | 789.47 us | 136.60 us | 1.091 ms | 278.401 ms | 135.92 us | 135.89 us | 210.72 us | 96.62 us | 176.98 us | 0.79x | 0.71x | 0.14x | 0.71x | 0.12x | 0.71x | 0.09x | 0.00x | 0.71x | 0.71x | 0.46x | 0.55x |
| `prefix_hist` | `optimized` | 95.22 us | 94.64 us | 102.48 us | 88.24 us | 242.31 us | 128.35 us | 333.43 us | 133.132 ms | 104.95 us | 118.41 us | 200.19 us | 119.38 us | 128.36 us | 1.25x | 1.26x | 1.16x | 1.35x | 0.49x | 0.93x | 0.36x | 0.00x | 1.14x | 1.01x | 0.60x | 0.93x |
| `monte_carlo_pi` | `idiomatic` | 3.797 ms | 3.143 ms | 3.140 ms | 3.140 ms | 8.972 ms | 3.155 ms | 179.067 ms | 7.122 s | 3.143 ms | 3.151 ms | 5.419 ms | 1.212 ms | 4.278 ms | 0.32x | 0.39x | 0.39x | 0.39x | 0.14x | 0.38x | 0.01x | 0.00x | 0.39x | 0.38x | 0.22x | 0.28x |
| `monte_carlo_pi` | `optimized` | 1.335 ms | 1.336 ms | 1.341 ms | 805.45 us | 2.707 ms | 1.205 ms | 6.003 ms | 6.463 s | 1.278 ms | 1.340 ms | 2.700 ms | 1.047 ms | 1.568 ms | 0.78x | 0.78x | 0.78x | 1.30x | 0.39x | 0.87x | 0.17x | 0.00x | 0.82x | 0.78x | 0.39x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.758 ms | 1.759 ms | 1.760 ms | 1.760 ms | 1.988 ms | 1.769 ms | 2.000 ms | 1.089 s | 1.759 ms | 1.759 ms | 1.852 ms | 1.763 ms | 1.772 ms | 1.00x | 1.00x | 1.00x | 1.00x | 0.89x | 1.00x | 0.88x | 0.00x | 1.00x | 1.00x | 0.95x | 0.99x |
| `crc32` | `optimized` | 318.10 us | 491.88 us | 310.66 us | 439.62 us | 411.32 us | 327.38 us | 624.69 us | 530.001 ms | 317.60 us | 297.02 us | 363.51 us | 323.21 us | 359.64 us | 1.02x | 0.66x | 1.04x | 0.74x | 0.79x | 0.99x | 0.52x | 0.00x | 1.02x | 1.09x | 0.89x | 0.90x |
| `xxhash64` | `idiomatic` | 56.33 us | 231.01 us | 56.20 us | 56.02 us | 394.73 us | 236.02 us | 645.65 us | 1.288 s | 56.35 us | 290.17 us | 343.42 us | 56.07 us | 56.95 us | 1.00x | 0.24x | 1.00x | 1.00x | 0.14x | 0.24x | 0.09x | 0.00x | 1.00x | 0.19x | 0.16x | 0.98x |
| `xxhash64` | `optimized` | 56.34 us | 56.64 us | 56.28 us | 56.08 us | 94.80 us | 71.88 us | 108.16 us | 667.526 ms | 56.31 us | 77.22 us | 60.95 us | 56.59 us | 57.01 us | 1.00x | 1.00x | 1.01x | 1.01x | 0.60x | 0.79x | 0.52x | 0.00x | 1.00x | 0.73x | 0.93x | 0.99x |
| `varint_codec` | `idiomatic` | 1.076 ms | 1.269 ms | 1.117 ms | 1.231 ms | 1.884 ms | 1.256 ms | 1.482 ms | 823.143 ms | 1.075 ms | 1.092 ms | 1.557 ms | 1.256 ms | 1.199 ms | 1.17x | 0.99x | 1.12x | 1.02x | 0.67x | 1.00x | 0.85x | 0.00x | 1.17x | 1.15x | 0.81x | 1.05x |
| `varint_codec` | `optimized` | 842.63 us | 847.92 us | 855.64 us | 771.53 us | 1.490 ms | 862.50 us | 1.355 ms | 422.422 ms | 809.67 us | 864.56 us | 1.320 ms | 897.01 us | 818.34 us | 1.06x | 1.06x | 1.05x | 1.16x | 0.60x | 1.04x | 0.66x | 0.00x | 1.11x | 1.04x | 0.68x | 1.10x |
| `utf8_count` | `idiomatic` | 159.22 us | 184.14 us | 179.38 us | 161.78 us | 452.93 us | 179.41 us | 335.26 us | 109.929 ms | 217.63 us | 218.99 us | 245.04 us | 153.53 us | 147.48 us | 0.96x | 0.83x | 0.86x | 0.95x | 0.34x | 0.86x | 0.46x | 0.00x | 0.71x | 0.70x | 0.63x | 1.04x |
| `utf8_count` | `optimized` | 23.11 us | 22.22 us | 22.87 us | 52.44 us | 109.93 us | 26.34 us | 203.75 us | 80.566 ms | 23.83 us | 26.62 us | 49.23 us | 25.08 us | 26.98 us | 1.09x | 1.13x | 1.10x | 0.48x | 0.23x | 0.95x | 0.12x | 0.00x | 1.05x | 0.94x | 0.51x | 0.93x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 281.04 us | 294.06 us | 309.31 us | 214.73 us | 781.04 us | 353.02 us | 627.85 us | 165.791 ms | 211.50 us | 432.23 us | 551.85 us | 51.63 us | 49.81 us | 0.18x | 0.18x | 0.17x | 0.24x | 0.07x | 0.15x | 0.08x | 0.00x | 0.24x | 0.12x | 0.09x | 1.04x |
| `knapsack_dp` | `optimized` | 41.74 us | 41.66 us | 40.64 us | 158.24 us | 532.06 us | 53.18 us | 449.15 us | 126.454 ms | 37.40 us | 59.90 us | 147.00 us | 44.33 us | 41.45 us | 1.06x | 1.06x | 1.09x | 0.28x | 0.08x | 0.83x | 0.10x | 0.00x | 1.19x | 0.74x | 0.30x | 1.07x |
| `edit_distance` | `idiomatic` | 550.27 us | 546.88 us | 518.73 us | 542.81 us | 432.79 us | 589.21 us | 1.158 ms | 233.207 ms | 541.50 us | 551.05 us | 335.83 us | 287.35 us | 286.04 us | 0.52x | 0.53x | 0.55x | 0.53x | 0.66x | 0.49x | 0.25x | 0.00x | 0.53x | 0.52x | 0.86x | 1.00x |
| `edit_distance` | `optimized` | 12.06 us | 11.79 us | 12.26 us | 12.20 us | 15.57 us | 12.31 us | 18.05 us | 17.643 ms | 12.16 us | 12.27 us | 14.22 us | 13.21 us | 13.27 us | 1.10x | 1.12x | 1.08x | 1.08x | 0.85x | 1.07x | 0.73x | 0.00x | 1.09x | 1.08x | 0.93x | 1.00x |
| `nqueens_bt` | `idiomatic` | 26.361 ms | 28.205 ms | 27.701 ms | 27.083 ms | 41.584 ms | 27.540 ms | 40.420 ms | 6.756 s | 26.706 ms | 27.271 ms | 28.631 ms | 35.292 ms | 36.282 ms | 1.34x | 1.25x | 1.27x | 1.30x | 0.85x | 1.28x | 0.87x | 0.01x | 1.32x | 1.29x | 1.23x | 0.97x |
| `nqueens_bt` | `optimized` | 1.701 ms | 1.701 ms | 1.898 ms | 2.0 ns | 1.838 ms | 1.823 ms | 2.553 ms | 1.348 s | 1.893 ms | 1.726 ms | 1.997 ms | 2.052 ms | 2.062 ms | 1.21x | 1.21x | 1.08x | 1026000.00x | 1.12x | 1.13x | 0.80x | 0.00x | 1.08x | 1.19x | 1.03x | 1.00x |
| `astar_grid` | `idiomatic` | 1.476 ms | 1.055 ms | 1.641 ms | 1.614 ms | 1.846 ms | 1.502 ms | 5.010 ms | 551.754 ms | 1.745 ms | 1.664 ms | 1.760 ms | 1.463 ms | 2.040 ms | 0.99x | 1.39x | 0.89x | 0.91x | 0.79x | 0.97x | 0.29x | 0.00x | 0.84x | 0.88x | 0.83x | 0.72x |
| `astar_grid` | `optimized` | 890.95 us | 860.70 us | 834.92 us | 976.78 us | 1.912 ms | 972.81 us | 2.026 ms | 291.959 ms | 899.55 us | 1.005 ms | 1.576 ms | 1.014 ms | 976.08 us | 1.14x | 1.18x | 1.21x | 1.04x | 0.53x | 1.04x | 0.50x | 0.00x | 1.13x | 1.01x | 0.64x | 1.04x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.363 ms | 2.483 ms | 2.293 ms | 2.311 ms | 4.024 ms | 2.356 ms | 3.157 ms | 1.527 s | 2.564 ms | 2.817 ms | 3.044 ms | 2.623 ms | 2.709 ms | 1.11x | 1.06x | 1.14x | 1.14x | 0.65x | 1.11x | 0.83x | 0.00x | 1.02x | 0.93x | 0.86x | 0.97x |
| `huffman_codec` | `optimized` | 381.77 us | 426.16 us | 414.18 us | 421.40 us | 591.19 us | 455.44 us | 675.47 us | 519.491 ms | 411.25 us | 464.07 us | 487.27 us | 389.07 us | 509.36 us | 1.02x | 0.91x | 0.94x | 0.92x | 0.66x | 0.85x | 0.58x | 0.00x | 0.95x | 0.84x | 0.80x | 0.76x |
| `hex_codec` | `idiomatic` | 3.219 ms | 3.652 ms | 3.503 ms | 292.48 us | 4.752 ms | 348.08 us | 4.676 ms | 3.388 s | 3.309 ms | 3.362 ms | 4.342 ms | 1.759 ms | 215.78 us | 0.55x | 0.48x | 0.50x | 6.01x | 0.37x | 5.05x | 0.38x | 0.00x | 0.53x | 0.52x | 0.41x | 8.15x |
| `hex_codec` | `optimized` | 394.95 us | 410.09 us | 454.39 us | 390.83 us | 1.253 ms | 400.58 us | 1.087 ms | 1.573 s | 419.56 us | 659.22 us | 690.16 us | 157.19 us | 234.01 us | 0.40x | 0.38x | 0.35x | 0.40x | 0.13x | 0.39x | 0.14x | 0.00x | 0.37x | 0.24x | 0.23x | 0.67x |
| `glob_match` | `idiomatic` | 81.254 ms | 115.389 ms | 66.026 ms | 97.960 ms | 155.246 ms | 109.387 ms | 123.861 ms | 38.873 s | 65.514 ms | 77.820 ms | 112.881 ms | 36.583 ms | 32.577 ms | 0.45x | 0.32x | 0.55x | 0.37x | 0.24x | 0.33x | 0.30x | 0.00x | 0.56x | 0.47x | 0.32x | 1.12x |
| `glob_match` | `optimized` | 1.505 ms | 1.139 ms | 1.369 ms | 1.365 ms | 2.584 ms | 1.429 ms | 1.990 ms | 920.255 ms | 1.300 ms | 1.784 ms | 1.566 ms | 1.556 ms | 1.555 ms | 1.03x | 1.37x | 1.14x | 1.14x | 0.60x | 1.09x | 0.78x | 0.00x | 1.20x | 0.87x | 0.99x | 1.00x |
| `ip_cidr_match` | `idiomatic` | 3.068 ms | 3.363 ms | 3.380 ms | 4.697 ms | 6.477 ms | 4.864 ms | 6.498 ms | 1.815 s | 3.399 ms | 5.246 ms | 5.684 ms | 3.673 ms | 3.616 ms | 1.20x | 1.09x | 1.09x | 0.78x | 0.57x | 0.76x | 0.57x | 0.00x | 1.08x | 0.70x | 0.65x | 1.02x |
| `ip_cidr_match` | `optimized` | 105.31 us | 109.67 us | 106.18 us | 106.61 us | 298.60 us | 266.66 us | 371.19 us | 201.107 ms | 100.89 us | 215.82 us | 259.04 us | 194.91 us | 133.09 us | 1.85x | 1.78x | 1.84x | 1.83x | 0.65x | 0.73x | 0.53x | 0.00x | 1.93x | 0.90x | 0.75x | 1.46x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.381 ms | 1.456 ms | 3.339 ms | 1.743 ms | 4.682 ms | 3.587 ms | 4.406 ms | 1.414 s | 3.243 ms | 4.124 ms | 3.708 ms | 1.834 ms | 3.397 ms | 0.54x | 1.26x | 0.55x | 1.05x | 0.39x | 0.51x | 0.42x | 0.00x | 0.57x | 0.44x | 0.49x | 0.54x |
| `convex_hull` | `optimized` | 209.87 us | 205.57 us | 239.83 us | 222.30 us | 298.97 us | 216.08 us | 276.34 us | 187.499 ms | 211.84 us | 195.07 us | 254.25 us | 51.10 us | 262.95 us | 0.24x | 0.25x | 0.21x | 0.23x | 0.17x | 0.24x | 0.18x | 0.00x | 0.24x | 0.26x | 0.20x | 0.19x |
| `aabb_broadphase` | `idiomatic` | 1.569 ms | 2.170 ms | 1.790 ms | 1.439 ms | 2.524 ms | 2.396 ms | 5.133 ms | 804.509 ms | 1.462 ms | 1.876 ms | 2.468 ms | 273.18 us | 4.999 ms | 0.17x | 0.13x | 0.15x | 0.19x | 0.11x | 0.11x | 0.05x | 0.00x | 0.19x | 0.15x | 0.11x | 0.05x |
| `aabb_broadphase` | `optimized` | 17.31 us | 20.48 us | 19.87 us | 20.01 us | 28.28 us | 18.88 us | 40.07 us | 25.095 ms | 18.05 us | 25.06 us | 30.04 us | 18.91 us | 25.01 us | 1.09x | 0.92x | 0.95x | 0.95x | 0.67x | 1.00x | 0.47x | 0.00x | 1.05x | 0.75x | 0.63x | 0.76x |
| `kdtree_nn` | `idiomatic` | 29.835 ms | 33.960 ms | 29.287 ms | 29.337 ms | 49.351 ms | 30.798 ms | 50.932 ms | 12.360 s | 29.628 ms | 36.480 ms | 36.570 ms | 36.621 ms | 33.814 ms | 1.23x | 1.08x | 1.25x | 1.25x | 0.74x | 1.19x | 0.72x | 0.00x | 1.24x | 1.00x | 1.00x | 1.08x |
| `kdtree_nn` | `optimized` | 1.528 ms | 1.459 ms | 1.553 ms | 1.582 ms | 2.565 ms | 1.370 ms | 2.541 ms | 668.761 ms | 1.553 ms | 1.404 ms | 1.538 ms | 1.466 ms | 1.512 ms | 0.96x | 1.00x | 0.94x | 0.93x | 0.57x | 1.07x | 0.58x | 0.00x | 0.94x | 1.04x | 0.95x | 0.97x |
| `triangle_raster` | `idiomatic` | 1.003 ms | 1.643 ms | 1.712 ms | 1.652 ms | 5.410 ms | 1.756 ms | 6.152 ms | 3.011 s | 992.32 us | 2.114 ms | 7.949 ms | 1.008 ms | 1.005 ms | 1.00x | 0.61x | 0.59x | 0.61x | 0.19x | 0.57x | 0.16x | 0.00x | 1.02x | 0.48x | 0.13x | 1.00x |
| `triangle_raster` | `optimized` | 334.78 us | 308.89 us | 305.26 us | 732.34 us | 1.258 ms | 344.88 us | 2.427 ms | 350.109 ms | 302.55 us | 358.10 us | 736.75 us | 331.74 us | 362.55 us | 0.99x | 1.07x | 1.09x | 0.45x | 0.26x | 0.96x | 0.14x | 0.00x | 1.10x | 0.93x | 0.45x | 0.92x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.004 ms | 1.068 ms | 1.002 ms | 999.70 us | 1.845 ms | 1.157 ms | 4.261 ms | 7.724 s | 1.002 ms | 1.067 ms | 2.264 ms | 1.133 ms | 1.261 ms | 1.13x | 1.06x | 1.13x | 1.13x | 0.61x | 0.98x | 0.27x | 0.00x | 1.13x | 1.06x | 0.50x | 0.90x |
| `bigint_mul` | `optimized` | 352.43 us | 348.72 us | 312.60 us | 349.47 us | 987.43 us | 766.16 us | 1.834 ms | 4.728 s | 349.14 us | 732.49 us | 838.86 us | 290.48 us | 291.17 us | 0.82x | 0.83x | 0.93x | 0.83x | 0.29x | 0.38x | 0.16x | 0.00x | 0.83x | 0.40x | 0.35x | 1.00x |
| `game_of_life` | `idiomatic` | 13.329 ms | 26.536 ms | 17.345 ms | 9.869 ms | 24.151 ms | 13.811 ms | 42.628 ms | 11.616 s | 16.260 ms | 27.913 ms | 27.717 ms | 14.515 ms | 574.40 us | 1.09x | 0.55x | 0.84x | 1.47x | 0.60x | 1.05x | 0.34x | 0.00x | 0.89x | 0.52x | 0.52x | 25.27x |
| `game_of_life` | `optimized` | 99.27 us | 93.97 us | 95.26 us | 140.79 us | 356.00 us | 93.87 us | 827.33 us | 1.756 s | 123.86 us | 97.08 us | 367.02 us | 55.67 us | 56.45 us | 0.56x | 0.59x | 0.58x | 0.40x | 0.16x | 0.59x | 0.07x | 0.00x | 0.45x | 0.57x | 0.15x | 0.99x |
| `sparse_spmv` | `idiomatic` | 1.664 ms | 2.784 ms | 1.876 ms | 2.490 ms | 6.238 ms | 2.444 ms | 191.323 ms | 2.921 s | 1.709 ms | 2.936 ms | 4.662 ms | 2.552 ms | 2.144 ms | 1.53x | 0.92x | 1.36x | 1.02x | 0.41x | 1.04x | 0.01x | 0.00x | 1.49x | 0.87x | 0.55x | 1.19x |
| `sparse_spmv` | `optimized` | 548.94 us | 547.61 us | 545.49 us | 717.22 us | 2.794 ms | 921.41 us | 173.431 ms | 1.635 s | 600.31 us | 1.174 ms | 1.130 ms | 573.81 us | 693.16 us | 1.05x | 1.05x | 1.05x | 0.80x | 0.21x | 0.62x | 0.00x | 0.00x | 0.96x | 0.49x | 0.51x | 0.83x |
| `bloom_filter` | `idiomatic` | 1.246 ms | 1.275 ms | 1.206 ms | 1.279 ms | 2.382 ms | 1.394 ms | 2.245 ms | 4.374 s | 1.283 ms | 1.272 ms | 1.770 ms | 639.95 us | 663.72 us | 0.51x | 0.50x | 0.53x | 0.50x | 0.27x | 0.46x | 0.29x | 0.00x | 0.50x | 0.50x | 0.36x | 0.96x |
| `bloom_filter` | `optimized` | 562.81 us | 556.45 us | 675.89 us | 563.71 us | 888.03 us | 644.28 us | 1.446 ms | 1.476 s | 560.96 us | 789.19 us | 1.051 ms | 649.32 us | 791.27 us | 1.15x | 1.17x | 0.96x | 1.15x | 0.73x | 1.01x | 0.45x | 0.00x | 1.16x | 0.82x | 0.62x | 0.82x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 826.98 us | 800.41 us | 993.88 us | 852.05 us | 1.653 ms | 797.20 us | 1.383 ms | 192.444 ms | 770.81 us | 833.37 us | 1.111 ms | 1.007 ms | 1.014 ms | 1.22x | 1.26x | 1.01x | 1.18x | 0.61x | 1.26x | 0.73x | 0.01x | 1.31x | 1.21x | 0.91x | 0.99x |
| `aho_corasick` | `optimized` | 329.90 us | 329.97 us | 309.75 us | 351.57 us | 643.35 us | 316.10 us | 489.46 us | 64.455 ms | 331.65 us | 355.78 us | 354.48 us | 355.18 us | 417.44 us | 1.08x | 1.08x | 1.15x | 1.01x | 0.55x | 1.12x | 0.73x | 0.01x | 1.07x | 1.00x | 1.00x | 0.85x |
| `suffix_array` | `idiomatic` | 520.38 us | 644.53 us | 655.84 us | 587.81 us | 1.143 ms | 548.98 us | 1.918 ms | 336.568 ms | 525.28 us | 656.57 us | 1.184 ms | 826.64 us | 772.45 us | 1.59x | 1.28x | 1.26x | 1.41x | 0.72x | 1.51x | 0.43x | 0.00x | 1.57x | 1.26x | 0.70x | 1.07x |
| `suffix_array` | `optimized` | 416.08 us | 410.47 us | 418.85 us | 406.25 us | 1.054 ms | 451.23 us | 1.124 ms | 210.429 ms | 414.67 us | 642.96 us | 639.40 us | 507.65 us | 551.86 us | 1.22x | 1.24x | 1.21x | 1.25x | 0.48x | 1.13x | 0.45x | 0.00x | 1.22x | 0.79x | 0.79x | 0.92x |
| `regex_nfa` | `idiomatic` | 3.298 ms | 3.526 ms | 2.418 ms | 2.725 ms | 6.774 ms | 2.509 ms | 5.358 ms | 967.287 ms | 2.303 ms | 3.488 ms | 3.295 ms | 5.717 ms | 3.176 ms | 1.73x | 1.62x | 2.36x | 2.10x | 0.84x | 2.28x | 1.07x | 0.01x | 2.48x | 1.64x | 1.74x | 1.80x |
| `regex_nfa` | `optimized` | 511.56 us | 502.61 us | 492.30 us | 508.26 us | 596.50 us | 515.90 us | 646.06 us | 416.051 ms | 502.38 us | 542.83 us | 540.46 us | 507.89 us | 486.18 us | 0.99x | 1.01x | 1.03x | 1.00x | 0.85x | 0.98x | 0.79x | 0.00x | 1.01x | 0.94x | 0.94x | 1.04x |
| `sat_dpll` | `idiomatic` | 5.739 ms | 5.587 ms | 5.787 ms | 5.085 ms | 8.674 ms | 6.311 ms | 10.852 ms | 1.280 s | 6.161 ms | 5.227 ms | 7.129 ms | 5.927 ms | 5.849 ms | 1.03x | 1.06x | 1.02x | 1.17x | 0.68x | 0.94x | 0.55x | 0.00x | 0.96x | 1.13x | 0.83x | 1.01x |
| `sat_dpll` | `optimized` | 1.005 ms | 985.03 us | 946.33 us | 1.127 ms | 1.598 ms | 1.084 ms | 1.476 ms | 129.267 ms | 1.006 ms | 1.215 ms | 1.210 ms | 1.217 ms | 1.130 ms | 1.21x | 1.24x | 1.29x | 1.08x | 0.76x | 1.12x | 0.82x | 0.01x | 1.21x | 1.00x | 1.01x | 1.08x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 578.15 us | 648.07 us | 642.61 us | 664.37 us | 1.994 ms | 612.69 us | 72.059 ms | 1.118 s | 852.39 us | 967.50 us | 2.891 ms | 756.81 us | 818.74 us | 1.31x | 1.17x | 1.18x | 1.14x | 0.38x | 1.24x | 0.01x | 0.00x | 0.89x | 0.78x | 0.26x | 0.92x |
| `bilateral_grid` | `optimized` | 400.87 us | 421.43 us | 707.36 us | 609.45 us | 1.531 ms | 461.12 us | 1.424 ms | 395.213 ms | 444.64 us | 723.00 us | 1.472 ms | 743.20 us | 766.62 us | 1.85x | 1.76x | 1.05x | 1.22x | 0.49x | 1.61x | 0.52x | 0.00x | 1.67x | 1.03x | 0.51x | 0.97x |
| `camera_pipe` | `idiomatic` | 2.087 ms | 1.496 ms | 1.990 ms | 1.714 ms | 5.731 ms | 1.414 ms | 7.708 ms | 1.981 s | 1.579 ms | 2.118 ms | 5.654 ms | 2.468 ms | 2.979 ms | 1.18x | 1.65x | 1.24x | 1.44x | 0.43x | 1.75x | 0.32x | 0.00x | 1.56x | 1.17x | 0.44x | 0.83x |
| `camera_pipe` | `optimized` | 889.57 us | 864.84 us | 1.661 ms | 1.591 ms | 4.985 ms | 1.440 ms | 5.821 ms | 1.199 s | 979.52 us | 1.811 ms | 3.745 ms | 1.868 ms | 1.737 ms | 2.10x | 2.16x | 1.12x | 1.17x | 0.37x | 1.30x | 0.32x | 0.00x | 1.91x | 1.03x | 0.50x | 1.08x |
| `nl_means` | `idiomatic` | 734.02 us | 1.886 ms | 2.212 ms | 1.907 ms | 5.270 ms | 1.899 ms | 237.126 ms | 5.138 s | 732.92 us | 1.960 ms | 6.972 ms | 1.292 ms | 1.192 ms | 1.76x | 0.69x | 0.58x | 0.68x | 0.25x | 0.68x | 0.01x | 0.00x | 1.76x | 0.66x | 0.19x | 1.08x |
| `nl_means` | `optimized` | 561.98 us | 554.46 us | 562.14 us | 592.63 us | 1.498 ms | 709.68 us | 165.926 ms | 808.444 ms | 541.64 us | 784.45 us | 1.404 ms | 745.38 us | 701.66 us | 1.33x | 1.34x | 1.33x | 1.26x | 0.50x | 1.05x | 0.00x | 0.00x | 1.38x | 0.95x | 0.53x | 1.06x |
| `jacobi_2d` | `idiomatic` | 1.219 ms | 1.272 ms | 2.529 ms | 1.032 ms | 4.178 ms | 974.87 us | 257.708 ms | 3.758 s | 1.283 ms | 1.302 ms | 7.323 ms | 999.74 us | 1.124 ms | 0.82x | 0.79x | 0.40x | 0.97x | 0.24x | 1.03x | 0.00x | 0.00x | 0.78x | 0.77x | 0.14x | 0.89x |
| `jacobi_2d` | `optimized` | 922.15 us | 883.35 us | 877.75 us | 1.083 ms | 3.200 ms | 952.55 us | 257.505 ms | 2.477 s | 886.69 us | 978.06 us | 2.342 ms | 952.43 us | 1.196 ms | 1.03x | 1.08x | 1.09x | 0.88x | 0.30x | 1.00x | 0.00x | 0.00x | 1.07x | 0.97x | 0.41x | 0.80x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 292.76 us | 325.51 us | 320.19 us | 439.06 us | 1.205 ms | 351.06 us | 2.403 ms | 6.397 s | 301.78 us | 375.14 us | 1.702 ms | 636.47 us | 389.98 us | 2.17x | 1.96x | 1.99x | 1.45x | 0.53x | 1.81x | 0.26x | 0.00x | 2.11x | 1.70x | 0.37x | 1.63x |
| `blake3` | `optimized` | 72.43 us | 73.64 us | 66.55 us | 256.16 us | 1.120 ms | 105.04 us | 1.281 ms | 1.305 s | 84.52 us | 100.68 us | 489.84 us | 105.76 us | 118.18 us | 1.46x | 1.44x | 1.59x | 0.41x | 0.09x | 1.01x | 0.08x | 0.00x | 1.25x | 1.05x | 0.22x | 0.89x |
| `bedcov` | `idiomatic` | 4.117 ms | 4.348 ms | 4.228 ms | 4.069 ms | 5.577 ms | 4.587 ms | 9.072 ms | 1.242 s | 4.059 ms | 4.597 ms | 6.216 ms | 7.229 ms | 5.928 ms | 1.76x | 1.66x | 1.71x | 1.78x | 1.30x | 1.58x | 0.80x | 0.01x | 1.78x | 1.57x | 1.16x | 1.22x |
| `bedcov` | `optimized` | 3.539 ms | 3.497 ms | 3.434 ms | 3.162 ms | 5.367 ms | 3.313 ms | 6.058 ms | 559.936 ms | 3.522 ms | 3.118 ms | 4.872 ms | 4.074 ms | 4.596 ms | 1.15x | 1.16x | 1.19x | 1.29x | 0.76x | 1.23x | 0.67x | 0.01x | 1.16x | 1.31x | 0.84x | 0.89x |
| `gorilla` | `idiomatic` | 1.253 ms | 1.320 ms | 1.484 ms | 1.022 ms | 2.547 ms | 1.031 ms | 4.170 ms | 2.762 s | 1.276 ms | 1.376 ms | 2.126 ms | 1.354 ms | 1.475 ms | 1.08x | 1.03x | 0.91x | 1.32x | 0.53x | 1.31x | 0.32x | 0.00x | 1.06x | 0.98x | 0.64x | 0.92x |
| `gorilla` | `optimized` | 831.44 us | 819.50 us | 782.22 us | 862.24 us | 1.921 ms | 870.15 us | 2.849 ms | 2.480 s | 831.31 us | 846.08 us | 1.686 ms | 1.024 ms | 1.040 ms | 1.23x | 1.25x | 1.31x | 1.19x | 0.53x | 1.18x | 0.36x | 0.00x | 1.23x | 1.21x | 0.61x | 0.98x |
| `fannkuch_redux` | `idiomatic` | 1.431 ms | 1.765 ms | 1.500 ms | 1.210 ms | 1.727 ms | 814.74 us | 1.661 ms | 170.826 ms | 782.75 us | 1.306 ms | 1.343 ms | 1.302 ms | 1.375 ms | 0.91x | 0.74x | 0.87x | 1.08x | 0.75x | 1.60x | 0.78x | 0.01x | 1.66x | 1.00x | 0.97x | 0.95x |
| `fannkuch_redux` | `optimized` | 873.03 us | 844.33 us | 790.22 us | 828.68 us | 852.90 us | 736.39 us | 1.035 ms | 125.571 ms | 708.29 us | 840.14 us | 923.36 us | 889.09 us | 837.60 us | 1.02x | 1.05x | 1.13x | 1.07x | 1.04x | 1.21x | 0.86x | 0.01x | 1.26x | 1.06x | 0.96x | 1.06x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | CleverLang | Kova | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / CleverLang | Dew / Kova | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 764.27 us | 1.224 ms | 816.30 us | 1.100 ms | 4.113 ms | 926.88 us | 3.552 ms | 447.016 ms | 829.58 us | 917.40 us | 1.915 ms | 1.198 ms | 1.011 ms | 1.57x | 0.98x | 1.47x | 1.09x | 0.29x | 1.29x | 0.34x | 0.00x | 1.44x | 1.31x | 0.63x | 1.18x |
| `richards` | `optimized` | 691.85 us | 643.82 us | 586.53 us | 783.37 us | 1.222 ms | 787.23 us | 1.449 ms | 366.682 ms | 710.25 us | 745.78 us | 1.335 ms | 1.217 ms | 935.41 us | 1.76x | 1.89x | 2.07x | 1.55x | 1.00x | 1.55x | 0.84x | 0.00x | 1.71x | 1.63x | 0.91x | 1.30x |
| `havlak` | `idiomatic` | 790.16 us | 959.27 us | 991.75 us | 356.78 us | 1.357 ms | 863.25 us | 3.114 ms | 118.917 ms | 974.08 us | 599.50 us | 941.06 us | 1.214 ms | 930.35 us | 1.54x | 1.27x | 1.22x | 3.40x | 0.89x | 1.41x | 0.39x | 0.01x | 1.25x | 2.03x | 1.29x | 1.30x |
| `havlak` | `optimized` | 367.65 us | 337.03 us | 380.59 us | 411.53 us | 1.179 ms | 413.37 us | 688.45 us | 96.124 ms | 372.39 us | 530.09 us | 668.86 us | 553.98 us | 516.22 us | 1.51x | 1.64x | 1.46x | 1.35x | 0.47x | 1.34x | 0.80x | 0.01x | 1.49x | 1.05x | 0.83x | 1.07x |
| `conjugate_gradient` | `idiomatic` | 1.337 ms | 2.087 ms | 1.519 ms | 1.794 ms | 4.090 ms | 1.635 ms | 139.594 ms | 960.488 ms | 1.245 ms | 1.867 ms | 1.734 ms | 1.728 ms | 1.813 ms | 1.29x | 0.83x | 1.14x | 0.96x | 0.42x | 1.06x | 0.01x | 0.00x | 1.39x | 0.93x | 1.00x | 0.95x |
| `conjugate_gradient` | `optimized` | 948.26 us | 939.75 us | 942.28 us | 1.142 ms | 3.060 ms | 1.071 ms | 154.743 ms | 937.276 ms | 926.91 us | 1.469 ms | 1.545 ms | 1.145 ms | 1.054 ms | 1.21x | 1.22x | 1.22x | 1.00x | 0.37x | 1.07x | 0.01x | 0.00x | 1.24x | 0.78x | 0.74x | 1.09x |
| `factor_rho` | `idiomatic` | 2.937 ms | 2.961 ms | 2.962 ms | 3.161 ms | 3.065 ms | 2.970 ms | 3.113 ms | 176.347 ms | 2.935 ms | 2.971 ms | 3.031 ms | 3.294 ms | 3.336 ms | 1.12x | 1.11x | 1.11x | 1.04x | 1.07x | 1.11x | 1.06x | 0.02x | 1.12x | 1.11x | 1.09x | 0.99x |
| `factor_rho` | `optimized` | 1.079 ms | 1.087 ms | 1.077 ms | 1.356 ms | 1.449 ms | 1.078 ms | 2.002 ms | 54.031 ms | 1.078 ms | 1.089 ms | 1.623 ms | 1.081 ms | 1.240 ms | 1.00x | 0.99x | 1.00x | 0.80x | 0.75x | 1.00x | 0.54x | 0.02x | 1.00x | 0.99x | 0.67x | 0.87x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, kujo, k1, clever, kova, dew, dew_cc).
