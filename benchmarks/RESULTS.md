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
| Clang C | 75 | 1.2533× | 17 |
| Rust | 75 | 1.3478× | 14 |
| Upstream Goose | 75 | 1.0367× | 28 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.93x | 1.21x | 1.25x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.89x | 0.98x | 1.41x |
| Best-Case Optimized | 36 | 1.00x | 0.97x | 1.52x | 1.11x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.72x | 1.23x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.36x | 1.63x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 0.87x | 1.11x | 1.39x |
| Sorting & Substring Search | 8 | 1.00x | 0.44x | 0.71x | 0.83x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.84x | 1.09x |
| Standard Library & Data Structures | 9 | 1.00x | 1.32x | 1.44x | 1.50x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.70x | 1.51x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.14x | 1.35x | 1.22x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.02x | 0.90x | 1.01x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 475 ms / 48.7 KiB | 2363 ms / 1993.8 KiB | 558 ms / 94.9 KiB | 779 ms / 303.2 KiB |
| `02_int_crypto` | 565 ms / 32.6 KiB | 2195 ms / 1967.3 KiB | 560 ms / 94.7 KiB | 636 ms / 286.9 KiB |
| `03_parsing_codecs` | 459 ms / 33.0 KiB | 2164 ms / 1983.0 KiB | 686 ms / 99.0 KiB | 567 ms / 299.1 KiB |
| `04_sorting_search` | 454 ms / 41.0 KiB | 2251 ms / 1994.2 KiB | 494 ms / 91.2 KiB | 549 ms / 286.9 KiB |
| `05_graphs` | 206 ms / 33.2 KiB | 1963 ms / 1969.8 KiB | 523 ms / 90.6 KiB | 623 ms / 287.9 KiB |
| `06_stdlib_collections` | 458 ms / 41.2 KiB | 2214 ms / 2023.5 KiB | 640 ms / 99.0 KiB | 576 ms / 280.2 KiB |
| `07_numerical_linalg` | 486 ms / 49.0 KiB | 2063 ms / 1991.4 KiB | 381 ms / 86.7 KiB | 556 ms / 283.2 KiB |
| `08_codecs_hashing` | 178 ms / 24.7 KiB | 1864 ms / 1966.3 KiB | 335 ms / 86.5 KiB | 559 ms / 278.3 KiB |
| `09_dp_search` | 224 ms / 36.8 KiB | 1881 ms / 1975.4 KiB | 375 ms / 86.5 KiB | 551 ms / 281.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.373 ms | 1.826 ms | 2.414 ms | 3.677 ms | 2.68x | 2.01x | 1.52x |
| `nbody` | `optimized` | 2.125 ms | 2.270 ms | 2.493 ms | 3.420 ms | 1.61x | 1.51x | 1.37x |
| `mandelbrot` | `idiomatic` | 8.788 ms | 8.929 ms | 9.131 ms | 8.399 ms | 0.96x | 0.94x | 0.92x |
| `mandelbrot` | `optimized` | 612.95 us | 652.59 us | 1.439 ms | 393.81 us | 0.64x | 0.60x | 0.27x |
| `matmul` | `idiomatic` | 1.515 ms | 1.533 ms | 1.666 ms | 1.705 ms | 1.13x | 1.11x | 1.02x |
| `matmul` | `optimized` | 102.10 us | 151.22 us | 695.01 us | 124.71 us | 1.22x | 0.82x | 0.18x |
| `spectral_norm` | `idiomatic` | 6.200 ms | 4.130 ms | 6.930 ms | 6.521 ms | 1.05x | 1.58x | 0.94x |
| `spectral_norm` | `optimized` | 2.010 ms | 1.978 ms | 6.629 ms | 1.553 ms | 0.77x | 0.79x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 500.59 us | 549.23 us | 661.33 us | 848.76 us | 1.70x | 1.55x | 1.28x |
| `raytrace_spheres` | `optimized` | 380.84 us | 440.92 us | 479.42 us | 606.30 us | 1.59x | 1.38x | 1.26x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 675.37 us | 714.25 us | 1.064 ms | 1.837 ms | 2.72x | 2.57x | 1.73x |
| `sieve` | `optimized` | 469.37 us | 487.35 us | 539.86 us | 556.17 us | 1.18x | 1.14x | 1.03x |
| `sha256` | `idiomatic` | 657.25 us | 769.74 us | 686.84 us | 1.171 ms | 1.78x | 1.52x | 1.70x |
| `sha256` | `optimized` | 634.50 us | 671.84 us | 672.52 us | 942.69 us | 1.49x | 1.40x | 1.40x |
| `chacha20` | `idiomatic` | 1.235 ms | 1.332 ms | 1.587 ms | 2.445 ms | 1.98x | 1.84x | 1.54x |
| `chacha20` | `optimized` | 189.65 us | 186.66 us | 556.15 us | 371.77 us | 1.96x | 1.99x | 0.67x |
| `fft` | `idiomatic` | 123.22 us | 133.98 us | 142.97 us | 181.88 us | 1.48x | 1.36x | 1.27x |
| `fft` | `optimized` | 89.09 us | 66.83 us | 116.62 us | 89.59 us | 1.01x | 1.34x | 0.77x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 111.90 us | 63.56 us | 72.14 us | 168.05 us | 1.50x | 2.64x | 2.33x |
| `json_parse` | `optimized` | 59.65 us | 60.34 us | 103.43 us | 87.85 us | 1.47x | 1.46x | 0.85x |
| `csv_parse` | `idiomatic` | 425.13 us | 592.46 us | 422.00 us | 855.59 us | 2.01x | 1.44x | 2.03x |
| `csv_parse` | `optimized` | 287.14 us | 280.86 us | 511.19 us | 436.56 us | 1.52x | 1.55x | 0.85x |
| `base64` | `idiomatic` | 331.36 us | 259.86 us | 277.83 us | 433.01 us | 1.31x | 1.67x | 1.56x |
| `base64` | `optimized` | 281.15 us | 211.26 us | 405.92 us | 238.84 us | 0.85x | 1.13x | 0.59x |
| `lz_compress` | `idiomatic` | 270.79 us | 250.54 us | 273.17 us | 336.92 us | 1.24x | 1.34x | 1.23x |
| `lz_compress` | `optimized` | 212.31 us | 176.74 us | 285.25 us | 210.22 us | 0.99x | 1.19x | 0.74x |
| `expr_eval` | `idiomatic` | 429.30 us | 240.34 us | 341.23 us | 713.16 us | 1.66x | 2.97x | 2.09x |
| `expr_eval` | `optimized` | 255.08 us | 306.32 us | 290.80 us | 461.65 us | 1.81x | 1.51x | 1.59x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.873 ms | 972.54 us | 1.372 ms | 2.543 ms | 0.32x | 2.61x | 1.85x |
| `sort_u64` | `optimized` | 691.57 us | 669.40 us | 780.67 us | 905.99 us | 1.31x | 1.35x | 1.16x |
| `sort_u32` | `idiomatic` | 7.626 ms | 932.03 us | 1.356 ms | 2.483 ms | 0.33x | 2.66x | 1.83x |
| `sort_u32` | `optimized` | 316.97 us | 298.42 us | 357.62 us | 445.11 us | 1.40x | 1.49x | 1.24x |
| `binary_search` | `idiomatic` | 6.449 ms | 1.975 ms | 6.558 ms | 7.380 ms | 1.14x | 3.74x | 1.13x |
| `binary_search` | `optimized` | 6.385 ms | 1.985 ms | 2.114 ms | 1.744 ms | 0.27x | 0.88x | 0.82x |
| `string_search` | `idiomatic` | 2.755 ms | 3.085 ms | 2.495 ms | 4.698 ms | 1.71x | 1.52x | 1.88x |
| `string_search` | `optimized` | 377.62 us | 382.65 us | 2.075 ms | 819.73 us | 2.17x | 2.14x | 0.40x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 945.52 us | 752.23 us | 717.62 us | 1.133 ms | 1.20x | 1.51x | 1.58x |
| `dijkstra` | `optimized` | 364.80 us | 367.33 us | 406.19 us | 147.02 us | 0.40x | 0.40x | 0.36x |
| `kruskal_mst` | `idiomatic` | 4.595 ms | 699.13 us | 975.72 us | 2.170 ms | 0.47x | 3.10x | 2.22x |
| `kruskal_mst` | `optimized` | 189.56 us | 213.26 us | 229.47 us | 326.63 us | 1.72x | 1.53x | 1.42x |
| `graph_scc_bfs` | `idiomatic` | 289.76 us | 386.43 us | 448.38 us | 829.56 us | 2.86x | 2.15x | 1.85x |
| `graph_scc_bfs` | `optimized` | 392.26 us | 262.79 us | 412.16 us | 593.67 us | 1.51x | 2.26x | 1.44x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.106 ms | 4.645 ms | 2.496 ms | 4.012 ms | 1.29x | 0.86x | 1.61x |
| `hashmap_u64` | `optimized` | 1.033 ms | 1.102 ms | 1.242 ms | 1.363 ms | 1.32x | 1.24x | 1.10x |
| `hashmap_str` | `idiomatic` | 329.15 us | 1.287 ms | 349.20 us | 1.188 ms | 3.61x | 0.92x | 3.40x |
| `hashmap_str` | `optimized` | 121.93 us | 123.32 us | 254.84 us | 96.16 us | 0.79x | 0.78x | 0.38x |
| `btree_ordered` | `stdlib` | 4.130 ms | 3.672 ms | 4.333 ms | 5.211 ms | 1.26x | 1.42x | 1.20x |
| `bitset_ops` | `idiomatic` | 929.77 us | 966.36 us | 4.460 ms | 1.721 ms | 1.85x | 1.78x | 0.39x |
| `bitset_ops` | `optimized` | 173.14 us | 177.59 us | 414.14 us | 240.59 us | 1.39x | 1.35x | 0.58x |
| `lru_cache` | `stdlib` | 654.55 us | 1.917 ms | 945.02 us | 1.922 ms | 2.94x | 1.00x | 2.03x |
| `fenwick_tree` | `stdlib` | 3.587 ms | 2.428 ms | 2.590 ms | 3.001 ms | 0.84x | 1.24x | 1.16x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 117.28 us | 113.78 us | 225.03 us | 169.57 us | 1.45x | 1.49x | 0.75x |
| `lu_solve` | `optimized` | 91.55 us | 86.94 us | 212.87 us | 158.04 us | 1.73x | 1.82x | 0.74x |
| `conv2d_blur` | `idiomatic` | 279.39 us | 286.92 us | 614.65 us | 332.40 us | 1.19x | 1.16x | 0.54x |
| `conv2d_blur` | `optimized` | 115.83 us | 110.51 us | 207.37 us | 163.57 us | 1.41x | 1.48x | 0.79x |
| `prefix_hist` | `idiomatic` | 123.83 us | 187.89 us | 146.54 us | 293.67 us | 2.37x | 1.56x | 2.00x |
| `prefix_hist` | `optimized` | 90.45 us | 91.88 us | 99.32 us | 177.53 us | 1.96x | 1.93x | 1.79x |
| `monte_carlo_pi` | `idiomatic` | 3.777 ms | 2.806 ms | 4.053 ms | 4.274 ms | 1.13x | 1.52x | 1.05x |
| `monte_carlo_pi` | `optimized` | 910.88 us | 970.06 us | 2.557 ms | 1.137 ms | 1.25x | 1.17x | 0.44x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.817 ms | 1.812 ms | 1.762 ms | 1.852 ms | 1.02x | 1.02x | 1.05x |
| `crc32` | `optimized` | 583.72 us | 604.35 us | 620.29 us | 369.35 us | 0.63x | 0.61x | 0.60x |
| `xxhash64` | `idiomatic` | 147.08 us | 240.66 us | 359.72 us | 337.74 us | 2.30x | 1.40x | 0.94x |
| `xxhash64` | `optimized` | 44.83 us | 45.66 us | 188.35 us | 63.45 us | 1.42x | 1.39x | 0.34x |
| `varint_codec` | `idiomatic` | 1.124 ms | 1.381 ms | 1.266 ms | 1.709 ms | 1.52x | 1.24x | 1.35x |
| `varint_codec` | `optimized` | 782.51 us | 796.95 us | 749.35 us | 1.041 ms | 1.33x | 1.31x | 1.39x |
| `utf8_count` | `idiomatic` | 166.94 us | 193.91 us | 129.00 us | 315.64 us | 1.89x | 1.63x | 2.45x |
| `utf8_count` | `optimized` | 58.99 us | 67.06 us | 72.72 us | 35.50 us | 0.60x | 0.53x | 0.49x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 287.47 us | 306.75 us | 243.10 us | 428.15 us | 1.49x | 1.40x | 1.76x |
| `knapsack_dp` | `optimized` | 188.50 us | 193.61 us | 183.71 us | 70.07 us | 0.37x | 0.36x | 0.38x |
| `edit_distance` | `idiomatic` | 545.26 us | 649.26 us | 290.78 us | 453.58 us | 0.83x | 0.70x | 1.56x |
| `edit_distance` | `optimized` | 12.31 us | 12.92 us | 12.26 us | 14.44 us | 1.17x | 1.12x | 1.18x |
| `nqueens_bt` | `idiomatic` | 26.336 ms | 29.463 ms | 26.589 ms | 45.028 ms | 1.71x | 1.53x | 1.69x |
| `nqueens_bt` | `optimized` | 4.148 ms | 4.336 ms | 3.939 ms | 2.595 ms | 0.63x | 0.60x | 0.66x |
| `astar_grid` | `idiomatic` | 1.534 ms | 1.136 ms | 1.433 ms | 2.611 ms | 1.70x | 2.30x | 1.82x |
| `astar_grid` | `optimized` | 901.61 us | 892.51 us | 949.01 us | 964.21 us | 1.07x | 1.08x | 1.02x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
