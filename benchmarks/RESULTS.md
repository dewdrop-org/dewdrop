# Dewdrop vs C vs Rust vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=native -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=native -C lto=fat -C codegen-units=1`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.3726× | 16 |
| Rust | 75 | 1.4436× | 13 |
| Upstream Goose | 75 | 1.1187× | 28 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.23x | 1.37x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.91x | 1.01x | 1.60x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.52x | 1.16x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.05x | 1.62x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.34x | 1.59x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.29x | 1.84x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.98x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.86x | 1.23x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.39x | 1.70x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.00x | 1.69x | 1.64x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.37x | 1.25x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.92x | 1.04x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 433 ms / 48.7 KiB | 1958 ms / 1993.8 KiB | 470 ms / 94.9 KiB | 545 ms / 312.3 KiB |
| `02_int_crypto` | 459 ms / 32.6 KiB | 1838 ms / 1967.3 KiB | 463 ms / 94.7 KiB | 559 ms / 293.9 KiB |
| `03_parsing_codecs` | 378 ms / 33.0 KiB | 1900 ms / 1983.0 KiB | 650 ms / 99.0 KiB | 546 ms / 307.2 KiB |
| `04_sorting_search` | 391 ms / 41.0 KiB | 1908 ms / 1994.2 KiB | 474 ms / 91.2 KiB | 542 ms / 292.7 KiB |
| `05_graphs` | 200 ms / 33.2 KiB | 1749 ms / 1969.8 KiB | 427 ms / 90.6 KiB | 548 ms / 295.7 KiB |
| `06_stdlib_collections` | 441 ms / 41.2 KiB | 2088 ms / 2023.5 KiB | 622 ms / 99.0 KiB | 541 ms / 286.7 KiB |
| `07_numerical_linalg` | 474 ms / 49.0 KiB | 1861 ms / 1991.4 KiB | 361 ms / 86.7 KiB | 543 ms / 290.3 KiB |
| `08_codecs_hashing` | 177 ms / 24.7 KiB | 1721 ms / 1966.3 KiB | 325 ms / 86.5 KiB | 539 ms / 285.5 KiB |
| `09_dp_search` | 228 ms / 36.8 KiB | 1783 ms / 1975.4 KiB | 374 ms / 86.5 KiB | 540 ms / 288.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.302 ms | 1.717 ms | 2.256 ms | 3.689 ms | 2.83x | 2.15x | 1.64x |
| `nbody` | `optimized` | 1.959 ms | 2.233 ms | 2.286 ms | 3.104 ms | 1.58x | 1.39x | 1.36x |
| `mandelbrot` | `idiomatic` | 8.700 ms | 8.392 ms | 8.464 ms | 7.956 ms | 0.91x | 0.95x | 0.94x |
| `mandelbrot` | `optimized` | 573.95 us | 613.79 us | 1.323 ms | 361.64 us | 0.63x | 0.59x | 0.27x |
| `matmul` | `idiomatic` | 1.397 ms | 1.425 ms | 1.462 ms | 1.642 ms | 1.18x | 1.15x | 1.12x |
| `matmul` | `optimized` | 95.40 us | 137.76 us | 509.53 us | 113.92 us | 1.19x | 0.83x | 0.22x |
| `spectral_norm` | `idiomatic` | 5.997 ms | 3.879 ms | 6.515 ms | 6.420 ms | 1.07x | 1.65x | 0.99x |
| `spectral_norm` | `optimized` | 1.832 ms | 1.806 ms | 6.232 ms | 1.447 ms | 0.79x | 0.80x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 491.98 us | 505.53 us | 583.97 us | 796.24 us | 1.62x | 1.58x | 1.36x |
| `raytrace_spheres` | `optimized` | 366.77 us | 407.65 us | 419.66 us | 558.01 us | 1.52x | 1.37x | 1.33x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 621.76 us | 646.42 us | 997.27 us | 1.652 ms | 2.66x | 2.55x | 1.66x |
| `sieve` | `optimized` | 437.17 us | 454.15 us | 494.77 us | 494.30 us | 1.13x | 1.09x | 1.00x |
| `sha256` | `idiomatic` | 623.89 us | 714.72 us | 622.18 us | 1.105 ms | 1.77x | 1.55x | 1.78x |
| `sha256` | `optimized` | 595.90 us | 626.11 us | 623.75 us | 882.00 us | 1.48x | 1.41x | 1.41x |
| `chacha20` | `idiomatic` | 1.169 ms | 1.231 ms | 1.440 ms | 2.378 ms | 2.03x | 1.93x | 1.65x |
| `chacha20` | `optimized` | 171.88 us | 174.63 us | 501.00 us | 328.19 us | 1.91x | 1.88x | 0.66x |
| `fft` | `idiomatic` | 116.70 us | 124.24 us | 138.10 us | 167.52 us | 1.44x | 1.35x | 1.21x |
| `fft` | `optimized` | 87.48 us | 61.92 us | 112.02 us | 83.39 us | 0.95x | 1.35x | 0.74x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 105.57 us | 57.71 us | 64.96 us | 182.15 us | 1.73x | 3.16x | 2.80x |
| `json_parse` | `optimized` | 55.19 us | 54.27 us | 92.90 us | 84.20 us | 1.53x | 1.55x | 0.91x |
| `csv_parse` | `idiomatic` | 379.23 us | 540.21 us | 370.64 us | 836.05 us | 2.20x | 1.55x | 2.26x |
| `csv_parse` | `optimized` | 252.09 us | 273.75 us | 453.53 us | 422.72 us | 1.68x | 1.54x | 0.93x |
| `base64` | `idiomatic` | 207.21 us | 241.91 us | 247.56 us | 433.32 us | 2.09x | 1.79x | 1.75x |
| `base64` | `optimized` | 187.30 us | 192.33 us | 370.92 us | 223.81 us | 1.19x | 1.16x | 0.60x |
| `lz_compress` | `idiomatic` | 175.82 us | 240.62 us | 245.47 us | 362.72 us | 2.06x | 1.51x | 1.48x |
| `lz_compress` | `optimized` | 164.09 us | 166.94 us | 255.88 us | 201.42 us | 1.23x | 1.21x | 0.79x |
| `expr_eval` | `idiomatic` | 251.43 us | 223.27 us | 315.05 us | 732.54 us | 2.91x | 3.28x | 2.33x |
| `expr_eval` | `optimized` | 234.67 us | 292.05 us | 261.34 us | 593.51 us | 2.53x | 2.03x | 2.27x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.029 ms | 892.13 us | 1.282 ms | 3.630 ms | 0.52x | 4.07x | 2.83x |
| `sort_u64` | `optimized` | 602.91 us | 614.95 us | 727.85 us | 880.30 us | 1.46x | 1.43x | 1.21x |
| `sort_u32` | `idiomatic` | 7.093 ms | 873.00 us | 1.300 ms | 3.608 ms | 0.51x | 4.13x | 2.77x |
| `sort_u32` | `optimized` | 281.65 us | 273.72 us | 334.75 us | 442.10 us | 1.57x | 1.62x | 1.32x |
| `binary_search` | `idiomatic` | 5.778 ms | 1.892 ms | 6.053 ms | 6.933 ms | 1.20x | 3.66x | 1.15x |
| `binary_search` | `optimized` | 5.803 ms | 1.798 ms | 1.931 ms | 1.841 ms | 0.32x | 1.02x | 0.95x |
| `string_search` | `idiomatic` | 2.489 ms | 2.884 ms | 2.311 ms | 4.469 ms | 1.80x | 1.55x | 1.93x |
| `string_search` | `optimized` | 366.12 us | 379.83 us | 1.871 ms | 731.75 us | 2.00x | 1.93x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 875.23 us | 671.54 us | 654.34 us | 1.059 ms | 1.21x | 1.58x | 1.62x |
| `dijkstra` | `optimized` | 332.75 us | 334.43 us | 372.75 us | 139.43 us | 0.42x | 0.42x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.196 ms | 644.15 us | 925.86 us | 2.880 ms | 0.69x | 4.47x | 3.11x |
| `kruskal_mst` | `optimized` | 174.22 us | 198.93 us | 212.62 us | 304.93 us | 1.75x | 1.53x | 1.43x |
| `graph_scc_bfs` | `idiomatic` | 257.07 us | 341.33 us | 423.23 us | 883.15 us | 3.44x | 2.59x | 2.09x |
| `graph_scc_bfs` | `optimized` | 360.78 us | 250.49 us | 385.17 us | 589.37 us | 1.63x | 2.35x | 1.53x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.616 ms | 4.407 ms | 2.133 ms | 3.772 ms | 1.44x | 0.86x | 1.77x |
| `hashmap_u64` | `optimized` | 917.87 us | 1.006 ms | 1.032 ms | 1.286 ms | 1.40x | 1.28x | 1.25x |
| `hashmap_str` | `idiomatic` | 302.83 us | 1.214 ms | 297.31 us | 1.219 ms | 4.03x | 1.00x | 4.10x |
| `hashmap_str` | `optimized` | 126.00 us | 116.69 us | 230.66 us | 92.38 us | 0.73x | 0.79x | 0.40x |
| `btree_ordered` | `stdlib` | 3.709 ms | 3.385 ms | 3.961 ms | 4.907 ms | 1.32x | 1.45x | 1.24x |
| `bitset_ops` | `idiomatic` | 838.40 us | 860.33 us | 4.057 ms | 3.834 ms | 4.57x | 4.46x | 0.95x |
| `bitset_ops` | `optimized` | 160.67 us | 162.93 us | 375.95 us | 222.97 us | 1.39x | 1.37x | 0.59x |
| `lru_cache` | `stdlib` | 579.73 us | 1.807 ms | 881.45 us | 1.762 ms | 3.04x | 0.98x | 2.00x |
| `fenwick_tree` | `stdlib` | 3.561 ms | 2.233 ms | 2.274 ms | 2.807 ms | 0.79x | 1.26x | 1.23x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 105.73 us | 97.67 us | 198.76 us | 155.12 us | 1.47x | 1.59x | 0.78x |
| `lu_solve` | `optimized` | 79.57 us | 74.82 us | 181.16 us | 142.18 us | 1.79x | 1.90x | 0.78x |
| `conv2d_blur` | `idiomatic` | 253.92 us | 245.22 us | 554.43 us | 319.81 us | 1.26x | 1.30x | 0.58x |
| `conv2d_blur` | `optimized` | 99.52 us | 98.69 us | 186.89 us | 158.91 us | 1.60x | 1.61x | 0.85x |
| `prefix_hist` | `idiomatic` | 111.90 us | 167.70 us | 130.66 us | 313.45 us | 2.80x | 1.87x | 2.40x |
| `prefix_hist` | `optimized` | 79.05 us | 83.18 us | 84.89 us | 193.87 us | 2.45x | 2.33x | 2.28x |
| `monte_carlo_pi` | `idiomatic` | 3.391 ms | 2.540 ms | 3.639 ms | 4.045 ms | 1.19x | 1.59x | 1.11x |
| `monte_carlo_pi` | `optimized` | 841.53 us | 884.46 us | 2.319 ms | 1.016 ms | 1.21x | 1.15x | 0.44x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.655 ms | 1.663 ms | 1.657 ms | 1.763 ms | 1.07x | 1.06x | 1.06x |
| `crc32` | `optimized` | 531.91 us | 545.54 us | 562.61 us | 338.23 us | 0.64x | 0.62x | 0.60x |
| `xxhash64` | `idiomatic` | 134.50 us | 217.79 us | 330.71 us | 341.90 us | 2.54x | 1.57x | 1.03x |
| `xxhash64` | `optimized` | 41.00 us | 41.05 us | 174.79 us | 58.17 us | 1.42x | 1.42x | 0.33x |
| `varint_codec` | `idiomatic` | 1.008 ms | 1.185 ms | 1.174 ms | 1.611 ms | 1.60x | 1.36x | 1.37x |
| `varint_codec` | `optimized` | 707.44 us | 701.49 us | 696.23 us | 982.55 us | 1.39x | 1.40x | 1.41x |
| `utf8_count` | `idiomatic` | 154.40 us | 175.43 us | 123.52 us | 287.95 us | 1.86x | 1.64x | 2.33x |
| `utf8_count` | `optimized` | 54.48 us | 60.52 us | 67.82 us | 31.77 us | 0.58x | 0.52x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 269.35 us | 280.57 us | 225.92 us | 403.48 us | 1.50x | 1.44x | 1.79x |
| `knapsack_dp` | `optimized` | 177.21 us | 175.35 us | 168.88 us | 67.55 us | 0.38x | 0.39x | 0.40x |
| `edit_distance` | `idiomatic` | 494.28 us | 583.55 us | 294.67 us | 479.73 us | 0.97x | 0.82x | 1.63x |
| `edit_distance` | `optimized` | 10.76 us | 12.00 us | 11.77 us | 13.80 us | 1.28x | 1.15x | 1.17x |
| `nqueens_bt` | `idiomatic` | 24.187 ms | 26.308 ms | 24.367 ms | 42.007 ms | 1.74x | 1.60x | 1.72x |
| `nqueens_bt` | `optimized` | 3.821 ms | 4.092 ms | 3.733 ms | 2.301 ms | 0.60x | 0.56x | 0.62x |
| `astar_grid` | `idiomatic` | 1.420 ms | 1.019 ms | 1.360 ms | 2.422 ms | 1.71x | 2.38x | 1.78x |
| `astar_grid` | `optimized` | 820.38 us | 808.53 us | 888.38 us | 897.08 us | 1.09x | 1.11x | 1.01x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
