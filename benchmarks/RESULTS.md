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
| 1 | 1.2596× | 1.3207× | 1.0310× |
| 2 | 1.2657× | 1.3303× | 1.0306× |
| 3 | 1.3176× | 1.3835× | 1.0738× |
| Per-case median of three | 1.2636× | 1.3273× | 1.0332× |

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.2636× | 17 |
| Rust | 75 | 1.3273× | 15 |
| Upstream Goose | 75 | 1.0332× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.22x | 1.26x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.91x | 1.00x | 1.41x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.52x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.05x | 1.63x | 1.19x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.33x | 1.55x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 1.29x | 1.57x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.72x | 0.85x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.85x | 1.11x |
| Standard Library & Data Structures | 9 | 1.00x | 1.35x | 1.40x | 1.51x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.72x | 1.52x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.38x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.90x | 0.99x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 492 ms / 48.7 KiB | 2324 ms / 1993.8 KiB | 518 ms / 94.9 KiB | 588 ms / 304.7 KiB |
| `02_int_crypto` | 509 ms / 32.6 KiB | 2084 ms / 1967.3 KiB | 503 ms / 94.7 KiB | 615 ms / 289.4 KiB |
| `03_parsing_codecs` | 426 ms / 33.0 KiB | 2191 ms / 1983.0 KiB | 745 ms / 99.0 KiB | 611 ms / 302.5 KiB |
| `04_sorting_search` | 439 ms / 41.0 KiB | 2229 ms / 1994.2 KiB | 526 ms / 91.2 KiB | 614 ms / 288.2 KiB |
| `05_graphs` | 231 ms / 33.2 KiB | 2132 ms / 1969.8 KiB | 483 ms / 90.6 KiB | 603 ms / 289.3 KiB |
| `06_stdlib_collections` | 538 ms / 41.2 KiB | 2482 ms / 2023.5 KiB | 662 ms / 99.0 KiB | 573 ms / 282.0 KiB |
| `07_numerical_linalg` | 471 ms / 49.0 KiB | 2047 ms / 1991.4 KiB | 404 ms / 86.7 KiB | 613 ms / 284.8 KiB |
| `08_codecs_hashing` | 195 ms / 24.7 KiB | 2150 ms / 1966.3 KiB | 393 ms / 86.5 KiB | 624 ms / 279.9 KiB |
| `09_dp_search` | 283 ms / 36.8 KiB | 2235 ms / 1975.4 KiB | 428 ms / 86.5 KiB | 649 ms / 282.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.427 ms | 1.777 ms | 2.407 ms | 3.244 ms | 2.27x | 1.83x | 1.35x |
| `nbody` | `optimized` | 2.151 ms | 2.301 ms | 2.434 ms | 3.244 ms | 1.51x | 1.41x | 1.33x |
| `mandelbrot` | `idiomatic` | 8.907 ms | 8.609 ms | 9.130 ms | 7.980 ms | 0.90x | 0.93x | 0.87x |
| `mandelbrot` | `optimized` | 622.40 us | 652.12 us | 1.386 ms | 376.81 us | 0.61x | 0.58x | 0.27x |
| `matmul` | `idiomatic` | 1.512 ms | 1.478 ms | 1.554 ms | 1.867 ms | 1.23x | 1.26x | 1.20x |
| `matmul` | `optimized` | 99.51 us | 144.80 us | 538.18 us | 122.24 us | 1.23x | 0.84x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.265 ms | 4.020 ms | 6.748 ms | 6.343 ms | 1.01x | 1.58x | 0.94x |
| `spectral_norm` | `optimized` | 1.988 ms | 1.955 ms | 6.538 ms | 1.492 ms | 0.75x | 0.76x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 491.45 us | 544.89 us | 630.47 us | 808.56 us | 1.65x | 1.48x | 1.28x |
| `raytrace_spheres` | `optimized` | 368.02 us | 444.07 us | 440.20 us | 604.14 us | 1.64x | 1.36x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 681.19 us | 717.51 us | 1.029 ms | 1.483 ms | 2.18x | 2.07x | 1.44x |
| `sieve` | `optimized` | 467.12 us | 492.73 us | 529.96 us | 515.17 us | 1.10x | 1.05x | 0.97x |
| `sha256` | `idiomatic` | 654.83 us | 773.75 us | 667.90 us | 1.134 ms | 1.73x | 1.47x | 1.70x |
| `sha256` | `optimized` | 640.13 us | 676.84 us | 648.32 us | 918.38 us | 1.43x | 1.36x | 1.42x |
| `chacha20` | `idiomatic` | 1.223 ms | 1.336 ms | 1.492 ms | 2.393 ms | 1.96x | 1.79x | 1.60x |
| `chacha20` | `optimized` | 185.49 us | 185.77 us | 531.14 us | 356.53 us | 1.92x | 1.92x | 0.67x |
| `fft` | `idiomatic` | 122.59 us | 134.04 us | 143.08 us | 179.63 us | 1.47x | 1.34x | 1.26x |
| `fft` | `optimized` | 88.98 us | 67.93 us | 119.34 us | 87.97 us | 0.99x | 1.30x | 0.74x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 112.81 us | 59.27 us | 68.46 us | 123.22 us | 1.09x | 2.08x | 1.80x |
| `json_parse` | `optimized` | 58.10 us | 57.07 us | 99.92 us | 80.84 us | 1.39x | 1.42x | 0.81x |
| `csv_parse` | `idiomatic` | 426.33 us | 577.66 us | 396.57 us | 695.94 us | 1.63x | 1.20x | 1.75x |
| `csv_parse` | `optimized` | 268.43 us | 274.73 us | 483.33 us | 418.26 us | 1.56x | 1.52x | 0.87x |
| `base64` | `idiomatic` | 217.90 us | 255.49 us | 257.98 us | 422.08 us | 1.94x | 1.65x | 1.64x |
| `base64` | `optimized` | 197.32 us | 202.41 us | 379.33 us | 234.28 us | 1.19x | 1.16x | 0.62x |
| `lz_compress` | `idiomatic` | 186.14 us | 242.62 us | 258.65 us | 335.86 us | 1.80x | 1.38x | 1.30x |
| `lz_compress` | `optimized` | 173.65 us | 173.28 us | 269.08 us | 206.37 us | 1.19x | 1.19x | 0.77x |
| `expr_eval` | `idiomatic` | 257.09 us | 232.66 us | 332.94 us | 658.70 us | 2.56x | 2.83x | 1.98x |
| `expr_eval` | `optimized` | 239.11 us | 298.28 us | 273.55 us | 439.95 us | 1.84x | 1.47x | 1.61x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.421 ms | 925.22 us | 1.330 ms | 2.463 ms | 0.33x | 2.66x | 1.85x |
| `sort_u64` | `optimized` | 625.55 us | 638.44 us | 759.02 us | 875.30 us | 1.40x | 1.37x | 1.15x |
| `sort_u32` | `idiomatic` | 7.233 ms | 903.00 us | 1.317 ms | 2.463 ms | 0.34x | 2.73x | 1.87x |
| `sort_u32` | `optimized` | 288.99 us | 292.82 us | 348.04 us | 431.74 us | 1.49x | 1.47x | 1.24x |
| `binary_search` | `idiomatic` | 6.196 ms | 1.933 ms | 6.342 ms | 7.238 ms | 1.17x | 3.75x | 1.14x |
| `binary_search` | `optimized` | 6.194 ms | 1.940 ms | 1.971 ms | 1.738 ms | 0.28x | 0.90x | 0.88x |
| `string_search` | `idiomatic` | 2.632 ms | 3.007 ms | 2.364 ms | 4.478 ms | 1.70x | 1.49x | 1.89x |
| `string_search` | `optimized` | 376.78 us | 376.16 us | 1.912 ms | 751.42 us | 1.99x | 2.00x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 913.25 us | 717.03 us | 692.62 us | 1.115 ms | 1.22x | 1.56x | 1.61x |
| `dijkstra` | `optimized` | 351.02 us | 356.99 us | 387.78 us | 141.70 us | 0.40x | 0.40x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.386 ms | 680.39 us | 954.95 us | 2.161 ms | 0.49x | 3.18x | 2.26x |
| `kruskal_mst` | `optimized` | 185.43 us | 207.64 us | 221.83 us | 316.45 us | 1.71x | 1.52x | 1.43x |
| `graph_scc_bfs` | `idiomatic` | 276.41 us | 353.88 us | 440.06 us | 779.96 us | 2.82x | 2.20x | 1.77x |
| `graph_scc_bfs` | `optimized` | 376.00 us | 261.01 us | 394.61 us | 594.05 us | 1.58x | 2.28x | 1.51x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.741 ms | 4.494 ms | 2.186 ms | 3.824 ms | 1.40x | 0.85x | 1.75x |
| `hashmap_u64` | `optimized` | 958.14 us | 1.062 ms | 1.067 ms | 1.311 ms | 1.37x | 1.23x | 1.23x |
| `hashmap_str` | `idiomatic` | 314.50 us | 1.249 ms | 312.06 us | 1.141 ms | 3.63x | 0.91x | 3.65x |
| `hashmap_str` | `optimized` | 120.38 us | 118.74 us | 238.74 us | 94.04 us | 0.78x | 0.79x | 0.39x |
| `btree_ordered` | `stdlib` | 3.873 ms | 3.542 ms | 4.061 ms | 4.926 ms | 1.27x | 1.39x | 1.21x |
| `bitset_ops` | `idiomatic` | 884.29 us | 942.89 us | 4.371 ms | 1.653 ms | 1.87x | 1.75x | 0.38x |
| `bitset_ops` | `optimized` | 162.42 us | 172.81 us | 397.84 us | 224.85 us | 1.38x | 1.30x | 0.57x |
| `lru_cache` | `stdlib` | 605.92 us | 1.861 ms | 900.36 us | 1.848 ms | 3.05x | 0.99x | 2.05x |
| `fenwick_tree` | `stdlib` | 3.615 ms | 2.296 ms | 2.299 ms | 2.775 ms | 0.77x | 1.21x | 1.21x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 110.98 us | 101.80 us | 205.59 us | 152.71 us | 1.38x | 1.50x | 0.74x |
| `lu_solve` | `optimized` | 83.52 us | 79.04 us | 195.82 us | 148.21 us | 1.77x | 1.88x | 0.76x |
| `conv2d_blur` | `idiomatic` | 257.43 us | 256.82 us | 600.16 us | 318.27 us | 1.24x | 1.24x | 0.53x |
| `conv2d_blur` | `optimized` | 104.33 us | 101.33 us | 201.58 us | 161.50 us | 1.55x | 1.59x | 0.80x |
| `prefix_hist` | `idiomatic` | 116.21 us | 175.93 us | 136.80 us | 284.30 us | 2.45x | 1.62x | 2.08x |
| `prefix_hist` | `optimized` | 82.83 us | 87.47 us | 89.88 us | 143.76 us | 1.74x | 1.64x | 1.60x |
| `monte_carlo_pi` | `idiomatic` | 3.538 ms | 2.623 ms | 3.850 ms | 4.154 ms | 1.17x | 1.58x | 1.08x |
| `monte_carlo_pi` | `optimized` | 847.13 us | 913.27 us | 2.385 ms | 1.062 ms | 1.25x | 1.16x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.773 ms | 1.711 ms | 1.733 ms | 1.736 ms | 0.98x | 1.01x | 1.00x |
| `crc32` | `optimized` | 568.32 us | 581.17 us | 590.79 us | 340.89 us | 0.60x | 0.59x | 0.58x |
| `xxhash64` | `idiomatic` | 140.85 us | 229.78 us | 351.05 us | 315.06 us | 2.24x | 1.37x | 0.90x |
| `xxhash64` | `optimized` | 43.52 us | 43.08 us | 184.13 us | 62.58 us | 1.44x | 1.45x | 0.34x |
| `varint_codec` | `idiomatic` | 1.064 ms | 1.255 ms | 1.267 ms | 1.640 ms | 1.54x | 1.31x | 1.29x |
| `varint_codec` | `optimized` | 741.91 us | 740.23 us | 727.61 us | 994.50 us | 1.34x | 1.34x | 1.37x |
| `utf8_count` | `idiomatic` | 157.99 us | 182.31 us | 127.10 us | 285.83 us | 1.81x | 1.57x | 2.25x |
| `utf8_count` | `optimized` | 55.47 us | 64.75 us | 71.27 us | 34.64 us | 0.62x | 0.53x | 0.49x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 281.39 us | 291.27 us | 227.87 us | 429.58 us | 1.53x | 1.47x | 1.89x |
| `knapsack_dp` | `optimized` | 187.27 us | 182.61 us | 175.08 us | 70.41 us | 0.38x | 0.39x | 0.40x |
| `edit_distance` | `idiomatic` | 519.25 us | 618.36 us | 265.53 us | 452.30 us | 0.87x | 0.73x | 1.70x |
| `edit_distance` | `optimized` | 11.31 us | 12.59 us | 11.99 us | 14.42 us | 1.28x | 1.15x | 1.20x |
| `nqueens_bt` | `idiomatic` | 25.439 ms | 27.741 ms | 25.746 ms | 47.430 ms | 1.86x | 1.71x | 1.84x |
| `nqueens_bt` | `optimized` | 4.013 ms | 4.177 ms | 3.840 ms | 2.425 ms | 0.60x | 0.58x | 0.63x |
| `astar_grid` | `idiomatic` | 1.488 ms | 1.077 ms | 1.413 ms | 1.854 ms | 1.25x | 1.72x | 1.31x |
| `astar_grid` | `optimized` | 856.90 us | 870.11 us | 944.48 us | 910.50 us | 1.06x | 1.05x | 0.96x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
