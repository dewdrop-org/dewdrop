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
| Clang C | 75 | 1.3095× | 15 |
| Rust | 75 | 1.3575× | 16 |
| Upstream Goose | 75 | 1.0583× | 28 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.24x | 1.31x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.93x | 1.01x | 1.46x |
| Best-Case Optimized | 36 | 1.00x | 1.01x | 1.53x | 1.17x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.68x | 1.24x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.30x | 1.75x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.30x | 1.58x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.75x | 0.86x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 1.11x |
| Standard Library & Data Structures | 9 | 1.00x | 1.34x | 1.41x | 1.53x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.73x | 1.55x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.13x | 1.38x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.06x | 0.90x | 1.11x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 455 ms / 48.7 KiB | 2129 ms / 1993.8 KiB | 477 ms / 94.9 KiB | 554 ms / 304.7 KiB |
| `02_int_crypto` | 494 ms / 32.6 KiB | 1894 ms / 1967.3 KiB | 473 ms / 94.7 KiB | 553 ms / 288.6 KiB |
| `03_parsing_codecs` | 406 ms / 33.0 KiB | 2014 ms / 1983.0 KiB | 709 ms / 99.0 KiB | 606 ms / 302.5 KiB |
| `04_sorting_search` | 447 ms / 41.0 KiB | 2173 ms / 1994.2 KiB | 498 ms / 91.2 KiB | 593 ms / 288.2 KiB |
| `05_graphs` | 237 ms / 33.2 KiB | 1915 ms / 1969.8 KiB | 444 ms / 90.6 KiB | 620 ms / 289.3 KiB |
| `06_stdlib_collections` | 502 ms / 41.2 KiB | 2708 ms / 2023.5 KiB | 724 ms / 99.0 KiB | 627 ms / 282.0 KiB |
| `07_numerical_linalg` | 537 ms / 49.0 KiB | 2377 ms / 1991.4 KiB | 416 ms / 86.7 KiB | 607 ms / 284.8 KiB |
| `08_codecs_hashing` | 194 ms / 24.7 KiB | 2040 ms / 1966.3 KiB | 338 ms / 86.5 KiB | 573 ms / 279.9 KiB |
| `09_dp_search` | 227 ms / 36.8 KiB | 1894 ms / 1975.4 KiB | 381 ms / 86.5 KiB | 556 ms / 282.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.361 ms | 1.770 ms | 2.323 ms | 3.415 ms | 2.51x | 1.93x | 1.47x |
| `nbody` | `optimized` | 2.072 ms | 2.200 ms | 2.378 ms | 3.201 ms | 1.54x | 1.45x | 1.35x |
| `mandelbrot` | `idiomatic` | 8.373 ms | 8.621 ms | 8.718 ms | 8.059 ms | 0.96x | 0.93x | 0.92x |
| `mandelbrot` | `optimized` | 591.37 us | 635.04 us | 1.385 ms | 385.76 us | 0.65x | 0.61x | 0.28x |
| `matmul` | `idiomatic` | 1.460 ms | 1.510 ms | 1.868 ms | 1.881 ms | 1.29x | 1.25x | 1.01x |
| `matmul` | `optimized` | 96.97 us | 147.32 us | 538.44 us | 123.68 us | 1.28x | 0.84x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.192 ms | 4.024 ms | 6.584 ms | 6.300 ms | 1.02x | 1.57x | 0.96x |
| `spectral_norm` | `optimized` | 1.879 ms | 1.895 ms | 6.335 ms | 1.482 ms | 0.79x | 0.78x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 478.79 us | 521.57 us | 605.22 us | 807.66 us | 1.69x | 1.55x | 1.33x |
| `raytrace_spheres` | `optimized` | 365.44 us | 422.09 us | 424.17 us | 583.55 us | 1.60x | 1.38x | 1.38x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 664.31 us | 683.17 us | 999.17 us | 1.752 ms | 2.64x | 2.56x | 1.75x |
| `sieve` | `optimized` | 458.88 us | 473.98 us | 515.40 us | 503.94 us | 1.10x | 1.06x | 0.98x |
| `sha256` | `idiomatic` | 677.01 us | 756.86 us | 646.25 us | 1.128 ms | 1.67x | 1.49x | 1.75x |
| `sha256` | `optimized` | 630.06 us | 666.77 us | 637.77 us | 949.38 us | 1.51x | 1.42x | 1.49x |
| `chacha20` | `idiomatic` | 1.188 ms | 1.290 ms | 1.473 ms | 2.377 ms | 2.00x | 1.84x | 1.61x |
| `chacha20` | `optimized` | 179.87 us | 178.69 us | 521.25 us | 343.31 us | 1.91x | 1.92x | 0.66x |
| `fft` | `idiomatic` | 119.03 us | 133.62 us | 133.24 us | 273.66 us | 2.30x | 2.05x | 2.05x |
| `fft` | `optimized` | 85.56 us | 69.14 us | 109.25 us | 115.78 us | 1.35x | 1.67x | 1.06x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 110.31 us | 59.76 us | 67.69 us | 122.77 us | 1.11x | 2.05x | 1.81x |
| `json_parse` | `optimized` | 57.18 us | 56.47 us | 98.04 us | 80.02 us | 1.40x | 1.42x | 0.82x |
| `csv_parse` | `idiomatic` | 416.43 us | 565.23 us | 391.44 us | 687.79 us | 1.65x | 1.22x | 1.76x |
| `csv_parse` | `optimized` | 263.41 us | 278.38 us | 474.77 us | 414.46 us | 1.57x | 1.49x | 0.87x |
| `base64` | `idiomatic` | 215.22 us | 256.19 us | 259.85 us | 420.79 us | 1.96x | 1.64x | 1.62x |
| `base64` | `optimized` | 195.21 us | 203.04 us | 378.57 us | 232.44 us | 1.19x | 1.14x | 0.61x |
| `lz_compress` | `idiomatic` | 182.82 us | 244.33 us | 264.88 us | 343.56 us | 1.88x | 1.41x | 1.30x |
| `lz_compress` | `optimized` | 171.81 us | 175.36 us | 273.86 us | 204.79 us | 1.19x | 1.17x | 0.75x |
| `expr_eval` | `idiomatic` | 256.48 us | 233.08 us | 331.85 us | 650.71 us | 2.54x | 2.79x | 1.96x |
| `expr_eval` | `optimized` | 241.37 us | 297.12 us | 273.11 us | 434.31 us | 1.80x | 1.46x | 1.59x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.375 ms | 920.41 us | 1.397 ms | 2.432 ms | 0.33x | 2.64x | 1.74x |
| `sort_u64` | `optimized` | 617.53 us | 638.28 us | 798.18 us | 872.72 us | 1.41x | 1.37x | 1.09x |
| `sort_u32` | `idiomatic` | 7.236 ms | 903.34 us | 1.373 ms | 2.468 ms | 0.34x | 2.73x | 1.80x |
| `sort_u32` | `optimized` | 287.99 us | 287.32 us | 358.09 us | 433.92 us | 1.51x | 1.51x | 1.21x |
| `binary_search` | `idiomatic` | 5.985 ms | 1.990 ms | 6.493 ms | 7.221 ms | 1.21x | 3.63x | 1.11x |
| `binary_search` | `optimized` | 5.987 ms | 1.913 ms | 2.075 ms | 1.707 ms | 0.29x | 0.89x | 0.82x |
| `string_search` | `idiomatic` | 2.629 ms | 3.008 ms | 2.398 ms | 4.498 ms | 1.71x | 1.50x | 1.88x |
| `string_search` | `optimized` | 366.34 us | 407.06 us | 1.947 ms | 750.23 us | 2.05x | 1.84x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 917.48 us | 706.13 us | 686.02 us | 1.113 ms | 1.21x | 1.58x | 1.62x |
| `dijkstra` | `optimized` | 345.44 us | 354.97 us | 378.39 us | 143.71 us | 0.42x | 0.40x | 0.38x |
| `kruskal_mst` | `idiomatic` | 4.355 ms | 664.43 us | 949.99 us | 2.104 ms | 0.48x | 3.17x | 2.21x |
| `kruskal_mst` | `optimized` | 178.45 us | 207.96 us | 218.93 us | 310.88 us | 1.74x | 1.49x | 1.42x |
| `graph_scc_bfs` | `idiomatic` | 268.39 us | 343.27 us | 435.81 us | 761.83 us | 2.84x | 2.22x | 1.75x |
| `graph_scc_bfs` | `optimized` | 368.50 us | 248.05 us | 399.68 us | 585.13 us | 1.59x | 2.36x | 1.46x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.738 ms | 4.500 ms | 2.139 ms | 3.876 ms | 1.42x | 0.86x | 1.81x |
| `hashmap_u64` | `optimized` | 958.52 us | 1.057 ms | 1.042 ms | 1.310 ms | 1.37x | 1.24x | 1.26x |
| `hashmap_str` | `idiomatic` | 313.48 us | 1.255 ms | 307.43 us | 1.132 ms | 3.61x | 0.90x | 3.68x |
| `hashmap_str` | `optimized` | 121.00 us | 122.16 us | 239.60 us | 106.38 us | 0.88x | 0.87x | 0.44x |
| `btree_ordered` | `stdlib` | 3.871 ms | 3.512 ms | 4.060 ms | 4.967 ms | 1.28x | 1.41x | 1.22x |
| `bitset_ops` | `idiomatic` | 888.48 us | 924.57 us | 4.450 ms | 1.654 ms | 1.86x | 1.79x | 0.37x |
| `bitset_ops` | `optimized` | 166.48 us | 169.47 us | 400.03 us | 225.75 us | 1.36x | 1.33x | 0.56x |
| `lru_cache` | `stdlib` | 610.53 us | 1.863 ms | 959.52 us | 1.825 ms | 2.99x | 0.98x | 1.90x |
| `fenwick_tree` | `stdlib` | 3.616 ms | 2.297 ms | 2.430 ms | 2.801 ms | 0.77x | 1.22x | 1.15x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.00 us | 101.79 us | 206.83 us | 158.06 us | 1.49x | 1.55x | 0.76x |
| `lu_solve` | `optimized` | 83.17 us | 78.52 us | 189.20 us | 154.77 us | 1.86x | 1.97x | 0.82x |
| `conv2d_blur` | `idiomatic` | 255.04 us | 257.73 us | 574.80 us | 321.16 us | 1.26x | 1.25x | 0.56x |
| `conv2d_blur` | `optimized` | 103.31 us | 105.33 us | 198.11 us | 155.25 us | 1.50x | 1.47x | 0.78x |
| `prefix_hist` | `idiomatic` | 115.79 us | 176.93 us | 137.57 us | 279.43 us | 2.41x | 1.58x | 2.03x |
| `prefix_hist` | `optimized` | 82.98 us | 86.17 us | 91.67 us | 145.20 us | 1.75x | 1.69x | 1.58x |
| `monte_carlo_pi` | `idiomatic` | 3.533 ms | 2.620 ms | 3.890 ms | 4.286 ms | 1.21x | 1.64x | 1.10x |
| `monte_carlo_pi` | `optimized` | 845.84 us | 912.15 us | 2.428 ms | 1.073 ms | 1.27x | 1.18x | 0.44x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.681 ms | 1.736 ms | 1.688 ms | 1.717 ms | 1.02x | 0.99x | 1.02x |
| `crc32` | `optimized` | 543.43 us | 569.83 us | 583.90 us | 333.54 us | 0.61x | 0.59x | 0.57x |
| `xxhash64` | `idiomatic` | 138.69 us | 225.78 us | 342.44 us | 315.09 us | 2.27x | 1.40x | 0.92x |
| `xxhash64` | `optimized` | 41.74 us | 41.71 us | 181.07 us | 59.98 us | 1.44x | 1.44x | 0.33x |
| `varint_codec` | `idiomatic` | 1.052 ms | 1.230 ms | 1.227 ms | 1.597 ms | 1.52x | 1.30x | 1.30x |
| `varint_codec` | `optimized` | 741.02 us | 724.44 us | 724.32 us | 971.23 us | 1.31x | 1.34x | 1.34x |
| `utf8_count` | `idiomatic` | 158.25 us | 184.50 us | 125.76 us | 280.19 us | 1.77x | 1.52x | 2.23x |
| `utf8_count` | `optimized` | 56.03 us | 64.79 us | 70.71 us | 33.20 us | 0.59x | 0.51x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 277.95 us | 288.96 us | 226.83 us | 455.29 us | 1.64x | 1.58x | 2.01x |
| `knapsack_dp` | `optimized` | 182.29 us | 186.96 us | 174.66 us | 128.93 us | 0.71x | 0.69x | 0.74x |
| `edit_distance` | `idiomatic` | 514.08 us | 645.48 us | 278.84 us | 455.77 us | 0.89x | 0.71x | 1.63x |
| `edit_distance` | `optimized` | 11.17 us | 13.68 us | 11.82 us | 14.77 us | 1.32x | 1.08x | 1.25x |
| `nqueens_bt` | `idiomatic` | 25.193 ms | 27.562 ms | 25.570 ms | 48.399 ms | 1.92x | 1.76x | 1.89x |
| `nqueens_bt` | `optimized` | 3.967 ms | 4.104 ms | 3.838 ms | 2.490 ms | 0.63x | 0.61x | 0.65x |
| `astar_grid` | `idiomatic` | 1.479 ms | 1.338 ms | 1.376 ms | 1.897 ms | 1.28x | 1.42x | 1.38x |
| `astar_grid` | `optimized` | 861.81 us | 846.77 us | 915.60 us | 930.78 us | 1.08x | 1.10x | 1.02x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
