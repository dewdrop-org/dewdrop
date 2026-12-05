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
| Clang C | 99 | 0.9077× | 40 |
| Rust | 99 | 0.8643× | 38 |
| Zig | 99 | 0.8275× | 38 |
| Upstream Goose | 99 | 0.6968× | 57 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.05x | 1.10x | 1.30x | 0.91x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.08x | 1.19x | 1.09x | 0.74x |
| Best-Case Optimized | 48 | 1.00x | 1.02x | 1.01x | 1.57x | 1.13x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.05x | 1.04x | 1.90x | 0.86x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.20x | 1.10x | 1.41x | 1.07x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.05x | 0.97x | 1.17x | 1.27x |
| Sorting & Substring Search | 8 | 1.00x | 0.71x | 0.95x | 1.09x | 0.69x |
| Graph Algorithms | 6 | 1.00x | 0.91x | 1.21x | 1.19x | 1.38x |
| Standard Library & Data Structures | 9 | 1.00x | 1.07x | 1.35x | 1.15x | 0.97x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.52x | 1.54x | 0.87x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.34x | 1.02x | 1.44x | 0.83x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.04x | 1.07x | 0.89x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.08x | 1.01x | 1.09x | 1.04x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.11x | 1.15x | 0.73x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.14x | 1.03x | 1.59x | 0.61x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 396 ms / 40.6 KiB | 2097 ms / 1998.7 KiB | 709 ms / 1219.0 KiB | 514 ms / 106.9 KiB | 653 ms / 328.7 KiB |
| `02_int_crypto` | 471 ms / 32.6 KiB | 1943 ms / 1971.9 KiB | 680 ms / 1191.0 KiB | 483 ms / 94.7 KiB | 565 ms / 315.5 KiB |
| `03_parsing_codecs` | 415 ms / 37.1 KiB | 1940 ms / 1990.8 KiB | 1299 ms / 1424.9 KiB | 593 ms / 94.9 KiB | 589 ms / 325.2 KiB |
| `04_sorting_search` | 369 ms / 29.0 KiB | 1872 ms / 1983.4 KiB | 864 ms / 1214.9 KiB | 451 ms / 91.2 KiB | 694 ms / 448.7 KiB |
| `05_graphs` | 216 ms / 32.7 KiB | 1736 ms / 1969.4 KiB | 708 ms / 1231.2 KiB | 533 ms / 90.4 KiB | 660 ms / 383.7 KiB |
| `06_stdlib_collections` | 427 ms / 33.1 KiB | 2080 ms / 2002.4 KiB | 945 ms / 1268.0 KiB | 586 ms / 98.9 KiB | 561 ms / 303.0 KiB |
| `07_numerical_linalg` | 382 ms / 33.0 KiB | 1831 ms / 1977.2 KiB | 601 ms / 1168.6 KiB | 363 ms / 86.8 KiB | 562 ms / 310.0 KiB |
| `08_codecs_hashing` | 330 ms / 28.5 KiB | 1784 ms / 1972.7 KiB | 544 ms / 1136.3 KiB | 355 ms / 86.5 KiB | 564 ms / 302.2 KiB |
| `09_dp_search` | 365 ms / 32.9 KiB | 1802 ms / 1978.1 KiB | 606 ms / 1157.4 KiB | 359 ms / 86.6 KiB | 572 ms / 304.9 KiB |
| `10_text_encoding` | 291 ms / 37.8 KiB | 1886 ms / 1984.0 KiB | 768 ms / 1194.3 KiB | 589 ms / 107.3 KiB | 605 ms / 329.4 KiB |
| `11_geometry_spatial` | 398 ms / 37.5 KiB | 1908 ms / 1987.0 KiB | 9953 ms / 4138.5 KiB | 612 ms / 98.9 KiB | 670 ms / 401.8 KiB |
| `12_math_sim` | 479 ms / 37.3 KiB | 1913 ms / 1980.7 KiB | 711 ms / 1187.2 KiB | 376 ms / 90.6 KiB | 563 ms / 312.7 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.529 ms | 1.884 ms | 1.395 ms | 2.339 ms | 1.068 ms | 0.70x | 0.57x | 0.77x | 0.46x |
| `nbody` | `optimized` | 993.74 us | 1.005 ms | 1.054 ms | 2.183 ms | 1.231 ms | 1.24x | 1.22x | 1.17x | 0.56x |
| `mandelbrot` | `idiomatic` | 7.732 ms | 9.141 ms | 9.308 ms | 8.642 ms | 1.352 ms | 0.17x | 0.15x | 0.15x | 0.16x |
| `mandelbrot` | `optimized` | 290.15 us | 315.76 us | 353.02 us | 958.55 us | 375.69 us | 1.29x | 1.19x | 1.06x | 0.39x |
| `matmul` | `idiomatic` | 1.455 ms | 1.434 ms | 1.485 ms | 1.514 ms | 247.76 us | 0.17x | 0.17x | 0.17x | 0.16x |
| `matmul` | `optimized` | 73.43 us | 71.84 us | 68.32 us | 270.22 us | 110.14 us | 1.50x | 1.53x | 1.61x | 0.41x |
| `spectral_norm` | `idiomatic` | 5.979 ms | 6.098 ms | 6.366 ms | 6.562 ms | 6.818 ms | 1.14x | 1.12x | 1.07x | 1.04x |
| `spectral_norm` | `optimized` | 1.463 ms | 1.477 ms | 1.504 ms | 3.164 ms | 1.642 ms | 1.12x | 1.11x | 1.09x | 0.52x |
| `raytrace_spheres` | `idiomatic` | 459.37 us | 513.05 us | 513.14 us | 616.66 us | 847.77 us | 1.85x | 1.65x | 1.65x | 1.37x |
| `raytrace_spheres` | `optimized` | 133.55 us | 127.48 us | 123.09 us | 537.19 us | 244.65 us | 1.83x | 1.92x | 1.99x | 0.46x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 673.33 us | 1.158 ms | 1.536 ms | 1.025 ms | 520.07 us | 0.77x | 0.45x | 0.34x | 0.51x |
| `sieve` | `optimized` | 132.63 us | 211.94 us | 132.77 us | 255.97 us | 159.54 us | 1.20x | 0.75x | 1.20x | 0.62x |
| `sha256` | `idiomatic` | 696.00 us | 1.214 ms | 675.03 us | 643.92 us | 824.15 us | 1.18x | 0.68x | 1.22x | 1.28x |
| `sha256` | `optimized` | 613.33 us | 627.86 us | 574.39 us | 622.26 us | 734.44 us | 1.20x | 1.17x | 1.28x | 1.18x |
| `chacha20` | `idiomatic` | 1.202 ms | 1.181 ms | 1.147 ms | 1.490 ms | 1.316 ms | 1.09x | 1.11x | 1.15x | 0.88x |
| `chacha20` | `optimized` | 244.82 us | 243.54 us | 242.17 us | 520.53 us | 253.14 us | 1.03x | 1.04x | 1.05x | 0.49x |
| `fft` | `idiomatic` | 125.30 us | 127.69 us | 131.52 us | 135.62 us | 109.42 us | 0.87x | 0.86x | 0.83x | 0.81x |
| `fft` | `optimized` | 54.35 us | 48.68 us | 57.83 us | 106.30 us | 72.18 us | 1.33x | 1.48x | 1.25x | 0.68x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 114.15 us | 57.75 us | 62.01 us | 73.14 us | 79.84 us | 0.70x | 1.38x | 1.29x | 1.09x |
| `json_parse` | `optimized` | 52.69 us | 50.64 us | 49.72 us | 58.89 us | 65.71 us | 1.25x | 1.30x | 1.32x | 1.12x |
| `csv_parse` | `idiomatic` | 383.98 us | 581.21 us | 428.82 us | 422.04 us | 490.61 us | 1.28x | 0.84x | 1.14x | 1.16x |
| `csv_parse` | `optimized` | 210.90 us | 206.50 us | 256.61 us | 379.11 us | 293.32 us | 1.39x | 1.42x | 1.14x | 0.77x |
| `base64` | `idiomatic` | 212.97 us | 266.24 us | 208.30 us | 238.12 us | 286.34 us | 1.34x | 1.08x | 1.37x | 1.20x |
| `base64` | `optimized` | 190.44 us | 190.98 us | 185.68 us | 175.76 us | 191.13 us | 1.00x | 1.00x | 1.03x | 1.09x |
| `lz_compress` | `idiomatic` | 182.53 us | 249.82 us | 189.21 us | 257.73 us | 264.26 us | 1.45x | 1.06x | 1.40x | 1.03x |
| `lz_compress` | `optimized` | 163.46 us | 159.72 us | 158.94 us | 208.31 us | 197.77 us | 1.21x | 1.24x | 1.24x | 0.95x |
| `expr_eval` | `idiomatic` | 236.57 us | 233.70 us | 233.03 us | 327.38 us | 434.17 us | 1.84x | 1.86x | 1.86x | 1.33x |
| `expr_eval` | `optimized` | 188.12 us | 256.65 us | 201.45 us | 244.00 us | 315.48 us | 1.68x | 1.23x | 1.57x | 1.29x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.689 ms | 922.17 us | 3.724 ms | 1.325 ms | 924.07 us | 0.25x | 1.00x | 0.25x | 0.70x |
| `sort_u64` | `optimized` | 463.20 us | 476.50 us | 462.42 us | 549.32 us | 451.71 us | 0.98x | 0.95x | 0.98x | 0.82x |
| `sort_u32` | `idiomatic` | 3.676 ms | 913.62 us | 3.397 ms | 1.311 ms | 905.40 us | 0.25x | 0.99x | 0.27x | 0.69x |
| `sort_u32` | `optimized` | 299.74 us | 296.61 us | 291.01 us | 365.35 us | 395.86 us | 1.32x | 1.33x | 1.36x | 1.08x |
| `binary_search` | `idiomatic` | 5.905 ms | 6.154 ms | 6.344 ms | 6.320 ms | 6.785 ms | 1.15x | 1.10x | 1.07x | 1.07x |
| `binary_search` | `optimized` | 1.600 ms | 1.754 ms | 1.767 ms | 1.955 ms | 1.801 ms | 1.13x | 1.03x | 1.02x | 0.92x |
| `string_search` | `idiomatic` | 4.451 ms | 3.844 ms | 2.556 ms | 3.896 ms | 1.898 ms | 0.43x | 0.49x | 0.74x | 0.49x |
| `string_search` | `optimized` | 236.52 us | 255.10 us | 245.68 us | 2.194 ms | 275.14 us | 1.16x | 1.08x | 1.12x | 0.13x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 472.22 us | 702.65 us | 823.48 us | 812.78 us | 986.63 us | 2.09x | 1.40x | 1.20x | 1.21x |
| `dijkstra` | `optimized` | 355.18 us | 347.17 us | 351.64 us | 382.87 us | 420.09 us | 1.18x | 1.21x | 1.19x | 1.10x |
| `kruskal_mst` | `idiomatic` | 2.312 ms | 662.81 us | 2.341 ms | 924.72 us | 725.73 us | 0.31x | 1.09x | 0.31x | 0.78x |
| `kruskal_mst` | `optimized` | 195.77 us | 191.83 us | 196.49 us | 219.16 us | 255.96 us | 1.31x | 1.33x | 1.30x | 1.17x |
| `graph_scc_bfs` | `idiomatic` | 244.79 us | 342.59 us | 463.37 us | 386.31 us | 655.26 us | 2.68x | 1.91x | 1.41x | 1.70x |
| `graph_scc_bfs` | `optimized` | 101.56 us | 102.71 us | 95.89 us | 224.53 us | 256.42 us | 2.52x | 2.50x | 2.67x | 1.14x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.208 ms | 1.805 ms | 4.352 ms | 2.207 ms | 2.342 ms | 0.73x | 1.30x | 0.54x | 1.06x |
| `hashmap_u64` | `optimized` | 1.032 ms | 1.038 ms | 1.036 ms | 1.088 ms | 1.182 ms | 1.15x | 1.14x | 1.14x | 1.09x |
| `hashmap_str` | `idiomatic` | 358.48 us | 1.629 ms | 327.42 us | 306.66 us | 572.26 us | 1.60x | 0.35x | 1.75x | 1.87x |
| `hashmap_str` | `optimized` | 161.77 us | 151.68 us | 144.56 us | 233.92 us | 155.10 us | 0.96x | 1.02x | 1.07x | 0.66x |
| `btree_ordered` | `stdlib` | 4.060 ms | 3.470 ms | 4.249 ms | 3.974 ms | 3.623 ms | 0.89x | 1.04x | 0.85x | 0.91x |
| `bitset_ops` | `idiomatic` | 714.27 us | 724.32 us | 2.078 ms | 2.836 ms | 547.35 us | 0.77x | 0.76x | 0.26x | 0.19x |
| `bitset_ops` | `optimized` | 551.18 us | 542.24 us | 547.76 us | 447.51 us | 523.59 us | 0.95x | 0.97x | 0.96x | 1.17x |
| `lru_cache` | `stdlib` | 588.04 us | 723.84 us | 2.552 ms | 876.96 us | 788.80 us | 1.34x | 1.09x | 0.31x | 0.90x |
| `fenwick_tree` | `stdlib` | 3.525 ms | 2.540 ms | 3.556 ms | 2.938 ms | 2.450 ms | 0.69x | 0.96x | 0.69x | 0.83x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.18 us | 351.41 us | 229.86 us | 205.05 us | 86.36 us | 0.81x | 0.25x | 0.38x | 0.42x |
| `lu_solve` | `optimized` | 86.44 us | 78.54 us | 68.90 us | 184.19 us | 82.75 us | 0.96x | 1.05x | 1.20x | 0.45x |
| `conv2d_blur` | `idiomatic` | 252.81 us | 255.59 us | 823.34 us | 583.15 us | 193.08 us | 0.76x | 0.76x | 0.23x | 0.33x |
| `conv2d_blur` | `optimized` | 108.58 us | 102.10 us | 106.80 us | 183.73 us | 105.68 us | 0.97x | 1.04x | 0.99x | 0.58x |
| `prefix_hist` | `idiomatic` | 121.02 us | 138.38 us | 684.02 us | 134.78 us | 96.40 us | 0.80x | 0.70x | 0.14x | 0.72x |
| `prefix_hist` | `optimized` | 94.07 us | 95.06 us | 102.11 us | 88.80 us | 77.62 us | 0.83x | 0.82x | 0.76x | 0.87x |
| `monte_carlo_pi` | `idiomatic` | 3.664 ms | 3.048 ms | 3.042 ms | 3.802 ms | 3.870 ms | 1.06x | 1.27x | 1.27x | 1.02x |
| `monte_carlo_pi` | `optimized` | 1.290 ms | 1.295 ms | 1.293 ms | 2.353 ms | 1.013 ms | 0.78x | 0.78x | 0.78x | 0.43x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.690 ms | 1.693 ms | 1.699 ms | 1.694 ms | 1.715 ms | 1.01x | 1.01x | 1.01x | 1.01x |
| `crc32` | `optimized` | 309.11 us | 475.73 us | 301.64 us | 283.65 us | 318.74 us | 1.03x | 0.67x | 1.06x | 1.12x |
| `xxhash64` | `idiomatic` | 55.02 us | 226.67 us | 54.75 us | 191.42 us | 55.18 us | 1.00x | 0.24x | 1.01x | 0.29x |
| `xxhash64` | `optimized` | 54.83 us | 55.26 us | 54.79 us | 181.10 us | 55.48 us | 1.01x | 1.00x | 1.01x | 0.31x |
| `varint_codec` | `idiomatic` | 1.058 ms | 1.226 ms | 1.087 ms | 1.207 ms | 1.315 ms | 1.24x | 1.07x | 1.21x | 1.09x |
| `varint_codec` | `optimized` | 830.76 us | 828.82 us | 832.74 us | 728.25 us | 850.44 us | 1.02x | 1.03x | 1.02x | 1.17x |
| `utf8_count` | `idiomatic` | 154.79 us | 214.86 us | 177.65 us | 125.63 us | 19.02 us | 0.12x | 0.09x | 0.11x | 0.15x |
| `utf8_count` | `optimized` | 22.53 us | 23.47 us | 22.30 us | 49.01 us | 30.39 us | 1.35x | 1.29x | 1.36x | 0.62x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 273.34 us | 289.10 us | 304.73 us | 250.55 us | 49.77 us | 0.18x | 0.17x | 0.16x | 0.20x |
| `knapsack_dp` | `optimized` | 40.02 us | 39.50 us | 39.75 us | 145.46 us | 45.32 us | 1.13x | 1.15x | 1.14x | 0.31x |
| `edit_distance` | `idiomatic` | 519.64 us | 531.26 us | 505.07 us | 276.77 us | 339.58 us | 0.65x | 0.64x | 0.67x | 1.23x |
| `edit_distance` | `optimized` | 11.69 us | 11.44 us | 11.89 us | 11.70 us | 13.60 us | 1.16x | 1.19x | 1.14x | 1.16x |
| `nqueens_bt` | `idiomatic` | 25.191 ms | 26.789 ms | 26.936 ms | 26.303 ms | 32.329 ms | 1.28x | 1.21x | 1.20x | 1.23x |
| `nqueens_bt` | `optimized` | 1.665 ms | 1.676 ms | 1.847 ms | 1.630 ms | 2.668 ms | 1.60x | 1.59x | 1.44x | 1.64x |
| `astar_grid` | `idiomatic` | 1.443 ms | 1.048 ms | 1.602 ms | 1.369 ms | 1.410 ms | 0.98x | 1.35x | 0.88x | 1.03x |
| `astar_grid` | `optimized` | 870.47 us | 832.28 us | 814.57 us | 898.99 us | 1.070 ms | 1.23x | 1.29x | 1.31x | 1.19x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.305 ms | 2.434 ms | 2.238 ms | 2.307 ms | 2.672 ms | 1.16x | 1.10x | 1.19x | 1.16x |
| `huffman_codec` | `optimized` | 412.71 us | 413.43 us | 400.19 us | 436.40 us | 391.45 us | 0.95x | 0.95x | 0.98x | 0.90x |
| `hex_codec` | `idiomatic` | 3.286 ms | 3.584 ms | 3.408 ms | 3.057 ms | 3.185 ms | 0.97x | 0.89x | 0.93x | 1.04x |
| `hex_codec` | `optimized` | 386.27 us | 403.73 us | 448.31 us | 425.89 us | 157.98 us | 0.41x | 0.39x | 0.35x | 0.37x |
| `glob_match` | `idiomatic` | 79.877 ms | 112.712 ms | 65.434 ms | 83.220 ms | 53.220 ms | 0.67x | 0.47x | 0.81x | 0.64x |
| `glob_match` | `optimized` | 1.456 ms | 1.108 ms | 1.336 ms | 1.241 ms | 1.845 ms | 1.27x | 1.67x | 1.38x | 1.49x |
| `ip_cidr_match` | `idiomatic` | 2.988 ms | 3.223 ms | 3.292 ms | 4.710 ms | 3.655 ms | 1.22x | 1.13x | 1.11x | 0.78x |
| `ip_cidr_match` | `optimized` | 79.68 us | 108.24 us | 89.81 us | 104.36 us | 247.62 us | 3.11x | 2.29x | 2.76x | 2.37x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.186 ms | 1.435 ms | 3.258 ms | 1.686 ms | 1.533 ms | 0.48x | 1.07x | 0.47x | 0.91x |
| `convex_hull` | `optimized` | 205.35 us | 200.69 us | 234.03 us | 223.13 us | 48.24 us | 0.23x | 0.24x | 0.21x | 0.22x |
| `aabb_broadphase` | `idiomatic` | 1.527 ms | 2.136 ms | 1.747 ms | 1.812 ms | 1.844 ms | 1.21x | 0.86x | 1.06x | 1.02x |
| `aabb_broadphase` | `optimized` | 17.48 us | 20.85 us | 18.96 us | 20.52 us | 22.82 us | 1.31x | 1.09x | 1.20x | 1.11x |
| `kdtree_nn` | `idiomatic` | 29.295 ms | 32.968 ms | 28.574 ms | 28.249 ms | 37.508 ms | 1.28x | 1.14x | 1.31x | 1.33x |
| `kdtree_nn` | `optimized` | 1.487 ms | 1.417 ms | 1.508 ms | 1.425 ms | 1.611 ms | 1.08x | 1.14x | 1.07x | 1.13x |
| `triangle_raster` | `idiomatic` | 983.97 us | 1.591 ms | 1.668 ms | 1.553 ms | 227.37 us | 0.23x | 0.14x | 0.14x | 0.15x |
| `triangle_raster` | `optimized` | 319.80 us | 302.06 us | 306.19 us | 837.13 us | 430.01 us | 1.34x | 1.42x | 1.40x | 0.51x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 982.05 us | 1.041 ms | 991.66 us | 1.057 ms | 898.29 us | 0.91x | 0.86x | 0.91x | 0.85x |
| `bigint_mul` | `optimized` | 346.50 us | 342.97 us | 308.35 us | 505.61 us | 327.05 us | 0.94x | 0.95x | 1.06x | 0.65x |
| `game_of_life` | `idiomatic` | 13.017 ms | 25.209 ms | 17.276 ms | 13.483 ms | 535.71 us | 0.04x | 0.02x | 0.03x | 0.04x |
| `game_of_life` | `optimized` | 96.40 us | 91.61 us | 92.92 us | 437.05 us | 80.00 us | 0.83x | 0.87x | 0.86x | 0.18x |
| `sparse_spmv` | `idiomatic` | 1.611 ms | 2.724 ms | 1.860 ms | 3.510 ms | 1.869 ms | 1.16x | 0.69x | 1.00x | 0.53x |
| `sparse_spmv` | `optimized` | 534.19 us | 539.93 us | 531.90 us | 1.186 ms | 650.10 us | 1.22x | 1.20x | 1.22x | 0.55x |
| `bloom_filter` | `idiomatic` | 1.305 ms | 1.250 ms | 1.177 ms | 1.296 ms | 636.36 us | 0.49x | 0.51x | 0.54x | 0.49x |
| `bloom_filter` | `optimized` | 611.22 us | 548.28 us | 659.18 us | 701.38 us | 614.88 us | 1.01x | 1.12x | 0.93x | 0.88x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
