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
| Clang C | 75 | 1.2717× | 16 |
| Rust | 75 | 1.3117× | 16 |
| Upstream Goose | 75 | 1.0179× | 31 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.97x | 1.25x | 1.27x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.93x | 1.02x | 1.42x |
| Best-Case Optimized | 36 | 1.00x | 1.01x | 1.56x | 1.13x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.01x | 1.58x | 1.14x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.42x | 1.63x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.05x | 1.30x | 1.58x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.88x | 0.86x |
| Graph Algorithms | 6 | 1.00x | 0.86x | 0.80x | 1.08x |
| Standard Library & Data Structures | 9 | 1.00x | 1.34x | 1.38x | 1.54x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.05x | 1.73x | 1.62x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.11x | 1.36x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.91x | 0.98x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 461 ms / 48.7 KiB | 2365 ms / 1993.8 KiB | 524 ms / 94.9 KiB | 590 ms / 304.7 KiB |
| `02_int_crypto` | 545 ms / 32.6 KiB | 2276 ms / 1967.3 KiB | 541 ms / 94.7 KiB | 644 ms / 288.6 KiB |
| `03_parsing_codecs` | 449 ms / 33.0 KiB | 2328 ms / 1983.0 KiB | 750 ms / 99.0 KiB | 624 ms / 302.5 KiB |
| `04_sorting_search` | 466 ms / 41.0 KiB | 2329 ms / 1994.2 KiB | 537 ms / 91.2 KiB | 625 ms / 288.2 KiB |
| `05_graphs` | 256 ms / 33.2 KiB | 2135 ms / 1969.8 KiB | 495 ms / 90.6 KiB | 659 ms / 289.3 KiB |
| `06_stdlib_collections` | 540 ms / 41.2 KiB | 2544 ms / 2023.5 KiB | 708 ms / 99.0 KiB | 664 ms / 282.0 KiB |
| `07_numerical_linalg` | 513 ms / 49.0 KiB | 2283 ms / 1991.4 KiB | 473 ms / 86.7 KiB | 640 ms / 284.9 KiB |
| `08_codecs_hashing` | 217 ms / 24.7 KiB | 2293 ms / 1966.3 KiB | 369 ms / 86.5 KiB | 626 ms / 279.9 KiB |
| `09_dp_search` | 255 ms / 36.8 KiB | 2165 ms / 1975.4 KiB | 443 ms / 86.5 KiB | 648 ms / 282.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.473 ms | 1.864 ms | 2.436 ms | 3.446 ms | 2.34x | 1.85x | 1.41x |
| `nbody` | `optimized` | 2.190 ms | 2.305 ms | 2.469 ms | 3.323 ms | 1.52x | 1.44x | 1.35x |
| `mandelbrot` | `idiomatic` | 9.167 ms | 9.299 ms | 9.217 ms | 8.362 ms | 0.91x | 0.90x | 0.91x |
| `mandelbrot` | `optimized` | 678.00 us | 680.98 us | 1.411 ms | 394.41 us | 0.58x | 0.58x | 0.28x |
| `matmul` | `idiomatic` | 1.745 ms | 1.564 ms | 1.886 ms | 1.833 ms | 1.05x | 1.17x | 0.97x |
| `matmul` | `optimized` | 137.64 us | 152.19 us | 594.83 us | 124.18 us | 0.90x | 0.82x | 0.21x |
| `spectral_norm` | `idiomatic` | 6.296 ms | 4.216 ms | 6.866 ms | 6.580 ms | 1.04x | 1.56x | 0.96x |
| `spectral_norm` | `optimized` | 2.009 ms | 1.969 ms | 6.607 ms | 1.546 ms | 0.77x | 0.79x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 508.26 us | 548.73 us | 645.71 us | 838.47 us | 1.65x | 1.53x | 1.30x |
| `raytrace_spheres` | `optimized` | 382.88 us | 445.30 us | 451.12 us | 608.20 us | 1.59x | 1.37x | 1.35x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 687.06 us | 717.37 us | 1.051 ms | 1.904 ms | 2.77x | 2.65x | 1.81x |
| `sieve` | `optimized` | 472.56 us | 486.62 us | 535.73 us | 524.54 us | 1.11x | 1.08x | 0.98x |
| `sha256` | `idiomatic` | 684.65 us | 772.42 us | 672.38 us | 1.185 ms | 1.73x | 1.53x | 1.76x |
| `sha256` | `optimized` | 644.08 us | 679.13 us | 663.99 us | 961.60 us | 1.49x | 1.42x | 1.45x |
| `chacha20` | `idiomatic` | 1.251 ms | 1.340 ms | 1.556 ms | 2.478 ms | 1.98x | 1.85x | 1.59x |
| `chacha20` | `optimized` | 187.91 us | 186.64 us | 853.88 us | 372.17 us | 1.98x | 1.99x | 0.44x |
| `fft` | `idiomatic` | 123.46 us | 135.93 us | 150.41 us | 185.13 us | 1.50x | 1.36x | 1.23x |
| `fft` | `optimized` | 89.50 us | 69.11 us | 118.94 us | 93.12 us | 1.04x | 1.35x | 0.78x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 116.90 us | 63.45 us | 74.99 us | 132.10 us | 1.13x | 2.08x | 1.76x |
| `json_parse` | `optimized` | 60.13 us | 61.33 us | 104.08 us | 84.91 us | 1.41x | 1.38x | 0.82x |
| `csv_parse` | `idiomatic` | 433.55 us | 616.77 us | 419.42 us | 720.69 us | 1.66x | 1.17x | 1.72x |
| `csv_parse` | `optimized` | 277.50 us | 292.14 us | 504.86 us | 433.97 us | 1.56x | 1.49x | 0.86x |
| `base64` | `idiomatic` | 226.51 us | 268.21 us | 273.17 us | 442.49 us | 1.95x | 1.65x | 1.62x |
| `base64` | `optimized` | 206.57 us | 214.47 us | 404.07 us | 250.33 us | 1.21x | 1.17x | 0.62x |
| `lz_compress` | `idiomatic` | 194.23 us | 260.92 us | 274.15 us | 348.00 us | 1.79x | 1.33x | 1.27x |
| `lz_compress` | `optimized` | 184.83 us | 188.30 us | 287.01 us | 217.05 us | 1.17x | 1.15x | 0.76x |
| `expr_eval` | `idiomatic` | 277.41 us | 252.51 us | 352.79 us | 707.22 us | 2.55x | 2.80x | 2.00x |
| `expr_eval` | `optimized` | 260.06 us | 324.35 us | 289.45 us | 471.34 us | 1.81x | 1.45x | 1.63x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.836 ms | 1.025 ms | 1.435 ms | 2.590 ms | 0.33x | 2.53x | 1.81x |
| `sort_u64` | `optimized` | 666.15 us | 697.20 us | 807.26 us | 954.04 us | 1.43x | 1.37x | 1.18x |
| `sort_u32` | `idiomatic` | 7.570 ms | 961.27 us | 1.405 ms | 2.621 ms | 0.35x | 2.73x | 1.87x |
| `sort_u32` | `optimized` | 308.40 us | 309.47 us | 403.61 us | 463.27 us | 1.50x | 1.50x | 1.15x |
| `binary_search` | `idiomatic` | 6.326 ms | 2.129 ms | 7.749 ms | 7.847 ms | 1.24x | 3.69x | 1.01x |
| `binary_search` | `optimized` | 6.371 ms | 2.104 ms | 4.565 ms | 1.783 ms | 0.28x | 0.85x | 0.39x |
| `string_search` | `idiomatic` | 2.849 ms | 3.180 ms | 4.064 ms | 4.866 ms | 1.71x | 1.53x | 1.20x |
| `string_search` | `optimized` | 398.29 us | 399.24 us | 2.195 ms | 784.59 us | 1.97x | 1.97x | 0.36x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 1.200 ms | 1.023 ms | 732.02 us | 1.306 ms | 1.09x | 1.28x | 1.78x |
| `dijkstra` | `optimized` | 382.14 us | 523.38 us | 419.76 us | 173.34 us | 0.45x | 0.33x | 0.41x |
| `kruskal_mst` | `idiomatic` | 4.662 ms | 1.041 ms | 1.001 ms | 2.227 ms | 0.48x | 2.14x | 2.22x |
| `kruskal_mst` | `optimized` | 198.30 us | 371.29 us | 227.71 us | 332.11 us | 1.67x | 0.89x | 1.46x |
| `graph_scc_bfs` | `idiomatic` | 314.13 us | 379.59 us | 477.35 us | 798.20 us | 2.54x | 2.10x | 1.67x |
| `graph_scc_bfs` | `optimized` | 397.22 us | 278.87 us | 418.05 us | 629.02 us | 1.58x | 2.26x | 1.50x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.169 ms | 5.126 ms | 2.326 ms | 4.280 ms | 1.35x | 0.83x | 1.84x |
| `hashmap_u64` | `optimized` | 1.030 ms | 1.140 ms | 1.128 ms | 1.529 ms | 1.48x | 1.34x | 1.36x |
| `hashmap_str` | `idiomatic` | 327.40 us | 1.303 ms | 329.15 us | 1.236 ms | 3.78x | 0.95x | 3.76x |
| `hashmap_str` | `optimized` | 129.79 us | 123.90 us | 242.33 us | 100.95 us | 0.78x | 0.81x | 0.42x |
| `btree_ordered` | `stdlib` | 4.213 ms | 3.723 ms | 4.282 ms | 5.232 ms | 1.24x | 1.41x | 1.22x |
| `bitset_ops` | `idiomatic` | 925.27 us | 971.56 us | 4.568 ms | 1.742 ms | 1.88x | 1.79x | 0.38x |
| `bitset_ops` | `optimized` | 171.98 us | 185.18 us | 416.79 us | 250.44 us | 1.46x | 1.35x | 0.60x |
| `lru_cache` | `stdlib` | 655.81 us | 2.027 ms | 954.43 us | 1.986 ms | 3.03x | 0.98x | 2.08x |
| `fenwick_tree` | `stdlib` | 3.731 ms | 2.487 ms | 2.558 ms | 2.969 ms | 0.80x | 1.19x | 1.16x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 108.72 us | 104.23 us | 214.75 us | 158.99 us | 1.46x | 1.53x | 0.74x |
| `lu_solve` | `optimized` | 86.37 us | 82.40 us | 198.86 us | 154.36 us | 1.79x | 1.87x | 0.78x |
| `conv2d_blur` | `idiomatic` | 268.89 us | 280.00 us | 600.75 us | 333.26 us | 1.24x | 1.19x | 0.55x |
| `conv2d_blur` | `optimized` | 108.40 us | 110.52 us | 210.98 us | 204.94 us | 1.89x | 1.85x | 0.97x |
| `prefix_hist` | `idiomatic` | 120.84 us | 197.84 us | 143.81 us | 296.87 us | 2.46x | 1.50x | 2.06x |
| `prefix_hist` | `optimized` | 84.40 us | 95.18 us | 94.22 us | 178.15 us | 2.11x | 1.87x | 1.89x |
| `monte_carlo_pi` | `idiomatic` | 3.708 ms | 2.800 ms | 3.987 ms | 4.343 ms | 1.17x | 1.55x | 1.09x |
| `monte_carlo_pi` | `optimized` | 893.68 us | 977.09 us | 2.494 ms | 1.113 ms | 1.25x | 1.14x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.819 ms | 1.781 ms | 1.777 ms | 1.844 ms | 1.01x | 1.04x | 1.04x |
| `crc32` | `optimized` | 582.11 us | 587.79 us | 607.99 us | 360.50 us | 0.62x | 0.61x | 0.59x |
| `xxhash64` | `idiomatic` | 144.66 us | 234.77 us | 355.56 us | 332.56 us | 2.30x | 1.42x | 0.94x |
| `xxhash64` | `optimized` | 44.28 us | 43.97 us | 188.35 us | 62.48 us | 1.41x | 1.42x | 0.33x |
| `varint_codec` | `idiomatic` | 1.108 ms | 1.281 ms | 1.282 ms | 1.693 ms | 1.53x | 1.32x | 1.32x |
| `varint_codec` | `optimized` | 777.14 us | 757.77 us | 750.94 us | 1.024 ms | 1.32x | 1.35x | 1.36x |
| `utf8_count` | `idiomatic` | 165.77 us | 192.60 us | 129.29 us | 291.72 us | 1.76x | 1.51x | 2.26x |
| `utf8_count` | `optimized` | 58.76 us | 65.58 us | 72.48 us | 34.81 us | 0.59x | 0.53x | 0.48x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 283.80 us | 306.05 us | 246.57 us | 444.02 us | 1.56x | 1.45x | 1.80x |
| `knapsack_dp` | `optimized` | 186.88 us | 192.42 us | 184.57 us | 71.89 us | 0.38x | 0.37x | 0.39x |
| `edit_distance` | `idiomatic` | 534.61 us | 639.20 us | 292.81 us | 458.68 us | 0.86x | 0.72x | 1.57x |
| `edit_distance` | `optimized` | 12.16 us | 12.83 us | 12.46 us | 14.79 us | 1.22x | 1.15x | 1.19x |
| `nqueens_bt` | `idiomatic` | 26.553 ms | 29.060 ms | 27.060 ms | 47.758 ms | 1.80x | 1.64x | 1.76x |
| `nqueens_bt` | `optimized` | 4.150 ms | 4.293 ms | 3.978 ms | 2.501 ms | 0.60x | 0.58x | 0.63x |
| `astar_grid` | `idiomatic` | 1.559 ms | 1.102 ms | 1.481 ms | 1.923 ms | 1.23x | 1.74x | 1.30x |
| `astar_grid` | `optimized` | 901.64 us | 895.38 us | 979.74 us | 944.63 us | 1.05x | 1.06x | 0.96x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
