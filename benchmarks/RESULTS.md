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
| Clang C | 75 | 1.2673× | 15 |
| Rust | 75 | 1.3385× | 14 |
| Upstream Goose | 75 | 1.0345× | 31 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.23x | 1.27x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.91x | 1.01x | 1.42x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.52x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.02x | 1.63x | 1.17x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.35x | 1.60x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 1.29x | 1.61x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.85x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.86x | 1.13x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.39x | 1.51x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.73x | 1.53x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.11x | 1.36x | 1.19x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.99x | 0.89x | 0.96x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 430 ms / 48.7 KiB | 2036 ms / 1993.8 KiB | 481 ms / 94.9 KiB | 619 ms / 303.1 KiB |
| `02_int_crypto` | 463 ms / 32.6 KiB | 1908 ms / 1967.3 KiB | 475 ms / 94.7 KiB | 550 ms / 286.8 KiB |
| `03_parsing_codecs` | 387 ms / 33.0 KiB | 1943 ms / 1983.0 KiB | 658 ms / 99.0 KiB | 562 ms / 299.1 KiB |
| `04_sorting_search` | 439 ms / 41.0 KiB | 2181 ms / 1994.2 KiB | 485 ms / 91.2 KiB | 556 ms / 286.8 KiB |
| `05_graphs` | 210 ms / 33.2 KiB | 1790 ms / 1969.8 KiB | 428 ms / 90.6 KiB | 559 ms / 287.8 KiB |
| `06_stdlib_collections` | 476 ms / 41.2 KiB | 2185 ms / 2023.5 KiB | 629 ms / 99.0 KiB | 556 ms / 280.1 KiB |
| `07_numerical_linalg` | 474 ms / 49.0 KiB | 1937 ms / 1991.4 KiB | 400 ms / 86.7 KiB | 591 ms / 283.2 KiB |
| `08_codecs_hashing` | 196 ms / 24.7 KiB | 1815 ms / 1966.3 KiB | 322 ms / 86.5 KiB | 560 ms / 278.2 KiB |
| `09_dp_search` | 221 ms / 36.8 KiB | 1809 ms / 1975.4 KiB | 378 ms / 86.5 KiB | 557 ms / 280.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.359 ms | 1.855 ms | 2.326 ms | 3.271 ms | 2.41x | 1.76x | 1.41x |
| `nbody` | `optimized` | 2.067 ms | 2.209 ms | 2.370 ms | 3.295 ms | 1.59x | 1.49x | 1.39x |
| `mandelbrot` | `idiomatic` | 8.361 ms | 8.585 ms | 8.682 ms | 8.143 ms | 0.97x | 0.95x | 0.94x |
| `mandelbrot` | `optimized` | 590.55 us | 632.64 us | 1.364 ms | 377.09 us | 0.64x | 0.60x | 0.28x |
| `matmul` | `idiomatic` | 1.450 ms | 1.493 ms | 1.901 ms | 1.823 ms | 1.26x | 1.22x | 0.96x |
| `matmul` | `optimized` | 96.49 us | 147.37 us | 549.91 us | 120.70 us | 1.25x | 0.82x | 0.22x |
| `spectral_norm` | `idiomatic` | 5.985 ms | 3.972 ms | 6.769 ms | 6.272 ms | 1.05x | 1.58x | 0.93x |
| `spectral_norm` | `optimized` | 1.919 ms | 1.888 ms | 6.485 ms | 1.473 ms | 0.77x | 0.78x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 591.76 us | 517.20 us | 630.00 us | 813.97 us | 1.38x | 1.57x | 1.29x |
| `raytrace_spheres` | `optimized` | 485.11 us | 431.18 us | 440.29 us | 583.72 us | 1.20x | 1.35x | 1.33x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 640.67 us | 695.48 us | 995.21 us | 1.512 ms | 2.36x | 2.17x | 1.52x |
| `sieve` | `optimized` | 451.74 us | 471.23 us | 514.16 us | 508.57 us | 1.13x | 1.08x | 0.99x |
| `sha256` | `idiomatic` | 653.86 us | 739.75 us | 678.91 us | 1.130 ms | 1.73x | 1.53x | 1.66x |
| `sha256` | `optimized` | 614.11 us | 670.63 us | 646.14 us | 913.87 us | 1.49x | 1.36x | 1.41x |
| `chacha20` | `idiomatic` | 1.186 ms | 1.285 ms | 1.476 ms | 2.371 ms | 2.00x | 1.85x | 1.61x |
| `chacha20` | `optimized` | 177.97 us | 178.19 us | 523.63 us | 343.73 us | 1.93x | 1.93x | 0.66x |
| `fft` | `idiomatic` | 118.39 us | 129.29 us | 137.64 us | 178.33 us | 1.51x | 1.38x | 1.30x |
| `fft` | `optimized` | 85.37 us | 64.68 us | 113.29 us | 90.98 us | 1.07x | 1.41x | 0.80x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 115.96 us | 60.84 us | 69.14 us | 160.86 us | 1.39x | 2.64x | 2.33x |
| `json_parse` | `optimized` | 58.93 us | 58.56 us | 99.22 us | 82.73 us | 1.40x | 1.41x | 0.83x |
| `csv_parse` | `idiomatic` | 451.57 us | 581.28 us | 400.15 us | 616.87 us | 1.37x | 1.06x | 1.54x |
| `csv_parse` | `optimized` | 277.51 us | 293.22 us | 489.29 us | 429.56 us | 1.55x | 1.46x | 0.88x |
| `base64` | `idiomatic` | 226.84 us | 268.74 us | 270.91 us | 463.84 us | 2.04x | 1.73x | 1.71x |
| `base64` | `optimized` | 206.76 us | 212.82 us | 403.49 us | 258.05 us | 1.25x | 1.21x | 0.64x |
| `lz_compress` | `idiomatic` | 193.31 us | 257.99 us | 268.86 us | 345.19 us | 1.79x | 1.34x | 1.28x |
| `lz_compress` | `optimized` | 179.39 us | 181.06 us | 276.93 us | 213.50 us | 1.19x | 1.18x | 0.77x |
| `expr_eval` | `idiomatic` | 265.59 us | 239.81 us | 361.01 us | 691.57 us | 2.60x | 2.88x | 1.92x |
| `expr_eval` | `optimized` | 248.74 us | 285.85 us | 286.84 us | 489.86 us | 1.97x | 1.71x | 1.71x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.670 ms | 972.13 us | 1.362 ms | 2.519 ms | 0.33x | 2.59x | 1.85x |
| `sort_u64` | `optimized` | 646.41 us | 669.35 us | 778.48 us | 901.55 us | 1.39x | 1.35x | 1.16x |
| `sort_u32` | `idiomatic` | 7.465 ms | 936.40 us | 1.360 ms | 2.489 ms | 0.33x | 2.66x | 1.83x |
| `sort_u32` | `optimized` | 299.76 us | 297.00 us | 364.42 us | 453.64 us | 1.51x | 1.53x | 1.24x |
| `binary_search` | `idiomatic` | 6.148 ms | 2.049 ms | 6.741 ms | 7.672 ms | 1.25x | 3.74x | 1.14x |
| `binary_search` | `optimized` | 6.263 ms | 1.996 ms | 2.108 ms | 1.702 ms | 0.27x | 0.85x | 0.81x |
| `string_search` | `idiomatic` | 2.746 ms | 3.091 ms | 2.503 ms | 4.691 ms | 1.71x | 1.52x | 1.87x |
| `string_search` | `optimized` | 383.05 us | 404.94 us | 2.042 ms | 781.03 us | 2.04x | 1.93x | 0.38x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 921.10 us | 724.14 us | 721.26 us | 1.147 ms | 1.24x | 1.58x | 1.59x |
| `dijkstra` | `optimized` | 356.27 us | 369.06 us | 399.87 us | 151.43 us | 0.43x | 0.41x | 0.38x |
| `kruskal_mst` | `idiomatic` | 4.512 ms | 701.66 us | 977.38 us | 2.257 ms | 0.50x | 3.22x | 2.31x |
| `kruskal_mst` | `optimized` | 185.93 us | 211.28 us | 227.21 us | 331.08 us | 1.78x | 1.57x | 1.46x |
| `graph_scc_bfs` | `idiomatic` | 278.41 us | 366.37 us | 450.08 us | 787.15 us | 2.83x | 2.15x | 1.75x |
| `graph_scc_bfs` | `optimized` | 384.36 us | 269.97 us | 404.07 us | 594.16 us | 1.55x | 2.20x | 1.47x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.913 ms | 4.761 ms | 2.287 ms | 4.010 ms | 1.38x | 0.84x | 1.75x |
| `hashmap_u64` | `optimized` | 989.74 us | 1.104 ms | 1.107 ms | 1.341 ms | 1.35x | 1.21x | 1.21x |
| `hashmap_str` | `idiomatic` | 325.75 us | 1.293 ms | 329.58 us | 1.243 ms | 3.82x | 0.96x | 3.77x |
| `hashmap_str` | `optimized` | 123.13 us | 121.95 us | 250.49 us | 96.45 us | 0.78x | 0.79x | 0.39x |
| `btree_ordered` | `stdlib` | 4.047 ms | 3.695 ms | 4.141 ms | 5.239 ms | 1.29x | 1.42x | 1.27x |
| `bitset_ops` | `idiomatic` | 951.58 us | 961.58 us | 4.424 ms | 1.737 ms | 1.83x | 1.81x | 0.39x |
| `bitset_ops` | `optimized` | 175.86 us | 186.15 us | 410.39 us | 244.30 us | 1.39x | 1.31x | 0.60x |
| `lru_cache` | `stdlib` | 654.33 us | 1.931 ms | 959.46 us | 1.988 ms | 3.04x | 1.03x | 2.07x |
| `fenwick_tree` | `stdlib` | 3.847 ms | 2.454 ms | 2.611 ms | 2.857 ms | 0.74x | 1.16x | 1.09x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 110.09 us | 106.80 us | 234.42 us | 158.22 us | 1.44x | 1.48x | 0.67x |
| `lu_solve` | `optimized` | 86.34 us | 81.89 us | 202.22 us | 154.04 us | 1.78x | 1.88x | 0.76x |
| `conv2d_blur` | `idiomatic` | 264.18 us | 267.14 us | 601.02 us | 329.18 us | 1.25x | 1.23x | 0.55x |
| `conv2d_blur` | `optimized` | 106.39 us | 106.47 us | 203.54 us | 160.22 us | 1.51x | 1.50x | 0.79x |
| `prefix_hist` | `idiomatic` | 122.77 us | 182.29 us | 139.25 us | 292.60 us | 2.38x | 1.61x | 2.10x |
| `prefix_hist` | `optimized` | 85.81 us | 89.07 us | 94.55 us | 164.23 us | 1.91x | 1.84x | 1.74x |
| `monte_carlo_pi` | `idiomatic` | 3.783 ms | 2.786 ms | 3.978 ms | 4.258 ms | 1.13x | 1.53x | 1.07x |
| `monte_carlo_pi` | `optimized` | 904.66 us | 969.93 us | 2.525 ms | 1.126 ms | 1.24x | 1.16x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.806 ms | 1.792 ms | 1.823 ms | 1.824 ms | 1.01x | 1.02x | 1.00x |
| `crc32` | `optimized` | 566.91 us | 585.37 us | 620.21 us | 354.84 us | 0.63x | 0.61x | 0.57x |
| `xxhash64` | `idiomatic` | 143.97 us | 235.04 us | 355.99 us | 336.01 us | 2.33x | 1.43x | 0.94x |
| `xxhash64` | `optimized` | 44.47 us | 43.69 us | 187.68 us | 62.30 us | 1.40x | 1.43x | 0.33x |
| `varint_codec` | `idiomatic` | 1.131 ms | 1.292 ms | 1.275 ms | 1.689 ms | 1.49x | 1.31x | 1.32x |
| `varint_codec` | `optimized` | 802.83 us | 747.29 us | 747.21 us | 1.031 ms | 1.28x | 1.38x | 1.38x |
| `utf8_count` | `idiomatic` | 170.58 us | 196.87 us | 129.96 us | 302.40 us | 1.77x | 1.54x | 2.33x |
| `utf8_count` | `optimized` | 58.96 us | 65.85 us | 73.56 us | 34.51 us | 0.59x | 0.52x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 290.66 us | 287.81 us | 230.07 us | 465.57 us | 1.60x | 1.62x | 2.02x |
| `knapsack_dp` | `optimized` | 190.49 us | 181.11 us | 174.83 us | 68.59 us | 0.36x | 0.38x | 0.39x |
| `edit_distance` | `idiomatic` | 515.53 us | 610.31 us | 277.44 us | 415.14 us | 0.81x | 0.68x | 1.50x |
| `edit_distance` | `optimized` | 11.49 us | 12.13 us | 11.81 us | 13.81 us | 1.20x | 1.14x | 1.17x |
| `nqueens_bt` | `idiomatic` | 25.538 ms | 27.509 ms | 25.539 ms | 40.966 ms | 1.60x | 1.49x | 1.60x |
| `nqueens_bt` | `optimized` | 3.966 ms | 4.117 ms | 3.791 ms | 2.436 ms | 0.61x | 0.59x | 0.64x |
| `astar_grid` | `idiomatic` | 1.485 ms | 1.055 ms | 1.379 ms | 1.867 ms | 1.26x | 1.77x | 1.35x |
| `astar_grid` | `optimized` | 852.02 us | 843.90 us | 913.39 us | 903.06 us | 1.06x | 1.07x | 0.99x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
