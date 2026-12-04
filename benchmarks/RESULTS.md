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
| Clang C | 75 | 1.2882× | 15 |
| Rust | 75 | 1.3429× | 14 |
| Upstream Goose | 75 | 1.0459× | 29 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 1.29x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.93x | 1.01x | 1.44x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.53x | 1.14x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.08x | 1.66x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.41x | 1.74x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.28x | 1.59x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.72x | 0.83x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.86x | 1.09x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.38x | 1.57x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.03x | 1.71x | 1.54x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.11x | 1.36x | 1.22x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.03x | 0.91x | 0.98x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 498 ms / 48.7 KiB | 2374 ms / 1993.8 KiB | 544 ms / 94.9 KiB | 688 ms / 303.2 KiB |
| `02_int_crypto` | 531 ms / 32.6 KiB | 2207 ms / 1967.3 KiB | 519 ms / 94.7 KiB | 647 ms / 287.1 KiB |
| `03_parsing_codecs` | 465 ms / 33.0 KiB | 2314 ms / 1983.0 KiB | 739 ms / 99.0 KiB | 627 ms / 301.0 KiB |
| `04_sorting_search` | 466 ms / 41.0 KiB | 2230 ms / 1994.2 KiB | 503 ms / 91.2 KiB | 570 ms / 286.7 KiB |
| `05_graphs` | 232 ms / 33.2 KiB | 2071 ms / 1969.8 KiB | 480 ms / 90.6 KiB | 599 ms / 287.7 KiB |
| `06_stdlib_collections` | 526 ms / 41.2 KiB | 2530 ms / 2023.5 KiB | 697 ms / 99.0 KiB | 577 ms / 280.4 KiB |
| `07_numerical_linalg` | 465 ms / 49.0 KiB | 2073 ms / 1991.4 KiB | 396 ms / 86.7 KiB | 615 ms / 283.4 KiB |
| `08_codecs_hashing` | 200 ms / 24.7 KiB | 2083 ms / 1966.3 KiB | 369 ms / 86.5 KiB | 632 ms / 278.3 KiB |
| `09_dp_search` | 258 ms / 36.8 KiB | 2025 ms / 1975.4 KiB | 421 ms / 86.5 KiB | 648 ms / 280.7 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.462 ms | 1.911 ms | 2.477 ms | 3.528 ms | 2.41x | 1.85x | 1.42x |
| `nbody` | `optimized` | 2.169 ms | 2.349 ms | 2.506 ms | 3.378 ms | 1.56x | 1.44x | 1.35x |
| `mandelbrot` | `idiomatic` | 9.082 ms | 9.435 ms | 9.305 ms | 8.641 ms | 0.95x | 0.92x | 0.93x |
| `mandelbrot` | `optimized` | 635.30 us | 687.09 us | 1.458 ms | 399.52 us | 0.63x | 0.58x | 0.27x |
| `matmul` | `idiomatic` | 1.543 ms | 1.593 ms | 1.867 ms | 1.931 ms | 1.25x | 1.21x | 1.03x |
| `matmul` | `optimized` | 103.19 us | 156.07 us | 582.77 us | 129.07 us | 1.25x | 0.83x | 0.22x |
| `spectral_norm` | `idiomatic` | 6.342 ms | 4.322 ms | 6.869 ms | 6.656 ms | 1.05x | 1.54x | 0.97x |
| `spectral_norm` | `optimized` | 2.026 ms | 2.041 ms | 6.617 ms | 1.621 ms | 0.80x | 0.79x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 528.85 us | 563.18 us | 650.57 us | 855.24 us | 1.62x | 1.52x | 1.31x |
| `raytrace_spheres` | `optimized` | 393.69 us | 454.85 us | 453.24 us | 613.86 us | 1.56x | 1.35x | 1.35x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 684.85 us | 720.26 us | 1.100 ms | 1.731 ms | 2.53x | 2.40x | 1.57x |
| `sieve` | `optimized` | 475.72 us | 491.70 us | 540.83 us | 574.30 us | 1.21x | 1.17x | 1.06x |
| `sha256` | `idiomatic` | 674.75 us | 789.46 us | 704.88 us | 1.285 ms | 1.91x | 1.63x | 1.82x |
| `sha256` | `optimized` | 642.74 us | 688.88 us | 682.08 us | 1.046 ms | 1.63x | 1.52x | 1.53x |
| `chacha20` | `idiomatic` | 1.254 ms | 1.365 ms | 1.616 ms | 2.704 ms | 2.16x | 1.98x | 1.67x |
| `chacha20` | `optimized` | 190.43 us | 189.70 us | 603.83 us | 410.30 us | 2.15x | 2.16x | 0.68x |
| `fft` | `idiomatic` | 122.38 us | 138.30 us | 156.63 us | 208.72 us | 1.71x | 1.51x | 1.33x |
| `fft` | `optimized` | 87.15 us | 68.70 us | 128.69 us | 97.96 us | 1.12x | 1.43x | 0.76x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 116.06 us | 62.19 us | 72.15 us | 131.46 us | 1.13x | 2.11x | 1.82x |
| `json_parse` | `optimized` | 59.83 us | 58.47 us | 101.33 us | 81.87 us | 1.37x | 1.40x | 0.81x |
| `csv_parse` | `idiomatic` | 447.36 us | 596.76 us | 409.16 us | 789.79 us | 1.77x | 1.32x | 1.93x |
| `csv_parse` | `optimized` | 275.60 us | 285.81 us | 492.69 us | 433.26 us | 1.57x | 1.52x | 0.88x |
| `base64` | `idiomatic` | 226.16 us | 266.00 us | 267.17 us | 435.51 us | 1.93x | 1.64x | 1.63x |
| `base64` | `optimized` | 203.94 us | 212.19 us | 395.37 us | 254.31 us | 1.25x | 1.20x | 0.64x |
| `lz_compress` | `idiomatic` | 191.84 us | 255.50 us | 268.33 us | 343.10 us | 1.79x | 1.34x | 1.28x |
| `lz_compress` | `optimized` | 181.08 us | 184.19 us | 280.51 us | 214.79 us | 1.19x | 1.17x | 0.77x |
| `expr_eval` | `idiomatic` | 264.11 us | 236.71 us | 334.06 us | 689.48 us | 2.61x | 2.91x | 2.06x |
| `expr_eval` | `optimized` | 254.88 us | 308.82 us | 276.60 us | 450.25 us | 1.77x | 1.46x | 1.63x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.744 ms | 1.002 ms | 1.384 ms | 2.492 ms | 0.32x | 2.49x | 1.80x |
| `sort_u64` | `optimized` | 643.14 us | 676.64 us | 774.85 us | 912.06 us | 1.42x | 1.35x | 1.18x |
| `sort_u32` | `idiomatic` | 7.630 ms | 940.99 us | 1.383 ms | 2.481 ms | 0.33x | 2.64x | 1.79x |
| `sort_u32` | `optimized` | 309.89 us | 304.31 us | 367.91 us | 450.98 us | 1.46x | 1.48x | 1.23x |
| `binary_search` | `idiomatic` | 6.331 ms | 2.047 ms | 6.634 ms | 7.735 ms | 1.22x | 3.78x | 1.17x |
| `binary_search` | `optimized` | 6.459 ms | 2.090 ms | 2.084 ms | 1.722 ms | 0.27x | 0.82x | 0.83x |
| `string_search` | `idiomatic` | 2.831 ms | 3.139 ms | 2.467 ms | 4.721 ms | 1.67x | 1.50x | 1.91x |
| `string_search` | `optimized` | 383.63 us | 413.89 us | 2.061 ms | 760.76 us | 1.98x | 1.84x | 0.37x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 941.00 us | 750.27 us | 721.75 us | 1.128 ms | 1.20x | 1.50x | 1.56x |
| `dijkstra` | `optimized` | 365.14 us | 366.70 us | 404.86 us | 143.79 us | 0.39x | 0.39x | 0.36x |
| `kruskal_mst` | `idiomatic` | 4.586 ms | 700.70 us | 993.66 us | 2.162 ms | 0.47x | 3.09x | 2.18x |
| `kruskal_mst` | `optimized` | 190.55 us | 212.57 us | 239.53 us | 325.73 us | 1.71x | 1.53x | 1.36x |
| `graph_scc_bfs` | `idiomatic` | 282.08 us | 369.21 us | 457.66 us | 783.10 us | 2.78x | 2.12x | 1.71x |
| `graph_scc_bfs` | `optimized` | 387.39 us | 268.67 us | 412.01 us | 624.86 us | 1.61x | 2.33x | 1.52x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.045 ms | 4.840 ms | 2.387 ms | 3.993 ms | 1.31x | 0.82x | 1.67x |
| `hashmap_u64` | `optimized` | 1.027 ms | 1.113 ms | 1.120 ms | 1.524 ms | 1.48x | 1.37x | 1.36x |
| `hashmap_str` | `idiomatic` | 332.86 us | 1.289 ms | 319.85 us | 1.220 ms | 3.66x | 0.95x | 3.81x |
| `hashmap_str` | `optimized` | 128.91 us | 122.85 us | 245.81 us | 98.67 us | 0.77x | 0.80x | 0.40x |
| `btree_ordered` | `stdlib` | 4.073 ms | 3.703 ms | 4.158 ms | 5.271 ms | 1.29x | 1.42x | 1.27x |
| `bitset_ops` | `idiomatic` | 913.49 us | 967.84 us | 4.361 ms | 1.756 ms | 1.92x | 1.81x | 0.40x |
| `bitset_ops` | `optimized` | 173.93 us | 178.42 us | 419.68 us | 294.52 us | 1.69x | 1.65x | 0.70x |
| `lru_cache` | `stdlib` | 623.59 us | 1.890 ms | 933.48 us | 1.928 ms | 3.09x | 1.02x | 2.07x |
| `fenwick_tree` | `stdlib` | 3.663 ms | 2.476 ms | 2.411 ms | 2.912 ms | 0.79x | 1.18x | 1.21x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 108.88 us | 111.35 us | 209.63 us | 165.52 us | 1.52x | 1.49x | 0.79x |
| `lu_solve` | `optimized` | 85.94 us | 83.19 us | 199.48 us | 151.66 us | 1.76x | 1.82x | 0.76x |
| `conv2d_blur` | `idiomatic` | 270.84 us | 275.81 us | 604.80 us | 318.75 us | 1.18x | 1.16x | 0.53x |
| `conv2d_blur` | `optimized` | 105.80 us | 106.37 us | 209.02 us | 161.03 us | 1.52x | 1.51x | 0.77x |
| `prefix_hist` | `idiomatic` | 120.86 us | 180.89 us | 142.42 us | 294.15 us | 2.43x | 1.63x | 2.07x |
| `prefix_hist` | `optimized` | 84.71 us | 88.85 us | 92.57 us | 158.29 us | 1.87x | 1.78x | 1.71x |
| `monte_carlo_pi` | `idiomatic` | 3.701 ms | 2.759 ms | 3.963 ms | 4.287 ms | 1.16x | 1.55x | 1.08x |
| `monte_carlo_pi` | `optimized` | 884.43 us | 950.89 us | 2.409 ms | 1.098 ms | 1.24x | 1.15x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.795 ms | 1.789 ms | 1.750 ms | 1.833 ms | 1.02x | 1.02x | 1.05x |
| `crc32` | `optimized` | 575.64 us | 590.83 us | 598.58 us | 365.50 us | 0.63x | 0.62x | 0.61x |
| `xxhash64` | `idiomatic` | 144.92 us | 233.13 us | 349.45 us | 336.26 us | 2.32x | 1.44x | 0.96x |
| `xxhash64` | `optimized` | 43.91 us | 44.64 us | 184.13 us | 63.42 us | 1.44x | 1.42x | 0.34x |
| `varint_codec` | `idiomatic` | 1.106 ms | 1.287 ms | 1.297 ms | 1.716 ms | 1.55x | 1.33x | 1.32x |
| `varint_codec` | `optimized` | 779.00 us | 754.87 us | 753.24 us | 1.030 ms | 1.32x | 1.36x | 1.37x |
| `utf8_count` | `idiomatic` | 168.27 us | 179.28 us | 134.24 us | 304.76 us | 1.81x | 1.70x | 2.27x |
| `utf8_count` | `optimized` | 58.30 us | 64.76 us | 74.71 us | 34.88 us | 0.60x | 0.54x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 292.10 us | 384.37 us | 243.47 us | 493.89 us | 1.69x | 1.28x | 2.03x |
| `knapsack_dp` | `optimized` | 192.37 us | 192.84 us | 179.19 us | 71.17 us | 0.37x | 0.37x | 0.40x |
| `edit_distance` | `idiomatic` | 549.03 us | 657.32 us | 290.05 us | 439.66 us | 0.80x | 0.67x | 1.52x |
| `edit_distance` | `optimized` | 11.92 us | 12.65 us | 12.45 us | 14.58 us | 1.22x | 1.15x | 1.17x |
| `nqueens_bt` | `idiomatic` | 25.776 ms | 28.442 ms | 26.782 ms | 45.407 ms | 1.76x | 1.60x | 1.70x |
| `nqueens_bt` | `optimized` | 4.147 ms | 4.254 ms | 4.024 ms | 2.454 ms | 0.59x | 0.58x | 0.61x |
| `astar_grid` | `idiomatic` | 1.537 ms | 1.082 ms | 1.473 ms | 1.876 ms | 1.22x | 1.73x | 1.27x |
| `astar_grid` | `optimized` | 884.95 us | 866.24 us | 963.85 us | 931.62 us | 1.05x | 1.08x | 0.97x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
