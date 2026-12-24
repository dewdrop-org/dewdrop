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
| Clang C | 131 | 0.9602× | 45 |
| Rust | 131 | 0.9166× | 50 |
| Zig | 131 | 0.8717× | 58 |
| Upstream Goose | 131 | 0.7846× | 75 |
| Faun | 131 | 0.4225× | 126 |
| Blood | 131 | 0.8889× | 68 |
| UltraLang | 131 | 0.1611× | 128 |
| Dewdrop C (`dew cc`) | 131 | 0.9057× | 89 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.05x | 1.10x | 1.22x | 2.27x | 1.08x | 5.96x | 0.96x | 1.06x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.08x | 1.19x | 1.08x | 2.12x | 1.01x | 5.41x | 0.89x | 0.94x |
| Best-Case Optimized | 64 | 1.00x | 1.01x | 1.01x | 1.40x | 2.45x | 1.16x | 6.61x | 1.04x | 1.21x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.38x | 1.76x | 1.08x | 260.01x | 0.76x | 0.82x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.00x | 1.10x | 1.24x | 2.22x | 1.20x | 10.55x | 1.05x | 1.16x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 0.96x | 1.13x | 2.00x | 1.19x | 2.09x | 1.12x | 1.31x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 0.99x | 1.05x | 2.21x | 0.81x | 2.77x | 0.60x | 1.37x |
| Graph Algorithms | 6 | 1.00x | 0.98x | 1.20x | 1.15x | 2.75x | 1.19x | 2.89x | 1.04x | 1.53x |
| Standard Library & Data Structures | 9 | 1.00x | 1.12x | 1.34x | 1.17x | 2.15x | 0.94x | 1.83x | 0.97x | 1.07x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.52x | 1.41x | 3.64x | 0.98x | 24.50x | 0.83x | 1.18x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.02x | 1.44x | 2.28x | 1.31x | 2.60x | 1.04x | 1.04x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.03x | 1.06x | 1.88x | 1.10x | 2.46x | 0.83x | 0.84x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.11x | 0.99x | 1.04x | 1.99x | 0.95x | 1.86x | 0.78x | 0.67x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.00x | 1.10x | 1.06x | 2.00x | 1.13x | 2.48x | 0.61x | 0.89x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.05x | 1.59x | 2.56x | 1.29x | 9.99x | 0.93x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.01x | 1.00x | 0.99x | 1.82x | 1.00x | 2.00x | 1.24x | 1.16x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.10x | 1.47x | 1.95x | 3.86x | 1.18x | 52.62x | 1.37x | 1.44x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.00x | 1.01x | 1.17x | 2.28x | 0.97x | 3.10x | 1.30x | 1.24x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.12x | 1.04x | 1.07x | 2.24x | 1.12x | 6.28x | 1.46x | 1.25x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 404 ms / 41.2 KiB | 2353 ms / 1998.7 KiB | 828 ms / 1219.2 KiB | 1547 ms / 111.5 KiB | 283 ms / 65.0 KiB | 442 ms / 158.5 KiB | 14 ms / 112.1 KiB | 54 ms / 226.1 KiB | 49 ms / 143.4 KiB |
| `02_int_crypto` | 456 ms / 33.3 KiB | 2273 ms / 1971.9 KiB | 727 ms / 1191.1 KiB | 511 ms / 99.2 KiB | 309 ms / 76.9 KiB | 435 ms / 156.3 KiB | 15 ms / 114.9 KiB | 20 ms / 206.1 KiB | 40 ms / 131.8 KiB |
| `03_parsing_codecs` | 404 ms / 33.7 KiB | 2270 ms / 1990.6 KiB | 1412 ms / 1425.0 KiB | 637 ms / 99.5 KiB | 247 ms / 82.7 KiB | 415 ms / 180.9 KiB | 7 ms / 68.1 KiB | 27 ms / 246.1 KiB | 33 ms / 127.6 KiB |
| `04_sorting_search` | 365 ms / 29.6 KiB | 2117 ms / 1983.4 KiB | 1001 ms / 1215.1 KiB | 532 ms / 95.8 KiB | 166 ms / 64.3 KiB | 467 ms / 216.9 KiB | 5 ms / 51.2 KiB | 107 ms / 437.2 KiB | 29 ms / 115.6 KiB |
| `05_graphs` | 222 ms / 33.3 KiB | 2208 ms / 1969.4 KiB | 761 ms / 1231.3 KiB | 608 ms / 95.0 KiB | 145 ms / 59.4 KiB | 468 ms / 172.6 KiB | 5 ms / 46.3 KiB | 28 ms / 270.1 KiB | 28 ms / 119.5 KiB |
| `06_stdlib_collections` | 431 ms / 33.7 KiB | 2347 ms / 2002.2 KiB | 982 ms / 1268.1 KiB | 656 ms / 99.5 KiB | 225 ms / 106.5 KiB | 490 ms / 193.5 KiB | 7 ms / 63.6 KiB | 22 ms / 234.1 KiB | 33 ms / 131.6 KiB |
| `07_numerical_linalg` | 379 ms / 33.7 KiB | 2224 ms / 1977.2 KiB | 713 ms / 1168.8 KiB | 450 ms / 95.3 KiB | 198 ms / 49.9 KiB | 464 ms / 157.8 KiB | 12 ms / 83.4 KiB | 17 ms / 202.1 KiB | 28 ms / 123.5 KiB |
| `08_codecs_hashing` | 331 ms / 25.2 KiB | 2088 ms / 1972.7 KiB | 601 ms / 1136.4 KiB | 385 ms / 87.1 KiB | 148 ms / 45.5 KiB | 420 ms / 150.0 KiB | 6 ms / 47.2 KiB | 14 ms / 186.1 KiB | 27 ms / 115.4 KiB |
| `09_dp_search` | 346 ms / 33.6 KiB | 2051 ms / 1978.1 KiB | 621 ms / 1157.5 KiB | 434 ms / 91.2 KiB | 179 ms / 60.8 KiB | 382 ms / 147.4 KiB | 5 ms / 45.3 KiB | 16 ms / 190.1 KiB | 27 ms / 119.6 KiB |
| `10_text_encoding` | 275 ms / 38.4 KiB | 2235 ms / 1984.0 KiB | 802 ms / 1194.4 KiB | 638 ms / 107.9 KiB | 205 ms / 74.4 KiB | 454 ms / 180.3 KiB | 7 ms / 66.0 KiB | 19 ms / 214.1 KiB | 30 ms / 124.0 KiB |
| `11_geometry_spatial` | 410 ms / 38.2 KiB | 2415 ms / 1987.3 KiB | 10333 ms / 4138.6 KiB | 703 ms / 107.5 KiB | 192 ms / 66.4 KiB | 419 ms / 186.5 KiB | 7 ms / 61.2 KiB | 33 ms / 298.1 KiB | 30 ms / 119.4 KiB |
| `12_math_sim` | 467 ms / 38.0 KiB | 2134 ms / 1980.7 KiB | 743 ms / 1187.3 KiB | 427 ms / 95.2 KiB | 192 ms / 65.6 KiB | 397 ms / 160.6 KiB | 13 ms / 95.2 KiB | 16 ms / 202.1 KiB | 32 ms / 123.5 KiB |
| `13_automata_sat` | 291 ms / 38.2 KiB | 2157 ms / 1988.1 KiB | 656 ms / 1166.8 KiB | 806 ms / 103.2 KiB | 281 ms / 114.5 KiB | 445 ms / 175.8 KiB | 6 ms / 66.7 KiB | 18 ms / 222.1 KiB | 30 ms / 124.0 KiB |
| `14_image_halide` | 824 ms / 102.1 KiB | 2290 ms / 2005.3 KiB | 738 ms / 1188.6 KiB | 814 ms / 111.8 KiB | 357 ms / 110.0 KiB | 453 ms / 209.9 KiB | 15 ms / 112.4 KiB | 22 ms / 238.1 KiB | 36 ms / 139.6 KiB |
| `15_crypto_combinatorics` | 471 ms / 37.7 KiB | 2182 ms / 1982.5 KiB | 971 ms / 1292.9 KiB | 989 ms / 111.2 KiB | 335 ms / 105.4 KiB | 419 ms / 169.1 KiB | 16 ms / 115.3 KiB | 22 ms / 238.1 KiB | 40 ms / 139.8 KiB |
| `16_runtime_dispatch` | 485 ms / 42.5 KiB | 2320 ms / 2002.8 KiB | 1016 ms / 1309.4 KiB | 1049 ms / 123.6 KiB | 326 ms / 110.0 KiB | 451 ms / 182.0 KiB | 16 ms / 129.3 KiB | 21 ms / 278.1 KiB | 38 ms / 140.1 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.580 ms | 1.945 ms | 1.416 ms | 2.389 ms | 2.584 ms | 1.486 ms | 755.896 ms | 2.562 ms | 2.409 ms | 1.62x | 1.32x | 1.81x | 1.07x | 0.99x | 1.72x | 0.00x | 1.06x |
| `nbody` | `optimized` | 1.033 ms | 1.045 ms | 1.069 ms | 2.129 ms | 2.199 ms | 974.21 us | 743.818 ms | 1.084 ms | 1.231 ms | 1.05x | 1.04x | 1.01x | 0.51x | 0.49x | 1.11x | 0.00x | 0.88x |
| `mandelbrot` | `idiomatic` | 8.063 ms | 9.457 ms | 9.484 ms | 9.051 ms | 8.737 ms | 9.454 ms | 523.870 ms | 2.261 ms | 2.264 ms | 0.28x | 0.24x | 0.24x | 0.25x | 0.26x | 0.24x | 0.00x | 1.00x |
| `mandelbrot` | `optimized` | 302.99 us | 328.07 us | 357.95 us | 737.07 us | 558.30 us | 367.42 us | 53.340 ms | 314.60 us | 356.41 us | 1.04x | 0.96x | 0.88x | 0.43x | 0.56x | 0.86x | 0.01x | 0.88x |
| `matmul` | `idiomatic` | 1.487 ms | 1.476 ms | 1.503 ms | 1.549 ms | 1.902 ms | 1.584 ms | 55.384 ms | 188.66 us | 192.09 us | 0.13x | 0.13x | 0.13x | 0.12x | 0.10x | 0.12x | 0.00x | 0.98x |
| `matmul` | `optimized` | 67.41 us | 72.56 us | 70.44 us | 84.12 us | 357.25 us | 98.44 us | 51.692 ms | 67.52 us | 80.19 us | 1.00x | 0.93x | 0.96x | 0.80x | 0.19x | 0.69x | 0.00x | 0.84x |
| `spectral_norm` | `idiomatic` | 6.207 ms | 6.298 ms | 6.366 ms | 6.692 ms | 6.546 ms | 6.320 ms | 1.112 s | 5.720 ms | 5.736 ms | 0.92x | 0.91x | 0.90x | 0.85x | 0.87x | 0.91x | 0.01x | 1.00x |
| `spectral_norm` | `optimized` | 1.517 ms | 1.527 ms | 1.525 ms | 1.531 ms | 2.220 ms | 1.523 ms | 1.054 s | 1.589 ms | 1.553 ms | 1.05x | 1.04x | 1.04x | 1.04x | 0.72x | 1.04x | 0.00x | 1.02x |
| `raytrace_spheres` | `idiomatic` | 477.24 us | 524.77 us | 529.99 us | 596.22 us | 722.49 us | 538.39 us | 109.077 ms | 523.74 us | 611.46 us | 1.10x | 1.00x | 0.99x | 0.88x | 0.72x | 0.97x | 0.00x | 0.86x |
| `raytrace_spheres` | `optimized` | 141.30 us | 128.89 us | 126.27 us | 236.31 us | 361.05 us | 137.97 us | 62.362 ms | 128.07 us | 173.69 us | 0.91x | 0.99x | 1.01x | 0.54x | 0.35x | 0.93x | 0.00x | 0.74x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 694.13 us | 744.89 us | 1.578 ms | 1.057 ms | 1.932 ms | 1.345 ms | 2.191 ms | 563.36 us | 489.41 us | 0.81x | 0.76x | 0.36x | 0.53x | 0.29x | 0.42x | 0.26x | 1.15x |
| `sieve` | `optimized` | 137.34 us | 134.04 us | 136.55 us | 261.25 us | 339.29 us | 204.07 us | 833.47 us | 149.65 us | 160.24 us | 1.09x | 1.12x | 1.10x | 0.57x | 0.44x | 0.73x | 0.18x | 0.93x |
| `sha256` | `idiomatic` | 717.25 us | 717.30 us | 694.38 us | 632.68 us | 926.77 us | 751.07 us | 3.443 ms | 737.79 us | 871.93 us | 1.03x | 1.03x | 1.06x | 1.17x | 0.80x | 0.98x | 0.21x | 0.85x |
| `sha256` | `optimized` | 625.20 us | 635.60 us | 592.27 us | 649.54 us | 815.45 us | 624.59 us | 1.959 ms | 628.79 us | 1.225 ms | 1.01x | 0.99x | 1.06x | 0.97x | 0.77x | 1.01x | 0.32x | 0.51x |
| `chacha20` | `idiomatic` | 1.240 ms | 1.215 ms | 1.185 ms | 1.590 ms | 3.306 ms | 1.210 ms | 10.395 ms | 1.536 ms | 1.452 ms | 1.24x | 1.26x | 1.30x | 0.97x | 0.46x | 1.27x | 0.15x | 1.06x |
| `chacha20` | `optimized` | 252.34 us | 251.02 us | 249.36 us | 274.38 us | 1.358 ms | 254.47 us | 3.655 ms | 294.48 us | 313.79 us | 1.17x | 1.17x | 1.18x | 1.07x | 0.22x | 1.16x | 0.08x | 0.94x |
| `fft` | `idiomatic` | 127.19 us | 131.86 us | 133.12 us | 122.34 us | 208.69 us | 151.22 us | 7.978 ms | 131.32 us | 135.27 us | 1.03x | 1.00x | 0.99x | 1.07x | 0.63x | 0.87x | 0.02x | 0.97x |
| `fft` | `optimized` | 53.82 us | 51.09 us | 57.35 us | 85.52 us | 114.74 us | 66.42 us | 3.774 ms | 59.38 us | 57.17 us | 1.10x | 1.16x | 1.04x | 0.69x | 0.52x | 0.89x | 0.02x | 1.04x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.90 us | 58.70 us | 67.27 us | 66.18 us | 146.91 us | 88.41 us | 191.16 us | 109.47 us | 108.39 us | 0.93x | 1.86x | 1.63x | 1.65x | 0.75x | 1.24x | 0.57x | 1.01x |
| `json_parse` | `optimized` | 54.32 us | 52.19 us | 50.57 us | 58.30 us | 101.33 us | 57.21 us | 150.61 us | 78.27 us | 70.19 us | 1.44x | 1.50x | 1.55x | 1.34x | 0.77x | 1.37x | 0.52x | 1.12x |
| `csv_parse` | `idiomatic` | 411.10 us | 598.07 us | 433.82 us | 390.13 us | 694.65 us | 612.05 us | 773.02 us | 368.72 us | 430.87 us | 0.90x | 0.62x | 0.85x | 0.95x | 0.53x | 0.60x | 0.48x | 0.86x |
| `csv_parse` | `optimized` | 217.95 us | 212.38 us | 264.80 us | 373.97 us | 462.32 us | 255.38 us | 715.85 us | 248.77 us | 215.63 us | 1.14x | 1.17x | 0.94x | 0.67x | 0.54x | 0.97x | 0.35x | 1.15x |
| `base64` | `idiomatic` | 219.89 us | 274.11 us | 213.66 us | 247.50 us | 453.36 us | 291.40 us | 464.67 us | 283.43 us | 207.88 us | 1.29x | 1.03x | 1.33x | 1.15x | 0.63x | 0.97x | 0.61x | 1.36x |
| `base64` | `optimized` | 196.83 us | 197.76 us | 192.20 us | 181.36 us | 355.39 us | 213.88 us | 309.71 us | 131.66 us | 198.55 us | 0.67x | 0.67x | 0.69x | 0.73x | 0.37x | 0.62x | 0.43x | 0.66x |
| `lz_compress` | `idiomatic` | 189.99 us | 253.22 us | 195.87 us | 266.21 us | 467.59 us | 278.13 us | 479.52 us | 259.84 us | 463.17 us | 1.37x | 1.03x | 1.33x | 0.98x | 0.56x | 0.93x | 0.54x | 0.56x |
| `lz_compress` | `optimized` | 169.01 us | 166.76 us | 165.53 us | 215.56 us | 362.23 us | 178.51 us | 215.75 us | 187.92 us | 350.78 us | 1.11x | 1.13x | 1.14x | 0.87x | 0.52x | 1.05x | 0.87x | 0.54x |
| `expr_eval` | `idiomatic` | 249.68 us | 255.80 us | 236.99 us | 331.06 us | 737.30 us | 343.30 us | 551.01 us | 356.53 us | 380.42 us | 1.43x | 1.39x | 1.50x | 1.08x | 0.48x | 1.04x | 0.65x | 0.94x |
| `expr_eval` | `optimized` | 197.29 us | 243.59 us | 216.80 us | 272.08 us | 424.42 us | 271.33 us | 488.95 us | 246.47 us | 315.72 us | 1.25x | 1.01x | 1.14x | 0.91x | 0.58x | 0.91x | 0.50x | 0.78x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.821 ms | 941.46 us | 3.844 ms | 1.336 ms | 4.922 ms | 765.80 us | 5.190 ms | 995.18 us | 3.944 ms | 0.26x | 1.06x | 0.26x | 0.74x | 0.20x | 1.30x | 0.19x | 0.25x |
| `sort_u64` | `optimized` | 476.25 us | 494.55 us | 477.85 us | 566.81 us | 1.249 ms | 575.05 us | 1.098 ms | 378.23 us | 623.23 us | 0.79x | 0.76x | 0.79x | 0.67x | 0.30x | 0.66x | 0.34x | 0.61x |
| `sort_u32` | `idiomatic` | 3.769 ms | 931.52 us | 3.507 ms | 1.332 ms | 4.545 ms | 476.08 us | 5.400 ms | 914.13 us | 3.944 ms | 0.24x | 0.98x | 0.26x | 0.69x | 0.20x | 1.92x | 0.17x | 0.23x |
| `sort_u32` | `optimized` | 303.04 us | 298.99 us | 304.85 us | 371.88 us | 825.77 us | 341.67 us | 940.45 us | 322.51 us | 474.60 us | 1.06x | 1.08x | 1.06x | 0.87x | 0.39x | 0.94x | 0.34x | 0.68x |
| `binary_search` | `idiomatic` | 6.377 ms | 6.326 ms | 6.557 ms | 6.494 ms | 10.857 ms | 6.396 ms | 7.124 ms | 6.556 ms | 7.183 ms | 1.03x | 1.04x | 1.00x | 1.01x | 0.60x | 1.02x | 0.92x | 0.91x |
| `binary_search` | `optimized` | 1.845 ms | 1.799 ms | 1.845 ms | 2.021 ms | 2.867 ms | 6.436 ms | 7.429 ms | 1.884 ms | 1.890 ms | 1.02x | 1.05x | 1.02x | 0.93x | 0.66x | 0.29x | 0.25x | 1.00x |
| `string_search` | `idiomatic` | 2.715 ms | 3.919 ms | 2.638 ms | 2.408 ms | 5.271 ms | 3.072 ms | 6.314 ms | 1.370 ms | 7.765 ms | 0.50x | 0.35x | 0.52x | 0.57x | 0.26x | 0.45x | 0.22x | 0.18x |
| `string_search` | `optimized` | 246.26 us | 247.76 us | 247.14 us | 2.058 ms | 2.495 ms | 331.37 us | 5.919 ms | 137.69 us | 409.29 us | 0.56x | 0.56x | 0.56x | 0.07x | 0.06x | 0.42x | 0.02x | 0.34x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 487.40 us | 700.98 us | 847.02 us | 825.54 us | 1.118 ms | 525.87 us | 1.514 ms | 773.92 us | 897.89 us | 1.59x | 1.10x | 0.91x | 0.94x | 0.69x | 1.47x | 0.51x | 0.86x |
| `dijkstra` | `optimized` | 363.71 us | 360.91 us | 363.99 us | 393.94 us | 929.15 us | 434.24 us | 1.051 ms | 362.64 us | 416.57 us | 1.00x | 1.00x | 1.00x | 0.92x | 0.39x | 0.84x | 0.34x | 0.87x |
| `kruskal_mst` | `idiomatic` | 2.383 ms | 680.64 us | 2.406 ms | 935.26 us | 4.073 ms | 2.129 ms | 3.452 ms | 745.00 us | 2.489 ms | 0.31x | 1.09x | 0.31x | 0.80x | 0.18x | 0.35x | 0.22x | 0.30x |
| `kruskal_mst` | `optimized` | 197.21 us | 193.85 us | 204.41 us | 217.86 us | 730.45 us | 257.26 us | 495.40 us | 219.47 us | 267.81 us | 1.11x | 1.13x | 1.07x | 1.01x | 0.30x | 0.85x | 0.44x | 0.82x |
| `graph_scc_bfs` | `idiomatic` | 263.38 us | 367.53 us | 472.73 us | 398.74 us | 773.04 us | 375.86 us | 1.043 ms | 564.83 us | 471.09 us | 2.14x | 1.54x | 1.19x | 1.42x | 0.73x | 1.50x | 0.54x | 1.20x |
| `graph_scc_bfs` | `optimized` | 106.24 us | 165.97 us | 98.88 us | 206.11 us | 425.82 us | 142.34 us | 475.76 us | 116.58 us | 250.06 us | 1.10x | 0.70x | 1.18x | 0.57x | 0.27x | 0.82x | 0.25x | 0.47x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.274 ms | 1.823 ms | 4.468 ms | 2.312 ms | 5.480 ms | 1.382 ms | 4.136 ms | 2.565 ms | 3.182 ms | 0.78x | 1.41x | 0.57x | 1.11x | 0.47x | 1.86x | 0.62x | 0.81x |
| `hashmap_u64` | `optimized` | 1.044 ms | 1.064 ms | 1.051 ms | 1.098 ms | 3.046 ms | 1.236 ms | 1.633 ms | 1.103 ms | 1.243 ms | 1.06x | 1.04x | 1.05x | 1.00x | 0.36x | 0.89x | 0.68x | 0.89x |
| `hashmap_str` | `idiomatic` | 368.12 us | 1.674 ms | 324.58 us | 280.84 us | 2.066 ms | 454.00 us | 1.382 ms | 443.87 us | 621.88 us | 1.21x | 0.27x | 1.37x | 1.58x | 0.21x | 0.98x | 0.32x | 0.71x |
| `hashmap_str` | `optimized` | 166.10 us | 156.05 us | 149.56 us | 241.64 us | 340.46 us | 162.29 us | 296.48 us | 154.38 us | 168.72 us | 0.93x | 0.99x | 1.03x | 0.64x | 0.45x | 0.95x | 0.52x | 0.92x |
| `btree_ordered` | `stdlib` | 4.181 ms | 3.589 ms | 4.324 ms | 4.123 ms | 8.568 ms | 4.741 ms | 6.978 ms | 3.678 ms | 4.681 ms | 0.88x | 1.02x | 0.85x | 0.89x | 0.43x | 0.78x | 0.53x | 0.79x |
| `bitset_ops` | `idiomatic` | 735.50 us | 1.158 ms | 2.131 ms | 2.914 ms | 4.634 ms | 756.87 us | 4.094 ms | 543.14 us | 575.10 us | 0.74x | 0.47x | 0.25x | 0.19x | 0.12x | 0.72x | 0.13x | 0.94x |
| `bitset_ops` | `optimized` | 564.00 us | 559.94 us | 564.89 us | 467.81 us | 600.64 us | 423.82 us | 683.95 us | 455.67 us | 570.17 us | 0.81x | 0.81x | 0.81x | 0.97x | 0.76x | 1.08x | 0.67x | 0.80x |
| `lru_cache` | `stdlib` | 600.21 us | 700.08 us | 2.639 ms | 909.12 us | 1.002 ms | 852.74 us | 1.214 ms | 1.200 ms | 882.68 us | 2.00x | 1.71x | 0.45x | 1.32x | 1.20x | 1.41x | 0.99x | 1.36x |
| `fenwick_tree` | `stdlib` | 3.722 ms | 2.735 ms | 3.711 ms | 3.667 ms | 2.880 ms | 2.883 ms | 2.852 ms | 2.805 ms | 2.545 ms | 0.75x | 1.03x | 0.76x | 0.77x | 0.97x | 0.97x | 0.98x | 1.10x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 107.05 us | 351.86 us | 230.49 us | 184.62 us | 401.38 us | 102.41 us | 26.034 ms | 154.86 us | 166.06 us | 1.45x | 0.44x | 0.67x | 0.84x | 0.39x | 1.51x | 0.01x | 0.93x |
| `lu_solve` | `optimized` | 85.74 us | 79.17 us | 69.06 us | 174.33 us | 297.62 us | 83.60 us | 23.842 ms | 94.01 us | 97.25 us | 1.10x | 1.19x | 1.36x | 0.54x | 0.32x | 1.12x | 0.00x | 0.97x |
| `conv2d_blur` | `idiomatic` | 259.77 us | 263.49 us | 841.94 us | 554.90 us | 2.018 ms | 160.06 us | 4.484 ms | 172.68 us | 177.40 us | 0.66x | 0.66x | 0.21x | 0.31x | 0.09x | 1.08x | 0.04x | 0.97x |
| `conv2d_blur` | `optimized` | 112.70 us | 111.36 us | 112.35 us | 123.58 us | 427.86 us | 147.76 us | 1.917 ms | 94.97 us | 131.63 us | 0.84x | 0.85x | 0.85x | 0.77x | 0.22x | 0.64x | 0.05x | 0.72x |
| `prefix_hist` | `idiomatic` | 123.02 us | 137.40 us | 696.62 us | 136.96 us | 792.92 us | 135.78 us | 1.062 ms | 97.66 us | 181.15 us | 0.79x | 0.71x | 0.14x | 0.71x | 0.12x | 0.72x | 0.09x | 0.54x |
| `prefix_hist` | `optimized` | 94.07 us | 94.79 us | 102.60 us | 89.36 us | 240.41 us | 128.63 us | 332.83 us | 119.88 us | 126.99 us | 1.27x | 1.26x | 1.17x | 1.34x | 0.50x | 0.93x | 0.36x | 0.94x |
| `monte_carlo_pi` | `idiomatic` | 3.792 ms | 3.160 ms | 3.137 ms | 3.661 ms | 8.994 ms | 3.159 ms | 179.820 ms | 1.213 ms | 4.275 ms | 0.32x | 0.38x | 0.39x | 0.33x | 0.13x | 0.38x | 0.01x | 0.28x |
| `monte_carlo_pi` | `optimized` | 1.331 ms | 1.336 ms | 1.336 ms | 2.420 ms | 2.742 ms | 1.207 ms | 6.009 ms | 1.047 ms | 1.562 ms | 0.79x | 0.78x | 0.78x | 0.43x | 0.38x | 0.87x | 0.17x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.761 ms | 1.758 ms | 1.758 ms | 1.759 ms | 1.989 ms | 1.768 ms | 2.009 ms | 1.768 ms | 1.779 ms | 1.00x | 1.01x | 1.01x | 1.01x | 0.89x | 1.00x | 0.88x | 0.99x |
| `crc32` | `optimized` | 317.80 us | 492.48 us | 312.35 us | 289.82 us | 413.60 us | 327.26 us | 625.47 us | 322.79 us | 363.12 us | 1.02x | 0.66x | 1.03x | 1.11x | 0.78x | 0.99x | 0.52x | 0.89x |
| `xxhash64` | `idiomatic` | 56.39 us | 228.63 us | 56.37 us | 196.60 us | 396.27 us | 235.70 us | 649.11 us | 56.30 us | 57.13 us | 1.00x | 0.25x | 1.00x | 0.29x | 0.14x | 0.24x | 0.09x | 0.99x |
| `xxhash64` | `optimized` | 56.28 us | 56.70 us | 56.41 us | 185.71 us | 95.04 us | 71.98 us | 108.69 us | 56.73 us | 57.01 us | 1.01x | 1.00x | 1.01x | 0.31x | 0.60x | 0.79x | 0.52x | 0.99x |
| `varint_codec` | `idiomatic` | 1.078 ms | 1.224 ms | 1.117 ms | 1.251 ms | 1.884 ms | 1.255 ms | 1.484 ms | 1.258 ms | 1.202 ms | 1.17x | 1.03x | 1.13x | 1.01x | 0.67x | 1.00x | 0.85x | 1.05x |
| `varint_codec` | `optimized` | 843.53 us | 853.35 us | 855.77 us | 755.46 us | 1.493 ms | 865.44 us | 1.363 ms | 895.93 us | 818.73 us | 1.06x | 1.05x | 1.05x | 1.19x | 0.60x | 1.04x | 0.66x | 1.09x |
| `utf8_count` | `idiomatic` | 158.20 us | 183.94 us | 179.26 us | 127.77 us | 454.41 us | 179.01 us | 335.60 us | 153.02 us | 147.96 us | 0.97x | 0.83x | 0.85x | 1.20x | 0.34x | 0.85x | 0.46x | 1.03x |
| `utf8_count` | `optimized` | 23.18 us | 22.29 us | 22.84 us | 49.34 us | 110.24 us | 26.41 us | 204.72 us | 25.08 us | 27.01 us | 1.08x | 1.13x | 1.10x | 0.51x | 0.23x | 0.95x | 0.12x | 0.93x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.34 us | 293.85 us | 310.38 us | 264.60 us | 781.70 us | 354.34 us | 629.70 us | 51.61 us | 49.35 us | 0.18x | 0.18x | 0.17x | 0.20x | 0.07x | 0.15x | 0.08x | 1.05x |
| `knapsack_dp` | `optimized` | 40.64 us | 42.58 us | 40.62 us | 149.42 us | 533.41 us | 52.82 us | 451.54 us | 44.34 us | 41.35 us | 1.09x | 1.04x | 1.09x | 0.30x | 0.08x | 0.84x | 0.10x | 1.07x |
| `edit_distance` | `idiomatic` | 550.36 us | 567.87 us | 517.07 us | 263.19 us | 430.97 us | 587.51 us | 1.160 ms | 297.36 us | 286.31 us | 0.54x | 0.52x | 0.58x | 1.13x | 0.69x | 0.51x | 0.26x | 1.04x |
| `edit_distance` | `optimized` | 12.24 us | 12.03 us | 12.60 us | 12.41 us | 15.47 us | 12.31 us | 18.17 us | 13.21 us | 13.23 us | 1.08x | 1.10x | 1.05x | 1.06x | 0.85x | 1.07x | 0.73x | 1.00x |
| `nqueens_bt` | `idiomatic` | 27.134 ms | 28.649 ms | 27.762 ms | 28.009 ms | 41.484 ms | 27.557 ms | 40.492 ms | 35.427 ms | 36.259 ms | 1.31x | 1.24x | 1.28x | 1.26x | 0.85x | 1.29x | 0.87x | 0.98x |
| `nqueens_bt` | `optimized` | 1.708 ms | 1.716 ms | 1.894 ms | 1.618 ms | 1.834 ms | 1.822 ms | 2.542 ms | 2.044 ms | 2.070 ms | 1.20x | 1.19x | 1.08x | 1.26x | 1.11x | 1.12x | 0.80x | 0.99x |
| `astar_grid` | `idiomatic` | 1.481 ms | 1.056 ms | 1.645 ms | 1.355 ms | 1.844 ms | 1.491 ms | 5.010 ms | 1.461 ms | 2.024 ms | 0.99x | 1.38x | 0.89x | 1.08x | 0.79x | 0.98x | 0.29x | 0.72x |
| `astar_grid` | `optimized` | 890.37 us | 849.93 us | 833.42 us | 947.32 us | 1.911 ms | 970.26 us | 2.031 ms | 1.059 ms | 977.08 us | 1.19x | 1.25x | 1.27x | 1.12x | 0.55x | 1.09x | 0.52x | 1.08x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.363 ms | 2.498 ms | 2.295 ms | 2.345 ms | 4.087 ms | 2.400 ms | 3.165 ms | 2.622 ms | 2.728 ms | 1.11x | 1.05x | 1.14x | 1.12x | 0.64x | 1.09x | 0.83x | 0.96x |
| `huffman_codec` | `optimized` | 379.30 us | 431.23 us | 412.17 us | 447.23 us | 594.14 us | 453.64 us | 677.04 us | 385.90 us | 509.97 us | 1.02x | 0.89x | 0.94x | 0.86x | 0.65x | 0.85x | 0.57x | 0.76x |
| `hex_codec` | `idiomatic` | 3.219 ms | 3.759 ms | 3.507 ms | 3.166 ms | 4.762 ms | 348.67 us | 4.732 ms | 1.775 ms | 216.77 us | 0.55x | 0.47x | 0.51x | 0.56x | 0.37x | 5.09x | 0.38x | 8.19x |
| `hex_codec` | `optimized` | 389.63 us | 408.62 us | 454.77 us | 414.91 us | 1.264 ms | 400.04 us | 1.091 ms | 157.56 us | 233.82 us | 0.40x | 0.39x | 0.35x | 0.38x | 0.12x | 0.39x | 0.14x | 0.67x |
| `glob_match` | `idiomatic` | 81.332 ms | 99.855 ms | 65.200 ms | 73.128 ms | 154.871 ms | 109.194 ms | 124.157 ms | 36.783 ms | 32.667 ms | 0.45x | 0.37x | 0.56x | 0.50x | 0.24x | 0.34x | 0.30x | 1.13x |
| `glob_match` | `optimized` | 1.507 ms | 1.483 ms | 1.122 ms | 1.292 ms | 2.584 ms | 1.435 ms | 1.976 ms | 1.557 ms | 1.559 ms | 1.03x | 1.05x | 1.39x | 1.20x | 0.60x | 1.09x | 0.79x | 1.00x |
| `ip_cidr_match` | `idiomatic` | 3.063 ms | 3.314 ms | 3.366 ms | 4.735 ms | 6.457 ms | 4.652 ms | 6.448 ms | 3.661 ms | 3.628 ms | 1.20x | 1.10x | 1.09x | 0.77x | 0.57x | 0.79x | 0.57x | 1.01x |
| `ip_cidr_match` | `optimized` | 105.83 us | 126.60 us | 108.39 us | 101.84 us | 295.88 us | 265.93 us | 365.85 us | 107.10 us | 133.37 us | 1.01x | 0.85x | 0.99x | 1.05x | 0.36x | 0.40x | 0.29x | 0.80x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.386 ms | 1.462 ms | 3.347 ms | 1.700 ms | 4.691 ms | 3.610 ms | 4.415 ms | 1.552 ms | 3.412 ms | 0.46x | 1.06x | 0.46x | 0.91x | 0.33x | 0.43x | 0.35x | 0.45x |
| `convex_hull` | `optimized` | 211.59 us | 205.96 us | 239.85 us | 230.34 us | 300.07 us | 217.66 us | 276.33 us | 51.05 us | 265.27 us | 0.24x | 0.25x | 0.21x | 0.22x | 0.17x | 0.23x | 0.18x | 0.19x |
| `aabb_broadphase` | `idiomatic` | 1.570 ms | 2.259 ms | 1.830 ms | 1.887 ms | 2.523 ms | 2.400 ms | 5.098 ms | 272.20 us | 322.84 us | 0.17x | 0.12x | 0.15x | 0.14x | 0.11x | 0.11x | 0.05x | 0.84x |
| `aabb_broadphase` | `optimized` | 20.68 us | 20.06 us | 19.83 us | 20.20 us | 28.43 us | 18.89 us | 40.02 us | 17.55 us | 25.47 us | 0.85x | 0.87x | 0.88x | 0.87x | 0.62x | 0.93x | 0.44x | 0.69x |
| `kdtree_nn` | `idiomatic` | 30.819 ms | 34.006 ms | 30.387 ms | 28.316 ms | 48.852 ms | 30.829 ms | 51.596 ms | 37.158 ms | 33.769 ms | 1.21x | 1.09x | 1.22x | 1.31x | 0.76x | 1.21x | 0.72x | 1.10x |
| `kdtree_nn` | `optimized` | 1.522 ms | 1.416 ms | 1.549 ms | 1.474 ms | 2.579 ms | 1.371 ms | 2.552 ms | 1.461 ms | 1.507 ms | 0.96x | 1.03x | 0.94x | 0.99x | 0.57x | 1.06x | 0.57x | 0.97x |
| `triangle_raster` | `idiomatic` | 1.002 ms | 1.649 ms | 1.724 ms | 1.073 ms | 5.425 ms | 1.765 ms | 6.176 ms | 1.010 ms | 1.016 ms | 1.01x | 0.61x | 0.59x | 0.94x | 0.19x | 0.57x | 0.16x | 0.99x |
| `triangle_raster` | `optimized` | 316.55 us | 320.04 us | 308.29 us | 802.81 us | 1.287 ms | 341.21 us | 2.429 ms | 328.61 us | 369.00 us | 1.04x | 1.03x | 1.07x | 0.41x | 0.26x | 0.96x | 0.14x | 0.89x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.003 ms | 1.070 ms | 1.007 ms | 1.082 ms | 1.834 ms | 1.162 ms | 4.262 ms | 1.133 ms | 1.263 ms | 1.13x | 1.06x | 1.13x | 1.05x | 0.62x | 0.98x | 0.27x | 0.90x |
| `bigint_mul` | `optimized` | 352.96 us | 349.60 us | 314.43 us | 517.95 us | 985.29 us | 767.59 us | 1.831 ms | 294.98 us | 291.81 us | 0.84x | 0.84x | 0.94x | 0.57x | 0.30x | 0.38x | 0.16x | 1.01x |
| `game_of_life` | `idiomatic` | 13.353 ms | 25.855 ms | 17.577 ms | 13.251 ms | 24.112 ms | 13.827 ms | 42.590 ms | 14.598 ms | 581.60 us | 1.09x | 0.56x | 0.83x | 1.10x | 0.61x | 1.06x | 0.34x | 25.10x |
| `game_of_life` | `optimized` | 99.59 us | 94.37 us | 95.68 us | 439.89 us | 355.62 us | 94.58 us | 827.79 us | 55.86 us | 56.09 us | 0.56x | 0.59x | 0.58x | 0.13x | 0.16x | 0.59x | 0.07x | 1.00x |
| `sparse_spmv` | `idiomatic` | 1.684 ms | 2.797 ms | 1.882 ms | 3.865 ms | 6.266 ms | 2.450 ms | 192.571 ms | 2.589 ms | 2.133 ms | 1.54x | 0.93x | 1.38x | 0.67x | 0.41x | 1.06x | 0.01x | 1.21x |
| `sparse_spmv` | `optimized` | 548.31 us | 555.28 us | 547.87 us | 988.16 us | 2.761 ms | 922.21 us | 173.508 ms | 572.54 us | 693.29 us | 1.04x | 1.03x | 1.05x | 0.58x | 0.21x | 0.62x | 0.00x | 0.83x |
| `bloom_filter` | `idiomatic` | 1.245 ms | 1.286 ms | 1.232 ms | 1.323 ms | 2.373 ms | 1.395 ms | 2.254 ms | 639.80 us | 670.75 us | 0.51x | 0.50x | 0.52x | 0.48x | 0.27x | 0.46x | 0.28x | 0.95x |
| `bloom_filter` | `optimized` | 562.52 us | 556.62 us | 679.96 us | 735.70 us | 886.18 us | 644.81 us | 1.454 ms | 648.46 us | 790.72 us | 1.15x | 1.16x | 0.95x | 0.88x | 0.73x | 1.01x | 0.45x | 0.82x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 831.86 us | 793.40 us | 997.57 us | 780.46 us | 1.645 ms | 801.78 us | 1.382 ms | 1.014 ms | 1.015 ms | 1.22x | 1.28x | 1.02x | 1.30x | 0.62x | 1.26x | 0.73x | 1.00x |
| `aho_corasick` | `optimized` | 331.69 us | 331.90 us | 312.00 us | 323.37 us | 644.45 us | 316.81 us | 472.71 us | 355.11 us | 416.89 us | 1.07x | 1.07x | 1.14x | 1.10x | 0.55x | 1.12x | 0.75x | 0.85x |
| `suffix_array` | `idiomatic` | 525.03 us | 636.52 us | 659.94 us | 591.28 us | 1.147 ms | 558.93 us | 2.738 ms | 817.73 us | 786.89 us | 1.56x | 1.28x | 1.24x | 1.38x | 0.71x | 1.46x | 0.30x | 1.04x |
| `suffix_array` | `optimized` | 415.16 us | 405.84 us | 425.80 us | 436.51 us | 1.029 ms | 457.60 us | 1.523 ms | 514.32 us | 564.36 us | 1.24x | 1.27x | 1.21x | 1.18x | 0.50x | 1.12x | 0.34x | 0.91x |
| `regex_nfa` | `idiomatic` | 3.301 ms | 3.320 ms | 2.413 ms | 3.040 ms | 6.809 ms | 2.518 ms | 5.349 ms | 5.775 ms | 3.192 ms | 1.75x | 1.74x | 2.39x | 1.90x | 0.85x | 2.29x | 1.08x | 1.81x |
| `regex_nfa` | `optimized` | 509.12 us | 504.32 us | 487.95 us | 466.55 us | 596.62 us | 516.75 us | 641.74 us | 508.71 us | 487.21 us | 1.00x | 1.01x | 1.04x | 1.09x | 0.85x | 0.98x | 0.79x | 1.04x |
| `sat_dpll` | `idiomatic` | 5.754 ms | 5.684 ms | 5.796 ms | 5.380 ms | 8.734 ms | 6.346 ms | 10.849 ms | 5.939 ms | 5.851 ms | 1.03x | 1.04x | 1.02x | 1.10x | 0.68x | 0.94x | 0.55x | 1.02x |
| `sat_dpll` | `optimized` | 1.012 ms | 997.32 us | 947.03 us | 1.079 ms | 1.593 ms | 1.067 ms | 1.466 ms | 1.216 ms | 1.124 ms | 1.20x | 1.22x | 1.28x | 1.13x | 0.76x | 1.14x | 0.83x | 1.08x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 577.72 us | 650.85 us | 651.02 us | 993.40 us | 1.988 ms | 618.65 us | 71.975 ms | 759.35 us | 820.20 us | 1.31x | 1.17x | 1.17x | 0.76x | 0.38x | 1.23x | 0.01x | 0.93x |
| `bilateral_grid` | `optimized` | 401.75 us | 421.40 us | 710.46 us | 743.22 us | 1.539 ms | 465.90 us | 1.411 ms | 751.78 us | 769.95 us | 1.87x | 1.78x | 1.06x | 1.01x | 0.49x | 1.61x | 0.53x | 0.98x |
| `camera_pipe` | `idiomatic` | 2.103 ms | 1.505 ms | 1.997 ms | 1.978 ms | 5.725 ms | 1.426 ms | 7.627 ms | 2.496 ms | 3.014 ms | 1.19x | 1.66x | 1.25x | 1.26x | 0.44x | 1.75x | 0.33x | 0.83x |
| `camera_pipe` | `optimized` | 910.57 us | 874.56 us | 1.662 ms | 1.664 ms | 4.980 ms | 1.452 ms | 5.830 ms | 1.890 ms | 1.742 ms | 2.08x | 2.16x | 1.14x | 1.14x | 0.38x | 1.30x | 0.32x | 1.09x |
| `nl_means` | `idiomatic` | 707.26 us | 1.888 ms | 2.221 ms | 2.286 ms | 5.239 ms | 1.905 ms | 237.755 ms | 1.290 ms | 1.193 ms | 1.82x | 0.68x | 0.58x | 0.56x | 0.25x | 0.68x | 0.01x | 1.08x |
| `nl_means` | `optimized` | 570.31 us | 556.17 us | 564.63 us | 1.407 ms | 1.503 ms | 712.35 us | 165.272 ms | 744.91 us | 692.72 us | 1.31x | 1.34x | 1.32x | 0.53x | 0.50x | 1.05x | 0.00x | 1.08x |
| `jacobi_2d` | `idiomatic` | 1.218 ms | 1.265 ms | 2.545 ms | 2.348 ms | 4.208 ms | 1.003 ms | 258.044 ms | 1.021 ms | 1.073 ms | 0.84x | 0.81x | 0.40x | 0.44x | 0.24x | 1.02x | 0.00x | 0.95x |
| `jacobi_2d` | `optimized` | 918.94 us | 884.30 us | 891.81 us | 2.266 ms | 3.393 ms | 953.07 us | 257.648 ms | 954.77 us | 1.272 ms | 1.04x | 1.08x | 1.07x | 0.42x | 0.28x | 1.00x | 0.00x | 0.75x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 289.77 us | 324.42 us | 318.42 us | 496.69 us | 1.206 ms | 353.17 us | 2.404 ms | 637.71 us | 392.05 us | 2.20x | 1.97x | 2.00x | 1.28x | 0.53x | 1.81x | 0.27x | 1.63x |
| `blake3` | `optimized` | 72.69 us | 73.74 us | 67.39 us | 292.38 us | 1.121 ms | 105.77 us | 1.280 ms | 107.43 us | 117.80 us | 1.48x | 1.46x | 1.59x | 0.37x | 0.10x | 1.02x | 0.08x | 0.91x |
| `bedcov` | `idiomatic` | 4.118 ms | 4.305 ms | 4.269 ms | 3.931 ms | 5.622 ms | 4.629 ms | 9.071 ms | 7.238 ms | 5.945 ms | 1.76x | 1.68x | 1.70x | 1.84x | 1.29x | 1.56x | 0.80x | 1.22x |
| `bedcov` | `optimized` | 3.519 ms | 3.465 ms | 3.467 ms | 3.156 ms | 5.454 ms | 3.331 ms | 6.091 ms | 4.119 ms | 4.598 ms | 1.17x | 1.19x | 1.19x | 1.30x | 0.76x | 1.24x | 0.68x | 0.90x |
| `gorilla` | `idiomatic` | 1.262 ms | 1.326 ms | 1.479 ms | 999.42 us | 2.562 ms | 1.030 ms | 4.211 ms | 1.368 ms | 1.481 ms | 1.08x | 1.03x | 0.93x | 1.37x | 0.53x | 1.33x | 0.32x | 0.92x |
| `gorilla` | `optimized` | 833.78 us | 869.74 us | 787.77 us | 867.93 us | 1.926 ms | 874.12 us | 2.857 ms | 1.021 ms | 1.044 ms | 1.22x | 1.17x | 1.30x | 1.18x | 0.53x | 1.17x | 0.36x | 0.98x |
| `fannkuch_redux` | `idiomatic` | 1.457 ms | 1.215 ms | 1.509 ms | 1.154 ms | 1.741 ms | 817.00 us | 1.673 ms | 1.299 ms | 1.378 ms | 0.89x | 1.07x | 0.86x | 1.13x | 0.75x | 1.59x | 0.78x | 0.94x |
| `fannkuch_redux` | `optimized` | 882.17 us | 849.01 us | 793.23 us | 822.99 us | 849.57 us | 739.46 us | 1.036 ms | 890.50 us | 840.73 us | 1.01x | 1.05x | 1.12x | 1.08x | 1.05x | 1.20x | 0.86x | 1.06x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 763.42 us | 1.241 ms | 804.36 us | 872.24 us | 4.125 ms | 946.76 us | 3.563 ms | 1.203 ms | 1.028 ms | 1.58x | 0.97x | 1.50x | 1.38x | 0.29x | 1.27x | 0.34x | 1.17x |
| `richards` | `optimized` | 693.92 us | 633.30 us | 578.91 us | 698.52 us | 1.227 ms | 790.33 us | 1.447 ms | 1.226 ms | 939.33 us | 1.77x | 1.94x | 2.12x | 1.75x | 1.00x | 1.55x | 0.85x | 1.31x |
| `havlak` | `idiomatic` | 784.95 us | 1.063 ms | 1.007 ms | 358.63 us | 1.466 ms | 865.15 us | 3.115 ms | 1.218 ms | 908.62 us | 1.55x | 1.15x | 1.21x | 3.40x | 0.83x | 1.41x | 0.39x | 1.34x |
| `havlak` | `optimized` | 368.21 us | 338.75 us | 394.23 us | 376.48 us | 1.186 ms | 410.44 us | 689.46 us | 959.22 us | 523.08 us | 2.61x | 2.83x | 2.43x | 2.55x | 0.81x | 2.34x | 1.39x | 1.83x |
| `conjugate_gradient` | `idiomatic` | 1.339 ms | 1.715 ms | 1.520 ms | 2.090 ms | 3.335 ms | 1.634 ms | 139.475 ms | 1.783 ms | 1.820 ms | 1.33x | 1.04x | 1.17x | 0.85x | 0.53x | 1.09x | 0.01x | 0.98x |
| `conjugate_gradient` | `optimized` | 955.05 us | 932.73 us | 943.82 us | 1.254 ms | 3.070 ms | 1.074 ms | 154.486 ms | 1.157 ms | 1.046 ms | 1.21x | 1.24x | 1.23x | 0.92x | 0.38x | 1.08x | 0.01x | 1.11x |
| `factor_rho` | `idiomatic` | 2.937 ms | 2.988 ms | 2.974 ms | 3.321 ms | 3.064 ms | 2.986 ms | 3.137 ms | 3.294 ms | 3.336 ms | 1.12x | 1.10x | 1.11x | 0.99x | 1.08x | 1.10x | 1.05x | 0.99x |
| `factor_rho` | `optimized` | 1.080 ms | 1.101 ms | 1.083 ms | 1.504 ms | 1.444 ms | 1.084 ms | 2.004 ms | 1.083 ms | 1.245 ms | 1.00x | 0.98x | 1.00x | 0.72x | 0.75x | 1.00x | 0.54x | 0.87x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc).
