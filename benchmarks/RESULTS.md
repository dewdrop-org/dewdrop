# Dewdrop vs C vs Rust vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=native -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=native -C lto=fat -C codegen-units=1`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by suite and round. Each case reports the median of three run medians, each from 15 calibrated samples. All 75 case checksums matched across all four languages in every round.

| Timing round | Dew / C | Dew / Rust | Dew / upstream Goose |
| --- | ---: | ---: | ---: |
| 1 | 1.2383× | 1.2937× | 1.0145× |
| 2 | 1.2544× | 1.2994× | 1.0177× |
| 3 | 1.2575× | 1.3154× | 1.0268× |
| Per-case median of three | 1.2504× | 1.3056× | 1.0191× |

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.2504× | 16 |
| Rust | 75 | 1.3056× | 15 |
| Upstream Goose | 75 | 1.0191× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 1.25x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.01x | 1.38x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.52x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.09x | 1.68x | 1.23x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.33x | 1.48x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.29x | 1.56x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.72x | 0.84x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.84x | 1.09x |
| Standard Library & Data Structures | 9 | 1.00x | 1.34x | 1.39x | 1.53x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.69x | 1.50x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.13x | 1.38x | 1.16x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.90x | 0.97x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 429 ms / 48.7 KiB | 2136 ms / 1993.8 KiB | 478 ms / 94.9 KiB | 548 ms / 305.4 KiB |
| `02_int_crypto` | 467 ms / 32.6 KiB | 2036 ms / 1967.3 KiB | 494 ms / 94.7 KiB | 582 ms / 289.9 KiB |
| `03_parsing_codecs` | 415 ms / 33.0 KiB | 2136 ms / 1983.0 KiB | 701 ms / 99.0 KiB | 606 ms / 303.3 KiB |
| `04_sorting_search` | 421 ms / 41.0 KiB | 2177 ms / 1994.2 KiB | 505 ms / 91.2 KiB | 580 ms / 289.0 KiB |
| `05_graphs` | 219 ms / 33.2 KiB | 1934 ms / 1969.8 KiB | 463 ms / 90.6 KiB | 582 ms / 290.1 KiB |
| `06_stdlib_collections` | 475 ms / 41.2 KiB | 2381 ms / 2023.5 KiB | 673 ms / 99.0 KiB | 598 ms / 282.8 KiB |
| `07_numerical_linalg` | 474 ms / 49.0 KiB | 2083 ms / 1991.4 KiB | 390 ms / 86.7 KiB | 586 ms / 285.6 KiB |
| `08_codecs_hashing` | 202 ms / 24.7 KiB | 1980 ms / 1966.3 KiB | 339 ms / 86.5 KiB | 573 ms / 280.7 KiB |
| `09_dp_search` | 233 ms / 36.8 KiB | 1991 ms / 1975.4 KiB | 396 ms / 86.5 KiB | 585 ms / 283.1 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.342 ms | 1.768 ms | 2.327 ms | 3.224 ms | 2.40x | 1.82x | 1.39x |
| `nbody` | `optimized` | 2.060 ms | 2.273 ms | 2.397 ms | 3.206 ms | 1.56x | 1.41x | 1.34x |
| `mandelbrot` | `idiomatic` | 8.333 ms | 8.891 ms | 9.119 ms | 7.914 ms | 0.95x | 0.89x | 0.87x |
| `mandelbrot` | `optimized` | 584.97 us | 626.62 us | 1.377 ms | 375.95 us | 0.64x | 0.60x | 0.27x |
| `matmul` | `idiomatic` | 1.462 ms | 1.479 ms | 1.629 ms | 1.774 ms | 1.21x | 1.20x | 1.09x |
| `matmul` | `optimized` | 95.95 us | 143.54 us | 537.45 us | 118.63 us | 1.24x | 0.83x | 0.22x |
| `spectral_norm` | `idiomatic` | 5.957 ms | 4.167 ms | 6.547 ms | 6.293 ms | 1.06x | 1.51x | 0.96x |
| `spectral_norm` | `optimized` | 1.901 ms | 1.889 ms | 6.327 ms | 1.469 ms | 0.77x | 0.78x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 473.54 us | 551.55 us | 609.89 us | 816.51 us | 1.72x | 1.48x | 1.34x |
| `raytrace_spheres` | `optimized` | 363.17 us | 440.03 us | 424.23 us | 578.58 us | 1.59x | 1.31x | 1.36x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 650.48 us | 686.55 us | 997.82 us | 1.154 ms | 1.77x | 1.68x | 1.16x |
| `sieve` | `optimized` | 452.54 us | 467.71 us | 512.42 us | 493.08 us | 1.09x | 1.05x | 0.96x |
| `sha256` | `idiomatic` | 645.97 us | 735.57 us | 643.76 us | 1.125 ms | 1.74x | 1.53x | 1.75x |
| `sha256` | `optimized` | 611.42 us | 648.26 us | 634.05 us | 919.63 us | 1.50x | 1.42x | 1.45x |
| `chacha20` | `idiomatic` | 1.186 ms | 1.280 ms | 1.485 ms | 1.847 ms | 1.56x | 1.44x | 1.24x |
| `chacha20` | `optimized` | 177.56 us | 177.23 us | 518.68 us | 344.46 us | 1.94x | 1.94x | 0.66x |
| `fft` | `idiomatic` | 118.52 us | 129.63 us | 137.31 us | 175.16 us | 1.48x | 1.35x | 1.28x |
| `fft` | `optimized` | 86.27 us | 67.22 us | 113.37 us | 88.26 us | 1.02x | 1.31x | 0.78x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 109.57 us | 58.43 us | 67.48 us | 132.18 us | 1.21x | 2.26x | 1.96x |
| `json_parse` | `optimized` | 56.73 us | 55.84 us | 96.79 us | 79.63 us | 1.40x | 1.43x | 0.82x |
| `csv_parse` | `idiomatic` | 405.36 us | 558.72 us | 384.75 us | 604.62 us | 1.49x | 1.08x | 1.57x |
| `csv_parse` | `optimized` | 262.59 us | 272.32 us | 470.17 us | 411.96 us | 1.57x | 1.51x | 0.88x |
| `base64` | `idiomatic` | 215.02 us | 251.89 us | 255.01 us | 417.94 us | 1.94x | 1.66x | 1.64x |
| `base64` | `optimized` | 195.45 us | 200.94 us | 371.99 us | 231.66 us | 1.19x | 1.15x | 0.62x |
| `lz_compress` | `idiomatic` | 181.98 us | 241.15 us | 255.76 us | 323.59 us | 1.78x | 1.34x | 1.27x |
| `lz_compress` | `optimized` | 170.83 us | 171.40 us | 266.89 us | 204.54 us | 1.20x | 1.19x | 0.77x |
| `expr_eval` | `idiomatic` | 255.35 us | 231.59 us | 323.15 us | 622.74 us | 2.44x | 2.69x | 1.93x |
| `expr_eval` | `optimized` | 238.34 us | 295.04 us | 271.36 us | 430.92 us | 1.81x | 1.46x | 1.59x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.355 ms | 916.25 us | 1.320 ms | 2.420 ms | 0.33x | 2.64x | 1.83x |
| `sort_u64` | `optimized` | 615.20 us | 630.32 us | 749.78 us | 864.74 us | 1.41x | 1.37x | 1.15x |
| `sort_u32` | `idiomatic` | 7.213 ms | 897.89 us | 1.305 ms | 2.413 ms | 0.33x | 2.69x | 1.85x |
| `sort_u32` | `optimized` | 283.29 us | 288.76 us | 351.63 us | 432.57 us | 1.53x | 1.50x | 1.23x |
| `binary_search` | `idiomatic` | 5.952 ms | 1.887 ms | 6.266 ms | 7.078 ms | 1.19x | 3.75x | 1.13x |
| `binary_search` | `optimized` | 5.942 ms | 1.873 ms | 1.947 ms | 1.640 ms | 0.28x | 0.88x | 0.84x |
| `string_search` | `idiomatic` | 2.620 ms | 2.967 ms | 2.352 ms | 4.413 ms | 1.68x | 1.49x | 1.88x |
| `string_search` | `optimized` | 382.96 us | 388.06 us | 1.909 ms | 744.00 us | 1.94x | 1.92x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 909.04 us | 728.30 us | 715.73 us | 1.146 ms | 1.26x | 1.57x | 1.60x |
| `dijkstra` | `optimized` | 354.93 us | 348.70 us | 384.87 us | 140.26 us | 0.40x | 0.40x | 0.36x |
| `kruskal_mst` | `idiomatic` | 4.376 ms | 665.64 us | 940.97 us | 2.138 ms | 0.49x | 3.21x | 2.27x |
| `kruskal_mst` | `optimized` | 182.11 us | 205.88 us | 216.44 us | 323.46 us | 1.78x | 1.57x | 1.49x |
| `graph_scc_bfs` | `idiomatic` | 274.75 us | 345.08 us | 427.36 us | 674.41 us | 2.45x | 1.95x | 1.58x |
| `graph_scc_bfs` | `optimized` | 366.79 us | 265.25 us | 391.13 us | 578.53 us | 1.58x | 2.18x | 1.48x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.724 ms | 4.486 ms | 2.125 ms | 3.825 ms | 1.40x | 0.85x | 1.80x |
| `hashmap_u64` | `optimized` | 953.92 us | 1.054 ms | 1.039 ms | 1.310 ms | 1.37x | 1.24x | 1.26x |
| `hashmap_str` | `idiomatic` | 316.59 us | 1.244 ms | 304.73 us | 1.133 ms | 3.58x | 0.91x | 3.72x |
| `hashmap_str` | `optimized` | 119.53 us | 120.40 us | 237.16 us | 91.47 us | 0.77x | 0.76x | 0.39x |
| `btree_ordered` | `stdlib` | 3.863 ms | 3.514 ms | 3.960 ms | 4.929 ms | 1.28x | 1.40x | 1.24x |
| `bitset_ops` | `idiomatic` | 870.42 us | 924.01 us | 4.223 ms | 1.641 ms | 1.89x | 1.78x | 0.39x |
| `bitset_ops` | `optimized` | 162.57 us | 169.82 us | 388.61 us | 246.48 us | 1.52x | 1.45x | 0.63x |
| `lru_cache` | `stdlib` | 605.12 us | 1.834 ms | 893.41 us | 1.812 ms | 2.99x | 0.99x | 2.03x |
| `fenwick_tree` | `stdlib` | 3.590 ms | 2.277 ms | 2.374 ms | 2.801 ms | 0.78x | 1.23x | 1.18x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.29 us | 101.19 us | 204.56 us | 147.86 us | 1.39x | 1.46x | 0.72x |
| `lu_solve` | `optimized` | 82.86 us | 78.02 us | 188.10 us | 146.71 us | 1.77x | 1.88x | 0.78x |
| `conv2d_blur` | `idiomatic` | 255.31 us | 255.50 us | 574.47 us | 310.83 us | 1.22x | 1.22x | 0.54x |
| `conv2d_blur` | `optimized` | 105.40 us | 101.16 us | 193.00 us | 154.36 us | 1.46x | 1.53x | 0.80x |
| `prefix_hist` | `idiomatic` | 115.65 us | 175.20 us | 134.12 us | 269.13 us | 2.33x | 1.54x | 2.01x |
| `prefix_hist` | `optimized` | 82.98 us | 86.21 us | 88.10 us | 141.63 us | 1.71x | 1.64x | 1.61x |
| `monte_carlo_pi` | `idiomatic` | 3.536 ms | 2.606 ms | 3.798 ms | 4.117 ms | 1.16x | 1.58x | 1.08x |
| `monte_carlo_pi` | `optimized` | 843.30 us | 909.92 us | 2.356 ms | 1.051 ms | 1.25x | 1.16x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.734 ms | 1.680 ms | 1.686 ms | 1.711 ms | 0.99x | 1.02x | 1.01x |
| `crc32` | `optimized` | 540.48 us | 554.82 us | 580.32 us | 340.91 us | 0.63x | 0.61x | 0.59x |
| `xxhash64` | `idiomatic` | 138.12 us | 226.43 us | 341.40 us | 311.55 us | 2.26x | 1.38x | 0.91x |
| `xxhash64` | `optimized` | 41.37 us | 42.85 us | 180.83 us | 59.46 us | 1.44x | 1.39x | 0.33x |
| `varint_codec` | `idiomatic` | 1.050 ms | 1.263 ms | 1.225 ms | 1.561 ms | 1.49x | 1.24x | 1.28x |
| `varint_codec` | `optimized` | 740.73 us | 722.82 us | 721.12 us | 983.31 us | 1.33x | 1.36x | 1.36x |
| `utf8_count` | `idiomatic` | 156.47 us | 179.26 us | 128.32 us | 222.51 us | 1.42x | 1.24x | 1.73x |
| `utf8_count` | `optimized` | 55.58 us | 64.00 us | 70.33 us | 32.83 us | 0.59x | 0.51x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 276.04 us | 288.42 us | 231.38 us | 409.33 us | 1.48x | 1.42x | 1.77x |
| `knapsack_dp` | `optimized` | 181.31 us | 181.35 us | 173.96 us | 67.16 us | 0.37x | 0.37x | 0.39x |
| `edit_distance` | `idiomatic` | 519.22 us | 609.83 us | 272.85 us | 412.53 us | 0.79x | 0.68x | 1.51x |
| `edit_distance` | `optimized` | 11.20 us | 12.22 us | 11.85 us | 13.97 us | 1.25x | 1.14x | 1.18x |
| `nqueens_bt` | `idiomatic` | 25.300 ms | 27.615 ms | 25.498 ms | 44.637 ms | 1.76x | 1.62x | 1.75x |
| `nqueens_bt` | `optimized` | 3.975 ms | 4.127 ms | 3.849 ms | 2.419 ms | 0.61x | 0.59x | 0.63x |
| `astar_grid` | `idiomatic` | 1.472 ms | 1.053 ms | 1.380 ms | 1.827 ms | 1.24x | 1.73x | 1.32x |
| `astar_grid` | `optimized` | 849.49 us | 845.59 us | 918.83 us | 902.96 us | 1.06x | 1.07x | 0.98x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
