# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim.

## Environment & Compiler Configuration

- **CPU**: `Apple M1 (macOS 27.3 arm64)`
- **C**: `clang version 22.1.8` (`zig cc -target aarch64-macos -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`--edition=2021 -C opt-level=3 -C lto=fat -C codegen-units=1`, native aarch64-apple-darwin)
- **Zig**: `0.17.1` (`zig build-exe -target aarch64-macos -OReleaseFast -lc`)
- **Goose**: `goose v2026.5 (runtime e5a0f153665a)` (`goose build -O2` via `zig cc -target aarch64-macos`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=aarch64 --os=macos` (128-bit NEON, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=aarch64 --os=macos` (direct-to-SSA C99 + pure-Dew libc, Mach-O arm64 `-nostdlib -lSystem`)

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 99 | 0.9998× | 39 |
| Rust | 99 | 0.9209× | 40 |
| Zig | 99 | 1.1164× | 29 |
| Upstream Goose | 97 | 1.1479× | 31 |
| Dewdrop C (`dew cc`) | 99 | 0.5423× | 89 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.09x | 0.90x | 0.88x | 1.00x | 1.84x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.02x | 1.10x | 0.93x | 1.18x | 1.82x |
| Best-Case Optimized | 48 | 1.00x | 1.16x | 0.72x | 0.83x | 0.84x | 1.87x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 0.86x | 0.49x | 0.55x | 0.73x | 1.62x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.46x | 0.89x | 0.97x | 1.33x | 2.20x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 0.99x | 0.88x | 1.02x | 1.20x | 1.79x |
| Sorting & Substring Search | 8 | 1.00x | 0.70x | 0.80x | 0.78x | 0.65x | 1.57x |
| Graph Algorithms | 6 | 1.00x | 0.86x | 0.97x | 0.93x | 0.95x | 1.75x |
| Standard Library & Data Structures | 9 | 1.00x | 1.30x | 1.36x | 1.05x | 1.21x | 1.84x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.51x | 1.13x | 0.98x | 1.18x | 2.63x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.31x | 0.86x | 0.93x | 1.23x | 2.29x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.79x | 0.82x | 1.01x | 1.59x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.19x | 1.16x | 1.03x | 1.15x | 2.13x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 0.94x | 0.79x | 0.75x | 0.68x | 1.59x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.26x | 1.04x | 0.94x | 0.99x | 1.53x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 16 ms / 50.1 KiB | 2830 ms / 449.6 KiB | 603 ms / 85.6 KiB | 1346 ms / 74.8 KiB | 624 ms / 436.1 KiB | 432 ms / 552.3 KiB |
| `02_int_crypto` | 14 ms / 66.4 KiB | 2195 ms / 433.6 KiB | 568 ms / 86.7 KiB | 484 ms / 74.4 KiB | 399 ms / 419.8 KiB | 436 ms / 552.2 KiB |
| `03_parsing_codecs` | 17 ms / 67.3 KiB | 2341 ms / 451.8 KiB | 1308 ms / 119.9 KiB | 466 ms / 91.3 KiB | 400 ms / 452.5 KiB | 416 ms / 477.1 KiB |
| `04_sorting_search` | 18 ms / 51.1 KiB | 2273 ms / 453.3 KiB | 820 ms / 87.7 KiB | 450 ms / 75.5 KiB | 453 ms / 566.7 KiB | 408 ms / 477.1 KiB |
| `05_graphs` | 15 ms / 50.9 KiB | 2347 ms / 435.6 KiB | 633 ms / 118.7 KiB | 495 ms / 74.4 KiB | 422 ms / 485.0 KiB | 405 ms / 476.8 KiB |
| `06_stdlib_collections` | 15 ms / 67.6 KiB | 2642 ms / 470.8 KiB | 840 ms / 88.7 KiB | 497 ms / 91.2 KiB | 407 ms / 452.9 KiB | 411 ms / 477.2 KiB |
| `07_numerical_linalg` | 15 ms / 66.9 KiB | 2172 ms / 433.7 KiB | 467 ms / 86.6 KiB | 488 ms / 74.0 KiB | 388 ms / 419.8 KiB | 437 ms / 536.2 KiB |
| `08_codecs_hashing` | 18 ms / 50.3 KiB | 2174 ms / 434.6 KiB | 428 ms / 69.4 KiB | 434 ms / 74.3 KiB | 392 ms / 419.8 KiB | 401 ms / 476.8 KiB |
| `09_dp_search` | 15 ms / 51.2 KiB | 2174 ms / 434.2 KiB | 495 ms / 86.8 KiB | 504 ms / 74.0 KiB | 386 ms / 419.8 KiB | 416 ms / 476.9 KiB |
| `10_text_encoding` | 19 ms / 51.9 KiB | 2518 ms / 450.9 KiB | 587 ms / 89.9 KiB | 875 ms / 91.2 KiB | 396 ms / 452.3 KiB | 412 ms / 477.8 KiB |
| `11_geometry_spatial` | 14 ms / 51.8 KiB | 2232 ms / 451.6 KiB | 7155 ms / 404.1 KiB | 627 ms / 91.0 KiB | 440 ms / 517.5 KiB | 411 ms / 477.7 KiB |
| `12_math_sim` | 15 ms / 67.5 KiB | 2307 ms / 450.3 KiB | 608 ms / 86.9 KiB | 400 ms / 74.3 KiB | 399 ms / 419.8 KiB | 413 ms / 477.2 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 2.495 ms | 1.564 ms | 2.123 ms | 2.461 ms | 2.507 ms | 7.285 ms | 1.00x | 1.60x | 1.18x | 1.02x | 0.34x |
| `nbody` | `optimized` | 2.361 ms | 1.515 ms | 1.276 ms | 1.229 ms | 2.317 ms | 7.281 ms | 0.98x | 1.53x | 1.82x | 1.89x | 0.32x |
| `mandelbrot` | `idiomatic` | 12.973 ms | 13.780 ms | 13.814 ms | 13.791 ms | 13.055 ms | 13.082 ms | 1.01x | 0.95x | 0.95x | 0.95x | 1.00x |
| `mandelbrot` | `optimized` | 1.006 ms | 1.077 ms | 549.54 us | 582.46 us | 764.55 us | 1.163 ms | 0.76x | 0.71x | 1.39x | 1.31x | 0.66x |
| `matmul` | `idiomatic` | 1.562 ms | 1.248 ms | 1.254 ms | 1.152 ms | 1.456 ms | 2.035 ms | 0.93x | 1.17x | 1.16x | 1.26x | 0.72x |
| `matmul` | `optimized` | 1.562 ms | 1.248 ms | 103.68 us | 175.82 us | 331.36 us | 2.036 ms | 0.21x | 0.27x | 3.20x | 1.88x | 0.16x |
| `spectral_norm` | `idiomatic` | 7.219 ms | 5.487 ms | 5.431 ms | 5.531 ms | 7.091 ms | 8.364 ms | 0.98x | 1.29x | 1.31x | 1.28x | 0.85x |
| `spectral_norm` | `optimized` | 7.215 ms | 5.487 ms | 1.307 ms | 1.346 ms | 2.342 ms | 7.923 ms | 0.32x | 0.43x | 1.79x | 1.74x | 0.30x |
| `raytrace_spheres` | `idiomatic` | 483.31 us | 567.33 us | 565.96 us | 629.74 us | 472.87 us | 1.121 ms | 0.98x | 0.83x | 0.84x | 0.75x | 0.42x |
| `raytrace_spheres` | `optimized` | 483.37 us | 567.19 us | 185.97 us | 248.24 us | 472.83 us | 1.121 ms | 0.98x | 0.83x | 2.54x | 1.90x | 0.42x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 1.034 ms | 1.180 ms | 1.257 ms | 834.64 us | 1.908 ms | 1.766 ms | 1.85x | 1.62x | 1.52x | 2.29x | 1.08x |
| `sieve` | `optimized` | 239.49 us | 1.179 ms | 316.09 us | 467.53 us | 581.67 us | 904.06 us | 2.43x | 0.49x | 1.84x | 1.24x | 0.64x |
| `sha256` | `idiomatic` | 1.195 ms | 1.218 ms | 1.169 ms | 1.249 ms | 1.086 ms | 1.397 ms | 0.91x | 0.89x | 0.93x | 0.87x | 0.78x |
| `sha256` | `optimized` | 734.00 us | 1.262 ms | 765.26 us | 768.16 us | 1.040 ms | 1.437 ms | 1.42x | 0.82x | 1.36x | 1.35x | 0.72x |
| `chacha20` | `idiomatic` | 1.592 ms | 1.592 ms | 1.592 ms | 1.593 ms | 1.989 ms | 6.189 ms | 1.25x | 1.25x | 1.25x | 1.25x | 0.32x |
| `chacha20` | `optimized` | 1.592 ms | 1.592 ms | 503.93 us | 620.96 us | 1.865 ms | 6.189 ms | 1.17x | 1.17x | 3.70x | 3.00x | 0.30x |
| `fft` | `idiomatic` | 136.09 us | 147.47 us | 144.62 us | 146.85 us | 162.93 us | 192.38 us | 1.20x | 1.10x | 1.13x | 1.11x | 0.85x |
| `fft` | `optimized` | 77.71 us | 147.52 us | 57.80 us | 81.03 us | 73.35 us | 135.99 us | 0.94x | 0.50x | 1.27x | 0.91x | 0.54x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 149.19 us | 88.29 us | 84.11 us | 201.20 us | 159.75 us | 250.32 us | 1.07x | 1.81x | 1.90x | 0.79x | 0.64x |
| `json_parse` | `optimized` | 149.35 us | 88.31 us | 72.12 us | 67.80 us | 142.89 us | 259.37 us | 0.96x | 1.62x | 1.98x | 2.11x | 0.55x |
| `csv_parse` | `idiomatic` | 457.03 us | 628.69 us | 505.39 us | 593.83 us | 725.55 us | 1.022 ms | 1.59x | 1.15x | 1.44x | 1.22x | 0.71x |
| `csv_parse` | `optimized` | 456.45 us | 628.71 us | 439.82 us | 473.00 us | 678.38 us | 1.022 ms | 1.49x | 1.08x | 1.54x | 1.43x | 0.66x |
| `base64` | `idiomatic` | 266.63 us | 329.38 us | 280.02 us | 305.38 us | 301.56 us | 404.16 us | 1.13x | 0.92x | 1.08x | 0.99x | 0.75x |
| `base64` | `optimized` | 235.72 us | 238.02 us | 247.71 us | 247.61 us | 240.83 us | 366.13 us | 1.02x | 1.01x | 0.97x | 0.97x | 0.66x |
| `lz_compress` | `idiomatic` | 301.52 us | 330.36 us | 303.56 us | 346.16 us | 375.35 us | 457.72 us | 1.24x | 1.14x | 1.24x | 1.08x | 0.82x |
| `lz_compress` | `optimized` | 243.58 us | 249.83 us | 245.69 us | 301.72 us | 321.25 us | 466.10 us | 1.32x | 1.29x | 1.31x | 1.06x | 0.69x |
| `expr_eval` | `idiomatic` | 501.00 us | 458.66 us | 444.25 us | 405.56 us | 581.96 us | 965.80 us | 1.16x | 1.27x | 1.31x | 1.43x | 0.60x |
| `expr_eval` | `optimized` | 375.77 us | 409.10 us | 379.45 us | 414.88 us | 455.00 us | 651.74 us | 1.21x | 1.11x | 1.20x | 1.10x | 0.70x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 4.732 ms | 1.019 ms | 2.742 ms | 1.431 ms | 1.164 ms | 5.550 ms | 0.25x | 1.14x | 0.42x | 0.81x | 0.21x |
| `sort_u64` | `optimized` | 580.78 us | 503.42 us | 564.96 us | 547.08 us | 809.89 us | 818.47 us | 1.39x | 1.61x | 1.43x | 1.48x | 0.99x |
| `sort_u32` | `idiomatic` | 4.632 ms | 971.88 us | 2.559 ms | 1.397 ms | 1.138 ms | 5.499 ms | 0.25x | 1.17x | 0.44x | 0.81x | 0.21x |
| `sort_u32` | `optimized` | 375.42 us | 306.69 us | 369.26 us | 334.14 us | 764.84 us | 508.04 us | 2.04x | 2.49x | 2.07x | 2.29x | 1.51x |
| `binary_search` | `idiomatic` | 7.855 ms | 7.754 ms | 7.882 ms | 7.796 ms | 8.273 ms | 9.033 ms | 1.05x | 1.07x | 1.05x | 1.06x | 0.92x |
| `binary_search` | `optimized` | 1.598 ms | 1.575 ms | 1.575 ms | 1.472 ms | 862.88 us | 2.199 ms | 0.54x | 0.55x | 0.55x | 0.59x | 0.39x |
| `string_search` | `idiomatic` | 3.308 ms | 4.450 ms | 4.877 ms | 3.554 ms | 2.501 ms | 9.813 ms | 0.76x | 0.56x | 0.51x | 0.70x | 0.25x |
| `string_search` | `optimized` | 3.314 ms | 4.450 ms | 1.195 ms | 6.349 ms | 1.396 ms | 9.863 ms | 0.42x | 0.31x | 1.17x | 0.22x | 0.14x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 617.21 us | 778.48 us | 643.92 us | 745.00 us | 802.91 us | 911.75 us | 1.30x | 1.03x | 1.25x | 1.08x | 0.88x |
| `dijkstra` | `optimized` | 421.45 us | 422.45 us | 415.06 us | 444.07 us | 278.56 us | 1.072 ms | 0.66x | 0.66x | 0.67x | 0.63x | 0.26x |
| `kruskal_mst` | `idiomatic` | 2.660 ms | 739.17 us | 1.778 ms | 996.64 us | 956.86 us | 3.547 ms | 0.36x | 1.29x | 0.54x | 0.96x | 0.27x |
| `kruskal_mst` | `optimized` | 245.47 us | 225.24 us | 250.70 us | 253.59 us | 315.48 us | 408.71 us | 1.29x | 1.40x | 1.26x | 1.24x | 0.77x |
| `graph_scc_bfs` | `idiomatic` | 413.81 us | 487.46 us | 495.32 us | 461.56 us | 628.00 us | 795.33 us | 1.52x | 1.29x | 1.27x | 1.36x | 0.79x |
| `graph_scc_bfs` | `optimized` | 320.84 us | 337.49 us | 324.22 us | 377.26 us | 388.65 us | 576.21 us | 1.21x | 1.15x | 1.20x | 1.03x | 0.67x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.192 ms | 1.617 ms | 4.635 ms | 2.570 ms | 5.346 ms | 3.637 ms | 2.44x | 3.31x | 1.15x | 2.08x | 1.47x |
| `hashmap_u64` | `optimized` | 1.189 ms | 1.130 ms | 1.202 ms | 1.127 ms | 2.566 ms | 1.641 ms | 2.16x | 2.27x | 2.14x | 2.28x | 1.56x |
| `hashmap_str` | `idiomatic` | 413.59 us | 2.206 ms | 420.97 us | 300.56 us | 2.643 ms | 1.343 ms | 6.39x | 1.20x | 6.28x | 8.79x | 1.97x |
| `hashmap_str` | `optimized` | 199.14 us | 187.28 us | 177.18 us | 201.93 us | 171.65 us | 374.86 us | 0.86x | 0.92x | 0.97x | 0.85x | 0.46x |
| `btree_ordered` | `stdlib` | 4.231 ms | 4.439 ms | 4.615 ms | 4.767 ms | 5.855 ms | 6.909 ms | 1.38x | 1.32x | 1.27x | 1.23x | 0.85x |
| `bitset_ops` | `idiomatic` | 2.101 ms | 1.607 ms | 3.071 ms | 2.101 ms | 4.018 ms | 5.553 ms | 1.91x | 2.50x | 1.31x | 1.91x | 0.72x |
| `bitset_ops` | `optimized` | 659.25 us | 1.605 ms | 627.59 us | 649.95 us | 6.73 us | 831.12 us | 0.01x | 0.00x | 0.01x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 536.96 us | 812.53 us | 2.909 ms | 886.60 us | 3.045 ms | 1.064 ms | 5.67x | 3.75x | 1.05x | 3.43x | 2.86x |
| `fenwick_tree` | `stdlib` | 2.416 ms | 2.401 ms | 2.438 ms | 2.460 ms | 2.954 ms | 3.799 ms | 1.22x | 1.23x | 1.21x | 1.20x | 0.78x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 135.46 us | 548.28 us | 305.15 us | 138.74 us | 215.14 us | 645.08 us | 1.59x | 0.39x | 0.71x | 1.55x | 0.33x |
| `lu_solve` | `optimized` | 191.47 us | 482.32 us | 127.70 us | 131.27 us | 244.12 us | 326.43 us | 1.27x | 0.51x | 1.91x | 1.86x | 0.75x |
| `conv2d_blur` | `idiomatic` | 264.60 us | 256.48 us | 782.94 us | 272.35 us | 286.80 us | 2.663 ms | 1.08x | 1.12x | 0.37x | 1.05x | 0.11x |
| `conv2d_blur` | `optimized` | 169.78 us | 255.92 us | 188.63 us | 178.00 us | 514.21 us | 1.673 ms | 3.03x | 2.01x | 2.73x | 2.89x | 0.31x |
| `prefix_hist` | `idiomatic` | 455.38 us | 277.83 us | 612.79 us | 498.45 us | 360.90 us | 583.37 us | 0.79x | 1.30x | 0.59x | 0.72x | 0.62x |
| `prefix_hist` | `optimized` | 120.39 us | 344.52 us | 152.91 us | 119.84 us | 160.06 us | 189.50 us | 1.33x | 0.46x | 1.05x | 1.34x | 0.84x |
| `monte_carlo_pi` | `idiomatic` | 4.280 ms | 4.341 ms | 4.342 ms | 4.342 ms | 4.714 ms | 5.053 ms | 1.10x | 1.09x | 1.09x | 1.09x | 0.93x |
| `monte_carlo_pi` | `optimized` | 4.292 ms | 4.339 ms | 1.290 ms | — | 2.124 ms | 5.054 ms | 0.49x | 0.49x | 1.65x | — | 0.42x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.621 ms | 2.622 ms | 2.621 ms | 2.776 ms | 2.483 ms | 2.991 ms | 0.95x | 0.95x | 0.95x | 0.89x | 0.83x |
| `crc32` | `optimized` | 321.44 us | 604.94 us | 322.22 us | 332.09 us | 330.20 us | 1.040 ms | 1.03x | 0.55x | 1.02x | 0.99x | 0.32x |
| `xxhash64` | `idiomatic` | 71.77 us | 341.21 us | 71.72 us | 71.84 us | 207.19 us | 266.05 us | 2.89x | 0.61x | 2.89x | 2.88x | 0.78x |
| `xxhash64` | `optimized` | 71.66 us | 71.65 us | 71.72 us | 76.43 us | 71.84 us | 284.71 us | 1.00x | 1.00x | 1.00x | 0.94x | 0.25x |
| `varint_codec` | `idiomatic` | 1.275 ms | 1.311 ms | 1.276 ms | 1.372 ms | 1.589 ms | 1.517 ms | 1.25x | 1.21x | 1.25x | 1.16x | 1.05x |
| `varint_codec` | `optimized` | 935.20 us | 913.00 us | 998.86 us | 1.102 ms | 1.192 ms | 2.689 ms | 1.27x | 1.31x | 1.19x | 1.08x | 0.44x |
| `utf8_count` | `idiomatic` | 216.46 us | 211.41 us | 219.38 us | 215.59 us | 383.95 us | 435.09 us | 1.77x | 1.82x | 1.75x | 1.78x | 0.88x |
| `utf8_count` | `optimized` | 214.96 us | 211.40 us | 58.09 us | 80.35 us | 143.83 us | 439.06 us | 0.67x | 0.68x | 2.48x | 1.79x | 0.33x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 370.74 us | 436.21 us | 374.50 us | 194.89 us | 350.60 us | 638.54 us | 0.95x | 0.80x | 0.94x | 1.80x | 0.55x |
| `knapsack_dp` | `optimized` | 410.57 us | 436.05 us | 63.72 us | 178.70 us | 179.74 us | 492.00 us | 0.44x | 0.41x | 2.82x | 1.01x | 0.37x |
| `edit_distance` | `idiomatic` | 363.85 us | 362.46 us | 363.18 us | 362.97 us | 835.35 us | 926.88 us | 2.30x | 2.30x | 2.30x | 2.30x | 0.90x |
| `edit_distance` | `optimized` | 18.65 us | 18.95 us | 19.07 us | 19.05 us | 17.20 us | 18.50 us | 0.92x | 0.91x | 0.90x | 0.90x | 0.93x |
| `nqueens_bt` | `idiomatic` | 33.692 ms | 33.805 ms | 33.830 ms | 33.649 ms | 38.274 ms | 45.343 ms | 1.14x | 1.13x | 1.13x | 1.14x | 0.84x |
| `nqueens_bt` | `optimized` | 2.175 ms | 2.118 ms | 2.165 ms | — | 2.373 ms | 2.824 ms | 1.09x | 1.12x | 1.10x | — | 0.84x |
| `astar_grid` | `idiomatic` | 1.503 ms | 1.194 ms | 1.481 ms | 1.540 ms | 2.070 ms | 2.897 ms | 1.38x | 1.73x | 1.40x | 1.34x | 0.71x |
| `astar_grid` | `optimized` | 953.57 us | 943.34 us | 930.27 us | 996.78 us | 664.68 us | 2.198 ms | 0.70x | 0.70x | 0.71x | 0.67x | 0.30x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.030 ms | 3.145 ms | 2.853 ms | 3.085 ms | 3.785 ms | 3.193 ms | 1.25x | 1.20x | 1.33x | 1.23x | 1.19x |
| `huffman_codec` | `optimized` | 578.20 us | 569.02 us | 599.04 us | 582.56 us | 522.19 us | 870.25 us | 0.90x | 0.92x | 0.87x | 0.90x | 0.60x |
| `hex_codec` | `idiomatic` | 1.374 ms | 1.749 ms | 1.630 ms | 457.77 us | 4.476 ms | 6.524 ms | 3.26x | 2.56x | 2.75x | 9.78x | 0.69x |
| `hex_codec` | `optimized` | 336.10 us | 384.07 us | 413.06 us | 330.48 us | 321.50 us | 1.506 ms | 0.96x | 0.84x | 0.78x | 0.97x | 0.21x |
| `glob_match` | `idiomatic` | 84.041 ms | 109.067 ms | 96.451 ms | 124.745 ms | 135.966 ms | 158.473 ms | 1.62x | 1.25x | 1.41x | 1.09x | 0.86x |
| `glob_match` | `optimized` | 1.412 ms | 1.470 ms | 1.430 ms | 1.839 ms | 407.38 us | 3.361 ms | 0.29x | 0.28x | 0.28x | 0.22x | 0.12x |
| `ip_cidr_match` | `idiomatic` | 3.126 ms | 5.921 ms | 5.548 ms | 5.763 ms | 6.022 ms | 6.255 ms | 1.93x | 1.02x | 1.09x | 1.04x | 0.96x |
| `ip_cidr_match` | `optimized` | 249.66 us | 270.59 us | 279.76 us | 253.93 us | 248.10 us | 345.06 us | 0.99x | 0.92x | 0.89x | 0.98x | 0.72x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.857 ms | 1.630 ms | 2.807 ms | 1.905 ms | 1.867 ms | 4.800 ms | 0.48x | 1.15x | 0.67x | 0.98x | 0.39x |
| `convex_hull` | `optimized` | 209.85 us | 209.51 us | 209.58 us | 210.24 us | 354.70 us | 330.53 us | 1.69x | 1.69x | 1.69x | 1.69x | 1.07x |
| `aabb_broadphase` | `idiomatic` | 2.545 ms | 2.733 ms | 2.570 ms | 2.522 ms | 510.29 us | 7.482 ms | 0.20x | 0.19x | 0.20x | 0.20x | 0.07x |
| `aabb_broadphase` | `optimized` | 45.67 us | 49.16 us | 29.66 us | 28.92 us | 31.49 us | 62.98 us | 0.69x | 0.64x | 1.06x | 1.09x | 0.50x |
| `kdtree_nn` | `idiomatic` | 33.620 ms | 41.415 ms | 41.674 ms | 31.722 ms | 42.703 ms | 50.523 ms | 1.27x | 1.03x | 1.02x | 1.35x | 0.85x |
| `kdtree_nn` | `optimized` | 1.547 ms | 1.512 ms | 1.473 ms | 1.600 ms | 679.85 us | 2.435 ms | 0.44x | 0.45x | 0.46x | 0.42x | 0.28x |
| `triangle_raster` | `idiomatic` | 2.039 ms | 2.056 ms | 2.047 ms | 2.010 ms | 3.115 ms | 3.781 ms | 1.53x | 1.51x | 1.52x | 1.55x | 0.82x |
| `triangle_raster` | `optimized` | 2.049 ms | 2.055 ms | 541.72 us | 688.62 us | 1.009 ms | 2.403 ms | 0.49x | 0.49x | 1.86x | 1.46x | 0.42x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 3.107 ms | 3.038 ms | 3.037 ms | 3.036 ms | 1.453 ms | 2.817 ms | 0.47x | 0.48x | 0.48x | 0.48x | 0.52x |
| `bigint_mul` | `optimized` | 571.80 us | 592.61 us | 575.76 us | 556.50 us | 678.28 us | 1.094 ms | 1.19x | 1.14x | 1.18x | 1.22x | 0.62x |
| `game_of_life` | `idiomatic` | 15.564 ms | 30.235 ms | 22.854 ms | 8.139 ms | 16.434 ms | 28.505 ms | 1.06x | 0.54x | 0.72x | 2.02x | 0.58x |
| `game_of_life` | `optimized` | 264.78 us | 243.23 us | 260.98 us | 284.37 us | 297.98 us | 329.67 us | 1.13x | 1.23x | 1.14x | 1.05x | 0.90x |
| `sparse_spmv` | `idiomatic` | 2.572 ms | 2.825 ms | 2.598 ms | 2.628 ms | 3.479 ms | 4.449 ms | 1.35x | 1.23x | 1.34x | 1.32x | 0.78x |
| `sparse_spmv` | `optimized` | 958.87 us | 2.826 ms | 814.89 us | 918.00 us | 193.20 us | 1.571 ms | 0.20x | 0.07x | 0.24x | 0.21x | 0.12x |
| `bloom_filter` | `idiomatic` | 1.533 ms | 1.710 ms | 1.821 ms | 1.828 ms | 2.350 ms | 2.388 ms | 1.53x | 1.37x | 1.29x | 1.29x | 0.98x |
| `bloom_filter` | `optimized` | 584.58 us | 556.92 us | 557.54 us | 548.22 us | 1.906 ms | 982.60 us | 3.26x | 3.42x | 3.42x | 3.48x | 1.94x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew, dew_cc).
