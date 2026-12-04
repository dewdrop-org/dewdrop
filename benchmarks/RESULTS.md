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
| Clang C | 75 | 1.2826× | 15 |
| Rust | 75 | 1.3498× | 15 |
| Upstream Goose | 75 | 1.0466× | 29 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.23x | 1.28x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.00x | 1.44x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.52x | 1.13x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.64x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.32x | 1.58x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.29x | 1.64x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.73x | 0.83x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.83x | 1.10x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.36x | 1.48x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.73x | 1.57x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.13x | 1.39x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.92x | 1.06x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 480 ms / 48.7 KiB | 2458 ms / 1993.8 KiB | 548 ms / 94.9 KiB | 590 ms / 303.1 KiB |
| `02_int_crypto` | 525 ms / 32.6 KiB | 2296 ms / 1967.3 KiB | 544 ms / 94.7 KiB | 609 ms / 286.8 KiB |
| `03_parsing_codecs` | 434 ms / 33.0 KiB | 2346 ms / 1983.0 KiB | 769 ms / 99.0 KiB | 604 ms / 299.0 KiB |
| `04_sorting_search` | 462 ms / 41.0 KiB | 2423 ms / 1994.2 KiB | 527 ms / 91.2 KiB | 602 ms / 286.8 KiB |
| `05_graphs` | 231 ms / 33.2 KiB | 2182 ms / 1969.8 KiB | 496 ms / 90.6 KiB | 618 ms / 287.8 KiB |
| `06_stdlib_collections` | 527 ms / 41.2 KiB | 2724 ms / 2023.5 KiB | 715 ms / 99.0 KiB | 596 ms / 280.1 KiB |
| `07_numerical_linalg` | 502 ms / 49.0 KiB | 2262 ms / 1991.4 KiB | 413 ms / 86.7 KiB | 611 ms / 283.2 KiB |
| `08_codecs_hashing` | 201 ms / 24.7 KiB | 2149 ms / 1966.3 KiB | 376 ms / 86.5 KiB | 613 ms / 278.2 KiB |
| `09_dp_search` | 264 ms / 36.8 KiB | 2196 ms / 1975.4 KiB | 423 ms / 86.5 KiB | 610 ms / 281.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.427 ms | 1.900 ms | 2.436 ms | 3.376 ms | 2.37x | 1.78x | 1.39x |
| `nbody` | `optimized` | 2.172 ms | 2.310 ms | 2.453 ms | 3.379 ms | 1.56x | 1.46x | 1.38x |
| `mandelbrot` | `idiomatic` | 8.950 ms | 9.212 ms | 9.357 ms | 8.493 ms | 0.95x | 0.92x | 0.91x |
| `mandelbrot` | `optimized` | 628.41 us | 673.44 us | 1.426 ms | 399.58 us | 0.64x | 0.59x | 0.28x |
| `matmul` | `idiomatic` | 1.533 ms | 1.550 ms | 1.621 ms | 1.812 ms | 1.18x | 1.17x | 1.12x |
| `matmul` | `optimized` | 101.09 us | 150.80 us | 559.23 us | 127.65 us | 1.26x | 0.85x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.329 ms | 4.271 ms | 6.870 ms | 6.562 ms | 1.04x | 1.54x | 0.96x |
| `spectral_norm` | `optimized` | 1.996 ms | 1.996 ms | 6.666 ms | 1.568 ms | 0.79x | 0.79x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 509.60 us | 555.40 us | 647.63 us | 852.36 us | 1.67x | 1.53x | 1.32x |
| `raytrace_spheres` | `optimized` | 387.25 us | 448.31 us | 453.13 us | 614.80 us | 1.59x | 1.37x | 1.36x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 713.93 us | 726.91 us | 1.047 ms | 1.605 ms | 2.25x | 2.21x | 1.53x |
| `sieve` | `optimized` | 480.38 us | 489.72 us | 538.52 us | 542.34 us | 1.13x | 1.11x | 1.01x |
| `sha256` | `idiomatic` | 690.23 us | 780.65 us | 677.99 us | 1.199 ms | 1.74x | 1.54x | 1.77x |
| `sha256` | `optimized` | 652.11 us | 681.07 us | 665.53 us | 969.22 us | 1.49x | 1.42x | 1.46x |
| `chacha20` | `idiomatic` | 1.248 ms | 1.349 ms | 1.581 ms | 2.510 ms | 2.01x | 1.86x | 1.59x |
| `chacha20` | `optimized` | 190.58 us | 188.33 us | 544.82 us | 375.05 us | 1.97x | 1.99x | 0.69x |
| `fft` | `idiomatic` | 124.78 us | 135.47 us | 145.14 us | 182.79 us | 1.46x | 1.35x | 1.26x |
| `fft` | `optimized` | 90.15 us | 68.80 us | 120.36 us | 91.58 us | 1.02x | 1.33x | 0.76x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.50 us | 61.08 us | 71.57 us | 159.19 us | 1.35x | 2.61x | 2.22x |
| `json_parse` | `optimized` | 60.84 us | 58.57 us | 102.55 us | 83.01 us | 1.36x | 1.42x | 0.81x |
| `csv_parse` | `idiomatic` | 443.84 us | 609.93 us | 406.75 us | 832.39 us | 1.88x | 1.36x | 2.05x |
| `csv_parse` | `optimized` | 276.48 us | 287.93 us | 500.37 us | 434.49 us | 1.57x | 1.51x | 0.87x |
| `base64` | `idiomatic` | 225.97 us | 265.74 us | 269.65 us | 437.92 us | 1.94x | 1.65x | 1.62x |
| `base64` | `optimized` | 204.61 us | 214.05 us | 399.19 us | 245.03 us | 1.20x | 1.14x | 0.61x |
| `lz_compress` | `idiomatic` | 191.74 us | 257.03 us | 270.93 us | 345.94 us | 1.80x | 1.35x | 1.28x |
| `lz_compress` | `optimized` | 180.80 us | 183.01 us | 282.16 us | 218.87 us | 1.21x | 1.20x | 0.78x |
| `expr_eval` | `idiomatic` | 263.33 us | 239.54 us | 339.45 us | 729.14 us | 2.77x | 3.04x | 2.15x |
| `expr_eval` | `optimized` | 249.80 us | 307.02 us | 283.73 us | 465.12 us | 1.86x | 1.51x | 1.64x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.781 ms | 973.14 us | 1.411 ms | 2.557 ms | 0.33x | 2.63x | 1.81x |
| `sort_u64` | `optimized` | 665.35 us | 659.16 us | 807.94 us | 917.79 us | 1.38x | 1.39x | 1.14x |
| `sort_u32` | `idiomatic` | 7.588 ms | 941.51 us | 1.388 ms | 2.496 ms | 0.33x | 2.65x | 1.80x |
| `sort_u32` | `optimized` | 301.23 us | 306.58 us | 368.06 us | 455.79 us | 1.51x | 1.49x | 1.24x |
| `binary_search` | `idiomatic` | 6.634 ms | 2.014 ms | 6.718 ms | 7.704 ms | 1.16x | 3.83x | 1.15x |
| `binary_search` | `optimized` | 6.630 ms | 2.014 ms | 2.201 ms | 1.746 ms | 0.26x | 0.87x | 0.79x |
| `string_search` | `idiomatic` | 2.750 ms | 3.120 ms | 2.555 ms | 4.649 ms | 1.69x | 1.49x | 1.82x |
| `string_search` | `optimized` | 401.34 us | 392.70 us | 2.097 ms | 759.27 us | 1.89x | 1.93x | 0.36x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 966.54 us | 753.49 us | 723.41 us | 1.161 ms | 1.20x | 1.54x | 1.61x |
| `dijkstra` | `optimized` | 372.59 us | 374.65 us | 404.79 us | 148.12 us | 0.40x | 0.40x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.651 ms | 709.63 us | 997.40 us | 2.264 ms | 0.49x | 3.19x | 2.27x |
| `kruskal_mst` | `optimized` | 191.00 us | 220.78 us | 229.88 us | 338.01 us | 1.77x | 1.53x | 1.47x |
| `graph_scc_bfs` | `idiomatic` | 293.92 us | 393.08 us | 451.06 us | 801.18 us | 2.73x | 2.04x | 1.78x |
| `graph_scc_bfs` | `optimized` | 397.42 us | 266.09 us | 416.96 us | 616.52 us | 1.55x | 2.32x | 1.48x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.037 ms | 4.987 ms | 2.252 ms | 4.124 ms | 1.36x | 0.83x | 1.83x |
| `hashmap_u64` | `optimized` | 1.095 ms | 1.152 ms | 1.103 ms | 1.372 ms | 1.25x | 1.19x | 1.24x |
| `hashmap_str` | `idiomatic` | 330.94 us | 1.308 ms | 320.68 us | 1.176 ms | 3.55x | 0.90x | 3.67x |
| `hashmap_str` | `optimized` | 128.62 us | 124.43 us | 250.10 us | 95.35 us | 0.74x | 0.77x | 0.38x |
| `btree_ordered` | `stdlib` | 4.218 ms | 3.746 ms | 4.174 ms | 5.278 ms | 1.25x | 1.41x | 1.26x |
| `bitset_ops` | `idiomatic` | 922.64 us | 978.79 us | 4.413 ms | 1.730 ms | 1.87x | 1.77x | 0.39x |
| `bitset_ops` | `optimized` | 170.32 us | 178.39 us | 408.59 us | 239.21 us | 1.40x | 1.34x | 0.59x |
| `lru_cache` | `stdlib` | 637.05 us | 1.924 ms | 936.45 us | 1.940 ms | 3.05x | 1.01x | 2.07x |
| `fenwick_tree` | `stdlib` | 3.854 ms | 2.467 ms | 2.527 ms | 2.884 ms | 0.75x | 1.17x | 1.14x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 108.44 us | 103.23 us | 214.07 us | 155.50 us | 1.43x | 1.51x | 0.73x |
| `lu_solve` | `optimized` | 84.86 us | 78.81 us | 197.88 us | 154.03 us | 1.82x | 1.95x | 0.78x |
| `conv2d_blur` | `idiomatic` | 266.93 us | 263.55 us | 599.80 us | 329.60 us | 1.23x | 1.25x | 0.55x |
| `conv2d_blur` | `optimized` | 105.23 us | 103.10 us | 200.79 us | 161.44 us | 1.53x | 1.57x | 0.80x |
| `prefix_hist` | `idiomatic` | 118.80 us | 178.47 us | 140.81 us | 289.67 us | 2.44x | 1.62x | 2.06x |
| `prefix_hist` | `optimized` | 84.30 us | 87.94 us | 93.33 us | 178.96 us | 2.12x | 2.04x | 1.92x |
| `monte_carlo_pi` | `idiomatic` | 3.679 ms | 2.732 ms | 4.006 ms | 4.349 ms | 1.18x | 1.59x | 1.09x |
| `monte_carlo_pi` | `optimized` | 882.17 us | 947.77 us | 2.475 ms | 1.097 ms | 1.24x | 1.16x | 0.44x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.768 ms | 1.807 ms | 1.767 ms | 1.800 ms | 1.02x | 1.00x | 1.02x |
| `crc32` | `optimized` | 569.77 us | 592.14 us | 606.33 us | 353.80 us | 0.62x | 0.60x | 0.58x |
| `xxhash64` | `idiomatic` | 142.25 us | 235.26 us | 358.68 us | 321.90 us | 2.26x | 1.37x | 0.90x |
| `xxhash64` | `optimized` | 43.62 us | 44.76 us | 189.96 us | 60.91 us | 1.40x | 1.36x | 0.32x |
| `varint_codec` | `idiomatic` | 1.087 ms | 1.301 ms | 1.300 ms | 1.660 ms | 1.53x | 1.28x | 1.28x |
| `varint_codec` | `optimized` | 770.19 us | 753.84 us | 775.04 us | 1.007 ms | 1.31x | 1.34x | 1.30x |
| `utf8_count` | `idiomatic` | 164.20 us | 191.00 us | 135.54 us | 299.50 us | 1.82x | 1.57x | 2.21x |
| `utf8_count` | `optimized` | 58.85 us | 64.64 us | 71.93 us | 34.00 us | 0.58x | 0.53x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 279.43 us | 289.35 us | 232.73 us | 474.19 us | 1.70x | 1.64x | 2.04x |
| `knapsack_dp` | `optimized` | 183.52 us | 187.37 us | 179.89 us | 73.03 us | 0.40x | 0.39x | 0.41x |
| `edit_distance` | `idiomatic` | 517.24 us | 622.81 us | 287.15 us | 453.76 us | 0.88x | 0.73x | 1.58x |
| `edit_distance` | `optimized` | 11.33 us | 12.27 us | 12.19 us | 14.54 us | 1.28x | 1.19x | 1.19x |
| `nqueens_bt` | `idiomatic` | 25.431 ms | 27.634 ms | 26.411 ms | 43.580 ms | 1.71x | 1.58x | 1.65x |
| `nqueens_bt` | `optimized` | 4.135 ms | 4.109 ms | 3.936 ms | 2.546 ms | 0.62x | 0.62x | 0.65x |
| `astar_grid` | `idiomatic` | 1.490 ms | 1.056 ms | 1.426 ms | 2.616 ms | 1.76x | 2.48x | 1.83x |
| `astar_grid` | `optimized` | 853.16 us | 839.42 us | 966.60 us | 966.15 us | 1.13x | 1.15x | 1.00x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
