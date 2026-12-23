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
| Clang C | 131 | 1.0135× | 41 |
| Rust | 131 | 0.9679× | 47 |
| Zig | 131 | 0.8919× | 54 |
| Upstream Goose | 131 | 0.8002× | 72 |
| Faun | 131 | 0.4419× | 126 |
| Blood | 131 | 0.9353× | 62 |
| UltraLang | 131 | 0.1703× | 126 |
| Dewdrop C (`dew cc`) | 131 | 0.9429× | 79 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.05x | 1.14x | 1.27x | 2.29x | 1.08x | 5.95x | 1.01x | 1.07x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.23x | 1.11x | 2.13x | 1.01x | 5.34x | 0.96x | 0.95x |
| Best-Case Optimized | 64 | 1.00x | 1.02x | 1.05x | 1.45x | 2.48x | 1.17x | 6.67x | 1.07x | 1.22x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.39x | 1.82x | 1.23x | 266.18x | 0.75x | 0.83x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.43x | 1.39x | 2.71x | 1.28x | 13.07x | 1.08x | 1.18x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.22x | 1.20x | 1.91x | 2.30x | 1.20x | 2.09x | 1.21x | 1.31x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 0.99x | 1.09x | 2.20x | 0.81x | 2.76x | 0.60x | 1.37x |
| Graph Algorithms | 6 | 1.00x | 0.99x | 1.20x | 1.13x | 2.74x | 1.27x | 2.89x | 1.14x | 1.51x |
| Standard Library & Data Structures | 9 | 1.00x | 1.07x | 1.34x | 1.16x | 2.24x | 0.94x | 1.82x | 1.01x | 1.06x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 1.52x | 1.41x | 3.65x | 0.98x | 23.27x | 0.99x | 1.18x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.02x | 1.45x | 2.28x | 1.31x | 2.60x | 1.09x | 1.11x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.02x | 1.05x | 1.88x | 1.10x | 2.48x | 0.80x | 0.82x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.08x | 1.00x | 1.04x | 1.98x | 0.94x | 1.86x | 0.83x | 0.66x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.17x | 1.12x | 1.08x | 2.06x | 1.21x | 2.73x | 0.92x | 0.91x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.19x | 1.62x | 2.57x | 1.32x | 10.66x | 0.93x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.01x | 1.00x | 0.98x | 1.83x | 1.00x | 1.83x | 1.22x | 1.15x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 0.81x | 1.16x | 1.52x | 2.80x | 0.87x | 39.50x | 1.35x | 1.64x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.00x | 1.01x | 1.17x | 2.28x | 0.97x | 3.13x | 1.30x | 1.23x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.11x | 1.12x | 1.06x | 2.21x | 1.10x | 6.19x | 1.46x | 1.26x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 406 ms / 41.2 KiB | 2276 ms / 1998.7 KiB | 781 ms / 1219.2 KiB | 560 ms / 111.5 KiB | 289 ms / 65.0 KiB | 7 ms / 226.2 KiB | 15 ms / 112.1 KiB | 15 ms / 226.1 KiB | 33 ms / 139.4 KiB |
| `02_int_crypto` | 476 ms / 33.3 KiB | 2178 ms / 1971.9 KiB | 720 ms / 1191.1 KiB | 520 ms / 99.2 KiB | 311 ms / 76.9 KiB | 7 ms / 222.2 KiB | 15 ms / 114.9 KiB | 20 ms / 206.1 KiB | 41 ms / 131.8 KiB |
| `03_parsing_codecs` | 410 ms / 33.7 KiB | 2219 ms / 1990.6 KiB | 1436 ms / 1425.0 KiB | 659 ms / 99.5 KiB | 244 ms / 82.7 KiB | 7 ms / 246.2 KiB | 7 ms / 68.1 KiB | 24 ms / 226.1 KiB | 33 ms / 127.6 KiB |
| `04_sorting_search` | 369 ms / 29.6 KiB | 2147 ms / 1983.4 KiB | 956 ms / 1215.1 KiB | 516 ms / 95.8 KiB | 156 ms / 64.3 KiB | 8 ms / 310.2 KiB | 5 ms / 51.2 KiB | 42 ms / 441.2 KiB | 29 ms / 115.6 KiB |
| `05_graphs` | 206 ms / 33.3 KiB | 2030 ms / 1969.4 KiB | 784 ms / 1231.3 KiB | 619 ms / 95.0 KiB | 154 ms / 59.4 KiB | 7 ms / 242.2 KiB | 4 ms / 46.3 KiB | 29 ms / 274.1 KiB | 28 ms / 119.5 KiB |
| `06_stdlib_collections` | 440 ms / 33.7 KiB | 2395 ms / 2002.2 KiB | 1038 ms / 1268.1 KiB | 692 ms / 99.5 KiB | 220 ms / 106.5 KiB | 7 ms / 226.2 KiB | 6 ms / 63.6 KiB | 21 ms / 230.1 KiB | 38 ms / 131.6 KiB |
| `07_numerical_linalg` | 380 ms / 33.7 KiB | 2097 ms / 1977.2 KiB | 666 ms / 1168.8 KiB | 438 ms / 95.3 KiB | 187 ms / 49.9 KiB | 8 ms / 226.2 KiB | 12 ms / 83.4 KiB | 14 ms / 202.1 KiB | 29 ms / 123.5 KiB |
| `08_codecs_hashing` | 332 ms / 25.2 KiB | 2058 ms / 1972.7 KiB | 588 ms / 1136.4 KiB | 391 ms / 87.1 KiB | 149 ms / 45.5 KiB | 9 ms / 214.2 KiB | 5 ms / 47.2 KiB | 13 ms / 186.1 KiB | 26 ms / 115.4 KiB |
| `09_dp_search` | 352 ms / 33.6 KiB | 2057 ms / 1978.1 KiB | 659 ms / 1157.5 KiB | 447 ms / 91.2 KiB | 189 ms / 60.8 KiB | 7 ms / 214.2 KiB | 5 ms / 45.3 KiB | 14 ms / 190.1 KiB | 27 ms / 119.6 KiB |
| `10_text_encoding` | 284 ms / 38.4 KiB | 2215 ms / 1984.0 KiB | 837 ms / 1194.4 KiB | 656 ms / 107.9 KiB | 215 ms / 74.4 KiB | 8 ms / 246.2 KiB | 7 ms / 66.0 KiB | 16 ms / 214.1 KiB | 29 ms / 124.0 KiB |
| `11_geometry_spatial` | 403 ms / 38.2 KiB | 2173 ms / 1987.3 KiB | 10592 ms / 4138.6 KiB | 725 ms / 107.5 KiB | 188 ms / 66.4 KiB | 9 ms / 254.2 KiB | 6 ms / 61.2 KiB | 35 ms / 298.1 KiB | 29 ms / 119.4 KiB |
| `12_math_sim` | 476 ms / 38.0 KiB | 2186 ms / 1980.7 KiB | 771 ms / 1187.3 KiB | 444 ms / 95.2 KiB | 201 ms / 65.6 KiB | 7 ms / 226.2 KiB | 13 ms / 95.2 KiB | 15 ms / 202.1 KiB | 33 ms / 123.5 KiB |
| `13_automata_sat` | 309 ms / 38.2 KiB | 2175 ms / 1988.1 KiB | 681 ms / 1166.8 KiB | 811 ms / 103.2 KiB | 290 ms / 114.5 KiB | 8 ms / 238.2 KiB | 6 ms / 66.7 KiB | 18 ms / 222.1 KiB | 32 ms / 124.0 KiB |
| `14_image_halide` | 865 ms / 102.1 KiB | 2365 ms / 2005.3 KiB | 732 ms / 1188.6 KiB | 842 ms / 111.8 KiB | 368 ms / 110.0 KiB | 7 ms / 274.2 KiB | 16 ms / 112.4 KiB | 23 ms / 234.1 KiB | 37 ms / 139.6 KiB |
| `15_crypto_combinatorics` | 492 ms / 37.7 KiB | 2198 ms / 1982.5 KiB | 984 ms / 1292.9 KiB | 977 ms / 111.2 KiB | 347 ms / 105.4 KiB | 7 ms / 238.2 KiB | 16 ms / 115.3 KiB | 22 ms / 234.1 KiB | 38 ms / 135.8 KiB |
| `16_runtime_dispatch` | 497 ms / 42.5 KiB | 2374 ms / 2002.8 KiB | 1013 ms / 1309.4 KiB | 1057 ms / 123.6 KiB | 318 ms / 110.0 KiB | 9 ms / 250.2 KiB | 16 ms / 129.3 KiB | 21 ms / 278.1 KiB | 39 ms / 140.1 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.598 ms | 1.973 ms | 1.432 ms | 2.433 ms | 2.644 ms | 1.533 ms | 808.222 ms | 2.619 ms | 2.456 ms | 1.64x | 1.33x | 1.83x | 1.08x | 0.99x | 1.71x | 0.00x | 1.07x |
| `nbody` | `optimized` | 1.048 ms | 1.059 ms | 1.081 ms | 2.156 ms | 2.413 ms | 1.018 ms | 767.524 ms | 1.105 ms | 1.246 ms | 1.05x | 1.04x | 1.02x | 0.51x | 0.46x | 1.09x | 0.00x | 0.89x |
| `mandelbrot` | `idiomatic` | 8.251 ms | 9.608 ms | 9.679 ms | 9.194 ms | 8.969 ms | 10.007 ms | 534.276 ms | 2.306 ms | 2.304 ms | 0.28x | 0.24x | 0.24x | 0.25x | 0.26x | 0.23x | 0.00x | 1.00x |
| `mandelbrot` | `optimized` | 306.56 us | 333.31 us | 363.95 us | 745.57 us | 572.21 us | 423.17 us | 58.683 ms | 318.95 us | 363.26 us | 1.04x | 0.96x | 0.88x | 0.43x | 0.56x | 0.75x | 0.01x | 0.88x |
| `matmul` | `idiomatic` | 1.519 ms | 1.517 ms | 1.524 ms | 1.723 ms | 2.066 ms | 2.363 ms | 58.529 ms | 200.14 us | 194.69 us | 0.13x | 0.13x | 0.13x | 0.12x | 0.10x | 0.08x | 0.00x | 1.03x |
| `matmul` | `optimized` | 68.16 us | 75.69 us | 68.27 us | 85.97 us | 365.93 us | 183.35 us | 53.966 ms | 68.34 us | 81.04 us | 1.00x | 0.90x | 1.00x | 0.79x | 0.19x | 0.37x | 0.00x | 0.84x |
| `spectral_norm` | `idiomatic` | 6.282 ms | 6.390 ms | 6.493 ms | 6.736 ms | 6.619 ms | 6.758 ms | 1.128 s | 5.514 ms | 5.472 ms | 0.88x | 0.86x | 0.85x | 0.82x | 0.83x | 0.82x | 0.00x | 1.01x |
| `spectral_norm` | `optimized` | 1.542 ms | 1.545 ms | 1.543 ms | 1.558 ms | 2.299 ms | 1.574 ms | 1.077 s | 1.614 ms | 1.561 ms | 1.05x | 1.04x | 1.05x | 1.04x | 0.70x | 1.03x | 0.00x | 1.03x |
| `raytrace_spheres` | `idiomatic` | 485.11 us | 532.41 us | 536.25 us | 605.27 us | 762.33 us | 564.73 us | 111.547 ms | 533.03 us | 624.30 us | 1.10x | 1.00x | 0.99x | 0.88x | 0.70x | 0.94x | 0.00x | 0.85x |
| `raytrace_spheres` | `optimized` | 144.26 us | 132.19 us | 128.22 us | 239.97 us | 406.53 us | 142.17 us | 63.728 ms | 128.62 us | 219.54 us | 0.89x | 0.97x | 1.00x | 0.54x | 0.32x | 0.90x | 0.00x | 0.59x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 706.10 us | 766.14 us | 1.923 ms | 1.084 ms | 2.121 ms | 1.754 ms | 2.509 ms | 662.28 us | 582.34 us | 0.94x | 0.86x | 0.34x | 0.61x | 0.31x | 0.38x | 0.26x | 1.14x |
| `sieve` | `optimized` | 140.28 us | 136.93 us | 268.04 us | 332.16 us | 373.78 us | 234.17 us | 976.21 us | 154.67 us | 166.05 us | 1.10x | 1.13x | 0.58x | 0.47x | 0.41x | 0.66x | 0.16x | 0.93x |
| `sha256` | `idiomatic` | 731.90 us | 732.53 us | 1.244 ms | 719.33 us | 955.54 us | 795.03 us | 4.033 ms | 777.67 us | 892.51 us | 1.06x | 1.06x | 0.62x | 1.08x | 0.81x | 0.98x | 0.19x | 0.87x |
| `sha256` | `optimized` | 643.34 us | 655.26 us | 1.094 ms | 1.048 ms | 1.072 ms | 644.19 us | 2.168 ms | 724.97 us | 1.260 ms | 1.13x | 1.11x | 0.66x | 0.69x | 0.68x | 1.13x | 0.33x | 0.58x |
| `chacha20` | `idiomatic` | 1.269 ms | 1.295 ms | 1.234 ms | 1.801 ms | 3.706 ms | 1.297 ms | 10.990 ms | 1.595 ms | 1.498 ms | 1.26x | 1.23x | 1.29x | 0.89x | 0.43x | 1.23x | 0.15x | 1.06x |
| `chacha20` | `optimized` | 258.17 us | 259.54 us | 258.98 us | 284.33 us | 2.302 ms | 263.81 us | 4.008 ms | 275.14 us | 332.15 us | 1.07x | 1.06x | 1.06x | 0.97x | 0.12x | 1.04x | 0.07x | 0.83x |
| `fft` | `idiomatic` | 132.48 us | 138.74 us | 143.89 us | 127.32 us | 403.34 us | 166.72 us | 15.174 ms | 137.61 us | 141.86 us | 1.04x | 0.99x | 0.96x | 1.08x | 0.34x | 0.83x | 0.01x | 0.97x |
| `fft` | `optimized` | 57.44 us | 54.91 us | 63.64 us | 93.70 us | 121.23 us | 71.66 us | 6.898 ms | 63.93 us | 57.80 us | 1.11x | 1.16x | 1.00x | 0.68x | 0.53x | 0.89x | 0.01x | 1.11x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 120.01 us | 61.37 us | 89.04 us | 132.85 us | 152.32 us | 95.10 us | 194.97 us | 104.27 us | 111.41 us | 0.87x | 1.70x | 1.17x | 0.78x | 0.68x | 1.10x | 0.53x | 0.94x |
| `json_parse` | `optimized` | 55.81 us | 53.90 us | 57.32 us | 121.25 us | 110.48 us | 60.12 us | 154.72 us | 83.36 us | 73.41 us | 1.49x | 1.55x | 1.45x | 0.69x | 0.75x | 1.39x | 0.54x | 1.14x |
| `csv_parse` | `idiomatic` | 423.91 us | 624.76 us | 454.11 us | 746.57 us | 708.12 us | 656.80 us | 796.23 us | 369.19 us | 469.77 us | 0.87x | 0.59x | 0.81x | 0.49x | 0.52x | 0.56x | 0.46x | 0.79x |
| `csv_parse` | `optimized` | 224.79 us | 219.44 us | 346.94 us | 697.64 us | 514.22 us | 270.42 us | 731.43 us | 260.24 us | 230.88 us | 1.16x | 1.19x | 0.75x | 0.37x | 0.51x | 0.96x | 0.36x | 1.13x |
| `base64` | `idiomatic` | 226.53 us | 296.51 us | 220.83 us | 385.22 us | 485.01 us | 299.72 us | 474.18 us | 315.39 us | 213.54 us | 1.39x | 1.06x | 1.43x | 0.82x | 0.65x | 1.05x | 0.67x | 1.48x |
| `base64` | `optimized` | 203.34 us | 204.38 us | 205.88 us | 236.63 us | 505.17 us | 218.84 us | 320.44 us | 137.67 us | 205.74 us | 0.68x | 0.67x | 0.67x | 0.58x | 0.27x | 0.63x | 0.43x | 0.67x |
| `lz_compress` | `idiomatic` | 195.21 us | 399.59 us | 204.22 us | 395.31 us | 660.14 us | 285.85 us | 530.93 us | 272.15 us | 476.31 us | 1.39x | 0.68x | 1.33x | 0.69x | 0.41x | 0.95x | 0.51x | 0.57x |
| `lz_compress` | `optimized` | 174.94 us | 216.36 us | 170.90 us | 319.99 us | 563.12 us | 183.23 us | 223.54 us | 241.68 us | 360.03 us | 1.38x | 1.12x | 1.41x | 0.76x | 0.43x | 1.32x | 1.08x | 0.67x |
| `expr_eval` | `idiomatic` | 262.47 us | 497.64 us | 664.22 us | 660.90 us | 967.09 us | 353.67 us | 565.68 us | 398.20 us | 394.85 us | 1.52x | 0.80x | 0.60x | 0.60x | 0.41x | 1.13x | 0.70x | 1.01x |
| `expr_eval` | `optimized` | 212.24 us | 349.73 us | 395.48 us | 553.79 us | 438.15 us | 277.71 us | 506.13 us | 387.60 us | 327.31 us | 1.83x | 1.11x | 0.98x | 0.70x | 0.88x | 1.40x | 0.77x | 1.18x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.903 ms | 964.90 us | 3.927 ms | 1.583 ms | 5.036 ms | 795.18 us | 5.279 ms | 1.045 ms | 4.058 ms | 0.27x | 1.08x | 0.27x | 0.66x | 0.21x | 1.31x | 0.20x | 0.26x |
| `sort_u64` | `optimized` | 483.69 us | 500.29 us | 488.50 us | 616.92 us | 1.290 ms | 590.25 us | 1.114 ms | 392.52 us | 636.96 us | 0.81x | 0.78x | 0.80x | 0.64x | 0.30x | 0.66x | 0.35x | 0.62x |
| `sort_u32` | `idiomatic` | 3.837 ms | 953.14 us | 3.578 ms | 1.431 ms | 4.609 ms | 489.19 us | 5.506 ms | 942.56 us | 4.038 ms | 0.25x | 0.99x | 0.26x | 0.66x | 0.20x | 1.93x | 0.17x | 0.23x |
| `sort_u32` | `optimized` | 311.14 us | 311.23 us | 302.14 us | 386.67 us | 833.62 us | 345.36 us | 956.71 us | 330.12 us | 489.40 us | 1.06x | 1.06x | 1.09x | 0.85x | 0.40x | 0.96x | 0.35x | 0.67x |
| `binary_search` | `idiomatic` | 6.533 ms | 6.442 ms | 6.695 ms | 6.649 ms | 10.986 ms | 6.531 ms | 7.243 ms | 6.719 ms | 7.332 ms | 1.03x | 1.04x | 1.00x | 1.01x | 0.61x | 1.03x | 0.93x | 0.92x |
| `binary_search` | `optimized` | 1.906 ms | 1.876 ms | 1.902 ms | 2.093 ms | 2.931 ms | 6.593 ms | 7.533 ms | 1.942 ms | 1.959 ms | 1.02x | 1.03x | 1.02x | 0.93x | 0.66x | 0.29x | 0.26x | 0.99x |
| `string_search` | `idiomatic` | 2.773 ms | 4.006 ms | 2.696 ms | 2.465 ms | 5.390 ms | 3.277 ms | 6.448 ms | 1.399 ms | 7.929 ms | 0.50x | 0.35x | 0.52x | 0.57x | 0.26x | 0.43x | 0.22x | 0.18x |
| `string_search` | `optimized` | 254.81 us | 255.86 us | 258.33 us | 2.106 ms | 2.534 ms | 342.51 us | 6.063 ms | 142.77 us | 426.99 us | 0.56x | 0.56x | 0.55x | 0.07x | 0.06x | 0.42x | 0.02x | 0.33x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 503.08 us | 722.31 us | 877.49 us | 854.47 us | 1.134 ms | 543.10 us | 1.551 ms | 957.95 us | 920.27 us | 1.90x | 1.33x | 1.09x | 1.12x | 0.84x | 1.76x | 0.62x | 1.04x |
| `dijkstra` | `optimized` | 372.55 us | 370.61 us | 370.29 us | 401.38 us | 949.18 us | 445.56 us | 1.073 ms | 397.25 us | 424.10 us | 1.07x | 1.07x | 1.07x | 0.99x | 0.42x | 0.89x | 0.37x | 0.94x |
| `kruskal_mst` | `idiomatic` | 2.435 ms | 696.16 us | 2.459 ms | 958.85 us | 4.149 ms | 2.186 ms | 3.545 ms | 805.55 us | 2.522 ms | 0.33x | 1.16x | 0.33x | 0.84x | 0.19x | 0.37x | 0.23x | 0.32x |
| `kruskal_mst` | `optimized` | 202.47 us | 197.51 us | 205.97 us | 226.87 us | 762.55 us | 256.92 us | 508.32 us | 226.97 us | 270.58 us | 1.12x | 1.15x | 1.10x | 1.00x | 0.30x | 0.88x | 0.45x | 0.84x |
| `graph_scc_bfs` | `idiomatic` | 255.23 us | 368.59 us | 489.59 us | 414.92 us | 794.79 us | 385.67 us | 1.095 ms | 616.47 us | 485.57 us | 2.42x | 1.67x | 1.26x | 1.49x | 0.78x | 1.60x | 0.56x | 1.27x |
| `graph_scc_bfs` | `optimized` | 116.75 us | 196.80 us | 100.47 us | 181.79 us | 433.60 us | 220.14 us | 492.50 us | 139.03 us | 249.70 us | 1.19x | 0.71x | 1.38x | 0.76x | 0.32x | 0.63x | 0.28x | 0.56x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.419 ms | 1.918 ms | 4.596 ms | 2.322 ms | 5.921 ms | 1.432 ms | 4.162 ms | 2.672 ms | 3.309 ms | 0.78x | 1.39x | 0.58x | 1.15x | 0.45x | 1.87x | 0.64x | 0.81x |
| `hashmap_u64` | `optimized` | 1.071 ms | 1.083 ms | 1.071 ms | 1.133 ms | 3.263 ms | 1.265 ms | 1.672 ms | 1.129 ms | 1.272 ms | 1.05x | 1.04x | 1.05x | 1.00x | 0.35x | 0.89x | 0.68x | 0.89x |
| `hashmap_str` | `idiomatic` | 385.62 us | 1.709 ms | 332.21 us | 278.99 us | 2.108 ms | 462.73 us | 1.405 ms | 455.93 us | 654.77 us | 1.18x | 0.27x | 1.37x | 1.63x | 0.22x | 0.99x | 0.32x | 0.70x |
| `hashmap_str` | `optimized` | 169.00 us | 158.42 us | 151.25 us | 247.73 us | 376.31 us | 166.30 us | 302.20 us | 157.27 us | 171.03 us | 0.93x | 0.99x | 1.04x | 0.63x | 0.42x | 0.95x | 0.52x | 0.92x |
| `btree_ordered` | `stdlib` | 4.267 ms | 3.646 ms | 4.474 ms | 4.228 ms | 8.752 ms | 4.842 ms | 6.924 ms | 3.754 ms | 4.785 ms | 0.88x | 1.03x | 0.84x | 0.89x | 0.43x | 0.78x | 0.54x | 0.78x |
| `bitset_ops` | `idiomatic` | 752.39 us | 763.03 us | 2.179 ms | 2.980 ms | 5.579 ms | 770.82 us | 4.189 ms | 553.66 us | 586.01 us | 0.74x | 0.73x | 0.25x | 0.19x | 0.10x | 0.72x | 0.13x | 0.94x |
| `bitset_ops` | `optimized` | 575.48 us | 565.13 us | 576.51 us | 478.45 us | 613.40 us | 430.35 us | 695.91 us | 467.62 us | 581.60 us | 0.81x | 0.83x | 0.81x | 0.98x | 0.76x | 1.09x | 0.67x | 0.80x |
| `lru_cache` | `stdlib` | 611.37 us | 734.99 us | 2.688 ms | 931.13 us | 1.022 ms | 868.21 us | 1.247 ms | 1.747 ms | 863.94 us | 2.86x | 2.38x | 0.65x | 1.88x | 1.71x | 2.01x | 1.40x | 2.02x |
| `fenwick_tree` | `stdlib` | 3.637 ms | 2.888 ms | 3.666 ms | 3.676 ms | 2.958 ms | 2.857 ms | 2.893 ms | 2.831 ms | 2.573 ms | 0.78x | 0.98x | 0.77x | 0.77x | 0.96x | 0.99x | 0.98x | 1.10x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 112.15 us | 364.89 us | 236.06 us | 191.21 us | 410.08 us | 105.85 us | 26.861 ms | 158.76 us | 170.16 us | 1.42x | 0.44x | 0.67x | 0.83x | 0.39x | 1.50x | 0.01x | 0.93x |
| `lu_solve` | `optimized` | 87.75 us | 81.47 us | 71.84 us | 180.77 us | 308.75 us | 86.52 us | 24.464 ms | 102.60 us | 99.71 us | 1.17x | 1.26x | 1.43x | 0.57x | 0.33x | 1.19x | 0.00x | 1.03x |
| `conv2d_blur` | `idiomatic` | 266.80 us | 268.64 us | 867.08 us | 567.32 us | 2.064 ms | 160.20 us | 2.986 ms | 181.94 us | 187.34 us | 0.68x | 0.68x | 0.21x | 0.32x | 0.09x | 1.14x | 0.06x | 0.97x |
| `conv2d_blur` | `optimized` | 114.82 us | 108.66 us | 111.45 us | 123.64 us | 436.82 us | 152.17 us | 2.001 ms | 101.82 us | 138.93 us | 0.89x | 0.94x | 0.91x | 0.82x | 0.23x | 0.67x | 0.05x | 0.73x |
| `prefix_hist` | `idiomatic` | 125.11 us | 139.46 us | 731.18 us | 139.19 us | 828.66 us | 138.41 us | 1.056 ms | 101.50 us | 179.82 us | 0.81x | 0.73x | 0.14x | 0.73x | 0.12x | 0.73x | 0.10x | 0.56x |
| `prefix_hist` | `optimized` | 96.11 us | 97.64 us | 103.97 us | 91.91 us | 247.04 us | 131.66 us | 349.02 us | 121.37 us | 131.26 us | 1.26x | 1.24x | 1.17x | 1.32x | 0.49x | 0.92x | 0.35x | 0.92x |
| `monte_carlo_pi` | `idiomatic` | 3.850 ms | 3.207 ms | 3.205 ms | 3.744 ms | 9.202 ms | 3.216 ms | 183.856 ms | 4.407 ms | 4.356 ms | 1.14x | 1.37x | 1.38x | 1.18x | 0.48x | 1.37x | 0.02x | 1.01x |
| `monte_carlo_pi` | `optimized` | 1.359 ms | 1.358 ms | 1.364 ms | 2.481 ms | 2.781 ms | 1.230 ms | 6.130 ms | 1.064 ms | 1.605 ms | 0.78x | 0.78x | 0.78x | 0.43x | 0.38x | 0.86x | 0.17x | 0.66x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.795 ms | 1.789 ms | 1.794 ms | 1.789 ms | 2.022 ms | 1.798 ms | 2.040 ms | 1.799 ms | 1.846 ms | 1.00x | 1.01x | 1.00x | 1.01x | 0.89x | 1.00x | 0.88x | 0.97x |
| `crc32` | `optimized` | 323.76 us | 493.99 us | 317.95 us | 296.21 us | 422.51 us | 333.37 us | 641.48 us | 329.98 us | 368.85 us | 1.02x | 0.67x | 1.04x | 1.11x | 0.78x | 0.99x | 0.51x | 0.89x |
| `xxhash64` | `idiomatic` | 58.10 us | 236.11 us | 57.64 us | 200.48 us | 405.31 us | 241.44 us | 662.92 us | 57.82 us | 58.38 us | 1.00x | 0.24x | 1.00x | 0.29x | 0.14x | 0.24x | 0.09x | 0.99x |
| `xxhash64` | `optimized` | 57.79 us | 57.63 us | 57.66 us | 189.25 us | 97.29 us | 73.94 us | 111.05 us | 58.41 us | 58.40 us | 1.01x | 1.01x | 1.01x | 0.31x | 0.60x | 0.79x | 0.53x | 1.00x |
| `varint_codec` | `idiomatic` | 1.100 ms | 1.252 ms | 1.141 ms | 1.278 ms | 1.928 ms | 1.291 ms | 1.520 ms | 1.282 ms | 1.225 ms | 1.16x | 1.02x | 1.12x | 1.00x | 0.66x | 0.99x | 0.84x | 1.05x |
| `varint_codec` | `optimized` | 860.89 us | 874.22 us | 876.17 us | 774.87 us | 1.535 ms | 880.93 us | 1.394 ms | 916.50 us | 835.62 us | 1.06x | 1.05x | 1.05x | 1.18x | 0.60x | 1.04x | 0.66x | 1.10x |
| `utf8_count` | `idiomatic` | 162.27 us | 192.65 us | 183.38 us | 130.53 us | 464.75 us | 183.33 us | 346.96 us | 238.29 us | 242.53 us | 1.47x | 1.24x | 1.30x | 1.83x | 0.51x | 1.30x | 0.69x | 0.98x |
| `utf8_count` | `optimized` | 23.71 us | 22.96 us | 23.46 us | 52.34 us | 113.44 us | 27.00 us | 208.89 us | 25.72 us | 27.65 us | 1.08x | 1.12x | 1.10x | 0.49x | 0.23x | 0.95x | 0.12x | 0.93x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 287.60 us | 301.88 us | 317.03 us | 259.39 us | 816.25 us | 363.11 us | 643.94 us | 52.80 us | 50.42 us | 0.18x | 0.17x | 0.17x | 0.20x | 0.06x | 0.15x | 0.08x | 1.05x |
| `knapsack_dp` | `optimized` | 43.06 us | 43.35 us | 41.43 us | 153.72 us | 544.38 us | 54.54 us | 460.46 us | 44.21 us | 41.89 us | 1.03x | 1.02x | 1.07x | 0.29x | 0.08x | 0.81x | 0.10x | 1.06x |
| `edit_distance` | `idiomatic` | 562.49 us | 552.64 us | 530.09 us | 268.15 us | 440.49 us | 600.18 us | 1.182 ms | 304.42 us | 292.76 us | 0.54x | 0.55x | 0.57x | 1.14x | 0.69x | 0.51x | 0.26x | 1.04x |
| `edit_distance` | `optimized` | 12.34 us | 12.11 us | 12.49 us | 12.44 us | 15.84 us | 12.62 us | 18.52 us | 13.50 us | 13.71 us | 1.09x | 1.11x | 1.08x | 1.09x | 0.85x | 1.07x | 0.73x | 0.98x |
| `nqueens_bt` | `idiomatic` | 28.269 ms | 29.876 ms | 28.231 ms | 28.406 ms | 42.345 ms | 28.518 ms | 41.471 ms | 31.811 ms | 32.642 ms | 1.13x | 1.06x | 1.13x | 1.12x | 0.75x | 1.12x | 0.77x | 0.97x |
| `nqueens_bt` | `optimized` | 1.744 ms | 1.762 ms | 1.943 ms | 1.649 ms | 1.879 ms | 1.864 ms | 2.597 ms | 2.102 ms | 2.112 ms | 1.21x | 1.19x | 1.08x | 1.27x | 1.12x | 1.13x | 0.81x | 1.00x |
| `astar_grid` | `idiomatic` | 1.519 ms | 1.080 ms | 1.680 ms | 1.390 ms | 1.887 ms | 1.570 ms | 5.821 ms | 1.506 ms | 2.068 ms | 0.99x | 1.39x | 0.90x | 1.08x | 0.80x | 0.96x | 0.26x | 0.73x |
| `astar_grid` | `optimized` | 912.62 us | 889.83 us | 850.91 us | 987.84 us | 1.953 ms | 994.27 us | 2.071 ms | 1.035 ms | 990.03 us | 1.13x | 1.16x | 1.22x | 1.05x | 0.53x | 1.04x | 0.50x | 1.04x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.417 ms | 2.533 ms | 2.342 ms | 2.385 ms | 4.166 ms | 2.426 ms | 3.415 ms | 2.713 ms | 2.779 ms | 1.12x | 1.07x | 1.16x | 1.14x | 0.65x | 1.12x | 0.79x | 0.98x |
| `huffman_codec` | `optimized` | 388.43 us | 443.61 us | 423.75 us | 457.22 us | 606.85 us | 463.93 us | 689.35 us | 396.31 us | 520.99 us | 1.02x | 0.89x | 0.94x | 0.87x | 0.65x | 0.85x | 0.57x | 0.76x |
| `hex_codec` | `idiomatic` | 3.383 ms | 3.883 ms | 3.567 ms | 3.227 ms | 4.893 ms | 354.35 us | 4.927 ms | 1.802 ms | 220.47 us | 0.53x | 0.46x | 0.51x | 0.56x | 0.37x | 5.09x | 0.37x | 8.17x |
| `hex_codec` | `optimized` | 401.55 us | 418.93 us | 467.43 us | 424.94 us | 1.299 ms | 409.47 us | 1.114 ms | 181.66 us | 238.37 us | 0.45x | 0.43x | 0.39x | 0.43x | 0.14x | 0.44x | 0.16x | 0.76x |
| `glob_match` | `idiomatic` | 89.482 ms | 103.414 ms | 67.849 ms | 73.916 ms | 160.805 ms | 112.221 ms | 129.012 ms | 38.107 ms | 33.210 ms | 0.43x | 0.37x | 0.56x | 0.52x | 0.24x | 0.34x | 0.30x | 1.15x |
| `glob_match` | `optimized` | 1.526 ms | 1.520 ms | 1.396 ms | 1.324 ms | 2.652 ms | 1.489 ms | 2.047 ms | 1.610 ms | 1.593 ms | 1.05x | 1.06x | 1.15x | 1.22x | 0.61x | 1.08x | 0.79x | 1.01x |
| `ip_cidr_match` | `idiomatic` | 3.123 ms | 3.389 ms | 3.444 ms | 5.043 ms | 6.642 ms | 4.692 ms | 6.626 ms | 5.344 ms | 3.779 ms | 1.71x | 1.58x | 1.55x | 1.06x | 0.80x | 1.14x | 0.81x | 1.41x |
| `ip_cidr_match` | `optimized` | 107.70 us | 114.35 us | 110.97 us | 107.26 us | 304.98 us | 287.03 us | 374.18 us | 117.15 us | 140.05 us | 1.09x | 1.02x | 1.06x | 1.09x | 0.38x | 0.41x | 0.31x | 0.84x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.476 ms | 1.531 ms | 3.488 ms | 1.765 ms | 4.842 ms | 4.251 ms | 4.581 ms | 2.173 ms | 3.473 ms | 0.63x | 1.42x | 0.62x | 1.23x | 0.45x | 0.51x | 0.47x | 0.63x |
| `convex_hull` | `optimized` | 218.22 us | 220.51 us | 251.69 us | 235.34 us | 308.42 us | 243.79 us | 287.98 us | 65.72 us | 272.22 us | 0.30x | 0.30x | 0.26x | 0.28x | 0.21x | 0.27x | 0.23x | 0.24x |
| `aabb_broadphase` | `idiomatic` | 1.619 ms | 2.366 ms | 1.899 ms | 1.933 ms | 2.593 ms | 2.636 ms | 5.322 ms | 353.19 us | 331.23 us | 0.22x | 0.15x | 0.19x | 0.18x | 0.14x | 0.13x | 0.07x | 1.07x |
| `aabb_broadphase` | `optimized` | 17.89 us | 21.82 us | 20.11 us | 20.64 us | 28.64 us | 20.04 us | 46.60 us | 19.51 us | 25.76 us | 1.09x | 0.89x | 0.97x | 0.95x | 0.68x | 0.97x | 0.42x | 0.76x |
| `kdtree_nn` | `idiomatic` | 30.786 ms | 36.196 ms | 30.252 ms | 29.040 ms | 51.042 ms | 32.492 ms | 54.417 ms | 40.016 ms | 34.704 ms | 1.30x | 1.11x | 1.32x | 1.38x | 0.78x | 1.23x | 0.74x | 1.15x |
| `kdtree_nn` | `optimized` | 1.563 ms | 1.584 ms | 1.593 ms | 1.512 ms | 2.771 ms | 1.403 ms | 2.740 ms | 2.271 ms | 1.550 ms | 1.45x | 1.43x | 1.43x | 1.50x | 0.82x | 1.62x | 0.83x | 1.47x |
| `triangle_raster` | `idiomatic` | 1.038 ms | 1.999 ms | 1.761 ms | 1.102 ms | 5.642 ms | 1.837 ms | 6.379 ms | 3.053 ms | 1.068 ms | 2.94x | 1.53x | 1.73x | 2.77x | 0.54x | 1.66x | 0.48x | 2.86x |
| `triangle_raster` | `optimized` | 332.27 us | 644.15 us | 324.37 us | 860.93 us | 1.359 ms | 363.14 us | 3.607 ms | 705.91 us | 385.76 us | 2.12x | 1.10x | 2.18x | 0.82x | 0.52x | 1.94x | 0.20x | 1.83x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.027 ms | 1.093 ms | 1.033 ms | 1.119 ms | 1.885 ms | 1.186 ms | 4.420 ms | 1.168 ms | 1.289 ms | 1.14x | 1.07x | 1.13x | 1.04x | 0.62x | 0.98x | 0.26x | 0.91x |
| `bigint_mul` | `optimized` | 359.61 us | 357.05 us | 334.20 us | 564.09 us | 1.021 ms | 786.71 us | 3.038 ms | 299.81 us | 301.73 us | 0.83x | 0.84x | 0.90x | 0.53x | 0.29x | 0.38x | 0.10x | 0.99x |
| `game_of_life` | `idiomatic` | 13.672 ms | 26.283 ms | 18.955 ms | 14.196 ms | 24.867 ms | 14.179 ms | 46.324 ms | 14.927 ms | 591.55 us | 1.09x | 0.57x | 0.79x | 1.05x | 0.60x | 1.05x | 0.32x | 25.23x |
| `game_of_life` | `optimized` | 101.72 us | 97.03 us | 100.16 us | 475.31 us | 366.37 us | 97.11 us | 851.41 us | 57.13 us | 57.42 us | 0.56x | 0.59x | 0.57x | 0.12x | 0.16x | 0.59x | 0.07x | 0.99x |
| `sparse_spmv` | `idiomatic` | 1.756 ms | 2.850 ms | 2.366 ms | 3.966 ms | 6.489 ms | 2.683 ms | 197.847 ms | 2.645 ms | 2.248 ms | 1.51x | 0.93x | 1.12x | 0.67x | 0.41x | 0.99x | 0.01x | 1.18x |
| `sparse_spmv` | `optimized` | 572.18 us | 566.41 us | 858.44 us | 1.027 ms | 2.908 ms | 1.015 ms | 178.280 ms | 608.57 us | 720.78 us | 1.06x | 1.07x | 0.71x | 0.59x | 0.21x | 0.60x | 0.00x | 0.84x |
| `bloom_filter` | `idiomatic` | 1.279 ms | 1.308 ms | 1.536 ms | 1.354 ms | 2.438 ms | 1.474 ms | 2.305 ms | 655.49 us | 688.32 us | 0.51x | 0.50x | 0.43x | 0.48x | 0.27x | 0.44x | 0.28x | 0.95x |
| `bloom_filter` | `optimized` | 579.91 us | 602.38 us | 777.50 us | 755.53 us | 917.19 us | 689.98 us | 1.486 ms | 669.62 us | 813.17 us | 1.15x | 1.11x | 0.86x | 0.89x | 0.73x | 0.97x | 0.45x | 0.82x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 848.72 us | 813.32 us | 1.023 ms | 808.58 us | 1.690 ms | 819.65 us | 1.408 ms | 1.021 ms | 1.052 ms | 1.20x | 1.26x | 1.00x | 1.26x | 0.60x | 1.25x | 0.73x | 0.97x |
| `aho_corasick` | `optimized` | 342.24 us | 337.75 us | 320.57 us | 328.02 us | 662.08 us | 321.99 us | 486.56 us | 361.46 us | 426.88 us | 1.06x | 1.07x | 1.13x | 1.10x | 0.55x | 1.12x | 0.74x | 0.85x |
| `suffix_array` | `idiomatic` | 548.21 us | 654.06 us | 678.76 us | 605.63 us | 1.185 ms | 570.78 us | 1.961 ms | 763.64 us | 812.30 us | 1.39x | 1.17x | 1.13x | 1.26x | 0.64x | 1.34x | 0.39x | 0.94x |
| `suffix_array` | `optimized` | 427.84 us | 428.87 us | 444.87 us | 449.57 us | 1.086 ms | 488.63 us | 1.154 ms | 538.65 us | 566.05 us | 1.26x | 1.26x | 1.21x | 1.20x | 0.50x | 1.10x | 0.47x | 0.95x |
| `regex_nfa` | `idiomatic` | 3.374 ms | 3.377 ms | 2.468 ms | 3.097 ms | 6.980 ms | 2.573 ms | 5.459 ms | 5.754 ms | 3.260 ms | 1.71x | 1.70x | 2.33x | 1.86x | 0.82x | 2.24x | 1.05x | 1.77x |
| `regex_nfa` | `optimized` | 528.64 us | 519.28 us | 512.49 us | 469.18 us | 607.53 us | 526.11 us | 658.12 us | 516.68 us | 498.45 us | 0.98x | 1.00x | 1.01x | 1.10x | 0.85x | 0.98x | 0.79x | 1.04x |
| `sat_dpll` | `idiomatic` | 5.874 ms | 5.704 ms | 5.915 ms | 5.481 ms | 9.086 ms | 6.507 ms | 11.075 ms | 6.415 ms | 5.968 ms | 1.09x | 1.12x | 1.08x | 1.17x | 0.71x | 0.99x | 0.58x | 1.07x |
| `sat_dpll` | `optimized` | 1.029 ms | 1.018 ms | 967.09 us | 1.081 ms | 1.638 ms | 1.107 ms | 1.497 ms | 1.256 ms | 1.148 ms | 1.22x | 1.23x | 1.30x | 1.16x | 0.77x | 1.13x | 0.84x | 1.09x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 779.08 us | 674.94 us | 669.73 us | 1.507 ms | 2.040 ms | 632.11 us | 74.260 ms | 1.391 ms | 1.393 ms | 1.78x | 2.06x | 2.08x | 0.92x | 0.68x | 2.20x | 0.02x | 1.00x |
| `bilateral_grid` | `optimized` | 538.50 us | 434.01 us | 735.31 us | 877.29 us | 1.581 ms | 473.90 us | 1.453 ms | 941.89 us | 1.213 ms | 1.75x | 2.17x | 1.28x | 1.07x | 0.60x | 1.99x | 0.65x | 0.78x |
| `camera_pipe` | `idiomatic` | 3.034 ms | 1.555 ms | 2.161 ms | 2.103 ms | 5.915 ms | 1.479 ms | 7.958 ms | 4.465 ms | 4.651 ms | 1.47x | 2.87x | 2.07x | 2.12x | 0.75x | 3.02x | 0.56x | 0.96x |
| `camera_pipe` | `optimized` | 1.570 ms | 925.08 us | 1.806 ms | 1.730 ms | 5.121 ms | 1.504 ms | 6.173 ms | 2.095 ms | 2.700 ms | 1.33x | 2.26x | 1.16x | 1.21x | 0.41x | 1.39x | 0.34x | 0.78x |
| `nl_means` | `idiomatic` | 1.164 ms | 1.939 ms | 2.314 ms | 2.339 ms | 5.349 ms | 1.946 ms | 251.217 ms | 2.789 ms | 2.168 ms | 2.40x | 1.44x | 1.21x | 1.19x | 0.52x | 1.43x | 0.01x | 1.29x |
| `nl_means` | `optimized` | 712.79 us | 570.51 us | 581.82 us | 1.442 ms | 1.537 ms | 732.24 us | 177.494 ms | 803.91 us | 1.116 ms | 1.13x | 1.41x | 1.38x | 0.56x | 0.52x | 1.10x | 0.00x | 0.72x |
| `jacobi_2d` | `idiomatic` | 1.599 ms | 1.299 ms | 3.525 ms | 2.352 ms | 4.313 ms | 1.064 ms | 283.185 ms | 1.121 ms | 1.665 ms | 0.70x | 0.86x | 0.32x | 0.48x | 0.26x | 1.05x | 0.00x | 0.67x |
| `jacobi_2d` | `optimized` | 1.150 ms | 915.88 us | 1.120 ms | 2.331 ms | 3.296 ms | 982.97 us | 269.875 ms | 1.112 ms | 1.892 ms | 0.97x | 1.21x | 0.99x | 0.48x | 0.34x | 1.13x | 0.00x | 0.59x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 300.24 us | 332.53 us | 328.61 us | 506.32 us | 1.227 ms | 361.99 us | 2.467 ms | 642.18 us | 401.25 us | 2.14x | 1.93x | 1.95x | 1.27x | 0.52x | 1.77x | 0.26x | 1.60x |
| `blake3` | `optimized` | 74.24 us | 75.42 us | 68.22 us | 299.19 us | 1.148 ms | 108.52 us | 1.381 ms | 108.50 us | 118.35 us | 1.46x | 1.44x | 1.59x | 0.36x | 0.09x | 1.00x | 0.08x | 0.92x |
| `bedcov` | `idiomatic` | 4.219 ms | 4.405 ms | 4.350 ms | 3.993 ms | 5.721 ms | 4.710 ms | 9.264 ms | 7.437 ms | 6.084 ms | 1.76x | 1.69x | 1.71x | 1.86x | 1.30x | 1.58x | 0.80x | 1.22x |
| `bedcov` | `optimized` | 3.627 ms | 3.566 ms | 3.515 ms | 3.247 ms | 5.481 ms | 3.427 ms | 6.350 ms | 4.159 ms | 4.713 ms | 1.15x | 1.17x | 1.18x | 1.28x | 0.76x | 1.21x | 0.65x | 0.88x |
| `gorilla` | `idiomatic` | 1.304 ms | 1.373 ms | 1.559 ms | 1.031 ms | 2.649 ms | 1.069 ms | 4.339 ms | 1.394 ms | 1.514 ms | 1.07x | 1.02x | 0.89x | 1.35x | 0.53x | 1.30x | 0.32x | 0.92x |
| `gorilla` | `optimized` | 851.78 us | 886.11 us | 805.13 us | 888.28 us | 1.985 ms | 890.70 us | 2.927 ms | 1.099 ms | 1.066 ms | 1.29x | 1.24x | 1.36x | 1.24x | 0.55x | 1.23x | 0.38x | 1.03x |
| `fannkuch_redux` | `idiomatic` | 1.472 ms | 1.245 ms | 1.520 ms | 1.182 ms | 1.780 ms | 829.22 us | 1.711 ms | 1.359 ms | 1.384 ms | 0.92x | 1.09x | 0.89x | 1.15x | 0.76x | 1.64x | 0.79x | 0.98x |
| `fannkuch_redux` | `optimized` | 898.37 us | 870.05 us | 811.72 us | 839.39 us | 872.90 us | 765.23 us | 1.053 ms | 906.11 us | 862.09 us | 1.01x | 1.04x | 1.12x | 1.08x | 1.04x | 1.18x | 0.86x | 1.05x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 797.94 us | 1.268 ms | 1.257 ms | 887.43 us | 4.203 ms | 946.00 us | 3.659 ms | 1.266 ms | 1.070 ms | 1.59x | 1.00x | 1.01x | 1.43x | 0.30x | 1.34x | 0.35x | 1.18x |
| `richards` | `optimized` | 715.86 us | 648.56 us | 617.97 us | 722.59 us | 1.261 ms | 812.32 us | 1.481 ms | 1.247 ms | 1.027 ms | 1.74x | 1.92x | 2.02x | 1.73x | 0.99x | 1.53x | 0.84x | 1.21x |
| `havlak` | `idiomatic` | 804.53 us | 980.79 us | 1.126 ms | 371.78 us | 1.407 ms | 863.38 us | 3.007 ms | 1.266 ms | 945.08 us | 1.57x | 1.29x | 1.12x | 3.41x | 0.90x | 1.47x | 0.42x | 1.34x |
| `havlak` | `optimized` | 376.37 us | 348.08 us | 412.99 us | 385.31 us | 1.214 ms | 419.20 us | 707.03 us | 882.57 us | 540.79 us | 2.34x | 2.54x | 2.14x | 2.29x | 0.73x | 2.11x | 1.25x | 1.63x |
| `conjugate_gradient` | `idiomatic` | 1.395 ms | 1.783 ms | 1.668 ms | 2.140 ms | 3.423 ms | 1.673 ms | 143.835 ms | 1.832 ms | 1.881 ms | 1.31x | 1.03x | 1.10x | 0.86x | 0.54x | 1.10x | 0.01x | 0.97x |
| `conjugate_gradient` | `optimized` | 1.018 ms | 994.06 us | 1.008 ms | 1.316 ms | 3.162 ms | 1.148 ms | 159.789 ms | 1.361 ms | 1.122 ms | 1.34x | 1.37x | 1.35x | 1.03x | 0.43x | 1.19x | 0.01x | 1.21x |
| `factor_rho` | `idiomatic` | 2.993 ms | 3.049 ms | 3.023 ms | 3.380 ms | 3.129 ms | 3.017 ms | 3.217 ms | 3.396 ms | 3.392 ms | 1.13x | 1.11x | 1.12x | 1.00x | 1.09x | 1.13x | 1.06x | 1.00x |
| `factor_rho` | `optimized` | 1.101 ms | 1.218 ms | 1.101 ms | 1.530 ms | 1.505 ms | 1.104 ms | 2.056 ms | 1.124 ms | 1.275 ms | 1.02x | 0.92x | 1.02x | 0.73x | 0.75x | 1.02x | 0.55x | 0.88x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc).
