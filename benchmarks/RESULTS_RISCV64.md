# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, ultra, dew, dew_cc, dew_rs, dew_zig, dew_k1. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `sifive,u74-mc (1500000 kHz)`
- **C**: `clang version 22.1.8` (`zig cc -target riscv64-linux-musl -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.101.0 (4fe83d837 2026-12-22)` (`--target riscv64gc-unknown-linux-musl -C opt-level=3 -C lto=fat -C codegen-units=1 -C target-feature=+crt-static`)
- **Zig**: `0.17.1` (`zig build-exe -target riscv64-linux-musl -OReleaseFast`)
- **Goose**: `goose v2026.8 (runtime 1e2d8f3cff4f)` (`goose build -O2` via `zig cc -target riscv64-linux-musl`, upstream release)
- **UltraLang**: `ultra v0.89` (`ultra build --target linux-riscv64`, static zero-libc RV64)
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
| Clang C | 131 | 0.9218× | 61 |
| Rust | 131 | 0.8586× | 65 |
| Zig | 131 | 0.8915× | 61 |
| Upstream Goose | 131 | 0.6611× | 103 |
| UltraLang | 131 | 0.2079× | 131 |
| Dewdrop C (`dew cc`) | 131 | 0.8528× | 74 |
| Dewdrop Rust | 131 | 0.4124× | 122 |
| Dewdrop Zig | 131 | 0.2336× | 126 |
| Dewdrop K1 | 131 | 0.4213× | 123 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.07x | 1.03x | 1.39x | 4.43x | 0.92x | 1.08x | 2.24x | 3.95x | 2.19x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.06x | 1.68x | 4.20x | 1.14x | 1.10x | 2.29x | 3.57x | 1.75x |
| Best-Case Optimized | 64 | 1.00x | 1.08x | 1.00x | 1.15x | 4.69x | 0.74x | 1.06x | 2.18x | 4.39x | 2.77x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 0.82x | 1.14x | 3.41x | 0.66x | 1.12x | 1.61x | 3.84x | 3.59x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.09x | 1.07x | 1.43x | 8.09x | 0.74x | 1.08x | 4.75x | 9.66x | 2.86x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.13x | 1.08x | 5.47x | 0.98x | 1.05x | 2.09x | 4.80x | 1.93x |
| Sorting & Substring Search | 8 | 1.00x | 1.03x | 1.40x | 1.77x | 2.19x | 0.85x | 1.26x | 1.49x | 5.08x | 1.60x |
| Graph Algorithms | 6 | 1.00x | 1.06x | 1.16x | 2.42x | 3.25x | 1.01x | 1.05x | 1.69x | 2.50x | 1.62x |
| Standard Library & Data Structures | 9 | 1.00x | 1.58x | 1.05x | 1.88x | 2.46x | 0.76x | 1.10x | 1.85x | 5.34x | 1.73x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 0.80x | 0.46x | 3.43x | 0.71x | 0.95x | 2.32x | 5.73x | 4.16x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.09x | 1.14x | 1.27x | 6.48x | 1.01x | 0.98x | 4.16x | 4.28x | 1.31x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.91x | 0.87x | 0.48x | 4.03x | 0.88x | 1.06x | 1.62x | 3.50x | 2.69x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.01x | 1.00x | 1.47x | 4.58x | 0.76x | 1.01x | 3.29x | 1.93x | 1.30x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.01x | 1.30x | 1.98x | 5.52x | 0.89x | 1.08x | 1.39x | 4.86x | 2.18x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.18x | 0.99x | 2.76x | 7.81x | 0.93x | 1.23x | 2.11x | 2.58x | 2.13x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 0.96x | 0.93x | 1.98x | 3.59x | 1.12x | 0.98x | 1.55x | 2.17x | 1.81x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.02x | 0.90x | 2.16x | 5.38x | 1.33x | 1.20x | 2.27x | 3.58x | 2.17x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 0.84x | 1.15x | 1.11x | 6.42x | 1.26x | 1.00x | 3.67x | 5.50x | 3.63x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.26x | 1.12x | 1.64x | 3.88x | 1.33x | 1.19x | 2.83x | 2.64x | 2.14x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size | Dewdrop Rust Build / Size | Dewdrop Zig Build / Size | Dewdrop K1 Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 168 ms / 1672.5 KiB | 2436 ms / 2760.7 KiB | 978 ms / 1493.4 KiB | 1555 ms / 2534.0 KiB | 19 ms / 83.7 KiB | 46 ms / 134.8 KiB | 60 ms / 102.1 KiB | 31 ms / 128.1 KiB | 1256 ms / 597.0 KiB | 89 ms / 384.0 KiB |
| `02_int_crypto` | 263 ms / 1721.6 KiB | 2428 ms / 2753.7 KiB | 1052 ms / 1516.6 KiB | 1535 ms / 2545.3 KiB | 18 ms / 120.0 KiB | 55 ms / 135.4 KiB | 68 ms / 106.5 KiB | 56 ms / 136.1 KiB | 1259 ms / 716.4 KiB | 71 ms / 351.7 KiB |
| `03_parsing_codecs` | 223 ms / 1692.3 KiB | 2619 ms / 2778.1 KiB | 2374 ms / 1881.9 KiB | 1437 ms / 2523.3 KiB | 13 ms / 78.7 KiB | 32 ms / 151.4 KiB | 43 ms / 106.4 KiB | 47 ms / 144.4 KiB | 1300 ms / 1203.2 KiB | 44 ms / 148.1 KiB |
| `04_sorting_search` | 188 ms / 1670.0 KiB | 2593 ms / 2771.4 KiB | 1255 ms / 1512.8 KiB | 1554 ms / 2558.0 KiB | 10 ms / 50.3 KiB | 78 ms / 245.3 KiB | 35 ms / 98.3 KiB | 35 ms / 132.3 KiB | 1513 ms / 44483.0 KiB | 37 ms / 136.2 KiB |
| `05_graphs` | 189 ms / 1673.6 KiB | 2408 ms / 2756.1 KiB | 913 ms / 1487.5 KiB | 1573 ms / 2519.8 KiB | 7 ms / 41.1 KiB | 31 ms / 163.4 KiB | 40 ms / 98.3 KiB | 37 ms / 128.2 KiB | 1245 ms / 2574.8 KiB | 25 ms / 115.8 KiB |
| `06_stdlib_collections` | 263 ms / 1696.3 KiB | 2863 ms / 2794.9 KiB | 1246 ms / 1573.3 KiB | 1693 ms / 2552.5 KiB | 10 ms / 62.2 KiB | 31 ms / 215.4 KiB | 54 ms / 114.4 KiB | 43 ms / 148.7 KiB | 1323 ms / 6422.6 KiB | 28 ms / 144.5 KiB |
| `07_numerical_linalg` | 162 ms / 1665.4 KiB | 2343 ms / 2749.0 KiB | 741 ms / 1386.1 KiB | 1577 ms / 2517.9 KiB | 13 ms / 50.4 KiB | 19 ms / 135.4 KiB | 31 ms / 98.3 KiB | 26 ms / 120.1 KiB | 1261 ms / 4286.1 KiB | 27 ms / 163.8 KiB |
| `08_codecs_hashing` | 169 ms / 1672.5 KiB | 2478 ms / 2765.6 KiB | 716 ms / 1372.1 KiB | 1536 ms / 2516.0 KiB | 8 ms / 46.0 KiB | 19 ms / 135.4 KiB | 31 ms / 98.2 KiB | 30 ms / 132.0 KiB | 1277 ms / 4752.9 KiB | 30 ms / 111.7 KiB |
| `09_dp_search` | 169 ms / 1680.6 KiB | 2455 ms / 2754.9 KiB | 834 ms / 1404.1 KiB | 1569 ms / 2538.3 KiB | 7 ms / 43.1 KiB | 17 ms / 114.8 KiB | 34 ms / 98.3 KiB | 35 ms / 128.1 KiB | 1303 ms / 793.3 KiB | 30 ms / 115.9 KiB |
| `10_text_encoding` | 239 ms / 1675.6 KiB | 2644 ms / 2783.2 KiB | 908 ms / 1437.3 KiB | 2377 ms / 2640.1 KiB | 10 ms / 68.3 KiB | 26 ms / 179.4 KiB | 41 ms / 102.7 KiB | 51 ms / 144.0 KiB | 1295 ms / 230.0 KiB | 31 ms / 131.9 KiB |
| `11_geometry_spatial` | 220 ms / 1677.4 KiB | 2540 ms / 2774.3 KiB | 11755 ms / 5435.9 KiB | 1782 ms / 2595.1 KiB | 11 ms / 56.9 KiB | 29 ms / 203.4 KiB | 42 ms / 98.1 KiB | 47 ms / 136.0 KiB | 1310 ms / 228.5 KiB | 34 ms / 148.0 KiB |
| `12_math_sim` | 227 ms / 1694.0 KiB | 2491 ms / 2759.1 KiB | 850 ms / 1431.6 KiB | 1446 ms / 2529.3 KiB | 18 ms / 68.7 KiB | 20 ms / 147.4 KiB | 40 ms / 102.3 KiB | 42 ms / 136.1 KiB | 1262 ms / 5424.7 KiB | 31 ms / 123.9 KiB |
| `13_automata_sat` | 278 ms / 1690.2 KiB | 2605 ms / 2777.8 KiB | 746 ms / 1399.8 KiB | 1896 ms / 2654.0 KiB | 12 ms / 60.0 KiB | 28 ms / 195.4 KiB | 38 ms / 102.7 KiB | 61 ms / 148.1 KiB | 1246 ms / 1435.3 KiB | 38 ms / 152.0 KiB |
| `14_image_halide` | 323 ms / 1725.9 KiB | 2627 ms / 2768.9 KiB | 891 ms / 1470.3 KiB | 1773 ms / 2656.5 KiB | 18 ms / 90.9 KiB | 28 ms / 175.4 KiB | 51 ms / 114.4 KiB | 80 ms / 168.1 KiB | 1236 ms / 2740.3 KiB | 45 ms / 204.1 KiB |
| `15_crypto_combinatorics` | 358 ms / 1757.7 KiB | 2580 ms / 2778.1 KiB | 2170 ms / 1740.6 KiB | 2000 ms / 2786.5 KiB | 18 ms / 88.2 KiB | 25 ms / 191.4 KiB | 48 ms / 114.5 KiB | 49 ms / 144.1 KiB | 1241 ms / 3588.3 KiB | 75 ms / 403.9 KiB |
| `16_runtime_dispatch` | 376 ms / 1737.8 KiB | 2645 ms / 2787.2 KiB | 1175 ms / 1617.4 KiB | 2717 ms / 2881.0 KiB | 21 ms / 92.4 KiB | 29 ms / 251.4 KiB | 43 ms / 118.8 KiB | 51 ms / 156.2 KiB | 1160 ms / 576.9 KiB | 44 ms / 188.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 69.756 ms | 61.614 ms | 67.698 ms | 77.813 ms | 240.943 ms | 88.347 ms | 83.313 ms | 93.912 ms | 82.270 ms | 137.319 ms | 1.27x | 1.43x | 1.31x | 1.14x | 0.37x | 1.06x | 0.94x | 1.07x | 0.64x |
| `nbody` | `optimized` | 69.823 ms | 61.615 ms | 68.445 ms | 62.825 ms | 213.635 ms | 39.522 ms | 83.311 ms | 93.894 ms | 460.706 ms | 1.074 s | 0.57x | 0.64x | 0.58x | 0.63x | 0.18x | 0.47x | 0.42x | 0.09x | 0.04x |
| `mandelbrot` | `idiomatic` | 98.682 ms | 119.488 ms | 119.443 ms | 119.434 ms | 514.434 ms | 98.470 ms | 98.496 ms | 98.592 ms | 122.480 ms | 122.365 ms | 1.00x | 0.82x | 0.82x | 0.82x | 0.19x | 1.00x | 1.00x | 0.80x | 0.80x |
| `mandelbrot` | `optimized` | 9.768 ms | 10.961 ms | 7.037 ms | 6.380 ms | 52.283 ms | 7.451 ms | 10.696 ms | 11.033 ms | 286.943 ms | 107.624 ms | 0.76x | 0.68x | 1.06x | 1.17x | 0.14x | 0.70x | 0.68x | 0.03x | 0.07x |
| `matmul` | `idiomatic` | 29.725 ms | 39.826 ms | 40.585 ms | 137.774 ms | 94.476 ms | 32.179 ms | 37.567 ms | 39.876 ms | 56.741 ms | 53.904 ms | 1.08x | 0.81x | 0.79x | 0.23x | 0.34x | 0.86x | 0.81x | 0.57x | 0.60x |
| `matmul` | `optimized` | 31.940 ms | 39.827 ms | 9.345 ms | 34.536 ms | 115.120 ms | 5.515 ms | 37.570 ms | 40.118 ms | 202.938 ms | 98.529 ms | 0.17x | 0.14x | 0.59x | 0.16x | 0.05x | 0.15x | 0.14x | 0.03x | 0.06x |
| `spectral_norm` | `idiomatic` | 273.485 ms | 309.746 ms | 303.360 ms | 320.008 ms | 689.130 ms | 263.902 ms | 299.091 ms | 344.002 ms | 346.168 ms | 333.363 ms | 0.96x | 0.85x | 0.87x | 0.82x | 0.38x | 0.88x | 0.77x | 0.76x | 0.79x |
| `spectral_norm` | `optimized` | 273.496 ms | 309.749 ms | 259.253 ms | 297.825 ms | 383.124 ms | 56.967 ms | 299.076 ms | 344.008 ms | 594.805 ms | 845.932 ms | 0.21x | 0.18x | 0.22x | 0.19x | 0.15x | 0.19x | 0.17x | 0.10x | 0.07x |
| `raytrace_spheres` | `idiomatic` | 12.097 ms | 10.919 ms | 11.087 ms | 13.805 ms | 63.438 ms | 12.167 ms | 12.796 ms | 56.319 ms | 63.165 ms | 62.673 ms | 1.01x | 1.11x | 1.10x | 0.88x | 0.19x | 0.95x | 0.22x | 0.19x | 0.19x |
| `raytrace_spheres` | `optimized` | 12.099 ms | 10.918 ms | 5.129 ms | 7.578 ms | 41.649 ms | 9.552 ms | 12.795 ms | 56.311 ms | 172.351 ms | 96.476 ms | 0.79x | 0.87x | 1.86x | 1.26x | 0.23x | 0.75x | 0.17x | 0.06x | 0.10x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 21.071 ms | 23.179 ms | 19.197 ms | 18.384 ms | 35.866 ms | 17.907 ms | 22.617 ms | 55.656 ms | 28.451 ms | 18.408 ms | 0.85x | 0.77x | 0.93x | 0.97x | 0.50x | 0.79x | 0.32x | 0.63x | 0.97x |
| `sieve` | `optimized` | 5.362 ms | 23.089 ms | 4.617 ms | 4.675 ms | 41.447 ms | 2.293 ms | 9.071 ms | 55.473 ms | 41.844 ms | 6.102 ms | 0.43x | 0.10x | 0.50x | 0.49x | 0.06x | 0.25x | 0.04x | 0.05x | 0.38x |
| `sha256` | `idiomatic` | 8.209 ms | 7.903 ms | 7.842 ms | 7.880 ms | 107.341 ms | 5.995 ms | 6.852 ms | 33.024 ms | 126.285 ms | 13.733 ms | 0.73x | 0.76x | 0.76x | 0.76x | 0.06x | 0.87x | 0.18x | 0.05x | 0.44x |
| `sha256` | `optimized` | 7.618 ms | 6.764 ms | 7.936 ms | 8.090 ms | 195.014 ms | 6.250 ms | 7.719 ms | 56.553 ms | 144.999 ms | 14.146 ms | 0.82x | 0.92x | 0.79x | 0.77x | 0.03x | 0.81x | 0.11x | 0.04x | 0.44x |
| `chacha20` | `idiomatic` | 11.316 ms | 10.803 ms | 11.326 ms | 11.327 ms | 255.093 ms | 8.356 ms | 9.621 ms | 140.034 ms | 348.788 ms | 34.734 ms | 0.74x | 0.77x | 0.74x | 0.74x | 0.03x | 0.87x | 0.06x | 0.02x | 0.24x |
| `chacha20` | `optimized` | 11.315 ms | 10.804 ms | 43.341 ms | 24.130 ms | 138.532 ms | 7.128 ms | 9.624 ms | 140.046 ms | 830.262 ms | 917.641 ms | 0.63x | 0.66x | 0.16x | 0.30x | 0.05x | 0.74x | 0.05x | 0.01x | 0.01x |
| `fft` | `idiomatic` | 2.551 ms | 2.136 ms | 3.000 ms | 9.554 ms | 12.818 ms | 2.956 ms | 3.859 ms | 4.211 ms | 5.740 ms | 3.912 ms | 1.16x | 1.38x | 0.99x | 0.31x | 0.23x | 0.77x | 0.70x | 0.51x | 0.76x |
| `fft` | `optimized` | 3.355 ms | 2.136 ms | 1.677 ms | 9.378 ms | 10.040 ms | 2.470 ms | 3.572 ms | 4.211 ms | 16.256 ms | 12.912 ms | 0.74x | 1.16x | 1.47x | 0.26x | 0.25x | 0.69x | 0.59x | 0.15x | 0.19x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 978.83 us | 1.172 ms | 675.67 us | 1.118 ms | 5.335 ms | 1.089 ms | 1.045 ms | 1.570 ms | 1.710 ms | 1.143 ms | 1.11x | 0.93x | 1.61x | 0.97x | 0.20x | 1.04x | 0.69x | 0.64x | 0.95x |
| `json_parse` | `optimized` | 990.65 us | 1.158 ms | 3.002 ms | 555.04 us | 4.070 ms | 711.83 us | 1.044 ms | 1.572 ms | 46.737 ms | 3.973 ms | 0.72x | 0.61x | 0.24x | 1.28x | 0.17x | 0.68x | 0.45x | 0.02x | 0.18x |
| `csv_parse` | `idiomatic` | 5.937 ms | 4.719 ms | 5.096 ms | 4.832 ms | 24.909 ms | 4.638 ms | 3.953 ms | 9.717 ms | 12.590 ms | 5.732 ms | 0.78x | 0.98x | 0.91x | 0.96x | 0.19x | 1.17x | 0.48x | 0.37x | 0.81x |
| `csv_parse` | `optimized` | 5.934 ms | 5.470 ms | 10.318 ms | 4.140 ms | 14.968 ms | 4.719 ms | 3.954 ms | 9.714 ms | 203.030 ms | 18.426 ms | 0.80x | 0.86x | 0.46x | 1.14x | 0.32x | 1.19x | 0.49x | 0.02x | 0.26x |
| `base64` | `idiomatic` | 2.345 ms | 2.606 ms | 2.313 ms | 3.101 ms | 14.822 ms | 2.766 ms | 3.102 ms | 5.129 ms | 6.241 ms | 3.630 ms | 1.18x | 1.06x | 1.20x | 0.89x | 0.19x | 0.89x | 0.54x | 0.44x | 0.76x |
| `base64` | `optimized` | 2.283 ms | 2.120 ms | 2.339 ms | 2.742 ms | 14.148 ms | 1.578 ms | 1.914 ms | 1.707 ms | 4.455 ms | 3.341 ms | 0.69x | 0.74x | 0.67x | 0.58x | 0.11x | 0.82x | 0.92x | 0.35x | 0.47x |
| `lz_compress` | `idiomatic` | 1.747 ms | 2.429 ms | 1.867 ms | 2.389 ms | 11.932 ms | 2.182 ms | 2.519 ms | 4.211 ms | 4.854 ms | 3.074 ms | 1.25x | 0.90x | 1.17x | 0.91x | 0.18x | 0.87x | 0.52x | 0.45x | 0.71x |
| `lz_compress` | `optimized` | 1.888 ms | 1.983 ms | 1.847 ms | 1.921 ms | 37.601 ms | 2.160 ms | 2.113 ms | 35.548 ms | 37.605 ms | 2.233 ms | 1.14x | 1.09x | 1.17x | 1.12x | 0.06x | 1.02x | 0.06x | 0.06x | 0.97x |
| `expr_eval` | `idiomatic` | 3.826 ms | 3.858 ms | 3.641 ms | 9.307 ms | 12.608 ms | 4.531 ms | 5.471 ms | 7.620 ms | 9.034 ms | 23.089 ms | 1.18x | 1.17x | 1.24x | 0.49x | 0.36x | 0.83x | 0.59x | 0.50x | 0.20x |
| `expr_eval` | `optimized` | 2.563 ms | 2.538 ms | 2.802 ms | 2.768 ms | 14.690 ms | 2.973 ms | 3.349 ms | 4.067 ms | 4.078 ms | 4.497 ms | 1.16x | 1.17x | 1.06x | 1.07x | 0.20x | 0.89x | 0.73x | 0.73x | 0.66x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 152.514 ms | 153.490 ms | 465.884 ms | 753.943 ms | 563.671 ms | 189.694 ms | 176.236 ms | 194.663 ms | 2.315 s | 273.752 ms | 1.24x | 1.24x | 0.41x | 0.25x | 0.34x | 1.08x | 0.97x | 0.08x | 0.69x |
| `sort_u64` | `optimized` | 121.167 ms | 118.944 ms | 125.433 ms | 261.239 ms | 308.742 ms | 128.273 ms | 131.928 ms | 133.764 ms | 213.872 ms | 187.666 ms | 1.06x | 1.08x | 1.02x | 0.49x | 0.42x | 0.97x | 0.96x | 0.60x | 0.68x |
| `sort_u32` | `idiomatic` | 122.504 ms | 123.834 ms | 274.256 ms | 383.232 ms | 577.132 ms | 151.108 ms | 146.919 ms | 171.271 ms | 1.991 s | 257.052 ms | 1.23x | 1.22x | 0.55x | 0.39x | 0.26x | 1.03x | 0.88x | 0.08x | 0.59x |
| `sort_u32` | `optimized` | 123.944 ms | 121.677 ms | 124.671 ms | 151.216 ms | 331.886 ms | 139.348 ms | 125.346 ms | 129.437 ms | 150.541 ms | 191.781 ms | 1.12x | 1.15x | 1.12x | 0.92x | 0.42x | 1.11x | 1.08x | 0.93x | 0.73x |
| `binary_search` | `idiomatic` | 73.813 ms | 72.462 ms | 72.304 ms | 93.284 ms | 94.821 ms | 75.887 ms | 75.983 ms | 77.070 ms | 80.669 ms | 79.669 ms | 1.03x | 1.05x | 1.05x | 0.81x | 0.80x | 1.00x | 0.98x | 0.94x | 0.95x |
| `binary_search` | `optimized` | 72.159 ms | 71.252 ms | 72.474 ms | 94.580 ms | 86.860 ms | 46.789 ms | 74.790 ms | 75.387 ms | 81.100 ms | 79.762 ms | 0.65x | 0.66x | 0.65x | 0.49x | 0.54x | 0.63x | 0.62x | 0.58x | 0.59x |
| `string_search` | `idiomatic` | 31.462 ms | 37.027 ms | 30.995 ms | 29.845 ms | 93.700 ms | 34.363 ms | 61.689 ms | 102.409 ms | 474.680 ms | 39.356 ms | 1.09x | 0.93x | 1.11x | 1.15x | 0.37x | 0.56x | 0.34x | 0.07x | 0.87x |
| `string_search` | `optimized` | 31.044 ms | 36.409 ms | 65.261 ms | 47.587 ms | 30.129 ms | 6.662 ms | 61.703 ms | 102.399 ms | 1.402 s | 99.970 ms | 0.21x | 0.18x | 0.10x | 0.14x | 0.22x | 0.11x | 0.07x | 0.00x | 0.07x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 4.445 ms | 5.390 ms | 4.425 ms | 17.151 ms | 14.861 ms | 6.432 ms | 4.821 ms | 12.542 ms | 9.633 ms | 10.340 ms | 1.45x | 1.19x | 1.45x | 0.38x | 0.43x | 1.33x | 0.51x | 0.67x | 0.62x |
| `dijkstra` | `optimized` | 3.641 ms | 3.805 ms | 3.583 ms | 9.530 ms | 11.387 ms | 2.189 ms | 4.080 ms | 4.001 ms | 5.782 ms | 5.634 ms | 0.60x | 0.58x | 0.61x | 0.23x | 0.19x | 0.54x | 0.55x | 0.38x | 0.39x |
| `kruskal_mst` | `idiomatic` | 8.299 ms | 8.635 ms | 26.452 ms | 39.216 ms | 26.996 ms | 11.081 ms | 9.792 ms | 14.706 ms | 124.762 ms | 15.873 ms | 1.34x | 1.28x | 0.42x | 0.28x | 0.41x | 1.13x | 0.75x | 0.09x | 0.70x |
| `kruskal_mst` | `optimized` | 4.798 ms | 4.827 ms | 5.025 ms | 9.230 ms | 15.126 ms | 4.329 ms | 5.043 ms | 5.986 ms | 6.442 ms | 8.011 ms | 0.90x | 0.90x | 0.86x | 0.47x | 0.29x | 0.86x | 0.72x | 0.67x | 0.54x |
| `graph_scc_bfs` | `idiomatic` | 4.276 ms | 4.693 ms | 3.366 ms | 5.286 ms | 12.147 ms | 4.462 ms | 3.581 ms | 11.263 ms | 7.997 ms | 5.150 ms | 1.04x | 0.95x | 1.33x | 0.84x | 0.37x | 1.25x | 0.40x | 0.56x | 0.87x |
| `graph_scc_bfs` | `optimized` | 2.150 ms | 2.090 ms | 2.011 ms | 3.763 ms | 8.297 ms | 2.061 ms | 2.348 ms | 2.780 ms | 3.993 ms | 2.801 ms | 0.96x | 0.99x | 1.03x | 0.55x | 0.25x | 0.88x | 0.74x | 0.52x | 0.74x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 39.261 ms | 28.498 ms | 31.928 ms | 45.303 ms | 53.007 ms | 29.653 ms | 34.884 ms | 56.666 ms | 1.122 s | 68.413 ms | 0.76x | 1.04x | 0.93x | 0.65x | 0.56x | 0.85x | 0.52x | 0.03x | 0.43x |
| `hashmap_u64` | `optimized` | 22.684 ms | 22.581 ms | 22.989 ms | 30.051 ms | 36.117 ms | 14.653 ms | 22.959 ms | 24.333 ms | 25.910 ms | 24.914 ms | 0.65x | 0.65x | 0.64x | 0.49x | 0.41x | 0.64x | 0.60x | 0.57x | 0.59x |
| `hashmap_str` | `idiomatic` | 6.824 ms | 24.327 ms | 7.155 ms | 8.978 ms | 14.061 ms | 8.302 ms | 7.711 ms | 15.123 ms | 552.765 ms | 24.225 ms | 1.22x | 0.34x | 1.16x | 0.92x | 0.59x | 1.08x | 0.55x | 0.02x | 0.34x |
| `hashmap_str` | `optimized` | 2.332 ms | 2.191 ms | 2.271 ms | 4.752 ms | 6.605 ms | 1.505 ms | 1.788 ms | 1.871 ms | 2.350 ms | 2.511 ms | 0.65x | 0.69x | 0.66x | 0.32x | 0.23x | 0.84x | 0.80x | 0.64x | 0.60x |
| `btree_ordered` | `stdlib` | 21.499 ms | 25.996 ms | 20.120 ms | 51.269 ms | 73.106 ms | 43.948 ms | 31.253 ms | 36.717 ms | 44.427 ms | 49.523 ms | 2.04x | 1.69x | 2.18x | 0.86x | 0.60x | 1.41x | 1.20x | 0.99x | 0.89x |
| `bitset_ops` | `idiomatic` | 21.582 ms | 24.511 ms | 21.534 ms | 36.406 ms | 59.707 ms | 17.200 ms | 28.135 ms | 26.271 ms | 42.740 ms | 20.739 ms | 0.80x | 0.70x | 0.80x | 0.47x | 0.29x | 0.61x | 0.65x | 0.40x | 0.83x |
| `bitset_ops` | `optimized` | 2.252 ms | 24.361 ms | 1.931 ms | 8.601 ms | 11.654 ms | 93.89 us | 2.826 ms | 26.252 ms | 8.533 ms | 9.249 ms | 0.04x | 0.00x | 0.05x | 0.01x | 0.01x | 0.03x | 0.00x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 7.507 ms | 12.840 ms | 17.256 ms | 16.478 ms | 22.955 ms | 14.833 ms | 9.428 ms | 23.873 ms | 437.542 ms | 12.239 ms | 1.98x | 1.16x | 0.86x | 0.90x | 0.65x | 1.57x | 0.62x | 0.03x | 1.21x |
| `fenwick_tree` | `stdlib` | 27.594 ms | 27.922 ms | 26.745 ms | 58.604 ms | 49.009 ms | 44.411 ms | 27.601 ms | 33.127 ms | 40.673 ms | 35.007 ms | 1.61x | 1.59x | 1.66x | 0.76x | 0.91x | 1.61x | 1.34x | 1.09x | 1.27x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 8.511 ms | 11.609 ms | 11.260 ms | 32.493 ms | 24.832 ms | 8.329 ms | 11.697 ms | 11.055 ms | 17.309 ms | 15.629 ms | 0.98x | 0.72x | 0.74x | 0.26x | 0.34x | 0.71x | 0.75x | 0.48x | 0.53x |
| `lu_solve` | `optimized` | 7.868 ms | 11.597 ms | 3.775 ms | 25.855 ms | 24.935 ms | 5.974 ms | 9.109 ms | 11.074 ms | 63.819 ms | 34.389 ms | 0.76x | 0.52x | 1.58x | 0.23x | 0.24x | 0.66x | 0.54x | 0.09x | 0.17x |
| `conv2d_blur` | `idiomatic` | 10.319 ms | 9.870 ms | 10.732 ms | 34.885 ms | 88.176 ms | 11.244 ms | 11.099 ms | 31.614 ms | 59.489 ms | 27.468 ms | 1.09x | 1.14x | 1.05x | 0.32x | 0.13x | 1.01x | 0.36x | 0.19x | 0.41x |
| `conv2d_blur` | `optimized` | 8.164 ms | 9.873 ms | 5.911 ms | 19.378 ms | 41.102 ms | 9.830 ms | 9.329 ms | 31.392 ms | 899.904 ms | 121.947 ms | 1.20x | 1.00x | 1.66x | 0.51x | 0.24x | 1.05x | 0.31x | 0.01x | 0.08x |
| `prefix_hist` | `idiomatic` | 11.868 ms | 5.787 ms | 6.778 ms | 7.052 ms | 8.290 ms | 4.609 ms | 4.282 ms | 16.874 ms | 9.011 ms | 6.818 ms | 0.39x | 0.80x | 0.68x | 0.65x | 0.56x | 1.08x | 0.27x | 0.51x | 0.68x |
| `prefix_hist` | `optimized` | 2.169 ms | 5.770 ms | 2.281 ms | 5.359 ms | 10.289 ms | 2.713 ms | 2.300 ms | 16.030 ms | 15.376 ms | 108.731 ms | 1.25x | 0.47x | 1.19x | 0.51x | 0.26x | 1.18x | 0.17x | 0.18x | 0.02x |
| `monte_carlo_pi` | `idiomatic` | 52.045 ms | 49.381 ms | 52.046 ms | 52.043 ms | 277.301 ms | 21.020 ms | 49.214 ms | 100.890 ms | 56.839 ms | 51.082 ms | 0.40x | 0.43x | 0.40x | 0.40x | 0.08x | 0.43x | 0.21x | 0.37x | 0.41x |
| `monte_carlo_pi` | `optimized` | 52.047 ms | 49.378 ms | 31.862 ms | 750.0 ns | 143.338 ms | 17.352 ms | 49.209 ms | 100.892 ms | 984.112 ms | 515.233 ms | 0.33x | 0.35x | 0.54x | 23135.66x | 0.12x | 0.35x | 0.17x | 0.02x | 0.03x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 6.482 ms | 6.477 ms | 6.478 ms | 11.380 ms | 13.488 ms | 7.529 ms | 6.480 ms | 7.891 ms | 8.584 ms | 8.583 ms | 1.16x | 1.16x | 1.16x | 0.66x | 0.56x | 1.16x | 0.95x | 0.88x | 0.88x |
| `crc32` | `optimized` | 2.986 ms | 2.583 ms | 2.977 ms | 7.576 ms | 28.013 ms | 3.247 ms | 3.343 ms | 7.736 ms | 5.360 ms | 6.358 ms | 1.09x | 1.26x | 1.09x | 0.43x | 0.12x | 0.97x | 0.42x | 0.61x | 0.51x |
| `xxhash64` | `idiomatic` | 2.084 ms | 3.546 ms | 1.992 ms | 2.080 ms | 22.773 ms | 2.978 ms | 2.475 ms | 8.467 ms | 8.834 ms | 2.189 ms | 1.43x | 0.84x | 1.50x | 1.43x | 0.13x | 1.20x | 0.35x | 0.34x | 1.36x |
| `xxhash64` | `optimized` | 2.191 ms | 1.753 ms | 2.211 ms | 2.539 ms | 5.035 ms | 1.161 ms | 1.533 ms | 128.772 ms | 8.249 ms | 1.030 ms | 0.53x | 0.66x | 0.52x | 0.46x | 0.23x | 0.76x | 0.01x | 0.14x | 1.13x |
| `varint_codec` | `idiomatic` | 4.561 ms | 6.677 ms | 4.683 ms | 8.439 ms | 23.076 ms | 5.815 ms | 5.459 ms | 6.347 ms | 7.754 ms | 5.821 ms | 1.27x | 0.87x | 1.24x | 0.69x | 0.25x | 1.07x | 0.92x | 0.75x | 1.00x |
| `varint_codec` | `optimized` | 7.871 ms | 8.251 ms | 7.859 ms | 8.219 ms | 25.284 ms | 8.704 ms | 9.249 ms | 131.211 ms | 143.429 ms | 9.708 ms | 1.11x | 1.05x | 1.11x | 1.06x | 0.34x | 0.94x | 0.07x | 0.06x | 0.90x |
| `utf8_count` | `idiomatic` | 1.668 ms | 1.747 ms | 1.667 ms | 1.897 ms | 10.755 ms | 1.866 ms | 1.349 ms | 3.758 ms | 4.509 ms | 2.160 ms | 1.12x | 1.07x | 1.12x | 0.98x | 0.17x | 1.38x | 0.50x | 0.41x | 0.86x |
| `utf8_count` | `optimized` | 1.658 ms | 1.746 ms | 4.808 ms | 1.019 ms | 100.810 ms | 1.198 ms | 1.355 ms | 3.760 ms | 59.165 ms | 5.172 ms | 0.72x | 0.69x | 0.25x | 1.18x | 0.01x | 0.88x | 0.32x | 0.02x | 0.23x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 3.701 ms | 3.380 ms | 3.077 ms | 9.009 ms | 6.063 ms | 3.180 ms | 2.909 ms | 5.840 ms | 9.112 ms | 7.296 ms | 0.86x | 0.94x | 1.03x | 0.35x | 0.52x | 1.09x | 0.54x | 0.35x | 0.44x |
| `knapsack_dp` | `optimized` | 2.947 ms | 3.378 ms | 1.427 ms | 6.557 ms | 12.790 ms | 1.921 ms | 2.285 ms | 5.837 ms | 247.404 ms | 44.333 ms | 0.65x | 0.57x | 1.35x | 0.29x | 0.15x | 0.84x | 0.33x | 0.01x | 0.04x |
| `edit_distance` | `idiomatic` | 4.018 ms | 2.807 ms | 3.958 ms | 3.906 ms | 19.932 ms | 3.063 ms | 2.864 ms | 5.386 ms | 6.971 ms | 7.697 ms | 0.76x | 1.09x | 0.77x | 0.78x | 0.15x | 1.07x | 0.57x | 0.44x | 0.40x |
| `edit_distance` | `optimized` | 101.08 us | 91.50 us | 100.90 us | 100.35 us | 528.88 us | 75.16 us | 94.57 us | 98.71 us | 133.83 us | 142.97 us | 0.74x | 0.82x | 0.74x | 0.75x | 0.14x | 0.79x | 0.76x | 0.56x | 0.53x |
| `nqueens_bt` | `idiomatic` | 102.834 ms | 104.553 ms | 85.625 ms | 91.806 ms | 309.174 ms | 118.743 ms | 210.775 ms | 213.825 ms | 217.419 ms | 225.927 ms | 1.15x | 1.14x | 1.39x | 1.29x | 0.38x | 0.56x | 0.56x | 0.55x | 0.53x |
| `nqueens_bt` | `optimized` | 9.976 ms | 9.326 ms | 10.204 ms | 750.0 ns | 32.800 ms | 9.535 ms | 12.253 ms | 13.173 ms | 18.239 ms | 36.989 ms | 0.96x | 1.02x | 0.93x | 12713.03x | 0.29x | 0.78x | 0.72x | 0.52x | 0.26x |
| `astar_grid` | `idiomatic` | 7.610 ms | 6.042 ms | 7.299 ms | 23.594 ms | 56.656 ms | 15.531 ms | 9.310 ms | 21.575 ms | 47.656 ms | 18.343 ms | 2.04x | 2.57x | 2.13x | 0.66x | 0.27x | 1.67x | 0.72x | 0.33x | 0.85x |
| `astar_grid` | `optimized` | 5.584 ms | 5.363 ms | 5.620 ms | 15.111 ms | 28.662 ms | 2.915 ms | 7.009 ms | 8.420 ms | 11.041 ms | 9.840 ms | 0.52x | 0.54x | 0.52x | 0.19x | 0.10x | 0.42x | 0.35x | 0.26x | 0.30x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 10.161 ms | 10.094 ms | 9.306 ms | 16.406 ms | 56.599 ms | 12.335 ms | 9.891 ms | 16.649 ms | 18.795 ms | 13.128 ms | 1.21x | 1.22x | 1.33x | 0.75x | 0.22x | 1.25x | 0.74x | 0.66x | 0.94x |
| `huffman_codec` | `optimized` | 2.313 ms | 2.308 ms | 2.307 ms | 4.583 ms | 15.005 ms | 1.807 ms | 2.748 ms | 4.251 ms | 5.798 ms | 3.336 ms | 0.78x | 0.78x | 0.78x | 0.39x | 0.12x | 0.66x | 0.43x | 0.31x | 0.54x |
| `hex_codec` | `idiomatic` | 22.847 ms | 20.342 ms | 21.412 ms | 16.025 ms | 89.274 ms | 20.810 ms | 19.712 ms | 230.093 ms | 34.904 ms | 36.335 ms | 0.91x | 1.02x | 0.97x | 1.30x | 0.23x | 1.06x | 0.09x | 0.60x | 0.57x |
| `hex_codec` | `optimized` | 9.594 ms | 9.264 ms | 9.699 ms | 15.702 ms | 44.680 ms | 3.497 ms | 7.503 ms | 380.074 ms | 17.686 ms | 9.048 ms | 0.36x | 0.38x | 0.36x | 0.22x | 0.08x | 0.47x | 0.01x | 0.20x | 0.39x |
| `glob_match` | `idiomatic` | 594.232 ms | 936.318 ms | 853.710 ms | 1.200 s | 3.119 s | 962.754 ms | 901.148 ms | 2.433 s | 2.122 s | 956.137 ms | 1.62x | 1.03x | 1.13x | 0.80x | 0.31x | 1.07x | 0.40x | 0.45x | 1.01x |
| `glob_match` | `optimized` | 14.497 ms | 10.787 ms | 11.883 ms | 16.655 ms | 53.744 ms | 2.442 ms | 13.539 ms | 26.837 ms | 27.500 ms | 15.863 ms | 0.17x | 0.23x | 0.21x | 0.15x | 0.05x | 0.18x | 0.09x | 0.09x | 0.15x |
| `ip_cidr_match` | `idiomatic` | 22.469 ms | 24.601 ms | 23.555 ms | 46.100 ms | 114.084 ms | 30.372 ms | 25.680 ms | 35.954 ms | 46.515 ms | 35.873 ms | 1.35x | 1.23x | 1.29x | 0.66x | 0.27x | 1.18x | 0.84x | 0.65x | 0.85x |
| `ip_cidr_match` | `optimized` | 3.679 ms | 3.584 ms | 3.416 ms | 4.597 ms | 10.870 ms | 3.387 ms | 3.264 ms | 3.492 ms | 3.933 ms | 3.835 ms | 0.92x | 0.95x | 0.99x | 0.74x | 0.31x | 1.04x | 0.97x | 0.86x | 0.88x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 11.094 ms | 11.323 ms | 30.182 ms | 51.065 ms | 63.154 ms | 13.987 ms | 12.809 ms | 17.471 ms | 142.411 ms | 20.630 ms | 1.26x | 1.24x | 0.46x | 0.27x | 0.22x | 1.09x | 0.80x | 0.10x | 0.68x |
| `convex_hull` | `optimized` | 2.271 ms | 2.180 ms | 2.664 ms | 3.849 ms | 10.923 ms | 1.503 ms | 2.148 ms | 1.949 ms | 3.820 ms | 2.431 ms | 0.66x | 0.69x | 0.56x | 0.39x | 0.14x | 0.70x | 0.77x | 0.39x | 0.62x |
| `aabb_broadphase` | `idiomatic` | 11.222 ms | 12.076 ms | 10.085 ms | 23.913 ms | 36.172 ms | 13.259 ms | 13.848 ms | 26.630 ms | 25.416 ms | 21.961 ms | 1.18x | 1.10x | 1.31x | 0.55x | 0.37x | 0.96x | 0.50x | 0.52x | 0.60x |
| `aabb_broadphase` | `optimized` | 448.05 us | 312.92 us | 420.04 us | 533.11 us | 1.491 ms | 227.00 us | 460.29 us | 740.42 us | 790.46 us | 706.49 us | 0.51x | 0.73x | 0.54x | 0.43x | 0.15x | 0.49x | 0.31x | 0.29x | 0.32x |
| `kdtree_nn` | `idiomatic` | 279.809 ms | 301.887 ms | 271.290 ms | 441.782 ms | 1.097 s | 646.804 ms | 317.289 ms | 447.770 ms | 644.375 ms | 528.029 ms | 2.31x | 2.14x | 2.38x | 1.46x | 0.59x | 2.04x | 1.44x | 1.00x | 1.22x |
| `kdtree_nn` | `optimized` | 7.436 ms | 8.265 ms | 7.366 ms | 10.754 ms | 40.074 ms | 4.092 ms | 7.460 ms | 7.447 ms | 15.173 ms | 10.294 ms | 0.55x | 0.50x | 0.56x | 0.38x | 0.10x | 0.55x | 0.55x | 0.27x | 0.40x |
| `triangle_raster` | `idiomatic` | 11.233 ms | 12.718 ms | 12.146 ms | 17.985 ms | 185.428 ms | 12.203 ms | 12.169 ms | 14.315 ms | 156.711 ms | 15.058 ms | 1.09x | 0.96x | 1.00x | 0.68x | 0.07x | 1.00x | 0.85x | 0.08x | 0.81x |
| `triangle_raster` | `optimized` | 11.294 ms | 12.715 ms | 32.091 ms | 37.237 ms | 94.883 ms | 6.212 ms | 11.956 ms | 14.312 ms | 619.885 ms | 265.646 ms | 0.55x | 0.49x | 0.19x | 0.17x | 0.07x | 0.52x | 0.43x | 0.01x | 0.02x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 11.343 ms | 12.790 ms | 11.339 ms | 35.233 ms | 81.065 ms | 17.353 ms | 18.347 ms | 29.718 ms | 42.341 ms | 26.847 ms | 1.53x | 1.36x | 1.53x | 0.49x | 0.21x | 0.95x | 0.58x | 0.41x | 0.65x |
| `bigint_mul` | `optimized` | 5.676 ms | 5.067 ms | 5.685 ms | 40.999 ms | 59.470 ms | 4.726 ms | 7.324 ms | 7.356 ms | 11.408 ms | 15.182 ms | 0.83x | 0.93x | 0.83x | 0.12x | 0.08x | 0.65x | 0.64x | 0.41x | 0.31x |
| `game_of_life` | `idiomatic` | 120.235 ms | 161.326 ms | 104.995 ms | 108.067 ms | 829.473 ms | 108.158 ms | 149.148 ms | 225.431 ms | 409.359 ms | 134.276 ms | 0.90x | 0.67x | 1.03x | 1.00x | 0.13x | 0.73x | 0.48x | 0.26x | 0.81x |
| `game_of_life` | `optimized` | 2.526 ms | 1.935 ms | 2.526 ms | 4.388 ms | 24.810 ms | 2.373 ms | 2.428 ms | 5.856 ms | 2.871 ms | 2.794 ms | 0.94x | 1.23x | 0.94x | 0.54x | 0.10x | 0.98x | 0.41x | 0.83x | 0.85x |
| `sparse_spmv` | `idiomatic` | 110.799 ms | 139.156 ms | 127.943 ms | 385.252 ms | 327.292 ms | 136.160 ms | 95.964 ms | 134.437 ms | 159.026 ms | 183.992 ms | 1.23x | 0.98x | 1.06x | 0.35x | 0.42x | 1.42x | 1.01x | 0.86x | 0.74x |
| `sparse_spmv` | `optimized` | 34.873 ms | 139.155 ms | 33.488 ms | 122.396 ms | 224.417 ms | 7.574 ms | 30.975 ms | 134.193 ms | 504.099 ms | 373.648 ms | 0.22x | 0.05x | 0.23x | 0.06x | 0.03x | 0.24x | 0.06x | 0.02x | 0.02x |
| `bloom_filter` | `idiomatic` | 6.996 ms | 6.736 ms | 6.756 ms | 14.288 ms | 64.092 ms | 9.973 ms | 11.787 ms | 16.301 ms | 13.791 ms | 10.542 ms | 1.43x | 1.48x | 1.48x | 0.70x | 0.16x | 0.85x | 0.61x | 0.72x | 0.95x |
| `bloom_filter` | `optimized` | 5.831 ms | 4.457 ms | 5.554 ms | 22.707 ms | 91.278 ms | 7.959 ms | 9.359 ms | 14.051 ms | 9.668 ms | 11.616 ms | 1.36x | 1.79x | 1.43x | 0.35x | 0.09x | 0.85x | 0.57x | 0.82x | 0.69x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 7.616 ms | 6.118 ms | 5.762 ms | 10.344 ms | 20.465 ms | 6.396 ms | 5.336 ms | 10.455 ms | 10.424 ms | 7.511 ms | 0.84x | 1.05x | 1.11x | 0.62x | 0.31x | 1.20x | 0.61x | 0.61x | 0.85x |
| `aho_corasick` | `optimized` | 2.423 ms | 2.842 ms | 2.346 ms | 5.198 ms | 9.241 ms | 2.913 ms | 2.811 ms | 3.146 ms | 3.662 ms | 4.071 ms | 1.20x | 1.03x | 1.24x | 0.56x | 0.32x | 1.04x | 0.93x | 0.80x | 0.72x |
| `suffix_array` | `idiomatic` | 15.600 ms | 15.953 ms | 15.686 ms | 28.761 ms | 40.619 ms | 16.487 ms | 14.209 ms | 22.388 ms | 24.170 ms | 20.112 ms | 1.06x | 1.03x | 1.05x | 0.57x | 0.41x | 1.16x | 0.74x | 0.68x | 0.82x |
| `suffix_array` | `optimized` | 10.539 ms | 10.325 ms | 10.310 ms | 18.229 ms | 25.681 ms | 10.404 ms | 10.882 ms | 10.454 ms | 11.932 ms | 13.359 ms | 0.99x | 1.01x | 1.01x | 0.57x | 0.41x | 0.96x | 1.00x | 0.87x | 0.78x |
| `regex_nfa` | `idiomatic` | 36.905 ms | 43.706 ms | 33.780 ms | 78.462 ms | 124.066 ms | 46.454 ms | 44.259 ms | 216.232 ms | 1.493 s | 185.907 ms | 1.26x | 1.06x | 1.38x | 0.59x | 0.37x | 1.05x | 0.21x | 0.03x | 0.25x |
| `regex_nfa` | `optimized` | 2.417 ms | 2.365 ms | 2.413 ms | 5.408 ms | 14.224 ms | 2.741 ms | 2.271 ms | 2.940 ms | 3.715 ms | 4.113 ms | 1.13x | 1.16x | 1.14x | 0.51x | 0.19x | 1.21x | 0.93x | 0.74x | 0.67x |
| `sat_dpll` | `idiomatic` | 32.736 ms | 25.931 ms | 32.703 ms | 69.709 ms | 153.311 ms | 29.657 ms | 30.033 ms | 48.159 ms | 47.451 ms | 68.015 ms | 0.91x | 1.14x | 0.91x | 0.43x | 0.19x | 0.99x | 0.62x | 0.63x | 0.44x |
| `sat_dpll` | `optimized` | 3.935 ms | 3.275 ms | 3.264 ms | 9.704 ms | 18.140 ms | 6.994 ms | 4.388 ms | 4.901 ms | 5.943 ms | 9.455 ms | 1.78x | 2.14x | 2.14x | 0.72x | 0.39x | 1.59x | 1.43x | 1.18x | 0.74x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 15.180 ms | 18.030 ms | 16.543 ms | 44.449 ms | 108.104 ms | 19.218 ms | 18.625 ms | 52.735 ms | 48.199 ms | 36.534 ms | 1.27x | 1.07x | 1.16x | 0.43x | 0.18x | 1.03x | 0.36x | 0.40x | 0.53x |
| `bilateral_grid` | `optimized` | 7.470 ms | 7.622 ms | 8.211 ms | 17.381 ms | 42.483 ms | 11.767 ms | 11.838 ms | 12.252 ms | 45.324 ms | 25.486 ms | 1.58x | 1.54x | 1.43x | 0.68x | 0.28x | 0.99x | 0.96x | 0.26x | 0.46x |
| `camera_pipe` | `idiomatic` | 21.157 ms | 18.396 ms | 23.204 ms | 22.419 ms | 246.681 ms | 36.720 ms | 29.445 ms | 129.937 ms | 216.844 ms | 33.999 ms | 1.74x | 2.00x | 1.58x | 1.64x | 0.15x | 1.25x | 0.28x | 0.17x | 1.08x |
| `camera_pipe` | `optimized` | 16.205 ms | 16.597 ms | 16.625 ms | 21.215 ms | 141.699 ms | 26.088 ms | 18.242 ms | 100.690 ms | 118.604 ms | 24.186 ms | 1.61x | 1.57x | 1.57x | 1.23x | 0.18x | 1.43x | 0.26x | 0.22x | 1.08x |
| `nl_means` | `idiomatic` | 93.481 ms | 92.376 ms | 96.113 ms | 228.068 ms | 457.938 ms | 110.154 ms | 105.448 ms | 204.079 ms | 175.809 ms | 110.559 ms | 1.18x | 1.19x | 1.15x | 0.48x | 0.24x | 1.04x | 0.54x | 0.63x | 1.00x |
| `nl_means` | `optimized` | 59.951 ms | 64.798 ms | 36.643 ms | 138.515 ms | 173.630 ms | 70.383 ms | 69.807 ms | 73.082 ms | 146.347 ms | 205.804 ms | 1.17x | 1.09x | 1.92x | 0.51x | 0.41x | 1.01x | 0.96x | 0.48x | 0.34x |
| `jacobi_2d` | `idiomatic` | 123.140 ms | 128.512 ms | 126.301 ms | 357.888 ms | 413.497 ms | 129.275 ms | 120.593 ms | 137.182 ms | 167.569 ms | 146.620 ms | 1.05x | 1.01x | 1.02x | 0.36x | 0.31x | 1.07x | 0.94x | 0.77x | 0.88x |
| `jacobi_2d` | `optimized` | 109.772 ms | 109.004 ms | 52.067 ms | 341.981 ms | 388.992 ms | 132.750 ms | 117.628 ms | 118.066 ms | 327.691 ms | 566.384 ms | 1.21x | 1.22x | 2.55x | 0.39x | 0.34x | 1.13x | 1.12x | 0.41x | 0.23x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 3.852 ms | 3.302 ms | 3.680 ms | 7.156 ms | 61.330 ms | 9.891 ms | 3.644 ms | 36.877 ms | 67.825 ms | 23.141 ms | 2.57x | 3.00x | 2.69x | 1.38x | 0.16x | 2.71x | 0.27x | 0.15x | 0.43x |
| `blake3` | `optimized` | 3.567 ms | 3.266 ms | 12.148 ms | 3.525 ms | 52.698 ms | 6.100 ms | 2.723 ms | 34.095 ms | 179.830 ms | 218.896 ms | 1.71x | 1.87x | 0.50x | 1.73x | 0.12x | 2.24x | 0.18x | 0.03x | 0.03x |
| `bedcov` | `idiomatic` | 30.256 ms | 35.322 ms | 34.234 ms | 55.369 ms | 168.522 ms | 46.399 ms | 53.044 ms | 681.341 ms | 923.114 ms | 166.850 ms | 1.53x | 1.31x | 1.36x | 0.84x | 0.28x | 0.87x | 0.07x | 0.05x | 0.28x |
| `bedcov` | `optimized` | 29.815 ms | 27.740 ms | 28.718 ms | 37.943 ms | 90.180 ms | 36.771 ms | 35.415 ms | 38.886 ms | 41.658 ms | 43.406 ms | 1.23x | 1.33x | 1.28x | 0.97x | 0.41x | 1.04x | 0.95x | 0.88x | 0.85x |
| `gorilla` | `idiomatic` | 13.019 ms | 8.663 ms | 10.376 ms | 20.898 ms | 83.044 ms | 13.100 ms | 12.532 ms | 41.759 ms | 44.374 ms | 17.506 ms | 1.01x | 1.51x | 1.26x | 0.63x | 0.16x | 1.05x | 0.31x | 0.30x | 0.75x |
| `gorilla` | `optimized` | 4.460 ms | 4.222 ms | 4.202 ms | 7.682 ms | 61.244 ms | 6.411 ms | 6.496 ms | 16.777 ms | 15.168 ms | 13.094 ms | 1.44x | 1.52x | 1.53x | 0.83x | 0.10x | 0.99x | 0.38x | 0.42x | 0.49x |
| `fannkuch_redux` | `idiomatic` | 10.804 ms | 6.353 ms | 12.389 ms | 3.448 ms | 22.377 ms | 6.145 ms | 5.122 ms | 8.805 ms | 11.415 ms | 17.101 ms | 0.57x | 0.97x | 0.50x | 1.78x | 0.27x | 1.20x | 0.70x | 0.54x | 0.36x |
| `fannkuch_redux` | `optimized` | 4.424 ms | 3.562 ms | 4.286 ms | 2.770 ms | 17.749 ms | 4.109 ms | 4.401 ms | 5.505 ms | 8.038 ms | 7.165 ms | 0.93x | 1.15x | 0.96x | 1.48x | 0.23x | 0.93x | 0.75x | 0.51x | 0.57x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 6.222 ms | 12.445 ms | 7.810 ms | 17.645 ms | 95.157 ms | 35.225 ms | 12.947 ms | 1.108 s | 54.564 ms | 44.066 ms | 5.66x | 2.83x | 4.51x | 2.00x | 0.37x | 2.72x | 0.03x | 0.65x | 0.80x |
| `richards` | `optimized` | 6.976 ms | 10.115 ms | 10.342 ms | 8.750 ms | 52.712 ms | 10.252 ms | 10.550 ms | 15.776 ms | 18.257 ms | 21.453 ms | 1.47x | 1.01x | 0.99x | 1.17x | 0.19x | 0.97x | 0.65x | 0.56x | 0.48x |
| `havlak` | `idiomatic` | 16.098 ms | 27.507 ms | 14.526 ms | 8.777 ms | 44.556 ms | 9.943 ms | 19.013 ms | 41.377 ms | 124.593 ms | 28.761 ms | 0.62x | 0.36x | 0.68x | 1.13x | 0.22x | 0.52x | 0.24x | 0.08x | 0.35x |
| `havlak` | `optimized` | 6.399 ms | 4.836 ms | 6.750 ms | 9.931 ms | 18.195 ms | 10.535 ms | 6.241 ms | 9.152 ms | 9.976 ms | 11.202 ms | 1.65x | 2.18x | 1.56x | 1.06x | 0.58x | 1.69x | 1.15x | 1.06x | 0.94x |
| `conjugate_gradient` | `idiomatic` | 47.711 ms | 68.405 ms | 62.211 ms | 180.848 ms | 132.159 ms | 47.977 ms | 52.157 ms | 68.393 ms | 83.278 ms | 87.382 ms | 1.01x | 0.70x | 0.77x | 0.27x | 0.36x | 0.92x | 0.70x | 0.58x | 0.55x |
| `conjugate_gradient` | `optimized` | 40.702 ms | 50.126 ms | 43.529 ms | 137.290 ms | 175.415 ms | 46.525 ms | 42.704 ms | 41.964 ms | 146.076 ms | 122.063 ms | 1.14x | 0.93x | 1.07x | 0.34x | 0.27x | 1.09x | 1.11x | 0.32x | 0.38x |
| `factor_rho` | `idiomatic` | 15.555 ms | 15.664 ms | 15.536 ms | 14.916 ms | 22.136 ms | 17.183 ms | 16.702 ms | 20.169 ms | 18.650 ms | 18.753 ms | 1.10x | 1.10x | 1.11x | 1.15x | 0.78x | 1.03x | 0.85x | 0.92x | 0.92x |
| `factor_rho` | `optimized` | 8.049 ms | 7.917 ms | 7.992 ms | 11.498 ms | 26.922 ms | 7.134 ms | 7.264 ms | 11.644 ms | 9.133 ms | 7.742 ms | 0.89x | 0.90x | 0.89x | 0.62x | 0.26x | 0.98x | 0.61x | 0.78x | 0.92x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, ultra, dew, dew_cc, dew_rs, dew_zig, dew_k1).
