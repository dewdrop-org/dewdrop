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
| Clang C | 75 | 0.9717× | 29 |
| Rust | 75 | 1.0152× | 31 |
| Upstream Goose | 75 | 0.7923× | 42 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 0.97x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.01x | 1.05x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.52x | 0.89x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.63x | 0.88x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.04x | 1.33x | 1.11x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.29x | 1.39x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.52x |
| Graph Algorithms | 6 | 1.00x | 0.69x | 0.85x | 0.73x |
| Standard Library & Data Structures | 9 | 1.00x | 1.36x | 1.43x | 1.19x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.70x | 1.21x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.38x | 1.00x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.90x | 0.87x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 484 ms / 48.7 KiB | 2266 ms / 1993.8 KiB | 465 ms / 94.9 KiB | 558 ms / 328.1 KiB |
| `02_int_crypto` | 476 ms / 32.6 KiB | 1911 ms / 1967.3 KiB | 461 ms / 94.7 KiB | 555 ms / 309.3 KiB |
| `03_parsing_codecs` | 389 ms / 33.0 KiB | 1960 ms / 1983.0 KiB | 659 ms / 99.0 KiB | 567 ms / 328.4 KiB |
| `04_sorting_search` | 395 ms / 41.0 KiB | 1975 ms / 1994.2 KiB | 463 ms / 91.2 KiB | 553 ms / 320.0 KiB |
| `05_graphs` | 210 ms / 33.2 KiB | 1819 ms / 1969.8 KiB | 410 ms / 90.6 KiB | 552 ms / 310.2 KiB |
| `06_stdlib_collections` | 455 ms / 41.2 KiB | 2241 ms / 2023.5 KiB | 623 ms / 99.0 KiB | 544 ms / 303.3 KiB |
| `07_numerical_linalg` | 443 ms / 49.0 KiB | 1914 ms / 1991.4 KiB | 356 ms / 86.7 KiB | 570 ms / 307.4 KiB |
| `08_codecs_hashing` | 205 ms / 24.7 KiB | 1781 ms / 1966.3 KiB | 310 ms / 86.5 KiB | 554 ms / 303.8 KiB |
| `09_dp_search` | 227 ms / 36.8 KiB | 1840 ms / 1975.4 KiB | 364 ms / 86.5 KiB | 555 ms / 303.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.381 ms | 1.774 ms | 2.320 ms | 2.133 ms | 1.54x | 1.20x | 0.92x |
| `nbody` | `optimized` | 2.065 ms | 2.206 ms | 2.361 ms | 1.243 ms | 0.60x | 0.56x | 0.53x |
| `mandelbrot` | `idiomatic` | 8.356 ms | 8.557 ms | 8.698 ms | 7.922 ms | 0.95x | 0.93x | 0.91x |
| `mandelbrot` | `optimized` | 607.75 us | 631.96 us | 1.359 ms | 369.18 us | 0.61x | 0.58x | 0.27x |
| `matmul` | `idiomatic` | 1.454 ms | 1.483 ms | 1.498 ms | 1.506 ms | 1.04x | 1.02x | 1.01x |
| `matmul` | `optimized` | 96.49 us | 143.59 us | 531.32 us | 89.50 us | 0.93x | 0.62x | 0.17x |
| `spectral_norm` | `idiomatic` | 6.000 ms | 3.978 ms | 6.564 ms | 6.365 ms | 1.06x | 1.60x | 0.97x |
| `spectral_norm` | `optimized` | 1.918 ms | 1.893 ms | 6.266 ms | 1.488 ms | 0.78x | 0.79x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 479.02 us | 518.53 us | 605.35 us | 535.51 us | 1.12x | 1.03x | 0.88x |
| `raytrace_spheres` | `optimized` | 365.51 us | 420.10 us | 424.08 us | 214.39 us | 0.59x | 0.51x | 0.51x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 647.58 us | 691.56 us | 1.024 ms | 792.62 us | 1.22x | 1.15x | 0.77x |
| `sieve` | `optimized` | 452.22 us | 474.73 us | 514.02 us | 210.58 us | 0.47x | 0.44x | 0.41x |
| `sha256` | `idiomatic` | 647.18 us | 742.48 us | 646.46 us | 904.74 us | 1.40x | 1.22x | 1.40x |
| `sha256` | `optimized` | 611.26 us | 652.92 us | 638.10 us | 810.86 us | 1.33x | 1.24x | 1.27x |
| `chacha20` | `idiomatic` | 1.181 ms | 1.288 ms | 1.477 ms | 1.323 ms | 1.12x | 1.03x | 0.90x |
| `chacha20` | `optimized` | 178.91 us | 178.87 us | 522.41 us | 326.49 us | 1.82x | 1.83x | 0.62x |
| `fft` | `idiomatic` | 118.51 us | 132.63 us | 132.79 us | 145.30 us | 1.23x | 1.10x | 1.09x |
| `fft` | `optimized` | 86.08 us | 67.97 us | 108.81 us | 76.66 us | 0.89x | 1.13x | 0.70x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 110.02 us | 58.66 us | 68.72 us | 124.23 us | 1.13x | 2.12x | 1.81x |
| `json_parse` | `optimized` | 57.21 us | 56.09 us | 96.76 us | 81.95 us | 1.43x | 1.46x | 0.85x |
| `csv_parse` | `idiomatic` | 409.80 us | 560.25 us | 387.14 us | 621.70 us | 1.52x | 1.11x | 1.61x |
| `csv_parse` | `optimized` | 262.38 us | 273.70 us | 471.10 us | 267.03 us | 1.02x | 0.98x | 0.57x |
| `base64` | `idiomatic` | 218.23 us | 252.74 us | 256.67 us | 309.81 us | 1.42x | 1.23x | 1.21x |
| `base64` | `optimized` | 196.41 us | 201.07 us | 374.41 us | 217.50 us | 1.11x | 1.08x | 0.58x |
| `lz_compress` | `idiomatic` | 182.35 us | 242.33 us | 257.21 us | 297.11 us | 1.63x | 1.23x | 1.16x |
| `lz_compress` | `optimized` | 168.82 us | 172.23 us | 267.33 us | 193.16 us | 1.14x | 1.12x | 0.72x |
| `expr_eval` | `idiomatic` | 256.22 us | 231.88 us | 325.02 us | 630.01 us | 2.46x | 2.72x | 1.94x |
| `expr_eval` | `optimized` | 239.34 us | 300.95 us | 275.84 us | 364.37 us | 1.52x | 1.21x | 1.32x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.400 ms | 919.76 us | 1.333 ms | 1.676 ms | 0.23x | 1.82x | 1.26x |
| `sort_u64` | `optimized` | 619.65 us | 635.02 us | 761.49 us | 492.42 us | 0.79x | 0.78x | 0.65x |
| `sort_u32` | `idiomatic` | 7.227 ms | 911.60 us | 1.319 ms | 1.659 ms | 0.23x | 1.82x | 1.26x |
| `sort_u32` | `optimized` | 287.75 us | 292.02 us | 344.92 us | 396.34 us | 1.38x | 1.36x | 1.15x |
| `binary_search` | `idiomatic` | 5.966 ms | 1.952 ms | 6.385 ms | 2.447 ms | 0.41x | 1.25x | 0.38x |
| `binary_search` | `optimized` | 5.979 ms | 1.939 ms | 2.007 ms | 1.369 ms | 0.23x | 0.71x | 0.68x |
| `string_search` | `idiomatic` | 2.622 ms | 3.000 ms | 2.363 ms | 4.446 ms | 1.70x | 1.48x | 1.88x |
| `string_search` | `optimized` | 385.59 us | 394.86 us | 1.908 ms | 241.41 us | 0.63x | 0.61x | 0.13x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 899.32 us | 697.79 us | 685.27 us | 630.00 us | 0.70x | 0.90x | 0.92x |
| `dijkstra` | `optimized` | 347.33 us | 346.39 us | 383.71 us | 140.16 us | 0.40x | 0.40x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.360 ms | 662.43 us | 946.27 us | 1.538 ms | 0.35x | 2.32x | 1.63x |
| `kruskal_mst` | `optimized` | 184.08 us | 203.09 us | 215.90 us | 192.50 us | 1.05x | 0.95x | 0.89x |
| `graph_scc_bfs` | `idiomatic` | 270.16 us | 342.88 us | 435.27 us | 293.09 us | 1.08x | 0.85x | 0.67x |
| `graph_scc_bfs` | `optimized` | 368.20 us | 244.80 us | 391.45 us | 488.02 us | 1.33x | 1.99x | 1.25x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.735 ms | 4.549 ms | 2.150 ms | 3.740 ms | 1.37x | 0.82x | 1.74x |
| `hashmap_u64` | `optimized` | 954.91 us | 1.063 ms | 1.053 ms | 1.267 ms | 1.33x | 1.19x | 1.20x |
| `hashmap_str` | `idiomatic` | 315.81 us | 1.252 ms | 311.52 us | 1.034 ms | 3.27x | 0.83x | 3.32x |
| `hashmap_str` | `optimized` | 121.70 us | 118.17 us | 244.25 us | 91.78 us | 0.75x | 0.78x | 0.38x |
| `btree_ordered` | `stdlib` | 3.859 ms | 3.476 ms | 4.097 ms | 4.203 ms | 1.09x | 1.21x | 1.03x |
| `bitset_ops` | `idiomatic` | 874.01 us | 922.86 us | 4.250 ms | 403.71 us | 0.46x | 0.44x | 0.09x |
| `bitset_ops` | `optimized` | 165.74 us | 170.54 us | 398.75 us | 170.31 us | 1.03x | 1.00x | 0.43x |
| `lru_cache` | `stdlib` | 575.93 us | 1.848 ms | 919.11 us | 1.617 ms | 2.81x | 0.88x | 1.76x |
| `fenwick_tree` | `stdlib` | 3.625 ms | 2.524 ms | 2.590 ms | 2.744 ms | 0.76x | 1.09x | 1.06x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 107.04 us | 102.44 us | 206.28 us | 143.97 us | 1.35x | 1.41x | 0.70x |
| `lu_solve` | `optimized` | 83.45 us | 78.62 us | 190.06 us | 111.72 us | 1.34x | 1.42x | 0.59x |
| `conv2d_blur` | `idiomatic` | 255.02 us | 255.18 us | 579.00 us | 220.00 us | 0.86x | 0.86x | 0.38x |
| `conv2d_blur` | `optimized` | 103.63 us | 110.31 us | 199.96 us | 136.73 us | 1.32x | 1.24x | 0.68x |
| `prefix_hist` | `idiomatic` | 117.26 us | 176.60 us | 135.85 us | 212.16 us | 1.81x | 1.20x | 1.56x |
| `prefix_hist` | `optimized` | 84.28 us | 87.65 us | 89.25 us | 117.94 us | 1.40x | 1.35x | 1.32x |
| `monte_carlo_pi` | `idiomatic` | 3.561 ms | 2.684 ms | 3.807 ms | 2.630 ms | 0.74x | 0.98x | 0.69x |
| `monte_carlo_pi` | `optimized` | 854.52 us | 912.10 us | 2.356 ms | 1.014 ms | 1.19x | 1.11x | 0.43x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.680 ms | 1.682 ms | 1.687 ms | 1.698 ms | 1.01x | 1.01x | 1.01x |
| `crc32` | `optimized` | 543.13 us | 554.31 us | 584.66 us | 337.82 us | 0.62x | 0.61x | 0.58x |
| `xxhash64` | `idiomatic` | 138.51 us | 225.93 us | 342.48 us | 181.52 us | 1.31x | 0.80x | 0.53x |
| `xxhash64` | `optimized` | 41.54 us | 41.79 us | 181.35 us | 56.12 us | 1.35x | 1.34x | 0.31x |
| `varint_codec` | `idiomatic` | 1.052 ms | 1.230 ms | 1.213 ms | 1.563 ms | 1.49x | 1.27x | 1.29x |
| `varint_codec` | `optimized` | 738.08 us | 739.06 us | 722.04 us | 868.45 us | 1.18x | 1.18x | 1.20x |
| `utf8_count` | `idiomatic` | 156.45 us | 177.14 us | 125.55 us | 152.02 us | 0.97x | 0.86x | 1.21x |
| `utf8_count` | `optimized` | 55.86 us | 63.47 us | 70.10 us | 30.15 us | 0.54x | 0.48x | 0.43x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 277.78 us | 288.06 us | 226.68 us | 333.71 us | 1.20x | 1.16x | 1.47x |
| `knapsack_dp` | `optimized` | 182.18 us | 181.59 us | 174.28 us | 67.60 us | 0.37x | 0.37x | 0.39x |
| `edit_distance` | `idiomatic` | 516.54 us | 612.28 us | 264.24 us | 355.99 us | 0.69x | 0.58x | 1.35x |
| `edit_distance` | `optimized` | 11.15 us | 12.24 us | 11.82 us | 13.74 us | 1.23x | 1.12x | 1.16x |
| `nqueens_bt` | `idiomatic` | 25.194 ms | 27.663 ms | 25.534 ms | 35.194 ms | 1.40x | 1.27x | 1.38x |
| `nqueens_bt` | `optimized` | 3.960 ms | 4.121 ms | 3.778 ms | 2.515 ms | 0.64x | 0.61x | 0.67x |
| `astar_grid` | `idiomatic` | 1.480 ms | 1.056 ms | 1.387 ms | 1.610 ms | 1.09x | 1.52x | 1.16x |
| `astar_grid` | `optimized` | 849.66 us | 842.17 us | 914.52 us | 774.42 us | 0.91x | 0.92x | 0.85x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
