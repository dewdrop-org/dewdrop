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
| Clang C | 75 | 1.2829× | 16 |
| Rust | 75 | 1.3485× | 15 |
| Upstream Goose | 75 | 1.0535× | 29 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.22x | 1.28x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.91x | 1.00x | 1.45x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.51x | 1.13x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.61x | 1.21x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.32x | 1.60x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.27x | 1.65x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.85x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 1.11x |
| Standard Library & Data Structures | 9 | 1.00x | 1.34x | 1.39x | 1.51x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.70x | 1.55x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.39x | 1.21x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.89x | 1.01x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 492 ms / 48.7 KiB | 2373 ms / 1993.8 KiB | 538 ms / 94.9 KiB | 665 ms / 303.1 KiB |
| `02_int_crypto` | 520 ms / 32.6 KiB | 2207 ms / 1967.3 KiB | 517 ms / 94.7 KiB | 597 ms / 286.8 KiB |
| `03_parsing_codecs` | 428 ms / 33.0 KiB | 2333 ms / 1983.0 KiB | 744 ms / 99.0 KiB | 610 ms / 299.0 KiB |
| `04_sorting_search` | 450 ms / 41.0 KiB | 2342 ms / 1994.2 KiB | 518 ms / 91.2 KiB | 592 ms / 286.8 KiB |
| `05_graphs` | 237 ms / 33.2 KiB | 2171 ms / 1969.8 KiB | 471 ms / 90.6 KiB | 600 ms / 287.8 KiB |
| `06_stdlib_collections` | 520 ms / 41.2 KiB | 2618 ms / 2023.5 KiB | 689 ms / 99.0 KiB | 594 ms / 280.1 KiB |
| `07_numerical_linalg` | 513 ms / 49.0 KiB | 2270 ms / 1991.4 KiB | 416 ms / 86.7 KiB | 608 ms / 283.2 KiB |
| `08_codecs_hashing` | 202 ms / 24.7 KiB | 2188 ms / 1966.3 KiB | 371 ms / 86.5 KiB | 614 ms / 278.2 KiB |
| `09_dp_search` | 266 ms / 36.8 KiB | 2224 ms / 1975.4 KiB | 422 ms / 86.5 KiB | 613 ms / 281.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.429 ms | 1.905 ms | 2.436 ms | 3.887 ms | 2.72x | 2.04x | 1.60x |
| `nbody` | `optimized` | 2.157 ms | 2.333 ms | 2.440 ms | 3.332 ms | 1.54x | 1.43x | 1.37x |
| `mandelbrot` | `idiomatic` | 8.993 ms | 9.254 ms | 9.336 ms | 8.442 ms | 0.94x | 0.91x | 0.90x |
| `mandelbrot` | `optimized` | 639.18 us | 676.79 us | 1.406 ms | 396.70 us | 0.62x | 0.59x | 0.28x |
| `matmul` | `idiomatic` | 1.567 ms | 1.552 ms | 1.529 ms | 1.697 ms | 1.08x | 1.09x | 1.11x |
| `matmul` | `optimized` | 103.74 us | 150.24 us | 546.33 us | 125.09 us | 1.21x | 0.83x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.429 ms | 4.284 ms | 6.856 ms | 6.595 ms | 1.03x | 1.54x | 0.96x |
| `spectral_norm` | `optimized` | 2.036 ms | 1.997 ms | 6.790 ms | 1.577 ms | 0.77x | 0.79x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 514.71 us | 556.16 us | 642.27 us | 855.13 us | 1.66x | 1.54x | 1.33x |
| `raytrace_spheres` | `optimized` | 388.98 us | 452.15 us | 447.42 us | 614.96 us | 1.58x | 1.36x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 694.06 us | 720.20 us | 1.052 ms | 1.852 ms | 2.67x | 2.57x | 1.76x |
| `sieve` | `optimized` | 477.75 us | 494.39 us | 539.67 us | 541.05 us | 1.13x | 1.09x | 1.00x |
| `sha256` | `idiomatic` | 692.10 us | 781.75 us | 676.53 us | 1.181 ms | 1.71x | 1.51x | 1.75x |
| `sha256` | `optimized` | 645.79 us | 681.17 us | 666.35 us | 959.79 us | 1.49x | 1.41x | 1.44x |
| `chacha20` | `idiomatic` | 1.247 ms | 1.353 ms | 1.590 ms | 2.475 ms | 1.99x | 1.83x | 1.56x |
| `chacha20` | `optimized` | 188.67 us | 189.53 us | 546.62 us | 362.59 us | 1.92x | 1.91x | 0.66x |
| `fft` | `idiomatic` | 124.77 us | 132.41 us | 143.59 us | 183.86 us | 1.47x | 1.39x | 1.28x |
| `fft` | `optimized` | 92.41 us | 65.80 us | 118.58 us | 90.88 us | 0.98x | 1.38x | 0.77x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 116.51 us | 63.65 us | 71.04 us | 165.56 us | 1.42x | 2.60x | 2.33x |
| `json_parse` | `optimized` | 62.01 us | 61.18 us | 101.94 us | 86.92 us | 1.40x | 1.42x | 0.85x |
| `csv_parse` | `idiomatic` | 461.15 us | 613.32 us | 406.25 us | 852.12 us | 1.85x | 1.39x | 2.10x |
| `csv_parse` | `optimized` | 280.78 us | 291.40 us | 494.97 us | 438.06 us | 1.56x | 1.50x | 0.89x |
| `base64` | `idiomatic` | 230.01 us | 270.19 us | 268.92 us | 443.96 us | 1.93x | 1.64x | 1.65x |
| `base64` | `optimized` | 208.00 us | 215.34 us | 396.63 us | 247.56 us | 1.19x | 1.15x | 0.62x |
| `lz_compress` | `idiomatic` | 195.88 us | 259.03 us | 270.30 us | 350.09 us | 1.79x | 1.35x | 1.30x |
| `lz_compress` | `optimized` | 180.78 us | 185.97 us | 281.43 us | 220.05 us | 1.22x | 1.18x | 0.78x |
| `expr_eval` | `idiomatic` | 270.95 us | 249.45 us | 354.96 us | 761.72 us | 2.81x | 3.05x | 2.15x |
| `expr_eval` | `optimized` | 262.31 us | 329.31 us | 291.39 us | 483.71 us | 1.84x | 1.47x | 1.66x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.736 ms | 954.29 us | 1.386 ms | 2.584 ms | 0.33x | 2.71x | 1.86x |
| `sort_u64` | `optimized` | 647.15 us | 655.38 us | 789.60 us | 926.16 us | 1.43x | 1.41x | 1.17x |
| `sort_u32` | `idiomatic` | 7.589 ms | 937.02 us | 1.370 ms | 2.550 ms | 0.34x | 2.72x | 1.86x |
| `sort_u32` | `optimized` | 298.25 us | 295.95 us | 354.69 us | 460.13 us | 1.54x | 1.55x | 1.30x |
| `binary_search` | `idiomatic` | 6.307 ms | 2.062 ms | 6.695 ms | 7.694 ms | 1.22x | 3.73x | 1.15x |
| `binary_search` | `optimized` | 6.316 ms | 2.046 ms | 2.148 ms | 1.697 ms | 0.27x | 0.83x | 0.79x |
| `string_search` | `idiomatic` | 2.754 ms | 3.119 ms | 2.477 ms | 4.675 ms | 1.70x | 1.50x | 1.89x |
| `string_search` | `optimized` | 398.61 us | 403.92 us | 2.063 ms | 761.12 us | 1.91x | 1.88x | 0.37x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 934.51 us | 727.66 us | 712.72 us | 1.145 ms | 1.23x | 1.57x | 1.61x |
| `dijkstra` | `optimized` | 358.76 us | 362.89 us | 403.03 us | 148.42 us | 0.41x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.595 ms | 691.14 us | 987.11 us | 2.178 ms | 0.47x | 3.15x | 2.21x |
| `kruskal_mst` | `optimized` | 187.00 us | 210.17 us | 229.54 us | 329.69 us | 1.76x | 1.57x | 1.44x |
| `graph_scc_bfs` | `idiomatic` | 288.83 us | 357.92 us | 448.46 us | 788.36 us | 2.73x | 2.20x | 1.76x |
| `graph_scc_bfs` | `optimized` | 379.45 us | 264.03 us | 408.83 us | 601.73 us | 1.59x | 2.28x | 1.47x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.946 ms | 4.708 ms | 2.223 ms | 4.110 ms | 1.40x | 0.87x | 1.85x |
| `hashmap_u64` | `optimized` | 997.93 us | 1.086 ms | 1.075 ms | 1.405 ms | 1.41x | 1.29x | 1.31x |
| `hashmap_str` | `idiomatic` | 323.50 us | 1.283 ms | 315.26 us | 1.168 ms | 3.61x | 0.91x | 3.70x |
| `hashmap_str` | `optimized` | 124.62 us | 126.43 us | 242.04 us | 94.15 us | 0.76x | 0.74x | 0.39x |
| `btree_ordered` | `stdlib` | 4.006 ms | 3.611 ms | 4.086 ms | 5.183 ms | 1.29x | 1.44x | 1.27x |
| `bitset_ops` | `idiomatic` | 907.46 us | 943.50 us | 4.370 ms | 1.703 ms | 1.88x | 1.80x | 0.39x |
| `bitset_ops` | `optimized` | 167.90 us | 175.25 us | 408.34 us | 235.56 us | 1.40x | 1.34x | 0.58x |
| `lru_cache` | `stdlib` | 621.56 us | 1.935 ms | 937.91 us | 1.869 ms | 3.01x | 0.97x | 1.99x |
| `fenwick_tree` | `stdlib` | 3.808 ms | 2.472 ms | 2.663 ms | 2.832 ms | 0.74x | 1.15x | 1.06x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 108.69 us | 103.20 us | 208.56 us | 152.05 us | 1.40x | 1.47x | 0.73x |
| `lu_solve` | `optimized` | 84.17 us | 79.28 us | 190.41 us | 150.23 us | 1.78x | 1.89x | 0.79x |
| `conv2d_blur` | `idiomatic` | 264.84 us | 264.23 us | 585.48 us | 325.41 us | 1.23x | 1.23x | 0.56x |
| `conv2d_blur` | `optimized` | 105.18 us | 104.33 us | 199.62 us | 156.09 us | 1.48x | 1.50x | 0.78x |
| `prefix_hist` | `idiomatic` | 118.91 us | 177.79 us | 139.11 us | 286.79 us | 2.41x | 1.61x | 2.06x |
| `prefix_hist` | `optimized` | 83.41 us | 88.84 us | 90.74 us | 175.42 us | 2.10x | 1.97x | 1.93x |
| `monte_carlo_pi` | `idiomatic` | 3.677 ms | 2.735 ms | 3.935 ms | 4.248 ms | 1.16x | 1.55x | 1.08x |
| `monte_carlo_pi` | `optimized` | 881.62 us | 951.08 us | 2.441 ms | 1.095 ms | 1.24x | 1.15x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.770 ms | 1.767 ms | 1.772 ms | 1.798 ms | 1.02x | 1.02x | 1.01x |
| `crc32` | `optimized` | 569.59 us | 582.83 us | 603.86 us | 351.21 us | 0.62x | 0.60x | 0.58x |
| `xxhash64` | `idiomatic` | 142.63 us | 229.73 us | 357.51 us | 323.45 us | 2.27x | 1.41x | 0.90x |
| `xxhash64` | `optimized` | 43.55 us | 43.64 us | 189.31 us | 61.44 us | 1.41x | 1.41x | 0.32x |
| `varint_codec` | `idiomatic` | 1.088 ms | 1.270 ms | 1.282 ms | 1.665 ms | 1.53x | 1.31x | 1.30x |
| `varint_codec` | `optimized` | 769.42 us | 750.45 us | 753.00 us | 1.014 ms | 1.32x | 1.35x | 1.35x |
| `utf8_count` | `idiomatic` | 161.69 us | 190.90 us | 130.46 us | 301.41 us | 1.86x | 1.58x | 2.31x |
| `utf8_count` | `optimized` | 57.45 us | 64.62 us | 74.52 us | 34.56 us | 0.60x | 0.53x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 290.29 us | 301.25 us | 235.96 us | 451.55 us | 1.56x | 1.50x | 1.91x |
| `knapsack_dp` | `optimized` | 191.51 us | 189.32 us | 182.56 us | 70.19 us | 0.37x | 0.37x | 0.38x |
| `edit_distance` | `idiomatic` | 537.79 us | 631.20 us | 275.73 us | 455.74 us | 0.85x | 0.72x | 1.65x |
| `edit_distance` | `optimized` | 12.00 us | 12.62 us | 12.30 us | 14.44 us | 1.20x | 1.14x | 1.17x |
| `nqueens_bt` | `idiomatic` | 26.300 ms | 28.678 ms | 26.538 ms | 43.602 ms | 1.66x | 1.52x | 1.64x |
| `nqueens_bt` | `optimized` | 4.112 ms | 4.272 ms | 3.937 ms | 2.526 ms | 0.61x | 0.59x | 0.64x |
| `astar_grid` | `idiomatic` | 1.537 ms | 1.096 ms | 1.445 ms | 2.546 ms | 1.66x | 2.32x | 1.76x |
| `astar_grid` | `optimized` | 882.00 us | 884.98 us | 952.73 us | 941.97 us | 1.07x | 1.06x | 0.99x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
