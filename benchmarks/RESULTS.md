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
| 1 | 1.2734× | 1.3439× | 1.0441× |
| 2 | 1.2487× | 1.3113× | 1.0341× |
| 3 | 1.2693× | 1.3194× | 1.0339× |
| Per-case median of three | 1.2515× | 1.3124× | 1.0331× |

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.2515× | 16 |
| Rust | 75 | 1.3124× | 16 |
| Upstream Goose | 75 | 1.0331× | 28 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.21x | 1.25x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 0.99x | 1.40x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.51x | 1.11x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.63x | 1.21x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.32x | 1.56x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.29x | 1.57x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.72x | 0.84x |
| Graph Algorithms | 6 | 1.00x | 0.69x | 0.84x | 1.09x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.38x | 1.49x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.67x | 1.48x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.11x | 1.36x | 1.17x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.03x | 0.88x | 0.97x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 456 ms / 48.7 KiB | 2233 ms / 1993.8 KiB | 506 ms / 94.9 KiB | 576 ms / 304.7 KiB |
| `02_int_crypto` | 522 ms / 32.6 KiB | 2181 ms / 1967.3 KiB | 515 ms / 94.7 KiB | 589 ms / 289.4 KiB |
| `03_parsing_codecs` | 434 ms / 33.0 KiB | 2161 ms / 1983.0 KiB | 693 ms / 99.0 KiB | 580 ms / 302.5 KiB |
| `04_sorting_search` | 439 ms / 41.0 KiB | 2194 ms / 1994.2 KiB | 503 ms / 91.2 KiB | 594 ms / 288.2 KiB |
| `05_graphs` | 222 ms / 33.2 KiB | 1948 ms / 1969.8 KiB | 449 ms / 90.6 KiB | 594 ms / 289.2 KiB |
| `06_stdlib_collections` | 480 ms / 41.2 KiB | 2444 ms / 2023.5 KiB | 654 ms / 99.0 KiB | 584 ms / 282.0 KiB |
| `07_numerical_linalg` | 472 ms / 49.0 KiB | 2134 ms / 1991.4 KiB | 384 ms / 86.7 KiB | 580 ms / 284.8 KiB |
| `08_codecs_hashing` | 189 ms / 24.7 KiB | 1982 ms / 1966.3 KiB | 341 ms / 86.5 KiB | 566 ms / 279.9 KiB |
| `09_dp_search` | 240 ms / 36.8 KiB | 1952 ms / 1975.4 KiB | 390 ms / 86.5 KiB | 581 ms / 282.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.360 ms | 1.790 ms | 2.328 ms | 3.278 ms | 2.41x | 1.83x | 1.41x |
| `nbody` | `optimized` | 2.070 ms | 2.260 ms | 2.372 ms | 3.224 ms | 1.56x | 1.43x | 1.36x |
| `mandelbrot` | `idiomatic` | 8.531 ms | 8.998 ms | 8.874 ms | 7.928 ms | 0.93x | 0.88x | 0.89x |
| `mandelbrot` | `optimized` | 611.34 us | 650.04 us | 1.384 ms | 377.60 us | 0.62x | 0.58x | 0.27x |
| `matmul` | `idiomatic` | 1.461 ms | 1.495 ms | 1.529 ms | 1.708 ms | 1.17x | 1.14x | 1.12x |
| `matmul` | `optimized` | 99.18 us | 144.97 us | 535.46 us | 121.49 us | 1.22x | 0.84x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.137 ms | 4.045 ms | 6.562 ms | 6.300 ms | 1.03x | 1.56x | 0.96x |
| `spectral_norm` | `optimized` | 1.922 ms | 1.908 ms | 6.344 ms | 1.474 ms | 0.77x | 0.77x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 485.00 us | 541.76 us | 607.87 us | 815.95 us | 1.68x | 1.51x | 1.34x |
| `raytrace_spheres` | `optimized` | 367.69 us | 427.11 us | 426.19 us | 582.99 us | 1.59x | 1.36x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 656.20 us | 692.07 us | 1.003 ms | 1.418 ms | 2.16x | 2.05x | 1.41x |
| `sieve` | `optimized` | 456.43 us | 467.92 us | 517.74 us | 519.57 us | 1.14x | 1.11x | 1.00x |
| `sha256` | `idiomatic` | 637.63 us | 764.44 us | 650.05 us | 1.138 ms | 1.78x | 1.49x | 1.75x |
| `sha256` | `optimized` | 618.84 us | 670.71 us | 640.60 us | 920.32 us | 1.49x | 1.37x | 1.44x |
| `chacha20` | `idiomatic` | 1.218 ms | 1.311 ms | 1.518 ms | 2.393 ms | 1.97x | 1.83x | 1.58x |
| `chacha20` | `optimized` | 182.60 us | 181.84 us | 527.16 us | 346.81 us | 1.90x | 1.91x | 0.66x |
| `fft` | `idiomatic` | 122.18 us | 130.00 us | 136.45 us | 176.99 us | 1.45x | 1.36x | 1.30x |
| `fft` | `optimized` | 87.99 us | 65.12 us | 112.77 us | 89.67 us | 1.02x | 1.38x | 0.80x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 110.28 us | 59.37 us | 68.87 us | 121.72 us | 1.10x | 2.05x | 1.77x |
| `json_parse` | `optimized` | 57.01 us | 56.84 us | 97.53 us | 79.56 us | 1.40x | 1.40x | 0.82x |
| `csv_parse` | `idiomatic` | 424.31 us | 562.66 us | 388.97 us | 687.91 us | 1.62x | 1.22x | 1.77x |
| `csv_parse` | `optimized` | 264.49 us | 273.91 us | 475.85 us | 412.62 us | 1.56x | 1.51x | 0.87x |
| `base64` | `idiomatic` | 214.98 us | 253.08 us | 259.25 us | 420.65 us | 1.96x | 1.66x | 1.62x |
| `base64` | `optimized` | 195.03 us | 201.52 us | 376.38 us | 235.52 us | 1.21x | 1.17x | 0.63x |
| `lz_compress` | `idiomatic` | 181.05 us | 242.23 us | 257.22 us | 329.94 us | 1.82x | 1.36x | 1.28x |
| `lz_compress` | `optimized` | 169.30 us | 172.02 us | 268.71 us | 204.82 us | 1.21x | 1.19x | 0.76x |
| `expr_eval` | `idiomatic` | 257.87 us | 233.51 us | 325.74 us | 651.25 us | 2.53x | 2.79x | 2.00x |
| `expr_eval` | `optimized` | 245.86 us | 303.34 us | 273.02 us | 435.97 us | 1.77x | 1.44x | 1.60x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.365 ms | 948.79 us | 1.365 ms | 2.435 ms | 0.33x | 2.57x | 1.78x |
| `sort_u64` | `optimized` | 623.49 us | 640.28 us | 756.51 us | 869.37 us | 1.39x | 1.36x | 1.15x |
| `sort_u32` | `idiomatic` | 7.229 ms | 904.14 us | 1.313 ms | 2.456 ms | 0.34x | 2.72x | 1.87x |
| `sort_u32` | `optimized` | 287.30 us | 290.58 us | 345.79 us | 430.91 us | 1.50x | 1.48x | 1.25x |
| `binary_search` | `idiomatic` | 6.161 ms | 1.962 ms | 6.305 ms | 7.146 ms | 1.16x | 3.64x | 1.13x |
| `binary_search` | `optimized` | 6.144 ms | 1.960 ms | 1.999 ms | 1.626 ms | 0.26x | 0.83x | 0.81x |
| `string_search` | `idiomatic` | 2.639 ms | 3.063 ms | 2.363 ms | 4.450 ms | 1.69x | 1.45x | 1.88x |
| `string_search` | `optimized` | 376.92 us | 378.27 us | 1.913 ms | 746.57 us | 1.98x | 1.97x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 910.02 us | 698.27 us | 680.49 us | 1.115 ms | 1.23x | 1.60x | 1.64x |
| `dijkstra` | `optimized` | 350.05 us | 350.27 us | 386.10 us | 142.68 us | 0.41x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.456 ms | 663.31 us | 947.02 us | 2.098 ms | 0.47x | 3.16x | 2.22x |
| `kruskal_mst` | `optimized` | 184.17 us | 204.52 us | 218.36 us | 310.85 us | 1.69x | 1.52x | 1.42x |
| `graph_scc_bfs` | `idiomatic` | 283.49 us | 355.06 us | 433.34 us | 756.05 us | 2.67x | 2.13x | 1.74x |
| `graph_scc_bfs` | `optimized` | 381.01 us | 258.32 us | 415.49 us | 598.89 us | 1.57x | 2.32x | 1.44x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.893 ms | 4.512 ms | 2.227 ms | 3.915 ms | 1.35x | 0.87x | 1.76x |
| `hashmap_u64` | `optimized` | 1.000 ms | 1.067 ms | 1.076 ms | 1.312 ms | 1.31x | 1.23x | 1.22x |
| `hashmap_str` | `idiomatic` | 318.44 us | 1.281 ms | 311.90 us | 1.125 ms | 3.53x | 0.88x | 3.61x |
| `hashmap_str` | `optimized` | 124.12 us | 121.71 us | 242.70 us | 93.36 us | 0.75x | 0.77x | 0.38x |
| `btree_ordered` | `stdlib` | 3.993 ms | 3.611 ms | 4.024 ms | 4.889 ms | 1.22x | 1.35x | 1.22x |
| `bitset_ops` | `idiomatic` | 901.29 us | 961.00 us | 4.362 ms | 1.704 ms | 1.89x | 1.77x | 0.39x |
| `bitset_ops` | `optimized` | 166.49 us | 175.91 us | 396.73 us | 228.87 us | 1.37x | 1.30x | 0.58x |
| `lru_cache` | `stdlib` | 617.73 us | 1.885 ms | 924.89 us | 1.876 ms | 3.04x | 1.00x | 2.03x |
| `fenwick_tree` | `stdlib` | 3.710 ms | 2.365 ms | 2.365 ms | 2.868 ms | 0.77x | 1.21x | 1.21x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 110.00 us | 103.03 us | 207.40 us | 153.14 us | 1.39x | 1.49x | 0.74x |
| `lu_solve` | `optimized` | 84.53 us | 78.49 us | 191.31 us | 149.83 us | 1.77x | 1.91x | 0.78x |
| `conv2d_blur` | `idiomatic` | 266.92 us | 267.18 us | 577.65 us | 319.78 us | 1.20x | 1.20x | 0.55x |
| `conv2d_blur` | `optimized` | 106.05 us | 103.89 us | 198.02 us | 154.71 us | 1.46x | 1.49x | 0.78x |
| `prefix_hist` | `idiomatic` | 118.18 us | 176.87 us | 135.71 us | 273.56 us | 2.31x | 1.55x | 2.02x |
| `prefix_hist` | `optimized` | 82.90 us | 88.50 us | 89.19 us | 142.94 us | 1.72x | 1.62x | 1.60x |
| `monte_carlo_pi` | `idiomatic` | 3.660 ms | 2.736 ms | 3.805 ms | 4.154 ms | 1.14x | 1.52x | 1.09x |
| `monte_carlo_pi` | `optimized` | 880.59 us | 948.49 us | 2.376 ms | 1.056 ms | 1.20x | 1.11x | 0.44x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.762 ms | 1.764 ms | 1.734 ms | 1.739 ms | 0.99x | 0.99x | 1.00x |
| `crc32` | `optimized` | 567.24 us | 569.23 us | 586.17 us | 335.95 us | 0.59x | 0.59x | 0.57x |
| `xxhash64` | `idiomatic` | 142.22 us | 230.13 us | 343.86 us | 314.71 us | 2.21x | 1.37x | 0.92x |
| `xxhash64` | `optimized` | 43.42 us | 42.74 us | 182.85 us | 59.78 us | 1.38x | 1.40x | 0.33x |
| `varint_codec` | `idiomatic` | 1.086 ms | 1.239 ms | 1.243 ms | 1.649 ms | 1.52x | 1.33x | 1.33x |
| `varint_codec` | `optimized` | 758.44 us | 729.71 us | 731.89 us | 969.42 us | 1.28x | 1.33x | 1.32x |
| `utf8_count` | `idiomatic` | 158.91 us | 184.42 us | 125.75 us | 279.65 us | 1.76x | 1.52x | 2.22x |
| `utf8_count` | `optimized` | 56.86 us | 64.31 us | 71.69 us | 33.25 us | 0.58x | 0.52x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 286.10 us | 362.02 us | 225.78 us | 416.12 us | 1.45x | 1.15x | 1.84x |
| `knapsack_dp` | `optimized` | 189.89 us | 182.58 us | 173.85 us | 70.29 us | 0.37x | 0.38x | 0.40x |
| `edit_distance` | `idiomatic` | 533.53 us | 616.63 us | 278.79 us | 452.60 us | 0.85x | 0.73x | 1.62x |
| `edit_distance` | `optimized` | 11.46 us | 12.53 us | 12.06 us | 14.58 us | 1.27x | 1.16x | 1.21x |
| `nqueens_bt` | `idiomatic` | 25.873 ms | 28.554 ms | 25.520 ms | 46.069 ms | 1.78x | 1.61x | 1.81x |
| `nqueens_bt` | `optimized` | 4.102 ms | 4.221 ms | 3.787 ms | 2.453 ms | 0.60x | 0.58x | 0.65x |
| `astar_grid` | `idiomatic` | 1.496 ms | 1.080 ms | 1.393 ms | 1.890 ms | 1.26x | 1.75x | 1.36x |
| `astar_grid` | `optimized` | 880.28 us | 852.59 us | 914.22 us | 916.76 us | 1.04x | 1.08x | 1.00x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
