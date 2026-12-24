# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, blood, ultra, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.6 (runtime 7dae532b125a)` (`goose build -O2`, upstream release)
- **Faun**: `faun 0.1.0` (`faun build --target=x86_64-linux --level=x86-64-v3`)
- **Blood**: `blood 0.0.19 (#5e13f0cd, store vintage #c0ae8ad1)` (`blood build --release --opt 3`, `BLOOD_CPU=x86-64-v3`)
- **UltraLang**: `ultralang v0.83.0` (`ultrac build --native --target linux-x86_64`, zero-libc, soft-float `std/float64`)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=x86_64` (x86-64-v3, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux` (C99 + `<immintrin.h>` AVX2/FMA direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 0.9588× | 46 |
| Rust | 131 | 0.9191× | 52 |
| Zig | 131 | 0.8673× | 54 |
| Upstream Goose | 131 | 0.7852× | 77 |
| Faun | 131 | 0.4217× | 126 |
| Blood | 131 | 0.8783× | 68 |
| UltraLang | 131 | 0.1626× | 128 |
| Dewdrop C (`dew cc`) | 131 | 0.8942× | 87 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.04x | 1.11x | 1.22x | 2.27x | 1.09x | 5.90x | 0.96x | 1.07x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.19x | 1.07x | 2.12x | 1.02x | 5.31x | 0.89x | 0.94x |
| Best-Case Optimized | 64 | 1.00x | 1.01x | 1.02x | 1.40x | 2.45x | 1.17x | 6.58x | 1.03x | 1.24x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.40x | 1.77x | 1.10x | 261.72x | 0.76x | 0.82x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.00x | 1.10x | 1.24x | 2.21x | 1.19x | 10.53x | 1.06x | 1.17x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 0.95x | 1.13x | 1.97x | 1.18x | 2.07x | 1.12x | 1.30x |
| Sorting & Substring Search | 8 | 1.00x | 0.75x | 1.00x | 1.05x | 2.20x | 0.81x | 2.77x | 0.60x | 1.37x |
| Graph Algorithms | 6 | 1.00x | 0.99x | 1.20x | 1.10x | 2.75x | 1.21x | 2.91x | 1.04x | 1.52x |
| Standard Library & Data Structures | 9 | 1.00x | 1.06x | 1.35x | 1.15x | 2.19x | 0.95x | 1.81x | 0.96x | 1.05x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 1.52x | 1.41x | 3.63x | 0.98x | 22.94x | 0.83x | 1.17x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.02x | 1.45x | 2.28x | 1.31x | 2.59x | 1.03x | 1.04x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.96x | 1.02x | 1.05x | 1.89x | 1.10x | 2.44x | 0.82x | 0.83x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.08x | 1.06x | 1.04x | 1.98x | 0.94x | 1.84x | 0.77x | 0.66x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.03x | 1.12x | 1.09x | 2.05x | 1.15x | 2.54x | 0.64x | 0.91x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.06x | 1.56x | 2.56x | 1.29x | 9.97x | 0.93x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.01x | 1.00x | 0.99x | 1.83x | 1.13x | 1.83x | 1.24x | 1.16x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.12x | 1.48x | 1.96x | 3.86x | 1.20x | 53.20x | 1.40x | 1.46x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.00x | 1.00x | 1.16x | 2.27x | 0.96x | 3.08x | 1.29x | 1.48x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.10x | 1.04x | 1.07x | 2.22x | 1.11x | 6.23x | 1.38x | 1.25x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 426 ms / 41.2 KiB | 2351 ms / 1998.7 KiB | 780 ms / 1219.2 KiB | 553 ms / 111.5 KiB | 290 ms / 65.0 KiB | 9 ms / 226.2 KiB | 14 ms / 112.1 KiB | 15 ms / 226.1 KiB | 33 ms / 143.4 KiB |
| `02_int_crypto` | 469 ms / 33.3 KiB | 2172 ms / 1971.9 KiB | 737 ms / 1191.1 KiB | 522 ms / 99.2 KiB | 311 ms / 76.9 KiB | 7 ms / 222.2 KiB | 15 ms / 114.9 KiB | 19 ms / 206.1 KiB | 41 ms / 131.8 KiB |
| `03_parsing_codecs` | 418 ms / 33.7 KiB | 2280 ms / 1990.6 KiB | 1437 ms / 1425.0 KiB | 657 ms / 99.5 KiB | 247 ms / 82.7 KiB | 8 ms / 246.2 KiB | 7 ms / 68.1 KiB | 24 ms / 226.1 KiB | 34 ms / 127.6 KiB |
| `04_sorting_search` | 378 ms / 29.6 KiB | 2231 ms / 1983.4 KiB | 946 ms / 1215.1 KiB | 514 ms / 95.8 KiB | 155 ms / 64.3 KiB | 8 ms / 310.2 KiB | 5 ms / 51.2 KiB | 42 ms / 437.2 KiB | 28 ms / 115.6 KiB |
| `05_graphs` | 208 ms / 33.3 KiB | 2033 ms / 1969.4 KiB | 784 ms / 1231.3 KiB | 630 ms / 95.0 KiB | 152 ms / 59.4 KiB | 7 ms / 242.2 KiB | 4 ms / 46.3 KiB | 29 ms / 270.1 KiB | 29 ms / 119.5 KiB |
| `06_stdlib_collections` | 432 ms / 33.7 KiB | 2430 ms / 2002.2 KiB | 1043 ms / 1268.1 KiB | 686 ms / 99.5 KiB | 219 ms / 106.5 KiB | 8 ms / 226.2 KiB | 6 ms / 63.6 KiB | 21 ms / 234.1 KiB | 34 ms / 131.6 KiB |
| `07_numerical_linalg` | 380 ms / 33.7 KiB | 2101 ms / 1977.2 KiB | 667 ms / 1168.8 KiB | 436 ms / 95.3 KiB | 184 ms / 49.9 KiB | 7 ms / 226.2 KiB | 11 ms / 83.4 KiB | 16 ms / 202.1 KiB | 29 ms / 123.5 KiB |
| `08_codecs_hashing` | 329 ms / 25.2 KiB | 2115 ms / 1972.7 KiB | 592 ms / 1136.4 KiB | 395 ms / 87.1 KiB | 151 ms / 45.5 KiB | 7 ms / 214.2 KiB | 5 ms / 47.2 KiB | 14 ms / 186.1 KiB | 29 ms / 115.4 KiB |
| `09_dp_search` | 369 ms / 33.6 KiB | 2116 ms / 1978.1 KiB | 667 ms / 1157.5 KiB | 448 ms / 91.2 KiB | 198 ms / 60.8 KiB | 8 ms / 214.2 KiB | 5 ms / 45.3 KiB | 19 ms / 190.1 KiB | 28 ms / 119.6 KiB |
| `10_text_encoding` | 286 ms / 38.4 KiB | 2180 ms / 1984.0 KiB | 841 ms / 1194.4 KiB | 656 ms / 107.9 KiB | 207 ms / 74.4 KiB | 8 ms / 246.2 KiB | 8 ms / 66.0 KiB | 17 ms / 214.1 KiB | 31 ms / 124.0 KiB |
| `11_geometry_spatial` | 403 ms / 38.2 KiB | 2173 ms / 1987.3 KiB | 10604 ms / 4138.6 KiB | 724 ms / 107.5 KiB | 192 ms / 66.4 KiB | 7 ms / 254.2 KiB | 6 ms / 61.2 KiB | 34 ms / 298.1 KiB | 31 ms / 119.4 KiB |
| `12_math_sim` | 478 ms / 38.0 KiB | 2168 ms / 1980.7 KiB | 785 ms / 1187.3 KiB | 441 ms / 95.2 KiB | 201 ms / 65.6 KiB | 8 ms / 226.2 KiB | 14 ms / 95.2 KiB | 16 ms / 202.1 KiB | 33 ms / 123.5 KiB |
| `13_automata_sat` | 307 ms / 38.2 KiB | 2195 ms / 1988.1 KiB | 669 ms / 1166.8 KiB | 819 ms / 103.2 KiB | 285 ms / 114.5 KiB | 8 ms / 238.2 KiB | 7 ms / 66.7 KiB | 18 ms / 222.1 KiB | 32 ms / 124.0 KiB |
| `14_image_halide` | 853 ms / 102.1 KiB | 2354 ms / 2005.3 KiB | 729 ms / 1188.6 KiB | 842 ms / 111.8 KiB | 366 ms / 110.0 KiB | 8 ms / 274.2 KiB | 15 ms / 112.4 KiB | 24 ms / 238.1 KiB | 39 ms / 139.6 KiB |
| `15_crypto_combinatorics` | 497 ms / 37.7 KiB | 2199 ms / 1982.5 KiB | 976 ms / 1292.9 KiB | 983 ms / 111.2 KiB | 351 ms / 105.4 KiB | 8 ms / 238.2 KiB | 16 ms / 115.3 KiB | 21 ms / 238.1 KiB | 38 ms / 139.8 KiB |
| `16_runtime_dispatch` | 488 ms / 42.5 KiB | 2364 ms / 2002.8 KiB | 1003 ms / 1309.4 KiB | 1067 ms / 123.6 KiB | 313 ms / 110.0 KiB | 7 ms / 250.2 KiB | 17 ms / 129.3 KiB | 21 ms / 278.1 KiB | 40 ms / 140.1 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.608 ms | 1.977 ms | 1.438 ms | 2.436 ms | 2.651 ms | 1.510 ms | 779.661 ms | 2.617 ms | 2.461 ms | 1.63x | 1.32x | 1.82x | 1.07x | 0.99x | 1.73x | 0.00x | 1.06x |
| `nbody` | `optimized` | 1.050 ms | 1.061 ms | 1.088 ms | 2.167 ms | 2.251 ms | 990.94 us | 766.264 ms | 1.103 ms | 1.255 ms | 1.05x | 1.04x | 1.01x | 0.51x | 0.49x | 1.11x | 0.00x | 0.88x |
| `mandelbrot` | `idiomatic` | 8.215 ms | 9.647 ms | 9.657 ms | 9.288 ms | 8.915 ms | 9.648 ms | 533.492 ms | 2.313 ms | 2.311 ms | 0.28x | 0.24x | 0.24x | 0.25x | 0.26x | 0.24x | 0.00x | 1.00x |
| `mandelbrot` | `optimized` | 307.66 us | 334.33 us | 363.85 us | 749.15 us | 574.47 us | 373.62 us | 54.251 ms | 320.55 us | 365.40 us | 1.04x | 0.96x | 0.88x | 0.43x | 0.56x | 0.86x | 0.01x | 0.88x |
| `matmul` | `idiomatic` | 1.526 ms | 1.508 ms | 1.526 ms | 1.742 ms | 2.041 ms | 1.865 ms | 56.550 ms | 198.67 us | 196.09 us | 0.13x | 0.13x | 0.13x | 0.11x | 0.10x | 0.11x | 0.00x | 1.01x |
| `matmul` | `optimized` | 68.65 us | 75.13 us | 68.54 us | 86.25 us | 366.58 us | 102.65 us | 53.952 ms | 68.69 us | 81.35 us | 1.00x | 0.91x | 1.00x | 0.80x | 0.19x | 0.67x | 0.00x | 0.84x |
| `spectral_norm` | `idiomatic` | 6.310 ms | 6.438 ms | 6.528 ms | 6.814 ms | 6.608 ms | 6.464 ms | 1.133 s | 5.818 ms | 5.820 ms | 0.92x | 0.90x | 0.89x | 0.85x | 0.88x | 0.90x | 0.01x | 1.00x |
| `spectral_norm` | `optimized` | 1.545 ms | 1.557 ms | 1.552 ms | 1.561 ms | 2.268 ms | 1.552 ms | 1.069 s | 1.612 ms | 1.575 ms | 1.04x | 1.04x | 1.04x | 1.03x | 0.71x | 1.04x | 0.00x | 1.02x |
| `raytrace_spheres` | `idiomatic` | 485.82 us | 531.82 us | 538.94 us | 608.57 us | 737.49 us | 550.78 us | 111.851 ms | 537.39 us | 625.63 us | 1.11x | 1.01x | 1.00x | 0.88x | 0.73x | 0.98x | 0.00x | 0.86x |
| `raytrace_spheres` | `optimized` | 142.89 us | 131.07 us | 128.83 us | 240.90 us | 362.53 us | 140.87 us | 63.866 ms | 130.88 us | 179.56 us | 0.92x | 1.00x | 1.02x | 0.54x | 0.36x | 0.93x | 0.00x | 0.73x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 708.43 us | 764.50 us | 1.619 ms | 1.073 ms | 1.982 ms | 1.375 ms | 2.235 ms | 632.15 us | 586.29 us | 0.89x | 0.83x | 0.39x | 0.59x | 0.32x | 0.46x | 0.28x | 1.08x |
| `sieve` | `optimized` | 140.23 us | 137.48 us | 139.07 us | 266.54 us | 345.99 us | 210.54 us | 849.53 us | 152.70 us | 164.34 us | 1.09x | 1.11x | 1.10x | 0.57x | 0.44x | 0.73x | 0.18x | 0.93x |
| `sha256` | `idiomatic` | 729.83 us | 732.01 us | 711.44 us | 644.85 us | 946.33 us | 764.26 us | 3.500 ms | 756.35 us | 881.71 us | 1.04x | 1.03x | 1.06x | 1.17x | 0.80x | 0.99x | 0.22x | 0.86x |
| `sha256` | `optimized` | 638.84 us | 651.32 us | 610.30 us | 663.06 us | 832.23 us | 643.44 us | 1.994 ms | 644.27 us | 1.251 ms | 1.01x | 0.99x | 1.06x | 0.97x | 0.77x | 1.00x | 0.32x | 0.51x |
| `chacha20` | `idiomatic` | 1.268 ms | 1.248 ms | 1.212 ms | 1.612 ms | 3.360 ms | 1.238 ms | 10.549 ms | 1.560 ms | 1.481 ms | 1.23x | 1.25x | 1.29x | 0.97x | 0.46x | 1.26x | 0.15x | 1.05x |
| `chacha20` | `optimized` | 257.63 us | 257.40 us | 254.29 us | 279.72 us | 1.383 ms | 259.07 us | 3.745 ms | 300.36 us | 304.61 us | 1.17x | 1.17x | 1.18x | 1.07x | 0.22x | 1.16x | 0.08x | 0.99x |
| `fft` | `idiomatic` | 130.29 us | 133.45 us | 135.13 us | 124.36 us | 213.62 us | 150.45 us | 8.145 ms | 133.20 us | 134.84 us | 1.02x | 1.00x | 0.99x | 1.07x | 0.62x | 0.89x | 0.02x | 0.99x |
| `fft` | `optimized` | 55.48 us | 50.66 us | 58.05 us | 87.61 us | 116.72 us | 64.03 us | 3.871 ms | 59.66 us | 59.78 us | 1.08x | 1.18x | 1.03x | 0.68x | 0.51x | 0.93x | 0.02x | 1.00x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 119.59 us | 59.90 us | 69.05 us | 71.69 us | 150.65 us | 90.69 us | 193.99 us | 112.01 us | 111.03 us | 0.94x | 1.87x | 1.62x | 1.56x | 0.74x | 1.24x | 0.58x | 1.01x |
| `json_parse` | `optimized` | 55.44 us | 53.55 us | 51.57 us | 62.22 us | 103.94 us | 57.87 us | 153.00 us | 79.90 us | 71.52 us | 1.44x | 1.49x | 1.55x | 1.28x | 0.77x | 1.38x | 0.52x | 1.12x |
| `csv_parse` | `idiomatic` | 444.02 us | 612.51 us | 413.79 us | 402.90 us | 658.42 us | 625.72 us | 787.93 us | 377.48 us | 445.04 us | 0.85x | 0.62x | 0.91x | 0.94x | 0.57x | 0.60x | 0.48x | 0.85x |
| `csv_parse` | `optimized` | 223.08 us | 217.31 us | 270.37 us | 384.44 us | 471.14 us | 262.04 us | 730.56 us | 254.44 us | 220.30 us | 1.14x | 1.17x | 0.94x | 0.66x | 0.54x | 0.97x | 0.35x | 1.15x |
| `base64` | `idiomatic` | 224.26 us | 280.11 us | 219.08 us | 252.92 us | 463.90 us | 297.37 us | 472.75 us | 290.04 us | 211.94 us | 1.29x | 1.04x | 1.32x | 1.15x | 0.63x | 0.98x | 0.61x | 1.37x |
| `base64` | `optimized` | 201.75 us | 201.42 us | 196.39 us | 186.57 us | 364.27 us | 218.14 us | 315.68 us | 135.08 us | 203.48 us | 0.67x | 0.67x | 0.69x | 0.72x | 0.37x | 0.62x | 0.43x | 0.66x |
| `lz_compress` | `idiomatic` | 193.55 us | 259.44 us | 199.40 us | 271.77 us | 478.12 us | 283.78 us | 491.69 us | 267.97 us | 477.19 us | 1.38x | 1.03x | 1.34x | 0.99x | 0.56x | 0.94x | 0.55x | 0.56x |
| `lz_compress` | `optimized` | 172.16 us | 169.41 us | 168.59 us | 219.65 us | 372.64 us | 182.67 us | 219.95 us | 191.95 us | 360.00 us | 1.11x | 1.13x | 1.14x | 0.87x | 0.52x | 1.05x | 0.87x | 0.53x |
| `expr_eval` | `idiomatic` | 255.98 us | 261.31 us | 243.21 us | 341.65 us | 749.60 us | 351.68 us | 561.52 us | 361.03 us | 389.77 us | 1.41x | 1.38x | 1.48x | 1.06x | 0.48x | 1.03x | 0.64x | 0.93x |
| `expr_eval` | `optimized` | 207.68 us | 252.99 us | 217.56 us | 278.42 us | 432.46 us | 280.87 us | 497.47 us | 252.32 us | 326.10 us | 1.21x | 1.00x | 1.16x | 0.91x | 0.58x | 0.90x | 0.51x | 0.77x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.906 ms | 965.44 us | 3.941 ms | 1.383 ms | 5.016 ms | 779.34 us | 5.295 ms | 1.030 ms | 4.061 ms | 0.26x | 1.07x | 0.26x | 0.75x | 0.21x | 1.32x | 0.19x | 0.25x |
| `sort_u64` | `optimized` | 494.69 us | 506.44 us | 487.02 us | 578.61 us | 1.280 ms | 592.94 us | 1.117 ms | 392.60 us | 630.84 us | 0.79x | 0.78x | 0.81x | 0.68x | 0.31x | 0.66x | 0.35x | 0.62x |
| `sort_u32` | `idiomatic` | 3.839 ms | 956.00 us | 3.595 ms | 1.364 ms | 4.606 ms | 488.62 us | 5.529 ms | 939.45 us | 4.051 ms | 0.24x | 0.98x | 0.26x | 0.69x | 0.20x | 1.92x | 0.17x | 0.23x |
| `sort_u32` | `optimized` | 299.69 us | 313.14 us | 319.06 us | 378.47 us | 834.56 us | 351.04 us | 957.76 us | 333.34 us | 487.18 us | 1.11x | 1.06x | 1.04x | 0.88x | 0.40x | 0.95x | 0.35x | 0.68x |
| `binary_search` | `idiomatic` | 6.545 ms | 6.607 ms | 6.692 ms | 6.609 ms | 10.931 ms | 6.522 ms | 7.252 ms | 6.740 ms | 7.342 ms | 1.03x | 1.02x | 1.01x | 1.02x | 0.62x | 1.03x | 0.93x | 0.92x |
| `binary_search` | `optimized` | 1.909 ms | 1.954 ms | 1.895 ms | 2.092 ms | 2.896 ms | 6.577 ms | 7.547 ms | 1.940 ms | 1.964 ms | 1.02x | 0.99x | 1.02x | 0.93x | 0.67x | 0.29x | 0.26x | 0.99x |
| `string_search` | `idiomatic` | 2.776 ms | 4.023 ms | 2.707 ms | 2.465 ms | 5.385 ms | 3.132 ms | 6.476 ms | 1.404 ms | 7.959 ms | 0.51x | 0.35x | 0.52x | 0.57x | 0.26x | 0.45x | 0.22x | 0.18x |
| `string_search` | `optimized` | 255.33 us | 256.45 us | 257.40 us | 2.110 ms | 2.541 ms | 356.58 us | 6.065 ms | 144.02 us | 421.68 us | 0.56x | 0.56x | 0.56x | 0.07x | 0.06x | 0.40x | 0.02x | 0.34x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 499.92 us | 719.66 us | 867.36 us | 873.88 us | 1.133 ms | 539.14 us | 1.526 ms | 796.17 us | 922.67 us | 1.59x | 1.11x | 0.92x | 0.91x | 0.70x | 1.48x | 0.52x | 0.86x |
| `dijkstra` | `optimized` | 371.50 us | 373.39 us | 370.38 us | 402.44 us | 947.67 us | 440.14 us | 1.068 ms | 377.94 us | 431.34 us | 1.02x | 1.01x | 1.02x | 0.94x | 0.40x | 0.86x | 0.35x | 0.88x |
| `kruskal_mst` | `idiomatic` | 2.439 ms | 706.16 us | 2.475 ms | 962.72 us | 4.153 ms | 2.202 ms | 3.541 ms | 765.15 us | 2.527 ms | 0.31x | 1.08x | 0.31x | 0.79x | 0.18x | 0.35x | 0.22x | 0.30x |
| `kruskal_mst` | `optimized` | 201.88 us | 200.82 us | 203.41 us | 229.94 us | 759.61 us | 258.58 us | 518.66 us | 224.47 us | 276.96 us | 1.11x | 1.12x | 1.10x | 0.98x | 0.30x | 0.87x | 0.43x | 0.81x |
| `graph_scc_bfs` | `idiomatic` | 275.59 us | 374.15 us | 496.75 us | 413.62 us | 792.29 us | 383.46 us | 1.127 ms | 571.20 us | 489.90 us | 2.07x | 1.53x | 1.15x | 1.38x | 0.72x | 1.49x | 0.51x | 1.17x |
| `graph_scc_bfs` | `optimized` | 109.80 us | 178.38 us | 100.94 us | 153.29 us | 441.54 us | 164.93 us | 494.96 us | 119.59 us | 247.70 us | 1.09x | 0.67x | 1.18x | 0.78x | 0.27x | 0.73x | 0.24x | 0.48x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.513 ms | 1.893 ms | 4.613 ms | 2.316 ms | 5.770 ms | 1.451 ms | 4.127 ms | 2.613 ms | 3.288 ms | 0.74x | 1.38x | 0.57x | 1.13x | 0.45x | 1.80x | 0.63x | 0.79x |
| `hashmap_u64` | `optimized` | 1.082 ms | 1.094 ms | 1.081 ms | 1.137 ms | 3.232 ms | 1.248 ms | 1.673 ms | 1.134 ms | 1.284 ms | 1.05x | 1.04x | 1.05x | 1.00x | 0.35x | 0.91x | 0.68x | 0.88x |
| `hashmap_str` | `idiomatic` | 379.65 us | 1.713 ms | 333.10 us | 277.55 us | 2.096 ms | 464.34 us | 1.408 ms | 457.57 us | 635.51 us | 1.21x | 0.27x | 1.37x | 1.65x | 0.22x | 0.99x | 0.32x | 0.72x |
| `hashmap_str` | `optimized` | 170.59 us | 159.67 us | 149.13 us | 248.62 us | 348.97 us | 167.80 us | 302.57 us | 157.55 us | 174.25 us | 0.92x | 0.99x | 1.06x | 0.63x | 0.45x | 0.94x | 0.52x | 0.90x |
| `btree_ordered` | `stdlib` | 4.292 ms | 3.710 ms | 4.793 ms | 4.238 ms | 8.725 ms | 4.852 ms | 6.969 ms | 3.772 ms | 4.806 ms | 0.88x | 1.02x | 0.79x | 0.89x | 0.43x | 0.78x | 0.54x | 0.78x |
| `bitset_ops` | `idiomatic` | 755.20 us | 766.67 us | 3.231 ms | 2.988 ms | 5.579 ms | 773.42 us | 4.195 ms | 554.24 us | 587.01 us | 0.73x | 0.72x | 0.17x | 0.19x | 0.10x | 0.72x | 0.13x | 0.94x |
| `bitset_ops` | `optimized` | 578.71 us | 568.21 us | 568.89 us | 478.57 us | 614.96 us | 430.58 us | 696.74 us | 465.07 us | 580.08 us | 0.80x | 0.82x | 0.82x | 0.97x | 0.76x | 1.08x | 0.67x | 0.80x |
| `lru_cache` | `stdlib` | 614.13 us | 722.89 us | 2.989 ms | 930.83 us | 1.029 ms | 890.73 us | 1.236 ms | 1.252 ms | 850.84 us | 2.04x | 1.73x | 0.42x | 1.35x | 1.22x | 1.41x | 1.01x | 1.47x |
| `fenwick_tree` | `stdlib` | 3.715 ms | 2.751 ms | 2.367 ms | 3.667 ms | 2.935 ms | 3.139 ms | 2.904 ms | 2.845 ms | 2.615 ms | 0.77x | 1.03x | 1.20x | 0.78x | 0.97x | 0.91x | 0.98x | 1.09x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 115.55 us | 369.07 us | 238.04 us | 190.67 us | 417.36 us | 106.29 us | 26.601 ms | 159.29 us | 170.78 us | 1.38x | 0.43x | 0.67x | 0.84x | 0.38x | 1.50x | 0.01x | 0.93x |
| `lu_solve` | `optimized` | 88.34 us | 81.45 us | 71.93 us | 181.67 us | 306.99 us | 87.30 us | 24.366 ms | 96.60 us | 100.77 us | 1.09x | 1.19x | 1.34x | 0.53x | 0.31x | 1.11x | 0.00x | 0.96x |
| `conv2d_blur` | `idiomatic` | 268.18 us | 269.78 us | 864.03 us | 566.97 us | 2.053 ms | 158.99 us | 2.991 ms | 176.87 us | 182.69 us | 0.66x | 0.66x | 0.20x | 0.31x | 0.09x | 1.11x | 0.06x | 0.97x |
| `conv2d_blur` | `optimized` | 115.37 us | 108.92 us | 111.92 us | 131.25 us | 433.28 us | 155.71 us | 1.965 ms | 98.54 us | 135.53 us | 0.85x | 0.90x | 0.88x | 0.75x | 0.23x | 0.63x | 0.05x | 0.73x |
| `prefix_hist` | `idiomatic` | 124.30 us | 139.70 us | 735.42 us | 140.83 us | 818.82 us | 140.30 us | 1.033 ms | 100.90 us | 181.28 us | 0.81x | 0.72x | 0.14x | 0.72x | 0.12x | 0.72x | 0.10x | 0.56x |
| `prefix_hist` | `optimized` | 96.04 us | 97.60 us | 104.09 us | 92.79 us | 252.32 us | 136.72 us | 340.26 us | 121.38 us | 130.80 us | 1.26x | 1.24x | 1.17x | 1.31x | 0.48x | 0.89x | 0.36x | 0.93x |
| `monte_carlo_pi` | `idiomatic` | 3.863 ms | 3.221 ms | 3.218 ms | 3.749 ms | 9.157 ms | 3.220 ms | 184.967 ms | 1.237 ms | 4.382 ms | 0.32x | 0.38x | 0.38x | 0.33x | 0.14x | 0.38x | 0.01x | 0.28x |
| `monte_carlo_pi` | `optimized` | 1.367 ms | 1.366 ms | 1.365 ms | 2.487 ms | 2.800 ms | 1.229 ms | 6.160 ms | 1.069 ms | 1.605 ms | 0.78x | 0.78x | 0.78x | 0.43x | 0.38x | 0.87x | 0.17x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.792 ms | 1.792 ms | 1.806 ms | 1.796 ms | 2.025 ms | 1.802 ms | 2.047 ms | 1.805 ms | 1.810 ms | 1.01x | 1.01x | 1.00x | 1.00x | 0.89x | 1.00x | 0.88x | 1.00x |
| `crc32` | `optimized` | 324.25 us | 498.62 us | 317.72 us | 296.76 us | 423.18 us | 335.21 us | 643.19 us | 332.24 us | 370.95 us | 1.02x | 0.67x | 1.05x | 1.12x | 0.79x | 0.99x | 0.52x | 0.90x |
| `xxhash64` | `idiomatic` | 58.42 us | 237.58 us | 57.70 us | 201.57 us | 405.64 us | 242.44 us | 665.09 us | 57.69 us | 58.42 us | 0.99x | 0.24x | 1.00x | 0.29x | 0.14x | 0.24x | 0.09x | 0.99x |
| `xxhash64` | `optimized` | 58.39 us | 58.02 us | 58.00 us | 190.67 us | 97.79 us | 73.77 us | 111.42 us | 58.06 us | 58.94 us | 0.99x | 1.00x | 1.00x | 0.30x | 0.59x | 0.79x | 0.52x | 0.99x |
| `varint_codec` | `idiomatic` | 1.107 ms | 1.242 ms | 1.142 ms | 1.281 ms | 1.932 ms | 1.295 ms | 1.527 ms | 1.286 ms | 1.230 ms | 1.16x | 1.04x | 1.13x | 1.00x | 0.67x | 0.99x | 0.84x | 1.05x |
| `varint_codec` | `optimized` | 865.74 us | 876.18 us | 877.88 us | 774.43 us | 1.534 ms | 886.30 us | 1.402 ms | 924.54 us | 838.51 us | 1.07x | 1.06x | 1.05x | 1.19x | 0.60x | 1.04x | 0.66x | 1.10x |
| `utf8_count` | `idiomatic` | 163.70 us | 193.66 us | 183.68 us | 133.46 us | 465.68 us | 186.16 us | 343.55 us | 156.69 us | 151.34 us | 0.96x | 0.81x | 0.85x | 1.17x | 0.34x | 0.84x | 0.46x | 1.04x |
| `utf8_count` | `optimized` | 23.73 us | 22.94 us | 23.56 us | 52.33 us | 113.03 us | 27.11 us | 209.62 us | 25.70 us | 27.73 us | 1.08x | 1.12x | 1.09x | 0.49x | 0.23x | 0.95x | 0.12x | 0.93x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 287.18 us | 306.10 us | 317.62 us | 248.25 us | 802.25 us | 362.15 us | 644.34 us | 53.00 us | 50.54 us | 0.18x | 0.17x | 0.17x | 0.21x | 0.07x | 0.15x | 0.08x | 1.05x |
| `knapsack_dp` | `optimized` | 43.52 us | 43.88 us | 41.62 us | 154.09 us | 548.25 us | 53.92 us | 463.78 us | 45.50 us | 42.08 us | 1.05x | 1.04x | 1.09x | 0.30x | 0.08x | 0.84x | 0.10x | 1.08x |
| `edit_distance` | `idiomatic` | 567.65 us | 552.56 us | 530.04 us | 268.86 us | 471.10 us | 602.25 us | 1.184 ms | 296.09 us | 292.68 us | 0.52x | 0.54x | 0.56x | 1.10x | 0.63x | 0.49x | 0.25x | 1.01x |
| `edit_distance` | `optimized` | 12.36 us | 12.07 us | 12.55 us | 12.44 us | 15.87 us | 12.93 us | 18.51 us | 13.54 us | 13.62 us | 1.10x | 1.12x | 1.08x | 1.09x | 0.85x | 1.05x | 0.73x | 0.99x |
| `nqueens_bt` | `idiomatic` | 27.032 ms | 29.660 ms | 28.348 ms | 29.204 ms | 42.395 ms | 29.258 ms | 41.352 ms | 36.297 ms | 37.244 ms | 1.34x | 1.22x | 1.28x | 1.24x | 0.86x | 1.24x | 0.88x | 0.97x |
| `nqueens_bt` | `optimized` | 1.746 ms | 1.753 ms | 1.941 ms | 1.663 ms | 1.878 ms | 1.870 ms | 2.602 ms | 2.102 ms | 2.119 ms | 1.20x | 1.20x | 1.08x | 1.26x | 1.12x | 1.12x | 0.81x | 0.99x |
| `astar_grid` | `idiomatic` | 1.522 ms | 1.081 ms | 1.683 ms | 1.394 ms | 1.895 ms | 1.549 ms | 5.035 ms | 1.502 ms | 2.067 ms | 0.99x | 1.39x | 0.89x | 1.08x | 0.79x | 0.97x | 0.30x | 0.73x |
| `astar_grid` | `optimized` | 930.73 us | 871.55 us | 855.57 us | 977.31 us | 1.964 ms | 1.003 ms | 2.081 ms | 1.051 ms | 995.72 us | 1.13x | 1.21x | 1.23x | 1.08x | 0.54x | 1.05x | 0.51x | 1.06x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.412 ms | 2.537 ms | 2.342 ms | 2.395 ms | 4.170 ms | 2.438 ms | 3.238 ms | 2.680 ms | 2.773 ms | 1.11x | 1.06x | 1.14x | 1.12x | 0.64x | 1.10x | 0.83x | 0.97x |
| `huffman_codec` | `optimized` | 405.93 us | 440.84 us | 421.78 us | 458.21 us | 606.83 us | 466.71 us | 693.26 us | 395.42 us | 521.10 us | 0.97x | 0.90x | 0.94x | 0.86x | 0.65x | 0.85x | 0.57x | 0.76x |
| `hex_codec` | `idiomatic` | 3.391 ms | 3.887 ms | 3.584 ms | 3.226 ms | 4.889 ms | 355.82 us | 4.818 ms | 1.801 ms | 221.74 us | 0.53x | 0.46x | 0.50x | 0.56x | 0.37x | 5.06x | 0.37x | 8.12x |
| `hex_codec` | `optimized` | 403.68 us | 418.59 us | 466.41 us | 425.38 us | 1.301 ms | 414.29 us | 1.116 ms | 160.60 us | 239.98 us | 0.40x | 0.38x | 0.34x | 0.38x | 0.12x | 0.39x | 0.14x | 0.67x |
| `glob_match` | `idiomatic` | 84.225 ms | 102.925 ms | 68.470 ms | 74.971 ms | 161.224 ms | 113.730 ms | 127.288 ms | 37.743 ms | 33.432 ms | 0.45x | 0.37x | 0.55x | 0.50x | 0.23x | 0.33x | 0.30x | 1.13x |
| `glob_match` | `optimized` | 1.547 ms | 1.521 ms | 1.401 ms | 1.323 ms | 2.651 ms | 1.477 ms | 2.028 ms | 1.593 ms | 1.602 ms | 1.03x | 1.05x | 1.14x | 1.20x | 0.60x | 1.08x | 0.79x | 0.99x |
| `ip_cidr_match` | `idiomatic` | 3.131 ms | 3.383 ms | 3.462 ms | 5.038 ms | 6.639 ms | 4.704 ms | 6.547 ms | 3.742 ms | 3.715 ms | 1.19x | 1.11x | 1.08x | 0.74x | 0.56x | 0.80x | 0.57x | 1.01x |
| `ip_cidr_match` | `optimized` | 108.13 us | 112.42 us | 172.81 us | 105.46 us | 303.30 us | 268.67 us | 380.00 us | 108.02 us | 137.53 us | 1.00x | 0.96x | 0.63x | 1.02x | 0.36x | 0.40x | 0.28x | 0.79x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.456 ms | 1.499 ms | 3.409 ms | 1.757 ms | 4.858 ms | 3.726 ms | 4.540 ms | 1.601 ms | 3.499 ms | 0.46x | 1.07x | 0.47x | 0.91x | 0.33x | 0.43x | 0.35x | 0.46x |
| `convex_hull` | `optimized` | 214.81 us | 214.82 us | 244.82 us | 234.98 us | 308.10 us | 220.49 us | 283.64 us | 53.69 us | 269.67 us | 0.25x | 0.25x | 0.22x | 0.23x | 0.17x | 0.24x | 0.19x | 0.20x |
| `aabb_broadphase` | `idiomatic` | 1.623 ms | 2.304 ms | 1.876 ms | 1.899 ms | 2.585 ms | 2.511 ms | 5.247 ms | 279.55 us | 330.56 us | 0.17x | 0.12x | 0.15x | 0.15x | 0.11x | 0.11x | 0.05x | 0.85x |
| `aabb_broadphase` | `optimized` | 17.58 us | 21.57 us | 20.40 us | 20.97 us | 28.43 us | 18.30 us | 41.03 us | 19.35 us | 25.69 us | 1.10x | 0.90x | 0.95x | 0.92x | 0.68x | 1.06x | 0.47x | 0.75x |
| `kdtree_nn` | `idiomatic` | 30.622 ms | 34.320 ms | 30.074 ms | 29.044 ms | 49.473 ms | 31.541 ms | 52.214 ms | 37.611 ms | 34.546 ms | 1.23x | 1.10x | 1.25x | 1.29x | 0.76x | 1.19x | 0.72x | 1.09x |
| `kdtree_nn` | `optimized` | 1.563 ms | 1.447 ms | 1.585 ms | 1.509 ms | 2.686 ms | 1.397 ms | 2.617 ms | 1.495 ms | 1.546 ms | 0.96x | 1.03x | 0.94x | 0.99x | 0.56x | 1.07x | 0.57x | 0.97x |
| `triangle_raster` | `idiomatic` | 1.030 ms | 1.706 ms | 1.759 ms | 1.100 ms | 5.560 ms | 1.808 ms | 6.335 ms | 1.032 ms | 1.028 ms | 1.00x | 0.60x | 0.59x | 0.94x | 0.19x | 0.57x | 0.16x | 1.00x |
| `triangle_raster` | `optimized` | 328.50 us | 328.00 us | 324.02 us | 836.33 us | 1.306 ms | 358.21 us | 2.494 ms | 351.36 us | 379.30 us | 1.07x | 1.07x | 1.08x | 0.42x | 0.27x | 0.98x | 0.14x | 0.93x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.026 ms | 1.089 ms | 1.026 ms | 1.106 ms | 1.899 ms | 1.184 ms | 4.357 ms | 1.159 ms | 1.288 ms | 1.13x | 1.06x | 1.13x | 1.05x | 0.61x | 0.98x | 0.27x | 0.90x |
| `bigint_mul` | `optimized` | 360.10 us | 356.47 us | 320.62 us | 530.89 us | 1.009 ms | 787.50 us | 1.891 ms | 301.70 us | 301.10 us | 0.84x | 0.85x | 0.94x | 0.57x | 0.30x | 0.38x | 0.16x | 1.00x |
| `game_of_life` | `idiomatic` | 13.641 ms | 26.416 ms | 18.520 ms | 13.527 ms | 24.781 ms | 14.155 ms | 43.687 ms | 14.892 ms | 593.68 us | 1.09x | 0.56x | 0.80x | 1.10x | 0.60x | 1.05x | 0.34x | 25.08x |
| `game_of_life` | `optimized` | 101.55 us | 96.36 us | 97.71 us | 450.66 us | 366.90 us | 96.03 us | 846.73 us | 57.00 us | 57.33 us | 0.56x | 0.59x | 0.58x | 0.13x | 0.16x | 0.59x | 0.07x | 0.99x |
| `sparse_spmv` | `idiomatic` | 1.787 ms | 2.865 ms | 1.979 ms | 3.600 ms | 6.427 ms | 2.548 ms | 198.245 ms | 2.663 ms | 2.283 ms | 1.49x | 0.93x | 1.35x | 0.74x | 0.41x | 1.05x | 0.01x | 1.17x |
| `sparse_spmv` | `optimized` | 569.90 us | 573.90 us | 578.48 us | 1.014 ms | 2.826 ms | 947.81 us | 178.376 ms | 602.74 us | 727.57 us | 1.06x | 1.05x | 1.04x | 0.59x | 0.21x | 0.64x | 0.00x | 0.83x |
| `bloom_filter` | `idiomatic` | 1.277 ms | 1.311 ms | 1.238 ms | 1.351 ms | 2.433 ms | 1.429 ms | 2.308 ms | 654.70 us | 680.14 us | 0.51x | 0.50x | 0.53x | 0.48x | 0.27x | 0.46x | 0.28x | 0.96x |
| `bloom_filter` | `optimized` | 571.12 us | 572.40 us | 693.98 us | 754.95 us | 910.94 us | 667.13 us | 1.488 ms | 655.43 us | 811.00 us | 1.15x | 1.15x | 0.94x | 0.87x | 0.72x | 0.98x | 0.44x | 0.81x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 852.37 us | 812.64 us | 1.022 ms | 806.05 us | 1.702 ms | 873.10 us | 1.391 ms | 1.027 ms | 1.038 ms | 1.20x | 1.26x | 1.00x | 1.27x | 0.60x | 1.18x | 0.74x | 0.99x |
| `aho_corasick` | `optimized` | 337.11 us | 345.10 us | 318.19 us | 332.44 us | 662.35 us | 345.08 us | 484.37 us | 363.81 us | 426.42 us | 1.08x | 1.05x | 1.14x | 1.09x | 0.55x | 1.05x | 0.75x | 0.85x |
| `suffix_array` | `idiomatic` | 542.36 us | 655.17 us | 678.33 us | 608.98 us | 1.181 ms | 715.22 us | 1.969 ms | 849.34 us | 815.23 us | 1.57x | 1.30x | 1.25x | 1.39x | 0.72x | 1.19x | 0.43x | 1.04x |
| `suffix_array` | `optimized` | 426.06 us | 425.64 us | 436.58 us | 450.89 us | 1.082 ms | 594.72 us | 1.146 ms | 534.78 us | 568.50 us | 1.26x | 1.26x | 1.22x | 1.19x | 0.49x | 0.90x | 0.47x | 0.94x |
| `regex_nfa` | `idiomatic` | 3.379 ms | 3.379 ms | 2.465 ms | 3.100 ms | 6.956 ms | 3.845 ms | 5.464 ms | 5.922 ms | 3.281 ms | 1.75x | 1.75x | 2.40x | 1.91x | 0.85x | 1.54x | 1.08x | 1.80x |
| `regex_nfa` | `optimized` | 522.76 us | 520.07 us | 506.63 us | 467.07 us | 609.03 us | 527.30 us | 655.03 us | 518.29 us | 499.17 us | 0.99x | 1.00x | 1.02x | 1.11x | 0.85x | 0.98x | 0.79x | 1.04x |
| `sat_dpll` | `idiomatic` | 5.872 ms | 5.649 ms | 5.952 ms | 5.501 ms | 9.061 ms | 6.529 ms | 11.094 ms | 6.071 ms | 5.985 ms | 1.03x | 1.07x | 1.02x | 1.10x | 0.67x | 0.93x | 0.55x | 1.01x |
| `sat_dpll` | `optimized` | 1.030 ms | 1.019 ms | 970.22 us | 1.082 ms | 1.635 ms | 1.110 ms | 1.496 ms | 1.244 ms | 1.148 ms | 1.21x | 1.22x | 1.28x | 1.15x | 0.76x | 1.12x | 0.83x | 1.08x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 593.79 us | 672.30 us | 664.04 us | 1.024 ms | 2.049 ms | 641.36 us | 73.935 ms | 780.34 us | 844.34 us | 1.31x | 1.16x | 1.18x | 0.76x | 0.38x | 1.22x | 0.01x | 0.92x |
| `bilateral_grid` | `optimized` | 409.22 us | 430.93 us | 725.20 us | 760.76 us | 1.574 ms | 481.48 us | 1.467 ms | 768.39 us | 789.71 us | 1.88x | 1.78x | 1.06x | 1.01x | 0.49x | 1.60x | 0.52x | 0.97x |
| `camera_pipe` | `idiomatic` | 2.117 ms | 1.563 ms | 2.050 ms | 2.032 ms | 5.878 ms | 1.472 ms | 7.780 ms | 2.543 ms | 3.072 ms | 1.20x | 1.63x | 1.24x | 1.25x | 0.43x | 1.73x | 0.33x | 0.83x |
| `camera_pipe` | `optimized` | 901.66 us | 894.14 us | 1.704 ms | 1.709 ms | 5.130 ms | 1.481 ms | 5.974 ms | 1.926 ms | 1.785 ms | 2.14x | 2.15x | 1.13x | 1.13x | 0.38x | 1.30x | 0.32x | 1.08x |
| `nl_means` | `idiomatic` | 738.58 us | 1.931 ms | 2.272 ms | 2.345 ms | 5.334 ms | 1.950 ms | 244.729 ms | 1.321 ms | 1.246 ms | 1.79x | 0.68x | 0.58x | 0.56x | 0.25x | 0.68x | 0.01x | 1.06x |
| `nl_means` | `optimized` | 579.11 us | 570.35 us | 585.10 us | 1.438 ms | 1.536 ms | 750.15 us | 170.744 ms | 808.62 us | 729.56 us | 1.40x | 1.42x | 1.38x | 0.56x | 0.53x | 1.08x | 0.00x | 1.11x |
| `jacobi_2d` | `idiomatic` | 1.242 ms | 1.305 ms | 2.598 ms | 2.349 ms | 4.319 ms | 1.015 ms | 265.998 ms | 1.058 ms | 1.148 ms | 0.85x | 0.81x | 0.41x | 0.45x | 0.24x | 1.04x | 0.00x | 0.92x |
| `jacobi_2d` | `optimized` | 939.59 us | 953.69 us | 909.59 us | 2.341 ms | 3.297 ms | 977.83 us | 265.198 ms | 1.035 ms | 1.235 ms | 1.10x | 1.09x | 1.14x | 0.44x | 0.31x | 1.06x | 0.00x | 0.84x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 296.53 us | 332.61 us | 325.25 us | 506.79 us | 1.232 ms | 364.16 us | 2.464 ms | 655.31 us | 401.27 us | 2.21x | 1.97x | 2.01x | 1.29x | 0.53x | 1.80x | 0.27x | 1.63x |
| `blake3` | `optimized` | 74.57 us | 75.32 us | 68.25 us | 297.95 us | 1.147 ms | 108.21 us | 1.312 ms | 108.50 us | 512.92 us | 1.46x | 1.44x | 1.59x | 0.36x | 0.09x | 1.00x | 0.08x | 0.21x |
| `bedcov` | `idiomatic` | 4.252 ms | 4.511 ms | 4.364 ms | 3.969 ms | 5.786 ms | 4.715 ms | 9.251 ms | 7.414 ms | 6.074 ms | 1.74x | 1.64x | 1.70x | 1.87x | 1.28x | 1.57x | 0.80x | 1.22x |
| `bedcov` | `optimized` | 3.750 ms | 3.551 ms | 3.533 ms | 3.234 ms | 5.581 ms | 3.471 ms | 6.252 ms | 4.226 ms | 4.727 ms | 1.13x | 1.19x | 1.20x | 1.31x | 0.76x | 1.22x | 0.68x | 0.89x |
| `gorilla` | `idiomatic` | 1.304 ms | 1.362 ms | 1.564 ms | 1.031 ms | 2.642 ms | 1.067 ms | 4.302 ms | 1.395 ms | 1.534 ms | 1.07x | 1.02x | 0.89x | 1.35x | 0.53x | 1.31x | 0.32x | 0.91x |
| `gorilla` | `optimized` | 847.76 us | 881.33 us | 805.55 us | 887.51 us | 1.983 ms | 888.32 us | 2.929 ms | 1.048 ms | 1.086 ms | 1.24x | 1.19x | 1.30x | 1.18x | 0.53x | 1.18x | 0.36x | 0.96x |
| `fannkuch_redux` | `idiomatic` | 1.494 ms | 1.246 ms | 1.541 ms | 1.181 ms | 1.781 ms | 832.77 us | 1.709 ms | 1.352 ms | 1.409 ms | 0.90x | 1.08x | 0.88x | 1.14x | 0.76x | 1.62x | 0.79x | 0.96x |
| `fannkuch_redux` | `optimized` | 899.86 us | 869.04 us | 810.76 us | 840.78 us | 872.15 us | 765.68 us | 1.053 ms | 906.34 us | 861.34 us | 1.01x | 1.04x | 1.12x | 1.08x | 1.04x | 1.18x | 0.86x | 1.05x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 784.62 us | 1.267 ms | 821.84 us | 889.03 us | 4.206 ms | 964.48 us | 3.663 ms | 1.240 ms | 1.043 ms | 1.58x | 0.98x | 1.51x | 1.39x | 0.29x | 1.29x | 0.34x | 1.19x |
| `richards` | `optimized` | 711.05 us | 647.38 us | 597.86 us | 718.23 us | 1.285 ms | 809.22 us | 1.481 ms | 1.248 ms | 958.85 us | 1.76x | 1.93x | 2.09x | 1.74x | 0.97x | 1.54x | 0.84x | 1.30x |
| `havlak` | `idiomatic` | 811.87 us | 989.72 us | 1.035 ms | 365.40 us | 1.410 ms | 875.17 us | 3.056 ms | 1.285 ms | 941.26 us | 1.58x | 1.30x | 1.24x | 3.52x | 0.91x | 1.47x | 0.42x | 1.37x |
| `havlak` | `optimized` | 380.08 us | 348.39 us | 393.23 us | 384.06 us | 1.211 ms | 426.46 us | 705.90 us | 626.62 us | 525.84 us | 1.65x | 1.80x | 1.59x | 1.63x | 0.52x | 1.47x | 0.89x | 1.19x |
| `conjugate_gradient` | `idiomatic` | 1.381 ms | 1.759 ms | 1.569 ms | 2.137 ms | 3.419 ms | 1.674 ms | 144.763 ms | 1.830 ms | 1.877 ms | 1.33x | 1.04x | 1.17x | 0.86x | 0.54x | 1.09x | 0.01x | 0.97x |
| `conjugate_gradient` | `optimized` | 996.69 us | 986.94 us | 999.27 us | 1.337 ms | 3.149 ms | 1.145 ms | 159.446 ms | 1.214 ms | 1.132 ms | 1.22x | 1.23x | 1.22x | 0.91x | 0.39x | 1.06x | 0.01x | 1.07x |
| `factor_rho` | `idiomatic` | 3.001 ms | 3.037 ms | 3.030 ms | 3.395 ms | 3.133 ms | 3.031 ms | 3.207 ms | 3.364 ms | 3.398 ms | 1.12x | 1.11x | 1.11x | 0.99x | 1.07x | 1.11x | 1.05x | 0.99x |
| `factor_rho` | `optimized` | 1.105 ms | 1.128 ms | 1.101 ms | 1.535 ms | 1.488 ms | 1.104 ms | 2.053 ms | 1.107 ms | 1.271 ms | 1.00x | 0.98x | 1.01x | 0.72x | 0.74x | 1.00x | 0.54x | 0.87x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc).
