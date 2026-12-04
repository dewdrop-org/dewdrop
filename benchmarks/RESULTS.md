# Dewdrop vs C vs Rust vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=native -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=native -C lto=fat -C codegen-units=1`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by suite and round. Each case reports the median of three run medians, each from 15 calibrated samples. All 75 case checksums matched across all four languages in every round.

| Timing round | Dew / C | Dew / Rust | Dew / upstream Goose |
| --- | ---: | ---: | ---: |
| 1 | 1.2562× | 1.3114× | 1.0226× |
| 2 | 1.2670× | 1.3321× | 1.0387× |
| 3 | 1.2507× | 1.3130× | 1.0322× |
| Per-case median of three | 1.2581× | 1.3176× | 1.0302× |

The previous Dew checkpoint, `6cb42a8`, ran adjacent to the new Dew binary in each suite, alternating the order by suite and round. New / previous runtime was 1.00017× across all 75 cases, with 38 faster medians. Idiomatic `graph_scc_bfs` fell from 740.095 to 693.387 µs (6.31%).

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.2581× | 16 |
| Rust | 75 | 1.3176× | 15 |
| Upstream Goose | 75 | 1.0302× | 31 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.22x | 1.26x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.00x | 1.40x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.52x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.66x | 1.21x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.33x | 1.55x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.29x | 1.56x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.71x | 0.84x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.87x | 1.08x |
| Standard Library & Data Structures | 9 | 1.00x | 1.31x | 1.36x | 1.54x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.03x | 1.67x | 1.53x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.14x | 1.40x | 1.18x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.90x | 0.96x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 461 ms / 48.7 KiB | 2364 ms / 1993.8 KiB | 532 ms / 94.9 KiB | 583 ms / 305.3 KiB |
| `02_int_crypto` | 512 ms / 32.6 KiB | 2144 ms / 1967.3 KiB | 511 ms / 94.7 KiB | 586 ms / 290.0 KiB |
| `03_parsing_codecs` | 426 ms / 33.0 KiB | 2235 ms / 1983.0 KiB | 717 ms / 99.0 KiB | 596 ms / 303.1 KiB |
| `04_sorting_search` | 432 ms / 41.0 KiB | 2256 ms / 1994.2 KiB | 529 ms / 91.2 KiB | 613 ms / 288.8 KiB |
| `05_graphs` | 235 ms / 33.2 KiB | 1998 ms / 1969.8 KiB | 430 ms / 90.6 KiB | 580 ms / 289.9 KiB |
| `06_stdlib_collections` | 454 ms / 41.2 KiB | 2196 ms / 2023.5 KiB | 647 ms / 99.0 KiB | 578 ms / 282.5 KiB |
| `07_numerical_linalg` | 441 ms / 49.0 KiB | 1970 ms / 1991.4 KiB | 373 ms / 86.7 KiB | 561 ms / 285.4 KiB |
| `08_codecs_hashing` | 182 ms / 24.7 KiB | 1946 ms / 1966.3 KiB | 341 ms / 86.5 KiB | 568 ms / 280.5 KiB |
| `09_dp_search` | 226 ms / 36.8 KiB | 1890 ms / 1975.4 KiB | 393 ms / 86.5 KiB | 557 ms / 282.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.367 ms | 1.775 ms | 2.337 ms | 3.215 ms | 2.35x | 1.81x | 1.38x |
| `nbody` | `optimized` | 2.043 ms | 2.207 ms | 2.396 ms | 3.191 ms | 1.56x | 1.45x | 1.33x |
| `mandelbrot` | `idiomatic` | 8.385 ms | 8.602 ms | 9.120 ms | 7.890 ms | 0.94x | 0.92x | 0.87x |
| `mandelbrot` | `optimized` | 590.22 us | 629.58 us | 1.363 ms | 379.25 us | 0.64x | 0.60x | 0.28x |
| `matmul` | `idiomatic` | 1.467 ms | 1.488 ms | 1.481 ms | 1.671 ms | 1.14x | 1.12x | 1.13x |
| `matmul` | `optimized` | 97.32 us | 144.69 us | 530.28 us | 117.37 us | 1.21x | 0.81x | 0.22x |
| `spectral_norm` | `idiomatic` | 5.992 ms | 3.964 ms | 6.737 ms | 6.250 ms | 1.04x | 1.58x | 0.93x |
| `spectral_norm` | `optimized` | 1.913 ms | 1.902 ms | 6.447 ms | 1.513 ms | 0.79x | 0.80x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 482.42 us | 516.61 us | 617.90 us | 808.18 us | 1.68x | 1.56x | 1.31x |
| `raytrace_spheres` | `optimized` | 365.41 us | 422.71 us | 428.88 us | 579.48 us | 1.59x | 1.37x | 1.35x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 652.26 us | 698.95 us | 1.001 ms | 1.127 ms | 1.73x | 1.61x | 1.13x |
| `sieve` | `optimized` | 453.42 us | 470.50 us | 514.19 us | 511.23 us | 1.13x | 1.09x | 0.99x |
| `sha256` | `idiomatic` | 633.94 us | 746.11 us | 643.92 us | 1.125 ms | 1.77x | 1.51x | 1.75x |
| `sha256` | `optimized` | 611.72 us | 650.63 us | 636.05 us | 913.12 us | 1.49x | 1.40x | 1.44x |
| `chacha20` | `idiomatic` | 1.178 ms | 1.296 ms | 1.472 ms | 2.365 ms | 2.01x | 1.82x | 1.61x |
| `chacha20` | `optimized` | 177.71 us | 179.87 us | 519.88 us | 352.80 us | 1.99x | 1.96x | 0.68x |
| `fft` | `idiomatic` | 119.55 us | 131.53 us | 135.99 us | 179.81 us | 1.50x | 1.37x | 1.32x |
| `fft` | `optimized` | 85.54 us | 65.61 us | 112.47 us | 92.49 us | 1.08x | 1.41x | 0.82x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 109.93 us | 58.84 us | 67.81 us | 128.85 us | 1.17x | 2.19x | 1.90x |
| `json_parse` | `optimized` | 57.05 us | 56.24 us | 96.83 us | 79.77 us | 1.40x | 1.42x | 0.82x |
| `csv_parse` | `idiomatic` | 431.47 us | 560.24 us | 384.20 us | 597.85 us | 1.39x | 1.07x | 1.56x |
| `csv_parse` | `optimized` | 262.27 us | 273.55 us | 469.52 us | 412.05 us | 1.57x | 1.51x | 0.88x |
| `base64` | `idiomatic` | 214.98 us | 252.56 us | 261.70 us | 419.10 us | 1.95x | 1.66x | 1.60x |
| `base64` | `optimized` | 194.48 us | 201.31 us | 373.48 us | 231.46 us | 1.19x | 1.15x | 0.62x |
| `lz_compress` | `idiomatic` | 182.39 us | 242.16 us | 260.33 us | 324.68 us | 1.78x | 1.34x | 1.25x |
| `lz_compress` | `optimized` | 169.66 us | 172.60 us | 268.33 us | 204.02 us | 1.20x | 1.18x | 0.76x |
| `expr_eval` | `idiomatic` | 254.87 us | 232.03 us | 324.31 us | 653.52 us | 2.56x | 2.82x | 2.02x |
| `expr_eval` | `optimized` | 238.97 us | 296.24 us | 272.11 us | 448.83 us | 1.88x | 1.52x | 1.65x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.405 ms | 921.94 us | 1.326 ms | 2.474 ms | 0.33x | 2.68x | 1.87x |
| `sort_u64` | `optimized` | 646.30 us | 645.69 us | 758.20 us | 905.15 us | 1.40x | 1.40x | 1.19x |
| `sort_u32` | `idiomatic` | 7.258 ms | 927.84 us | 1.312 ms | 2.439 ms | 0.34x | 2.63x | 1.86x |
| `sort_u32` | `optimized` | 293.98 us | 293.55 us | 355.60 us | 435.17 us | 1.48x | 1.48x | 1.22x |
| `binary_search` | `idiomatic` | 6.322 ms | 1.978 ms | 6.318 ms | 7.274 ms | 1.15x | 3.68x | 1.15x |
| `binary_search` | `optimized` | 6.324 ms | 1.941 ms | 1.973 ms | 1.674 ms | 0.26x | 0.86x | 0.85x |
| `string_search` | `idiomatic` | 2.628 ms | 3.001 ms | 2.353 ms | 4.495 ms | 1.71x | 1.50x | 1.91x |
| `string_search` | `optimized` | 387.98 us | 389.26 us | 1.912 ms | 767.74 us | 1.98x | 1.97x | 0.40x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 901.24 us | 706.50 us | 700.82 us | 1.107 ms | 1.23x | 1.57x | 1.58x |
| `dijkstra` | `optimized` | 347.27 us | 352.54 us | 393.10 us | 143.16 us | 0.41x | 0.41x | 0.36x |
| `kruskal_mst` | `idiomatic` | 4.393 ms | 665.97 us | 976.16 us | 2.148 ms | 0.49x | 3.23x | 2.20x |
| `kruskal_mst` | `optimized` | 183.49 us | 209.69 us | 234.93 us | 307.27 us | 1.67x | 1.47x | 1.31x |
| `graph_scc_bfs` | `idiomatic` | 275.25 us | 374.62 us | 436.17 us | 693.39 us | 2.52x | 1.85x | 1.59x |
| `graph_scc_bfs` | `optimized` | 372.94 us | 265.52 us | 399.00 us | 576.15 us | 1.54x | 2.17x | 1.44x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.857 ms | 4.619 ms | 2.133 ms | 4.294 ms | 1.50x | 0.93x | 2.01x |
| `hashmap_u64` | `optimized` | 1.020 ms | 1.081 ms | 1.047 ms | 1.398 ms | 1.37x | 1.29x | 1.34x |
| `hashmap_str` | `idiomatic` | 326.52 us | 1.242 ms | 307.77 us | 1.168 ms | 3.58x | 0.94x | 3.79x |
| `hashmap_str` | `optimized` | 120.99 us | 119.65 us | 239.92 us | 94.96 us | 0.78x | 0.79x | 0.40x |
| `btree_ordered` | `stdlib` | 4.133 ms | 3.513 ms | 4.069 ms | 5.131 ms | 1.24x | 1.46x | 1.26x |
| `bitset_ops` | `idiomatic` | 893.37 us | 930.14 us | 4.254 ms | 1.697 ms | 1.90x | 1.82x | 0.40x |
| `bitset_ops` | `optimized` | 162.60 us | 170.01 us | 392.51 us | 239.46 us | 1.47x | 1.41x | 0.61x |
| `lru_cache` | `stdlib` | 600.65 us | 1.844 ms | 896.40 us | 1.866 ms | 3.11x | 1.01x | 2.08x |
| `fenwick_tree` | `stdlib` | 3.628 ms | 2.318 ms | 2.368 ms | 2.882 ms | 0.79x | 1.24x | 1.22x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 109.73 us | 105.20 us | 207.80 us | 159.91 us | 1.46x | 1.52x | 0.77x |
| `lu_solve` | `optimized` | 83.72 us | 80.58 us | 190.33 us | 149.28 us | 1.78x | 1.85x | 0.78x |
| `conv2d_blur` | `idiomatic` | 257.36 us | 261.71 us | 586.12 us | 320.91 us | 1.25x | 1.23x | 0.55x |
| `conv2d_blur` | `optimized` | 106.84 us | 107.37 us | 193.46 us | 160.35 us | 1.50x | 1.49x | 0.83x |
| `prefix_hist` | `idiomatic` | 119.36 us | 180.35 us | 135.41 us | 280.54 us | 2.35x | 1.56x | 2.07x |
| `prefix_hist` | `optimized` | 84.42 us | 89.67 us | 89.34 us | 147.27 us | 1.74x | 1.64x | 1.65x |
| `monte_carlo_pi` | `idiomatic` | 3.594 ms | 2.699 ms | 3.801 ms | 4.292 ms | 1.19x | 1.59x | 1.13x |
| `monte_carlo_pi` | `optimized` | 859.79 us | 931.84 us | 2.352 ms | 1.087 ms | 1.26x | 1.17x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.739 ms | 1.746 ms | 1.751 ms | 1.721 ms | 0.99x | 0.99x | 0.98x |
| `crc32` | `optimized` | 557.86 us | 570.33 us | 597.16 us | 341.82 us | 0.61x | 0.60x | 0.57x |
| `xxhash64` | `idiomatic` | 142.13 us | 229.61 us | 354.27 us | 313.13 us | 2.20x | 1.36x | 0.88x |
| `xxhash64` | `optimized` | 42.73 us | 42.44 us | 188.03 us | 59.54 us | 1.39x | 1.40x | 0.32x |
| `varint_codec` | `idiomatic` | 1.072 ms | 1.269 ms | 1.268 ms | 1.549 ms | 1.44x | 1.22x | 1.22x |
| `varint_codec` | `optimized` | 740.84 us | 746.91 us | 749.36 us | 973.84 us | 1.31x | 1.30x | 1.30x |
| `utf8_count` | `idiomatic` | 162.43 us | 192.52 us | 129.06 us | 289.49 us | 1.78x | 1.50x | 2.24x |
| `utf8_count` | `optimized` | 56.00 us | 66.63 us | 71.99 us | 33.00 us | 0.59x | 0.50x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 286.89 us | 289.27 us | 226.03 us | 413.78 us | 1.44x | 1.43x | 1.83x |
| `knapsack_dp` | `optimized` | 188.45 us | 182.46 us | 174.53 us | 67.39 us | 0.36x | 0.37x | 0.39x |
| `edit_distance` | `idiomatic` | 529.18 us | 613.88 us | 278.94 us | 439.48 us | 0.83x | 0.72x | 1.58x |
| `edit_distance` | `optimized` | 11.49 us | 12.63 us | 11.94 us | 14.13 us | 1.23x | 1.12x | 1.18x |
| `nqueens_bt` | `idiomatic` | 25.786 ms | 27.888 ms | 26.203 ms | 44.254 ms | 1.72x | 1.59x | 1.69x |
| `nqueens_bt` | `optimized` | 3.977 ms | 4.249 ms | 3.899 ms | 2.419 ms | 0.61x | 0.57x | 0.62x |
| `astar_grid` | `idiomatic` | 1.478 ms | 1.069 ms | 1.414 ms | 1.857 ms | 1.26x | 1.74x | 1.31x |
| `astar_grid` | `optimized` | 849.26 us | 842.02 us | 943.27 us | 907.40 us | 1.07x | 1.08x | 0.96x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
