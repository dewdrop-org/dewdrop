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
| Clang C | 75 | 1.2664× | 14 |
| Rust | 75 | 1.3201× | 15 |
| Upstream Goose | 75 | 1.0245× | 31 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.24x | 1.27x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.01x | 1.42x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.54x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.68x | 1.29x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.32x | 1.60x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.30x | 1.57x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.85x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 1.11x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.42x | 1.46x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.70x | 1.48x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.14x | 1.40x | 1.17x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.04x | 0.93x | 0.97x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 459 ms / 48.7 KiB | 2238 ms / 1993.8 KiB | 521 ms / 94.9 KiB | 586 ms / 304.7 KiB |
| `02_int_crypto` | 498 ms / 32.6 KiB | 2089 ms / 1967.3 KiB | 519 ms / 94.7 KiB | 612 ms / 288.6 KiB |
| `03_parsing_codecs` | 418 ms / 33.0 KiB | 2093 ms / 1983.0 KiB | 730 ms / 99.0 KiB | 622 ms / 302.5 KiB |
| `04_sorting_search` | 487 ms / 41.0 KiB | 2309 ms / 1994.2 KiB | 541 ms / 91.2 KiB | 599 ms / 288.2 KiB |
| `05_graphs` | 241 ms / 33.2 KiB | 1912 ms / 1969.8 KiB | 453 ms / 90.6 KiB | 578 ms / 289.3 KiB |
| `06_stdlib_collections` | 504 ms / 41.2 KiB | 2476 ms / 2023.5 KiB | 700 ms / 99.0 KiB | 580 ms / 282.0 KiB |
| `07_numerical_linalg` | 456 ms / 49.0 KiB | 1927 ms / 1991.4 KiB | 374 ms / 86.7 KiB | 568 ms / 284.8 KiB |
| `08_codecs_hashing` | 179 ms / 24.7 KiB | 1837 ms / 1966.3 KiB | 331 ms / 86.5 KiB | 577 ms / 279.9 KiB |
| `09_dp_search` | 226 ms / 36.8 KiB | 1847 ms / 1975.4 KiB | 374 ms / 86.5 KiB | 551 ms / 282.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.361 ms | 1.769 ms | 2.358 ms | 3.257 ms | 2.39x | 1.84x | 1.38x |
| `nbody` | `optimized` | 2.044 ms | 2.187 ms | 2.401 ms | 3.272 ms | 1.60x | 1.50x | 1.36x |
| `mandelbrot` | `idiomatic` | 8.363 ms | 8.552 ms | 8.718 ms | 8.423 ms | 1.01x | 0.98x | 0.97x |
| `mandelbrot` | `optimized` | 591.11 us | 631.38 us | 1.360 ms | 394.42 us | 0.67x | 0.62x | 0.29x |
| `matmul` | `idiomatic` | 1.452 ms | 1.475 ms | 1.562 ms | 1.960 ms | 1.35x | 1.33x | 1.25x |
| `matmul` | `optimized` | 97.29 us | 143.88 us | 569.96 us | 126.41 us | 1.30x | 0.88x | 0.22x |
| `spectral_norm` | `idiomatic` | 6.011 ms | 3.976 ms | 6.818 ms | 6.662 ms | 1.11x | 1.68x | 0.98x |
| `spectral_norm` | `optimized` | 1.893 ms | 1.891 ms | 6.411 ms | 1.580 ms | 0.83x | 0.84x | 0.25x |
| `raytrace_spheres` | `idiomatic` | 477.87 us | 530.30 us | 610.34 us | 878.00 us | 1.84x | 1.66x | 1.44x |
| `raytrace_spheres` | `optimized` | 366.06 us | 420.60 us | 434.01 us | 618.03 us | 1.69x | 1.47x | 1.42x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 672.15 us | 710.93 us | 1.023 ms | 1.846 ms | 2.75x | 2.60x | 1.80x |
| `sieve` | `optimized` | 477.76 us | 480.64 us | 537.53 us | 524.95 us | 1.10x | 1.09x | 0.98x |
| `sha256` | `idiomatic` | 702.46 us | 784.65 us | 678.15 us | 1.183 ms | 1.68x | 1.51x | 1.74x |
| `sha256` | `optimized` | 624.38 us | 692.05 us | 668.26 us | 951.79 us | 1.52x | 1.38x | 1.42x |
| `chacha20` | `idiomatic` | 1.209 ms | 1.369 ms | 1.600 ms | 2.411 ms | 1.99x | 1.76x | 1.51x |
| `chacha20` | `optimized` | 193.09 us | 192.22 us | 542.49 us | 351.01 us | 1.82x | 1.83x | 0.65x |
| `fft` | `idiomatic` | 127.45 us | 135.63 us | 138.57 us | 186.38 us | 1.46x | 1.37x | 1.35x |
| `fft` | `optimized` | 90.95 us | 70.50 us | 114.29 us | 95.95 us | 1.05x | 1.36x | 0.84x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 110.92 us | 62.99 us | 72.17 us | 124.83 us | 1.13x | 1.98x | 1.73x |
| `json_parse` | `optimized` | 57.78 us | 57.80 us | 101.33 us | 82.40 us | 1.43x | 1.43x | 0.81x |
| `csv_parse` | `idiomatic` | 445.10 us | 574.66 us | 388.94 us | 715.64 us | 1.61x | 1.25x | 1.84x |
| `csv_parse` | `optimized` | 275.28 us | 285.97 us | 479.24 us | 423.34 us | 1.54x | 1.48x | 0.88x |
| `base64` | `idiomatic` | 217.58 us | 265.90 us | 266.27 us | 436.42 us | 2.01x | 1.64x | 1.64x |
| `base64` | `optimized` | 197.52 us | 210.64 us | 392.37 us | 243.24 us | 1.23x | 1.15x | 0.62x |
| `lz_compress` | `idiomatic` | 186.84 us | 259.17 us | 269.97 us | 330.58 us | 1.77x | 1.28x | 1.22x |
| `lz_compress` | `optimized` | 181.62 us | 184.82 us | 284.79 us | 207.73 us | 1.14x | 1.12x | 0.73x |
| `expr_eval` | `idiomatic` | 269.46 us | 250.50 us | 337.92 us | 683.80 us | 2.54x | 2.73x | 2.02x |
| `expr_eval` | `optimized` | 253.33 us | 296.54 us | 283.70 us | 454.45 us | 1.79x | 1.53x | 1.60x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.760 ms | 971.20 us | 1.390 ms | 2.526 ms | 0.33x | 2.60x | 1.82x |
| `sort_u64` | `optimized` | 647.60 us | 660.94 us | 782.86 us | 924.34 us | 1.43x | 1.40x | 1.18x |
| `sort_u32` | `idiomatic` | 7.832 ms | 937.31 us | 1.368 ms | 2.581 ms | 0.33x | 2.75x | 1.89x |
| `sort_u32` | `optimized` | 293.26 us | 309.61 us | 362.84 us | 460.02 us | 1.57x | 1.49x | 1.27x |
| `binary_search` | `idiomatic` | 6.534 ms | 2.097 ms | 6.761 ms | 7.758 ms | 1.19x | 3.70x | 1.15x |
| `binary_search` | `optimized` | 6.411 ms | 2.055 ms | 2.079 ms | 1.719 ms | 0.27x | 0.84x | 0.83x |
| `string_search` | `idiomatic` | 2.707 ms | 3.098 ms | 2.465 ms | 4.700 ms | 1.74x | 1.52x | 1.91x |
| `string_search` | `optimized` | 380.32 us | 391.58 us | 2.074 ms | 768.48 us | 2.02x | 1.96x | 0.37x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 961.29 us | 736.47 us | 731.61 us | 1.152 ms | 1.20x | 1.56x | 1.57x |
| `dijkstra` | `optimized` | 361.42 us | 369.21 us | 399.68 us | 150.39 us | 0.42x | 0.41x | 0.38x |
| `kruskal_mst` | `idiomatic` | 4.663 ms | 699.90 us | 975.97 us | 2.220 ms | 0.48x | 3.17x | 2.27x |
| `kruskal_mst` | `optimized` | 189.11 us | 211.41 us | 229.38 us | 329.53 us | 1.74x | 1.56x | 1.44x |
| `graph_scc_bfs` | `idiomatic` | 289.84 us | 387.35 us | 460.54 us | 799.50 us | 2.76x | 2.06x | 1.74x |
| `graph_scc_bfs` | `optimized` | 386.67 us | 254.24 us | 416.38 us | 619.34 us | 1.60x | 2.44x | 1.49x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.922 ms | 4.820 ms | 2.225 ms | 4.027 ms | 1.38x | 0.84x | 1.81x |
| `hashmap_u64` | `optimized` | 1.003 ms | 1.121 ms | 1.098 ms | 1.359 ms | 1.36x | 1.21x | 1.24x |
| `hashmap_str` | `idiomatic` | 333.01 us | 1.293 ms | 342.92 us | 1.174 ms | 3.53x | 0.91x | 3.42x |
| `hashmap_str` | `optimized` | 126.17 us | 124.86 us | 283.44 us | 94.32 us | 0.75x | 0.76x | 0.33x |
| `btree_ordered` | `stdlib` | 4.065 ms | 3.686 ms | 4.329 ms | 4.919 ms | 1.21x | 1.33x | 1.14x |
| `bitset_ops` | `idiomatic` | 912.29 us | 962.52 us | 4.506 ms | 1.660 ms | 1.82x | 1.72x | 0.37x |
| `bitset_ops` | `optimized` | 172.25 us | 173.35 us | 418.63 us | 225.90 us | 1.31x | 1.30x | 0.54x |
| `lru_cache` | `stdlib` | 649.30 us | 1.890 ms | 952.87 us | 1.895 ms | 2.92x | 1.00x | 1.99x |
| `fenwick_tree` | `stdlib` | 3.896 ms | 2.509 ms | 2.461 ms | 2.868 ms | 0.74x | 1.14x | 1.17x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 111.62 us | 105.71 us | 215.22 us | 157.01 us | 1.41x | 1.49x | 0.73x |
| `lu_solve` | `optimized` | 86.83 us | 80.77 us | 196.77 us | 152.12 us | 1.75x | 1.88x | 0.77x |
| `conv2d_blur` | `idiomatic` | 271.69 us | 272.64 us | 608.45 us | 317.80 us | 1.17x | 1.17x | 0.52x |
| `conv2d_blur` | `optimized` | 107.70 us | 105.46 us | 201.97 us | 158.76 us | 1.47x | 1.51x | 0.79x |
| `prefix_hist` | `idiomatic` | 121.31 us | 180.61 us | 138.92 us | 284.05 us | 2.34x | 1.57x | 2.04x |
| `prefix_hist` | `optimized` | 84.01 us | 89.40 us | 95.45 us | 142.71 us | 1.70x | 1.60x | 1.50x |
| `monte_carlo_pi` | `idiomatic` | 3.689 ms | 2.745 ms | 3.925 ms | 4.138 ms | 1.12x | 1.51x | 1.05x |
| `monte_carlo_pi` | `optimized` | 883.11 us | 946.46 us | 2.390 ms | 1.098 ms | 1.24x | 1.16x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.685 ms | 1.785 ms | 1.771 ms | 1.721 ms | 1.02x | 0.96x | 0.97x |
| `crc32` | `optimized` | 546.80 us | 588.37 us | 604.47 us | 334.36 us | 0.61x | 0.57x | 0.55x |
| `xxhash64` | `idiomatic` | 139.14 us | 234.22 us | 356.36 us | 314.36 us | 2.26x | 1.34x | 0.88x |
| `xxhash64` | `optimized` | 41.98 us | 43.69 us | 188.53 us | 59.63 us | 1.42x | 1.36x | 0.32x |
| `varint_codec` | `idiomatic` | 1.104 ms | 1.284 ms | 1.276 ms | 1.621 ms | 1.47x | 1.26x | 1.27x |
| `varint_codec` | `optimized` | 770.86 us | 758.04 us | 754.13 us | 988.98 us | 1.28x | 1.30x | 1.31x |
| `utf8_count` | `idiomatic` | 165.50 us | 184.62 us | 130.14 us | 279.17 us | 1.69x | 1.51x | 2.15x |
| `utf8_count` | `optimized` | 59.56 us | 67.33 us | 73.47 us | 33.28 us | 0.56x | 0.49x | 0.45x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 287.18 us | 363.20 us | 237.89 us | 427.41 us | 1.49x | 1.18x | 1.80x |
| `knapsack_dp` | `optimized` | 187.30 us | 181.90 us | 183.49 us | 70.09 us | 0.37x | 0.39x | 0.38x |
| `edit_distance` | `idiomatic` | 536.25 us | 614.33 us | 295.07 us | 437.06 us | 0.82x | 0.71x | 1.48x |
| `edit_distance` | `optimized` | 11.68 us | 12.23 us | 12.83 us | 13.87 us | 1.19x | 1.13x | 1.08x |
| `nqueens_bt` | `idiomatic` | 26.110 ms | 29.055 ms | 26.868 ms | 44.892 ms | 1.72x | 1.55x | 1.67x |
| `nqueens_bt` | `optimized` | 3.976 ms | 4.339 ms | 3.991 ms | 2.409 ms | 0.61x | 0.56x | 0.60x |
| `astar_grid` | `idiomatic` | 1.479 ms | 1.095 ms | 1.473 ms | 1.889 ms | 1.28x | 1.72x | 1.28x |
| `astar_grid` | `optimized` | 853.74 us | 877.71 us | 962.12 us | 922.51 us | 1.08x | 1.05x | 0.96x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
