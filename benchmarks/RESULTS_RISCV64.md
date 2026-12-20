# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim.

## Environment & Compiler Configuration

- **CPU**: `sifive,u74-mc (1500000 kHz)`
- **C**: `clang version 22.1.8` (`zig cc -target riscv64-linux-musl -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`--target riscv64gc-unknown-linux-musl -C opt-level=3 -C lto=fat -C codegen-units=1 -C target-feature=+crt-static`)
- **Zig**: `0.17.1` (`zig build-exe -target riscv64-linux-musl -OReleaseFast`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2` via `zig cc -target riscv64-linux-musl`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=riscv64 --os=linux` (RV64GC, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=riscv64 --os=linux` (direct-to-SSA C99 + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 3. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 0.8292× | 60 |
| Rust | 99 | 0.7545× | 63 |
| Zig | 99 | 0.7962× | 56 |
| Upstream Goose | 99 | 0.6264× | 79 |
| Dewdrop C (`dew cc`) | 99 | 0.6500× | 82 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.10x | 1.04x | 1.32x | 0.83x | 1.28x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.09x | 1.08x | 1.71x | 1.12x | 1.31x |
| Best-Case Optimized | 48 | 1.00x | 1.11x | 1.00x | 1.01x | 0.60x | 1.24x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 0.82x | 1.14x | 0.67x | 1.21x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.07x | 1.42x | 0.73x | 1.08x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 1.13x | 1.10x | 0.97x | 1.32x |
| Sorting & Substring Search | 8 | 1.00x | 1.01x | 1.42x | 1.93x | 0.71x | 2.10x |
| Graph Algorithms | 6 | 1.00x | 1.04x | 1.15x | 2.41x | 1.02x | 1.16x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.05x | 1.88x | 0.99x | 1.25x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 0.80x | 0.46x | 0.65x | 1.15x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.25x | 1.00x | 1.19x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 0.87x | 0.48x | 0.83x | 1.27x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.45x | 0.78x | 1.27x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.30x | 1.99x | 0.86x | 1.17x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.18x | 0.99x | 2.77x | 0.90x | 1.35x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 136 ms / 1672.4 KiB | 2172 ms / 2767.7 KiB | 707 ms / 1493.4 KiB | 1079 ms / 2487.4 KiB | 45 ms / 254.2 KiB | 36 ms / 115.5 KiB |
| `02_int_crypto` | 208 ms / 1721.5 KiB | 1965 ms / 2762.2 KiB | 799 ms / 1516.6 KiB | 530 ms / 2498.7 KiB | 16 ms / 214.2 KiB | 30 ms / 120.0 KiB |
| `03_parsing_codecs` | 180 ms / 1692.3 KiB | 1894 ms / 2785.6 KiB | 1504 ms / 1881.9 KiB | 445 ms / 2475.9 KiB | 22 ms / 246.2 KiB | 23 ms / 119.8 KiB |
| `04_sorting_search` | 136 ms / 1669.4 KiB | 1907 ms / 2779.8 KiB | 919 ms / 1512.1 KiB | 518 ms / 2510.6 KiB | 91 ms / 462.0 KiB | 20 ms / 111.8 KiB |
| `05_graphs` | 145 ms / 1673.6 KiB | 1829 ms / 2765.7 KiB | 679 ms / 1487.5 KiB | 578 ms / 2482.7 KiB | 28 ms / 278.2 KiB | 22 ms / 111.8 KiB |
| `06_stdlib_collections` | 201 ms / 1696.2 KiB | 2180 ms / 2803.0 KiB | 949 ms / 1573.3 KiB | 655 ms / 2508.9 KiB | 21 ms / 266.2 KiB | 28 ms / 127.9 KiB |
| `07_numerical_linalg` | 130 ms / 1665.3 KiB | 1854 ms / 2757.4 KiB | 533 ms / 1386.1 KiB | 571 ms / 2469.2 KiB | 13 ms / 210.2 KiB | 23 ms / 115.8 KiB |
| `08_codecs_hashing` | 134 ms / 1672.4 KiB | 1972 ms / 2775.4 KiB | 531 ms / 1372.1 KiB | 494 ms / 2472.1 KiB | 12 ms / 206.2 KiB | 24 ms / 115.6 KiB |
| `09_dp_search` | 135 ms / 1680.5 KiB | 1785 ms / 2763.5 KiB | 603 ms / 1404.1 KiB | 532 ms / 2491.2 KiB | 12 ms / 210.2 KiB | 24 ms / 115.8 KiB |
| `10_text_encoding` | 183 ms / 1675.5 KiB | 1933 ms / 2791.4 KiB | 633 ms / 1437.3 KiB | 879 ms / 2590.0 KiB | 18 ms / 250.2 KiB | 24 ms / 116.2 KiB |
| `11_geometry_spatial` | 171 ms / 1677.4 KiB | 2018 ms / 2783.1 KiB | 10592 ms / 5435.9 KiB | 682 ms / 2548.5 KiB | 31 ms / 322.2 KiB | 24 ms / 115.6 KiB |
| `12_math_sim` | 175 ms / 1694.0 KiB | 1997 ms / 2767.7 KiB | 649 ms / 1431.6 KiB | 464 ms / 2481.1 KiB | 14 ms / 226.2 KiB | 27 ms / 119.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.683 ms | 61.613 ms | 67.697 ms | 77.568 ms | 78.378 ms | 115.575 ms | 1.12x | 1.27x | 1.16x | 1.01x | 0.68x |
| `nbody` | `optimized` | 69.726 ms | 61.609 ms | 68.441 ms | 62.817 ms | 42.182 ms | 115.603 ms | 0.60x | 0.68x | 0.62x | 0.67x | 0.36x |
| `mandelbrot` | `idiomatic` | 98.677 ms | 119.436 ms | 119.445 ms | 119.441 ms | 98.467 ms | 98.517 ms | 1.00x | 0.82x | 0.82x | 0.82x | 1.00x |
| `mandelbrot` | `optimized` | 9.767 ms | 10.960 ms | 7.037 ms | 6.386 ms | 7.685 ms | 10.759 ms | 0.79x | 0.70x | 1.09x | 1.20x | 0.71x |
| `matmul` | `idiomatic` | 29.312 ms | 39.834 ms | 40.586 ms | 138.359 ms | 30.049 ms | 34.883 ms | 1.03x | 0.75x | 0.74x | 0.22x | 0.86x |
| `matmul` | `optimized` | 31.878 ms | 39.819 ms | 9.368 ms | 34.537 ms | 5.515 ms | 36.001 ms | 0.17x | 0.14x | 0.59x | 0.16x | 0.15x |
| `spectral_norm` | `idiomatic` | 273.476 ms | 309.733 ms | 303.342 ms | 321.469 ms | 264.947 ms | 303.336 ms | 0.97x | 0.86x | 0.87x | 0.82x | 0.87x |
| `spectral_norm` | `optimized` | 273.470 ms | 309.723 ms | 259.250 ms | 297.831 ms | 55.826 ms | 303.332 ms | 0.20x | 0.18x | 0.22x | 0.19x | 0.18x |
| `raytrace_spheres` | `idiomatic` | 12.101 ms | 10.916 ms | 11.084 ms | 13.784 ms | 12.614 ms | 14.006 ms | 1.04x | 1.16x | 1.14x | 0.92x | 0.90x |
| `raytrace_spheres` | `optimized` | 12.097 ms | 10.919 ms | 5.128 ms | 7.582 ms | 11.286 ms | 14.003 ms | 0.93x | 1.03x | 2.20x | 1.49x | 0.81x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 21.141 ms | 23.297 ms | 19.060 ms | 17.927 ms | 17.807 ms | 24.480 ms | 0.84x | 0.76x | 0.93x | 0.99x | 0.73x |
| `sieve` | `optimized` | 5.365 ms | 23.577 ms | 4.611 ms | 4.620 ms | 2.417 ms | 5.347 ms | 0.45x | 0.10x | 0.52x | 0.52x | 0.45x |
| `sha256` | `idiomatic` | 8.210 ms | 7.901 ms | 7.843 ms | 7.864 ms | 6.253 ms | 8.023 ms | 0.76x | 0.79x | 0.80x | 0.80x | 0.78x |
| `sha256` | `optimized` | 7.609 ms | 6.848 ms | 7.930 ms | 8.111 ms | 6.240 ms | 8.707 ms | 0.82x | 0.91x | 0.79x | 0.77x | 0.72x |
| `chacha20` | `idiomatic` | 11.316 ms | 10.804 ms | 11.325 ms | 11.326 ms | 8.595 ms | 10.746 ms | 0.76x | 0.80x | 0.76x | 0.76x | 0.80x |
| `chacha20` | `optimized` | 11.315 ms | 10.805 ms | 43.342 ms | 24.133 ms | 7.237 ms | 10.779 ms | 0.64x | 0.67x | 0.17x | 0.30x | 0.67x |
| `fft` | `idiomatic` | 2.530 ms | 2.157 ms | 2.999 ms | 9.563 ms | 2.500 ms | 4.157 ms | 0.99x | 1.16x | 0.83x | 0.26x | 0.60x |
| `fft` | `optimized` | 3.333 ms | 2.156 ms | 1.678 ms | 9.376 ms | 2.363 ms | 3.130 ms | 0.71x | 1.10x | 1.41x | 0.25x | 0.75x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 984.88 us | 1.158 ms | 671.60 us | 1.111 ms | 1.083 ms | 1.021 ms | 1.10x | 0.93x | 1.61x | 0.97x | 1.06x |
| `json_parse` | `optimized` | 985.52 us | 1.159 ms | 3.005 ms | 625.51 us | 714.29 us | 1.021 ms | 0.72x | 0.62x | 0.24x | 1.14x | 0.70x |
| `csv_parse` | `idiomatic` | 5.934 ms | 5.954 ms | 5.097 ms | 5.362 ms | 4.738 ms | 5.694 ms | 0.80x | 0.80x | 0.93x | 0.88x | 0.83x |
| `csv_parse` | `optimized` | 5.933 ms | 5.452 ms | 10.315 ms | 4.095 ms | 4.782 ms | 5.691 ms | 0.81x | 0.88x | 0.46x | 1.17x | 0.84x |
| `base64` | `idiomatic` | 2.344 ms | 2.606 ms | 2.313 ms | 3.101 ms | 2.620 ms | 3.452 ms | 1.12x | 1.01x | 1.13x | 0.84x | 0.76x |
| `base64` | `optimized` | 2.283 ms | 2.120 ms | 2.338 ms | 2.741 ms | 1.542 ms | 2.646 ms | 0.68x | 0.73x | 0.66x | 0.56x | 0.58x |
| `lz_compress` | `idiomatic` | 1.746 ms | 2.429 ms | 1.867 ms | 2.504 ms | 2.128 ms | 2.454 ms | 1.22x | 0.88x | 1.14x | 0.85x | 0.87x |
| `lz_compress` | `optimized` | 1.888 ms | 1.977 ms | 1.848 ms | 1.889 ms | 2.267 ms | 2.569 ms | 1.20x | 1.15x | 1.23x | 1.20x | 0.88x |
| `expr_eval` | `idiomatic` | 3.824 ms | 3.770 ms | 3.656 ms | 9.410 ms | 4.355 ms | 13.938 ms | 1.14x | 1.16x | 1.19x | 0.46x | 0.31x |
| `expr_eval` | `optimized` | 2.574 ms | 2.520 ms | 2.798 ms | 2.571 ms | 2.989 ms | 3.431 ms | 1.16x | 1.19x | 1.07x | 1.16x | 0.87x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.979 ms | 11.303 ms | 41.581 ms | 61.625 ms | 12.089 ms | 17.058 ms | 1.01x | 1.07x | 0.29x | 0.20x | 0.71x |
| `sort_u64` | `optimized` | 7.985 ms | 7.543 ms | 8.104 ms | 15.217 ms | 7.008 ms | 11.683 ms | 0.88x | 0.93x | 0.86x | 0.46x | 0.60x |
| `sort_u32` | `idiomatic` | 10.138 ms | 9.943 ms | 24.105 ms | 31.456 ms | 10.640 ms | 15.219 ms | 1.05x | 1.07x | 0.44x | 0.34x | 0.70x |
| `sort_u32` | `optimized` | 8.705 ms | 8.309 ms | 8.702 ms | 11.374 ms | 6.630 ms | 10.644 ms | 0.76x | 0.80x | 0.76x | 0.58x | 0.62x |
| `binary_search` | `idiomatic` | 24.456 ms | 22.985 ms | 23.417 ms | 40.467 ms | 25.082 ms | 27.361 ms | 1.03x | 1.09x | 1.07x | 0.62x | 0.92x |
| `binary_search` | `optimized` | 22.607 ms | 22.105 ms | 22.968 ms | 41.763 ms | 8.197 ms | 24.616 ms | 0.36x | 0.37x | 0.36x | 0.20x | 0.33x |
| `string_search` | `idiomatic` | 31.368 ms | 37.303 ms | 29.836 ms | 29.970 ms | 34.382 ms | 278.997 ms | 1.10x | 0.92x | 1.15x | 1.15x | 0.12x |
| `string_search` | `optimized` | 31.087 ms | 37.385 ms | 65.387 ms | 52.287 ms | 6.795 ms | 279.050 ms | 0.22x | 0.18x | 0.10x | 0.13x | 0.02x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.469 ms | 5.477 ms | 4.419 ms | 17.598 ms | 6.805 ms | 4.716 ms | 1.52x | 1.24x | 1.54x | 0.39x | 1.44x |
| `dijkstra` | `optimized` | 3.644 ms | 3.570 ms | 3.586 ms | 9.543 ms | 2.247 ms | 3.894 ms | 0.62x | 0.63x | 0.63x | 0.24x | 0.58x |
| `kruskal_mst` | `idiomatic` | 8.297 ms | 8.585 ms | 26.453 ms | 39.278 ms | 9.678 ms | 13.808 ms | 1.17x | 1.13x | 0.37x | 0.25x | 0.70x |
| `kruskal_mst` | `optimized` | 4.913 ms | 4.851 ms | 5.088 ms | 9.327 ms | 4.360 ms | 5.398 ms | 0.89x | 0.90x | 0.86x | 0.47x | 0.81x |
| `graph_scc_bfs` | `idiomatic` | 4.291 ms | 4.652 ms | 3.360 ms | 5.270 ms | 4.979 ms | 4.181 ms | 1.16x | 1.07x | 1.48x | 0.94x | 1.19x |
| `graph_scc_bfs` | `optimized` | 2.163 ms | 2.031 ms | 1.959 ms | 3.761 ms | 2.148 ms | 2.652 ms | 0.99x | 1.06x | 1.10x | 0.57x | 0.81x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 38.917 ms | 28.504 ms | 31.799 ms | 44.512 ms | 56.347 ms | 36.454 ms | 1.45x | 1.98x | 1.77x | 1.27x | 1.55x |
| `hashmap_u64` | `optimized` | 22.810 ms | 22.883 ms | 23.094 ms | 29.979 ms | 14.240 ms | 25.019 ms | 0.62x | 0.62x | 0.62x | 0.47x | 0.57x |
| `hashmap_str` | `idiomatic` | 6.825 ms | 24.483 ms | 7.152 ms | 8.977 ms | 30.756 ms | 11.102 ms | 4.51x | 1.26x | 4.30x | 3.43x | 2.77x |
| `hashmap_str` | `optimized` | 2.312 ms | 2.216 ms | 2.257 ms | 4.750 ms | 1.575 ms | 2.987 ms | 0.68x | 0.71x | 0.70x | 0.33x | 0.53x |
| `btree_ordered` | `stdlib` | 21.460 ms | 25.457 ms | 20.200 ms | 51.992 ms | 37.864 ms | 39.645 ms | 1.76x | 1.49x | 1.87x | 0.73x | 0.96x |
| `bitset_ops` | `idiomatic` | 21.578 ms | 24.138 ms | 21.540 ms | 36.471 ms | 17.013 ms | 23.181 ms | 0.79x | 0.70x | 0.79x | 0.47x | 0.73x |
| `bitset_ops` | `optimized` | 2.251 ms | 24.059 ms | 1.932 ms | 8.579 ms | 95.18 us | 2.940 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.03x |
| `lru_cache` | `stdlib` | 7.503 ms | 12.753 ms | 17.178 ms | 16.390 ms | 39.362 ms | 9.467 ms | 5.25x | 3.09x | 2.29x | 2.40x | 4.16x |
| `fenwick_tree` | `stdlib` | 27.412 ms | 27.855 ms | 27.444 ms | 58.434 ms | 29.901 ms | 28.750 ms | 1.09x | 1.07x | 1.09x | 0.51x | 1.04x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.501 ms | 11.589 ms | 11.264 ms | 32.498 ms | 8.360 ms | 12.162 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.69x |
| `lu_solve` | `optimized` | 7.872 ms | 11.589 ms | 3.787 ms | 25.913 ms | 5.840 ms | 9.517 ms | 0.74x | 0.50x | 1.54x | 0.23x | 0.61x |
| `conv2d_blur` | `idiomatic` | 10.326 ms | 9.831 ms | 10.733 ms | 34.879 ms | 9.227 ms | 16.045 ms | 0.89x | 0.94x | 0.86x | 0.26x | 0.58x |
| `conv2d_blur` | `optimized` | 8.169 ms | 9.829 ms | 5.915 ms | 19.375 ms | 7.614 ms | 11.159 ms | 0.93x | 0.77x | 1.29x | 0.39x | 0.68x |
| `prefix_hist` | `idiomatic` | 11.896 ms | 5.730 ms | 6.766 ms | 6.974 ms | 4.178 ms | 8.982 ms | 0.35x | 0.73x | 0.62x | 0.60x | 0.47x |
| `prefix_hist` | `optimized` | 2.190 ms | 5.730 ms | 2.284 ms | 5.387 ms | 2.366 ms | 2.604 ms | 1.08x | 0.41x | 1.04x | 0.44x | 0.91x |
| `monte_carlo_pi` | `idiomatic` | 52.043 ms | 49.376 ms | 52.045 ms | 52.045 ms | 21.771 ms | 50.000 ms | 0.42x | 0.44x | 0.42x | 0.42x | 0.44x |
| `monte_carlo_pi` | `optimized` | 52.044 ms | 49.379 ms | 31.861 ms | 750.0 ns | 17.348 ms | 50.001 ms | 0.33x | 0.35x | 0.54x | 23131.31x | 0.35x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.477 ms | 6.483 ms | 6.477 ms | 11.379 ms | 6.828 ms | 7.176 ms | 1.05x | 1.05x | 1.05x | 0.60x | 0.95x |
| `crc32` | `optimized` | 2.976 ms | 2.633 ms | 2.977 ms | 7.620 ms | 2.952 ms | 4.686 ms | 0.99x | 1.12x | 0.99x | 0.39x | 0.63x |
| `xxhash64` | `idiomatic` | 2.080 ms | 3.550 ms | 1.992 ms | 2.081 ms | 2.978 ms | 2.451 ms | 1.43x | 0.84x | 1.49x | 1.43x | 1.21x |
| `xxhash64` | `optimized` | 2.188 ms | 1.755 ms | 2.210 ms | 2.541 ms | 1.161 ms | 2.802 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.41x |
| `varint_codec` | `idiomatic` | 4.553 ms | 6.605 ms | 4.700 ms | 8.268 ms | 5.918 ms | 5.446 ms | 1.30x | 0.90x | 1.26x | 0.72x | 1.09x |
| `varint_codec` | `optimized` | 7.862 ms | 8.240 ms | 7.879 ms | 8.230 ms | 9.020 ms | 8.911 ms | 1.15x | 1.09x | 1.14x | 1.10x | 1.01x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.662 ms | 1.667 ms | 1.672 ms | 1.870 ms | 1.792 ms | 1.12x | 1.13x | 1.12x | 1.12x | 1.04x |
| `utf8_count` | `optimized` | 1.657 ms | 1.661 ms | 4.804 ms | 1.017 ms | 1.215 ms | 1.792 ms | 0.73x | 0.73x | 0.25x | 1.20x | 0.68x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.700 ms | 4.246 ms | 3.078 ms | 9.007 ms | 3.182 ms | 4.080 ms | 0.86x | 0.75x | 1.03x | 0.35x | 0.78x |
| `knapsack_dp` | `optimized` | 2.948 ms | 4.247 ms | 1.427 ms | 6.556 ms | 1.674 ms | 3.140 ms | 0.57x | 0.39x | 1.17x | 0.26x | 0.53x |
| `edit_distance` | `idiomatic` | 4.017 ms | 2.812 ms | 3.957 ms | 3.943 ms | 3.221 ms | 3.388 ms | 0.80x | 1.15x | 0.81x | 0.82x | 0.95x |
| `edit_distance` | `optimized` | 101.15 us | 92.75 us | 100.82 us | 100.26 us | 75.50 us | 105.46 us | 0.75x | 0.81x | 0.75x | 0.75x | 0.72x |
| `nqueens_bt` | `idiomatic` | 102.842 ms | 104.546 ms | 85.617 ms | 93.987 ms | 117.383 ms | 143.947 ms | 1.14x | 1.12x | 1.37x | 1.25x | 0.82x |
| `nqueens_bt` | `optimized` | 9.978 ms | 9.319 ms | 10.203 ms | 750.0 ns | 9.228 ms | 26.530 ms | 0.92x | 0.99x | 0.90x | 12303.82x | 0.35x |
| `astar_grid` | `idiomatic` | 7.616 ms | 6.012 ms | 7.274 ms | 23.484 ms | 11.283 ms | 10.114 ms | 1.48x | 1.88x | 1.55x | 0.48x | 1.12x |
| `astar_grid` | `optimized` | 5.590 ms | 5.336 ms | 5.605 ms | 15.136 ms | 2.827 ms | 7.543 ms | 0.51x | 0.53x | 0.50x | 0.19x | 0.37x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.159 ms | 10.097 ms | 9.309 ms | 16.370 ms | 13.325 ms | 10.792 ms | 1.31x | 1.32x | 1.43x | 0.81x | 1.23x |
| `huffman_codec` | `optimized` | 2.312 ms | 2.308 ms | 2.306 ms | 4.581 ms | 1.784 ms | 3.098 ms | 0.77x | 0.77x | 0.77x | 0.39x | 0.58x |
| `hex_codec` | `idiomatic` | 22.838 ms | 21.304 ms | 21.405 ms | 15.993 ms | 20.525 ms | 45.068 ms | 0.90x | 0.96x | 0.96x | 1.28x | 0.46x |
| `hex_codec` | `optimized` | 9.574 ms | 9.250 ms | 9.676 ms | 15.758 ms | 3.683 ms | 12.216 ms | 0.38x | 0.40x | 0.38x | 0.23x | 0.30x |
| `glob_match` | `idiomatic` | 594.650 ms | 925.717 ms | 853.736 ms | 1.242 s | 1.070 s | 905.932 ms | 1.80x | 1.16x | 1.25x | 0.86x | 1.18x |
| `glob_match` | `optimized` | 14.504 ms | 10.779 ms | 11.881 ms | 14.277 ms | 2.856 ms | 16.634 ms | 0.20x | 0.26x | 0.24x | 0.20x | 0.17x |
| `ip_cidr_match` | `idiomatic` | 22.463 ms | 24.337 ms | 23.558 ms | 45.595 ms | 27.412 ms | 25.504 ms | 1.22x | 1.13x | 1.16x | 0.60x | 1.07x |
| `ip_cidr_match` | `optimized` | 3.679 ms | 3.584 ms | 3.414 ms | 4.619 ms | 3.190 ms | 3.424 ms | 0.87x | 0.89x | 0.93x | 0.69x | 0.93x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.090 ms | 11.130 ms | 30.186 ms | 51.037 ms | 12.943 ms | 15.579 ms | 1.17x | 1.16x | 0.43x | 0.25x | 0.83x |
| `convex_hull` | `optimized` | 2.271 ms | 2.308 ms | 2.663 ms | 3.849 ms | 1.531 ms | 2.044 ms | 0.67x | 0.66x | 0.58x | 0.40x | 0.75x |
| `aabb_broadphase` | `idiomatic` | 11.217 ms | 12.081 ms | 10.087 ms | 23.911 ms | 10.174 ms | 14.683 ms | 0.91x | 0.84x | 1.01x | 0.43x | 0.69x |
| `aabb_broadphase` | `optimized` | 442.12 us | 313.20 us | 419.82 us | 534.80 us | 221.91 us | 514.30 us | 0.50x | 0.71x | 0.53x | 0.41x | 0.43x |
| `kdtree_nn` | `idiomatic` | 279.402 ms | 301.927 ms | 271.285 ms | 435.304 ms | 597.074 ms | 325.930 ms | 2.14x | 1.98x | 2.20x | 1.37x | 1.83x |
| `kdtree_nn` | `optimized` | 7.459 ms | 8.272 ms | 7.365 ms | 10.659 ms | 4.096 ms | 8.210 ms | 0.55x | 0.50x | 0.56x | 0.38x | 0.50x |
| `triangle_raster` | `idiomatic` | 11.235 ms | 12.723 ms | 12.146 ms | 18.963 ms | 12.215 ms | 14.167 ms | 1.09x | 0.96x | 1.01x | 0.64x | 0.86x |
| `triangle_raster` | `optimized` | 11.294 ms | 12.724 ms | 32.095 ms | 37.311 ms | 7.511 ms | 13.079 ms | 0.67x | 0.59x | 0.23x | 0.20x | 0.57x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.344 ms | 12.801 ms | 11.339 ms | 35.226 ms | 12.751 ms | 17.192 ms | 1.12x | 1.00x | 1.12x | 0.36x | 0.74x |
| `bigint_mul` | `optimized` | 5.676 ms | 5.067 ms | 5.685 ms | 40.994 ms | 4.713 ms | 9.297 ms | 0.83x | 0.93x | 0.83x | 0.11x | 0.51x |
| `game_of_life` | `idiomatic` | 120.226 ms | 161.325 ms | 105.008 ms | 108.091 ms | 103.604 ms | 164.651 ms | 0.86x | 0.64x | 0.99x | 0.96x | 0.63x |
| `game_of_life` | `optimized` | 2.526 ms | 1.935 ms | 2.525 ms | 4.413 ms | 2.385 ms | 2.444 ms | 0.94x | 1.23x | 0.94x | 0.54x | 0.98x |
| `sparse_spmv` | `idiomatic` | 109.776 ms | 139.834 ms | 126.889 ms | 384.945 ms | 139.193 ms | 113.250 ms | 1.27x | 1.00x | 1.10x | 0.36x | 1.23x |
| `sparse_spmv` | `optimized` | 34.649 ms | 139.855 ms | 33.229 ms | 122.003 ms | 8.036 ms | 35.978 ms | 0.23x | 0.06x | 0.24x | 0.07x | 0.22x |
| `bloom_filter` | `idiomatic` | 6.998 ms | 6.716 ms | 6.737 ms | 14.256 ms | 10.616 ms | 12.470 ms | 1.52x | 1.58x | 1.58x | 0.74x | 0.85x |
| `bloom_filter` | `optimized` | 5.832 ms | 4.430 ms | 5.554 ms | 22.676 ms | 7.255 ms | 10.242 ms | 1.24x | 1.64x | 1.31x | 0.32x | 0.71x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew, dew_cc).
