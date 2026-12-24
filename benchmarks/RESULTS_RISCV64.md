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
| Clang C | 131 | 0.9084× | 66 |
| Rust | 131 | 0.8429× | 70 |
| Zig | 131 | 0.8774× | 64 |
| Upstream Goose | 131 | 0.6473× | 102 |
| UltraLang | 131 | 0.1093× | 131 |
| Dewdrop C (`dew cc`) | 131 | 0.8389× | 78 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.08x | 1.04x | 1.40x | — | — | 8.31x | 0.91x | 1.08x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.06x | 1.69x | — | — | 8.26x | 1.11x | 1.10x |
| Best-Case Optimized | 64 | 1.00x | 1.08x | 1.01x | 1.15x | — | — | 8.37x | 0.74x | 1.07x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 0.81x | 1.13x | — | — | 112.42x | 0.66x | 1.11x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.08x | 1.43x | — | — | 16.24x | 0.74x | 1.07x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 1.13x | 1.10x | — | — | 6.20x | 0.98x | 1.11x |
| Sorting & Substring Search | 8 | 1.00x | 1.02x | 1.42x | 1.94x | — | — | 2.65x | 0.74x | 1.27x |
| Graph Algorithms | 6 | 1.00x | 1.05x | 1.16x | 2.43x | — | — | 3.52x | 1.00x | 1.04x |
| Standard Library & Data Structures | 9 | 1.00x | 1.57x | 1.04x | 1.88x | — | — | 2.54x | 0.72x | 1.09x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 0.81x | 0.47x | — | — | 11.71x | 0.71x | 0.95x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.26x | — | — | 6.66x | 1.00x | 0.98x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 0.87x | 0.48x | — | — | 4.25x | 0.84x | 1.07x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.45x | — | — | 4.67x | 0.75x | 1.01x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.30x | 1.99x | — | — | 5.84x | 0.86x | 1.08x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.19x | 0.99x | 2.77x | — | — | 16.12x | 0.93x | 1.27x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 0.96x | 0.93x | 1.97x | — | — | 3.76x | 1.21x | 0.98x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.02x | 0.90x | 2.17x | — | — | 33.89x | 1.39x | 1.20x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 0.84x | 1.15x | 1.12x | — | — | 6.57x | 1.30x | 0.99x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.27x | 1.12x | 1.66x | — | — | 8.37x | 1.23x | 1.15x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 136 ms / 1672.5 KiB | 1983 ms / 2767.7 KiB | 756 ms / 1493.4 KiB | 1170 ms / 2488.3 KiB | — | — | 15 ms / 134.5 KiB | 47 ms / 258.0 KiB | 42 ms / 131.3 KiB |
| `02_int_crypto` | 218 ms / 1721.6 KiB | 1966 ms / 2762.2 KiB | 830 ms / 1516.6 KiB | 575 ms / 2499.6 KiB | — | — | 15 ms / 175.5 KiB | 18 ms / 222.0 KiB | 37 ms / 135.7 KiB |
| `03_parsing_codecs` | 190 ms / 1692.3 KiB | 2079 ms / 2785.6 KiB | 1819 ms / 1881.9 KiB | 488 ms / 2476.8 KiB | — | — | 6 ms / 99.5 KiB | 26 ms / 274.0 KiB | 29 ms / 131.5 KiB |
| `04_sorting_search` | 147 ms / 1669.5 KiB | 2269 ms / 2779.8 KiB | 960 ms / 1512.1 KiB | 570 ms / 2511.5 KiB | — | — | 4 ms / 63.1 KiB | 104 ms / 473.1 KiB | 25 ms / 127.5 KiB |
| `05_graphs` | 154 ms / 1673.6 KiB | 2019 ms / 2765.7 KiB | 787 ms / 1487.5 KiB | 616 ms / 2483.6 KiB | — | — | 4 ms / 53.6 KiB | 32 ms / 290.0 KiB | 28 ms / 127.5 KiB |
| `06_stdlib_collections` | 218 ms / 1696.3 KiB | 2278 ms / 2803.0 KiB | 994 ms / 1573.3 KiB | 683 ms / 2509.8 KiB | — | — | 6 ms / 76.7 KiB | 20 ms / 286.0 KiB | 32 ms / 139.6 KiB |
| `07_numerical_linalg` | 140 ms / 1665.4 KiB | 1872 ms / 2757.4 KiB | 577 ms / 1386.1 KiB | 560 ms / 2470.1 KiB | — | — | 11 ms / 95.6 KiB | 12 ms / 218.0 KiB | 25 ms / 123.5 KiB |
| `08_codecs_hashing` | 139 ms / 1672.5 KiB | 2071 ms / 2775.4 KiB | 586 ms / 1372.1 KiB | 546 ms / 2473.0 KiB | — | — | 4 ms / 58.2 KiB | 14 ms / 214.0 KiB | 26 ms / 127.4 KiB |
| `09_dp_search` | 144 ms / 1680.6 KiB | 2063 ms / 2763.5 KiB | 657 ms / 1404.1 KiB | 592 ms / 2492.1 KiB | — | — | 4 ms / 54.4 KiB | 13 ms / 218.0 KiB | 25 ms / 127.5 KiB |
| `10_text_encoding` | 199 ms / 1675.6 KiB | 2180 ms / 2791.4 KiB | 726 ms / 1437.3 KiB | 1088 ms / 2590.9 KiB | — | — | 7 ms / 89.2 KiB | 18 ms / 262.0 KiB | 29 ms / 127.9 KiB |
| `11_geometry_spatial` | 196 ms / 1677.4 KiB | 2112 ms / 2783.1 KiB | 10449 ms / 5435.9 KiB | 844 ms / 2549.4 KiB | — | — | 6 ms / 74.3 KiB | 36 ms / 330.0 KiB | 27 ms / 127.3 KiB |
| `12_math_sim` | 197 ms / 1694.0 KiB | 2200 ms / 2767.7 KiB | 683 ms / 1431.6 KiB | 484 ms / 2482.0 KiB | — | — | 12 ms / 118.8 KiB | 15 ms / 234.0 KiB | 30 ms / 131.5 KiB |
| `13_automata_sat` | 232 ms / 1690.2 KiB | 2095 ms / 2786.5 KiB | 583 ms / 1399.8 KiB | 844 ms / 2607.0 KiB | — | — | 6 ms / 80.7 KiB | 16 ms / 270.0 KiB | 29 ms / 131.9 KiB |
| `14_image_halide` | 270 ms / 1725.9 KiB | 2034 ms / 2777.7 KiB | 689 ms / 1470.3 KiB | 750 ms / 2611.5 KiB | — | — | 14 ms / 146.6 KiB | 22 ms / 302.0 KiB | 35 ms / 139.5 KiB |
| `15_crypto_combinatorics` | 270 ms / 1757.7 KiB | 2068 ms / 2786.7 KiB | 1689 ms / 1740.6 KiB | 891 ms / 2739.0 KiB | — | — | 14 ms / 142.9 KiB | 19 ms / 286.0 KiB | 32 ms / 143.7 KiB |
| `16_runtime_dispatch` | 301 ms / 1737.8 KiB | 2174 ms / 2797.6 KiB | 938 ms / 1617.4 KiB | 1751 ms / 2826.9 KiB | — | — | 16 ms / 155.6 KiB | 23 ms / 346.0 KiB | 35 ms / 148.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.659 ms | 61.615 ms | 67.821 ms | 77.669 ms | 15.318 s | 87.563 ms | 83.309 ms | 1.26x | 1.42x | 1.29x | 1.13x | 0.01x | 1.05x |
| `nbody` | `optimized` | 69.776 ms | 61.610 ms | 68.442 ms | 62.816 ms | 15.270 s | 39.512 ms | 83.305 ms | 0.57x | 0.64x | 0.58x | 0.63x | 0.00x | 0.47x |
| `mandelbrot` | `idiomatic` | 98.676 ms | 119.441 ms | 119.441 ms | 119.431 ms | 15.815 s | 98.464 ms | 98.494 ms | 1.00x | 0.82x | 0.82x | 0.82x | 0.01x | 1.00x |
| `mandelbrot` | `optimized` | 9.768 ms | 10.959 ms | 7.036 ms | 6.387 ms | 1.452 s | 7.624 ms | 10.702 ms | 0.78x | 0.70x | 1.08x | 1.19x | 0.01x | 0.71x |
| `matmul` | `idiomatic` | 31.864 ms | 41.511 ms | 40.639 ms | 138.123 ms | 1.775 s | 30.083 ms | 37.221 ms | 0.94x | 0.72x | 0.74x | 0.22x | 0.02x | 0.81x |
| `matmul` | `optimized` | 31.884 ms | 41.434 ms | 9.369 ms | 34.538 ms | 1.774 s | 5.515 ms | 37.518 ms | 0.17x | 0.13x | 0.59x | 0.16x | 0.00x | 0.15x |
| `spectral_norm` | `idiomatic` | 273.474 ms | 309.740 ms | 303.347 ms | 321.465 ms | 17.846 s | 267.069 ms | 299.079 ms | 0.98x | 0.86x | 0.88x | 0.83x | 0.01x | 0.89x |
| `spectral_norm` | `optimized` | 273.455 ms | 309.730 ms | 259.238 ms | 297.808 ms | 14.685 s | 55.987 ms | 299.079 ms | 0.20x | 0.18x | 0.22x | 0.19x | 0.00x | 0.19x |
| `raytrace_spheres` | `idiomatic` | 12.097 ms | 10.919 ms | 11.085 ms | 13.784 ms | 2.657 s | 11.981 ms | 12.819 ms | 0.99x | 1.10x | 1.08x | 0.87x | 0.00x | 0.93x |
| `raytrace_spheres` | `optimized` | 12.099 ms | 10.917 ms | 5.128 ms | 7.581 ms | 1.426 s | 9.907 ms | 12.817 ms | 0.82x | 0.91x | 1.93x | 1.31x | 0.01x | 0.77x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 20.938 ms | 23.225 ms | 18.995 ms | 17.916 ms | 38.115 ms | 17.665 ms | 21.638 ms | 0.84x | 0.76x | 0.93x | 0.99x | 0.46x | 0.82x |
| `sieve` | `optimized` | 5.366 ms | 23.375 ms | 4.616 ms | 4.620 ms | 41.810 ms | 2.291 ms | 8.258 ms | 0.43x | 0.10x | 0.50x | 0.50x | 0.05x | 0.28x |
| `sha256` | `idiomatic` | 8.208 ms | 7.899 ms | 7.842 ms | 7.865 ms | 117.946 ms | 6.192 ms | 6.852 ms | 0.75x | 0.78x | 0.79x | 0.79x | 0.05x | 0.90x |
| `sha256` | `optimized` | 7.608 ms | 6.859 ms | 7.935 ms | 8.111 ms | 192.378 ms | 6.273 ms | 7.930 ms | 0.82x | 0.91x | 0.79x | 0.77x | 0.03x | 0.79x |
| `chacha20` | `idiomatic` | 11.313 ms | 10.803 ms | 11.326 ms | 11.325 ms | 288.316 ms | 8.291 ms | 9.918 ms | 0.73x | 0.77x | 0.73x | 0.73x | 0.03x | 0.84x |
| `chacha20` | `optimized` | 11.315 ms | 10.804 ms | 43.335 ms | 24.131 ms | 138.532 ms | 7.129 ms | 9.917 ms | 0.63x | 0.66x | 0.16x | 0.30x | 0.05x | 0.72x |
| `fft` | `idiomatic` | 2.529 ms | 2.155 ms | 3.005 ms | 9.566 ms | 247.610 ms | 2.923 ms | 3.845 ms | 1.16x | 1.36x | 0.97x | 0.31x | 0.01x | 0.76x |
| `fft` | `optimized` | 3.334 ms | 2.155 ms | 1.689 ms | 9.375 ms | 102.366 ms | 2.456 ms | 3.571 ms | 0.74x | 1.14x | 1.45x | 0.26x | 0.02x | 0.69x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 977.42 us | 1.156 ms | 672.39 us | 1.110 ms | 6.881 ms | 1.088 ms | 1.016 ms | 1.11x | 0.94x | 1.62x | 0.98x | 0.16x | 1.07x |
| `json_parse` | `optimized` | 977.81 us | 1.158 ms | 3.003 ms | 622.80 us | 5.048 ms | 717.51 us | 1.017 ms | 0.73x | 0.62x | 0.24x | 1.15x | 0.14x | 0.71x |
| `csv_parse` | `idiomatic` | 5.933 ms | 5.958 ms | 5.023 ms | 5.434 ms | 29.118 ms | 4.657 ms | 4.731 ms | 0.78x | 0.78x | 0.93x | 0.86x | 0.16x | 0.98x |
| `csv_parse` | `optimized` | 5.933 ms | 5.455 ms | 10.315 ms | 4.092 ms | 17.735 ms | 4.690 ms | 4.731 ms | 0.79x | 0.86x | 0.45x | 1.15x | 0.26x | 0.99x |
| `base64` | `idiomatic` | 2.344 ms | 2.606 ms | 2.313 ms | 3.102 ms | 14.831 ms | 2.766 ms | 3.189 ms | 1.18x | 1.06x | 1.20x | 0.89x | 0.19x | 0.87x |
| `base64` | `optimized` | 2.283 ms | 2.120 ms | 2.337 ms | 2.741 ms | 14.305 ms | 1.578 ms | 1.904 ms | 0.69x | 0.74x | 0.68x | 0.58x | 0.11x | 0.83x |
| `lz_compress` | `idiomatic` | 1.747 ms | 2.430 ms | 1.867 ms | 2.505 ms | 13.419 ms | 2.319 ms | 3.182 ms | 1.33x | 0.95x | 1.24x | 0.93x | 0.17x | 0.73x |
| `lz_compress` | `optimized` | 1.888 ms | 1.978 ms | 1.847 ms | 1.890 ms | 37.468 ms | 2.142 ms | 2.113 ms | 1.13x | 1.08x | 1.16x | 1.13x | 0.06x | 1.01x |
| `expr_eval` | `idiomatic` | 3.823 ms | 3.771 ms | 3.667 ms | 9.436 ms | 15.571 ms | 4.404 ms | 5.433 ms | 1.15x | 1.17x | 1.20x | 0.47x | 0.28x | 0.81x |
| `expr_eval` | `optimized` | 2.576 ms | 2.493 ms | 2.802 ms | 2.519 ms | 16.566 ms | 3.004 ms | 3.300 ms | 1.17x | 1.20x | 1.07x | 1.19x | 0.18x | 0.91x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.967 ms | 11.308 ms | 41.566 ms | 61.634 ms | 53.523 ms | 12.075 ms | 13.545 ms | 1.01x | 1.07x | 0.29x | 0.20x | 0.23x | 0.89x |
| `sort_u64` | `optimized` | 7.986 ms | 7.501 ms | 8.102 ms | 15.198 ms | 26.259 ms | 10.101 ms | 8.438 ms | 1.26x | 1.35x | 1.25x | 0.66x | 0.38x | 1.20x |
| `sort_u32` | `idiomatic` | 10.134 ms | 9.935 ms | 24.109 ms | 31.452 ms | 57.122 ms | 10.022 ms | 12.798 ms | 0.99x | 1.01x | 0.42x | 0.32x | 0.18x | 0.78x |
| `sort_u32` | `optimized` | 8.698 ms | 8.331 ms | 8.655 ms | 11.499 ms | 29.799 ms | 6.913 ms | 8.702 ms | 0.79x | 0.83x | 0.80x | 0.60x | 0.23x | 0.79x |
| `binary_search` | `idiomatic` | 24.205 ms | 23.007 ms | 22.736 ms | 40.452 ms | 40.707 ms | 25.106 ms | 26.228 ms | 1.04x | 1.09x | 1.10x | 0.62x | 0.62x | 0.96x |
| `binary_search` | `optimized` | 22.294 ms | 22.188 ms | 22.860 ms | 41.806 ms | 37.279 ms | 8.240 ms | 24.327 ms | 0.37x | 0.37x | 0.36x | 0.20x | 0.22x | 0.34x |
| `string_search` | `idiomatic` | 31.393 ms | 37.304 ms | 29.853 ms | 29.993 ms | 94.494 ms | 34.387 ms | 61.727 ms | 1.10x | 0.92x | 1.15x | 1.15x | 0.36x | 0.56x |
| `string_search` | `optimized` | 31.087 ms | 37.387 ms | 65.389 ms | 52.279 ms | 31.303 ms | 6.776 ms | 61.725 ms | 0.22x | 0.18x | 0.10x | 0.13x | 0.22x | 0.11x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.486 ms | 5.490 ms | 4.436 ms | 17.592 ms | 15.888 ms | 6.835 ms | 4.595 ms | 1.52x | 1.24x | 1.54x | 0.39x | 0.43x | 1.49x |
| `dijkstra` | `optimized` | 3.641 ms | 3.584 ms | 3.585 ms | 9.540 ms | 11.189 ms | 2.295 ms | 4.015 ms | 0.63x | 0.64x | 0.64x | 0.24x | 0.21x | 0.57x |
| `kruskal_mst` | `idiomatic` | 8.287 ms | 8.586 ms | 26.461 ms | 39.255 ms | 33.072 ms | 9.626 ms | 9.925 ms | 1.16x | 1.12x | 0.36x | 0.25x | 0.29x | 0.97x |
| `kruskal_mst` | `optimized` | 4.783 ms | 4.844 ms | 5.055 ms | 9.385 ms | 16.055 ms | 4.287 ms | 4.945 ms | 0.90x | 0.89x | 0.85x | 0.46x | 0.27x | 0.87x |
| `graph_scc_bfs` | `idiomatic` | 4.281 ms | 4.676 ms | 3.362 ms | 5.270 ms | 14.584 ms | 4.546 ms | 3.714 ms | 1.06x | 0.97x | 1.35x | 0.86x | 0.31x | 1.22x |
| `graph_scc_bfs` | `optimized` | 2.151 ms | 2.087 ms | 2.003 ms | 3.762 ms | 8.299 ms | 2.057 ms | 2.221 ms | 0.96x | 0.99x | 1.03x | 0.55x | 0.25x | 0.93x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 39.507 ms | 28.506 ms | 31.852 ms | 44.673 ms | 58.676 ms | 27.494 ms | 34.338 ms | 0.70x | 0.96x | 0.86x | 0.62x | 0.47x | 0.80x |
| `hashmap_u64` | `optimized` | 23.067 ms | 22.336 ms | 23.051 ms | 30.434 ms | 35.815 ms | 14.227 ms | 22.566 ms | 0.62x | 0.64x | 0.62x | 0.47x | 0.40x | 0.63x |
| `hashmap_str` | `idiomatic` | 6.822 ms | 24.487 ms | 7.147 ms | 8.977 ms | 13.955 ms | 7.578 ms | 7.703 ms | 1.11x | 0.31x | 1.06x | 0.84x | 0.54x | 0.98x |
| `hashmap_str` | `optimized` | 2.330 ms | 2.214 ms | 2.251 ms | 4.749 ms | 7.024 ms | 1.504 ms | 1.784 ms | 0.65x | 0.68x | 0.67x | 0.32x | 0.21x | 0.84x |
| `btree_ordered` | `stdlib` | 21.502 ms | 25.371 ms | 20.175 ms | 51.979 ms | 75.747 ms | 36.166 ms | 30.441 ms | 1.68x | 1.43x | 1.79x | 0.70x | 0.48x | 1.19x |
| `bitset_ops` | `idiomatic` | 21.639 ms | 24.136 ms | 21.532 ms | 36.473 ms | 59.125 ms | 16.938 ms | 28.146 ms | 0.78x | 0.70x | 0.79x | 0.46x | 0.29x | 0.60x |
| `bitset_ops` | `optimized` | 2.253 ms | 24.064 ms | 1.932 ms | 8.637 ms | 11.625 ms | 95.60 us | 2.841 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.01x | 0.03x |
| `lru_cache` | `stdlib` | 7.510 ms | 12.836 ms | 17.310 ms | 16.474 ms | 24.618 ms | 14.223 ms | 9.438 ms | 1.89x | 1.11x | 0.82x | 0.86x | 0.58x | 1.51x |
| `fenwick_tree` | `stdlib` | 27.457 ms | 27.117 ms | 26.958 ms | 58.897 ms | 51.327 ms | 43.965 ms | 27.773 ms | 1.60x | 1.62x | 1.63x | 0.75x | 0.86x | 1.58x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.501 ms | 11.606 ms | 11.261 ms | 32.500 ms | 670.900 ms | 8.329 ms | 11.685 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.01x | 0.71x |
| `lu_solve` | `optimized` | 7.870 ms | 11.603 ms | 3.790 ms | 25.907 ms | 642.388 ms | 5.839 ms | 9.073 ms | 0.74x | 0.50x | 1.54x | 0.23x | 0.01x | 0.64x |
| `conv2d_blur` | `idiomatic` | 10.329 ms | 9.859 ms | 10.747 ms | 34.883 ms | 89.933 ms | 9.187 ms | 11.099 ms | 0.89x | 0.93x | 0.85x | 0.26x | 0.10x | 0.83x |
| `conv2d_blur` | `optimized` | 8.172 ms | 9.849 ms | 5.911 ms | 19.375 ms | 41.085 ms | 10.357 ms | 9.335 ms | 1.27x | 1.05x | 1.75x | 0.53x | 0.25x | 1.11x |
| `prefix_hist` | `idiomatic` | 11.849 ms | 5.809 ms | 6.798 ms | 7.056 ms | 10.085 ms | 4.390 ms | 4.134 ms | 0.37x | 0.76x | 0.65x | 0.62x | 0.44x | 1.06x |
| `prefix_hist` | `optimized` | 2.114 ms | 5.814 ms | 2.274 ms | 5.391 ms | 10.297 ms | 2.698 ms | 2.324 ms | 1.28x | 0.46x | 1.19x | 0.50x | 0.26x | 1.16x |
| `monte_carlo_pi` | `idiomatic` | 52.043 ms | 49.374 ms | 52.044 ms | 52.046 ms | 5.721 s | 24.690 ms | 49.208 ms | 0.47x | 0.50x | 0.47x | 0.47x | 0.00x | 0.50x |
| `monte_carlo_pi` | `optimized` | 52.041 ms | 49.379 ms | 31.860 ms | 750.0 ns | 143.313 ms | 17.351 ms | 49.209 ms | 0.33x | 0.35x | 0.54x | 23134.99x | 0.12x | 0.35x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.480 ms | 6.479 ms | 6.479 ms | 11.380 ms | 13.482 ms | 6.834 ms | 6.478 ms | 1.05x | 1.05x | 1.05x | 0.60x | 0.51x | 1.05x |
| `crc32` | `optimized` | 2.977 ms | 2.627 ms | 2.977 ms | 7.622 ms | 28.851 ms | 3.258 ms | 3.463 ms | 1.09x | 1.24x | 1.09x | 0.43x | 0.11x | 0.94x |
| `xxhash64` | `idiomatic` | 2.081 ms | 3.546 ms | 1.992 ms | 2.080 ms | 22.821 ms | 2.977 ms | 2.475 ms | 1.43x | 0.84x | 1.49x | 1.43x | 0.13x | 1.20x |
| `xxhash64` | `optimized` | 2.189 ms | 1.752 ms | 2.211 ms | 2.540 ms | 5.032 ms | 1.162 ms | 1.533 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.23x | 0.76x |
| `varint_codec` | `idiomatic` | 4.556 ms | 6.596 ms | 4.685 ms | 8.280 ms | 23.070 ms | 5.823 ms | 5.454 ms | 1.28x | 0.88x | 1.24x | 0.70x | 0.25x | 1.07x |
| `varint_codec` | `optimized` | 7.864 ms | 8.249 ms | 7.870 ms | 8.240 ms | 25.297 ms | 8.967 ms | 9.209 ms | 1.14x | 1.09x | 1.14x | 1.09x | 0.35x | 0.97x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.662 ms | 1.668 ms | 1.676 ms | 12.700 ms | 1.869 ms | 1.303 ms | 1.12x | 1.12x | 1.12x | 1.12x | 0.15x | 1.44x |
| `utf8_count` | `optimized` | 1.656 ms | 1.661 ms | 4.807 ms | 1.030 ms | 101.818 ms | 1.179 ms | 1.304 ms | 0.71x | 0.71x | 0.25x | 1.14x | 0.01x | 0.90x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.701 ms | 4.247 ms | 3.077 ms | 9.013 ms | 7.247 ms | 3.179 ms | 3.154 ms | 0.86x | 0.75x | 1.03x | 0.35x | 0.44x | 1.01x |
| `knapsack_dp` | `optimized` | 2.948 ms | 4.248 ms | 1.426 ms | 6.559 ms | 12.834 ms | 1.881 ms | 2.433 ms | 0.64x | 0.44x | 1.32x | 0.29x | 0.15x | 0.77x |
| `edit_distance` | `idiomatic` | 4.017 ms | 2.811 ms | 3.957 ms | 3.942 ms | 19.613 ms | 3.062 ms | 2.867 ms | 0.76x | 1.09x | 0.77x | 0.78x | 0.16x | 1.07x |
| `edit_distance` | `optimized` | 101.04 us | 92.69 us | 100.86 us | 100.31 us | 532.49 us | 75.17 us | 94.56 us | 0.74x | 0.81x | 0.75x | 0.75x | 0.14x | 0.79x |
| `nqueens_bt` | `idiomatic` | 102.836 ms | 104.551 ms | 85.625 ms | 93.809 ms | 399.794 ms | 118.922 ms | 187.492 ms | 1.16x | 1.14x | 1.39x | 1.27x | 0.30x | 0.63x |
| `nqueens_bt` | `optimized` | 9.980 ms | 9.330 ms | 10.203 ms | 750.0 ns | 32.798 ms | 9.211 ms | 12.243 ms | 0.92x | 0.99x | 0.90x | 12280.68x | 0.28x | 0.75x |
| `astar_grid` | `idiomatic` | 7.621 ms | 6.018 ms | 7.393 ms | 23.524 ms | 57.891 ms | 11.782 ms | 9.873 ms | 1.55x | 1.96x | 1.59x | 0.50x | 0.20x | 1.19x |
| `astar_grid` | `optimized` | 5.587 ms | 5.337 ms | 5.606 ms | 15.132 ms | 28.179 ms | 2.670 ms | 7.147 ms | 0.48x | 0.50x | 0.48x | 0.18x | 0.09x | 0.37x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.157 ms | 10.088 ms | 9.311 ms | 16.362 ms | 58.170 ms | 12.053 ms | 9.894 ms | 1.19x | 1.19x | 1.29x | 0.74x | 0.21x | 1.22x |
| `huffman_codec` | `optimized` | 2.312 ms | 2.309 ms | 2.306 ms | 4.581 ms | 15.008 ms | 1.762 ms | 2.726 ms | 0.76x | 0.76x | 0.76x | 0.38x | 0.12x | 0.65x |
| `hex_codec` | `idiomatic` | 22.875 ms | 21.341 ms | 21.411 ms | 16.033 ms | 92.136 ms | 20.936 ms | 19.109 ms | 0.92x | 0.98x | 0.98x | 1.31x | 0.23x | 1.10x |
| `hex_codec` | `optimized` | 9.614 ms | 9.278 ms | 9.699 ms | 15.791 ms | 44.663 ms | 3.526 ms | 7.591 ms | 0.37x | 0.38x | 0.36x | 0.22x | 0.08x | 0.46x |
| `glob_match` | `idiomatic` | 594.555 ms | 925.590 ms | 853.713 ms | 1.242 s | 3.392 s | 957.921 ms | 901.652 ms | 1.61x | 1.03x | 1.12x | 0.77x | 0.28x | 1.06x |
| `glob_match` | `optimized` | 14.493 ms | 10.779 ms | 11.880 ms | 14.293 ms | 56.744 ms | 2.682 ms | 13.220 ms | 0.19x | 0.25x | 0.23x | 0.19x | 0.05x | 0.20x |
| `ip_cidr_match` | `idiomatic` | 22.469 ms | 24.336 ms | 23.555 ms | 45.610 ms | 110.750 ms | 27.388 ms | 25.509 ms | 1.22x | 1.13x | 1.16x | 0.60x | 0.25x | 1.07x |
| `ip_cidr_match` | `optimized` | 3.680 ms | 3.577 ms | 3.413 ms | 4.569 ms | 10.905 ms | 3.201 ms | 3.225 ms | 0.87x | 0.89x | 0.94x | 0.70x | 0.29x | 0.99x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.092 ms | 11.122 ms | 30.185 ms | 51.043 ms | 64.733 ms | 12.699 ms | 13.007 ms | 1.14x | 1.14x | 0.42x | 0.25x | 0.20x | 0.98x |
| `convex_hull` | `optimized` | 2.271 ms | 2.309 ms | 2.663 ms | 3.849 ms | 10.936 ms | 1.507 ms | 1.974 ms | 0.66x | 0.65x | 0.57x | 0.39x | 0.14x | 0.76x |
| `aabb_broadphase` | `idiomatic` | 11.217 ms | 12.077 ms | 10.087 ms | 23.906 ms | 51.029 ms | 10.144 ms | 12.584 ms | 0.90x | 0.84x | 1.01x | 0.42x | 0.20x | 0.81x |
| `aabb_broadphase` | `optimized` | 442.46 us | 313.58 us | 419.19 us | 534.44 us | 1.549 ms | 226.32 us | 501.68 us | 0.51x | 0.72x | 0.54x | 0.42x | 0.15x | 0.45x |
| `kdtree_nn` | `idiomatic` | 280.735 ms | 301.919 ms | 274.790 ms | 435.385 ms | 1.152 s | 590.495 ms | 329.530 ms | 2.10x | 1.96x | 2.15x | 1.36x | 0.51x | 1.79x |
| `kdtree_nn` | `optimized` | 7.438 ms | 8.274 ms | 7.331 ms | 10.635 ms | 39.294 ms | 4.099 ms | 7.637 ms | 0.55x | 0.50x | 0.56x | 0.39x | 0.10x | 0.54x |
| `triangle_raster` | `idiomatic` | 11.231 ms | 12.720 ms | 12.146 ms | 18.960 ms | 185.654 ms | 12.608 ms | 12.151 ms | 1.12x | 0.99x | 1.04x | 0.66x | 0.07x | 1.04x |
| `triangle_raster` | `optimized` | 11.293 ms | 12.719 ms | 32.088 ms | 37.364 ms | 94.878 ms | 7.594 ms | 11.949 ms | 0.67x | 0.60x | 0.24x | 0.20x | 0.08x | 0.64x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.343 ms | 12.793 ms | 11.336 ms | 35.228 ms | 82.485 ms | 17.010 ms | 18.351 ms | 1.50x | 1.33x | 1.50x | 0.48x | 0.21x | 0.93x |
| `bigint_mul` | `optimized` | 5.675 ms | 5.067 ms | 5.685 ms | 40.993 ms | 59.463 ms | 4.684 ms | 7.331 ms | 0.83x | 0.92x | 0.82x | 0.11x | 0.08x | 0.64x |
| `game_of_life` | `idiomatic` | 120.235 ms | 161.330 ms | 104.996 ms | 108.087 ms | 887.844 ms | 103.667 ms | 142.208 ms | 0.86x | 0.64x | 0.99x | 0.96x | 0.12x | 0.73x |
| `game_of_life` | `optimized` | 2.526 ms | 1.935 ms | 2.525 ms | 4.413 ms | 24.707 ms | 2.357 ms | 2.397 ms | 0.93x | 1.22x | 0.93x | 0.53x | 0.10x | 0.98x |
| `sparse_spmv` | `idiomatic` | 109.754 ms | 139.792 ms | 126.933 ms | 384.647 ms | 4.735 s | 140.968 ms | 113.013 ms | 1.28x | 1.01x | 1.11x | 0.37x | 0.03x | 1.25x |
| `sparse_spmv` | `optimized` | 34.545 ms | 139.706 ms | 33.172 ms | 122.140 ms | 4.605 s | 7.551 ms | 35.616 ms | 0.22x | 0.05x | 0.23x | 0.06x | 0.00x | 0.21x |
| `bloom_filter` | `idiomatic` | 6.987 ms | 6.735 ms | 6.748 ms | 14.249 ms | 64.138 ms | 9.969 ms | 11.874 ms | 1.43x | 1.48x | 1.48x | 0.70x | 0.16x | 0.84x |
| `bloom_filter` | `optimized` | 5.828 ms | 4.439 ms | 5.563 ms | 22.681 ms | 91.627 ms | 7.954 ms | 9.227 ms | 1.36x | 1.79x | 1.43x | 0.35x | 0.09x | 0.86x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 7.616 ms | 6.129 ms | 5.790 ms | 10.278 ms | 22.353 ms | 6.323 ms | 5.313 ms | 0.83x | 1.03x | 1.09x | 0.62x | 0.28x | 1.19x |
| `aho_corasick` | `optimized` | 2.427 ms | 2.827 ms | 2.340 ms | 5.187 ms | 9.435 ms | 2.896 ms | 2.827 ms | 1.19x | 1.02x | 1.24x | 0.56x | 0.31x | 1.02x |
| `suffix_array` | `idiomatic` | 15.547 ms | 15.937 ms | 15.692 ms | 28.731 ms | 43.044 ms | 17.189 ms | 14.210 ms | 1.11x | 1.08x | 1.10x | 0.60x | 0.40x | 1.21x |
| `suffix_array` | `optimized` | 10.504 ms | 10.313 ms | 10.348 ms | 18.194 ms | 26.445 ms | 10.791 ms | 10.573 ms | 1.03x | 1.05x | 1.04x | 0.59x | 0.41x | 1.02x |
| `regex_nfa` | `idiomatic` | 36.926 ms | 43.183 ms | 33.818 ms | 78.374 ms | 128.637 ms | 80.736 ms | 44.267 ms | 2.19x | 1.87x | 2.39x | 1.03x | 0.63x | 1.82x |
| `regex_nfa` | `optimized` | 2.416 ms | 2.365 ms | 2.414 ms | 5.408 ms | 14.230 ms | 2.740 ms | 2.270 ms | 1.13x | 1.16x | 1.13x | 0.51x | 0.19x | 1.21x |
| `sat_dpll` | `idiomatic` | 32.729 ms | 26.025 ms | 32.700 ms | 69.221 ms | 168.679 ms | 31.468 ms | 30.051 ms | 0.96x | 1.21x | 0.96x | 0.45x | 0.19x | 1.05x |
| `sat_dpll` | `optimized` | 3.936 ms | 3.277 ms | 3.264 ms | 9.691 ms | 18.578 ms | 6.612 ms | 4.236 ms | 1.68x | 2.02x | 2.03x | 0.68x | 0.36x | 1.56x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 15.152 ms | 17.991 ms | 16.643 ms | 44.312 ms | 1.927 s | 20.714 ms | 18.735 ms | 1.37x | 1.15x | 1.24x | 0.47x | 0.01x | 1.11x |
| `bilateral_grid` | `optimized` | 7.469 ms | 7.625 ms | 8.214 ms | 17.377 ms | 42.468 ms | 13.788 ms | 11.857 ms | 1.85x | 1.81x | 1.68x | 0.79x | 0.32x | 1.16x |
| `camera_pipe` | `idiomatic` | 21.145 ms | 18.252 ms | 23.299 ms | 22.367 ms | 252.657 ms | 35.743 ms | 30.520 ms | 1.69x | 1.96x | 1.53x | 1.60x | 0.14x | 1.17x |
| `camera_pipe` | `optimized` | 16.209 ms | 16.597 ms | 16.623 ms | 21.326 ms | 141.669 ms | 26.043 ms | 18.264 ms | 1.61x | 1.57x | 1.57x | 1.22x | 0.18x | 1.43x |
| `nl_means` | `idiomatic` | 93.468 ms | 92.345 ms | 96.090 ms | 228.074 ms | 6.192 s | 118.696 ms | 105.410 ms | 1.27x | 1.29x | 1.24x | 0.52x | 0.02x | 1.13x |
| `nl_means` | `optimized` | 59.970 ms | 64.792 ms | 36.635 ms | 138.464 ms | 4.339 s | 70.956 ms | 69.816 ms | 1.18x | 1.10x | 1.94x | 0.51x | 0.02x | 1.02x |
| `jacobi_2d` | `idiomatic` | 123.133 ms | 128.512 ms | 126.335 ms | 357.808 ms | 8.064 s | 132.534 ms | 120.622 ms | 1.08x | 1.03x | 1.05x | 0.37x | 0.02x | 1.10x |
| `jacobi_2d` | `optimized` | 109.744 ms | 109.042 ms | 52.065 ms | 341.771 ms | 8.059 s | 141.979 ms | 117.505 ms | 1.29x | 1.30x | 2.73x | 0.42x | 0.02x | 1.21x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 3.854 ms | 3.302 ms | 3.681 ms | 7.131 ms | 62.326 ms | 9.273 ms | 3.644 ms | 2.41x | 2.81x | 2.52x | 1.30x | 0.15x | 2.54x |
| `blake3` | `optimized` | 3.567 ms | 3.267 ms | 12.149 ms | 3.525 ms | 52.688 ms | 6.799 ms | 2.844 ms | 1.91x | 2.08x | 0.56x | 1.93x | 0.13x | 2.39x |
| `bedcov` | `idiomatic` | 30.051 ms | 35.327 ms | 34.223 ms | 55.283 ms | 173.410 ms | 59.047 ms | 53.722 ms | 1.96x | 1.67x | 1.73x | 1.07x | 0.34x | 1.10x |
| `bedcov` | `optimized` | 29.808 ms | 27.587 ms | 28.746 ms | 37.923 ms | 93.003 ms | 37.120 ms | 34.825 ms | 1.25x | 1.35x | 1.29x | 0.98x | 0.40x | 1.07x |
| `gorilla` | `idiomatic` | 12.901 ms | 8.643 ms | 10.347 ms | 20.854 ms | 83.195 ms | 13.024 ms | 12.142 ms | 1.01x | 1.51x | 1.26x | 0.62x | 0.16x | 1.07x |
| `gorilla` | `optimized` | 4.462 ms | 4.205 ms | 4.195 ms | 7.672 ms | 62.018 ms | 6.091 ms | 6.244 ms | 1.37x | 1.45x | 1.45x | 0.79x | 0.10x | 0.98x |
| `fannkuch_redux` | `idiomatic` | 10.805 ms | 6.413 ms | 12.391 ms | 3.456 ms | 24.338 ms | 6.099 ms | 5.126 ms | 0.56x | 0.95x | 0.49x | 1.76x | 0.25x | 1.19x |
| `fannkuch_redux` | `optimized` | 4.423 ms | 3.584 ms | 4.287 ms | 2.828 ms | 17.603 ms | 4.043 ms | 4.188 ms | 0.91x | 1.13x | 0.94x | 1.43x | 0.23x | 0.97x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 6.288 ms | 12.432 ms | 7.832 ms | 17.692 ms | 100.923 ms | 15.085 ms | 12.812 ms | 2.40x | 1.21x | 1.93x | 0.85x | 0.15x | 1.18x |
| `richards` | `optimized` | 6.989 ms | 10.041 ms | 10.319 ms | 8.716 ms | 53.555 ms | 9.825 ms | 9.281 ms | 1.41x | 0.98x | 0.95x | 1.13x | 0.18x | 1.06x |
| `havlak` | `idiomatic` | 16.107 ms | 27.512 ms | 14.553 ms | 8.776 ms | 43.075 ms | 11.138 ms | 15.018 ms | 0.69x | 0.40x | 0.77x | 1.27x | 0.26x | 0.74x |
| `havlak` | `optimized` | 6.313 ms | 4.849 ms | 6.749 ms | 10.165 ms | 19.884 ms | 11.230 ms | 6.270 ms | 1.78x | 2.32x | 1.66x | 1.10x | 0.56x | 1.79x |
| `conjugate_gradient` | `idiomatic` | 47.303 ms | 67.974 ms | 62.315 ms | 181.204 ms | 3.007 s | 47.916 ms | 51.936 ms | 1.01x | 0.70x | 0.77x | 0.26x | 0.02x | 0.92x |
| `conjugate_gradient` | `optimized` | 40.292 ms | 50.262 ms | 43.526 ms | 137.121 ms | 3.091 s | 47.140 ms | 42.865 ms | 1.17x | 0.94x | 1.08x | 0.34x | 0.02x | 1.10x |
| `factor_rho` | `idiomatic` | 15.556 ms | 15.653 ms | 15.537 ms | 15.710 ms | 22.273 ms | 17.211 ms | 16.709 ms | 1.11x | 1.10x | 1.11x | 1.10x | 0.77x | 1.03x |
| `factor_rho` | `optimized` | 8.050 ms | 7.940 ms | 7.990 ms | 11.402 ms | 26.895 ms | 7.563 ms | 7.617 ms | 0.94x | 0.95x | 0.95x | 0.66x | 0.28x | 0.99x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, ultra, dew, dew_cc).
