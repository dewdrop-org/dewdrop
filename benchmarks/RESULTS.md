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
| Clang C | 75 | 1.2657× | 16 |
| Rust | 75 | 1.3180× | 16 |
| Upstream Goose | 75 | 1.0357× | 31 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.22x | 1.27x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.93x | 1.00x | 1.41x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.51x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.09x | 1.65x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.37x | 1.58x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.26x | 1.55x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.72x | 0.85x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 1.10x |
| Standard Library & Data Structures | 9 | 1.00x | 1.35x | 1.38x | 1.57x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.00x | 1.64x | 1.51x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.16x | 1.41x | 1.21x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.90x | 0.94x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 486 ms / 48.7 KiB | 2548 ms / 1993.8 KiB | 582 ms / 94.9 KiB | 717 ms / 303.2 KiB |
| `02_int_crypto` | 558 ms / 32.6 KiB | 2335 ms / 1967.3 KiB | 532 ms / 94.7 KiB | 646 ms / 287.1 KiB |
| `03_parsing_codecs` | 451 ms / 33.0 KiB | 2335 ms / 1983.0 KiB | 756 ms / 99.0 KiB | 644 ms / 301.0 KiB |
| `04_sorting_search` | 438 ms / 41.0 KiB | 2305 ms / 1994.2 KiB | 523 ms / 91.2 KiB | 622 ms / 287.5 KiB |
| `05_graphs` | 244 ms / 33.2 KiB | 2157 ms / 1969.8 KiB | 487 ms / 90.6 KiB | 659 ms / 289.6 KiB |
| `06_stdlib_collections` | 525 ms / 41.2 KiB | 2606 ms / 2023.5 KiB | 719 ms / 99.0 KiB | 615 ms / 280.4 KiB |
| `07_numerical_linalg` | 492 ms / 49.0 KiB | 2173 ms / 1991.4 KiB | 400 ms / 86.7 KiB | 627 ms / 283.5 KiB |
| `08_codecs_hashing` | 200 ms / 24.7 KiB | 2104 ms / 1966.3 KiB | 355 ms / 86.5 KiB | 596 ms / 278.3 KiB |
| `09_dp_search` | 248 ms / 36.8 KiB | 2040 ms / 1975.4 KiB | 403 ms / 86.5 KiB | 603 ms / 281.6 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.434 ms | 1.884 ms | 2.477 ms | 3.452 ms | 2.41x | 1.83x | 1.39x |
| `nbody` | `optimized` | 2.176 ms | 2.509 ms | 2.552 ms | 3.446 ms | 1.58x | 1.37x | 1.35x |
| `mandelbrot` | `idiomatic` | 9.037 ms | 9.296 ms | 9.426 ms | 8.623 ms | 0.95x | 0.93x | 0.91x |
| `mandelbrot` | `optimized` | 629.20 us | 681.73 us | 1.422 ms | 408.87 us | 0.65x | 0.60x | 0.29x |
| `matmul` | `idiomatic` | 1.538 ms | 1.572 ms | 1.625 ms | 1.890 ms | 1.23x | 1.20x | 1.16x |
| `matmul` | `optimized` | 102.86 us | 154.55 us | 554.97 us | 128.47 us | 1.25x | 0.83x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.382 ms | 4.345 ms | 6.853 ms | 6.551 ms | 1.03x | 1.51x | 0.96x |
| `spectral_norm` | `optimized` | 2.022 ms | 2.029 ms | 6.693 ms | 1.544 ms | 0.76x | 0.76x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 511.32 us | 572.95 us | 652.75 us | 847.22 us | 1.66x | 1.48x | 1.30x |
| `raytrace_spheres` | `optimized` | 385.95 us | 457.96 us | 454.51 us | 607.60 us | 1.57x | 1.33x | 1.34x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 679.93 us | 736.05 us | 1.072 ms | 1.565 ms | 2.30x | 2.13x | 1.46x |
| `sieve` | `optimized` | 464.71 us | 480.51 us | 527.55 us | 518.97 us | 1.12x | 1.08x | 0.98x |
| `sha256` | `idiomatic` | 642.34 us | 769.48 us | 673.02 us | 1.159 ms | 1.80x | 1.51x | 1.72x |
| `sha256` | `optimized` | 621.17 us | 672.08 us | 665.26 us | 941.79 us | 1.52x | 1.40x | 1.42x |
| `chacha20` | `idiomatic` | 1.201 ms | 1.334 ms | 1.550 ms | 2.434 ms | 2.03x | 1.82x | 1.57x |
| `chacha20` | `optimized` | 182.56 us | 186.35 us | 540.61 us | 358.13 us | 1.96x | 1.92x | 0.66x |
| `fft` | `idiomatic` | 121.78 us | 130.84 us | 142.85 us | 176.22 us | 1.45x | 1.35x | 1.23x |
| `fft` | `optimized` | 88.24 us | 65.19 us | 122.34 us | 86.37 us | 0.98x | 1.32x | 0.71x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 110.44 us | 61.31 us | 68.29 us | 125.44 us | 1.14x | 2.05x | 1.84x |
| `json_parse` | `optimized` | 58.27 us | 58.24 us | 97.23 us | 80.78 us | 1.39x | 1.39x | 0.83x |
| `csv_parse` | `idiomatic` | 421.44 us | 598.71 us | 387.06 us | 750.69 us | 1.78x | 1.25x | 1.94x |
| `csv_parse` | `optimized` | 271.60 us | 287.76 us | 474.00 us | 414.14 us | 1.52x | 1.44x | 0.87x |
| `base64` | `idiomatic` | 221.06 us | 261.41 us | 257.28 us | 421.78 us | 1.91x | 1.61x | 1.64x |
| `base64` | `optimized` | 201.46 us | 204.18 us | 374.43 us | 232.57 us | 1.15x | 1.14x | 0.62x |
| `lz_compress` | `idiomatic` | 190.26 us | 245.74 us | 260.49 us | 335.98 us | 1.77x | 1.37x | 1.29x |
| `lz_compress` | `optimized` | 179.79 us | 175.19 us | 269.60 us | 204.75 us | 1.14x | 1.17x | 0.76x |
| `expr_eval` | `idiomatic` | 265.54 us | 234.36 us | 326.53 us | 657.40 us | 2.48x | 2.81x | 2.01x |
| `expr_eval` | `optimized` | 248.87 us | 297.93 us | 274.18 us | 438.00 us | 1.76x | 1.47x | 1.60x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.363 ms | 929.74 us | 1.334 ms | 2.489 ms | 0.34x | 2.68x | 1.87x |
| `sort_u64` | `optimized` | 617.99 us | 639.51 us | 756.84 us | 896.35 us | 1.45x | 1.40x | 1.18x |
| `sort_u32` | `idiomatic` | 7.379 ms | 906.55 us | 1.316 ms | 2.451 ms | 0.33x | 2.70x | 1.86x |
| `sort_u32` | `optimized` | 290.27 us | 292.66 us | 352.81 us | 433.06 us | 1.49x | 1.48x | 1.23x |
| `binary_search` | `idiomatic` | 6.107 ms | 2.008 ms | 6.364 ms | 7.348 ms | 1.20x | 3.66x | 1.15x |
| `binary_search` | `optimized` | 5.990 ms | 1.960 ms | 1.989 ms | 1.652 ms | 0.28x | 0.84x | 0.83x |
| `string_search` | `idiomatic` | 2.629 ms | 3.024 ms | 2.380 ms | 4.503 ms | 1.71x | 1.49x | 1.89x |
| `string_search` | `optimized` | 388.21 us | 392.11 us | 1.917 ms | 755.00 us | 1.94x | 1.93x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 901.65 us | 698.80 us | 687.43 us | 1.085 ms | 1.20x | 1.55x | 1.58x |
| `dijkstra` | `optimized` | 345.70 us | 346.69 us | 386.06 us | 140.01 us | 0.41x | 0.40x | 0.36x |
| `kruskal_mst` | `idiomatic` | 4.356 ms | 666.73 us | 963.91 us | 2.100 ms | 0.48x | 3.15x | 2.18x |
| `kruskal_mst` | `optimized` | 182.68 us | 205.30 us | 220.68 us | 311.30 us | 1.70x | 1.52x | 1.41x |
| `graph_scc_bfs` | `idiomatic` | 272.04 us | 361.78 us | 432.51 us | 756.02 us | 2.78x | 2.09x | 1.75x |
| `graph_scc_bfs` | `optimized` | 371.69 us | 256.58 us | 398.65 us | 584.46 us | 1.57x | 2.28x | 1.47x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.803 ms | 4.541 ms | 2.144 ms | 4.012 ms | 1.43x | 0.88x | 1.87x |
| `hashmap_u64` | `optimized` | 966.96 us | 1.072 ms | 1.050 ms | 1.334 ms | 1.38x | 1.24x | 1.27x |
| `hashmap_str` | `idiomatic` | 312.88 us | 1.249 ms | 311.96 us | 1.134 ms | 3.62x | 0.91x | 3.64x |
| `hashmap_str` | `optimized` | 121.75 us | 117.84 us | 233.92 us | 93.89 us | 0.77x | 0.80x | 0.40x |
| `btree_ordered` | `stdlib` | 3.874 ms | 3.571 ms | 3.989 ms | 4.950 ms | 1.28x | 1.39x | 1.24x |
| `bitset_ops` | `idiomatic` | 868.54 us | 924.98 us | 4.266 ms | 1.707 ms | 1.97x | 1.85x | 0.40x |
| `bitset_ops` | `optimized` | 168.98 us | 171.01 us | 392.97 us | 298.20 us | 1.76x | 1.74x | 0.76x |
| `lru_cache` | `stdlib` | 623.24 us | 1.933 ms | 901.88 us | 1.894 ms | 3.04x | 0.98x | 2.10x |
| `fenwick_tree` | `stdlib` | 3.660 ms | 2.565 ms | 2.470 ms | 2.836 ms | 0.77x | 1.11x | 1.15x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 113.45 us | 104.61 us | 208.28 us | 161.45 us | 1.42x | 1.54x | 0.78x |
| `lu_solve` | `optimized` | 87.72 us | 80.25 us | 191.16 us | 149.87 us | 1.71x | 1.87x | 0.78x |
| `conv2d_blur` | `idiomatic` | 272.77 us | 272.41 us | 577.69 us | 322.77 us | 1.18x | 1.18x | 0.56x |
| `conv2d_blur` | `optimized` | 108.93 us | 106.11 us | 197.42 us | 161.49 us | 1.48x | 1.52x | 0.82x |
| `prefix_hist` | `idiomatic` | 122.67 us | 178.92 us | 139.31 us | 284.72 us | 2.32x | 1.59x | 2.04x |
| `prefix_hist` | `optimized` | 87.32 us | 88.98 us | 90.43 us | 157.34 us | 1.80x | 1.77x | 1.74x |
| `monte_carlo_pi` | `idiomatic` | 3.753 ms | 2.782 ms | 3.932 ms | 4.374 ms | 1.17x | 1.57x | 1.11x |
| `monte_carlo_pi` | `optimized` | 885.82 us | 962.26 us | 2.440 ms | 1.132 ms | 1.28x | 1.18x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.769 ms | 1.847 ms | 1.841 ms | 1.808 ms | 1.02x | 0.98x | 0.98x |
| `crc32` | `optimized` | 568.88 us | 599.22 us | 629.45 us | 354.90 us | 0.62x | 0.59x | 0.56x |
| `xxhash64` | `idiomatic` | 139.24 us | 233.57 us | 361.94 us | 323.83 us | 2.33x | 1.39x | 0.89x |
| `xxhash64` | `optimized` | 43.33 us | 44.68 us | 191.90 us | 61.29 us | 1.41x | 1.37x | 0.32x |
| `varint_codec` | `idiomatic` | 1.086 ms | 1.294 ms | 1.301 ms | 1.682 ms | 1.55x | 1.30x | 1.29x |
| `varint_codec` | `optimized` | 760.68 us | 767.71 us | 766.28 us | 1.015 ms | 1.33x | 1.32x | 1.32x |
| `utf8_count` | `idiomatic` | 163.65 us | 205.89 us | 131.53 us | 291.25 us | 1.78x | 1.41x | 2.21x |
| `utf8_count` | `optimized` | 58.91 us | 67.04 us | 73.58 us | 34.17 us | 0.58x | 0.51x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 285.00 us | 297.15 us | 232.01 us | 424.62 us | 1.49x | 1.43x | 1.83x |
| `knapsack_dp` | `optimized` | 190.53 us | 188.55 us | 174.94 us | 69.52 us | 0.36x | 0.37x | 0.40x |
| `edit_distance` | `idiomatic` | 548.68 us | 645.65 us | 282.71 us | 426.51 us | 0.78x | 0.66x | 1.51x |
| `edit_distance` | `optimized` | 11.85 us | 12.96 us | 11.93 us | 14.26 us | 1.20x | 1.10x | 1.20x |
| `nqueens_bt` | `idiomatic` | 26.643 ms | 28.522 ms | 26.252 ms | 40.948 ms | 1.54x | 1.44x | 1.56x |
| `nqueens_bt` | `optimized` | 4.154 ms | 4.254 ms | 4.430 ms | 2.513 ms | 0.60x | 0.59x | 0.57x |
| `astar_grid` | `idiomatic` | 1.552 ms | 1.079 ms | 1.525 ms | 1.902 ms | 1.23x | 1.76x | 1.25x |
| `astar_grid` | `optimized` | 887.43 us | 858.40 us | 946.75 us | 929.74 us | 1.05x | 1.08x | 0.98x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
