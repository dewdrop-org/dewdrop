# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, blood, ultra, kujo, k1, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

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
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=x86_64` (x86-64-v3, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux` (C99 + `<immintrin.h>` AVX2/FMA direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 0.9510× | 46 |
| Rust | 131 | 0.9194× | 49 |
| Zig | 131 | 0.8753× | 54 |
| Upstream Goose | 131 | 0.7820× | 73 |
| Faun | 131 | 0.4233× | 125 |
| Blood | 131 | 0.8876× | 68 |
| UltraLang | 131 | 0.1627× | 129 |
| Kujo | 131 | 0.0010× | 131 |
| k1 | 131 | 0.9370× | 61 |
| Dewdrop C (`dew cc`) | 131 | 0.9032× | 86 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.03x | 1.09x | 1.22x | 2.25x | 1.07x | 5.84x | 995.96x | 1.01x | 0.95x | 1.05x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.06x | 1.18x | 1.06x | 2.10x | 1.00x | 5.32x | 846.67x | 1.00x | 0.89x | 0.93x |
| Best-Case Optimized | 64 | 1.00x | 1.01x | 1.00x | 1.40x | 2.41x | 1.15x | 6.44x | 1180.53x | 1.03x | 1.02x | 1.20x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.05x | 1.03x | 1.36x | 1.75x | 1.08x | 257.75x | 802.57x | 1.08x | 0.76x | 0.82x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.00x | 1.11x | 1.24x | 2.21x | 1.21x | 10.60x | 3574.87x | 1.04x | 1.03x | 1.17x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 0.96x | 1.13x | 2.03x | 1.19x | 2.10x | 1011.47x | 1.00x | 1.13x | 1.31x |
| Sorting & Substring Search | 8 | 1.00x | 0.68x | 0.90x | 1.11x | 1.86x | 0.76x | 2.42x | 408.80x | 1.12x | 0.57x | 1.30x |
| Graph Algorithms | 6 | 1.00x | 0.94x | 1.18x | 1.09x | 2.71x | 1.19x | 2.90x | 322.24x | 0.93x | 1.09x | 1.50x |
| Standard Library & Data Structures | 9 | 1.00x | 1.06x | 1.33x | 1.16x | 2.14x | 0.95x | 1.83x | 662.69x | 1.00x | 0.98x | 1.06x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.04x | 1.40x | 1.29x | 3.33x | 0.90x | 21.39x | 2410.87x | 0.93x | 0.76x | 1.08x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.29x | 1.01x | 1.44x | 2.48x | 1.30x | 2.59x | 2185.54x | 1.06x | 1.03x | 1.04x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.96x | 1.02x | 1.05x | 1.88x | 1.09x | 2.45x | 714.94x | 1.00x | 0.82x | 0.84x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.17x | 1.01x | 1.05x | 1.98x | 0.96x | 1.85x | 1085.85x | 1.02x | 0.77x | 0.67x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.11x | 1.08x | 2.04x | 1.15x | 2.53x | 838.36x | 0.99x | 0.63x | 0.93x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.15x | 1.05x | 1.57x | 2.56x | 1.28x | 9.97x | 4233.80x | 1.07x | 0.92x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.03x | 1.00x | 0.98x | 1.83x | 0.99x | 1.84x | 329.76x | 0.97x | 1.24x | 1.16x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.09x | 1.46x | 1.95x | 3.84x | 1.18x | 52.81x | 2016.13x | 1.04x | 1.37x | 1.44x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.01x | 1.00x | 1.17x | 2.28x | 0.96x | 3.11x | 1109.07x | 0.93x | 1.30x | 1.24x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.09x | 1.02x | 1.07x | 2.24x | 1.11x | 6.34x | 288.36x | 1.03x | 1.36x | 1.24x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Kujo Build / Size | k1 Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 533 ms / 41.2 KiB | 2289 ms / 1998.7 KiB | 787 ms / 1219.2 KiB | 1523 ms / 111.5 KiB | 296 ms / 65.0 KiB | 425 ms / 158.5 KiB | 15 ms / 112.1 KiB | 26 ms / 0.0 KiB | 358 ms / 175.7 KiB | 111 ms / 226.1 KiB | 88 ms / 143.5 KiB |
| `02_int_crypto` | 606 ms / 33.3 KiB | 2263 ms / 1971.9 KiB | 717 ms / 1191.1 KiB | 532 ms / 99.2 KiB | 337 ms / 76.9 KiB | 400 ms / 156.3 KiB | 15 ms / 114.9 KiB | 26 ms / 0.0 KiB | 464 ms / 162.3 KiB | 106 ms / 206.1 KiB | 97 ms / 131.8 KiB |
| `03_parsing_codecs` | 549 ms / 33.7 KiB | 2471 ms / 1990.6 KiB | 1454 ms / 1425.0 KiB | 661 ms / 99.5 KiB | 235 ms / 82.7 KiB | 409 ms / 180.9 KiB | 7 ms / 68.1 KiB | 28 ms / 0.0 KiB | 726 ms / 185.6 KiB | 116 ms / 238.1 KiB | 59 ms / 127.7 KiB |
| `04_sorting_search` | 444 ms / 29.6 KiB | 2334 ms / 1983.3 KiB | 1172 ms / 1218.8 KiB | 1301 ms / 112.1 KiB | 203 ms / 64.6 KiB | 1006 ms / 217.2 KiB | 6 ms / 51.3 KiB | 34 ms / 0.0 KiB | 373 ms / 173.4 KiB | 60 ms / 437.3 KiB | 38 ms / 115.7 KiB |
| `05_graphs` | 279 ms / 33.3 KiB | 2266 ms / 1969.4 KiB | 813 ms / 1231.3 KiB | 596 ms / 95.0 KiB | 144 ms / 59.4 KiB | 459 ms / 172.6 KiB | 5 ms / 46.3 KiB | 26 ms / 0.0 KiB | 536 ms / 162.3 KiB | 50 ms / 270.1 KiB | 44 ms / 115.6 KiB |
| `06_stdlib_collections` | 561 ms / 33.7 KiB | 2582 ms / 2002.2 KiB | 990 ms / 1268.1 KiB | 670 ms / 99.5 KiB | 222 ms / 106.5 KiB | 450 ms / 193.5 KiB | 6 ms / 63.6 KiB | 28 ms / 0.0 KiB | 442 ms / 188.6 KiB | 32 ms / 234.1 KiB | 67 ms / 131.7 KiB |
| `07_numerical_linalg` | 462 ms / 33.7 KiB | 2169 ms / 1977.2 KiB | 722 ms / 1168.8 KiB | 442 ms / 95.3 KiB | 197 ms / 49.9 KiB | 441 ms / 157.8 KiB | 12 ms / 83.4 KiB | 23 ms / 0.0 KiB | 492 ms / 158.5 KiB | 18 ms / 202.1 KiB | 34 ms / 119.6 KiB |
| `08_codecs_hashing` | 408 ms / 25.2 KiB | 2163 ms / 1972.7 KiB | 576 ms / 1136.4 KiB | 403 ms / 87.1 KiB | 146 ms / 45.5 KiB | 420 ms / 150.0 KiB | 5 ms / 47.2 KiB | 28 ms / 0.0 KiB | 469 ms / 150.9 KiB | 19 ms / 186.1 KiB | 34 ms / 111.5 KiB |
| `09_dp_search` | 458 ms / 33.6 KiB | 2187 ms / 1978.1 KiB | 658 ms / 1157.5 KiB | 438 ms / 91.2 KiB | 181 ms / 60.8 KiB | 406 ms / 147.4 KiB | 5 ms / 45.3 KiB | 25 ms / 0.0 KiB | 467 ms / 160.7 KiB | 19 ms / 190.1 KiB | 33 ms / 115.7 KiB |
| `10_text_encoding` | 373 ms / 38.4 KiB | 2325 ms / 1984.0 KiB | 847 ms / 1194.4 KiB | 659 ms / 107.9 KiB | 203 ms / 74.4 KiB | 415 ms / 180.3 KiB | 7 ms / 66.0 KiB | 29 ms / 0.0 KiB | 440 ms / 176.4 KiB | 26 ms / 214.1 KiB | 41 ms / 124.0 KiB |
| `11_geometry_spatial` | 497 ms / 38.2 KiB | 2194 ms / 1987.3 KiB | 11003 ms / 4138.6 KiB | 712 ms / 107.5 KiB | 188 ms / 66.4 KiB | 387 ms / 186.5 KiB | 7 ms / 61.2 KiB | 26 ms / 0.0 KiB | 415 ms / 170.7 KiB | 51 ms / 298.1 KiB | 41 ms / 119.5 KiB |
| `12_math_sim` | 565 ms / 38.0 KiB | 2227 ms / 1980.7 KiB | 788 ms / 1187.3 KiB | 445 ms / 95.2 KiB | 204 ms / 65.6 KiB | 408 ms / 160.6 KiB | 14 ms / 95.2 KiB | 25 ms / 0.0 KiB | 416 ms / 174.5 KiB | 22 ms / 202.1 KiB | 41 ms / 123.6 KiB |
| `13_automata_sat` | 371 ms / 38.2 KiB | 2399 ms / 1988.1 KiB | 698 ms / 1166.8 KiB | 836 ms / 103.2 KiB | 277 ms / 114.5 KiB | 427 ms / 175.8 KiB | 7 ms / 66.7 KiB | 26 ms / 0.0 KiB | 553 ms / 187.2 KiB | 25 ms / 222.1 KiB | 47 ms / 124.0 KiB |
| `14_image_halide` | 918 ms / 102.1 KiB | 2383 ms / 2005.3 KiB | 745 ms / 1188.6 KiB | 843 ms / 111.8 KiB | 377 ms / 110.0 KiB | 426 ms / 209.9 KiB | 16 ms / 112.4 KiB | 28 ms / 0.0 KiB | 452 ms / 207.7 KiB | 33 ms / 238.1 KiB | 50 ms / 135.7 KiB |
| `15_crypto_combinatorics` | 548 ms / 37.7 KiB | 2227 ms / 1982.5 KiB | 996 ms / 1292.9 KiB | 996 ms / 111.2 KiB | 374 ms / 105.4 KiB | 421 ms / 169.1 KiB | 15 ms / 115.3 KiB | 28 ms / 0.0 KiB | 420 ms / 178.0 KiB | 32 ms / 234.1 KiB | 54 ms / 139.8 KiB |
| `16_runtime_dispatch` | 523 ms / 42.5 KiB | 2651 ms / 2002.8 KiB | 1019 ms / 1309.4 KiB | 1069 ms / 123.6 KiB | 318 ms / 110.0 KiB | 442 ms / 182.0 KiB | 15 ms / 129.3 KiB | 26 ms / 0.0 KiB | 346 ms / 188.7 KiB | 33 ms / 278.1 KiB | 51 ms / 140.2 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.579 ms | 1.944 ms | 1.411 ms | 2.388 ms | 2.579 ms | 1.478 ms | 752.417 ms | 966.746 ms | 1.743 ms | 2.566 ms | 2.430 ms | 1.63x | 1.32x | 1.82x | 1.07x | 0.99x | 1.74x | 0.00x | 0.00x | 1.47x | 1.06x |
| `nbody` | `optimized` | 1.038 ms | 1.045 ms | 1.064 ms | 2.115 ms | 2.190 ms | 969.33 us | 740.805 ms | 609.702 ms | 1.024 ms | 1.088 ms | 1.232 ms | 1.05x | 1.04x | 1.02x | 0.51x | 0.50x | 1.12x | 0.00x | 0.00x | 1.06x | 0.88x |
| `mandelbrot` | `idiomatic` | 8.055 ms | 9.442 ms | 9.449 ms | 9.062 ms | 8.736 ms | 9.442 ms | 515.963 ms | 1.631 s | 9.694 ms | 2.276 ms | 2.274 ms | 0.28x | 0.24x | 0.24x | 0.25x | 0.26x | 0.24x | 0.00x | 0.00x | 0.23x | 1.00x |
| `mandelbrot` | `optimized` | 302.91 us | 327.62 us | 357.22 us | 733.70 us | 557.18 us | 367.17 us | 52.956 ms | 90.116 ms | 326.53 us | 314.81 us | 356.56 us | 1.04x | 0.96x | 0.88x | 0.43x | 0.57x | 0.86x | 0.01x | 0.00x | 0.96x | 0.88x |
| `matmul` | `idiomatic` | 1.500 ms | 1.474 ms | 1.490 ms | 1.542 ms | 1.874 ms | 1.555 ms | 54.980 ms | 860.438 ms | 1.493 ms | 192.30 us | 189.98 us | 0.13x | 0.13x | 0.13x | 0.12x | 0.10x | 0.12x | 0.00x | 0.00x | 0.13x | 1.01x |
| `matmul` | `optimized` | 67.47 us | 72.42 us | 70.17 us | 77.99 us | 354.25 us | 98.15 us | 51.840 ms | 332.618 ms | 93.73 us | 67.63 us | 80.48 us | 1.00x | 0.93x | 0.96x | 0.87x | 0.19x | 0.69x | 0.00x | 0.00x | 0.72x | 0.84x |
| `spectral_norm` | `idiomatic` | 6.210 ms | 6.293 ms | 6.343 ms | 6.686 ms | 6.595 ms | 6.308 ms | 1.095 s | 6.496 s | 6.490 ms | 5.728 ms | 5.731 ms | 0.92x | 0.91x | 0.90x | 0.86x | 0.87x | 0.91x | 0.01x | 0.00x | 0.88x | 1.00x |
| `spectral_norm` | `optimized` | 1.525 ms | 1.519 ms | 1.519 ms | 1.524 ms | 2.212 ms | 1.517 ms | 1.038 s | 2.302 s | 1.549 ms | 1.576 ms | 1.548 ms | 1.03x | 1.04x | 1.04x | 1.03x | 0.71x | 1.04x | 0.00x | 0.00x | 1.02x | 1.02x |
| `raytrace_spheres` | `idiomatic` | 477.19 us | 519.67 us | 527.03 us | 593.58 us | 719.65 us | 538.35 us | 108.327 ms | 560.617 ms | 526.80 us | 525.42 us | 612.75 us | 1.10x | 1.01x | 1.00x | 0.89x | 0.73x | 0.98x | 0.00x | 0.00x | 1.00x | 0.86x |
| `raytrace_spheres` | `optimized` | 140.11 us | 128.28 us | 126.02 us | 234.53 us | 352.24 us | 137.82 us | 62.045 ms | 136.697 ms | 135.31 us | 126.74 us | 176.66 us | 0.90x | 0.99x | 1.01x | 0.54x | 0.36x | 0.92x | 0.00x | 0.00x | 0.94x | 0.72x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 698.22 us | 742.39 us | 1.583 ms | 1.053 ms | 1.932 ms | 1.342 ms | 2.310 ms | 811.416 ms | 703.10 us | 568.18 us | 500.50 us | 0.81x | 0.77x | 0.36x | 0.54x | 0.29x | 0.42x | 0.25x | 0.00x | 0.81x | 1.14x |
| `sieve` | `optimized` | 137.68 us | 134.23 us | 135.96 us | 260.04 us | 337.19 us | 204.11 us | 840.61 us | 68.197 ms | 144.78 us | 149.94 us | 161.27 us | 1.09x | 1.12x | 1.10x | 0.58x | 0.44x | 0.73x | 0.18x | 0.00x | 1.04x | 0.93x |
| `sha256` | `idiomatic` | 718.09 us | 714.62 us | 693.76 us | 633.46 us | 921.47 us | 748.62 us | 3.422 ms | 12.372 s | 703.16 us | 741.05 us | 878.02 us | 1.03x | 1.04x | 1.07x | 1.17x | 0.80x | 0.99x | 0.22x | 0.00x | 1.05x | 0.84x |
| `sha256` | `optimized` | 624.79 us | 635.37 us | 587.08 us | 646.25 us | 809.60 us | 625.16 us | 1.947 ms | 3.172 s | 633.14 us | 630.80 us | 1.234 ms | 1.01x | 0.99x | 1.07x | 0.98x | 0.78x | 1.01x | 0.32x | 0.00x | 1.00x | 0.51x |
| `chacha20` | `idiomatic` | 1.244 ms | 1.216 ms | 1.180 ms | 1.580 ms | 3.293 ms | 1.208 ms | 10.318 ms | 27.105 s | 1.290 ms | 1.388 ms | 1.452 ms | 1.12x | 1.14x | 1.18x | 0.88x | 0.42x | 1.15x | 0.13x | 0.00x | 1.08x | 0.96x |
| `chacha20` | `optimized` | 253.58 us | 250.36 us | 248.24 us | 274.27 us | 1.350 ms | 253.14 us | 3.629 ms | 7.037 s | 257.63 us | 270.92 us | 323.98 us | 1.07x | 1.08x | 1.09x | 0.99x | 0.20x | 1.07x | 0.07x | 0.00x | 1.05x | 0.84x |
| `fft` | `idiomatic` | 126.21 us | 130.92 us | 135.65 us | 121.88 us | 208.29 us | 152.26 us | 7.932 ms | 88.858 ms | 139.63 us | 131.72 us | 135.02 us | 1.04x | 1.01x | 0.97x | 1.08x | 0.63x | 0.87x | 0.02x | 0.00x | 0.94x | 0.98x |
| `fft` | `optimized` | 52.52 us | 49.69 us | 59.89 us | 84.93 us | 114.06 us | 70.10 us | 3.745 ms | 65.357 ms | 59.45 us | 59.13 us | 57.77 us | 1.13x | 1.19x | 0.99x | 0.70x | 0.52x | 0.84x | 0.02x | 0.00x | 0.99x | 1.02x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.74 us | 58.55 us | 63.65 us | 67.00 us | 147.65 us | 88.59 us | 193.58 us | 86.257 ms | 79.39 us | 109.30 us | 108.18 us | 0.93x | 1.87x | 1.72x | 1.63x | 0.74x | 1.23x | 0.56x | 0.00x | 1.38x | 1.01x |
| `json_parse` | `optimized` | 54.56 us | 52.34 us | 50.29 us | 59.13 us | 100.90 us | 56.85 us | 153.73 us | 28.561 ms | 54.41 us | 78.55 us | 70.36 us | 1.44x | 1.50x | 1.56x | 1.33x | 0.78x | 1.38x | 0.51x | 0.00x | 1.44x | 1.12x |
| `csv_parse` | `idiomatic` | 395.92 us | 595.96 us | 443.04 us | 392.31 us | 701.72 us | 610.37 us | 783.63 us | 354.613 ms | 463.56 us | 372.45 us | 433.78 us | 0.94x | 0.62x | 0.84x | 0.95x | 0.53x | 0.61x | 0.48x | 0.00x | 0.80x | 0.86x |
| `csv_parse` | `optimized` | 219.00 us | 212.12 us | 263.74 us | 376.03 us | 464.25 us | 255.14 us | 727.27 us | 187.202 ms | 216.54 us | 249.88 us | 216.61 us | 1.14x | 1.18x | 0.95x | 0.66x | 0.54x | 0.98x | 0.34x | 0.00x | 1.15x | 1.15x |
| `base64` | `idiomatic` | 219.91 us | 274.18 us | 214.05 us | 246.77 us | 457.85 us | 290.19 us | 465.61 us | 409.000 ms | 227.41 us | 284.51 us | 207.87 us | 1.29x | 1.04x | 1.33x | 1.15x | 0.62x | 0.98x | 0.61x | 0.00x | 1.25x | 1.37x |
| `base64` | `optimized` | 197.47 us | 250.03 us | 191.77 us | 182.00 us | 362.03 us | 213.02 us | 310.12 us | 324.082 ms | 194.16 us | 131.79 us | 195.83 us | 0.67x | 0.53x | 0.69x | 0.72x | 0.36x | 0.62x | 0.42x | 0.00x | 0.68x | 0.67x |
| `lz_compress` | `idiomatic` | 189.07 us | 252.90 us | 199.01 us | 264.81 us | 477.27 us | 276.93 us | 476.15 us | 255.863 ms | 195.28 us | 261.48 us | 465.65 us | 1.38x | 1.03x | 1.31x | 0.99x | 0.55x | 0.94x | 0.55x | 0.00x | 1.34x | 0.56x |
| `lz_compress` | `optimized` | 169.64 us | 166.56 us | 165.12 us | 213.95 us | 373.34 us | 178.33 us | 214.00 us | 219.796 ms | 173.24 us | 190.38 us | 352.58 us | 1.12x | 1.14x | 1.15x | 0.89x | 0.51x | 1.07x | 0.89x | 0.00x | 1.10x | 0.54x |
| `expr_eval` | `idiomatic` | 253.74 us | 256.18 us | 236.25 us | 331.02 us | 744.51 us | 343.05 us | 550.82 us | 261.472 ms | 249.67 us | 354.86 us | 381.39 us | 1.40x | 1.39x | 1.50x | 1.07x | 0.48x | 1.03x | 0.64x | 0.00x | 1.42x | 0.93x |
| `expr_eval` | `optimized` | 201.42 us | 242.12 us | 210.14 us | 270.19 us | 430.91 us | 276.14 us | 485.46 us | 139.410 ms | 254.82 us | 243.95 us | 317.90 us | 1.21x | 1.01x | 1.16x | 0.90x | 0.57x | 0.88x | 0.50x | 0.00x | 0.96x | 0.77x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 49.290 ms | 11.268 ms | 40.832 ms | 16.205 ms | 54.604 ms | 8.161 ms | 61.698 ms | 9.586 s | 46.568 ms | 11.957 ms | 47.798 ms | 0.24x | 1.06x | 0.29x | 0.74x | 0.22x | 1.47x | 0.19x | 0.00x | 0.26x | 0.25x |
| `sort_u64` | `optimized` | 14.748 ms | 10.581 ms | 9.566 ms | 9.994 ms | 16.774 ms | 14.272 ms | 20.425 ms | 4.402 s | 9.816 ms | 10.309 ms | 15.664 ms | 0.70x | 0.97x | 1.08x | 1.03x | 0.61x | 0.72x | 0.50x | 0.00x | 1.05x | 0.66x |
| `sort_u32` | `idiomatic` | 46.664 ms | 11.092 ms | 37.040 ms | 15.208 ms | 54.188 ms | 6.921 ms | 65.483 ms | 4.468 s | 46.078 ms | 10.848 ms | 48.473 ms | 0.23x | 0.98x | 0.29x | 0.71x | 0.20x | 1.57x | 0.17x | 0.00x | 0.24x | 0.22x |
| `sort_u32` | `optimized` | 3.742 ms | 3.303 ms | 3.380 ms | 3.296 ms | 7.168 ms | 4.238 ms | 9.606 ms | 4.881 s | 4.644 ms | 3.455 ms | 4.958 ms | 0.92x | 1.05x | 1.02x | 1.05x | 0.48x | 0.82x | 0.36x | 0.00x | 0.74x | 0.70x |
| `binary_search` | `idiomatic` | 10.142 ms | 10.795 ms | 10.572 ms | 10.202 ms | 15.041 ms | 10.574 ms | 11.232 ms | 7.078 s | 13.690 ms | 10.628 ms | 11.305 ms | 1.05x | 0.98x | 1.01x | 1.04x | 0.71x | 1.01x | 0.95x | 0.00x | 0.78x | 0.94x |
| `binary_search` | `optimized` | 3.949 ms | 4.026 ms | 4.184 ms | 9.994 ms | 5.395 ms | 10.124 ms | 11.353 ms | 1.281 s | 10.407 ms | 4.222 ms | 4.036 ms | 1.07x | 1.05x | 1.01x | 0.42x | 0.78x | 0.42x | 0.37x | 0.00x | 0.41x | 1.05x |
| `string_search` | `idiomatic` | 2.728 ms | 3.066 ms | 2.621 ms | 2.152 ms | 6.770 ms | 3.074 ms | 6.527 ms | 849.724 ms | 2.484 ms | 1.373 ms | 7.784 ms | 0.50x | 0.45x | 0.52x | 0.64x | 0.20x | 0.45x | 0.21x | 0.00x | 0.55x | 0.18x |
| `string_search` | `optimized` | 239.16 us | 249.90 us | 247.36 us | 4.242 ms | 2.392 ms | 337.84 us | 5.948 ms | 364.915 ms | 230.46 us | 138.03 us | 412.08 us | 0.58x | 0.55x | 0.56x | 0.03x | 0.06x | 0.41x | 0.02x | 0.00x | 0.60x | 0.33x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 496.03 us | 696.55 us | 845.60 us | 830.04 us | 1.109 ms | 526.36 us | 1.528 ms | 190.582 ms | 511.20 us | 775.67 us | 900.34 us | 1.56x | 1.11x | 0.92x | 0.93x | 0.70x | 1.47x | 0.51x | 0.00x | 1.52x | 0.86x |
| `dijkstra` | `optimized` | 365.12 us | 362.12 us | 360.23 us | 392.75 us | 924.73 us | 429.21 us | 1.042 ms | 80.519 ms | 367.83 us | 365.85 us | 415.07 us | 1.00x | 1.01x | 1.02x | 0.93x | 0.40x | 0.85x | 0.35x | 0.00x | 0.99x | 0.88x |
| `kruskal_mst` | `idiomatic` | 2.399 ms | 684.04 us | 2.400 ms | 934.63 us | 4.057 ms | 2.180 ms | 3.482 ms | 255.206 ms | 2.415 ms | 746.54 us | 2.474 ms | 0.31x | 1.09x | 0.31x | 0.80x | 0.18x | 0.34x | 0.21x | 0.00x | 0.31x | 0.30x |
| `kruskal_mst` | `optimized` | 198.13 us | 195.22 us | 205.63 us | 217.07 us | 733.60 us | 251.58 us | 490.26 us | 148.736 ms | 198.83 us | 237.09 us | 266.08 us | 1.20x | 1.21x | 1.15x | 1.09x | 0.32x | 0.94x | 0.48x | 0.00x | 1.19x | 0.89x |
| `graph_scc_bfs` | `idiomatic` | 270.00 us | 365.48 us | 471.25 us | 399.52 us | 776.05 us | 378.30 us | 1.142 ms | 114.215 ms | 164.28 us | 562.70 us | 474.00 us | 2.08x | 1.54x | 1.19x | 1.41x | 0.73x | 1.49x | 0.49x | 0.00x | 3.43x | 1.19x |
| `graph_scc_bfs` | `optimized` | 108.89 us | 142.51 us | 98.85 us | 164.09 us | 422.16 us | 156.94 us | 483.76 us | 42.592 ms | 112.15 us | 153.49 us | 248.78 us | 1.41x | 1.08x | 1.55x | 0.94x | 0.36x | 0.98x | 0.32x | 0.00x | 1.37x | 0.62x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.284 ms | 1.876 ms | 4.485 ms | 2.301 ms | 5.481 ms | 1.384 ms | 4.172 ms | 612.365 ms | 2.242 ms | 2.648 ms | 3.180 ms | 0.81x | 1.41x | 0.59x | 1.15x | 0.48x | 1.91x | 0.63x | 0.00x | 1.18x | 0.83x |
| `hashmap_u64` | `optimized` | 1.051 ms | 1.063 ms | 1.044 ms | 1.101 ms | 3.048 ms | 1.234 ms | 1.635 ms | 412.200 ms | 1.067 ms | 1.107 ms | 1.249 ms | 1.05x | 1.04x | 1.06x | 1.01x | 0.36x | 0.90x | 0.68x | 0.00x | 1.04x | 0.89x |
| `hashmap_str` | `idiomatic` | 372.13 us | 1.678 ms | 327.18 us | 280.13 us | 2.076 ms | 468.42 us | 1.385 ms | 731.531 ms | 435.15 us | 446.32 us | 617.27 us | 1.20x | 0.27x | 1.36x | 1.59x | 0.21x | 0.95x | 0.32x | 0.00x | 1.03x | 0.72x |
| `hashmap_str` | `optimized` | 166.68 us | 157.27 us | 145.63 us | 242.83 us | 345.19 us | 161.84 us | 294.68 us | 409.268 ms | 150.41 us | 153.85 us | 169.70 us | 0.92x | 0.98x | 1.06x | 0.63x | 0.45x | 0.95x | 0.52x | 0.00x | 1.02x | 0.91x |
| `btree_ordered` | `stdlib` | 4.179 ms | 3.583 ms | 4.331 ms | 4.097 ms | 8.426 ms | 4.862 ms | 7.194 ms | 1.173 s | 4.951 ms | 4.103 ms | 4.687 ms | 0.98x | 1.15x | 0.95x | 1.00x | 0.49x | 0.84x | 0.57x | 0.00x | 0.83x | 0.88x |
| `bitset_ops` | `idiomatic` | 739.83 us | 750.22 us | 2.123 ms | 2.914 ms | 4.623 ms | 764.77 us | 4.079 ms | 2.323 s | 756.63 us | 542.66 us | 575.80 us | 0.73x | 0.72x | 0.26x | 0.19x | 0.12x | 0.71x | 0.13x | 0.00x | 0.72x | 0.94x |
| `bitset_ops` | `optimized` | 567.71 us | 553.81 us | 564.89 us | 468.85 us | 601.05 us | 422.48 us | 680.42 us | 356.320 ms | 572.46 us | 456.67 us | 569.96 us | 0.80x | 0.82x | 0.81x | 0.97x | 0.76x | 1.08x | 0.67x | 0.00x | 0.80x | 0.80x |
| `lru_cache` | `stdlib` | 601.43 us | 669.95 us | 2.624 ms | 918.07 us | 994.82 us | 879.96 us | 1.214 ms | 285.700 ms | 667.26 us | 1.202 ms | 837.12 us | 2.00x | 1.79x | 0.46x | 1.31x | 1.21x | 1.37x | 0.99x | 0.00x | 1.80x | 1.44x |
| `fenwick_tree` | `stdlib` | 3.710 ms | 2.683 ms | 3.699 ms | 3.659 ms | 2.837 ms | 2.946 ms | 2.875 ms | 985.915 ms | 3.842 ms | 2.727 ms | 2.539 ms | 0.74x | 1.02x | 0.74x | 0.75x | 0.96x | 0.93x | 0.95x | 0.00x | 0.71x | 1.07x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.19 us | 351.66 us | 230.94 us | 184.47 us | 400.23 us | 102.54 us | 26.008 ms | 188.305 ms | 110.58 us | 154.94 us | 166.67 us | 1.46x | 0.44x | 0.67x | 0.84x | 0.39x | 1.51x | 0.01x | 0.00x | 1.40x | 0.93x |
| `lu_solve` | `optimized` | 85.94 us | 79.04 us | 68.98 us | 173.66 us | 294.94 us | 84.86 us | 23.782 ms | 141.162 ms | 87.05 us | 94.01 us | 98.07 us | 1.09x | 1.19x | 1.36x | 0.54x | 0.32x | 1.11x | 0.00x | 0.00x | 1.08x | 0.96x |
| `conv2d_blur` | `idiomatic` | 262.06 us | 264.16 us | 844.47 us | 557.15 us | 1.997 ms | 154.18 us | 3.001 ms | 1.125 s | 259.20 us | 173.90 us | 178.14 us | 0.66x | 0.66x | 0.21x | 0.31x | 0.09x | 1.13x | 0.06x | 0.00x | 0.67x | 0.98x |
| `conv2d_blur` | `optimized` | 124.36 us | 103.95 us | 109.04 us | 124.52 us | 421.38 us | 148.30 us | 1.906 ms | 550.670 ms | 111.52 us | 95.11 us | 130.46 us | 0.76x | 0.91x | 0.87x | 0.76x | 0.23x | 0.64x | 0.05x | 0.00x | 0.85x | 0.73x |
| `prefix_hist` | `idiomatic` | 167.33 us | 138.16 us | 710.96 us | 138.27 us | 783.34 us | 136.89 us | 1.060 ms | 283.186 ms | 137.21 us | 97.72 us | 177.69 us | 0.58x | 0.71x | 0.14x | 0.71x | 0.12x | 0.71x | 0.09x | 0.00x | 0.71x | 0.55x |
| `prefix_hist` | `optimized` | 118.17 us | 96.08 us | 102.83 us | 88.73 us | 243.75 us | 128.68 us | 336.39 us | 139.882 ms | 105.90 us | 118.67 us | 127.13 us | 1.00x | 1.24x | 1.15x | 1.34x | 0.49x | 0.92x | 0.35x | 0.00x | 1.12x | 0.93x |
| `monte_carlo_pi` | `idiomatic` | 3.870 ms | 3.145 ms | 3.147 ms | 3.684 ms | 8.976 ms | 3.154 ms | 178.671 ms | 7.170 s | 3.197 ms | 1.210 ms | 4.294 ms | 0.31x | 0.38x | 0.38x | 0.33x | 0.13x | 0.38x | 0.01x | 0.00x | 0.38x | 0.28x |
| `monte_carlo_pi` | `optimized` | 1.355 ms | 1.330 ms | 1.334 ms | 2.420 ms | 2.740 ms | 1.205 ms | 6.004 ms | 7.525 s | 1.294 ms | 1.052 ms | 1.570 ms | 0.78x | 0.79x | 0.79x | 0.43x | 0.38x | 0.87x | 0.18x | 0.00x | 0.81x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.768 ms | 1.759 ms | 1.760 ms | 1.758 ms | 2.037 ms | 1.770 ms | 2.036 ms | 1.168 s | 1.839 ms | 1.771 ms | 1.778 ms | 1.00x | 1.01x | 1.01x | 1.01x | 0.87x | 1.00x | 0.87x | 0.00x | 0.96x | 1.00x |
| `crc32` | `optimized` | 319.86 us | 492.27 us | 310.70 us | 289.75 us | 422.87 us | 326.54 us | 628.08 us | 554.770 ms | 325.46 us | 324.61 us | 360.87 us | 1.01x | 0.66x | 1.04x | 1.12x | 0.77x | 0.99x | 0.52x | 0.00x | 1.00x | 0.90x |
| `xxhash64` | `idiomatic` | 56.96 us | 228.36 us | 56.27 us | 196.57 us | 399.60 us | 235.52 us | 650.46 us | 1.340 s | 58.25 us | 56.54 us | 57.38 us | 0.99x | 0.25x | 1.00x | 0.29x | 0.14x | 0.24x | 0.09x | 0.00x | 0.97x | 0.99x |
| `xxhash64` | `optimized` | 57.02 us | 56.24 us | 56.24 us | 184.46 us | 96.47 us | 72.16 us | 108.83 us | 692.796 ms | 58.17 us | 56.99 us | 57.32 us | 1.00x | 1.01x | 1.01x | 0.31x | 0.59x | 0.79x | 0.52x | 0.00x | 0.98x | 0.99x |
| `varint_codec` | `idiomatic` | 1.084 ms | 1.219 ms | 1.117 ms | 1.250 ms | 1.924 ms | 1.256 ms | 1.499 ms | 860.948 ms | 1.100 ms | 1.265 ms | 1.206 ms | 1.17x | 1.04x | 1.13x | 1.01x | 0.66x | 1.01x | 0.84x | 0.00x | 1.15x | 1.05x |
| `varint_codec` | `optimized` | 847.11 us | 854.13 us | 856.83 us | 756.33 us | 1.564 ms | 862.75 us | 1.364 ms | 468.022 ms | 825.94 us | 898.41 us | 821.23 us | 1.06x | 1.05x | 1.05x | 1.19x | 0.57x | 1.04x | 0.66x | 0.00x | 1.09x | 1.09x |
| `utf8_count` | `idiomatic` | 159.35 us | 184.25 us | 179.16 us | 128.50 us | 459.73 us | 178.85 us | 336.60 us | 138.745 ms | 221.60 us | 153.79 us | 148.11 us | 0.97x | 0.83x | 0.86x | 1.20x | 0.33x | 0.86x | 0.46x | 0.00x | 0.69x | 1.04x |
| `utf8_count` | `optimized` | 23.20 us | 22.25 us | 22.82 us | 50.53 us | 195.38 us | 26.37 us | 204.86 us | 96.514 ms | 24.70 us | 25.23 us | 27.10 us | 1.09x | 1.13x | 1.11x | 0.50x | 0.13x | 0.96x | 0.12x | 0.00x | 1.02x | 0.93x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 281.98 us | 293.62 us | 309.47 us | 255.17 us | 782.77 us | 352.92 us | 630.93 us | 169.778 ms | 218.06 us | 51.93 us | 49.59 us | 0.18x | 0.18x | 0.17x | 0.20x | 0.07x | 0.15x | 0.08x | 0.00x | 0.24x | 1.05x |
| `knapsack_dp` | `optimized` | 40.90 us | 42.27 us | 40.63 us | 150.71 us | 532.67 us | 52.71 us | 450.55 us | 174.268 ms | 38.40 us | 44.48 us | 41.16 us | 1.09x | 1.05x | 1.09x | 0.30x | 0.08x | 0.84x | 0.10x | 0.00x | 1.16x | 1.08x |
| `edit_distance` | `idiomatic` | 552.66 us | 540.74 us | 517.27 us | 262.37 us | 430.31 us | 588.65 us | 1.160 ms | 237.800 ms | 542.27 us | 289.89 us | 287.38 us | 0.52x | 0.54x | 0.56x | 1.10x | 0.67x | 0.49x | 0.25x | 0.00x | 0.53x | 1.01x |
| `edit_distance` | `optimized` | 12.11 us | 11.81 us | 12.26 us | 12.15 us | 15.46 us | 12.31 us | 18.05 us | 29.495 ms | 12.27 us | 13.30 us | 13.29 us | 1.10x | 1.13x | 1.08x | 1.09x | 0.86x | 1.08x | 0.74x | 0.00x | 1.08x | 1.00x |
| `nqueens_bt` | `idiomatic` | 27.193 ms | 28.723 ms | 27.733 ms | 27.945 ms | 41.479 ms | 27.556 ms | 40.522 ms | 6.943 s | 27.651 ms | 35.238 ms | 36.380 ms | 1.30x | 1.23x | 1.27x | 1.26x | 0.85x | 1.28x | 0.87x | 0.01x | 1.27x | 0.97x |
| `nqueens_bt` | `optimized` | 1.714 ms | 1.713 ms | 1.895 ms | 1.614 ms | 1.832 ms | 1.823 ms | 2.541 ms | 1.328 s | 1.918 ms | 2.104 ms | 2.082 ms | 1.23x | 1.23x | 1.11x | 1.30x | 1.15x | 1.15x | 0.83x | 0.00x | 1.10x | 1.01x |
| `astar_grid` | `idiomatic` | 1.491 ms | 1.059 ms | 1.645 ms | 1.350 ms | 1.844 ms | 1.490 ms | 5.010 ms | 552.358 ms | 1.734 ms | 1.480 ms | 2.035 ms | 0.99x | 1.40x | 0.90x | 1.10x | 0.80x | 0.99x | 0.30x | 0.00x | 0.85x | 0.73x |
| `astar_grid` | `optimized` | 891.37 us | 848.87 us | 833.18 us | 947.73 us | 1.917 ms | 974.02 us | 2.032 ms | 308.813 ms | 914.87 us | 1.027 ms | 978.12 us | 1.15x | 1.21x | 1.23x | 1.08x | 0.54x | 1.05x | 0.51x | 0.00x | 1.12x | 1.05x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.374 ms | 2.501 ms | 2.294 ms | 2.351 ms | 4.076 ms | 2.406 ms | 3.163 ms | 1.659 s | 2.999 ms | 2.644 ms | 2.731 ms | 1.11x | 1.06x | 1.15x | 1.12x | 0.65x | 1.10x | 0.84x | 0.00x | 0.88x | 0.97x |
| `huffman_codec` | `optimized` | 382.20 us | 432.43 us | 413.30 us | 448.69 us | 592.29 us | 453.20 us | 674.71 us | 543.225 ms | 430.55 us | 384.77 us | 511.57 us | 1.01x | 0.89x | 0.93x | 0.86x | 0.65x | 0.85x | 0.57x | 0.00x | 0.89x | 0.75x |
| `hex_codec` | `idiomatic` | 3.237 ms | 3.679 ms | 3.497 ms | 3.162 ms | 4.765 ms | 347.49 us | 4.717 ms | 3.914 s | 3.322 ms | 1.768 ms | 217.08 us | 0.55x | 0.48x | 0.51x | 0.56x | 0.37x | 5.09x | 0.37x | 0.00x | 0.53x | 8.14x |
| `hex_codec` | `optimized` | 393.33 us | 408.27 us | 455.15 us | 415.10 us | 1.259 ms | 399.22 us | 1.089 ms | 1.597 s | 429.67 us | 157.88 us | 235.21 us | 0.40x | 0.39x | 0.35x | 0.38x | 0.13x | 0.40x | 0.14x | 0.00x | 0.37x | 0.67x |
| `glob_match` | `idiomatic` | 81.931 ms | 99.713 ms | 65.706 ms | 73.620 ms | 154.623 ms | 109.266 ms | 124.088 ms | 39.959 s | 64.541 ms | 36.893 ms | 32.703 ms | 0.45x | 0.37x | 0.56x | 0.50x | 0.24x | 0.34x | 0.30x | 0.00x | 0.57x | 1.13x |
| `glob_match` | `optimized` | 1.516 ms | 1.478 ms | 1.368 ms | 1.289 ms | 2.584 ms | 1.431 ms | 1.981 ms | 964.564 ms | 1.326 ms | 1.409 ms | 1.569 ms | 0.93x | 0.95x | 1.03x | 1.09x | 0.55x | 0.98x | 0.71x | 0.00x | 1.06x | 0.90x |
| `ip_cidr_match` | `idiomatic` | 3.080 ms | 3.331 ms | 3.368 ms | 4.925 ms | 6.475 ms | 4.869 ms | 6.473 ms | 2.001 s | 3.446 ms | 3.667 ms | 3.633 ms | 1.19x | 1.10x | 1.09x | 0.74x | 0.57x | 0.75x | 0.57x | 0.00x | 1.06x | 1.01x |
| `ip_cidr_match` | `optimized` | 105.39 us | 203.91 us | 108.28 us | 103.33 us | 296.75 us | 302.71 us | 369.47 us | 207.191 ms | 101.54 us | 106.12 us | 134.98 us | 1.01x | 0.52x | 0.98x | 1.03x | 0.36x | 0.35x | 0.29x | 0.00x | 1.05x | 0.79x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.402 ms | 1.456 ms | 3.339 ms | 1.706 ms | 4.694 ms | 3.607 ms | 4.428 ms | 1.522 s | 3.289 ms | 1.563 ms | 3.400 ms | 0.46x | 1.07x | 0.47x | 0.92x | 0.33x | 0.43x | 0.35x | 0.00x | 0.48x | 0.46x |
| `convex_hull` | `optimized` | 211.87 us | 206.41 us | 238.54 us | 229.00 us | 299.95 us | 216.50 us | 278.26 us | 206.315 ms | 215.05 us | 51.60 us | 264.53 us | 0.24x | 0.25x | 0.22x | 0.23x | 0.17x | 0.24x | 0.19x | 0.00x | 0.24x | 0.20x |
| `aabb_broadphase` | `idiomatic` | 1.566 ms | 2.249 ms | 1.795 ms | 1.883 ms | 2.525 ms | 2.405 ms | 5.134 ms | 809.873 ms | 1.476 ms | 274.10 us | 324.52 us | 0.18x | 0.12x | 0.15x | 0.15x | 0.11x | 0.11x | 0.05x | 0.00x | 0.19x | 0.84x |
| `aabb_broadphase` | `optimized` | 17.58 us | 20.35 us | 19.69 us | 20.28 us | 28.41 us | 19.08 us | 39.49 us | 25.982 ms | 18.54 us | 17.60 us | 28.31 us | 1.00x | 0.86x | 0.89x | 0.87x | 0.62x | 0.92x | 0.45x | 0.00x | 0.95x | 0.62x |
| `kdtree_nn` | `idiomatic` | 30.207 ms | 34.034 ms | 30.001 ms | 28.278 ms | 48.869 ms | 30.893 ms | 51.054 ms | 13.775 s | 30.364 ms | 37.496 ms | 34.775 ms | 1.24x | 1.10x | 1.25x | 1.33x | 0.77x | 1.21x | 0.73x | 0.00x | 1.23x | 1.08x |
| `kdtree_nn` | `optimized` | 1.533 ms | 1.414 ms | 1.548 ms | 1.475 ms | 2.576 ms | 1.373 ms | 2.554 ms | 693.294 ms | 1.565 ms | 1.471 ms | 1.513 ms | 0.96x | 1.04x | 0.95x | 1.00x | 0.57x | 1.07x | 0.58x | 0.00x | 0.94x | 0.97x |
| `triangle_raster` | `idiomatic` | 1.003 ms | 1.652 ms | 1.721 ms | 1.072 ms | 5.437 ms | 1.759 ms | 6.210 ms | 3.066 s | 995.64 us | 1.012 ms | 1.015 ms | 1.01x | 0.61x | 0.59x | 0.94x | 0.19x | 0.58x | 0.16x | 0.00x | 1.02x | 1.00x |
| `triangle_raster` | `optimized` | 318.15 us | 317.13 us | 307.38 us | 799.71 us | 1.263 ms | 341.19 us | 2.418 ms | 369.857 ms | 302.39 us | 332.40 us | 361.78 us | 1.04x | 1.05x | 1.08x | 0.42x | 0.26x | 0.97x | 0.14x | 0.00x | 1.10x | 0.92x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.006 ms | 1.067 ms | 1.006 ms | 1.076 ms | 1.839 ms | 1.156 ms | 4.272 ms | 7.980 s | 1.013 ms | 1.138 ms | 1.267 ms | 1.13x | 1.07x | 1.13x | 1.06x | 0.62x | 0.98x | 0.27x | 0.00x | 1.12x | 0.90x |
| `bigint_mul` | `optimized` | 353.57 us | 347.75 us | 313.56 us | 516.67 us | 989.85 us | 765.60 us | 1.839 ms | 5.681 s | 353.08 us | 292.21 us | 292.28 us | 0.83x | 0.84x | 0.93x | 0.57x | 0.30x | 0.38x | 0.16x | 0.00x | 0.83x | 1.00x |
| `game_of_life` | `idiomatic` | 13.382 ms | 25.674 ms | 17.642 ms | 13.231 ms | 24.184 ms | 13.800 ms | 42.720 ms | 10.393 s | 16.391 ms | 14.588 ms | 585.89 us | 1.09x | 0.57x | 0.83x | 1.10x | 0.60x | 1.06x | 0.34x | 0.00x | 0.89x | 24.90x |
| `game_of_life` | `optimized` | 99.89 us | 94.13 us | 95.47 us | 437.27 us | 357.80 us | 94.14 us | 828.48 us | 1.697 s | 124.83 us | 55.96 us | 56.12 us | 0.56x | 0.59x | 0.59x | 0.13x | 0.16x | 0.59x | 0.07x | 0.00x | 0.45x | 1.00x |
| `sparse_spmv` | `idiomatic` | 1.705 ms | 2.784 ms | 1.879 ms | 3.774 ms | 6.309 ms | 2.433 ms | 193.324 ms | 3.773 s | 1.727 ms | 2.583 ms | 2.159 ms | 1.51x | 0.93x | 1.37x | 0.68x | 0.41x | 1.06x | 0.01x | 0.00x | 1.50x | 1.20x |
| `sparse_spmv` | `optimized` | 551.88 us | 554.27 us | 557.22 us | 984.58 us | 2.764 ms | 921.38 us | 174.192 ms | 1.684 s | 606.21 us | 575.47 us | 697.28 us | 1.04x | 1.04x | 1.03x | 0.58x | 0.21x | 0.62x | 0.00x | 0.00x | 0.95x | 0.83x |
| `bloom_filter` | `idiomatic` | 1.250 ms | 1.285 ms | 1.210 ms | 1.318 ms | 2.382 ms | 1.391 ms | 2.256 ms | 4.398 s | 1.292 ms | 641.33 us | 666.54 us | 0.51x | 0.50x | 0.53x | 0.49x | 0.27x | 0.46x | 0.28x | 0.00x | 0.50x | 0.96x |
| `bloom_filter` | `optimized` | 563.45 us | 560.27 us | 676.00 us | 749.09 us | 890.84 us | 642.79 us | 1.455 ms | 1.456 s | 567.32 us | 642.81 us | 794.04 us | 1.14x | 1.15x | 0.95x | 0.86x | 0.72x | 1.00x | 0.44x | 0.00x | 1.13x | 0.81x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 830.03 us | 791.28 us | 998.42 us | 781.67 us | 1.663 ms | 796.70 us | 1.375 ms | 213.654 ms | 787.60 us | 1.010 ms | 1.024 ms | 1.22x | 1.28x | 1.01x | 1.29x | 0.61x | 1.27x | 0.73x | 0.00x | 1.28x | 0.99x |
| `aho_corasick` | `optimized` | 330.04 us | 341.95 us | 310.50 us | 321.26 us | 651.38 us | 315.12 us | 475.56 us | 71.581 ms | 358.92 us | 356.94 us | 419.81 us | 1.08x | 1.04x | 1.15x | 1.11x | 0.55x | 1.13x | 0.75x | 0.00x | 0.99x | 0.85x |
| `suffix_array` | `idiomatic` | 530.38 us | 637.19 us | 653.89 us | 591.09 us | 1.146 ms | 552.58 us | 1.942 ms | 345.402 ms | 532.74 us | 828.99 us | 788.59 us | 1.56x | 1.30x | 1.27x | 1.40x | 0.72x | 1.50x | 0.43x | 0.00x | 1.56x | 1.05x |
| `suffix_array` | `optimized` | 414.37 us | 412.19 us | 424.22 us | 434.09 us | 1.042 ms | 454.67 us | 1.116 ms | 221.580 ms | 409.80 us | 514.24 us | 562.25 us | 1.24x | 1.25x | 1.21x | 1.18x | 0.49x | 1.13x | 0.46x | 0.00x | 1.25x | 0.91x |
| `regex_nfa` | `idiomatic` | 3.322 ms | 3.710 ms | 2.465 ms | 3.028 ms | 6.821 ms | 2.478 ms | 5.352 ms | 951.420 ms | 2.293 ms | 5.764 ms | 3.193 ms | 1.74x | 1.55x | 2.34x | 1.90x | 0.85x | 2.33x | 1.08x | 0.01x | 2.51x | 1.81x |
| `regex_nfa` | `optimized` | 506.51 us | 508.19 us | 489.75 us | 452.50 us | 597.37 us | 516.60 us | 642.28 us | 427.280 ms | 513.00 us | 510.99 us | 489.73 us | 1.01x | 1.01x | 1.04x | 1.13x | 0.86x | 0.99x | 0.80x | 0.00x | 1.00x | 1.04x |
| `sat_dpll` | `idiomatic` | 5.757 ms | 5.551 ms | 5.778 ms | 5.371 ms | 8.877 ms | 6.317 ms | 10.879 ms | 1.314 s | 6.227 ms | 5.935 ms | 5.855 ms | 1.03x | 1.07x | 1.03x | 1.11x | 0.67x | 0.94x | 0.55x | 0.00x | 0.95x | 1.01x |
| `sat_dpll` | `optimized` | 1.009 ms | 996.49 us | 944.24 us | 1.056 ms | 1.605 ms | 1.083 ms | 1.465 ms | 131.614 ms | 1.013 ms | 1.212 ms | 1.137 ms | 1.20x | 1.22x | 1.28x | 1.15x | 0.76x | 1.12x | 0.83x | 0.01x | 1.20x | 1.07x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 581.44 us | 655.10 us | 646.24 us | 998.92 us | 2.003 ms | 617.55 us | 72.259 ms | 1.157 s | 862.37 us | 759.86 us | 828.50 us | 1.31x | 1.16x | 1.18x | 0.76x | 0.38x | 1.23x | 0.01x | 0.00x | 0.88x | 0.92x |
| `bilateral_grid` | `optimized` | 403.09 us | 420.38 us | 706.79 us | 741.14 us | 1.542 ms | 463.45 us | 1.416 ms | 354.326 ms | 446.02 us | 752.63 us | 777.02 us | 1.87x | 1.79x | 1.06x | 1.02x | 0.49x | 1.62x | 0.53x | 0.00x | 1.69x | 0.97x |
| `camera_pipe` | `idiomatic` | 2.160 ms | 1.493 ms | 1.984 ms | 1.978 ms | 5.740 ms | 1.436 ms | 7.718 ms | 2.191 s | 1.597 ms | 2.481 ms | 2.997 ms | 1.15x | 1.66x | 1.25x | 1.25x | 0.43x | 1.73x | 0.32x | 0.00x | 1.55x | 0.83x |
| `camera_pipe` | `optimized` | 885.51 us | 863.94 us | 1.660 ms | 1.686 ms | 5.024 ms | 1.444 ms | 5.853 ms | 1.235 s | 986.52 us | 1.882 ms | 1.753 ms | 2.13x | 2.18x | 1.13x | 1.12x | 0.37x | 1.30x | 0.32x | 0.00x | 1.91x | 1.07x |
| `nl_means` | `idiomatic` | 713.62 us | 1.886 ms | 2.218 ms | 2.291 ms | 5.241 ms | 1.901 ms | 238.056 ms | 5.287 s | 753.04 us | 1.284 ms | 1.194 ms | 1.80x | 0.68x | 0.58x | 0.56x | 0.24x | 0.68x | 0.01x | 0.00x | 1.71x | 1.08x |
| `nl_means` | `optimized` | 562.75 us | 556.83 us | 570.42 us | 1.405 ms | 1.509 ms | 719.00 us | 166.066 ms | 887.324 ms | 545.26 us | 756.00 us | 714.80 us | 1.34x | 1.36x | 1.33x | 0.54x | 0.50x | 1.05x | 0.00x | 0.00x | 1.39x | 1.06x |
| `jacobi_2d` | `idiomatic` | 1.217 ms | 1.263 ms | 2.532 ms | 2.319 ms | 4.202 ms | 985.20 us | 258.843 ms | 3.954 s | 1.276 ms | 1.027 ms | 1.095 ms | 0.84x | 0.81x | 0.41x | 0.44x | 0.24x | 1.04x | 0.00x | 0.00x | 0.80x | 0.94x |
| `jacobi_2d` | `optimized` | 920.62 us | 879.55 us | 880.45 us | 2.267 ms | 3.212 ms | 956.87 us | 258.146 ms | 2.676 s | 885.45 us | 953.08 us | 1.201 ms | 1.04x | 1.08x | 1.08x | 0.42x | 0.30x | 1.00x | 0.00x | 0.00x | 1.08x | 0.79x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 294.29 us | 324.80 us | 320.92 us | 497.46 us | 1.203 ms | 350.72 us | 2.421 ms | 6.789 s | 303.45 us | 639.92 us | 394.01 us | 2.17x | 1.97x | 1.99x | 1.29x | 0.53x | 1.82x | 0.26x | 0.00x | 2.11x | 1.62x |
| `blake3` | `optimized` | 72.86 us | 73.49 us | 66.68 us | 290.30 us | 1.123 ms | 105.58 us | 1.280 ms | 1.425 s | 84.96 us | 106.62 us | 115.53 us | 1.46x | 1.45x | 1.60x | 0.37x | 0.09x | 1.01x | 0.08x | 0.00x | 1.25x | 0.92x |
| `bedcov` | `idiomatic` | 4.137 ms | 4.367 ms | 4.240 ms | 3.862 ms | 5.595 ms | 4.591 ms | 9.160 ms | 1.189 s | 4.078 ms | 7.261 ms | 5.965 ms | 1.76x | 1.66x | 1.71x | 1.88x | 1.30x | 1.58x | 0.79x | 0.01x | 1.78x | 1.22x |
| `bedcov` | `optimized` | 3.512 ms | 3.459 ms | 3.402 ms | 3.152 ms | 5.410 ms | 3.317 ms | 6.095 ms | 575.030 ms | 3.543 ms | 4.153 ms | 4.606 ms | 1.18x | 1.20x | 1.22x | 1.32x | 0.77x | 1.25x | 0.68x | 0.01x | 1.17x | 0.90x |
| `gorilla` | `idiomatic` | 1.249 ms | 1.329 ms | 1.483 ms | 997.96 us | 2.565 ms | 1.030 ms | 4.258 ms | 2.653 s | 1.293 ms | 1.357 ms | 1.486 ms | 1.09x | 1.02x | 0.92x | 1.36x | 0.53x | 1.32x | 0.32x | 0.00x | 1.05x | 0.91x |
| `gorilla` | `optimized` | 833.15 us | 864.78 us | 786.38 us | 867.19 us | 1.922 ms | 867.54 us | 2.866 ms | 2.449 s | 840.36 us | 1.030 ms | 1.046 ms | 1.24x | 1.19x | 1.31x | 1.19x | 0.54x | 1.19x | 0.36x | 0.00x | 1.23x | 0.98x |
| `fannkuch_redux` | `idiomatic` | 1.447 ms | 1.237 ms | 1.481 ms | 1.154 ms | 1.741 ms | 816.55 us | 1.671 ms | 170.652 ms | 790.49 us | 1.314 ms | 1.392 ms | 0.91x | 1.06x | 0.89x | 1.14x | 0.75x | 1.61x | 0.79x | 0.01x | 1.66x | 0.94x |
| `fannkuch_redux` | `optimized` | 883.08 us | 848.17 us | 793.34 us | 826.43 us | 855.87 us | 736.89 us | 1.035 ms | 129.297 ms | 711.44 us | 880.19 us | 846.45 us | 1.00x | 1.04x | 1.11x | 1.07x | 1.03x | 1.19x | 0.85x | 0.01x | 1.24x | 1.04x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kujo | k1 | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kujo | Dew / k1 | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 768.98 us | 1.243 ms | 796.36 us | 871.18 us | 4.132 ms | 924.63 us | 3.552 ms | 452.930 ms | 827.80 us | 1.202 ms | 1.037 ms | 1.56x | 0.97x | 1.51x | 1.38x | 0.29x | 1.30x | 0.34x | 0.00x | 1.45x | 1.16x |
| `richards` | `optimized` | 694.32 us | 630.77 us | 583.79 us | 699.70 us | 1.241 ms | 789.84 us | 1.455 ms | 365.745 ms | 718.35 us | 1.245 ms | 935.19 us | 1.79x | 1.97x | 2.13x | 1.78x | 1.00x | 1.58x | 0.86x | 0.00x | 1.73x | 1.33x |
| `havlak` | `idiomatic` | 801.40 us | 965.04 us | 992.10 us | 360.17 us | 1.365 ms | 859.82 us | 3.433 ms | 120.958 ms | 990.43 us | 1.200 ms | 919.77 us | 1.50x | 1.24x | 1.21x | 3.33x | 0.88x | 1.40x | 0.35x | 0.01x | 1.21x | 1.30x |
| `havlak` | `optimized` | 371.30 us | 338.02 us | 376.20 us | 378.12 us | 1.182 ms | 411.89 us | 690.28 us | 96.349 ms | 370.15 us | 573.22 us | 524.57 us | 1.54x | 1.70x | 1.52x | 1.52x | 0.48x | 1.39x | 0.83x | 0.01x | 1.55x | 1.09x |
| `conjugate_gradient` | `idiomatic` | 1.336 ms | 1.723 ms | 1.516 ms | 2.083 ms | 3.348 ms | 1.632 ms | 140.511 ms | 1.186 s | 1.260 ms | 1.741 ms | 1.830 ms | 1.30x | 1.01x | 1.15x | 0.84x | 0.52x | 1.07x | 0.01x | 0.00x | 1.38x | 0.95x |
| `conjugate_gradient` | `optimized` | 952.30 us | 916.58 us | 931.29 us | 1.254 ms | 3.289 ms | 1.077 ms | 156.610 ms | 1.144 s | 935.97 us | 1.165 ms | 1.035 ms | 1.22x | 1.27x | 1.25x | 0.93x | 0.35x | 1.08x | 0.01x | 0.00x | 1.24x | 1.13x |
| `factor_rho` | `idiomatic` | 2.953 ms | 2.986 ms | 2.959 ms | 3.318 ms | 3.069 ms | 2.971 ms | 3.124 ms | 178.863 ms | 3.022 ms | 3.312 ms | 3.346 ms | 1.12x | 1.11x | 1.12x | 1.00x | 1.08x | 1.11x | 1.06x | 0.02x | 1.10x | 0.99x |
| `factor_rho` | `optimized` | 1.085 ms | 1.105 ms | 1.076 ms | 1.511 ms | 1.452 ms | 1.082 ms | 2.008 ms | 66.085 ms | 1.096 ms | 1.087 ms | 1.248 ms | 1.00x | 0.98x | 1.01x | 0.72x | 0.75x | 1.00x | 0.54x | 0.02x | 0.99x | 0.87x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, kujo, k1, dew, dew_cc).
