# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, dew. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim.

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64` (x86-64-v3, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 0.8146× | 50 |
| Rust | 99 | 0.7894× | 49 |
| Zig | 99 | 0.7451× | 55 |
| Upstream Goose | 99 | 0.6364× | 73 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.03x | 1.09x | 1.28x | 0.81x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.05x | 1.19x | 1.08x | 0.69x |
| Best-Case Optimized | 48 | 1.00x | 1.02x | 1.00x | 1.54x | 0.97x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.83x | 0.69x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.88x | 0.97x | 1.19x | 0.93x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 0.98x | 1.14x | 0.98x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 1.02x | 1.16x | 0.63x |
| Graph Algorithms | 6 | 1.00x | 0.99x | 1.20x | 1.18x | 1.16x |
| Standard Library & Data Structures | 9 | 1.00x | 1.05x | 1.33x | 1.13x | 1.06x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 1.52x | 1.53x | 0.79x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.32x | 1.02x | 1.44x | 1.01x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.98x | 1.02x | 1.04x | 0.81x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.06x | 1.04x | 1.11x | 0.69x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.12x | 1.15x | 0.59x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.05x | 1.60x | 0.69x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 361 ms / 41.2 KiB | 1908 ms / 1998.6 KiB | 694 ms / 1219.1 KiB | 489 ms / 111.6 KiB | 160 ms / 194.2 KiB |
| `02_int_crypto` | 427 ms / 33.3 KiB | 1818 ms / 1971.8 KiB | 657 ms / 1191.0 KiB | 475 ms / 99.4 KiB | 11 ms / 175.4 KiB |
| `03_parsing_codecs` | 371 ms / 33.7 KiB | 1874 ms / 1990.5 KiB | 1237 ms / 1424.9 KiB | 567 ms / 99.6 KiB | 11 ms / 195.4 KiB |
| `04_sorting_search` | 342 ms / 29.6 KiB | 1809 ms / 1983.3 KiB | 837 ms / 1215.0 KiB | 445 ms / 91.9 KiB | 76 ms / 391.0 KiB |
| `05_graphs` | 186 ms / 33.3 KiB | 1699 ms / 1969.3 KiB | 698 ms / 1231.2 KiB | 532 ms / 95.1 KiB | 39 ms / 227.4 KiB |
| `06_stdlib_collections` | 384 ms / 33.7 KiB | 2023 ms / 2002.1 KiB | 903 ms / 1268.0 KiB | 583 ms / 103.6 KiB | 44 ms / 291.6 KiB |
| `07_numerical_linalg` | 350 ms / 33.7 KiB | 1763 ms / 1977.1 KiB | 590 ms / 1168.7 KiB | 363 ms / 95.5 KiB | 9 ms / 171.4 KiB |
| `08_codecs_hashing` | 296 ms / 25.2 KiB | 1738 ms / 1972.7 KiB | 519 ms / 1136.3 KiB | 337 ms / 87.2 KiB | 9 ms / 159.4 KiB |
| `09_dp_search` | 321 ms / 33.6 KiB | 1735 ms / 1978.0 KiB | 598 ms / 1157.4 KiB | 368 ms / 91.3 KiB | 9 ms / 291.6 KiB |
| `10_text_encoding` | 253 ms / 38.4 KiB | 1838 ms / 1983.9 KiB | 740 ms / 1194.3 KiB | 566 ms / 108.0 KiB | 11 ms / 187.4 KiB |
| `11_geometry_spatial` | 359 ms / 38.2 KiB | 1819 ms / 1987.2 KiB | 9134 ms / 4138.5 KiB | 610 ms / 103.5 KiB | 50 ms / 251.4 KiB |
| `12_math_sim` | 430 ms / 38.0 KiB | 1837 ms / 1980.6 KiB | 695 ms / 1187.2 KiB | 374 ms / 99.3 KiB | 11 ms / 175.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.529 ms | 1.882 ms | 1.374 ms | 2.345 ms | 2.106 ms | 1.38x | 1.12x | 1.53x | 0.90x |
| `nbody` | `optimized` | 994.87 us | 1.005 ms | 1.027 ms | 2.182 ms | 1.210 ms | 1.22x | 1.20x | 1.18x | 0.55x |
| `mandelbrot` | `idiomatic` | 7.724 ms | 9.086 ms | 9.070 ms | 8.617 ms | 2.329 ms | 0.30x | 0.26x | 0.26x | 0.27x |
| `mandelbrot` | `optimized` | 290.73 us | 315.63 us | 344.11 us | 955.50 us | 313.14 us | 1.08x | 0.99x | 0.91x | 0.33x |
| `matmul` | `idiomatic` | 1.459 ms | 1.441 ms | 1.451 ms | 1.658 ms | 191.16 us | 0.13x | 0.13x | 0.13x | 0.12x |
| `matmul` | `optimized` | 66.26 us | 71.82 us | 69.09 us | 265.04 us | 67.81 us | 1.02x | 0.94x | 0.98x | 0.26x |
| `spectral_norm` | `idiomatic` | 5.983 ms | 6.078 ms | 6.211 ms | 6.435 ms | 1.858 ms | 0.31x | 0.31x | 0.30x | 0.29x |
| `spectral_norm` | `optimized` | 1.462 ms | 1.467 ms | 1.462 ms | 3.146 ms | 1.475 ms | 1.01x | 1.01x | 1.01x | 0.47x |
| `raytrace_spheres` | `idiomatic` | 459.04 us | 500.53 us | 508.27 us | 607.14 us | 531.13 us | 1.16x | 1.06x | 1.04x | 0.87x |
| `raytrace_spheres` | `optimized` | 136.72 us | 125.45 us | 123.33 us | 330.13 us | 133.41 us | 0.98x | 1.06x | 1.08x | 0.40x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 667.86 us | 722.08 us | 1.536 ms | 1.026 ms | 525.47 us | 0.79x | 0.73x | 0.34x | 0.51x |
| `sieve` | `optimized` | 236.37 us | 130.73 us | 132.88 us | 257.56 us | 150.85 us | 0.64x | 1.15x | 1.14x | 0.59x |
| `sha256` | `idiomatic` | 1.058 ms | 695.35 us | 675.34 us | 645.97 us | 807.51 us | 0.76x | 1.16x | 1.20x | 1.25x |
| `sha256` | `optimized` | 621.50 us | 618.71 us | 575.28 us | 625.64 us | 689.69 us | 1.11x | 1.11x | 1.20x | 1.10x |
| `chacha20` | `idiomatic` | 1.224 ms | 1.181 ms | 1.147 ms | 1.484 ms | 1.503 ms | 1.23x | 1.27x | 1.31x | 1.01x |
| `chacha20` | `optimized` | 245.68 us | 245.18 us | 242.46 us | 523.25 us | 279.42 us | 1.14x | 1.14x | 1.15x | 0.53x |
| `fft` | `idiomatic` | 126.77 us | 130.87 us | 131.95 us | 121.53 us | 123.58 us | 0.97x | 0.94x | 0.94x | 1.02x |
| `fft` | `optimized` | 55.17 us | 52.05 us | 57.83 us | 88.63 us | 54.45 us | 0.99x | 1.05x | 0.94x | 0.61x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 113.59 us | 83.64 us | 65.99 us | 66.91 us | 72.74 us | 0.64x | 0.87x | 1.10x | 1.09x |
| `json_parse` | `optimized` | 52.79 us | 51.52 us | 49.52 us | 58.24 us | 57.35 us | 1.09x | 1.11x | 1.16x | 0.98x |
| `csv_parse` | `idiomatic` | 385.46 us | 472.39 us | 445.50 us | 378.54 us | 311.72 us | 0.81x | 0.66x | 0.70x | 0.82x |
| `csv_parse` | `optimized` | 211.86 us | 206.14 us | 256.99 us | 356.13 us | 240.73 us | 1.14x | 1.17x | 0.94x | 0.68x |
| `base64` | `idiomatic` | 212.93 us | 266.88 us | 208.96 us | 241.21 us | 139.54 us | 0.66x | 0.52x | 0.67x | 0.58x |
| `base64` | `optimized` | 190.71 us | 191.71 us | 186.53 us | 177.99 us | 126.25 us | 0.66x | 0.66x | 0.68x | 0.71x |
| `lz_compress` | `idiomatic` | 183.18 us | 245.85 us | 187.23 us | 261.37 us | 251.77 us | 1.37x | 1.02x | 1.34x | 0.96x |
| `lz_compress` | `optimized` | 161.89 us | 163.06 us | 159.48 us | 209.31 us | 184.12 us | 1.14x | 1.13x | 1.15x | 0.88x |
| `expr_eval` | `idiomatic` | 246.96 us | 232.27 us | 234.12 us | 325.07 us | 376.74 us | 1.53x | 1.62x | 1.61x | 1.16x |
| `expr_eval` | `optimized` | 194.82 us | 253.19 us | 216.18 us | 263.71 us | 251.93 us | 1.29x | 0.99x | 1.17x | 0.96x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.696 ms | 921.75 us | 3.740 ms | 1.318 ms | 893.94 us | 0.24x | 0.97x | 0.24x | 0.68x |
| `sort_u64` | `optimized` | 457.92 us | 492.84 us | 465.29 us | 550.51 us | 412.33 us | 0.90x | 0.84x | 0.89x | 0.75x |
| `sort_u32` | `idiomatic` | 3.627 ms | 917.12 us | 3.411 ms | 1.298 ms | 871.26 us | 0.24x | 0.95x | 0.26x | 0.67x |
| `sort_u32` | `optimized` | 297.07 us | 299.33 us | 302.64 us | 365.29 us | 322.88 us | 1.09x | 1.08x | 1.07x | 0.88x |
| `binary_search` | `idiomatic` | 5.902 ms | 6.223 ms | 6.335 ms | 6.324 ms | 6.301 ms | 1.07x | 1.01x | 0.99x | 1.00x |
| `binary_search` | `optimized` | 1.582 ms | 1.735 ms | 1.770 ms | 1.971 ms | 1.824 ms | 1.15x | 1.05x | 1.03x | 0.93x |
| `string_search` | `idiomatic` | 2.641 ms | 2.991 ms | 2.566 ms | 3.896 ms | 1.126 ms | 0.43x | 0.38x | 0.44x | 0.29x |
| `string_search` | `optimized` | 244.83 us | 257.98 us | 245.88 us | 2.207 ms | 207.46 us | 0.85x | 0.80x | 0.84x | 0.09x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 475.09 us | 692.40 us | 821.35 us | 816.37 us | 696.97 us | 1.47x | 1.01x | 0.85x | 0.85x |
| `dijkstra` | `optimized` | 354.98 us | 350.41 us | 351.99 us | 383.46 us | 376.17 us | 1.06x | 1.07x | 1.07x | 0.98x |
| `kruskal_mst` | `idiomatic` | 2.320 ms | 665.61 us | 2.339 ms | 916.18 us | 681.29 us | 0.29x | 1.02x | 0.29x | 0.74x |
| `kruskal_mst` | `optimized` | 194.88 us | 192.54 us | 197.89 us | 212.26 us | 214.69 us | 1.10x | 1.12x | 1.08x | 1.01x |
| `graph_scc_bfs` | `idiomatic` | 251.61 us | 342.61 us | 463.04 us | 386.78 us | 627.64 us | 2.49x | 1.83x | 1.36x | 1.62x |
| `graph_scc_bfs` | `optimized` | 105.34 us | 178.03 us | 97.53 us | 234.03 us | 207.59 us | 1.97x | 1.17x | 2.13x | 0.89x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.167 ms | 1.765 ms | 4.342 ms | 2.243 ms | 2.731 ms | 0.86x | 1.55x | 0.63x | 1.22x |
| `hashmap_u64` | `optimized` | 1.016 ms | 1.022 ms | 981.68 us | 1.075 ms | 1.122 ms | 1.10x | 1.10x | 1.14x | 1.04x |
| `hashmap_str` | `idiomatic` | 359.13 us | 1.648 ms | 317.15 us | 276.80 us | 725.31 us | 2.02x | 0.44x | 2.29x | 2.62x |
| `hashmap_str` | `optimized` | 161.81 us | 150.17 us | 143.44 us | 236.41 us | 164.49 us | 1.02x | 1.10x | 1.15x | 0.70x |
| `btree_ordered` | `stdlib` | 4.064 ms | 3.463 ms | 4.211 ms | 3.987 ms | 3.528 ms | 0.87x | 1.02x | 0.84x | 0.88x |
| `bitset_ops` | `idiomatic` | 718.32 us | 728.67 us | 2.075 ms | 2.841 ms | 553.14 us | 0.77x | 0.76x | 0.27x | 0.19x |
| `bitset_ops` | `optimized` | 548.57 us | 546.49 us | 549.30 us | 450.81 us | 508.66 us | 0.93x | 0.93x | 0.93x | 1.13x |
| `lru_cache` | `stdlib` | 592.99 us | 658.66 us | 2.566 ms | 878.13 us | 1.083 ms | 1.83x | 1.64x | 0.42x | 1.23x |
| `fenwick_tree` | `stdlib` | 3.550 ms | 2.497 ms | 3.519 ms | 2.726 ms | 2.675 ms | 0.75x | 1.07x | 0.76x | 0.98x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 107.95 us | 346.89 us | 229.86 us | 206.89 us | 123.16 us | 1.14x | 0.36x | 0.54x | 0.60x |
| `lu_solve` | `optimized` | 85.09 us | 78.71 us | 69.59 us | 184.77 us | 80.84 us | 0.95x | 1.03x | 1.16x | 0.44x |
| `conv2d_blur` | `idiomatic` | 253.54 us | 257.55 us | 826.33 us | 552.30 us | 184.59 us | 0.73x | 0.72x | 0.22x | 0.33x |
| `conv2d_blur` | `optimized` | 111.47 us | 104.51 us | 107.74 us | 185.16 us | 93.00 us | 0.83x | 0.89x | 0.86x | 0.50x |
| `prefix_hist` | `idiomatic` | 120.12 us | 137.90 us | 683.67 us | 135.39 us | 108.19 us | 0.90x | 0.78x | 0.16x | 0.80x |
| `prefix_hist` | `optimized` | 93.07 us | 94.42 us | 102.23 us | 88.25 us | 90.05 us | 0.97x | 0.95x | 0.88x | 1.02x |
| `monte_carlo_pi` | `idiomatic` | 3.667 ms | 3.056 ms | 3.069 ms | 3.806 ms | 1.224 ms | 0.33x | 0.40x | 0.40x | 0.32x |
| `monte_carlo_pi` | `optimized` | 1.313 ms | 1.297 ms | 1.301 ms | 2.354 ms | 1.017 ms | 0.77x | 0.78x | 0.78x | 0.43x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.696 ms | 1.690 ms | 1.688 ms | 1.695 ms | 1.704 ms | 1.00x | 1.01x | 1.01x | 1.01x |
| `crc32` | `optimized` | 309.62 us | 475.85 us | 302.57 us | 284.15 us | 327.44 us | 1.06x | 0.69x | 1.08x | 1.15x |
| `xxhash64` | `idiomatic` | 55.05 us | 227.27 us | 54.83 us | 191.45 us | 55.29 us | 1.00x | 0.24x | 1.01x | 0.29x |
| `xxhash64` | `optimized` | 54.80 us | 54.83 us | 54.96 us | 181.42 us | 54.98 us | 1.00x | 1.00x | 1.00x | 0.30x |
| `varint_codec` | `idiomatic` | 1.052 ms | 1.203 ms | 1.087 ms | 1.220 ms | 1.234 ms | 1.17x | 1.03x | 1.14x | 1.01x |
| `varint_codec` | `optimized` | 823.47 us | 825.80 us | 834.14 us | 713.18 us | 788.62 us | 0.96x | 0.95x | 0.95x | 1.11x |
| `utf8_count` | `idiomatic` | 155.51 us | 185.37 us | 175.04 us | 126.15 us | 119.92 us | 0.77x | 0.65x | 0.69x | 0.95x |
| `utf8_count` | `optimized` | 22.47 us | 23.40 us | 22.30 us | 49.32 us | 25.49 us | 1.13x | 1.09x | 1.14x | 0.52x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 276.71 us | 381.29 us | 305.83 us | 228.09 us | 51.85 us | 0.19x | 0.14x | 0.17x | 0.23x |
| `knapsack_dp` | `optimized` | 42.48 us | 39.56 us | 39.89 us | 148.14 us | 44.20 us | 1.04x | 1.12x | 1.11x | 0.30x |
| `edit_distance` | `idiomatic` | 537.94 us | 524.24 us | 506.40 us | 279.02 us | 314.77 us | 0.59x | 0.60x | 0.62x | 1.13x |
| `edit_distance` | `optimized` | 11.73 us | 11.45 us | 11.93 us | 11.72 us | 12.93 us | 1.10x | 1.13x | 1.08x | 1.10x |
| `nqueens_bt` | `idiomatic` | 26.062 ms | 27.000 ms | 26.970 ms | 26.255 ms | 34.051 ms | 1.31x | 1.26x | 1.26x | 1.30x |
| `nqueens_bt` | `optimized` | 1.665 ms | 1.673 ms | 1.850 ms | 1.620 ms | 2.016 ms | 1.21x | 1.21x | 1.09x | 1.24x |
| `astar_grid` | `idiomatic` | 1.444 ms | 1.037 ms | 1.601 ms | 1.337 ms | 1.264 ms | 0.88x | 1.22x | 0.79x | 0.95x |
| `astar_grid` | `optimized` | 870.24 us | 835.56 us | 817.51 us | 890.34 us | 933.36 us | 1.07x | 1.12x | 1.14x | 1.05x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.317 ms | 2.413 ms | 2.242 ms | 2.276 ms | 2.476 ms | 1.07x | 1.03x | 1.10x | 1.09x |
| `huffman_codec` | `optimized` | 366.39 us | 416.20 us | 399.15 us | 435.73 us | 369.31 us | 1.01x | 0.89x | 0.93x | 0.85x |
| `hex_codec` | `idiomatic` | 3.130 ms | 3.563 ms | 3.340 ms | 3.220 ms | 404.53 us | 0.13x | 0.11x | 0.12x | 0.13x |
| `hex_codec` | `optimized` | 388.15 us | 403.56 us | 449.49 us | 427.16 us | 182.50 us | 0.47x | 0.45x | 0.41x | 0.43x |
| `glob_match` | `idiomatic` | 80.033 ms | 79.269 ms | 64.440 ms | 83.357 ms | 50.058 ms | 0.63x | 0.63x | 0.78x | 0.60x |
| `glob_match` | `optimized` | 1.473 ms | 1.185 ms | 1.324 ms | 1.245 ms | 1.400 ms | 0.95x | 1.18x | 1.06x | 1.12x |
| `ip_cidr_match` | `idiomatic` | 2.987 ms | 3.281 ms | 3.295 ms | 4.613 ms | 3.654 ms | 1.22x | 1.11x | 1.11x | 0.79x |
| `ip_cidr_match` | `optimized` | 79.91 us | 107.44 us | 103.35 us | 104.44 us | 83.53 us | 1.05x | 0.78x | 0.81x | 0.80x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.287 ms | 1.427 ms | 3.243 ms | 1.669 ms | 1.475 ms | 0.45x | 1.03x | 0.45x | 0.88x |
| `convex_hull` | `optimized` | 205.47 us | 203.27 us | 233.50 us | 223.64 us | 50.43 us | 0.25x | 0.25x | 0.22x | 0.23x |
| `aabb_broadphase` | `idiomatic` | 1.520 ms | 2.184 ms | 1.753 ms | 1.828 ms | 249.50 us | 0.16x | 0.11x | 0.14x | 0.14x |
| `aabb_broadphase` | `optimized` | 16.78 us | 19.16 us | 19.01 us | 19.64 us | 18.64 us | 1.11x | 0.97x | 0.98x | 0.95x |
| `kdtree_nn` | `idiomatic` | 29.286 ms | 33.322 ms | 28.633 ms | 27.523 ms | 34.995 ms | 1.19x | 1.05x | 1.22x | 1.27x |
| `kdtree_nn` | `optimized` | 1.486 ms | 1.422 ms | 1.513 ms | 1.430 ms | 1.398 ms | 0.94x | 0.98x | 0.92x | 0.98x |
| `triangle_raster` | `idiomatic` | 978.37 us | 1.582 ms | 1.674 ms | 1.545 ms | 621.35 us | 0.64x | 0.39x | 0.37x | 0.40x |
| `triangle_raster` | `optimized` | 316.86 us | 309.46 us | 309.56 us | 843.98 us | 333.77 us | 1.05x | 1.08x | 1.08x | 0.40x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 994.13 us | 1.047 ms | 989.12 us | 1.060 ms | 936.11 us | 0.94x | 0.89x | 0.95x | 0.88x |
| `bigint_mul` | `optimized` | 349.05 us | 344.31 us | 308.89 us | 508.18 us | 271.06 us | 0.78x | 0.79x | 0.88x | 0.53x |
| `game_of_life` | `idiomatic` | 13.124 ms | 25.507 ms | 17.577 ms | 13.029 ms | 1.856 ms | 0.14x | 0.07x | 0.11x | 0.14x |
| `game_of_life` | `optimized` | 96.84 us | 91.91 us | 93.02 us | 431.37 us | 55.51 us | 0.57x | 0.60x | 0.60x | 0.13x |
| `sparse_spmv` | `idiomatic` | 1.667 ms | 2.763 ms | 1.861 ms | 3.528 ms | 2.348 ms | 1.41x | 0.85x | 1.26x | 0.67x |
| `sparse_spmv` | `optimized` | 544.40 us | 544.41 us | 532.93 us | 1.186 ms | 568.39 us | 1.04x | 1.04x | 1.07x | 0.48x |
| `bloom_filter` | `idiomatic` | 1.221 ms | 1.195 ms | 1.179 ms | 1.297 ms | 641.94 us | 0.53x | 0.54x | 0.54x | 0.49x |
| `bloom_filter` | `optimized` | 554.30 us | 579.76 us | 659.96 us | 704.18 us | 640.83 us | 1.16x | 1.11x | 0.97x | 0.91x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew).
