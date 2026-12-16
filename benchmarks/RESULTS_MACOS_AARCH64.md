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
| Clang C | 98 | 1.0906× | 37 |
| Rust | 98 | 1.0058× | 39 |
| Zig | 98 | 1.2163× | 29 |
| Upstream Goose | 96 | 1.2506× | 30 |
| Dewdrop C (`dew cc`) | 88 | 0.1763× | 85 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.08x | 0.90x | 0.87x | 1.09x | 6.23x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.01x | 1.08x | 0.91x | 1.35x | 5.82x |
| Best-Case Optimized | 48 | 1.00x | 1.16x | 0.73x | 0.84x | 0.87x | 6.70x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 0.84x | 0.48x | 0.54x | 0.76x | 10.56x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.39x | 0.85x | 0.92x | 1.29x | 11.43x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 0.98x | 0.87x | 1.01x | 1.28x | 4.34x |
| Sorting & Substring Search | 8 | 1.00x | 0.73x | 0.82x | 0.80x | 0.67x | 4.52x |
| Graph Algorithms | 6 | 1.00x | 0.84x | 0.96x | 0.91x | 0.95x | 4.62x |
| Standard Library & Data Structures | 9 | 1.00x | 1.29x | 1.36x | 1.04x | 1.90x | 4.44x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.50x | 1.13x | 0.97x | 1.52x | 10.72x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.31x | 0.86x | 0.92x | 1.25x | 6.72x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.99x | 0.78x | 0.82x | 1.05x | 4.75x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.20x | 1.17x | 1.04x | 1.19x | — |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 0.96x | 0.84x | 0.79x | 0.75x | 4.41x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.25x | 1.06x | 0.94x | 1.03x | 6.44x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 16 ms / 50.1 KiB | 2247 ms / 449.6 KiB | 553 ms / 85.6 KiB | 1257 ms / 74.7 KiB | 368 ms / 436.0 KiB | 420 ms / 568.4 KiB |
| `02_int_crypto` | 15 ms / 66.4 KiB | 2176 ms / 433.6 KiB | 542 ms / 86.7 KiB | 463 ms / 74.3 KiB | 368 ms / 419.7 KiB | 420 ms / 584.4 KiB |
| `03_parsing_codecs` | 16 ms / 67.3 KiB | 2313 ms / 451.8 KiB | 1187 ms / 119.8 KiB | 451 ms / 91.3 KiB | 379 ms / 452.4 KiB | 396 ms / 509.3 KiB |
| `04_sorting_search` | 17 ms / 51.1 KiB | 2283 ms / 453.3 KiB | 767 ms / 87.7 KiB | 426 ms / 75.4 KiB | 420 ms / 566.6 KiB | 393 ms / 493.1 KiB |
| `05_graphs` | 18 ms / 50.9 KiB | 2329 ms / 435.6 KiB | 614 ms / 118.7 KiB | 471 ms / 74.3 KiB | 392 ms / 484.9 KiB | 390 ms / 492.8 KiB |
| `06_stdlib_collections` | 15 ms / 67.5 KiB | 2602 ms / 470.8 KiB | 773 ms / 88.7 KiB | 472 ms / 91.1 KiB | 384 ms / 452.8 KiB | 403 ms / 509.4 KiB |
| `07_numerical_linalg` | 16 ms / 66.9 KiB | 2082 ms / 433.7 KiB | 447 ms / 86.5 KiB | 469 ms / 74.0 KiB | 363 ms / 419.7 KiB | 408 ms / 552.2 KiB |
| `08_codecs_hashing` | 17 ms / 50.3 KiB | 2188 ms / 434.6 KiB | 410 ms / 69.4 KiB | 419 ms / 74.2 KiB | 367 ms / 419.7 KiB | 390 ms / 492.8 KiB |
| `09_dp_search` | 17 ms / 51.2 KiB | 2153 ms / 434.2 KiB | 472 ms / 86.7 KiB | 478 ms / 74.0 KiB | 364 ms / 419.7 KiB | 388 ms / 492.9 KiB |
| `10_text_encoding` | 17 ms / 51.9 KiB | 2498 ms / 450.9 KiB | 553 ms / 89.9 KiB | 820 ms / 91.2 KiB | 379 ms / 452.2 KiB | 397 ms / 509.9 KiB |
| `11_geometry_spatial` | 17 ms / 51.8 KiB | 2229 ms / 451.6 KiB | 6645 ms / 404.1 KiB | 594 ms / 90.9 KiB | 403 ms / 517.4 KiB | 391 ms / 509.9 KiB |
| `12_math_sim` | 15 ms / 67.5 KiB | 2327 ms / 450.3 KiB | 573 ms / 86.9 KiB | 378 ms / 74.3 KiB | 365 ms / 435.8 KiB | 395 ms / 493.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 3.213 ms | 1.483 ms | 2.122 ms | 2.667 ms | 2.629 ms | 17.035 ms | 0.82x | 1.77x | 1.24x | 0.99x | 0.15x |
| `nbody` | `optimized` | 2.361 ms | 1.482 ms | 1.274 ms | 1.233 ms | 2.324 ms | 17.046 ms | 0.98x | 1.57x | 1.82x | 1.89x | 0.14x |
| `mandelbrot` | `idiomatic` | 12.975 ms | 13.775 ms | 13.803 ms | 13.790 ms | 13.047 ms | 69.923 ms | 1.01x | 0.95x | 0.95x | 0.95x | 0.19x |
| `mandelbrot` | `optimized` | 1.006 ms | 1.074 ms | 548.54 us | 582.96 us | 775.67 us | 5.161 ms | 0.77x | 0.72x | 1.41x | 1.33x | 0.15x |
| `matmul` | `idiomatic` | 1.562 ms | 1.248 ms | 1.253 ms | 1.164 ms | 1.448 ms | 11.076 ms | 0.93x | 1.16x | 1.16x | 1.24x | 0.13x |
| `matmul` | `optimized` | 1.563 ms | 1.248 ms | 102.27 us | 176.01 us | 327.49 us | 11.081 ms | 0.21x | 0.26x | 3.20x | 1.86x | 0.03x |
| `spectral_norm` | `idiomatic` | 7.215 ms | 5.488 ms | 5.426 ms | 5.532 ms | 7.104 ms | 60.246 ms | 0.98x | 1.29x | 1.31x | 1.28x | 0.12x |
| `spectral_norm` | `optimized` | 7.216 ms | 5.489 ms | 1.304 ms | 1.346 ms | 2.553 ms | 60.257 ms | 0.35x | 0.47x | 1.96x | 1.90x | 0.04x |
| `raytrace_spheres` | `idiomatic` | 483.17 us | 567.20 us | 566.32 us | 629.68 us | 478.00 us | 33.024 ms | 0.99x | 0.84x | 0.84x | 0.76x | 0.01x |
| `raytrace_spheres` | `optimized` | 483.17 us | 567.57 us | 186.48 us | 248.64 us | 702.65 us | 33.015 ms | 1.45x | 1.24x | 3.77x | 2.83x | 0.02x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 1.620 ms | 1.179 ms | 1.252 ms | 825.40 us | 984.28 us | 10.486 ms | 0.61x | 0.84x | 0.79x | 1.19x | 0.09x |
| `sieve` | `optimized` | 227.38 us | 1.180 ms | 315.16 us | 470.73 us | 598.75 us | 2.874 ms | 2.63x | 0.51x | 1.90x | 1.27x | 0.21x |
| `sha256` | `idiomatic` | 1.194 ms | 1.218 ms | 1.169 ms | 1.247 ms | 1.087 ms | 8.775 ms | 0.91x | 0.89x | 0.93x | 0.87x | 0.12x |
| `sha256` | `optimized` | 734.05 us | 1.261 ms | 765.11 us | 764.16 us | 1.040 ms | 8.652 ms | 1.42x | 0.82x | 1.36x | 1.36x | 0.12x |
| `chacha20` | `idiomatic` | 1.591 ms | 1.592 ms | 1.592 ms | 1.592 ms | 1.990 ms | 37.067 ms | 1.25x | 1.25x | 1.25x | 1.25x | 0.05x |
| `chacha20` | `optimized` | 1.592 ms | 1.592 ms | 504.10 us | 620.35 us | 1.865 ms | 37.074 ms | 1.17x | 1.17x | 3.70x | 3.01x | 0.05x |
| `fft` | `idiomatic` | 136.13 us | 147.43 us | 144.54 us | 146.75 us | 164.56 us | 939.40 us | 1.21x | 1.12x | 1.14x | 1.12x | 0.18x |
| `fft` | `optimized` | 77.60 us | 147.49 us | 57.95 us | 80.79 us | 75.48 us | 850.76 us | 0.97x | 0.51x | 1.30x | 0.93x | 0.09x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 156.60 us | 88.34 us | 83.94 us | 201.11 us | 191.04 us | 471.61 us | 1.22x | 2.16x | 2.28x | 0.95x | 0.41x |
| `json_parse` | `optimized` | 157.34 us | 88.33 us | 72.02 us | 67.61 us | 142.91 us | 445.77 us | 0.91x | 1.62x | 1.98x | 2.11x | 0.32x |
| `csv_parse` | `idiomatic` | 456.29 us | 628.63 us | 505.82 us | 592.50 us | 725.45 us | 3.201 ms | 1.59x | 1.15x | 1.43x | 1.22x | 0.23x |
| `csv_parse` | `optimized` | 456.25 us | 628.69 us | 439.51 us | 471.32 us | 679.14 us | 3.186 ms | 1.49x | 1.08x | 1.55x | 1.44x | 0.21x |
| `base64` | `idiomatic` | 266.47 us | 329.21 us | 279.90 us | 305.52 us | 301.73 us | 1.262 ms | 1.13x | 0.92x | 1.08x | 0.99x | 0.24x |
| `base64` | `optimized` | 236.20 us | 237.97 us | 247.84 us | 247.83 us | 240.10 us | 1.028 ms | 1.02x | 1.01x | 0.97x | 0.97x | 0.23x |
| `lz_compress` | `idiomatic` | 302.50 us | 330.51 us | 303.74 us | 346.10 us | 374.74 us | 1.292 ms | 1.24x | 1.13x | 1.23x | 1.08x | 0.29x |
| `lz_compress` | `optimized` | 244.75 us | 249.84 us | 245.61 us | 301.69 us | 321.78 us | 1.111 ms | 1.31x | 1.29x | 1.31x | 1.07x | 0.29x |
| `expr_eval` | `idiomatic` | 501.45 us | 458.58 us | 443.12 us | 405.14 us | 974.47 us | 2.659 ms | 1.94x | 2.12x | 2.20x | 2.41x | 0.37x |
| `expr_eval` | `optimized` | 376.13 us | 409.08 us | 379.47 us | 414.63 us | 455.69 us | 1.003 ms | 1.21x | 1.11x | 1.20x | 1.10x | 0.45x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 4.391 ms | 1.017 ms | 2.758 ms | 1.434 ms | 1.176 ms | 12.249 ms | 0.27x | 1.16x | 0.43x | 0.82x | 0.10x |
| `sort_u64` | `optimized` | 553.88 us | 503.33 us | 566.22 us | 546.39 us | 832.65 us | 2.776 ms | 1.50x | 1.65x | 1.47x | 1.52x | 0.30x |
| `sort_u32` | `idiomatic` | 4.413 ms | 971.81 us | 2.609 ms | 1.398 ms | 1.145 ms | 11.985 ms | 0.26x | 1.18x | 0.44x | 0.82x | 0.10x |
| `sort_u32` | `optimized` | 368.41 us | 306.50 us | 368.44 us | 334.55 us | 780.11 us | 1.799 ms | 2.12x | 2.55x | 2.12x | 2.33x | 0.43x |
| `binary_search` | `idiomatic` | 7.848 ms | 8.193 ms | 7.931 ms | 7.792 ms | 8.265 ms | 23.050 ms | 1.05x | 1.01x | 1.04x | 1.06x | 0.36x |
| `binary_search` | `optimized` | 1.598 ms | 1.676 ms | 1.592 ms | 1.473 ms | 874.62 us | 25.156 ms | 0.55x | 0.52x | 0.55x | 0.59x | 0.03x |
| `string_search` | `idiomatic` | 3.311 ms | 4.450 ms | 4.874 ms | 3.552 ms | 2.507 ms | — | 0.76x | 0.56x | 0.51x | 0.71x | — |
| `string_search` | `optimized` | 3.305 ms | 4.448 ms | 1.194 ms | 6.359 ms | 1.402 ms | — | 0.42x | 0.32x | 1.17x | 0.22x | — |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 699.67 us | 774.78 us | 642.83 us | 747.90 us | 835.00 us | 3.737 ms | 1.19x | 1.08x | 1.30x | 1.12x | 0.22x |
| `dijkstra` | `optimized` | 420.25 us | 422.33 us | 414.77 us | 444.68 us | 303.88 us | 2.661 ms | 0.72x | 0.72x | 0.73x | 0.68x | 0.11x |
| `kruskal_mst` | `idiomatic` | 2.655 ms | 739.82 us | 1.777 ms | 996.86 us | 975.78 us | 8.353 ms | 0.37x | 1.32x | 0.55x | 0.98x | 0.12x |
| `kruskal_mst` | `optimized` | 245.69 us | 224.71 us | 249.63 us | 261.92 us | 315.34 us | 1.373 ms | 1.28x | 1.40x | 1.26x | 1.20x | 0.23x |
| `graph_scc_bfs` | `idiomatic` | 415.08 us | 486.87 us | 463.43 us | 452.56 us | 653.85 us | 1.693 ms | 1.58x | 1.34x | 1.41x | 1.44x | 0.39x |
| `graph_scc_bfs` | `optimized` | 317.29 us | 337.75 us | 361.94 us | 365.31 us | 355.68 us | 1.270 ms | 1.12x | 1.05x | 0.98x | 0.97x | 0.28x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.190 ms | 1.612 ms | 4.640 ms | 2.570 ms | 15.402 ms | 7.192 ms | 7.03x | 9.55x | 3.32x | 5.99x | 2.14x |
| `hashmap_u64` | `optimized` | 1.190 ms | 1.131 ms | 1.195 ms | 1.136 ms | 2.587 ms | 3.764 ms | 2.17x | 2.29x | 2.16x | 2.28x | 0.69x |
| `hashmap_str` | `idiomatic` | 411.09 us | 2.204 ms | 421.62 us | 300.60 us | 8.327 ms | 3.445 ms | 20.26x | 3.78x | 19.75x | 27.70x | 2.42x |
| `hashmap_str` | `optimized` | 193.29 us | 185.29 us | 177.74 us | 201.76 us | 173.78 us | 941.33 us | 0.90x | 0.94x | 0.98x | 0.86x | 0.18x |
| `btree_ordered` | `stdlib` | 4.238 ms | 4.437 ms | 4.625 ms | 4.507 ms | 9.500 ms | 16.307 ms | 2.24x | 2.14x | 2.05x | 2.11x | 0.58x |
| `bitset_ops` | `idiomatic` | 2.102 ms | 1.604 ms | 3.078 ms | 2.112 ms | 4.102 ms | 15.739 ms | 1.95x | 2.56x | 1.33x | 1.94x | 0.26x |
| `bitset_ops` | `optimized` | 659.75 us | 1.604 ms | 628.50 us | 647.85 us | 6.78 us | 1.880 ms | 0.01x | 0.00x | 0.01x | 0.01x | 0.00x |
| `lru_cache` | `stdlib` | 553.96 us | 813.07 us | 2.912 ms | 889.13 us | 11.508 ms | 2.603 ms | 20.77x | 14.15x | 3.95x | 12.94x | 4.42x |
| `fenwick_tree` | `stdlib` | 2.416 ms | 2.403 ms | 2.432 ms | 2.481 ms | 3.029 ms | 9.833 ms | 1.25x | 1.26x | 1.25x | 1.22x | 0.31x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 135.62 us | 482.08 us | 305.89 us | 138.75 us | 225.24 us | 2.446 ms | 1.66x | 0.47x | 0.74x | 1.62x | 0.09x |
| `lu_solve` | `optimized` | 190.90 us | 482.21 us | 133.88 us | 131.29 us | 244.47 us | 1.659 ms | 1.28x | 0.51x | 1.83x | 1.86x | 0.15x |
| `conv2d_blur` | `idiomatic` | 263.02 us | 255.68 us | 784.47 us | 272.39 us | 1.428 ms | 6.248 ms | 5.43x | 5.59x | 1.82x | 5.24x | 0.23x |
| `conv2d_blur` | `optimized` | 169.85 us | 255.68 us | 188.41 us | 177.95 us | 583.50 us | 5.199 ms | 3.44x | 2.28x | 3.10x | 3.28x | 0.11x |
| `prefix_hist` | `idiomatic` | 482.67 us | 322.29 us | 612.00 us | 504.10 us | 511.05 us | 1.650 ms | 1.06x | 1.59x | 0.84x | 1.01x | 0.31x |
| `prefix_hist` | `optimized` | 120.00 us | 339.37 us | 154.57 us | 121.85 us | 157.16 us | 679.88 us | 1.31x | 0.46x | 1.02x | 1.29x | 0.23x |
| `monte_carlo_pi` | `idiomatic` | 4.284 ms | 4.340 ms | 4.342 ms | 4.341 ms | 4.488 ms | 38.089 ms | 1.05x | 1.03x | 1.03x | 1.03x | 0.12x |
| `monte_carlo_pi` | `optimized` | 4.290 ms | 4.343 ms | 1.290 ms | — | 2.124 ms | 38.113 ms | 0.50x | 0.49x | 1.65x | — | 0.06x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.621 ms | 2.621 ms | 2.621 ms | 2.621 ms | 2.483 ms | 6.702 ms | 0.95x | 0.95x | 0.95x | 0.95x | 0.37x |
| `crc32` | `optimized` | 321.69 us | 605.58 us | 322.40 us | 331.41 us | 334.29 us | 1.416 ms | 1.04x | 0.55x | 1.04x | 1.01x | 0.24x |
| `xxhash64` | `idiomatic` | 71.83 us | 341.49 us | 71.70 us | 71.94 us | 207.19 us | 1.618 ms | 2.88x | 0.61x | 2.89x | 2.88x | 0.13x |
| `xxhash64` | `optimized` | 71.84 us | 71.72 us | 71.73 us | 73.19 us | 75.33 us | 1.542 ms | 1.05x | 1.05x | 1.05x | 1.03x | 0.05x |
| `varint_codec` | `idiomatic` | 1.276 ms | 1.312 ms | 1.272 ms | 1.369 ms | 1.643 ms | 4.061 ms | 1.29x | 1.25x | 1.29x | 1.20x | 0.40x |
| `varint_codec` | `optimized` | 935.53 us | 912.83 us | 998.36 us | 1.105 ms | 1.196 ms | 5.561 ms | 1.28x | 1.31x | 1.20x | 1.08x | 0.22x |
| `utf8_count` | `idiomatic` | 217.68 us | 211.63 us | 215.97 us | 215.01 us | 388.59 us | 1.374 ms | 1.79x | 1.84x | 1.80x | 1.81x | 0.28x |
| `utf8_count` | `optimized` | 213.86 us | 211.62 us | 58.30 us | 80.33 us | 143.83 us | 1.374 ms | 0.67x | 0.68x | 2.47x | 1.79x | 0.10x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 370.75 us | 436.41 us | 374.30 us | 195.02 us | 362.95 us | 2.396 ms | 0.98x | 0.83x | 0.97x | 1.86x | 0.15x |
| `knapsack_dp` | `optimized` | 409.97 us | 436.20 us | 63.79 us | 178.42 us | 179.65 us | 1.879 ms | 0.44x | 0.41x | 2.82x | 1.01x | 0.10x |
| `edit_distance` | `idiomatic` | 363.62 us | 362.58 us | 363.18 us | 362.93 us | 773.60 us | 3.353 ms | 2.13x | 2.13x | 2.13x | 2.13x | 0.23x |
| `edit_distance` | `optimized` | 18.64 us | 18.95 us | 19.07 us | 19.06 us | 16.35 us | 63.71 us | 0.88x | 0.86x | 0.86x | 0.86x | 0.26x |
| `nqueens_bt` | `idiomatic` | 33.710 ms | 33.789 ms | 33.845 ms | 33.623 ms | 47.416 ms | 91.818 ms | 1.41x | 1.40x | 1.40x | 1.41x | 0.52x |
| `nqueens_bt` | `optimized` | 2.341 ms | 2.118 ms | 2.165 ms | — | 2.372 ms | 7.829 ms | 1.01x | 1.12x | 1.10x | — | 0.30x |
| `astar_grid` | `idiomatic` | 1.504 ms | 1.190 ms | 1.482 ms | 1.539 ms | 2.752 ms | 7.333 ms | 1.83x | 2.31x | 1.86x | 1.79x | 0.38x |
| `astar_grid` | `optimized` | 953.36 us | 949.42 us | 929.80 us | 993.71 us | 651.76 us | 5.915 ms | 0.68x | 0.69x | 0.70x | 0.66x | 0.11x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.034 ms | 3.138 ms | 2.851 ms | 3.096 ms | 3.801 ms | — | 1.25x | 1.21x | 1.33x | 1.23x | — |
| `huffman_codec` | `optimized` | 576.56 us | 569.32 us | 598.88 us | 582.84 us | 520.89 us | — | 0.90x | 0.91x | 0.87x | 0.89x | — |
| `hex_codec` | `idiomatic` | 1.299 ms | 1.750 ms | 1.641 ms | 458.81 us | 4.474 ms | — | 3.44x | 2.56x | 2.73x | 9.75x | — |
| `hex_codec` | `optimized` | 336.63 us | 384.15 us | 413.03 us | 350.29 us | 319.89 us | — | 0.95x | 0.83x | 0.77x | 0.91x | — |
| `glob_match` | `idiomatic` | 83.411 ms | 110.488 ms | 96.333 ms | 124.802 ms | 137.990 ms | — | 1.65x | 1.25x | 1.43x | 1.11x | — |
| `glob_match` | `optimized` | 1.410 ms | 1.469 ms | 1.429 ms | 1.841 ms | 485.22 us | — | 0.34x | 0.33x | 0.34x | 0.26x | — |
| `ip_cidr_match` | `idiomatic` | 3.127 ms | 5.920 ms | 5.545 ms | 5.763 ms | 6.151 ms | — | 1.97x | 1.04x | 1.11x | 1.07x | — |
| `ip_cidr_match` | `optimized` | 253.28 us | 270.98 us | 280.70 us | 259.62 us | 252.09 us | — | 1.00x | 0.93x | 0.90x | 0.97x | — |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.853 ms | 1.630 ms | 2.807 ms | 1.918 ms | 1.873 ms | 11.493 ms | 0.49x | 1.15x | 0.67x | 0.98x | 0.16x |
| `convex_hull` | `optimized` | 209.62 us | 209.50 us | 209.64 us | 210.00 us | 356.98 us | 876.19 us | 1.70x | 1.70x | 1.70x | 1.70x | 0.41x |
| `aabb_broadphase` | `idiomatic` | 2.546 ms | 2.683 ms | 2.570 ms | 2.634 ms | 536.96 us | 12.600 ms | 0.21x | 0.20x | 0.21x | 0.20x | 0.04x |
| `aabb_broadphase` | `optimized` | 28.49 us | 38.16 us | 29.68 us | 26.50 us | 33.61 us | 124.14 us | 1.18x | 0.88x | 1.13x | 1.27x | 0.27x |
| `kdtree_nn` | `idiomatic` | 33.494 ms | 41.424 ms | 41.786 ms | 31.687 ms | 42.598 ms | 127.651 ms | 1.27x | 1.03x | 1.02x | 1.34x | 0.33x |
| `kdtree_nn` | `optimized` | 1.524 ms | 1.510 ms | 1.473 ms | 1.598 ms | 713.63 us | 7.287 ms | 0.47x | 0.47x | 0.48x | 0.45x | 0.10x |
| `triangle_raster` | `idiomatic` | 2.039 ms | 2.056 ms | 2.047 ms | 2.011 ms | 3.113 ms | 13.865 ms | 1.53x | 1.51x | 1.52x | 1.55x | 0.22x |
| `triangle_raster` | `optimized` | 2.050 ms | 2.056 ms | 543.00 us | 688.57 us | 1.121 ms | 8.728 ms | 0.55x | 0.55x | 2.06x | 1.63x | 0.13x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 3.025 ms | 3.038 ms | 3.038 ms | 3.036 ms | 1.465 ms | 10.477 ms | 0.48x | 0.48x | 0.48x | 0.48x | 0.14x |
| `bigint_mul` | `optimized` | 569.80 us | 562.89 us | 575.96 us | 556.38 us | 685.95 us | 3.086 ms | 1.20x | 1.22x | 1.19x | 1.23x | 0.22x |
| `game_of_life` | `idiomatic` | 15.509 ms | 30.224 ms | 22.893 ms | 8.139 ms | 17.331 ms | 75.312 ms | 1.12x | 0.57x | 0.76x | 2.13x | 0.23x |
| `game_of_life` | `optimized` | 264.73 us | 243.41 us | 277.24 us | 284.32 us | 308.09 us | 2.163 ms | 1.16x | 1.27x | 1.11x | 1.08x | 0.14x |
| `sparse_spmv` | `idiomatic` | 2.598 ms | 2.835 ms | 2.609 ms | 2.626 ms | 3.478 ms | 28.903 ms | 1.34x | 1.23x | 1.33x | 1.32x | 0.12x |
| `sparse_spmv` | `optimized` | 955.60 us | 2.834 ms | 825.28 us | 917.25 us | 225.89 us | 12.064 ms | 0.24x | 0.08x | 0.27x | 0.25x | 0.02x |
| `bloom_filter` | `idiomatic` | 1.537 ms | 1.685 ms | 1.844 ms | 1.831 ms | 2.361 ms | 6.201 ms | 1.54x | 1.40x | 1.28x | 1.29x | 0.38x |
| `bloom_filter` | `optimized` | 584.71 us | 557.64 us | 557.46 us | 548.31 us | 1.948 ms | 4.077 ms | 3.33x | 3.49x | 3.49x | 3.55x | 0.48x |

## Checksum Verification

- **WARNING**: 02_int_crypto/sieve: checksum mismatch {('c', 'idiomatic'): 37550402023, ('c', 'optimized'): 37550402023, ('rust', 'idiomatic'): 37550402023, ('rust', 'optimized'): 37550402023, ('zig', 'idiomatic'): 37550402023, ('zig', 'optimized'): 37550402023, ('goose', 'idiomatic'): 37550402023, ('goose', 'optimized'): 37550402023, ('dew', 'idiomatic'): 84280143269063, ('dew', 'optimized'): 37550402023, ('dew_cc', 'idiomatic'): 37550402023, ('dew_cc', 'optimized'): 37550402023}
- **WARNING**: 04_sorting_search/dew_cc: missing [('string_search', 'idiomatic'), ('string_search', 'optimized')], unexpected []
- **WARNING**: 10_text_encoding/dew_cc: missing [('glob_match', 'idiomatic'), ('glob_match', 'optimized'), ('hex_codec', 'idiomatic'), ('hex_codec', 'optimized'), ('huffman_codec', 'idiomatic'), ('huffman_codec', 'optimized'), ('ip_cidr_match', 'idiomatic'), ('ip_cidr_match', 'optimized')], unexpected []
