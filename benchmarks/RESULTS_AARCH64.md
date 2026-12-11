# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, dew. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim.

## Environment & Compiler Configuration

- **CPU**: `Qualcomm Snapdragon 865 · ARM Cortex-A77 @ 2.84 GHz (OnePlus 8 5G · Android / Termux)`
- **C**: `clang version 22.1.8` (`zig cc -target aarch64-linux-musl -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`--target aarch64-unknown-linux-musl -C opt-level=3 -C lto=fat -C codegen-units=1 -C target-feature=+crt-static`)
- **Zig**: `0.17.1` (`zig build-exe -target aarch64-linux-musl -OReleaseFast`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2` via `zig cc -target aarch64-linux-musl`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=aarch64 -Dos=linux` (128-bit NEON, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 7. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 0.8887× | 40 |
| Rust | 99 | 0.7969× | 50 |
| Zig | 99 | 0.9356× | 41 |
| Upstream Goose | 99 | 1.2289× | 39 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.12x | 0.95x | 0.72x | 0.89x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.05x | 1.07x | 0.91x | 0.98x |
| Best-Case Optimized | 48 | 1.00x | 1.19x | 0.84x | 0.56x | 0.80x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.04x | 0.71x | 0.79x | 0.78x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.35x | 0.92x | 1.02x | 1.19x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 0.98x | 0.89x | 1.07x | 1.14x |
| Sorting & Substring Search | 8 | 1.00x | 0.79x | 0.89x | 0.79x | 0.64x |
| Graph Algorithms | 6 | 1.00x | 0.98x | 1.03x | 0.93x | 1.00x |
| Standard Library & Data Structures | 9 | 1.00x | 1.37x | 1.22x | 0.98x | 0.80x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.43x | 1.08x | 0.18x | 0.85x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.26x | 0.92x | 0.88x | 1.00x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.10x | 0.91x | 0.22x | 0.93x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.10x | 1.11x | 1.00x | 0.86x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 0.93x | 0.89x | 0.88x | 0.68x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.24x | 1.01x | 0.96x | 0.96x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 21 ms / 1438.1 KiB | 1794 ms / 2214.6 KiB | 642 ms / 1237.0 KiB | 422 ms / 2130.5 KiB | 11 ms / 266.0 KiB |
| `02_int_crypto` | 20 ms / 1463.4 KiB | 1731 ms / 2203.7 KiB | 627 ms / 1231.8 KiB | 504 ms / 2152.5 KiB | 14 ms / 266.0 KiB |
| `03_parsing_codecs` | 21 ms / 1455.3 KiB | 1858 ms / 2224.3 KiB | 1381 ms / 1555.1 KiB | 465 ms / 2167.0 KiB | 17 ms / 266.0 KiB |
| `04_sorting_search` | 20 ms / 1438.0 KiB | 1812 ms / 2219.7 KiB | 844 ms / 1245.5 KiB | 446 ms / 2156.0 KiB | 46 ms / 461.6 KiB |
| `05_graphs` | 21 ms / 1440.5 KiB | 1725 ms / 2205.6 KiB | 678 ms / 1271.7 KiB | 503 ms / 2134.7 KiB | 43 ms / 330.0 KiB |
| `06_stdlib_collections` | 22 ms / 1460.3 KiB | 2110 ms / 2248.3 KiB | 864 ms / 1291.2 KiB | 492 ms / 2169.2 KiB | 12 ms / 334.2 KiB |
| `07_numerical_linalg` | 22 ms / 1437.8 KiB | 1664 ms / 2202.3 KiB | 532 ms / 1191.9 KiB | 468 ms / 2152.1 KiB | 11 ms / 266.0 KiB |
| `08_codecs_hashing` | 20 ms / 1430.1 KiB | 1746 ms / 2212.8 KiB | 483 ms / 1159.2 KiB | 427 ms / 2128.7 KiB | 11 ms / 266.0 KiB |
| `09_dp_search` | 22 ms / 1445.1 KiB | 1719 ms / 2208.0 KiB | 565 ms / 1205.2 KiB | 479 ms / 2159.7 KiB | 11 ms / 334.2 KiB |
| `10_text_encoding` | 20 ms / 1445.4 KiB | 1869 ms / 2224.1 KiB | 711 ms / 1249.2 KiB | 987 ms / 2226.3 KiB | 14 ms / 266.0 KiB |
| `11_geometry_spatial` | 21 ms / 1443.5 KiB | 1982 ms / 2217.6 KiB | 8612 ms / 3964.5 KiB | 629 ms / 2201.6 KiB | 46 ms / 330.0 KiB |
| `12_math_sim` | 22 ms / 1458.4 KiB | 1841 ms / 2214.8 KiB | 649 ms / 1225.4 KiB | 391 ms / 2159.0 KiB | 12 ms / 266.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 3.385 ms | 3.805 ms | 4.148 ms | 4.198 ms | 4.370 ms | 1.29x | 1.15x | 1.05x | 1.04x |
| `nbody` | `optimized` | 3.390 ms | 3.799 ms | 3.145 ms | 3.355 ms | 4.459 ms | 1.32x | 1.17x | 1.42x | 1.33x |
| `mandelbrot` | `idiomatic` | 12.332 ms | 13.857 ms | 13.895 ms | 13.890 ms | 12.866 ms | 1.04x | 0.93x | 0.93x | 0.93x |
| `mandelbrot` | `optimized` | 1.488 ms | 1.235 ms | 969.79 us | 931.63 us | 1.146 ms | 0.77x | 0.93x | 1.18x | 1.23x |
| `matmul` | `idiomatic` | 3.027 ms | 3.029 ms | 3.032 ms | 3.144 ms | 3.074 ms | 1.02x | 1.01x | 1.01x | 0.98x |
| `matmul` | `optimized` | 3.026 ms | 3.029 ms | 228.57 us | 424.11 us | 662.50 us | 0.22x | 0.22x | 2.90x | 1.56x |
| `spectral_norm` | `idiomatic` | 11.312 ms | 11.614 ms | 11.634 ms | 11.896 ms | 11.313 ms | 1.00x | 0.97x | 0.97x | 0.95x |
| `spectral_norm` | `optimized` | 11.312 ms | 11.608 ms | 11.300 ms | 11.322 ms | 3.547 ms | 0.31x | 0.31x | 0.31x | 0.31x |
| `raytrace_spheres` | `idiomatic` | 955.19 us | 1.026 ms | 984.53 us | 1.081 ms | 988.43 us | 1.03x | 0.96x | 1.00x | 0.91x |
| `raytrace_spheres` | `optimized` | 954.86 us | 1.026 ms | 448.84 us | 576.60 us | 845.35 us | 0.89x | 0.82x | 1.88x | 1.47x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 2.952 ms | 2.559 ms | 2.777 ms | 2.127 ms | 3.016 ms | 1.02x | 1.18x | 1.09x | 1.42x |
| `sieve` | `optimized` | 679.35 us | 2.533 ms | 564.33 us | 823.83 us | 449.55 us | 0.66x | 0.18x | 0.80x | 0.55x |
| `sha256` | `idiomatic` | 1.062 ms | 1.059 ms | 1.029 ms | 1.050 ms | 1.263 ms | 1.19x | 1.19x | 1.23x | 1.20x |
| `sha256` | `optimized` | 846.00 us | 1.111 ms | 830.87 us | 869.54 us | 1.198 ms | 1.42x | 1.08x | 1.44x | 1.38x |
| `chacha20` | `idiomatic` | 1.811 ms | 1.807 ms | 1.803 ms | 1.822 ms | 2.627 ms | 1.45x | 1.45x | 1.46x | 1.44x |
| `chacha20` | `optimized` | 1.811 ms | 1.808 ms | 1.243 ms | 1.414 ms | 2.503 ms | 1.38x | 1.38x | 2.01x | 1.77x |
| `fft` | `idiomatic` | 241.98 us | 260.38 us | 262.90 us | 270.94 us | 279.05 us | 1.15x | 1.07x | 1.06x | 1.03x |
| `fft` | `optimized` | 109.68 us | 260.34 us | 100.35 us | 169.48 us | 167.26 us | 1.53x | 0.64x | 1.67x | 0.99x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 182.09 us | 128.94 us | 104.83 us | 233.53 us | 196.18 us | 1.08x | 1.52x | 1.87x | 0.84x |
| `json_parse` | `optimized` | 182.45 us | 128.86 us | 130.46 us | 92.74 us | 161.21 us | 0.88x | 1.25x | 1.24x | 1.74x |
| `csv_parse` | `idiomatic` | 791.63 us | 867.32 us | 808.26 us | 789.23 us | 896.29 us | 1.13x | 1.03x | 1.11x | 1.14x |
| `csv_parse` | `optimized` | 790.57 us | 867.77 us | 684.78 us | 711.55 us | 864.16 us | 1.09x | 1.00x | 1.26x | 1.21x |
| `base64` | `idiomatic` | 335.99 us | 394.44 us | 338.72 us | 408.90 us | 354.53 us | 1.06x | 0.90x | 1.05x | 0.87x |
| `base64` | `optimized` | 246.70 us | 246.01 us | 273.80 us | 304.59 us | 265.51 us | 1.08x | 1.08x | 0.97x | 0.87x |
| `lz_compress` | `idiomatic` | 336.20 us | 383.53 us | 336.40 us | 412.06 us | 404.98 us | 1.20x | 1.06x | 1.20x | 0.98x |
| `lz_compress` | `optimized` | 235.13 us | 234.41 us | 233.84 us | 355.56 us | 293.58 us | 1.25x | 1.25x | 1.26x | 0.83x |
| `expr_eval` | `idiomatic` | 566.44 us | 585.12 us | 492.75 us | 651.18 us | 789.48 us | 1.39x | 1.35x | 1.60x | 1.21x |
| `expr_eval` | `optimized` | 494.92 us | 487.41 us | 437.43 us | 499.73 us | 636.81 us | 1.29x | 1.31x | 1.46x | 1.27x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 4.592 ms | 1.614 ms | 4.553 ms | 2.034 ms | 2.349 ms | 0.51x | 1.46x | 0.52x | 1.15x |
| `sort_u64` | `optimized` | 744.09 us | 751.10 us | 736.00 us | 734.34 us | 1.011 ms | 1.36x | 1.35x | 1.37x | 1.38x |
| `sort_u32` | `idiomatic` | 4.539 ms | 1.560 ms | 4.317 ms | 1.987 ms | 2.307 ms | 0.51x | 1.48x | 0.53x | 1.16x |
| `sort_u32` | `optimized` | 642.21 us | 639.93 us | 642.54 us | 634.02 us | 1.002 ms | 1.56x | 1.57x | 1.56x | 1.58x |
| `binary_search` | `idiomatic` | 9.467 ms | 9.314 ms | 9.493 ms | 9.526 ms | 9.344 ms | 0.99x | 1.00x | 0.98x | 0.98x |
| `binary_search` | `optimized` | 4.246 ms | 3.889 ms | 4.019 ms | 2.929 ms | 1.434 ms | 0.34x | 0.37x | 0.36x | 0.49x |
| `string_search` | `idiomatic` | 4.694 ms | 5.947 ms | 4.106 ms | 3.419 ms | 3.257 ms | 0.69x | 0.55x | 0.79x | 0.95x |
| `string_search` | `optimized` | 5.073 ms | 5.721 ms | 2.563 ms | 8.287 ms | 1.118 ms | 0.22x | 0.20x | 0.44x | 0.13x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 900.72 us | 1.458 ms | 1.079 ms | 1.057 ms | 1.170 ms | 1.30x | 0.80x | 1.08x | 1.11x |
| `dijkstra` | `optimized` | 591.68 us | 575.03 us | 586.67 us | 603.68 us | 401.88 us | 0.68x | 0.70x | 0.69x | 0.67x |
| `kruskal_mst` | `idiomatic` | 2.804 ms | 1.184 ms | 2.912 ms | 1.400 ms | 1.761 ms | 0.63x | 1.49x | 0.60x | 1.26x |
| `kruskal_mst` | `optimized` | 385.21 us | 375.24 us | 379.03 us | 422.78 us | 454.23 us | 1.18x | 1.21x | 1.20x | 1.07x |
| `graph_scc_bfs` | `idiomatic` | 644.06 us | 863.52 us | 634.26 us | 573.89 us | 870.73 us | 1.35x | 1.01x | 1.37x | 1.52x |
| `graph_scc_bfs` | `optimized` | 365.46 us | 374.63 us | 375.42 us | 399.50 us | 420.34 us | 1.15x | 1.12x | 1.12x | 1.05x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 4.836 ms | 2.823 ms | 6.002 ms | 3.340 ms | 4.710 ms | 0.97x | 1.67x | 0.78x | 1.41x |
| `hashmap_u64` | `optimized` | 1.902 ms | 1.877 ms | 1.859 ms | 1.873 ms | 3.265 ms | 1.72x | 1.74x | 1.76x | 1.74x |
| `hashmap_str` | `idiomatic` | 684.77 us | 2.697 ms | 650.93 us | 419.39 us | 1.092 ms | 1.59x | 0.40x | 1.68x | 2.60x |
| `hashmap_str` | `optimized` | 252.93 us | 232.23 us | 231.38 us | 252.06 us | 239.04 us | 0.95x | 1.03x | 1.03x | 0.95x |
| `btree_ordered` | `stdlib` | 5.170 ms | 6.156 ms | 5.110 ms | 5.423 ms | 6.092 ms | 1.18x | 0.99x | 1.19x | 1.12x |
| `bitset_ops` | `idiomatic` | 4.044 ms | 3.149 ms | 4.154 ms | 4.071 ms | 4.845 ms | 1.20x | 1.54x | 1.17x | 1.19x |
| `bitset_ops` | `optimized` | 653.25 us | 3.130 ms | 723.92 us | 761.28 us | 9.97 us | 0.02x | 0.00x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 756.54 us | 1.309 ms | 3.713 ms | 1.133 ms | 1.440 ms | 1.90x | 1.10x | 0.39x | 1.27x |
| `fenwick_tree` | `stdlib` | 2.933 ms | 3.140 ms | 2.941 ms | 3.076 ms | 3.932 ms | 1.34x | 1.25x | 1.34x | 1.28x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 359.12 us | 717.59 us | 571.25 us | 332.24 us | 343.29 us | 0.96x | 0.48x | 0.60x | 1.03x |
| `lu_solve` | `optimized` | 386.51 us | 714.76 us | 268.79 us | 298.30 us | 417.83 us | 1.08x | 0.58x | 1.55x | 1.40x |
| `conv2d_blur` | `idiomatic` | 660.77 us | 615.46 us | 1.355 ms | 565.10 us | 567.03 us | 0.86x | 0.92x | 0.42x | 1.00x |
| `conv2d_blur` | `optimized` | 384.37 us | 615.98 us | 377.50 us | 396.83 us | 468.41 us | 1.22x | 0.76x | 1.24x | 1.18x |
| `prefix_hist` | `idiomatic` | 1.566 ms | 733.82 us | 863.44 us | 259.35 us | 265.43 us | 0.17x | 0.36x | 0.31x | 1.02x |
| `prefix_hist` | `optimized` | 181.26 us | 712.17 us | 225.33 us | 181.63 us | 202.06 us | 1.11x | 0.28x | 0.90x | 1.11x |
| `monte_carlo_pi` | `idiomatic` | 3.275 ms | 4.328 ms | 4.325 ms | 4.338 ms | 3.767 ms | 1.15x | 0.87x | 0.87x | 0.87x |
| `monte_carlo_pi` | `optimized` | 3.294 ms | 4.350 ms | 3.097 ms | 26.0 ns | 3.887 ms | 1.18x | 0.89x | 1.25x | 149485.81x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.604 ms | 2.598 ms | 2.604 ms | 2.603 ms | 2.612 ms | 1.00x | 1.01x | 1.00x | 1.00x |
| `crc32` | `optimized` | 463.38 us | 652.81 us | 461.50 us | 389.67 us | 567.47 us | 1.22x | 0.87x | 1.23x | 1.46x |
| `xxhash64` | `idiomatic` | 104.59 us | 663.18 us | 104.47 us | 93.24 us | 93.16 us | 0.89x | 0.14x | 0.89x | 1.00x |
| `xxhash64` | `optimized` | 93.51 us | 93.99 us | 94.16 us | 93.02 us | 93.67 us | 1.00x | 1.00x | 0.99x | 1.01x |
| `varint_codec` | `idiomatic` | 1.395 ms | 1.417 ms | 1.412 ms | 1.563 ms | 1.636 ms | 1.17x | 1.15x | 1.16x | 1.05x |
| `varint_codec` | `optimized` | 1.207 ms | 1.173 ms | 1.234 ms | 1.451 ms | 1.525 ms | 1.26x | 1.30x | 1.24x | 1.05x |
| `utf8_count` | `idiomatic` | 289.58 us | 260.65 us | 316.49 us | 290.53 us | 279.34 us | 0.96x | 1.07x | 0.88x | 0.96x |
| `utf8_count` | `optimized` | 291.72 us | 231.21 us | 133.51 us | 106.66 us | 191.04 us | 0.65x | 0.83x | 1.43x | 1.79x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 469.45 us | 655.05 us | 485.64 us | 527.52 us | 486.31 us | 1.04x | 0.74x | 1.00x | 0.92x |
| `knapsack_dp` | `optimized` | 381.77 us | 644.60 us | 157.83 us | 275.48 us | 267.55 us | 0.70x | 0.42x | 1.70x | 0.97x |
| `edit_distance` | `idiomatic` | 500.45 us | 492.19 us | 498.82 us | 485.89 us | 356.61 us | 0.71x | 0.72x | 0.71x | 0.73x |
| `edit_distance` | `optimized` | 17.73 us | 17.59 us | 18.07 us | 18.07 us | 19.46 us | 1.10x | 1.11x | 1.08x | 1.08x |
| `nqueens_bt` | `idiomatic` | 39.383 ms | 37.664 ms | 39.270 ms | 39.085 ms | 50.813 ms | 1.29x | 1.35x | 1.29x | 1.30x |
| `nqueens_bt` | `optimized` | 2.600 ms | 2.592 ms | 2.605 ms | 20.0 ns | 2.926 ms | 1.13x | 1.13x | 1.12x | 146322.90x |
| `astar_grid` | `idiomatic` | 1.986 ms | 1.974 ms | 2.187 ms | 1.934 ms | 2.060 ms | 1.04x | 1.04x | 0.94x | 1.07x |
| `astar_grid` | `optimized` | 1.204 ms | 1.192 ms | 1.210 ms | 1.307 ms | 820.15 us | 0.68x | 0.69x | 0.68x | 0.63x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.060 ms | 3.118 ms | 3.022 ms | 3.133 ms | 3.319 ms | 1.08x | 1.06x | 1.10x | 1.06x |
| `huffman_codec` | `optimized` | 644.86 us | 639.16 us | 646.72 us | 656.67 us | 598.11 us | 0.93x | 0.94x | 0.92x | 0.91x |
| `hex_codec` | `idiomatic` | 2.389 ms | 4.387 ms | 4.536 ms | 847.52 us | 3.069 ms | 1.28x | 0.70x | 0.68x | 3.62x |
| `hex_codec` | `optimized` | 651.77 us | 720.13 us | 733.98 us | 597.47 us | 509.74 us | 0.78x | 0.71x | 0.69x | 0.85x |
| `glob_match` | `idiomatic` | 119.854 ms | 130.855 ms | 126.484 ms | 178.035 ms | 118.657 ms | 0.99x | 0.91x | 0.94x | 0.67x |
| `glob_match` | `optimized` | 1.771 ms | 1.856 ms | 1.775 ms | 2.174 ms | 568.81 us | 0.32x | 0.31x | 0.32x | 0.26x |
| `ip_cidr_match` | `idiomatic` | 4.157 ms | 3.692 ms | 4.156 ms | 6.688 ms | 3.907 ms | 0.94x | 1.06x | 0.94x | 0.58x |
| `ip_cidr_match` | `optimized` | 383.66 us | 407.45 us | 390.88 us | 389.89 us | 376.36 us | 0.98x | 0.92x | 0.96x | 0.97x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 4.067 ms | 2.252 ms | 4.118 ms | 2.489 ms | 2.734 ms | 0.67x | 1.21x | 0.66x | 1.10x |
| `convex_hull` | `optimized` | 374.36 us | 375.94 us | 372.82 us | 365.50 us | 291.75 us | 0.78x | 0.78x | 0.78x | 0.80x |
| `aabb_broadphase` | `idiomatic` | 3.023 ms | 3.214 ms | 2.920 ms | 3.023 ms | 936.89 us | 0.31x | 0.29x | 0.32x | 0.31x |
| `aabb_broadphase` | `optimized` | 34.50 us | 37.01 us | 38.46 us | 33.73 us | 57.80 us | 1.68x | 1.56x | 1.50x | 1.71x |
| `kdtree_nn` | `idiomatic` | 39.377 ms | 42.090 ms | 38.660 ms | 40.796 ms | 54.896 ms | 1.39x | 1.30x | 1.42x | 1.35x |
| `kdtree_nn` | `optimized` | 2.001 ms | 1.979 ms | 1.927 ms | 2.114 ms | 1.184 ms | 0.59x | 0.60x | 0.61x | 0.56x |
| `triangle_raster` | `idiomatic` | 2.885 ms | 2.695 ms | 2.837 ms | 2.635 ms | 1.414 ms | 0.49x | 0.52x | 0.50x | 0.54x |
| `triangle_raster` | `optimized` | 3.125 ms | 2.683 ms | 1.172 ms | 1.920 ms | 1.351 ms | 0.43x | 0.50x | 1.15x | 0.70x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 2.857 ms | 2.863 ms | 2.853 ms | 2.856 ms | 2.086 ms | 0.73x | 0.73x | 0.73x | 0.73x |
| `bigint_mul` | `optimized` | 875.69 us | 870.12 us | 879.89 us | 923.98 us | 1.161 ms | 1.33x | 1.33x | 1.32x | 1.26x |
| `game_of_life` | `idiomatic` | 20.930 ms | 37.424 ms | 25.679 ms | 14.072 ms | 26.044 ms | 1.24x | 0.70x | 1.01x | 1.85x |
| `game_of_life` | `optimized` | 465.91 us | 525.48 us | 469.26 us | 496.79 us | 502.49 us | 1.08x | 0.96x | 1.07x | 1.01x |
| `sparse_spmv` | `idiomatic` | 5.583 ms | 5.963 ms | 5.819 ms | 5.973 ms | 6.320 ms | 1.13x | 1.06x | 1.09x | 1.06x |
| `sparse_spmv` | `optimized` | 2.100 ms | 5.913 ms | 1.877 ms | 2.212 ms | 386.74 us | 0.18x | 0.07x | 0.21x | 0.17x |
| `bloom_filter` | `idiomatic` | 1.500 ms | 1.442 ms | 1.428 ms | 1.430 ms | 2.215 ms | 1.48x | 1.54x | 1.55x | 1.55x |
| `bloom_filter` | `optimized` | 910.23 us | 889.70 us | 897.54 us | 829.77 us | 1.643 ms | 1.80x | 1.85x | 1.83x | 1.98x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew).
