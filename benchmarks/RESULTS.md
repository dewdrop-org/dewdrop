# Dewdrop vs C vs Rust vs Zig vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 1.2872× | 20 |
| Rust | 99 | 1.2415× | 17 |
| Zig | 99 | 1.1741× | 21 |
| Upstream Goose | 99 | 0.9889× | 37 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.04x | 1.10x | 1.30x | 1.29x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.05x | 1.19x | 1.09x | 1.19x |
| Best-Case Optimized | 48 | 1.00x | 1.02x | 1.01x | 1.57x | 1.40x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.05x | 1.02x | 1.94x | 0.82x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.99x | 1.10x | 1.41x | 1.36x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.08x | 0.96x | 1.16x | 1.29x |
| Sorting & Substring Search | 8 | 1.00x | 0.69x | 0.96x | 1.06x | 0.90x |
| Graph Algorithms | 6 | 1.00x | 1.00x | 1.20x | 1.17x | 1.55x |
| Standard Library & Data Structures | 9 | 1.00x | 1.07x | 1.32x | 1.14x | 1.32x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.15x | 1.57x | 1.56x | 1.07x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.02x | 1.45x | 1.50x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.03x | 1.08x | 1.21x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.08x | 1.02x | 1.09x | 1.56x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.04x | 1.13x | 1.17x | 1.46x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.12x | 1.02x | 1.56x | 2.07x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 400 ms / 40.6 KiB | 1960 ms / 1998.8 KiB | 695 ms / 1219.1 KiB | 502 ms / 106.9 KiB | 570 ms / 326.0 KiB |
| `02_int_crypto` | 473 ms / 32.6 KiB | 1883 ms / 1972.0 KiB | 665 ms / 1191.0 KiB | 472 ms / 94.7 KiB | 566 ms / 308.2 KiB |
| `03_parsing_codecs` | 420 ms / 37.1 KiB | 1928 ms / 1990.9 KiB | 1299 ms / 1425.0 KiB | 586 ms / 94.9 KiB | 572 ms / 322.4 KiB |
| `04_sorting_search` | 367 ms / 29.0 KiB | 1887 ms / 1983.5 KiB | 878 ms / 1215.0 KiB | 452 ms / 91.2 KiB | 649 ms / 462.2 KiB |
| `05_graphs` | 216 ms / 32.7 KiB | 1746 ms / 1969.5 KiB | 706 ms / 1231.3 KiB | 523 ms / 90.4 KiB | 629 ms / 389.3 KiB |
| `06_stdlib_collections` | 435 ms / 33.1 KiB | 2090 ms / 2002.4 KiB | 937 ms / 1268.0 KiB | 594 ms / 98.9 KiB | 557 ms / 298.2 KiB |
| `07_numerical_linalg` | 381 ms / 33.0 KiB | 1837 ms / 1977.3 KiB | 602 ms / 1168.7 KiB | 366 ms / 86.8 KiB | 561 ms / 304.2 KiB |
| `08_codecs_hashing` | 334 ms / 28.5 KiB | 1782 ms / 1972.8 KiB | 540 ms / 1136.4 KiB | 341 ms / 86.5 KiB | 562 ms / 298.7 KiB |
| `09_dp_search` | 362 ms / 32.9 KiB | 1797 ms / 1978.2 KiB | 604 ms / 1157.4 KiB | 362 ms / 86.6 KiB | 560 ms / 301.0 KiB |
| `10_text_encoding` | 287 ms / 37.8 KiB | 1887 ms / 1984.1 KiB | 770 ms / 1194.4 KiB | 566 ms / 107.3 KiB | 574 ms / 323.7 KiB |
| `11_geometry_spatial` | 397 ms / 37.5 KiB | 1862 ms / 1987.1 KiB | 9385 ms / 4138.6 KiB | 617 ms / 98.9 KiB | 625 ms / 402.7 KiB |
| `12_math_sim` | 472 ms / 37.3 KiB | 1904 ms / 1980.8 KiB | 708 ms / 1187.2 KiB | 375 ms / 90.6 KiB | 566 ms / 302.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.530 ms | 1.915 ms | 1.375 ms | 2.323 ms | 2.243 ms | 1.47x | 1.17x | 1.63x | 0.97x |
| `nbody` | `optimized` | 1.007 ms | 1.002 ms | 1.026 ms | 2.175 ms | 1.232 ms | 1.22x | 1.23x | 1.20x | 0.57x |
| `mandelbrot` | `idiomatic` | 7.711 ms | 9.045 ms | 9.068 ms | 8.795 ms | 1.358 ms | 0.18x | 0.15x | 0.15x | 0.15x |
| `mandelbrot` | `optimized` | 290.06 us | 315.61 us | 343.19 us | 956.02 us | 375.99 us | 1.30x | 1.19x | 1.10x | 0.39x |
| `matmul` | `idiomatic` | 1.450 ms | 1.440 ms | 1.451 ms | 1.950 ms | 207.54 us | 0.14x | 0.14x | 0.14x | 0.11x |
| `matmul` | `optimized` | 73.14 us | 71.59 us | 65.75 us | 276.95 us | 85.44 us | 1.17x | 1.19x | 1.30x | 0.31x |
| `spectral_norm` | `idiomatic` | 5.968 ms | 6.085 ms | 6.180 ms | 6.730 ms | 6.033 ms | 1.01x | 0.99x | 0.98x | 0.90x |
| `spectral_norm` | `optimized` | 1.462 ms | 1.462 ms | 1.462 ms | 3.986 ms | 1.527 ms | 1.04x | 1.04x | 1.04x | 0.38x |
| `raytrace_spheres` | `idiomatic` | 457.48 us | 500.28 us | 507.68 us | 708.64 us | 532.96 us | 1.16x | 1.07x | 1.05x | 0.75x |
| `raytrace_spheres` | `optimized` | 133.45 us | 125.48 us | 122.29 us | 331.36 us | 218.68 us | 1.64x | 1.74x | 1.79x | 0.66x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 673.72 us | 724.29 us | 1.569 ms | 1.022 ms | 2.106 ms | 3.13x | 2.91x | 1.34x | 2.06x |
| `sieve` | `optimized` | 134.57 us | 130.88 us | 132.85 us | 256.66 us | 202.39 us | 1.50x | 1.55x | 1.52x | 0.79x |
| `sha256` | `idiomatic` | 713.71 us | 695.85 us | 674.50 us | 646.93 us | 877.67 us | 1.23x | 1.26x | 1.30x | 1.36x |
| `sha256` | `optimized` | 634.79 us | 620.08 us | 573.44 us | 622.30 us | 798.64 us | 1.26x | 1.29x | 1.39x | 1.28x |
| `chacha20` | `idiomatic` | 1.229 ms | 1.181 ms | 1.148 ms | 1.481 ms | 1.791 ms | 1.46x | 1.52x | 1.56x | 1.21x |
| `chacha20` | `optimized` | 251.89 us | 243.66 us | 242.09 us | 520.49 us | 254.37 us | 1.01x | 1.04x | 1.05x | 0.49x |
| `fft` | `idiomatic` | 123.78 us | 128.49 us | 131.91 us | 140.29 us | 101.00 us | 0.82x | 0.79x | 0.77x | 0.72x |
| `fft` | `optimized` | 51.87 us | 49.32 us | 58.31 us | 111.33 us | 67.88 us | 1.31x | 1.38x | 1.16x | 0.61x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 113.45 us | 84.43 us | 62.16 us | 73.47 us | 81.46 us | 0.72x | 0.96x | 1.31x | 1.11x |
| `json_parse` | `optimized` | 52.80 us | 50.94 us | 49.49 us | 60.01 us | 72.72 us | 1.38x | 1.43x | 1.47x | 1.21x |
| `csv_parse` | `idiomatic` | 423.75 us | 520.03 us | 428.37 us | 422.39 us | 455.51 us | 1.07x | 0.88x | 1.06x | 1.08x |
| `csv_parse` | `optimized` | 211.67 us | 206.38 us | 257.13 us | 382.18 us | 302.72 us | 1.43x | 1.47x | 1.18x | 0.79x |
| `base64` | `idiomatic` | 212.97 us | 266.70 us | 208.33 us | 238.78 us | 288.62 us | 1.36x | 1.08x | 1.39x | 1.21x |
| `base64` | `optimized` | 189.92 us | 191.06 us | 186.09 us | 176.13 us | 200.52 us | 1.06x | 1.05x | 1.08x | 1.14x |
| `lz_compress` | `idiomatic` | 181.63 us | 244.19 us | 187.53 us | 257.47 us | 285.21 us | 1.57x | 1.17x | 1.52x | 1.11x |
| `lz_compress` | `optimized` | 164.32 us | 162.81 us | 158.99 us | 211.59 us | 191.00 us | 1.16x | 1.17x | 1.20x | 0.90x |
| `expr_eval` | `idiomatic` | 238.18 us | 280.45 us | 233.96 us | 327.01 us | 388.80 us | 1.63x | 1.39x | 1.66x | 1.19x |
| `expr_eval` | `optimized` | 188.13 us | 229.00 us | 209.91 us | 248.46 us | 366.33 us | 1.95x | 1.60x | 1.75x | 1.47x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.689 ms | 921.12 us | 3.755 ms | 1.325 ms | 963.20 us | 0.26x | 1.05x | 0.26x | 0.73x |
| `sort_u64` | `optimized` | 469.94 us | 483.65 us | 482.91 us | 548.87 us | 466.37 us | 0.99x | 0.96x | 0.97x | 0.85x |
| `sort_u32` | `idiomatic` | 3.680 ms | 915.12 us | 3.527 ms | 1.316 ms | 943.68 us | 0.26x | 1.03x | 0.27x | 0.72x |
| `sort_u32` | `optimized` | 291.20 us | 293.00 us | 304.73 us | 358.63 us | 469.50 us | 1.61x | 1.60x | 1.54x | 1.31x |
| `binary_search` | `idiomatic` | 6.188 ms | 6.313 ms | 6.462 ms | 6.004 ms | 6.905 ms | 1.12x | 1.09x | 1.07x | 1.15x |
| `binary_search` | `optimized` | 1.787 ms | 1.850 ms | 1.801 ms | 1.952 ms | 2.406 ms | 1.35x | 1.30x | 1.34x | 1.23x |
| `string_search` | `idiomatic` | 4.454 ms | 3.061 ms | 2.645 ms | 3.894 ms | 5.177 ms | 1.16x | 1.69x | 1.96x | 1.33x |
| `string_search` | `optimized` | 227.23 us | 254.89 us | 252.10 us | 2.193 ms | 514.21 us | 2.26x | 2.02x | 2.04x | 0.23x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 476.90 us | 685.55 us | 824.06 us | 813.61 us | 1.072 ms | 2.25x | 1.56x | 1.30x | 1.32x |
| `dijkstra` | `optimized` | 361.14 us | 350.54 us | 352.68 us | 384.52 us | 471.80 us | 1.31x | 1.35x | 1.34x | 1.23x |
| `kruskal_mst` | `idiomatic` | 2.305 ms | 671.73 us | 2.341 ms | 926.34 us | 819.88 us | 0.36x | 1.22x | 0.35x | 0.89x |
| `kruskal_mst` | `optimized` | 197.74 us | 191.84 us | 196.51 us | 214.44 us | 264.49 us | 1.34x | 1.38x | 1.35x | 1.23x |
| `graph_scc_bfs` | `idiomatic` | 251.32 us | 364.03 us | 457.86 us | 382.98 us | 812.27 us | 3.23x | 2.23x | 1.77x | 2.12x |
| `graph_scc_bfs` | `optimized` | 102.33 us | 177.66 us | 96.44 us | 218.26 us | 312.21 us | 3.05x | 1.76x | 3.24x | 1.43x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.205 ms | 1.869 ms | 4.363 ms | 2.268 ms | 3.008 ms | 0.94x | 1.61x | 0.69x | 1.33x |
| `hashmap_u64` | `optimized` | 993.59 us | 1.044 ms | 989.72 us | 1.087 ms | 1.252 ms | 1.26x | 1.20x | 1.27x | 1.15x |
| `hashmap_str` | `idiomatic` | 372.90 us | 1.760 ms | 320.67 us | 305.89 us | 682.37 us | 1.83x | 0.39x | 2.13x | 2.23x |
| `hashmap_str` | `optimized` | 162.01 us | 153.43 us | 145.91 us | 235.44 us | 159.02 us | 0.98x | 1.04x | 1.09x | 0.68x |
| `btree_ordered` | `stdlib` | 4.151 ms | 3.522 ms | 4.245 ms | 4.000 ms | 3.745 ms | 0.90x | 1.06x | 0.88x | 0.94x |
| `bitset_ops` | `idiomatic` | 737.96 us | 728.10 us | 2.078 ms | 2.846 ms | 2.873 ms | 3.89x | 3.95x | 1.38x | 1.01x |
| `bitset_ops` | `optimized` | 561.20 us | 555.75 us | 548.47 us | 447.11 us | 548.72 us | 0.98x | 0.99x | 1.00x | 1.23x |
| `lru_cache` | `stdlib` | 597.98 us | 697.14 us | 2.570 ms | 883.02 us | 1.414 ms | 2.36x | 2.03x | 0.55x | 1.60x |
| `fenwick_tree` | `stdlib` | 3.571 ms | 2.458 ms | 3.488 ms | 2.798 ms | 2.544 ms | 0.71x | 1.03x | 0.73x | 0.91x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 105.59 us | 355.97 us | 233.32 us | 206.10 us | 95.01 us | 0.90x | 0.27x | 0.41x | 0.46x |
| `lu_solve` | `optimized` | 85.82 us | 80.73 us | 69.99 us | 184.81 us | 95.90 us | 1.12x | 1.19x | 1.37x | 0.52x |
| `conv2d_blur` | `idiomatic` | 252.36 us | 255.01 us | 865.01 us | 571.53 us | 222.48 us | 0.88x | 0.87x | 0.26x | 0.39x |
| `conv2d_blur` | `optimized` | 109.61 us | 106.91 us | 111.51 us | 186.03 us | 112.73 us | 1.03x | 1.05x | 1.01x | 0.61x |
| `prefix_hist` | `idiomatic` | 120.88 us | 137.41 us | 730.92 us | 142.94 us | 230.49 us | 1.91x | 1.68x | 0.32x | 1.61x |
| `prefix_hist` | `optimized` | 94.63 us | 94.57 us | 107.23 us | 92.06 us | 116.87 us | 1.24x | 1.24x | 1.09x | 1.27x |
| `monte_carlo_pi` | `idiomatic` | 3.669 ms | 3.054 ms | 3.123 ms | 3.828 ms | 3.865 ms | 1.05x | 1.27x | 1.24x | 1.01x |
| `monte_carlo_pi` | `optimized` | 1.290 ms | 1.296 ms | 1.304 ms | 2.356 ms | 1.016 ms | 0.79x | 0.78x | 0.78x | 0.43x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.687 ms | 1.688 ms | 1.689 ms | 1.695 ms | 1.706 ms | 1.01x | 1.01x | 1.01x | 1.01x |
| `crc32` | `optimized` | 309.34 us | 474.95 us | 302.27 us | 284.10 us | 347.67 us | 1.12x | 0.73x | 1.15x | 1.22x |
| `xxhash64` | `idiomatic` | 54.94 us | 227.18 us | 54.84 us | 191.51 us | 278.35 us | 5.07x | 1.23x | 5.08x | 1.45x |
| `xxhash64` | `optimized` | 54.78 us | 55.29 us | 55.06 us | 181.53 us | 54.95 us | 1.00x | 0.99x | 1.00x | 0.30x |
| `varint_codec` | `idiomatic` | 1.051 ms | 1.187 ms | 1.086 ms | 1.187 ms | 1.589 ms | 1.51x | 1.34x | 1.46x | 1.34x |
| `varint_codec` | `optimized` | 818.26 us | 831.40 us | 832.02 us | 759.38 us | 861.94 us | 1.05x | 1.04x | 1.04x | 1.14x |
| `utf8_count` | `idiomatic` | 154.60 us | 180.00 us | 175.23 us | 125.07 us | 305.83 us | 1.98x | 1.70x | 1.75x | 2.45x |
| `utf8_count` | `optimized` | 22.47 us | 21.90 us | 22.50 us | 48.97 us | 31.47 us | 1.40x | 1.44x | 1.40x | 0.64x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 273.87 us | 292.18 us | 305.12 us | 267.79 us | 377.86 us | 1.38x | 1.29x | 1.24x | 1.41x |
| `knapsack_dp` | `optimized` | 40.12 us | 40.67 us | 39.81 us | 147.18 us | 63.41 us | 1.58x | 1.56x | 1.59x | 0.43x |
| `edit_distance` | `idiomatic` | 530.22 us | 527.84 us | 504.72 us | 279.28 us | 345.76 us | 0.65x | 0.66x | 0.69x | 1.24x |
| `edit_distance` | `optimized` | 11.69 us | 11.43 us | 11.89 us | 11.71 us | 13.69 us | 1.17x | 1.20x | 1.15x | 1.17x |
| `nqueens_bt` | `idiomatic` | 25.232 ms | 27.384 ms | 26.906 ms | 26.323 ms | 30.229 ms | 1.20x | 1.10x | 1.12x | 1.15x |
| `nqueens_bt` | `optimized` | 1.667 ms | 1.658 ms | 1.844 ms | 1.613 ms | 2.746 ms | 1.65x | 1.66x | 1.49x | 1.70x |
| `astar_grid` | `idiomatic` | 1.438 ms | 1.029 ms | 1.598 ms | 1.338 ms | 1.379 ms | 0.96x | 1.34x | 0.86x | 1.03x |
| `astar_grid` | `optimized` | 872.01 us | 839.74 us | 812.97 us | 888.61 us | 1.256 ms | 1.44x | 1.50x | 1.55x | 1.41x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.264 ms | 2.378 ms | 2.235 ms | 2.335 ms | 2.798 ms | 1.24x | 1.18x | 1.25x | 1.20x |
| `huffman_codec` | `optimized` | 399.74 us | 413.06 us | 400.95 us | 434.50 us | 394.27 us | 0.99x | 0.95x | 0.98x | 0.91x |
| `hex_codec` | `idiomatic` | 3.321 ms | 3.689 ms | 3.410 ms | 2.973 ms | 4.223 ms | 1.27x | 1.14x | 1.24x | 1.42x |
| `hex_codec` | `optimized` | 387.89 us | 403.57 us | 445.50 us | 424.68 us | 655.59 us | 1.69x | 1.62x | 1.47x | 1.54x |
| `glob_match` | `idiomatic` | 79.818 ms | 92.540 ms | 67.369 ms | 83.251 ms | 114.966 ms | 1.44x | 1.24x | 1.71x | 1.38x |
| `glob_match` | `optimized` | 1.454 ms | 1.234 ms | 1.335 ms | 1.232 ms | 1.980 ms | 1.36x | 1.60x | 1.48x | 1.61x |
| `ip_cidr_match` | `idiomatic` | 3.053 ms | 3.280 ms | 3.286 ms | 4.701 ms | 5.895 ms | 1.93x | 1.80x | 1.79x | 1.25x |
| `ip_cidr_match` | `optimized` | 79.33 us | 108.13 us | 94.11 us | 104.19 us | 276.53 us | 3.49x | 2.56x | 2.94x | 2.65x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.186 ms | 1.459 ms | 3.320 ms | 1.711 ms | 1.660 ms | 0.52x | 1.14x | 0.50x | 0.97x |
| `convex_hull` | `optimized` | 205.24 us | 208.76 us | 239.06 us | 228.10 us | 343.77 us | 1.67x | 1.65x | 1.44x | 1.51x |
| `aabb_broadphase` | `idiomatic` | 1.518 ms | 2.237 ms | 1.791 ms | 1.830 ms | 1.881 ms | 1.24x | 0.84x | 1.05x | 1.03x |
| `aabb_broadphase` | `optimized` | 17.46 us | 20.24 us | 19.61 us | 21.13 us | 24.87 us | 1.42x | 1.23x | 1.27x | 1.18x |
| `kdtree_nn` | `idiomatic` | 29.201 ms | 33.763 ms | 29.295 ms | 28.950 ms | 42.819 ms | 1.47x | 1.27x | 1.46x | 1.48x |
| `kdtree_nn` | `optimized` | 1.514 ms | 1.414 ms | 1.544 ms | 1.453 ms | 1.718 ms | 1.13x | 1.21x | 1.11x | 1.18x |
| `triangle_raster` | `idiomatic` | 1.006 ms | 1.713 ms | 1.710 ms | 1.591 ms | 5.285 ms | 5.26x | 3.08x | 3.09x | 3.32x |
| `triangle_raster` | `optimized` | 325.65 us | 315.20 us | 312.16 us | 859.33 us | 501.50 us | 1.54x | 1.59x | 1.61x | 0.58x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.005 ms | 1.069 ms | 1.010 ms | 1.086 ms | 1.768 ms | 1.76x | 1.65x | 1.75x | 1.63x |
| `bigint_mul` | `optimized` | 353.90 us | 352.87 us | 315.37 us | 518.88 us | 1.075 ms | 3.04x | 3.05x | 3.41x | 2.07x |
| `game_of_life` | `idiomatic` | 13.358 ms | 25.881 ms | 17.475 ms | 13.480 ms | 26.572 ms | 1.99x | 1.03x | 1.52x | 1.97x |
| `game_of_life` | `optimized` | 98.44 us | 93.79 us | 94.95 us | 437.89 us | 492.75 us | 5.01x | 5.25x | 5.19x | 1.13x |
| `sparse_spmv` | `idiomatic` | 1.689 ms | 2.831 ms | 1.906 ms | 3.631 ms | 3.503 ms | 2.07x | 1.24x | 1.84x | 0.96x |
| `sparse_spmv` | `optimized` | 554.27 us | 559.92 us | 554.88 us | 1.220 ms | 880.13 us | 1.59x | 1.57x | 1.59x | 0.72x |
| `bloom_filter` | `idiomatic` | 1.314 ms | 1.207 ms | 1.206 ms | 1.326 ms | 2.041 ms | 1.55x | 1.69x | 1.69x | 1.54x |
| `bloom_filter` | `optimized` | 687.88 us | 560.81 us | 675.88 us | 719.26 us | 856.69 us | 1.25x | 1.53x | 1.27x | 1.19x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
