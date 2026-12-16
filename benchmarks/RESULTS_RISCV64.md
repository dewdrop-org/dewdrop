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
| Clang C | 96 | 0.8584× | 60 |
| Rust | 96 | 0.7772× | 62 |
| Zig | 96 | 0.8202× | 53 |
| Upstream Goose | 96 | 0.6417× | 74 |
| Dewdrop C (`dew cc`) | 96 | 0.1562× | 93 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.10x | 1.04x | 1.32x | 0.86x | 5.49x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.09x | 1.08x | 1.71x | 1.17x | 5.47x |
| Best-Case Optimized | 48 | 1.00x | 1.11x | 1.00x | 1.01x | 0.62x | 5.52x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 0.82x | 1.13x | 0.67x | 5.18x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.08x | 1.42x | 0.73x | 9.41x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.07x | 1.13x | 1.09x | 0.98x | 5.87x |
| Sorting & Substring Search | 8 | 1.00x | 1.01x | 1.41x | 1.93x | 0.69x | 4.29x |
| Graph Algorithms | 6 | 1.00x | 1.05x | 1.16x | 2.43x | 1.02x | 4.47x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.05x | 1.89x | 1.16x | 3.27x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 0.80x | 0.46x | 0.65x | 4.60x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.25x | 1.00x | 7.45x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 0.87x | 0.48x | 0.87x | 6.12x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.02x | 0.99x | 1.45x | 0.93x | 4.95x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.30x | 1.99x | 0.90x | 6.23x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.19x | 0.99x | 2.77x | 0.91x | 6.60x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 22 ms / 1672.2 KiB | 1616 ms / 2767.6 KiB | 641 ms / 1493.4 KiB | 482 ms / 2487.2 KiB | 181 ms / 254.2 KiB | 35 ms / 135.6 KiB |
| `02_int_crypto` | 203 ms / 1721.4 KiB | 1581 ms / 2762.1 KiB | 743 ms / 1516.5 KiB | 510 ms / 2498.5 KiB | 15 ms / 214.2 KiB | 25 ms / 148.1 KiB |
| `03_parsing_codecs` | 180 ms / 1692.1 KiB | 1725 ms / 2785.5 KiB | 1391 ms / 1881.8 KiB | 428 ms / 2475.7 KiB | 21 ms / 246.2 KiB | 22 ms / 139.8 KiB |
| `04_sorting_search` | 135 ms / 1669.3 KiB | 1702 ms / 2779.8 KiB | 838 ms / 1512.0 KiB | 492 ms / 2510.4 KiB | 89 ms / 462.0 KiB | 19 ms / 127.8 KiB |
| `05_graphs` | 139 ms / 1673.5 KiB | 1611 ms / 2765.6 KiB | 640 ms / 1487.4 KiB | 537 ms / 2482.5 KiB | 29 ms / 278.2 KiB | 21 ms / 131.8 KiB |
| `06_stdlib_collections` | 190 ms / 1696.1 KiB | 1889 ms / 2802.9 KiB | 846 ms / 1573.2 KiB | 591 ms / 2508.7 KiB | 18 ms / 258.2 KiB | 22 ms / 155.9 KiB |
| `07_numerical_linalg` | 130 ms / 1665.2 KiB | 1531 ms / 2757.3 KiB | 502 ms / 1386.0 KiB | 481 ms / 2469.0 KiB | 12 ms / 210.2 KiB | 22 ms / 127.8 KiB |
| `08_codecs_hashing` | 127 ms / 1672.3 KiB | 1617 ms / 2775.3 KiB | 491 ms / 1372.0 KiB | 471 ms / 2471.9 KiB | 12 ms / 206.2 KiB | 19 ms / 123.6 KiB |
| `09_dp_search` | 126 ms / 1680.4 KiB | 1623 ms / 2763.4 KiB | 564 ms / 1404.0 KiB | 500 ms / 2491.0 KiB | 13 ms / 210.2 KiB | 20 ms / 127.8 KiB |
| `10_text_encoding` | 173 ms / 1675.4 KiB | 1707 ms / 2791.3 KiB | 599 ms / 1437.2 KiB | 839 ms / 2589.8 KiB | 24 ms / 250.2 KiB | 22 ms / 136.2 KiB |
| `11_geometry_spatial` | 160 ms / 1677.2 KiB | 1661 ms / 2783.0 KiB | 8671 ms / 5435.8 KiB | 657 ms / 2548.2 KiB | 30 ms / 318.2 KiB | 21 ms / 135.6 KiB |
| `12_math_sim` | 163 ms / 1693.9 KiB | 1650 ms / 2767.6 KiB | 584 ms / 1431.5 KiB | 419 ms / 2480.9 KiB | 15 ms / 226.2 KiB | 22 ms / 135.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.841 ms | 61.613 ms | 67.737 ms | 77.593 ms | 78.210 ms | 226.762 ms | 1.12x | 1.27x | 1.15x | 1.01x | 0.34x |
| `nbody` | `optimized` | 69.861 ms | 61.613 ms | 68.445 ms | 62.812 ms | 42.185 ms | 226.747 ms | 0.60x | 0.68x | 0.62x | 0.67x | 0.19x |
| `mandelbrot` | `idiomatic` | 98.679 ms | 119.454 ms | 119.448 ms | 119.434 ms | 98.466 ms | 362.397 ms | 1.00x | 0.82x | 0.82x | 0.82x | 0.27x |
| `mandelbrot` | `optimized` | 9.768 ms | 10.960 ms | 7.040 ms | 6.388 ms | 7.684 ms | 36.814 ms | 0.79x | 0.70x | 1.09x | 1.20x | 0.21x |
| `matmul` | `idiomatic` | 31.867 ms | 39.862 ms | 40.582 ms | 138.114 ms | 30.566 ms | 110.818 ms | 0.96x | 0.77x | 0.75x | 0.22x | 0.28x |
| `matmul` | `optimized` | 30.748 ms | 39.883 ms | 9.369 ms | 34.543 ms | 5.516 ms | 110.842 ms | 0.18x | 0.14x | 0.59x | 0.16x | 0.05x |
| `spectral_norm` | `idiomatic` | 273.449 ms | 309.753 ms | 303.355 ms | 321.481 ms | 264.932 ms | 826.754 ms | 0.97x | 0.86x | 0.87x | 0.82x | 0.32x |
| `spectral_norm` | `optimized` | 273.468 ms | 309.741 ms | 259.260 ms | 297.816 ms | 55.822 ms | 826.747 ms | 0.20x | 0.18x | 0.22x | 0.19x | 0.07x |
| `raytrace_spheres` | `idiomatic` | 12.100 ms | 10.919 ms | 11.085 ms | 13.782 ms | 12.514 ms | 347.923 ms | 1.03x | 1.15x | 1.13x | 0.91x | 0.04x |
| `raytrace_spheres` | `optimized` | 12.102 ms | 10.918 ms | 5.128 ms | 7.580 ms | 11.462 ms | 347.960 ms | 0.95x | 1.05x | 2.24x | 1.51x | 0.03x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 21.003 ms | 23.078 ms | 19.400 ms | 17.886 ms | 17.851 ms | 67.750 ms | 0.85x | 0.77x | 0.92x | 1.00x | 0.26x |
| `sieve` | `optimized` | 5.367 ms | 23.482 ms | 4.608 ms | 4.619 ms | 2.498 ms | 18.548 ms | 0.47x | 0.11x | 0.54x | 0.54x | 0.13x |
| `sha256` | `idiomatic` | 8.210 ms | 7.900 ms | 7.842 ms | 7.866 ms | 6.277 ms | 124.074 ms | 0.76x | 0.79x | 0.80x | 0.80x | 0.05x |
| `sha256` | `optimized` | 7.619 ms | 6.849 ms | 7.935 ms | 8.111 ms | 6.149 ms | 121.384 ms | 0.81x | 0.90x | 0.77x | 0.76x | 0.05x |
| `chacha20` | `idiomatic` | 11.314 ms | 10.805 ms | 11.328 ms | 11.325 ms | 8.661 ms | 385.531 ms | 0.77x | 0.80x | 0.76x | 0.76x | 0.02x |
| `chacha20` | `optimized` | 11.314 ms | 10.803 ms | 43.337 ms | 24.132 ms | 7.272 ms | 385.517 ms | 0.64x | 0.67x | 0.17x | 0.30x | 0.02x |
| `fft` | `idiomatic` | 2.528 ms | 2.152 ms | 3.000 ms | 9.563 ms | 2.506 ms | 13.299 ms | 0.99x | 1.16x | 0.84x | 0.26x | 0.19x |
| `fft` | `optimized` | 3.330 ms | 2.152 ms | 1.677 ms | 9.376 ms | 2.380 ms | 12.484 ms | 0.71x | 1.11x | 1.42x | 0.25x | 0.19x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 979.43 us | 1.180 ms | 676.69 us | 1.109 ms | 1.133 ms | 5.747 ms | 1.16x | 0.96x | 1.67x | 1.02x | 0.20x |
| `json_parse` | `optimized` | 980.34 us | 1.164 ms | 3.001 ms | 624.22 us | 717.39 us | 5.753 ms | 0.73x | 0.62x | 0.24x | 1.15x | 0.12x |
| `csv_parse` | `idiomatic` | 5.933 ms | 5.934 ms | 5.022 ms | 5.390 ms | 4.758 ms | 33.540 ms | 0.80x | 0.80x | 0.95x | 0.88x | 0.14x |
| `csv_parse` | `optimized` | 5.935 ms | 5.455 ms | 10.314 ms | 4.095 ms | 4.719 ms | 33.537 ms | 0.80x | 0.87x | 0.46x | 1.15x | 0.14x |
| `base64` | `idiomatic` | 2.344 ms | 2.607 ms | 2.313 ms | 3.102 ms | 2.566 ms | 13.455 ms | 1.09x | 0.98x | 1.11x | 0.83x | 0.19x |
| `base64` | `optimized` | 2.283 ms | 2.120 ms | 2.339 ms | 2.742 ms | 1.577 ms | 11.382 ms | 0.69x | 0.74x | 0.67x | 0.58x | 0.14x |
| `lz_compress` | `idiomatic` | 1.747 ms | 2.431 ms | 1.867 ms | 2.507 ms | 2.266 ms | 12.884 ms | 1.30x | 0.93x | 1.21x | 0.90x | 0.18x |
| `lz_compress` | `optimized` | 1.888 ms | 1.978 ms | 1.848 ms | 1.889 ms | 2.280 ms | 9.632 ms | 1.21x | 1.15x | 1.23x | 1.21x | 0.24x |
| `expr_eval` | `idiomatic` | 3.824 ms | 3.769 ms | 3.659 ms | 9.445 ms | 4.177 ms | 24.988 ms | 1.09x | 1.11x | 1.14x | 0.44x | 0.17x |
| `expr_eval` | `optimized` | 2.606 ms | 2.514 ms | 2.796 ms | 2.514 ms | 2.926 ms | 16.296 ms | 1.12x | 1.16x | 1.05x | 1.16x | 0.18x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.990 ms | 11.300 ms | 41.581 ms | 61.618 ms | 11.143 ms | 58.416 ms | 0.93x | 0.99x | 0.27x | 0.18x | 0.19x |
| `sort_u64` | `optimized` | 8.203 ms | 7.431 ms | 8.174 ms | 15.294 ms | 7.021 ms | 29.108 ms | 0.86x | 0.94x | 0.86x | 0.46x | 0.24x |
| `sort_u32` | `idiomatic` | 10.130 ms | 9.940 ms | 24.112 ms | 31.466 ms | 9.837 ms | 54.886 ms | 0.97x | 0.99x | 0.41x | 0.31x | 0.18x |
| `sort_u32` | `optimized` | 8.620 ms | 8.362 ms | 8.772 ms | 11.294 ms | 6.619 ms | 29.617 ms | 0.77x | 0.79x | 0.75x | 0.59x | 0.22x |
| `binary_search` | `idiomatic` | 24.216 ms | 23.269 ms | 22.743 ms | 40.465 ms | 25.207 ms | 67.506 ms | 1.04x | 1.08x | 1.11x | 0.62x | 0.37x |
| `binary_search` | `optimized` | 22.468 ms | 22.317 ms | 22.747 ms | 41.900 ms | 8.289 ms | 77.554 ms | 0.37x | 0.37x | 0.36x | 0.20x | 0.11x |
| `string_search` | `idiomatic` | 31.413 ms | 37.310 ms | 29.863 ms | 29.953 ms | 34.345 ms | 190.097 ms | 1.09x | 0.92x | 1.15x | 1.15x | 0.18x |
| `string_search` | `optimized` | 31.088 ms | 37.385 ms | 65.382 ms | 52.279 ms | 6.788 ms | 190.086 ms | 0.22x | 0.18x | 0.10x | 0.13x | 0.04x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.440 ms | 5.492 ms | 4.469 ms | 17.597 ms | 6.823 ms | 28.361 ms | 1.54x | 1.24x | 1.53x | 0.39x | 0.24x |
| `dijkstra` | `optimized` | 3.641 ms | 3.580 ms | 3.588 ms | 9.530 ms | 2.349 ms | 17.743 ms | 0.65x | 0.66x | 0.65x | 0.25x | 0.13x |
| `kruskal_mst` | `idiomatic` | 8.294 ms | 8.600 ms | 26.464 ms | 39.264 ms | 9.117 ms | 44.650 ms | 1.10x | 1.06x | 0.34x | 0.23x | 0.20x |
| `kruskal_mst` | `optimized` | 4.824 ms | 4.821 ms | 5.076 ms | 9.355 ms | 4.365 ms | 18.030 ms | 0.90x | 0.91x | 0.86x | 0.47x | 0.24x |
| `graph_scc_bfs` | `idiomatic` | 4.274 ms | 4.659 ms | 3.352 ms | 5.273 ms | 4.977 ms | 13.844 ms | 1.16x | 1.07x | 1.48x | 0.94x | 0.36x |
| `graph_scc_bfs` | `optimized` | 2.151 ms | 2.079 ms | 2.011 ms | 3.766 ms | 2.148 ms | 8.447 ms | 1.00x | 1.03x | 1.07x | 0.57x | 0.25x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 38.663 ms | 28.335 ms | 31.572 ms | 44.458 ms | 82.054 ms | 67.340 ms | 2.12x | 2.90x | 2.60x | 1.85x | 1.22x |
| `hashmap_u64` | `optimized` | 22.220 ms | 22.624 ms | 22.669 ms | 30.432 ms | 14.632 ms | 40.056 ms | 0.66x | 0.65x | 0.65x | 0.48x | 0.37x |
| `hashmap_str` | `idiomatic` | 6.823 ms | 24.512 ms | 7.148 ms | 8.978 ms | 43.413 ms | 32.240 ms | 6.36x | 1.77x | 6.07x | 4.84x | 1.35x |
| `hashmap_str` | `optimized` | 2.318 ms | 2.215 ms | 2.273 ms | 4.749 ms | 1.575 ms | 9.866 ms | 0.68x | 0.71x | 0.69x | 0.33x | 0.16x |
| `btree_ordered` | `stdlib` | 21.419 ms | 25.542 ms | 20.170 ms | 52.008 ms | 44.290 ms | 86.552 ms | 2.07x | 1.73x | 2.20x | 0.85x | 0.51x |
| `bitset_ops` | `idiomatic` | 21.579 ms | 24.140 ms | 21.540 ms | 36.474 ms | 17.042 ms | 69.369 ms | 0.79x | 0.71x | 0.79x | 0.47x | 0.25x |
| `bitset_ops` | `optimized` | 2.252 ms | 24.059 ms | 1.931 ms | 8.578 ms | 95.28 us | 12.544 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 7.544 ms | 12.918 ms | 17.083 ms | 16.453 ms | 63.392 ms | 27.871 ms | 8.40x | 4.91x | 3.71x | 3.85x | 2.27x |
| `fenwick_tree` | `stdlib` | 27.265 ms | 27.468 ms | 27.369 ms | 58.550 ms | 30.076 ms | 68.825 ms | 1.10x | 1.09x | 1.10x | 0.51x | 0.44x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.506 ms | 11.613 ms | 11.265 ms | 32.518 ms | 8.366 ms | 32.300 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.26x |
| `lu_solve` | `optimized` | 7.869 ms | 11.592 ms | 3.780 ms | 25.914 ms | 5.850 ms | 24.844 ms | 0.74x | 0.50x | 1.55x | 0.23x | 0.24x |
| `conv2d_blur` | `idiomatic` | 10.311 ms | 9.822 ms | 10.724 ms | 34.882 ms | 9.228 ms | 98.457 ms | 0.89x | 0.94x | 0.86x | 0.26x | 0.09x |
| `conv2d_blur` | `optimized` | 8.172 ms | 9.829 ms | 5.914 ms | 19.371 ms | 7.623 ms | 46.833 ms | 0.93x | 0.78x | 1.29x | 0.39x | 0.16x |
| `prefix_hist` | `idiomatic` | 11.875 ms | 5.701 ms | 6.653 ms | 6.966 ms | 4.060 ms | 22.356 ms | 0.34x | 0.71x | 0.61x | 0.58x | 0.18x |
| `prefix_hist` | `optimized` | 2.166 ms | 5.696 ms | 2.257 ms | 5.344 ms | 2.328 ms | 12.076 ms | 1.07x | 0.41x | 1.03x | 0.44x | 0.19x |
| `monte_carlo_pi` | `idiomatic` | 52.044 ms | 49.379 ms | 52.042 ms | 52.046 ms | 21.021 ms | 281.274 ms | 0.40x | 0.43x | 0.40x | 0.40x | 0.07x |
| `monte_carlo_pi` | `optimized` | 52.046 ms | 49.381 ms | 31.857 ms | 750.0 ns | 17.349 ms | 281.286 ms | 0.33x | 0.35x | 0.54x | 23131.48x | 0.06x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.483 ms | 6.481 ms | 6.480 ms | 11.383 ms | 6.832 ms | 29.574 ms | 1.05x | 1.05x | 1.05x | 0.60x | 0.23x |
| `crc32` | `optimized` | 2.976 ms | 2.628 ms | 2.975 ms | 7.628 ms | 2.953 ms | 21.141 ms | 0.99x | 1.12x | 0.99x | 0.39x | 0.14x |
| `xxhash64` | `idiomatic` | 2.080 ms | 3.547 ms | 1.993 ms | 2.080 ms | 2.977 ms | 22.443 ms | 1.43x | 0.84x | 1.49x | 1.43x | 0.13x |
| `xxhash64` | `optimized` | 2.188 ms | 1.752 ms | 2.212 ms | 2.538 ms | 1.161 ms | 20.627 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.06x |
| `varint_codec` | `idiomatic` | 4.565 ms | 6.564 ms | 4.691 ms | 8.281 ms | 5.824 ms | 28.075 ms | 1.28x | 0.89x | 1.24x | 0.70x | 0.21x |
| `varint_codec` | `optimized` | 7.884 ms | 8.219 ms | 7.865 ms | 8.232 ms | 9.142 ms | 50.153 ms | 1.16x | 1.11x | 1.16x | 1.11x | 0.18x |
| `utf8_count` | `idiomatic` | 1.669 ms | 1.661 ms | 1.667 ms | 1.673 ms | 1.874 ms | 14.254 ms | 1.12x | 1.13x | 1.12x | 1.12x | 0.13x |
| `utf8_count` | `optimized` | 1.657 ms | 1.662 ms | 4.802 ms | 1.015 ms | 1.245 ms | 14.259 ms | 0.75x | 0.75x | 0.26x | 1.23x | 0.09x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.699 ms | 4.245 ms | 3.077 ms | 9.009 ms | 3.192 ms | 24.644 ms | 0.86x | 0.75x | 1.04x | 0.35x | 0.13x |
| `knapsack_dp` | `optimized` | 2.947 ms | 4.245 ms | 1.427 ms | 6.558 ms | 1.682 ms | 19.346 ms | 0.57x | 0.40x | 1.18x | 0.26x | 0.09x |
| `edit_distance` | `idiomatic` | 4.018 ms | 2.811 ms | 3.959 ms | 3.942 ms | 3.220 ms | 25.569 ms | 0.80x | 1.15x | 0.81x | 0.82x | 0.13x |
| `edit_distance` | `optimized` | 101.17 us | 92.68 us | 100.83 us | 100.28 us | 67.36 us | 511.17 us | 0.67x | 0.73x | 0.67x | 0.67x | 0.13x |
| `nqueens_bt` | `idiomatic` | 102.838 ms | 104.185 ms | 85.622 ms | 93.837 ms | 117.427 ms | 531.101 ms | 1.14x | 1.13x | 1.37x | 1.25x | 0.22x |
| `nqueens_bt` | `optimized` | 9.976 ms | 9.323 ms | 10.201 ms | 750.0 ns | 9.280 ms | 54.080 ms | 0.93x | 1.00x | 0.91x | 12373.58x | 0.17x |
| `astar_grid` | `idiomatic` | 7.605 ms | 6.017 ms | 7.334 ms | 23.480 ms | 13.429 ms | 56.206 ms | 1.77x | 2.23x | 1.83x | 0.57x | 0.24x |
| `astar_grid` | `optimized` | 5.591 ms | 5.337 ms | 5.604 ms | 15.133 ms | 2.916 ms | 37.654 ms | 0.52x | 0.55x | 0.52x | 0.19x | 0.08x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.153 ms | 10.082 ms | 9.306 ms | 16.350 ms | 13.328 ms | 50.289 ms | 1.31x | 1.32x | 1.43x | 0.82x | 0.27x |
| `huffman_codec` | `optimized` | 2.313 ms | 2.308 ms | 2.306 ms | 4.582 ms | 1.764 ms | 18.051 ms | 0.76x | 0.76x | 0.76x | 0.38x | 0.10x |
| `hex_codec` | `idiomatic` | 22.851 ms | 22.705 ms | 21.403 ms | 15.997 ms | 20.525 ms | 108.130 ms | 0.90x | 0.90x | 0.96x | 1.28x | 0.19x |
| `hex_codec` | `optimized` | 9.599 ms | 9.269 ms | 9.687 ms | 15.734 ms | 3.666 ms | 51.591 ms | 0.38x | 0.40x | 0.38x | 0.23x | 0.07x |
| `glob_match` | `idiomatic` | 594.698 ms | 925.136 ms | 854.228 ms | 1.242 s | 1.007 s | 4.006 s | 1.69x | 1.09x | 1.18x | 0.81x | 0.25x |
| `glob_match` | `optimized` | 14.492 ms | 10.692 ms | 11.204 ms | 14.287 ms | 2.068 ms | 75.942 ms | 0.14x | 0.19x | 0.18x | 0.14x | 0.03x |
| `ip_cidr_match` | `idiomatic` | 22.469 ms | 24.372 ms | 23.558 ms | 45.613 ms | 27.412 ms | 105.777 ms | 1.22x | 1.12x | 1.16x | 0.60x | 0.26x |
| `ip_cidr_match` | `optimized` | 3.678 ms | 3.581 ms | 3.413 ms | 4.620 ms | 3.182 ms | 8.128 ms | 0.87x | 0.89x | 0.93x | 0.69x | 0.39x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.091 ms | 11.129 ms | 30.184 ms | 51.042 ms | 12.313 ms | 68.253 ms | 1.11x | 1.11x | 0.41x | 0.24x | 0.18x |
| `convex_hull` | `optimized` | 2.271 ms | 2.308 ms | 2.663 ms | 3.847 ms | 1.531 ms | 11.520 ms | 0.67x | 0.66x | 0.57x | 0.40x | 0.13x |
| `aabb_broadphase` | `idiomatic` | 11.217 ms | 12.080 ms | 10.086 ms | 23.907 ms | 10.174 ms | 60.343 ms | 0.91x | 0.84x | 1.01x | 0.43x | 0.17x |
| `aabb_broadphase` | `optimized` | 442.65 us | 313.19 us | 433.23 us | 535.02 us | 206.49 us | 1.511 ms | 0.47x | 0.66x | 0.48x | 0.39x | 0.14x |
| `kdtree_nn` | `idiomatic` | 280.056 ms | 301.676 ms | 271.061 ms | 434.665 ms | 594.982 ms | 1.383 s | 2.12x | 1.97x | 2.20x | 1.37x | 0.43x |
| `kdtree_nn` | `optimized` | 7.436 ms | 8.260 ms | 7.326 ms | 10.659 ms | 4.102 ms | 45.166 ms | 0.55x | 0.50x | 0.56x | 0.38x | 0.09x |
| `triangle_raster` | `idiomatic` | 11.231 ms | 12.718 ms | 12.155 ms | 18.984 ms | 19.552 ms | 179.679 ms | 1.74x | 1.54x | 1.61x | 1.03x | 0.11x |
| `triangle_raster` | `optimized` | 11.296 ms | 12.722 ms | 32.098 ms | 37.324 ms | 7.501 ms | 93.294 ms | 0.66x | 0.59x | 0.23x | 0.20x | 0.08x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.343 ms | 12.796 ms | 11.342 ms | 35.225 ms | 12.750 ms | 93.308 ms | 1.12x | 1.00x | 1.12x | 0.36x | 0.14x |
| `bigint_mul` | `optimized` | 5.675 ms | 5.067 ms | 5.685 ms | 40.995 ms | 4.709 ms | 45.783 ms | 0.83x | 0.93x | 0.83x | 0.11x | 0.10x |
| `game_of_life` | `idiomatic` | 120.232 ms | 161.338 ms | 105.005 ms | 108.085 ms | 121.026 ms | 732.661 ms | 1.01x | 0.75x | 1.15x | 1.12x | 0.17x |
| `game_of_life` | `optimized` | 2.525 ms | 1.935 ms | 2.525 ms | 4.414 ms | 2.388 ms | 26.347 ms | 0.95x | 1.23x | 0.95x | 0.54x | 0.09x |
| `sparse_spmv` | `idiomatic` | 109.095 ms | 140.109 ms | 126.709 ms | 386.154 ms | 139.667 ms | 326.816 ms | 1.28x | 1.00x | 1.10x | 0.36x | 0.43x |
| `sparse_spmv` | `optimized` | 34.464 ms | 140.140 ms | 33.067 ms | 122.554 ms | 8.647 ms | 185.939 ms | 0.25x | 0.06x | 0.26x | 0.07x | 0.05x |
| `bloom_filter` | `idiomatic` | 6.992 ms | 6.741 ms | 6.745 ms | 14.255 ms | 9.910 ms | 46.707 ms | 1.42x | 1.47x | 1.47x | 0.70x | 0.21x |
| `bloom_filter` | `optimized` | 5.838 ms | 4.446 ms | 5.547 ms | 22.667 ms | 7.256 ms | 46.027 ms | 1.24x | 1.63x | 1.31x | 0.32x | 0.16x |

