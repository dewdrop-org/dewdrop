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
| Clang C | 99 | 1.3694× | 10 |
| Rust | 99 | 1.2314× | 22 |
| Zig | 99 | 1.3336× | 21 |
| Upstream Goose | 99 | 1.0419× | 56 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.11x | 1.03x | 1.31x | 1.37x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.10x | 1.07x | 1.70x | 1.46x |
| Best-Case Optimized | 48 | 1.00x | 1.12x | 0.98x | 1.00x | 1.28x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 0.82x | 1.13x | 1.14x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.08x | 1.00x | 1.39x | 1.44x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.09x | 1.12x | 1.10x | 1.38x |
| Sorting & Substring Search | 8 | 1.00x | 1.02x | 1.31x | 1.92x | 1.33x |
| Graph Algorithms | 6 | 1.00x | 1.06x | 1.12x | 2.41x | 1.45x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.06x | 1.84x | 1.31x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.16x | 0.85x | 0.47x | 1.01x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.12x | 1.26x | 1.26x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.86x | 0.48x | 1.43x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.02x | 1.00x | 1.42x | 1.44x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.24x | 1.97x | 1.75x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.20x | 0.99x | 2.76x | 1.77x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 29 ms / 1672.3 KiB | 1624 ms / 2767.6 KiB | 705 ms / 1493.4 KiB | 1030 ms / 2487.2 KiB | 674 ms / 427.9 KiB |
| `02_int_crypto` | 29 ms / 1721.4 KiB | 1583 ms / 2762.1 KiB | 751 ms / 1516.5 KiB | 528 ms / 2498.5 KiB | 631 ms / 405.7 KiB |
| `03_parsing_codecs` | 30 ms / 1692.1 KiB | 1849 ms / 2785.5 KiB | 1626 ms / 1881.8 KiB | 434 ms / 2475.7 KiB | 631 ms / 414.8 KiB |
| `04_sorting_search` | 29 ms / 1669.3 KiB | 1697 ms / 2779.8 KiB | 846 ms / 1512.0 KiB | 515 ms / 2510.4 KiB | 673 ms / 655.8 KiB |
| `05_graphs` | 29 ms / 1673.5 KiB | 1601 ms / 2765.6 KiB | 653 ms / 1487.4 KiB | 548 ms / 2482.5 KiB | 661 ms / 530.2 KiB |
| `06_stdlib_collections` | 29 ms / 1696.1 KiB | 1900 ms / 2802.9 KiB | 915 ms / 1573.2 KiB | 614 ms / 2508.7 KiB | 622 ms / 399.1 KiB |
| `07_numerical_linalg` | 29 ms / 1665.2 KiB | 1577 ms / 2757.3 KiB | 517 ms / 1386.0 KiB | 512 ms / 2469.0 KiB | 633 ms / 396.6 KiB |
| `08_codecs_hashing` | 29 ms / 1672.3 KiB | 1671 ms / 2775.3 KiB | 521 ms / 1372.0 KiB | 490 ms / 2471.9 KiB | 631 ms / 393.7 KiB |
| `09_dp_search` | 29 ms / 1680.4 KiB | 1658 ms / 2763.4 KiB | 599 ms / 1404.0 KiB | 526 ms / 2491.0 KiB | 626 ms / 394.2 KiB |
| `10_text_encoding` | 30 ms / 1675.4 KiB | 1776 ms / 2791.3 KiB | 623 ms / 1437.2 KiB | 875 ms / 2589.8 KiB | 640 ms / 423.8 KiB |
| `11_geometry_spatial` | 29 ms / 1677.2 KiB | 1721 ms / 2783.0 KiB | 9000 ms / 5435.8 KiB | 673 ms / 2548.2 KiB | 672 ms / 545.4 KiB |
| `12_math_sim` | 29 ms / 1693.9 KiB | 1712 ms / 2767.6 KiB | 612 ms / 1431.5 KiB | 435 ms / 2480.9 KiB | 624 ms / 399.9 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 68.810 ms | 61.013 ms | 67.554 ms | 76.594 ms | 96.848 ms | 1.41x | 1.59x | 1.43x | 1.26x |
| `nbody` | `optimized` | 68.795 ms | 61.010 ms | 68.149 ms | 61.977 ms | 96.959 ms | 1.41x | 1.59x | 1.42x | 1.56x |
| `mandelbrot` | `idiomatic` | 98.676 ms | 119.448 ms | 119.437 ms | 119.438 ms | 140.216 ms | 1.42x | 1.17x | 1.17x | 1.17x |
| `mandelbrot` | `optimized` | 9.767 ms | 10.961 ms | 7.038 ms | 6.385 ms | 14.763 ms | 1.51x | 1.35x | 2.10x | 2.31x |
| `matmul` | `idiomatic` | 29.582 ms | 39.907 ms | 40.561 ms | 131.943 ms | 37.126 ms | 1.26x | 0.93x | 0.92x | 0.28x |
| `matmul` | `optimized` | 29.572 ms | 39.909 ms | 8.935 ms | 32.243 ms | 8.321 ms | 0.28x | 0.21x | 0.93x | 0.26x |
| `spectral_norm` | `idiomatic` | 273.446 ms | 309.758 ms | 303.356 ms | 318.657 ms | 303.364 ms | 1.11x | 0.98x | 1.00x | 0.95x |
| `spectral_norm` | `optimized` | 273.459 ms | 309.738 ms | 259.256 ms | 297.816 ms | 303.373 ms | 1.11x | 0.98x | 1.17x | 1.02x |
| `raytrace_spheres` | `idiomatic` | 12.097 ms | 10.918 ms | 11.085 ms | 13.783 ms | 17.428 ms | 1.44x | 1.60x | 1.57x | 1.26x |
| `raytrace_spheres` | `optimized` | 12.097 ms | 10.917 ms | 5.120 ms | 7.577 ms | 16.792 ms | 1.39x | 1.54x | 3.28x | 2.22x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 20.206 ms | 20.095 ms | 17.562 ms | 16.190 ms | 21.074 ms | 1.04x | 1.05x | 1.20x | 1.30x |
| `sieve` | `optimized` | 4.805 ms | 19.983 ms | 3.323 ms | 4.026 ms | 5.873 ms | 1.22x | 0.29x | 1.77x | 1.46x |
| `sha256` | `idiomatic` | 7.902 ms | 7.659 ms | 7.570 ms | 7.564 ms | 11.722 ms | 1.48x | 1.53x | 1.55x | 1.55x |
| `sha256` | `optimized` | 7.345 ms | 6.802 ms | 7.560 ms | 7.679 ms | 12.518 ms | 1.70x | 1.84x | 1.66x | 1.63x |
| `chacha20` | `idiomatic` | 11.317 ms | 10.803 ms | 11.329 ms | 11.327 ms | 21.194 ms | 1.87x | 1.96x | 1.87x | 1.87x |
| `chacha20` | `optimized` | 11.316 ms | 10.804 ms | 33.223 ms | 23.889 ms | 21.165 ms | 1.87x | 1.96x | 0.64x | 0.89x |
| `fft` | `idiomatic` | 2.549 ms | 2.153 ms | 3.004 ms | 9.302 ms | 3.839 ms | 1.51x | 1.78x | 1.28x | 0.41x |
| `fft` | `optimized` | 3.348 ms | 2.152 ms | 1.688 ms | 8.831 ms | 3.596 ms | 1.07x | 1.67x | 2.13x | 0.41x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 983.04 us | 1.159 ms | 670.28 us | 1.109 ms | 1.285 ms | 1.31x | 1.11x | 1.92x | 1.16x |
| `json_parse` | `optimized` | 983.21 us | 1.167 ms | 2.644 ms | 623.20 us | 1.298 ms | 1.32x | 1.11x | 0.49x | 2.08x |
| `csv_parse` | `idiomatic` | 5.934 ms | 5.877 ms | 5.096 ms | 5.476 ms | 6.162 ms | 1.04x | 1.05x | 1.21x | 1.13x |
| `csv_parse` | `optimized` | 5.935 ms | 5.452 ms | 10.067 ms | 4.093 ms | 5.476 ms | 0.92x | 1.00x | 0.54x | 1.34x |
| `base64` | `idiomatic` | 2.053 ms | 2.576 ms | 2.052 ms | 2.578 ms | 3.079 ms | 1.50x | 1.20x | 1.50x | 1.19x |
| `base64` | `optimized` | 2.116 ms | 1.999 ms | 2.126 ms | 2.412 ms | 1.988 ms | 0.94x | 0.99x | 0.94x | 0.82x |
| `lz_compress` | `idiomatic` | 1.641 ms | 2.429 ms | 1.762 ms | 2.501 ms | 2.844 ms | 1.73x | 1.17x | 1.61x | 1.14x |
| `lz_compress` | `optimized` | 1.666 ms | 1.779 ms | 1.641 ms | 1.728 ms | 2.343 ms | 1.41x | 1.32x | 1.43x | 1.36x |
| `expr_eval` | `idiomatic` | 3.571 ms | 3.719 ms | 3.512 ms | 9.042 ms | 8.787 ms | 2.46x | 2.36x | 2.50x | 0.97x |
| `expr_eval` | `optimized` | 2.572 ms | 2.545 ms | 2.802 ms | 2.513 ms | 4.489 ms | 1.75x | 1.76x | 1.60x | 1.79x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.840 ms | 11.466 ms | 32.880 ms | 58.144 ms | 14.845 ms | 1.25x | 1.29x | 0.45x | 0.26x |
| `sort_u64` | `optimized` | 7.450 ms | 6.879 ms | 7.603 ms | 14.368 ms | 9.036 ms | 1.21x | 1.31x | 1.19x | 0.63x |
| `sort_u32` | `idiomatic` | 10.078 ms | 10.151 ms | 20.334 ms | 29.285 ms | 13.551 ms | 1.34x | 1.34x | 0.67x | 0.46x |
| `sort_u32` | `optimized` | 8.079 ms | 7.801 ms | 8.127 ms | 10.835 ms | 9.230 ms | 1.14x | 1.18x | 1.14x | 0.85x |
| `binary_search` | `idiomatic` | 24.176 ms | 22.978 ms | 22.550 ms | 40.529 ms | 26.792 ms | 1.11x | 1.17x | 1.19x | 0.66x |
| `binary_search` | `optimized` | 22.344 ms | 22.048 ms | 22.696 ms | 41.579 ms | 26.450 ms | 1.18x | 1.20x | 1.17x | 0.64x |
| `string_search` | `idiomatic` | 31.157 ms | 37.311 ms | 29.842 ms | 29.987 ms | 50.191 ms | 1.61x | 1.35x | 1.68x | 1.67x |
| `string_search` | `optimized` | 30.892 ms | 37.389 ms | 52.550 ms | 52.278 ms | 61.679 ms | 2.00x | 1.65x | 1.17x | 1.18x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.493 ms | 5.453 ms | 4.395 ms | 17.109 ms | 7.997 ms | 1.78x | 1.47x | 1.82x | 0.47x |
| `dijkstra` | `optimized` | 3.642 ms | 3.569 ms | 3.574 ms | 9.432 ms | 5.373 ms | 1.48x | 1.51x | 1.50x | 0.57x |
| `kruskal_mst` | `idiomatic` | 8.109 ms | 8.926 ms | 21.340 ms | 37.260 ms | 12.389 ms | 1.53x | 1.39x | 0.58x | 0.33x |
| `kruskal_mst` | `optimized` | 4.618 ms | 4.747 ms | 4.850 ms | 9.140 ms | 5.804 ms | 1.26x | 1.22x | 1.20x | 0.64x |
| `graph_scc_bfs` | `idiomatic` | 4.125 ms | 4.577 ms | 3.286 ms | 5.199 ms | 6.056 ms | 1.47x | 1.32x | 1.84x | 1.17x |
| `graph_scc_bfs` | `optimized` | 2.155 ms | 2.060 ms | 1.974 ms | 3.735 ms | 2.692 ms | 1.25x | 1.31x | 1.36x | 0.72x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 37.250 ms | 28.295 ms | 31.551 ms | 43.541 ms | 43.867 ms | 1.18x | 1.55x | 1.39x | 1.01x |
| `hashmap_u64` | `optimized` | 22.515 ms | 22.890 ms | 23.140 ms | 30.184 ms | 23.755 ms | 1.06x | 1.04x | 1.03x | 0.79x |
| `hashmap_str` | `idiomatic` | 6.600 ms | 23.632 ms | 7.084 ms | 8.859 ms | 12.590 ms | 1.91x | 0.53x | 1.78x | 1.42x |
| `hashmap_str` | `optimized` | 2.313 ms | 2.109 ms | 2.274 ms | 4.641 ms | 1.902 ms | 0.82x | 0.90x | 0.84x | 0.41x |
| `btree_ordered` | `stdlib` | 21.417 ms | 25.308 ms | 20.129 ms | 47.757 ms | 35.018 ms | 1.64x | 1.38x | 1.74x | 0.73x |
| `bitset_ops` | `idiomatic` | 21.211 ms | 24.019 ms | 21.162 ms | 35.817 ms | 17.438 ms | 0.82x | 0.73x | 0.82x | 0.49x |
| `bitset_ops` | `optimized` | 2.251 ms | 23.927 ms | 1.932 ms | 7.660 ms | 3.675 ms | 1.63x | 0.15x | 1.90x | 0.48x |
| `lru_cache` | `stdlib` | 7.539 ms | 12.693 ms | 16.953 ms | 16.077 ms | 12.933 ms | 1.72x | 1.02x | 0.76x | 0.80x |
| `fenwick_tree` | `stdlib` | 27.625 ms | 28.039 ms | 27.008 ms | 58.370 ms | 42.346 ms | 1.53x | 1.51x | 1.57x | 0.73x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.525 ms | 11.573 ms | 10.803 ms | 31.566 ms | 8.583 ms | 1.01x | 0.74x | 0.79x | 0.27x |
| `lu_solve` | `optimized` | 7.521 ms | 11.571 ms | 3.735 ms | 24.960 ms | 7.850 ms | 1.04x | 0.68x | 2.10x | 0.31x |
| `conv2d_blur` | `idiomatic` | 9.807 ms | 9.328 ms | 13.279 ms | 34.452 ms | 14.319 ms | 1.46x | 1.54x | 1.08x | 0.42x |
| `conv2d_blur` | `optimized` | 7.473 ms | 9.323 ms | 5.783 ms | 18.042 ms | 13.748 ms | 1.84x | 1.47x | 2.38x | 0.76x |
| `prefix_hist` | `idiomatic` | 10.067 ms | 5.540 ms | 6.563 ms | 6.434 ms | 4.749 ms | 0.47x | 0.86x | 0.72x | 0.74x |
| `prefix_hist` | `optimized` | 2.057 ms | 5.551 ms | 2.178 ms | 4.919 ms | 2.991 ms | 1.45x | 0.54x | 1.37x | 0.61x |
| `monte_carlo_pi` | `idiomatic` | 52.053 ms | 49.378 ms | 52.040 ms | 52.047 ms | 68.082 ms | 1.31x | 1.38x | 1.31x | 1.31x |
| `monte_carlo_pi` | `optimized` | 52.051 ms | 49.374 ms | 31.862 ms | 750.0 ns | 23.023 ms | 0.44x | 0.47x | 0.72x | 30697.52x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.478 ms | 6.480 ms | 6.477 ms | 11.385 ms | 7.884 ms | 1.22x | 1.22x | 1.22x | 0.69x |
| `crc32` | `optimized` | 2.977 ms | 2.627 ms | 2.976 ms | 7.443 ms | 4.640 ms | 1.56x | 1.77x | 1.56x | 0.62x |
| `xxhash64` | `idiomatic` | 2.037 ms | 3.546 ms | 1.949 ms | 2.037 ms | 2.651 ms | 1.30x | 0.75x | 1.36x | 1.30x |
| `xxhash64` | `optimized` | 2.103 ms | 1.753 ms | 2.124 ms | 2.321 ms | 1.008 ms | 0.48x | 0.58x | 0.47x | 0.43x |
| `varint_codec` | `idiomatic` | 4.399 ms | 6.042 ms | 4.662 ms | 8.292 ms | 7.127 ms | 1.62x | 1.18x | 1.53x | 0.86x |
| `varint_codec` | `optimized` | 6.947 ms | 7.088 ms | 6.917 ms | 7.984 ms | 8.907 ms | 1.28x | 1.26x | 1.29x | 1.12x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.661 ms | 1.668 ms | 1.673 ms | 2.989 ms | 1.79x | 1.80x | 1.79x | 1.79x |
| `utf8_count` | `optimized` | 1.656 ms | 1.661 ms | 4.144 ms | 1.015 ms | 2.384 ms | 1.44x | 1.43x | 0.58x | 2.35x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.688 ms | 4.764 ms | 3.077 ms | 8.750 ms | 4.040 ms | 1.10x | 0.85x | 1.31x | 0.46x |
| `knapsack_dp` | `optimized` | 2.948 ms | 4.762 ms | 1.388 ms | 6.422 ms | 4.021 ms | 1.36x | 0.84x | 2.90x | 0.63x |
| `edit_distance` | `idiomatic` | 3.834 ms | 2.770 ms | 3.775 ms | 3.758 ms | 5.921 ms | 1.54x | 2.14x | 1.57x | 1.58x |
| `edit_distance` | `optimized` | 98.43 us | 90.01 us | 98.05 us | 97.55 us | 121.75 us | 1.24x | 1.35x | 1.24x | 1.25x |
| `nqueens_bt` | `idiomatic` | 95.273 ms | 98.554 ms | 78.454 ms | 86.436 ms | 177.447 ms | 1.86x | 1.80x | 2.26x | 2.05x |
| `nqueens_bt` | `optimized` | 9.977 ms | 9.323 ms | 10.203 ms | 750.0 ns | 13.152 ms | 1.32x | 1.41x | 1.29x | 17536.49x |
| `astar_grid` | `idiomatic` | 7.660 ms | 5.936 ms | 7.271 ms | 22.692 ms | 10.280 ms | 1.34x | 1.73x | 1.41x | 0.45x |
| `astar_grid` | `optimized` | 5.551 ms | 5.334 ms | 5.603 ms | 14.945 ms | 10.116 ms | 1.82x | 1.90x | 1.81x | 0.68x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 11.012 ms | 10.259 ms | 10.138 ms | 16.316 ms | 15.202 ms | 1.38x | 1.48x | 1.50x | 0.93x |
| `huffman_codec` | `optimized` | 2.312 ms | 2.308 ms | 2.305 ms | 4.573 ms | 3.106 ms | 1.34x | 1.35x | 1.35x | 0.68x |
| `hex_codec` | `idiomatic` | 20.724 ms | 22.387 ms | 19.604 ms | 13.332 ms | 30.350 ms | 1.46x | 1.36x | 1.55x | 2.28x |
| `hex_codec` | `optimized` | 9.349 ms | 9.129 ms | 9.432 ms | 15.241 ms | 8.045 ms | 0.86x | 0.88x | 0.85x | 0.53x |
| `glob_match` | `idiomatic` | 577.629 ms | 919.803 ms | 806.018 ms | 1.240 s | 1.193 s | 2.07x | 1.30x | 1.48x | 0.96x |
| `glob_match` | `optimized` | 14.495 ms | 10.694 ms | 11.882 ms | 14.287 ms | 37.329 ms | 2.58x | 3.49x | 3.14x | 2.61x |
| `ip_cidr_match` | `idiomatic` | 22.473 ms | 24.360 ms | 23.553 ms | 45.611 ms | 37.007 ms | 1.65x | 1.52x | 1.57x | 0.81x |
| `ip_cidr_match` | `optimized` | 3.677 ms | 3.582 ms | 3.416 ms | 4.570 ms | 3.373 ms | 0.92x | 0.94x | 0.99x | 0.74x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.014 ms | 11.307 ms | 24.726 ms | 48.771 ms | 17.077 ms | 1.55x | 1.51x | 0.69x | 0.35x |
| `convex_hull` | `optimized` | 2.266 ms | 2.303 ms | 2.658 ms | 3.841 ms | 3.035 ms | 1.34x | 1.32x | 1.14x | 0.79x |
| `aabb_broadphase` | `idiomatic` | 11.216 ms | 12.077 ms | 10.086 ms | 23.910 ms | 13.982 ms | 1.25x | 1.16x | 1.39x | 0.58x |
| `aabb_broadphase` | `optimized` | 435.31 us | 310.04 us | 402.63 us | 519.74 us | 556.13 us | 1.28x | 1.79x | 1.38x | 1.07x |
| `kdtree_nn` | `idiomatic` | 281.216 ms | 302.003 ms | 272.842 ms | 435.363 ms | 772.780 ms | 2.75x | 2.56x | 2.83x | 1.78x |
| `kdtree_nn` | `optimized` | 7.442 ms | 8.256 ms | 7.385 ms | 10.660 ms | 12.523 ms | 1.68x | 1.52x | 1.70x | 1.17x |
| `triangle_raster` | `idiomatic` | 11.237 ms | 12.722 ms | 12.149 ms | 18.965 ms | 44.839 ms | 3.99x | 3.52x | 3.69x | 2.36x |
| `triangle_raster` | `optimized` | 11.295 ms | 12.716 ms | 27.729 ms | 36.045 ms | 16.011 ms | 1.42x | 1.26x | 0.58x | 0.44x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 9.956 ms | 11.407 ms | 9.949 ms | 33.839 ms | 19.882 ms | 2.00x | 1.74x | 2.00x | 0.59x |
| `bigint_mul` | `optimized` | 5.272 ms | 4.833 ms | 5.285 ms | 37.212 ms | 11.142 ms | 2.11x | 2.31x | 2.11x | 0.30x |
| `game_of_life` | `idiomatic` | 120.215 ms | 161.314 ms | 104.985 ms | 108.057 ms | 195.470 ms | 1.63x | 1.21x | 1.86x | 1.81x |
| `game_of_life` | `optimized` | 2.421 ms | 1.934 ms | 2.422 ms | 4.224 ms | 5.263 ms | 2.17x | 2.72x | 2.17x | 1.25x |
| `sparse_spmv` | `idiomatic` | 109.509 ms | 140.547 ms | 127.328 ms | 355.677 ms | 145.075 ms | 1.32x | 1.03x | 1.14x | 0.41x |
| `sparse_spmv` | `optimized` | 34.608 ms | 140.635 ms | 33.245 ms | 120.294 ms | 49.121 ms | 1.42x | 0.35x | 1.48x | 0.41x |
| `bloom_filter` | `idiomatic` | 6.911 ms | 6.662 ms | 6.669 ms | 14.155 ms | 12.147 ms | 1.76x | 1.82x | 1.82x | 0.86x |
| `bloom_filter` | `optimized` | 5.550 ms | 4.356 ms | 5.327 ms | 21.751 ms | 11.017 ms | 1.99x | 2.53x | 2.07x | 0.51x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew).
