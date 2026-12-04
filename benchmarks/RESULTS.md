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
| Clang C | 75 | 1.2766× | 16 |
| Rust | 75 | 1.3360× | 16 |
| Upstream Goose | 75 | 1.0462× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.22x | 1.28x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.00x | 1.44x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.51x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.63x | 1.21x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.05x | 1.34x | 1.59x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.30x | 1.66x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.75x | 0.85x |
| Graph Algorithms | 6 | 1.00x | 0.67x | 0.82x | 1.07x |
| Standard Library & Data Structures | 9 | 1.00x | 1.37x | 1.38x | 1.51x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.71x | 1.58x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.13x | 1.34x | 1.17x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.99x | 0.88x | 0.99x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 452 ms / 48.7 KiB | 2325 ms / 1993.8 KiB | 476 ms / 94.9 KiB | 574 ms / 303.2 KiB |
| `02_int_crypto` | 458 ms / 32.6 KiB | 1994 ms / 1967.3 KiB | 526 ms / 94.7 KiB | 555 ms / 286.9 KiB |
| `03_parsing_codecs` | 389 ms / 33.0 KiB | 2014 ms / 1983.0 KiB | 673 ms / 99.0 KiB | 556 ms / 298.9 KiB |
| `04_sorting_search` | 408 ms / 41.0 KiB | 2016 ms / 1994.2 KiB | 481 ms / 91.2 KiB | 573 ms / 286.9 KiB |
| `05_graphs` | 208 ms / 33.2 KiB | 1847 ms / 1969.8 KiB | 427 ms / 90.6 KiB | 553 ms / 287.9 KiB |
| `06_stdlib_collections` | 447 ms / 41.2 KiB | 2240 ms / 2023.5 KiB | 717 ms / 99.0 KiB | 641 ms / 280.2 KiB |
| `07_numerical_linalg` | 459 ms / 49.0 KiB | 1957 ms / 1991.4 KiB | 377 ms / 86.7 KiB | 549 ms / 283.2 KiB |
| `08_codecs_hashing` | 182 ms / 24.7 KiB | 1968 ms / 1966.3 KiB | 327 ms / 86.5 KiB | 555 ms / 278.3 KiB |
| `09_dp_search` | 223 ms / 36.8 KiB | 1909 ms / 1975.4 KiB | 385 ms / 86.5 KiB | 553 ms / 281.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.356 ms | 1.766 ms | 2.320 ms | 3.173 ms | 2.34x | 1.80x | 1.37x |
| `nbody` | `optimized` | 2.068 ms | 2.184 ms | 2.367 ms | 3.191 ms | 1.54x | 1.46x | 1.35x |
| `mandelbrot` | `idiomatic` | 8.356 ms | 8.730 ms | 8.671 ms | 7.884 ms | 0.94x | 0.90x | 0.91x |
| `mandelbrot` | `optimized` | 607.41 us | 643.43 us | 1.355 ms | 375.39 us | 0.62x | 0.58x | 0.28x |
| `matmul` | `idiomatic` | 1.445 ms | 1.490 ms | 1.471 ms | 1.659 ms | 1.15x | 1.11x | 1.13x |
| `matmul` | `optimized` | 96.25 us | 143.44 us | 529.24 us | 121.08 us | 1.26x | 0.84x | 0.23x |
| `spectral_norm` | `idiomatic` | 5.978 ms | 3.972 ms | 6.513 ms | 6.314 ms | 1.06x | 1.59x | 0.97x |
| `spectral_norm` | `optimized` | 1.893 ms | 1.887 ms | 6.236 ms | 1.497 ms | 0.79x | 0.79x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 476.26 us | 516.35 us | 607.11 us | 809.97 us | 1.70x | 1.57x | 1.33x |
| `raytrace_spheres` | `optimized` | 364.13 us | 419.40 us | 424.47 us | 578.53 us | 1.59x | 1.38x | 1.36x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 645.76 us | 687.25 us | 1.031 ms | 1.754 ms | 2.72x | 2.55x | 1.70x |
| `sieve` | `optimized` | 451.23 us | 475.48 us | 524.11 us | 511.85 us | 1.13x | 1.08x | 0.98x |
| `sha256` | `idiomatic` | 633.13 us | 739.03 us | 671.07 us | 1.125 ms | 1.78x | 1.52x | 1.68x |
| `sha256` | `optimized` | 616.65 us | 678.85 us | 655.57 us | 911.37 us | 1.48x | 1.34x | 1.39x |
| `chacha20` | `idiomatic` | 1.214 ms | 1.349 ms | 1.477 ms | 2.385 ms | 1.96x | 1.77x | 1.61x |
| `chacha20` | `optimized` | 179.26 us | 187.40 us | 521.98 us | 361.07 us | 2.01x | 1.93x | 0.69x |
| `fft` | `idiomatic` | 124.68 us | 138.14 us | 137.24 us | 170.83 us | 1.37x | 1.24x | 1.24x |
| `fft` | `optimized` | 90.30 us | 70.65 us | 113.17 us | 84.06 us | 0.93x | 1.19x | 0.74x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 109.52 us | 58.47 us | 70.62 us | 151.91 us | 1.39x | 2.60x | 2.15x |
| `json_parse` | `optimized` | 57.00 us | 56.13 us | 100.07 us | 79.74 us | 1.40x | 1.42x | 0.80x |
| `csv_parse` | `idiomatic` | 422.16 us | 559.81 us | 392.65 us | 791.95 us | 1.88x | 1.41x | 2.02x |
| `csv_parse` | `optimized` | 262.43 us | 273.54 us | 470.52 us | 412.57 us | 1.57x | 1.51x | 0.88x |
| `base64` | `idiomatic` | 215.25 us | 258.87 us | 256.40 us | 419.47 us | 1.95x | 1.62x | 1.64x |
| `base64` | `optimized` | 194.27 us | 201.50 us | 373.82 us | 231.44 us | 1.19x | 1.15x | 0.62x |
| `lz_compress` | `idiomatic` | 180.79 us | 242.48 us | 259.92 us | 350.00 us | 1.94x | 1.44x | 1.35x |
| `lz_compress` | `optimized` | 168.25 us | 175.58 us | 269.63 us | 205.50 us | 1.22x | 1.17x | 0.76x |
| `expr_eval` | `idiomatic` | 254.45 us | 231.59 us | 325.86 us | 703.28 us | 2.76x | 3.04x | 2.16x |
| `expr_eval` | `optimized` | 241.40 us | 296.33 us | 268.51 us | 444.84 us | 1.84x | 1.50x | 1.66x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.331 ms | 918.43 us | 1.321 ms | 2.456 ms | 0.34x | 2.67x | 1.86x |
| `sort_u64` | `optimized` | 605.80 us | 625.64 us | 750.13 us | 868.47 us | 1.43x | 1.39x | 1.16x |
| `sort_u32` | `idiomatic` | 7.220 ms | 899.06 us | 1.310 ms | 2.407 ms | 0.33x | 2.68x | 1.84x |
| `sort_u32` | `optimized` | 289.93 us | 288.66 us | 344.23 us | 432.52 us | 1.49x | 1.50x | 1.26x |
| `binary_search` | `idiomatic` | 5.957 ms | 1.895 ms | 6.704 ms | 7.258 ms | 1.22x | 3.83x | 1.08x |
| `binary_search` | `optimized` | 5.976 ms | 1.877 ms | 2.132 ms | 1.612 ms | 0.27x | 0.86x | 0.76x |
| `string_search` | `idiomatic` | 2.624 ms | 2.980 ms | 2.502 ms | 4.463 ms | 1.70x | 1.50x | 1.78x |
| `string_search` | `optimized` | 365.04 us | 370.56 us | 2.080 ms | 727.20 us | 1.99x | 1.96x | 0.35x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 952.96 us | 696.07 us | 682.07 us | 1.096 ms | 1.15x | 1.57x | 1.61x |
| `dijkstra` | `optimized` | 367.52 us | 346.78 us | 385.01 us | 143.41 us | 0.39x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.579 ms | 666.91 us | 948.12 us | 2.090 ms | 0.46x | 3.13x | 2.20x |
| `kruskal_mst` | `optimized` | 184.25 us | 201.88 us | 218.59 us | 314.94 us | 1.71x | 1.56x | 1.44x |
| `graph_scc_bfs` | `idiomatic` | 283.12 us | 351.32 us | 438.53 us | 798.07 us | 2.82x | 2.27x | 1.82x |
| `graph_scc_bfs` | `optimized` | 385.35 us | 251.56 us | 397.72 us | 572.70 us | 1.49x | 2.28x | 1.44x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.768 ms | 4.491 ms | 2.141 ms | 3.826 ms | 1.38x | 0.85x | 1.79x |
| `hashmap_u64` | `optimized` | 964.97 us | 1.094 ms | 1.048 ms | 1.298 ms | 1.34x | 1.19x | 1.24x |
| `hashmap_str` | `idiomatic` | 319.46 us | 1.270 ms | 306.75 us | 1.135 ms | 3.55x | 0.89x | 3.70x |
| `hashmap_str` | `optimized` | 121.64 us | 126.78 us | 240.62 us | 91.75 us | 0.75x | 0.72x | 0.38x |
| `btree_ordered` | `stdlib` | 3.881 ms | 3.631 ms | 3.999 ms | 4.934 ms | 1.27x | 1.36x | 1.23x |
| `bitset_ops` | `idiomatic` | 875.25 us | 945.62 us | 4.186 ms | 1.650 ms | 1.89x | 1.75x | 0.39x |
| `bitset_ops` | `optimized` | 163.03 us | 175.41 us | 390.64 us | 230.50 us | 1.41x | 1.31x | 0.59x |
| `lru_cache` | `stdlib` | 614.61 us | 1.914 ms | 906.57 us | 1.827 ms | 2.97x | 0.95x | 2.02x |
| `fenwick_tree` | `stdlib` | 3.581 ms | 2.435 ms | 2.341 ms | 2.843 ms | 0.79x | 1.17x | 1.21x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 105.53 us | 103.22 us | 205.13 us | 151.21 us | 1.43x | 1.46x | 0.74x |
| `lu_solve` | `optimized` | 82.96 us | 80.22 us | 189.08 us | 146.99 us | 1.77x | 1.83x | 0.78x |
| `conv2d_blur` | `idiomatic` | 254.14 us | 256.98 us | 578.64 us | 313.71 us | 1.23x | 1.22x | 0.54x |
| `conv2d_blur` | `optimized` | 103.73 us | 101.70 us | 193.93 us | 153.16 us | 1.48x | 1.51x | 0.79x |
| `prefix_hist` | `idiomatic` | 115.85 us | 176.78 us | 135.10 us | 319.92 us | 2.76x | 1.81x | 2.37x |
| `prefix_hist` | `optimized` | 82.42 us | 86.89 us | 89.07 us | 170.62 us | 2.07x | 1.96x | 1.92x |
| `monte_carlo_pi` | `idiomatic` | 3.523 ms | 2.613 ms | 3.807 ms | 4.118 ms | 1.17x | 1.58x | 1.08x |
| `monte_carlo_pi` | `optimized` | 846.88 us | 910.85 us | 2.357 ms | 1.076 ms | 1.27x | 1.18x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.686 ms | 1.826 ms | 1.686 ms | 1.716 ms | 1.02x | 0.94x | 1.02x |
| `crc32` | `optimized` | 543.53 us | 586.74 us | 582.79 us | 340.44 us | 0.63x | 0.58x | 0.58x |
| `xxhash64` | `idiomatic` | 138.44 us | 240.12 us | 343.38 us | 312.91 us | 2.26x | 1.30x | 0.91x |
| `xxhash64` | `optimized` | 41.70 us | 44.22 us | 182.17 us | 59.72 us | 1.43x | 1.35x | 0.33x |
| `varint_codec` | `idiomatic` | 1.053 ms | 1.246 ms | 1.253 ms | 1.604 ms | 1.52x | 1.29x | 1.28x |
| `varint_codec` | `optimized` | 745.51 us | 727.00 us | 720.98 us | 979.58 us | 1.31x | 1.35x | 1.36x |
| `utf8_count` | `idiomatic` | 172.16 us | 185.47 us | 126.35 us | 290.62 us | 1.69x | 1.57x | 2.30x |
| `utf8_count` | `optimized` | 66.69 us | 64.78 us | 69.84 us | 33.26 us | 0.50x | 0.51x | 0.48x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 276.85 us | 288.42 us | 229.27 us | 414.27 us | 1.50x | 1.44x | 1.81x |
| `knapsack_dp` | `optimized` | 181.94 us | 181.15 us | 173.80 us | 67.98 us | 0.37x | 0.38x | 0.39x |
| `edit_distance` | `idiomatic` | 519.99 us | 610.46 us | 278.88 us | 437.28 us | 0.84x | 0.72x | 1.57x |
| `edit_distance` | `optimized` | 11.12 us | 12.11 us | 11.81 us | 13.98 us | 1.26x | 1.15x | 1.18x |
| `nqueens_bt` | `idiomatic` | 26.377 ms | 27.532 ms | 25.506 ms | 42.134 ms | 1.60x | 1.53x | 1.65x |
| `nqueens_bt` | `optimized` | 4.140 ms | 4.176 ms | 3.774 ms | 2.464 ms | 0.60x | 0.59x | 0.65x |
| `astar_grid` | `idiomatic` | 1.546 ms | 1.053 ms | 1.389 ms | 2.478 ms | 1.60x | 2.35x | 1.78x |
| `astar_grid` | `optimized` | 873.78 us | 839.84 us | 914.94 us | 913.18 us | 1.05x | 1.09x | 1.00x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
