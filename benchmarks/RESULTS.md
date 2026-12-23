# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2`, upstream release)
- **Faun**: `faun 0.1.0` (`faun build --target=x86_64-linux --level=x86-64-v3`)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=x86_64` (x86-64-v3, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux` (C99 + `<immintrin.h>` AVX2/FMA direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 1.0217× | 45 |
| Rust | 131 | 0.9724× | 49 |
| Zig | 131 | 0.9250× | 51 |
| Upstream Goose | 131 | 0.7986× | 68 |
| Faun | 131 | 0.4499× | 124 |
| Dewdrop C (`dew cc`) | 131 | 0.9420× | 79 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.05x | 1.10x | 1.28x | 2.27x | 1.02x | 1.08x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.08x | 1.20x | 1.09x | 2.11x | 0.99x | 0.96x |
| Best-Case Optimized | 64 | 1.00x | 1.02x | 1.02x | 1.51x | 2.45x | 1.05x | 1.23x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.79x | 1.76x | 0.69x | 0.77x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.05x | 1.11x | 1.35x | 2.18x | 1.03x | 1.23x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 0.98x | 1.14x | 2.02x | 1.13x | 1.08x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 0.99x | 1.12x | 2.19x | 0.60x | 1.11x |
| Graph Algorithms | 6 | 1.00x | 1.02x | 1.20x | 1.31x | 2.81x | 1.12x | 1.58x |
| Standard Library & Data Structures | 9 | 1.00x | 1.06x | 1.33x | 1.11x | 2.14x | 1.14x | 1.06x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.52x | 1.53x | 3.63x | 0.83x | 1.20x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.31x | 1.02x | 1.44x | 2.28x | 1.04x | 1.06x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.03x | 1.05x | 1.88x | 0.81x | 0.83x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.12x | 1.01x | 1.10x | 1.99x | 0.98x | 0.65x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.03x | 1.13x | 1.14x | 2.05x | 0.70x | 0.91x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.18x | 1.04x | 1.59x | 2.52x | 0.93x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.01x | 0.99x | 0.97x | 1.82x | 1.24x | 1.17x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.11x | 1.48x | 1.93x | 3.85x | 1.89x | 2.52x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.01x | 1.01x | 1.20x | 2.29x | 1.34x | 1.45x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.11x | 1.03x | 1.08x | 2.22x | 1.77x | 1.32x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 396 ms / 41.2 KiB | 2302 ms / 1998.7 KiB | 806 ms / 1219.1 KiB | 558 ms / 111.6 KiB | 296 ms / 65.0 KiB | 48 ms / 222.3 KiB | 30 ms / 139.6 KiB |
| `02_int_crypto` | 458 ms / 33.3 KiB | 2255 ms / 1971.8 KiB | 735 ms / 1191.0 KiB | 539 ms / 99.4 KiB | 321 ms / 76.9 KiB | 16 ms / 206.3 KiB | 34 ms / 128.1 KiB |
| `03_parsing_codecs` | 407 ms / 33.7 KiB | 2331 ms / 1990.6 KiB | 1448 ms / 1425.0 KiB | 652 ms / 99.6 KiB | 248 ms / 82.7 KiB | 26 ms / 226.3 KiB | 28 ms / 123.9 KiB |
| `04_sorting_search` | 370 ms / 29.6 KiB | 2137 ms / 1983.3 KiB | 938 ms / 1215.0 KiB | 497 ms / 91.9 KiB | 167 ms / 64.3 KiB | 88 ms / 462.0 KiB | 23 ms / 111.9 KiB |
| `05_graphs` | 202 ms / 33.3 KiB | 2003 ms / 1969.3 KiB | 791 ms / 1231.2 KiB | 591 ms / 95.1 KiB | 154 ms / 59.4 KiB | 29 ms / 270.3 KiB | 23 ms / 115.9 KiB |
| `06_stdlib_collections` | 420 ms / 33.7 KiB | 2486 ms / 2002.1 KiB | 1023 ms / 1268.0 KiB | 684 ms / 103.6 KiB | 222 ms / 106.5 KiB | 19 ms / 226.3 KiB | 27 ms / 123.9 KiB |
| `07_numerical_linalg` | 375 ms / 33.7 KiB | 2169 ms / 1977.1 KiB | 659 ms / 1168.7 KiB | 410 ms / 95.5 KiB | 187 ms / 49.9 KiB | 14 ms / 202.3 KiB | 25 ms / 123.9 KiB |
| `08_codecs_hashing` | 326 ms / 25.2 KiB | 2135 ms / 1972.7 KiB | 595 ms / 1136.3 KiB | 386 ms / 87.2 KiB | 154 ms / 45.5 KiB | 14 ms / 186.3 KiB | 22 ms / 107.7 KiB |
| `09_dp_search` | 364 ms / 33.6 KiB | 2130 ms / 1978.0 KiB | 670 ms / 1157.4 KiB | 437 ms / 91.3 KiB | 185 ms / 60.8 KiB | 13 ms / 194.3 KiB | 22 ms / 115.9 KiB |
| `10_text_encoding` | 285 ms / 38.4 KiB | 2230 ms / 1983.9 KiB | 818 ms / 1194.3 KiB | 639 ms / 108.0 KiB | 208 ms / 74.4 KiB | 16 ms / 218.3 KiB | 23 ms / 120.2 KiB |
| `11_geometry_spatial` | 399 ms / 38.2 KiB | 2272 ms / 1987.2 KiB | 10628 ms / 4138.5 KiB | 688 ms / 103.5 KiB | 185 ms / 66.4 KiB | 31 ms / 298.3 KiB | 24 ms / 115.7 KiB |
| `12_math_sim` | 506 ms / 38.0 KiB | 2173 ms / 1980.7 KiB | 745 ms / 1187.2 KiB | 419 ms / 99.3 KiB | 202 ms / 65.6 KiB | 14 ms / 206.3 KiB | 27 ms / 119.9 KiB |
| `13_automata_sat` | 295 ms / 38.2 KiB | 2056 ms / 1988.1 KiB | 660 ms / 1166.8 KiB | 774 ms / 107.3 KiB | 275 ms / 114.5 KiB | 16 ms / 222.3 KiB | 24 ms / 116.3 KiB |
| `14_image_halide` | 815 ms / 102.1 KiB | 2450 ms / 2005.2 KiB | 753 ms / 1188.5 KiB | 843 ms / 111.9 KiB | 393 ms / 110.0 KiB | 21 ms / 242.3 KiB | 31 ms / 132.0 KiB |
| `15_crypto_combinatorics` | 547 ms / 37.7 KiB | 2352 ms / 1982.4 KiB | 1039 ms / 1292.9 KiB | 981 ms / 115.3 KiB | 351 ms / 105.4 KiB | 21 ms / 226.3 KiB | 31 ms / 140.1 KiB |
| `16_runtime_dispatch` | 486 ms / 42.5 KiB | 2466 ms / 2002.7 KiB | 996 ms / 1309.3 KiB | 1067 ms / 123.7 KiB | 329 ms / 110.0 KiB | 19 ms / 274.3 KiB | 32 ms / 140.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.572 ms | 1.934 ms | 1.408 ms | 2.383 ms | 2.582 ms | 2.549 ms | 2.493 ms | 1.62x | 1.32x | 1.81x | 1.07x | 0.99x | 1.02x |
| `nbody` | `optimized` | 1.053 ms | 1.039 ms | 1.064 ms | 2.255 ms | 2.194 ms | 1.079 ms | 1.226 ms | 1.02x | 1.04x | 1.01x | 0.48x | 0.49x | 0.88x |
| `mandelbrot` | `idiomatic` | 8.023 ms | 9.473 ms | 9.442 ms | 8.920 ms | 8.710 ms | 2.251 ms | 2.252 ms | 0.28x | 0.24x | 0.24x | 0.25x | 0.26x | 1.00x |
| `mandelbrot` | `optimized` | 301.38 us | 327.39 us | 355.63 us | 976.34 us | 556.39 us | 315.41 us | 357.63 us | 1.05x | 0.96x | 0.89x | 0.32x | 0.57x | 0.88x |
| `matmul` | `idiomatic` | 1.483 ms | 1.469 ms | 1.493 ms | 1.515 ms | 1.990 ms | 192.15 us | 188.90 us | 0.13x | 0.13x | 0.13x | 0.13x | 0.10x | 1.02x |
| `matmul` | `optimized` | 67.19 us | 72.48 us | 69.23 us | 265.49 us | 354.35 us | 67.04 us | 76.58 us | 1.00x | 0.92x | 0.97x | 0.25x | 0.19x | 0.88x |
| `spectral_norm` | `idiomatic` | 6.173 ms | 6.285 ms | 6.333 ms | 6.567 ms | 6.565 ms | 2.211 ms | 2.282 ms | 0.36x | 0.35x | 0.35x | 0.34x | 0.34x | 0.97x |
| `spectral_norm` | `optimized` | 1.517 ms | 1.517 ms | 1.518 ms | 3.181 ms | 2.211 ms | 1.555 ms | 1.592 ms | 1.03x | 1.03x | 1.02x | 0.49x | 0.70x | 0.98x |
| `raytrace_spheres` | `idiomatic` | 474.82 us | 519.67 us | 527.57 us | 624.77 us | 720.31 us | 543.43 us | 667.82 us | 1.14x | 1.05x | 1.03x | 0.87x | 0.75x | 0.81x |
| `raytrace_spheres` | `optimized` | 138.85 us | 128.09 us | 125.69 us | 332.69 us | 352.17 us | 128.94 us | 215.59 us | 0.93x | 1.01x | 1.03x | 0.39x | 0.37x | 0.60x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 699.88 us | 1.096 ms | 1.584 ms | 1.101 ms | 1.949 ms | 567.54 us | 522.63 us | 0.81x | 0.52x | 0.36x | 0.52x | 0.29x | 1.09x |
| `sieve` | `optimized` | 137.53 us | 138.28 us | 136.92 us | 264.80 us | 337.37 us | 150.07 us | 167.20 us | 1.09x | 1.09x | 1.10x | 0.57x | 0.44x | 0.90x |
| `sha256` | `idiomatic` | 717.66 us | 733.69 us | 697.53 us | 666.96 us | 930.50 us | 736.73 us | 941.55 us | 1.03x | 1.00x | 1.06x | 1.10x | 0.79x | 0.78x |
| `sha256` | `optimized` | 623.76 us | 643.45 us | 595.88 us | 639.35 us | 820.15 us | 643.31 us | 1.087 ms | 1.03x | 1.00x | 1.08x | 1.01x | 0.78x | 0.59x |
| `chacha20` | `idiomatic` | 1.245 ms | 1.234 ms | 1.198 ms | 1.540 ms | 3.309 ms | 1.602 ms | 1.583 ms | 1.29x | 1.30x | 1.34x | 1.04x | 0.48x | 1.01x |
| `chacha20` | `optimized` | 253.29 us | 255.86 us | 250.53 us | 532.04 us | 1.355 ms | 271.03 us | 466.96 us | 1.07x | 1.06x | 1.08x | 0.51x | 0.20x | 0.58x |
| `fft` | `idiomatic` | 132.94 us | 131.80 us | 139.08 us | 124.30 us | 208.10 us | 130.86 us | 138.65 us | 0.98x | 0.99x | 0.94x | 1.05x | 0.63x | 0.94x |
| `fft` | `optimized` | 57.10 us | 50.21 us | 62.24 us | 90.47 us | 113.87 us | 58.96 us | 57.63 us | 1.03x | 1.17x | 0.95x | 0.65x | 0.52x | 1.02x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 116.35 us | 58.52 us | 66.92 us | 68.04 us | 147.40 us | 108.59 us | 106.22 us | 0.93x | 1.86x | 1.62x | 1.60x | 0.74x | 1.02x |
| `json_parse` | `optimized` | 53.97 us | 51.76 us | 50.49 us | 58.91 us | 100.48 us | 78.11 us | 69.95 us | 1.45x | 1.51x | 1.55x | 1.33x | 0.78x | 1.12x |
| `csv_parse` | `idiomatic` | 393.10 us | 480.59 us | 432.42 us | 382.77 us | 695.07 us | 368.92 us | 403.80 us | 0.94x | 0.77x | 0.85x | 0.96x | 0.53x | 0.91x |
| `csv_parse` | `optimized` | 217.50 us | 211.19 us | 265.02 us | 363.76 us | 463.21 us | 248.64 us | 211.14 us | 1.14x | 1.18x | 0.94x | 0.68x | 0.54x | 1.18x |
| `base64` | `idiomatic` | 218.65 us | 272.79 us | 215.25 us | 247.29 us | 452.14 us | 270.52 us | 130.20 us | 1.24x | 0.99x | 1.26x | 1.09x | 0.60x | 2.08x |
| `base64` | `optimized` | 195.99 us | 196.36 us | 193.04 us | 181.52 us | 357.45 us | 132.27 us | 133.74 us | 0.67x | 0.67x | 0.69x | 0.73x | 0.37x | 0.99x |
| `lz_compress` | `idiomatic` | 187.58 us | 247.18 us | 199.55 us | 266.23 us | 467.99 us | 266.31 us | 291.77 us | 1.42x | 1.08x | 1.33x | 1.00x | 0.57x | 0.91x |
| `lz_compress` | `optimized` | 167.61 us | 165.67 us | 167.56 us | 214.13 us | 361.43 us | 191.09 us | 180.97 us | 1.14x | 1.15x | 1.14x | 0.89x | 0.53x | 1.06x |
| `expr_eval` | `idiomatic` | 249.59 us | 286.12 us | 236.09 us | 327.94 us | 730.35 us | 351.02 us | 450.15 us | 1.41x | 1.23x | 1.49x | 1.07x | 0.48x | 0.78x |
| `expr_eval` | `optimized` | 196.69 us | 235.81 us | 229.07 us | 269.14 us | 422.85 us | 243.07 us | 301.85 us | 1.24x | 1.03x | 1.06x | 0.90x | 0.57x | 0.81x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.802 ms | 932.06 us | 3.831 ms | 1.329 ms | 4.869 ms | 978.65 us | 3.926 ms | 0.26x | 1.05x | 0.26x | 0.74x | 0.20x | 0.25x |
| `sort_u64` | `optimized` | 467.81 us | 498.46 us | 477.98 us | 562.05 us | 1.239 ms | 381.76 us | 640.79 us | 0.82x | 0.77x | 0.80x | 0.68x | 0.31x | 0.60x |
| `sort_u32` | `idiomatic` | 3.753 ms | 927.65 us | 3.490 ms | 1.319 ms | 4.489 ms | 937.40 us | 3.956 ms | 0.25x | 1.01x | 0.27x | 0.71x | 0.21x | 0.24x |
| `sort_u32` | `optimized` | 302.15 us | 306.11 us | 303.05 us | 363.95 us | 804.00 us | 328.85 us | 464.69 us | 1.09x | 1.07x | 1.09x | 0.90x | 0.41x | 0.71x |
| `binary_search` | `idiomatic` | 6.403 ms | 6.315 ms | 6.555 ms | 6.214 ms | 10.628 ms | 6.639 ms | 7.217 ms | 1.04x | 1.05x | 1.01x | 1.07x | 0.62x | 0.92x |
| `binary_search` | `optimized` | 1.874 ms | 1.826 ms | 1.849 ms | 2.036 ms | 2.835 ms | 1.930 ms | 1.904 ms | 1.03x | 1.06x | 1.04x | 0.95x | 0.68x | 1.01x |
| `string_search` | `idiomatic` | 2.702 ms | 3.901 ms | 2.624 ms | 3.987 ms | 5.259 ms | 1.362 ms | 1.275 ms | 0.50x | 0.35x | 0.52x | 0.34x | 0.26x | 1.07x |
| `string_search` | `optimized` | 245.06 us | 248.12 us | 247.43 us | 2.251 ms | 2.477 ms | 138.17 us | 442.48 us | 0.56x | 0.56x | 0.56x | 0.06x | 0.06x | 0.31x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 485.45 us | 710.98 us | 840.87 us | 833.44 us | 1.104 ms | 917.87 us | 860.47 us | 1.89x | 1.29x | 1.09x | 1.10x | 0.83x | 1.07x |
| `dijkstra` | `optimized` | 360.41 us | 358.53 us | 359.15 us | 394.45 us | 924.68 us | 360.30 us | 402.37 us | 1.00x | 1.00x | 1.00x | 0.91x | 0.39x | 0.90x |
| `kruskal_mst` | `idiomatic` | 2.369 ms | 681.44 us | 2.396 ms | 931.04 us | 4.049 ms | 751.36 us | 2.537 ms | 0.32x | 1.10x | 0.31x | 0.81x | 0.19x | 0.30x |
| `kruskal_mst` | `optimized` | 199.87 us | 194.60 us | 197.74 us | 385.37 us | 790.99 us | 220.47 us | 275.79 us | 1.10x | 1.13x | 1.11x | 0.57x | 0.28x | 0.80x |
| `graph_scc_bfs` | `idiomatic` | 252.45 us | 355.22 us | 474.56 us | 393.17 us | 775.68 us | 611.80 us | 507.90 us | 2.42x | 1.72x | 1.29x | 1.56x | 0.79x | 1.20x |
| `graph_scc_bfs` | `optimized` | 106.13 us | 203.90 us | 97.66 us | 243.49 us | 426.59 us | 131.74 us | 283.82 us | 1.24x | 0.65x | 1.35x | 0.54x | 0.31x | 0.46x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.589 ms | 1.832 ms | 4.479 ms | 2.254 ms | 5.542 ms | 3.587 ms | 3.168 ms | 1.00x | 1.96x | 0.80x | 1.59x | 0.65x | 1.13x |
| `hashmap_u64` | `optimized` | 1.053 ms | 1.064 ms | 1.050 ms | 1.095 ms | 3.056 ms | 1.099 ms | 1.206 ms | 1.04x | 1.03x | 1.05x | 1.00x | 0.36x | 0.91x |
| `hashmap_str` | `idiomatic` | 370.36 us | 1.673 ms | 323.20 us | 274.56 us | 2.063 ms | 439.58 us | 683.75 us | 1.19x | 0.26x | 1.36x | 1.60x | 0.21x | 0.64x |
| `hashmap_str` | `optimized` | 164.49 us | 154.02 us | 147.59 us | 237.60 us | 339.09 us | 172.38 us | 175.00 us | 1.05x | 1.12x | 1.17x | 0.73x | 0.51x | 0.98x |
| `btree_ordered` | `stdlib` | 4.164 ms | 3.554 ms | 4.350 ms | 4.089 ms | 8.460 ms | 3.662 ms | 4.660 ms | 0.88x | 1.03x | 0.84x | 0.90x | 0.43x | 0.79x |
| `bitset_ops` | `idiomatic` | 739.04 us | 744.78 us | 2.122 ms | 2.904 ms | 4.602 ms | 539.41 us | 573.21 us | 0.73x | 0.72x | 0.25x | 0.19x | 0.12x | 0.94x |
| `bitset_ops` | `optimized` | 561.17 us | 554.54 us | 562.38 us | 461.21 us | 599.83 us | 452.43 us | 546.77 us | 0.81x | 0.82x | 0.80x | 0.98x | 0.75x | 0.83x |
| `lru_cache` | `stdlib` | 595.59 us | 718.11 us | 2.620 ms | 887.39 us | 995.22 us | 3.831 ms | 878.16 us | 6.43x | 5.33x | 1.46x | 4.32x | 3.85x | 4.36x |
| `fenwick_tree` | `stdlib` | 3.609 ms | 2.625 ms | 3.676 ms | 2.907 ms | 2.877 ms | 2.739 ms | 2.511 ms | 0.76x | 1.04x | 0.75x | 0.94x | 0.95x | 1.09x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 109.28 us | 351.49 us | 230.90 us | 205.77 us | 399.10 us | 129.51 us | 163.95 us | 1.19x | 0.37x | 0.56x | 0.63x | 0.32x | 0.79x |
| `lu_solve` | `optimized` | 85.50 us | 78.66 us | 68.76 us | 184.71 us | 293.15 us | 73.78 us | 97.39 us | 0.86x | 0.94x | 1.07x | 0.40x | 0.25x | 0.76x |
| `conv2d_blur` | `idiomatic` | 257.49 us | 261.81 us | 840.58 us | 557.12 us | 1.995 ms | 177.36 us | 197.88 us | 0.69x | 0.68x | 0.21x | 0.32x | 0.09x | 0.90x |
| `conv2d_blur` | `optimized` | 111.98 us | 109.69 us | 108.36 us | 189.21 us | 427.86 us | 104.44 us | 142.57 us | 0.93x | 0.95x | 0.96x | 0.55x | 0.24x | 0.73x |
| `prefix_hist` | `idiomatic` | 122.64 us | 136.46 us | 707.96 us | 137.03 us | 789.71 us | 96.47 us | 177.76 us | 0.79x | 0.71x | 0.14x | 0.70x | 0.12x | 0.54x |
| `prefix_hist` | `optimized` | 94.01 us | 94.89 us | 103.23 us | 88.83 us | 241.88 us | 157.36 us | 123.08 us | 1.67x | 1.66x | 1.52x | 1.77x | 0.65x | 1.28x |
| `monte_carlo_pi` | `idiomatic` | 3.770 ms | 3.139 ms | 3.137 ms | 3.901 ms | 9.000 ms | 1.211 ms | 4.252 ms | 0.32x | 0.39x | 0.39x | 0.31x | 0.13x | 0.28x |
| `monte_carlo_pi` | `optimized` | 1.327 ms | 1.334 ms | 1.330 ms | 2.407 ms | 2.706 ms | 1.041 ms | 1.560 ms | 0.78x | 0.78x | 0.78x | 0.43x | 0.38x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.757 ms | 1.761 ms | 1.758 ms | 1.758 ms | 1.983 ms | 1.762 ms | 1.808 ms | 1.00x | 1.00x | 1.00x | 1.00x | 0.89x | 0.97x |
| `crc32` | `optimized` | 317.15 us | 489.67 us | 309.52 us | 288.73 us | 410.41 us | 321.57 us | 364.86 us | 1.01x | 0.66x | 1.04x | 1.11x | 0.78x | 0.88x |
| `xxhash64` | `idiomatic` | 56.13 us | 229.18 us | 56.27 us | 195.68 us | 388.63 us | 56.16 us | 58.29 us | 1.00x | 0.25x | 1.00x | 0.29x | 0.14x | 0.96x |
| `xxhash64` | `optimized` | 56.15 us | 56.66 us | 56.27 us | 185.62 us | 94.92 us | 56.49 us | 57.01 us | 1.01x | 1.00x | 1.00x | 0.30x | 0.60x | 0.99x |
| `varint_codec` | `idiomatic` | 1.078 ms | 1.271 ms | 1.112 ms | 1.237 ms | 1.882 ms | 1.268 ms | 1.223 ms | 1.18x | 1.00x | 1.14x | 1.03x | 0.67x | 1.04x |
| `varint_codec` | `optimized` | 842.39 us | 844.49 us | 854.56 us | 728.37 us | 1.488 ms | 894.39 us | 839.70 us | 1.06x | 1.06x | 1.05x | 1.23x | 0.60x | 1.07x |
| `utf8_count` | `idiomatic` | 158.00 us | 184.06 us | 178.76 us | 128.97 us | 452.98 us | 152.51 us | 152.19 us | 0.97x | 0.83x | 0.85x | 1.18x | 0.34x | 1.00x |
| `utf8_count` | `optimized` | 23.08 us | 22.24 us | 22.81 us | 51.07 us | 109.91 us | 26.19 us | 26.21 us | 1.13x | 1.18x | 1.15x | 0.51x | 0.24x | 1.00x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.40 us | 296.63 us | 313.49 us | 240.81 us | 797.00 us | 51.63 us | 49.68 us | 0.18x | 0.17x | 0.16x | 0.21x | 0.06x | 1.04x |
| `knapsack_dp` | `optimized` | 40.57 us | 42.46 us | 41.53 us | 149.44 us | 532.92 us | 43.55 us | 42.13 us | 1.07x | 1.03x | 1.05x | 0.29x | 0.08x | 1.03x |
| `edit_distance` | `idiomatic` | 552.46 us | 542.39 us | 527.63 us | 274.84 us | 433.13 us | 285.41 us | 292.11 us | 0.52x | 0.53x | 0.54x | 1.04x | 0.66x | 0.98x |
| `edit_distance` | `optimized` | 12.33 us | 11.91 us | 12.73 us | 12.32 us | 15.47 us | 13.43 us | 13.40 us | 1.09x | 1.13x | 1.05x | 1.09x | 0.87x | 1.00x |
| `nqueens_bt` | `idiomatic` | 27.371 ms | 29.047 ms | 28.087 ms | 27.539 ms | 41.553 ms | 35.645 ms | 32.493 ms | 1.30x | 1.23x | 1.27x | 1.29x | 0.86x | 1.10x |
| `nqueens_bt` | `optimized` | 1.738 ms | 1.734 ms | 1.893 ms | 1.683 ms | 1.829 ms | 1.998 ms | 2.071 ms | 1.15x | 1.15x | 1.06x | 1.19x | 1.09x | 0.96x |
| `astar_grid` | `idiomatic` | 1.489 ms | 1.062 ms | 1.645 ms | 1.387 ms | 1.857 ms | 1.508 ms | 2.160 ms | 1.01x | 1.42x | 0.92x | 1.09x | 0.81x | 0.70x |
| `astar_grid` | `optimized` | 893.82 us | 858.74 us | 832.21 us | 922.75 us | 1.918 ms | 996.49 us | 953.22 us | 1.11x | 1.16x | 1.20x | 1.08x | 0.52x | 1.05x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.360 ms | 2.480 ms | 2.422 ms | 2.373 ms | 4.168 ms | 2.627 ms | 2.707 ms | 1.11x | 1.06x | 1.08x | 1.11x | 0.63x | 0.97x |
| `huffman_codec` | `optimized` | 378.66 us | 433.45 us | 448.42 us | 470.12 us | 608.17 us | 384.62 us | 502.19 us | 1.02x | 0.89x | 0.86x | 0.82x | 0.63x | 0.77x |
| `hex_codec` | `idiomatic` | 3.275 ms | 3.820 ms | 3.539 ms | 3.399 ms | 4.773 ms | 3.402 ms | 216.48 us | 1.04x | 0.89x | 0.96x | 1.00x | 0.71x | 15.71x |
| `hex_codec` | `optimized` | 398.54 us | 407.53 us | 459.26 us | 439.81 us | 1.253 ms | 176.60 us | 234.28 us | 0.44x | 0.43x | 0.38x | 0.40x | 0.14x | 0.75x |
| `glob_match` | `idiomatic` | 81.236 ms | 99.696 ms | 66.209 ms | 86.887 ms | 154.862 ms | 37.865 ms | 29.786 ms | 0.47x | 0.38x | 0.57x | 0.44x | 0.24x | 1.27x |
| `glob_match` | `optimized` | 1.494 ms | 1.478 ms | 1.142 ms | 1.286 ms | 2.583 ms | 1.388 ms | 1.572 ms | 0.93x | 0.94x | 1.22x | 1.08x | 0.54x | 0.88x |
| `ip_cidr_match` | `idiomatic` | 3.061 ms | 3.294 ms | 3.458 ms | 4.852 ms | 6.473 ms | 5.214 ms | 3.627 ms | 1.70x | 1.58x | 1.51x | 1.07x | 0.81x | 1.44x |
| `ip_cidr_match` | `optimized` | 104.84 us | 139.54 us | 108.83 us | 108.14 us | 290.13 us | 226.05 us | 125.85 us | 2.16x | 1.62x | 2.08x | 2.09x | 0.78x | 1.80x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.377 ms | 1.454 ms | 3.313 ms | 1.694 ms | 4.679 ms | 1.539 ms | 3.443 ms | 0.46x | 1.06x | 0.46x | 0.91x | 0.33x | 0.45x |
| `convex_hull` | `optimized` | 209.38 us | 208.26 us | 238.62 us | 228.85 us | 298.86 us | 52.26 us | 263.15 us | 0.25x | 0.25x | 0.22x | 0.23x | 0.17x | 0.20x |
| `aabb_broadphase` | `idiomatic` | 1.552 ms | 2.239 ms | 1.827 ms | 1.825 ms | 2.518 ms | 294.40 us | 318.86 us | 0.19x | 0.13x | 0.16x | 0.16x | 0.12x | 0.92x |
| `aabb_broadphase` | `optimized` | 17.14 us | 20.12 us | 20.16 us | 20.01 us | 28.17 us | 17.59 us | 24.34 us | 1.03x | 0.87x | 0.87x | 0.88x | 0.62x | 0.72x |
| `kdtree_nn` | `idiomatic` | 29.899 ms | 33.451 ms | 29.445 ms | 27.801 ms | 48.305 ms | 37.394 ms | 31.912 ms | 1.25x | 1.12x | 1.27x | 1.35x | 0.77x | 1.17x |
| `kdtree_nn` | `optimized` | 1.522 ms | 1.411 ms | 1.549 ms | 1.462 ms | 2.563 ms | 1.454 ms | 1.452 ms | 0.96x | 1.03x | 0.94x | 0.99x | 0.57x | 1.00x |
| `triangle_raster` | `idiomatic` | 1.003 ms | 1.645 ms | 1.710 ms | 1.589 ms | 5.425 ms | 2.045 ms | 1.092 ms | 2.04x | 1.24x | 1.20x | 1.29x | 0.38x | 1.87x |
| `triangle_raster` | `optimized` | 315.22 us | 317.44 us | 306.67 us | 844.53 us | 1.274 ms | 332.46 us | 365.22 us | 1.05x | 1.05x | 1.08x | 0.39x | 0.26x | 0.91x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.023 ms | 1.079 ms | 1.025 ms | 1.076 ms | 1.833 ms | 1.131 ms | 1.086 ms | 1.11x | 1.05x | 1.10x | 1.05x | 0.62x | 1.04x |
| `bigint_mul` | `optimized` | 361.38 us | 350.58 us | 319.59 us | 517.37 us | 982.60 us | 300.53 us | 283.26 us | 0.83x | 0.86x | 0.94x | 0.58x | 0.31x | 1.06x |
| `game_of_life` | `idiomatic` | 13.654 ms | 26.921 ms | 17.455 ms | 13.239 ms | 24.073 ms | 14.527 ms | 582.13 us | 1.06x | 0.54x | 0.83x | 1.10x | 0.60x | 24.95x |
| `game_of_life` | `optimized` | 100.22 us | 94.94 us | 95.97 us | 446.26 us | 354.38 us | 55.41 us | 63.39 us | 0.55x | 0.58x | 0.58x | 0.12x | 0.16x | 0.87x |
| `sparse_spmv` | `idiomatic` | 1.700 ms | 2.865 ms | 1.894 ms | 3.531 ms | 6.233 ms | 2.693 ms | 2.658 ms | 1.58x | 0.94x | 1.42x | 0.76x | 0.43x | 1.01x |
| `sparse_spmv` | `optimized` | 555.79 us | 602.25 us | 550.25 us | 1.206 ms | 2.748 ms | 573.34 us | 761.39 us | 1.03x | 0.95x | 1.04x | 0.48x | 0.21x | 0.75x |
| `bloom_filter` | `idiomatic` | 1.247 ms | 1.306 ms | 1.220 ms | 1.333 ms | 2.378 ms | 671.96 us | 707.68 us | 0.54x | 0.51x | 0.55x | 0.50x | 0.28x | 0.95x |
| `bloom_filter` | `optimized` | 565.25 us | 578.03 us | 681.45 us | 720.17 us | 886.03 us | 648.02 us | 681.40 us | 1.15x | 1.12x | 0.95x | 0.90x | 0.73x | 0.95x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 835.32 us | 795.90 us | 1.015 ms | 797.12 us | 1.650 ms | 1.062 ms | 1.002 ms | 1.27x | 1.33x | 1.05x | 1.33x | 0.64x | 1.06x |
| `aho_corasick` | `optimized` | 338.22 us | 339.83 us | 314.94 us | 324.81 us | 648.91 us | 357.14 us | 349.35 us | 1.06x | 1.05x | 1.13x | 1.10x | 0.55x | 1.02x |
| `suffix_array` | `idiomatic` | 530.50 us | 644.94 us | 656.39 us | 595.31 us | 1.148 ms | 740.58 us | 916.50 us | 1.40x | 1.15x | 1.13x | 1.24x | 0.65x | 0.81x |
| `suffix_array` | `optimized` | 418.84 us | 408.33 us | 422.30 us | 434.89 us | 1.052 ms | 538.54 us | 609.98 us | 1.29x | 1.32x | 1.28x | 1.24x | 0.51x | 0.88x |
| `regex_nfa` | `idiomatic` | 3.355 ms | 3.398 ms | 2.426 ms | 2.876 ms | 7.144 ms | 6.809 ms | 3.400 ms | 2.03x | 2.00x | 2.81x | 2.37x | 0.95x | 2.00x |
| `regex_nfa` | `optimized` | 525.49 us | 520.08 us | 502.46 us | 461.02 us | 599.95 us | 509.61 us | 522.26 us | 0.97x | 0.98x | 1.01x | 1.11x | 0.85x | 0.98x |
| `sat_dpll` | `idiomatic` | 5.872 ms | 5.652 ms | 5.876 ms | 5.423 ms | 8.889 ms | 5.736 ms | 6.036 ms | 0.98x | 1.01x | 0.98x | 1.06x | 0.65x | 0.95x |
| `sat_dpll` | `optimized` | 1.015 ms | 995.94 us | 950.20 us | 1.055 ms | 1.600 ms | 1.226 ms | 1.139 ms | 1.21x | 1.23x | 1.29x | 1.16x | 0.77x | 1.08x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 579.96 us | 652.76 us | 647.84 us | 999.03 us | 1.990 ms | 1.437 ms | 1.396 ms | 2.48x | 2.20x | 2.22x | 1.44x | 0.72x | 1.03x |
| `bilateral_grid` | `optimized` | 401.14 us | 429.96 us | 713.09 us | 668.52 us | 1.540 ms | 820.84 us | 865.54 us | 2.05x | 1.91x | 1.15x | 1.23x | 0.53x | 0.95x |
| `camera_pipe` | `idiomatic` | 2.127 ms | 1.499 ms | 1.987 ms | 1.941 ms | 5.765 ms | 3.209 ms | 4.904 ms | 1.51x | 2.14x | 1.61x | 1.65x | 0.56x | 0.65x |
| `camera_pipe` | `optimized` | 880.10 us | 868.30 us | 1.664 ms | 1.654 ms | 5.007 ms | 2.225 ms | 3.600 ms | 2.53x | 2.56x | 1.34x | 1.35x | 0.44x | 0.62x |
| `nl_means` | `idiomatic` | 706.99 us | 1.889 ms | 2.223 ms | 2.348 ms | 5.296 ms | 5.054 ms | 4.891 ms | 7.15x | 2.68x | 2.27x | 2.15x | 0.95x | 1.03x |
| `nl_means` | `optimized` | 563.13 us | 557.03 us | 571.38 us | 1.408 ms | 1.502 ms | 743.15 us | 663.45 us | 1.32x | 1.33x | 1.30x | 0.53x | 0.49x | 1.12x |
| `jacobi_2d` | `idiomatic` | 1.222 ms | 1.269 ms | 2.548 ms | 2.322 ms | 4.183 ms | 1.045 ms | 3.624 ms | 0.85x | 0.82x | 0.41x | 0.45x | 0.25x | 0.29x |
| `jacobi_2d` | `optimized` | 919.87 us | 908.92 us | 884.45 us | 2.254 ms | 3.225 ms | 961.70 us | 1.250 ms | 1.05x | 1.06x | 1.09x | 0.43x | 0.30x | 0.77x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 290.52 us | 324.50 us | 319.77 us | 544.12 us | 1.204 ms | 690.85 us | 829.64 us | 2.38x | 2.13x | 2.16x | 1.27x | 0.57x | 0.83x |
| `blake3` | `optimized` | 72.61 us | 74.48 us | 67.13 us | 294.21 us | 1.123 ms | 116.71 us | 159.31 us | 1.61x | 1.57x | 1.74x | 0.40x | 0.10x | 0.73x |
| `bedcov` | `idiomatic` | 4.134 ms | 4.257 ms | 4.264 ms | 3.880 ms | 5.626 ms | 7.356 ms | 6.004 ms | 1.78x | 1.73x | 1.72x | 1.90x | 1.31x | 1.23x |
| `bedcov` | `optimized` | 3.564 ms | 3.487 ms | 3.495 ms | 3.136 ms | 5.495 ms | 4.010 ms | 4.354 ms | 1.13x | 1.15x | 1.15x | 1.28x | 0.73x | 0.92x |
| `gorilla` | `idiomatic` | 1.283 ms | 1.348 ms | 1.510 ms | 996.88 us | 2.634 ms | 1.446 ms | 1.605 ms | 1.13x | 1.07x | 0.96x | 1.45x | 0.55x | 0.90x |
| `gorilla` | `optimized` | 840.61 us | 874.94 us | 793.45 us | 888.41 us | 1.942 ms | 1.050 ms | 1.316 ms | 1.25x | 1.20x | 1.32x | 1.18x | 0.54x | 0.80x |
| `fannkuch_redux` | `idiomatic` | 1.450 ms | 1.246 ms | 1.515 ms | 1.300 ms | 1.743 ms | 1.349 ms | 1.338 ms | 0.93x | 1.08x | 0.89x | 1.04x | 0.77x | 1.01x |
| `fannkuch_redux` | `optimized` | 879.49 us | 855.04 us | 805.08 us | 827.57 us | 859.61 us | 890.44 us | 840.20 us | 1.01x | 1.04x | 1.11x | 1.08x | 1.04x | 1.06x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 768.04 us | 1.250 ms | 802.62 us | 856.54 us | 4.148 ms | 8.316 ms | 1.486 ms | 10.83x | 6.65x | 10.36x | 9.71x | 2.00x | 5.60x |
| `richards` | `optimized` | 741.43 us | 633.04 us | 582.73 us | 729.02 us | 1.234 ms | 1.309 ms | 1.011 ms | 1.77x | 2.07x | 2.25x | 1.80x | 1.06x | 1.29x |
| `havlak` | `idiomatic` | 794.34 us | 984.35 us | 1.000 ms | 356.16 us | 1.367 ms | 1.262 ms | 935.77 us | 1.59x | 1.28x | 1.26x | 3.54x | 0.92x | 1.35x |
| `havlak` | `optimized` | 369.47 us | 338.12 us | 380.50 us | 375.79 us | 1.187 ms | 568.40 us | 503.74 us | 1.54x | 1.68x | 1.49x | 1.51x | 0.48x | 1.13x |
| `conjugate_gradient` | `idiomatic` | 1.331 ms | 1.732 ms | 1.533 ms | 2.144 ms | 3.358 ms | 1.733 ms | 1.827 ms | 1.30x | 1.00x | 1.13x | 0.81x | 0.52x | 0.95x |
| `conjugate_gradient` | `optimized` | 930.26 us | 966.04 us | 942.80 us | 1.279 ms | 3.121 ms | 1.296 ms | 1.283 ms | 1.39x | 1.34x | 1.37x | 1.01x | 0.42x | 1.01x |
| `factor_rho` | `idiomatic` | 2.964 ms | 3.097 ms | 3.003 ms | 3.369 ms | 3.113 ms | 3.345 ms | 3.358 ms | 1.13x | 1.08x | 1.11x | 0.99x | 1.07x | 1.00x |
| `factor_rho` | `optimized` | 1.087 ms | 1.133 ms | 1.092 ms | 1.553 ms | 1.460 ms | 1.110 ms | 1.110 ms | 1.02x | 0.98x | 1.02x | 0.71x | 0.76x | 1.00x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, dew, dew_cc).
