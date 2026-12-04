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
| Clang C | 75 | 1.3242× | 15 |
| Rust | 75 | 1.3818× | 16 |
| Upstream Goose | 75 | 1.0748× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 1.32x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.01x | 1.52x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.53x | 1.14x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.67x | 1.30x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.04x | 1.37x | 1.60x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.29x | 1.63x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.72x | 0.94x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.84x | 1.16x |
| Standard Library & Data Structures | 9 | 1.00x | 1.34x | 1.39x | 1.55x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.71x | 1.59x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.16x | 1.37x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.92x | 1.04x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 426 ms / 48.7 KiB | 2153 ms / 1993.8 KiB | 472 ms / 94.9 KiB | 566 ms / 305.9 KiB |
| `02_int_crypto` | 465 ms / 32.6 KiB | 1957 ms / 1967.3 KiB | 482 ms / 94.7 KiB | 594 ms / 287.5 KiB |
| `03_parsing_codecs` | 426 ms / 33.0 KiB | 2057 ms / 1983.0 KiB | 673 ms / 99.0 KiB | 571 ms / 299.5 KiB |
| `04_sorting_search` | 418 ms / 41.0 KiB | 2167 ms / 1994.2 KiB | 514 ms / 91.2 KiB | 570 ms / 286.1 KiB |
| `05_graphs` | 221 ms / 33.2 KiB | 1927 ms / 1969.8 KiB | 451 ms / 90.6 KiB | 561 ms / 287.8 KiB |
| `06_stdlib_collections` | 465 ms / 41.2 KiB | 2164 ms / 2023.5 KiB | 646 ms / 99.0 KiB | 577 ms / 280.8 KiB |
| `07_numerical_linalg` | 474 ms / 49.0 KiB | 1989 ms / 1991.4 KiB | 383 ms / 86.7 KiB | 547 ms / 283.8 KiB |
| `08_codecs_hashing` | 177 ms / 24.7 KiB | 1779 ms / 1966.3 KiB | 323 ms / 86.5 KiB | 549 ms / 278.8 KiB |
| `09_dp_search` | 241 ms / 36.8 KiB | 1822 ms / 1975.4 KiB | 376 ms / 86.5 KiB | 549 ms / 282.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.325 ms | 1.721 ms | 2.238 ms | 3.937 ms | 2.97x | 2.29x | 1.76x |
| `nbody` | `optimized` | 2.016 ms | 2.116 ms | 2.301 ms | 3.257 ms | 1.62x | 1.54x | 1.42x |
| `mandelbrot` | `idiomatic` | 8.240 ms | 8.785 ms | 8.493 ms | 8.400 ms | 1.02x | 0.96x | 0.99x |
| `mandelbrot` | `optimized` | 576.48 us | 616.40 us | 1.313 ms | 386.52 us | 0.67x | 0.63x | 0.29x |
| `matmul` | `idiomatic` | 1.394 ms | 1.428 ms | 1.449 ms | 1.904 ms | 1.37x | 1.33x | 1.31x |
| `matmul` | `optimized` | 93.95 us | 138.85 us | 510.99 us | 124.82 us | 1.33x | 0.90x | 0.24x |
| `spectral_norm` | `idiomatic` | 5.801 ms | 3.889 ms | 6.429 ms | 6.175 ms | 1.06x | 1.59x | 0.96x |
| `spectral_norm` | `optimized` | 1.860 ms | 1.821 ms | 6.472 ms | 1.462 ms | 0.79x | 0.80x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 464.42 us | 506.32 us | 635.15 us | 781.34 us | 1.68x | 1.54x | 1.23x |
| `raytrace_spheres` | `optimized` | 351.56 us | 409.26 us | 448.61 us | 560.44 us | 1.59x | 1.37x | 1.25x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 619.08 us | 673.61 us | 1.003 ms | 1.653 ms | 2.67x | 2.45x | 1.65x |
| `sieve` | `optimized` | 439.47 us | 459.39 us | 510.68 us | 495.83 us | 1.13x | 1.08x | 0.97x |
| `sha256` | `idiomatic` | 609.99 us | 712.97 us | 624.74 us | 1.101 ms | 1.81x | 1.54x | 1.76x |
| `sha256` | `optimized` | 603.68 us | 632.55 us | 631.69 us | 889.43 us | 1.47x | 1.41x | 1.41x |
| `chacha20` | `idiomatic` | 1.141 ms | 1.235 ms | 1.446 ms | 2.312 ms | 2.03x | 1.87x | 1.60x |
| `chacha20` | `optimized` | 171.75 us | 172.37 us | 505.33 us | 329.28 us | 1.92x | 1.91x | 0.65x |
| `fft` | `idiomatic` | 115.58 us | 131.01 us | 136.82 us | 165.97 us | 1.44x | 1.27x | 1.21x |
| `fft` | `optimized` | 83.41 us | 65.92 us | 112.86 us | 81.58 us | 0.98x | 1.24x | 0.72x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 105.78 us | 60.36 us | 66.49 us | 148.92 us | 1.41x | 2.47x | 2.24x |
| `json_parse` | `optimized` | 55.48 us | 57.59 us | 98.75 us | 80.45 us | 1.45x | 1.40x | 0.81x |
| `csv_parse` | `idiomatic` | 420.05 us | 580.79 us | 378.52 us | 789.85 us | 1.88x | 1.36x | 2.09x |
| `csv_parse` | `optimized` | 261.82 us | 274.81 us | 468.57 us | 411.00 us | 1.57x | 1.50x | 0.88x |
| `base64` | `idiomatic` | 215.44 us | 255.21 us | 258.52 us | 416.67 us | 1.93x | 1.63x | 1.61x |
| `base64` | `optimized` | 201.37 us | 194.40 us | 379.66 us | 230.53 us | 1.14x | 1.19x | 0.61x |
| `lz_compress` | `idiomatic` | 185.49 us | 233.56 us | 260.44 us | 320.32 us | 1.73x | 1.37x | 1.23x |
| `lz_compress` | `optimized` | 174.62 us | 171.49 us | 266.89 us | 203.63 us | 1.17x | 1.19x | 0.76x |
| `expr_eval` | `idiomatic` | 232.58 us | 226.88 us | 323.78 us | 692.52 us | 2.98x | 3.05x | 2.14x |
| `expr_eval` | `optimized` | 250.47 us | 276.44 us | 269.19 us | 414.05 us | 1.65x | 1.50x | 1.54x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.151 ms | 894.98 us | 1.317 ms | 3.598 ms | 0.50x | 4.02x | 2.73x |
| `sort_u64` | `optimized` | 605.72 us | 613.25 us | 734.66 us | 852.72 us | 1.41x | 1.39x | 1.16x |
| `sort_u32` | `idiomatic` | 7.081 ms | 881.26 us | 1.282 ms | 3.561 ms | 0.50x | 4.04x | 2.78x |
| `sort_u32` | `optimized` | 282.37 us | 280.88 us | 329.04 us | 422.27 us | 1.50x | 1.50x | 1.28x |
| `binary_search` | `idiomatic` | 5.921 ms | 1.846 ms | 6.141 ms | 6.825 ms | 1.15x | 3.70x | 1.11x |
| `binary_search` | `optimized` | 5.965 ms | 1.840 ms | 1.935 ms | 1.837 ms | 0.31x | 1.00x | 0.95x |
| `string_search` | `idiomatic` | 2.580 ms | 2.929 ms | 2.279 ms | 4.354 ms | 1.69x | 1.49x | 1.91x |
| `string_search` | `optimized` | 356.45 us | 379.57 us | 1.933 ms | 706.68 us | 1.98x | 1.86x | 0.37x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 878.63 us | 680.84 us | 675.92 us | 1.071 ms | 1.22x | 1.57x | 1.58x |
| `dijkstra` | `optimized` | 337.43 us | 346.45 us | 370.13 us | 136.41 us | 0.40x | 0.39x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.219 ms | 646.55 us | 919.72 us | 2.851 ms | 0.68x | 4.41x | 3.10x |
| `kruskal_mst` | `optimized` | 179.59 us | 198.75 us | 210.06 us | 299.23 us | 1.67x | 1.51x | 1.42x |
| `graph_scc_bfs` | `idiomatic` | 265.81 us | 338.56 us | 416.55 us | 779.15 us | 2.93x | 2.30x | 1.87x |
| `graph_scc_bfs` | `optimized` | 363.64 us | 248.01 us | 383.30 us | 552.02 us | 1.52x | 2.23x | 1.44x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.635 ms | 4.385 ms | 2.119 ms | 3.730 ms | 1.42x | 0.85x | 1.76x |
| `hashmap_u64` | `optimized` | 933.23 us | 1.036 ms | 1.030 ms | 1.272 ms | 1.36x | 1.23x | 1.23x |
| `hashmap_str` | `idiomatic` | 312.40 us | 1.219 ms | 300.31 us | 1.187 ms | 3.80x | 0.97x | 3.95x |
| `hashmap_str` | `optimized` | 118.07 us | 116.67 us | 230.50 us | 89.10 us | 0.75x | 0.76x | 0.39x |
| `btree_ordered` | `stdlib` | 3.716 ms | 3.393 ms | 3.813 ms | 4.862 ms | 1.31x | 1.43x | 1.28x |
| `bitset_ops` | `idiomatic` | 841.57 us | 863.27 us | 4.163 ms | 1.597 ms | 1.90x | 1.85x | 0.38x |
| `bitset_ops` | `optimized` | 157.03 us | 164.80 us | 380.56 us | 257.34 us | 1.64x | 1.56x | 0.68x |
| `lru_cache` | `stdlib` | 590.63 us | 1.797 ms | 877.31 us | 1.772 ms | 3.00x | 0.99x | 2.02x |
| `fenwick_tree` | `stdlib` | 3.551 ms | 2.250 ms | 2.255 ms | 2.712 ms | 0.76x | 1.21x | 1.20x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 102.49 us | 98.30 us | 199.04 us | 152.92 us | 1.49x | 1.56x | 0.77x |
| `lu_solve` | `optimized` | 80.49 us | 75.94 us | 187.08 us | 143.14 us | 1.78x | 1.89x | 0.77x |
| `conv2d_blur` | `idiomatic` | 246.66 us | 246.60 us | 552.98 us | 306.65 us | 1.24x | 1.24x | 0.55x |
| `conv2d_blur` | `optimized` | 100.13 us | 100.25 us | 190.51 us | 149.30 us | 1.49x | 1.49x | 0.78x |
| `prefix_hist` | `idiomatic` | 113.25 us | 169.67 us | 131.78 us | 311.89 us | 2.75x | 1.84x | 2.37x |
| `prefix_hist` | `optimized` | 80.41 us | 84.35 us | 86.80 us | 165.57 us | 2.06x | 1.96x | 1.91x |
| `monte_carlo_pi` | `idiomatic` | 3.413 ms | 2.551 ms | 3.671 ms | 3.977 ms | 1.17x | 1.56x | 1.08x |
| `monte_carlo_pi` | `optimized` | 824.47 us | 885.17 us | 2.266 ms | 1.021 ms | 1.24x | 1.15x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.659 ms | 1.832 ms | 1.672 ms | 1.675 ms | 1.01x | 0.91x | 1.00x |
| `crc32` | `optimized` | 531.47 us | 594.98 us | 564.95 us | 330.70 us | 0.62x | 0.56x | 0.59x |
| `xxhash64` | `idiomatic` | 135.42 us | 221.82 us | 336.01 us | 305.24 us | 2.25x | 1.38x | 0.91x |
| `xxhash64` | `optimized` | 40.55 us | 44.13 us | 179.73 us | 58.46 us | 1.44x | 1.32x | 0.33x |
| `varint_codec` | `idiomatic` | 1.016 ms | 1.262 ms | 1.186 ms | 1.515 ms | 1.49x | 1.20x | 1.28x |
| `varint_codec` | `optimized` | 717.97 us | 741.65 us | 706.98 us | 973.66 us | 1.36x | 1.31x | 1.38x |
| `utf8_count` | `idiomatic` | 161.74 us | 175.63 us | 121.38 us | 282.73 us | 1.75x | 1.61x | 2.33x |
| `utf8_count` | `optimized` | 57.34 us | 61.57 us | 68.73 us | 33.53 us | 0.58x | 0.54x | 0.49x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 273.76 us | 301.49 us | 224.72 us | 421.95 us | 1.54x | 1.40x | 1.88x |
| `knapsack_dp` | `optimized` | 179.15 us | 176.67 us | 172.72 us | 68.32 us | 0.38x | 0.39x | 0.40x |
| `edit_distance` | `idiomatic` | 511.11 us | 590.37 us | 271.25 us | 421.31 us | 0.82x | 0.71x | 1.55x |
| `edit_distance` | `optimized` | 10.80 us | 11.71 us | 11.41 us | 14.15 us | 1.31x | 1.21x | 1.24x |
| `nqueens_bt` | `idiomatic` | 24.300 ms | 26.391 ms | 24.567 ms | 41.137 ms | 1.69x | 1.56x | 1.67x |
| `nqueens_bt` | `optimized` | 3.852 ms | 3.991 ms | 3.853 ms | 2.449 ms | 0.64x | 0.61x | 0.64x |
| `astar_grid` | `idiomatic` | 1.429 ms | 1.029 ms | 1.430 ms | 2.510 ms | 1.76x | 2.44x | 1.75x |
| `astar_grid` | `optimized` | 825.83 us | 814.84 us | 933.99 us | 912.93 us | 1.11x | 1.12x | 0.98x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
