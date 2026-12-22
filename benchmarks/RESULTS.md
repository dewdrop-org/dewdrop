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
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux -U__x86_64__` (portable C99 direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 1.0171× | 49 |
| Rust | 131 | 0.9553× | 50 |
| Zig | 131 | 0.9291× | 53 |
| Upstream Goose | 131 | 0.7951× | 71 |
| Faun | 131 | 0.4528× | 125 |
| Dewdrop C (`dew cc`) | 131 | 0.6660× | 94 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.06x | 1.09x | 1.28x | 2.25x | 1.02x | 1.53x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.10x | 1.19x | 1.09x | 2.09x | 0.99x | 1.31x |
| Best-Case Optimized | 64 | 1.00x | 1.03x | 1.01x | 1.51x | 2.42x | 1.05x | 1.79x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.03x | 1.00x | 2.06x | 1.76x | 0.72x | 1.31x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.05x | 1.43x | 2.10x | 1.02x | 2.06x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 0.95x | 1.13x | 1.97x | 1.09x | 1.46x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 0.99x | 1.13x | 2.19x | 0.60x | 1.25x |
| Graph Algorithms | 6 | 1.00x | 1.01x | 1.19x | 1.18x | 2.72x | 1.08x | 1.82x |
| Standard Library & Data Structures | 9 | 1.00x | 1.06x | 1.34x | 1.13x | 2.15x | 1.16x | 1.36x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.52x | 1.53x | 3.64x | 0.83x | 1.47x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.65x | 1.15x | 1.45x | 2.28x | 1.04x | 1.28x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.10x | 1.07x | 1.89x | 0.82x | 1.40x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.15x | 0.97x | 1.06x | 1.96x | 0.96x | 1.26x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.03x | 1.12x | 1.15x | 2.05x | 0.71x | 1.51x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.04x | 1.60x | 2.56x | 0.94x | 1.71x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.04x | 0.99x | 0.98x | 1.82x | 1.26x | 1.17x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.11x | 1.48x | 1.96x | 4.04x | 2.14x | 3.52x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.01x | 0.85x | 1.00x | 1.91x | 1.10x | 1.47x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.11x | 1.03x | 1.08x | 2.29x | 1.75x | 1.52x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 387 ms / 41.2 KiB | 2287 ms / 1998.7 KiB | 797 ms / 1219.1 KiB | 546 ms / 111.6 KiB | 288 ms / 65.0 KiB | 16 ms / 222.3 KiB | 24 ms / 119.6 KiB |
| `02_int_crypto` | 453 ms / 33.3 KiB | 2155 ms / 1971.8 KiB | 711 ms / 1191.0 KiB | 530 ms / 99.4 KiB | 312 ms / 76.9 KiB | 16 ms / 206.3 KiB | 28 ms / 120.1 KiB |
| `03_parsing_codecs` | 402 ms / 33.7 KiB | 2250 ms / 1990.6 KiB | 1518 ms / 1425.0 KiB | 637 ms / 99.6 KiB | 271 ms / 82.7 KiB | 22 ms / 226.3 KiB | 23 ms / 115.9 KiB |
| `04_sorting_search` | 367 ms / 29.6 KiB | 2195 ms / 1983.3 KiB | 951 ms / 1215.0 KiB | 508 ms / 91.9 KiB | 157 ms / 64.3 KiB | 87 ms / 462.0 KiB | 22 ms / 111.9 KiB |
| `05_graphs` | 207 ms / 33.3 KiB | 2068 ms / 1969.3 KiB | 786 ms / 1231.2 KiB | 605 ms / 95.1 KiB | 157 ms / 59.4 KiB | 27 ms / 270.3 KiB | 22 ms / 115.9 KiB |
| `06_stdlib_collections` | 420 ms / 33.7 KiB | 2494 ms / 2002.1 KiB | 997 ms / 1268.0 KiB | 649 ms / 103.6 KiB | 207 ms / 106.5 KiB | 19 ms / 226.3 KiB | 25 ms / 123.9 KiB |
| `07_numerical_linalg` | 371 ms / 33.7 KiB | 2049 ms / 1977.1 KiB | 656 ms / 1168.7 KiB | 394 ms / 95.5 KiB | 185 ms / 49.9 KiB | 13 ms / 202.3 KiB | 23 ms / 123.9 KiB |
| `08_codecs_hashing` | 339 ms / 25.2 KiB | 2071 ms / 1972.7 KiB | 604 ms / 1136.3 KiB | 384 ms / 87.2 KiB | 148 ms / 45.5 KiB | 12 ms / 186.3 KiB | 22 ms / 107.7 KiB |
| `09_dp_search` | 368 ms / 33.6 KiB | 2123 ms / 1978.0 KiB | 659 ms / 1157.4 KiB | 414 ms / 91.3 KiB | 185 ms / 60.8 KiB | 14 ms / 194.3 KiB | 24 ms / 111.9 KiB |
| `10_text_encoding` | 273 ms / 38.4 KiB | 2204 ms / 1983.9 KiB | 828 ms / 1194.3 KiB | 647 ms / 108.0 KiB | 213 ms / 74.4 KiB | 16 ms / 218.3 KiB | 23 ms / 116.2 KiB |
| `11_geometry_spatial` | 430 ms / 38.2 KiB | 2448 ms / 1987.2 KiB | 10547 ms / 4138.5 KiB | 699 ms / 103.5 KiB | 204 ms / 66.4 KiB | 29 ms / 298.3 KiB | 25 ms / 115.7 KiB |
| `12_math_sim` | 470 ms / 38.0 KiB | 2258 ms / 1980.7 KiB | 768 ms / 1187.2 KiB | 417 ms / 99.3 KiB | 199 ms / 65.6 KiB | 13 ms / 202.3 KiB | 25 ms / 115.9 KiB |
| `13_automata_sat` | 294 ms / 38.2 KiB | 2153 ms / 1988.1 KiB | 667 ms / 1166.8 KiB | 809 ms / 107.3 KiB | 280 ms / 114.5 KiB | 17 ms / 222.3 KiB | 27 ms / 116.3 KiB |
| `14_image_halide` | 848 ms / 102.1 KiB | 2424 ms / 2005.2 KiB | 750 ms / 1188.5 KiB | 799 ms / 111.9 KiB | 374 ms / 110.0 KiB | 20 ms / 242.3 KiB | 31 ms / 136.0 KiB |
| `15_crypto_combinatorics` | 470 ms / 37.7 KiB | 2159 ms / 1982.4 KiB | 963 ms / 1292.9 KiB | 942 ms / 115.3 KiB | 344 ms / 105.4 KiB | 17 ms / 226.3 KiB | 28 ms / 128.1 KiB |
| `16_runtime_dispatch` | 475 ms / 42.5 KiB | 2228 ms / 2002.7 KiB | 981 ms / 1309.3 KiB | 1057 ms / 123.7 KiB | 305 ms / 110.0 KiB | 19 ms / 270.3 KiB | 30 ms / 136.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.579 ms | 1.939 ms | 1.410 ms | 2.442 ms | 2.636 ms | 2.595 ms | 2.500 ms | 1.64x | 1.34x | 1.84x | 1.06x | 0.98x | 1.04x |
| `nbody` | `optimized` | 1.039 ms | 1.045 ms | 1.065 ms | 2.329 ms | 2.267 ms | 1.124 ms | 2.493 ms | 1.08x | 1.08x | 1.06x | 0.48x | 0.50x | 0.45x |
| `mandelbrot` | `idiomatic` | 8.045 ms | 9.481 ms | 9.438 ms | 9.444 ms | 8.870 ms | 2.538 ms | 8.445 ms | 0.32x | 0.27x | 0.27x | 0.27x | 0.29x | 0.30x |
| `mandelbrot` | `optimized` | 301.18 us | 327.60 us | 356.70 us | 1.269 ms | 576.06 us | 433.44 us | 778.06 us | 1.44x | 1.32x | 1.22x | 0.34x | 0.75x | 0.56x |
| `matmul` | `idiomatic` | 1.959 ms | 1.512 ms | 1.500 ms | 2.131 ms | 2.029 ms | 199.32 us | 191.75 us | 0.10x | 0.13x | 0.13x | 0.09x | 0.10x | 1.04x |
| `matmul` | `optimized` | 68.12 us | 73.78 us | 69.60 us | 268.94 us | 370.50 us | 67.99 us | 192.04 us | 1.00x | 0.92x | 0.98x | 0.25x | 0.18x | 0.35x |
| `spectral_norm` | `idiomatic` | 6.183 ms | 6.299 ms | 6.356 ms | 6.775 ms | 6.702 ms | 2.243 ms | 2.257 ms | 0.36x | 0.36x | 0.35x | 0.33x | 0.33x | 0.99x |
| `spectral_norm` | `optimized` | 1.519 ms | 1.518 ms | 1.518 ms | 3.303 ms | 2.258 ms | 1.586 ms | 2.253 ms | 1.04x | 1.04x | 1.04x | 0.48x | 0.70x | 0.70x |
| `raytrace_spheres` | `idiomatic` | 476.15 us | 519.62 us | 526.75 us | 908.09 us | 730.79 us | 547.72 us | 812.56 us | 1.15x | 1.05x | 1.04x | 0.60x | 0.75x | 0.67x |
| `raytrace_spheres` | `optimized` | 138.31 us | 128.04 us | 127.24 us | 569.09 us | 364.72 us | 137.89 us | 812.30 us | 1.00x | 1.08x | 1.08x | 0.24x | 0.38x | 0.17x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 694.27 us | 1.079 ms | 1.595 ms | 1.128 ms | 1.949 ms | 561.47 us | 1.293 ms | 0.81x | 0.52x | 0.35x | 0.50x | 0.29x | 0.43x |
| `sieve` | `optimized` | 138.85 us | 136.14 us | 136.89 us | 507.59 us | 339.81 us | 152.44 us | 384.54 us | 1.10x | 1.12x | 1.11x | 0.30x | 0.45x | 0.40x |
| `sha256` | `idiomatic` | 726.64 us | 720.41 us | 696.75 us | 695.01 us | 927.50 us | 751.83 us | 1.308 ms | 1.03x | 1.04x | 1.08x | 1.08x | 0.81x | 0.57x |
| `sha256` | `optimized` | 635.05 us | 733.32 us | 592.43 us | 649.57 us | 815.92 us | 679.84 us | 1.094 ms | 1.07x | 0.93x | 1.15x | 1.05x | 0.83x | 0.62x |
| `chacha20` | `idiomatic` | 1.295 ms | 1.231 ms | 1.187 ms | 1.547 ms | 3.309 ms | 1.746 ms | 2.287 ms | 1.35x | 1.42x | 1.47x | 1.13x | 0.53x | 0.76x |
| `chacha20` | `optimized` | 303.13 us | 252.67 us | 250.33 us | 543.53 us | 1.363 ms | 276.57 us | 2.285 ms | 0.91x | 1.09x | 1.10x | 0.51x | 0.20x | 0.12x |
| `fft` | `idiomatic` | 134.30 us | 130.85 us | 135.67 us | 124.74 us | 209.31 us | 132.54 us | 143.19 us | 0.99x | 1.01x | 0.98x | 1.06x | 0.63x | 0.93x |
| `fft` | `optimized` | 61.30 us | 49.41 us | 59.54 us | 90.58 us | 114.83 us | 59.45 us | 87.43 us | 0.97x | 1.20x | 1.00x | 0.66x | 0.52x | 0.68x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.11 us | 58.74 us | 67.74 us | 67.76 us | 147.11 us | 108.35 us | 105.92 us | 0.93x | 1.84x | 1.60x | 1.60x | 0.74x | 1.02x |
| `json_parse` | `optimized` | 54.00 us | 51.99 us | 50.55 us | 60.84 us | 102.24 us | 59.40 us | 105.83 us | 1.10x | 1.14x | 1.18x | 0.98x | 0.58x | 0.56x |
| `csv_parse` | `idiomatic` | 436.95 us | 481.91 us | 416.05 us | 387.83 us | 627.20 us | 366.86 us | 399.75 us | 0.84x | 0.76x | 0.88x | 0.95x | 0.58x | 0.92x |
| `csv_parse` | `optimized` | 218.23 us | 212.01 us | 264.12 us | 362.63 us | 460.93 us | 248.56 us | 396.61 us | 1.14x | 1.17x | 0.94x | 0.69x | 0.54x | 0.63x |
| `base64` | `idiomatic` | 218.75 us | 274.15 us | 215.38 us | 247.30 us | 452.32 us | 280.94 us | 299.91 us | 1.28x | 1.02x | 1.30x | 1.14x | 0.62x | 0.94x |
| `base64` | `optimized` | 196.93 us | 196.29 us | 192.15 us | 182.69 us | 356.01 us | 131.21 us | 238.86 us | 0.67x | 0.67x | 0.68x | 0.72x | 0.37x | 0.55x |
| `lz_compress` | `idiomatic` | 187.14 us | 247.95 us | 197.09 us | 266.31 us | 468.42 us | 264.38 us | 288.31 us | 1.41x | 1.07x | 1.34x | 0.99x | 0.56x | 0.92x |
| `lz_compress` | `optimized` | 167.83 us | 166.48 us | 164.99 us | 213.72 us | 362.26 us | 192.12 us | 177.71 us | 1.14x | 1.15x | 1.16x | 0.90x | 0.53x | 1.08x |
| `expr_eval` | `idiomatic` | 252.01 us | 293.77 us | 236.28 us | 328.19 us | 734.76 us | 355.23 us | 906.12 us | 1.41x | 1.21x | 1.50x | 1.08x | 0.48x | 0.39x |
| `expr_eval` | `optimized` | 196.84 us | 239.80 us | 213.31 us | 269.35 us | 416.32 us | 240.59 us | 301.97 us | 1.22x | 1.00x | 1.13x | 0.89x | 0.58x | 0.80x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.821 ms | 938.14 us | 3.833 ms | 1.337 ms | 4.904 ms | 986.57 us | 4.017 ms | 0.26x | 1.05x | 0.26x | 0.74x | 0.20x | 0.25x |
| `sort_u64` | `optimized` | 474.92 us | 487.06 us | 474.36 us | 560.71 us | 1.247 ms | 377.77 us | 633.63 us | 0.80x | 0.78x | 0.80x | 0.67x | 0.30x | 0.60x |
| `sort_u32` | `idiomatic` | 3.762 ms | 928.10 us | 3.501 ms | 1.327 ms | 4.538 ms | 940.68 us | 4.069 ms | 0.25x | 1.01x | 0.27x | 0.71x | 0.21x | 0.23x |
| `sort_u32` | `optimized` | 306.37 us | 308.50 us | 305.62 us | 365.31 us | 814.53 us | 325.52 us | 465.66 us | 1.06x | 1.06x | 1.07x | 0.89x | 0.40x | 0.70x |
| `binary_search` | `idiomatic` | 6.442 ms | 6.363 ms | 6.576 ms | 6.505 ms | 10.604 ms | 6.586 ms | 7.182 ms | 1.02x | 1.04x | 1.00x | 1.01x | 0.62x | 0.92x |
| `binary_search` | `optimized` | 1.869 ms | 1.834 ms | 1.850 ms | 2.045 ms | 2.801 ms | 1.901 ms | 1.880 ms | 1.02x | 1.04x | 1.03x | 0.93x | 0.68x | 1.01x |
| `string_search` | `idiomatic` | 2.717 ms | 3.903 ms | 2.637 ms | 4.001 ms | 5.267 ms | 1.369 ms | 1.251 ms | 0.50x | 0.35x | 0.52x | 0.34x | 0.26x | 1.09x |
| `string_search` | `optimized` | 246.34 us | 258.39 us | 249.30 us | 2.261 ms | 2.481 ms | 139.01 us | 1.249 ms | 0.56x | 0.54x | 0.56x | 0.06x | 0.06x | 0.11x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 488.19 us | 699.38 us | 848.49 us | 842.44 us | 1.108 ms | 908.12 us | 851.76 us | 1.86x | 1.30x | 1.07x | 1.08x | 0.82x | 1.07x |
| `dijkstra` | `optimized` | 362.63 us | 360.93 us | 360.75 us | 390.80 us | 923.18 us | 364.76 us | 786.96 us | 1.01x | 1.01x | 1.01x | 0.93x | 0.40x | 0.46x |
| `kruskal_mst` | `idiomatic` | 2.385 ms | 681.38 us | 2.401 ms | 936.79 us | 4.057 ms | 733.71 us | 2.593 ms | 0.31x | 1.08x | 0.31x | 0.78x | 0.18x | 0.28x |
| `kruskal_mst` | `optimized` | 204.51 us | 199.49 us | 199.53 us | 217.64 us | 727.30 us | 224.31 us | 257.45 us | 1.10x | 1.12x | 1.12x | 1.03x | 0.31x | 0.87x |
| `graph_scc_bfs` | `idiomatic` | 266.57 us | 374.27 us | 474.92 us | 396.61 us | 772.92 us | 616.38 us | 503.67 us | 2.31x | 1.65x | 1.30x | 1.55x | 0.80x | 1.22x |
| `graph_scc_bfs` | `optimized` | 106.68 us | 197.15 us | 99.17 us | 243.87 us | 425.46 us | 116.35 us | 399.30 us | 1.09x | 0.59x | 1.17x | 0.48x | 0.27x | 0.29x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.245 ms | 1.819 ms | 4.468 ms | 2.243 ms | 5.523 ms | 3.596 ms | 2.952 ms | 1.11x | 1.98x | 0.80x | 1.60x | 0.65x | 1.22x |
| `hashmap_u64` | `optimized` | 1.043 ms | 1.054 ms | 1.046 ms | 1.104 ms | 3.068 ms | 1.113 ms | 1.169 ms | 1.07x | 1.06x | 1.06x | 1.01x | 0.36x | 0.95x |
| `hashmap_str` | `idiomatic` | 374.47 us | 1.676 ms | 324.78 us | 280.19 us | 2.050 ms | 467.31 us | 741.32 us | 1.25x | 0.28x | 1.44x | 1.67x | 0.23x | 0.63x |
| `hashmap_str` | `optimized` | 164.96 us | 156.83 us | 149.52 us | 240.49 us | 339.02 us | 172.32 us | 192.62 us | 1.04x | 1.10x | 1.15x | 0.72x | 0.51x | 0.89x |
| `btree_ordered` | `stdlib` | 4.167 ms | 3.565 ms | 4.343 ms | 4.088 ms | 8.482 ms | 3.682 ms | 4.868 ms | 0.88x | 1.03x | 0.85x | 0.90x | 0.43x | 0.76x |
| `bitset_ops` | `idiomatic` | 736.16 us | 743.23 us | 2.124 ms | 2.908 ms | 4.627 ms | 539.60 us | 4.556 ms | 0.73x | 0.73x | 0.25x | 0.19x | 0.12x | 0.12x |
| `bitset_ops` | `optimized` | 563.54 us | 558.10 us | 565.14 us | 464.35 us | 598.77 us | 456.72 us | 542.49 us | 0.81x | 0.82x | 0.81x | 0.98x | 0.76x | 0.84x |
| `lru_cache` | `stdlib` | 599.11 us | 671.25 us | 2.626 ms | 904.01 us | 1.007 ms | 3.777 ms | 879.65 us | 6.30x | 5.63x | 1.44x | 4.18x | 3.75x | 4.29x |
| `fenwick_tree` | `stdlib` | 3.699 ms | 2.696 ms | 3.606 ms | 2.778 ms | 2.869 ms | 2.714 ms | 2.477 ms | 0.73x | 1.01x | 0.75x | 0.98x | 0.95x | 1.10x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 105.71 us | 351.22 us | 230.63 us | 206.52 us | 400.94 us | 129.97 us | 164.51 us | 1.23x | 0.37x | 0.56x | 0.63x | 0.32x | 0.79x |
| `lu_solve` | `optimized` | 85.64 us | 79.32 us | 69.23 us | 185.29 us | 292.81 us | 74.28 us | 115.00 us | 0.87x | 0.94x | 1.07x | 0.40x | 0.25x | 0.65x |
| `conv2d_blur` | `idiomatic` | 258.41 us | 261.11 us | 840.57 us | 558.23 us | 2.016 ms | 178.69 us | 197.65 us | 0.69x | 0.68x | 0.21x | 0.32x | 0.09x | 0.90x |
| `conv2d_blur` | `optimized` | 112.54 us | 107.72 us | 108.53 us | 186.94 us | 423.27 us | 104.14 us | 150.62 us | 0.93x | 0.97x | 0.96x | 0.56x | 0.25x | 0.69x |
| `prefix_hist` | `idiomatic` | 122.34 us | 137.13 us | 710.21 us | 138.13 us | 786.00 us | 97.45 us | 178.37 us | 0.80x | 0.71x | 0.14x | 0.71x | 0.12x | 0.55x |
| `prefix_hist` | `optimized` | 95.13 us | 95.24 us | 103.21 us | 89.84 us | 245.37 us | 157.80 us | 191.85 us | 1.66x | 1.66x | 1.53x | 1.76x | 0.64x | 0.82x |
| `monte_carlo_pi` | `idiomatic` | 3.777 ms | 3.141 ms | 3.138 ms | 3.917 ms | 8.990 ms | 1.222 ms | 4.194 ms | 0.32x | 0.39x | 0.39x | 0.31x | 0.14x | 0.29x |
| `monte_carlo_pi` | `optimized` | 1.332 ms | 1.336 ms | 1.333 ms | 2.422 ms | 2.742 ms | 1.047 ms | 4.198 ms | 0.79x | 0.78x | 0.79x | 0.43x | 0.38x | 0.25x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.759 ms | 1.774 ms | 2.042 ms | 1.789 ms | 1.989 ms | 1.763 ms | 1.773 ms | 1.00x | 0.99x | 0.86x | 0.99x | 0.89x | 0.99x |
| `crc32` | `optimized` | 317.55 us | 472.68 us | 374.40 us | 292.05 us | 413.77 us | 322.60 us | 357.86 us | 1.02x | 0.68x | 0.86x | 1.10x | 0.78x | 0.90x |
| `xxhash64` | `idiomatic` | 56.17 us | 360.91 us | 75.78 us | 196.96 us | 396.26 us | 56.35 us | 56.70 us | 1.00x | 0.16x | 0.74x | 0.29x | 0.14x | 0.99x |
| `xxhash64` | `optimized` | 56.23 us | 77.36 us | 64.48 us | 186.30 us | 95.70 us | 57.03 us | 56.78 us | 1.01x | 0.74x | 0.88x | 0.31x | 0.60x | 1.00x |
| `varint_codec` | `idiomatic` | 1.077 ms | 1.646 ms | 1.256 ms | 1.238 ms | 1.871 ms | 1.275 ms | 1.197 ms | 1.18x | 0.77x | 1.01x | 1.03x | 0.68x | 1.06x |
| `varint_codec` | `optimized` | 844.97 us | 1.074 ms | 880.28 us | 733.74 us | 1.495 ms | 902.67 us | 821.35 us | 1.07x | 0.84x | 1.03x | 1.23x | 0.60x | 1.10x |
| `utf8_count` | `idiomatic` | 158.34 us | 251.05 us | 193.02 us | 127.45 us | 454.16 us | 153.07 us | 147.46 us | 0.97x | 0.61x | 0.79x | 1.20x | 0.34x | 1.04x |
| `utf8_count` | `optimized` | 23.21 us | 31.62 us | 23.33 us | 50.99 us | 110.24 us | 24.95 us | 147.28 us | 1.07x | 0.79x | 1.07x | 0.49x | 0.23x | 0.17x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 281.24 us | 301.64 us | 309.86 us | 241.25 us | 783.10 us | 51.62 us | 305.30 us | 0.18x | 0.17x | 0.17x | 0.21x | 0.07x | 0.17x |
| `knapsack_dp` | `optimized` | 40.67 us | 43.08 us | 40.64 us | 150.80 us | 533.80 us | 43.45 us | 225.58 us | 1.07x | 1.01x | 1.07x | 0.29x | 0.08x | 0.19x |
| `edit_distance` | `idiomatic` | 552.24 us | 548.71 us | 518.70 us | 315.72 us | 432.66 us | 284.45 us | 292.64 us | 0.52x | 0.52x | 0.55x | 0.90x | 0.66x | 0.97x |
| `edit_distance` | `optimized` | 12.07 us | 11.80 us | 12.27 us | 12.04 us | 15.49 us | 13.59 us | 13.55 us | 1.13x | 1.15x | 1.11x | 1.13x | 0.88x | 1.00x |
| `nqueens_bt` | `idiomatic` | 26.593 ms | 29.129 ms | 30.584 ms | 26.956 ms | 41.419 ms | 35.273 ms | 36.667 ms | 1.33x | 1.21x | 1.15x | 1.31x | 0.85x | 0.96x |
| `nqueens_bt` | `optimized` | 1.711 ms | 1.712 ms | 2.376 ms | 1.658 ms | 1.830 ms | 1.987 ms | 2.602 ms | 1.16x | 1.16x | 0.84x | 1.20x | 1.09x | 0.76x |
| `astar_grid` | `idiomatic` | 1.484 ms | 1.047 ms | 1.816 ms | 1.367 ms | 1.845 ms | 1.510 ms | 1.673 ms | 1.02x | 1.44x | 0.83x | 1.10x | 0.82x | 0.90x |
| `astar_grid` | `optimized` | 894.70 us | 853.87 us | 965.63 us | 904.96 us | 1.911 ms | 997.62 us | 1.569 ms | 1.12x | 1.17x | 1.03x | 1.10x | 0.52x | 0.64x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.362 ms | 2.491 ms | 2.299 ms | 2.325 ms | 4.073 ms | 2.640 ms | 2.634 ms | 1.12x | 1.06x | 1.15x | 1.14x | 0.65x | 1.00x |
| `huffman_codec` | `optimized` | 391.23 us | 433.84 us | 418.33 us | 450.47 us | 592.80 us | 384.60 us | 503.04 us | 0.98x | 0.89x | 0.92x | 0.85x | 0.65x | 0.76x |
| `hex_codec` | `idiomatic` | 3.318 ms | 3.760 ms | 3.514 ms | 3.305 ms | 4.759 ms | 3.456 ms | 5.146 ms | 1.04x | 0.92x | 0.98x | 1.05x | 0.73x | 0.67x |
| `hex_codec` | `optimized` | 391.92 us | 408.00 us | 454.25 us | 432.41 us | 1.265 ms | 176.86 us | 669.14 us | 0.45x | 0.43x | 0.39x | 0.41x | 0.14x | 0.26x |
| `glob_match` | `idiomatic` | 87.382 ms | 100.302 ms | 66.177 ms | 84.963 ms | 154.948 ms | 37.825 ms | 79.331 ms | 0.43x | 0.38x | 0.57x | 0.45x | 0.24x | 0.48x |
| `glob_match` | `optimized` | 1.506 ms | 1.477 ms | 1.122 ms | 1.259 ms | 2.586 ms | 1.393 ms | 1.483 ms | 0.92x | 0.94x | 1.24x | 1.11x | 0.54x | 0.94x |
| `ip_cidr_match` | `idiomatic` | 3.067 ms | 3.311 ms | 3.374 ms | 4.915 ms | 6.485 ms | 5.302 ms | 4.713 ms | 1.73x | 1.60x | 1.57x | 1.08x | 0.82x | 1.12x |
| `ip_cidr_match` | `optimized` | 105.49 us | 194.73 us | 106.05 us | 105.11 us | 297.08 us | 220.58 us | 127.14 us | 2.09x | 1.13x | 2.08x | 2.10x | 0.74x | 1.73x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.377 ms | 1.457 ms | 3.332 ms | 1.694 ms | 4.680 ms | 1.543 ms | 3.503 ms | 0.46x | 1.06x | 0.46x | 0.91x | 0.33x | 0.44x |
| `convex_hull` | `optimized` | 209.75 us | 207.27 us | 238.89 us | 229.03 us | 300.23 us | 52.62 us | 261.32 us | 0.25x | 0.25x | 0.22x | 0.23x | 0.18x | 0.20x |
| `aabb_broadphase` | `idiomatic` | 1.557 ms | 2.248 ms | 1.794 ms | 1.885 ms | 2.519 ms | 297.04 us | 1.910 ms | 0.19x | 0.13x | 0.17x | 0.16x | 0.12x | 0.16x |
| `aabb_broadphase` | `optimized` | 17.16 us | 19.98 us | 19.51 us | 20.20 us | 27.80 us | 19.12 us | 24.95 us | 1.11x | 0.96x | 0.98x | 0.95x | 0.69x | 0.77x |
| `kdtree_nn` | `idiomatic` | 29.754 ms | 34.009 ms | 29.284 ms | 27.921 ms | 48.421 ms | 37.146 ms | 31.996 ms | 1.25x | 1.09x | 1.27x | 1.33x | 0.77x | 1.16x |
| `kdtree_nn` | `optimized` | 1.523 ms | 1.410 ms | 1.550 ms | 1.464 ms | 2.571 ms | 1.460 ms | 1.452 ms | 0.96x | 1.04x | 0.94x | 1.00x | 0.57x | 1.01x |
| `triangle_raster` | `idiomatic` | 999.08 us | 1.657 ms | 1.708 ms | 1.598 ms | 5.417 ms | 2.064 ms | 1.799 ms | 2.07x | 1.25x | 1.21x | 1.29x | 0.38x | 1.15x |
| `triangle_raster` | `optimized` | 316.77 us | 320.41 us | 305.23 us | 850.42 us | 1.264 ms | 340.92 us | 2.020 ms | 1.08x | 1.06x | 1.12x | 0.40x | 0.27x | 0.17x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.001 ms | 1.069 ms | 1.002 ms | 1.074 ms | 1.843 ms | 1.155 ms | 1.159 ms | 1.15x | 1.08x | 1.15x | 1.08x | 0.63x | 1.00x |
| `bigint_mul` | `optimized` | 352.33 us | 349.40 us | 313.96 us | 517.28 us | 987.14 us | 299.08 us | 767.21 us | 0.85x | 0.86x | 0.95x | 0.58x | 0.30x | 0.39x |
| `game_of_life` | `idiomatic` | 13.319 ms | 26.581 ms | 17.590 ms | 13.218 ms | 24.153 ms | 14.554 ms | 18.398 ms | 1.09x | 0.55x | 0.83x | 1.10x | 0.60x | 0.79x |
| `game_of_life` | `optimized` | 99.51 us | 94.19 us | 95.52 us | 441.32 us | 356.33 us | 55.40 us | 362.37 us | 0.56x | 0.59x | 0.58x | 0.13x | 0.16x | 0.15x |
| `sparse_spmv` | `idiomatic` | 1.717 ms | 2.787 ms | 1.890 ms | 3.528 ms | 6.256 ms | 2.721 ms | 2.560 ms | 1.58x | 0.98x | 1.44x | 0.77x | 0.43x | 1.06x |
| `sparse_spmv` | `optimized` | 556.52 us | 557.31 us | 542.41 us | 1.205 ms | 2.764 ms | 579.83 us | 1.091 ms | 1.04x | 1.04x | 1.07x | 0.48x | 0.21x | 0.53x |
| `bloom_filter` | `idiomatic` | 1.248 ms | 1.300 ms | 1.207 ms | 1.331 ms | 2.374 ms | 675.39 us | 1.609 ms | 0.54x | 0.52x | 0.56x | 0.51x | 0.28x | 0.42x |
| `bloom_filter` | `optimized` | 560.60 us | 560.44 us | 676.17 us | 719.92 us | 888.77 us | 645.51 us | 845.90 us | 1.15x | 1.15x | 0.95x | 0.90x | 0.73x | 0.76x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 826.26 us | 792.89 us | 996.33 us | 794.58 us | 1.649 ms | 1.058 ms | 1.113 ms | 1.28x | 1.33x | 1.06x | 1.33x | 0.64x | 0.95x |
| `aho_corasick` | `optimized` | 330.82 us | 331.51 us | 311.86 us | 325.64 us | 644.77 us | 354.31 us | 341.79 us | 1.07x | 1.07x | 1.14x | 1.09x | 0.55x | 1.04x |
| `suffix_array` | `idiomatic` | 530.19 us | 637.54 us | 650.26 us | 599.77 us | 1.131 ms | 760.95 us | 873.18 us | 1.44x | 1.19x | 1.17x | 1.27x | 0.67x | 0.87x |
| `suffix_array` | `optimized` | 414.62 us | 410.11 us | 415.67 us | 434.86 us | 1.031 ms | 524.68 us | 540.56 us | 1.27x | 1.28x | 1.26x | 1.21x | 0.51x | 0.97x |
| `regex_nfa` | `idiomatic` | 3.298 ms | 4.034 ms | 2.404 ms | 2.865 ms | 6.798 ms | 6.730 ms | 3.419 ms | 2.04x | 1.67x | 2.80x | 2.35x | 0.99x | 1.97x |
| `regex_nfa` | `optimized` | 507.42 us | 507.11 us | 495.17 us | 456.57 us | 596.79 us | 503.11 us | 499.87 us | 0.99x | 0.99x | 1.02x | 1.10x | 0.84x | 1.01x |
| `sat_dpll` | `idiomatic` | 5.746 ms | 5.621 ms | 5.784 ms | 5.393 ms | 8.878 ms | 6.081 ms | 5.897 ms | 1.06x | 1.08x | 1.05x | 1.13x | 0.68x | 1.03x |
| `sat_dpll` | `optimized` | 1.007 ms | 993.57 us | 947.26 us | 1.050 ms | 1.592 ms | 1.215 ms | 1.128 ms | 1.21x | 1.22x | 1.28x | 1.16x | 0.76x | 1.08x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 576.91 us | 651.80 us | 644.73 us | 996.38 us | 2.115 ms | 1.447 ms | 1.358 ms | 2.51x | 2.22x | 2.24x | 1.45x | 0.68x | 1.07x |
| `bilateral_grid` | `optimized` | 401.70 us | 423.15 us | 707.79 us | 673.66 us | 1.589 ms | 748.35 us | 961.61 us | 1.86x | 1.77x | 1.06x | 1.11x | 0.47x | 0.78x |
| `camera_pipe` | `idiomatic` | 2.057 ms | 1.487 ms | 1.982 ms | 1.935 ms | 5.880 ms | 5.031 ms | 6.431 ms | 2.45x | 3.38x | 2.54x | 2.60x | 0.86x | 0.78x |
| `camera_pipe` | `optimized` | 873.81 us | 869.05 us | 1.660 ms | 1.647 ms | 5.077 ms | 3.792 ms | 5.016 ms | 4.34x | 4.36x | 2.28x | 2.30x | 0.75x | 0.76x |
| `nl_means` | `idiomatic` | 715.11 us | 1.885 ms | 2.212 ms | 2.374 ms | 5.291 ms | 5.173 ms | 9.807 ms | 7.23x | 2.74x | 2.34x | 2.18x | 0.98x | 0.53x |
| `nl_means` | `optimized` | 563.51 us | 554.91 us | 561.86 us | 1.424 ms | 1.595 ms | 704.35 us | 2.508 ms | 1.25x | 1.27x | 1.25x | 0.49x | 0.44x | 0.28x |
| `jacobi_2d` | `idiomatic` | 1.210 ms | 1.274 ms | 2.550 ms | 2.388 ms | 4.829 ms | 1.070 ms | 4.229 ms | 0.88x | 0.84x | 0.42x | 0.45x | 0.22x | 0.25x |
| `jacobi_2d` | `optimized` | 914.50 us | 907.39 us | 891.86 us | 2.354 ms | 3.253 ms | 1.027 ms | 1.006 ms | 1.12x | 1.13x | 1.15x | 0.44x | 0.32x | 1.02x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 295.55 us | 452.66 us | 325.53 us | 540.31 us | 1.208 ms | 690.57 us | 868.81 us | 2.34x | 1.53x | 2.12x | 1.28x | 0.57x | 0.79x |
| `blake3` | `optimized` | 73.36 us | 100.17 us | 68.06 us | 294.27 us | 1.130 ms | 119.15 us | 486.37 us | 1.62x | 1.19x | 1.75x | 0.40x | 0.11x | 0.24x |
| `bedcov` | `idiomatic` | 4.829 ms | 6.075 ms | 4.285 ms | 3.891 ms | 5.647 ms | 6.830 ms | 6.587 ms | 1.41x | 1.12x | 1.59x | 1.76x | 1.21x | 1.04x |
| `bedcov` | `optimized` | 4.501 ms | 4.161 ms | 3.458 ms | 3.108 ms | 5.468 ms | 4.012 ms | 4.705 ms | 0.89x | 0.96x | 1.16x | 1.29x | 0.73x | 0.85x |
| `gorilla` | `idiomatic` | 1.847 ms | 1.608 ms | 1.498 ms | 984.69 us | 2.569 ms | 1.470 ms | 1.946 ms | 0.80x | 0.91x | 0.98x | 1.49x | 0.57x | 0.76x |
| `gorilla` | `optimized` | 1.109 ms | 962.52 us | 787.27 us | 884.55 us | 1.915 ms | 989.63 us | 1.407 ms | 0.89x | 1.03x | 1.26x | 1.12x | 0.52x | 0.70x |
| `fannkuch_redux` | `idiomatic` | 1.725 ms | 1.256 ms | 1.502 ms | 1.271 ms | 1.744 ms | 1.340 ms | 1.317 ms | 0.78x | 1.07x | 0.89x | 1.05x | 0.77x | 1.02x |
| `fannkuch_redux` | `optimized` | 1.065 ms | 868.37 us | 795.16 us | 826.05 us | 856.04 us | 883.90 us | 829.16 us | 0.83x | 1.02x | 1.11x | 1.07x | 1.03x | 1.07x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 771.04 us | 1.239 ms | 811.77 us | 863.24 us | 5.358 ms | 8.317 ms | 2.589 ms | 10.79x | 6.71x | 10.25x | 9.63x | 1.55x | 3.21x |
| `richards` | `optimized` | 700.02 us | 634.44 us | 584.88 us | 730.17 us | 1.230 ms | 1.207 ms | 1.129 ms | 1.72x | 1.90x | 2.06x | 1.65x | 0.98x | 1.07x |
| `havlak` | `idiomatic` | 799.01 us | 1.045 ms | 1.004 ms | 360.37 us | 1.403 ms | 1.265 ms | 1.247 ms | 1.58x | 1.21x | 1.26x | 3.51x | 0.90x | 1.01x |
| `havlak` | `optimized` | 370.31 us | 342.44 us | 387.78 us | 373.98 us | 1.191 ms | 552.69 us | 495.08 us | 1.49x | 1.61x | 1.43x | 1.48x | 0.46x | 1.12x |
| `conjugate_gradient` | `idiomatic` | 1.356 ms | 1.732 ms | 1.520 ms | 2.173 ms | 3.349 ms | 1.736 ms | 1.839 ms | 1.28x | 1.00x | 1.14x | 0.80x | 0.52x | 0.94x |
| `conjugate_gradient` | `optimized` | 955.75 us | 924.93 us | 930.28 us | 1.266 ms | 3.078 ms | 1.293 ms | 1.454 ms | 1.35x | 1.40x | 1.39x | 1.02x | 0.42x | 0.89x |
| `factor_rho` | `idiomatic` | 2.952 ms | 2.990 ms | 2.958 ms | 3.329 ms | 3.068 ms | 3.302 ms | 3.359 ms | 1.12x | 1.10x | 1.12x | 0.99x | 1.08x | 0.98x |
| `factor_rho` | `optimized` | 1.082 ms | 1.104 ms | 1.083 ms | 1.536 ms | 1.457 ms | 1.099 ms | 1.169 ms | 1.02x | 1.00x | 1.01x | 0.72x | 0.75x | 0.94x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, dew, dew_cc).
