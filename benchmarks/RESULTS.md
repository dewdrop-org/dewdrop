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
| Clang C | 131 | 0.9726× | 45 |
| Rust | 131 | 0.9158× | 52 |
| Zig | 131 | 0.8828× | 53 |
| Upstream Goose | 131 | 0.7806× | 72 |
| Faun | 131 | 0.4136× | 126 |
| Blood | 131 | 0.8827× | 69 |
| UltraLang | 131 | 0.1643× | 128 |
| Dewdrop C (`dew cc`) | 131 | 0.9325× | 83 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.06x | 1.10x | 1.25x | 2.35x | 1.10x | 5.92x | 0.97x | 1.04x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.09x | 1.19x | 1.09x | 2.18x | 1.03x | 5.36x | 0.92x | 0.90x |
| Best-Case Optimized | 64 | 1.00x | 1.03x | 1.02x | 1.43x | 2.54x | 1.19x | 6.57x | 1.03x | 1.22x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.37x | 1.76x | 1.08x | 258.45x | 0.69x | 0.75x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.98x | 1.10x | 1.23x | 2.19x | 1.19x | 10.50x | 1.03x | 1.17x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.18x | 0.96x | 1.14x | 2.33x | 1.20x | 2.08x | 1.12x | 1.26x |
| Sorting & Substring Search | 8 | 1.00x | 0.75x | 1.00x | 1.48x | 3.21x | 0.95x | 2.81x | 0.61x | 1.10x |
| Graph Algorithms | 6 | 1.00x | 1.01x | 1.20x | 1.15x | 2.75x | 1.19x | 2.93x | 1.08x | 1.52x |
| Standard Library & Data Structures | 9 | 1.00x | 1.19x | 1.35x | 1.17x | 2.17x | 0.95x | 1.84x | 1.00x | 1.06x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 1.51x | 1.40x | 3.60x | 0.98x | 23.16x | 0.97x | 1.18x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.02x | 1.45x | 2.28x | 1.31x | 2.60x | 1.03x | 1.17x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.03x | 1.06x | 1.89x | 1.11x | 2.46x | 0.82x | 0.84x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.08x | 1.00x | 1.04x | 1.97x | 0.94x | 1.85x | 0.83x | 0.66x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.11x | 1.08x | 2.04x | 1.15x | 2.53x | 0.68x | 0.91x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.05x | 1.56x | 2.56x | 1.29x | 9.99x | 0.93x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.02x | 1.01x | 0.98x | 1.85x | 1.01x | 1.85x | 1.21x | 1.16x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.10x | 1.46x | 1.94x | 3.89x | 1.37x | 52.66x | 1.42x | 1.44x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.01x | 0.99x | 1.16x | 2.25x | 0.96x | 3.07x | 1.28x | 1.24x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.10x | 1.04x | 1.07x | 2.22x | 1.11x | 6.36x | 1.38x | 1.24x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 429 ms / 41.2 KiB | 2447 ms / 1998.7 KiB | 860 ms / 1219.2 KiB | 554 ms / 111.5 KiB | 344 ms / 65.0 KiB | 10 ms / 226.2 KiB | 21 ms / 112.1 KiB | 18 ms / 230.3 KiB | 57 ms / 139.6 KiB |
| `02_int_crypto` | 528 ms / 33.3 KiB | 2276 ms / 1971.9 KiB | 786 ms / 1191.1 KiB | 579 ms / 99.2 KiB | 314 ms / 76.9 KiB | 9 ms / 222.2 KiB | 16 ms / 114.9 KiB | 19 ms / 206.3 KiB | 42 ms / 128.0 KiB |
| `03_parsing_codecs` | 417 ms / 33.7 KiB | 2262 ms / 1990.6 KiB | 1647 ms / 1425.0 KiB | 779 ms / 99.5 KiB | 254 ms / 82.7 KiB | 10 ms / 246.2 KiB | 7 ms / 73.7 KiB | 29 ms / 226.3 KiB | 34 ms / 123.8 KiB |
| `04_sorting_search` | 443 ms / 29.6 KiB | 2504 ms / 1983.4 KiB | 1143 ms / 1215.1 KiB | 530 ms / 95.8 KiB | 156 ms / 64.3 KiB | 10 ms / 310.2 KiB | 5 ms / 51.2 KiB | 104 ms / 450.0 KiB | 24 ms / 111.8 KiB |
| `05_graphs` | 215 ms / 33.3 KiB | 2351 ms / 1969.4 KiB | 824 ms / 1231.3 KiB | 613 ms / 95.0 KiB | 161 ms / 59.4 KiB | 10 ms / 242.2 KiB | 4 ms / 46.3 KiB | 29 ms / 270.3 KiB | 25 ms / 115.8 KiB |
| `06_stdlib_collections` | 441 ms / 33.7 KiB | 2454 ms / 2002.2 KiB | 1135 ms / 1268.1 KiB | 699 ms / 99.5 KiB | 237 ms / 106.5 KiB | 10 ms / 226.2 KiB | 6 ms / 63.6 KiB | 21 ms / 230.3 KiB | 35 ms / 127.9 KiB |
| `07_numerical_linalg` | 395 ms / 33.7 KiB | 2338 ms / 1977.2 KiB | 701 ms / 1168.8 KiB | 443 ms / 95.3 KiB | 181 ms / 49.9 KiB | 10 ms / 226.2 KiB | 13 ms / 83.4 KiB | 15 ms / 202.3 KiB | 25 ms / 119.8 KiB |
| `08_codecs_hashing` | 319 ms / 25.2 KiB | 2007 ms / 1972.7 KiB | 582 ms / 1136.4 KiB | 383 ms / 87.1 KiB | 148 ms / 45.5 KiB | 10 ms / 214.2 KiB | 5 ms / 47.2 KiB | 12 ms / 186.3 KiB | 24 ms / 111.7 KiB |
| `09_dp_search` | 358 ms / 33.6 KiB | 2212 ms / 1978.1 KiB | 671 ms / 1157.5 KiB | 476 ms / 91.2 KiB | 197 ms / 60.8 KiB | 9 ms / 214.2 KiB | 4 ms / 45.3 KiB | 13 ms / 194.3 KiB | 23 ms / 111.8 KiB |
| `10_text_encoding` | 294 ms / 38.4 KiB | 2195 ms / 1984.0 KiB | 845 ms / 1194.4 KiB | 669 ms / 107.9 KiB | 205 ms / 74.4 KiB | 10 ms / 246.2 KiB | 7 ms / 66.0 KiB | 16 ms / 218.3 KiB | 28 ms / 120.2 KiB |
| `11_geometry_spatial` | 392 ms / 38.2 KiB | 2215 ms / 1987.3 KiB | 10972 ms / 4138.6 KiB | 782 ms / 107.5 KiB | 205 ms / 66.4 KiB | 10 ms / 254.2 KiB | 6 ms / 61.2 KiB | 32 ms / 298.3 KiB | 27 ms / 115.6 KiB |
| `12_math_sim` | 460 ms / 38.0 KiB | 2215 ms / 1980.7 KiB | 810 ms / 1187.3 KiB | 473 ms / 95.2 KiB | 223 ms / 65.6 KiB | 8 ms / 226.2 KiB | 15 ms / 95.2 KiB | 16 ms / 202.3 KiB | 29 ms / 119.8 KiB |
| `13_automata_sat` | 320 ms / 38.2 KiB | 2277 ms / 1988.1 KiB | 662 ms / 1166.8 KiB | 827 ms / 103.2 KiB | 287 ms / 114.5 KiB | 10 ms / 238.2 KiB | 7 ms / 66.7 KiB | 19 ms / 222.3 KiB | 28 ms / 120.2 KiB |
| `14_image_halide` | 872 ms / 102.1 KiB | 2459 ms / 2005.3 KiB | 767 ms / 1188.6 KiB | 842 ms / 111.8 KiB | 391 ms / 110.0 KiB | 10 ms / 274.2 KiB | 15 ms / 112.4 KiB | 22 ms / 242.3 KiB | 37 ms / 135.8 KiB |
| `15_crypto_combinatorics` | 492 ms / 37.7 KiB | 2384 ms / 1982.5 KiB | 1044 ms / 1292.9 KiB | 1037 ms / 111.2 KiB | 380 ms / 105.4 KiB | 8 ms / 238.2 KiB | 18 ms / 115.3 KiB | 23 ms / 234.3 KiB | 37 ms / 136.0 KiB |
| `16_runtime_dispatch` | 513 ms / 42.5 KiB | 2414 ms / 2002.8 KiB | 1012 ms / 1309.4 KiB | 1068 ms / 123.6 KiB | 334 ms / 110.0 KiB | 9 ms / 250.2 KiB | 16 ms / 129.3 KiB | 21 ms / 278.3 KiB | 36 ms / 140.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.585 ms | 1.945 ms | 1.414 ms | 2.390 ms | 2.597 ms | 1.480 ms | 755.408 ms | 2.555 ms | 2.403 ms | 1.61x | 1.31x | 1.81x | 1.07x | 0.98x | 1.73x | 0.00x | 1.06x |
| `nbody` | `optimized` | 1.037 ms | 1.045 ms | 1.064 ms | 2.118 ms | 2.200 ms | 969.51 us | 742.783 ms | 1.093 ms | 1.224 ms | 1.05x | 1.05x | 1.03x | 0.52x | 0.50x | 1.13x | 0.00x | 0.89x |
| `mandelbrot` | `idiomatic` | 8.065 ms | 9.445 ms | 9.434 ms | 9.052 ms | 8.731 ms | 9.434 ms | 517.635 ms | 2.256 ms | 2.266 ms | 0.28x | 0.24x | 0.24x | 0.25x | 0.26x | 0.24x | 0.00x | 1.00x |
| `mandelbrot` | `optimized` | 302.03 us | 327.83 us | 357.73 us | 733.53 us | 557.28 us | 367.41 us | 52.950 ms | 312.83 us | 375.14 us | 1.04x | 0.95x | 0.87x | 0.43x | 0.56x | 0.85x | 0.01x | 0.83x |
| `matmul` | `idiomatic` | 1.496 ms | 1.479 ms | 1.498 ms | 1.524 ms | 1.946 ms | 1.564 ms | 55.019 ms | 196.45 us | 189.06 us | 0.13x | 0.13x | 0.13x | 0.13x | 0.10x | 0.13x | 0.00x | 1.04x |
| `matmul` | `optimized` | 67.36 us | 73.59 us | 69.77 us | 77.95 us | 356.92 us | 98.46 us | 51.858 ms | 67.61 us | 79.91 us | 1.00x | 0.92x | 0.97x | 0.87x | 0.19x | 0.69x | 0.00x | 0.85x |
| `spectral_norm` | `idiomatic` | 6.207 ms | 6.287 ms | 6.352 ms | 6.687 ms | 6.549 ms | 6.385 ms | 1.100 s | 2.220 ms | 2.246 ms | 0.36x | 0.35x | 0.35x | 0.33x | 0.34x | 0.35x | 0.00x | 0.99x |
| `spectral_norm` | `optimized` | 1.518 ms | 1.519 ms | 1.518 ms | 1.531 ms | 2.219 ms | 1.524 ms | 1.039 s | 1.584 ms | 1.533 ms | 1.04x | 1.04x | 1.04x | 1.03x | 0.71x | 1.04x | 0.00x | 1.03x |
| `raytrace_spheres` | `idiomatic` | 476.88 us | 519.80 us | 526.96 us | 594.34 us | 719.81 us | 538.17 us | 108.679 ms | 523.39 us | 607.21 us | 1.10x | 1.01x | 0.99x | 0.88x | 0.73x | 0.97x | 0.00x | 0.86x |
| `raytrace_spheres` | `optimized` | 140.33 us | 128.66 us | 126.15 us | 235.36 us | 353.56 us | 137.54 us | 62.100 ms | 128.29 us | 173.28 us | 0.91x | 1.00x | 1.02x | 0.55x | 0.36x | 0.93x | 0.00x | 0.74x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 704.92 us | 746.82 us | 1.579 ms | 1.052 ms | 1.957 ms | 1.354 ms | 2.268 ms | 581.80 us | 547.67 us | 0.83x | 0.78x | 0.37x | 0.55x | 0.30x | 0.43x | 0.26x | 1.06x |
| `sieve` | `optimized` | 138.13 us | 133.78 us | 135.93 us | 260.66 us | 337.77 us | 205.61 us | 831.50 us | 150.92 us | 160.47 us | 1.09x | 1.13x | 1.11x | 0.58x | 0.45x | 0.73x | 0.18x | 0.94x |
| `sha256` | `idiomatic` | 717.88 us | 713.84 us | 692.28 us | 633.71 us | 922.17 us | 747.24 us | 3.426 ms | 738.54 us | 875.30 us | 1.03x | 1.03x | 1.07x | 1.17x | 0.80x | 0.99x | 0.22x | 0.84x |
| `sha256` | `optimized` | 639.48 us | 630.87 us | 588.70 us | 646.91 us | 812.02 us | 626.04 us | 1.963 ms | 641.94 us | 1.229 ms | 1.00x | 1.02x | 1.09x | 0.99x | 0.79x | 1.03x | 0.33x | 0.52x |
| `chacha20` | `idiomatic` | 1.238 ms | 1.213 ms | 1.180 ms | 1.581 ms | 3.291 ms | 1.213 ms | 10.343 ms | 1.537 ms | 1.450 ms | 1.24x | 1.27x | 1.30x | 0.97x | 0.47x | 1.27x | 0.15x | 1.06x |
| `chacha20` | `optimized` | 252.87 us | 250.42 us | 248.04 us | 273.50 us | 1.357 ms | 253.55 us | 3.650 ms | 269.20 us | 332.03 us | 1.06x | 1.07x | 1.09x | 0.98x | 0.20x | 1.06x | 0.07x | 0.81x |
| `fft` | `idiomatic` | 128.30 us | 129.35 us | 137.53 us | 122.41 us | 211.46 us | 148.69 us | 7.994 ms | 129.39 us | 136.23 us | 1.01x | 1.00x | 0.94x | 1.06x | 0.61x | 0.87x | 0.02x | 0.95x |
| `fft` | `optimized` | 55.44 us | 48.88 us | 61.84 us | 85.53 us | 113.77 us | 66.19 us | 3.832 ms | 57.69 us | 57.24 us | 1.04x | 1.18x | 0.93x | 0.67x | 0.51x | 0.87x | 0.02x | 1.01x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.06 us | 58.30 us | 63.73 us | 66.86 us | 146.50 us | 88.48 us | 190.31 us | 108.71 us | 108.62 us | 0.93x | 1.86x | 1.71x | 1.63x | 0.74x | 1.23x | 0.57x | 1.00x |
| `json_parse` | `optimized` | 54.13 us | 52.33 us | 50.34 us | 60.78 us | 100.39 us | 56.72 us | 128.65 us | 78.46 us | 70.02 us | 1.45x | 1.50x | 1.56x | 1.29x | 0.78x | 1.38x | 0.61x | 1.12x |
| `csv_parse` | `idiomatic` | 397.86 us | 596.93 us | 443.61 us | 392.06 us | 1.009 ms | 614.20 us | 774.85 us | 367.19 us | 431.25 us | 0.92x | 0.62x | 0.83x | 0.94x | 0.36x | 0.60x | 0.47x | 0.85x |
| `csv_parse` | `optimized` | 218.01 us | 211.99 us | 264.47 us | 377.14 us | 766.88 us | 254.56 us | 718.60 us | 249.03 us | 216.82 us | 1.14x | 1.17x | 0.94x | 0.66x | 0.32x | 0.98x | 0.35x | 1.15x |
| `base64` | `idiomatic` | 218.93 us | 273.69 us | 214.36 us | 246.42 us | 651.67 us | 289.91 us | 462.78 us | 279.82 us | 129.66 us | 1.28x | 1.02x | 1.31x | 1.14x | 0.43x | 0.97x | 0.60x | 2.16x |
| `base64` | `optimized` | 196.27 us | 199.88 us | 191.35 us | 180.20 us | 447.34 us | 212.89 us | 309.30 us | 131.85 us | 198.79 us | 0.67x | 0.66x | 0.69x | 0.73x | 0.29x | 0.62x | 0.43x | 0.66x |
| `lz_compress` | `idiomatic` | 187.88 us | 343.42 us | 196.94 us | 266.64 us | 471.51 us | 277.26 us | 482.33 us | 258.09 us | 462.46 us | 1.37x | 0.75x | 1.31x | 0.97x | 0.55x | 0.93x | 0.54x | 0.56x |
| `lz_compress` | `optimized` | 168.21 us | 196.22 us | 166.48 us | 214.65 us | 363.89 us | 178.40 us | 213.67 us | 189.09 us | 349.55 us | 1.12x | 0.96x | 1.14x | 0.88x | 0.52x | 1.06x | 0.88x | 0.54x |
| `expr_eval` | `idiomatic` | 251.87 us | 373.88 us | 235.68 us | 329.36 us | 729.90 us | 343.11 us | 561.80 us | 345.75 us | 380.43 us | 1.37x | 0.92x | 1.47x | 1.05x | 0.47x | 1.01x | 0.62x | 0.91x |
| `expr_eval` | `optimized` | 196.33 us | 377.83 us | 215.83 us | 266.95 us | 421.86 us | 269.66 us | 485.08 us | 241.12 us | 317.63 us | 1.23x | 0.64x | 1.12x | 0.90x | 0.57x | 0.89x | 0.50x | 0.76x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.828 ms | 937.67 us | 3.844 ms | 1.817 ms | 6.265 ms | 976.16 us | 5.169 ms | 985.20 us | 3.980 ms | 0.26x | 1.05x | 0.26x | 0.54x | 0.16x | 1.01x | 0.19x | 0.25x |
| `sort_u64` | `optimized` | 476.95 us | 492.24 us | 477.92 us | 777.14 us | 1.848 ms | 759.64 us | 1.094 ms | 379.45 us | 617.96 us | 0.80x | 0.77x | 0.79x | 0.49x | 0.21x | 0.50x | 0.35x | 0.61x |
| `sort_u32` | `idiomatic` | 3.766 ms | 930.78 us | 3.494 ms | 1.814 ms | 5.692 ms | 715.38 us | 5.393 ms | 914.09 us | 3.931 ms | 0.24x | 0.98x | 0.26x | 0.50x | 0.16x | 1.28x | 0.17x | 0.23x |
| `sort_u32` | `optimized` | 295.54 us | 297.11 us | 302.14 us | 523.95 us | 1.187 ms | 469.50 us | 1.004 ms | 333.21 us | 477.69 us | 1.13x | 1.12x | 1.10x | 0.64x | 0.28x | 0.71x | 0.33x | 0.70x |
| `binary_search` | `idiomatic` | 6.415 ms | 6.348 ms | 6.517 ms | 8.239 ms | 16.023 ms | 6.464 ms | 7.049 ms | 6.916 ms | 7.195 ms | 1.08x | 1.09x | 1.06x | 0.84x | 0.43x | 1.07x | 0.98x | 0.96x |
| `binary_search` | `optimized` | 1.872 ms | 1.844 ms | 1.833 ms | 3.167 ms | 4.571 ms | 6.478 ms | 7.305 ms | 1.880 ms | 1.938 ms | 1.00x | 1.02x | 1.03x | 0.59x | 0.41x | 0.29x | 0.26x | 0.97x |
| `string_search` | `idiomatic` | 2.661 ms | 3.906 ms | 2.625 ms | 3.407 ms | 7.663 ms | 3.064 ms | 6.464 ms | 1.371 ms | 1.250 ms | 0.52x | 0.35x | 0.52x | 0.40x | 0.18x | 0.45x | 0.21x | 1.10x |
| `string_search` | `optimized` | 237.98 us | 259.13 us | 248.68 us | 3.036 ms | 3.993 ms | 333.24 us | 5.925 ms | 137.56 us | 402.82 us | 0.58x | 0.53x | 0.55x | 0.05x | 0.03x | 0.41x | 0.02x | 0.34x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 486.41 us | 695.43 us | 845.79 us | 821.34 us | 1.107 ms | 523.25 us | 1.531 ms | 901.08 us | 895.61 us | 1.85x | 1.30x | 1.07x | 1.10x | 0.81x | 1.72x | 0.59x | 1.01x |
| `dijkstra` | `optimized` | 361.74 us | 358.17 us | 360.32 us | 391.81 us | 923.02 us | 431.29 us | 1.042 ms | 368.62 us | 414.09 us | 1.02x | 1.03x | 1.02x | 0.94x | 0.40x | 0.85x | 0.35x | 0.89x |
| `kruskal_mst` | `idiomatic` | 2.382 ms | 682.38 us | 2.396 ms | 933.47 us | 4.045 ms | 2.123 ms | 3.471 ms | 743.10 us | 2.463 ms | 0.31x | 1.09x | 0.31x | 0.80x | 0.18x | 0.35x | 0.21x | 0.30x |
| `kruskal_mst` | `optimized` | 198.30 us | 192.84 us | 203.77 us | 217.40 us | 737.33 us | 251.44 us | 491.13 us | 218.22 us | 265.73 us | 1.10x | 1.13x | 1.07x | 1.00x | 0.30x | 0.87x | 0.44x | 0.82x |
| `graph_scc_bfs` | `idiomatic` | 258.27 us | 351.89 us | 469.87 us | 399.36 us | 772.68 us | 363.58 us | 1.147 ms | 588.42 us | 469.39 us | 2.28x | 1.67x | 1.25x | 1.47x | 0.76x | 1.62x | 0.51x | 1.25x |
| `graph_scc_bfs` | `optimized` | 108.81 us | 211.86 us | 99.36 us | 206.03 us | 431.12 us | 154.97 us | 471.69 us | 116.22 us | 254.67 us | 1.07x | 0.55x | 1.17x | 0.56x | 0.27x | 0.75x | 0.25x | 0.46x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.240 ms | 1.818 ms | 4.465 ms | 2.275 ms | 5.611 ms | 1.373 ms | 4.176 ms | 2.596 ms | 3.156 ms | 0.80x | 1.43x | 0.58x | 1.14x | 0.46x | 1.89x | 0.62x | 0.82x |
| `hashmap_u64` | `optimized` | 1.052 ms | 1.059 ms | 1.050 ms | 1.101 ms | 3.075 ms | 1.234 ms | 1.636 ms | 1.102 ms | 1.240 ms | 1.05x | 1.04x | 1.05x | 1.00x | 0.36x | 0.89x | 0.67x | 0.89x |
| `hashmap_str` | `idiomatic` | 370.74 us | 1.741 ms | 322.73 us | 271.96 us | 2.057 ms | 456.92 us | 1.374 ms | 481.37 us | 610.57 us | 1.30x | 0.28x | 1.49x | 1.77x | 0.23x | 1.05x | 0.35x | 0.79x |
| `hashmap_str` | `optimized` | 165.27 us | 210.18 us | 151.46 us | 241.12 us | 340.21 us | 162.25 us | 295.15 us | 153.37 us | 167.43 us | 0.93x | 0.73x | 1.01x | 0.64x | 0.45x | 0.95x | 0.52x | 0.92x |
| `btree_ordered` | `stdlib` | 4.197 ms | 3.797 ms | 4.338 ms | 4.125 ms | 8.528 ms | 4.740 ms | 6.828 ms | 3.622 ms | 4.660 ms | 0.86x | 0.95x | 0.84x | 0.88x | 0.42x | 0.76x | 0.53x | 0.78x |
| `bitset_ops` | `idiomatic` | 734.63 us | 980.40 us | 2.122 ms | 2.917 ms | 4.633 ms | 761.39 us | 4.099 ms | 538.65 us | 571.54 us | 0.73x | 0.55x | 0.25x | 0.18x | 0.12x | 0.71x | 0.13x | 0.94x |
| `bitset_ops` | `optimized` | 563.90 us | 553.95 us | 563.18 us | 468.31 us | 600.14 us | 419.45 us | 682.50 us | 454.64 us | 566.31 us | 0.81x | 0.82x | 0.81x | 0.97x | 0.76x | 1.08x | 0.67x | 0.80x |
| `lru_cache` | `stdlib` | 594.71 us | 900.85 us | 2.629 ms | 913.44 us | 999.04 us | 850.78 us | 1.224 ms | 1.563 ms | 830.25 us | 2.63x | 1.73x | 0.59x | 1.71x | 1.56x | 1.84x | 1.28x | 1.88x |
| `fenwick_tree` | `stdlib` | 3.575 ms | 2.870 ms | 3.623 ms | 3.656 ms | 2.908 ms | 2.921 ms | 2.880 ms | 2.721 ms | 2.521 ms | 0.76x | 0.95x | 0.75x | 0.74x | 0.94x | 0.93x | 0.94x | 1.08x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 113.75 us | 352.14 us | 230.54 us | 184.50 us | 400.46 us | 106.29 us | 26.071 ms | 155.31 us | 167.24 us | 1.37x | 0.44x | 0.67x | 0.84x | 0.39x | 1.46x | 0.01x | 0.93x |
| `lu_solve` | `optimized` | 86.03 us | 79.09 us | 69.08 us | 173.37 us | 295.78 us | 83.71 us | 23.793 ms | 93.79 us | 98.24 us | 1.09x | 1.19x | 1.36x | 0.54x | 0.32x | 1.12x | 0.00x | 0.95x |
| `conv2d_blur` | `idiomatic` | 257.92 us | 262.25 us | 839.81 us | 550.66 us | 2.009 ms | 155.57 us | 2.934 ms | 177.26 us | 183.67 us | 0.69x | 0.68x | 0.21x | 0.32x | 0.09x | 1.14x | 0.06x | 0.97x |
| `conv2d_blur` | `optimized` | 111.63 us | 105.11 us | 109.09 us | 121.92 us | 422.46 us | 146.83 us | 1.910 ms | 95.37 us | 135.53 us | 0.85x | 0.91x | 0.87x | 0.78x | 0.23x | 0.65x | 0.05x | 0.70x |
| `prefix_hist` | `idiomatic` | 122.04 us | 138.13 us | 706.84 us | 137.62 us | 784.58 us | 136.38 us | 1.091 ms | 98.71 us | 176.38 us | 0.81x | 0.71x | 0.14x | 0.72x | 0.13x | 0.72x | 0.09x | 0.56x |
| `prefix_hist` | `optimized` | 94.41 us | 95.85 us | 102.64 us | 89.34 us | 238.84 us | 128.33 us | 330.51 us | 119.06 us | 126.20 us | 1.26x | 1.24x | 1.16x | 1.33x | 0.50x | 0.93x | 0.36x | 0.94x |
| `monte_carlo_pi` | `idiomatic` | 3.767 ms | 3.147 ms | 3.147 ms | 3.661 ms | 8.967 ms | 3.147 ms | 178.729 ms | 4.314 ms | 4.271 ms | 1.15x | 1.37x | 1.37x | 1.18x | 0.48x | 1.37x | 0.02x | 1.01x |
| `monte_carlo_pi` | `optimized` | 1.332 ms | 1.335 ms | 1.335 ms | 2.420 ms | 2.742 ms | 1.195 ms | 6.006 ms | 1.046 ms | 1.562 ms | 0.79x | 0.78x | 0.78x | 0.43x | 0.38x | 0.88x | 0.17x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.759 ms | 1.758 ms | 1.759 ms | 1.759 ms | 1.989 ms | 1.769 ms | 2.007 ms | 1.761 ms | 1.788 ms | 1.00x | 1.00x | 1.00x | 1.00x | 0.89x | 1.00x | 0.88x | 0.98x |
| `crc32` | `optimized` | 317.46 us | 492.16 us | 310.06 us | 289.80 us | 413.08 us | 328.38 us | 625.27 us | 322.62 us | 473.29 us | 1.02x | 0.66x | 1.04x | 1.11x | 0.78x | 0.98x | 0.52x | 0.68x |
| `xxhash64` | `idiomatic` | 56.47 us | 228.80 us | 56.41 us | 196.71 us | 395.71 us | 235.99 us | 649.14 us | 56.11 us | 74.03 us | 0.99x | 0.25x | 0.99x | 0.29x | 0.14x | 0.24x | 0.09x | 0.76x |
| `xxhash64` | `optimized` | 56.59 us | 56.32 us | 56.53 us | 187.65 us | 95.24 us | 72.06 us | 109.24 us | 56.65 us | 74.00 us | 1.00x | 1.01x | 1.00x | 0.30x | 0.59x | 0.79x | 0.52x | 0.77x |
| `varint_codec` | `idiomatic` | 1.077 ms | 1.221 ms | 1.116 ms | 1.249 ms | 1.884 ms | 1.265 ms | 1.489 ms | 1.257 ms | 1.353 ms | 1.17x | 1.03x | 1.13x | 1.01x | 0.67x | 0.99x | 0.84x | 0.93x |
| `varint_codec` | `optimized` | 842.39 us | 852.55 us | 855.29 us | 755.49 us | 1.494 ms | 862.93 us | 1.357 ms | 895.22 us | 820.22 us | 1.06x | 1.05x | 1.05x | 1.18x | 0.60x | 1.04x | 0.66x | 1.09x |
| `utf8_count` | `idiomatic` | 157.78 us | 188.11 us | 179.18 us | 128.58 us | 453.80 us | 178.94 us | 335.53 us | 153.21 us | 147.37 us | 0.97x | 0.81x | 0.86x | 1.19x | 0.34x | 0.86x | 0.46x | 1.04x |
| `utf8_count` | `optimized` | 23.15 us | 22.20 us | 22.82 us | 50.22 us | 110.72 us | 26.52 us | 204.71 us | 24.57 us | 26.91 us | 1.06x | 1.11x | 1.08x | 0.49x | 0.22x | 0.93x | 0.12x | 0.91x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.37 us | 294.42 us | 310.67 us | 253.18 us | 780.77 us | 352.39 us | 629.05 us | 51.64 us | 49.39 us | 0.18x | 0.18x | 0.17x | 0.20x | 0.07x | 0.15x | 0.08x | 1.05x |
| `knapsack_dp` | `optimized` | 40.53 us | 42.56 us | 40.82 us | 150.38 us | 533.19 us | 53.38 us | 450.96 us | 43.29 us | 40.98 us | 1.07x | 1.02x | 1.06x | 0.29x | 0.08x | 0.81x | 0.10x | 1.06x |
| `edit_distance` | `idiomatic` | 549.57 us | 540.37 us | 516.91 us | 262.41 us | 430.43 us | 586.26 us | 1.162 ms | 288.39 us | 286.86 us | 0.52x | 0.53x | 0.56x | 1.10x | 0.67x | 0.49x | 0.25x | 1.01x |
| `edit_distance` | `optimized` | 12.06 us | 11.79 us | 12.26 us | 12.15 us | 15.47 us | 12.32 us | 18.09 us | 13.20 us | 13.26 us | 1.09x | 1.12x | 1.08x | 1.09x | 0.85x | 1.07x | 0.73x | 1.00x |
| `nqueens_bt` | `idiomatic` | 27.061 ms | 28.727 ms | 27.697 ms | 27.988 ms | 41.397 ms | 28.471 ms | 40.464 ms | 35.260 ms | 36.211 ms | 1.30x | 1.23x | 1.27x | 1.26x | 0.85x | 1.24x | 0.87x | 0.97x |
| `nqueens_bt` | `optimized` | 1.708 ms | 1.712 ms | 1.894 ms | 1.612 ms | 1.826 ms | 1.821 ms | 2.536 ms | 2.056 ms | 2.070 ms | 1.20x | 1.20x | 1.09x | 1.28x | 1.13x | 1.13x | 0.81x | 0.99x |
| `astar_grid` | `idiomatic` | 1.479 ms | 1.055 ms | 1.643 ms | 1.359 ms | 1.842 ms | 1.543 ms | 4.969 ms | 1.452 ms | 2.021 ms | 0.98x | 1.38x | 0.88x | 1.07x | 0.79x | 0.94x | 0.29x | 0.72x |
| `astar_grid` | `optimized` | 891.03 us | 847.19 us | 834.33 us | 950.06 us | 1.910 ms | 969.99 us | 2.030 ms | 1.022 ms | 988.43 us | 1.15x | 1.21x | 1.23x | 1.08x | 0.54x | 1.05x | 0.50x | 1.03x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.365 ms | 2.496 ms | 2.294 ms | 2.334 ms | 4.070 ms | 2.385 ms | 3.160 ms | 2.627 ms | 2.717 ms | 1.11x | 1.05x | 1.15x | 1.13x | 0.65x | 1.10x | 0.83x | 0.97x |
| `huffman_codec` | `optimized` | 381.87 us | 432.55 us | 413.03 us | 447.64 us | 590.76 us | 452.81 us | 675.71 us | 387.49 us | 509.58 us | 1.01x | 0.90x | 0.94x | 0.87x | 0.66x | 0.86x | 0.57x | 0.76x |
| `hex_codec` | `idiomatic` | 3.367 ms | 3.681 ms | 3.497 ms | 3.154 ms | 4.751 ms | 347.25 us | 4.719 ms | 1.758 ms | 216.28 us | 0.52x | 0.48x | 0.50x | 0.56x | 0.37x | 5.06x | 0.37x | 8.13x |
| `hex_codec` | `optimized` | 393.34 us | 408.22 us | 453.50 us | 414.73 us | 1.261 ms | 401.07 us | 1.088 ms | 177.33 us | 233.90 us | 0.45x | 0.43x | 0.39x | 0.43x | 0.14x | 0.44x | 0.16x | 0.76x |
| `glob_match` | `idiomatic` | 81.511 ms | 99.648 ms | 65.169 ms | 73.249 ms | 155.146 ms | 109.375 ms | 124.028 ms | 37.070 ms | 32.577 ms | 0.45x | 0.37x | 0.57x | 0.51x | 0.24x | 0.34x | 0.30x | 1.14x |
| `glob_match` | `optimized` | 1.501 ms | 1.484 ms | 1.361 ms | 1.289 ms | 2.580 ms | 1.433 ms | 1.973 ms | 1.564 ms | 1.540 ms | 1.04x | 1.05x | 1.15x | 1.21x | 0.61x | 1.09x | 0.79x | 1.02x |
| `ip_cidr_match` | `idiomatic` | 3.067 ms | 3.316 ms | 3.369 ms | 4.911 ms | 6.483 ms | 4.607 ms | 6.456 ms | 5.207 ms | 3.620 ms | 1.70x | 1.57x | 1.55x | 1.06x | 0.80x | 1.13x | 0.81x | 1.44x |
| `ip_cidr_match` | `optimized` | 105.37 us | 108.38 us | 105.27 us | 102.12 us | 286.47 us | 265.84 us | 372.98 us | 108.11 us | 134.26 us | 1.03x | 1.00x | 1.03x | 1.06x | 0.38x | 0.41x | 0.29x | 0.81x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.379 ms | 1.457 ms | 3.327 ms | 1.710 ms | 4.682 ms | 3.618 ms | 4.414 ms | 1.552 ms | 3.375 ms | 0.46x | 1.06x | 0.47x | 0.91x | 0.33x | 0.43x | 0.35x | 0.46x |
| `convex_hull` | `optimized` | 210.68 us | 207.50 us | 239.47 us | 228.82 us | 299.48 us | 215.48 us | 275.94 us | 51.35 us | 263.58 us | 0.24x | 0.25x | 0.21x | 0.22x | 0.17x | 0.24x | 0.19x | 0.19x |
| `aabb_broadphase` | `idiomatic` | 1.562 ms | 2.250 ms | 1.798 ms | 1.825 ms | 2.515 ms | 2.457 ms | 5.094 ms | 272.92 us | 323.37 us | 0.17x | 0.12x | 0.15x | 0.15x | 0.11x | 0.11x | 0.05x | 0.84x |
| `aabb_broadphase` | `optimized` | 17.82 us | 19.93 us | 19.82 us | 20.27 us | 28.62 us | 18.06 us | 39.44 us | 17.54 us | 25.16 us | 0.98x | 0.88x | 0.88x | 0.87x | 0.61x | 0.97x | 0.44x | 0.70x |
| `kdtree_nn` | `idiomatic` | 29.779 ms | 33.767 ms | 29.190 ms | 28.417 ms | 48.163 ms | 30.761 ms | 51.185 ms | 37.106 ms | 33.769 ms | 1.25x | 1.10x | 1.27x | 1.31x | 0.77x | 1.21x | 0.72x | 1.10x |
| `kdtree_nn` | `optimized` | 1.525 ms | 1.412 ms | 1.553 ms | 1.474 ms | 2.574 ms | 1.365 ms | 2.559 ms | 1.461 ms | 1.440 ms | 0.96x | 1.03x | 0.94x | 0.99x | 0.57x | 1.07x | 0.57x | 1.01x |
| `triangle_raster` | `idiomatic` | 997.86 us | 1.651 ms | 1.710 ms | 1.071 ms | 5.415 ms | 1.759 ms | 6.163 ms | 1.853 ms | 1.036 ms | 1.86x | 1.12x | 1.08x | 1.73x | 0.34x | 1.05x | 0.30x | 1.79x |
| `triangle_raster` | `optimized` | 316.58 us | 314.40 us | 304.51 us | 806.02 us | 1.249 ms | 343.32 us | 2.398 ms | 332.92 us | 362.85 us | 1.05x | 1.06x | 1.09x | 0.41x | 0.27x | 0.97x | 0.14x | 0.92x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.000 ms | 1.067 ms | 1.005 ms | 1.076 ms | 1.831 ms | 1.154 ms | 4.265 ms | 1.132 ms | 1.268 ms | 1.13x | 1.06x | 1.13x | 1.05x | 0.62x | 0.98x | 0.27x | 0.89x |
| `bigint_mul` | `optimized` | 352.56 us | 349.04 us | 313.10 us | 517.60 us | 984.92 us | 764.85 us | 1.832 ms | 290.74 us | 291.99 us | 0.82x | 0.83x | 0.93x | 0.56x | 0.30x | 0.38x | 0.16x | 1.00x |
| `game_of_life` | `idiomatic` | 13.331 ms | 25.753 ms | 17.571 ms | 13.197 ms | 24.174 ms | 13.814 ms | 42.640 ms | 14.487 ms | 578.45 us | 1.09x | 0.56x | 0.82x | 1.10x | 0.60x | 1.05x | 0.34x | 25.04x |
| `game_of_life` | `optimized` | 99.43 us | 94.27 us | 95.54 us | 436.53 us | 356.00 us | 94.18 us | 832.63 us | 55.78 us | 56.03 us | 0.56x | 0.59x | 0.58x | 0.13x | 0.16x | 0.59x | 0.07x | 1.00x |
| `sparse_spmv` | `idiomatic` | 1.703 ms | 2.770 ms | 1.884 ms | 3.532 ms | 6.294 ms | 2.435 ms | 192.469 ms | 2.670 ms | 2.156 ms | 1.57x | 0.96x | 1.42x | 0.76x | 0.42x | 1.10x | 0.01x | 1.24x |
| `sparse_spmv` | `optimized` | 552.09 us | 557.34 us | 547.27 us | 991.89 us | 2.765 ms | 922.45 us | 173.477 ms | 586.16 us | 696.42 us | 1.06x | 1.05x | 1.07x | 0.59x | 0.21x | 0.64x | 0.00x | 0.84x |
| `bloom_filter` | `idiomatic` | 1.250 ms | 1.288 ms | 1.207 ms | 1.319 ms | 2.384 ms | 1.394 ms | 2.258 ms | 658.04 us | 664.55 us | 0.53x | 0.51x | 0.55x | 0.50x | 0.28x | 0.47x | 0.29x | 0.99x |
| `bloom_filter` | `optimized` | 560.83 us | 560.16 us | 675.36 us | 733.88 us | 885.60 us | 655.20 us | 1.457 ms | 654.76 us | 794.71 us | 1.17x | 1.17x | 0.97x | 0.89x | 0.74x | 1.00x | 0.45x | 0.82x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 828.50 us | 796.93 us | 999.33 us | 783.01 us | 1.646 ms | 816.72 us | 1.374 ms | 1.007 ms | 1.018 ms | 1.22x | 1.26x | 1.01x | 1.29x | 0.61x | 1.23x | 0.73x | 0.99x |
| `aho_corasick` | `optimized` | 330.89 us | 361.53 us | 312.37 us | 321.81 us | 646.08 us | 321.89 us | 489.04 us | 355.59 us | 418.04 us | 1.07x | 0.98x | 1.14x | 1.10x | 0.55x | 1.10x | 0.73x | 0.85x |
| `suffix_array` | `idiomatic` | 523.90 us | 632.58 us | 661.96 us | 585.51 us | 1.173 ms | 557.65 us | 1.926 ms | 742.93 us | 787.19 us | 1.42x | 1.17x | 1.12x | 1.27x | 0.63x | 1.33x | 0.39x | 0.94x |
| `suffix_array` | `optimized` | 411.81 us | 408.60 us | 424.87 us | 436.19 us | 1.070 ms | 455.66 us | 1.107 ms | 504.52 us | 559.68 us | 1.23x | 1.23x | 1.19x | 1.16x | 0.47x | 1.11x | 0.46x | 0.90x |
| `regex_nfa` | `idiomatic` | 3.306 ms | 3.316 ms | 2.409 ms | 3.033 ms | 6.965 ms | 2.536 ms | 5.365 ms | 5.693 ms | 3.174 ms | 1.72x | 1.72x | 2.36x | 1.88x | 0.82x | 2.25x | 1.06x | 1.79x |
| `regex_nfa` | `optimized` | 517.94 us | 500.74 us | 504.48 us | 453.45 us | 605.42 us | 533.37 us | 643.48 us | 508.90 us | 484.21 us | 0.98x | 1.02x | 1.01x | 1.12x | 0.84x | 0.95x | 0.79x | 1.05x |
| `sat_dpll` | `idiomatic` | 5.750 ms | 5.670 ms | 5.975 ms | 5.412 ms | 8.722 ms | 6.420 ms | 10.868 ms | 5.845 ms | 5.835 ms | 1.02x | 1.03x | 0.98x | 1.08x | 0.67x | 0.91x | 0.54x | 1.00x |
| `sat_dpll` | `optimized` | 1.010 ms | 998.57 us | 975.39 us | 1.058 ms | 1.619 ms | 1.109 ms | 1.483 ms | 1.217 ms | 1.133 ms | 1.20x | 1.22x | 1.25x | 1.15x | 0.75x | 1.10x | 0.82x | 1.07x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 574.79 us | 652.36 us | 645.86 us | 1.001 ms | 2.042 ms | 624.19 us | 72.772 ms | 758.68 us | 823.75 us | 1.32x | 1.16x | 1.17x | 0.76x | 0.37x | 1.22x | 0.01x | 0.92x |
| `bilateral_grid` | `optimized` | 399.10 us | 421.67 us | 707.50 us | 745.56 us | 1.557 ms | 471.77 us | 1.413 ms | 818.27 us | 766.40 us | 2.05x | 1.94x | 1.16x | 1.10x | 0.53x | 1.73x | 0.58x | 1.07x |
| `camera_pipe` | `idiomatic` | 2.112 ms | 1.505 ms | 1.987 ms | 1.972 ms | 5.992 ms | 1.468 ms | 7.731 ms | 3.127 ms | 2.971 ms | 1.48x | 2.08x | 1.57x | 1.59x | 0.52x | 2.13x | 0.40x | 1.05x |
| `camera_pipe` | `optimized` | 878.89 us | 868.89 us | 1.661 ms | 1.666 ms | 5.062 ms | 2.274 ms | 5.828 ms | 1.860 ms | 1.733 ms | 2.12x | 2.14x | 1.12x | 1.12x | 0.37x | 0.82x | 0.32x | 1.07x |
| `nl_means` | `idiomatic` | 730.68 us | 1.890 ms | 2.218 ms | 2.281 ms | 5.346 ms | 2.419 ms | 238.205 ms | 1.285 ms | 1.211 ms | 1.76x | 0.68x | 0.58x | 0.56x | 0.24x | 0.53x | 0.01x | 1.06x |
| `nl_means` | `optimized` | 562.47 us | 559.11 us | 565.47 us | 1.410 ms | 1.522 ms | 956.47 us | 165.398 ms | 748.87 us | 742.81 us | 1.33x | 1.34x | 1.32x | 0.53x | 0.49x | 0.78x | 0.00x | 1.01x |
| `jacobi_2d` | `idiomatic` | 1.222 ms | 1.309 ms | 2.533 ms | 2.296 ms | 4.230 ms | 1.117 ms | 257.835 ms | 1.023 ms | 1.084 ms | 0.84x | 0.78x | 0.40x | 0.45x | 0.24x | 0.92x | 0.00x | 0.94x |
| `jacobi_2d` | `optimized` | 960.28 us | 879.89 us | 880.40 us | 2.274 ms | 3.241 ms | 1.025 ms | 257.944 ms | 963.46 us | 1.205 ms | 1.00x | 1.09x | 1.09x | 0.42x | 0.30x | 0.94x | 0.00x | 0.80x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 291.88 us | 328.42 us | 318.20 us | 504.15 us | 1.209 ms | 355.53 us | 2.408 ms | 624.87 us | 402.58 us | 2.14x | 1.90x | 1.96x | 1.24x | 0.52x | 1.76x | 0.26x | 1.55x |
| `blake3` | `optimized` | 73.07 us | 75.22 us | 66.64 us | 289.25 us | 1.125 ms | 105.24 us | 1.277 ms | 106.31 us | 117.93 us | 1.45x | 1.41x | 1.60x | 0.37x | 0.09x | 1.01x | 0.08x | 0.90x |
| `bedcov` | `idiomatic` | 4.191 ms | 4.366 ms | 4.240 ms | 3.866 ms | 5.596 ms | 4.598 ms | 9.100 ms | 7.240 ms | 6.014 ms | 1.73x | 1.66x | 1.71x | 1.87x | 1.29x | 1.57x | 0.80x | 1.20x |
| `bedcov` | `optimized` | 3.580 ms | 3.498 ms | 3.440 ms | 3.159 ms | 5.453 ms | 3.396 ms | 6.096 ms | 4.099 ms | 4.708 ms | 1.15x | 1.17x | 1.19x | 1.30x | 0.75x | 1.21x | 0.67x | 0.87x |
| `gorilla` | `idiomatic` | 1.268 ms | 1.344 ms | 1.499 ms | 998.30 us | 2.567 ms | 1.037 ms | 4.222 ms | 1.353 ms | 1.503 ms | 1.07x | 1.01x | 0.90x | 1.36x | 0.53x | 1.31x | 0.32x | 0.90x |
| `gorilla` | `optimized` | 848.25 us | 888.93 us | 785.65 us | 868.05 us | 1.918 ms | 868.66 us | 2.862 ms | 1.054 ms | 1.055 ms | 1.24x | 1.19x | 1.34x | 1.21x | 0.55x | 1.21x | 0.37x | 1.00x |
| `fannkuch_redux` | `idiomatic` | 1.484 ms | 1.253 ms | 1.505 ms | 1.157 ms | 1.745 ms | 816.44 us | 1.669 ms | 1.335 ms | 1.392 ms | 0.90x | 1.07x | 0.89x | 1.15x | 0.77x | 1.64x | 0.80x | 0.96x |
| `fannkuch_redux` | `optimized` | 894.62 us | 858.49 us | 792.75 us | 821.66 us | 850.57 us | 749.05 us | 1.035 ms | 887.96 us | 852.64 us | 0.99x | 1.03x | 1.12x | 1.08x | 1.04x | 1.19x | 0.86x | 1.04x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 765.42 us | 1.243 ms | 806.88 us | 868.47 us | 4.140 ms | 928.70 us | 3.567 ms | 1.189 ms | 1.010 ms | 1.55x | 0.96x | 1.47x | 1.37x | 0.29x | 1.28x | 0.33x | 1.18x |
| `richards` | `optimized` | 696.45 us | 633.89 us | 590.20 us | 701.45 us | 1.231 ms | 791.83 us | 1.451 ms | 1.219 ms | 933.19 us | 1.75x | 1.92x | 2.06x | 1.74x | 0.99x | 1.54x | 0.84x | 1.31x |
| `havlak` | `idiomatic` | 797.04 us | 951.52 us | 1.006 ms | 361.60 us | 1.369 ms | 848.75 us | 3.430 ms | 1.230 ms | 925.24 us | 1.54x | 1.29x | 1.22x | 3.40x | 0.90x | 1.45x | 0.36x | 1.33x |
| `havlak` | `optimized` | 368.40 us | 334.54 us | 391.76 us | 374.28 us | 1.190 ms | 410.79 us | 697.23 us | 583.31 us | 516.88 us | 1.58x | 1.74x | 1.49x | 1.56x | 0.49x | 1.42x | 0.84x | 1.13x |
| `conjugate_gradient` | `idiomatic` | 1.340 ms | 1.723 ms | 1.521 ms | 2.094 ms | 3.346 ms | 1.637 ms | 140.002 ms | 1.731 ms | 1.831 ms | 1.29x | 1.00x | 1.14x | 0.83x | 0.52x | 1.06x | 0.01x | 0.95x |
| `conjugate_gradient` | `optimized` | 947.20 us | 937.13 us | 938.03 us | 1.265 ms | 3.065 ms | 1.071 ms | 154.986 ms | 1.316 ms | 1.041 ms | 1.39x | 1.40x | 1.40x | 1.04x | 0.43x | 1.23x | 0.01x | 1.26x |
| `factor_rho` | `idiomatic` | 2.944 ms | 2.989 ms | 2.988 ms | 3.317 ms | 3.074 ms | 2.971 ms | 3.137 ms | 3.293 ms | 3.345 ms | 1.12x | 1.10x | 1.10x | 0.99x | 1.07x | 1.11x | 1.05x | 0.98x |
| `factor_rho` | `optimized` | 1.084 ms | 1.115 ms | 1.079 ms | 1.502 ms | 1.449 ms | 1.079 ms | 2.006 ms | 1.082 ms | 1.245 ms | 1.00x | 0.97x | 1.00x | 0.72x | 0.75x | 1.00x | 0.54x | 0.87x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc).
