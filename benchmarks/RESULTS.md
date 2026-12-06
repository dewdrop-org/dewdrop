# Dewdrop vs C vs Rust vs Zig vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 0.9055× | 36 |
| Rust | 99 | 0.8703× | 35 |
| Zig | 99 | 0.8247× | 40 |
| Upstream Goose | 99 | 0.7058× | 60 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.04x | 1.10x | 1.28x | 0.91x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.05x | 1.19x | 1.07x | 0.72x |
| Best-Case Optimized | 48 | 1.00x | 1.03x | 1.00x | 1.55x | 1.16x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.80x | 0.73x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.11x | 1.37x | 1.11x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 0.96x | 1.11x | 1.16x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 1.02x | 1.17x | 0.71x |
| Graph Algorithms | 6 | 1.00x | 1.00x | 1.21x | 1.18x | 1.36x |
| Standard Library & Data Structures | 9 | 1.00x | 1.05x | 1.33x | 1.12x | 0.96x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.11x | 1.49x | 1.50x | 0.86x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.27x | 1.00x | 1.40x | 1.01x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.99x | 1.04x | 1.04x | 0.87x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.06x | 0.98x | 1.11x | 0.76x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.12x | 1.14x | 0.80x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.18x | 1.05x | 1.61x | 0.84x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 362 ms / 41.2 KiB | 1962 ms / 1998.6 KiB | 717 ms / 1219.0 KiB | 506 ms / 111.6 KiB | 562 ms / 333.5 KiB |
| `02_int_crypto` | 426 ms / 33.3 KiB | 1854 ms / 1971.8 KiB | 658 ms / 1191.0 KiB | 475 ms / 99.4 KiB | 563 ms / 312.8 KiB |
| `03_parsing_codecs` | 385 ms / 33.7 KiB | 1933 ms / 1990.5 KiB | 1285 ms / 1424.9 KiB | 577 ms / 99.6 KiB | 566 ms / 334.1 KiB |
| `04_sorting_search` | 338 ms / 29.6 KiB | 1867 ms / 1983.3 KiB | 859 ms / 1214.9 KiB | 456 ms / 91.9 KiB | 654 ms / 451.2 KiB |
| `05_graphs` | 189 ms / 33.3 KiB | 1731 ms / 1969.3 KiB | 703 ms / 1231.2 KiB | 544 ms / 95.1 KiB | 623 ms / 384.4 KiB |
| `06_stdlib_collections` | 391 ms / 33.7 KiB | 2058 ms / 2002.1 KiB | 926 ms / 1268.0 KiB | 589 ms / 103.6 KiB | 562 ms / 304.2 KiB |
| `07_numerical_linalg` | 354 ms / 33.7 KiB | 1801 ms / 1977.1 KiB | 599 ms / 1168.6 KiB | 367 ms / 95.5 KiB | 554 ms / 309.3 KiB |
| `08_codecs_hashing` | 304 ms / 25.2 KiB | 1774 ms / 1972.7 KiB | 528 ms / 1136.3 KiB | 353 ms / 87.2 KiB | 563 ms / 301.9 KiB |
| `09_dp_search` | 327 ms / 33.6 KiB | 1763 ms / 1978.0 KiB | 602 ms / 1157.4 KiB | 374 ms / 91.3 KiB | 566 ms / 305.9 KiB |
| `10_text_encoding` | 255 ms / 38.4 KiB | 1854 ms / 1983.9 KiB | 750 ms / 1194.3 KiB | 577 ms / 108.0 KiB | 575 ms / 330.6 KiB |
| `11_geometry_spatial` | 361 ms / 38.2 KiB | 1843 ms / 1987.2 KiB | 9320 ms / 4138.5 KiB | 624 ms / 103.5 KiB | 625 ms / 409.9 KiB |
| `12_math_sim` | 432 ms / 38.0 KiB | 1864 ms / 1980.6 KiB | 695 ms / 1187.2 KiB | 380 ms / 99.3 KiB | 571 ms / 315.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.533 ms | 1.885 ms | 1.373 ms | 2.323 ms | 2.256 ms | 1.47x | 1.20x | 1.64x | 0.97x |
| `nbody` | `optimized` | 994.99 us | 1.005 ms | 1.026 ms | 2.181 ms | 1.233 ms | 1.24x | 1.23x | 1.20x | 0.57x |
| `mandelbrot` | `idiomatic` | 7.728 ms | 9.074 ms | 9.079 ms | 8.613 ms | 2.331 ms | 0.30x | 0.26x | 0.26x | 0.27x |
| `mandelbrot` | `optimized` | 290.36 us | 315.61 us | 344.38 us | 930.56 us | 374.82 us | 1.29x | 1.19x | 1.09x | 0.40x |
| `matmul` | `idiomatic` | 1.459 ms | 1.435 ms | 1.452 ms | 1.498 ms | 185.76 us | 0.13x | 0.13x | 0.13x | 0.12x |
| `matmul` | `optimized` | 66.19 us | 71.49 us | 68.49 us | 263.46 us | 72.56 us | 1.10x | 1.02x | 1.06x | 0.28x |
| `spectral_norm` | `idiomatic` | 5.981 ms | 6.073 ms | 6.176 ms | 6.413 ms | 1.861 ms | 0.31x | 0.31x | 0.30x | 0.29x |
| `spectral_norm` | `optimized` | 1.462 ms | 1.463 ms | 1.462 ms | 3.143 ms | 1.525 ms | 1.04x | 1.04x | 1.04x | 0.49x |
| `raytrace_spheres` | `idiomatic` | 458.81 us | 500.68 us | 507.87 us | 607.17 us | 528.51 us | 1.15x | 1.06x | 1.04x | 0.87x |
| `raytrace_spheres` | `optimized` | 134.66 us | 125.43 us | 122.60 us | 330.28 us | 152.47 us | 1.13x | 1.22x | 1.24x | 0.46x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 677.20 us | 733.88 us | 1.540 ms | 1.026 ms | 535.09 us | 0.79x | 0.73x | 0.35x | 0.52x |
| `sieve` | `optimized` | 134.11 us | 130.46 us | 132.89 us | 256.79 us | 159.69 us | 1.19x | 1.22x | 1.20x | 0.62x |
| `sha256` | `idiomatic` | 694.50 us | 698.34 us | 675.28 us | 645.62 us | 821.77 us | 1.18x | 1.18x | 1.22x | 1.27x |
| `sha256` | `optimized` | 606.53 us | 622.18 us | 575.32 us | 623.72 us | 724.95 us | 1.20x | 1.17x | 1.26x | 1.16x |
| `chacha20` | `idiomatic` | 1.201 ms | 1.182 ms | 1.148 ms | 1.483 ms | 1.388 ms | 1.16x | 1.17x | 1.21x | 0.94x |
| `chacha20` | `optimized` | 243.41 us | 244.52 us | 244.87 us | 521.36 us | 251.58 us | 1.03x | 1.03x | 1.03x | 0.48x |
| `fft` | `idiomatic` | 122.91 us | 128.01 us | 128.78 us | 121.78 us | 137.15 us | 1.12x | 1.07x | 1.06x | 1.13x |
| `fft` | `optimized` | 51.76 us | 49.26 us | 55.27 us | 88.76 us | 66.61 us | 1.29x | 1.35x | 1.21x | 0.75x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 113.86 us | 83.76 us | 65.63 us | 60.26 us | 78.80 us | 0.69x | 0.94x | 1.20x | 1.31x |
| `json_parse` | `optimized` | 52.83 us | 51.50 us | 49.38 us | 58.60 us | 64.43 us | 1.22x | 1.25x | 1.30x | 1.10x |
| `csv_parse` | `idiomatic` | 424.11 us | 477.42 us | 433.27 us | 378.51 us | 492.74 us | 1.16x | 1.03x | 1.14x | 1.30x |
| `csv_parse` | `optimized` | 211.79 us | 206.30 us | 256.73 us | 357.20 us | 284.77 us | 1.34x | 1.38x | 1.11x | 0.80x |
| `base64` | `idiomatic` | 213.06 us | 267.12 us | 208.84 us | 240.81 us | 139.59 us | 0.66x | 0.52x | 0.67x | 0.58x |
| `base64` | `optimized` | 190.80 us | 194.76 us | 186.06 us | 176.86 us | 197.97 us | 1.04x | 1.02x | 1.06x | 1.12x |
| `lz_compress` | `idiomatic` | 183.51 us | 245.58 us | 187.09 us | 258.50 us | 277.76 us | 1.51x | 1.13x | 1.48x | 1.07x |
| `lz_compress` | `optimized` | 162.03 us | 163.08 us | 158.95 us | 208.75 us | 195.54 us | 1.21x | 1.20x | 1.23x | 0.94x |
| `expr_eval` | `idiomatic` | 245.78 us | 233.97 us | 234.05 us | 323.71 us | 414.30 us | 1.69x | 1.77x | 1.77x | 1.28x |
| `expr_eval` | `optimized` | 191.73 us | 260.72 us | 208.65 us | 244.07 us | 296.27 us | 1.55x | 1.14x | 1.42x | 1.21x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.707 ms | 921.11 us | 3.742 ms | 1.310 ms | 936.16 us | 0.25x | 1.02x | 0.25x | 0.71x |
| `sort_u64` | `optimized` | 460.45 us | 484.38 us | 465.25 us | 552.57 us | 455.65 us | 0.99x | 0.94x | 0.98x | 0.82x |
| `sort_u32` | `idiomatic` | 3.665 ms | 922.39 us | 3.412 ms | 1.293 ms | 911.34 us | 0.25x | 0.99x | 0.27x | 0.70x |
| `sort_u32` | `optimized` | 302.26 us | 300.17 us | 302.77 us | 360.19 us | 367.25 us | 1.21x | 1.22x | 1.21x | 1.02x |
| `binary_search` | `idiomatic` | 5.954 ms | 6.233 ms | 6.394 ms | 6.471 ms | 7.076 ms | 1.19x | 1.14x | 1.11x | 1.09x |
| `binary_search` | `optimized` | 1.588 ms | 1.742 ms | 1.799 ms | 2.022 ms | 2.045 ms | 1.29x | 1.17x | 1.14x | 1.01x |
| `string_search` | `idiomatic` | 2.649 ms | 2.991 ms | 2.570 ms | 4.011 ms | 1.203 ms | 0.45x | 0.40x | 0.47x | 0.30x |
| `string_search` | `optimized` | 242.48 us | 258.13 us | 249.27 us | 2.265 ms | 301.83 us | 1.24x | 1.17x | 1.21x | 0.13x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 483.56 us | 709.03 us | 826.92 us | 811.19 us | 994.56 us | 2.06x | 1.40x | 1.20x | 1.23x |
| `dijkstra` | `optimized` | 348.03 us | 348.34 us | 355.08 us | 381.26 us | 436.16 us | 1.25x | 1.25x | 1.23x | 1.14x |
| `kruskal_mst` | `idiomatic` | 2.312 ms | 663.45 us | 2.344 ms | 917.68 us | 748.83 us | 0.32x | 1.13x | 0.32x | 0.82x |
| `kruskal_mst` | `optimized` | 190.82 us | 192.39 us | 199.34 us | 212.63 us | 253.17 us | 1.33x | 1.32x | 1.27x | 1.19x |
| `graph_scc_bfs` | `idiomatic` | 250.37 us | 349.85 us | 466.17 us | 388.51 us | 634.29 us | 2.53x | 1.81x | 1.36x | 1.63x |
| `graph_scc_bfs` | `optimized` | 104.41 us | 180.61 us | 96.81 us | 222.42 us | 234.63 us | 2.25x | 1.30x | 2.42x | 1.05x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.223 ms | 1.785 ms | 4.350 ms | 2.195 ms | 2.340 ms | 0.73x | 1.31x | 0.54x | 1.07x |
| `hashmap_u64` | `optimized` | 1.026 ms | 1.023 ms | 986.64 us | 1.080 ms | 1.187 ms | 1.16x | 1.16x | 1.20x | 1.10x |
| `hashmap_str` | `idiomatic` | 359.72 us | 1.643 ms | 316.51 us | 267.72 us | 494.69 us | 1.38x | 0.30x | 1.56x | 1.85x |
| `hashmap_str` | `optimized` | 170.33 us | 151.96 us | 145.76 us | 234.59 us | 173.05 us | 1.02x | 1.14x | 1.19x | 0.74x |
| `btree_ordered` | `stdlib` | 4.069 ms | 3.477 ms | 4.230 ms | 3.974 ms | 3.596 ms | 0.88x | 1.03x | 0.85x | 0.90x |
| `bitset_ops` | `idiomatic` | 724.95 us | 728.03 us | 2.076 ms | 2.896 ms | 562.79 us | 0.78x | 0.77x | 0.27x | 0.19x |
| `bitset_ops` | `optimized` | 548.39 us | 546.94 us | 548.17 us | 454.78 us | 525.21 us | 0.96x | 0.96x | 0.96x | 1.15x |
| `lru_cache` | `stdlib` | 588.58 us | 668.54 us | 2.554 ms | 881.32 us | 799.00 us | 1.36x | 1.20x | 0.31x | 0.91x |
| `fenwick_tree` | `stdlib` | 3.506 ms | 2.569 ms | 3.615 ms | 2.677 ms | 2.430 ms | 0.69x | 0.95x | 0.67x | 0.91x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.92 us | 347.82 us | 230.14 us | 205.31 us | 127.06 us | 1.19x | 0.37x | 0.55x | 0.62x |
| `lu_solve` | `optimized` | 85.33 us | 78.73 us | 69.02 us | 184.79 us | 84.67 us | 0.99x | 1.08x | 1.23x | 0.46x |
| `conv2d_blur` | `idiomatic` | 263.71 us | 257.15 us | 826.85 us | 551.48 us | 203.23 us | 0.77x | 0.79x | 0.25x | 0.37x |
| `conv2d_blur` | `optimized` | 112.36 us | 102.01 us | 107.15 us | 182.30 us | 108.74 us | 0.97x | 1.07x | 1.01x | 0.60x |
| `prefix_hist` | `idiomatic` | 126.32 us | 142.85 us | 690.51 us | 134.76 us | 139.08 us | 1.10x | 0.97x | 0.20x | 1.03x |
| `prefix_hist` | `optimized` | 95.92 us | 94.79 us | 103.33 us | 89.23 us | 117.68 us | 1.23x | 1.24x | 1.14x | 1.32x |
| `monte_carlo_pi` | `idiomatic` | 3.717 ms | 3.059 ms | 3.056 ms | 3.805 ms | 1.254 ms | 0.34x | 0.41x | 0.41x | 0.33x |
| `monte_carlo_pi` | `optimized` | 1.342 ms | 1.292 ms | 1.322 ms | 2.356 ms | 1.025 ms | 0.76x | 0.79x | 0.78x | 0.43x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.697 ms | 1.694 ms | 1.745 ms | 1.706 ms | 1.703 ms | 1.00x | 1.01x | 0.98x | 1.00x |
| `crc32` | `optimized` | 309.79 us | 476.02 us | 319.23 us | 286.05 us | 314.92 us | 1.02x | 0.66x | 0.99x | 1.10x |
| `xxhash64` | `idiomatic` | 55.32 us | 227.59 us | 55.82 us | 192.06 us | 55.92 us | 1.01x | 0.25x | 1.00x | 0.29x |
| `xxhash64` | `optimized` | 55.18 us | 55.15 us | 56.74 us | 181.66 us | 55.19 us | 1.00x | 1.00x | 0.97x | 0.30x |
| `varint_codec` | `idiomatic` | 1.054 ms | 1.203 ms | 1.092 ms | 1.189 ms | 1.318 ms | 1.25x | 1.10x | 1.21x | 1.11x |
| `varint_codec` | `optimized` | 1.079 ms | 826.45 us | 835.21 us | 715.21 us | 868.34 us | 0.80x | 1.05x | 1.04x | 1.21x |
| `utf8_count` | `idiomatic` | 157.44 us | 185.12 us | 182.66 us | 125.95 us | 120.44 us | 0.76x | 0.65x | 0.66x | 0.96x |
| `utf8_count` | `optimized` | 22.59 us | 23.42 us | 22.61 us | 53.13 us | 30.70 us | 1.36x | 1.31x | 1.36x | 0.58x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 276.91 us | 324.69 us | 312.70 us | 226.21 us | 50.79 us | 0.18x | 0.16x | 0.16x | 0.22x |
| `knapsack_dp` | `optimized` | 41.14 us | 40.48 us | 40.89 us | 147.60 us | 45.16 us | 1.10x | 1.12x | 1.10x | 0.31x |
| `edit_distance` | `idiomatic` | 536.03 us | 539.40 us | 519.14 us | 279.13 us | 327.66 us | 0.61x | 0.61x | 0.63x | 1.17x |
| `edit_distance` | `optimized` | 11.74 us | 11.78 us | 12.18 us | 11.76 us | 13.37 us | 1.14x | 1.14x | 1.10x | 1.14x |
| `nqueens_bt` | `idiomatic` | 26.179 ms | 27.667 ms | 26.989 ms | 26.266 ms | 32.299 ms | 1.23x | 1.17x | 1.20x | 1.23x |
| `nqueens_bt` | `optimized` | 1.668 ms | 1.730 ms | 1.847 ms | 1.618 ms | 2.657 ms | 1.59x | 1.54x | 1.44x | 1.64x |
| `astar_grid` | `idiomatic` | 1.444 ms | 1.066 ms | 1.599 ms | 1.340 ms | 1.391 ms | 0.96x | 1.31x | 0.87x | 1.04x |
| `astar_grid` | `optimized` | 872.69 us | 855.88 us | 815.52 us | 892.06 us | 1.081 ms | 1.24x | 1.26x | 1.33x | 1.21x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.301 ms | 2.404 ms | 2.251 ms | 2.268 ms | 2.593 ms | 1.13x | 1.08x | 1.15x | 1.14x |
| `huffman_codec` | `optimized` | 365.39 us | 415.59 us | 398.65 us | 435.09 us | 390.52 us | 1.07x | 0.94x | 0.98x | 0.90x |
| `hex_codec` | `idiomatic` | 3.217 ms | 3.670 ms | 3.308 ms | 3.219 ms | 494.32 us | 0.15x | 0.13x | 0.15x | 0.15x |
| `hex_codec` | `optimized` | 387.69 us | 403.73 us | 447.61 us | 424.90 us | 188.75 us | 0.49x | 0.47x | 0.42x | 0.44x |
| `glob_match` | `idiomatic` | 84.919 ms | 81.045 ms | 64.937 ms | 83.493 ms | 49.662 ms | 0.58x | 0.61x | 0.76x | 0.59x |
| `glob_match` | `optimized` | 1.459 ms | 1.186 ms | 1.098 ms | 1.250 ms | 1.914 ms | 1.31x | 1.61x | 1.74x | 1.53x |
| `ip_cidr_match` | `idiomatic` | 2.986 ms | 3.282 ms | 3.283 ms | 4.759 ms | 3.670 ms | 1.23x | 1.12x | 1.12x | 0.77x |
| `ip_cidr_match` | `optimized` | 80.18 us | 109.19 us | 85.83 us | 105.64 us | 100.59 us | 1.25x | 0.92x | 1.17x | 0.95x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.290 ms | 1.417 ms | 3.241 ms | 1.665 ms | 1.542 ms | 0.47x | 1.09x | 0.48x | 0.93x |
| `convex_hull` | `optimized` | 205.28 us | 201.65 us | 233.69 us | 223.41 us | 314.94 us | 1.53x | 1.56x | 1.35x | 1.41x |
| `aabb_broadphase` | `idiomatic` | 1.515 ms | 2.183 ms | 1.776 ms | 1.820 ms | 242.05 us | 0.16x | 0.11x | 0.14x | 0.13x |
| `aabb_broadphase` | `optimized` | 16.76 us | 18.97 us | 19.00 us | 19.57 us | 21.57 us | 1.29x | 1.14x | 1.14x | 1.10x |
| `kdtree_nn` | `idiomatic` | 29.165 ms | 33.172 ms | 28.690 ms | 27.318 ms | 37.349 ms | 1.28x | 1.13x | 1.30x | 1.37x |
| `kdtree_nn` | `optimized` | 1.485 ms | 1.423 ms | 1.508 ms | 1.420 ms | 1.543 ms | 1.04x | 1.08x | 1.02x | 1.09x |
| `triangle_raster` | `idiomatic` | 978.75 us | 1.580 ms | 1.670 ms | 1.551 ms | 590.88 us | 0.60x | 0.37x | 0.35x | 0.38x |
| `triangle_raster` | `optimized` | 316.36 us | 311.91 us | 305.33 us | 838.67 us | 428.94 us | 1.36x | 1.38x | 1.40x | 0.51x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 987.91 us | 1.057 ms | 987.54 us | 1.058 ms | 935.03 us | 0.95x | 0.89x | 0.95x | 0.88x |
| `bigint_mul` | `optimized` | 348.01 us | 348.17 us | 308.69 us | 507.59 us | 287.02 us | 0.82x | 0.82x | 0.93x | 0.57x |
| `game_of_life` | `idiomatic` | 13.125 ms | 25.831 ms | 17.306 ms | 13.041 ms | 2.042 ms | 0.16x | 0.08x | 0.12x | 0.16x |
| `game_of_life` | `optimized` | 96.77 us | 92.86 us | 92.92 us | 431.55 us | 122.58 us | 1.27x | 1.32x | 1.32x | 0.28x |
| `sparse_spmv` | `idiomatic` | 1.624 ms | 2.917 ms | 1.868 ms | 3.542 ms | 2.529 ms | 1.56x | 0.87x | 1.35x | 0.71x |
| `sparse_spmv` | `optimized` | 538.22 us | 559.00 us | 537.27 us | 1.190 ms | 862.28 us | 1.60x | 1.54x | 1.60x | 0.72x |
| `bloom_filter` | `idiomatic` | 1.219 ms | 1.193 ms | 1.180 ms | 1.297 ms | 657.24 us | 0.54x | 0.55x | 0.56x | 0.51x |
| `bloom_filter` | `optimized` | 553.71 us | 548.31 us | 661.54 us | 702.85 us | 633.40 us | 1.14x | 1.16x | 0.96x | 0.90x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
