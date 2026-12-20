# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim.

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=x86_64` (x86-64-v3, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux -U__x86_64__` (portable C99 direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 0.8721× | 43 |
| Rust | 99 | 0.8415× | 44 |
| Zig | 99 | 0.7965× | 47 |
| Upstream Goose | 99 | 0.6794× | 65 |
| Dewdrop C (`dew cc`) | 99 | 0.5925× | 80 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.04x | 1.09x | 1.28x | 0.87x | 1.47x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.07x | 1.19x | 1.08x | 0.80x | 1.19x |
| Best-Case Optimized | 48 | 1.00x | 1.01x | 1.00x | 1.54x | 0.95x | 1.85x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.84x | 0.70x | 1.35x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.05x | 1.09x | 1.35x | 1.03x | 2.15x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.07x | 0.96x | 1.13x | 1.08x | 1.47x |
| Sorting & Substring Search | 8 | 1.00x | 0.72x | 0.99x | 1.14x | 0.60x | 1.25x |
| Graph Algorithms | 6 | 1.00x | 0.92x | 1.20x | 1.17x | 1.09x | 1.85x |
| Standard Library & Data Structures | 9 | 1.00x | 1.06x | 1.34x | 1.13x | 0.99x | 1.36x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 1.52x | 1.53x | 0.83x | 1.47x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.29x | 1.01x | 1.43x | 1.03x | 1.28x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.95x | 1.02x | 1.04x | 0.81x | 1.39x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.07x | 1.01x | 1.08x | 0.89x | 1.28x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.01x | 1.10x | 1.13x | 0.69x | 1.48x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.17x | 1.04x | 1.60x | 0.93x | 1.71x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 381 ms / 41.2 KiB | 2772 ms / 1998.6 KiB | 2956 ms / 1219.1 KiB | 607 ms / 111.6 KiB | 48 ms / 222.3 KiB | 37 ms / 119.6 KiB |
| `02_int_crypto` | 450 ms / 33.3 KiB | 2037 ms / 1971.8 KiB | 684 ms / 1191.0 KiB | 497 ms / 99.4 KiB | 17 ms / 206.3 KiB | 32 ms / 120.1 KiB |
| `03_parsing_codecs` | 384 ms / 33.7 KiB | 2072 ms / 1990.5 KiB | 1301 ms / 1424.9 KiB | 624 ms / 99.6 KiB | 21 ms / 226.3 KiB | 23 ms / 115.9 KiB |
| `04_sorting_search` | 348 ms / 29.6 KiB | 2114 ms / 1983.2 KiB | 912 ms / 1215.0 KiB | 490 ms / 91.9 KiB | 91 ms / 458.0 KiB | 22 ms / 111.9 KiB |
| `05_graphs` | 195 ms / 33.3 KiB | 1906 ms / 1969.3 KiB | 764 ms / 1231.2 KiB | 577 ms / 95.1 KiB | 26 ms / 270.3 KiB | 22 ms / 111.9 KiB |
| `06_stdlib_collections` | 395 ms / 33.7 KiB | 2276 ms / 2002.1 KiB | 958 ms / 1268.0 KiB | 629 ms / 103.6 KiB | 18 ms / 226.3 KiB | 27 ms / 123.9 KiB |
| `07_numerical_linalg` | 362 ms / 33.7 KiB | 1973 ms / 1977.1 KiB | 626 ms / 1168.6 KiB | 393 ms / 95.5 KiB | 13 ms / 202.3 KiB | 24 ms / 119.9 KiB |
| `08_codecs_hashing` | 305 ms / 25.2 KiB | 2013 ms / 1972.6 KiB | 559 ms / 1136.3 KiB | 359 ms / 87.2 KiB | 12 ms / 186.3 KiB | 21 ms / 107.7 KiB |
| `09_dp_search` | 330 ms / 33.6 KiB | 1952 ms / 1978.0 KiB | 622 ms / 1157.4 KiB | 395 ms / 91.3 KiB | 13 ms / 194.3 KiB | 25 ms / 111.9 KiB |
| `10_text_encoding` | 262 ms / 38.4 KiB | 2042 ms / 1983.9 KiB | 777 ms / 1194.3 KiB | 600 ms / 108.0 KiB | 14 ms / 218.3 KiB | 23 ms / 116.2 KiB |
| `11_geometry_spatial` | 368 ms / 38.2 KiB | 1997 ms / 1987.2 KiB | 9781 ms / 4138.5 KiB | 657 ms / 103.5 KiB | 28 ms / 298.3 KiB | 23 ms / 111.7 KiB |
| `12_math_sim` | 438 ms / 38.0 KiB | 2004 ms / 1980.6 KiB | 728 ms / 1187.2 KiB | 402 ms / 99.3 KiB | 13 ms / 202.3 KiB | 27 ms / 115.9 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.574 ms | 1.944 ms | 1.416 ms | 2.395 ms | 2.623 ms | 2.494 ms | 1.67x | 1.35x | 1.85x | 1.10x | 1.05x |
| `nbody` | `optimized` | 1.033 ms | 1.045 ms | 1.070 ms | 2.243 ms | 1.084 ms | 2.491 ms | 1.05x | 1.04x | 1.01x | 0.48x | 0.44x |
| `mandelbrot` | `idiomatic` | 8.017 ms | 9.437 ms | 9.434 ms | 8.966 ms | 2.261 ms | 8.301 ms | 0.28x | 0.24x | 0.24x | 0.25x | 0.27x |
| `mandelbrot` | `optimized` | 301.27 us | 327.75 us | 357.85 us | 984.10 us | 316.48 us | 769.28 us | 1.05x | 0.97x | 0.88x | 0.32x | 0.41x |
| `matmul` | `idiomatic` | 1.494 ms | 1.479 ms | 1.490 ms | 1.936 ms | 192.38 us | 192.31 us | 0.13x | 0.13x | 0.13x | 0.10x | 1.00x |
| `matmul` | `optimized` | 67.17 us | 73.00 us | 69.52 us | 266.37 us | 67.32 us | 192.10 us | 1.00x | 0.92x | 0.97x | 0.25x | 0.35x |
| `spectral_norm` | `idiomatic` | 6.177 ms | 6.285 ms | 6.385 ms | 6.598 ms | 2.223 ms | 2.252 ms | 0.36x | 0.35x | 0.35x | 0.34x | 0.99x |
| `spectral_norm` | `optimized` | 1.518 ms | 1.519 ms | 1.521 ms | 3.198 ms | 1.562 ms | 2.257 ms | 1.03x | 1.03x | 1.03x | 0.49x | 0.69x |
| `raytrace_spheres` | `idiomatic` | 477.02 us | 520.26 us | 529.59 us | 626.86 us | 545.92 us | 813.35 us | 1.14x | 1.05x | 1.03x | 0.87x | 0.67x |
| `raytrace_spheres` | `optimized` | 140.02 us | 128.35 us | 126.26 us | 335.40 us | 140.80 us | 811.00 us | 1.01x | 1.10x | 1.12x | 0.42x | 0.17x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 696.28 us | 1.074 ms | 1.582 ms | 1.050 ms | 508.00 us | 1.274 ms | 0.73x | 0.47x | 0.32x | 0.48x | 0.40x |
| `sieve` | `optimized` | 136.84 us | 136.86 us | 136.22 us | 262.93 us | 150.16 us | 382.60 us | 1.10x | 1.10x | 1.10x | 0.57x | 0.39x |
| `sha256` | `idiomatic` | 714.29 us | 715.19 us | 693.53 us | 661.09 us | 735.01 us | 1.298 ms | 1.03x | 1.03x | 1.06x | 1.11x | 0.57x |
| `sha256` | `optimized` | 627.50 us | 635.83 us | 590.73 us | 636.97 us | 639.54 us | 1.090 ms | 1.02x | 1.01x | 1.08x | 1.00x | 0.59x |
| `chacha20` | `idiomatic` | 1.247 ms | 1.214 ms | 1.180 ms | 1.538 ms | 1.584 ms | 2.276 ms | 1.27x | 1.31x | 1.34x | 1.03x | 0.70x |
| `chacha20` | `optimized` | 252.63 us | 250.22 us | 249.35 us | 533.74 us | 279.46 us | 2.274 ms | 1.11x | 1.12x | 1.12x | 0.52x | 0.12x |
| `fft` | `idiomatic` | 128.63 us | 133.62 us | 130.60 us | 123.76 us | 130.88 us | 143.20 us | 1.02x | 0.98x | 1.00x | 1.06x | 0.91x |
| `fft` | `optimized` | 55.37 us | 53.36 us | 55.02 us | 89.74 us | 59.07 us | 84.46 us | 1.07x | 1.11x | 1.07x | 0.66x | 0.70x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.16 us | 89.36 us | 67.19 us | 70.79 us | 108.05 us | 106.17 us | 0.92x | 1.21x | 1.61x | 1.53x | 1.02x |
| `json_parse` | `optimized` | 54.32 us | 52.06 us | 50.40 us | 59.88 us | 59.38 us | 106.41 us | 1.09x | 1.14x | 1.18x | 0.99x | 0.56x |
| `csv_parse` | `idiomatic` | 439.03 us | 549.63 us | 437.80 us | 387.01 us | 368.11 us | 399.79 us | 0.84x | 0.67x | 0.84x | 0.95x | 0.92x |
| `csv_parse` | `optimized` | 218.30 us | 212.16 us | 264.62 us | 370.32 us | 248.73 us | 400.24 us | 1.14x | 1.17x | 0.94x | 0.67x | 0.62x |
| `base64` | `idiomatic` | 219.33 us | 274.40 us | 214.58 us | 247.73 us | 280.96 us | 300.50 us | 1.28x | 1.02x | 1.31x | 1.13x | 0.93x |
| `base64` | `optimized` | 196.28 us | 197.26 us | 192.15 us | 182.31 us | 130.98 us | 237.80 us | 0.67x | 0.66x | 0.68x | 0.72x | 0.55x |
| `lz_compress` | `idiomatic` | 189.71 us | 247.62 us | 196.89 us | 265.26 us | 263.67 us | 289.18 us | 1.39x | 1.06x | 1.34x | 0.99x | 0.91x |
| `lz_compress` | `optimized` | 168.72 us | 168.07 us | 168.07 us | 213.83 us | 192.59 us | 177.61 us | 1.14x | 1.15x | 1.15x | 0.90x | 1.08x |
| `expr_eval` | `idiomatic` | 250.10 us | 263.81 us | 236.88 us | 330.17 us | 356.95 us | 951.18 us | 1.43x | 1.35x | 1.51x | 1.08x | 0.38x |
| `expr_eval` | `optimized` | 197.94 us | 245.97 us | 214.65 us | 271.82 us | 238.25 us | 307.26 us | 1.20x | 0.97x | 1.11x | 0.88x | 0.78x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.830 ms | 943.87 us | 3.860 ms | 1.351 ms | 984.94 us | 4.060 ms | 0.26x | 1.04x | 0.26x | 0.73x | 0.24x |
| `sort_u64` | `optimized` | 473.62 us | 495.91 us | 480.91 us | 566.16 us | 379.28 us | 619.30 us | 0.80x | 0.76x | 0.79x | 0.67x | 0.61x |
| `sort_u32` | `idiomatic` | 3.769 ms | 938.64 us | 3.525 ms | 1.331 ms | 934.48 us | 4.075 ms | 0.25x | 1.00x | 0.27x | 0.70x | 0.23x |
| `sort_u32` | `optimized` | 301.70 us | 311.70 us | 297.62 us | 370.60 us | 321.58 us | 466.91 us | 1.07x | 1.03x | 1.08x | 0.87x | 0.69x |
| `binary_search` | `idiomatic` | 6.435 ms | 6.329 ms | 6.562 ms | 6.554 ms | 6.612 ms | 7.235 ms | 1.03x | 1.04x | 1.01x | 1.01x | 0.91x |
| `binary_search` | `optimized` | 1.874 ms | 1.856 ms | 1.853 ms | 2.078 ms | 1.917 ms | 1.893 ms | 1.02x | 1.03x | 1.03x | 0.92x | 1.01x |
| `string_search` | `idiomatic` | 2.715 ms | 3.066 ms | 2.640 ms | 4.001 ms | 1.373 ms | 1.247 ms | 0.51x | 0.45x | 0.52x | 0.34x | 1.10x |
| `string_search` | `optimized` | 247.46 us | 247.11 us | 247.09 us | 2.263 ms | 139.52 us | 1.250 ms | 0.56x | 0.56x | 0.56x | 0.06x | 0.11x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 485.18 us | 703.80 us | 845.79 us | 834.20 us | 910.10 us | 853.61 us | 1.88x | 1.29x | 1.08x | 1.09x | 1.07x |
| `dijkstra` | `optimized` | 363.99 us | 360.06 us | 360.86 us | 394.80 us | 366.72 us | 785.46 us | 1.01x | 1.02x | 1.02x | 0.93x | 0.47x |
| `kruskal_mst` | `idiomatic` | 2.384 ms | 677.71 us | 2.414 ms | 935.43 us | 753.62 us | 2.636 ms | 0.32x | 1.11x | 0.31x | 0.81x | 0.29x |
| `kruskal_mst` | `optimized` | 198.18 us | 194.97 us | 202.14 us | 215.68 us | 219.98 us | 260.81 us | 1.11x | 1.13x | 1.09x | 1.02x | 0.84x |
| `graph_scc_bfs` | `idiomatic` | 264.75 us | 349.90 us | 476.84 us | 393.40 us | 618.39 us | 510.37 us | 2.34x | 1.77x | 1.30x | 1.57x | 1.21x |
| `graph_scc_bfs` | `optimized` | 107.39 us | 120.82 us | 98.41 us | 230.42 us | 117.26 us | 400.29 us | 1.09x | 0.97x | 1.19x | 0.51x | 0.29x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.262 ms | 1.808 ms | 4.476 ms | 2.264 ms | 2.634 ms | 2.938 ms | 0.81x | 1.46x | 0.59x | 1.16x | 0.90x |
| `hashmap_u64` | `optimized` | 1.046 ms | 1.054 ms | 1.052 ms | 1.102 ms | 1.101 ms | 1.166 ms | 1.05x | 1.04x | 1.05x | 1.00x | 0.94x |
| `hashmap_str` | `idiomatic` | 391.05 us | 1.640 ms | 324.51 us | 280.64 us | 464.85 us | 733.62 us | 1.19x | 0.28x | 1.43x | 1.66x | 0.63x |
| `hashmap_str` | `optimized` | 165.94 us | 154.71 us | 149.39 us | 240.42 us | 171.93 us | 193.68 us | 1.04x | 1.11x | 1.15x | 0.72x | 0.89x |
| `btree_ordered` | `stdlib` | 4.181 ms | 3.586 ms | 4.335 ms | 4.120 ms | 3.579 ms | 4.994 ms | 0.86x | 1.00x | 0.83x | 0.87x | 0.72x |
| `bitset_ops` | `idiomatic` | 734.28 us | 758.57 us | 2.127 ms | 2.909 ms | 541.46 us | 4.571 ms | 0.74x | 0.71x | 0.25x | 0.19x | 0.12x |
| `bitset_ops` | `optimized` | 562.84 us | 570.30 us | 564.89 us | 465.98 us | 455.19 us | 544.20 us | 0.81x | 0.80x | 0.81x | 0.98x | 0.84x |
| `lru_cache` | `stdlib` | 597.17 us | 667.00 us | 2.628 ms | 908.62 us | 1.375 ms | 865.47 us | 2.30x | 2.06x | 0.52x | 1.51x | 1.59x |
| `fenwick_tree` | `stdlib` | 3.602 ms | 2.771 ms | 3.674 ms | 2.990 ms | 2.735 ms | 2.483 ms | 0.76x | 0.99x | 0.74x | 0.91x | 1.10x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.19 us | 339.90 us | 230.75 us | 206.33 us | 130.92 us | 165.11 us | 1.23x | 0.39x | 0.57x | 0.63x | 0.79x |
| `lu_solve` | `optimized` | 85.98 us | 79.78 us | 69.22 us | 184.84 us | 73.56 us | 114.87 us | 0.86x | 0.92x | 1.06x | 0.40x | 0.64x |
| `conv2d_blur` | `idiomatic` | 260.08 us | 263.25 us | 841.73 us | 558.25 us | 177.16 us | 198.57 us | 0.68x | 0.67x | 0.21x | 0.32x | 0.89x |
| `conv2d_blur` | `optimized` | 113.62 us | 106.11 us | 108.73 us | 187.65 us | 106.64 us | 151.19 us | 0.94x | 1.00x | 0.98x | 0.57x | 0.71x |
| `prefix_hist` | `idiomatic` | 122.22 us | 136.97 us | 704.86 us | 137.05 us | 97.28 us | 179.56 us | 0.80x | 0.71x | 0.14x | 0.71x | 0.54x |
| `prefix_hist` | `optimized` | 94.86 us | 95.06 us | 102.75 us | 89.40 us | 158.83 us | 191.77 us | 1.67x | 1.67x | 1.55x | 1.78x | 0.83x |
| `monte_carlo_pi` | `idiomatic` | 3.787 ms | 3.145 ms | 3.143 ms | 3.912 ms | 1.218 ms | 4.208 ms | 0.32x | 0.39x | 0.39x | 0.31x | 0.29x |
| `monte_carlo_pi` | `optimized` | 1.335 ms | 1.336 ms | 1.333 ms | 2.421 ms | 1.047 ms | 4.194 ms | 0.78x | 0.78x | 0.79x | 0.43x | 0.25x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.779 ms | 1.758 ms | 1.760 ms | 1.768 ms | 1.762 ms | 1.771 ms | 0.99x | 1.00x | 1.00x | 1.00x | 1.00x |
| `crc32` | `optimized` | 320.56 us | 492.31 us | 310.82 us | 290.39 us | 322.80 us | 357.54 us | 1.01x | 0.66x | 1.04x | 1.11x | 0.90x |
| `xxhash64` | `idiomatic` | 57.07 us | 228.82 us | 56.46 us | 196.84 us | 56.27 us | 56.71 us | 0.99x | 0.25x | 1.00x | 0.29x | 0.99x |
| `xxhash64` | `optimized` | 57.49 us | 56.34 us | 56.42 us | 186.63 us | 56.54 us | 56.73 us | 0.98x | 1.00x | 1.00x | 0.30x | 1.00x |
| `varint_codec` | `idiomatic` | 1.080 ms | 1.263 ms | 1.116 ms | 1.239 ms | 1.271 ms | 1.196 ms | 1.18x | 1.01x | 1.14x | 1.03x | 1.06x |
| `varint_codec` | `optimized` | 842.48 us | 848.67 us | 855.62 us | 729.60 us | 901.10 us | 819.50 us | 1.07x | 1.06x | 1.05x | 1.24x | 1.10x |
| `utf8_count` | `idiomatic` | 158.33 us | 184.13 us | 182.00 us | 128.84 us | 152.96 us | 147.88 us | 0.97x | 0.83x | 0.84x | 1.19x | 1.03x |
| `utf8_count` | `optimized` | 23.15 us | 22.30 us | 23.12 us | 50.87 us | 24.95 us | 148.21 us | 1.08x | 1.12x | 1.08x | 0.49x | 0.17x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.78 us | 294.23 us | 309.67 us | 237.69 us | 51.73 us | 304.01 us | 0.18x | 0.18x | 0.17x | 0.22x | 0.17x |
| `knapsack_dp` | `optimized` | 45.09 us | 42.52 us | 40.62 us | 149.26 us | 43.52 us | 225.01 us | 0.97x | 1.02x | 1.07x | 0.29x | 0.19x |
| `edit_distance` | `idiomatic` | 550.42 us | 544.02 us | 521.81 us | 285.92 us | 283.92 us | 291.01 us | 0.52x | 0.52x | 0.54x | 0.99x | 0.98x |
| `edit_distance` | `optimized` | 12.06 us | 11.82 us | 12.24 us | 12.03 us | 13.31 us | 13.52 us | 1.10x | 1.13x | 1.09x | 1.11x | 0.98x |
| `nqueens_bt` | `idiomatic` | 26.608 ms | 28.129 ms | 27.658 ms | 26.991 ms | 35.276 ms | 36.646 ms | 1.33x | 1.25x | 1.28x | 1.31x | 0.96x |
| `nqueens_bt` | `optimized` | 1.712 ms | 1.703 ms | 1.894 ms | 1.665 ms | 1.995 ms | 2.692 ms | 1.17x | 1.17x | 1.05x | 1.20x | 0.74x |
| `astar_grid` | `idiomatic` | 1.479 ms | 1.049 ms | 1.642 ms | 1.382 ms | 1.482 ms | 1.674 ms | 1.00x | 1.41x | 0.90x | 1.07x | 0.89x |
| `astar_grid` | `optimized` | 893.19 us | 855.12 us | 834.14 us | 914.98 us | 1.009 ms | 1.564 ms | 1.13x | 1.18x | 1.21x | 1.10x | 0.65x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.369 ms | 2.492 ms | 2.293 ms | 2.314 ms | 2.637 ms | 2.626 ms | 1.11x | 1.06x | 1.15x | 1.14x | 1.00x |
| `huffman_codec` | `optimized` | 380.45 us | 425.82 us | 412.54 us | 451.96 us | 385.65 us | 504.21 us | 1.01x | 0.91x | 0.93x | 0.85x | 0.76x |
| `hex_codec` | `idiomatic` | 3.216 ms | 3.600 ms | 3.504 ms | 3.376 ms | 3.478 ms | 5.244 ms | 1.08x | 0.97x | 0.99x | 1.03x | 0.66x |
| `hex_codec` | `optimized` | 391.09 us | 409.52 us | 454.28 us | 432.14 us | 176.72 us | 664.29 us | 0.45x | 0.43x | 0.39x | 0.41x | 0.27x |
| `glob_match` | `idiomatic` | 81.246 ms | 115.674 ms | 66.511 ms | 84.977 ms | 37.819 ms | 79.281 ms | 0.47x | 0.33x | 0.57x | 0.45x | 0.48x |
| `glob_match` | `optimized` | 1.507 ms | 1.131 ms | 1.365 ms | 1.260 ms | 1.383 ms | 1.502 ms | 0.92x | 1.22x | 1.01x | 1.10x | 0.92x |
| `ip_cidr_match` | `idiomatic` | 3.063 ms | 3.388 ms | 3.371 ms | 4.919 ms | 5.292 ms | 4.700 ms | 1.73x | 1.56x | 1.57x | 1.08x | 1.13x |
| `ip_cidr_match` | `optimized` | 105.53 us | 112.01 us | 106.78 us | 106.36 us | 105.52 us | 126.14 us | 1.00x | 0.94x | 0.99x | 0.99x | 0.84x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.378 ms | 1.456 ms | 3.324 ms | 1.707 ms | 1.539 ms | 3.513 ms | 0.46x | 1.06x | 0.46x | 0.90x | 0.44x |
| `convex_hull` | `optimized` | 209.65 us | 207.18 us | 239.08 us | 229.20 us | 52.48 us | 261.30 us | 0.25x | 0.25x | 0.22x | 0.23x | 0.20x |
| `aabb_broadphase` | `idiomatic` | 1.575 ms | 2.178 ms | 1.800 ms | 1.890 ms | 297.12 us | 1.911 ms | 0.19x | 0.14x | 0.17x | 0.16x | 0.16x |
| `aabb_broadphase` | `optimized` | 19.68 us | 20.66 us | 19.75 us | 20.20 us | 17.54 us | 25.21 us | 0.89x | 0.85x | 0.89x | 0.87x | 0.70x |
| `kdtree_nn` | `idiomatic` | 29.740 ms | 33.805 ms | 29.270 ms | 27.810 ms | 36.914 ms | 31.927 ms | 1.24x | 1.09x | 1.26x | 1.33x | 1.16x |
| `kdtree_nn` | `optimized` | 1.527 ms | 1.467 ms | 1.551 ms | 1.463 ms | 1.494 ms | 1.441 ms | 0.98x | 1.02x | 0.96x | 1.02x | 1.04x |
| `triangle_raster` | `idiomatic` | 1.002 ms | 1.646 ms | 1.712 ms | 1.585 ms | 2.030 ms | 1.793 ms | 2.03x | 1.23x | 1.19x | 1.28x | 1.13x |
| `triangle_raster` | `optimized` | 316.48 us | 313.88 us | 302.68 us | 849.88 us | 342.03 us | 2.018 ms | 1.08x | 1.09x | 1.13x | 0.40x | 0.17x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.001 ms | 1.074 ms | 1.002 ms | 1.074 ms | 1.098 ms | 1.165 ms | 1.10x | 1.02x | 1.10x | 1.02x | 0.94x |
| `bigint_mul` | `optimized` | 352.66 us | 350.16 us | 313.27 us | 517.85 us | 300.99 us | 767.92 us | 0.85x | 0.86x | 0.96x | 0.58x | 0.39x |
| `game_of_life` | `idiomatic` | 13.316 ms | 26.633 ms | 17.360 ms | 13.193 ms | 14.568 ms | 18.547 ms | 1.09x | 0.55x | 0.84x | 1.10x | 0.79x |
| `game_of_life` | `optimized` | 99.56 us | 94.18 us | 95.55 us | 441.27 us | 55.61 us | 365.70 us | 0.56x | 0.59x | 0.58x | 0.13x | 0.15x |
| `sparse_spmv` | `idiomatic` | 1.694 ms | 2.787 ms | 1.879 ms | 3.514 ms | 2.705 ms | 2.587 ms | 1.60x | 0.97x | 1.44x | 0.77x | 1.05x |
| `sparse_spmv` | `optimized` | 551.84 us | 556.78 us | 546.00 us | 1.203 ms | 574.48 us | 1.090 ms | 1.04x | 1.03x | 1.05x | 0.48x | 0.53x |
| `bloom_filter` | `idiomatic` | 1.248 ms | 1.287 ms | 1.209 ms | 1.331 ms | 666.96 us | 1.609 ms | 0.53x | 0.52x | 0.55x | 0.50x | 0.41x |
| `bloom_filter` | `optimized` | 563.92 us | 558.96 us | 675.32 us | 718.84 us | 647.90 us | 819.05 us | 1.15x | 1.16x | 0.96x | 0.90x | 0.79x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew, dew_cc).