## Checksum Verification

- **WARNING**: 09_dp_search/edit_distance: checksum mismatch {('c', 'idiomatic'): 99607, ('c', 'optimized'): 99607, ('rust', 'idiomatic'): 99607, ('rust', 'optimized'): 99607, ('zig', 'idiomatic'): 99607, ('zig', 'optimized'): 99607, ('goose', 'idiomatic'): 99607, ('goose', 'optimized'): 99607, ('dew', 'idiomatic'): 99607, ('dew', 'optimized'): 107242, ('dew_cc', 'idiomatic'): 99607, ('dew_cc', 'optimized'): 99607}
- **WARNING**: 10_text_encoding/glob_match: checksum mismatch {('c', 'idiomatic'): 16477186563399045097, ('c', 'optimized'): 16477186563399045097, ('rust', 'idiomatic'): 16477186563399045097, ('rust', 'optimized'): 16477186563399045097, ('zig', 'idiomatic'): 16477186563399045097, ('zig', 'optimized'): 16477186563399045097, ('goose', 'idiomatic'): 16477186563399045097, ('goose', 'optimized'): 16477186563399045097, ('dew', 'idiomatic'): 16477186563399045097, ('dew', 'optimized'): 0, ('dew_cc', 'idiomatic'): 16477186563399045097, ('dew_cc', 'optimized'): 16477186563399045097}
- **WARNING**: 12_math_sim/game_of_life: checksum mismatch {('c', 'idiomatic'): 531028123053027640, ('c', 'optimized'): 531028123053027640, ('rust', 'idiomatic'): 531028123053027640, ('rust', 'optimized'): 531028123053027640, ('zig', 'idiomatic'): 531028123053027640, ('zig', 'optimized'): 531028123053027640, ('goose', 'idiomatic'): 531028123053027640, ('goose', 'optimized'): 531028123053027640, ('dew', 'idiomatic'): 0, ('dew', 'optimized'): 531028123053027640, ('dew_cc', 'idiomatic'): 531028123053027640, ('dew_cc', 'optimized'): 531028123053027640}
