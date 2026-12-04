# Dewdrop vs C vs Rust vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=native -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=native -C lto=fat -C codegen-units=1`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.3546× | 15 |
| Rust | 75 | 1.3793× | 15 |
| Upstream Goose | 75 | 1.1019× | 29 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.98x | 1.23x | 1.35x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.94x | 1.01x | 1.50x |
| Best-Case Optimized | 36 | 1.00x | 1.03x | 1.53x | 1.21x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.05x | 1.64x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.32x | 1.60x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.26x | 1.58x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.72x | 1.40x |
| Graph Algorithms | 6 | 1.00x | 0.73x | 0.85x | 1.16x |
| Standard Library & Data Structures | 9 | 1.00x | 1.41x | 1.50x | 1.49x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.06x | 1.69x | 1.54x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.33x | 1.38x | 1.33x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.89x | 0.94x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 462 ms / 48.7 KiB | 2313 ms / 1993.8 KiB | 537 ms / 94.9 KiB | 675 ms / 304.7 KiB |
| `02_int_crypto` | 546 ms / 32.6 KiB | 2197 ms / 1967.3 KiB | 519 ms / 94.7 KiB | 580 ms / 288.6 KiB |
| `03_parsing_codecs` | 428 ms / 33.0 KiB | 2282 ms / 1983.0 KiB | 763 ms / 99.0 KiB | 586 ms / 302.5 KiB |
| `04_sorting_search` | 489 ms / 41.0 KiB | 2466 ms / 1994.2 KiB | 546 ms / 91.2 KiB | 610 ms / 288.2 KiB |
| `05_graphs` | 227 ms / 33.2 KiB | 2087 ms / 1969.8 KiB | 442 ms / 90.6 KiB | 570 ms / 289.3 KiB |
| `06_stdlib_collections` | 474 ms / 41.2 KiB | 2256 ms / 2023.5 KiB | 658 ms / 99.0 KiB | 573 ms / 282.0 KiB |
| `07_numerical_linalg` | 474 ms / 49.0 KiB | 2008 ms / 1991.4 KiB | 381 ms / 86.7 KiB | 581 ms / 284.8 KiB |
| `08_codecs_hashing` | 183 ms / 24.7 KiB | 1873 ms / 1966.3 KiB | 344 ms / 86.5 KiB | 572 ms / 279.9 KiB |
| `09_dp_search` | 250 ms / 36.8 KiB | 2229 ms / 1975.4 KiB | 431 ms / 86.5 KiB | 604 ms / 282.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.473 ms | 1.832 ms | 2.409 ms | 3.375 ms | 2.29x | 1.84x | 1.40x |
| `nbody` | `optimized` | 2.202 ms | 2.260 ms | 2.516 ms | 3.367 ms | 1.53x | 1.49x | 1.34x |
| `mandelbrot` | `idiomatic` | 9.138 ms | 9.102 ms | 9.354 ms | 8.436 ms | 0.92x | 0.93x | 0.90x |
| `mandelbrot` | `optimized` | 643.78 us | 691.74 us | 1.444 ms | 397.41 us | 0.62x | 0.57x | 0.28x |
| `matmul` | `idiomatic` | 1.552 ms | 1.562 ms | 1.584 ms | 1.814 ms | 1.17x | 1.16x | 1.15x |
| `matmul` | `optimized` | 100.57 us | 149.53 us | 562.13 us | 128.77 us | 1.28x | 0.86x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.348 ms | 4.175 ms | 6.921 ms | 6.624 ms | 1.04x | 1.59x | 0.96x |
| `spectral_norm` | `optimized` | 1.979 ms | 1.947 ms | 6.877 ms | 1.580 ms | 0.80x | 0.81x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 495.02 us | 545.57 us | 641.62 us | 860.93 us | 1.74x | 1.58x | 1.34x |
| `raytrace_spheres` | `optimized` | 382.30 us | 442.40 us | 455.51 us | 622.43 us | 1.63x | 1.41x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 694.46 us | 720.17 us | 1.022 ms | 1.828 ms | 2.63x | 2.54x | 1.79x |
| `sieve` | `optimized` | 481.77 us | 498.91 us | 531.51 us | 516.56 us | 1.07x | 1.04x | 0.97x |
| `sha256` | `idiomatic` | 681.28 us | 786.04 us | 675.22 us | 1.147 ms | 1.68x | 1.46x | 1.70x |
| `sha256` | `optimized` | 652.61 us | 686.18 us | 662.61 us | 928.20 us | 1.42x | 1.35x | 1.40x |
| `chacha20` | `idiomatic` | 1.242 ms | 1.355 ms | 1.547 ms | 2.499 ms | 2.01x | 1.84x | 1.62x |
| `chacha20` | `optimized` | 188.69 us | 190.79 us | 540.34 us | 354.84 us | 1.88x | 1.86x | 0.66x |
| `fft` | `idiomatic` | 121.75 us | 131.60 us | 143.84 us | 188.89 us | 1.55x | 1.44x | 1.31x |
| `fft` | `optimized` | 88.64 us | 69.28 us | 119.13 us | 95.33 us | 1.08x | 1.38x | 0.80x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 114.35 us | 62.50 us | 71.06 us | 127.80 us | 1.12x | 2.04x | 1.80x |
| `json_parse` | `optimized` | 58.83 us | 60.06 us | 101.65 us | 81.38 us | 1.38x | 1.35x | 0.80x |
| `csv_parse` | `idiomatic` | 446.83 us | 606.64 us | 405.60 us | 706.50 us | 1.58x | 1.16x | 1.74x |
| `csv_parse` | `optimized` | 278.52 us | 288.44 us | 485.05 us | 431.50 us | 1.55x | 1.50x | 0.89x |
| `base64` | `idiomatic` | 229.35 us | 266.52 us | 265.11 us | 437.72 us | 1.91x | 1.64x | 1.65x |
| `base64` | `optimized` | 209.61 us | 208.13 us | 391.17 us | 320.90 us | 1.53x | 1.54x | 0.82x |
| `lz_compress` | `idiomatic` | 199.56 us | 256.56 us | 269.19 us | 342.51 us | 1.72x | 1.33x | 1.27x |
| `lz_compress` | `optimized` | 183.58 us | 181.90 us | 283.54 us | 217.07 us | 1.18x | 1.19x | 0.77x |
| `expr_eval` | `idiomatic` | 271.84 us | 250.77 us | 336.24 us | 678.34 us | 2.50x | 2.71x | 2.02x |
| `expr_eval` | `optimized` | 256.26 us | 351.75 us | 282.03 us | 455.97 us | 1.78x | 1.30x | 1.62x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 9.623 ms | 974.58 us | 1.404 ms | 4.348 ms | 0.45x | 4.46x | 3.10x |
| `sort_u64` | `optimized` | 647.61 us | 664.39 us | 809.74 us | 1.707 ms | 2.64x | 2.57x | 2.11x |
| `sort_u32` | `idiomatic` | 7.732 ms | 972.54 us | 1.379 ms | 4.370 ms | 0.57x | 4.49x | 3.17x |
| `sort_u32` | `optimized` | 307.18 us | 313.41 us | 387.17 us | 860.70 us | 2.80x | 2.75x | 2.22x |
| `binary_search` | `idiomatic` | 6.196 ms | 2.016 ms | 6.889 ms | 10.137 ms | 1.64x | 5.03x | 1.47x |
| `binary_search` | `optimized` | 6.381 ms | 2.036 ms | 2.191 ms | 2.806 ms | 0.44x | 1.38x | 1.28x |
| `string_search` | `idiomatic` | 2.738 ms | 3.123 ms | 2.463 ms | 9.172 ms | 3.35x | 2.94x | 3.72x |
| `string_search` | `optimized` | 405.66 us | 437.66 us | 2.119 ms | 1.334 ms | 3.29x | 3.05x | 0.63x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 941.06 us | 734.93 us | 732.99 us | 1.172 ms | 1.25x | 1.59x | 1.60x |
| `dijkstra` | `optimized` | 356.59 us | 366.99 us | 419.06 us | 153.13 us | 0.43x | 0.42x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.544 ms | 721.14 us | 999.44 us | 2.559 ms | 0.56x | 3.55x | 2.56x |
| `kruskal_mst` | `optimized` | 192.41 us | 221.96 us | 236.18 us | 353.07 us | 1.84x | 1.59x | 1.49x |
| `graph_scc_bfs` | `idiomatic` | 305.93 us | 405.12 us | 451.72 us | 830.45 us | 2.71x | 2.05x | 1.84x |
| `graph_scc_bfs` | `optimized` | 398.38 us | 297.50 us | 421.38 us | 639.46 us | 1.61x | 2.15x | 1.52x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.792 ms | 4.954 ms | 2.438 ms | 3.947 ms | 1.41x | 0.80x | 1.62x |
| `hashmap_u64` | `optimized` | 1.040 ms | 1.237 ms | 1.188 ms | 1.343 ms | 1.29x | 1.09x | 1.13x |
| `hashmap_str` | `idiomatic` | 330.60 us | 1.317 ms | 344.10 us | 1.143 ms | 3.46x | 0.87x | 3.32x |
| `hashmap_str` | `optimized` | 124.96 us | 120.67 us | 249.86 us | 94.57 us | 0.76x | 0.78x | 0.38x |
| `btree_ordered` | `stdlib` | 3.961 ms | 3.733 ms | 4.328 ms | 4.971 ms | 1.26x | 1.33x | 1.15x |
| `bitset_ops` | `idiomatic` | 878.23 us | 974.16 us | 4.455 ms | 1.672 ms | 1.90x | 1.72x | 0.38x |
| `bitset_ops` | `optimized` | 163.53 us | 185.88 us | 404.99 us | 227.31 us | 1.39x | 1.22x | 0.56x |
| `lru_cache` | `stdlib` | 610.89 us | 1.995 ms | 1.146 ms | 1.843 ms | 3.02x | 0.92x | 1.61x |
| `fenwick_tree` | `stdlib` | 3.674 ms | 2.511 ms | 2.643 ms | 2.838 ms | 0.77x | 1.13x | 1.07x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 112.24 us | 104.99 us | 209.00 us | 158.45 us | 1.41x | 1.51x | 0.76x |
| `lu_solve` | `optimized` | 90.56 us | 80.24 us | 192.39 us | 156.19 us | 1.72x | 1.95x | 0.81x |
| `conv2d_blur` | `idiomatic` | 262.35 us | 268.76 us | 578.13 us | 329.05 us | 1.25x | 1.22x | 0.57x |
| `conv2d_blur` | `optimized` | 105.35 us | 108.44 us | 197.55 us | 162.94 us | 1.55x | 1.50x | 0.82x |
| `prefix_hist` | `idiomatic` | 119.06 us | 236.86 us | 140.53 us | 294.23 us | 2.47x | 1.24x | 2.09x |
| `prefix_hist` | `optimized` | 85.52 us | 98.33 us | 94.39 us | 148.70 us | 1.74x | 1.51x | 1.58x |
| `monte_carlo_pi` | `idiomatic` | 3.616 ms | 2.713 ms | 4.009 ms | 4.358 ms | 1.21x | 1.61x | 1.09x |
| `monte_carlo_pi` | `optimized` | 870.24 us | 940.65 us | 2.485 ms | 1.120 ms | 1.29x | 1.19x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.818 ms | 1.806 ms | 1.927 ms | 1.963 ms | 1.08x | 1.09x | 1.02x |
| `crc32` | `optimized` | 583.99 us | 589.96 us | 610.59 us | 382.30 us | 0.65x | 0.65x | 0.63x |
| `xxhash64` | `idiomatic` | 146.13 us | 241.37 us | 372.42 us | 353.50 us | 2.42x | 1.46x | 0.95x |
| `xxhash64` | `optimized` | 45.71 us | 44.24 us | 190.59 us | 67.54 us | 1.48x | 1.53x | 0.35x |
| `varint_codec` | `idiomatic` | 1.134 ms | 1.294 ms | 1.286 ms | 2.161 ms | 1.91x | 1.67x | 1.68x |
| `varint_codec` | `optimized` | 788.04 us | 1.034 ms | 757.44 us | 1.543 ms | 1.96x | 1.49x | 2.04x |
| `utf8_count` | `idiomatic` | 166.17 us | 301.07 us | 131.44 us | 288.73 us | 1.74x | 0.96x | 2.20x |
| `utf8_count` | `optimized` | 57.96 us | 126.56 us | 75.43 us | 34.42 us | 0.59x | 0.27x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 299.12 us | 304.01 us | 239.64 us | 424.73 us | 1.42x | 1.40x | 1.77x |
| `knapsack_dp` | `optimized` | 189.62 us | 189.60 us | 183.00 us | 69.06 us | 0.36x | 0.36x | 0.38x |
| `edit_distance` | `idiomatic` | 534.05 us | 631.91 us | 290.27 us | 441.17 us | 0.83x | 0.70x | 1.52x |
| `edit_distance` | `optimized` | 11.52 us | 12.76 us | 12.12 us | 13.91 us | 1.21x | 1.09x | 1.15x |
| `nqueens_bt` | `idiomatic` | 26.094 ms | 28.595 ms | 26.666 ms | 45.156 ms | 1.73x | 1.58x | 1.69x |
| `nqueens_bt` | `optimized` | 4.216 ms | 4.345 ms | 3.870 ms | 2.413 ms | 0.57x | 0.56x | 0.62x |
| `astar_grid` | `idiomatic` | 1.569 ms | 1.100 ms | 1.398 ms | 1.863 ms | 1.19x | 1.69x | 1.33x |
| `astar_grid` | `optimized` | 881.96 us | 875.17 us | 947.09 us | 914.00 us | 1.04x | 1.04x | 0.97x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
