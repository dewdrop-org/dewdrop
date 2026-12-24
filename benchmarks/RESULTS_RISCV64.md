# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, ultra, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `sifive,u74-mc (1500000 kHz)`
- **C**: `clang version 22.1.8` (`zig cc -target riscv64-linux-musl -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`--target riscv64gc-unknown-linux-musl -C opt-level=3 -C lto=fat -C codegen-units=1 -C target-feature=+crt-static`)
- **Zig**: `0.17.1` (`zig build-exe -target riscv64-linux-musl -OReleaseFast`)
- **Goose**: `goose v2026.6 (runtime 7dae532b125a)` (`goose build -O2` via `zig cc -target riscv64-linux-musl`, upstream release)
- **UltraLang**: `ultralang v0.83.0` (`ultrac build --native --target linux-riscv64`, static zero-libc RV64)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=riscv64 --os=linux` (RV64GC, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=riscv64 --os=linux` (direct-to-SSA C99 + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 3. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 0.9090× | 66 |
| Rust | 131 | 0.8414× | 69 |
| Zig | 131 | 0.8778× | 64 |
| Upstream Goose | 131 | 0.6475× | 102 |
| UltraLang | 131 | 0.1093× | 131 |
| Dewdrop C (`dew cc`) | 131 | 0.8395× | 78 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.08x | 1.04x | 1.40x | — | — | 8.32x | 0.91x | 1.08x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.08x | 1.07x | 1.69x | — | — | 8.28x | 1.11x | 1.10x |
| Best-Case Optimized | 64 | 1.00x | 1.09x | 1.01x | 1.15x | — | — | 8.36x | 0.74x | 1.07x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 0.82x | 1.14x | — | — | 113.11x | 0.66x | 1.12x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.08x | 1.43x | — | — | 16.20x | 0.74x | 1.07x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.07x | 1.13x | 1.10x | — | — | 6.21x | 0.98x | 1.11x |
| Sorting & Substring Search | 8 | 1.00x | 1.01x | 1.41x | 1.93x | — | — | 2.64x | 0.74x | 1.27x |
| Graph Algorithms | 6 | 1.00x | 1.04x | 1.15x | 2.43x | — | — | 3.52x | 1.01x | 1.04x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.05x | 1.88x | — | — | 2.53x | 0.72x | 1.09x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 0.81x | 0.46x | — | — | 11.80x | 0.70x | 0.95x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.26x | — | — | 6.66x | 1.01x | 0.98x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.99x | 0.87x | 0.48x | — | — | 4.26x | 0.84x | 1.07x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.45x | — | — | 4.67x | 0.75x | 1.00x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.30x | 1.99x | — | — | 5.85x | 0.86x | 1.06x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.19x | 0.99x | 2.77x | — | — | 16.15x | 0.93x | 1.27x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 0.96x | 0.93x | 1.97x | — | — | 3.75x | 1.21x | 0.98x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.02x | 0.89x | 2.17x | — | — | 33.89x | 1.39x | 1.20x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 0.84x | 1.15x | 1.12x | — | — | 6.57x | 1.30x | 0.99x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.27x | 1.12x | 1.66x | — | — | 8.33x | 1.22x | 1.15x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 137 ms / 1672.5 KiB | 2197 ms / 2767.7 KiB | 752 ms / 1493.4 KiB | 546 ms / 2488.3 KiB | — | — | 15 ms / 134.5 KiB | 48 ms / 258.0 KiB | 40 ms / 131.3 KiB |
| `02_int_crypto` | 221 ms / 1721.6 KiB | 1931 ms / 2762.2 KiB | 868 ms / 1516.6 KiB | 639 ms / 2499.6 KiB | — | — | 14 ms / 175.5 KiB | 18 ms / 222.0 KiB | 37 ms / 135.7 KiB |
| `03_parsing_codecs` | 197 ms / 1692.3 KiB | 2173 ms / 2785.6 KiB | 1681 ms / 1881.9 KiB | 487 ms / 2476.8 KiB | — | — | 6 ms / 99.5 KiB | 22 ms / 254.0 KiB | 30 ms / 131.5 KiB |
| `04_sorting_search` | 146 ms / 1669.5 KiB | 2126 ms / 2779.8 KiB | 1021 ms / 1512.1 KiB | 566 ms / 2511.5 KiB | — | — | 4 ms / 63.1 KiB | 105 ms / 473.1 KiB | 28 ms / 127.5 KiB |
| `05_graphs` | 28 ms / 1673.6 KiB | 1956 ms / 2765.7 KiB | 763 ms / 1487.5 KiB | 607 ms / 2483.6 KiB | — | — | 4 ms / 53.6 KiB | 30 ms / 290.0 KiB | 27 ms / 127.5 KiB |
| `06_stdlib_collections` | 215 ms / 1696.3 KiB | 2372 ms / 2803.0 KiB | 1092 ms / 1573.3 KiB | 694 ms / 2509.8 KiB | — | — | 6 ms / 76.7 KiB | 21 ms / 286.0 KiB | 34 ms / 139.6 KiB |
| `07_numerical_linalg` | 136 ms / 1665.4 KiB | 1985 ms / 2757.4 KiB | 580 ms / 1386.1 KiB | 564 ms / 2470.1 KiB | — | — | 11 ms / 95.6 KiB | 12 ms / 218.0 KiB | 25 ms / 123.5 KiB |
| `08_codecs_hashing` | 145 ms / 1672.5 KiB | 2041 ms / 2775.4 KiB | 560 ms / 1372.1 KiB | 534 ms / 2473.0 KiB | — | — | 4 ms / 58.2 KiB | 13 ms / 214.0 KiB | 25 ms / 127.4 KiB |
| `09_dp_search` | 141 ms / 1680.6 KiB | 2100 ms / 2763.5 KiB | 646 ms / 1404.1 KiB | 590 ms / 2492.1 KiB | — | — | 4 ms / 54.4 KiB | 14 ms / 218.0 KiB | 25 ms / 127.5 KiB |
| `10_text_encoding` | 23 ms / 1675.6 KiB | 2092 ms / 2791.4 KiB | 669 ms / 1437.3 KiB | 999 ms / 2590.9 KiB | — | — | 7 ms / 89.2 KiB | 17 ms / 262.0 KiB | 29 ms / 127.9 KiB |
| `11_geometry_spatial` | 176 ms / 1677.4 KiB | 2041 ms / 2783.1 KiB | 10786 ms / 5435.9 KiB | 730 ms / 2549.4 KiB | — | — | 6 ms / 74.3 KiB | 36 ms / 330.0 KiB | 28 ms / 127.3 KiB |
| `12_math_sim` | 185 ms / 1694.0 KiB | 2066 ms / 2767.7 KiB | 649 ms / 1431.6 KiB | 457 ms / 2482.0 KiB | — | — | 12 ms / 118.8 KiB | 16 ms / 234.0 KiB | 30 ms / 131.5 KiB |
| `13_automata_sat` | 25 ms / 1690.2 KiB | 1941 ms / 2786.5 KiB | 552 ms / 1399.8 KiB | 831 ms / 2607.0 KiB | — | — | 6 ms / 80.7 KiB | 16 ms / 270.0 KiB | 32 ms / 131.9 KiB |
| `14_image_halide` | 258 ms / 1725.9 KiB | 2091 ms / 2777.7 KiB | 735 ms / 1470.3 KiB | 793 ms / 2611.5 KiB | — | — | 14 ms / 146.6 KiB | 24 ms / 302.0 KiB | 36 ms / 139.5 KiB |
| `15_crypto_combinatorics` | 277 ms / 1757.7 KiB | 2058 ms / 2786.7 KiB | 1571 ms / 1740.6 KiB | 912 ms / 2739.0 KiB | — | — | 14 ms / 142.9 KiB | 21 ms / 286.0 KiB | 34 ms / 143.7 KiB |
| `16_runtime_dispatch` | 307 ms / 1737.8 KiB | 2226 ms / 2797.6 KiB | 917 ms / 1617.4 KiB | 1724 ms / 2826.9 KiB | — | — | 15 ms / 155.6 KiB | 21 ms / 346.0 KiB | 36 ms / 148.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.692 ms | 61.615 ms | 67.722 ms | 77.645 ms | 15.321 s | 87.572 ms | 83.312 ms | 1.26x | 1.42x | 1.29x | 1.13x | 0.01x | 1.05x |
| `nbody` | `optimized` | 69.761 ms | 61.612 ms | 68.442 ms | 62.819 ms | 15.270 s | 39.510 ms | 83.310 ms | 0.57x | 0.64x | 0.58x | 0.63x | 0.00x | 0.47x |
| `mandelbrot` | `idiomatic` | 98.677 ms | 119.451 ms | 119.441 ms | 119.434 ms | 15.799 s | 98.460 ms | 98.490 ms | 1.00x | 0.82x | 0.82x | 0.82x | 0.01x | 1.00x |
| `mandelbrot` | `optimized` | 9.768 ms | 10.957 ms | 7.037 ms | 6.386 ms | 1.451 s | 7.624 ms | 10.699 ms | 0.78x | 0.70x | 1.08x | 1.19x | 0.01x | 0.71x |
| `matmul` | `idiomatic` | 31.584 ms | 40.602 ms | 40.580 ms | 137.729 ms | 1.775 s | 30.118 ms | 37.521 ms | 0.95x | 0.74x | 0.74x | 0.22x | 0.02x | 0.80x |
| `matmul` | `optimized` | 30.199 ms | 41.537 ms | 9.368 ms | 34.529 ms | 1.774 s | 5.511 ms | 36.531 ms | 0.18x | 0.13x | 0.59x | 0.16x | 0.00x | 0.15x |
| `spectral_norm` | `idiomatic` | 273.450 ms | 309.760 ms | 303.350 ms | 321.465 ms | 17.846 s | 267.081 ms | 299.084 ms | 0.98x | 0.86x | 0.88x | 0.83x | 0.01x | 0.89x |
| `spectral_norm` | `optimized` | 273.454 ms | 309.743 ms | 259.245 ms | 297.822 ms | 14.685 s | 56.100 ms | 299.074 ms | 0.21x | 0.18x | 0.22x | 0.19x | 0.00x | 0.19x |
| `raytrace_spheres` | `idiomatic` | 12.099 ms | 10.919 ms | 11.085 ms | 13.784 ms | 2.657 s | 11.980 ms | 12.818 ms | 0.99x | 1.10x | 1.08x | 0.87x | 0.00x | 0.93x |
| `raytrace_spheres` | `optimized` | 12.100 ms | 10.918 ms | 5.128 ms | 7.582 ms | 1.427 s | 9.907 ms | 12.819 ms | 0.82x | 0.91x | 1.93x | 1.31x | 0.01x | 0.77x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 20.912 ms | 23.290 ms | 19.463 ms | 18.166 ms | 37.768 ms | 17.619 ms | 21.572 ms | 0.84x | 0.76x | 0.91x | 0.97x | 0.47x | 0.82x |
| `sieve` | `optimized` | 5.369 ms | 23.610 ms | 4.610 ms | 4.622 ms | 41.794 ms | 2.293 ms | 8.252 ms | 0.43x | 0.10x | 0.50x | 0.50x | 0.05x | 0.28x |
| `sha256` | `idiomatic` | 8.208 ms | 7.899 ms | 7.843 ms | 7.864 ms | 117.963 ms | 6.191 ms | 6.852 ms | 0.75x | 0.78x | 0.79x | 0.79x | 0.05x | 0.90x |
| `sha256` | `optimized` | 7.618 ms | 6.849 ms | 7.935 ms | 8.111 ms | 192.384 ms | 6.273 ms | 7.921 ms | 0.82x | 0.92x | 0.79x | 0.77x | 0.03x | 0.79x |
| `chacha20` | `idiomatic` | 11.315 ms | 10.803 ms | 11.324 ms | 11.325 ms | 288.326 ms | 8.289 ms | 9.918 ms | 0.73x | 0.77x | 0.73x | 0.73x | 0.03x | 0.84x |
| `chacha20` | `optimized` | 11.314 ms | 10.803 ms | 43.341 ms | 24.131 ms | 138.542 ms | 7.128 ms | 9.918 ms | 0.63x | 0.66x | 0.16x | 0.30x | 0.05x | 0.72x |
| `fft` | `idiomatic` | 2.538 ms | 2.152 ms | 3.007 ms | 9.565 ms | 247.123 ms | 2.923 ms | 3.845 ms | 1.15x | 1.36x | 0.97x | 0.31x | 0.01x | 0.76x |
| `fft` | `optimized` | 3.342 ms | 2.151 ms | 1.693 ms | 9.375 ms | 102.370 ms | 2.456 ms | 3.580 ms | 0.73x | 1.14x | 1.45x | 0.26x | 0.02x | 0.69x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 959.96 us | 1.151 ms | 671.70 us | 1.111 ms | 6.868 ms | 1.088 ms | 1.016 ms | 1.13x | 0.95x | 1.62x | 0.98x | 0.16x | 1.07x |
| `json_parse` | `optimized` | 984.53 us | 1.167 ms | 3.002 ms | 622.68 us | 5.049 ms | 717.68 us | 1.015 ms | 0.73x | 0.62x | 0.24x | 1.15x | 0.14x | 0.71x |
| `csv_parse` | `idiomatic` | 5.934 ms | 5.956 ms | 5.097 ms | 5.477 ms | 29.125 ms | 4.723 ms | 4.731 ms | 0.80x | 0.79x | 0.93x | 0.86x | 0.16x | 1.00x |
| `csv_parse` | `optimized` | 5.934 ms | 5.453 ms | 10.314 ms | 4.094 ms | 17.864 ms | 4.685 ms | 4.731 ms | 0.79x | 0.86x | 0.45x | 1.14x | 0.26x | 0.99x |
| `base64` | `idiomatic` | 2.344 ms | 2.606 ms | 2.313 ms | 3.102 ms | 14.832 ms | 2.766 ms | 3.189 ms | 1.18x | 1.06x | 1.20x | 0.89x | 0.19x | 0.87x |
| `base64` | `optimized` | 2.283 ms | 2.120 ms | 2.338 ms | 2.740 ms | 14.295 ms | 1.578 ms | 1.903 ms | 0.69x | 0.74x | 0.67x | 0.58x | 0.11x | 0.83x |
| `lz_compress` | `idiomatic` | 1.746 ms | 2.430 ms | 1.867 ms | 2.504 ms | 13.421 ms | 2.318 ms | 3.183 ms | 1.33x | 0.95x | 1.24x | 0.93x | 0.17x | 0.73x |
| `lz_compress` | `optimized` | 1.888 ms | 1.978 ms | 1.848 ms | 1.890 ms | 37.466 ms | 2.142 ms | 2.113 ms | 1.13x | 1.08x | 1.16x | 1.13x | 0.06x | 1.01x |
| `expr_eval` | `idiomatic` | 3.824 ms | 3.769 ms | 3.668 ms | 9.427 ms | 15.596 ms | 4.417 ms | 5.432 ms | 1.16x | 1.17x | 1.20x | 0.47x | 0.28x | 0.81x |
| `expr_eval` | `optimized` | 2.597 ms | 2.526 ms | 2.802 ms | 2.516 ms | 16.599 ms | 2.935 ms | 3.299 ms | 1.13x | 1.16x | 1.05x | 1.17x | 0.18x | 0.89x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.989 ms | 11.293 ms | 41.592 ms | 61.653 ms | 53.513 ms | 12.095 ms | 13.547 ms | 1.01x | 1.07x | 0.29x | 0.20x | 0.23x | 0.89x |
| `sort_u64` | `optimized` | 8.103 ms | 7.481 ms | 8.151 ms | 15.335 ms | 26.268 ms | 10.169 ms | 8.438 ms | 1.25x | 1.36x | 1.25x | 0.66x | 0.39x | 1.21x |
| `sort_u32` | `idiomatic` | 10.139 ms | 9.938 ms | 24.115 ms | 31.451 ms | 57.120 ms | 10.022 ms | 12.654 ms | 0.99x | 1.01x | 0.42x | 0.32x | 0.18x | 0.79x |
| `sort_u32` | `optimized` | 8.697 ms | 8.403 ms | 8.756 ms | 11.401 ms | 29.705 ms | 6.914 ms | 8.685 ms | 0.80x | 0.82x | 0.79x | 0.61x | 0.23x | 0.80x |
| `binary_search` | `idiomatic` | 24.361 ms | 23.091 ms | 22.766 ms | 40.468 ms | 40.684 ms | 24.981 ms | 26.170 ms | 1.03x | 1.08x | 1.10x | 0.62x | 0.61x | 0.95x |
| `binary_search` | `optimized` | 22.475 ms | 22.268 ms | 22.797 ms | 41.632 ms | 37.145 ms | 8.268 ms | 24.349 ms | 0.37x | 0.37x | 0.36x | 0.20x | 0.22x | 0.34x |
| `string_search` | `idiomatic` | 31.316 ms | 37.305 ms | 29.848 ms | 29.993 ms | 94.492 ms | 34.312 ms | 61.714 ms | 1.10x | 0.92x | 1.15x | 1.14x | 0.36x | 0.56x |
| `string_search` | `optimized` | 31.090 ms | 37.384 ms | 65.393 ms | 52.285 ms | 31.288 ms | 6.775 ms | 61.715 ms | 0.22x | 0.18x | 0.10x | 0.13x | 0.22x | 0.11x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.484 ms | 5.473 ms | 4.456 ms | 17.592 ms | 15.959 ms | 6.839 ms | 4.624 ms | 1.53x | 1.25x | 1.53x | 0.39x | 0.43x | 1.48x |
| `dijkstra` | `optimized` | 3.638 ms | 3.584 ms | 3.591 ms | 9.532 ms | 11.090 ms | 2.348 ms | 4.014 ms | 0.65x | 0.66x | 0.65x | 0.25x | 0.21x | 0.58x |
| `kruskal_mst` | `idiomatic` | 8.293 ms | 8.587 ms | 26.459 ms | 39.258 ms | 33.076 ms | 9.627 ms | 9.931 ms | 1.16x | 1.12x | 0.36x | 0.25x | 0.29x | 0.97x |
| `kruskal_mst` | `optimized` | 4.812 ms | 4.885 ms | 5.036 ms | 9.346 ms | 16.094 ms | 4.288 ms | 4.939 ms | 0.89x | 0.88x | 0.85x | 0.46x | 0.27x | 0.87x |
| `graph_scc_bfs` | `idiomatic` | 4.270 ms | 4.667 ms | 3.358 ms | 5.270 ms | 14.519 ms | 4.543 ms | 3.710 ms | 1.06x | 0.97x | 1.35x | 0.86x | 0.31x | 1.22x |
| `graph_scc_bfs` | `optimized` | 2.157 ms | 2.029 ms | 1.958 ms | 3.763 ms | 8.286 ms | 2.060 ms | 2.284 ms | 0.96x | 1.02x | 1.05x | 0.55x | 0.25x | 0.90x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 39.399 ms | 28.499 ms | 31.833 ms | 44.790 ms | 58.707 ms | 27.328 ms | 34.840 ms | 0.69x | 0.96x | 0.86x | 0.61x | 0.47x | 0.78x |
| `hashmap_u64` | `optimized` | 23.069 ms | 22.883 ms | 23.053 ms | 30.807 ms | 35.631 ms | 14.763 ms | 23.253 ms | 0.64x | 0.65x | 0.64x | 0.48x | 0.41x | 0.63x |
| `hashmap_str` | `idiomatic` | 6.822 ms | 24.490 ms | 7.154 ms | 8.982 ms | 14.011 ms | 7.642 ms | 7.705 ms | 1.12x | 0.31x | 1.07x | 0.85x | 0.55x | 0.99x |
| `hashmap_str` | `optimized` | 2.331 ms | 2.195 ms | 2.273 ms | 4.750 ms | 7.022 ms | 1.505 ms | 1.787 ms | 0.65x | 0.69x | 0.66x | 0.32x | 0.21x | 0.84x |
| `btree_ordered` | `stdlib` | 21.429 ms | 25.705 ms | 20.198 ms | 52.028 ms | 75.809 ms | 36.283 ms | 30.083 ms | 1.69x | 1.41x | 1.80x | 0.70x | 0.48x | 1.21x |
| `bitset_ops` | `idiomatic` | 21.577 ms | 24.135 ms | 21.529 ms | 36.469 ms | 59.114 ms | 16.952 ms | 28.164 ms | 0.79x | 0.70x | 0.79x | 0.46x | 0.29x | 0.60x |
| `bitset_ops` | `optimized` | 2.252 ms | 24.061 ms | 1.932 ms | 8.580 ms | 11.626 ms | 95.58 us | 2.839 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.01x | 0.03x |
| `lru_cache` | `stdlib` | 7.541 ms | 12.957 ms | 17.340 ms | 16.432 ms | 24.538 ms | 14.263 ms | 9.423 ms | 1.89x | 1.10x | 0.82x | 0.87x | 0.58x | 1.51x |
| `fenwick_tree` | `stdlib` | 27.576 ms | 27.658 ms | 26.980 ms | 58.694 ms | 51.410 ms | 43.657 ms | 27.352 ms | 1.58x | 1.58x | 1.62x | 0.74x | 0.85x | 1.60x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.501 ms | 11.617 ms | 11.263 ms | 32.502 ms | 670.870 ms | 8.328 ms | 11.685 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.01x | 0.71x |
| `lu_solve` | `optimized` | 7.865 ms | 11.594 ms | 3.773 ms | 25.909 ms | 642.405 ms | 5.844 ms | 9.073 ms | 0.74x | 0.50x | 1.55x | 0.23x | 0.01x | 0.64x |
| `conv2d_blur` | `idiomatic` | 10.325 ms | 9.847 ms | 10.740 ms | 34.894 ms | 89.832 ms | 9.188 ms | 11.099 ms | 0.89x | 0.93x | 0.86x | 0.26x | 0.10x | 0.83x |
| `conv2d_blur` | `optimized` | 8.169 ms | 9.851 ms | 5.912 ms | 19.368 ms | 41.083 ms | 10.355 ms | 9.335 ms | 1.27x | 1.05x | 1.75x | 0.53x | 0.25x | 1.11x |
| `prefix_hist` | `idiomatic` | 11.853 ms | 5.817 ms | 6.761 ms | 7.035 ms | 10.794 ms | 4.388 ms | 4.158 ms | 0.37x | 0.75x | 0.65x | 0.62x | 0.41x | 1.06x |
| `prefix_hist` | `optimized` | 2.132 ms | 5.819 ms | 2.264 ms | 5.364 ms | 10.307 ms | 2.694 ms | 2.319 ms | 1.26x | 0.46x | 1.19x | 0.50x | 0.26x | 1.16x |
| `monte_carlo_pi` | `idiomatic` | 52.047 ms | 49.382 ms | 52.045 ms | 52.044 ms | 5.721 s | 24.695 ms | 49.207 ms | 0.47x | 0.50x | 0.47x | 0.47x | 0.00x | 0.50x |
| `monte_carlo_pi` | `optimized` | 52.044 ms | 49.376 ms | 31.860 ms | 750.0 ns | 143.315 ms | 17.349 ms | 49.207 ms | 0.33x | 0.35x | 0.54x | 23132.35x | 0.12x | 0.35x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.475 ms | 6.476 ms | 6.477 ms | 11.389 ms | 13.479 ms | 6.831 ms | 6.477 ms | 1.05x | 1.05x | 1.05x | 0.60x | 0.51x | 1.05x |
| `crc32` | `optimized` | 2.977 ms | 2.627 ms | 2.976 ms | 7.628 ms | 28.798 ms | 3.258 ms | 3.462 ms | 1.09x | 1.24x | 1.09x | 0.43x | 0.11x | 0.94x |
| `xxhash64` | `idiomatic` | 2.080 ms | 3.546 ms | 1.992 ms | 2.080 ms | 22.818 ms | 2.977 ms | 2.474 ms | 1.43x | 0.84x | 1.49x | 1.43x | 0.13x | 1.20x |
| `xxhash64` | `optimized` | 2.189 ms | 1.751 ms | 2.212 ms | 2.540 ms | 5.033 ms | 1.161 ms | 1.533 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.23x | 0.76x |
| `varint_codec` | `idiomatic` | 4.557 ms | 6.594 ms | 4.684 ms | 8.284 ms | 23.063 ms | 5.824 ms | 5.455 ms | 1.28x | 0.88x | 1.24x | 0.70x | 0.25x | 1.07x |
| `varint_codec` | `optimized` | 7.870 ms | 8.242 ms | 7.872 ms | 8.235 ms | 25.256 ms | 8.961 ms | 9.197 ms | 1.14x | 1.09x | 1.14x | 1.09x | 0.35x | 0.97x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.662 ms | 1.668 ms | 1.676 ms | 12.695 ms | 1.869 ms | 1.316 ms | 1.12x | 1.12x | 1.12x | 1.12x | 0.15x | 1.42x |
| `utf8_count` | `optimized` | 1.657 ms | 1.661 ms | 4.805 ms | 1.030 ms | 101.801 ms | 1.214 ms | 1.304 ms | 0.73x | 0.73x | 0.25x | 1.18x | 0.01x | 0.93x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.699 ms | 4.757 ms | 3.078 ms | 9.012 ms | 7.232 ms | 3.181 ms | 3.154 ms | 0.86x | 0.67x | 1.03x | 0.35x | 0.44x | 1.01x |
| `knapsack_dp` | `optimized` | 2.948 ms | 4.759 ms | 1.427 ms | 6.557 ms | 12.838 ms | 1.881 ms | 2.432 ms | 0.64x | 0.40x | 1.32x | 0.29x | 0.15x | 0.77x |
| `edit_distance` | `idiomatic` | 4.017 ms | 2.812 ms | 3.957 ms | 3.941 ms | 19.614 ms | 3.062 ms | 2.867 ms | 0.76x | 1.09x | 0.77x | 0.78x | 0.16x | 1.07x |
| `edit_distance` | `optimized` | 101.01 us | 92.82 us | 100.80 us | 100.31 us | 532.50 us | 75.13 us | 94.55 us | 0.74x | 0.81x | 0.75x | 0.75x | 0.14x | 0.79x |
| `nqueens_bt` | `idiomatic` | 102.843 ms | 104.557 ms | 85.619 ms | 93.801 ms | 399.808 ms | 118.920 ms | 187.478 ms | 1.16x | 1.14x | 1.39x | 1.27x | 0.30x | 0.63x |
| `nqueens_bt` | `optimized` | 9.978 ms | 9.318 ms | 10.200 ms | 750.0 ns | 32.805 ms | 9.210 ms | 12.252 ms | 0.92x | 0.99x | 0.90x | 12280.03x | 0.28x | 0.75x |
| `astar_grid` | `idiomatic` | 7.601 ms | 6.014 ms | 7.277 ms | 23.526 ms | 57.927 ms | 11.782 ms | 9.866 ms | 1.55x | 1.96x | 1.62x | 0.50x | 0.20x | 1.19x |
| `astar_grid` | `optimized` | 5.591 ms | 5.334 ms | 5.605 ms | 15.132 ms | 28.178 ms | 2.670 ms | 7.114 ms | 0.48x | 0.50x | 0.48x | 0.18x | 0.09x | 0.38x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.159 ms | 10.096 ms | 9.313 ms | 16.365 ms | 58.171 ms | 12.053 ms | 9.882 ms | 1.19x | 1.19x | 1.29x | 0.74x | 0.21x | 1.22x |
| `huffman_codec` | `optimized` | 2.313 ms | 2.309 ms | 2.306 ms | 4.583 ms | 15.006 ms | 1.763 ms | 2.727 ms | 0.76x | 0.76x | 0.76x | 0.38x | 0.12x | 0.65x |
| `hex_codec` | `idiomatic` | 22.843 ms | 21.318 ms | 21.407 ms | 16.017 ms | 92.077 ms | 20.932 ms | 19.093 ms | 0.92x | 0.98x | 0.98x | 1.31x | 0.23x | 1.10x |
| `hex_codec` | `optimized` | 9.586 ms | 9.249 ms | 9.696 ms | 15.730 ms | 44.620 ms | 3.522 ms | 7.579 ms | 0.37x | 0.38x | 0.36x | 0.22x | 0.08x | 0.46x |
| `glob_match` | `idiomatic` | 594.560 ms | 925.681 ms | 853.613 ms | 1.242 s | 3.392 s | 958.153 ms | 901.740 ms | 1.61x | 1.04x | 1.12x | 0.77x | 0.28x | 1.06x |
| `glob_match` | `optimized` | 14.501 ms | 10.778 ms | 11.882 ms | 14.286 ms | 56.739 ms | 2.684 ms | 13.221 ms | 0.19x | 0.25x | 0.23x | 0.19x | 0.05x | 0.20x |
| `ip_cidr_match` | `idiomatic` | 22.467 ms | 24.328 ms | 23.559 ms | 45.601 ms | 110.799 ms | 27.391 ms | 25.509 ms | 1.22x | 1.13x | 1.16x | 0.60x | 0.25x | 1.07x |
| `ip_cidr_match` | `optimized` | 3.691 ms | 3.583 ms | 3.416 ms | 4.634 ms | 10.897 ms | 3.202 ms | 3.226 ms | 0.87x | 0.89x | 0.94x | 0.69x | 0.29x | 0.99x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.097 ms | 11.128 ms | 30.192 ms | 51.054 ms | 64.728 ms | 12.709 ms | 13.005 ms | 1.15x | 1.14x | 0.42x | 0.25x | 0.20x | 0.98x |
| `convex_hull` | `optimized` | 2.272 ms | 2.308 ms | 2.662 ms | 3.847 ms | 10.933 ms | 1.508 ms | 1.975 ms | 0.66x | 0.65x | 0.57x | 0.39x | 0.14x | 0.76x |
| `aabb_broadphase` | `idiomatic` | 11.216 ms | 12.077 ms | 10.086 ms | 23.910 ms | 51.012 ms | 10.142 ms | 12.586 ms | 0.90x | 0.84x | 1.01x | 0.42x | 0.20x | 0.81x |
| `aabb_broadphase` | `optimized` | 443.18 us | 313.53 us | 418.82 us | 534.79 us | 1.550 ms | 226.50 us | 474.01 us | 0.51x | 0.72x | 0.54x | 0.42x | 0.15x | 0.48x |
| `kdtree_nn` | `idiomatic` | 279.026 ms | 301.828 ms | 272.467 ms | 434.410 ms | 1.163 s | 587.249 ms | 316.789 ms | 2.10x | 1.95x | 2.16x | 1.35x | 0.50x | 1.85x |
| `kdtree_nn` | `optimized` | 7.443 ms | 8.274 ms | 7.330 ms | 10.641 ms | 39.566 ms | 4.103 ms | 7.549 ms | 0.55x | 0.50x | 0.56x | 0.39x | 0.10x | 0.54x |
| `triangle_raster` | `idiomatic` | 11.231 ms | 12.720 ms | 12.147 ms | 18.980 ms | 185.655 ms | 12.616 ms | 12.148 ms | 1.12x | 0.99x | 1.04x | 0.66x | 0.07x | 1.04x |
| `triangle_raster` | `optimized` | 11.298 ms | 12.723 ms | 32.086 ms | 37.329 ms | 94.879 ms | 7.597 ms | 11.955 ms | 0.67x | 0.60x | 0.24x | 0.20x | 0.08x | 0.64x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.348 ms | 12.793 ms | 11.336 ms | 35.227 ms | 82.485 ms | 17.011 ms | 18.352 ms | 1.50x | 1.33x | 1.50x | 0.48x | 0.21x | 0.93x |
| `bigint_mul` | `optimized` | 5.675 ms | 5.068 ms | 5.685 ms | 40.996 ms | 59.460 ms | 4.684 ms | 7.332 ms | 0.83x | 0.92x | 0.82x | 0.11x | 0.08x | 0.64x |
| `game_of_life` | `idiomatic` | 120.238 ms | 161.327 ms | 104.996 ms | 108.089 ms | 887.881 ms | 103.662 ms | 142.212 ms | 0.86x | 0.64x | 0.99x | 0.96x | 0.12x | 0.73x |
| `game_of_life` | `optimized` | 2.526 ms | 1.936 ms | 2.526 ms | 4.413 ms | 24.703 ms | 2.364 ms | 2.398 ms | 0.94x | 1.22x | 0.94x | 0.54x | 0.10x | 0.99x |
| `sparse_spmv` | `idiomatic` | 109.036 ms | 140.559 ms | 128.087 ms | 385.572 ms | 4.734 s | 140.931 ms | 113.925 ms | 1.29x | 1.00x | 1.10x | 0.37x | 0.03x | 1.24x |
| `sparse_spmv` | `optimized` | 34.390 ms | 140.672 ms | 33.534 ms | 122.252 ms | 4.605 s | 7.466 ms | 35.914 ms | 0.22x | 0.05x | 0.22x | 0.06x | 0.00x | 0.21x |
| `bloom_filter` | `idiomatic` | 6.985 ms | 6.729 ms | 6.741 ms | 14.243 ms | 64.141 ms | 9.930 ms | 11.876 ms | 1.42x | 1.48x | 1.47x | 0.70x | 0.15x | 0.84x |
| `bloom_filter` | `optimized` | 5.825 ms | 4.444 ms | 5.546 ms | 22.676 ms | 91.645 ms | 7.968 ms | 9.225 ms | 1.37x | 1.79x | 1.44x | 0.35x | 0.09x | 0.86x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 7.594 ms | 6.126 ms | 5.759 ms | 10.271 ms | 22.463 ms | 6.321 ms | 5.297 ms | 0.83x | 1.03x | 1.10x | 0.62x | 0.28x | 1.19x |
| `aho_corasick` | `optimized` | 2.421 ms | 2.826 ms | 2.347 ms | 5.196 ms | 9.263 ms | 2.895 ms | 2.825 ms | 1.20x | 1.02x | 1.23x | 0.56x | 0.31x | 1.02x |
| `suffix_array` | `idiomatic` | 15.577 ms | 15.934 ms | 15.673 ms | 28.740 ms | 43.039 ms | 17.162 ms | 14.231 ms | 1.10x | 1.08x | 1.10x | 0.60x | 0.40x | 1.21x |
| `suffix_array` | `optimized` | 10.527 ms | 10.302 ms | 10.370 ms | 18.200 ms | 26.560 ms | 10.806 ms | 10.533 ms | 1.03x | 1.05x | 1.04x | 0.59x | 0.41x | 1.03x |
| `regex_nfa` | `idiomatic` | 36.897 ms | 43.204 ms | 33.814 ms | 78.386 ms | 128.633 ms | 80.723 ms | 44.256 ms | 2.19x | 1.87x | 2.39x | 1.03x | 0.63x | 1.82x |
| `regex_nfa` | `optimized` | 2.416 ms | 2.365 ms | 2.413 ms | 5.408 ms | 14.230 ms | 2.740 ms | 2.271 ms | 1.13x | 1.16x | 1.14x | 0.51x | 0.19x | 1.21x |
| `sat_dpll` | `idiomatic` | 32.730 ms | 26.021 ms | 32.708 ms | 69.217 ms | 168.744 ms | 31.479 ms | 30.052 ms | 0.96x | 1.21x | 0.96x | 0.45x | 0.19x | 1.05x |
| `sat_dpll` | `optimized` | 3.934 ms | 3.277 ms | 3.263 ms | 9.689 ms | 18.577 ms | 6.608 ms | 4.236 ms | 1.68x | 2.02x | 2.02x | 0.68x | 0.36x | 1.56x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 15.210 ms | 18.045 ms | 16.425 ms | 44.313 ms | 1.927 s | 20.709 ms | 18.733 ms | 1.36x | 1.15x | 1.26x | 0.47x | 0.01x | 1.11x |
| `bilateral_grid` | `optimized` | 7.470 ms | 7.626 ms | 8.211 ms | 17.377 ms | 42.471 ms | 13.781 ms | 11.858 ms | 1.84x | 1.81x | 1.68x | 0.79x | 0.32x | 1.16x |
| `camera_pipe` | `idiomatic` | 21.124 ms | 18.198 ms | 23.257 ms | 22.422 ms | 252.692 ms | 35.804 ms | 30.517 ms | 1.69x | 1.97x | 1.54x | 1.60x | 0.14x | 1.17x |
| `camera_pipe` | `optimized` | 16.209 ms | 16.602 ms | 16.616 ms | 21.324 ms | 141.719 ms | 26.050 ms | 18.269 ms | 1.61x | 1.57x | 1.57x | 1.22x | 0.18x | 1.43x |
| `nl_means` | `idiomatic` | 93.466 ms | 92.363 ms | 96.085 ms | 228.057 ms | 6.192 s | 118.705 ms | 105.413 ms | 1.27x | 1.29x | 1.24x | 0.52x | 0.02x | 1.13x |
| `nl_means` | `optimized` | 59.927 ms | 64.794 ms | 36.636 ms | 138.484 ms | 4.340 s | 70.959 ms | 69.817 ms | 1.18x | 1.10x | 1.94x | 0.51x | 0.02x | 1.02x |
| `jacobi_2d` | `idiomatic` | 123.047 ms | 128.507 ms | 126.294 ms | 357.853 ms | 8.064 s | 132.501 ms | 120.612 ms | 1.08x | 1.03x | 1.05x | 0.37x | 0.02x | 1.10x |
| `jacobi_2d` | `optimized` | 109.759 ms | 109.054 ms | 52.056 ms | 341.788 ms | 8.059 s | 141.949 ms | 117.488 ms | 1.29x | 1.30x | 2.73x | 0.42x | 0.02x | 1.21x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 3.853 ms | 3.303 ms | 3.680 ms | 7.130 ms | 62.326 ms | 9.278 ms | 3.644 ms | 2.41x | 2.81x | 2.52x | 1.30x | 0.15x | 2.55x |
| `blake3` | `optimized` | 3.566 ms | 3.266 ms | 12.145 ms | 3.527 ms | 52.689 ms | 6.800 ms | 2.844 ms | 1.91x | 2.08x | 0.56x | 1.93x | 0.13x | 2.39x |
| `bedcov` | `idiomatic` | 30.033 ms | 35.283 ms | 34.290 ms | 55.286 ms | 173.387 ms | 58.971 ms | 53.778 ms | 1.96x | 1.67x | 1.72x | 1.07x | 0.34x | 1.10x |
| `bedcov` | `optimized` | 29.813 ms | 27.703 ms | 28.640 ms | 37.871 ms | 93.157 ms | 37.039 ms | 35.120 ms | 1.24x | 1.34x | 1.29x | 0.98x | 0.40x | 1.05x |
| `gorilla` | `idiomatic` | 12.951 ms | 8.643 ms | 10.339 ms | 20.878 ms | 83.214 ms | 13.001 ms | 12.153 ms | 1.00x | 1.50x | 1.26x | 0.62x | 0.16x | 1.07x |
| `gorilla` | `optimized` | 4.456 ms | 4.210 ms | 4.192 ms | 7.674 ms | 62.011 ms | 6.087 ms | 6.246 ms | 1.37x | 1.45x | 1.45x | 0.79x | 0.10x | 0.97x |
| `fannkuch_redux` | `idiomatic` | 10.804 ms | 6.415 ms | 12.392 ms | 3.457 ms | 24.335 ms | 6.101 ms | 5.119 ms | 0.56x | 0.95x | 0.49x | 1.76x | 0.25x | 1.19x |
| `fannkuch_redux` | `optimized` | 4.424 ms | 3.584 ms | 4.288 ms | 2.828 ms | 17.604 ms | 4.043 ms | 4.189 ms | 0.91x | 1.13x | 0.94x | 1.43x | 0.23x | 0.96x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 6.273 ms | 12.434 ms | 7.817 ms | 17.717 ms | 100.915 ms | 15.100 ms | 12.866 ms | 2.41x | 1.21x | 1.93x | 0.85x | 0.15x | 1.17x |
| `richards` | `optimized` | 6.983 ms | 10.045 ms | 10.330 ms | 8.696 ms | 53.557 ms | 9.855 ms | 9.479 ms | 1.41x | 0.98x | 0.95x | 1.13x | 0.18x | 1.04x |
| `havlak` | `idiomatic` | 16.085 ms | 27.759 ms | 14.469 ms | 8.773 ms | 44.638 ms | 11.238 ms | 15.123 ms | 0.70x | 0.40x | 0.78x | 1.28x | 0.25x | 0.74x |
| `havlak` | `optimized` | 6.375 ms | 4.848 ms | 6.755 ms | 10.162 ms | 18.524 ms | 10.989 ms | 6.320 ms | 1.72x | 2.27x | 1.63x | 1.08x | 0.59x | 1.74x |
| `conjugate_gradient` | `idiomatic` | 47.366 ms | 67.602 ms | 62.360 ms | 181.299 ms | 3.007 s | 47.923 ms | 51.961 ms | 1.01x | 0.71x | 0.77x | 0.26x | 0.02x | 0.92x |
| `conjugate_gradient` | `optimized` | 40.257 ms | 50.065 ms | 43.515 ms | 137.429 ms | 3.089 s | 47.172 ms | 42.814 ms | 1.17x | 0.94x | 1.08x | 0.34x | 0.02x | 1.10x |
| `factor_rho` | `idiomatic` | 15.554 ms | 15.654 ms | 15.540 ms | 15.691 ms | 22.270 ms | 17.213 ms | 16.708 ms | 1.11x | 1.10x | 1.11x | 1.10x | 0.77x | 1.03x |
| `factor_rho` | `optimized` | 8.050 ms | 7.940 ms | 7.990 ms | 11.402 ms | 26.897 ms | 7.563 ms | 7.618 ms | 0.94x | 0.95x | 0.95x | 0.66x | 0.28x | 0.99x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, ultra, dew, dew_cc).
