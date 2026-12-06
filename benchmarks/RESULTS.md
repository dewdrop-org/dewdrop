# Dewdrop vs C vs Rust vs Zig vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 1.1739× | 23 |
| Rust | 99 | 1.1202× | 27 |
| Zig | 99 | 1.0602× | 26 |
| Upstream Goose | 99 | 0.8997× | 45 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.05x | 1.11x | 1.30x | 1.17x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.06x | 1.20x | 1.10x | 1.09x |
| Best-Case Optimized | 48 | 1.00x | 1.04x | 1.02x | 1.56x | 1.27x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.09x | 1.05x | 1.90x | 1.18x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.14x | 1.37x | 1.18x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 0.96x | 1.13x | 1.23x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 1.01x | 1.16x | 0.86x |
| Graph Algorithms | 6 | 1.00x | 0.99x | 1.20x | 1.20x | 1.38x |
| Standard Library & Data Structures | 9 | 1.00x | 1.05x | 1.34x | 1.12x | 0.96x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.52x | 1.53x | 1.00x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.32x | 1.02x | 1.44x | 1.39x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.99x | 1.03x | 1.05x | 0.87x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.07x | 1.03x | 1.11x | 1.24x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.03x | 1.11x | 1.13x | 1.35x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.15x | 1.04x | 1.71x | 1.83x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 369 ms / 41.2 KiB | 1947 ms / 1998.6 KiB | 702 ms / 1219.0 KiB | 502 ms / 111.6 KiB | 635 ms / 328.7 KiB |
| `02_int_crypto` | 429 ms / 33.3 KiB | 1871 ms / 1971.8 KiB | 661 ms / 1191.0 KiB | 478 ms / 99.4 KiB | 563 ms / 312.6 KiB |
| `03_parsing_codecs` | 381 ms / 33.7 KiB | 1925 ms / 1990.5 KiB | 1310 ms / 1424.9 KiB | 585 ms / 99.6 KiB | 575 ms / 324.9 KiB |
| `04_sorting_search` | 353 ms / 29.6 KiB | 1864 ms / 1983.3 KiB | 851 ms / 1214.9 KiB | 467 ms / 91.9 KiB | 637 ms / 449.1 KiB |
| `05_graphs` | 191 ms / 33.3 KiB | 1764 ms / 1969.3 KiB | 711 ms / 1231.2 KiB | 545 ms / 95.1 KiB | 611 ms / 383.7 KiB |
| `06_stdlib_collections` | 397 ms / 33.7 KiB | 2064 ms / 2002.1 KiB | 932 ms / 1268.0 KiB | 590 ms / 103.6 KiB | 562 ms / 303.2 KiB |
| `07_numerical_linalg` | 356 ms / 33.7 KiB | 1805 ms / 1977.1 KiB | 596 ms / 1168.6 KiB | 372 ms / 95.5 KiB | 580 ms / 308.1 KiB |
| `08_codecs_hashing` | 303 ms / 25.2 KiB | 1762 ms / 1972.7 KiB | 526 ms / 1136.3 KiB | 344 ms / 87.2 KiB | 561 ms / 300.9 KiB |
| `09_dp_search` | 330 ms / 33.6 KiB | 1786 ms / 1978.0 KiB | 596 ms / 1157.4 KiB | 382 ms / 91.3 KiB | 568 ms / 304.8 KiB |
| `10_text_encoding` | 257 ms / 38.4 KiB | 1880 ms / 1983.9 KiB | 765 ms / 1194.3 KiB | 578 ms / 108.0 KiB | 580 ms / 326.6 KiB |
| `11_geometry_spatial` | 364 ms / 38.2 KiB | 1865 ms / 1987.2 KiB | 9399 ms / 4138.5 KiB | 626 ms / 103.5 KiB | 624 ms / 408.6 KiB |
| `12_math_sim` | 435 ms / 38.0 KiB | 1870 ms / 1980.6 KiB | 700 ms / 1187.2 KiB | 393 ms / 99.3 KiB | 572 ms / 309.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.542 ms | 1.899 ms | 1.411 ms | 3.174 ms | 2.303 ms | 1.49x | 1.21x | 1.63x | 0.73x |
| `nbody` | `optimized` | 1.000 ms | 1.016 ms | 1.053 ms | 2.282 ms | 1.242 ms | 1.24x | 1.22x | 1.18x | 0.54x |
| `mandelbrot` | `idiomatic` | 7.767 ms | 9.307 ms | 9.389 ms | 8.924 ms | 8.025 ms | 1.03x | 0.86x | 0.85x | 0.90x |
| `mandelbrot` | `optimized` | 291.65 us | 324.47 us | 352.29 us | 939.23 us | 391.41 us | 1.34x | 1.21x | 1.11x | 0.42x |
| `matmul` | `idiomatic` | 1.459 ms | 1.469 ms | 1.482 ms | 1.662 ms | 1.592 ms | 1.09x | 1.08x | 1.07x | 0.96x |
| `matmul` | `optimized` | 66.48 us | 76.90 us | 68.19 us | 278.47 us | 72.96 us | 1.10x | 0.95x | 1.07x | 0.26x |
| `spectral_norm` | `idiomatic` | 6.006 ms | 6.257 ms | 6.321 ms | 6.480 ms | 6.003 ms | 1.00x | 0.96x | 0.95x | 0.93x |
| `spectral_norm` | `optimized` | 1.506 ms | 1.539 ms | 1.511 ms | 3.176 ms | 1.485 ms | 0.99x | 0.96x | 0.98x | 0.47x |
| `raytrace_spheres` | `idiomatic` | 462.09 us | 543.85 us | 537.69 us | 612.60 us | 534.63 us | 1.16x | 0.98x | 0.99x | 0.87x |
| `raytrace_spheres` | `optimized` | 135.30 us | 129.47 us | 124.63 us | 336.64 us | 197.59 us | 1.46x | 1.53x | 1.59x | 0.59x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 677.52 us | 761.26 us | 1.627 ms | 1.029 ms | 537.60 us | 0.79x | 0.71x | 0.33x | 0.52x |
| `sieve` | `optimized` | 134.97 us | 136.62 us | 139.81 us | 259.70 us | 172.16 us | 1.28x | 1.26x | 1.23x | 0.66x |
| `sha256` | `idiomatic` | 702.93 us | 730.09 us | 708.60 us | 653.93 us | 853.91 us | 1.21x | 1.17x | 1.21x | 1.31x |
| `sha256` | `optimized` | 614.58 us | 628.07 us | 585.71 us | 630.47 us | 743.93 us | 1.21x | 1.18x | 1.27x | 1.18x |
| `chacha20` | `idiomatic` | 1.213 ms | 1.199 ms | 1.162 ms | 1.492 ms | 1.919 ms | 1.58x | 1.60x | 1.65x | 1.29x |
| `chacha20` | `optimized` | 245.30 us | 254.19 us | 244.30 us | 527.05 us | 256.84 us | 1.05x | 1.01x | 1.05x | 0.49x |
| `fft` | `idiomatic` | 124.86 us | 128.38 us | 135.20 us | 123.42 us | 141.12 us | 1.13x | 1.10x | 1.04x | 1.14x |
| `fft` | `optimized` | 53.54 us | 46.75 us | 60.98 us | 90.64 us | 71.37 us | 1.33x | 1.53x | 1.17x | 0.79x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 114.60 us | 83.97 us | 62.72 us | 68.25 us | 80.22 us | 0.70x | 0.96x | 1.28x | 1.18x |
| `json_parse` | `optimized` | 53.01 us | 51.65 us | 49.84 us | 60.06 us | 66.32 us | 1.25x | 1.28x | 1.33x | 1.10x |
| `csv_parse` | `idiomatic` | 427.88 us | 478.44 us | 433.87 us | 382.49 us | 492.42 us | 1.15x | 1.03x | 1.13x | 1.29x |
| `csv_parse` | `optimized` | 212.47 us | 207.16 us | 258.92 us | 370.77 us | 292.77 us | 1.38x | 1.41x | 1.13x | 0.79x |
| `base64` | `idiomatic` | 214.07 us | 267.06 us | 211.84 us | 243.48 us | 278.87 us | 1.30x | 1.04x | 1.32x | 1.15x |
| `base64` | `optimized` | 192.01 us | 191.76 us | 189.69 us | 178.61 us | 192.11 us | 1.00x | 1.00x | 1.01x | 1.08x |
| `lz_compress` | `idiomatic` | 183.31 us | 251.57 us | 191.34 us | 258.60 us | 261.38 us | 1.43x | 1.04x | 1.37x | 1.01x |
| `lz_compress` | `optimized` | 162.46 us | 167.54 us | 161.35 us | 208.33 us | 199.05 us | 1.23x | 1.19x | 1.23x | 0.96x |
| `expr_eval` | `idiomatic` | 246.45 us | 235.44 us | 243.49 us | 326.87 us | 407.40 us | 1.65x | 1.73x | 1.67x | 1.25x |
| `expr_eval` | `optimized` | 192.76 us | 259.98 us | 208.69 us | 243.65 us | 295.78 us | 1.53x | 1.14x | 1.42x | 1.21x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.723 ms | 923.92 us | 3.742 ms | 1.408 ms | 938.60 us | 0.25x | 1.02x | 0.25x | 0.67x |
| `sort_u64` | `optimized` | 461.83 us | 492.27 us | 463.82 us | 558.09 us | 455.47 us | 0.99x | 0.93x | 0.98x | 0.82x |
| `sort_u32` | `idiomatic` | 3.658 ms | 920.69 us | 3.417 ms | 1.297 ms | 906.60 us | 0.25x | 0.98x | 0.27x | 0.70x |
| `sort_u32` | `optimized` | 302.15 us | 303.96 us | 295.83 us | 360.07 us | 368.61 us | 1.22x | 1.21x | 1.25x | 1.02x |
| `binary_search` | `idiomatic` | 5.936 ms | 6.268 ms | 6.328 ms | 6.330 ms | 6.870 ms | 1.16x | 1.10x | 1.09x | 1.09x |
| `binary_search` | `optimized` | 1.593 ms | 1.772 ms | 1.753 ms | 1.973 ms | 1.828 ms | 1.15x | 1.03x | 1.04x | 0.93x |
| `string_search` | `idiomatic` | 2.662 ms | 2.999 ms | 2.570 ms | 3.898 ms | 6.795 ms | 2.55x | 2.27x | 2.64x | 1.74x |
| `string_search` | `optimized` | 245.14 us | 249.31 us | 249.69 us | 2.210 ms | 293.89 us | 1.20x | 1.18x | 1.18x | 0.13x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 476.11 us | 691.71 us | 828.94 us | 816.31 us | 1.050 ms | 2.21x | 1.52x | 1.27x | 1.29x |
| `dijkstra` | `optimized` | 354.77 us | 350.12 us | 353.65 us | 394.49 us | 421.00 us | 1.19x | 1.20x | 1.19x | 1.07x |
| `kruskal_mst` | `idiomatic` | 2.316 ms | 665.98 us | 2.344 ms | 944.59 us | 752.28 us | 0.32x | 1.13x | 0.32x | 0.80x |
| `kruskal_mst` | `optimized` | 195.22 us | 194.86 us | 200.50 us | 219.80 us | 253.59 us | 1.30x | 1.30x | 1.26x | 1.15x |
| `graph_scc_bfs` | `idiomatic` | 254.23 us | 346.01 us | 468.32 us | 394.45 us | 659.37 us | 2.59x | 1.91x | 1.41x | 1.67x |
| `graph_scc_bfs` | `optimized` | 104.93 us | 176.79 us | 96.42 us | 234.11 us | 252.53 us | 2.41x | 1.43x | 2.62x | 1.08x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.276 ms | 1.792 ms | 4.358 ms | 2.199 ms | 2.340 ms | 0.71x | 1.31x | 0.54x | 1.06x |
| `hashmap_u64` | `optimized` | 1.016 ms | 1.028 ms | 988.29 us | 1.081 ms | 1.185 ms | 1.17x | 1.15x | 1.20x | 1.10x |
| `hashmap_str` | `idiomatic` | 364.81 us | 1.649 ms | 325.63 us | 277.08 us | 509.62 us | 1.40x | 0.31x | 1.57x | 1.84x |
| `hashmap_str` | `optimized` | 162.42 us | 151.18 us | 146.40 us | 234.92 us | 156.28 us | 0.96x | 1.03x | 1.07x | 0.67x |
| `btree_ordered` | `stdlib` | 4.088 ms | 3.506 ms | 4.247 ms | 3.975 ms | 3.611 ms | 0.88x | 1.03x | 0.85x | 0.91x |
| `bitset_ops` | `idiomatic` | 719.33 us | 729.80 us | 2.079 ms | 2.849 ms | 563.81 us | 0.78x | 0.77x | 0.27x | 0.20x |
| `bitset_ops` | `optimized` | 550.45 us | 546.71 us | 549.03 us | 452.38 us | 526.18 us | 0.96x | 0.96x | 0.96x | 1.16x |
| `lru_cache` | `stdlib` | 594.87 us | 688.51 us | 2.566 ms | 880.42 us | 792.13 us | 1.33x | 1.15x | 0.31x | 0.90x |
| `fenwick_tree` | `stdlib` | 3.616 ms | 2.452 ms | 3.743 ms | 2.651 ms | 2.460 ms | 0.68x | 1.00x | 0.66x | 0.93x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 105.59 us | 348.35 us | 230.33 us | 206.91 us | 125.88 us | 1.19x | 0.36x | 0.55x | 0.61x |
| `lu_solve` | `optimized` | 85.58 us | 79.15 us | 69.53 us | 185.47 us | 83.83 us | 0.98x | 1.06x | 1.21x | 0.45x |
| `conv2d_blur` | `idiomatic` | 253.53 us | 258.51 us | 828.81 us | 553.63 us | 197.41 us | 0.78x | 0.76x | 0.24x | 0.36x |
| `conv2d_blur` | `optimized` | 109.98 us | 108.78 us | 107.00 us | 184.25 us | 106.97 us | 0.97x | 0.98x | 1.00x | 0.58x |
| `prefix_hist` | `idiomatic` | 121.67 us | 138.43 us | 689.66 us | 134.00 us | 139.71 us | 1.15x | 1.01x | 0.20x | 1.04x |
| `prefix_hist` | `optimized` | 94.50 us | 95.75 us | 103.34 us | 88.82 us | 118.24 us | 1.25x | 1.23x | 1.14x | 1.33x |
| `monte_carlo_pi` | `idiomatic` | 3.727 ms | 3.062 ms | 3.056 ms | 3.806 ms | 3.846 ms | 1.03x | 1.26x | 1.26x | 1.01x |
| `monte_carlo_pi` | `optimized` | 1.295 ms | 1.297 ms | 1.303 ms | 2.356 ms | 1.022 ms | 0.79x | 0.79x | 0.78x | 0.43x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.695 ms | 1.695 ms | 1.697 ms | 1.704 ms | 1.704 ms | 1.01x | 1.01x | 1.00x | 1.00x |
| `crc32` | `optimized` | 309.59 us | 476.90 us | 303.81 us | 285.59 us | 315.40 us | 1.02x | 0.66x | 1.04x | 1.10x |
| `xxhash64` | `idiomatic` | 54.99 us | 227.86 us | 54.88 us | 192.36 us | 187.06 us | 3.40x | 0.82x | 3.41x | 0.97x |
| `xxhash64` | `optimized` | 54.92 us | 55.26 us | 54.93 us | 182.15 us | 55.00 us | 1.00x | 1.00x | 1.00x | 0.30x |
| `varint_codec` | `idiomatic` | 1.053 ms | 1.204 ms | 1.091 ms | 1.209 ms | 1.324 ms | 1.26x | 1.10x | 1.21x | 1.10x |
| `varint_codec` | `optimized` | 823.90 us | 828.34 us | 836.59 us | 715.55 us | 864.63 us | 1.05x | 1.04x | 1.03x | 1.21x |
| `utf8_count` | `idiomatic` | 155.17 us | 185.84 us | 175.57 us | 126.28 us | 339.34 us | 2.19x | 1.83x | 1.93x | 2.69x |
| `utf8_count` | `optimized` | 22.49 us | 23.42 us | 22.33 us | 48.96 us | 30.51 us | 1.36x | 1.30x | 1.37x | 0.62x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 277.56 us | 381.22 us | 306.31 us | 226.02 us | 49.48 us | 0.18x | 0.13x | 0.16x | 0.22x |
| `knapsack_dp` | `optimized` | 40.90 us | 39.65 us | 39.97 us | 146.96 us | 45.30 us | 1.11x | 1.14x | 1.13x | 0.31x |
| `edit_distance` | `idiomatic` | 533.74 us | 533.77 us | 521.60 us | 279.18 us | 339.54 us | 0.64x | 0.64x | 0.65x | 1.22x |
| `edit_distance` | `optimized` | 11.78 us | 11.47 us | 11.97 us | 12.01 us | 13.59 us | 1.15x | 1.18x | 1.13x | 1.13x |
| `nqueens_bt` | `idiomatic` | 26.357 ms | 27.067 ms | 27.018 ms | 26.456 ms | 30.638 ms | 1.16x | 1.13x | 1.13x | 1.16x |
| `nqueens_bt` | `optimized` | 1.672 ms | 1.680 ms | 1.851 ms | 1.620 ms | 2.644 ms | 1.58x | 1.57x | 1.43x | 1.63x |
| `astar_grid` | `idiomatic` | 1.445 ms | 1.041 ms | 1.601 ms | 1.337 ms | 1.430 ms | 0.99x | 1.37x | 0.89x | 1.07x |
| `astar_grid` | `optimized` | 874.02 us | 829.90 us | 816.99 us | 892.34 us | 1.073 ms | 1.23x | 1.29x | 1.31x | 1.20x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.304 ms | 2.413 ms | 2.249 ms | 2.259 ms | 2.673 ms | 1.16x | 1.11x | 1.19x | 1.18x |
| `huffman_codec` | `optimized` | 365.91 us | 416.91 us | 402.48 us | 435.08 us | 392.52 us | 1.07x | 0.94x | 0.98x | 0.90x |
| `hex_codec` | `idiomatic` | 3.220 ms | 3.672 ms | 3.334 ms | 3.220 ms | 3.594 ms | 1.12x | 0.98x | 1.08x | 1.12x |
| `hex_codec` | `optimized` | 388.39 us | 404.48 us | 447.17 us | 425.63 us | 609.38 us | 1.57x | 1.51x | 1.36x | 1.43x |
| `glob_match` | `idiomatic` | 79.521 ms | 79.376 ms | 64.857 ms | 83.608 ms | 107.007 ms | 1.35x | 1.35x | 1.65x | 1.28x |
| `glob_match` | `optimized` | 1.464 ms | 1.190 ms | 1.338 ms | 1.244 ms | 1.850 ms | 1.26x | 1.55x | 1.38x | 1.49x |
| `ip_cidr_match` | `idiomatic` | 3.052 ms | 3.289 ms | 3.290 ms | 4.809 ms | 3.669 ms | 1.20x | 1.12x | 1.12x | 0.76x |
| `ip_cidr_match` | `optimized` | 78.97 us | 108.02 us | 94.03 us | 104.89 us | 101.02 us | 1.28x | 0.94x | 1.07x | 0.96x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.300 ms | 1.475 ms | 3.267 ms | 1.670 ms | 1.551 ms | 0.47x | 1.05x | 0.47x | 0.93x |
| `convex_hull` | `optimized` | 205.43 us | 209.68 us | 234.33 us | 224.07 us | 355.61 us | 1.73x | 1.70x | 1.52x | 1.59x |
| `aabb_broadphase` | `idiomatic` | 1.522 ms | 2.239 ms | 1.759 ms | 1.810 ms | 1.811 ms | 1.19x | 0.81x | 1.03x | 1.00x |
| `aabb_broadphase` | `optimized` | 17.36 us | 19.63 us | 19.06 us | 19.84 us | 22.65 us | 1.30x | 1.15x | 1.19x | 1.14x |
| `kdtree_nn` | `idiomatic` | 29.221 ms | 33.741 ms | 28.855 ms | 27.450 ms | 37.369 ms | 1.28x | 1.11x | 1.30x | 1.36x |
| `kdtree_nn` | `optimized` | 1.504 ms | 1.426 ms | 1.512 ms | 1.432 ms | 1.620 ms | 1.08x | 1.14x | 1.07x | 1.13x |
| `triangle_raster` | `idiomatic` | 998.45 us | 1.590 ms | 1.682 ms | 1.550 ms | 4.840 ms | 4.85x | 3.04x | 2.88x | 3.12x |
| `triangle_raster` | `optimized` | 324.51 us | 312.76 us | 305.67 us | 836.82 us | 433.30 us | 1.34x | 1.39x | 1.42x | 0.52x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 989.68 us | 1.048 ms | 993.72 us | 1.746 ms | 940.82 us | 0.95x | 0.90x | 0.95x | 0.54x |
| `bigint_mul` | `optimized` | 349.10 us | 344.27 us | 309.30 us | 515.45 us | 895.10 us | 2.56x | 2.60x | 2.89x | 1.74x |
| `game_of_life` | `idiomatic` | 13.135 ms | 25.663 ms | 17.360 ms | 13.108 ms | 18.298 ms | 1.39x | 0.71x | 1.05x | 1.40x |
| `game_of_life` | `optimized` | 97.11 us | 92.02 us | 93.15 us | 431.81 us | 497.84 us | 5.13x | 5.41x | 5.34x | 1.15x |
| `sparse_spmv` | `idiomatic` | 1.675 ms | 2.801 ms | 1.873 ms | 3.589 ms | 3.307 ms | 1.97x | 1.18x | 1.77x | 0.92x |
| `sparse_spmv` | `optimized` | 548.68 us | 555.23 us | 535.30 us | 1.207 ms | 826.18 us | 1.51x | 1.49x | 1.54x | 0.68x |
| `bloom_filter` | `idiomatic` | 1.222 ms | 1.194 ms | 1.181 ms | 1.302 ms | 1.965 ms | 1.61x | 1.65x | 1.66x | 1.51x |
| `bloom_filter` | `optimized` | 555.02 us | 546.91 us | 661.81 us | 703.61 us | 822.68 us | 1.48x | 1.50x | 1.24x | 1.17x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
