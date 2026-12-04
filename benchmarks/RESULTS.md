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
| Clang C | 75 | 1.3657× | 16 |
| Rust | 75 | 1.4388× | 15 |
| Upstream Goose | 75 | 1.1215× | 27 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.22x | 1.37x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.00x | 1.59x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.50x | 1.15x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.64x | 1.25x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.04x | 1.35x | 1.66x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 0.96x | 1.20x | 1.69x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.73x | 0.97x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.86x | 1.22x |
| Standard Library & Data Structures | 9 | 1.00x | 1.36x | 1.41x | 1.72x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.69x | 1.65x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.13x | 1.38x | 1.25x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.90x | 1.04x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 420 ms / 48.7 KiB | 1971 ms / 1993.8 KiB | 472 ms / 94.9 KiB | 547 ms / 312.3 KiB |
| `02_int_crypto` | 460 ms / 32.6 KiB | 1869 ms / 1967.3 KiB | 475 ms / 94.7 KiB | 547 ms / 293.9 KiB |
| `03_parsing_codecs` | 384 ms / 33.0 KiB | 1890 ms / 1983.0 KiB | 651 ms / 99.0 KiB | 553 ms / 307.2 KiB |
| `04_sorting_search` | 395 ms / 41.0 KiB | 1920 ms / 1994.2 KiB | 470 ms / 91.2 KiB | 546 ms / 292.7 KiB |
| `05_graphs` | 212 ms / 33.2 KiB | 1753 ms / 1969.8 KiB | 419 ms / 90.6 KiB | 551 ms / 295.7 KiB |
| `06_stdlib_collections` | 447 ms / 41.2 KiB | 2088 ms / 2023.5 KiB | 623 ms / 99.0 KiB | 538 ms / 286.7 KiB |
| `07_numerical_linalg` | 439 ms / 49.0 KiB | 1853 ms / 1991.4 KiB | 368 ms / 86.7 KiB | 560 ms / 290.3 KiB |
| `08_codecs_hashing` | 174 ms / 24.7 KiB | 1738 ms / 1966.3 KiB | 323 ms / 86.5 KiB | 548 ms / 285.5 KiB |
| `09_dp_search` | 221 ms / 36.8 KiB | 1761 ms / 1975.4 KiB | 365 ms / 86.5 KiB | 546 ms / 288.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.304 ms | 1.735 ms | 2.224 ms | 3.745 ms | 2.87x | 2.16x | 1.68x |
| `nbody` | `optimized` | 1.976 ms | 2.089 ms | 2.295 ms | 3.097 ms | 1.57x | 1.48x | 1.35x |
| `mandelbrot` | `idiomatic` | 8.199 ms | 8.402 ms | 8.744 ms | 7.683 ms | 0.94x | 0.91x | 0.88x |
| `mandelbrot` | `optimized` | 583.51 us | 629.17 us | 1.312 ms | 360.65 us | 0.62x | 0.57x | 0.27x |
| `matmul` | `idiomatic` | 1.434 ms | 1.414 ms | 1.422 ms | 1.783 ms | 1.24x | 1.26x | 1.25x |
| `matmul` | `optimized` | 92.85 us | 136.66 us | 514.48 us | 113.87 us | 1.23x | 0.83x | 0.22x |
| `spectral_norm` | `idiomatic` | 5.761 ms | 3.991 ms | 6.304 ms | 6.450 ms | 1.12x | 1.62x | 1.02x |
| `spectral_norm` | `optimized` | 1.869 ms | 1.803 ms | 6.085 ms | 1.474 ms | 0.79x | 0.82x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 462.22 us | 504.33 us | 596.66 us | 776.60 us | 1.68x | 1.54x | 1.30x |
| `raytrace_spheres` | `optimized` | 349.74 us | 409.67 us | 406.01 us | 563.76 us | 1.61x | 1.38x | 1.39x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 620.59 us | 662.80 us | 959.85 us | 1.666 ms | 2.68x | 2.51x | 1.74x |
| `sieve` | `optimized` | 434.61 us | 459.85 us | 498.60 us | 494.56 us | 1.14x | 1.08x | 0.99x |
| `sha256` | `idiomatic` | 605.03 us | 710.22 us | 620.68 us | 1.119 ms | 1.85x | 1.58x | 1.80x |
| `sha256` | `optimized` | 590.26 us | 627.78 us | 614.46 us | 879.05 us | 1.49x | 1.40x | 1.43x |
| `chacha20` | `idiomatic` | 1.134 ms | 1.282 ms | 1.482 ms | 2.369 ms | 2.09x | 1.85x | 1.60x |
| `chacha20` | `optimized` | 174.38 us | 171.45 us | 499.31 us | 344.50 us | 1.98x | 2.01x | 0.69x |
| `fft` | `idiomatic` | 112.31 us | 127.45 us | 130.29 us | 170.15 us | 1.51x | 1.34x | 1.31x |
| `fft` | `optimized` | 80.60 us | 63.53 us | 110.22 us | 86.95 us | 1.08x | 1.37x | 0.79x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 109.02 us | 56.88 us | 66.39 us | 157.22 us | 1.44x | 2.76x | 2.37x |
| `json_parse` | `optimized` | 55.06 us | 54.62 us | 92.81 us | 83.78 us | 1.52x | 1.53x | 0.90x |
| `csv_parse` | `idiomatic` | 408.06 us | 541.76 us | 373.24 us | 848.89 us | 2.08x | 1.57x | 2.27x |
| `csv_parse` | `optimized` | 254.19 us | 262.56 us | 461.29 us | 404.27 us | 1.59x | 1.54x | 0.88x |
| `base64` | `idiomatic` | 205.52 us | 242.72 us | 246.96 us | 434.40 us | 2.11x | 1.79x | 1.76x |
| `base64` | `optimized` | 277.46 us | 194.09 us | 356.89 us | 229.12 us | 0.83x | 1.18x | 0.64x |
| `lz_compress` | `idiomatic` | 210.88 us | 232.02 us | 245.98 us | 353.11 us | 1.67x | 1.52x | 1.44x |
| `lz_compress` | `optimized` | 173.61 us | 168.31 us | 257.11 us | 203.76 us | 1.17x | 1.21x | 0.79x |
| `expr_eval` | `idiomatic` | 247.63 us | 225.51 us | 313.96 us | 756.41 us | 3.05x | 3.35x | 2.41x |
| `expr_eval` | `optimized` | 239.42 us | 286.93 us | 265.33 us | 590.47 us | 2.47x | 2.06x | 2.23x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.082 ms | 893.14 us | 1.285 ms | 3.578 ms | 0.51x | 4.01x | 2.79x |
| `sort_u64` | `optimized` | 602.52 us | 612.56 us | 723.61 us | 893.25 us | 1.48x | 1.46x | 1.23x |
| `sort_u32` | `idiomatic` | 6.945 ms | 884.29 us | 1.272 ms | 3.641 ms | 0.52x | 4.12x | 2.86x |
| `sort_u32` | `optimized` | 274.73 us | 281.20 us | 337.39 us | 439.32 us | 1.60x | 1.56x | 1.30x |
| `binary_search` | `idiomatic` | 5.936 ms | 1.828 ms | 6.260 ms | 6.760 ms | 1.14x | 3.70x | 1.08x |
| `binary_search` | `optimized` | 5.729 ms | 1.827 ms | 1.900 ms | 1.820 ms | 0.32x | 1.00x | 0.96x |
| `string_search` | `idiomatic` | 2.518 ms | 2.948 ms | 2.252 ms | 4.472 ms | 1.78x | 1.52x | 1.99x |
| `string_search` | `optimized` | 373.58 us | 355.44 us | 1.909 ms | 711.92 us | 1.91x | 2.00x | 0.37x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 885.16 us | 665.77 us | 680.30 us | 1.056 ms | 1.19x | 1.59x | 1.55x |
| `dijkstra` | `optimized` | 334.36 us | 345.32 us | 369.56 us | 138.76 us | 0.42x | 0.40x | 0.38x |
| `kruskal_mst` | `idiomatic` | 4.166 ms | 640.94 us | 912.36 us | 2.828 ms | 0.68x | 4.41x | 3.10x |
| `kruskal_mst` | `optimized` | 178.24 us | 196.25 us | 214.42 us | 304.91 us | 1.71x | 1.55x | 1.42x |
| `graph_scc_bfs` | `idiomatic` | 257.84 us | 341.94 us | 426.03 us | 893.24 us | 3.46x | 2.61x | 2.10x |
| `graph_scc_bfs` | `optimized` | 355.25 us | 238.54 us | 378.13 us | 580.59 us | 1.63x | 2.43x | 1.54x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.594 ms | 4.440 ms | 2.046 ms | 3.781 ms | 1.46x | 0.85x | 1.85x |
| `hashmap_u64` | `optimized` | 914.21 us | 1.022 ms | 1.009 ms | 1.287 ms | 1.41x | 1.26x | 1.28x |
| `hashmap_str` | `idiomatic` | 309.56 us | 1.209 ms | 298.64 us | 1.189 ms | 3.84x | 0.98x | 3.98x |
| `hashmap_str` | `optimized` | 116.97 us | 118.44 us | 233.69 us | 92.86 us | 0.79x | 0.78x | 0.40x |
| `btree_ordered` | `stdlib` | 3.684 ms | 3.364 ms | 3.975 ms | 4.912 ms | 1.33x | 1.46x | 1.24x |
| `bitset_ops` | `idiomatic` | 836.93 us | 862.86 us | 4.131 ms | 3.768 ms | 4.50x | 4.37x | 0.91x |
| `bitset_ops` | `optimized` | 155.87 us | 171.37 us | 378.44 us | 222.34 us | 1.43x | 1.30x | 0.59x |
| `lru_cache` | `stdlib` | 581.74 us | 1.780 ms | 902.12 us | 1.762 ms | 3.03x | 0.99x | 1.95x |
| `fenwick_tree` | `stdlib` | 3.527 ms | 2.301 ms | 2.313 ms | 2.792 ms | 0.79x | 1.21x | 1.21x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 102.63 us | 97.75 us | 198.68 us | 156.20 us | 1.52x | 1.60x | 0.79x |
| `lu_solve` | `optimized` | 79.81 us | 76.18 us | 181.40 us | 142.12 us | 1.78x | 1.87x | 0.78x |
| `conv2d_blur` | `idiomatic` | 250.90 us | 246.54 us | 554.43 us | 310.65 us | 1.24x | 1.26x | 0.56x |
| `conv2d_blur` | `optimized` | 99.23 us | 109.40 us | 185.83 us | 161.29 us | 1.63x | 1.47x | 0.87x |
| `prefix_hist` | `idiomatic` | 111.45 us | 167.45 us | 132.52 us | 315.48 us | 2.83x | 1.88x | 2.38x |
| `prefix_hist` | `optimized` | 78.39 us | 83.18 us | 85.14 us | 193.04 us | 2.46x | 2.32x | 2.27x |
| `monte_carlo_pi` | `idiomatic` | 3.391 ms | 2.537 ms | 3.639 ms | 3.936 ms | 1.16x | 1.55x | 1.08x |
| `monte_carlo_pi` | `optimized` | 854.30 us | 877.91 us | 2.257 ms | 1.039 ms | 1.22x | 1.18x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.654 ms | 1.656 ms | 1.655 ms | 1.756 ms | 1.06x | 1.06x | 1.06x |
| `crc32` | `optimized` | 527.76 us | 543.84 us | 560.14 us | 336.13 us | 0.64x | 0.62x | 0.60x |
| `xxhash64` | `idiomatic` | 134.37 us | 218.38 us | 334.92 us | 346.52 us | 2.58x | 1.59x | 1.03x |
| `xxhash64` | `optimized` | 40.19 us | 40.21 us | 173.97 us | 57.72 us | 1.44x | 1.44x | 0.33x |
| `varint_codec` | `idiomatic` | 1.008 ms | 1.180 ms | 1.162 ms | 1.609 ms | 1.60x | 1.36x | 1.38x |
| `varint_codec` | `optimized` | 706.82 us | 696.29 us | 695.74 us | 982.82 us | 1.39x | 1.41x | 1.41x |
| `utf8_count` | `idiomatic` | 155.13 us | 178.12 us | 120.21 us | 285.89 us | 1.84x | 1.61x | 2.38x |
| `utf8_count` | `optimized` | 53.49 us | 62.12 us | 68.63 us | 32.05 us | 0.60x | 0.52x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 268.54 us | 278.23 us | 218.35 us | 399.42 us | 1.49x | 1.44x | 1.83x |
| `knapsack_dp` | `optimized` | 176.59 us | 174.58 us | 168.74 us | 68.40 us | 0.39x | 0.39x | 0.41x |
| `edit_distance` | `idiomatic` | 500.39 us | 603.42 us | 282.68 us | 476.60 us | 0.95x | 0.79x | 1.69x |
| `edit_distance` | `optimized` | 10.77 us | 11.69 us | 11.31 us | 13.47 us | 1.25x | 1.15x | 1.19x |
| `nqueens_bt` | `idiomatic` | 24.522 ms | 26.517 ms | 24.453 ms | 42.340 ms | 1.73x | 1.60x | 1.73x |
| `nqueens_bt` | `optimized` | 3.814 ms | 3.957 ms | 3.728 ms | 2.364 ms | 0.62x | 0.60x | 0.63x |
| `astar_grid` | `idiomatic` | 1.416 ms | 1.028 ms | 1.327 ms | 2.382 ms | 1.68x | 2.32x | 1.80x |
| `astar_grid` | `optimized` | 838.56 us | 802.41 us | 883.74 us | 896.59 us | 1.07x | 1.12x | 1.01x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
