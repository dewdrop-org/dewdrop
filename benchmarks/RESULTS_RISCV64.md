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
| Clang C | 99 | 0.8289× | 60 |
| Rust | 99 | 0.7520× | 62 |
| Zig | 99 | 0.7958× | 57 |
| Upstream Goose | 99 | 0.6261× | 79 |
| Dewdrop C (`dew cc`) | 99 | 0.6491× | 82 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.10x | 1.04x | 1.32x | 0.83x | 1.28x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.09x | 1.08x | 1.71x | 1.12x | 1.31x |
| Best-Case Optimized | 48 | 1.00x | 1.12x | 1.00x | 1.01x | 0.60x | 1.25x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 0.82x | 1.14x | 0.67x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.08x | 1.43x | 0.73x | 1.08x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.07x | 1.13x | 1.10x | 0.97x | 1.32x |
| Sorting & Substring Search | 8 | 1.00x | 1.01x | 1.41x | 1.93x | 0.71x | 2.09x |
| Graph Algorithms | 6 | 1.00x | 1.04x | 1.16x | 2.42x | 1.03x | 1.17x |
| Standard Library & Data Structures | 9 | 1.00x | 1.57x | 1.04x | 1.88x | 0.99x | 1.24x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 0.80x | 0.46x | 0.64x | 1.15x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.26x | 1.00x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.99x | 0.87x | 0.48x | 0.83x | 1.27x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.44x | 0.78x | 1.27x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.29x | 1.99x | 0.86x | 1.17x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.18x | 0.98x | 2.77x | 0.90x | 1.35x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 136 ms / 1672.2 KiB | 2112 ms / 2767.6 KiB | 740 ms / 1493.3 KiB | 1104 ms / 2485.9 KiB | 525 ms / 254.2 KiB | 37 ms / 115.5 KiB |
| `02_int_crypto` | 210 ms / 1721.3 KiB | 1913 ms / 2762.1 KiB | 810 ms / 1516.5 KiB | 554 ms / 2497.2 KiB | 15 ms / 214.2 KiB | 31 ms / 120.0 KiB |
| `03_parsing_codecs` | 186 ms / 1692.0 KiB | 2007 ms / 2785.5 KiB | 1610 ms / 1881.8 KiB | 457 ms / 2474.4 KiB | 20 ms / 246.2 KiB | 24 ms / 119.8 KiB |
| `04_sorting_search` | 138 ms / 1669.2 KiB | 2017 ms / 2779.7 KiB | 937 ms / 1512.0 KiB | 548 ms / 2509.1 KiB | 92 ms / 462.0 KiB | 22 ms / 111.8 KiB |
| `05_graphs` | 149 ms / 1673.4 KiB | 1888 ms / 2765.6 KiB | 718 ms / 1487.4 KiB | 582 ms / 2481.2 KiB | 27 ms / 278.2 KiB | 22 ms / 111.8 KiB |
| `06_stdlib_collections` | 209 ms / 1696.0 KiB | 2188 ms / 2802.9 KiB | 975 ms / 1573.2 KiB | 643 ms / 2507.4 KiB | 19 ms / 266.2 KiB | 27 ms / 127.9 KiB |
| `07_numerical_linalg` | 132 ms / 1665.1 KiB | 1752 ms / 2757.3 KiB | 540 ms / 1386.0 KiB | 528 ms / 2467.7 KiB | 11 ms / 210.2 KiB | 24 ms / 115.8 KiB |
| `08_codecs_hashing` | 135 ms / 1672.3 KiB | 1853 ms / 2775.3 KiB | 545 ms / 1372.0 KiB | 515 ms / 2470.6 KiB | 12 ms / 206.2 KiB | 23 ms / 115.6 KiB |
| `09_dp_search` | 137 ms / 1680.2 KiB | 1861 ms / 2763.4 KiB | 642 ms / 1403.9 KiB | 563 ms / 2489.7 KiB | 13 ms / 210.2 KiB | 23 ms / 115.8 KiB |
| `10_text_encoding` | 190 ms / 1675.3 KiB | 2014 ms / 2791.3 KiB | 628 ms / 1437.2 KiB | 891 ms / 2588.5 KiB | 17 ms / 250.2 KiB | 24 ms / 116.2 KiB |
| `11_geometry_spatial` | 171 ms / 1677.2 KiB | 1856 ms / 2783.0 KiB | 9124 ms / 5435.8 KiB | 684 ms / 2547.0 KiB | 30 ms / 322.2 KiB | 24 ms / 115.6 KiB |
| `12_math_sim` | 169 ms / 1693.7 KiB | 1797 ms / 2767.6 KiB | 618 ms / 1431.5 KiB | 435 ms / 2479.6 KiB | 13 ms / 226.2 KiB | 28 ms / 119.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.825 ms | 61.613 ms | 67.723 ms | 77.642 ms | 78.375 ms | 115.558 ms | 1.12x | 1.27x | 1.16x | 1.01x | 0.68x |
| `nbody` | `optimized` | 69.847 ms | 61.614 ms | 68.441 ms | 62.812 ms | 42.183 ms | 115.522 ms | 0.60x | 0.68x | 0.62x | 0.67x | 0.37x |
| `mandelbrot` | `idiomatic` | 98.670 ms | 119.446 ms | 119.435 ms | 119.431 ms | 98.462 ms | 98.517 ms | 1.00x | 0.82x | 0.82x | 0.82x | 1.00x |
| `mandelbrot` | `optimized` | 9.767 ms | 10.959 ms | 7.035 ms | 6.387 ms | 7.686 ms | 10.765 ms | 0.79x | 0.70x | 1.09x | 1.20x | 0.71x |
| `matmul` | `idiomatic` | 30.664 ms | 40.619 ms | 40.590 ms | 138.291 ms | 31.187 ms | 36.890 ms | 1.02x | 0.77x | 0.77x | 0.23x | 0.85x |
| `matmul` | `optimized` | 29.555 ms | 39.798 ms | 9.369 ms | 34.533 ms | 5.515 ms | 37.519 ms | 0.19x | 0.14x | 0.59x | 0.16x | 0.15x |
| `spectral_norm` | `idiomatic` | 273.457 ms | 309.757 ms | 303.368 ms | 321.475 ms | 264.921 ms | 303.327 ms | 0.97x | 0.86x | 0.87x | 0.82x | 0.87x |
| `spectral_norm` | `optimized` | 273.448 ms | 309.725 ms | 259.262 ms | 297.807 ms | 55.796 ms | 303.326 ms | 0.20x | 0.18x | 0.22x | 0.19x | 0.18x |
| `raytrace_spheres` | `idiomatic` | 12.096 ms | 10.918 ms | 11.084 ms | 13.786 ms | 12.614 ms | 14.002 ms | 1.04x | 1.16x | 1.14x | 0.91x | 0.90x |
| `raytrace_spheres` | `optimized` | 12.098 ms | 10.917 ms | 5.128 ms | 7.582 ms | 11.286 ms | 14.006 ms | 0.93x | 1.03x | 2.20x | 1.49x | 0.81x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 20.867 ms | 23.397 ms | 18.962 ms | 17.924 ms | 17.690 ms | 24.290 ms | 0.85x | 0.76x | 0.93x | 0.99x | 0.73x |
| `sieve` | `optimized` | 5.362 ms | 23.138 ms | 4.610 ms | 4.618 ms | 2.417 ms | 5.346 ms | 0.45x | 0.10x | 0.52x | 0.52x | 0.45x |
| `sha256` | `idiomatic` | 8.209 ms | 7.904 ms | 7.843 ms | 7.864 ms | 6.251 ms | 8.022 ms | 0.76x | 0.79x | 0.80x | 0.79x | 0.78x |
| `sha256` | `optimized` | 7.609 ms | 6.848 ms | 7.934 ms | 8.111 ms | 6.239 ms | 8.717 ms | 0.82x | 0.91x | 0.79x | 0.77x | 0.72x |
| `chacha20` | `idiomatic` | 11.314 ms | 10.802 ms | 11.324 ms | 11.325 ms | 8.594 ms | 10.749 ms | 0.76x | 0.80x | 0.76x | 0.76x | 0.80x |
| `chacha20` | `optimized` | 11.314 ms | 10.803 ms | 43.340 ms | 24.131 ms | 7.238 ms | 10.747 ms | 0.64x | 0.67x | 0.17x | 0.30x | 0.67x |
| `fft` | `idiomatic` | 2.527 ms | 2.153 ms | 3.004 ms | 9.563 ms | 2.499 ms | 4.162 ms | 0.99x | 1.16x | 0.83x | 0.26x | 0.60x |
| `fft` | `optimized` | 3.335 ms | 2.153 ms | 1.684 ms | 9.374 ms | 2.358 ms | 3.125 ms | 0.71x | 1.10x | 1.40x | 0.25x | 0.75x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 984.39 us | 1.171 ms | 673.94 us | 1.110 ms | 1.087 ms | 1.016 ms | 1.10x | 0.93x | 1.61x | 0.98x | 1.07x |
| `json_parse` | `optimized` | 978.48 us | 1.169 ms | 3.005 ms | 625.00 us | 714.11 us | 1.016 ms | 0.73x | 0.61x | 0.24x | 1.14x | 0.70x |
| `csv_parse` | `idiomatic` | 5.934 ms | 5.939 ms | 5.096 ms | 5.359 ms | 4.724 ms | 5.695 ms | 0.80x | 0.80x | 0.93x | 0.88x | 0.83x |
| `csv_parse` | `optimized` | 5.932 ms | 5.466 ms | 10.313 ms | 4.104 ms | 4.749 ms | 5.691 ms | 0.80x | 0.87x | 0.46x | 1.16x | 0.83x |
| `base64` | `idiomatic` | 2.344 ms | 2.606 ms | 2.313 ms | 3.102 ms | 2.620 ms | 3.452 ms | 1.12x | 1.01x | 1.13x | 0.84x | 0.76x |
| `base64` | `optimized` | 2.283 ms | 2.120 ms | 2.339 ms | 2.740 ms | 1.542 ms | 2.646 ms | 0.68x | 0.73x | 0.66x | 0.56x | 0.58x |
| `lz_compress` | `idiomatic` | 1.747 ms | 2.429 ms | 1.866 ms | 2.506 ms | 2.129 ms | 2.454 ms | 1.22x | 0.88x | 1.14x | 0.85x | 0.87x |
| `lz_compress` | `optimized` | 1.888 ms | 1.978 ms | 1.847 ms | 1.889 ms | 2.267 ms | 2.570 ms | 1.20x | 1.15x | 1.23x | 1.20x | 0.88x |
| `expr_eval` | `idiomatic` | 3.823 ms | 3.771 ms | 3.653 ms | 9.442 ms | 4.356 ms | 13.933 ms | 1.14x | 1.16x | 1.19x | 0.46x | 0.31x |
| `expr_eval` | `optimized` | 2.562 ms | 2.584 ms | 2.800 ms | 2.534 ms | 2.935 ms | 3.403 ms | 1.15x | 1.14x | 1.05x | 1.16x | 0.86x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.981 ms | 11.361 ms | 41.588 ms | 61.617 ms | 12.089 ms | 17.041 ms | 1.01x | 1.06x | 0.29x | 0.20x | 0.71x |
| `sort_u64` | `optimized` | 8.107 ms | 7.584 ms | 8.116 ms | 15.218 ms | 6.995 ms | 11.498 ms | 0.86x | 0.92x | 0.86x | 0.46x | 0.61x |
| `sort_u32` | `idiomatic` | 10.137 ms | 9.943 ms | 24.114 ms | 31.451 ms | 10.632 ms | 15.220 ms | 1.05x | 1.07x | 0.44x | 0.34x | 0.70x |
| `sort_u32` | `optimized` | 8.709 ms | 8.374 ms | 8.763 ms | 11.400 ms | 6.638 ms | 10.647 ms | 0.76x | 0.79x | 0.76x | 0.58x | 0.62x |
| `binary_search` | `idiomatic` | 24.577 ms | 23.076 ms | 22.680 ms | 40.400 ms | 25.055 ms | 27.489 ms | 1.02x | 1.09x | 1.10x | 0.62x | 0.91x |
| `binary_search` | `optimized` | 22.369 ms | 22.139 ms | 22.945 ms | 41.848 ms | 8.234 ms | 24.861 ms | 0.37x | 0.37x | 0.36x | 0.20x | 0.33x |
| `string_search` | `idiomatic` | 31.338 ms | 37.488 ms | 29.825 ms | 29.928 ms | 34.378 ms | 279.022 ms | 1.10x | 0.92x | 1.15x | 1.15x | 0.12x |
| `string_search` | `optimized` | 31.084 ms | 37.397 ms | 65.383 ms | 52.277 ms | 6.791 ms | 279.023 ms | 0.22x | 0.18x | 0.10x | 0.13x | 0.02x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.449 ms | 5.491 ms | 4.430 ms | 17.578 ms | 6.851 ms | 4.698 ms | 1.54x | 1.25x | 1.55x | 0.39x | 1.46x |
| `dijkstra` | `optimized` | 3.640 ms | 3.590 ms | 3.585 ms | 9.539 ms | 2.312 ms | 3.893 ms | 0.64x | 0.64x | 0.64x | 0.24x | 0.59x |
| `kruskal_mst` | `idiomatic` | 8.294 ms | 8.593 ms | 26.455 ms | 39.288 ms | 9.695 ms | 13.823 ms | 1.17x | 1.13x | 0.37x | 0.25x | 0.70x |
| `kruskal_mst` | `optimized` | 4.917 ms | 4.897 ms | 5.142 ms | 9.377 ms | 4.355 ms | 5.440 ms | 0.89x | 0.89x | 0.85x | 0.46x | 0.80x |
| `graph_scc_bfs` | `idiomatic` | 4.280 ms | 4.645 ms | 3.363 ms | 5.272 ms | 4.974 ms | 4.187 ms | 1.16x | 1.07x | 1.48x | 0.94x | 1.19x |
| `graph_scc_bfs` | `optimized` | 2.152 ms | 2.024 ms | 2.007 ms | 3.764 ms | 2.138 ms | 2.658 ms | 0.99x | 1.06x | 1.07x | 0.57x | 0.80x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 39.452 ms | 28.434 ms | 31.752 ms | 44.561 ms | 56.082 ms | 36.364 ms | 1.42x | 1.97x | 1.77x | 1.26x | 1.54x |
| `hashmap_u64` | `optimized` | 23.265 ms | 22.709 ms | 23.116 ms | 30.420 ms | 15.101 ms | 24.998 ms | 0.65x | 0.66x | 0.65x | 0.50x | 0.60x |
| `hashmap_str` | `idiomatic` | 6.819 ms | 24.525 ms | 7.173 ms | 8.975 ms | 30.532 ms | 11.100 ms | 4.48x | 1.24x | 4.26x | 3.40x | 2.75x |
| `hashmap_str` | `optimized` | 2.336 ms | 2.195 ms | 2.272 ms | 4.749 ms | 1.580 ms | 2.988 ms | 0.68x | 0.72x | 0.70x | 0.33x | 0.53x |
| `btree_ordered` | `stdlib` | 21.437 ms | 25.230 ms | 20.120 ms | 51.983 ms | 38.126 ms | 40.018 ms | 1.78x | 1.51x | 1.89x | 0.73x | 0.95x |
| `bitset_ops` | `idiomatic` | 21.576 ms | 24.130 ms | 21.544 ms | 36.471 ms | 17.012 ms | 23.511 ms | 0.79x | 0.71x | 0.79x | 0.47x | 0.72x |
| `bitset_ops` | `optimized` | 2.252 ms | 24.055 ms | 1.931 ms | 8.643 ms | 95.19 us | 2.943 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.03x |
| `lru_cache` | `stdlib` | 7.504 ms | 13.002 ms | 17.244 ms | 16.462 ms | 39.272 ms | 9.507 ms | 5.23x | 3.02x | 2.28x | 2.39x | 4.13x |
| `fenwick_tree` | `stdlib` | 27.937 ms | 27.410 ms | 26.982 ms | 58.768 ms | 30.133 ms | 28.456 ms | 1.08x | 1.10x | 1.12x | 0.51x | 1.06x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.502 ms | 11.641 ms | 11.263 ms | 32.500 ms | 8.363 ms | 12.160 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.69x |
| `lu_solve` | `optimized` | 7.867 ms | 11.597 ms | 3.825 ms | 25.909 ms | 5.834 ms | 9.513 ms | 0.74x | 0.50x | 1.53x | 0.23x | 0.61x |
| `conv2d_blur` | `idiomatic` | 10.305 ms | 9.830 ms | 10.730 ms | 34.878 ms | 9.220 ms | 16.039 ms | 0.89x | 0.94x | 0.86x | 0.26x | 0.57x |
| `conv2d_blur` | `optimized` | 8.173 ms | 9.823 ms | 5.913 ms | 19.382 ms | 7.613 ms | 11.156 ms | 0.93x | 0.78x | 1.29x | 0.39x | 0.68x |
| `prefix_hist` | `idiomatic` | 11.797 ms | 5.723 ms | 6.725 ms | 6.895 ms | 3.971 ms | 8.970 ms | 0.34x | 0.69x | 0.59x | 0.58x | 0.44x |
| `prefix_hist` | `optimized` | 2.187 ms | 5.707 ms | 2.262 ms | 5.293 ms | 2.237 ms | 2.610 ms | 1.02x | 0.39x | 0.99x | 0.42x | 0.86x |
| `monte_carlo_pi` | `idiomatic` | 52.044 ms | 49.374 ms | 52.041 ms | 52.048 ms | 21.769 ms | 50.003 ms | 0.42x | 0.44x | 0.42x | 0.42x | 0.44x |
| `monte_carlo_pi` | `optimized` | 52.041 ms | 49.371 ms | 31.860 ms | 750.0 ns | 17.352 ms | 50.004 ms | 0.33x | 0.35x | 0.54x | 23135.65x | 0.35x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.478 ms | 6.477 ms | 6.476 ms | 11.383 ms | 6.831 ms | 7.179 ms | 1.05x | 1.05x | 1.05x | 0.60x | 0.95x |
| `crc32` | `optimized` | 2.978 ms | 2.627 ms | 2.975 ms | 7.620 ms | 2.951 ms | 4.683 ms | 0.99x | 1.12x | 0.99x | 0.39x | 0.63x |
| `xxhash64` | `idiomatic` | 2.080 ms | 3.547 ms | 1.992 ms | 2.080 ms | 2.978 ms | 2.452 ms | 1.43x | 0.84x | 1.49x | 1.43x | 1.21x |
| `xxhash64` | `optimized` | 2.189 ms | 1.752 ms | 2.211 ms | 2.538 ms | 1.161 ms | 2.801 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.41x |
| `varint_codec` | `idiomatic` | 4.519 ms | 6.583 ms | 4.687 ms | 8.273 ms | 5.912 ms | 5.456 ms | 1.31x | 0.90x | 1.26x | 0.71x | 1.08x |
| `varint_codec` | `optimized` | 7.831 ms | 8.229 ms | 7.868 ms | 8.230 ms | 9.025 ms | 8.913 ms | 1.15x | 1.10x | 1.15x | 1.10x | 1.01x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.664 ms | 1.666 ms | 1.672 ms | 1.869 ms | 1.792 ms | 1.12x | 1.12x | 1.12x | 1.12x | 1.04x |
| `utf8_count` | `optimized` | 1.656 ms | 1.663 ms | 4.805 ms | 1.017 ms | 1.193 ms | 1.791 ms | 0.72x | 0.72x | 0.25x | 1.17x | 0.67x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.701 ms | 4.759 ms | 3.077 ms | 9.008 ms | 3.181 ms | 4.082 ms | 0.86x | 0.67x | 1.03x | 0.35x | 0.78x |
| `knapsack_dp` | `optimized` | 2.948 ms | 4.756 ms | 1.426 ms | 6.558 ms | 1.673 ms | 3.139 ms | 0.57x | 0.35x | 1.17x | 0.26x | 0.53x |
| `edit_distance` | `idiomatic` | 4.017 ms | 2.810 ms | 3.957 ms | 3.942 ms | 3.220 ms | 3.388 ms | 0.80x | 1.15x | 0.81x | 0.82x | 0.95x |
| `edit_distance` | `optimized` | 101.12 us | 92.70 us | 100.84 us | 100.28 us | 75.52 us | 105.45 us | 0.75x | 0.81x | 0.75x | 0.75x | 0.72x |
| `nqueens_bt` | `idiomatic` | 102.829 ms | 103.987 ms | 85.620 ms | 93.987 ms | 117.359 ms | 143.941 ms | 1.14x | 1.13x | 1.37x | 1.25x | 0.82x |
| `nqueens_bt` | `optimized` | 9.979 ms | 9.336 ms | 10.201 ms | 750.0 ns | 9.226 ms | 26.510 ms | 0.92x | 0.99x | 0.90x | 12301.33x | 0.35x |
| `astar_grid` | `idiomatic` | 7.605 ms | 6.021 ms | 7.388 ms | 23.483 ms | 11.283 ms | 10.113 ms | 1.48x | 1.87x | 1.53x | 0.48x | 1.12x |
| `astar_grid` | `optimized` | 5.586 ms | 5.368 ms | 5.603 ms | 15.129 ms | 2.834 ms | 7.539 ms | 0.51x | 0.53x | 0.51x | 0.19x | 0.38x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.154 ms | 10.093 ms | 9.308 ms | 16.375 ms | 13.316 ms | 10.795 ms | 1.31x | 1.32x | 1.43x | 0.81x | 1.23x |
| `huffman_codec` | `optimized` | 2.312 ms | 2.309 ms | 2.307 ms | 4.583 ms | 1.784 ms | 3.098 ms | 0.77x | 0.77x | 0.77x | 0.39x | 0.58x |
| `hex_codec` | `idiomatic` | 22.855 ms | 21.296 ms | 21.382 ms | 15.979 ms | 20.587 ms | 45.078 ms | 0.90x | 0.97x | 0.96x | 1.29x | 0.46x |
| `hex_codec` | `optimized` | 9.610 ms | 9.239 ms | 9.671 ms | 15.720 ms | 3.683 ms | 12.244 ms | 0.38x | 0.40x | 0.38x | 0.23x | 0.30x |
| `glob_match` | `idiomatic` | 594.432 ms | 926.866 ms | 853.679 ms | 1.242 s | 1.070 s | 906.113 ms | 1.80x | 1.15x | 1.25x | 0.86x | 1.18x |
| `glob_match` | `optimized` | 14.497 ms | 10.787 ms | 11.881 ms | 14.292 ms | 2.856 ms | 16.631 ms | 0.20x | 0.26x | 0.24x | 0.20x | 0.17x |
| `ip_cidr_match` | `idiomatic` | 22.471 ms | 24.289 ms | 23.565 ms | 45.644 ms | 27.409 ms | 25.496 ms | 1.22x | 1.13x | 1.16x | 0.60x | 1.08x |
| `ip_cidr_match` | `optimized` | 3.679 ms | 3.582 ms | 3.414 ms | 4.569 ms | 3.184 ms | 3.424 ms | 0.87x | 0.89x | 0.93x | 0.70x | 0.93x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.109 ms | 11.159 ms | 30.186 ms | 51.038 ms | 12.951 ms | 15.578 ms | 1.17x | 1.16x | 0.43x | 0.25x | 0.83x |
| `convex_hull` | `optimized` | 2.272 ms | 2.308 ms | 2.663 ms | 3.848 ms | 1.531 ms | 2.045 ms | 0.67x | 0.66x | 0.57x | 0.40x | 0.75x |
| `aabb_broadphase` | `idiomatic` | 11.215 ms | 12.070 ms | 10.086 ms | 23.912 ms | 10.177 ms | 14.696 ms | 0.91x | 0.84x | 1.01x | 0.43x | 0.69x |
| `aabb_broadphase` | `optimized` | 444.21 us | 312.78 us | 418.69 us | 535.21 us | 220.47 us | 514.52 us | 0.50x | 0.70x | 0.53x | 0.41x | 0.43x |
| `kdtree_nn` | `idiomatic` | 281.107 ms | 301.982 ms | 271.466 ms | 434.231 ms | 599.106 ms | 326.122 ms | 2.13x | 1.98x | 2.21x | 1.38x | 1.84x |
| `kdtree_nn` | `optimized` | 7.437 ms | 8.279 ms | 7.336 ms | 10.668 ms | 4.089 ms | 8.213 ms | 0.55x | 0.49x | 0.56x | 0.38x | 0.50x |
| `triangle_raster` | `idiomatic` | 11.235 ms | 12.719 ms | 12.148 ms | 18.969 ms | 12.225 ms | 14.162 ms | 1.09x | 0.96x | 1.01x | 0.64x | 0.86x |
| `triangle_raster` | `optimized` | 11.305 ms | 12.714 ms | 32.099 ms | 37.317 ms | 7.518 ms | 13.073 ms | 0.67x | 0.59x | 0.23x | 0.20x | 0.58x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.343 ms | 12.797 ms | 11.345 ms | 35.225 ms | 12.750 ms | 17.194 ms | 1.12x | 1.00x | 1.12x | 0.36x | 0.74x |
| `bigint_mul` | `optimized` | 5.676 ms | 5.067 ms | 5.684 ms | 40.998 ms | 4.713 ms | 9.296 ms | 0.83x | 0.93x | 0.83x | 0.11x | 0.51x |
| `game_of_life` | `idiomatic` | 120.240 ms | 161.328 ms | 104.970 ms | 108.096 ms | 103.596 ms | 164.649 ms | 0.86x | 0.64x | 0.99x | 0.96x | 0.63x |
| `game_of_life` | `optimized` | 2.526 ms | 1.935 ms | 2.525 ms | 4.412 ms | 2.385 ms | 2.444 ms | 0.94x | 1.23x | 0.94x | 0.54x | 0.98x |
| `sparse_spmv` | `idiomatic` | 109.584 ms | 138.630 ms | 126.434 ms | 384.592 ms | 138.716 ms | 113.079 ms | 1.27x | 1.00x | 1.10x | 0.36x | 1.23x |
| `sparse_spmv` | `optimized` | 34.561 ms | 138.512 ms | 32.891 ms | 122.108 ms | 7.863 ms | 35.921 ms | 0.23x | 0.06x | 0.24x | 0.06x | 0.22x |
| `bloom_filter` | `idiomatic` | 6.985 ms | 6.757 ms | 6.752 ms | 14.260 ms | 10.648 ms | 12.470 ms | 1.52x | 1.58x | 1.58x | 0.75x | 0.85x |
| `bloom_filter` | `optimized` | 5.827 ms | 4.460 ms | 5.557 ms | 22.703 ms | 7.275 ms | 10.242 ms | 1.25x | 1.63x | 1.31x | 0.32x | 0.71x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew, dew_cc).
