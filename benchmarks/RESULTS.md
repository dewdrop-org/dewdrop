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
| Clang C | 99 | 0.8806× | 40 |
| Rust | 99 | 0.8438× | 45 |
| Zig | 99 | 0.7995× | 48 |
| Upstream Goose | 99 | 0.6834× | 63 |
| Dewdrop C (`dew cc`) | 99 | 0.1314× | 99 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.04x | 1.10x | 1.29x | 0.88x | 6.70x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.05x | 1.19x | 1.08x | 0.81x | 4.80x |
| Best-Case Optimized | 48 | 1.00x | 1.03x | 1.01x | 1.56x | 0.96x | 9.55x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.80x | 0.69x | 13.73x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.99x | 1.10x | 1.35x | 1.03x | 14.71x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 0.97x | 1.13x | 1.10x | 5.87x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 1.01x | 1.15x | 0.61x | 4.81x |
| Graph Algorithms | 6 | 1.00x | 1.00x | 1.20x | 1.19x | 1.09x | 4.62x |
| Standard Library & Data Structures | 9 | 1.00x | 1.06x | 1.33x | 1.13x | 1.00x | 3.02x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.52x | 1.53x | 0.83x | 12.75x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.31x | 1.02x | 1.44x | 1.03x | 8.39x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 1.03x | 1.04x | 0.80x | 4.96x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.07x | 1.01x | 1.11x | 0.90x | 4.36x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.12x | 1.15x | 0.75x | 5.11x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.15x | 1.05x | 1.60x | 0.94x | 7.57x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 361 ms / 41.2 KiB | 2418 ms / 1998.6 KiB | 750 ms / 1219.1 KiB | 512 ms / 111.6 KiB | 46 ms / 218.3 KiB | 23 ms / 127.7 KiB |
| `02_int_crypto` | 431 ms / 33.3 KiB | 1857 ms / 1971.8 KiB | 654 ms / 1191.0 KiB | 473 ms / 99.4 KiB | 18 ms / 206.3 KiB | 24 ms / 140.2 KiB |
| `03_parsing_codecs` | 375 ms / 33.7 KiB | 1937 ms / 1990.5 KiB | 1251 ms / 1424.9 KiB | 574 ms / 99.6 KiB | 20 ms / 226.3 KiB | 23 ms / 135.9 KiB |
| `04_sorting_search` | 338 ms / 29.6 KiB | 1855 ms / 1983.3 KiB | 848 ms / 1215.0 KiB | 459 ms / 91.9 KiB | 89 ms / 462.0 KiB | 21 ms / 123.9 KiB |
| `05_graphs` | 189 ms / 33.3 KiB | 1736 ms / 1969.3 KiB | 704 ms / 1231.2 KiB | 548 ms / 95.1 KiB | 35 ms / 274.3 KiB | 22 ms / 127.9 KiB |
| `06_stdlib_collections` | 389 ms / 33.7 KiB | 2050 ms / 2002.1 KiB | 908 ms / 1268.0 KiB | 595 ms / 103.6 KiB | 19 ms / 230.3 KiB | 26 ms / 148.0 KiB |
| `07_numerical_linalg` | 343 ms / 33.7 KiB | 1843 ms / 1977.1 KiB | 590 ms / 1168.7 KiB | 374 ms / 95.5 KiB | 14 ms / 206.3 KiB | 23 ms / 123.9 KiB |
| `08_codecs_hashing` | 301 ms / 25.2 KiB | 1736 ms / 1972.7 KiB | 527 ms / 1136.3 KiB | 347 ms / 87.2 KiB | 12 ms / 186.3 KiB | 21 ms / 119.7 KiB |
| `09_dp_search` | 325 ms / 33.6 KiB | 1752 ms / 1978.0 KiB | 593 ms / 1157.4 KiB | 379 ms / 91.3 KiB | 14 ms / 194.3 KiB | 24 ms / 123.9 KiB |
| `10_text_encoding` | 255 ms / 38.4 KiB | 1849 ms / 1983.9 KiB | 728 ms / 1194.3 KiB | 578 ms / 108.0 KiB | 14 ms / 218.3 KiB | 22 ms / 132.2 KiB |
| `11_geometry_spatial` | 361 ms / 38.2 KiB | 1849 ms / 1987.2 KiB | 9116 ms / 4138.5 KiB | 625 ms / 103.5 KiB | 38 ms / 302.3 KiB | 22 ms / 131.7 KiB |
| `12_math_sim` | 427 ms / 38.0 KiB | 1851 ms / 1980.6 KiB | 684 ms / 1187.2 KiB | 386 ms / 99.3 KiB | 21 ms / 202.3 KiB | 22 ms / 131.9 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.525 ms | 1.890 ms | 1.375 ms | 2.325 ms | 2.496 ms | 12.447 ms | 1.64x | 1.32x | 1.81x | 1.07x | 0.20x |
| `nbody` | `optimized` | 994.79 us | 1.007 ms | 1.030 ms | 2.177 ms | 1.051 ms | 12.445 ms | 1.06x | 1.04x | 1.02x | 0.48x | 0.08x |
| `mandelbrot` | `idiomatic` | 7.743 ms | 9.090 ms | 9.099 ms | 8.639 ms | 2.094 ms | 30.622 ms | 0.27x | 0.23x | 0.23x | 0.24x | 0.07x |
| `mandelbrot` | `optimized` | 291.26 us | 316.44 us | 345.02 us | 928.91 us | 307.84 us | 2.303 ms | 1.06x | 0.97x | 0.89x | 0.33x | 0.13x |
| `matmul` | `idiomatic` | 1.451 ms | 1.435 ms | 1.449 ms | 1.496 ms | 188.31 us | 4.624 ms | 0.13x | 0.13x | 0.13x | 0.13x | 0.04x |
| `matmul` | `optimized` | 66.24 us | 71.56 us | 68.67 us | 263.78 us | 66.33 us | 4.628 ms | 1.00x | 0.93x | 0.97x | 0.25x | 0.01x |
| `spectral_norm` | `idiomatic` | 5.990 ms | 6.094 ms | 6.174 ms | 6.449 ms | 2.165 ms | 31.409 ms | 0.36x | 0.36x | 0.35x | 0.34x | 0.07x |
| `spectral_norm` | `optimized` | 1.464 ms | 1.469 ms | 1.467 ms | 3.145 ms | 1.480 ms | 31.399 ms | 1.01x | 1.01x | 1.01x | 0.47x | 0.05x |
| `raytrace_spheres` | `idiomatic` | 459.67 us | 501.37 us | 509.44 us | 608.34 us | 523.58 us | 13.668 ms | 1.14x | 1.04x | 1.03x | 0.86x | 0.04x |
| `raytrace_spheres` | `optimized` | 136.74 us | 125.52 us | 122.82 us | 329.37 us | 133.34 us | 13.671 ms | 0.98x | 1.06x | 1.09x | 0.40x | 0.01x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 674.12 us | 723.56 us | 1.535 ms | 1.023 ms | 523.83 us | 4.681 ms | 0.78x | 0.72x | 0.34x | 0.51x | 0.11x |
| `sieve` | `optimized` | 133.64 us | 130.67 us | 132.92 us | 260.80 us | 146.58 us | 1.362 ms | 1.10x | 1.12x | 1.10x | 0.56x | 0.11x |
| `sha256` | `idiomatic` | 695.28 us | 698.10 us | 677.39 us | 643.76 us | 723.02 us | 7.945 ms | 1.04x | 1.04x | 1.07x | 1.12x | 0.09x |
| `sha256` | `optimized` | 616.98 us | 620.36 us | 573.96 us | 621.46 us | 630.05 us | 8.804 ms | 1.02x | 1.02x | 1.10x | 1.01x | 0.07x |
| `chacha20` | `idiomatic` | 1.203 ms | 1.181 ms | 1.149 ms | 1.493 ms | 1.526 ms | 30.417 ms | 1.27x | 1.29x | 1.33x | 1.02x | 0.05x |
| `chacha20` | `optimized` | 245.90 us | 244.28 us | 244.93 us | 521.70 us | 263.81 us | 30.442 ms | 1.07x | 1.08x | 1.08x | 0.51x | 0.01x |
| `fft` | `idiomatic` | 126.58 us | 127.85 us | 130.07 us | 121.94 us | 127.79 us | 704.50 us | 1.01x | 1.00x | 0.98x | 1.05x | 0.18x |
| `fft` | `optimized` | 54.90 us | 48.56 us | 56.61 us | 88.94 us | 57.46 us | 598.79 us | 1.05x | 1.18x | 1.02x | 0.65x | 0.10x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 114.22 us | 84.08 us | 65.42 us | 62.53 us | 105.08 us | 443.72 us | 0.92x | 1.25x | 1.61x | 1.68x | 0.24x |
| `json_parse` | `optimized` | 52.87 us | 51.56 us | 49.50 us | 59.78 us | 58.28 us | 445.49 us | 1.10x | 1.13x | 1.18x | 0.97x | 0.13x |
| `csv_parse` | `idiomatic` | 397.85 us | 477.61 us | 450.56 us | 376.58 us | 357.75 us | 2.452 ms | 0.90x | 0.75x | 0.79x | 0.95x | 0.15x |
| `csv_parse` | `optimized` | 211.85 us | 206.41 us | 258.93 us | 364.19 us | 242.09 us | 2.452 ms | 1.14x | 1.17x | 0.93x | 0.66x | 0.10x |
| `base64` | `idiomatic` | 213.65 us | 266.72 us | 209.25 us | 241.25 us | 274.31 us | 822.37 us | 1.28x | 1.03x | 1.31x | 1.14x | 0.33x |
| `base64` | `optimized` | 191.28 us | 193.03 us | 186.27 us | 177.74 us | 126.92 us | 913.85 us | 0.66x | 0.66x | 0.68x | 0.71x | 0.14x |
| `lz_compress` | `idiomatic` | 182.71 us | 245.69 us | 194.60 us | 258.63 us | 260.26 us | 928.63 us | 1.42x | 1.06x | 1.34x | 1.01x | 0.28x |
| `lz_compress` | `optimized` | 162.29 us | 163.07 us | 159.95 us | 208.00 us | 184.31 us | 805.60 us | 1.14x | 1.13x | 1.15x | 0.89x | 0.23x |
| `expr_eval` | `idiomatic` | 248.54 us | 232.43 us | 234.08 us | 324.29 us | 349.77 us | 1.678 ms | 1.41x | 1.50x | 1.49x | 1.08x | 0.21x |
| `expr_eval` | `optimized` | 193.15 us | 248.62 us | 209.39 us | 261.44 us | 239.00 us | 1.279 ms | 1.24x | 0.96x | 1.14x | 0.91x | 0.19x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.711 ms | 923.42 us | 3.742 ms | 1.310 ms | 936.47 us | 7.048 ms | 0.25x | 1.01x | 0.25x | 0.71x | 0.13x |
| `sort_u64` | `optimized` | 458.97 us | 491.70 us | 464.11 us | 549.31 us | 376.40 us | 1.570 ms | 0.82x | 0.77x | 0.81x | 0.69x | 0.24x |
| `sort_u32` | `idiomatic` | 3.656 ms | 916.37 us | 3.410 ms | 1.294 ms | 919.91 us | 6.963 ms | 0.25x | 1.00x | 0.27x | 0.71x | 0.13x |
| `sort_u32` | `optimized` | 294.92 us | 295.83 us | 290.87 us | 359.97 us | 315.89 us | 1.752 ms | 1.07x | 1.07x | 1.09x | 0.88x | 0.18x |
| `binary_search` | `idiomatic` | 6.012 ms | 6.205 ms | 6.329 ms | 6.297 ms | 6.450 ms | 9.946 ms | 1.07x | 1.04x | 1.02x | 1.02x | 0.65x |
| `binary_search` | `optimized` | 1.603 ms | 1.733 ms | 1.757 ms | 1.945 ms | 1.884 ms | 10.352 ms | 1.18x | 1.09x | 1.07x | 0.97x | 0.18x |
| `string_search` | `idiomatic` | 2.665 ms | 2.991 ms | 2.570 ms | 3.897 ms | 1.336 ms | 15.457 ms | 0.50x | 0.45x | 0.52x | 0.34x | 0.09x |
| `string_search` | `optimized` | 243.75 us | 253.43 us | 248.03 us | 2.208 ms | 137.53 us | 15.442 ms | 0.56x | 0.54x | 0.55x | 0.06x | 0.01x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 474.51 us | 692.11 us | 822.68 us | 821.39 us | 889.89 us | 2.395 ms | 1.88x | 1.29x | 1.08x | 1.08x | 0.37x |
| `dijkstra` | `optimized` | 355.53 us | 357.58 us | 352.54 us | 383.07 us | 356.30 us | 2.085 ms | 1.00x | 1.00x | 1.01x | 0.93x | 0.17x |
| `kruskal_mst` | `idiomatic` | 2.317 ms | 666.77 us | 2.337 ms | 917.89 us | 701.86 us | 4.848 ms | 0.30x | 1.05x | 0.30x | 0.76x | 0.14x |
| `kruskal_mst` | `optimized` | 193.09 us | 192.07 us | 195.07 us | 214.20 us | 218.66 us | 883.41 us | 1.13x | 1.14x | 1.12x | 1.02x | 0.25x |
| `graph_scc_bfs` | `idiomatic` | 252.33 us | 348.89 us | 460.37 us | 387.04 us | 591.52 us | 1.209 ms | 2.34x | 1.70x | 1.28x | 1.53x | 0.49x |
| `graph_scc_bfs` | `optimized` | 105.09 us | 182.35 us | 95.78 us | 234.46 us | 114.32 us | 755.74 us | 1.09x | 0.63x | 1.19x | 0.49x | 0.15x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.166 ms | 1.776 ms | 4.342 ms | 2.186 ms | 2.579 ms | 5.365 ms | 0.81x | 1.45x | 0.59x | 1.18x | 0.48x |
| `hashmap_u64` | `optimized` | 967.26 us | 1.018 ms | 982.31 us | 1.074 ms | 1.072 ms | 2.187 ms | 1.11x | 1.05x | 1.09x | 1.00x | 0.49x |
| `hashmap_str` | `idiomatic` | 363.19 us | 1.646 ms | 323.38 us | 277.10 us | 454.37 us | 2.220 ms | 1.25x | 0.28x | 1.41x | 1.64x | 0.20x |
| `hashmap_str` | `optimized` | 162.86 us | 151.07 us | 144.34 us | 235.39 us | 171.14 us | 767.35 us | 1.05x | 1.13x | 1.19x | 0.73x | 0.22x |
| `btree_ordered` | `stdlib` | 4.064 ms | 3.470 ms | 4.219 ms | 3.979 ms | 3.573 ms | 10.071 ms | 0.88x | 1.03x | 0.85x | 0.90x | 0.35x |
| `bitset_ops` | `idiomatic` | 721.96 us | 728.60 us | 2.075 ms | 2.845 ms | 533.47 us | 5.630 ms | 0.74x | 0.73x | 0.26x | 0.19x | 0.09x |
| `bitset_ops` | `optimized` | 548.92 us | 546.43 us | 548.50 us | 458.11 us | 453.88 us | 1.086 ms | 0.83x | 0.83x | 0.83x | 0.99x | 0.42x |
| `lru_cache` | `stdlib` | 616.92 us | 674.07 us | 2.579 ms | 878.93 us | 1.335 ms | 2.316 ms | 2.16x | 1.98x | 0.52x | 1.52x | 0.58x |
| `fenwick_tree` | `stdlib` | 3.539 ms | 2.564 ms | 3.477 ms | 2.662 ms | 2.574 ms | 4.699 ms | 0.73x | 1.00x | 0.74x | 0.97x | 0.55x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 108.16 us | 347.51 us | 229.33 us | 205.96 us | 130.40 us | 1.934 ms | 1.21x | 0.38x | 0.57x | 0.63x | 0.07x |
| `lu_solve` | `optimized` | 85.09 us | 81.40 us | 69.11 us | 184.78 us | 73.56 us | 1.174 ms | 0.86x | 0.90x | 1.06x | 0.40x | 0.06x |
| `conv2d_blur` | `idiomatic` | 254.34 us | 258.45 us | 825.91 us | 551.68 us | 176.42 us | 5.305 ms | 0.69x | 0.68x | 0.21x | 0.32x | 0.03x |
| `conv2d_blur` | `optimized` | 109.90 us | 109.39 us | 107.64 us | 181.37 us | 103.33 us | 3.188 ms | 0.94x | 0.94x | 0.96x | 0.57x | 0.03x |
| `prefix_hist` | `idiomatic` | 121.10 us | 136.90 us | 686.45 us | 134.96 us | 100.04 us | 1.286 ms | 0.83x | 0.73x | 0.15x | 0.74x | 0.08x |
| `prefix_hist` | `optimized` | 93.68 us | 94.07 us | 102.35 us | 88.84 us | 154.26 us | 571.05 us | 1.65x | 1.64x | 1.51x | 1.74x | 0.27x |
| `monte_carlo_pi` | `idiomatic` | 3.666 ms | 3.052 ms | 3.057 ms | 3.806 ms | 1.180 ms | 18.526 ms | 0.32x | 0.39x | 0.39x | 0.31x | 0.06x |
| `monte_carlo_pi` | `optimized` | 1.292 ms | 1.298 ms | 1.297 ms | 2.355 ms | 1.017 ms | 18.528 ms | 0.79x | 0.78x | 0.78x | 0.43x | 0.05x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.695 ms | 1.693 ms | 1.694 ms | 1.695 ms | 1.697 ms | 2.439 ms | 1.00x | 1.00x | 1.00x | 1.00x | 0.70x |
| `crc32` | `optimized` | 309.41 us | 476.19 us | 302.72 us | 284.29 us | 314.05 us | 1.628 ms | 1.01x | 0.66x | 1.04x | 1.10x | 0.19x |
| `xxhash64` | `idiomatic` | 54.86 us | 227.27 us | 54.86 us | 191.51 us | 54.87 us | 1.492 ms | 1.00x | 0.24x | 1.00x | 0.29x | 0.04x |
| `xxhash64` | `optimized` | 55.47 us | 54.76 us | 54.86 us | 181.34 us | 55.15 us | 1.648 ms | 0.99x | 1.01x | 1.01x | 0.30x | 0.03x |
| `varint_codec` | `idiomatic` | 1.051 ms | 1.202 ms | 1.089 ms | 1.210 ms | 1.248 ms | 2.928 ms | 1.19x | 1.04x | 1.15x | 1.03x | 0.43x |
| `varint_codec` | `optimized` | 824.01 us | 825.78 us | 833.29 us | 713.21 us | 824.70 us | 4.690 ms | 1.00x | 1.00x | 0.99x | 1.16x | 0.18x |
| `utf8_count` | `idiomatic` | 155.88 us | 184.96 us | 175.16 us | 125.96 us | 149.00 us | 941.96 us | 0.96x | 0.81x | 0.85x | 1.18x | 0.16x |
| `utf8_count` | `optimized` | 22.45 us | 23.35 us | 22.32 us | 50.19 us | 24.27 us | 941.39 us | 1.08x | 1.04x | 1.09x | 0.48x | 0.03x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 276.53 us | 379.70 us | 304.46 us | 226.12 us | 51.29 us | 1.616 ms | 0.19x | 0.14x | 0.17x | 0.23x | 0.03x |
| `knapsack_dp` | `optimized` | 39.97 us | 42.74 us | 39.81 us | 147.65 us | 42.78 us | 1.167 ms | 1.07x | 1.00x | 1.07x | 0.29x | 0.04x |
| `edit_distance` | `idiomatic` | 538.05 us | 529.24 us | 505.87 us | 263.22 us | 279.38 us | 1.826 ms | 0.52x | 0.53x | 0.55x | 1.06x | 0.15x |
| `edit_distance` | `optimized` | 11.75 us | 11.45 us | 11.92 us | 11.91 us | 12.92 us | 36.90 us | 1.10x | 1.13x | 1.08x | 1.08x | 0.35x |
| `nqueens_bt` | `idiomatic` | 26.443 ms | 27.032 ms | 26.977 ms | 26.248 ms | 28.842 ms | 64.038 ms | 1.09x | 1.07x | 1.07x | 1.10x | 0.45x |
| `nqueens_bt` | `optimized` | 1.670 ms | 1.674 ms | 1.852 ms | 1.616 ms | 1.952 ms | 5.708 ms | 1.17x | 1.17x | 1.05x | 1.21x | 0.34x |
| `astar_grid` | `idiomatic` | 1.447 ms | 1.034 ms | 1.603 ms | 1.342 ms | 1.447 ms | 6.111 ms | 1.00x | 1.40x | 0.90x | 1.08x | 0.24x |
| `astar_grid` | `optimized` | 868.14 us | 846.54 us | 818.04 us | 888.54 us | 968.90 us | 5.038 ms | 1.12x | 1.14x | 1.18x | 1.09x | 0.19x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.298 ms | 2.411 ms | 2.237 ms | 2.258 ms | 2.573 ms | 5.019 ms | 1.12x | 1.07x | 1.15x | 1.14x | 0.51x |
| `huffman_codec` | `optimized` | 378.79 us | 416.35 us | 400.35 us | 435.30 us | 372.62 us | 1.812 ms | 0.98x | 0.89x | 0.93x | 0.86x | 0.21x |
| `hex_codec` | `idiomatic` | 3.218 ms | 3.670 ms | 3.313 ms | 3.219 ms | 3.310 ms | 9.870 ms | 1.03x | 0.90x | 1.00x | 1.03x | 0.34x |
| `hex_codec` | `optimized` | 386.73 us | 403.03 us | 446.31 us | 424.08 us | 174.48 us | 3.923 ms | 0.45x | 0.43x | 0.39x | 0.41x | 0.04x |
| `glob_match` | `idiomatic` | 79.484 ms | 79.138 ms | 65.001 ms | 83.466 ms | 37.457 ms | 288.966 ms | 0.47x | 0.47x | 0.58x | 0.45x | 0.13x |
| `glob_match` | `optimized` | 1.460 ms | 1.188 ms | 1.337 ms | 1.234 ms | 1.409 ms | 6.161 ms | 0.97x | 1.19x | 1.05x | 1.14x | 0.23x |
| `ip_cidr_match` | `idiomatic` | 2.991 ms | 3.301 ms | 3.290 ms | 4.791 ms | 5.163 ms | 9.954 ms | 1.73x | 1.56x | 1.57x | 1.08x | 0.52x |
| `ip_cidr_match` | `optimized` | 80.06 us | 109.21 us | 87.78 us | 104.00 us | 82.84 us | 624.43 us | 1.03x | 0.76x | 0.94x | 0.80x | 0.13x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.294 ms | 1.424 ms | 3.260 ms | 1.665 ms | 1.521 ms | 7.688 ms | 0.46x | 1.07x | 0.47x | 0.91x | 0.20x |
| `convex_hull` | `optimized` | 205.73 us | 203.71 us | 233.86 us | 223.59 us | 51.27 us | 718.12 us | 0.25x | 0.25x | 0.22x | 0.23x | 0.07x |
| `aabb_broadphase` | `idiomatic` | 1.516 ms | 2.184 ms | 1.775 ms | 1.824 ms | 278.25 us | 5.112 ms | 0.18x | 0.13x | 0.16x | 0.15x | 0.05x |
| `aabb_broadphase` | `optimized` | 16.76 us | 18.98 us | 19.32 us | 20.10 us | 18.90 us | 72.05 us | 1.13x | 1.00x | 0.98x | 0.94x | 0.26x |
| `kdtree_nn` | `idiomatic` | 29.163 ms | 33.231 ms | 28.733 ms | 27.392 ms | 37.314 ms | 96.609 ms | 1.28x | 1.12x | 1.30x | 1.36x | 0.39x |
| `kdtree_nn` | `optimized` | 1.486 ms | 1.424 ms | 1.515 ms | 1.428 ms | 1.420 ms | 5.857 ms | 0.96x | 1.00x | 0.94x | 0.99x | 0.24x |
| `triangle_raster` | `idiomatic` | 980.34 us | 1.585 ms | 1.671 ms | 1.553 ms | 3.280 ms | 14.275 ms | 3.35x | 2.07x | 1.96x | 2.11x | 0.23x |
| `triangle_raster` | `optimized` | 317.10 us | 311.91 us | 307.11 us | 841.48 us | 340.83 us | 6.621 ms | 1.07x | 1.09x | 1.11x | 0.41x | 0.05x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 988.14 us | 1.044 ms | 988.38 us | 1.061 ms | 1.111 ms | 6.513 ms | 1.12x | 1.06x | 1.12x | 1.05x | 0.17x |
| `bigint_mul` | `optimized` | 348.84 us | 344.22 us | 309.46 us | 507.62 us | 304.64 us | 2.790 ms | 0.87x | 0.89x | 0.98x | 0.60x | 0.11x |
| `game_of_life` | `idiomatic` | 13.126 ms | 25.673 ms | 17.330 ms | 13.060 ms | 14.306 ms | 58.450 ms | 1.09x | 0.56x | 0.83x | 1.10x | 0.24x |
| `game_of_life` | `optimized` | 96.81 us | 91.88 us | 92.91 us | 430.93 us | 54.30 us | 2.480 ms | 0.56x | 0.59x | 0.58x | 0.13x | 0.02x |
| `sparse_spmv` | `idiomatic` | 1.612 ms | 2.766 ms | 1.859 ms | 3.536 ms | 2.677 ms | 13.705 ms | 1.66x | 0.97x | 1.44x | 0.76x | 0.20x |
| `sparse_spmv` | `optimized` | 536.35 us | 542.36 us | 536.49 us | 1.189 ms | 565.29 us | 8.648 ms | 1.05x | 1.04x | 1.05x | 0.48x | 0.07x |
| `bloom_filter` | `idiomatic` | 1.247 ms | 1.196 ms | 1.181 ms | 1.298 ms | 649.96 us | 3.531 ms | 0.52x | 0.54x | 0.55x | 0.50x | 0.18x |
| `bloom_filter` | `optimized` | 565.79 us | 548.99 us | 660.65 us | 704.07 us | 624.46 us | 2.600 ms | 1.10x | 1.14x | 0.95x | 0.89x | 0.24x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew, dew_cc).
