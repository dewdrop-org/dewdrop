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

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 0.9118× | 66 |
| Rust | 131 | 0.8446× | 71 |
| Zig | 131 | 0.8807× | 63 |
| Upstream Goose | 131 | 0.6497× | 101 |
| UltraLang | 131 | 0.1096× | 131 |
| Dewdrop C (`dew cc`) | 131 | 0.8536× | 77 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.08x | 1.04x | 1.40x | — | — | 8.32x | 0.91x | 1.07x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.08x | 1.07x | 1.69x | — | — | 8.28x | 1.12x | 1.09x |
| Best-Case Optimized | 64 | 1.00x | 1.08x | 1.01x | 1.15x | — | — | 8.36x | 0.74x | 1.05x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 0.83x | 1.15x | — | — | 114.28x | 0.66x | 1.13x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.07x | 1.42x | — | — | 16.21x | 0.74x | 1.07x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 1.13x | 1.09x | — | — | 6.19x | 0.98x | 1.11x |
| Sorting & Substring Search | 8 | 1.00x | 1.02x | 1.42x | 1.95x | — | — | 2.66x | 0.74x | 1.02x |
| Graph Algorithms | 6 | 1.00x | 1.05x | 1.15x | 2.43x | — | — | 3.53x | 1.01x | 1.04x |
| Standard Library & Data Structures | 9 | 1.00x | 1.56x | 1.04x | 1.87x | — | — | 2.53x | 0.75x | 1.09x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 0.80x | 0.46x | — | — | 11.74x | 0.70x | 0.94x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.26x | — | — | 6.65x | 1.01x | 0.97x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.87x | 0.48x | — | — | 4.26x | 0.84x | 1.07x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.45x | — | — | 4.67x | 0.75x | 1.00x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.30x | 1.99x | — | — | 5.85x | 0.86x | 1.06x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.19x | 0.99x | 2.77x | — | — | 16.13x | 0.93x | 1.27x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 0.96x | 0.93x | 1.97x | — | — | 3.74x | 1.21x | 0.98x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.02x | 0.89x | 2.16x | — | — | 33.91x | 1.42x | 1.20x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 0.85x | 1.15x | 1.12x | — | — | 6.57x | 1.29x | 0.99x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.27x | 1.12x | 1.65x | — | — | 8.30x | 1.22x | 1.15x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 148 ms / 1672.5 KiB | 2083 ms / 2767.7 KiB | 2980 ms / 1493.4 KiB | 1135 ms / 2488.3 KiB | — | — | 14 ms / 134.5 KiB | 524 ms / 258.2 KiB | 39 ms / 127.5 KiB |
| `02_int_crypto` | 206 ms / 1721.6 KiB | 1846 ms / 2762.2 KiB | 793 ms / 1516.6 KiB | 577 ms / 2499.6 KiB | — | — | 15 ms / 175.5 KiB | 18 ms / 222.2 KiB | 36 ms / 131.9 KiB |
| `03_parsing_codecs` | 183 ms / 1692.3 KiB | 1899 ms / 2785.6 KiB | 1528 ms / 1881.9 KiB | 452 ms / 2476.8 KiB | — | — | 6 ms / 99.5 KiB | 22 ms / 254.2 KiB | 28 ms / 127.8 KiB |
| `04_sorting_search` | 140 ms / 1669.5 KiB | 1901 ms / 2779.8 KiB | 891 ms / 1512.1 KiB | 529 ms / 2511.5 KiB | — | — | 4 ms / 63.1 KiB | 109 ms / 486.0 KiB | 21 ms / 123.8 KiB |
| `05_graphs` | 144 ms / 1673.6 KiB | 1803 ms / 2765.7 KiB | 672 ms / 1487.5 KiB | 563 ms / 2483.6 KiB | — | — | 4 ms / 53.6 KiB | 29 ms / 290.2 KiB | 23 ms / 123.7 KiB |
| `06_stdlib_collections` | 211 ms / 1696.3 KiB | 2059 ms / 2803.0 KiB | 901 ms / 1573.3 KiB | 682 ms / 2509.8 KiB | — | — | 6 ms / 76.7 KiB | 21 ms / 286.2 KiB | 29 ms / 135.8 KiB |
| `07_numerical_linalg` | 132 ms / 1665.4 KiB | 1788 ms / 2757.4 KiB | 559 ms / 1386.1 KiB | 579 ms / 2470.1 KiB | — | — | 11 ms / 95.6 KiB | 11 ms / 218.2 KiB | 24 ms / 123.7 KiB |
| `08_codecs_hashing` | 25 ms / 1672.5 KiB | 1811 ms / 2775.4 KiB | 593 ms / 1372.1 KiB | 557 ms / 2473.0 KiB | — | — | 4 ms / 58.2 KiB | 12 ms / 214.2 KiB | 22 ms / 123.6 KiB |
| `09_dp_search` | 138 ms / 1680.6 KiB | 1838 ms / 2763.5 KiB | 627 ms / 1404.1 KiB | 545 ms / 2492.1 KiB | — | — | 4 ms / 54.4 KiB | 13 ms / 218.2 KiB | 23 ms / 123.8 KiB |
| `10_text_encoding` | 187 ms / 1675.6 KiB | 2007 ms / 2791.4 KiB | 651 ms / 1437.3 KiB | 955 ms / 2590.9 KiB | — | — | 6 ms / 89.2 KiB | 18 ms / 262.2 KiB | 25 ms / 124.1 KiB |
| `11_geometry_spatial` | 174 ms / 1677.4 KiB | 1895 ms / 2783.1 KiB | 10147 ms / 5435.9 KiB | 758 ms / 2549.4 KiB | — | — | 6 ms / 74.3 KiB | 33 ms / 330.2 KiB | 24 ms / 123.6 KiB |
| `12_math_sim` | 194 ms / 1694.0 KiB | 2104 ms / 2767.7 KiB | 710 ms / 1431.6 KiB | 526 ms / 2482.0 KiB | — | — | 14 ms / 118.8 KiB | 14 ms / 234.2 KiB | 28 ms / 127.7 KiB |
| `13_automata_sat` | 234 ms / 1690.2 KiB | 2142 ms / 2786.5 KiB | 635 ms / 1399.8 KiB | 857 ms / 2607.0 KiB | — | — | 5 ms / 80.7 KiB | 16 ms / 274.2 KiB | 27 ms / 128.1 KiB |
| `14_image_halide` | 276 ms / 1725.9 KiB | 2037 ms / 2777.7 KiB | 710 ms / 1470.3 KiB | 737 ms / 2611.5 KiB | — | — | 14 ms / 146.6 KiB | 22 ms / 302.2 KiB | 33 ms / 139.8 KiB |
| `15_crypto_combinatorics` | 258 ms / 1757.7 KiB | 1981 ms / 2786.7 KiB | 1608 ms / 1740.6 KiB | 890 ms / 2739.0 KiB | — | — | 15 ms / 142.9 KiB | 18 ms / 290.2 KiB | 34 ms / 139.9 KiB |
| `16_runtime_dispatch` | 299 ms / 1737.8 KiB | 2177 ms / 2797.6 KiB | 956 ms / 1617.4 KiB | 1844 ms / 2826.9 KiB | — | — | 15 ms / 155.6 KiB | 22 ms / 350.2 KiB | 36 ms / 144.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.786 ms | 61.613 ms | 67.739 ms | 77.650 ms | 15.320 s | 83.529 ms | 83.312 ms | 1.20x | 1.36x | 1.23x | 1.08x | 0.01x | 1.00x |
| `nbody` | `optimized` | 69.820 ms | 61.615 ms | 68.452 ms | 62.819 ms | 15.270 s | 39.516 ms | 83.306 ms | 0.57x | 0.64x | 0.58x | 0.63x | 0.00x | 0.47x |
| `mandelbrot` | `idiomatic` | 98.673 ms | 119.451 ms | 119.432 ms | 119.445 ms | 15.805 s | 98.466 ms | 98.495 ms | 1.00x | 0.82x | 0.82x | 0.82x | 0.01x | 1.00x |
| `mandelbrot` | `optimized` | 9.768 ms | 10.961 ms | 7.036 ms | 6.386 ms | 1.452 s | 7.623 ms | 10.695 ms | 0.78x | 0.70x | 1.08x | 1.19x | 0.01x | 0.71x |
| `matmul` | `idiomatic` | 29.256 ms | 39.969 ms | 40.585 ms | 137.873 ms | 1.775 s | 30.815 ms | 36.762 ms | 1.05x | 0.77x | 0.76x | 0.22x | 0.02x | 0.84x |
| `matmul` | `optimized` | 29.411 ms | 39.827 ms | 9.369 ms | 34.539 ms | 1.774 s | 5.512 ms | 37.627 ms | 0.19x | 0.14x | 0.59x | 0.16x | 0.00x | 0.15x |
| `spectral_norm` | `idiomatic` | 273.469 ms | 309.768 ms | 303.397 ms | 321.452 ms | 17.851 s | 267.086 ms | 299.076 ms | 0.98x | 0.86x | 0.88x | 0.83x | 0.01x | 0.89x |
| `spectral_norm` | `optimized` | 273.457 ms | 309.753 ms | 259.252 ms | 297.817 ms | 14.689 s | 55.815 ms | 299.070 ms | 0.20x | 0.18x | 0.22x | 0.19x | 0.00x | 0.19x |
| `raytrace_spheres` | `idiomatic` | 12.097 ms | 10.917 ms | 11.085 ms | 13.786 ms | 2.656 s | 11.983 ms | 12.819 ms | 0.99x | 1.10x | 1.08x | 0.87x | 0.00x | 0.93x |
| `raytrace_spheres` | `optimized` | 12.099 ms | 10.918 ms | 5.129 ms | 7.581 ms | 1.427 s | 9.907 ms | 12.818 ms | 0.82x | 0.91x | 1.93x | 1.31x | 0.01x | 0.77x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 21.143 ms | 23.632 ms | 19.223 ms | 17.920 ms | 38.094 ms | 17.719 ms | 21.798 ms | 0.84x | 0.75x | 0.92x | 0.99x | 0.47x | 0.81x |
| `sieve` | `optimized` | 5.364 ms | 23.306 ms | 4.618 ms | 4.618 ms | 41.817 ms | 2.292 ms | 8.254 ms | 0.43x | 0.10x | 0.50x | 0.50x | 0.05x | 0.28x |
| `sha256` | `idiomatic` | 8.208 ms | 7.904 ms | 7.842 ms | 7.864 ms | 117.957 ms | 6.190 ms | 6.863 ms | 0.75x | 0.78x | 0.79x | 0.79x | 0.05x | 0.90x |
| `sha256` | `optimized` | 7.618 ms | 6.848 ms | 7.935 ms | 8.111 ms | 192.394 ms | 6.273 ms | 7.923 ms | 0.82x | 0.92x | 0.79x | 0.77x | 0.03x | 0.79x |
| `chacha20` | `idiomatic` | 11.315 ms | 10.807 ms | 11.326 ms | 11.325 ms | 288.343 ms | 8.289 ms | 9.916 ms | 0.73x | 0.77x | 0.73x | 0.73x | 0.03x | 0.84x |
| `chacha20` | `optimized` | 11.314 ms | 10.803 ms | 43.341 ms | 24.132 ms | 138.536 ms | 7.129 ms | 9.916 ms | 0.63x | 0.66x | 0.16x | 0.30x | 0.05x | 0.72x |
| `fft` | `idiomatic` | 2.534 ms | 2.156 ms | 3.001 ms | 9.563 ms | 247.465 ms | 2.922 ms | 3.847 ms | 1.15x | 1.36x | 0.97x | 0.31x | 0.01x | 0.76x |
| `fft` | `optimized` | 3.336 ms | 2.155 ms | 1.677 ms | 9.375 ms | 102.375 ms | 2.454 ms | 3.555 ms | 0.74x | 1.14x | 1.46x | 0.26x | 0.02x | 0.69x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 982.81 us | 1.161 ms | 676.23 us | 1.112 ms | 6.871 ms | 1.087 ms | 1.019 ms | 1.11x | 0.94x | 1.61x | 0.98x | 0.16x | 1.07x |
| `json_parse` | `optimized` | 989.01 us | 1.147 ms | 3.004 ms | 622.53 us | 5.032 ms | 717.31 us | 1.019 ms | 0.73x | 0.63x | 0.24x | 1.15x | 0.14x | 0.70x |
| `csv_parse` | `idiomatic` | 5.934 ms | 5.957 ms | 5.081 ms | 5.417 ms | 29.118 ms | 4.662 ms | 4.730 ms | 0.79x | 0.78x | 0.92x | 0.86x | 0.16x | 0.99x |
| `csv_parse` | `optimized` | 5.934 ms | 5.449 ms | 10.317 ms | 4.093 ms | 17.755 ms | 4.718 ms | 4.731 ms | 0.80x | 0.87x | 0.46x | 1.15x | 0.27x | 1.00x |
| `base64` | `idiomatic` | 2.344 ms | 2.606 ms | 2.313 ms | 3.102 ms | 14.833 ms | 2.766 ms | 3.189 ms | 1.18x | 1.06x | 1.20x | 0.89x | 0.19x | 0.87x |
| `base64` | `optimized` | 2.283 ms | 2.121 ms | 2.339 ms | 2.741 ms | 14.306 ms | 1.577 ms | 1.904 ms | 0.69x | 0.74x | 0.67x | 0.58x | 0.11x | 0.83x |
| `lz_compress` | `idiomatic` | 1.746 ms | 2.430 ms | 1.867 ms | 2.504 ms | 13.422 ms | 2.313 ms | 3.177 ms | 1.32x | 0.95x | 1.24x | 0.92x | 0.17x | 0.73x |
| `lz_compress` | `optimized` | 1.888 ms | 1.978 ms | 1.848 ms | 1.891 ms | 37.466 ms | 2.141 ms | 2.114 ms | 1.13x | 1.08x | 1.16x | 1.13x | 0.06x | 1.01x |
| `expr_eval` | `idiomatic` | 3.824 ms | 3.770 ms | 3.661 ms | 9.394 ms | 15.516 ms | 4.376 ms | 5.444 ms | 1.14x | 1.16x | 1.20x | 0.47x | 0.28x | 0.80x |
| `expr_eval` | `optimized` | 2.587 ms | 2.492 ms | 2.792 ms | 2.511 ms | 16.610 ms | 2.921 ms | 3.298 ms | 1.13x | 1.17x | 1.05x | 1.16x | 0.18x | 0.89x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 11.957 ms | 11.285 ms | 41.541 ms | 61.629 ms | 53.525 ms | 12.086 ms | 13.553 ms | 1.01x | 1.07x | 0.29x | 0.20x | 0.23x | 0.89x |
| `sort_u64` | `optimized` | 7.875 ms | 7.367 ms | 8.146 ms | 15.242 ms | 26.215 ms | 10.094 ms | 8.230 ms | 1.28x | 1.37x | 1.24x | 0.66x | 0.39x | 1.23x |
| `sort_u32` | `idiomatic` | 10.130 ms | 9.940 ms | 24.111 ms | 31.457 ms | 57.108 ms | 10.013 ms | 12.662 ms | 0.99x | 1.01x | 0.42x | 0.32x | 0.18x | 0.79x |
| `sort_u32` | `optimized` | 8.708 ms | 8.264 ms | 8.756 ms | 11.313 ms | 29.776 ms | 6.877 ms | 8.695 ms | 0.79x | 0.83x | 0.79x | 0.61x | 0.23x | 0.79x |
| `binary_search` | `idiomatic` | 24.177 ms | 23.269 ms | 22.589 ms | 40.765 ms | 40.752 ms | 25.142 ms | 26.112 ms | 1.04x | 1.08x | 1.11x | 0.62x | 0.62x | 0.96x |
| `binary_search` | `optimized` | 22.205 ms | 22.193 ms | 22.630 ms | 42.125 ms | 37.227 ms | 8.142 ms | 24.490 ms | 0.37x | 0.37x | 0.36x | 0.19x | 0.22x | 0.33x |
| `string_search` | `idiomatic` | 31.284 ms | 37.306 ms | 29.866 ms | 29.977 ms | 94.497 ms | 34.379 ms | 25.802 ms | 1.10x | 0.92x | 1.15x | 1.15x | 0.36x | 1.33x |
| `string_search` | `optimized` | 31.090 ms | 37.384 ms | 65.396 ms | 52.288 ms | 31.317 ms | 6.773 ms | 25.805 ms | 0.22x | 0.18x | 0.10x | 0.13x | 0.22x | 0.26x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.444 ms | 5.506 ms | 4.410 ms | 17.591 ms | 15.891 ms | 6.787 ms | 4.547 ms | 1.53x | 1.23x | 1.54x | 0.39x | 0.43x | 1.49x |
| `dijkstra` | `optimized` | 3.642 ms | 3.584 ms | 3.588 ms | 9.533 ms | 11.167 ms | 2.382 ms | 4.015 ms | 0.65x | 0.66x | 0.66x | 0.25x | 0.21x | 0.59x |
| `kruskal_mst` | `idiomatic` | 8.287 ms | 8.563 ms | 26.461 ms | 39.258 ms | 33.057 ms | 9.625 ms | 9.935 ms | 1.16x | 1.12x | 0.36x | 0.25x | 0.29x | 0.97x |
| `kruskal_mst` | `optimized` | 4.775 ms | 4.854 ms | 5.038 ms | 9.329 ms | 16.099 ms | 4.287 ms | 4.910 ms | 0.90x | 0.88x | 0.85x | 0.46x | 0.27x | 0.87x |
| `graph_scc_bfs` | `idiomatic` | 4.265 ms | 4.659 ms | 3.362 ms | 5.271 ms | 14.534 ms | 4.647 ms | 3.720 ms | 1.09x | 1.00x | 1.38x | 0.88x | 0.32x | 1.25x |
| `graph_scc_bfs` | `optimized` | 2.155 ms | 2.072 ms | 1.953 ms | 3.743 ms | 8.290 ms | 2.057 ms | 2.302 ms | 0.95x | 0.99x | 1.05x | 0.55x | 0.25x | 0.89x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 39.386 ms | 28.344 ms | 31.669 ms | 44.759 ms | 58.982 ms | 27.719 ms | 34.802 ms | 0.70x | 0.98x | 0.88x | 0.62x | 0.47x | 0.80x |
| `hashmap_u64` | `optimized` | 23.213 ms | 22.144 ms | 22.804 ms | 30.156 ms | 35.620 ms | 14.354 ms | 22.395 ms | 0.62x | 0.65x | 0.63x | 0.48x | 0.40x | 0.64x |
| `hashmap_str` | `idiomatic` | 6.819 ms | 24.488 ms | 7.235 ms | 8.978 ms | 13.998 ms | 7.661 ms | 7.715 ms | 1.12x | 0.31x | 1.06x | 0.85x | 0.55x | 0.99x |
| `hashmap_str` | `optimized` | 2.316 ms | 2.192 ms | 2.271 ms | 4.749 ms | 7.035 ms | 1.498 ms | 1.785 ms | 0.65x | 0.68x | 0.66x | 0.32x | 0.21x | 0.84x |
| `btree_ordered` | `stdlib` | 21.430 ms | 25.273 ms | 20.421 ms | 51.969 ms | 75.792 ms | 36.457 ms | 30.691 ms | 1.70x | 1.44x | 1.79x | 0.70x | 0.48x | 1.19x |
| `bitset_ops` | `idiomatic` | 21.636 ms | 24.152 ms | 21.544 ms | 36.475 ms | 59.122 ms | 17.001 ms | 28.144 ms | 0.79x | 0.70x | 0.79x | 0.47x | 0.29x | 0.60x |
| `bitset_ops` | `optimized` | 2.253 ms | 24.075 ms | 1.932 ms | 8.604 ms | 11.625 ms | 95.69 us | 2.837 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.01x | 0.03x |
| `lru_cache` | `stdlib` | 7.558 ms | 12.899 ms | 16.979 ms | 16.411 ms | 24.663 ms | 19.148 ms | 9.530 ms | 2.53x | 1.48x | 1.13x | 1.17x | 0.78x | 2.01x |
| `fenwick_tree` | `stdlib` | 27.819 ms | 27.140 ms | 26.527 ms | 58.680 ms | 51.307 ms | 44.135 ms | 28.453 ms | 1.59x | 1.63x | 1.66x | 0.75x | 0.86x | 1.55x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.486 ms | 11.625 ms | 11.272 ms | 32.499 ms | 671.007 ms | 8.331 ms | 11.682 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.01x | 0.71x |
| `lu_solve` | `optimized` | 7.869 ms | 11.599 ms | 3.756 ms | 25.918 ms | 642.428 ms | 5.914 ms | 9.074 ms | 0.75x | 0.51x | 1.57x | 0.23x | 0.01x | 0.65x |
| `conv2d_blur` | `idiomatic` | 10.310 ms | 9.843 ms | 10.730 ms | 34.877 ms | 89.863 ms | 9.192 ms | 11.100 ms | 0.89x | 0.93x | 0.86x | 0.26x | 0.10x | 0.83x |
| `conv2d_blur` | `optimized` | 8.166 ms | 9.838 ms | 5.907 ms | 19.377 ms | 41.090 ms | 10.353 ms | 9.334 ms | 1.27x | 1.05x | 1.75x | 0.53x | 0.25x | 1.11x |
| `prefix_hist` | `idiomatic` | 11.825 ms | 5.812 ms | 6.736 ms | 6.992 ms | 10.791 ms | 4.192 ms | 4.027 ms | 0.35x | 0.72x | 0.62x | 0.60x | 0.39x | 1.04x |
| `prefix_hist` | `optimized` | 2.234 ms | 5.823 ms | 2.262 ms | 5.340 ms | 10.297 ms | 2.666 ms | 2.236 ms | 1.19x | 0.46x | 1.18x | 0.50x | 0.26x | 1.19x |
| `monte_carlo_pi` | `idiomatic` | 52.048 ms | 49.379 ms | 52.042 ms | 52.048 ms | 5.723 s | 24.693 ms | 49.209 ms | 0.47x | 0.50x | 0.47x | 0.47x | 0.00x | 0.50x |
| `monte_carlo_pi` | `optimized` | 52.047 ms | 49.376 ms | 31.866 ms | 750.0 ns | 143.319 ms | 17.350 ms | 49.206 ms | 0.33x | 0.35x | 0.54x | 23133.97x | 0.12x | 0.35x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.477 ms | 6.479 ms | 6.475 ms | 11.377 ms | 13.480 ms | 6.830 ms | 6.476 ms | 1.05x | 1.05x | 1.05x | 0.60x | 0.51x | 1.05x |
| `crc32` | `optimized` | 2.977 ms | 2.628 ms | 2.977 ms | 7.619 ms | 28.756 ms | 3.259 ms | 3.468 ms | 1.09x | 1.24x | 1.09x | 0.43x | 0.11x | 0.94x |
| `xxhash64` | `idiomatic` | 2.080 ms | 3.546 ms | 1.992 ms | 2.080 ms | 22.824 ms | 2.977 ms | 2.473 ms | 1.43x | 0.84x | 1.49x | 1.43x | 0.13x | 1.20x |
| `xxhash64` | `optimized` | 2.188 ms | 1.752 ms | 2.211 ms | 2.538 ms | 5.034 ms | 1.161 ms | 1.533 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.23x | 0.76x |
| `varint_codec` | `idiomatic` | 4.568 ms | 6.601 ms | 4.644 ms | 8.276 ms | 23.037 ms | 5.910 ms | 5.408 ms | 1.29x | 0.90x | 1.27x | 0.71x | 0.26x | 1.09x |
| `varint_codec` | `optimized` | 7.886 ms | 8.251 ms | 7.823 ms | 8.230 ms | 25.235 ms | 8.966 ms | 9.160 ms | 1.14x | 1.09x | 1.15x | 1.09x | 0.36x | 0.98x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.662 ms | 1.667 ms | 1.676 ms | 12.692 ms | 1.869 ms | 1.304 ms | 1.12x | 1.12x | 1.12x | 1.12x | 0.15x | 1.43x |
| `utf8_count` | `optimized` | 1.649 ms | 1.662 ms | 4.806 ms | 1.030 ms | 101.794 ms | 1.214 ms | 1.278 ms | 0.74x | 0.73x | 0.25x | 1.18x | 0.01x | 0.95x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.699 ms | 4.757 ms | 3.077 ms | 9.004 ms | 7.239 ms | 3.179 ms | 3.158 ms | 0.86x | 0.67x | 1.03x | 0.35x | 0.44x | 1.01x |
| `knapsack_dp` | `optimized` | 2.949 ms | 4.757 ms | 1.427 ms | 6.560 ms | 12.837 ms | 1.881 ms | 2.433 ms | 0.64x | 0.40x | 1.32x | 0.29x | 0.15x | 0.77x |
| `edit_distance` | `idiomatic` | 4.018 ms | 2.813 ms | 3.957 ms | 3.941 ms | 19.612 ms | 3.061 ms | 2.867 ms | 0.76x | 1.09x | 0.77x | 0.78x | 0.16x | 1.07x |
| `edit_distance` | `optimized` | 101.08 us | 92.71 us | 100.84 us | 100.35 us | 532.40 us | 75.19 us | 94.51 us | 0.74x | 0.81x | 0.75x | 0.75x | 0.14x | 0.80x |
| `nqueens_bt` | `idiomatic` | 102.856 ms | 104.547 ms | 85.632 ms | 93.812 ms | 399.800 ms | 118.936 ms | 187.442 ms | 1.16x | 1.14x | 1.39x | 1.27x | 0.30x | 0.63x |
| `nqueens_bt` | `optimized` | 9.977 ms | 9.319 ms | 10.202 ms | 750.0 ns | 32.805 ms | 9.208 ms | 12.235 ms | 0.92x | 0.99x | 0.90x | 12277.67x | 0.28x | 0.75x |
| `astar_grid` | `idiomatic` | 7.555 ms | 6.016 ms | 7.392 ms | 23.521 ms | 57.914 ms | 11.587 ms | 9.886 ms | 1.53x | 1.93x | 1.57x | 0.49x | 0.20x | 1.17x |
| `astar_grid` | `optimized` | 5.593 ms | 5.337 ms | 5.606 ms | 15.135 ms | 28.184 ms | 2.669 ms | 7.245 ms | 0.48x | 0.50x | 0.48x | 0.18x | 0.09x | 0.37x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.153 ms | 10.088 ms | 9.302 ms | 16.362 ms | 58.171 ms | 12.059 ms | 9.886 ms | 1.19x | 1.20x | 1.30x | 0.74x | 0.21x | 1.22x |
| `huffman_codec` | `optimized` | 2.313 ms | 2.309 ms | 2.307 ms | 4.580 ms | 15.006 ms | 1.762 ms | 2.726 ms | 0.76x | 0.76x | 0.76x | 0.38x | 0.12x | 0.65x |
| `hex_codec` | `idiomatic` | 22.833 ms | 21.342 ms | 21.401 ms | 15.994 ms | 92.093 ms | 20.931 ms | 19.079 ms | 0.92x | 0.98x | 0.98x | 1.31x | 0.23x | 1.10x |
| `hex_codec` | `optimized` | 9.578 ms | 9.283 ms | 9.692 ms | 15.728 ms | 44.610 ms | 3.510 ms | 7.559 ms | 0.37x | 0.38x | 0.36x | 0.22x | 0.08x | 0.46x |
| `glob_match` | `idiomatic` | 594.686 ms | 925.606 ms | 854.195 ms | 1.242 s | 3.392 s | 958.121 ms | 901.870 ms | 1.61x | 1.04x | 1.12x | 0.77x | 0.28x | 1.06x |
| `glob_match` | `optimized` | 14.499 ms | 10.778 ms | 11.882 ms | 14.284 ms | 56.742 ms | 2.681 ms | 12.941 ms | 0.18x | 0.25x | 0.23x | 0.19x | 0.05x | 0.21x |
| `ip_cidr_match` | `idiomatic` | 22.472 ms | 24.332 ms | 23.557 ms | 45.614 ms | 110.365 ms | 27.415 ms | 25.588 ms | 1.22x | 1.13x | 1.16x | 0.60x | 0.25x | 1.07x |
| `ip_cidr_match` | `optimized` | 3.679 ms | 3.582 ms | 3.416 ms | 4.572 ms | 10.897 ms | 3.201 ms | 3.227 ms | 0.87x | 0.89x | 0.94x | 0.70x | 0.29x | 0.99x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.089 ms | 11.136 ms | 30.185 ms | 51.052 ms | 64.724 ms | 12.699 ms | 12.988 ms | 1.15x | 1.14x | 0.42x | 0.25x | 0.20x | 0.98x |
| `convex_hull` | `optimized` | 2.271 ms | 2.308 ms | 2.663 ms | 3.849 ms | 10.934 ms | 1.508 ms | 1.974 ms | 0.66x | 0.65x | 0.57x | 0.39x | 0.14x | 0.76x |
| `aabb_broadphase` | `idiomatic` | 11.218 ms | 12.074 ms | 10.087 ms | 23.904 ms | 51.020 ms | 10.145 ms | 12.571 ms | 0.90x | 0.84x | 1.01x | 0.42x | 0.20x | 0.81x |
| `aabb_broadphase` | `optimized` | 443.34 us | 312.79 us | 419.36 us | 534.80 us | 1.551 ms | 227.58 us | 474.27 us | 0.51x | 0.73x | 0.54x | 0.43x | 0.15x | 0.48x |
| `kdtree_nn` | `idiomatic` | 278.232 ms | 301.876 ms | 276.499 ms | 434.571 ms | 1.171 s | 589.597 ms | 324.252 ms | 2.12x | 1.95x | 2.13x | 1.36x | 0.50x | 1.82x |
| `kdtree_nn` | `optimized` | 7.435 ms | 8.268 ms | 7.331 ms | 10.634 ms | 39.128 ms | 4.101 ms | 7.526 ms | 0.55x | 0.50x | 0.56x | 0.39x | 0.10x | 0.54x |
| `triangle_raster` | `idiomatic` | 11.233 ms | 12.726 ms | 12.146 ms | 18.979 ms | 185.681 ms | 12.619 ms | 12.142 ms | 1.12x | 0.99x | 1.04x | 0.66x | 0.07x | 1.04x |
| `triangle_raster` | `optimized` | 11.295 ms | 12.723 ms | 32.081 ms | 37.335 ms | 94.882 ms | 7.579 ms | 11.942 ms | 0.67x | 0.60x | 0.24x | 0.20x | 0.08x | 0.63x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.340 ms | 12.792 ms | 11.334 ms | 35.223 ms | 82.467 ms | 17.008 ms | 18.347 ms | 1.50x | 1.33x | 1.50x | 0.48x | 0.21x | 0.93x |
| `bigint_mul` | `optimized` | 5.675 ms | 5.067 ms | 5.686 ms | 41.000 ms | 59.464 ms | 4.686 ms | 7.334 ms | 0.83x | 0.92x | 0.82x | 0.11x | 0.08x | 0.64x |
| `game_of_life` | `idiomatic` | 120.225 ms | 161.346 ms | 105.011 ms | 108.093 ms | 887.841 ms | 103.659 ms | 142.229 ms | 0.86x | 0.64x | 0.99x | 0.96x | 0.12x | 0.73x |
| `game_of_life` | `optimized` | 2.526 ms | 1.935 ms | 2.526 ms | 4.413 ms | 24.704 ms | 2.364 ms | 2.397 ms | 0.94x | 1.22x | 0.94x | 0.54x | 0.10x | 0.99x |
| `sparse_spmv` | `idiomatic` | 109.513 ms | 139.976 ms | 127.266 ms | 385.493 ms | 4.734 s | 138.280 ms | 114.175 ms | 1.26x | 0.99x | 1.09x | 0.36x | 0.03x | 1.21x |
| `sparse_spmv` | `optimized` | 34.477 ms | 139.928 ms | 33.391 ms | 122.356 ms | 4.606 s | 7.577 ms | 35.889 ms | 0.22x | 0.05x | 0.23x | 0.06x | 0.00x | 0.21x |
| `bloom_filter` | `idiomatic` | 6.996 ms | 6.711 ms | 6.736 ms | 14.244 ms | 64.134 ms | 9.923 ms | 11.878 ms | 1.42x | 1.48x | 1.47x | 0.70x | 0.15x | 0.84x |
| `bloom_filter` | `optimized` | 5.826 ms | 4.431 ms | 5.549 ms | 22.677 ms | 91.623 ms | 7.969 ms | 9.238 ms | 1.37x | 1.80x | 1.44x | 0.35x | 0.09x | 0.86x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 7.601 ms | 6.124 ms | 5.753 ms | 10.269 ms | 22.342 ms | 6.339 ms | 5.334 ms | 0.83x | 1.04x | 1.10x | 0.62x | 0.28x | 1.19x |
| `aho_corasick` | `optimized` | 2.419 ms | 2.834 ms | 2.337 ms | 5.191 ms | 9.230 ms | 2.918 ms | 2.841 ms | 1.21x | 1.03x | 1.25x | 0.56x | 0.32x | 1.03x |
| `suffix_array` | `idiomatic` | 15.608 ms | 15.950 ms | 15.678 ms | 28.706 ms | 42.898 ms | 17.188 ms | 14.170 ms | 1.10x | 1.08x | 1.10x | 0.60x | 0.40x | 1.21x |
| `suffix_array` | `optimized` | 10.542 ms | 10.309 ms | 10.306 ms | 18.215 ms | 26.469 ms | 10.770 ms | 10.537 ms | 1.02x | 1.04x | 1.05x | 0.59x | 0.41x | 1.02x |
| `regex_nfa` | `idiomatic` | 36.974 ms | 43.197 ms | 33.816 ms | 78.376 ms | 128.648 ms | 80.764 ms | 44.258 ms | 2.18x | 1.87x | 2.39x | 1.03x | 0.63x | 1.82x |
| `regex_nfa` | `optimized` | 2.416 ms | 2.364 ms | 2.413 ms | 5.408 ms | 14.226 ms | 2.741 ms | 2.270 ms | 1.13x | 1.16x | 1.14x | 0.51x | 0.19x | 1.21x |
| `sat_dpll` | `idiomatic` | 32.734 ms | 26.022 ms | 32.701 ms | 69.215 ms | 168.700 ms | 31.532 ms | 30.043 ms | 0.96x | 1.21x | 0.96x | 0.46x | 0.19x | 1.05x |
| `sat_dpll` | `optimized` | 3.935 ms | 3.277 ms | 3.264 ms | 9.689 ms | 18.578 ms | 6.614 ms | 4.235 ms | 1.68x | 2.02x | 2.03x | 0.68x | 0.36x | 1.56x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 15.217 ms | 17.996 ms | 16.357 ms | 44.306 ms | 1.928 s | 20.716 ms | 18.783 ms | 1.36x | 1.15x | 1.27x | 0.47x | 0.01x | 1.10x |
| `bilateral_grid` | `optimized` | 7.472 ms | 7.629 ms | 8.212 ms | 17.383 ms | 42.469 ms | 13.835 ms | 11.858 ms | 1.85x | 1.81x | 1.68x | 0.80x | 0.33x | 1.17x |
| `camera_pipe` | `idiomatic` | 21.115 ms | 18.238 ms | 23.357 ms | 22.396 ms | 254.234 ms | 41.459 ms | 30.075 ms | 1.96x | 2.27x | 1.78x | 1.85x | 0.16x | 1.38x |
| `camera_pipe` | `optimized` | 16.212 ms | 16.597 ms | 16.615 ms | 21.322 ms | 141.628 ms | 26.155 ms | 18.267 ms | 1.61x | 1.58x | 1.57x | 1.23x | 0.18x | 1.43x |
| `nl_means` | `idiomatic` | 93.449 ms | 92.358 ms | 96.088 ms | 228.065 ms | 6.193 s | 118.740 ms | 105.437 ms | 1.27x | 1.29x | 1.24x | 0.52x | 0.02x | 1.13x |
| `nl_means` | `optimized` | 59.927 ms | 64.803 ms | 36.641 ms | 138.466 ms | 4.340 s | 70.910 ms | 69.822 ms | 1.18x | 1.09x | 1.94x | 0.51x | 0.02x | 1.02x |
| `jacobi_2d` | `idiomatic` | 123.108 ms | 128.444 ms | 126.412 ms | 357.882 ms | 8.065 s | 132.523 ms | 120.695 ms | 1.08x | 1.03x | 1.05x | 0.37x | 0.02x | 1.10x |
| `jacobi_2d` | `optimized` | 109.737 ms | 109.008 ms | 52.072 ms | 341.816 ms | 8.061 s | 142.041 ms | 117.527 ms | 1.29x | 1.30x | 2.73x | 0.42x | 0.02x | 1.21x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 3.852 ms | 3.302 ms | 3.681 ms | 7.130 ms | 62.338 ms | 9.294 ms | 3.647 ms | 2.41x | 2.81x | 2.53x | 1.30x | 0.15x | 2.55x |
| `blake3` | `optimized` | 3.568 ms | 3.267 ms | 12.155 ms | 3.527 ms | 52.694 ms | 6.798 ms | 2.843 ms | 1.91x | 2.08x | 0.56x | 1.93x | 0.13x | 2.39x |
| `bedcov` | `idiomatic` | 29.942 ms | 35.177 ms | 34.221 ms | 55.226 ms | 173.674 ms | 58.795 ms | 53.682 ms | 1.96x | 1.67x | 1.72x | 1.06x | 0.34x | 1.10x |
| `bedcov` | `optimized` | 29.814 ms | 27.761 ms | 28.734 ms | 37.882 ms | 93.247 ms | 36.966 ms | 34.291 ms | 1.24x | 1.33x | 1.29x | 0.98x | 0.40x | 1.08x |
| `gorilla` | `idiomatic` | 13.008 ms | 8.675 ms | 10.249 ms | 20.802 ms | 83.241 ms | 12.873 ms | 12.193 ms | 0.99x | 1.48x | 1.26x | 0.62x | 0.15x | 1.06x |
| `gorilla` | `optimized` | 4.457 ms | 4.207 ms | 4.196 ms | 7.671 ms | 62.036 ms | 6.090 ms | 6.248 ms | 1.37x | 1.45x | 1.45x | 0.79x | 0.10x | 0.97x |
| `fannkuch_redux` | `idiomatic` | 10.804 ms | 6.415 ms | 12.390 ms | 3.457 ms | 24.337 ms | 6.101 ms | 5.125 ms | 0.56x | 0.95x | 0.49x | 1.76x | 0.25x | 1.19x |
| `fannkuch_redux` | `optimized` | 4.423 ms | 3.607 ms | 4.288 ms | 2.828 ms | 17.601 ms | 4.043 ms | 4.185 ms | 0.91x | 1.12x | 0.94x | 1.43x | 0.23x | 0.97x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 6.245 ms | 12.436 ms | 7.873 ms | 17.713 ms | 101.019 ms | 15.087 ms | 12.841 ms | 2.42x | 1.21x | 1.92x | 0.85x | 0.15x | 1.17x |
| `richards` | `optimized` | 6.969 ms | 10.068 ms | 10.315 ms | 8.666 ms | 53.556 ms | 9.779 ms | 9.464 ms | 1.40x | 0.97x | 0.95x | 1.13x | 0.18x | 1.03x |
| `havlak` | `idiomatic` | 16.528 ms | 28.075 ms | 14.480 ms | 8.774 ms | 43.209 ms | 11.186 ms | 15.043 ms | 0.68x | 0.40x | 0.77x | 1.27x | 0.26x | 0.74x |
| `havlak` | `optimized` | 6.309 ms | 4.848 ms | 6.794 ms | 10.164 ms | 18.745 ms | 10.840 ms | 6.319 ms | 1.72x | 2.24x | 1.60x | 1.07x | 0.58x | 1.72x |
| `conjugate_gradient` | `idiomatic` | 47.411 ms | 67.606 ms | 62.071 ms | 181.342 ms | 3.008 s | 47.966 ms | 52.066 ms | 1.01x | 0.71x | 0.77x | 0.26x | 0.02x | 0.92x |
| `conjugate_gradient` | `optimized` | 40.368 ms | 50.041 ms | 43.468 ms | 137.250 ms | 3.090 s | 47.189 ms | 42.932 ms | 1.17x | 0.94x | 1.09x | 0.34x | 0.02x | 1.10x |
| `factor_rho` | `idiomatic` | 15.555 ms | 15.654 ms | 15.539 ms | 15.692 ms | 22.273 ms | 17.215 ms | 16.714 ms | 1.11x | 1.10x | 1.11x | 1.10x | 0.77x | 1.03x |
| `factor_rho` | `optimized` | 8.050 ms | 7.941 ms | 7.990 ms | 11.404 ms | 26.886 ms | 7.562 ms | 7.620 ms | 0.94x | 0.95x | 0.95x | 0.66x | 0.28x | 0.99x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, ultra, dew, dew_cc).
