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
| Clang C | 75 | 1.3656× | 15 |
| Rust | 75 | 1.4199× | 15 |
| Upstream Goose | 75 | 1.1148× | 28 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.22x | 1.37x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.93x | 1.00x | 1.57x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.52x | 1.17x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.64x | 1.27x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.28x | 1.56x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 1.28x | 1.78x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.97x |
| Graph Algorithms | 6 | 1.00x | 0.72x | 0.86x | 1.23x |
| Standard Library & Data Structures | 9 | 1.00x | 1.34x | 1.39x | 1.58x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.70x | 1.65x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.38x | 1.26x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.06x | 0.93x | 1.10x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 422 ms / 48.7 KiB | 2079 ms / 1993.8 KiB | 475 ms / 94.9 KiB | 557 ms / 312.3 KiB |
| `02_int_crypto` | 472 ms / 32.6 KiB | 1879 ms / 1967.3 KiB | 470 ms / 94.7 KiB | 553 ms / 293.9 KiB |
| `03_parsing_codecs` | 400 ms / 33.0 KiB | 1968 ms / 1983.0 KiB | 655 ms / 99.0 KiB | 564 ms / 307.2 KiB |
| `04_sorting_search` | 409 ms / 41.0 KiB | 1944 ms / 1994.2 KiB | 477 ms / 91.2 KiB | 562 ms / 292.7 KiB |
| `05_graphs` | 208 ms / 33.2 KiB | 1756 ms / 1969.8 KiB | 425 ms / 90.6 KiB | 553 ms / 295.7 KiB |
| `06_stdlib_collections` | 451 ms / 41.2 KiB | 2128 ms / 2023.5 KiB | 628 ms / 99.0 KiB | 552 ms / 287.2 KiB |
| `07_numerical_linalg` | 451 ms / 49.0 KiB | 1896 ms / 1991.4 KiB | 378 ms / 86.7 KiB | 554 ms / 290.3 KiB |
| `08_codecs_hashing` | 177 ms / 24.7 KiB | 1745 ms / 1966.3 KiB | 321 ms / 86.5 KiB | 546 ms / 285.5 KiB |
| `09_dp_search` | 225 ms / 36.8 KiB | 1891 ms / 1975.4 KiB | 400 ms / 86.5 KiB | 592 ms / 288.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.326 ms | 1.718 ms | 2.224 ms | 3.770 ms | 2.84x | 2.19x | 1.70x |
| `nbody` | `optimized` | 2.006 ms | 2.115 ms | 2.295 ms | 3.109 ms | 1.55x | 1.47x | 1.35x |
| `mandelbrot` | `idiomatic` | 8.195 ms | 8.397 ms | 8.474 ms | 7.700 ms | 0.94x | 0.92x | 0.91x |
| `mandelbrot` | `optimized` | 574.48 us | 614.50 us | 1.312 ms | 360.98 us | 0.63x | 0.59x | 0.28x |
| `matmul` | `idiomatic` | 1.397 ms | 1.430 ms | 1.495 ms | 1.818 ms | 1.30x | 1.27x | 1.22x |
| `matmul` | `optimized` | 92.89 us | 138.59 us | 509.74 us | 119.07 us | 1.28x | 0.86x | 0.23x |
| `spectral_norm` | `idiomatic` | 5.789 ms | 3.894 ms | 6.371 ms | 6.778 ms | 1.17x | 1.74x | 1.06x |
| `spectral_norm` | `optimized` | 1.860 ms | 1.809 ms | 6.176 ms | 1.469 ms | 0.79x | 0.81x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 465.75 us | 527.12 us | 585.36 us | 781.46 us | 1.68x | 1.48x | 1.34x |
| `raytrace_spheres` | `optimized` | 350.90 us | 410.31 us | 408.46 us | 562.59 us | 1.60x | 1.37x | 1.38x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 659.69 us | 761.28 us | 1.009 ms | 1.691 ms | 2.56x | 2.22x | 1.68x |
| `sieve` | `optimized` | 437.88 us | 492.24 us | 516.69 us | 493.06 us | 1.13x | 1.00x | 0.95x |
| `sha256` | `idiomatic` | 608.16 us | 751.30 us | 623.53 us | 1.109 ms | 1.82x | 1.48x | 1.78x |
| `sha256` | `optimized` | 612.63 us | 674.38 us | 626.61 us | 888.17 us | 1.45x | 1.32x | 1.42x |
| `chacha20` | `idiomatic` | 1.226 ms | 1.291 ms | 1.427 ms | 2.379 ms | 1.94x | 1.84x | 1.67x |
| `chacha20` | `optimized` | 188.26 us | 177.03 us | 504.91 us | 328.30 us | 1.74x | 1.85x | 0.65x |
| `fft` | `idiomatic` | 123.97 us | 124.17 us | 131.46 us | 170.04 us | 1.37x | 1.37x | 1.29x |
| `fft` | `optimized` | 92.30 us | 61.73 us | 109.34 us | 89.15 us | 0.97x | 1.44x | 0.82x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 113.13 us | 56.89 us | 65.49 us | 156.53 us | 1.38x | 2.75x | 2.39x |
| `json_parse` | `optimized` | 56.20 us | 54.48 us | 93.44 us | 84.29 us | 1.50x | 1.55x | 0.90x |
| `csv_parse` | `idiomatic` | 406.83 us | 543.22 us | 377.96 us | 835.20 us | 2.05x | 1.54x | 2.21x |
| `csv_parse` | `optimized` | 258.83 us | 263.99 us | 456.57 us | 407.40 us | 1.57x | 1.54x | 0.89x |
| `base64` | `idiomatic` | 206.43 us | 243.06 us | 249.95 us | 436.06 us | 2.11x | 1.79x | 1.74x |
| `base64` | `optimized` | 186.56 us | 193.10 us | 358.74 us | 225.91 us | 1.21x | 1.17x | 0.63x |
| `lz_compress` | `idiomatic` | 175.01 us | 231.98 us | 246.67 us | 354.69 us | 2.03x | 1.53x | 1.44x |
| `lz_compress` | `optimized` | 164.33 us | 166.36 us | 257.11 us | 202.67 us | 1.23x | 1.22x | 0.79x |
| `expr_eval` | `idiomatic` | 250.81 us | 224.13 us | 314.39 us | 731.00 us | 2.91x | 3.26x | 2.33x |
| `expr_eval` | `optimized` | 233.29 us | 303.10 us | 261.55 us | 591.23 us | 2.53x | 1.95x | 2.26x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.063 ms | 892.83 us | 1.296 ms | 3.607 ms | 0.51x | 4.04x | 2.78x |
| `sort_u64` | `optimized` | 600.64 us | 609.53 us | 736.32 us | 889.78 us | 1.48x | 1.46x | 1.21x |
| `sort_u32` | `idiomatic` | 6.948 ms | 882.43 us | 1.285 ms | 3.641 ms | 0.52x | 4.13x | 2.83x |
| `sort_u32` | `optimized` | 290.06 us | 283.66 us | 342.80 us | 440.39 us | 1.52x | 1.55x | 1.28x |
| `binary_search` | `idiomatic` | 5.726 ms | 1.825 ms | 6.054 ms | 6.773 ms | 1.18x | 3.71x | 1.12x |
| `binary_search` | `optimized` | 5.741 ms | 1.913 ms | 1.892 ms | 1.844 ms | 0.32x | 0.96x | 0.97x |
| `string_search` | `idiomatic` | 2.533 ms | 2.929 ms | 2.271 ms | 4.494 ms | 1.77x | 1.53x | 1.98x |
| `string_search` | `optimized` | 364.17 us | 382.86 us | 1.877 ms | 713.31 us | 1.96x | 1.86x | 0.38x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 873.76 us | 681.53 us | 683.94 us | 1.060 ms | 1.21x | 1.56x | 1.55x |
| `dijkstra` | `optimized` | 329.68 us | 341.19 us | 376.95 us | 138.60 us | 0.42x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.192 ms | 647.66 us | 916.77 us | 2.866 ms | 0.68x | 4.43x | 3.13x |
| `kruskal_mst` | `optimized` | 173.71 us | 196.47 us | 207.05 us | 308.32 us | 1.77x | 1.57x | 1.49x |
| `graph_scc_bfs` | `idiomatic` | 261.38 us | 377.13 us | 423.15 us | 884.37 us | 3.38x | 2.35x | 2.09x |
| `graph_scc_bfs` | `optimized` | 355.04 us | 251.25 us | 383.31 us | 582.66 us | 1.64x | 2.32x | 1.52x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.611 ms | 4.342 ms | 2.066 ms | 3.797 ms | 1.45x | 0.87x | 1.84x |
| `hashmap_u64` | `optimized` | 925.17 us | 1.024 ms | 1.007 ms | 1.281 ms | 1.39x | 1.25x | 1.27x |
| `hashmap_str` | `idiomatic` | 310.12 us | 1.215 ms | 300.87 us | 1.202 ms | 3.88x | 0.99x | 3.99x |
| `hashmap_str` | `optimized` | 117.54 us | 117.61 us | 232.53 us | 95.07 us | 0.81x | 0.81x | 0.41x |
| `btree_ordered` | `stdlib` | 3.712 ms | 3.372 ms | 3.838 ms | 5.021 ms | 1.35x | 1.49x | 1.31x |
| `bitset_ops` | `idiomatic` | 843.67 us | 856.52 us | 4.073 ms | 1.598 ms | 1.89x | 1.87x | 0.39x |
| `bitset_ops` | `optimized` | 155.81 us | 163.14 us | 378.71 us | 229.89 us | 1.48x | 1.41x | 0.61x |
| `lru_cache` | `stdlib` | 583.09 us | 1.794 ms | 874.97 us | 1.785 ms | 3.06x | 0.99x | 2.04x |
| `fenwick_tree` | `stdlib` | 3.426 ms | 2.213 ms | 2.221 ms | 2.828 ms | 0.83x | 1.28x | 1.27x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 103.14 us | 97.83 us | 197.75 us | 156.86 us | 1.52x | 1.60x | 0.79x |
| `lu_solve` | `optimized` | 80.32 us | 75.73 us | 182.31 us | 143.12 us | 1.78x | 1.89x | 0.79x |
| `conv2d_blur` | `idiomatic` | 244.64 us | 244.90 us | 557.64 us | 312.22 us | 1.28x | 1.27x | 0.56x |
| `conv2d_blur` | `optimized` | 99.83 us | 97.35 us | 186.00 us | 162.46 us | 1.63x | 1.67x | 0.87x |
| `prefix_hist` | `idiomatic` | 112.48 us | 168.28 us | 132.17 us | 316.85 us | 2.82x | 1.88x | 2.40x |
| `prefix_hist` | `optimized` | 80.31 us | 83.25 us | 86.14 us | 193.89 us | 2.41x | 2.33x | 2.25x |
| `monte_carlo_pi` | `idiomatic` | 3.412 ms | 2.534 ms | 3.657 ms | 3.977 ms | 1.17x | 1.57x | 1.09x |
| `monte_carlo_pi` | `optimized` | 818.09 us | 878.09 us | 2.257 ms | 1.031 ms | 1.26x | 1.17x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.658 ms | 1.654 ms | 1.661 ms | 1.748 ms | 1.05x | 1.06x | 1.05x |
| `crc32` | `optimized` | 530.24 us | 543.44 us | 561.31 us | 337.60 us | 0.64x | 0.62x | 0.60x |
| `xxhash64` | `idiomatic` | 135.27 us | 217.87 us | 335.49 us | 342.80 us | 2.53x | 1.57x | 1.02x |
| `xxhash64` | `optimized` | 40.45 us | 40.43 us | 175.99 us | 58.20 us | 1.44x | 1.44x | 0.33x |
| `varint_codec` | `idiomatic` | 1.011 ms | 1.181 ms | 1.183 ms | 1.621 ms | 1.60x | 1.37x | 1.37x |
| `varint_codec` | `optimized` | 709.18 us | 700.29 us | 699.74 us | 986.70 us | 1.39x | 1.41x | 1.41x |
| `utf8_count` | `idiomatic` | 151.63 us | 179.06 us | 121.24 us | 286.93 us | 1.89x | 1.60x | 2.37x |
| `utf8_count` | `optimized` | 53.67 us | 61.31 us | 68.10 us | 32.10 us | 0.60x | 0.52x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 268.62 us | 280.05 us | 227.01 us | 421.60 us | 1.57x | 1.51x | 1.86x |
| `knapsack_dp` | `optimized` | 177.21 us | 182.76 us | 174.41 us | 74.04 us | 0.42x | 0.41x | 0.42x |
| `edit_distance` | `idiomatic` | 496.78 us | 628.19 us | 274.64 us | 539.93 us | 1.09x | 0.86x | 1.97x |
| `edit_distance` | `optimized` | 10.77 us | 12.59 us | 12.07 us | 14.78 us | 1.37x | 1.17x | 1.22x |
| `nqueens_bt` | `idiomatic` | 24.172 ms | 28.355 ms | 25.911 ms | 43.496 ms | 1.80x | 1.53x | 1.68x |
| `nqueens_bt` | `optimized` | 3.852 ms | 4.100 ms | 3.733 ms | 2.449 ms | 0.64x | 0.60x | 0.66x |
| `astar_grid` | `idiomatic` | 1.420 ms | 1.104 ms | 1.356 ms | 2.430 ms | 1.71x | 2.20x | 1.79x |
| `astar_grid` | `optimized` | 823.75 us | 864.47 us | 933.64 us | 905.23 us | 1.10x | 1.05x | 0.97x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
