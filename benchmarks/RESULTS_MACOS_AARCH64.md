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
| Clang C | 99 | 0.9983× | 38 |
| Rust | 99 | 0.9187× | 40 |
| Zig | 99 | 1.1046× | 32 |
| Upstream Goose | 97 | 1.1371× | 33 |
| Dewdrop C (`dew cc`) | 99 | 0.7828× | 69 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.09x | 0.90x | 0.88x | 1.00x | 1.28x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.02x | 1.10x | 0.93x | 1.18x | 1.29x |
| Best-Case Optimized | 48 | 1.00x | 1.16x | 0.73x | 0.84x | 0.84x | 1.26x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 0.86x | 0.50x | 0.55x | 0.74x | 0.94x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.47x | 0.90x | 0.97x | 1.33x | 1.40x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 0.99x | 0.88x | 1.02x | 1.19x | 1.24x |
| Sorting & Substring Search | 8 | 1.00x | 0.71x | 0.82x | 0.80x | 0.66x | 0.99x |
| Graph Algorithms | 6 | 1.00x | 0.86x | 0.98x | 0.93x | 0.94x | 1.57x |
| Standard Library & Data Structures | 9 | 1.00x | 1.30x | 1.37x | 1.05x | 1.22x | 1.46x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.39x | 1.12x | 0.98x | 1.16x | 1.16x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.31x | 0.86x | 0.91x | 1.20x | 1.23x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.79x | 0.82x | 1.01x | 1.36x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.21x | 1.17x | 1.04x | 1.17x | 1.68x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 0.98x | 0.84x | 0.80x | 0.67x | 1.32x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.25x | 1.05x | 0.94x | 0.99x | 1.31x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 143 ms / 50.1 KiB | 2806 ms / 449.6 KiB | 616 ms / 85.6 KiB | 1422 ms / 74.7 KiB | 574 ms / 436.1 KiB | 388 ms / 536.4 KiB |
| `02_int_crypto` | 251 ms / 66.4 KiB | 2193 ms / 433.6 KiB | 596 ms / 86.7 KiB | 524 ms / 74.3 KiB | 348 ms / 419.8 KiB | 398 ms / 536.3 KiB |
| `03_parsing_codecs` | 196 ms / 67.3 KiB | 2335 ms / 451.8 KiB | 1443 ms / 119.8 KiB | 503 ms / 91.3 KiB | 358 ms / 436.4 KiB | 370 ms / 477.3 KiB |
| `04_sorting_search` | 146 ms / 51.1 KiB | 2271 ms / 453.3 KiB | 889 ms / 87.7 KiB | 473 ms / 75.4 KiB | 420 ms / 550.6 KiB | 363 ms / 461.1 KiB |
| `05_graphs` | 165 ms / 50.9 KiB | 2150 ms / 435.6 KiB | 699 ms / 118.7 KiB | 555 ms / 74.3 KiB | 376 ms / 485.0 KiB | 367 ms / 460.8 KiB |
| `06_stdlib_collections` | 258 ms / 67.5 KiB | 2638 ms / 470.8 KiB | 912 ms / 88.7 KiB | 526 ms / 91.1 KiB | 364 ms / 452.9 KiB | 374 ms / 477.4 KiB |
| `07_numerical_linalg` | 198 ms / 66.9 KiB | 2086 ms / 433.7 KiB | 511 ms / 86.5 KiB | 537 ms / 74.0 KiB | 344 ms / 419.8 KiB | 393 ms / 536.4 KiB |
| `08_codecs_hashing` | 130 ms / 50.3 KiB | 2173 ms / 434.6 KiB | 471 ms / 69.4 KiB | 475 ms / 74.2 KiB | 347 ms / 419.8 KiB | 369 ms / 460.9 KiB |
| `09_dp_search` | 166 ms / 51.2 KiB | 2156 ms / 434.2 KiB | 540 ms / 86.8 KiB | 546 ms / 74.0 KiB | 353 ms / 419.8 KiB | 364 ms / 461.0 KiB |
| `10_text_encoding` | 207 ms / 51.9 KiB | 2341 ms / 450.9 KiB | 642 ms / 89.9 KiB | 920 ms / 91.2 KiB | 362 ms / 452.3 KiB | 372 ms / 478.0 KiB |
| `11_geometry_spatial` | 189 ms / 51.8 KiB | 2236 ms / 451.6 KiB | 7780 ms / 404.1 KiB | 678 ms / 91.0 KiB | 388 ms / 517.5 KiB | 370 ms / 461.8 KiB |
| `12_math_sim` | 212 ms / 67.5 KiB | 2303 ms / 450.3 KiB | 652 ms / 86.9 KiB | 428 ms / 74.3 KiB | 347 ms / 419.7 KiB | 368 ms / 461.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 2.385 ms | 1.483 ms | 2.122 ms | 2.460 ms | 2.495 ms | 2.575 ms | 1.05x | 1.68x | 1.18x | 1.01x | 0.97x |
| `nbody` | `optimized` | 2.362 ms | 1.482 ms | 1.274 ms | 1.229 ms | 2.318 ms | 2.575 ms | 0.98x | 1.56x | 1.82x | 1.89x | 0.90x |
| `mandelbrot` | `idiomatic` | 12.983 ms | 13.774 ms | 13.797 ms | 13.789 ms | 13.054 ms | 13.051 ms | 1.01x | 0.95x | 0.95x | 0.95x | 1.00x |
| `mandelbrot` | `optimized` | 1.005 ms | 1.076 ms | 549.15 us | 584.62 us | 772.78 us | 1.146 ms | 0.77x | 0.72x | 1.41x | 1.32x | 0.67x |
| `matmul` | `idiomatic` | 1.561 ms | 1.248 ms | 1.252 ms | 1.152 ms | 1.458 ms | 785.39 us | 0.93x | 1.17x | 1.16x | 1.27x | 1.86x |
| `matmul` | `optimized` | 1.561 ms | 1.248 ms | 103.03 us | 175.84 us | 331.29 us | 785.33 us | 0.21x | 0.27x | 3.22x | 1.88x | 0.42x |
| `spectral_norm` | `idiomatic` | 7.216 ms | 5.487 ms | 5.426 ms | 5.532 ms | 7.088 ms | 7.612 ms | 0.98x | 1.29x | 1.31x | 1.28x | 0.93x |
| `spectral_norm` | `optimized` | 7.218 ms | 5.487 ms | 1.304 ms | 1.346 ms | 2.345 ms | 7.613 ms | 0.32x | 0.43x | 1.80x | 1.74x | 0.31x |
| `raytrace_spheres` | `idiomatic` | 483.34 us | 567.03 us | 566.04 us | 629.96 us | 472.63 us | 571.92 us | 0.98x | 0.83x | 0.83x | 0.75x | 0.83x |
| `raytrace_spheres` | `optimized` | 483.20 us | 567.20 us | 186.19 us | 248.02 us | 472.33 us | 571.96 us | 0.98x | 0.83x | 2.54x | 1.90x | 0.83x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 1.034 ms | 1.180 ms | 1.255 ms | 833.73 us | 1.913 ms | 1.679 ms | 1.85x | 1.62x | 1.52x | 2.29x | 1.14x |
| `sieve` | `optimized` | 227.44 us | 1.179 ms | 315.60 us | 470.20 us | 582.56 us | 487.72 us | 2.56x | 0.49x | 1.85x | 1.24x | 1.19x |
| `sha256` | `idiomatic` | 1.195 ms | 1.218 ms | 1.169 ms | 1.247 ms | 1.086 ms | 1.304 ms | 0.91x | 0.89x | 0.93x | 0.87x | 0.83x |
| `sha256` | `optimized` | 734.40 us | 1.261 ms | 765.16 us | 764.37 us | 1.040 ms | 1.236 ms | 1.42x | 0.82x | 1.36x | 1.36x | 0.84x |
| `chacha20` | `idiomatic` | 1.592 ms | 1.591 ms | 1.592 ms | 1.591 ms | 1.989 ms | 1.931 ms | 1.25x | 1.25x | 1.25x | 1.25x | 1.03x |
| `chacha20` | `optimized` | 1.592 ms | 1.592 ms | 504.41 us | 621.65 us | 1.844 ms | 1.932 ms | 1.16x | 1.16x | 3.66x | 2.97x | 0.95x |
| `fft` | `idiomatic` | 136.10 us | 147.42 us | 144.47 us | 146.68 us | 162.74 us | 174.47 us | 1.20x | 1.10x | 1.13x | 1.11x | 0.93x |
| `fft` | `optimized` | 77.70 us | 147.52 us | 57.87 us | 80.89 us | 73.29 us | 97.33 us | 0.94x | 0.50x | 1.27x | 0.91x | 0.75x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 149.18 us | 88.30 us | 83.95 us | 201.10 us | 156.61 us | 171.99 us | 1.05x | 1.77x | 1.87x | 0.78x | 0.91x |
| `json_parse` | `optimized` | 149.13 us | 88.30 us | 71.91 us | 67.59 us | 142.77 us | 172.13 us | 0.96x | 1.62x | 1.99x | 2.11x | 0.83x |
| `csv_parse` | `idiomatic` | 456.66 us | 628.63 us | 505.86 us | 592.96 us | 725.55 us | 515.18 us | 1.59x | 1.15x | 1.43x | 1.22x | 1.41x |
| `csv_parse` | `optimized` | 456.53 us | 628.63 us | 439.48 us | 472.77 us | 629.64 us | 515.43 us | 1.38x | 1.00x | 1.43x | 1.33x | 1.22x |
| `base64` | `idiomatic` | 266.47 us | 329.24 us | 279.93 us | 305.37 us | 301.86 us | 347.67 us | 1.13x | 0.92x | 1.08x | 0.99x | 0.87x |
| `base64` | `optimized` | 235.72 us | 237.99 us | 247.78 us | 247.56 us | 240.86 us | 277.81 us | 1.02x | 1.01x | 0.97x | 0.97x | 0.87x |
| `lz_compress` | `idiomatic` | 302.00 us | 330.31 us | 303.57 us | 346.66 us | 374.55 us | 378.83 us | 1.24x | 1.13x | 1.23x | 1.08x | 0.99x |
| `lz_compress` | `optimized` | 243.88 us | 249.88 us | 245.47 us | 301.89 us | 320.28 us | 270.43 us | 1.31x | 1.28x | 1.30x | 1.06x | 1.18x |
| `expr_eval` | `idiomatic` | 496.07 us | 458.17 us | 442.78 us | 405.20 us | 571.92 us | 849.94 us | 1.15x | 1.25x | 1.29x | 1.41x | 0.67x |
| `expr_eval` | `optimized` | 375.74 us | 409.22 us | 379.45 us | 414.71 us | 455.62 us | 503.14 us | 1.21x | 1.11x | 1.20x | 1.10x | 0.91x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 4.393 ms | 1.015 ms | 2.744 ms | 1.431 ms | 1.137 ms | 4.788 ms | 0.26x | 1.12x | 0.41x | 0.79x | 0.24x |
| `sort_u64` | `optimized` | 555.00 us | 505.70 us | 565.36 us | 546.32 us | 822.29 us | 700.95 us | 1.48x | 1.63x | 1.45x | 1.51x | 1.17x |
| `sort_u32` | `idiomatic` | 4.397 ms | 965.98 us | 2.596 ms | 1.399 ms | 1.111 ms | 4.859 ms | 0.25x | 1.15x | 0.43x | 0.79x | 0.23x |
| `sort_u32` | `optimized` | 368.89 us | 306.32 us | 368.74 us | 334.71 us | 761.63 us | 352.92 us | 2.06x | 2.49x | 2.07x | 2.28x | 2.16x |
| `binary_search` | `idiomatic` | 7.855 ms | 7.755 ms | 7.882 ms | 7.800 ms | 8.251 ms | 8.980 ms | 1.05x | 1.06x | 1.05x | 1.06x | 0.92x |
| `binary_search` | `optimized` | 1.597 ms | 1.575 ms | 1.575 ms | 1.472 ms | 862.31 us | 1.609 ms | 0.54x | 0.55x | 0.55x | 0.59x | 0.54x |
| `string_search` | `idiomatic` | 3.306 ms | 4.446 ms | 4.870 ms | 3.552 ms | 2.496 ms | 2.494 ms | 0.76x | 0.56x | 0.51x | 0.70x | 1.00x |
| `string_search` | `optimized` | 3.325 ms | 4.449 ms | 1.194 ms | 6.352 ms | 1.382 ms | 2.494 ms | 0.42x | 0.31x | 1.16x | 0.22x | 0.55x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 616.93 us | 776.43 us | 647.14 us | 745.00 us | 840.30 us | 1.021 ms | 1.36x | 1.08x | 1.30x | 1.13x | 0.82x |
| `dijkstra` | `optimized` | 419.59 us | 421.19 us | 414.06 us | 443.55 us | 269.33 us | 963.33 us | 0.64x | 0.64x | 0.65x | 0.61x | 0.28x |
| `kruskal_mst` | `idiomatic` | 2.660 ms | 740.15 us | 1.779 ms | 994.71 us | 947.33 us | 3.050 ms | 0.36x | 1.28x | 0.53x | 0.95x | 0.31x |
| `kruskal_mst` | `optimized` | 245.37 us | 223.97 us | 249.80 us | 262.06 us | 314.89 us | 322.58 us | 1.28x | 1.41x | 1.26x | 1.20x | 0.98x |
| `graph_scc_bfs` | `idiomatic` | 407.04 us | 486.97 us | 462.22 us | 451.00 us | 631.38 us | 648.63 us | 1.55x | 1.30x | 1.37x | 1.40x | 0.97x |
| `graph_scc_bfs` | `optimized` | 320.84 us | 337.76 us | 361.46 us | 365.23 us | 351.32 us | 524.19 us | 1.10x | 1.04x | 0.97x | 0.96x | 0.67x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.189 ms | 1.613 ms | 4.638 ms | 2.570 ms | 5.228 ms | 2.742 ms | 2.39x | 3.24x | 1.13x | 2.03x | 1.91x |
| `hashmap_u64` | `optimized` | 1.191 ms | 1.131 ms | 1.201 ms | 1.129 ms | 2.551 ms | 1.364 ms | 2.14x | 2.26x | 2.12x | 2.26x | 1.87x |
| `hashmap_str` | `idiomatic` | 412.72 us | 2.200 ms | 422.03 us | 300.20 us | 2.662 ms | 988.36 us | 6.45x | 1.21x | 6.31x | 8.87x | 2.69x |
| `hashmap_str` | `optimized` | 194.10 us | 187.48 us | 177.74 us | 201.45 us | 173.15 us | 219.05 us | 0.89x | 0.92x | 0.97x | 0.86x | 0.79x |
| `btree_ordered` | `stdlib` | 4.232 ms | 4.422 ms | 4.612 ms | 4.508 ms | 5.888 ms | 5.644 ms | 1.39x | 1.33x | 1.28x | 1.31x | 1.04x |
| `bitset_ops` | `idiomatic` | 2.100 ms | 1.605 ms | 3.089 ms | 2.102 ms | 3.988 ms | 4.617 ms | 1.90x | 2.48x | 1.29x | 1.90x | 0.86x |
| `bitset_ops` | `optimized` | 659.80 us | 1.618 ms | 631.52 us | 647.81 us | 6.62 us | 756.72 us | 0.01x | 0.00x | 0.01x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 526.48 us | 812.43 us | 2.909 ms | 889.07 us | 3.176 ms | 887.27 us | 6.03x | 3.91x | 1.09x | 3.57x | 3.58x |
| `fenwick_tree` | `stdlib` | 2.415 ms | 2.401 ms | 2.439 ms | 2.457 ms | 2.963 ms | 3.407 ms | 1.23x | 1.23x | 1.21x | 1.21x | 0.87x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 135.46 us | 482.38 us | 304.77 us | 138.66 us | 210.05 us | 211.84 us | 1.55x | 0.44x | 0.69x | 1.51x | 0.99x |
| `lu_solve` | `optimized` | 190.96 us | 482.40 us | 126.88 us | 131.17 us | 245.03 us | 178.00 us | 1.28x | 0.51x | 1.93x | 1.87x | 1.38x |
| `conv2d_blur` | `idiomatic` | 263.62 us | 255.43 us | 785.61 us | 271.83 us | 286.54 us | 296.90 us | 1.09x | 1.12x | 0.36x | 1.05x | 0.97x |
| `conv2d_blur` | `optimized` | 169.86 us | 259.18 us | 188.45 us | 177.99 us | 514.50 us | 230.07 us | 3.03x | 1.99x | 2.73x | 2.89x | 2.24x |
| `prefix_hist` | `idiomatic` | 483.15 us | 248.98 us | 614.45 us | 499.48 us | 379.50 us | 404.37 us | 0.79x | 1.52x | 0.62x | 0.76x | 0.94x |
| `prefix_hist` | `optimized` | 120.00 us | 241.22 us | 152.05 us | 126.20 us | 149.61 us | 169.65 us | 1.25x | 0.62x | 0.98x | 1.19x | 0.88x |
| `monte_carlo_pi` | `idiomatic` | 4.270 ms | 4.342 ms | 4.341 ms | 4.343 ms | 4.469 ms | 4.803 ms | 1.05x | 1.03x | 1.03x | 1.03x | 0.93x |
| `monte_carlo_pi` | `optimized` | 4.286 ms | 4.341 ms | 1.290 ms | — | 2.125 ms | 4.800 ms | 0.50x | 0.49x | 1.65x | — | 0.44x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.621 ms | 2.621 ms | 2.621 ms | 2.620 ms | 2.481 ms | 2.980 ms | 0.95x | 0.95x | 0.95x | 0.95x | 0.83x |
| `crc32` | `optimized` | 321.49 us | 605.17 us | 322.11 us | 331.35 us | 333.46 us | 529.03 us | 1.04x | 0.55x | 1.04x | 1.01x | 0.63x |
| `xxhash64` | `idiomatic` | 71.76 us | 341.07 us | 71.77 us | 71.86 us | 207.22 us | 71.69 us | 2.89x | 0.61x | 2.89x | 2.88x | 2.89x |
| `xxhash64` | `optimized` | 71.66 us | 71.65 us | 71.72 us | 71.89 us | 71.84 us | 74.38 us | 1.00x | 1.00x | 1.00x | 1.00x | 0.97x |
| `varint_codec` | `idiomatic` | 1.274 ms | 1.313 ms | 1.276 ms | 1.374 ms | 1.568 ms | 1.447 ms | 1.23x | 1.19x | 1.23x | 1.14x | 1.08x |
| `varint_codec` | `optimized` | 935.53 us | 913.07 us | 997.50 us | 1.102 ms | 1.189 ms | 1.209 ms | 1.27x | 1.30x | 1.19x | 1.08x | 0.98x |
| `utf8_count` | `idiomatic` | 218.64 us | 211.39 us | 216.21 us | 215.65 us | 313.58 us | 295.51 us | 1.43x | 1.48x | 1.45x | 1.45x | 1.06x |
| `utf8_count` | `optimized` | 214.03 us | 211.36 us | 58.04 us | 80.33 us | 147.39 us | 289.67 us | 0.69x | 0.70x | 2.54x | 1.83x | 0.51x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 370.65 us | 436.07 us | 374.28 us | 195.89 us | 350.32 us | 474.17 us | 0.95x | 0.80x | 0.94x | 1.79x | 0.74x |
| `knapsack_dp` | `optimized` | 410.06 us | 435.98 us | 64.05 us | 178.50 us | 177.58 us | 378.86 us | 0.43x | 0.41x | 2.77x | 0.99x | 0.47x |
| `edit_distance` | `idiomatic` | 364.12 us | 362.47 us | 363.18 us | 363.25 us | 833.41 us | 880.47 us | 2.29x | 2.30x | 2.29x | 2.29x | 0.95x |
| `edit_distance` | `optimized` | 18.65 us | 18.96 us | 18.96 us | 19.06 us | 16.33 us | 17.53 us | 0.88x | 0.86x | 0.86x | 0.86x | 0.93x |
| `nqueens_bt` | `idiomatic` | 33.677 ms | 33.812 ms | 33.846 ms | 33.633 ms | 44.583 ms | 41.581 ms | 1.32x | 1.32x | 1.32x | 1.33x | 1.07x |
| `nqueens_bt` | `optimized` | 2.173 ms | 2.116 ms | 2.164 ms | — | 2.378 ms | 2.824 ms | 1.09x | 1.12x | 1.10x | — | 0.84x |
| `astar_grid` | `idiomatic` | 1.507 ms | 1.192 ms | 1.483 ms | 1.543 ms | 1.985 ms | 2.000 ms | 1.32x | 1.66x | 1.34x | 1.29x | 0.99x |
| `astar_grid` | `optimized` | 952.71 us | 949.66 us | 928.93 us | 996.00 us | 645.28 us | 1.907 ms | 0.68x | 0.68x | 0.69x | 0.65x | 0.34x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.023 ms | 3.129 ms | 2.854 ms | 3.091 ms | 3.821 ms | 3.143 ms | 1.26x | 1.22x | 1.34x | 1.24x | 1.22x |
| `huffman_codec` | `optimized` | 578.40 us | 568.80 us | 599.00 us | 583.64 us | 520.07 us | 697.15 us | 0.90x | 0.91x | 0.87x | 0.89x | 0.75x |
| `hex_codec` | `idiomatic` | 1.300 ms | 1.747 ms | 1.638 ms | 457.70 us | 4.418 ms | 6.298 ms | 3.40x | 2.53x | 2.70x | 9.65x | 0.70x |
| `hex_codec` | `optimized` | 336.30 us | 383.99 us | 412.83 us | 330.41 us | 320.39 us | 629.30 us | 0.95x | 0.83x | 0.78x | 0.97x | 0.51x |
| `glob_match` | `idiomatic` | 83.352 ms | 110.810 ms | 96.516 ms | 124.885 ms | 146.671 ms | 123.327 ms | 1.76x | 1.32x | 1.52x | 1.17x | 1.19x |
| `glob_match` | `optimized` | 1.410 ms | 1.470 ms | 1.431 ms | 1.838 ms | 404.03 us | 2.060 ms | 0.29x | 0.27x | 0.28x | 0.22x | 0.20x |
| `ip_cidr_match` | `idiomatic` | 3.125 ms | 5.919 ms | 5.547 ms | 5.762 ms | 6.019 ms | 5.917 ms | 1.93x | 1.02x | 1.09x | 1.04x | 1.02x |
| `ip_cidr_match` | `optimized` | 249.45 us | 271.01 us | 278.72 us | 259.79 us | 249.79 us | 335.97 us | 1.00x | 0.92x | 0.90x | 0.96x | 0.74x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.861 ms | 1.627 ms | 2.793 ms | 1.902 ms | 1.845 ms | 4.210 ms | 0.48x | 1.13x | 0.66x | 0.97x | 0.44x |
| `convex_hull` | `optimized` | 209.69 us | 209.47 us | 209.57 us | 210.07 us | 354.82 us | 301.91 us | 1.69x | 1.69x | 1.69x | 1.69x | 1.18x |
| `aabb_broadphase` | `idiomatic` | 2.549 ms | 2.734 ms | 2.569 ms | 2.525 ms | 515.63 us | 4.612 ms | 0.20x | 0.19x | 0.20x | 0.20x | 0.11x |
| `aabb_broadphase` | `optimized` | 28.81 us | 44.83 us | 29.79 us | 29.81 us | 23.97 us | 49.66 us | 0.83x | 0.53x | 0.80x | 0.80x | 0.48x |
| `kdtree_nn` | `idiomatic` | 33.538 ms | 41.427 ms | 41.919 ms | 31.663 ms | 42.765 ms | 34.485 ms | 1.28x | 1.03x | 1.02x | 1.35x | 1.24x |
| `kdtree_nn` | `optimized` | 1.534 ms | 1.547 ms | 1.475 ms | 1.597 ms | 669.65 us | 2.060 ms | 0.44x | 0.43x | 0.45x | 0.42x | 0.33x |
| `triangle_raster` | `idiomatic` | 2.042 ms | 2.056 ms | 2.047 ms | 2.011 ms | 2.330 ms | 2.420 ms | 1.14x | 1.13x | 1.14x | 1.16x | 0.96x |
| `triangle_raster` | `optimized` | 2.051 ms | 2.056 ms | 541.80 us | 688.71 us | 986.71 us | 2.386 ms | 0.48x | 0.48x | 1.82x | 1.43x | 0.41x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 3.028 ms | 3.036 ms | 3.036 ms | 3.040 ms | 1.452 ms | 2.563 ms | 0.48x | 0.48x | 0.48x | 0.48x | 0.57x |
| `bigint_mul` | `optimized` | 569.88 us | 562.79 us | 576.04 us | 556.88 us | 680.57 us | 990.07 us | 1.19x | 1.21x | 1.18x | 1.22x | 0.69x |
| `game_of_life` | `idiomatic` | 15.509 ms | 30.210 ms | 22.892 ms | 8.140 ms | 16.428 ms | 21.472 ms | 1.06x | 0.54x | 0.72x | 2.02x | 0.77x |
| `game_of_life` | `optimized` | 264.70 us | 243.15 us | 260.88 us | 284.65 us | 298.23 us | 319.32 us | 1.13x | 1.23x | 1.14x | 1.05x | 0.93x |
| `sparse_spmv` | `idiomatic` | 2.602 ms | 2.836 ms | 2.598 ms | 2.627 ms | 3.475 ms | 2.935 ms | 1.34x | 1.23x | 1.34x | 1.32x | 1.18x |
| `sparse_spmv` | `optimized` | 955.73 us | 2.836 ms | 816.44 us | 917.94 us | 193.63 us | 1.241 ms | 0.20x | 0.07x | 0.24x | 0.21x | 0.16x |
| `bloom_filter` | `idiomatic` | 1.542 ms | 1.706 ms | 1.837 ms | 1.831 ms | 2.383 ms | 2.213 ms | 1.55x | 1.40x | 1.30x | 1.30x | 1.08x |
| `bloom_filter` | `optimized` | 585.33 us | 556.92 us | 557.50 us | 548.27 us | 1.942 ms | 961.93 us | 3.32x | 3.49x | 3.48x | 3.54x | 2.02x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew, dew_cc).
