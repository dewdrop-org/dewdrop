# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, dew. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim.

## Environment & Compiler Configuration

- **CPU**: `StarFive VisionFive 2 · SiFive U74 RV64GC @ 1.50 GHz (DietPi Linux)`
- **C**: `clang version 22.1.8` (`zig cc -target riscv64-linux-musl -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`--target riscv64gc-unknown-linux-musl -C opt-level=3 -C lto=fat -C codegen-units=1 -C target-feature=+crt-static`)
- **Zig**: `0.17.1` (`zig build-exe -target riscv64-linux-musl -OReleaseFast`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2` via `zig cc -target riscv64-linux-musl`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=riscv64 -Dos=linux` (RV64GC, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 3. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 0.8288× | 59 |
| Rust | 99 | 0.7453× | 63 |
| Zig | 99 | 0.8072× | 53 |
| Upstream Goose | 99 | 0.6306× | 79 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.11x | 1.03x | 1.31x | 0.83x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.10x | 1.07x | 1.70x | 1.11x |
| Best-Case Optimized | 48 | 1.00x | 1.12x | 0.98x | 1.00x | 0.61x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 0.82x | 1.13x | 0.69x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.08x | 1.00x | 1.39x | 0.77x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.09x | 1.12x | 1.10x | 0.99x |
| Sorting & Substring Search | 8 | 1.00x | 1.02x | 1.31x | 1.92x | 0.69x |
| Graph Algorithms | 6 | 1.00x | 1.06x | 1.12x | 2.41x | 1.04x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.06x | 1.84x | 0.69x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.16x | 0.85x | 0.47x | 0.68x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.12x | 1.26x | 0.98x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.86x | 0.48x | 0.88x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.02x | 1.00x | 1.42x | 0.84x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.24x | 1.97x | 0.96x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.20x | 0.99x | 2.76x | 0.92x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 29 ms / 1672.3 KiB | 1624 ms / 2767.6 KiB | 705 ms / 1493.4 KiB | 1030 ms / 2487.2 KiB | 427 ms / 257.1 KiB |
| `02_int_crypto` | 29 ms / 1721.4 KiB | 1583 ms / 2762.1 KiB | 751 ms / 1516.5 KiB | 528 ms / 2498.5 KiB | 432 ms / 222.4 KiB |
| `03_parsing_codecs` | 30 ms / 1692.1 KiB | 1849 ms / 2785.5 KiB | 1626 ms / 1881.8 KiB | 434 ms / 2475.7 KiB | 436 ms / 252.6 KiB |
| `04_sorting_search` | 29 ms / 1669.3 KiB | 1697 ms / 2779.8 KiB | 846 ms / 1512.0 KiB | 515 ms / 2510.4 KiB | 465 ms / 476.1 KiB |
| `05_graphs` | 29 ms / 1673.5 KiB | 1601 ms / 2765.6 KiB | 653 ms / 1487.4 KiB | 548 ms / 2482.5 KiB | 459 ms / 285.6 KiB |
| `06_stdlib_collections` | 29 ms / 1696.1 KiB | 1900 ms / 2802.9 KiB | 915 ms / 1573.2 KiB | 614 ms / 2508.7 KiB | 429 ms / 355.4 KiB |
| `07_numerical_linalg` | 29 ms / 1665.2 KiB | 1577 ms / 2757.3 KiB | 517 ms / 1386.0 KiB | 512 ms / 2469.0 KiB | 428 ms / 214.4 KiB |
| `08_codecs_hashing` | 29 ms / 1672.3 KiB | 1671 ms / 2775.3 KiB | 521 ms / 1372.0 KiB | 490 ms / 2471.9 KiB | 441 ms / 213.1 KiB |
| `09_dp_search` | 29 ms / 1680.4 KiB | 1658 ms / 2763.4 KiB | 599 ms / 1404.0 KiB | 526 ms / 2491.0 KiB | 428 ms / 349.8 KiB |
| `10_text_encoding` | 30 ms / 1675.4 KiB | 1776 ms / 2791.3 KiB | 623 ms / 1437.2 KiB | 875 ms / 2589.8 KiB | 427 ms / 252.3 KiB |
| `11_geometry_spatial` | 29 ms / 1677.2 KiB | 1721 ms / 2783.0 KiB | 9000 ms / 5435.8 KiB | 673 ms / 2548.2 KiB | 461 ms / 319.8 KiB |
| `12_math_sim` | 29 ms / 1693.9 KiB | 1712 ms / 2767.6 KiB | 612 ms / 1431.5 KiB | 435 ms / 2480.9 KiB | 448 ms / 225.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 68.810 ms | 61.013 ms | 67.554 ms | 76.594 ms | 87.788 ms | 1.28x | 1.44x | 1.30x | 1.15x |
| `nbody` | `optimized` | 68.795 ms | 61.010 ms | 68.149 ms | 61.977 ms | 43.114 ms | 0.63x | 0.71x | 0.63x | 0.70x |
| `mandelbrot` | `idiomatic` | 98.676 ms | 119.448 ms | 119.437 ms | 119.438 ms | 98.377 ms | 1.00x | 0.82x | 0.82x | 0.82x |
| `mandelbrot` | `optimized` | 9.767 ms | 10.961 ms | 7.038 ms | 6.385 ms | 7.789 ms | 0.80x | 0.71x | 1.11x | 1.22x |
| `matmul` | `idiomatic` | 29.582 ms | 39.907 ms | 40.561 ms | 131.943 ms | 32.116 ms | 1.09x | 0.80x | 0.79x | 0.24x |
| `matmul` | `optimized` | 29.572 ms | 39.909 ms | 8.935 ms | 32.243 ms | 5.852 ms | 0.20x | 0.15x | 0.65x | 0.18x |
| `spectral_norm` | `idiomatic` | 273.446 ms | 309.758 ms | 303.356 ms | 318.657 ms | 266.026 ms | 0.97x | 0.86x | 0.88x | 0.83x |
| `spectral_norm` | `optimized` | 273.459 ms | 309.738 ms | 259.256 ms | 297.816 ms | 55.820 ms | 0.20x | 0.18x | 0.22x | 0.19x |
| `raytrace_spheres` | `idiomatic` | 12.097 ms | 10.918 ms | 11.085 ms | 13.783 ms | 12.519 ms | 1.03x | 1.15x | 1.13x | 0.91x |
| `raytrace_spheres` | `optimized` | 12.097 ms | 10.917 ms | 5.120 ms | 7.577 ms | 11.298 ms | 0.93x | 1.03x | 2.21x | 1.49x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 20.206 ms | 20.095 ms | 17.562 ms | 16.190 ms | 19.575 ms | 0.97x | 0.97x | 1.11x | 1.21x |
| `sieve` | `optimized` | 4.805 ms | 19.983 ms | 3.323 ms | 4.026 ms | 2.389 ms | 0.50x | 0.12x | 0.72x | 0.59x |
| `sha256` | `idiomatic` | 7.902 ms | 7.659 ms | 7.570 ms | 7.564 ms | 6.009 ms | 0.76x | 0.78x | 0.79x | 0.79x |
| `sha256` | `optimized` | 7.345 ms | 6.802 ms | 7.560 ms | 7.679 ms | 6.104 ms | 0.83x | 0.90x | 0.81x | 0.79x |
| `chacha20` | `idiomatic` | 11.317 ms | 10.803 ms | 11.329 ms | 11.327 ms | 9.306 ms | 0.82x | 0.86x | 0.82x | 0.82x |
| `chacha20` | `optimized` | 11.316 ms | 10.804 ms | 33.223 ms | 23.889 ms | 7.315 ms | 0.65x | 0.68x | 0.22x | 0.31x |
| `fft` | `idiomatic` | 2.549 ms | 2.153 ms | 3.004 ms | 9.302 ms | 2.868 ms | 1.13x | 1.33x | 0.95x | 0.31x |
| `fft` | `optimized` | 3.348 ms | 2.152 ms | 1.688 ms | 8.831 ms | 2.299 ms | 0.69x | 1.07x | 1.36x | 0.26x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 983.04 us | 1.159 ms | 670.28 us | 1.109 ms | 1.008 ms | 1.03x | 0.87x | 1.50x | 0.91x |
| `json_parse` | `optimized` | 983.21 us | 1.167 ms | 2.644 ms | 623.20 us | 742.09 us | 0.75x | 0.64x | 0.28x | 1.19x |
| `csv_parse` | `idiomatic` | 5.934 ms | 5.877 ms | 5.096 ms | 5.476 ms | 4.184 ms | 0.71x | 0.71x | 0.82x | 0.76x |
| `csv_parse` | `optimized` | 5.935 ms | 5.452 ms | 10.067 ms | 4.093 ms | 4.294 ms | 0.72x | 0.79x | 0.43x | 1.05x |
| `base64` | `idiomatic` | 2.053 ms | 2.576 ms | 2.052 ms | 2.578 ms | 2.460 ms | 1.20x | 0.95x | 1.20x | 0.95x |
| `base64` | `optimized` | 2.116 ms | 1.999 ms | 2.126 ms | 2.412 ms | 1.484 ms | 0.70x | 0.74x | 0.70x | 0.62x |
| `lz_compress` | `idiomatic` | 1.641 ms | 2.429 ms | 1.762 ms | 2.501 ms | 2.130 ms | 1.30x | 0.88x | 1.21x | 0.85x |
| `lz_compress` | `optimized` | 1.666 ms | 1.779 ms | 1.641 ms | 1.728 ms | 1.947 ms | 1.17x | 1.09x | 1.19x | 1.13x |
| `expr_eval` | `idiomatic` | 3.571 ms | 3.719 ms | 3.512 ms | 9.042 ms | 5.020 ms | 1.41x | 1.35x | 1.43x | 0.56x |
| `expr_eval` | `optimized` | 2.572 ms | 2.545 ms | 2.802 ms | 2.513 ms | 3.164 ms | 1.23x | 1.24x | 1.13x | 1.26x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.840 ms | 11.466 ms | 32.880 ms | 58.144 ms | 11.164 ms | 0.94x | 0.97x | 0.34x | 0.19x |
| `sort_u64` | `optimized` | 7.450 ms | 6.879 ms | 7.603 ms | 14.368 ms | 6.947 ms | 0.93x | 1.01x | 0.91x | 0.48x |
| `sort_u32` | `idiomatic` | 10.078 ms | 10.151 ms | 20.334 ms | 29.285 ms | 9.819 ms | 0.97x | 0.97x | 0.48x | 0.34x |
| `sort_u32` | `optimized` | 8.079 ms | 7.801 ms | 8.127 ms | 10.835 ms | 6.672 ms | 0.83x | 0.86x | 0.82x | 0.62x |
| `binary_search` | `idiomatic` | 24.176 ms | 22.978 ms | 22.550 ms | 40.529 ms | 22.982 ms | 0.95x | 1.00x | 1.02x | 0.57x |
| `binary_search` | `optimized` | 22.344 ms | 22.048 ms | 22.696 ms | 41.579 ms | 8.681 ms | 0.39x | 0.39x | 0.38x | 0.21x |
| `string_search` | `idiomatic` | 31.157 ms | 37.311 ms | 29.842 ms | 29.987 ms | 33.303 ms | 1.07x | 0.89x | 1.12x | 1.11x |
| `string_search` | `optimized` | 30.892 ms | 37.389 ms | 52.550 ms | 52.278 ms | 5.537 ms | 0.18x | 0.15x | 0.11x | 0.11x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.493 ms | 5.453 ms | 4.395 ms | 17.109 ms | 6.968 ms | 1.55x | 1.28x | 1.59x | 0.41x |
| `dijkstra` | `optimized` | 3.642 ms | 3.569 ms | 3.574 ms | 9.432 ms | 2.296 ms | 0.63x | 0.64x | 0.64x | 0.24x |
| `kruskal_mst` | `idiomatic` | 8.109 ms | 8.926 ms | 21.340 ms | 37.260 ms | 9.504 ms | 1.17x | 1.06x | 0.45x | 0.26x |
| `kruskal_mst` | `optimized` | 4.618 ms | 4.747 ms | 4.850 ms | 9.140 ms | 4.284 ms | 0.93x | 0.90x | 0.88x | 0.47x |
| `graph_scc_bfs` | `idiomatic` | 4.125 ms | 4.577 ms | 3.286 ms | 5.199 ms | 5.108 ms | 1.24x | 1.12x | 1.55x | 0.98x |
| `graph_scc_bfs` | `optimized` | 2.155 ms | 2.060 ms | 1.974 ms | 3.735 ms | 2.074 ms | 0.96x | 1.01x | 1.05x | 0.56x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 37.250 ms | 28.295 ms | 31.551 ms | 43.541 ms | 33.065 ms | 0.89x | 1.17x | 1.05x | 0.76x |
| `hashmap_u64` | `optimized` | 22.515 ms | 22.890 ms | 23.140 ms | 30.184 ms | 13.667 ms | 0.61x | 0.60x | 0.59x | 0.45x |
| `hashmap_str` | `idiomatic` | 6.600 ms | 23.632 ms | 7.084 ms | 8.859 ms | 7.895 ms | 1.20x | 0.33x | 1.11x | 0.89x |
| `hashmap_str` | `optimized` | 2.313 ms | 2.109 ms | 2.274 ms | 4.641 ms | 1.510 ms | 0.65x | 0.72x | 0.66x | 0.33x |
| `btree_ordered` | `stdlib` | 21.417 ms | 25.308 ms | 20.129 ms | 47.757 ms | 29.477 ms | 1.38x | 1.16x | 1.46x | 0.62x |
| `bitset_ops` | `idiomatic` | 21.211 ms | 24.019 ms | 21.162 ms | 35.817 ms | 17.257 ms | 0.81x | 0.72x | 0.82x | 0.48x |
| `bitset_ops` | `optimized` | 2.251 ms | 23.927 ms | 1.932 ms | 7.660 ms | 96.54 us | 0.04x | 0.00x | 0.05x | 0.01x |
| `lru_cache` | `stdlib` | 7.539 ms | 12.693 ms | 16.953 ms | 16.077 ms | 10.426 ms | 1.38x | 0.82x | 0.61x | 0.65x |
| `fenwick_tree` | `stdlib` | 27.625 ms | 28.039 ms | 27.008 ms | 58.370 ms | 35.483 ms | 1.28x | 1.27x | 1.31x | 0.61x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.525 ms | 11.573 ms | 10.803 ms | 31.566 ms | 8.360 ms | 0.98x | 0.72x | 0.77x | 0.26x |
| `lu_solve` | `optimized` | 7.521 ms | 11.571 ms | 3.735 ms | 24.960 ms | 5.638 ms | 0.75x | 0.49x | 1.51x | 0.23x |
| `conv2d_blur` | `idiomatic` | 9.807 ms | 9.328 ms | 13.279 ms | 34.452 ms | 10.682 ms | 1.09x | 1.15x | 0.80x | 0.31x |
| `conv2d_blur` | `optimized` | 7.473 ms | 9.323 ms | 5.783 ms | 18.042 ms | 7.066 ms | 0.95x | 0.76x | 1.22x | 0.39x |
| `prefix_hist` | `idiomatic` | 10.067 ms | 5.540 ms | 6.563 ms | 6.434 ms | 4.220 ms | 0.42x | 0.76x | 0.64x | 0.66x |
| `prefix_hist` | `optimized` | 2.057 ms | 5.551 ms | 2.178 ms | 4.919 ms | 2.285 ms | 1.11x | 0.41x | 1.05x | 0.46x |
| `monte_carlo_pi` | `idiomatic` | 52.053 ms | 49.378 ms | 52.040 ms | 52.047 ms | 21.352 ms | 0.41x | 0.43x | 0.41x | 0.41x |
| `monte_carlo_pi` | `optimized` | 52.051 ms | 49.374 ms | 31.862 ms | 750.0 ns | 17.350 ms | 0.33x | 0.35x | 0.54x | 23132.73x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.478 ms | 6.480 ms | 6.477 ms | 11.385 ms | 6.480 ms | 1.00x | 1.00x | 1.00x | 0.57x |
| `crc32` | `optimized` | 2.977 ms | 2.627 ms | 2.976 ms | 7.443 ms | 2.690 ms | 0.90x | 1.02x | 0.90x | 0.36x |
| `xxhash64` | `idiomatic` | 2.037 ms | 3.546 ms | 1.949 ms | 2.037 ms | 3.130 ms | 1.54x | 0.88x | 1.61x | 1.54x |
| `xxhash64` | `optimized` | 2.103 ms | 1.753 ms | 2.124 ms | 2.321 ms | 592.74 us | 0.28x | 0.34x | 0.28x | 0.26x |
| `varint_codec` | `idiomatic` | 4.399 ms | 6.042 ms | 4.662 ms | 8.292 ms | 5.754 ms | 1.31x | 0.95x | 1.23x | 0.69x |
| `varint_codec` | `optimized` | 6.947 ms | 7.088 ms | 6.917 ms | 7.984 ms | 8.716 ms | 1.25x | 1.23x | 1.26x | 1.09x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.661 ms | 1.668 ms | 1.673 ms | 2.458 ms | 1.47x | 1.48x | 1.47x | 1.47x |
| `utf8_count` | `optimized` | 1.656 ms | 1.661 ms | 4.144 ms | 1.015 ms | 1.446 ms | 0.87x | 0.87x | 0.35x | 1.42x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.688 ms | 4.764 ms | 3.077 ms | 8.750 ms | 3.195 ms | 0.87x | 0.67x | 1.04x | 0.37x |
| `knapsack_dp` | `optimized` | 2.948 ms | 4.762 ms | 1.388 ms | 6.422 ms | 1.866 ms | 0.63x | 0.39x | 1.34x | 0.29x |
| `edit_distance` | `idiomatic` | 3.834 ms | 2.770 ms | 3.775 ms | 3.758 ms | 3.218 ms | 0.84x | 1.16x | 0.85x | 0.86x |
| `edit_distance` | `optimized` | 98.43 us | 90.01 us | 98.05 us | 97.55 us | 75.22 us | 0.76x | 0.84x | 0.77x | 0.77x |
| `nqueens_bt` | `idiomatic` | 95.273 ms | 98.554 ms | 78.454 ms | 86.436 ms | 179.454 ms | 1.88x | 1.82x | 2.29x | 2.08x |
| `nqueens_bt` | `optimized` | 9.977 ms | 9.323 ms | 10.203 ms | 750.0 ns | 8.524 ms | 0.85x | 0.91x | 0.84x | 11364.86x |
| `astar_grid` | `idiomatic` | 7.660 ms | 5.936 ms | 7.271 ms | 22.692 ms | 8.946 ms | 1.17x | 1.51x | 1.23x | 0.39x |
| `astar_grid` | `optimized` | 5.551 ms | 5.334 ms | 5.603 ms | 14.945 ms | 3.094 ms | 0.56x | 0.58x | 0.55x | 0.21x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 11.012 ms | 10.259 ms | 10.138 ms | 16.316 ms | 13.643 ms | 1.24x | 1.33x | 1.35x | 0.84x |
| `huffman_codec` | `optimized` | 2.312 ms | 2.308 ms | 2.305 ms | 4.573 ms | 1.809 ms | 0.78x | 0.78x | 0.78x | 0.40x |
| `hex_codec` | `idiomatic` | 20.724 ms | 22.387 ms | 19.604 ms | 13.332 ms | 22.227 ms | 1.07x | 0.99x | 1.13x | 1.67x |
| `hex_codec` | `optimized` | 9.349 ms | 9.129 ms | 9.432 ms | 15.241 ms | 3.655 ms | 0.39x | 0.40x | 0.39x | 0.24x |
| `glob_match` | `idiomatic` | 577.629 ms | 919.803 ms | 806.018 ms | 1.240 s | 1.246 s | 2.16x | 1.35x | 1.55x | 1.00x |
| `glob_match` | `optimized` | 14.495 ms | 10.694 ms | 11.882 ms | 14.287 ms | 3.270 ms | 0.23x | 0.31x | 0.28x | 0.23x |
| `ip_cidr_match` | `idiomatic` | 22.473 ms | 24.360 ms | 23.553 ms | 45.611 ms | 31.851 ms | 1.42x | 1.31x | 1.35x | 0.70x |
| `ip_cidr_match` | `optimized` | 3.677 ms | 3.582 ms | 3.416 ms | 4.570 ms | 3.193 ms | 0.87x | 0.89x | 0.93x | 0.70x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.014 ms | 11.307 ms | 24.726 ms | 48.771 ms | 12.453 ms | 1.13x | 1.10x | 0.50x | 0.26x |
| `convex_hull` | `optimized` | 2.266 ms | 2.303 ms | 2.658 ms | 3.841 ms | 1.521 ms | 0.67x | 0.66x | 0.57x | 0.40x |
| `aabb_broadphase` | `idiomatic` | 11.216 ms | 12.077 ms | 10.086 ms | 23.910 ms | 12.187 ms | 1.09x | 1.01x | 1.21x | 0.51x |
| `aabb_broadphase` | `optimized` | 435.31 us | 310.04 us | 402.63 us | 519.74 us | 254.41 us | 0.58x | 0.82x | 0.63x | 0.49x |
| `kdtree_nn` | `idiomatic` | 281.216 ms | 302.003 ms | 272.842 ms | 435.363 ms | 603.699 ms | 2.15x | 2.00x | 2.21x | 1.39x |
| `kdtree_nn` | `optimized` | 7.442 ms | 8.256 ms | 7.385 ms | 10.660 ms | 4.633 ms | 0.62x | 0.56x | 0.63x | 0.43x |
| `triangle_raster` | `idiomatic` | 11.237 ms | 12.722 ms | 12.149 ms | 18.965 ms | 17.559 ms | 1.56x | 1.38x | 1.45x | 0.93x |
| `triangle_raster` | `optimized` | 11.295 ms | 12.716 ms | 27.729 ms | 36.045 ms | 7.893 ms | 0.70x | 0.62x | 0.28x | 0.22x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 9.956 ms | 11.407 ms | 9.949 ms | 33.839 ms | 12.769 ms | 1.28x | 1.12x | 1.28x | 0.38x |
| `bigint_mul` | `optimized` | 5.272 ms | 4.833 ms | 5.285 ms | 37.212 ms | 4.240 ms | 0.80x | 0.88x | 0.80x | 0.11x |
| `game_of_life` | `idiomatic` | 120.215 ms | 161.314 ms | 104.985 ms | 108.057 ms | 108.114 ms | 0.90x | 0.67x | 1.03x | 1.00x |
| `game_of_life` | `optimized` | 2.421 ms | 1.934 ms | 2.422 ms | 4.224 ms | 2.500 ms | 1.03x | 1.29x | 1.03x | 0.59x |
| `sparse_spmv` | `idiomatic` | 109.509 ms | 140.547 ms | 127.328 ms | 355.677 ms | 138.503 ms | 1.26x | 0.99x | 1.09x | 0.39x |
| `sparse_spmv` | `optimized` | 34.608 ms | 140.635 ms | 33.245 ms | 120.294 ms | 8.178 ms | 0.24x | 0.06x | 0.25x | 0.07x |
| `bloom_filter` | `idiomatic` | 6.911 ms | 6.662 ms | 6.669 ms | 14.155 ms | 9.668 ms | 1.40x | 1.45x | 1.45x | 0.68x |
| `bloom_filter` | `optimized` | 5.550 ms | 4.356 ms | 5.327 ms | 21.751 ms | 7.158 ms | 1.29x | 1.64x | 1.34x | 0.33x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew).
