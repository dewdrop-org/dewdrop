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
| Clang C | 75 | 1.3170× | 15 |
| Rust | 75 | 1.3868× | 13 |
| Upstream Goose | 75 | 1.0822× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.22x | 1.32x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.91x | 1.00x | 1.51x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.51x | 1.14x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.61x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.35x | 1.62x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.29x | 1.64x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.73x | 1.01x |
| Graph Algorithms | 6 | 1.00x | 0.68x | 0.83x | 1.14x |
| Standard Library & Data Structures | 9 | 1.00x | 1.29x | 1.35x | 1.54x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.71x | 1.60x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.38x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.02x | 0.89x | 1.00x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 442 ms / 48.7 KiB | 2036 ms / 1993.8 KiB | 478 ms / 94.9 KiB | 548 ms / 305.9 KiB |
| `02_int_crypto` | 473 ms / 32.6 KiB | 1930 ms / 1967.3 KiB | 476 ms / 94.7 KiB | 546 ms / 287.5 KiB |
| `03_parsing_codecs` | 385 ms / 33.0 KiB | 1976 ms / 1983.0 KiB | 660 ms / 99.0 KiB | 551 ms / 299.5 KiB |
| `04_sorting_search` | 401 ms / 41.0 KiB | 1984 ms / 1994.2 KiB | 478 ms / 91.2 KiB | 559 ms / 286.1 KiB |
| `05_graphs` | 209 ms / 33.2 KiB | 1794 ms / 1969.8 KiB | 426 ms / 90.6 KiB | 553 ms / 287.8 KiB |
| `06_stdlib_collections` | 449 ms / 41.2 KiB | 2449 ms / 2023.5 KiB | 629 ms / 99.0 KiB | 552 ms / 280.8 KiB |
| `07_numerical_linalg` | 443 ms / 49.0 KiB | 1886 ms / 1991.4 KiB | 400 ms / 86.7 KiB | 562 ms / 283.9 KiB |
| `08_codecs_hashing` | 178 ms / 24.7 KiB | 1761 ms / 1966.3 KiB | 322 ms / 86.5 KiB | 540 ms / 278.8 KiB |
| `09_dp_search` | 235 ms / 36.8 KiB | 1904 ms / 1975.4 KiB | 406 ms / 86.5 KiB | 574 ms / 282.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.347 ms | 1.760 ms | 2.226 ms | 3.711 ms | 2.75x | 2.11x | 1.67x |
| `nbody` | `optimized` | 2.061 ms | 2.199 ms | 2.308 ms | 3.115 ms | 1.51x | 1.42x | 1.35x |
| `mandelbrot` | `idiomatic` | 8.460 ms | 8.691 ms | 8.492 ms | 7.714 ms | 0.91x | 0.89x | 0.91x |
| `mandelbrot` | `optimized` | 590.57 us | 647.12 us | 1.314 ms | 361.01 us | 0.61x | 0.56x | 0.27x |
| `matmul` | `idiomatic` | 1.435 ms | 1.490 ms | 1.559 ms | 1.817 ms | 1.27x | 1.22x | 1.17x |
| `matmul` | `optimized` | 95.93 us | 143.86 us | 513.84 us | 123.64 us | 1.29x | 0.86x | 0.24x |
| `spectral_norm` | `idiomatic` | 6.004 ms | 4.052 ms | 6.420 ms | 6.172 ms | 1.03x | 1.52x | 0.96x |
| `spectral_norm` | `optimized` | 1.911 ms | 1.895 ms | 6.154 ms | 1.430 ms | 0.75x | 0.75x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 476.50 us | 509.30 us | 584.12 us | 781.03 us | 1.64x | 1.53x | 1.34x |
| `raytrace_spheres` | `optimized` | 362.88 us | 421.55 us | 408.29 us | 562.20 us | 1.55x | 1.33x | 1.38x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 611.00 us | 665.39 us | 975.61 us | 1.655 ms | 2.71x | 2.49x | 1.70x |
| `sieve` | `optimized` | 440.05 us | 461.33 us | 503.92 us | 490.12 us | 1.11x | 1.06x | 0.97x |
| `sha256` | `idiomatic` | 640.74 us | 719.78 us | 616.07 us | 1.103 ms | 1.72x | 1.53x | 1.79x |
| `sha256` | `optimized` | 600.22 us | 634.90 us | 624.08 us | 894.98 us | 1.49x | 1.41x | 1.43x |
| `chacha20` | `idiomatic` | 1.136 ms | 1.233 ms | 1.446 ms | 2.315 ms | 2.04x | 1.88x | 1.60x |
| `chacha20` | `optimized` | 171.93 us | 172.00 us | 508.46 us | 331.08 us | 1.93x | 1.92x | 0.65x |
| `fft` | `idiomatic` | 115.94 us | 126.56 us | 136.31 us | 171.42 us | 1.48x | 1.35x | 1.26x |
| `fft` | `optimized` | 83.29 us | 63.79 us | 113.00 us | 85.92 us | 1.03x | 1.35x | 0.76x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 105.51 us | 57.28 us | 65.79 us | 147.12 us | 1.39x | 2.57x | 2.24x |
| `json_parse` | `optimized` | 55.70 us | 54.70 us | 96.56 us | 79.09 us | 1.42x | 1.45x | 0.82x |
| `csv_parse` | `idiomatic` | 420.22 us | 544.30 us | 383.62 us | 771.00 us | 1.83x | 1.42x | 2.01x |
| `csv_parse` | `optimized` | 259.59 us | 265.60 us | 461.12 us | 401.85 us | 1.55x | 1.51x | 0.87x |
| `base64` | `idiomatic` | 209.86 us | 244.74 us | 251.09 us | 408.93 us | 1.95x | 1.67x | 1.63x |
| `base64` | `optimized` | 188.65 us | 194.26 us | 362.62 us | 223.85 us | 1.19x | 1.15x | 0.62x |
| `lz_compress` | `idiomatic` | 175.87 us | 233.15 us | 250.29 us | 320.19 us | 1.82x | 1.37x | 1.28x |
| `lz_compress` | `optimized` | 165.58 us | 167.60 us | 259.80 us | 197.63 us | 1.19x | 1.18x | 0.76x |
| `expr_eval` | `idiomatic` | 249.64 us | 227.03 us | 315.24 us | 693.47 us | 2.78x | 3.05x | 2.20x |
| `expr_eval` | `optimized` | 238.39 us | 298.40 us | 263.34 us | 417.33 us | 1.75x | 1.40x | 1.58x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.094 ms | 894.73 us | 1.321 ms | 3.533 ms | 0.50x | 3.95x | 2.67x |
| `sort_u64` | `optimized` | 600.19 us | 614.24 us | 733.10 us | 943.89 us | 1.57x | 1.54x | 1.29x |
| `sort_u32` | `idiomatic` | 6.986 ms | 882.16 us | 1.284 ms | 3.751 ms | 0.54x | 4.25x | 2.92x |
| `sort_u32` | `optimized` | 284.74 us | 286.03 us | 342.47 us | 444.82 us | 1.56x | 1.56x | 1.30x |
| `binary_search` | `idiomatic` | 5.852 ms | 1.820 ms | 6.095 ms | 7.421 ms | 1.27x | 4.08x | 1.22x |
| `binary_search` | `optimized` | 5.754 ms | 1.806 ms | 1.903 ms | 2.014 ms | 0.35x | 1.12x | 1.06x |
| `string_search` | `idiomatic` | 2.521 ms | 2.923 ms | 2.273 ms | 4.546 ms | 1.80x | 1.56x | 2.00x |
| `string_search` | `optimized` | 362.02 us | 355.00 us | 1.881 ms | 764.43 us | 2.11x | 2.15x | 0.41x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 911.58 us | 682.04 us | 663.94 us | 1.074 ms | 1.18x | 1.57x | 1.62x |
| `dijkstra` | `optimized` | 347.30 us | 341.09 us | 376.06 us | 139.00 us | 0.40x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.279 ms | 646.63 us | 922.11 us | 2.810 ms | 0.66x | 4.35x | 3.05x |
| `kruskal_mst` | `optimized` | 184.26 us | 198.95 us | 211.30 us | 297.48 us | 1.61x | 1.50x | 1.41x |
| `graph_scc_bfs` | `idiomatic` | 280.20 us | 329.71 us | 429.02 us | 783.01 us | 2.79x | 2.37x | 1.83x |
| `graph_scc_bfs` | `optimized` | 355.92 us | 252.62 us | 385.68 us | 551.55 us | 1.55x | 2.18x | 1.43x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.003 ms | 4.359 ms | 2.070 ms | 3.735 ms | 1.24x | 0.86x | 1.80x |
| `hashmap_u64` | `optimized` | 973.72 us | 1.029 ms | 1.010 ms | 1.271 ms | 1.31x | 1.24x | 1.26x |
| `hashmap_str` | `idiomatic` | 319.81 us | 1.220 ms | 308.23 us | 1.197 ms | 3.74x | 0.98x | 3.88x |
| `hashmap_str` | `optimized` | 121.12 us | 115.33 us | 233.40 us | 89.55 us | 0.74x | 0.78x | 0.38x |
| `btree_ordered` | `stdlib` | 3.893 ms | 3.391 ms | 3.871 ms | 5.076 ms | 1.30x | 1.50x | 1.31x |
| `bitset_ops` | `idiomatic` | 847.82 us | 863.89 us | 4.153 ms | 1.675 ms | 1.98x | 1.94x | 0.40x |
| `bitset_ops` | `optimized` | 161.58 us | 164.46 us | 380.35 us | 267.97 us | 1.66x | 1.63x | 0.70x |
| `lru_cache` | `stdlib` | 586.45 us | 1.802 ms | 872.22 us | 1.839 ms | 3.14x | 1.02x | 2.11x |
| `fenwick_tree` | `stdlib` | 3.492 ms | 2.206 ms | 2.298 ms | 2.761 ms | 0.79x | 1.25x | 1.20x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 102.44 us | 98.99 us | 198.31 us | 153.73 us | 1.50x | 1.55x | 0.78x |
| `lu_solve` | `optimized` | 80.37 us | 75.84 us | 182.90 us | 142.19 us | 1.77x | 1.87x | 0.78x |
| `conv2d_blur` | `idiomatic` | 246.71 us | 246.01 us | 553.13 us | 307.46 us | 1.25x | 1.25x | 0.56x |
| `conv2d_blur` | `optimized` | 100.50 us | 99.49 us | 191.84 us | 149.45 us | 1.49x | 1.50x | 0.78x |
| `prefix_hist` | `idiomatic` | 113.16 us | 173.40 us | 132.14 us | 310.17 us | 2.74x | 1.79x | 2.35x |
| `prefix_hist` | `optimized` | 80.44 us | 86.17 us | 87.28 us | 168.85 us | 2.10x | 1.96x | 1.93x |
| `monte_carlo_pi` | `idiomatic` | 3.410 ms | 2.573 ms | 3.799 ms | 3.975 ms | 1.17x | 1.54x | 1.05x |
| `monte_carlo_pi` | `optimized` | 820.70 us | 889.84 us | 2.265 ms | 1.045 ms | 1.27x | 1.17x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.658 ms | 1.659 ms | 1.684 ms | 1.682 ms | 1.01x | 1.01x | 1.00x |
| `crc32` | `optimized` | 547.85 us | 545.38 us | 574.06 us | 332.77 us | 0.61x | 0.61x | 0.58x |
| `xxhash64` | `idiomatic` | 135.66 us | 218.16 us | 335.21 us | 305.27 us | 2.25x | 1.40x | 0.91x |
| `xxhash64` | `optimized` | 40.59 us | 40.76 us | 180.04 us | 58.15 us | 1.43x | 1.43x | 0.32x |
| `varint_codec` | `idiomatic` | 1.018 ms | 1.188 ms | 1.166 ms | 1.516 ms | 1.49x | 1.28x | 1.30x |
| `varint_codec` | `optimized` | 713.88 us | 702.32 us | 701.88 us | 961.15 us | 1.35x | 1.37x | 1.37x |
| `utf8_count` | `idiomatic` | 152.44 us | 180.93 us | 122.11 us | 271.22 us | 1.78x | 1.50x | 2.22x |
| `utf8_count` | `optimized` | 54.38 us | 60.98 us | 69.03 us | 32.75 us | 0.60x | 0.54x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 268.95 us | 286.22 us | 220.87 us | 402.48 us | 1.50x | 1.41x | 1.82x |
| `knapsack_dp` | `optimized` | 177.34 us | 180.28 us | 168.97 us | 65.82 us | 0.37x | 0.37x | 0.39x |
| `edit_distance` | `idiomatic` | 506.25 us | 607.69 us | 271.04 us | 405.10 us | 0.80x | 0.67x | 1.49x |
| `edit_distance` | `optimized` | 10.81 us | 12.55 us | 11.46 us | 13.37 us | 1.24x | 1.07x | 1.17x |
| `nqueens_bt` | `idiomatic` | 24.584 ms | 26.550 ms | 24.573 ms | 39.450 ms | 1.60x | 1.49x | 1.61x |
| `nqueens_bt` | `optimized` | 3.884 ms | 4.119 ms | 3.680 ms | 2.386 ms | 0.61x | 0.58x | 0.65x |
| `astar_grid` | `idiomatic` | 1.432 ms | 1.041 ms | 1.340 ms | 2.450 ms | 1.71x | 2.35x | 1.83x |
| `astar_grid` | `optimized` | 851.68 us | 824.57 us | 888.46 us | 882.89 us | 1.04x | 1.07x | 0.99x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
