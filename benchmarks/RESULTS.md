# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, blood, ultra, kujo, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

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
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=x86_64` (x86-64-v3, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux` (C99 + `<immintrin.h>` AVX2/FMA direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 0.9590× | 44 |
| Rust | 131 | 0.9143× | 49 |
| Zig | 131 | 0.8698× | 55 |
| Upstream Goose | 131 | 0.7848× | 76 |
| Faun | 131 | 0.4191× | 126 |
| Blood | 131 | 0.8846× | 66 |
| UltraLang | 131 | 0.1615× | 128 |
| Kujo | 131 | 0.0009× | 131 |
| Dewdrop C (`dew cc`) | 131 | 0.9038× | 83 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.05x | 1.10x | 1.22x | 2.29x | 1.08x | 5.94x | 1019.23x | 0.96x | 1.06x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.19x | 1.08x | 2.12x | 1.01x | 5.37x | 859.59x | 0.89x | 0.94x |
| Best-Case Optimized | 64 | 1.00x | 1.02x | 1.02x | 1.39x | 2.48x | 1.17x | 6.60x | 1218.20x | 1.03x | 1.21x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.05x | 1.03x | 1.37x | 1.75x | 1.08x | 258.09x | 803.67x | 0.75x | 0.82x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.98x | 1.09x | 1.22x | 2.18x | 1.19x | 10.44x | 3520.82x | 1.02x | 1.16x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.07x | 0.96x | 1.14x | 2.04x | 1.20x | 2.12x | 1019.35x | 1.13x | 1.32x |
| Sorting & Substring Search | 8 | 1.00x | 0.75x | 1.00x | 1.05x | 2.21x | 0.81x | 2.78x | 524.08x | 0.60x | 1.37x |
| Graph Algorithms | 6 | 1.00x | 0.95x | 1.19x | 1.10x | 2.73x | 1.20x | 2.92x | 324.55x | 1.05x | 1.51x |
| Standard Library & Data Structures | 9 | 1.00x | 1.07x | 1.35x | 1.17x | 2.16x | 0.96x | 1.85x | 668.02x | 0.97x | 1.06x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 1.51x | 1.40x | 3.60x | 0.97x | 23.15x | 2609.14x | 0.82x | 1.17x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.02x | 1.45x | 2.50x | 1.31x | 2.61x | 2200.88x | 1.04x | 1.05x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.03x | 1.05x | 1.89x | 1.10x | 2.46x | 717.49x | 0.82x | 0.84x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.17x | 1.01x | 1.05x | 1.99x | 0.97x | 1.86x | 1088.48x | 0.78x | 0.66x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.03x | 1.12x | 1.09x | 2.06x | 1.16x | 2.55x | 846.71x | 0.64x | 0.92x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.05x | 1.58x | 2.58x | 1.29x | 10.03x | 4262.06x | 0.93x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.03x | 1.00x | 0.98x | 1.84x | 0.99x | 1.84x | 330.21x | 1.24x | 1.16x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.09x | 1.46x | 1.95x | 3.83x | 1.18x | 52.74x | 2013.31x | 1.36x | 1.43x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.01x | 1.01x | 1.17x | 2.29x | 0.97x | 3.12x | 1112.96x | 1.30x | 1.24x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.10x | 1.03x | 1.07x | 2.25x | 1.11x | 6.39x | 290.43x | 1.39x | 1.24x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Kujo Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 402 ms / 41.2 KiB | 2289 ms / 1998.7 KiB | 787 ms / 1219.2 KiB | 1523 ms / 111.5 KiB | 296 ms / 65.0 KiB | 425 ms / 158.5 KiB | 15 ms / 112.1 KiB | 26 ms / 0.0 KiB | 17 ms / 226.1 KiB | 47 ms / 143.4 KiB |
| `02_int_crypto` | 450 ms / 33.3 KiB | 2263 ms / 1971.9 KiB | 717 ms / 1191.1 KiB | 532 ms / 99.2 KiB | 337 ms / 76.9 KiB | 400 ms / 156.3 KiB | 15 ms / 114.9 KiB | 26 ms / 0.0 KiB | 22 ms / 206.1 KiB | 40 ms / 131.8 KiB |
| `03_parsing_codecs` | 415 ms / 33.7 KiB | 2471 ms / 1990.6 KiB | 1454 ms / 1425.0 KiB | 661 ms / 99.5 KiB | 235 ms / 82.7 KiB | 409 ms / 180.9 KiB | 7 ms / 68.1 KiB | 28 ms / 0.0 KiB | 29 ms / 246.1 KiB | 32 ms / 127.6 KiB |
| `04_sorting_search` | 370 ms / 29.6 KiB | 2264 ms / 1983.4 KiB | 955 ms / 1215.1 KiB | 507 ms / 95.8 KiB | 153 ms / 64.3 KiB | 494 ms / 216.9 KiB | 5 ms / 51.2 KiB | 29 ms / 0.0 KiB | 105 ms / 437.2 KiB | 27 ms / 115.6 KiB |
| `05_graphs` | 205 ms / 33.3 KiB | 2266 ms / 1969.4 KiB | 813 ms / 1231.3 KiB | 596 ms / 95.0 KiB | 144 ms / 59.4 KiB | 459 ms / 172.6 KiB | 5 ms / 46.3 KiB | 26 ms / 0.0 KiB | 29 ms / 270.1 KiB | 28 ms / 119.5 KiB |
| `06_stdlib_collections` | 420 ms / 33.7 KiB | 2582 ms / 2002.2 KiB | 990 ms / 1268.1 KiB | 670 ms / 99.5 KiB | 222 ms / 106.5 KiB | 450 ms / 193.5 KiB | 6 ms / 63.6 KiB | 28 ms / 0.0 KiB | 22 ms / 234.1 KiB | 34 ms / 131.6 KiB |
| `07_numerical_linalg` | 372 ms / 33.7 KiB | 2169 ms / 1977.2 KiB | 722 ms / 1168.8 KiB | 442 ms / 95.3 KiB | 197 ms / 49.9 KiB | 441 ms / 157.8 KiB | 12 ms / 83.4 KiB | 23 ms / 0.0 KiB | 16 ms / 202.1 KiB | 29 ms / 123.5 KiB |
| `08_codecs_hashing` | 338 ms / 25.2 KiB | 2163 ms / 1972.7 KiB | 576 ms / 1136.4 KiB | 403 ms / 87.1 KiB | 146 ms / 45.5 KiB | 420 ms / 150.0 KiB | 5 ms / 47.2 KiB | 28 ms / 0.0 KiB | 14 ms / 186.1 KiB | 27 ms / 115.4 KiB |
| `09_dp_search` | 349 ms / 33.6 KiB | 2187 ms / 1978.1 KiB | 658 ms / 1157.5 KiB | 438 ms / 91.2 KiB | 181 ms / 60.8 KiB | 406 ms / 147.4 KiB | 5 ms / 45.3 KiB | 25 ms / 0.0 KiB | 15 ms / 190.1 KiB | 29 ms / 119.6 KiB |
| `10_text_encoding` | 269 ms / 38.4 KiB | 2325 ms / 1984.0 KiB | 847 ms / 1194.4 KiB | 659 ms / 107.9 KiB | 203 ms / 74.4 KiB | 415 ms / 180.3 KiB | 7 ms / 66.0 KiB | 29 ms / 0.0 KiB | 18 ms / 214.1 KiB | 29 ms / 124.0 KiB |
| `11_geometry_spatial` | 390 ms / 38.2 KiB | 2194 ms / 1987.3 KiB | 11003 ms / 4138.6 KiB | 712 ms / 107.5 KiB | 188 ms / 66.4 KiB | 387 ms / 186.5 KiB | 7 ms / 61.2 KiB | 26 ms / 0.0 KiB | 34 ms / 298.1 KiB | 30 ms / 119.4 KiB |
| `12_math_sim` | 479 ms / 38.0 KiB | 2227 ms / 1980.7 KiB | 788 ms / 1187.3 KiB | 445 ms / 95.2 KiB | 204 ms / 65.6 KiB | 408 ms / 160.6 KiB | 14 ms / 95.2 KiB | 25 ms / 0.0 KiB | 17 ms / 202.1 KiB | 32 ms / 123.5 KiB |
| `13_automata_sat` | 304 ms / 38.2 KiB | 2399 ms / 1988.1 KiB | 698 ms / 1166.8 KiB | 836 ms / 103.2 KiB | 277 ms / 114.5 KiB | 427 ms / 175.8 KiB | 7 ms / 66.7 KiB | 26 ms / 0.0 KiB | 19 ms / 222.1 KiB | 31 ms / 124.0 KiB |
| `14_image_halide` | 818 ms / 102.1 KiB | 2383 ms / 2005.3 KiB | 745 ms / 1188.6 KiB | 843 ms / 111.8 KiB | 377 ms / 110.0 KiB | 426 ms / 209.9 KiB | 16 ms / 112.4 KiB | 28 ms / 0.0 KiB | 23 ms / 238.1 KiB | 39 ms / 139.6 KiB |
| `15_crypto_combinatorics` | 470 ms / 37.7 KiB | 2227 ms / 1982.5 KiB | 996 ms / 1292.9 KiB | 996 ms / 111.2 KiB | 374 ms / 105.4 KiB | 421 ms / 169.1 KiB | 15 ms / 115.3 KiB | 28 ms / 0.0 KiB | 22 ms / 238.1 KiB | 37 ms / 139.8 KiB |
| `16_runtime_dispatch` | 485 ms / 42.5 KiB | 2651 ms / 2002.8 KiB | 1019 ms / 1309.4 KiB | 1069 ms / 123.6 KiB | 318 ms / 110.0 KiB | 442 ms / 182.0 KiB | 15 ms / 129.3 KiB | 26 ms / 0.0 KiB | 22 ms / 278.1 KiB | 37 ms / 140.1 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.579 ms | 1.944 ms | 1.411 ms | 2.388 ms | 2.579 ms | 1.478 ms | 752.417 ms | 966.746 ms | 2.559 ms | 2.402 ms | 1.62x | 1.32x | 1.81x | 1.07x | 0.99x | 1.73x | 0.00x | 0.00x | 1.07x |
| `nbody` | `optimized` | 1.048 ms | 1.045 ms | 1.064 ms | 2.115 ms | 2.190 ms | 969.33 us | 740.805 ms | 609.702 ms | 1.085 ms | 1.226 ms | 1.03x | 1.04x | 1.02x | 0.51x | 0.50x | 1.12x | 0.00x | 0.00x | 0.88x |
| `mandelbrot` | `idiomatic` | 8.077 ms | 9.442 ms | 9.449 ms | 9.062 ms | 8.736 ms | 9.442 ms | 515.963 ms | 1.631 s | 2.260 ms | 2.262 ms | 0.28x | 0.24x | 0.24x | 0.25x | 0.26x | 0.24x | 0.00x | 0.00x | 1.00x |
| `mandelbrot` | `optimized` | 301.29 us | 327.62 us | 357.22 us | 733.70 us | 557.18 us | 367.17 us | 52.956 ms | 90.116 ms | 313.18 us | 356.49 us | 1.04x | 0.96x | 0.88x | 0.43x | 0.56x | 0.85x | 0.01x | 0.00x | 0.88x |
| `matmul` | `idiomatic` | 1.485 ms | 1.474 ms | 1.490 ms | 1.542 ms | 1.874 ms | 1.555 ms | 54.980 ms | 860.438 ms | 191.05 us | 190.25 us | 0.13x | 0.13x | 0.13x | 0.12x | 0.10x | 0.12x | 0.00x | 0.00x | 1.00x |
| `matmul` | `optimized` | 66.97 us | 72.42 us | 70.17 us | 77.99 us | 354.25 us | 98.15 us | 51.840 ms | 332.618 ms | 67.23 us | 79.89 us | 1.00x | 0.93x | 0.96x | 0.86x | 0.19x | 0.69x | 0.00x | 0.00x | 0.84x |
| `spectral_norm` | `idiomatic` | 6.235 ms | 6.293 ms | 6.343 ms | 6.686 ms | 6.595 ms | 6.308 ms | 1.095 s | 6.496 s | 5.721 ms | 5.696 ms | 0.92x | 0.91x | 0.90x | 0.86x | 0.87x | 0.91x | 0.01x | 0.00x | 1.00x |
| `spectral_norm` | `optimized` | 1.529 ms | 1.519 ms | 1.519 ms | 1.524 ms | 2.212 ms | 1.517 ms | 1.038 s | 2.302 s | 1.580 ms | 1.540 ms | 1.03x | 1.04x | 1.04x | 1.04x | 0.71x | 1.04x | 0.00x | 0.00x | 1.03x |
| `raytrace_spheres` | `idiomatic` | 477.89 us | 519.67 us | 527.03 us | 593.58 us | 719.65 us | 538.35 us | 108.327 ms | 560.617 ms | 521.28 us | 610.20 us | 1.09x | 1.00x | 0.99x | 0.88x | 0.72x | 0.97x | 0.00x | 0.00x | 0.85x |
| `raytrace_spheres` | `optimized` | 138.58 us | 128.28 us | 126.02 us | 234.53 us | 352.24 us | 137.82 us | 62.045 ms | 136.697 ms | 125.18 us | 172.62 us | 0.90x | 0.98x | 0.99x | 0.53x | 0.36x | 0.91x | 0.00x | 0.00x | 0.73x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 691.60 us | 742.39 us | 1.583 ms | 1.053 ms | 1.932 ms | 1.342 ms | 2.310 ms | 811.416 ms | 559.41 us | 549.19 us | 0.81x | 0.75x | 0.35x | 0.53x | 0.29x | 0.42x | 0.24x | 0.00x | 1.02x |
| `sieve` | `optimized` | 137.69 us | 134.23 us | 135.96 us | 260.04 us | 337.19 us | 204.11 us | 840.61 us | 68.197 ms | 149.24 us | 162.47 us | 1.08x | 1.11x | 1.10x | 0.57x | 0.44x | 0.73x | 0.18x | 0.00x | 0.92x |
| `sha256` | `idiomatic` | 714.00 us | 714.62 us | 693.76 us | 633.46 us | 921.47 us | 748.62 us | 3.422 ms | 12.372 s | 737.21 us | 873.65 us | 1.03x | 1.03x | 1.06x | 1.16x | 0.80x | 0.98x | 0.22x | 0.00x | 0.84x |
| `sha256` | `optimized` | 623.27 us | 635.37 us | 587.08 us | 646.25 us | 809.60 us | 625.16 us | 1.947 ms | 3.172 s | 628.10 us | 1.224 ms | 1.01x | 0.99x | 1.07x | 0.97x | 0.78x | 1.00x | 0.32x | 0.00x | 0.51x |
| `chacha20` | `idiomatic` | 1.240 ms | 1.216 ms | 1.180 ms | 1.580 ms | 3.293 ms | 1.208 ms | 10.318 ms | 27.105 s | 1.537 ms | 1.449 ms | 1.24x | 1.26x | 1.30x | 0.97x | 0.47x | 1.27x | 0.15x | 0.00x | 1.06x |
| `chacha20` | `optimized` | 250.00 us | 250.36 us | 248.24 us | 274.27 us | 1.350 ms | 253.14 us | 3.629 ms | 7.037 s | 270.08 us | 322.25 us | 1.08x | 1.08x | 1.09x | 0.98x | 0.20x | 1.07x | 0.07x | 0.00x | 0.84x |
| `fft` | `idiomatic` | 131.78 us | 130.92 us | 135.65 us | 121.88 us | 208.29 us | 152.26 us | 7.932 ms | 88.858 ms | 129.89 us | 138.88 us | 0.99x | 0.99x | 0.96x | 1.07x | 0.62x | 0.85x | 0.02x | 0.00x | 0.94x |
| `fft` | `optimized` | 58.84 us | 49.69 us | 59.89 us | 84.93 us | 114.06 us | 70.10 us | 3.745 ms | 65.357 ms | 58.18 us | 55.58 us | 0.99x | 1.17x | 0.97x | 0.69x | 0.51x | 0.83x | 0.02x | 0.00x | 1.05x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.01 us | 58.55 us | 63.65 us | 67.00 us | 147.65 us | 88.59 us | 193.58 us | 86.257 ms | 109.98 us | 108.61 us | 0.94x | 1.88x | 1.73x | 1.64x | 0.74x | 1.24x | 0.57x | 0.00x | 1.01x |
| `json_parse` | `optimized` | 54.28 us | 52.34 us | 50.29 us | 59.13 us | 100.90 us | 56.85 us | 153.73 us | 28.561 ms | 78.20 us | 70.11 us | 1.44x | 1.49x | 1.56x | 1.32x | 0.78x | 1.38x | 0.51x | 0.00x | 1.12x |
| `csv_parse` | `idiomatic` | 393.91 us | 595.96 us | 443.04 us | 392.31 us | 701.72 us | 610.37 us | 783.63 us | 354.613 ms | 367.56 us | 431.41 us | 0.93x | 0.62x | 0.83x | 0.94x | 0.52x | 0.60x | 0.47x | 0.00x | 0.85x |
| `csv_parse` | `optimized` | 218.17 us | 212.12 us | 263.74 us | 376.03 us | 464.25 us | 255.14 us | 727.27 us | 187.202 ms | 248.44 us | 216.11 us | 1.14x | 1.17x | 0.94x | 0.66x | 0.54x | 0.97x | 0.34x | 0.00x | 1.15x |
| `base64` | `idiomatic` | 218.76 us | 274.18 us | 214.05 us | 246.77 us | 457.85 us | 290.19 us | 465.61 us | 409.000 ms | 283.39 us | 207.48 us | 1.30x | 1.03x | 1.32x | 1.15x | 0.62x | 0.98x | 0.61x | 0.00x | 1.37x |
| `base64` | `optimized` | 198.94 us | 250.03 us | 191.77 us | 182.00 us | 362.03 us | 213.02 us | 310.12 us | 324.082 ms | 131.59 us | 198.24 us | 0.66x | 0.53x | 0.69x | 0.72x | 0.36x | 0.62x | 0.42x | 0.00x | 0.66x |
| `lz_compress` | `idiomatic` | 188.81 us | 252.90 us | 199.01 us | 264.81 us | 477.27 us | 276.93 us | 476.15 us | 255.863 ms | 259.83 us | 463.28 us | 1.38x | 1.03x | 1.31x | 0.98x | 0.54x | 0.94x | 0.55x | 0.00x | 0.56x |
| `lz_compress` | `optimized` | 168.15 us | 166.56 us | 165.12 us | 213.95 us | 373.34 us | 178.33 us | 214.00 us | 219.796 ms | 188.06 us | 350.06 us | 1.12x | 1.13x | 1.14x | 0.88x | 0.50x | 1.05x | 0.88x | 0.00x | 0.54x |
| `expr_eval` | `idiomatic` | 248.31 us | 256.18 us | 236.25 us | 331.02 us | 744.51 us | 343.05 us | 550.82 us | 261.472 ms | 353.51 us | 379.87 us | 1.42x | 1.38x | 1.50x | 1.07x | 0.47x | 1.03x | 0.64x | 0.00x | 0.93x |
| `expr_eval` | `optimized` | 195.91 us | 242.12 us | 210.14 us | 270.19 us | 430.91 us | 276.14 us | 485.46 us | 139.410 ms | 245.01 us | 318.49 us | 1.25x | 1.01x | 1.17x | 0.91x | 0.57x | 0.89x | 0.50x | 0.00x | 0.77x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.828 ms | 940.71 us | 3.846 ms | 1.336 ms | 4.908 ms | 765.47 us | 5.160 ms | 757.946 ms | 997.15 us | 3.951 ms | 0.26x | 1.06x | 0.26x | 0.75x | 0.20x | 1.30x | 0.19x | 0.00x | 0.25x |
| `sort_u64` | `optimized` | 470.49 us | 493.89 us | 473.57 us | 563.99 us | 1.250 ms | 574.01 us | 1.104 ms | 374.538 ms | 382.42 us | 614.33 us | 0.81x | 0.77x | 0.81x | 0.68x | 0.31x | 0.67x | 0.35x | 0.00x | 0.62x |
| `sort_u32` | `idiomatic` | 3.770 ms | 930.45 us | 3.509 ms | 1.328 ms | 4.522 ms | 477.34 us | 5.396 ms | 322.079 ms | 912.27 us | 3.954 ms | 0.24x | 0.98x | 0.26x | 0.69x | 0.20x | 1.91x | 0.17x | 0.00x | 0.23x |
| `sort_u32` | `optimized` | 310.59 us | 305.88 us | 318.33 us | 369.52 us | 823.40 us | 344.48 us | 941.25 us | 429.062 ms | 325.15 us | 479.48 us | 1.05x | 1.06x | 1.02x | 0.88x | 0.39x | 0.94x | 0.35x | 0.00x | 0.68x |
| `binary_search` | `idiomatic` | 6.387 ms | 6.286 ms | 6.580 ms | 6.460 ms | 10.625 ms | 6.433 ms | 7.022 ms | 5.790 s | 6.601 ms | 7.201 ms | 1.03x | 1.05x | 1.00x | 1.02x | 0.62x | 1.03x | 0.94x | 0.00x | 0.92x |
| `binary_search` | `optimized` | 1.844 ms | 1.814 ms | 1.857 ms | 2.013 ms | 2.785 ms | 6.416 ms | 7.326 ms | 1.042 s | 1.938 ms | 1.911 ms | 1.05x | 1.07x | 1.04x | 0.96x | 0.70x | 0.30x | 0.26x | 0.00x | 1.01x |
| `string_search` | `idiomatic` | 2.712 ms | 3.900 ms | 2.639 ms | 2.410 ms | 5.270 ms | 3.063 ms | 6.372 ms | 1.155 s | 1.365 ms | 7.745 ms | 0.50x | 0.35x | 0.52x | 0.57x | 0.26x | 0.45x | 0.21x | 0.00x | 0.18x |
| `string_search` | `optimized` | 233.44 us | 260.30 us | 247.50 us | 2.055 ms | 2.482 ms | 329.14 us | 5.894 ms | 327.475 ms | 137.69 us | 406.31 us | 0.59x | 0.53x | 0.56x | 0.07x | 0.06x | 0.42x | 0.02x | 0.00x | 0.34x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 486.95 us | 696.55 us | 845.60 us | 830.04 us | 1.109 ms | 526.36 us | 1.528 ms | 190.582 ms | 775.45 us | 896.93 us | 1.59x | 1.11x | 0.92x | 0.93x | 0.70x | 1.47x | 0.51x | 0.00x | 0.86x |
| `dijkstra` | `optimized` | 362.11 us | 362.12 us | 360.23 us | 392.75 us | 924.73 us | 429.21 us | 1.042 ms | 80.519 ms | 368.47 us | 413.31 us | 1.02x | 1.02x | 1.02x | 0.94x | 0.40x | 0.86x | 0.35x | 0.00x | 0.89x |
| `kruskal_mst` | `idiomatic` | 2.381 ms | 684.04 us | 2.400 ms | 934.63 us | 4.057 ms | 2.180 ms | 3.482 ms | 255.206 ms | 764.37 us | 2.495 ms | 0.32x | 1.12x | 0.32x | 0.82x | 0.19x | 0.35x | 0.22x | 0.00x | 0.31x |
| `kruskal_mst` | `optimized` | 198.84 us | 195.22 us | 205.63 us | 217.07 us | 733.60 us | 251.58 us | 490.26 us | 148.736 ms | 223.77 us | 267.25 us | 1.13x | 1.15x | 1.09x | 1.03x | 0.31x | 0.89x | 0.46x | 0.00x | 0.84x |
| `graph_scc_bfs` | `idiomatic` | 270.25 us | 365.48 us | 471.25 us | 399.52 us | 776.05 us | 378.30 us | 1.142 ms | 114.215 ms | 569.37 us | 472.33 us | 2.11x | 1.56x | 1.21x | 1.43x | 0.73x | 1.51x | 0.50x | 0.00x | 1.21x |
| `graph_scc_bfs` | `optimized` | 107.45 us | 142.51 us | 98.85 us | 164.09 us | 422.16 us | 156.94 us | 483.76 us | 42.592 ms | 116.75 us | 250.25 us | 1.09x | 0.82x | 1.18x | 0.71x | 0.28x | 0.74x | 0.24x | 0.00x | 0.47x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.230 ms | 1.876 ms | 4.485 ms | 2.301 ms | 5.481 ms | 1.384 ms | 4.172 ms | 612.365 ms | 2.572 ms | 3.171 ms | 0.80x | 1.37x | 0.57x | 1.12x | 0.47x | 1.86x | 0.62x | 0.00x | 0.81x |
| `hashmap_u64` | `optimized` | 1.048 ms | 1.063 ms | 1.044 ms | 1.101 ms | 3.048 ms | 1.234 ms | 1.635 ms | 412.200 ms | 1.098 ms | 1.247 ms | 1.05x | 1.03x | 1.05x | 1.00x | 0.36x | 0.89x | 0.67x | 0.00x | 0.88x |
| `hashmap_str` | `idiomatic` | 370.03 us | 1.678 ms | 327.18 us | 280.13 us | 2.076 ms | 468.42 us | 1.385 ms | 731.531 ms | 447.56 us | 614.20 us | 1.21x | 0.27x | 1.37x | 1.60x | 0.22x | 0.96x | 0.32x | 0.00x | 0.73x |
| `hashmap_str` | `optimized` | 166.67 us | 157.27 us | 145.63 us | 242.83 us | 345.19 us | 161.84 us | 294.68 us | 409.268 ms | 152.49 us | 169.06 us | 0.91x | 0.97x | 1.05x | 0.63x | 0.44x | 0.94x | 0.52x | 0.00x | 0.90x |
| `btree_ordered` | `stdlib` | 4.155 ms | 3.583 ms | 4.331 ms | 4.097 ms | 8.426 ms | 4.862 ms | 7.194 ms | 1.173 s | 3.758 ms | 4.657 ms | 0.90x | 1.05x | 0.87x | 0.92x | 0.45x | 0.77x | 0.52x | 0.00x | 0.81x |
| `bitset_ops` | `idiomatic` | 735.13 us | 750.22 us | 2.123 ms | 2.914 ms | 4.623 ms | 764.77 us | 4.079 ms | 2.323 s | 542.65 us | 573.54 us | 0.74x | 0.72x | 0.26x | 0.19x | 0.12x | 0.71x | 0.13x | 0.00x | 0.95x |
| `bitset_ops` | `optimized` | 563.96 us | 553.81 us | 564.89 us | 468.85 us | 601.05 us | 422.48 us | 680.42 us | 356.320 ms | 455.29 us | 568.52 us | 0.81x | 0.82x | 0.81x | 0.97x | 0.76x | 1.08x | 0.67x | 0.00x | 0.80x |
| `lru_cache` | `stdlib` | 598.72 us | 669.95 us | 2.624 ms | 918.07 us | 994.82 us | 879.96 us | 1.214 ms | 285.700 ms | 1.227 ms | 831.62 us | 2.05x | 1.83x | 0.47x | 1.34x | 1.23x | 1.39x | 1.01x | 0.00x | 1.48x |
| `fenwick_tree` | `stdlib` | 3.626 ms | 2.683 ms | 3.699 ms | 3.659 ms | 2.837 ms | 2.946 ms | 2.875 ms | 985.915 ms | 2.779 ms | 2.518 ms | 0.77x | 1.04x | 0.75x | 0.76x | 0.98x | 0.94x | 0.97x | 0.00x | 1.10x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 110.46 us | 351.66 us | 230.94 us | 184.47 us | 400.23 us | 102.54 us | 26.008 ms | 188.305 ms | 154.03 us | 165.58 us | 1.39x | 0.44x | 0.67x | 0.83x | 0.38x | 1.50x | 0.01x | 0.00x | 0.93x |
| `lu_solve` | `optimized` | 85.86 us | 79.04 us | 68.98 us | 173.66 us | 294.94 us | 84.86 us | 23.782 ms | 141.162 ms | 93.38 us | 97.55 us | 1.09x | 1.18x | 1.35x | 0.54x | 0.32x | 1.10x | 0.00x | 0.00x | 0.96x |
| `conv2d_blur` | `idiomatic` | 261.02 us | 264.16 us | 844.47 us | 557.15 us | 1.997 ms | 154.18 us | 3.001 ms | 1.125 s | 171.75 us | 178.57 us | 0.66x | 0.65x | 0.20x | 0.31x | 0.09x | 1.11x | 0.06x | 0.00x | 0.96x |
| `conv2d_blur` | `optimized` | 112.89 us | 103.95 us | 109.04 us | 124.52 us | 421.38 us | 148.30 us | 1.906 ms | 550.670 ms | 95.37 us | 133.08 us | 0.84x | 0.92x | 0.87x | 0.77x | 0.23x | 0.64x | 0.05x | 0.00x | 0.72x |
| `prefix_hist` | `idiomatic` | 123.58 us | 138.16 us | 710.96 us | 138.27 us | 783.34 us | 136.89 us | 1.060 ms | 283.186 ms | 98.29 us | 176.99 us | 0.80x | 0.71x | 0.14x | 0.71x | 0.13x | 0.72x | 0.09x | 0.00x | 0.56x |
| `prefix_hist` | `optimized` | 93.99 us | 96.08 us | 102.83 us | 88.73 us | 243.75 us | 128.68 us | 336.39 us | 139.882 ms | 118.58 us | 126.52 us | 1.26x | 1.23x | 1.15x | 1.34x | 0.49x | 0.92x | 0.35x | 0.00x | 0.94x |
| `monte_carlo_pi` | `idiomatic` | 3.783 ms | 3.145 ms | 3.147 ms | 3.684 ms | 8.976 ms | 3.154 ms | 178.671 ms | 7.170 s | 1.206 ms | 4.273 ms | 0.32x | 0.38x | 0.38x | 0.33x | 0.13x | 0.38x | 0.01x | 0.00x | 0.28x |
| `monte_carlo_pi` | `optimized` | 1.334 ms | 1.330 ms | 1.334 ms | 2.420 ms | 2.740 ms | 1.205 ms | 6.004 ms | 7.525 s | 1.047 ms | 1.561 ms | 0.79x | 0.79x | 0.79x | 0.43x | 0.38x | 0.87x | 0.17x | 0.00x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.759 ms | 1.759 ms | 1.760 ms | 1.758 ms | 2.037 ms | 1.770 ms | 2.036 ms | 1.168 s | 1.761 ms | 1.777 ms | 1.00x | 1.00x | 1.00x | 1.00x | 0.86x | 0.99x | 0.86x | 0.00x | 0.99x |
| `crc32` | `optimized` | 318.64 us | 492.27 us | 310.70 us | 289.75 us | 422.87 us | 326.54 us | 628.08 us | 554.770 ms | 322.75 us | 361.78 us | 1.01x | 0.66x | 1.04x | 1.11x | 0.76x | 0.99x | 0.51x | 0.00x | 0.89x |
| `xxhash64` | `idiomatic` | 56.15 us | 228.36 us | 56.27 us | 196.57 us | 399.60 us | 235.52 us | 650.46 us | 1.340 s | 56.28 us | 59.15 us | 1.00x | 0.25x | 1.00x | 0.29x | 0.14x | 0.24x | 0.09x | 0.00x | 0.95x |
| `xxhash64` | `optimized` | 56.13 us | 56.24 us | 56.24 us | 184.46 us | 96.47 us | 72.16 us | 108.83 us | 692.796 ms | 56.52 us | 57.14 us | 1.01x | 1.00x | 1.00x | 0.31x | 0.59x | 0.78x | 0.52x | 0.00x | 0.99x |
| `varint_codec` | `idiomatic` | 1.080 ms | 1.219 ms | 1.117 ms | 1.250 ms | 1.924 ms | 1.256 ms | 1.499 ms | 860.948 ms | 1.258 ms | 1.199 ms | 1.16x | 1.03x | 1.13x | 1.01x | 0.65x | 1.00x | 0.84x | 0.00x | 1.05x |
| `varint_codec` | `optimized` | 842.83 us | 854.13 us | 856.83 us | 756.33 us | 1.564 ms | 862.75 us | 1.364 ms | 468.022 ms | 896.21 us | 818.80 us | 1.06x | 1.05x | 1.05x | 1.18x | 0.57x | 1.04x | 0.66x | 0.00x | 1.09x |
| `utf8_count` | `idiomatic` | 158.41 us | 184.25 us | 179.16 us | 128.50 us | 459.73 us | 178.85 us | 336.60 us | 138.745 ms | 153.12 us | 147.56 us | 0.97x | 0.83x | 0.85x | 1.19x | 0.33x | 0.86x | 0.45x | 0.00x | 1.04x |
| `utf8_count` | `optimized` | 23.14 us | 22.25 us | 22.82 us | 50.53 us | 195.38 us | 26.37 us | 204.86 us | 96.514 ms | 25.12 us | 27.05 us | 1.09x | 1.13x | 1.10x | 0.50x | 0.13x | 0.95x | 0.12x | 0.00x | 0.93x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.64 us | 293.62 us | 309.47 us | 255.17 us | 782.77 us | 352.92 us | 630.93 us | 169.778 ms | 51.63 us | 49.78 us | 0.18x | 0.18x | 0.17x | 0.20x | 0.07x | 0.15x | 0.08x | 0.00x | 1.04x |
| `knapsack_dp` | `optimized` | 40.56 us | 42.27 us | 40.63 us | 150.71 us | 532.67 us | 52.71 us | 450.55 us | 174.268 ms | 44.35 us | 41.34 us | 1.09x | 1.05x | 1.09x | 0.29x | 0.08x | 0.84x | 0.10x | 0.00x | 1.07x |
| `edit_distance` | `idiomatic` | 550.31 us | 540.74 us | 517.27 us | 262.37 us | 430.31 us | 588.65 us | 1.160 ms | 237.800 ms | 288.32 us | 285.97 us | 0.52x | 0.53x | 0.56x | 1.10x | 0.67x | 0.49x | 0.25x | 0.00x | 1.01x |
| `edit_distance` | `optimized` | 12.06 us | 11.81 us | 12.26 us | 12.15 us | 15.46 us | 12.31 us | 18.05 us | 29.495 ms | 13.73 us | 13.20 us | 1.14x | 1.16x | 1.12x | 1.13x | 0.89x | 1.12x | 0.76x | 0.00x | 1.04x |
| `nqueens_bt` | `idiomatic` | 27.182 ms | 28.723 ms | 27.733 ms | 27.945 ms | 41.479 ms | 27.556 ms | 40.522 ms | 6.943 s | 35.188 ms | 36.152 ms | 1.29x | 1.23x | 1.27x | 1.26x | 0.85x | 1.28x | 0.87x | 0.01x | 0.97x |
| `nqueens_bt` | `optimized` | 1.711 ms | 1.713 ms | 1.895 ms | 1.614 ms | 1.832 ms | 1.823 ms | 2.541 ms | 1.328 s | 2.054 ms | 2.074 ms | 1.20x | 1.20x | 1.08x | 1.27x | 1.12x | 1.13x | 0.81x | 0.00x | 0.99x |
| `astar_grid` | `idiomatic` | 1.483 ms | 1.059 ms | 1.645 ms | 1.350 ms | 1.844 ms | 1.490 ms | 5.010 ms | 552.358 ms | 1.446 ms | 2.023 ms | 0.97x | 1.37x | 0.88x | 1.07x | 0.78x | 0.97x | 0.29x | 0.00x | 0.71x |
| `astar_grid` | `optimized` | 891.39 us | 848.87 us | 833.18 us | 947.73 us | 1.917 ms | 974.02 us | 2.032 ms | 308.813 ms | 1.027 ms | 971.73 us | 1.15x | 1.21x | 1.23x | 1.08x | 0.54x | 1.05x | 0.51x | 0.00x | 1.06x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.360 ms | 2.501 ms | 2.294 ms | 2.351 ms | 4.076 ms | 2.406 ms | 3.163 ms | 1.659 s | 2.621 ms | 2.713 ms | 1.11x | 1.05x | 1.14x | 1.12x | 0.64x | 1.09x | 0.83x | 0.00x | 0.97x |
| `huffman_codec` | `optimized` | 380.71 us | 432.43 us | 413.30 us | 448.69 us | 592.29 us | 453.20 us | 674.71 us | 543.225 ms | 384.94 us | 508.81 us | 1.01x | 0.89x | 0.93x | 0.86x | 0.65x | 0.85x | 0.57x | 0.00x | 0.76x |
| `hex_codec` | `idiomatic` | 3.303 ms | 3.679 ms | 3.497 ms | 3.162 ms | 4.765 ms | 347.49 us | 4.717 ms | 3.914 s | 1.760 ms | 215.69 us | 0.53x | 0.48x | 0.50x | 0.56x | 0.37x | 5.06x | 0.37x | 0.00x | 8.16x |
| `hex_codec` | `optimized` | 389.93 us | 408.27 us | 455.15 us | 415.10 us | 1.259 ms | 399.22 us | 1.089 ms | 1.597 s | 156.81 us | 234.21 us | 0.40x | 0.38x | 0.34x | 0.38x | 0.12x | 0.39x | 0.14x | 0.00x | 0.67x |
| `glob_match` | `idiomatic` | 81.550 ms | 99.713 ms | 65.706 ms | 73.620 ms | 154.623 ms | 109.266 ms | 124.088 ms | 39.959 s | 36.644 ms | 32.544 ms | 0.45x | 0.37x | 0.56x | 0.50x | 0.24x | 0.34x | 0.30x | 0.00x | 1.13x |
| `glob_match` | `optimized` | 1.494 ms | 1.478 ms | 1.368 ms | 1.289 ms | 2.584 ms | 1.431 ms | 1.981 ms | 964.564 ms | 1.560 ms | 1.558 ms | 1.04x | 1.06x | 1.14x | 1.21x | 0.60x | 1.09x | 0.79x | 0.00x | 1.00x |
| `ip_cidr_match` | `idiomatic` | 3.061 ms | 3.331 ms | 3.368 ms | 4.925 ms | 6.475 ms | 4.869 ms | 6.473 ms | 2.001 s | 3.658 ms | 3.612 ms | 1.20x | 1.10x | 1.09x | 0.74x | 0.57x | 0.75x | 0.57x | 0.00x | 1.01x |
| `ip_cidr_match` | `optimized` | 105.82 us | 203.91 us | 108.28 us | 103.33 us | 296.75 us | 302.71 us | 369.47 us | 207.191 ms | 112.52 us | 133.91 us | 1.06x | 0.55x | 1.04x | 1.09x | 0.38x | 0.37x | 0.30x | 0.00x | 0.84x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.377 ms | 1.456 ms | 3.339 ms | 1.706 ms | 4.694 ms | 3.607 ms | 4.428 ms | 1.522 s | 1.551 ms | 3.390 ms | 0.46x | 1.07x | 0.46x | 0.91x | 0.33x | 0.43x | 0.35x | 0.00x | 0.46x |
| `convex_hull` | `optimized` | 210.21 us | 206.41 us | 238.54 us | 229.00 us | 299.95 us | 216.50 us | 278.26 us | 206.315 ms | 51.16 us | 263.99 us | 0.24x | 0.25x | 0.21x | 0.22x | 0.17x | 0.24x | 0.18x | 0.00x | 0.19x |
| `aabb_broadphase` | `idiomatic` | 1.556 ms | 2.249 ms | 1.795 ms | 1.883 ms | 2.525 ms | 2.405 ms | 5.134 ms | 809.873 ms | 273.52 us | 322.48 us | 0.18x | 0.12x | 0.15x | 0.15x | 0.11x | 0.11x | 0.05x | 0.00x | 0.85x |
| `aabb_broadphase` | `optimized` | 17.14 us | 20.35 us | 19.69 us | 20.28 us | 28.41 us | 19.08 us | 39.49 us | 25.982 ms | 19.14 us | 25.08 us | 1.12x | 0.94x | 0.97x | 0.94x | 0.67x | 1.00x | 0.48x | 0.00x | 0.76x |
| `kdtree_nn` | `idiomatic` | 29.791 ms | 34.034 ms | 30.001 ms | 28.278 ms | 48.869 ms | 30.893 ms | 51.054 ms | 13.775 s | 37.563 ms | 34.393 ms | 1.26x | 1.10x | 1.25x | 1.33x | 0.77x | 1.22x | 0.74x | 0.00x | 1.09x |
| `kdtree_nn` | `optimized` | 1.522 ms | 1.414 ms | 1.548 ms | 1.475 ms | 2.576 ms | 1.373 ms | 2.554 ms | 693.294 ms | 1.484 ms | 1.505 ms | 0.97x | 1.05x | 0.96x | 1.01x | 0.58x | 1.08x | 0.58x | 0.00x | 0.99x |
| `triangle_raster` | `idiomatic` | 996.81 us | 1.652 ms | 1.721 ms | 1.072 ms | 5.437 ms | 1.759 ms | 6.210 ms | 3.066 s | 1.017 ms | 1.006 ms | 1.02x | 0.62x | 0.59x | 0.95x | 0.19x | 0.58x | 0.16x | 0.00x | 1.01x |
| `triangle_raster` | `optimized` | 316.42 us | 317.13 us | 307.38 us | 799.71 us | 1.263 ms | 341.19 us | 2.418 ms | 369.857 ms | 328.82 us | 367.31 us | 1.04x | 1.04x | 1.07x | 0.41x | 0.26x | 0.96x | 0.14x | 0.00x | 0.90x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.000 ms | 1.067 ms | 1.006 ms | 1.076 ms | 1.839 ms | 1.156 ms | 4.272 ms | 7.980 s | 1.131 ms | 1.260 ms | 1.13x | 1.06x | 1.12x | 1.05x | 0.61x | 0.98x | 0.26x | 0.00x | 0.90x |
| `bigint_mul` | `optimized` | 352.59 us | 347.75 us | 313.56 us | 516.67 us | 989.85 us | 765.60 us | 1.839 ms | 5.681 s | 301.28 us | 290.85 us | 0.85x | 0.87x | 0.96x | 0.58x | 0.30x | 0.39x | 0.16x | 0.00x | 1.04x |
| `game_of_life` | `idiomatic` | 13.294 ms | 25.674 ms | 17.642 ms | 13.231 ms | 24.184 ms | 13.800 ms | 42.720 ms | 10.393 s | 14.598 ms | 584.03 us | 1.10x | 0.57x | 0.83x | 1.10x | 0.60x | 1.06x | 0.34x | 0.00x | 24.99x |
| `game_of_life` | `optimized` | 99.41 us | 94.13 us | 95.47 us | 437.27 us | 357.80 us | 94.14 us | 828.48 us | 1.697 s | 55.86 us | 55.93 us | 0.56x | 0.59x | 0.59x | 0.13x | 0.16x | 0.59x | 0.07x | 0.00x | 1.00x |
| `sparse_spmv` | `idiomatic` | 1.677 ms | 2.784 ms | 1.879 ms | 3.774 ms | 6.309 ms | 2.433 ms | 193.324 ms | 3.773 s | 2.545 ms | 2.134 ms | 1.52x | 0.91x | 1.35x | 0.67x | 0.40x | 1.05x | 0.01x | 0.00x | 1.19x |
| `sparse_spmv` | `optimized` | 545.06 us | 554.27 us | 557.22 us | 984.58 us | 2.764 ms | 921.38 us | 174.192 ms | 1.684 s | 569.70 us | 691.69 us | 1.05x | 1.03x | 1.02x | 0.58x | 0.21x | 0.62x | 0.00x | 0.00x | 0.82x |
| `bloom_filter` | `idiomatic` | 1.245 ms | 1.285 ms | 1.210 ms | 1.318 ms | 2.382 ms | 1.391 ms | 2.256 ms | 4.398 s | 640.90 us | 662.18 us | 0.51x | 0.50x | 0.53x | 0.49x | 0.27x | 0.46x | 0.28x | 0.00x | 0.97x |
| `bloom_filter` | `optimized` | 563.29 us | 560.27 us | 676.00 us | 749.09 us | 890.84 us | 642.79 us | 1.455 ms | 1.456 s | 645.08 us | 793.03 us | 1.15x | 1.15x | 0.95x | 0.86x | 0.72x | 1.00x | 0.44x | 0.00x | 0.81x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 827.39 us | 791.28 us | 998.42 us | 781.67 us | 1.663 ms | 796.70 us | 1.375 ms | 213.654 ms | 1.033 ms | 1.012 ms | 1.25x | 1.30x | 1.03x | 1.32x | 0.62x | 1.30x | 0.75x | 0.00x | 1.02x |
| `aho_corasick` | `optimized` | 329.52 us | 341.95 us | 310.50 us | 321.26 us | 651.38 us | 315.12 us | 475.56 us | 71.581 ms | 357.26 us | 416.14 us | 1.08x | 1.04x | 1.15x | 1.11x | 0.55x | 1.13x | 0.75x | 0.00x | 0.86x |
| `suffix_array` | `idiomatic` | 527.63 us | 637.19 us | 653.89 us | 591.09 us | 1.146 ms | 552.58 us | 1.942 ms | 345.402 ms | 824.14 us | 786.75 us | 1.56x | 1.29x | 1.26x | 1.39x | 0.72x | 1.49x | 0.42x | 0.00x | 1.05x |
| `suffix_array` | `optimized` | 414.64 us | 412.19 us | 424.22 us | 434.09 us | 1.042 ms | 454.67 us | 1.116 ms | 221.580 ms | 505.11 us | 554.08 us | 1.22x | 1.23x | 1.19x | 1.16x | 0.48x | 1.11x | 0.45x | 0.00x | 0.91x |
| `regex_nfa` | `idiomatic` | 3.308 ms | 3.710 ms | 2.465 ms | 3.028 ms | 6.821 ms | 2.478 ms | 5.352 ms | 951.420 ms | 5.758 ms | 3.176 ms | 1.74x | 1.55x | 2.34x | 1.90x | 0.84x | 2.32x | 1.08x | 0.01x | 1.81x |
| `regex_nfa` | `optimized` | 509.62 us | 508.19 us | 489.75 us | 452.50 us | 597.37 us | 516.60 us | 642.28 us | 427.280 ms | 508.64 us | 484.48 us | 1.00x | 1.00x | 1.04x | 1.12x | 0.85x | 0.98x | 0.79x | 0.00x | 1.05x |
| `sat_dpll` | `idiomatic` | 5.744 ms | 5.551 ms | 5.778 ms | 5.371 ms | 8.877 ms | 6.317 ms | 10.879 ms | 1.314 s | 5.897 ms | 5.945 ms | 1.03x | 1.06x | 1.02x | 1.10x | 0.66x | 0.93x | 0.54x | 0.00x | 0.99x |
| `sat_dpll` | `optimized` | 1.008 ms | 996.49 us | 944.24 us | 1.056 ms | 1.605 ms | 1.083 ms | 1.465 ms | 131.614 ms | 1.217 ms | 1.122 ms | 1.21x | 1.22x | 1.29x | 1.15x | 0.76x | 1.12x | 0.83x | 0.01x | 1.08x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 578.60 us | 655.10 us | 646.24 us | 998.92 us | 2.003 ms | 617.55 us | 72.259 ms | 1.157 s | 758.51 us | 822.55 us | 1.31x | 1.16x | 1.17x | 0.76x | 0.38x | 1.23x | 0.01x | 0.00x | 0.92x |
| `bilateral_grid` | `optimized` | 401.44 us | 420.38 us | 706.79 us | 741.14 us | 1.542 ms | 463.45 us | 1.416 ms | 354.326 ms | 741.26 us | 767.59 us | 1.85x | 1.76x | 1.05x | 1.00x | 0.48x | 1.60x | 0.52x | 0.00x | 0.97x |
| `camera_pipe` | `idiomatic` | 2.180 ms | 1.493 ms | 1.984 ms | 1.978 ms | 5.740 ms | 1.436 ms | 7.718 ms | 2.191 s | 2.467 ms | 3.000 ms | 1.13x | 1.65x | 1.24x | 1.25x | 0.43x | 1.72x | 0.32x | 0.00x | 0.82x |
| `camera_pipe` | `optimized` | 877.08 us | 863.94 us | 1.660 ms | 1.686 ms | 5.024 ms | 1.444 ms | 5.853 ms | 1.235 s | 1.864 ms | 1.735 ms | 2.13x | 2.16x | 1.12x | 1.11x | 0.37x | 1.29x | 0.32x | 0.00x | 1.07x |
| `nl_means` | `idiomatic` | 722.48 us | 1.886 ms | 2.218 ms | 2.291 ms | 5.241 ms | 1.901 ms | 238.056 ms | 5.287 s | 1.287 ms | 1.189 ms | 1.78x | 0.68x | 0.58x | 0.56x | 0.25x | 0.68x | 0.01x | 0.00x | 1.08x |
| `nl_means` | `optimized` | 562.66 us | 556.83 us | 570.42 us | 1.405 ms | 1.509 ms | 719.00 us | 166.066 ms | 887.324 ms | 748.06 us | 699.44 us | 1.33x | 1.34x | 1.31x | 0.53x | 0.50x | 1.04x | 0.00x | 0.00x | 1.07x |
| `jacobi_2d` | `idiomatic` | 1.222 ms | 1.263 ms | 2.532 ms | 2.319 ms | 4.202 ms | 985.20 us | 258.843 ms | 3.954 s | 1.011 ms | 1.095 ms | 0.83x | 0.80x | 0.40x | 0.44x | 0.24x | 1.03x | 0.00x | 0.00x | 0.92x |
| `jacobi_2d` | `optimized` | 924.06 us | 879.55 us | 880.45 us | 2.267 ms | 3.212 ms | 956.87 us | 258.146 ms | 2.676 s | 964.92 us | 1.188 ms | 1.04x | 1.10x | 1.10x | 0.43x | 0.30x | 1.01x | 0.00x | 0.00x | 0.81x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 289.24 us | 324.80 us | 320.92 us | 497.46 us | 1.203 ms | 350.72 us | 2.421 ms | 6.789 s | 640.67 us | 394.18 us | 2.22x | 1.97x | 2.00x | 1.29x | 0.53x | 1.83x | 0.26x | 0.00x | 1.63x |
| `blake3` | `optimized` | 72.56 us | 73.49 us | 66.68 us | 290.30 us | 1.123 ms | 105.58 us | 1.280 ms | 1.425 s | 107.41 us | 116.22 us | 1.48x | 1.46x | 1.61x | 0.37x | 0.10x | 1.02x | 0.08x | 0.00x | 0.92x |
| `bedcov` | `idiomatic` | 4.148 ms | 4.367 ms | 4.240 ms | 3.862 ms | 5.595 ms | 4.591 ms | 9.160 ms | 1.189 s | 7.214 ms | 5.949 ms | 1.74x | 1.65x | 1.70x | 1.87x | 1.29x | 1.57x | 0.79x | 0.01x | 1.21x |
| `bedcov` | `optimized` | 3.496 ms | 3.459 ms | 3.402 ms | 3.152 ms | 5.410 ms | 3.317 ms | 6.095 ms | 575.030 ms | 4.097 ms | 4.591 ms | 1.17x | 1.18x | 1.20x | 1.30x | 0.76x | 1.24x | 0.67x | 0.01x | 0.89x |
| `gorilla` | `idiomatic` | 1.260 ms | 1.329 ms | 1.483 ms | 997.96 us | 2.565 ms | 1.030 ms | 4.258 ms | 2.653 s | 1.349 ms | 1.475 ms | 1.07x | 1.01x | 0.91x | 1.35x | 0.53x | 1.31x | 0.32x | 0.00x | 0.91x |
| `gorilla` | `optimized` | 832.94 us | 864.78 us | 786.38 us | 867.19 us | 1.922 ms | 867.54 us | 2.866 ms | 2.449 s | 1.016 ms | 1.043 ms | 1.22x | 1.17x | 1.29x | 1.17x | 0.53x | 1.17x | 0.35x | 0.00x | 0.97x |
| `fannkuch_redux` | `idiomatic` | 1.440 ms | 1.237 ms | 1.481 ms | 1.154 ms | 1.741 ms | 816.55 us | 1.671 ms | 170.652 ms | 1.297 ms | 1.376 ms | 0.90x | 1.05x | 0.88x | 1.12x | 0.74x | 1.59x | 0.78x | 0.01x | 0.94x |
| `fannkuch_redux` | `optimized` | 875.98 us | 848.17 us | 793.34 us | 826.43 us | 855.87 us | 736.89 us | 1.035 ms | 129.297 ms | 887.97 us | 839.14 us | 1.01x | 1.05x | 1.12x | 1.07x | 1.04x | 1.21x | 0.86x | 0.01x | 1.06x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 771.27 us | 1.243 ms | 796.36 us | 871.18 us | 4.132 ms | 924.63 us | 3.552 ms | 452.930 ms | 1.206 ms | 1.020 ms | 1.56x | 0.97x | 1.51x | 1.38x | 0.29x | 1.30x | 0.34x | 0.00x | 1.18x |
| `richards` | `optimized` | 692.61 us | 630.77 us | 583.79 us | 699.70 us | 1.241 ms | 789.84 us | 1.455 ms | 365.745 ms | 1.218 ms | 955.34 us | 1.76x | 1.93x | 2.09x | 1.74x | 0.98x | 1.54x | 0.84x | 0.00x | 1.27x |
| `havlak` | `idiomatic` | 787.09 us | 965.04 us | 992.10 us | 360.17 us | 1.365 ms | 859.82 us | 3.433 ms | 120.958 ms | 1.208 ms | 918.79 us | 1.53x | 1.25x | 1.22x | 3.35x | 0.89x | 1.40x | 0.35x | 0.01x | 1.31x |
| `havlak` | `optimized` | 369.62 us | 338.02 us | 376.20 us | 378.12 us | 1.182 ms | 411.89 us | 690.28 us | 96.349 ms | 634.00 us | 505.55 us | 1.72x | 1.88x | 1.69x | 1.68x | 0.54x | 1.54x | 0.92x | 0.01x | 1.25x |
| `conjugate_gradient` | `idiomatic` | 1.318 ms | 1.723 ms | 1.516 ms | 2.083 ms | 3.348 ms | 1.632 ms | 140.511 ms | 1.186 s | 1.783 ms | 1.810 ms | 1.35x | 1.03x | 1.18x | 0.86x | 0.53x | 1.09x | 0.01x | 0.00x | 0.99x |
| `conjugate_gradient` | `optimized` | 940.77 us | 916.58 us | 931.29 us | 1.254 ms | 3.289 ms | 1.077 ms | 156.610 ms | 1.144 s | 1.170 ms | 1.038 ms | 1.24x | 1.28x | 1.26x | 0.93x | 0.36x | 1.09x | 0.01x | 0.00x | 1.13x |
| `factor_rho` | `idiomatic` | 2.944 ms | 2.986 ms | 2.959 ms | 3.318 ms | 3.069 ms | 2.971 ms | 3.124 ms | 178.863 ms | 3.292 ms | 3.330 ms | 1.12x | 1.10x | 1.11x | 0.99x | 1.07x | 1.11x | 1.05x | 0.02x | 0.99x |
| `factor_rho` | `optimized` | 1.078 ms | 1.105 ms | 1.076 ms | 1.511 ms | 1.452 ms | 1.082 ms | 2.008 ms | 66.085 ms | 1.082 ms | 1.242 ms | 1.00x | 0.98x | 1.01x | 0.72x | 0.75x | 1.00x | 0.54x | 0.02x | 0.87x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, kujo, dew, dew_cc).
