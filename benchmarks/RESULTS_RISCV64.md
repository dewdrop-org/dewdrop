# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, ultra, dew, dew_cc, dew_rs, dew_zig, dew_k1. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `sifive,u74-mc (1500000 kHz)`
- **C**: `clang version 22.1.8` (`zig cc -target riscv64-linux-musl -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`--target riscv64gc-unknown-linux-musl -C opt-level=3 -C lto=fat -C codegen-units=1 -C target-feature=+crt-static`)
- **Zig**: `0.17.1` (`zig build-exe -target riscv64-linux-musl -OReleaseFast`)
- **Goose**: `goose v2026.6 (runtime 7dae532b125a)` (`goose build -O2` via `zig cc -target riscv64-linux-musl`, upstream release)
- **UltraLang**: `ultralang v0.83.0` (`ultrac build --native --target linux-riscv64`, static zero-libc RV64)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=riscv64 --os=linux` (RV64GC, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=riscv64 --os=linux` (direct-to-SSA C99 + pure-Dew libc, static zero-libc Linux binary)
- **Dewdrop Rust**: Self-hosted `build/dew build --opt=release --target=riscv64 --os=linux` (direct-to-SSA Rust + `stdlib/rust_rt.dew`, static zero-libc Linux binary)
- **Dewdrop Zig**: Self-hosted `build/dew build --opt=release --zig-lib-dir <zig/lib> --target=riscv64 --os=linux` (direct-to-SSA Zig 0.17.1 + `stdlib/zig_rt.dew`, static zero-libc Linux binary)
- **Dewdrop K1**: Self-hosted `build/dew build --opt=release --target=riscv64 --os=linux` (direct-to-SSA K1 + `stdlib/k1_rt.dew`, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 3. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 0.9266× | 64 |
| Rust | 131 | 0.8596× | 68 |
| Zig | 131 | 0.8966× | 63 |
| Upstream Goose | 131 | 0.6637× | 100 |
| UltraLang | 131 | 0.1122× | 131 |
| Dewdrop C (`dew cc`) | 131 | 0.8498× | 78 |
| Dewdrop Rust | 131 | 0.4157× | 121 |
| Dewdrop Zig | 131 | 0.2351× | 127 |
| Dewdrop K1 | 131 | 0.4259× | 122 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.08x | 1.03x | 1.40x | 8.26x | 0.93x | 1.09x | 2.23x | 3.94x | 2.18x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.06x | 1.68x | 8.23x | 1.14x | 1.11x | 2.28x | 3.55x | 1.73x |
| Best-Case Optimized | 64 | 1.00x | 1.08x | 1.00x | 1.15x | 8.29x | 0.75x | 1.07x | 2.18x | 4.39x | 2.77x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 0.81x | 1.13x | 112.44x | 0.65x | 1.11x | 1.60x | 3.82x | 3.57x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.10x | 1.07x | 1.42x | 16.22x | 0.74x | 1.08x | 4.75x | 9.66x | 2.87x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.06x | 1.13x | 1.09x | 6.19x | 0.98x | 1.07x | 2.08x | 4.79x | 1.91x |
| Sorting & Substring Search | 8 | 1.00x | 1.04x | 1.40x | 1.80x | 2.37x | 0.85x | 1.27x | 1.49x | 5.07x | 1.60x |
| Graph Algorithms | 6 | 1.00x | 1.05x | 1.16x | 2.44x | 3.53x | 1.02x | 1.06x | 1.65x | 2.49x | 1.62x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.04x | 1.88x | 2.55x | 0.74x | 1.10x | 1.83x | 5.30x | 1.70x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 0.80x | 0.46x | 11.75x | 0.69x | 0.95x | 2.32x | 5.70x | 4.13x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.08x | 1.14x | 1.26x | 6.66x | 0.99x | 0.99x | 4.16x | 4.28x | 1.32x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 0.87x | 0.48x | 4.25x | 0.87x | 1.09x | 1.61x | 3.50x | 2.68x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.45x | 4.67x | 0.75x | 1.01x | 3.29x | 1.91x | 1.23x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.02x | 1.29x | 1.99x | 5.83x | 0.85x | 1.07x | 1.39x | 4.87x | 2.18x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.18x | 0.99x | 2.77x | 16.10x | 0.93x | 1.26x | 2.10x | 2.57x | 2.13x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 0.96x | 0.93x | 1.97x | 3.75x | 1.23x | 0.98x | 1.55x | 2.20x | 1.81x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.02x | 0.90x | 2.17x | 33.91x | 1.52x | 1.20x | 2.27x | 3.58x | 2.17x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 0.84x | 1.14x | 1.12x | 6.55x | 1.28x | 1.01x | 3.67x | 5.49x | 3.61x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.27x | 1.13x | 1.66x | 8.41x | 1.33x | 1.23x | 2.85x | 2.67x | 2.17x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size | Dewdrop Rust Build / Size | Dewdrop Zig Build / Size | Dewdrop K1 Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 29 ms / 1672.5 KiB | 3975 ms / 2767.7 KiB | 1626 ms / 1493.4 KiB | 1124 ms / 2488.3 KiB | 34 ms / 140.2 KiB | 110 ms / 250.5 KiB | 79 ms / 135.9 KiB | 57 ms / 128.1 KiB | 1295 ms / 597.0 KiB | 81 ms / 384.0 KiB |
| `02_int_crypto` | 36 ms / 1721.6 KiB | 3831 ms / 2762.2 KiB | 1707 ms / 1516.6 KiB | 1160 ms / 2499.7 KiB | 24 ms / 180.2 KiB | 112 ms / 230.5 KiB | 92 ms / 140.3 KiB | 72 ms / 136.1 KiB | 1293 ms / 716.4 KiB | 98 ms / 351.7 KiB |
| `03_parsing_codecs` | 31 ms / 1692.3 KiB | 4227 ms / 2785.6 KiB | 3939 ms / 1881.9 KiB | 980 ms / 2476.9 KiB | 11 ms / 105.1 KiB | 129 ms / 242.5 KiB | 84 ms / 140.1 KiB | 56 ms / 144.4 KiB | 1344 ms / 1203.2 KiB | 50 ms / 148.1 KiB |
| `04_sorting_search` | 35 ms / 1670.0 KiB | 4321 ms / 2779.9 KiB | 2129 ms / 1512.8 KiB | 1147 ms / 2511.7 KiB | 8 ms / 68.0 KiB | 174 ms / 397.7 KiB | 75 ms / 132.1 KiB | 38 ms / 132.3 KiB | 1523 ms / 44483.0 KiB | 34 ms / 136.2 KiB |
| `05_graphs` | 32 ms / 1673.6 KiB | 3913 ms / 2765.7 KiB | 1576 ms / 1487.5 KiB | 1283 ms / 2483.7 KiB | 7 ms / 57.1 KiB | 40 ms / 254.5 KiB | 57 ms / 132.0 KiB | 35 ms / 128.2 KiB | 1235 ms / 2574.8 KiB | 26 ms / 115.8 KiB |
| `06_stdlib_collections` | 31 ms / 1696.3 KiB | 4695 ms / 2803.0 KiB | 2026 ms / 1573.3 KiB | 1408 ms / 2509.9 KiB | 11 ms / 81.8 KiB | 51 ms / 286.5 KiB | 78 ms / 148.1 KiB | 41 ms / 148.7 KiB | 1377 ms / 6422.6 KiB | 30 ms / 140.5 KiB |
| `07_numerical_linalg` | 30 ms / 1665.4 KiB | 3947 ms / 2757.4 KiB | 1218 ms / 1386.1 KiB | 1218 ms / 2470.2 KiB | 22 ms / 100.2 KiB | 26 ms / 222.5 KiB | 50 ms / 132.0 KiB | 29 ms / 120.1 KiB | 1278 ms / 4286.1 KiB | 28 ms / 163.8 KiB |
| `08_codecs_hashing` | 36 ms / 1672.5 KiB | 4032 ms / 2775.4 KiB | 1168 ms / 1372.1 KiB | 1177 ms / 2473.1 KiB | 8 ms / 62.7 KiB | 26 ms / 222.5 KiB | 50 ms / 131.9 KiB | 32 ms / 132.0 KiB | 1295 ms / 4752.9 KiB | 27 ms / 111.7 KiB |
| `09_dp_search` | 30 ms / 1680.6 KiB | 4115 ms / 2763.5 KiB | 1382 ms / 1404.1 KiB | 1266 ms / 2492.2 KiB | 7 ms / 59.2 KiB | 33 ms / 226.5 KiB | 48 ms / 132.1 KiB | 38 ms / 128.1 KiB | 1450 ms / 793.3 KiB | 30 ms / 115.9 KiB |
| `10_text_encoding` | 37 ms / 1675.5 KiB | 4186 ms / 2791.4 KiB | 1580 ms / 1437.3 KiB | 2097 ms / 2591.0 KiB | 12 ms / 94.0 KiB | 38 ms / 266.5 KiB | 56 ms / 136.5 KiB | 49 ms / 144.0 KiB | 1452 ms / 230.0 KiB | 33 ms / 131.9 KiB |
| `11_geometry_spatial` | 36 ms / 1677.4 KiB | 3560 ms / 2783.1 KiB | 12104 ms / 5435.9 KiB | 1602 ms / 2549.5 KiB | 17 ms / 79.1 KiB | 41 ms / 290.5 KiB | 53 ms / 131.9 KiB | 46 ms / 136.0 KiB | 1485 ms / 228.5 KiB | 41 ms / 148.0 KiB |
| `12_math_sim` | 36 ms / 1694.0 KiB | 3301 ms / 2767.7 KiB | 1138 ms / 1431.6 KiB | 832 ms / 2482.1 KiB | 24 ms / 123.7 KiB | 28 ms / 242.5 KiB | 50 ms / 136.0 KiB | 46 ms / 136.1 KiB | 1406 ms / 5424.7 KiB | 33 ms / 123.9 KiB |
| `13_automata_sat` | 37 ms / 1690.2 KiB | 2962 ms / 2786.5 KiB | 839 ms / 1399.8 KiB | 1256 ms / 2607.0 KiB | 7 ms / 85.3 KiB | 29 ms / 266.5 KiB | 54 ms / 136.5 KiB | 57 ms / 148.1 KiB | 1384 ms / 1431.3 KiB | 35 ms / 152.0 KiB |
| `14_image_halide` | 35 ms / 1725.9 KiB | 2901 ms / 2777.7 KiB | 1115 ms / 1470.3 KiB | 1092 ms / 2611.5 KiB | 16 ms / 151.2 KiB | 40 ms / 262.5 KiB | 56 ms / 148.1 KiB | 84 ms / 168.1 KiB | 1426 ms / 2740.3 KiB | 52 ms / 204.1 KiB |
| `15_crypto_combinatorics` | 31 ms / 1757.7 KiB | 2716 ms / 2786.7 KiB | 2552 ms / 1740.6 KiB | 1206 ms / 2739.1 KiB | 17 ms / 147.6 KiB | 36 ms / 286.5 KiB | 51 ms / 148.3 KiB | 46 ms / 144.1 KiB | 1424 ms / 3588.3 KiB | 75 ms / 403.9 KiB |
| `16_runtime_dispatch` | 30 ms / 1737.7 KiB | 2692 ms / 2797.6 KiB | 1469 ms / 1617.4 KiB | 1970 ms / 2827.0 KiB | 26 ms / 160.3 KiB | 36 ms / 342.5 KiB | 48 ms / 152.6 KiB | 57 ms / 156.2 KiB | 1353 ms / 576.9 KiB | 56 ms / 184.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.794 ms | 61.615 ms | 67.693 ms | 77.607 ms | 15.319 s | 87.572 ms | 83.317 ms | 93.887 ms | 82.295 ms | 137.320 ms | 1.25x | 1.42x | 1.29x | 1.13x | 0.01x | 1.05x | 0.93x | 1.06x | 0.64x |
| `nbody` | `optimized` | 69.783 ms | 61.613 ms | 68.441 ms | 62.820 ms | 15.270 s | 39.516 ms | 83.319 ms | 93.872 ms | 460.969 ms | 1.073 s | 0.57x | 0.64x | 0.58x | 0.63x | 0.00x | 0.47x | 0.42x | 0.09x | 0.04x |
| `mandelbrot` | `idiomatic` | 98.677 ms | 119.450 ms | 119.457 ms | 119.437 ms | 15.815 s | 98.473 ms | 98.499 ms | 98.591 ms | 122.478 ms | 122.350 ms | 1.00x | 0.82x | 0.82x | 0.82x | 0.01x | 1.00x | 1.00x | 0.80x | 0.80x |
| `mandelbrot` | `optimized` | 9.768 ms | 10.959 ms | 7.037 ms | 6.388 ms | 1.453 s | 7.591 ms | 10.698 ms | 11.034 ms | 287.156 ms | 107.635 ms | 0.78x | 0.69x | 1.08x | 1.19x | 0.01x | 0.71x | 0.69x | 0.03x | 0.07x |
| `matmul` | `idiomatic` | 31.855 ms | 39.833 ms | 40.586 ms | 138.005 ms | 1.776 s | 32.323 ms | 37.456 ms | 39.815 ms | 56.750 ms | 53.942 ms | 1.01x | 0.81x | 0.80x | 0.23x | 0.02x | 0.86x | 0.81x | 0.57x | 0.60x |
| `matmul` | `optimized` | 31.824 ms | 39.861 ms | 9.368 ms | 34.537 ms | 1.774 s | 5.516 ms | 36.769 ms | 39.809 ms | 202.940 ms | 98.352 ms | 0.17x | 0.14x | 0.59x | 0.16x | 0.00x | 0.15x | 0.14x | 0.03x | 0.06x |
| `spectral_norm` | `idiomatic` | 273.455 ms | 309.766 ms | 303.368 ms | 321.482 ms | 17.844 s | 267.111 ms | 299.101 ms | 344.015 ms | 346.154 ms | 333.364 ms | 0.98x | 0.86x | 0.88x | 0.83x | 0.01x | 0.89x | 0.78x | 0.77x | 0.80x |
| `spectral_norm` | `optimized` | 273.485 ms | 309.752 ms | 259.263 ms | 297.827 ms | 14.682 s | 50.185 ms | 299.088 ms | 344.008 ms | 594.782 ms | 845.955 ms | 0.18x | 0.16x | 0.19x | 0.17x | 0.00x | 0.17x | 0.15x | 0.08x | 0.06x |
| `raytrace_spheres` | `idiomatic` | 12.098 ms | 10.918 ms | 11.086 ms | 13.784 ms | 2.658 s | 12.169 ms | 12.803 ms | 56.316 ms | 63.151 ms | 62.560 ms | 1.01x | 1.11x | 1.10x | 0.88x | 0.00x | 0.95x | 0.22x | 0.19x | 0.19x |
| `raytrace_spheres` | `optimized` | 12.097 ms | 10.918 ms | 5.129 ms | 7.582 ms | 1.427 s | 9.543 ms | 12.805 ms | 56.321 ms | 172.201 ms | 95.828 ms | 0.79x | 0.87x | 1.86x | 1.26x | 0.01x | 0.75x | 0.17x | 0.06x | 0.10x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 21.084 ms | 23.380 ms | 19.268 ms | 17.913 ms | 38.091 ms | 17.925 ms | 22.953 ms | 55.490 ms | 28.065 ms | 18.227 ms | 0.85x | 0.77x | 0.93x | 1.00x | 0.47x | 0.78x | 0.32x | 0.64x | 0.98x |
| `sieve` | `optimized` | 5.363 ms | 23.287 ms | 4.608 ms | 4.620 ms | 41.762 ms | 2.293 ms | 9.074 ms | 55.230 ms | 41.828 ms | 6.073 ms | 0.43x | 0.10x | 0.50x | 0.50x | 0.05x | 0.25x | 0.04x | 0.05x | 0.38x |
| `sha256` | `idiomatic` | 8.210 ms | 7.905 ms | 7.843 ms | 7.865 ms | 118.000 ms | 6.081 ms | 6.851 ms | 33.023 ms | 126.301 ms | 13.731 ms | 0.74x | 0.77x | 0.78x | 0.77x | 0.05x | 0.89x | 0.18x | 0.05x | 0.44x |
| `sha256` | `optimized` | 7.613 ms | 6.855 ms | 7.930 ms | 8.111 ms | 194.005 ms | 6.273 ms | 7.634 ms | 56.540 ms | 144.994 ms | 14.150 ms | 0.82x | 0.92x | 0.79x | 0.77x | 0.03x | 0.82x | 0.11x | 0.04x | 0.44x |
| `chacha20` | `idiomatic` | 11.315 ms | 10.802 ms | 11.327 ms | 11.326 ms | 288.340 ms | 8.356 ms | 9.917 ms | 140.039 ms | 348.810 ms | 34.736 ms | 0.74x | 0.77x | 0.74x | 0.74x | 0.03x | 0.84x | 0.06x | 0.02x | 0.24x |
| `chacha20` | `optimized` | 11.314 ms | 10.807 ms | 43.340 ms | 24.132 ms | 138.543 ms | 7.129 ms | 9.917 ms | 140.011 ms | 830.167 ms | 918.698 ms | 0.63x | 0.66x | 0.16x | 0.30x | 0.05x | 0.72x | 0.05x | 0.01x | 0.01x |
| `fft` | `idiomatic` | 2.536 ms | 2.153 ms | 3.000 ms | 9.564 ms | 246.310 ms | 2.957 ms | 3.848 ms | 4.212 ms | 5.734 ms | 3.921 ms | 1.17x | 1.37x | 0.99x | 0.31x | 0.01x | 0.77x | 0.70x | 0.52x | 0.75x |
| `fft` | `optimized` | 3.341 ms | 2.154 ms | 1.679 ms | 9.376 ms | 102.407 ms | 2.478 ms | 3.551 ms | 4.212 ms | 16.246 ms | 12.950 ms | 0.74x | 1.15x | 1.48x | 0.26x | 0.02x | 0.70x | 0.59x | 0.15x | 0.19x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 982.78 us | 1.161 ms | 672.12 us | 1.110 ms | 6.873 ms | 1.099 ms | 1.033 ms | 1.573 ms | 1.710 ms | 1.132 ms | 1.12x | 0.95x | 1.64x | 0.99x | 0.16x | 1.06x | 0.70x | 0.64x | 0.97x |
| `json_parse` | `optimized` | 984.35 us | 1.152 ms | 3.001 ms | 622.52 us | 5.043 ms | 712.67 us | 1.033 ms | 1.571 ms | 46.638 ms | 3.967 ms | 0.72x | 0.62x | 0.24x | 1.14x | 0.14x | 0.69x | 0.45x | 0.02x | 0.18x |
| `csv_parse` | `idiomatic` | 5.933 ms | 5.957 ms | 5.095 ms | 5.416 ms | 29.122 ms | 4.656 ms | 3.954 ms | 9.731 ms | 12.583 ms | 5.274 ms | 0.78x | 0.78x | 0.91x | 0.86x | 0.16x | 1.18x | 0.48x | 0.37x | 0.88x |
| `csv_parse` | `optimized` | 5.934 ms | 5.450 ms | 10.314 ms | 4.092 ms | 17.736 ms | 4.721 ms | 3.955 ms | 9.703 ms | 200.907 ms | 18.419 ms | 0.80x | 0.87x | 0.46x | 1.15x | 0.27x | 1.19x | 0.49x | 0.02x | 0.26x |
| `base64` | `idiomatic` | 2.344 ms | 2.606 ms | 2.313 ms | 3.103 ms | 14.831 ms | 2.738 ms | 3.131 ms | 5.129 ms | 6.242 ms | 3.630 ms | 1.17x | 1.05x | 1.18x | 0.88x | 0.18x | 0.87x | 0.53x | 0.44x | 0.75x |
| `base64` | `optimized` | 2.284 ms | 2.120 ms | 2.338 ms | 2.741 ms | 14.287 ms | 1.578 ms | 1.913 ms | 1.707 ms | 4.458 ms | 3.341 ms | 0.69x | 0.74x | 0.67x | 0.58x | 0.11x | 0.82x | 0.92x | 0.35x | 0.47x |
| `lz_compress` | `idiomatic` | 1.747 ms | 2.430 ms | 1.866 ms | 2.506 ms | 13.422 ms | 2.231 ms | 3.178 ms | 4.202 ms | 4.917 ms | 3.079 ms | 1.28x | 0.92x | 1.20x | 0.89x | 0.17x | 0.70x | 0.53x | 0.45x | 0.72x |
| `lz_compress` | `optimized` | 1.887 ms | 1.978 ms | 1.847 ms | 1.889 ms | 37.470 ms | 2.156 ms | 2.114 ms | 35.549 ms | 37.581 ms | 2.233 ms | 1.14x | 1.09x | 1.17x | 1.14x | 0.06x | 1.02x | 0.06x | 0.06x | 0.97x |
| `expr_eval` | `idiomatic` | 3.824 ms | 3.769 ms | 3.649 ms | 9.428 ms | 15.531 ms | 4.479 ms | 5.513 ms | 7.602 ms | 9.047 ms | 23.545 ms | 1.17x | 1.19x | 1.23x | 0.48x | 0.29x | 0.81x | 0.59x | 0.50x | 0.19x |
| `expr_eval` | `optimized` | 2.589 ms | 2.507 ms | 2.803 ms | 2.530 ms | 16.531 ms | 2.926 ms | 3.304 ms | 3.936 ms | 4.057 ms | 4.505 ms | 1.13x | 1.17x | 1.04x | 1.16x | 0.18x | 0.89x | 0.74x | 0.72x | 0.65x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 153.042 ms | 153.603 ms | 466.053 ms | 755.150 ms | 648.701 ms | 182.026 ms | 174.333 ms | 194.624 ms | 2.319 s | 273.798 ms | 1.19x | 1.19x | 0.39x | 0.24x | 0.28x | 1.04x | 0.94x | 0.08x | 0.66x |
| `sort_u64` | `optimized` | 121.092 ms | 118.973 ms | 125.596 ms | 261.248 ms | 394.713 ms | 130.925 ms | 137.463 ms | 133.833 ms | 213.970 ms | 187.711 ms | 1.08x | 1.10x | 1.04x | 0.50x | 0.33x | 0.95x | 0.98x | 0.61x | 0.70x |
| `sort_u32` | `idiomatic` | 122.487 ms | 123.093 ms | 274.272 ms | 383.140 ms | 667.231 ms | 157.995 ms | 153.284 ms | 171.293 ms | 1.990 s | 257.367 ms | 1.29x | 1.28x | 0.58x | 0.41x | 0.24x | 1.03x | 0.92x | 0.08x | 0.61x |
| `sort_u32` | `optimized` | 123.947 ms | 121.627 ms | 124.698 ms | 151.088 ms | 333.291 ms | 137.013 ms | 125.474 ms | 129.487 ms | 150.550 ms | 191.704 ms | 1.11x | 1.13x | 1.10x | 0.91x | 0.41x | 1.09x | 1.06x | 0.91x | 0.71x |
| `binary_search` | `idiomatic` | 73.668 ms | 72.317 ms | 72.391 ms | 94.185 ms | 94.788 ms | 75.117 ms | 76.073 ms | 77.157 ms | 80.387 ms | 79.664 ms | 1.02x | 1.04x | 1.04x | 0.80x | 0.79x | 0.99x | 0.97x | 0.93x | 0.94x |
| `binary_search` | `optimized` | 71.947 ms | 71.683 ms | 72.267 ms | 95.282 ms | 90.130 ms | 46.801 ms | 74.829 ms | 75.458 ms | 80.689 ms | 79.735 ms | 0.65x | 0.65x | 0.65x | 0.49x | 0.52x | 0.63x | 0.62x | 0.58x | 0.59x |
| `string_search` | `idiomatic` | 31.450 ms | 36.729 ms | 31.000 ms | 29.952 ms | 94.498 ms | 34.369 ms | 61.742 ms | 102.403 ms | 473.327 ms | 39.402 ms | 1.09x | 0.94x | 1.11x | 1.15x | 0.36x | 0.56x | 0.34x | 0.07x | 0.87x |
| `string_search` | `optimized` | 31.046 ms | 37.206 ms | 65.265 ms | 52.290 ms | 31.312 ms | 6.658 ms | 61.735 ms | 102.398 ms | 1.402 s | 99.895 ms | 0.21x | 0.18x | 0.10x | 0.13x | 0.21x | 0.11x | 0.07x | 0.00x | 0.07x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.452 ms | 5.498 ms | 4.419 ms | 17.602 ms | 15.925 ms | 6.662 ms | 4.605 ms | 11.212 ms | 9.598 ms | 10.216 ms | 1.50x | 1.21x | 1.51x | 0.38x | 0.42x | 1.45x | 0.59x | 0.69x | 0.65x |
| `dijkstra` | `optimized` | 3.640 ms | 3.580 ms | 3.587 ms | 9.527 ms | 11.094 ms | 2.195 ms | 4.017 ms | 4.012 ms | 5.788 ms | 5.630 ms | 0.60x | 0.61x | 0.61x | 0.23x | 0.20x | 0.55x | 0.55x | 0.38x | 0.39x |
| `kruskal_mst` | `idiomatic` | 8.283 ms | 8.583 ms | 26.459 ms | 39.257 ms | 32.905 ms | 10.572 ms | 9.666 ms | 14.724 ms | 124.541 ms | 15.856 ms | 1.28x | 1.23x | 0.40x | 0.27x | 0.32x | 1.09x | 0.72x | 0.08x | 0.67x |
| `kruskal_mst` | `optimized` | 4.766 ms | 4.834 ms | 5.022 ms | 9.338 ms | 16.071 ms | 4.342 ms | 5.061 ms | 5.701 ms | 6.444 ms | 7.951 ms | 0.91x | 0.90x | 0.86x | 0.46x | 0.27x | 0.86x | 0.76x | 0.67x | 0.55x |
| `graph_scc_bfs` | `idiomatic` | 4.271 ms | 4.655 ms | 3.368 ms | 5.269 ms | 14.492 ms | 4.464 ms | 3.800 ms | 11.199 ms | 7.777 ms | 5.138 ms | 1.05x | 0.96x | 1.33x | 0.85x | 0.31x | 1.17x | 0.40x | 0.57x | 0.87x |
| `graph_scc_bfs` | `optimized` | 2.109 ms | 2.034 ms | 1.950 ms | 3.762 ms | 8.285 ms | 2.123 ms | 2.374 ms | 2.741 ms | 3.983 ms | 2.839 ms | 1.01x | 1.04x | 1.09x | 0.56x | 0.26x | 0.89x | 0.77x | 0.53x | 0.75x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 39.480 ms | 28.621 ms | 31.804 ms | 44.982 ms | 58.946 ms | 26.720 ms | 34.965 ms | 56.666 ms | 1.115 s | 66.147 ms | 0.68x | 0.93x | 0.84x | 0.59x | 0.45x | 0.76x | 0.47x | 0.02x | 0.40x |
| `hashmap_u64` | `optimized` | 23.375 ms | 23.550 ms | 23.256 ms | 30.801 ms | 35.704 ms | 14.234 ms | 24.189 ms | 23.443 ms | 25.410 ms | 25.432 ms | 0.61x | 0.60x | 0.61x | 0.46x | 0.40x | 0.59x | 0.61x | 0.56x | 0.56x |
| `hashmap_str` | `idiomatic` | 6.822 ms | 24.470 ms | 7.153 ms | 8.981 ms | 15.096 ms | 8.186 ms | 7.721 ms | 14.638 ms | 551.118 ms | 22.347 ms | 1.20x | 0.33x | 1.14x | 0.91x | 0.54x | 1.06x | 0.56x | 0.01x | 0.37x |
| `hashmap_str` | `optimized` | 2.320 ms | 2.220 ms | 2.252 ms | 4.751 ms | 7.025 ms | 1.524 ms | 1.786 ms | 1.875 ms | 2.356 ms | 2.510 ms | 0.66x | 0.69x | 0.68x | 0.32x | 0.22x | 0.85x | 0.81x | 0.65x | 0.61x |
| `btree_ordered` | `stdlib` | 21.497 ms | 25.697 ms | 20.253 ms | 52.118 ms | 75.851 ms | 41.353 ms | 31.482 ms | 36.974 ms | 44.495 ms | 49.508 ms | 1.92x | 1.61x | 2.04x | 0.79x | 0.55x | 1.31x | 1.12x | 0.93x | 0.84x |
| `bitset_ops` | `idiomatic` | 21.579 ms | 24.135 ms | 21.528 ms | 36.472 ms | 59.122 ms | 17.233 ms | 28.467 ms | 26.267 ms | 43.071 ms | 20.726 ms | 0.80x | 0.71x | 0.80x | 0.47x | 0.29x | 0.61x | 0.66x | 0.40x | 0.83x |
| `bitset_ops` | `optimized` | 2.252 ms | 24.064 ms | 1.932 ms | 8.641 ms | 11.617 ms | 94.99 us | 2.836 ms | 26.256 ms | 8.532 ms | 9.248 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.01x | 0.03x | 0.00x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 7.589 ms | 12.783 ms | 17.086 ms | 16.475 ms | 24.564 ms | 14.154 ms | 9.424 ms | 23.680 ms | 441.074 ms | 12.208 ms | 1.87x | 1.11x | 0.83x | 0.86x | 0.58x | 1.50x | 0.60x | 0.03x | 1.16x |
| `fenwick_tree` | `stdlib` | 27.805 ms | 27.553 ms | 27.423 ms | 58.903 ms | 50.965 ms | 45.367 ms | 27.661 ms | 33.157 ms | 40.348 ms | 34.450 ms | 1.63x | 1.65x | 1.65x | 0.77x | 0.89x | 1.64x | 1.37x | 1.12x | 1.32x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.503 ms | 11.608 ms | 11.260 ms | 32.502 ms | 671.243 ms | 8.329 ms | 11.695 ms | 11.038 ms | 17.297 ms | 15.628 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.01x | 0.71x | 0.75x | 0.48x | 0.53x |
| `lu_solve` | `optimized` | 7.872 ms | 11.595 ms | 3.772 ms | 25.912 ms | 642.558 ms | 5.848 ms | 9.074 ms | 11.079 ms | 63.826 ms | 34.398 ms | 0.74x | 0.50x | 1.55x | 0.23x | 0.01x | 0.64x | 0.53x | 0.09x | 0.17x |
| `conv2d_blur` | `idiomatic` | 10.316 ms | 9.841 ms | 10.732 ms | 34.881 ms | 89.868 ms | 9.195 ms | 11.101 ms | 31.616 ms | 59.471 ms | 27.465 ms | 0.89x | 0.93x | 0.86x | 0.26x | 0.10x | 0.83x | 0.29x | 0.15x | 0.33x |
| `conv2d_blur` | `optimized` | 8.164 ms | 9.844 ms | 5.909 ms | 19.375 ms | 41.097 ms | 10.354 ms | 9.338 ms | 31.389 ms | 899.400 ms | 122.222 ms | 1.27x | 1.05x | 1.75x | 0.53x | 0.25x | 1.11x | 0.33x | 0.01x | 0.08x |
| `prefix_hist` | `idiomatic` | 12.043 ms | 5.813 ms | 6.699 ms | 7.094 ms | 10.788 ms | 4.604 ms | 4.307 ms | 16.826 ms | 8.853 ms | 6.864 ms | 0.38x | 0.79x | 0.69x | 0.65x | 0.43x | 1.07x | 0.27x | 0.52x | 0.67x |
| `prefix_hist` | `optimized` | 2.178 ms | 5.823 ms | 2.256 ms | 5.399 ms | 10.308 ms | 2.783 ms | 2.409 ms | 16.019 ms | 15.336 ms | 104.210 ms | 1.28x | 0.48x | 1.23x | 0.52x | 0.27x | 1.16x | 0.17x | 0.18x | 0.03x |
| `monte_carlo_pi` | `idiomatic` | 52.046 ms | 49.383 ms | 52.047 ms | 52.046 ms | 5.722 s | 21.023 ms | 49.211 ms | 100.882 ms | 56.839 ms | 51.082 ms | 0.40x | 0.43x | 0.40x | 0.40x | 0.00x | 0.43x | 0.21x | 0.37x | 0.41x |
| `monte_carlo_pi` | `optimized` | 52.045 ms | 49.380 ms | 31.858 ms | 750.0 ns | 143.334 ms | 17.350 ms | 49.211 ms | 100.883 ms | 984.230 ms | 515.475 ms | 0.33x | 0.35x | 0.54x | 23133.33x | 0.12x | 0.35x | 0.17x | 0.02x | 0.03x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.478 ms | 6.477 ms | 6.477 ms | 11.380 ms | 13.476 ms | 6.136 ms | 6.489 ms | 7.881 ms | 8.589 ms | 8.586 ms | 0.95x | 0.95x | 0.95x | 0.54x | 0.46x | 0.95x | 0.78x | 0.71x | 0.71x |
| `crc32` | `optimized` | 2.977 ms | 2.628 ms | 2.976 ms | 7.622 ms | 28.851 ms | 3.250 ms | 3.356 ms | 7.739 ms | 5.359 ms | 6.358 ms | 1.09x | 1.24x | 1.09x | 0.43x | 0.11x | 0.97x | 0.42x | 0.61x | 0.51x |
| `xxhash64` | `idiomatic` | 2.080 ms | 3.547 ms | 1.992 ms | 2.080 ms | 22.812 ms | 2.977 ms | 2.481 ms | 8.461 ms | 8.827 ms | 2.189 ms | 1.43x | 0.84x | 1.49x | 1.43x | 0.13x | 1.20x | 0.35x | 0.34x | 1.36x |
| `xxhash64` | `optimized` | 2.189 ms | 1.752 ms | 2.211 ms | 2.539 ms | 5.033 ms | 1.161 ms | 1.541 ms | 128.824 ms | 8.252 ms | 1.030 ms | 0.53x | 0.66x | 0.53x | 0.46x | 0.23x | 0.75x | 0.01x | 0.14x | 1.13x |
| `varint_codec` | `idiomatic` | 4.539 ms | 6.606 ms | 4.661 ms | 8.285 ms | 23.057 ms | 5.840 ms | 5.444 ms | 6.367 ms | 7.774 ms | 5.833 ms | 1.29x | 0.88x | 1.25x | 0.70x | 0.25x | 1.07x | 0.92x | 0.75x | 1.00x |
| `varint_codec` | `optimized` | 7.850 ms | 8.247 ms | 7.843 ms | 8.248 ms | 25.257 ms | 8.782 ms | 9.230 ms | 131.259 ms | 143.511 ms | 9.727 ms | 1.12x | 1.06x | 1.12x | 1.06x | 0.35x | 0.95x | 0.07x | 0.06x | 0.90x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.662 ms | 1.667 ms | 1.677 ms | 12.702 ms | 1.866 ms | 1.378 ms | 3.757 ms | 4.370 ms | 2.159 ms | 1.12x | 1.12x | 1.12x | 1.11x | 0.15x | 1.35x | 0.50x | 0.43x | 0.86x |
| `utf8_count` | `optimized` | 1.656 ms | 1.662 ms | 4.805 ms | 1.015 ms | 101.783 ms | 1.196 ms | 1.376 ms | 3.730 ms | 59.103 ms | 5.154 ms | 0.72x | 0.72x | 0.25x | 1.18x | 0.01x | 0.87x | 0.32x | 0.02x | 0.23x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.700 ms | 4.247 ms | 3.078 ms | 9.010 ms | 7.251 ms | 3.181 ms | 3.171 ms | 5.839 ms | 9.116 ms | 7.294 ms | 0.86x | 0.75x | 1.03x | 0.35x | 0.44x | 1.00x | 0.54x | 0.35x | 0.44x |
| `knapsack_dp` | `optimized` | 2.947 ms | 4.247 ms | 1.427 ms | 6.558 ms | 12.837 ms | 1.885 ms | 2.432 ms | 5.841 ms | 247.430 ms | 44.339 ms | 0.64x | 0.44x | 1.32x | 0.29x | 0.15x | 0.78x | 0.32x | 0.01x | 0.04x |
| `edit_distance` | `idiomatic` | 4.018 ms | 2.810 ms | 3.957 ms | 3.942 ms | 19.612 ms | 3.063 ms | 2.867 ms | 5.385 ms | 6.971 ms | 7.696 ms | 0.76x | 1.09x | 0.77x | 0.78x | 0.16x | 1.07x | 0.57x | 0.44x | 0.40x |
| `edit_distance` | `optimized` | 101.16 us | 92.77 us | 100.84 us | 100.34 us | 532.48 us | 75.25 us | 94.51 us | 98.64 us | 133.78 us | 142.90 us | 0.74x | 0.81x | 0.75x | 0.75x | 0.14x | 0.80x | 0.76x | 0.56x | 0.53x |
| `nqueens_bt` | `idiomatic` | 102.828 ms | 104.545 ms | 85.637 ms | 93.805 ms | 401.136 ms | 118.760 ms | 210.458 ms | 213.821 ms | 217.723 ms | 231.026 ms | 1.15x | 1.14x | 1.39x | 1.27x | 0.30x | 0.56x | 0.56x | 0.55x | 0.51x |
| `nqueens_bt` | `optimized` | 9.978 ms | 9.319 ms | 10.203 ms | 750.0 ns | 32.794 ms | 9.221 ms | 12.233 ms | 13.174 ms | 18.240 ms | 34.927 ms | 0.92x | 0.99x | 0.90x | 12294.67x | 0.28x | 0.75x | 0.70x | 0.51x | 0.26x |
| `astar_grid` | `idiomatic` | 7.656 ms | 6.013 ms | 7.272 ms | 23.536 ms | 57.934 ms | 14.022 ms | 9.865 ms | 20.139 ms | 47.894 ms | 18.356 ms | 1.83x | 2.33x | 1.93x | 0.60x | 0.24x | 1.42x | 0.70x | 0.29x | 0.76x |
| `astar_grid` | `optimized` | 5.590 ms | 5.330 ms | 5.607 ms | 15.132 ms | 28.212 ms | 2.892 ms | 7.286 ms | 8.433 ms | 11.035 ms | 9.840 ms | 0.52x | 0.54x | 0.52x | 0.19x | 0.10x | 0.40x | 0.34x | 0.26x | 0.29x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.154 ms | 10.086 ms | 9.306 ms | 16.365 ms | 58.169 ms | 12.342 ms | 9.901 ms | 16.647 ms | 18.785 ms | 13.121 ms | 1.22x | 1.22x | 1.33x | 0.75x | 0.21x | 1.25x | 0.74x | 0.66x | 0.94x |
| `huffman_codec` | `optimized` | 2.313 ms | 2.308 ms | 2.306 ms | 4.581 ms | 15.006 ms | 1.760 ms | 2.748 ms | 4.249 ms | 5.789 ms | 3.337 ms | 0.76x | 0.76x | 0.76x | 0.38x | 0.12x | 0.64x | 0.41x | 0.30x | 0.53x |
| `hex_codec` | `idiomatic` | 22.876 ms | 21.331 ms | 21.415 ms | 16.021 ms | 92.092 ms | 22.083 ms | 19.731 ms | 230.047 ms | 31.992 ms | 22.525 ms | 0.97x | 1.04x | 1.03x | 1.38x | 0.24x | 1.12x | 0.10x | 0.69x | 0.98x |
| `hex_codec` | `optimized` | 9.637 ms | 9.274 ms | 9.717 ms | 15.771 ms | 44.644 ms | 3.515 ms | 7.537 ms | 380.174 ms | 17.732 ms | 9.066 ms | 0.36x | 0.38x | 0.36x | 0.22x | 0.08x | 0.47x | 0.01x | 0.20x | 0.39x |
| `glob_match` | `idiomatic` | 594.654 ms | 925.501 ms | 853.788 ms | 1.242 s | 3.393 s | 959.830 ms | 901.248 ms | 2.433 s | 2.122 s | 956.265 ms | 1.61x | 1.04x | 1.12x | 0.77x | 0.28x | 1.07x | 0.39x | 0.45x | 1.00x |
| `glob_match` | `optimized` | 14.500 ms | 10.778 ms | 11.880 ms | 14.291 ms | 56.743 ms | 2.474 ms | 13.612 ms | 26.838 ms | 27.388 ms | 15.863 ms | 0.17x | 0.23x | 0.21x | 0.17x | 0.04x | 0.18x | 0.09x | 0.09x | 0.16x |
| `ip_cidr_match` | `idiomatic` | 22.468 ms | 24.347 ms | 23.566 ms | 45.619 ms | 110.807 ms | 27.418 ms | 25.529 ms | 36.308 ms | 45.493 ms | 35.898 ms | 1.22x | 1.13x | 1.16x | 0.60x | 0.25x | 1.07x | 0.76x | 0.60x | 0.76x |
| `ip_cidr_match` | `optimized` | 3.679 ms | 3.582 ms | 3.414 ms | 4.621 ms | 10.887 ms | 3.205 ms | 3.240 ms | 3.495 ms | 3.976 ms | 3.854 ms | 0.87x | 0.89x | 0.94x | 0.69x | 0.29x | 0.99x | 0.92x | 0.81x | 0.83x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.090 ms | 11.123 ms | 30.176 ms | 51.047 ms | 64.737 ms | 13.489 ms | 12.838 ms | 17.459 ms | 142.418 ms | 20.611 ms | 1.22x | 1.21x | 0.45x | 0.26x | 0.21x | 1.05x | 0.77x | 0.09x | 0.65x |
| `convex_hull` | `optimized` | 2.273 ms | 2.308 ms | 2.663 ms | 3.848 ms | 10.933 ms | 1.503 ms | 2.149 ms | 1.948 ms | 3.819 ms | 2.430 ms | 0.66x | 0.65x | 0.56x | 0.39x | 0.14x | 0.70x | 0.77x | 0.39x | 0.62x |
| `aabb_broadphase` | `idiomatic` | 11.215 ms | 12.076 ms | 10.085 ms | 23.905 ms | 51.005 ms | 10.181 ms | 12.581 ms | 26.628 ms | 25.408 ms | 21.956 ms | 0.91x | 0.84x | 1.01x | 0.43x | 0.20x | 0.81x | 0.38x | 0.40x | 0.46x |
| `aabb_broadphase` | `optimized` | 443.30 us | 313.27 us | 418.94 us | 534.81 us | 1.549 ms | 227.98 us | 481.37 us | 762.22 us | 790.16 us | 707.16 us | 0.51x | 0.73x | 0.54x | 0.43x | 0.15x | 0.47x | 0.30x | 0.29x | 0.32x |
| `kdtree_nn` | `idiomatic` | 281.896 ms | 301.687 ms | 271.999 ms | 434.522 ms | 1.153 s | 587.187 ms | 319.267 ms | 446.543 ms | 649.882 ms | 531.531 ms | 2.08x | 1.95x | 2.16x | 1.35x | 0.51x | 1.84x | 1.31x | 0.90x | 1.10x |
| `kdtree_nn` | `optimized` | 7.442 ms | 8.273 ms | 7.326 ms | 10.630 ms | 39.346 ms | 4.080 ms | 7.533 ms | 7.497 ms | 15.194 ms | 10.288 ms | 0.55x | 0.49x | 0.56x | 0.38x | 0.10x | 0.54x | 0.54x | 0.27x | 0.40x |
| `triangle_raster` | `idiomatic` | 11.231 ms | 12.718 ms | 12.150 ms | 18.984 ms | 185.717 ms | 12.642 ms | 12.171 ms | 14.319 ms | 156.750 ms | 15.051 ms | 1.13x | 0.99x | 1.04x | 0.67x | 0.07x | 1.04x | 0.88x | 0.08x | 0.84x |
| `triangle_raster` | `optimized` | 11.295 ms | 12.722 ms | 32.095 ms | 37.316 ms | 94.884 ms | 6.210 ms | 11.959 ms | 14.319 ms | 619.972 ms | 265.600 ms | 0.55x | 0.49x | 0.19x | 0.17x | 0.07x | 0.52x | 0.43x | 0.01x | 0.02x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.343 ms | 12.795 ms | 11.338 ms | 35.225 ms | 82.457 ms | 17.351 ms | 18.350 ms | 29.719 ms | 40.933 ms | 26.848 ms | 1.53x | 1.36x | 1.53x | 0.49x | 0.21x | 0.95x | 0.58x | 0.42x | 0.65x |
| `bigint_mul` | `optimized` | 5.676 ms | 5.069 ms | 5.686 ms | 41.019 ms | 59.481 ms | 4.713 ms | 7.336 ms | 7.358 ms | 11.408 ms | 15.181 ms | 0.83x | 0.93x | 0.83x | 0.11x | 0.08x | 0.64x | 0.64x | 0.41x | 0.31x |
| `game_of_life` | `idiomatic` | 120.234 ms | 161.325 ms | 105.003 ms | 108.095 ms | 888.353 ms | 103.681 ms | 142.080 ms | 225.423 ms | 405.368 ms | 134.164 ms | 0.86x | 0.64x | 0.99x | 0.96x | 0.12x | 0.73x | 0.46x | 0.26x | 0.77x |
| `game_of_life` | `optimized` | 2.525 ms | 1.935 ms | 2.526 ms | 4.413 ms | 24.704 ms | 2.379 ms | 2.428 ms | 5.855 ms | 2.876 ms | 2.794 ms | 0.94x | 1.23x | 0.94x | 0.54x | 0.10x | 0.98x | 0.41x | 0.83x | 0.85x |
| `sparse_spmv` | `idiomatic` | 109.894 ms | 139.730 ms | 127.016 ms | 385.556 ms | 4.734 s | 136.615 ms | 110.226 ms | 132.557 ms | 158.208 ms | 184.936 ms | 1.24x | 0.98x | 1.08x | 0.35x | 0.03x | 1.24x | 1.03x | 0.86x | 0.74x |
| `sparse_spmv` | `optimized` | 34.768 ms | 139.906 ms | 33.252 ms | 122.709 ms | 4.607 s | 7.528 ms | 35.010 ms | 132.500 ms | 504.306 ms | 373.785 ms | 0.22x | 0.05x | 0.23x | 0.06x | 0.00x | 0.22x | 0.06x | 0.01x | 0.02x |
| `bloom_filter` | `idiomatic` | 7.015 ms | 6.717 ms | 6.755 ms | 14.253 ms | 64.157 ms | 9.993 ms | 11.805 ms | 16.296 ms | 13.969 ms | 10.566 ms | 1.42x | 1.49x | 1.48x | 0.70x | 0.16x | 0.85x | 0.61x | 0.72x | 0.95x |
| `bloom_filter` | `optimized` | 5.848 ms | 4.437 ms | 5.567 ms | 22.703 ms | 92.008 ms | 7.973 ms | 9.354 ms | 14.100 ms | 9.681 ms | 11.609 ms | 1.36x | 1.80x | 1.43x | 0.35x | 0.09x | 0.85x | 0.57x | 0.82x | 0.69x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 7.655 ms | 6.135 ms | 5.758 ms | 10.273 ms | 22.433 ms | 6.393 ms | 5.285 ms | 10.451 ms | 10.810 ms | 7.517 ms | 0.84x | 1.04x | 1.11x | 0.62x | 0.28x | 1.21x | 0.61x | 0.59x | 0.85x |
| `aho_corasick` | `optimized` | 2.420 ms | 2.821 ms | 2.343 ms | 5.187 ms | 9.280 ms | 2.932 ms | 2.823 ms | 3.166 ms | 3.661 ms | 4.103 ms | 1.21x | 1.04x | 1.25x | 0.57x | 0.32x | 1.04x | 0.93x | 0.80x | 0.71x |
| `suffix_array` | `idiomatic` | 15.566 ms | 15.934 ms | 15.710 ms | 28.719 ms | 42.941 ms | 16.847 ms | 14.214 ms | 22.386 ms | 24.109 ms | 20.087 ms | 1.08x | 1.06x | 1.07x | 0.59x | 0.39x | 1.19x | 0.75x | 0.70x | 0.84x |
| `suffix_array` | `optimized` | 10.532 ms | 10.320 ms | 10.349 ms | 18.197 ms | 26.471 ms | 10.441 ms | 10.845 ms | 10.424 ms | 11.990 ms | 13.355 ms | 0.99x | 1.01x | 1.01x | 0.57x | 0.39x | 0.96x | 1.00x | 0.87x | 0.78x |
| `regex_nfa` | `idiomatic` | 36.992 ms | 43.201 ms | 33.771 ms | 78.385 ms | 128.693 ms | 101.831 ms | 44.242 ms | 216.226 ms | 1.492 s | 186.043 ms | 2.75x | 2.36x | 3.02x | 1.30x | 0.79x | 2.30x | 0.47x | 0.07x | 0.55x |
| `regex_nfa` | `optimized` | 2.416 ms | 2.364 ms | 2.414 ms | 5.408 ms | 14.231 ms | 2.741 ms | 2.271 ms | 2.941 ms | 4.057 ms | 4.113 ms | 1.13x | 1.16x | 1.14x | 0.51x | 0.19x | 1.21x | 0.93x | 0.68x | 0.67x |
| `sat_dpll` | `idiomatic` | 32.733 ms | 26.030 ms | 32.703 ms | 69.221 ms | 168.686 ms | 29.583 ms | 30.034 ms | 48.156 ms | 47.418 ms | 68.031 ms | 0.90x | 1.14x | 0.90x | 0.43x | 0.18x | 0.98x | 0.61x | 0.62x | 0.43x |
| `sat_dpll` | `optimized` | 3.935 ms | 3.277 ms | 3.264 ms | 9.689 ms | 18.577 ms | 6.846 ms | 4.388 ms | 4.903 ms | 5.937 ms | 9.455 ms | 1.74x | 2.09x | 2.10x | 0.71x | 0.37x | 1.56x | 1.40x | 1.15x | 0.72x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 15.198 ms | 18.025 ms | 16.645 ms | 44.310 ms | 1.927 s | 19.126 ms | 18.613 ms | 52.734 ms | 48.605 ms | 36.531 ms | 1.26x | 1.06x | 1.15x | 0.43x | 0.01x | 1.03x | 0.36x | 0.39x | 0.52x |
| `bilateral_grid` | `optimized` | 7.474 ms | 7.625 ms | 8.214 ms | 17.380 ms | 42.470 ms | 11.795 ms | 11.849 ms | 12.254 ms | 45.276 ms | 25.506 ms | 1.58x | 1.55x | 1.44x | 0.68x | 0.28x | 1.00x | 0.96x | 0.26x | 0.46x |
| `camera_pipe` | `idiomatic` | 21.098 ms | 18.248 ms | 23.226 ms | 22.409 ms | 254.605 ms | 56.458 ms | 29.409 ms | 130.239 ms | 213.956 ms | 33.985 ms | 2.68x | 3.09x | 2.43x | 2.52x | 0.22x | 1.92x | 0.43x | 0.26x | 1.66x |
| `camera_pipe` | `optimized` | 16.211 ms | 16.598 ms | 16.626 ms | 21.320 ms | 141.847 ms | 51.490 ms | 18.316 ms | 100.687 ms | 118.585 ms | 24.196 ms | 3.18x | 3.10x | 3.10x | 2.42x | 0.36x | 2.81x | 0.51x | 0.43x | 2.13x |
| `nl_means` | `idiomatic` | 93.484 ms | 92.365 ms | 96.098 ms | 228.069 ms | 6.177 s | 110.172 ms | 105.461 ms | 204.084 ms | 175.834 ms | 110.559 ms | 1.18x | 1.19x | 1.15x | 0.48x | 0.02x | 1.04x | 0.54x | 0.63x | 1.00x |
| `nl_means` | `optimized` | 59.923 ms | 64.789 ms | 36.637 ms | 138.473 ms | 4.329 s | 69.638 ms | 69.825 ms | 73.081 ms | 146.340 ms | 206.210 ms | 1.16x | 1.07x | 1.90x | 0.50x | 0.02x | 1.00x | 0.95x | 0.48x | 0.34x |
| `jacobi_2d` | `idiomatic` | 123.128 ms | 128.473 ms | 126.284 ms | 357.855 ms | 8.063 s | 129.245 ms | 120.598 ms | 137.369 ms | 167.532 ms | 146.631 ms | 1.05x | 1.01x | 1.02x | 0.36x | 0.02x | 1.07x | 0.94x | 0.77x | 0.88x |
| `jacobi_2d` | `optimized` | 109.735 ms | 109.025 ms | 52.071 ms | 341.804 ms | 8.064 s | 132.223 ms | 117.532 ms | 118.080 ms | 327.871 ms | 566.345 ms | 1.20x | 1.21x | 2.54x | 0.39x | 0.02x | 1.12x | 1.12x | 0.40x | 0.23x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 3.855 ms | 3.303 ms | 3.680 ms | 7.131 ms | 62.328 ms | 9.782 ms | 3.645 ms | 36.887 ms | 67.816 ms | 23.136 ms | 2.54x | 2.96x | 2.66x | 1.37x | 0.16x | 2.68x | 0.27x | 0.14x | 0.42x |
| `blake3` | `optimized` | 3.567 ms | 3.267 ms | 12.148 ms | 3.526 ms | 52.688 ms | 5.958 ms | 2.843 ms | 34.099 ms | 179.612 ms | 218.559 ms | 1.67x | 1.82x | 0.49x | 1.69x | 0.11x | 2.10x | 0.17x | 0.03x | 0.03x |
| `bedcov` | `idiomatic` | 30.212 ms | 35.024 ms | 34.200 ms | 55.292 ms | 173.113 ms | 58.429 ms | 53.567 ms | 681.534 ms | 920.201 ms | 167.192 ms | 1.93x | 1.67x | 1.71x | 1.06x | 0.34x | 1.09x | 0.09x | 0.06x | 0.35x |
| `bedcov` | `optimized` | 29.809 ms | 27.709 ms | 28.645 ms | 37.863 ms | 93.227 ms | 35.670 ms | 35.370 ms | 38.857 ms | 41.679 ms | 43.063 ms | 1.20x | 1.29x | 1.25x | 0.94x | 0.38x | 1.01x | 0.92x | 0.86x | 0.83x |
| `gorilla` | `idiomatic` | 13.057 ms | 8.658 ms | 10.386 ms | 20.840 ms | 83.246 ms | 12.999 ms | 12.461 ms | 41.828 ms | 43.972 ms | 17.296 ms | 1.00x | 1.50x | 1.25x | 0.62x | 0.16x | 1.04x | 0.31x | 0.30x | 0.75x |
| `gorilla` | `optimized` | 4.455 ms | 4.207 ms | 4.198 ms | 7.672 ms | 62.037 ms | 6.321 ms | 6.508 ms | 16.775 ms | 15.114 ms | 13.006 ms | 1.42x | 1.50x | 1.51x | 0.82x | 0.10x | 0.97x | 0.38x | 0.42x | 0.49x |
| `fannkuch_redux` | `idiomatic` | 10.804 ms | 6.423 ms | 12.390 ms | 3.458 ms | 24.331 ms | 6.104 ms | 5.120 ms | 8.811 ms | 11.391 ms | 17.087 ms | 0.56x | 0.95x | 0.49x | 1.77x | 0.25x | 1.19x | 0.69x | 0.54x | 0.36x |
| `fannkuch_redux` | `optimized` | 4.423 ms | 3.583 ms | 4.287 ms | 2.829 ms | 17.598 ms | 4.105 ms | 4.405 ms | 5.504 ms | 8.003 ms | 7.164 ms | 0.93x | 1.15x | 0.96x | 1.45x | 0.23x | 0.93x | 0.75x | 0.51x | 0.57x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 6.230 ms | 12.441 ms | 7.823 ms | 17.715 ms | 100.884 ms | 28.849 ms | 13.022 ms | 1.108 s | 56.752 ms | 44.091 ms | 4.63x | 2.32x | 3.69x | 1.63x | 0.29x | 2.22x | 0.03x | 0.51x | 0.65x |
| `richards` | `optimized` | 6.973 ms | 10.045 ms | 10.325 ms | 8.682 ms | 53.586 ms | 10.128 ms | 10.512 ms | 15.816 ms | 18.239 ms | 21.436 ms | 1.45x | 1.01x | 0.98x | 1.17x | 0.19x | 0.96x | 0.64x | 0.56x | 0.47x |
| `havlak` | `idiomatic` | 15.913 ms | 27.182 ms | 14.502 ms | 8.778 ms | 44.259 ms | 11.699 ms | 19.675 ms | 41.523 ms | 127.772 ms | 30.919 ms | 0.74x | 0.43x | 0.81x | 1.33x | 0.26x | 0.59x | 0.28x | 0.09x | 0.38x |
| `havlak` | `optimized` | 6.314 ms | 4.874 ms | 6.771 ms | 10.168 ms | 19.563 ms | 10.515 ms | 6.382 ms | 9.167 ms | 9.781 ms | 11.227 ms | 1.67x | 2.16x | 1.55x | 1.03x | 0.54x | 1.65x | 1.15x | 1.08x | 0.94x |
| `conjugate_gradient` | `idiomatic` | 47.273 ms | 67.672 ms | 63.105 ms | 181.166 ms | 3.007 s | 48.013 ms | 55.242 ms | 68.365 ms | 83.404 ms | 87.553 ms | 1.02x | 0.71x | 0.76x | 0.27x | 0.02x | 0.87x | 0.70x | 0.58x | 0.55x |
| `conjugate_gradient` | `optimized` | 40.265 ms | 50.070 ms | 44.174 ms | 137.191 ms | 3.096 s | 47.157 ms | 47.355 ms | 42.069 ms | 146.124 ms | 121.851 ms | 1.17x | 0.94x | 1.07x | 0.34x | 0.02x | 1.00x | 1.12x | 0.32x | 0.39x |
| `factor_rho` | `idiomatic` | 15.554 ms | 15.655 ms | 15.542 ms | 15.706 ms | 22.270 ms | 17.184 ms | 16.709 ms | 20.260 ms | 18.649 ms | 18.742 ms | 1.10x | 1.10x | 1.11x | 1.09x | 0.77x | 1.03x | 0.85x | 0.92x | 0.92x |
| `factor_rho` | `optimized` | 8.056 ms | 7.942 ms | 7.990 ms | 11.402 ms | 26.890 ms | 7.242 ms | 7.271 ms | 11.658 ms | 9.091 ms | 7.722 ms | 0.90x | 0.91x | 0.91x | 0.64x | 0.27x | 1.00x | 0.62x | 0.80x | 0.94x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, ultra, dew, dew_cc, dew_rs, dew_zig, dew_k1).
