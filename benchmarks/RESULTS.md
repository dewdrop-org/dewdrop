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
| Clang C | 99 | 0.8839× | 40 |
| Rust | 99 | 0.8471× | 42 |
| Zig | 99 | 0.7995× | 49 |
| Upstream Goose | 99 | 0.6840× | 62 |
| Dewdrop C (`dew cc`) | 99 | 0.3184× | 97 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 99 | 1.00x | 1.04x | 1.11x | 1.29x | 0.88x | 2.78x |
| Idiomatic / Stdlib | 51 | 1.00x | 1.06x | 1.20x | 1.08x | 0.82x | 2.12x |
| Best-Case Optimized | 48 | 1.00x | 1.03x | 1.02x | 1.56x | 0.96x | 3.71x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.03x | 1.80x | 0.69x | 3.94x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.00x | 1.11x | 1.37x | 1.05x | 4.59x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 0.96x | 1.12x | 1.09x | 2.72x |
| Sorting & Substring Search | 8 | 1.00x | 0.76x | 1.02x | 1.16x | 0.62x | 2.30x |
| Graph Algorithms | 6 | 1.00x | 0.91x | 1.21x | 1.18x | 1.09x | 2.22x |
| Standard Library & Data Structures | 9 | 1.00x | 1.07x | 1.34x | 1.14x | 1.00x | 1.88x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.15x | 1.53x | 1.53x | 0.84x | 5.15x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.03x | 1.46x | 1.03x | 3.80x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.96x | 1.02x | 1.05x | 0.79x | 1.85x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.16x | 1.02x | 1.11x | 0.90x | 2.03x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.03x | 1.13x | 1.15x | 0.77x | 2.16x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.05x | 1.61x | 0.94x | 2.55x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 363 ms / 41.2 KiB | 1917 ms / 1998.6 KiB | 686 ms / 1219.1 KiB | 496 ms / 111.6 KiB | 25 ms / 222.3 KiB | 37 ms / 119.6 KiB |
| `02_int_crypto` | 425 ms / 33.3 KiB | 1835 ms / 1971.8 KiB | 647 ms / 1191.0 KiB | 475 ms / 99.4 KiB | 18 ms / 206.3 KiB | 30 ms / 124.1 KiB |
| `03_parsing_codecs` | 375 ms / 33.7 KiB | 1894 ms / 1990.6 KiB | 1249 ms / 1425.0 KiB | 573 ms / 99.6 KiB | 22 ms / 226.3 KiB | 24 ms / 119.9 KiB |
| `04_sorting_search` | 337 ms / 29.6 KiB | 1823 ms / 1983.3 KiB | 836 ms / 1215.0 KiB | 449 ms / 91.9 KiB | 88 ms / 462.0 KiB | 21 ms / 111.9 KiB |
| `05_graphs` | 190 ms / 33.3 KiB | 1707 ms / 1969.3 KiB | 694 ms / 1231.2 KiB | 545 ms / 95.1 KiB | 25 ms / 274.3 KiB | 23 ms / 115.9 KiB |
| `06_stdlib_collections` | 391 ms / 33.7 KiB | 2020 ms / 2002.1 KiB | 911 ms / 1268.0 KiB | 586 ms / 103.6 KiB | 20 ms / 230.3 KiB | 27 ms / 128.0 KiB |
| `07_numerical_linalg` | 347 ms / 33.7 KiB | 1800 ms / 1977.1 KiB | 596 ms / 1168.7 KiB | 365 ms / 95.5 KiB | 20 ms / 206.3 KiB | 23 ms / 115.9 KiB |
| `08_codecs_hashing` | 300 ms / 25.2 KiB | 1750 ms / 1972.7 KiB | 524 ms / 1136.3 KiB | 340 ms / 87.2 KiB | 12 ms / 186.3 KiB | 21 ms / 111.7 KiB |
| `09_dp_search` | 326 ms / 33.6 KiB | 1742 ms / 1978.0 KiB | 593 ms / 1157.4 KiB | 372 ms / 91.3 KiB | 14 ms / 194.3 KiB | 22 ms / 111.9 KiB |
| `10_text_encoding` | 255 ms / 38.4 KiB | 1831 ms / 1983.9 KiB | 744 ms / 1194.3 KiB | 572 ms / 108.0 KiB | 14 ms / 218.3 KiB | 25 ms / 116.2 KiB |
| `11_geometry_spatial` | 360 ms / 38.2 KiB | 1829 ms / 1987.2 KiB | 9055 ms / 4138.5 KiB | 617 ms / 103.5 KiB | 28 ms / 302.3 KiB | 25 ms / 115.7 KiB |
| `12_math_sim` | 429 ms / 38.0 KiB | 1838 ms / 1980.7 KiB | 682 ms / 1187.2 KiB | 379 ms / 99.3 KiB | 14 ms / 202.3 KiB | 26 ms / 115.9 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.534 ms | 1.893 ms | 1.377 ms | 2.333 ms | 2.499 ms | 4.966 ms | 1.63x | 1.32x | 1.81x | 1.07x | 0.50x |
| `nbody` | `optimized` | 998.98 us | 1.008 ms | 1.031 ms | 2.186 ms | 1.049 ms | 4.953 ms | 1.05x | 1.04x | 1.02x | 0.48x | 0.21x |
| `mandelbrot` | `idiomatic` | 7.767 ms | 9.139 ms | 9.099 ms | 8.646 ms | 2.102 ms | 7.998 ms | 0.27x | 0.23x | 0.23x | 0.24x | 0.26x |
| `mandelbrot` | `optimized` | 291.82 us | 317.31 us | 345.74 us | 933.22 us | 307.00 us | 757.56 us | 1.05x | 0.97x | 0.89x | 0.33x | 0.41x |
| `matmul` | `idiomatic` | 1.455 ms | 1.435 ms | 1.451 ms | 1.512 ms | 189.03 us | 1.844 ms | 0.13x | 0.13x | 0.13x | 0.13x | 0.10x |
| `matmul` | `optimized` | 66.55 us | 72.03 us | 68.79 us | 264.87 us | 66.52 us | 1.850 ms | 1.00x | 0.92x | 0.97x | 0.25x | 0.04x |
| `spectral_norm` | `idiomatic` | 6.010 ms | 6.106 ms | 6.189 ms | 6.455 ms | 2.173 ms | 8.243 ms | 0.36x | 0.36x | 0.35x | 0.34x | 0.26x |
| `spectral_norm` | `optimized` | 1.469 ms | 1.471 ms | 1.469 ms | 3.154 ms | 1.494 ms | 8.329 ms | 1.02x | 1.02x | 1.02x | 0.47x | 0.18x |
| `raytrace_spheres` | `idiomatic` | 461.69 us | 503.27 us | 510.41 us | 608.00 us | 524.74 us | 2.197 ms | 1.14x | 1.04x | 1.03x | 0.86x | 0.24x |
| `raytrace_spheres` | `optimized` | 136.81 us | 125.57 us | 123.02 us | 331.36 us | 134.22 us | 2.182 ms | 0.98x | 1.07x | 1.09x | 0.41x | 0.06x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 676.64 us | 731.48 us | 1.539 ms | 1.028 ms | 576.35 us | 1.864 ms | 0.85x | 0.79x | 0.37x | 0.56x | 0.31x |
| `sieve` | `optimized` | 134.09 us | 131.28 us | 132.95 us | 257.82 us | 146.86 us | 724.94 us | 1.10x | 1.12x | 1.10x | 0.57x | 0.20x |
| `sha256` | `idiomatic` | 696.67 us | 697.02 us | 677.21 us | 648.17 us | 725.64 us | 1.425 ms | 1.04x | 1.04x | 1.07x | 1.12x | 0.51x |
| `sha256` | `optimized` | 610.28 us | 622.60 us | 582.94 us | 626.60 us | 633.97 us | 1.570 ms | 1.04x | 1.02x | 1.09x | 1.01x | 0.40x |
| `chacha20` | `idiomatic` | 1.206 ms | 1.181 ms | 1.148 ms | 1.491 ms | 1.528 ms | 9.976 ms | 1.27x | 1.29x | 1.33x | 1.02x | 0.15x |
| `chacha20` | `optimized` | 244.60 us | 244.39 us | 242.74 us | 524.54 us | 264.80 us | 9.989 ms | 1.08x | 1.08x | 1.09x | 0.50x | 0.03x |
| `fft` | `idiomatic` | 125.06 us | 128.17 us | 133.57 us | 122.25 us | 128.05 us | 267.44 us | 1.02x | 1.00x | 0.96x | 1.05x | 0.48x |
| `fft` | `optimized` | 53.46 us | 50.10 us | 59.45 us | 89.33 us | 57.32 us | 187.55 us | 1.07x | 1.14x | 0.96x | 0.64x | 0.31x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 113.91 us | 58.49 us | 65.79 us | 63.65 us | 105.18 us | 176.37 us | 0.92x | 1.80x | 1.60x | 1.65x | 0.60x |
| `json_parse` | `optimized` | 53.01 us | 51.31 us | 49.58 us | 58.77 us | 57.96 us | 176.13 us | 1.09x | 1.13x | 1.17x | 0.99x | 0.33x |
| `csv_parse` | `idiomatic` | 430.28 us | 584.58 us | 433.21 us | 384.37 us | 358.66 us | 1.102 ms | 0.83x | 0.61x | 0.83x | 0.93x | 0.33x |
| `csv_parse` | `optimized` | 211.98 us | 207.19 us | 257.33 us | 369.38 us | 244.05 us | 1.101 ms | 1.15x | 1.18x | 0.95x | 0.66x | 0.22x |
| `base64` | `idiomatic` | 214.11 us | 267.69 us | 209.40 us | 242.30 us | 275.26 us | 432.91 us | 1.29x | 1.03x | 1.31x | 1.14x | 0.64x |
| `base64` | `optimized` | 191.79 us | 194.37 us | 186.52 us | 177.53 us | 126.81 us | 504.27 us | 0.66x | 0.65x | 0.68x | 0.71x | 0.25x |
| `lz_compress` | `idiomatic` | 184.59 us | 246.99 us | 188.41 us | 258.40 us | 260.63 us | 384.91 us | 1.41x | 1.06x | 1.38x | 1.01x | 0.68x |
| `lz_compress` | `optimized` | 164.57 us | 162.07 us | 159.21 us | 208.86 us | 184.06 us | 554.28 us | 1.12x | 1.14x | 1.16x | 0.88x | 0.33x |
| `expr_eval` | `idiomatic` | 250.06 us | 254.88 us | 234.71 us | 325.64 us | 351.46 us | 1.055 ms | 1.41x | 1.38x | 1.50x | 1.08x | 0.33x |
| `expr_eval` | `optimized` | 192.29 us | 242.58 us | 209.53 us | 246.40 us | 238.30 us | 398.48 us | 1.24x | 0.98x | 1.14x | 0.97x | 0.60x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.716 ms | 926.98 us | 3.780 ms | 1.317 ms | 942.18 us | 4.440 ms | 0.25x | 1.02x | 0.25x | 0.72x | 0.21x |
| `sort_u64` | `optimized` | 457.65 us | 479.69 us | 461.52 us | 547.58 us | 377.72 us | 758.62 us | 0.83x | 0.79x | 0.82x | 0.69x | 0.50x |
| `sort_u32` | `idiomatic` | 3.656 ms | 916.55 us | 3.429 ms | 1.300 ms | 924.39 us | 4.425 ms | 0.25x | 1.01x | 0.27x | 0.71x | 0.21x |
| `sort_u32` | `optimized` | 293.60 us | 300.30 us | 300.94 us | 358.46 us | 317.40 us | 592.58 us | 1.08x | 1.06x | 1.05x | 0.89x | 0.54x |
| `binary_search` | `idiomatic` | 5.936 ms | 6.209 ms | 6.344 ms | 6.315 ms | 6.439 ms | 6.907 ms | 1.08x | 1.04x | 1.02x | 1.02x | 0.93x |
| `binary_search` | `optimized` | 1.594 ms | 1.772 ms | 1.765 ms | 1.971 ms | 1.873 ms | 2.080 ms | 1.17x | 1.06x | 1.06x | 0.95x | 0.90x |
| `string_search` | `idiomatic` | 2.652 ms | 3.818 ms | 2.580 ms | 3.914 ms | 1.341 ms | 8.401 ms | 0.51x | 0.35x | 0.52x | 0.34x | 0.16x |
| `string_search` | `optimized` | 247.79 us | 246.12 us | 252.56 us | 2.209 ms | 138.63 us | 8.413 ms | 0.56x | 0.56x | 0.55x | 0.06x | 0.02x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 478.74 us | 679.45 us | 828.67 us | 820.17 us | 891.68 us | 795.30 us | 1.86x | 1.31x | 1.08x | 1.09x | 1.12x |
| `dijkstra` | `optimized` | 358.30 us | 354.50 us | 354.96 us | 383.89 us | 362.51 us | 845.95 us | 1.01x | 1.02x | 1.02x | 0.94x | 0.43x |
| `kruskal_mst` | `idiomatic` | 2.324 ms | 673.28 us | 2.342 ms | 921.20 us | 710.77 us | 2.900 ms | 0.31x | 1.06x | 0.30x | 0.77x | 0.25x |
| `kruskal_mst` | `optimized` | 197.68 us | 193.28 us | 197.95 us | 214.50 us | 223.62 us | 391.59 us | 1.13x | 1.16x | 1.13x | 1.04x | 0.57x |
| `graph_scc_bfs` | `idiomatic` | 252.02 us | 349.44 us | 466.83 us | 387.32 us | 602.58 us | 726.34 us | 2.39x | 1.72x | 1.29x | 1.56x | 0.83x |
| `graph_scc_bfs` | `optimized` | 104.89 us | 105.04 us | 101.67 us | 235.82 us | 114.19 us | 452.40 us | 1.09x | 1.09x | 1.12x | 0.48x | 0.25x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.182 ms | 1.786 ms | 4.347 ms | 2.205 ms | 2.592 ms | 3.598 ms | 0.81x | 1.45x | 0.60x | 1.18x | 0.72x |
| `hashmap_u64` | `optimized` | 988.55 us | 1.061 ms | 985.01 us | 1.081 ms | 1.076 ms | 1.349 ms | 1.09x | 1.01x | 1.09x | 1.00x | 0.80x |
| `hashmap_str` | `idiomatic` | 361.37 us | 1.643 ms | 316.69 us | 285.32 us | 457.76 us | 1.313 ms | 1.27x | 0.28x | 1.45x | 1.60x | 0.35x |
| `hashmap_str` | `optimized` | 163.73 us | 153.32 us | 144.77 us | 236.20 us | 170.37 us | 654.66 us | 1.04x | 1.11x | 1.18x | 0.72x | 0.26x |
| `btree_ordered` | `stdlib` | 4.081 ms | 3.479 ms | 4.247 ms | 4.004 ms | 3.599 ms | 6.759 ms | 0.88x | 1.03x | 0.85x | 0.90x | 0.53x |
| `bitset_ops` | `idiomatic` | 720.69 us | 734.12 us | 2.085 ms | 2.875 ms | 535.04 us | 3.827 ms | 0.74x | 0.73x | 0.26x | 0.19x | 0.14x |
| `bitset_ops` | `optimized` | 550.33 us | 538.60 us | 550.17 us | 459.39 us | 452.88 us | 631.97 us | 0.82x | 0.84x | 0.82x | 0.99x | 0.72x |
| `lru_cache` | `stdlib` | 595.39 us | 659.30 us | 2.577 ms | 885.14 us | 1.360 ms | 1.051 ms | 2.28x | 2.06x | 0.53x | 1.54x | 1.29x |
| `fenwick_tree` | `stdlib` | 3.561 ms | 2.656 ms | 3.589 ms | 2.856 ms | 2.536 ms | 2.589 ms | 0.71x | 0.95x | 0.71x | 0.89x | 0.98x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.16 us | 353.08 us | 230.96 us | 206.74 us | 130.48 us | 845.18 us | 1.23x | 0.37x | 0.56x | 0.63x | 0.15x |
| `lu_solve` | `optimized` | 85.35 us | 79.09 us | 69.52 us | 185.63 us | 74.87 us | 405.91 us | 0.88x | 0.95x | 1.08x | 0.40x | 0.18x |
| `conv2d_blur` | `idiomatic` | 254.27 us | 259.42 us | 830.66 us | 549.57 us | 175.16 us | 3.039 ms | 0.69x | 0.68x | 0.21x | 0.32x | 0.06x |
| `conv2d_blur` | `optimized` | 110.54 us | 110.09 us | 107.84 us | 183.04 us | 107.19 us | 1.566 ms | 0.97x | 0.97x | 0.99x | 0.59x | 0.07x |
| `prefix_hist` | `idiomatic` | 121.83 us | 136.79 us | 687.66 us | 135.43 us | 99.99 us | 862.34 us | 0.82x | 0.73x | 0.15x | 0.74x | 0.12x |
| `prefix_hist` | `optimized` | 94.08 us | 95.18 us | 102.62 us | 88.23 us | 155.02 us | 254.40 us | 1.65x | 1.63x | 1.51x | 1.76x | 0.61x |
| `monte_carlo_pi` | `idiomatic` | 3.681 ms | 3.066 ms | 3.108 ms | 3.807 ms | 1.188 ms | 4.383 ms | 0.32x | 0.39x | 0.38x | 0.31x | 0.27x |
| `monte_carlo_pi` | `optimized` | 1.298 ms | 1.306 ms | 1.297 ms | 2.357 ms | 1.019 ms | 4.387 ms | 0.79x | 0.78x | 0.79x | 0.43x | 0.23x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.698 ms | 1.695 ms | 1.696 ms | 1.723 ms | 1.727 ms | 1.926 ms | 1.02x | 1.02x | 1.02x | 1.00x | 0.90x |
| `crc32` | `optimized` | 310.42 us | 478.10 us | 302.88 us | 286.40 us | 319.14 us | 1.392 ms | 1.03x | 0.67x | 1.05x | 1.11x | 0.23x |
| `xxhash64` | `idiomatic` | 55.03 us | 227.90 us | 54.90 us | 192.60 us | 55.13 us | 291.95 us | 1.00x | 0.24x | 1.00x | 0.29x | 0.19x |
| `xxhash64` | `optimized` | 55.08 us | 55.08 us | 54.94 us | 188.34 us | 55.21 us | 649.32 us | 1.00x | 1.00x | 1.00x | 0.29x | 0.09x |
| `varint_codec` | `idiomatic` | 1.055 ms | 1.184 ms | 1.093 ms | 1.248 ms | 1.254 ms | 1.283 ms | 1.19x | 1.06x | 1.15x | 1.00x | 0.98x |
| `varint_codec` | `optimized` | 823.92 us | 835.12 us | 874.49 us | 720.50 us | 841.51 us | 3.348 ms | 1.02x | 1.01x | 0.96x | 1.17x | 0.25x |
| `utf8_count` | `idiomatic` | 155.83 us | 181.01 us | 183.40 us | 126.75 us | 150.22 us | 315.64 us | 0.96x | 0.83x | 0.82x | 1.19x | 0.48x |
| `utf8_count` | `optimized` | 22.70 us | 21.75 us | 22.85 us | 48.98 us | 24.21 us | 309.21 us | 1.07x | 1.11x | 1.06x | 0.49x | 0.08x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 279.04 us | 294.56 us | 307.33 us | 227.35 us | 51.33 us | 504.07 us | 0.18x | 0.17x | 0.17x | 0.23x | 0.10x |
| `knapsack_dp` | `optimized` | 40.49 us | 40.26 us | 40.52 us | 149.97 us | 43.07 us | 383.50 us | 1.06x | 1.07x | 1.06x | 0.29x | 0.11x |
| `edit_distance` | `idiomatic` | 545.45 us | 532.57 us | 507.15 us | 280.03 us | 282.57 us | 525.26 us | 0.52x | 0.53x | 0.56x | 1.01x | 0.54x |
| `edit_distance` | `optimized` | 11.83 us | 11.51 us | 11.94 us | 11.88 us | 12.97 us | 13.02 us | 1.10x | 1.13x | 1.09x | 1.09x | 1.00x |
| `nqueens_bt` | `idiomatic` | 25.908 ms | 28.212 ms | 27.061 ms | 26.363 ms | 28.972 ms | 40.304 ms | 1.12x | 1.03x | 1.07x | 1.10x | 0.72x |
| `nqueens_bt` | `optimized` | 1.721 ms | 1.699 ms | 1.876 ms | 1.632 ms | 1.959 ms | 2.613 ms | 1.14x | 1.15x | 1.04x | 1.20x | 0.75x |
| `astar_grid` | `idiomatic` | 1.459 ms | 1.044 ms | 1.612 ms | 1.362 ms | 1.455 ms | 2.360 ms | 1.00x | 1.39x | 0.90x | 1.07x | 0.62x |
| `astar_grid` | `optimized` | 878.93 us | 835.45 us | 821.16 us | 902.25 us | 971.48 us | 1.752 ms | 1.11x | 1.16x | 1.18x | 1.08x | 0.55x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.322 ms | 2.406 ms | 2.250 ms | 2.267 ms | 2.637 ms | 2.812 ms | 1.14x | 1.10x | 1.17x | 1.16x | 0.94x |
| `huffman_codec` | `optimized` | 374.21 us | 419.07 us | 401.28 us | 442.74 us | 374.86 us | 753.64 us | 1.00x | 0.89x | 0.93x | 0.85x | 0.50x |
| `hex_codec` | `idiomatic` | 3.142 ms | 3.798 ms | 3.428 ms | 3.235 ms | 3.340 ms | 7.026 ms | 1.06x | 0.88x | 0.97x | 1.03x | 0.48x |
| `hex_codec` | `optimized` | 389.33 us | 406.29 us | 448.32 us | 426.80 us | 175.80 us | 3.010 ms | 0.45x | 0.43x | 0.39x | 0.41x | 0.06x |
| `glob_match` | `idiomatic` | 84.609 ms | 90.951 ms | 65.150 ms | 83.902 ms | 37.618 ms | 99.659 ms | 0.44x | 0.41x | 0.58x | 0.45x | 0.38x |
| `glob_match` | `optimized` | 1.466 ms | 1.250 ms | 1.342 ms | 1.259 ms | 1.392 ms | 2.879 ms | 0.95x | 1.11x | 1.04x | 1.11x | 0.48x |
| `ip_cidr_match` | `idiomatic` | 2.997 ms | 3.400 ms | 3.297 ms | 4.814 ms | 5.178 ms | 5.297 ms | 1.73x | 1.52x | 1.57x | 1.08x | 0.98x |
| `ip_cidr_match` | `optimized` | 79.91 us | 173.88 us | 93.73 us | 106.43 us | 83.43 us | 132.04 us | 1.04x | 0.48x | 0.89x | 0.78x | 0.63x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.304 ms | 1.440 ms | 3.265 ms | 1.672 ms | 1.516 ms | 3.930 ms | 0.46x | 1.05x | 0.46x | 0.91x | 0.39x |
| `convex_hull` | `optimized` | 205.89 us | 202.02 us | 234.31 us | 224.21 us | 53.31 us | 319.04 us | 0.26x | 0.26x | 0.23x | 0.24x | 0.17x |
| `aabb_broadphase` | `idiomatic` | 1.525 ms | 2.126 ms | 1.756 ms | 1.819 ms | 291.39 us | 4.296 ms | 0.19x | 0.14x | 0.17x | 0.16x | 0.07x |
| `aabb_broadphase` | `optimized` | 16.83 us | 21.11 us | 20.08 us | 19.79 us | 18.19 us | 33.23 us | 1.08x | 0.86x | 0.91x | 0.92x | 0.55x |
| `kdtree_nn` | `idiomatic` | 29.438 ms | 32.928 ms | 28.718 ms | 27.480 ms | 39.394 ms | 41.019 ms | 1.34x | 1.20x | 1.37x | 1.43x | 0.96x |
| `kdtree_nn` | `optimized` | 1.487 ms | 1.386 ms | 1.516 ms | 1.431 ms | 1.480 ms | 1.932 ms | 1.00x | 1.07x | 0.98x | 1.03x | 0.77x |
| `triangle_raster` | `idiomatic` | 978.59 us | 1.594 ms | 1.673 ms | 1.570 ms | 3.314 ms | 4.545 ms | 3.39x | 2.08x | 1.98x | 2.11x | 0.73x |
| `triangle_raster` | `optimized` | 317.05 us | 316.68 us | 309.88 us | 845.92 us | 346.28 us | 1.752 ms | 1.09x | 1.09x | 1.12x | 0.41x | 0.20x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Dew C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 990.28 us | 1.054 ms | 991.41 us | 1.064 ms | 1.095 ms | 2.301 ms | 1.11x | 1.04x | 1.10x | 1.03x | 0.48x |
| `bigint_mul` | `optimized` | 349.54 us | 346.07 us | 310.22 us | 509.59 us | 300.27 us | 1.139 ms | 0.86x | 0.87x | 0.97x | 0.59x | 0.26x |
| `game_of_life` | `idiomatic` | 13.161 ms | 25.399 ms | 17.392 ms | 13.066 ms | 14.325 ms | 28.314 ms | 1.09x | 0.56x | 0.82x | 1.10x | 0.51x |
| `game_of_life` | `optimized` | 97.19 us | 92.11 us | 93.32 us | 431.66 us | 54.36 us | 375.65 us | 0.56x | 0.59x | 0.58x | 0.13x | 0.14x |
| `sparse_spmv` | `idiomatic` | 1.642 ms | 2.750 ms | 1.875 ms | 3.541 ms | 2.685 ms | 4.919 ms | 1.64x | 0.98x | 1.43x | 0.76x | 0.55x |
| `sparse_spmv` | `optimized` | 540.36 us | 541.34 us | 539.71 us | 1.190 ms | 569.15 us | 2.088 ms | 1.05x | 1.05x | 1.05x | 0.48x | 0.27x |
| `bloom_filter` | `idiomatic` | 1.220 ms | 1.245 ms | 1.184 ms | 1.302 ms | 655.64 us | 1.747 ms | 0.54x | 0.53x | 0.55x | 0.50x | 0.38x |
| `bloom_filter` | `optimized` | 552.73 us | 551.50 us | 662.47 us | 707.91 us | 626.98 us | 951.77 us | 1.13x | 1.14x | 0.95x | 0.89x | 0.66x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, dew, dew_cc).
