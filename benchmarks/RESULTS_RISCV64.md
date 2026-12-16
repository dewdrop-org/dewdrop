# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim.

## Environment & Compiler Configuration

- **CPU**: `StarFive VisionFive 2 · SiFive U74-MC RV64GC @ 1.50 GHz (DietPi Linux)`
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
| Clang C | 99 | 0.8306× | 63 |
| Rust | 99 | 0.7553× | 65 |
| Zig | 99 | 0.7977× | 56 |
| Upstream Goose | 99 | 0.6276× | 77 |
| Dewdrop C (`dew cc`) | 99 | 0.5368× | 87 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.10x | 1.04x | 1.32x | 0.83x | 1.55x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.09x | 1.08x | 1.71x | 1.12x | 1.52x |
| Best-Case Optimized | 48 | 1.00x | 1.11x | 1.00x | 1.01x | 0.60x | 1.57x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 0.82x | 1.13x | 0.67x | 1.59x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.08x | 1.43x | 0.73x | 1.69x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.07x | 1.13x | 1.10x | 0.98x | 1.97x |
| Sorting & Substring Search | 8 | 1.00x | 1.01x | 1.41x | 1.94x | 0.69x | 1.53x |
| Graph Algorithms | 6 | 1.00x | 1.05x | 1.16x | 2.42x | 1.01x | 1.25x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.05x | 1.88x | 0.99x | 1.48x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 0.80x | 0.46x | 0.65x | 1.39x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.25x | 1.00x | 1.86x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 0.87x | 0.48x | 0.84x | 1.36x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.45x | 0.77x | 1.62x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.30x | 1.99x | 0.90x | 1.45x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.18x | 0.98x | 2.77x | 0.90x | 1.36x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 23 ms / 1672.3 KiB | 1604 ms / 2767.6 KiB | 649 ms / 1493.4 KiB | 485 ms / 2487.3 KiB | 14 ms / 254.2 KiB | 24 ms / 119.5 KiB |
| `02_int_crypto` | 25 ms / 1721.5 KiB | 1585 ms / 2762.1 KiB | 753 ms / 1516.5 KiB | 510 ms / 2498.6 KiB | 16 ms / 214.2 KiB | 32 ms / 120.0 KiB |
| `03_parsing_codecs` | 23 ms / 1692.2 KiB | 1693 ms / 2785.5 KiB | 1392 ms / 1881.8 KiB | 424 ms / 2475.8 KiB | 21 ms / 246.2 KiB | 23 ms / 119.8 KiB |
| `04_sorting_search` | 24 ms / 1669.4 KiB | 1682 ms / 2779.8 KiB | 838 ms / 1512.1 KiB | 486 ms / 2510.5 KiB | 40 ms / 462.0 KiB | 21 ms / 111.8 KiB |
| `05_graphs` | 24 ms / 1673.5 KiB | 1594 ms / 2765.6 KiB | 629 ms / 1487.5 KiB | 534 ms / 2482.6 KiB | 27 ms / 278.2 KiB | 23 ms / 111.8 KiB |
| `06_stdlib_collections` | 24 ms / 1696.2 KiB | 1851 ms / 2802.9 KiB | 855 ms / 1573.2 KiB | 589 ms / 2508.7 KiB | 18 ms / 266.2 KiB | 26 ms / 127.9 KiB |
| `07_numerical_linalg` | 25 ms / 1665.3 KiB | 1528 ms / 2757.4 KiB | 497 ms / 1386.1 KiB | 488 ms / 2469.1 KiB | 11 ms / 210.2 KiB | 24 ms / 115.8 KiB |
| `08_codecs_hashing` | 24 ms / 1672.4 KiB | 1599 ms / 2775.3 KiB | 495 ms / 1372.0 KiB | 470 ms / 2471.9 KiB | 13 ms / 206.2 KiB | 21 ms / 111.6 KiB |
| `09_dp_search` | 23 ms / 1680.4 KiB | 1599 ms / 2763.5 KiB | 568 ms / 1404.0 KiB | 511 ms / 2491.1 KiB | 13 ms / 210.2 KiB | 21 ms / 111.8 KiB |
| `10_text_encoding` | 24 ms / 1675.4 KiB | 1706 ms / 2791.3 KiB | 593 ms / 1437.2 KiB | 841 ms / 2589.8 KiB | 17 ms / 250.2 KiB | 25 ms / 116.2 KiB |
| `11_geometry_spatial` | 23 ms / 1677.3 KiB | 1652 ms / 2783.1 KiB | 8552 ms / 5435.8 KiB | 653 ms / 2548.3 KiB | 29 ms / 322.2 KiB | 25 ms / 115.6 KiB |
| `12_math_sim` | 24 ms / 1693.9 KiB | 1650 ms / 2767.6 KiB | 584 ms / 1431.5 KiB | 422 ms / 2481.0 KiB | 13 ms / 226.2 KiB | 26 ms / 115.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.689 ms | 61.616 ms | 67.716 ms | 77.611 ms | 78.220 ms | 122.357 ms | 1.12x | 1.27x | 1.16x | 1.01x | 0.64x |
| `nbody` | `optimized` | 69.704 ms | 61.615 ms | 68.443 ms | 62.815 ms | 42.183 ms | 122.307 ms | 0.61x | 0.68x | 0.62x | 0.67x | 0.34x |
| `mandelbrot` | `idiomatic` | 98.679 ms | 119.440 ms | 119.447 ms | 119.437 ms | 98.465 ms | 99.166 ms | 1.00x | 0.82x | 0.82x | 0.82x | 0.99x |
| `mandelbrot` | `optimized` | 9.769 ms | 10.960 ms | 7.038 ms | 6.387 ms | 7.685 ms | 10.965 ms | 0.79x | 0.70x | 1.09x | 1.20x | 0.70x |
| `matmul` | `idiomatic` | 31.862 ms | 39.861 ms | 40.585 ms | 137.912 ms | 30.464 ms | 36.754 ms | 0.96x | 0.76x | 0.75x | 0.22x | 0.83x |
| `matmul` | `optimized` | 30.762 ms | 39.828 ms | 9.358 ms | 34.533 ms | 5.518 ms | 37.424 ms | 0.18x | 0.14x | 0.59x | 0.16x | 0.15x |
| `spectral_norm` | `idiomatic` | 273.470 ms | 309.773 ms | 303.347 ms | 321.458 ms | 264.978 ms | 454.736 ms | 0.97x | 0.86x | 0.87x | 0.82x | 0.58x |
| `spectral_norm` | `optimized` | 273.473 ms | 309.739 ms | 259.254 ms | 297.809 ms | 55.803 ms | 454.768 ms | 0.20x | 0.18x | 0.22x | 0.19x | 0.12x |
| `raytrace_spheres` | `idiomatic` | 12.097 ms | 10.917 ms | 11.087 ms | 13.782 ms | 12.516 ms | 33.584 ms | 1.03x | 1.15x | 1.13x | 0.91x | 0.37x |
| `raytrace_spheres` | `optimized` | 12.097 ms | 10.918 ms | 5.131 ms | 7.581 ms | 11.462 ms | 33.584 ms | 0.95x | 1.05x | 2.23x | 1.51x | 0.34x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 20.920 ms | 23.334 ms | 19.189 ms | 17.919 ms | 17.718 ms | 25.439 ms | 0.85x | 0.76x | 0.92x | 0.99x | 0.70x |
| `sieve` | `optimized` | 5.364 ms | 23.352 ms | 4.611 ms | 4.619 ms | 2.498 ms | 5.851 ms | 0.47x | 0.11x | 0.54x | 0.54x | 0.43x |
| `sha256` | `idiomatic` | 8.208 ms | 7.904 ms | 7.842 ms | 7.865 ms | 6.277 ms | 8.624 ms | 0.76x | 0.79x | 0.80x | 0.80x | 0.73x |
| `sha256` | `optimized` | 7.619 ms | 6.856 ms | 7.935 ms | 8.111 ms | 6.149 ms | 10.335 ms | 0.81x | 0.90x | 0.77x | 0.76x | 0.59x |
| `chacha20` | `idiomatic` | 11.315 ms | 10.804 ms | 11.324 ms | 11.326 ms | 8.650 ms | 50.178 ms | 0.76x | 0.80x | 0.76x | 0.76x | 0.17x |
| `chacha20` | `optimized` | 11.317 ms | 10.803 ms | 43.342 ms | 24.133 ms | 7.271 ms | 50.177 ms | 0.64x | 0.67x | 0.17x | 0.30x | 0.14x |
| `fft` | `idiomatic` | 2.527 ms | 2.154 ms | 3.001 ms | 9.563 ms | 2.507 ms | 4.273 ms | 0.99x | 1.16x | 0.84x | 0.26x | 0.59x |
| `fft` | `optimized` | 3.337 ms | 2.154 ms | 1.683 ms | 9.374 ms | 2.374 ms | 3.549 ms | 0.71x | 1.10x | 1.41x | 0.25x | 0.67x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 980.51 us | 1.167 ms | 672.97 us | 1.109 ms | 1.149 ms | 1.582 ms | 1.17x | 0.98x | 1.71x | 1.04x | 0.73x |
| `json_parse` | `optimized` | 982.37 us | 1.162 ms | 3.004 ms | 624.63 us | 717.11 us | 1.588 ms | 0.73x | 0.62x | 0.24x | 1.15x | 0.45x |
| `csv_parse` | `idiomatic` | 5.934 ms | 5.954 ms | 5.096 ms | 5.425 ms | 4.674 ms | 8.820 ms | 0.79x | 0.79x | 0.92x | 0.86x | 0.53x |
| `csv_parse` | `optimized` | 5.934 ms | 5.461 ms | 10.319 ms | 4.095 ms | 4.720 ms | 8.818 ms | 0.80x | 0.86x | 0.46x | 1.15x | 0.54x |
| `base64` | `idiomatic` | 2.344 ms | 2.606 ms | 2.313 ms | 3.102 ms | 2.565 ms | 4.298 ms | 1.09x | 0.98x | 1.11x | 0.83x | 0.60x |
| `base64` | `optimized` | 2.284 ms | 2.121 ms | 2.339 ms | 2.740 ms | 1.578 ms | 5.430 ms | 0.69x | 0.74x | 0.67x | 0.58x | 0.29x |
| `lz_compress` | `idiomatic` | 1.746 ms | 2.430 ms | 1.866 ms | 2.506 ms | 2.265 ms | 3.300 ms | 1.30x | 0.93x | 1.21x | 0.90x | 0.69x |
| `lz_compress` | `optimized` | 1.888 ms | 1.979 ms | 1.845 ms | 1.888 ms | 2.280 ms | 5.531 ms | 1.21x | 1.15x | 1.24x | 1.21x | 0.41x |
| `expr_eval` | `idiomatic` | 3.823 ms | 3.773 ms | 3.667 ms | 9.435 ms | 4.150 ms | 14.946 ms | 1.09x | 1.10x | 1.13x | 0.44x | 0.28x |
| `expr_eval` | `optimized` | 2.560 ms | 2.498 ms | 2.778 ms | 2.521 ms | 2.975 ms | 4.233 ms | 1.16x | 1.19x | 1.07x | 1.18x | 0.70x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.993 ms | 11.312 ms | 41.583 ms | 61.623 ms | 11.126 ms | 19.655 ms | 0.93x | 0.98x | 0.27x | 0.18x | 0.57x |
| `sort_u64` | `optimized` | 8.012 ms | 7.567 ms | 8.120 ms | 15.283 ms | 6.991 ms | 11.871 ms | 0.87x | 0.92x | 0.86x | 0.46x | 0.59x |
| `sort_u32` | `idiomatic` | 10.132 ms | 9.945 ms | 24.107 ms | 31.454 ms | 9.817 ms | 17.199 ms | 0.97x | 0.99x | 0.41x | 0.31x | 0.57x |
| `sort_u32` | `optimized` | 8.701 ms | 8.316 ms | 8.790 ms | 11.512 ms | 6.626 ms | 10.648 ms | 0.76x | 0.80x | 0.75x | 0.58x | 0.62x |
| `binary_search` | `idiomatic` | 24.337 ms | 22.947 ms | 22.764 ms | 40.460 ms | 25.272 ms | 26.122 ms | 1.04x | 1.10x | 1.11x | 0.62x | 0.97x |
| `binary_search` | `optimized` | 22.490 ms | 22.222 ms | 22.811 ms | 41.595 ms | 8.101 ms | 24.916 ms | 0.36x | 0.36x | 0.36x | 0.19x | 0.33x |
| `string_search` | `idiomatic` | 31.411 ms | 37.483 ms | 29.849 ms | 29.868 ms | 34.300 ms | 69.953 ms | 1.09x | 0.92x | 1.15x | 1.15x | 0.49x |
| `string_search` | `optimized` | 31.092 ms | 37.405 ms | 65.392 ms | 52.293 ms | 6.793 ms | 69.954 ms | 0.22x | 0.18x | 0.10x | 0.13x | 0.10x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.448 ms | 5.482 ms | 4.418 ms | 17.588 ms | 6.767 ms | 5.248 ms | 1.52x | 1.23x | 1.53x | 0.38x | 1.29x |
| `dijkstra` | `optimized` | 3.644 ms | 3.579 ms | 3.585 ms | 9.542 ms | 2.272 ms | 4.013 ms | 0.62x | 0.63x | 0.63x | 0.24x | 0.57x |
| `kruskal_mst` | `idiomatic` | 8.283 ms | 8.589 ms | 26.456 ms | 39.268 ms | 9.124 ms | 15.245 ms | 1.10x | 1.06x | 0.34x | 0.23x | 0.60x |
| `kruskal_mst` | `optimized` | 4.859 ms | 4.882 ms | 5.099 ms | 9.304 ms | 4.359 ms | 5.520 ms | 0.90x | 0.89x | 0.85x | 0.47x | 0.79x |
| `graph_scc_bfs` | `idiomatic` | 4.281 ms | 4.665 ms | 3.367 ms | 5.276 ms | 4.973 ms | 5.008 ms | 1.16x | 1.07x | 1.48x | 0.94x | 0.99x |
| `graph_scc_bfs` | `optimized` | 2.156 ms | 2.083 ms | 2.012 ms | 3.763 ms | 2.131 ms | 2.591 ms | 0.99x | 1.02x | 1.06x | 0.57x | 0.82x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 39.063 ms | 28.545 ms | 32.130 ms | 44.466 ms | 54.552 ms | 42.825 ms | 1.40x | 1.91x | 1.70x | 1.23x | 1.27x |
| `hashmap_u64` | `optimized` | 23.070 ms | 23.272 ms | 23.680 ms | 30.137 ms | 15.079 ms | 26.605 ms | 0.65x | 0.65x | 0.64x | 0.50x | 0.57x |
| `hashmap_str` | `idiomatic` | 6.819 ms | 24.485 ms | 7.148 ms | 8.976 ms | 31.407 ms | 14.119 ms | 4.61x | 1.28x | 4.39x | 3.50x | 2.22x |
| `hashmap_str` | `optimized` | 2.334 ms | 2.220 ms | 2.248 ms | 4.750 ms | 1.575 ms | 5.399 ms | 0.67x | 0.71x | 0.70x | 0.33x | 0.29x |
| `btree_ordered` | `stdlib` | 21.366 ms | 25.455 ms | 20.102 ms | 52.046 ms | 37.396 ms | 41.641 ms | 1.75x | 1.47x | 1.86x | 0.72x | 0.90x |
| `bitset_ops` | `idiomatic` | 21.584 ms | 24.128 ms | 21.530 ms | 36.473 ms | 17.040 ms | 28.733 ms | 0.79x | 0.71x | 0.79x | 0.47x | 0.59x |
| `bitset_ops` | `optimized` | 2.252 ms | 24.063 ms | 1.932 ms | 8.617 ms | 95.20 us | 3.361 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.03x |
| `lru_cache` | `stdlib` | 7.509 ms | 12.904 ms | 17.255 ms | 16.484 ms | 38.036 ms | 10.191 ms | 5.07x | 2.95x | 2.20x | 2.31x | 3.73x |
| `fenwick_tree` | `stdlib` | 27.617 ms | 27.585 ms | 26.832 ms | 58.418 ms | 30.382 ms | 29.008 ms | 1.10x | 1.10x | 1.13x | 0.52x | 1.05x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.493 ms | 11.588 ms | 11.253 ms | 32.508 ms | 8.365 ms | 12.039 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.69x |
| `lu_solve` | `optimized` | 7.869 ms | 11.593 ms | 3.817 ms | 25.907 ms | 5.848 ms | 9.925 ms | 0.74x | 0.50x | 1.53x | 0.23x | 0.59x |
| `conv2d_blur` | `idiomatic` | 10.303 ms | 9.829 ms | 10.730 ms | 34.882 ms | 9.233 ms | 18.814 ms | 0.90x | 0.94x | 0.86x | 0.26x | 0.49x |
| `conv2d_blur` | `optimized` | 8.167 ms | 9.837 ms | 5.911 ms | 19.371 ms | 7.613 ms | 12.496 ms | 0.93x | 0.77x | 1.29x | 0.39x | 0.61x |
| `prefix_hist` | `idiomatic` | 11.828 ms | 5.767 ms | 6.626 ms | 6.937 ms | 4.179 ms | 11.958 ms | 0.35x | 0.72x | 0.63x | 0.60x | 0.35x |
| `prefix_hist` | `optimized` | 2.187 ms | 5.761 ms | 2.215 ms | 5.339 ms | 2.309 ms | 2.553 ms | 1.06x | 0.40x | 1.04x | 0.43x | 0.90x |
| `monte_carlo_pi` | `idiomatic` | 52.044 ms | 49.383 ms | 52.041 ms | 52.043 ms | 21.019 ms | 80.118 ms | 0.40x | 0.43x | 0.40x | 0.40x | 0.26x |
| `monte_carlo_pi` | `optimized` | 52.043 ms | 49.380 ms | 31.859 ms | 750.0 ns | 17.350 ms | 80.109 ms | 0.33x | 0.35x | 0.54x | 23133.00x | 0.22x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.478 ms | 6.480 ms | 6.479 ms | 11.382 ms | 6.828 ms | 7.177 ms | 1.05x | 1.05x | 1.05x | 0.60x | 0.95x |
| `crc32` | `optimized` | 2.977 ms | 2.628 ms | 2.977 ms | 7.623 ms | 2.958 ms | 12.304 ms | 0.99x | 1.13x | 0.99x | 0.39x | 0.24x |
| `xxhash64` | `idiomatic` | 2.079 ms | 3.546 ms | 1.993 ms | 2.080 ms | 2.977 ms | 2.452 ms | 1.43x | 0.84x | 1.49x | 1.43x | 1.21x |
| `xxhash64` | `optimized` | 2.189 ms | 1.752 ms | 2.210 ms | 2.539 ms | 1.162 ms | 7.068 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.16x |
| `varint_codec` | `idiomatic` | 4.533 ms | 6.583 ms | 4.698 ms | 8.289 ms | 5.807 ms | 5.772 ms | 1.28x | 0.88x | 1.24x | 0.70x | 1.01x |
| `varint_codec` | `optimized` | 7.843 ms | 8.231 ms | 7.876 ms | 8.232 ms | 9.129 ms | 21.082 ms | 1.16x | 1.11x | 1.16x | 1.11x | 0.43x |
| `utf8_count` | `idiomatic` | 1.673 ms | 1.664 ms | 1.667 ms | 1.674 ms | 1.875 ms | 2.561 ms | 1.12x | 1.13x | 1.12x | 1.12x | 0.73x |
| `utf8_count` | `optimized` | 1.653 ms | 1.663 ms | 4.806 ms | 1.015 ms | 1.220 ms | 2.575 ms | 0.74x | 0.73x | 0.25x | 1.20x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.702 ms | 4.255 ms | 3.078 ms | 9.013 ms | 3.179 ms | 4.094 ms | 0.86x | 0.75x | 1.03x | 0.35x | 0.78x |
| `knapsack_dp` | `optimized` | 2.948 ms | 4.252 ms | 1.427 ms | 6.556 ms | 1.682 ms | 3.105 ms | 0.57x | 0.40x | 1.18x | 0.26x | 0.54x |
| `edit_distance` | `idiomatic` | 4.018 ms | 2.813 ms | 3.957 ms | 3.945 ms | 3.220 ms | 3.389 ms | 0.80x | 1.14x | 0.81x | 0.82x | 0.95x |
| `edit_distance` | `optimized` | 100.97 us | 92.67 us | 100.84 us | 100.36 us | 75.48 us | 115.29 us | 0.75x | 0.81x | 0.75x | 0.75x | 0.65x |
| `nqueens_bt` | `idiomatic` | 102.841 ms | 104.546 ms | 85.629 ms | 93.959 ms | 117.419 ms | 165.417 ms | 1.14x | 1.12x | 1.37x | 1.25x | 0.71x |
| `nqueens_bt` | `optimized` | 9.977 ms | 9.322 ms | 10.203 ms | 750.0 ns | 9.291 ms | 25.371 ms | 0.93x | 1.00x | 0.91x | 12387.69x | 0.37x |
| `astar_grid` | `idiomatic` | 7.596 ms | 6.044 ms | 7.362 ms | 23.485 ms | 11.532 ms | 12.800 ms | 1.52x | 1.91x | 1.57x | 0.49x | 0.90x |
| `astar_grid` | `optimized` | 5.587 ms | 5.346 ms | 5.605 ms | 15.138 ms | 2.914 ms | 8.626 ms | 0.52x | 0.55x | 0.52x | 0.19x | 0.34x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.160 ms | 10.077 ms | 9.302 ms | 16.353 ms | 13.325 ms | 12.652 ms | 1.31x | 1.32x | 1.43x | 0.81x | 1.05x |
| `huffman_codec` | `optimized` | 2.312 ms | 2.308 ms | 2.306 ms | 4.581 ms | 1.784 ms | 4.662 ms | 0.77x | 0.77x | 0.77x | 0.39x | 0.38x |
| `hex_codec` | `idiomatic` | 22.835 ms | 21.310 ms | 21.396 ms | 15.981 ms | 20.565 ms | 54.403 ms | 0.90x | 0.97x | 0.96x | 1.29x | 0.38x |
| `hex_codec` | `optimized` | 9.606 ms | 9.248 ms | 9.689 ms | 15.735 ms | 3.684 ms | 31.395 ms | 0.38x | 0.40x | 0.38x | 0.23x | 0.12x |
| `glob_match` | `idiomatic` | 594.440 ms | 925.341 ms | 853.603 ms | 1.243 s | 1.005 s | 825.338 ms | 1.69x | 1.09x | 1.18x | 0.81x | 1.22x |
| `glob_match` | `optimized` | 14.498 ms | 10.785 ms | 11.882 ms | 14.292 ms | 2.844 ms | 22.955 ms | 0.20x | 0.26x | 0.24x | 0.20x | 0.12x |
| `ip_cidr_match` | `idiomatic` | 22.470 ms | 24.334 ms | 23.560 ms | 45.609 ms | 27.423 ms | 26.192 ms | 1.22x | 1.13x | 1.16x | 0.60x | 1.05x |
| `ip_cidr_match` | `optimized` | 3.678 ms | 3.580 ms | 3.417 ms | 4.621 ms | 3.187 ms | 3.432 ms | 0.87x | 0.89x | 0.93x | 0.69x | 0.93x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.091 ms | 11.123 ms | 30.192 ms | 51.069 ms | 12.299 ms | 17.730 ms | 1.11x | 1.11x | 0.41x | 0.24x | 0.69x |
| `convex_hull` | `optimized` | 2.272 ms | 2.308 ms | 2.663 ms | 3.847 ms | 1.530 ms | 2.222 ms | 0.67x | 0.66x | 0.57x | 0.40x | 0.69x |
| `aabb_broadphase` | `idiomatic` | 11.216 ms | 12.071 ms | 10.084 ms | 23.910 ms | 10.151 ms | 26.440 ms | 0.91x | 0.84x | 1.01x | 0.42x | 0.38x |
| `aabb_broadphase` | `optimized` | 442.34 us | 313.01 us | 419.89 us | 534.79 us | 207.55 us | 557.37 us | 0.47x | 0.66x | 0.49x | 0.39x | 0.37x |
| `kdtree_nn` | `idiomatic` | 280.040 ms | 302.186 ms | 274.710 ms | 434.791 ms | 601.183 ms | 319.384 ms | 2.15x | 1.99x | 2.19x | 1.38x | 1.88x |
| `kdtree_nn` | `optimized` | 7.445 ms | 8.275 ms | 7.326 ms | 10.633 ms | 4.105 ms | 9.433 ms | 0.55x | 0.50x | 0.56x | 0.39x | 0.44x |
| `triangle_raster` | `idiomatic` | 11.231 ms | 12.720 ms | 12.150 ms | 18.980 ms | 19.538 ms | 28.129 ms | 1.74x | 1.54x | 1.61x | 1.03x | 0.69x |
| `triangle_raster` | `optimized` | 11.295 ms | 12.720 ms | 32.091 ms | 37.324 ms | 7.515 ms | 13.105 ms | 0.67x | 0.59x | 0.23x | 0.20x | 0.57x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.346 ms | 12.793 ms | 11.340 ms | 35.229 ms | 12.749 ms | 17.198 ms | 1.12x | 1.00x | 1.12x | 0.36x | 0.74x |
| `bigint_mul` | `optimized` | 5.676 ms | 5.066 ms | 5.685 ms | 40.992 ms | 4.704 ms | 9.277 ms | 0.83x | 0.93x | 0.83x | 0.11x | 0.51x |
| `game_of_life` | `idiomatic` | 120.239 ms | 161.350 ms | 105.007 ms | 108.089 ms | 103.602 ms | 153.806 ms | 0.86x | 0.64x | 0.99x | 0.96x | 0.67x |
| `game_of_life` | `optimized` | 2.526 ms | 1.935 ms | 2.525 ms | 4.412 ms | 2.382 ms | 2.458 ms | 0.94x | 1.23x | 0.94x | 0.54x | 0.97x |
| `sparse_spmv` | `idiomatic` | 110.000 ms | 139.690 ms | 126.713 ms | 383.754 ms | 139.612 ms | 115.947 ms | 1.27x | 1.00x | 1.10x | 0.36x | 1.20x |
| `sparse_spmv` | `optimized` | 34.687 ms | 139.749 ms | 33.202 ms | 121.731 ms | 8.532 ms | 37.642 ms | 0.25x | 0.06x | 0.26x | 0.07x | 0.23x |
| `bloom_filter` | `idiomatic` | 6.982 ms | 6.719 ms | 6.736 ms | 14.243 ms | 9.909 ms | 12.834 ms | 1.42x | 1.47x | 1.47x | 0.70x | 0.77x |
| `bloom_filter` | `optimized` | 5.830 ms | 4.433 ms | 5.554 ms | 22.680 ms | 7.249 ms | 10.267 ms | 1.24x | 1.64x | 1.31x | 0.32x | 0.71x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew, dew_cc).
