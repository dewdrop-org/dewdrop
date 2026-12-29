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
| Clang C | 131 | 0.9282× | 65 |
| Rust | 131 | 0.8596× | 68 |
| Zig | 131 | 0.8966× | 63 |
| Upstream Goose | 131 | 0.6637× | 100 |
| UltraLang | 131 | 0.1122× | 131 |
| Dewdrop C (`dew cc`) | 131 | 0.8498× | 78 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.08x | 1.04x | 1.40x | 8.27x | 0.93x | 1.09x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.06x | 1.69x | 8.25x | 1.14x | 1.11x |
| Best-Case Optimized | 64 | 1.00x | 1.09x | 1.01x | 1.15x | 8.30x | 0.75x | 1.08x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 0.82x | 1.14x | 113.66x | 0.66x | 1.12x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.08x | 1.42x | 16.23x | 0.74x | 1.09x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 1.13x | 1.10x | 6.20x | 0.98x | 1.08x |
| Sorting & Substring Search | 8 | 1.00x | 1.04x | 1.40x | 1.80x | 2.37x | 0.86x | 1.27x |
| Graph Algorithms | 6 | 1.00x | 1.05x | 1.15x | 2.43x | 3.52x | 1.01x | 1.06x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.05x | 1.89x | 2.56x | 0.74x | 1.11x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 0.80x | 0.47x | 11.81x | 0.70x | 0.96x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.26x | 6.67x | 0.99x | 0.99x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 0.87x | 0.48x | 4.26x | 0.87x | 1.09x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.45x | 4.67x | 0.75x | 1.01x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.30x | 1.99x | 5.84x | 0.85x | 1.07x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.19x | 0.99x | 2.78x | 16.15x | 0.93x | 1.27x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 0.96x | 0.93x | 1.97x | 3.75x | 1.23x | 0.98x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.02x | 0.90x | 2.17x | 33.91x | 1.52x | 1.20x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 0.84x | 1.15x | 1.12x | 6.56x | 1.28x | 1.01x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.26x | 1.12x | 1.66x | 8.37x | 1.32x | 1.22x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 53 ms / 1672.5 KiB | 3975 ms / 2767.7 KiB | 1626 ms / 1493.4 KiB | 1124 ms / 2488.3 KiB | 34 ms / 140.2 KiB | 110 ms / 250.5 KiB | 79 ms / 135.9 KiB |
| `02_int_crypto` | 61 ms / 1721.6 KiB | 3831 ms / 2762.2 KiB | 1707 ms / 1516.6 KiB | 1160 ms / 2499.7 KiB | 24 ms / 180.2 KiB | 112 ms / 230.5 KiB | 92 ms / 140.3 KiB |
| `03_parsing_codecs` | 67 ms / 1692.3 KiB | 4227 ms / 2785.6 KiB | 3939 ms / 1881.9 KiB | 980 ms / 2476.9 KiB | 11 ms / 105.1 KiB | 129 ms / 242.5 KiB | 84 ms / 140.1 KiB |
| `04_sorting_search` | 70 ms / 1670.0 KiB | 4321 ms / 2779.9 KiB | 2129 ms / 1512.8 KiB | 1147 ms / 2511.7 KiB | 8 ms / 68.0 KiB | 174 ms / 397.7 KiB | 75 ms / 132.1 KiB |
| `05_graphs` | 53 ms / 1673.6 KiB | 3913 ms / 2765.7 KiB | 1576 ms / 1487.5 KiB | 1283 ms / 2483.7 KiB | 7 ms / 57.1 KiB | 40 ms / 254.5 KiB | 57 ms / 132.0 KiB |
| `06_stdlib_collections` | 57 ms / 1696.3 KiB | 4695 ms / 2803.0 KiB | 2026 ms / 1573.3 KiB | 1408 ms / 2509.9 KiB | 11 ms / 81.8 KiB | 51 ms / 286.5 KiB | 78 ms / 148.1 KiB |
| `07_numerical_linalg` | 61 ms / 1665.4 KiB | 3947 ms / 2757.4 KiB | 1218 ms / 1386.1 KiB | 1218 ms / 2470.2 KiB | 22 ms / 100.2 KiB | 26 ms / 222.5 KiB | 50 ms / 132.0 KiB |
| `08_codecs_hashing` | 71 ms / 1672.5 KiB | 4032 ms / 2775.4 KiB | 1168 ms / 1372.1 KiB | 1177 ms / 2473.1 KiB | 8 ms / 62.7 KiB | 26 ms / 222.5 KiB | 50 ms / 131.9 KiB |
| `09_dp_search` | 65 ms / 1680.6 KiB | 4115 ms / 2763.5 KiB | 1382 ms / 1404.1 KiB | 1266 ms / 2492.2 KiB | 7 ms / 59.2 KiB | 33 ms / 226.5 KiB | 48 ms / 132.1 KiB |
| `10_text_encoding` | 73 ms / 1675.6 KiB | 4186 ms / 2791.4 KiB | 1580 ms / 1437.3 KiB | 2097 ms / 2591.0 KiB | 12 ms / 94.0 KiB | 38 ms / 266.5 KiB | 56 ms / 136.5 KiB |
| `11_geometry_spatial` | 136 ms / 1677.4 KiB | 3560 ms / 2783.1 KiB | 12104 ms / 5435.9 KiB | 1602 ms / 2549.5 KiB | 17 ms / 79.1 KiB | 41 ms / 290.5 KiB | 53 ms / 131.9 KiB |
| `12_math_sim` | 54 ms / 1694.0 KiB | 3301 ms / 2767.7 KiB | 1138 ms / 1431.6 KiB | 832 ms / 2482.1 KiB | 24 ms / 123.7 KiB | 28 ms / 242.5 KiB | 50 ms / 136.0 KiB |
| `13_automata_sat` | 42 ms / 1690.2 KiB | 2962 ms / 2786.5 KiB | 839 ms / 1399.8 KiB | 1256 ms / 2607.0 KiB | 7 ms / 85.3 KiB | 29 ms / 266.5 KiB | 54 ms / 136.5 KiB |
| `14_image_halide` | 41 ms / 1725.9 KiB | 2901 ms / 2777.7 KiB | 1115 ms / 1470.3 KiB | 1092 ms / 2611.5 KiB | 16 ms / 151.2 KiB | 40 ms / 262.5 KiB | 56 ms / 148.1 KiB |
| `15_crypto_combinatorics` | 40 ms / 1757.7 KiB | 2716 ms / 2786.7 KiB | 2552 ms / 1740.6 KiB | 1206 ms / 2739.1 KiB | 17 ms / 147.6 KiB | 36 ms / 286.5 KiB | 51 ms / 148.3 KiB |
| `16_runtime_dispatch` | 40 ms / 1737.8 KiB | 2692 ms / 2797.6 KiB | 1469 ms / 1617.4 KiB | 1970 ms / 2827.0 KiB | 26 ms / 160.3 KiB | 36 ms / 342.5 KiB | 48 ms / 152.6 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.619 ms | 61.615 ms | 67.693 ms | 77.607 ms | 15.319 s | 87.572 ms | 83.317 ms | 1.26x | 1.42x | 1.29x | 1.13x | 0.01x | 1.05x |
| `nbody` | `optimized` | 69.674 ms | 61.613 ms | 68.441 ms | 62.820 ms | 15.270 s | 39.516 ms | 83.319 ms | 0.57x | 0.64x | 0.58x | 0.63x | 0.00x | 0.47x |
| `mandelbrot` | `idiomatic` | 98.675 ms | 119.450 ms | 119.457 ms | 119.437 ms | 15.815 s | 98.473 ms | 98.499 ms | 1.00x | 0.82x | 0.82x | 0.82x | 0.01x | 1.00x |
| `mandelbrot` | `optimized` | 9.768 ms | 10.959 ms | 7.037 ms | 6.388 ms | 1.453 s | 7.591 ms | 10.698 ms | 0.78x | 0.69x | 1.08x | 1.19x | 0.01x | 0.71x |
| `matmul` | `idiomatic` | 29.677 ms | 39.833 ms | 40.586 ms | 138.005 ms | 1.776 s | 32.323 ms | 37.456 ms | 1.09x | 0.81x | 0.80x | 0.23x | 0.02x | 0.86x |
| `matmul` | `optimized` | 30.802 ms | 39.861 ms | 9.368 ms | 34.537 ms | 1.774 s | 5.516 ms | 36.769 ms | 0.18x | 0.14x | 0.59x | 0.16x | 0.00x | 0.15x |
| `spectral_norm` | `idiomatic` | 273.477 ms | 309.766 ms | 303.368 ms | 321.482 ms | 17.844 s | 267.111 ms | 299.101 ms | 0.98x | 0.86x | 0.88x | 0.83x | 0.01x | 0.89x |
| `spectral_norm` | `optimized` | 273.466 ms | 309.752 ms | 259.263 ms | 297.827 ms | 14.682 s | 50.185 ms | 299.088 ms | 0.18x | 0.16x | 0.19x | 0.17x | 0.00x | 0.17x |
| `raytrace_spheres` | `idiomatic` | 12.097 ms | 10.918 ms | 11.086 ms | 13.784 ms | 2.658 s | 12.169 ms | 12.803 ms | 1.01x | 1.11x | 1.10x | 0.88x | 0.00x | 0.95x |
| `raytrace_spheres` | `optimized` | 12.100 ms | 10.918 ms | 5.129 ms | 7.582 ms | 1.427 s | 9.543 ms | 12.805 ms | 0.79x | 0.87x | 1.86x | 1.26x | 0.01x | 0.75x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 21.065 ms | 23.380 ms | 19.268 ms | 17.913 ms | 38.091 ms | 17.925 ms | 22.953 ms | 0.85x | 0.77x | 0.93x | 1.00x | 0.47x | 0.78x |
| `sieve` | `optimized` | 5.364 ms | 23.287 ms | 4.608 ms | 4.620 ms | 41.762 ms | 2.293 ms | 9.074 ms | 0.43x | 0.10x | 0.50x | 0.50x | 0.05x | 0.25x |
| `sha256` | `idiomatic` | 8.209 ms | 7.905 ms | 7.843 ms | 7.865 ms | 118.000 ms | 6.081 ms | 6.851 ms | 0.74x | 0.77x | 0.78x | 0.77x | 0.05x | 0.89x |
| `sha256` | `optimized` | 7.613 ms | 6.855 ms | 7.930 ms | 8.111 ms | 194.005 ms | 6.273 ms | 7.634 ms | 0.82x | 0.92x | 0.79x | 0.77x | 0.03x | 0.82x |
| `chacha20` | `idiomatic` | 11.317 ms | 10.802 ms | 11.327 ms | 11.326 ms | 288.340 ms | 8.356 ms | 9.917 ms | 0.74x | 0.77x | 0.74x | 0.74x | 0.03x | 0.84x |
| `chacha20` | `optimized` | 11.314 ms | 10.807 ms | 43.340 ms | 24.132 ms | 138.543 ms | 7.129 ms | 9.917 ms | 0.63x | 0.66x | 0.16x | 0.30x | 0.05x | 0.72x |
| `fft` | `idiomatic` | 2.528 ms | 2.153 ms | 3.000 ms | 9.564 ms | 246.310 ms | 2.957 ms | 3.848 ms | 1.17x | 1.37x | 0.99x | 0.31x | 0.01x | 0.77x |
| `fft` | `optimized` | 3.332 ms | 2.154 ms | 1.679 ms | 9.376 ms | 102.407 ms | 2.478 ms | 3.551 ms | 0.74x | 1.15x | 1.48x | 0.26x | 0.02x | 0.70x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 982.67 us | 1.161 ms | 672.12 us | 1.110 ms | 6.873 ms | 1.099 ms | 1.033 ms | 1.12x | 0.95x | 1.64x | 0.99x | 0.16x | 1.06x |
| `json_parse` | `optimized` | 973.37 us | 1.152 ms | 3.001 ms | 622.52 us | 5.043 ms | 712.67 us | 1.033 ms | 0.73x | 0.62x | 0.24x | 1.14x | 0.14x | 0.69x |
| `csv_parse` | `idiomatic` | 5.934 ms | 5.957 ms | 5.095 ms | 5.416 ms | 29.122 ms | 4.656 ms | 3.954 ms | 0.78x | 0.78x | 0.91x | 0.86x | 0.16x | 1.18x |
| `csv_parse` | `optimized` | 5.934 ms | 5.450 ms | 10.314 ms | 4.092 ms | 17.736 ms | 4.721 ms | 3.955 ms | 0.80x | 0.87x | 0.46x | 1.15x | 0.27x | 1.19x |
| `base64` | `idiomatic` | 2.344 ms | 2.606 ms | 2.313 ms | 3.103 ms | 14.831 ms | 2.738 ms | 3.131 ms | 1.17x | 1.05x | 1.18x | 0.88x | 0.18x | 0.87x |
| `base64` | `optimized` | 2.283 ms | 2.120 ms | 2.338 ms | 2.741 ms | 14.287 ms | 1.578 ms | 1.913 ms | 0.69x | 0.74x | 0.68x | 0.58x | 0.11x | 0.83x |
| `lz_compress` | `idiomatic` | 1.746 ms | 2.430 ms | 1.866 ms | 2.506 ms | 13.422 ms | 2.231 ms | 3.178 ms | 1.28x | 0.92x | 1.20x | 0.89x | 0.17x | 0.70x |
| `lz_compress` | `optimized` | 1.888 ms | 1.978 ms | 1.847 ms | 1.889 ms | 37.470 ms | 2.156 ms | 2.114 ms | 1.14x | 1.09x | 1.17x | 1.14x | 0.06x | 1.02x |
| `expr_eval` | `idiomatic` | 3.824 ms | 3.769 ms | 3.649 ms | 9.428 ms | 15.531 ms | 4.479 ms | 5.513 ms | 1.17x | 1.19x | 1.23x | 0.48x | 0.29x | 0.81x |
| `expr_eval` | `optimized` | 2.564 ms | 2.507 ms | 2.803 ms | 2.530 ms | 16.531 ms | 2.926 ms | 3.304 ms | 1.14x | 1.17x | 1.04x | 1.16x | 0.18x | 0.89x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 152.422 ms | 153.603 ms | 466.053 ms | 755.150 ms | 648.701 ms | 182.026 ms | 174.333 ms | 1.19x | 1.19x | 0.39x | 0.24x | 0.28x | 1.04x |
| `sort_u64` | `optimized` | 121.077 ms | 118.973 ms | 125.596 ms | 261.248 ms | 394.713 ms | 130.925 ms | 137.463 ms | 1.08x | 1.10x | 1.04x | 0.50x | 0.33x | 0.95x |
| `sort_u32` | `idiomatic` | 122.468 ms | 123.093 ms | 274.272 ms | 383.140 ms | 667.231 ms | 157.995 ms | 153.284 ms | 1.29x | 1.28x | 0.58x | 0.41x | 0.24x | 1.03x |
| `sort_u32` | `optimized` | 123.983 ms | 121.627 ms | 124.698 ms | 151.088 ms | 333.291 ms | 137.013 ms | 125.474 ms | 1.11x | 1.13x | 1.10x | 0.91x | 0.41x | 1.09x |
| `binary_search` | `idiomatic` | 73.613 ms | 72.317 ms | 72.391 ms | 94.185 ms | 94.788 ms | 75.117 ms | 76.073 ms | 1.02x | 1.04x | 1.04x | 0.80x | 0.79x | 0.99x |
| `binary_search` | `optimized` | 71.994 ms | 71.683 ms | 72.267 ms | 95.282 ms | 90.130 ms | 46.801 ms | 74.829 ms | 0.65x | 0.65x | 0.65x | 0.49x | 0.52x | 0.63x |
| `string_search` | `idiomatic` | 31.399 ms | 36.729 ms | 31.000 ms | 29.952 ms | 94.498 ms | 34.369 ms | 61.742 ms | 1.09x | 0.94x | 1.11x | 1.15x | 0.36x | 0.56x |
| `string_search` | `optimized` | 31.043 ms | 37.206 ms | 65.265 ms | 52.290 ms | 31.312 ms | 6.658 ms | 61.735 ms | 0.21x | 0.18x | 0.10x | 0.13x | 0.21x | 0.11x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.448 ms | 5.498 ms | 4.419 ms | 17.602 ms | 15.925 ms | 6.662 ms | 4.605 ms | 1.50x | 1.21x | 1.51x | 0.38x | 0.42x | 1.45x |
| `dijkstra` | `optimized` | 3.642 ms | 3.580 ms | 3.587 ms | 9.527 ms | 11.094 ms | 2.195 ms | 4.017 ms | 0.60x | 0.61x | 0.61x | 0.23x | 0.20x | 0.55x |
| `kruskal_mst` | `idiomatic` | 8.291 ms | 8.583 ms | 26.459 ms | 39.257 ms | 32.905 ms | 10.572 ms | 9.666 ms | 1.28x | 1.23x | 0.40x | 0.27x | 0.32x | 1.09x |
| `kruskal_mst` | `optimized` | 4.772 ms | 4.834 ms | 5.022 ms | 9.338 ms | 16.071 ms | 4.342 ms | 5.061 ms | 0.91x | 0.90x | 0.86x | 0.46x | 0.27x | 0.86x |
| `graph_scc_bfs` | `idiomatic` | 4.276 ms | 4.655 ms | 3.368 ms | 5.269 ms | 14.492 ms | 4.464 ms | 3.800 ms | 1.04x | 0.96x | 1.33x | 0.85x | 0.31x | 1.17x |
| `graph_scc_bfs` | `optimized` | 2.154 ms | 2.034 ms | 1.950 ms | 3.762 ms | 8.285 ms | 2.123 ms | 2.374 ms | 0.99x | 1.04x | 1.09x | 0.56x | 0.26x | 0.89x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 39.298 ms | 28.621 ms | 31.804 ms | 44.982 ms | 58.946 ms | 26.720 ms | 34.965 ms | 0.68x | 0.93x | 0.84x | 0.59x | 0.45x | 0.76x |
| `hashmap_u64` | `optimized` | 22.800 ms | 23.550 ms | 23.256 ms | 30.801 ms | 35.704 ms | 14.234 ms | 24.189 ms | 0.62x | 0.60x | 0.61x | 0.46x | 0.40x | 0.59x |
| `hashmap_str` | `idiomatic` | 6.825 ms | 24.470 ms | 7.153 ms | 8.981 ms | 15.096 ms | 8.186 ms | 7.721 ms | 1.20x | 0.33x | 1.14x | 0.91x | 0.54x | 1.06x |
| `hashmap_str` | `optimized` | 2.333 ms | 2.220 ms | 2.252 ms | 4.751 ms | 7.025 ms | 1.524 ms | 1.786 ms | 0.65x | 0.69x | 0.68x | 0.32x | 0.22x | 0.85x |
| `btree_ordered` | `stdlib` | 21.403 ms | 25.697 ms | 20.253 ms | 52.118 ms | 75.851 ms | 41.353 ms | 31.482 ms | 1.93x | 1.61x | 2.04x | 0.79x | 0.55x | 1.31x |
| `bitset_ops` | `idiomatic` | 21.593 ms | 24.135 ms | 21.528 ms | 36.472 ms | 59.122 ms | 17.233 ms | 28.467 ms | 0.80x | 0.71x | 0.80x | 0.47x | 0.29x | 0.61x |
| `bitset_ops` | `optimized` | 2.252 ms | 24.064 ms | 1.932 ms | 8.641 ms | 11.617 ms | 94.99 us | 2.836 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.01x | 0.03x |
| `lru_cache` | `stdlib` | 7.566 ms | 12.783 ms | 17.086 ms | 16.475 ms | 24.564 ms | 14.154 ms | 9.424 ms | 1.87x | 1.11x | 0.83x | 0.86x | 0.58x | 1.50x |
| `fenwick_tree` | `stdlib` | 27.515 ms | 27.553 ms | 27.423 ms | 58.903 ms | 50.965 ms | 45.367 ms | 27.661 ms | 1.65x | 1.65x | 1.65x | 0.77x | 0.89x | 1.64x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.499 ms | 11.608 ms | 11.260 ms | 32.502 ms | 671.243 ms | 8.329 ms | 11.695 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.01x | 0.71x |
| `lu_solve` | `optimized` | 7.869 ms | 11.595 ms | 3.772 ms | 25.912 ms | 642.558 ms | 5.848 ms | 9.074 ms | 0.74x | 0.50x | 1.55x | 0.23x | 0.01x | 0.64x |
| `conv2d_blur` | `idiomatic` | 10.317 ms | 9.841 ms | 10.732 ms | 34.881 ms | 89.868 ms | 9.195 ms | 11.101 ms | 0.89x | 0.93x | 0.86x | 0.26x | 0.10x | 0.83x |
| `conv2d_blur` | `optimized` | 8.172 ms | 9.844 ms | 5.909 ms | 19.375 ms | 41.097 ms | 10.354 ms | 9.338 ms | 1.27x | 1.05x | 1.75x | 0.53x | 0.25x | 1.11x |
| `prefix_hist` | `idiomatic` | 11.844 ms | 5.813 ms | 6.699 ms | 7.094 ms | 10.788 ms | 4.604 ms | 4.307 ms | 0.39x | 0.79x | 0.69x | 0.65x | 0.43x | 1.07x |
| `prefix_hist` | `optimized` | 2.118 ms | 5.823 ms | 2.256 ms | 5.399 ms | 10.308 ms | 2.783 ms | 2.409 ms | 1.31x | 0.48x | 1.23x | 0.52x | 0.27x | 1.16x |
| `monte_carlo_pi` | `idiomatic` | 52.047 ms | 49.383 ms | 52.047 ms | 52.046 ms | 5.722 s | 21.023 ms | 49.211 ms | 0.40x | 0.43x | 0.40x | 0.40x | 0.00x | 0.43x |
| `monte_carlo_pi` | `optimized` | 52.044 ms | 49.380 ms | 31.858 ms | 750.0 ns | 143.334 ms | 17.350 ms | 49.211 ms | 0.33x | 0.35x | 0.54x | 23132.99x | 0.12x | 0.35x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.478 ms | 6.477 ms | 6.477 ms | 11.380 ms | 13.476 ms | 6.136 ms | 6.489 ms | 0.95x | 0.95x | 0.95x | 0.54x | 0.46x | 0.95x |
| `crc32` | `optimized` | 2.976 ms | 2.628 ms | 2.976 ms | 7.622 ms | 28.851 ms | 3.250 ms | 3.356 ms | 1.09x | 1.24x | 1.09x | 0.43x | 0.11x | 0.97x |
| `xxhash64` | `idiomatic` | 2.080 ms | 3.547 ms | 1.992 ms | 2.080 ms | 22.812 ms | 2.977 ms | 2.481 ms | 1.43x | 0.84x | 1.49x | 1.43x | 0.13x | 1.20x |
| `xxhash64` | `optimized` | 2.190 ms | 1.752 ms | 2.211 ms | 2.539 ms | 5.033 ms | 1.161 ms | 1.541 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.23x | 0.75x |
| `varint_codec` | `idiomatic` | 4.531 ms | 6.606 ms | 4.661 ms | 8.285 ms | 23.057 ms | 5.840 ms | 5.444 ms | 1.29x | 0.88x | 1.25x | 0.70x | 0.25x | 1.07x |
| `varint_codec` | `optimized` | 7.839 ms | 8.247 ms | 7.843 ms | 8.248 ms | 25.257 ms | 8.782 ms | 9.230 ms | 1.12x | 1.06x | 1.12x | 1.06x | 0.35x | 0.95x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.662 ms | 1.667 ms | 1.677 ms | 12.702 ms | 1.866 ms | 1.378 ms | 1.12x | 1.12x | 1.12x | 1.11x | 0.15x | 1.35x |
| `utf8_count` | `optimized` | 1.647 ms | 1.662 ms | 4.805 ms | 1.015 ms | 101.783 ms | 1.196 ms | 1.376 ms | 0.73x | 0.72x | 0.25x | 1.18x | 0.01x | 0.87x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.699 ms | 4.247 ms | 3.078 ms | 9.010 ms | 7.251 ms | 3.181 ms | 3.171 ms | 0.86x | 0.75x | 1.03x | 0.35x | 0.44x | 1.00x |
| `knapsack_dp` | `optimized` | 2.948 ms | 4.247 ms | 1.427 ms | 6.558 ms | 12.837 ms | 1.885 ms | 2.432 ms | 0.64x | 0.44x | 1.32x | 0.29x | 0.15x | 0.78x |
| `edit_distance` | `idiomatic` | 4.017 ms | 2.810 ms | 3.957 ms | 3.942 ms | 19.612 ms | 3.063 ms | 2.867 ms | 0.76x | 1.09x | 0.77x | 0.78x | 0.16x | 1.07x |
| `edit_distance` | `optimized` | 101.04 us | 92.77 us | 100.84 us | 100.34 us | 532.48 us | 75.25 us | 94.51 us | 0.74x | 0.81x | 0.75x | 0.75x | 0.14x | 0.80x |
| `nqueens_bt` | `idiomatic` | 102.841 ms | 104.545 ms | 85.637 ms | 93.805 ms | 401.136 ms | 118.760 ms | 210.458 ms | 1.15x | 1.14x | 1.39x | 1.27x | 0.30x | 0.56x |
| `nqueens_bt` | `optimized` | 9.978 ms | 9.319 ms | 10.203 ms | 750.0 ns | 32.794 ms | 9.221 ms | 12.233 ms | 0.92x | 0.99x | 0.90x | 12294.68x | 0.28x | 0.75x |
| `astar_grid` | `idiomatic` | 7.614 ms | 6.013 ms | 7.272 ms | 23.536 ms | 57.934 ms | 14.022 ms | 9.865 ms | 1.84x | 2.33x | 1.93x | 0.60x | 0.24x | 1.42x |
| `astar_grid` | `optimized` | 5.591 ms | 5.330 ms | 5.607 ms | 15.132 ms | 28.212 ms | 2.892 ms | 7.286 ms | 0.52x | 0.54x | 0.52x | 0.19x | 0.10x | 0.40x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.156 ms | 10.086 ms | 9.306 ms | 16.365 ms | 58.169 ms | 12.342 ms | 9.901 ms | 1.22x | 1.22x | 1.33x | 0.75x | 0.21x | 1.25x |
| `huffman_codec` | `optimized` | 2.312 ms | 2.308 ms | 2.306 ms | 4.581 ms | 15.006 ms | 1.760 ms | 2.748 ms | 0.76x | 0.76x | 0.76x | 0.38x | 0.12x | 0.64x |
| `hex_codec` | `idiomatic` | 22.862 ms | 21.331 ms | 21.415 ms | 16.021 ms | 92.092 ms | 22.083 ms | 19.731 ms | 0.97x | 1.04x | 1.03x | 1.38x | 0.24x | 1.12x |
| `hex_codec` | `optimized` | 9.615 ms | 9.274 ms | 9.717 ms | 15.771 ms | 44.644 ms | 3.515 ms | 7.537 ms | 0.37x | 0.38x | 0.36x | 0.22x | 0.08x | 0.47x |
| `glob_match` | `idiomatic` | 594.696 ms | 925.501 ms | 853.788 ms | 1.242 s | 3.393 s | 959.830 ms | 901.248 ms | 1.61x | 1.04x | 1.12x | 0.77x | 0.28x | 1.07x |
| `glob_match` | `optimized` | 14.501 ms | 10.778 ms | 11.880 ms | 14.291 ms | 56.743 ms | 2.474 ms | 13.612 ms | 0.17x | 0.23x | 0.21x | 0.17x | 0.04x | 0.18x |
| `ip_cidr_match` | `idiomatic` | 22.472 ms | 24.347 ms | 23.566 ms | 45.619 ms | 110.807 ms | 27.418 ms | 25.529 ms | 1.22x | 1.13x | 1.16x | 0.60x | 0.25x | 1.07x |
| `ip_cidr_match` | `optimized` | 3.677 ms | 3.582 ms | 3.414 ms | 4.621 ms | 10.887 ms | 3.205 ms | 3.240 ms | 0.87x | 0.89x | 0.94x | 0.69x | 0.29x | 0.99x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.095 ms | 11.123 ms | 30.176 ms | 51.047 ms | 64.737 ms | 13.489 ms | 12.838 ms | 1.22x | 1.21x | 0.45x | 0.26x | 0.21x | 1.05x |
| `convex_hull` | `optimized` | 2.272 ms | 2.308 ms | 2.663 ms | 3.848 ms | 10.933 ms | 1.503 ms | 2.149 ms | 0.66x | 0.65x | 0.56x | 0.39x | 0.14x | 0.70x |
| `aabb_broadphase` | `idiomatic` | 11.218 ms | 12.076 ms | 10.085 ms | 23.905 ms | 51.005 ms | 10.181 ms | 12.581 ms | 0.91x | 0.84x | 1.01x | 0.43x | 0.20x | 0.81x |
| `aabb_broadphase` | `optimized` | 442.82 us | 313.27 us | 418.94 us | 534.81 us | 1.549 ms | 227.98 us | 481.37 us | 0.51x | 0.73x | 0.54x | 0.43x | 0.15x | 0.47x |
| `kdtree_nn` | `idiomatic` | 279.836 ms | 301.687 ms | 271.999 ms | 434.522 ms | 1.153 s | 587.187 ms | 319.267 ms | 2.10x | 1.95x | 2.16x | 1.35x | 0.51x | 1.84x |
| `kdtree_nn` | `optimized` | 7.438 ms | 8.273 ms | 7.326 ms | 10.630 ms | 39.346 ms | 4.080 ms | 7.533 ms | 0.55x | 0.49x | 0.56x | 0.38x | 0.10x | 0.54x |
| `triangle_raster` | `idiomatic` | 11.234 ms | 12.718 ms | 12.150 ms | 18.984 ms | 185.717 ms | 12.642 ms | 12.171 ms | 1.13x | 0.99x | 1.04x | 0.67x | 0.07x | 1.04x |
| `triangle_raster` | `optimized` | 11.294 ms | 12.722 ms | 32.095 ms | 37.316 ms | 94.884 ms | 6.210 ms | 11.959 ms | 0.55x | 0.49x | 0.19x | 0.17x | 0.07x | 0.52x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.346 ms | 12.795 ms | 11.338 ms | 35.225 ms | 82.457 ms | 17.351 ms | 18.350 ms | 1.53x | 1.36x | 1.53x | 0.49x | 0.21x | 0.95x |
| `bigint_mul` | `optimized` | 5.675 ms | 5.069 ms | 5.686 ms | 41.019 ms | 59.481 ms | 4.713 ms | 7.336 ms | 0.83x | 0.93x | 0.83x | 0.11x | 0.08x | 0.64x |
| `game_of_life` | `idiomatic` | 120.235 ms | 161.325 ms | 105.003 ms | 108.095 ms | 888.353 ms | 103.681 ms | 142.080 ms | 0.86x | 0.64x | 0.99x | 0.96x | 0.12x | 0.73x |
| `game_of_life` | `optimized` | 2.526 ms | 1.935 ms | 2.526 ms | 4.413 ms | 24.704 ms | 2.379 ms | 2.428 ms | 0.94x | 1.23x | 0.94x | 0.54x | 0.10x | 0.98x |
| `sparse_spmv` | `idiomatic` | 109.194 ms | 139.730 ms | 127.016 ms | 385.556 ms | 4.734 s | 136.615 ms | 110.226 ms | 1.25x | 0.98x | 1.08x | 0.35x | 0.03x | 1.24x |
| `sparse_spmv` | `optimized` | 34.487 ms | 139.906 ms | 33.252 ms | 122.709 ms | 4.607 s | 7.528 ms | 35.010 ms | 0.22x | 0.05x | 0.23x | 0.06x | 0.00x | 0.22x |
| `bloom_filter` | `idiomatic` | 6.985 ms | 6.717 ms | 6.755 ms | 14.253 ms | 64.157 ms | 9.993 ms | 11.805 ms | 1.43x | 1.49x | 1.48x | 0.70x | 0.16x | 0.85x |
| `bloom_filter` | `optimized` | 5.829 ms | 4.437 ms | 5.567 ms | 22.703 ms | 92.008 ms | 7.973 ms | 9.354 ms | 1.37x | 1.80x | 1.43x | 0.35x | 0.09x | 0.85x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 7.611 ms | 6.135 ms | 5.758 ms | 10.273 ms | 22.433 ms | 6.393 ms | 5.285 ms | 0.84x | 1.04x | 1.11x | 0.62x | 0.28x | 1.21x |
| `aho_corasick` | `optimized` | 2.421 ms | 2.821 ms | 2.343 ms | 5.187 ms | 9.280 ms | 2.932 ms | 2.823 ms | 1.21x | 1.04x | 1.25x | 0.57x | 0.32x | 1.04x |
| `suffix_array` | `idiomatic` | 15.573 ms | 15.934 ms | 15.710 ms | 28.719 ms | 42.941 ms | 16.847 ms | 14.214 ms | 1.08x | 1.06x | 1.07x | 0.59x | 0.39x | 1.19x |
| `suffix_array` | `optimized` | 10.517 ms | 10.320 ms | 10.349 ms | 18.197 ms | 26.471 ms | 10.441 ms | 10.845 ms | 0.99x | 1.01x | 1.01x | 0.57x | 0.39x | 0.96x |
| `regex_nfa` | `idiomatic` | 36.928 ms | 43.201 ms | 33.771 ms | 78.385 ms | 128.693 ms | 101.831 ms | 44.242 ms | 2.76x | 2.36x | 3.02x | 1.30x | 0.79x | 2.30x |
| `regex_nfa` | `optimized` | 2.416 ms | 2.364 ms | 2.414 ms | 5.408 ms | 14.231 ms | 2.741 ms | 2.271 ms | 1.13x | 1.16x | 1.14x | 0.51x | 0.19x | 1.21x |
| `sat_dpll` | `idiomatic` | 32.729 ms | 26.030 ms | 32.703 ms | 69.221 ms | 168.686 ms | 29.583 ms | 30.034 ms | 0.90x | 1.14x | 0.90x | 0.43x | 0.18x | 0.98x |
| `sat_dpll` | `optimized` | 3.935 ms | 3.277 ms | 3.264 ms | 9.689 ms | 18.577 ms | 6.846 ms | 4.388 ms | 1.74x | 2.09x | 2.10x | 0.71x | 0.37x | 1.56x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 15.176 ms | 18.025 ms | 16.645 ms | 44.310 ms | 1.927 s | 19.126 ms | 18.613 ms | 1.26x | 1.06x | 1.15x | 0.43x | 0.01x | 1.03x |
| `bilateral_grid` | `optimized` | 7.477 ms | 7.625 ms | 8.214 ms | 17.380 ms | 42.470 ms | 11.795 ms | 11.849 ms | 1.58x | 1.55x | 1.44x | 0.68x | 0.28x | 1.00x |
| `camera_pipe` | `idiomatic` | 21.139 ms | 18.248 ms | 23.226 ms | 22.409 ms | 254.605 ms | 56.458 ms | 29.409 ms | 2.67x | 3.09x | 2.43x | 2.52x | 0.22x | 1.92x |
| `camera_pipe` | `optimized` | 16.202 ms | 16.598 ms | 16.626 ms | 21.320 ms | 141.847 ms | 51.490 ms | 18.316 ms | 3.18x | 3.10x | 3.10x | 2.42x | 0.36x | 2.81x |
| `nl_means` | `idiomatic` | 93.448 ms | 92.365 ms | 96.098 ms | 228.069 ms | 6.177 s | 110.172 ms | 105.461 ms | 1.18x | 1.19x | 1.15x | 0.48x | 0.02x | 1.04x |
| `nl_means` | `optimized` | 59.925 ms | 64.789 ms | 36.637 ms | 138.473 ms | 4.329 s | 69.638 ms | 69.825 ms | 1.16x | 1.07x | 1.90x | 0.50x | 0.02x | 1.00x |
| `jacobi_2d` | `idiomatic` | 123.133 ms | 128.473 ms | 126.284 ms | 357.855 ms | 8.063 s | 129.245 ms | 120.598 ms | 1.05x | 1.01x | 1.02x | 0.36x | 0.02x | 1.07x |
| `jacobi_2d` | `optimized` | 109.741 ms | 109.025 ms | 52.071 ms | 341.804 ms | 8.064 s | 132.223 ms | 117.532 ms | 1.20x | 1.21x | 2.54x | 0.39x | 0.02x | 1.12x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 3.853 ms | 3.303 ms | 3.680 ms | 7.131 ms | 62.328 ms | 9.782 ms | 3.645 ms | 2.54x | 2.96x | 2.66x | 1.37x | 0.16x | 2.68x |
| `blake3` | `optimized` | 3.567 ms | 3.267 ms | 12.148 ms | 3.526 ms | 52.688 ms | 5.958 ms | 2.843 ms | 1.67x | 1.82x | 0.49x | 1.69x | 0.11x | 2.10x |
| `bedcov` | `idiomatic` | 29.991 ms | 35.024 ms | 34.200 ms | 55.292 ms | 173.113 ms | 58.429 ms | 53.567 ms | 1.95x | 1.67x | 1.71x | 1.06x | 0.34x | 1.09x |
| `bedcov` | `optimized` | 29.805 ms | 27.709 ms | 28.645 ms | 37.863 ms | 93.227 ms | 35.670 ms | 35.370 ms | 1.20x | 1.29x | 1.25x | 0.94x | 0.38x | 1.01x |
| `gorilla` | `idiomatic` | 13.039 ms | 8.658 ms | 10.386 ms | 20.840 ms | 83.246 ms | 12.999 ms | 12.461 ms | 1.00x | 1.50x | 1.25x | 0.62x | 0.16x | 1.04x |
| `gorilla` | `optimized` | 4.459 ms | 4.207 ms | 4.198 ms | 7.672 ms | 62.037 ms | 6.321 ms | 6.508 ms | 1.42x | 1.50x | 1.51x | 0.82x | 0.10x | 0.97x |
| `fannkuch_redux` | `idiomatic` | 10.806 ms | 6.423 ms | 12.390 ms | 3.458 ms | 24.331 ms | 6.104 ms | 5.120 ms | 0.56x | 0.95x | 0.49x | 1.77x | 0.25x | 1.19x |
| `fannkuch_redux` | `optimized` | 4.424 ms | 3.583 ms | 4.287 ms | 2.829 ms | 17.598 ms | 4.105 ms | 4.405 ms | 0.93x | 1.15x | 0.96x | 1.45x | 0.23x | 0.93x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 6.257 ms | 12.441 ms | 7.823 ms | 17.715 ms | 100.884 ms | 28.849 ms | 13.022 ms | 4.61x | 2.32x | 3.69x | 1.63x | 0.29x | 2.22x |
| `richards` | `optimized` | 6.970 ms | 10.045 ms | 10.325 ms | 8.682 ms | 53.586 ms | 10.128 ms | 10.512 ms | 1.45x | 1.01x | 0.98x | 1.17x | 0.19x | 0.96x |
| `havlak` | `idiomatic` | 16.159 ms | 27.182 ms | 14.502 ms | 8.778 ms | 44.259 ms | 11.699 ms | 19.675 ms | 0.72x | 0.43x | 0.81x | 1.33x | 0.26x | 0.59x |
| `havlak` | `optimized` | 6.332 ms | 4.874 ms | 6.771 ms | 10.168 ms | 19.563 ms | 10.515 ms | 6.382 ms | 1.66x | 2.16x | 1.55x | 1.03x | 0.54x | 1.65x |
| `conjugate_gradient` | `idiomatic` | 47.604 ms | 67.672 ms | 63.105 ms | 181.166 ms | 3.007 s | 48.013 ms | 55.242 ms | 1.01x | 0.71x | 0.76x | 0.27x | 0.02x | 0.87x |
| `conjugate_gradient` | `optimized` | 40.538 ms | 50.070 ms | 44.174 ms | 137.191 ms | 3.096 s | 47.157 ms | 47.355 ms | 1.16x | 0.94x | 1.07x | 0.34x | 0.02x | 1.00x |
| `factor_rho` | `idiomatic` | 15.554 ms | 15.655 ms | 15.542 ms | 15.706 ms | 22.270 ms | 17.184 ms | 16.709 ms | 1.10x | 1.10x | 1.11x | 1.09x | 0.77x | 1.03x |
| `factor_rho` | `optimized` | 8.050 ms | 7.942 ms | 7.990 ms | 11.402 ms | 26.890 ms | 7.242 ms | 7.271 ms | 0.90x | 0.91x | 0.91x | 0.64x | 0.27x | 1.00x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, ultra, dew, dew_cc).
