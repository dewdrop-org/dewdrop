# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, blood, ultra, kova, dew, dew_cc, dew_rs, dew_zig, dew_k1. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `Apple M1 (macOS 27.3 arm64)`
- **C**: `clang version 22.1.8` (`zig cc -target aarch64-macos -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.101.0 (4fe83d837 2026-12-22)` (`--edition=2021 -C opt-level=3 -C lto=fat -C codegen-units=1`, native aarch64-apple-darwin)
- **Zig**: `0.17.1` (`zig build-exe -target aarch64-macos -OReleaseFast -lc`)
- **Goose**: `goose v2026.8 (runtime 1e2d8f3cff4f)` (`goose build -O2` via `zig cc -target aarch64-macos`, upstream release)
- **Faun**: `faun 0.1.0` (`faun build --target=aarch64-macos`)
- **Blood**: `blood 0.0.30 (#b47e811c, store vintage #0a10e4f8)` (`blood build --release --opt 3`, native aarch64-apple-darwin)
- **UltraLang**: `ultra v0.89` (`ultra build --target macos-arm64`, zero-libc Mach-O)
- **Kova**: `kova 0.4.0 (commit 120fb9428b39)` (`kova build --release --no-cache --target=macos-arm64`, custom native backend & linker)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=aarch64 --os=macos` (128-bit NEON, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=aarch64 --os=macos` (direct-to-SSA C99 + pure-Dew libc, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop Rust**: Self-hosted `build/dew build --opt=release --target=aarch64 --os=macos` (direct-to-SSA Rust + `stdlib/rust_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop Zig**: Self-hosted `build/dew build --opt=release --zig-lib-dir <zig/lib> --target=aarch64 --os=macos` (direct-to-SSA Zig 0.17.1 + `stdlib/zig_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop K1**: Self-hosted `build/dew build --opt=release --target=aarch64 --os=macos` (direct-to-SSA K1 + `stdlib/k1_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 1.0747× | 39 |
| Rust | 131 | 1.0413× | 44 |
| Zig | 131 | 1.0185× | 48 |
| Upstream Goose | 129 | 1.0232× | 45 |
| Faun | 131 | 0.6330× | 104 |
| Blood | 131 | 1.0274× | 51 |
| UltraLang | 131 | 0.5311× | 104 |
| Kova | 131 | 0.7590× | 87 |
| Dewdrop C (`dew cc`) | 131 | 0.8274× | 81 |
| Dewdrop Rust | 131 | 0.4939× | 112 |
| Dewdrop Zig | 131 | 0.2382× | 127 |
| Dewdrop K1 | 131 | 0.4961× | 111 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.03x | 1.06x | 1.04x | 1.70x | 1.05x | 2.02x | 1.42x | 1.07x | 1.30x | 2.18x | 4.51x | 2.17x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.04x | 1.10x | 0.96x | 1.69x | 1.01x | 1.92x | 1.45x | 1.02x | 1.16x | 2.58x | 4.07x | 1.60x |
| Best-Case Optimized | 64 | 1.00x | 1.02x | 1.01x | 1.14x | 1.71x | 1.08x | 2.14x | 1.38x | 1.14x | 1.47x | 1.82x | 5.02x | 2.97x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 0.96x | 0.93x | 1.04x | 1.36x | 0.98x | 5.00x | 1.34x | 1.23x | 1.61x | 2.00x | 7.23x | 5.24x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.06x | 0.95x | 1.02x | 1.72x | 1.03x | 2.17x | 1.34x | 1.07x | 1.10x | 3.13x | 12.28x | 2.37x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 0.96x | 1.11x | 1.32x | 1.08x | 1.27x | 1.36x | 1.30x | 1.23x | 1.72x | 3.27x | 1.69x |
| Sorting & Substring Search | 8 | 1.00x | 0.68x | 1.02x | 1.07x | 1.72x | 0.84x | 1.72x | 1.01x | 0.98x | 1.76x | 1.61x | 4.07x | 1.86x |
| Graph Algorithms | 6 | 1.00x | 0.86x | 0.98x | 0.93x | 1.90x | 1.10x | 1.61x | 1.17x | 0.94x | 1.40x | 1.84x | 2.44x | 1.43x |
| Standard Library & Data Structures | 9 | 1.00x | 1.17x | 1.36x | 1.04x | 1.60x | 0.92x | 1.32x | 1.18x | 0.85x | 1.46x | 1.79x | 5.73x | 1.68x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.11x | 1.33x | 1.00x | 2.67x | 1.00x | 2.80x | 1.86x | 1.09x | 1.37x | 3.00x | 9.91x | 5.53x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 0.98x | 1.05x | 1.56x | 1.17x | 1.64x | 1.30x | 1.22x | 1.36x | 2.70x | 5.07x | 1.52x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.00x | 1.08x | 1.90x | 1.06x | 1.61x | 1.35x | 0.96x | 0.90x | 1.62x | 2.57x | 2.14x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.20x | 1.17x | 1.03x | 1.87x | 1.04x | 1.63x | 1.53x | 0.98x | 1.30x | 2.39x | 2.65x | 1.63x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.00x | 1.00x | 0.96x | 1.62x | 1.06x | 1.99x | 1.36x | 0.70x | 1.77x | 1.66x | 4.30x | 2.16x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.12x | 1.08x | 0.95x | 1.28x | 1.14x | 2.38x | 1.34x | 0.66x | 0.63x | 1.64x | 2.72x | 1.57x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.03x | 1.02x | 1.07x | 1.46x | 1.10x | 1.30x | 1.24x | 1.22x | 1.23x | 1.90x | 2.28x | 1.44x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.07x | 1.24x | 1.20x | 2.77x | 1.19x | 5.27x | 3.04x | 1.42x | 1.48x | 5.30x | 12.41x | 4.05x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.00x | 0.97x | 1.09x | 1.70x | 1.00x | 2.14x | 1.65x | 1.52x | 1.38x | 2.88x | 5.13x | 2.16x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.08x | 1.01x | 1.06x | 1.64x | 1.14x | 1.67x | 1.35x | 1.39x | 1.34x | 1.90x | 2.46x | 1.60x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Kova Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size | Dewdrop Rust Build / Size | Dewdrop Zig Build / Size | Dewdrop K1 Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 556 ms / 66.6 KiB | 2456 ms / 467.1 KiB | 862 ms / 85.7 KiB | 1899 ms / 75.4 KiB | 309 ms / 80.7 KiB | 2436 ms / 181.2 KiB | 23 ms / 49.5 KiB | 271 ms / 181.7 KiB | 484 ms / 140.7 KiB | 487 ms / 158.4 KiB | 641 ms / 421.3 KiB | 1870 ms / 923.1 KiB | 691 ms / 486.3 KiB |
| `02_int_crypto` | 559 ms / 66.6 KiB | 2346 ms / 451.8 KiB | 765 ms / 86.7 KiB | 1959 ms / 75.0 KiB | 282 ms / 80.7 KiB | 670 ms / 181.3 KiB | 17 ms / 49.4 KiB | 264 ms / 181.7 KiB | 466 ms / 141.5 KiB | 485 ms / 158.9 KiB | 639 ms / 437.3 KiB | 1848 ms / 1038.0 KiB | 379 ms / 453.6 KiB |
| `03_parsing_codecs` | 495 ms / 67.5 KiB | 2392 ms / 452.5 KiB | 2004 ms / 119.9 KiB | 1978 ms / 92.1 KiB | 210 ms / 96.8 KiB | 734 ms / 197.4 KiB | 12 ms / 49.5 KiB | 267 ms / 197.8 KiB | 341 ms / 142.1 KiB | 341 ms / 159.1 KiB | 369 ms / 438.2 KiB | 1983 ms / 1538.4 KiB | 347 ms / 421.8 KiB |
| `04_sorting_search` | 419 ms / 51.2 KiB | 2316 ms / 453.8 KiB | 1131 ms / 87.8 KiB | 1936 ms / 76.1 KiB | 153 ms / 80.7 KiB | 1108 ms / 229.8 KiB | 9 ms / 33.6 KiB | 272 ms / 197.8 KiB | 483 ms / 226.7 KiB | 350 ms / 142.5 KiB | 354 ms / 421.6 KiB | 9977 ms / 45172.6 KiB | 339 ms / 405.8 KiB |
| `05_graphs` | 198 ms / 51.0 KiB | 2165 ms / 436.0 KiB | 890 ms / 118.8 KiB | 2005 ms / 75.0 KiB | 139 ms / 80.7 KiB | 723 ms / 197.4 KiB | 7 ms / 33.2 KiB | 267 ms / 181.7 KiB | 345 ms / 158.0 KiB | 358 ms / 142.7 KiB | 357 ms / 405.2 KiB | 2204 ms / 2940.5 KiB | 346 ms / 405.2 KiB |
| `06_stdlib_collections` | 532 ms / 67.6 KiB | 2587 ms / 471.4 KiB | 1143 ms / 88.8 KiB | 1993 ms / 91.9 KiB | 224 ms / 96.8 KiB | 850 ms / 229.8 KiB | 10 ms / 33.5 KiB | 276 ms / 197.8 KiB | 371 ms / 190.8 KiB | 367 ms / 159.4 KiB | 372 ms / 422.3 KiB | 3024 ms / 6815.8 KiB | 356 ms / 422.4 KiB |
| `07_numerical_linalg` | 492 ms / 51.0 KiB | 2254 ms / 450.8 KiB | 657 ms / 86.6 KiB | 1987 ms / 74.7 KiB | 169 ms / 64.6 KiB | 588 ms / 181.2 KiB | 13 ms / 33.2 KiB | 260 ms / 181.7 KiB | 335 ms / 141.5 KiB | 354 ms / 142.8 KiB | 354 ms / 405.0 KiB | 2532 ms / 4649.7 KiB | 352 ms / 421.4 KiB |
| `08_codecs_hashing` | 389 ms / 50.4 KiB | 2214 ms / 451.3 KiB | 600 ms / 69.5 KiB | 1923 ms / 74.9 KiB | 124 ms / 64.6 KiB | 523 ms / 181.2 KiB | 8 ms / 33.3 KiB | 250 ms / 165.5 KiB | 343 ms / 125.5 KiB | 352 ms / 142.1 KiB | 348 ms / 421.4 KiB | 2626 ms / 5131.5 KiB | 343 ms / 405.1 KiB |
| `09_dp_search` | 424 ms / 51.3 KiB | 2201 ms / 434.8 KiB | 682 ms / 86.8 KiB | 2017 ms / 74.7 KiB | 179 ms / 64.6 KiB | 528 ms / 181.3 KiB | 7 ms / 33.4 KiB | 249 ms / 165.5 KiB | 337 ms / 124.4 KiB | 373 ms / 142.9 KiB | 363 ms / 405.2 KiB | 1844 ms / 1134.5 KiB | 340 ms / 405.5 KiB |
| `10_text_encoding` | 262 ms / 52.0 KiB | 2356 ms / 451.3 KiB | 851 ms / 90.0 KiB | 2803 ms / 91.9 KiB | 223 ms / 80.7 KiB | 777 ms / 197.4 KiB | 11 ms / 33.5 KiB | 277 ms / 197.8 KiB | 355 ms / 174.2 KiB | 384 ms / 143.1 KiB | 370 ms / 437.4 KiB | 1716 ms / 570.3 KiB | 366 ms / 421.5 KiB |
| `11_geometry_spatial` | 466 ms / 51.9 KiB | 2314 ms / 452.2 KiB | 9712 ms / 404.2 KiB | 2175 ms / 91.7 KiB | 171 ms / 80.7 KiB | 755 ms / 197.4 KiB | 9 ms / 33.5 KiB | 258 ms / 181.7 KiB | 368 ms / 190.5 KiB | 369 ms / 143.1 KiB | 374 ms / 421.3 KiB | 1779 ms / 555.8 KiB | 343 ms / 405.5 KiB |
| `12_math_sim` | 468 ms / 67.6 KiB | 2329 ms / 450.8 KiB | 811 ms / 87.0 KiB | 1861 ms / 75.0 KiB | 190 ms / 80.7 KiB | 626 ms / 181.2 KiB | 14 ms / 49.4 KiB | 251 ms / 181.7 KiB | 331 ms / 141.6 KiB | 362 ms / 159.3 KiB | 345 ms / 421.4 KiB | 2712 ms / 5794.8 KiB | 328 ms / 405.4 KiB |
| `13_automata_sat` | 309 ms / 67.8 KiB | 2344 ms / 451.4 KiB | 708 ms / 87.9 KiB | 2340 ms / 91.4 KiB | 265 ms / 80.7 KiB | 736 ms / 181.4 KiB | 11 ms / 33.4 KiB | 267 ms / 197.8 KiB | 343 ms / 173.9 KiB | 357 ms / 159.5 KiB | 362 ms / 437.5 KiB | 1962 ms / 1779.4 KiB | 347 ms / 421.7 KiB |
| `14_image_halide` | 757 ms / 67.8 KiB | 2541 ms / 467.8 KiB | 799 ms / 87.1 KiB | 2276 ms / 91.9 KiB | 321 ms / 96.8 KiB | 1016 ms / 213.5 KiB | 19 ms / 49.8 KiB | 261 ms / 214.0 KiB | 350 ms / 173.9 KiB | 367 ms / 159.9 KiB | 410 ms / 454.0 KiB | 2195 ms / 3102.5 KiB | 376 ms / 438.0 KiB |
| `15_crypto_combinatorics` | 596 ms / 67.3 KiB | 2372 ms / 451.8 KiB | 1166 ms / 103.6 KiB | 2284 ms / 91.2 KiB | 430 ms / 113.0 KiB | 1078 ms / 181.4 KiB | 19 ms / 49.6 KiB | 268 ms / 197.8 KiB | 350 ms / 173.9 KiB | 357 ms / 159.4 KiB | 381 ms / 437.9 KiB | 2274 ms / 3957.4 KiB | 394 ms / 469.9 KiB |
| `16_runtime_dispatch` | 629 ms / 68.4 KiB | 2529 ms / 470.2 KiB | 1063 ms / 103.6 KiB | 2814 ms / 108.3 KiB | 268 ms / 113.0 KiB | 831 ms / 197.5 KiB | 22 ms / 66.1 KiB | 272 ms / 214.0 KiB | 372 ms / 238.5 KiB | 378 ms / 160.3 KiB | 385 ms / 438.0 KiB | 1685 ms / 909.4 KiB | 375 ms / 438.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 2.554 ms | 2.100 ms | 2.121 ms | 2.575 ms | 2.928 ms | 1.380 ms | 3.696 ms | 2.693 ms | 2.574 ms | 2.553 ms | 3.018 ms | 3.506 ms | 2.539 ms | 1.01x | 1.23x | 1.21x | 1.00x | 0.88x | 1.87x | 0.70x | 0.96x | 1.01x | 0.85x | 0.73x | 1.01x |
| `nbody` | `optimized` | 1.194 ms | 1.228 ms | 1.273 ms | 1.229 ms | 1.335 ms | 1.199 ms | 4.017 ms | 2.141 ms | 2.232 ms | 2.542 ms | 2.090 ms | 20.543 ms | 22.251 ms | 1.87x | 1.82x | 1.75x | 1.82x | 1.67x | 1.86x | 0.56x | 1.04x | 0.88x | 1.07x | 0.11x | 0.10x |
| `mandelbrot` | `idiomatic` | 12.974 ms | 13.781 ms | 13.796 ms | 13.796 ms | 15.735 ms | 13.785 ms | 41.461 ms | 13.711 ms | 6.878 ms | 6.902 ms | 13.063 ms | 14.422 ms | 14.290 ms | 0.53x | 0.50x | 0.50x | 0.50x | 0.44x | 0.50x | 0.17x | 0.50x | 1.00x | 0.53x | 0.48x | 0.48x |
| `mandelbrot` | `optimized` | 510.54 us | 542.34 us | 548.77 us | 582.79 us | 767.32 us | 574.59 us | 3.541 ms | 600.38 us | 1.163 ms | 1.122 ms | 1.121 ms | 10.419 ms | 5.801 ms | 2.28x | 2.14x | 2.12x | 2.00x | 1.52x | 2.02x | 0.33x | 1.94x | 1.04x | 1.04x | 0.11x | 0.20x |
| `matmul` | `idiomatic` | 1.558 ms | 1.248 ms | 1.252 ms | 1.152 ms | 1.262 ms | 1.924 ms | 7.200 ms | 1.762 ms | 785.89 us | 784.33 us | 2.826 ms | 4.707 ms | 1.788 ms | 0.50x | 0.63x | 0.63x | 0.68x | 0.62x | 0.41x | 0.11x | 0.45x | 1.00x | 0.28x | 0.17x | 0.44x |
| `matmul` | `optimized` | 100.33 us | 97.70 us | 103.06 us | 175.83 us | 389.24 us | 143.67 us | 1.889 ms | 288.57 us | 330.89 us | 784.37 us | 324.51 us | 3.308 ms | 3.635 ms | 3.30x | 3.39x | 3.21x | 1.88x | 0.85x | 2.30x | 0.18x | 1.15x | 0.42x | 1.02x | 0.10x | 0.09x |
| `spectral_norm` | `idiomatic` | 7.217 ms | 5.487 ms | 5.426 ms | 5.533 ms | 5.764 ms | 5.475 ms | 25.107 ms | 5.699 ms | 7.409 ms | 7.632 ms | 14.094 ms | 14.074 ms | 6.117 ms | 1.03x | 1.35x | 1.37x | 1.34x | 1.29x | 1.35x | 0.30x | 1.30x | 0.97x | 0.53x | 0.53x | 1.21x |
| `spectral_norm` | `optimized` | 1.307 ms | 1.291 ms | 1.304 ms | 1.346 ms | 2.892 ms | 1.306 ms | 23.972 ms | 2.812 ms | 2.259 ms | 7.631 ms | 1.340 ms | 24.140 ms | 31.796 ms | 1.73x | 1.75x | 1.73x | 1.68x | 0.78x | 1.73x | 0.09x | 0.80x | 0.30x | 1.69x | 0.09x | 0.07x |
| `raytrace_spheres` | `idiomatic` | 483.17 us | 564.58 us | 565.72 us | 630.09 us | 642.82 us | 603.37 us | 1.696 ms | 686.16 us | 456.19 us | 497.76 us | 4.581 ms | 4.535 ms | 3.348 ms | 0.94x | 0.81x | 0.81x | 0.72x | 0.71x | 0.76x | 0.27x | 0.66x | 0.92x | 0.10x | 0.10x | 0.14x |
| `raytrace_spheres` | `optimized` | 272.08 us | 275.67 us | 186.01 us | 249.39 us | 338.92 us | 205.37 us | 1.265 ms | 274.81 us | 351.68 us | 497.63 us | 548.12 us | 5.862 ms | 3.102 ms | 1.29x | 1.28x | 1.89x | 1.41x | 1.04x | 1.71x | 0.28x | 1.28x | 0.71x | 0.64x | 0.06x | 0.11x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 1.034 ms | 1.179 ms | 1.252 ms | 825.36 us | 2.234 ms | 1.749 ms | 1.500 ms | 2.318 ms | 755.00 us | 751.08 us | 4.838 ms | 3.553 ms | 1.488 ms | 0.73x | 0.64x | 0.60x | 0.91x | 0.34x | 0.43x | 0.50x | 0.33x | 1.01x | 0.16x | 0.21x | 0.51x |
| `sieve` | `optimized` | 314.09 us | 313.49 us | 316.02 us | 462.70 us | 787.93 us | 361.42 us | 687.26 us | 324.94 us | 242.52 us | 164.69 us | 450.16 us | 1.270 ms | 612.78 us | 0.77x | 0.77x | 0.77x | 0.52x | 0.31x | 0.67x | 0.35x | 0.75x | 1.47x | 0.54x | 0.19x | 0.40x |
| `sha256` | `idiomatic` | 1.194 ms | 1.216 ms | 1.168 ms | 1.252 ms | 1.622 ms | 1.250 ms | 1.780 ms | 1.181 ms | 1.090 ms | 1.180 ms | 3.779 ms | 19.430 ms | 1.240 ms | 0.91x | 0.90x | 0.93x | 0.87x | 0.67x | 0.87x | 0.61x | 0.92x | 0.92x | 0.29x | 0.06x | 0.88x |
| `sha256` | `optimized` | 734.00 us | 1.268 ms | 765.16 us | 764.16 us | 1.124 ms | 730.71 us | 1.345 ms | 821.78 us | 1.018 ms | 920.12 us | 4.972 ms | 20.928 ms | 950.47 us | 1.39x | 0.80x | 1.33x | 1.33x | 0.91x | 1.39x | 0.76x | 1.24x | 1.11x | 0.20x | 0.05x | 1.07x |
| `chacha20` | `idiomatic` | 1.592 ms | 1.591 ms | 1.592 ms | 1.591 ms | 2.681 ms | 1.593 ms | 4.685 ms | 1.926 ms | 1.698 ms | 1.867 ms | 11.427 ms | 48.464 ms | 2.015 ms | 1.07x | 1.07x | 1.07x | 1.07x | 0.63x | 1.07x | 0.36x | 0.88x | 0.91x | 0.15x | 0.04x | 0.84x |
| `chacha20` | `optimized` | 764.47 us | 835.05 us | 504.04 us | 620.57 us | 2.098 ms | 504.34 us | 3.345 ms | 1.616 ms | 1.581 ms | 1.899 ms | 2.710 ms | 84.065 ms | 10.721 ms | 2.07x | 1.89x | 3.14x | 2.55x | 0.75x | 3.13x | 0.47x | 0.98x | 0.83x | 0.58x | 0.02x | 0.15x |
| `fft` | `idiomatic` | 136.25 us | 147.63 us | 144.54 us | 146.52 us | 191.41 us | 151.11 us | 195.56 us | 172.96 us | 164.74 us | 166.04 us | 231.14 us | 354.80 us | 298.04 us | 1.21x | 1.12x | 1.14x | 1.12x | 0.86x | 1.09x | 0.84x | 0.95x | 0.99x | 0.71x | 0.46x | 0.55x |
| `fft` | `optimized` | 76.47 us | 53.03 us | 57.81 us | 80.85 us | 81.05 us | 64.92 us | 237.45 us | 97.80 us | 71.47 us | 95.32 us | 112.36 us | 705.60 us | 515.53 us | 0.93x | 1.35x | 1.24x | 0.88x | 0.88x | 1.10x | 0.30x | 0.73x | 0.75x | 0.64x | 0.10x | 0.14x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 149.11 us | 87.35 us | 83.95 us | 201.26 us | 140.74 us | 89.75 us | 141.21 us | 110.28 us | 160.51 us | 172.24 us | 226.57 us | 243.58 us | 167.91 us | 1.08x | 1.84x | 1.91x | 0.80x | 1.14x | 1.79x | 1.14x | 1.46x | 0.93x | 0.71x | 0.66x | 0.96x |
| `json_parse` | `optimized` | 77.94 us | 76.81 us | 71.99 us | 67.60 us | 111.36 us | 72.01 us | 130.33 us | 107.82 us | 140.76 us | 172.23 us | 194.36 us | 2.259 ms | 329.14 us | 1.81x | 1.83x | 1.96x | 2.08x | 1.26x | 1.95x | 1.08x | 1.31x | 0.82x | 0.72x | 0.06x | 0.43x |
| `csv_parse` | `idiomatic` | 456.62 us | 628.76 us | 505.00 us | 592.75 us | 590.61 us | 879.14 us | 655.26 us | 1.056 ms | 725.50 us | 524.41 us | 1.254 ms | 1.767 ms | 829.35 us | 1.59x | 1.15x | 1.44x | 1.22x | 1.23x | 0.83x | 1.11x | 0.69x | 1.38x | 0.58x | 0.41x | 0.87x |
| `csv_parse` | `optimized` | 426.12 us | 429.20 us | 439.48 us | 468.23 us | 599.60 us | 415.47 us | 532.17 us | 830.71 us | 646.91 us | 524.39 us | 717.55 us | 4.098 ms | 1.103 ms | 1.52x | 1.51x | 1.47x | 1.38x | 1.08x | 1.56x | 1.22x | 0.78x | 1.23x | 0.90x | 0.16x | 0.59x |
| `base64` | `idiomatic` | 266.55 us | 329.28 us | 279.98 us | 307.87 us | 353.25 us | 346.47 us | 419.80 us | 398.17 us | 297.60 us | 307.76 us | 662.14 us | 833.50 us | 401.34 us | 1.12x | 0.90x | 1.06x | 0.97x | 0.84x | 0.86x | 0.71x | 0.75x | 0.97x | 0.45x | 0.36x | 0.74x |
| `base64` | `optimized` | 235.72 us | 237.96 us | 247.62 us | 247.55 us | 247.92 us | 249.64 us | 380.15 us | 279.23 us | 240.19 us | 269.44 us | 251.03 us | 459.75 us | 245.25 us | 1.02x | 1.01x | 0.97x | 0.97x | 0.97x | 0.96x | 0.63x | 0.86x | 0.89x | 0.96x | 0.52x | 0.98x |
| `lz_compress` | `idiomatic` | 301.93 us | 332.42 us | 303.27 us | 345.52 us | 450.37 us | 384.00 us | 374.16 us | 449.73 us | 346.63 us | 350.18 us | 609.79 us | 823.27 us | 377.89 us | 1.15x | 1.04x | 1.14x | 1.00x | 0.77x | 0.90x | 0.93x | 0.77x | 0.99x | 0.57x | 0.42x | 0.92x |
| `lz_compress` | `optimized` | 243.68 us | 249.71 us | 245.52 us | 301.69 us | 375.54 us | 271.89 us | 247.39 us | 285.33 us | 316.22 us | 267.54 us | 295.41 us | 434.59 us | 267.00 us | 1.30x | 1.27x | 1.29x | 1.05x | 0.84x | 1.16x | 1.28x | 1.11x | 1.18x | 1.07x | 0.73x | 1.18x |
| `expr_eval` | `idiomatic` | 455.28 us | 455.32 us | 443.85 us | 405.33 us | 703.21 us | 413.65 us | 440.03 us | 620.92 us | 634.87 us | 472.03 us | 601.96 us | 820.72 us | 1.242 ms | 1.39x | 1.39x | 1.43x | 1.57x | 0.90x | 1.53x | 1.44x | 1.02x | 1.34x | 1.05x | 0.77x | 0.51x |
| `expr_eval` | `optimized` | 375.77 us | 408.63 us | 379.33 us | 414.69 us | 509.80 us | 420.75 us | 471.50 us | 420.70 us | 455.22 us | 485.70 us | 576.04 us | 552.96 us | 536.63 us | 1.21x | 1.11x | 1.20x | 1.10x | 0.89x | 1.08x | 0.97x | 1.08x | 0.94x | 0.79x | 0.82x | 0.85x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 53.398 ms | 12.054 ms | 30.801 ms | 16.651 ms | 60.597 ms | 7.759 ms | 62.201 ms | 21.775 ms | 18.955 ms | 56.476 ms | 58.759 ms | 207.382 ms | 62.048 ms | 0.35x | 1.57x | 0.62x | 1.14x | 0.31x | 2.44x | 0.30x | 0.87x | 0.34x | 0.32x | 0.09x | 0.31x |
| `sort_u64` | `optimized` | 10.059 ms | 9.659 ms | 9.931 ms | 10.204 ms | 13.094 ms | 10.460 ms | 13.004 ms | 12.045 ms | 10.445 ms | 13.787 ms | 12.842 ms | 21.972 ms | 12.746 ms | 1.04x | 1.08x | 1.05x | 1.02x | 0.80x | 1.00x | 0.80x | 0.87x | 0.76x | 0.81x | 0.48x | 0.82x |
| `sort_u32` | `idiomatic` | 54.314 ms | 11.407 ms | 27.786 ms | 15.871 ms | 60.226 ms | 7.741 ms | 63.398 ms | 21.371 ms | 17.898 ms | 57.552 ms | 59.420 ms | 193.198 ms | 62.896 ms | 0.33x | 1.57x | 0.64x | 1.13x | 0.30x | 2.31x | 0.28x | 0.84x | 0.31x | 0.30x | 0.09x | 0.28x |
| `sort_u32` | `optimized` | 4.008 ms | 3.378 ms | 4.014 ms | 3.835 ms | 4.203 ms | 3.885 ms | 4.795 ms | 4.470 ms | 14.185 ms | 3.877 ms | 5.716 ms | 8.105 ms | 4.776 ms | 3.54x | 4.20x | 3.53x | 3.70x | 3.38x | 3.65x | 2.96x | 3.17x | 3.66x | 2.48x | 1.75x | 2.97x |
| `binary_search` | `idiomatic` | 10.586 ms | 10.633 ms | 10.692 ms | 10.502 ms | 15.581 ms | 10.441 ms | 11.099 ms | 10.754 ms | 11.146 ms | 11.879 ms | 11.733 ms | 12.791 ms | 11.683 ms | 1.05x | 1.05x | 1.04x | 1.06x | 0.72x | 1.07x | 1.00x | 1.04x | 0.94x | 0.95x | 0.87x | 0.95x |
| `binary_search` | `optimized` | 2.719 ms | 2.646 ms | 2.673 ms | 3.434 ms | 11.619 ms | 3.677 ms | 2.950 ms | 4.604 ms | 2.190 ms | 2.618 ms | 2.619 ms | 6.345 ms | 5.099 ms | 0.81x | 0.83x | 0.82x | 0.64x | 0.19x | 0.60x | 0.74x | 0.48x | 0.84x | 0.84x | 0.35x | 0.43x |
| `string_search` | `idiomatic` | 3.306 ms | 4.475 ms | 4.882 ms | 3.478 ms | 6.792 ms | 5.231 ms | 6.768 ms | 5.821 ms | 2.486 ms | 9.166 ms | 21.171 ms | 15.873 ms | 9.558 ms | 0.75x | 0.56x | 0.51x | 0.71x | 0.37x | 0.48x | 0.37x | 0.43x | 0.27x | 0.12x | 0.16x | 0.26x |
| `string_search` | `optimized` | 450.55 us | 402.57 us | 1.195 ms | 6.399 ms | 1.573 ms | 2.552 ms | 6.968 ms | 742.87 us | 1.381 ms | 9.166 ms | 1.379 ms | 41.198 ms | 5.390 ms | 3.06x | 3.43x | 1.15x | 0.22x | 0.88x | 0.54x | 0.20x | 1.86x | 0.15x | 1.00x | 0.03x | 0.26x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 616.57 us | 774.25 us | 644.36 us | 749.33 us | 1.085 ms | 669.42 us | 1.358 ms | 829.39 us | 785.42 us | 1.007 ms | 1.824 ms | 1.233 ms | 1.023 ms | 1.27x | 1.01x | 1.22x | 1.05x | 0.72x | 1.17x | 0.58x | 0.95x | 0.78x | 0.43x | 0.64x | 0.77x |
| `dijkstra` | `optimized` | 421.74 us | 420.53 us | 413.75 us | 446.27 us | 888.92 us | 474.62 us | 930.50 us | 711.84 us | 245.49 us | 682.75 us | 662.00 us | 860.20 us | 699.90 us | 0.58x | 0.58x | 0.59x | 0.55x | 0.28x | 0.52x | 0.26x | 0.34x | 0.36x | 0.37x | 0.29x | 0.35x |
| `kruskal_mst` | `idiomatic` | 2.660 ms | 751.89 us | 1.778 ms | 993.21 us | 3.470 ms | 2.382 ms | 3.066 ms | 1.444 ms | 1.257 ms | 2.920 ms | 3.422 ms | 11.145 ms | 3.169 ms | 0.47x | 1.67x | 0.71x | 1.27x | 0.36x | 0.53x | 0.41x | 0.87x | 0.43x | 0.37x | 0.11x | 0.40x |
| `kruskal_mst` | `optimized` | 245.55 us | 221.40 us | 250.29 us | 263.53 us | 715.45 us | 285.39 us | 353.00 us | 312.30 us | 298.09 us | 327.58 us | 356.92 us | 586.78 us | 324.58 us | 1.21x | 1.35x | 1.19x | 1.13x | 0.42x | 1.04x | 0.84x | 0.95x | 0.91x | 0.84x | 0.51x | 0.92x |
| `graph_scc_bfs` | `idiomatic` | 415.59 us | 487.06 us | 466.74 us | 451.92 us | 798.38 us | 479.25 us | 620.07 us | 532.00 us | 605.32 us | 620.40 us | 1.281 ms | 1.031 ms | 625.58 us | 1.46x | 1.24x | 1.30x | 1.34x | 0.76x | 1.26x | 0.98x | 1.14x | 0.98x | 0.47x | 0.59x | 0.97x |
| `graph_scc_bfs` | `optimized` | 316.37 us | 340.33 us | 364.68 us | 360.40 us | 558.21 us | 372.11 us | 466.41 us | 414.58 us | 359.35 us | 416.90 us | 455.57 us | 658.38 us | 406.10 us | 1.14x | 1.06x | 0.99x | 1.00x | 0.64x | 0.97x | 0.77x | 0.87x | 0.86x | 0.79x | 0.55x | 0.88x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.195 ms | 1.615 ms | 4.625 ms | 2.568 ms | 3.653 ms | 1.121 ms | 2.478 ms | 2.042 ms | 2.715 ms | 3.513 ms | 4.330 ms | 91.565 ms | 5.934 ms | 1.24x | 1.68x | 0.59x | 1.06x | 0.74x | 2.42x | 1.10x | 1.33x | 0.77x | 0.63x | 0.03x | 0.46x |
| `hashmap_u64` | `optimized` | 1.190 ms | 1.143 ms | 1.199 ms | 1.131 ms | 2.156 ms | 1.288 ms | 1.298 ms | 1.198 ms | 2.560 ms | 1.333 ms | 1.406 ms | 1.589 ms | 1.327 ms | 2.15x | 2.24x | 2.13x | 2.26x | 1.19x | 1.99x | 1.97x | 2.14x | 1.92x | 1.82x | 1.61x | 1.93x |
| `hashmap_str` | `idiomatic` | 412.81 us | 2.218 ms | 420.48 us | 303.36 us | 1.612 ms | 448.42 us | 968.49 us | 390.66 us | 790.89 us | 759.50 us | 1.021 ms | 25.071 ms | 1.348 ms | 1.92x | 0.36x | 1.88x | 2.61x | 0.49x | 1.76x | 0.82x | 2.02x | 1.04x | 0.77x | 0.03x | 0.59x |
| `hashmap_str` | `optimized` | 198.99 us | 163.36 us | 177.57 us | 194.15 us | 231.50 us | 176.88 us | 205.28 us | 212.65 us | 178.10 us | 214.95 us | 212.58 us | 320.93 us | 204.48 us | 0.90x | 1.09x | 1.00x | 0.92x | 0.77x | 1.01x | 0.87x | 0.84x | 0.83x | 0.84x | 0.55x | 0.87x |
| `btree_ordered` | `stdlib` | 4.226 ms | 4.378 ms | 4.584 ms | 4.482 ms | 7.096 ms | 3.700 ms | 5.152 ms | 6.221 ms | 5.741 ms | 5.879 ms | 8.106 ms | 8.463 ms | 5.997 ms | 1.36x | 1.31x | 1.25x | 1.28x | 0.81x | 1.55x | 1.11x | 0.92x | 0.98x | 0.71x | 0.68x | 0.96x |
| `bitset_ops` | `idiomatic` | 2.097 ms | 1.586 ms | 3.074 ms | 2.101 ms | 4.100 ms | 1.607 ms | 3.942 ms | 3.021 ms | 1.098 ms | 4.771 ms | 5.231 ms | 6.492 ms | 4.377 ms | 0.52x | 0.69x | 0.36x | 0.52x | 0.27x | 0.68x | 0.28x | 0.36x | 0.23x | 0.21x | 0.17x | 0.25x |
| `bitset_ops` | `optimized` | 669.65 us | 713.52 us | 630.83 us | 651.50 us | 560.60 us | 571.89 us | 740.35 us | 674.72 us | 12.87 us | 748.58 us | 713.10 us | 1.135 ms | 1.126 ms | 0.02x | 0.02x | 0.02x | 0.02x | 0.02x | 0.02x | 0.02x | 0.02x | 0.02x | 0.02x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 528.12 us | 813.72 us | 2.925 ms | 886.53 us | 883.26 us | 821.91 us | 739.77 us | 997.39 us | 1.128 ms | 907.80 us | 2.491 ms | 39.319 ms | 819.76 us | 2.14x | 1.39x | 0.39x | 1.27x | 1.28x | 1.37x | 1.53x | 1.13x | 1.24x | 0.45x | 0.03x | 1.38x |
| `fenwick_tree` | `stdlib` | 2.396 ms | 2.409 ms | 2.434 ms | 2.459 ms | 2.622 ms | 2.411 ms | 2.695 ms | 2.830 ms | 4.229 ms | 3.368 ms | 2.994 ms | 3.758 ms | 3.327 ms | 1.77x | 1.76x | 1.74x | 1.72x | 1.61x | 1.75x | 1.57x | 1.49x | 1.26x | 1.41x | 1.13x | 1.27x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 135.59 us | 481.95 us | 304.44 us | 141.23 us | 601.35 us | 138.17 us | 469.40 us | 608.02 us | 211.91 us | 215.08 us | 931.00 us | 1.704 ms | 204.19 us | 1.56x | 0.44x | 0.70x | 1.50x | 0.35x | 1.53x | 0.45x | 0.35x | 0.99x | 0.23x | 0.12x | 1.04x |
| `lu_solve` | `optimized` | 128.93 us | 120.80 us | 127.21 us | 132.72 us | 212.81 us | 118.61 us | 439.86 us | 269.75 us | 314.83 us | 177.44 us | 203.34 us | 1.200 ms | 1.369 ms | 2.44x | 2.61x | 2.47x | 2.37x | 1.48x | 2.65x | 0.72x | 1.17x | 1.77x | 1.55x | 0.26x | 0.23x |
| `conv2d_blur` | `idiomatic` | 268.37 us | 255.98 us | 787.72 us | 272.48 us | 1.404 ms | 266.97 us | 2.414 ms | 1.836 ms | 292.28 us | 385.34 us | 3.832 ms | 8.171 ms | 1.437 ms | 1.09x | 1.14x | 0.37x | 1.07x | 0.21x | 1.09x | 0.12x | 0.16x | 0.76x | 0.08x | 0.04x | 0.20x |
| `conv2d_blur` | `optimized` | 195.47 us | 196.25 us | 189.88 us | 178.61 us | 211.66 us | 241.92 us | 1.122 ms | 325.06 us | 180.91 us | 231.82 us | 357.05 us | 3.691 ms | 3.087 ms | 0.93x | 0.92x | 0.95x | 1.01x | 0.85x | 0.75x | 0.16x | 0.56x | 0.78x | 0.51x | 0.05x | 0.06x |
| `prefix_hist` | `idiomatic` | 490.61 us | 212.77 us | 609.79 us | 506.23 us | 907.41 us | 197.97 us | 315.49 us | 328.99 us | 166.27 us | 374.53 us | 1.260 ms | 620.05 us | 300.65 us | 0.34x | 0.78x | 0.27x | 0.33x | 0.18x | 0.84x | 0.53x | 0.51x | 0.44x | 0.13x | 0.27x | 0.55x |
| `prefix_hist` | `optimized` | 122.91 us | 114.35 us | 150.17 us | 119.97 us | 830.77 us | 145.53 us | 162.63 us | 135.20 us | 114.19 us | 133.84 us | 323.19 us | 1.531 ms | 5.157 ms | 0.93x | 1.00x | 0.76x | 0.95x | 0.14x | 0.78x | 0.70x | 0.84x | 0.85x | 0.35x | 0.07x | 0.02x |
| `monte_carlo_pi` | `idiomatic` | 4.279 ms | 4.341 ms | 4.343 ms | 4.340 ms | 12.172 ms | 4.341 ms | 15.514 ms | 4.554 ms | 4.279 ms | 4.660 ms | 7.246 ms | 12.295 ms | 4.717 ms | 1.00x | 0.99x | 0.99x | 0.99x | 0.35x | 0.99x | 0.28x | 0.94x | 0.92x | 0.59x | 0.35x | 0.91x |
| `monte_carlo_pi` | `optimized` | 1.299 ms | 2.286 ms | 1.290 ms | — | 2.300 ms | 2.234 ms | 2.596 ms | 2.182 ms | 2.131 ms | 4.659 ms | 2.639 ms | 39.756 ms | 29.466 ms | 1.64x | 0.93x | 1.65x | — | 0.93x | 0.95x | 0.82x | 0.98x | 0.46x | 0.81x | 0.05x | 0.07x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.621 ms | 2.621 ms | 2.621 ms | 2.621 ms | 2.620 ms | 2.622 ms | 2.649 ms | 2.621 ms | 2.479 ms | 2.389 ms | 3.406 ms | 3.718 ms | 3.281 ms | 0.95x | 0.95x | 0.95x | 0.95x | 0.95x | 0.95x | 0.94x | 0.95x | 1.04x | 0.73x | 0.67x | 0.76x |
| `crc32` | `optimized` | 321.41 us | 604.84 us | 322.22 us | 331.27 us | 368.47 us | 289.59 us | 487.71 us | 473.24 us | 335.31 us | 484.47 us | 834.24 us | 637.96 us | 463.38 us | 1.04x | 0.55x | 1.04x | 1.01x | 0.91x | 1.16x | 0.69x | 0.71x | 0.69x | 0.40x | 0.53x | 0.72x |
| `xxhash64` | `idiomatic` | 71.75 us | 340.46 us | 71.72 us | 71.83 us | 378.69 us | 301.42 us | 363.86 us | 275.18 us | 71.84 us | 77.55 us | 954.73 us | 1.068 ms | 77.55 us | 1.00x | 0.21x | 1.00x | 1.00x | 0.19x | 0.24x | 0.20x | 0.26x | 0.93x | 0.08x | 0.07x | 0.93x |
| `xxhash64` | `optimized` | 71.65 us | 71.76 us | 71.72 us | 71.89 us | 71.38 us | 71.81 us | 99.52 us | 68.02 us | 71.76 us | 72.90 us | 559.50 us | 1.070 ms | 74.08 us | 1.00x | 1.00x | 1.00x | 1.00x | 1.01x | 1.00x | 0.72x | 1.05x | 0.98x | 0.13x | 0.07x | 0.97x |
| `varint_codec` | `idiomatic` | 1.272 ms | 1.311 ms | 1.270 ms | 1.352 ms | 1.949 ms | 1.475 ms | 1.453 ms | 1.667 ms | 1.632 ms | 1.407 ms | 1.598 ms | 1.901 ms | 1.498 ms | 1.28x | 1.25x | 1.29x | 1.21x | 0.84x | 1.11x | 1.12x | 0.98x | 1.16x | 1.02x | 0.86x | 1.09x |
| `varint_codec` | `optimized` | 935.20 us | 915.51 us | 997.71 us | 1.108 ms | 1.626 ms | 952.84 us | 1.363 ms | 1.169 ms | 1.204 ms | 1.296 ms | 1.320 ms | 2.872 ms | 1.211 ms | 1.29x | 1.31x | 1.21x | 1.09x | 0.74x | 1.26x | 0.88x | 1.03x | 0.93x | 0.91x | 0.42x | 0.99x |
| `utf8_count` | `idiomatic` | 216.00 us | 211.39 us | 217.28 us | 219.65 us | 348.43 us | 266.56 us | 302.92 us | 354.58 us | 312.62 us | 277.27 us | 538.33 us | 703.70 us | 391.03 us | 1.45x | 1.48x | 1.44x | 1.42x | 0.90x | 1.17x | 1.03x | 0.88x | 1.13x | 0.58x | 0.44x | 0.80x |
| `utf8_count` | `optimized` | 71.96 us | 65.83 us | 57.90 us | 80.34 us | 95.66 us | 44.70 us | 150.34 us | 41.38 us | 147.38 us | 277.47 us | 132.35 us | 3.357 ms | 368.39 us | 2.05x | 2.24x | 2.55x | 1.83x | 1.54x | 3.30x | 0.98x | 3.56x | 0.53x | 1.11x | 0.04x | 0.40x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 370.63 us | 436.23 us | 374.12 us | 200.17 us | 857.27 us | 433.33 us | 350.43 us | 456.69 us | 60.75 us | 60.06 us | 887.00 us | 1.315 ms | 563.00 us | 0.16x | 0.14x | 0.16x | 0.30x | 0.07x | 0.14x | 0.17x | 0.13x | 1.01x | 0.07x | 0.05x | 0.11x |
| `knapsack_dp` | `optimized` | 64.09 us | 52.81 us | 63.71 us | 180.27 us | 546.49 us | 80.72 us | 318.21 us | 138.99 us | 175.38 us | 52.38 us | 122.13 us | 679.57 us | 1.643 ms | 2.74x | 3.32x | 2.75x | 0.97x | 0.32x | 2.17x | 0.55x | 1.26x | 3.35x | 1.44x | 0.26x | 0.11x |
| `edit_distance` | `idiomatic` | 363.60 us | 362.33 us | 363.15 us | 362.82 us | 951.05 us | 382.40 us | 919.97 us | 868.98 us | 380.79 us | 390.81 us | 864.65 us | 951.07 us | 560.65 us | 1.05x | 1.05x | 1.05x | 1.05x | 0.40x | 1.00x | 0.41x | 0.44x | 0.97x | 0.44x | 0.40x | 0.68x |
| `edit_distance` | `optimized` | 18.65 us | 19.25 us | 19.07 us | 19.07 us | 20.54 us | 18.62 us | 20.94 us | 16.80 us | 16.81 us | 17.24 us | 17.98 us | 25.23 us | 18.22 us | 0.90x | 0.87x | 0.88x | 0.88x | 0.82x | 0.90x | 0.80x | 1.00x | 0.97x | 0.94x | 0.67x | 0.92x |
| `nqueens_bt` | `idiomatic` | 33.520 ms | 33.786 ms | 33.859 ms | 33.613 ms | 41.796 ms | 33.752 ms | 35.179 ms | 36.337 ms | 43.876 ms | 40.452 ms | 47.006 ms | 50.870 ms | 45.612 ms | 1.31x | 1.30x | 1.30x | 1.31x | 1.05x | 1.30x | 1.25x | 1.21x | 1.08x | 0.93x | 0.86x | 0.96x |
| `nqueens_bt` | `optimized` | 2.130 ms | 2.160 ms | 2.163 ms | — | 2.220 ms | 2.203 ms | 2.227 ms | 2.107 ms | 2.958 ms | 2.666 ms | 2.441 ms | 2.625 ms | 3.719 ms | 1.39x | 1.37x | 1.37x | — | 1.33x | 1.34x | 1.33x | 1.40x | 1.11x | 1.21x | 1.13x | 0.80x |
| `astar_grid` | `idiomatic` | 1.492 ms | 1.188 ms | 1.488 ms | 1.524 ms | 1.775 ms | 1.373 ms | 2.336 ms | 1.569 ms | 2.089 ms | 2.425 ms | 2.773 ms | 5.540 ms | 3.157 ms | 1.40x | 1.76x | 1.40x | 1.37x | 1.18x | 1.52x | 0.89x | 1.33x | 0.86x | 0.75x | 0.38x | 0.66x |
| `astar_grid` | `optimized` | 952.28 us | 941.56 us | 930.67 us | 998.38 us | 1.843 ms | 1.019 ms | 1.915 ms | 1.613 ms | 649.76 us | 1.315 ms | 1.480 ms | 1.946 ms | 1.428 ms | 0.68x | 0.69x | 0.70x | 0.65x | 0.35x | 0.64x | 0.34x | 0.40x | 0.49x | 0.44x | 0.33x | 0.45x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.014 ms | 3.134 ms | 2.863 ms | 3.065 ms | 3.569 ms | 2.885 ms | 3.166 ms | 3.421 ms | 3.300 ms | 3.212 ms | 4.320 ms | 4.227 ms | 3.672 ms | 1.10x | 1.05x | 1.15x | 1.08x | 0.92x | 1.14x | 1.04x | 0.96x | 1.03x | 0.76x | 0.78x | 0.90x |
| `huffman_codec` | `optimized` | 576.68 us | 569.80 us | 599.17 us | 582.72 us | 722.30 us | 581.62 us | 796.52 us | 595.66 us | 536.89 us | 617.65 us | 716.95 us | 925.69 us | 616.74 us | 0.93x | 0.94x | 0.90x | 0.92x | 0.74x | 0.92x | 0.67x | 0.90x | 0.87x | 0.75x | 0.58x | 0.87x |
| `hex_codec` | `idiomatic` | 1.300 ms | 1.747 ms | 1.655 ms | 457.81 us | 4.892 ms | 462.00 us | 4.040 ms | 4.117 ms | 2.083 ms | 3.776 ms | 7.149 ms | 6.356 ms | 6.268 ms | 1.60x | 1.19x | 1.26x | 4.55x | 0.43x | 4.51x | 0.52x | 0.51x | 0.55x | 0.29x | 0.33x | 0.33x |
| `hex_codec` | `optimized` | 336.43 us | 384.01 us | 413.74 us | 329.85 us | 918.42 us | 334.23 us | 619.92 us | 448.99 us | 385.36 us | 305.96 us | 1.402 ms | 1.617 ms | 614.38 us | 1.15x | 1.00x | 0.93x | 1.17x | 0.42x | 1.15x | 0.62x | 0.86x | 1.26x | 0.27x | 0.24x | 0.63x |
| `glob_match` | `idiomatic` | 83.282 ms | 110.474 ms | 96.493 ms | 123.138 ms | 195.854 ms | 118.119 ms | 131.092 ms | 126.555 ms | 61.221 ms | 70.312 ms | 218.845 ms | 263.651 ms | 123.801 ms | 0.74x | 0.55x | 0.63x | 0.50x | 0.31x | 0.52x | 0.47x | 0.48x | 0.87x | 0.28x | 0.23x | 0.49x |
| `glob_match` | `optimized` | 1.409 ms | 1.470 ms | 1.429 ms | 1.838 ms | 2.347 ms | 1.754 ms | 1.917 ms | 2.045 ms | 336.50 us | 2.042 ms | 3.760 ms | 4.278 ms | 1.937 ms | 0.24x | 0.23x | 0.24x | 0.18x | 0.14x | 0.19x | 0.18x | 0.16x | 0.16x | 0.09x | 0.08x | 0.17x |
| `ip_cidr_match` | `idiomatic` | 3.126 ms | 5.919 ms | 5.535 ms | 5.678 ms | 6.666 ms | 6.791 ms | 6.137 ms | 7.044 ms | 6.320 ms | 5.870 ms | 7.424 ms | 8.936 ms | 6.117 ms | 2.02x | 1.07x | 1.14x | 1.11x | 0.95x | 0.93x | 1.03x | 0.90x | 1.08x | 0.85x | 0.71x | 1.03x |
| `ip_cidr_match` | `optimized` | 251.55 us | 269.09 us | 280.09 us | 256.48 us | 292.31 us | 268.98 us | 352.67 us | 305.26 us | 311.67 us | 296.90 us | 395.08 us | 419.26 us | 267.79 us | 1.24x | 1.16x | 1.11x | 1.22x | 1.07x | 1.16x | 0.88x | 1.02x | 1.05x | 0.79x | 0.74x | 1.16x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.819 ms | 1.644 ms | 2.800 ms | 1.907 ms | 4.836 ms | 4.008 ms | 4.443 ms | 4.052 ms | 2.183 ms | 4.111 ms | 4.817 ms | 13.536 ms | 4.444 ms | 0.57x | 1.33x | 0.78x | 1.14x | 0.45x | 0.54x | 0.49x | 0.54x | 0.53x | 0.45x | 0.16x | 0.49x |
| `convex_hull` | `optimized` | 209.51 us | 206.08 us | 209.64 us | 212.41 us | 211.30 us | 212.57 us | 277.40 us | 206.79 us | 123.54 us | 310.04 us | 320.28 us | 734.00 us | 309.50 us | 0.59x | 0.60x | 0.59x | 0.58x | 0.58x | 0.58x | 0.45x | 0.60x | 0.40x | 0.39x | 0.17x | 0.40x |
| `aabb_broadphase` | `idiomatic` | 2.546 ms | 2.680 ms | 2.571 ms | 2.505 ms | 3.801 ms | 2.686 ms | 5.174 ms | 3.007 ms | 484.73 us | 8.392 ms | 5.593 ms | 5.715 ms | 7.599 ms | 0.19x | 0.18x | 0.19x | 0.19x | 0.13x | 0.18x | 0.09x | 0.16x | 0.06x | 0.09x | 0.08x | 0.06x |
| `aabb_broadphase` | `optimized` | 28.57 us | 48.65 us | 27.95 us | 29.78 us | 51.68 us | 31.14 us | 54.47 us | 27.84 us | 22.05 us | 51.04 us | 80.68 us | 88.38 us | 57.83 us | 0.77x | 0.45x | 0.79x | 0.74x | 0.43x | 0.71x | 0.40x | 0.79x | 0.43x | 0.27x | 0.25x | 0.38x |
| `kdtree_nn` | `idiomatic` | 33.444 ms | 41.382 ms | 41.902 ms | 30.962 ms | 45.987 ms | 40.980 ms | 45.119 ms | 41.380 ms | 42.463 ms | 43.333 ms | 57.806 ms | 92.704 ms | 49.352 ms | 1.27x | 1.03x | 1.01x | 1.37x | 0.92x | 1.04x | 0.94x | 1.03x | 0.98x | 0.73x | 0.46x | 0.86x |
| `kdtree_nn` | `optimized` | 1.545 ms | 1.581 ms | 1.475 ms | 1.600 ms | 2.620 ms | 1.551 ms | 2.088 ms | 1.723 ms | 765.22 us | 2.045 ms | 2.078 ms | 2.968 ms | 1.792 ms | 0.50x | 0.48x | 0.52x | 0.48x | 0.29x | 0.49x | 0.37x | 0.44x | 0.37x | 0.37x | 0.26x | 0.43x |
| `triangle_raster` | `idiomatic` | 2.039 ms | 2.025 ms | 2.046 ms | 2.051 ms | 5.040 ms | 1.948 ms | 11.289 ms | 10.203 ms | 2.345 ms | 2.457 ms | 2.610 ms | 19.250 ms | 2.499 ms | 1.15x | 1.16x | 1.15x | 1.14x | 0.47x | 1.20x | 0.21x | 0.23x | 0.95x | 0.90x | 0.12x | 0.94x |
| `triangle_raster` | `optimized` | 485.04 us | 495.31 us | 541.76 us | 688.76 us | 1.139 ms | 535.86 us | 2.006 ms | 675.63 us | 813.38 us | 2.367 ms | 788.39 us | 12.968 ms | 10.480 ms | 1.68x | 1.64x | 1.50x | 1.18x | 0.71x | 1.52x | 0.41x | 1.20x | 0.34x | 1.03x | 0.06x | 0.08x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 3.024 ms | 3.037 ms | 3.512 ms | 3.036 ms | 1.466 ms | 3.018 ms | 3.742 ms | 1.876 ms | 1.550 ms | 2.330 ms | 3.441 ms | 5.352 ms | 1.618 ms | 0.51x | 0.51x | 0.44x | 0.51x | 1.06x | 0.51x | 0.41x | 0.83x | 0.67x | 0.45x | 0.29x | 0.96x |
| `bigint_mul` | `optimized` | 569.54 us | 562.44 us | 576.24 us | 556.31 us | 742.21 us | 889.30 us | 1.264 ms | 756.41 us | 449.67 us | 468.48 us | 830.82 us | 1.686 ms | 771.42 us | 0.79x | 0.80x | 0.78x | 0.81x | 0.61x | 0.51x | 0.36x | 0.59x | 0.96x | 0.54x | 0.27x | 0.58x |
| `game_of_life` | `idiomatic` | 15.507 ms | 30.207 ms | 22.868 ms | 8.138 ms | 23.963 ms | 16.945 ms | 38.558 ms | 29.711 ms | 16.401 ms | 978.14 us | 31.811 ms | 64.795 ms | 17.133 ms | 1.06x | 0.54x | 0.72x | 2.02x | 0.68x | 0.97x | 0.43x | 0.55x | 16.77x | 0.52x | 0.25x | 0.96x |
| `game_of_life` | `optimized` | 264.70 us | 243.22 us | 260.85 us | 284.29 us | 296.70 us | 294.27 us | 465.61 us | 300.24 us | 138.85 us | 139.31 us | 472.13 us | 396.24 us | 310.15 us | 0.52x | 0.57x | 0.53x | 0.49x | 0.47x | 0.47x | 0.30x | 0.46x | 1.00x | 0.29x | 0.35x | 0.45x |
| `sparse_spmv` | `idiomatic` | 2.587 ms | 3.653 ms | 2.604 ms | 2.651 ms | 3.720 ms | 3.144 ms | 12.431 ms | 6.134 ms | 3.453 ms | 2.932 ms | 7.354 ms | 5.769 ms | 2.970 ms | 1.33x | 0.95x | 1.33x | 1.30x | 0.93x | 1.10x | 0.28x | 0.56x | 1.18x | 0.47x | 0.60x | 1.16x |
| `sparse_spmv` | `optimized` | 882.06 us | 830.05 us | 830.00 us | 935.31 us | 2.876 ms | 1.086 ms | 4.925 ms | 1.374 ms | 176.40 us | 1.231 ms | 1.165 ms | 14.959 ms | 20.274 ms | 0.20x | 0.21x | 0.21x | 0.19x | 0.06x | 0.16x | 0.04x | 0.13x | 0.14x | 0.15x | 0.01x | 0.01x |
| `bloom_filter` | `idiomatic` | 1.501 ms | 1.683 ms | 1.820 ms | 1.811 ms | 1.658 ms | 1.497 ms | 2.407 ms | 1.860 ms | 748.58 us | 758.05 us | 2.152 ms | 2.093 ms | 1.780 ms | 0.50x | 0.44x | 0.41x | 0.41x | 0.45x | 0.50x | 0.31x | 0.40x | 0.99x | 0.35x | 0.36x | 0.42x |
| `bloom_filter` | `optimized` | 584.79 us | 556.77 us | 557.31 us | 548.50 us | 729.27 us | 592.62 us | 1.176 ms | 751.12 us | 747.47 us | 846.59 us | 918.25 us | 1.028 ms | 738.63 us | 1.28x | 1.34x | 1.34x | 1.36x | 1.02x | 1.26x | 0.64x | 1.00x | 0.88x | 0.81x | 0.73x | 1.01x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 967.89 us | 926.16 us | 956.10 us | 932.70 us | 1.045 ms | 935.03 us | 992.42 us | 1.021 ms | 1.023 ms | 1.102 ms | 1.442 ms | 1.368 ms | 1.105 ms | 1.06x | 1.10x | 1.07x | 1.10x | 0.98x | 1.09x | 1.03x | 1.00x | 0.93x | 0.71x | 0.75x | 0.93x |
| `aho_corasick` | `optimized` | 273.33 us | 304.66 us | 304.32 us | 314.38 us | 449.97 us | 315.54 us | 289.31 us | 296.36 us | 329.09 us | 299.55 us | 346.68 us | 405.52 us | 345.28 us | 1.20x | 1.08x | 1.08x | 1.05x | 0.73x | 1.04x | 1.14x | 1.11x | 1.10x | 0.95x | 0.81x | 0.95x |
| `suffix_array` | `idiomatic` | 622.77 us | 750.53 us | 660.68 us | 821.06 us | 1.310 ms | 797.22 us | 1.104 ms | 1.163 ms | 921.13 us | 1.013 ms | 1.929 ms | 2.260 ms | 982.86 us | 1.48x | 1.23x | 1.39x | 1.12x | 0.70x | 1.16x | 0.83x | 0.79x | 0.91x | 0.48x | 0.41x | 0.94x |
| `suffix_array` | `optimized` | 499.85 us | 514.80 us | 514.62 us | 500.89 us | 989.89 us | 557.00 us | 764.74 us | 806.06 us | 647.00 us | 775.55 us | 814.59 us | 919.54 us | 739.83 us | 1.29x | 1.26x | 1.26x | 1.29x | 0.65x | 1.16x | 0.85x | 0.80x | 0.83x | 0.79x | 0.70x | 0.87x |
| `regex_nfa` | `idiomatic` | 3.896 ms | 3.883 ms | 3.910 ms | 4.452 ms | 5.454 ms | 3.933 ms | 4.723 ms | 4.206 ms | 6.273 ms | 5.194 ms | 34.078 ms | 65.815 ms | 12.638 ms | 1.61x | 1.62x | 1.60x | 1.41x | 1.15x | 1.59x | 1.33x | 1.49x | 1.21x | 0.18x | 0.10x | 0.50x |
| `regex_nfa` | `optimized` | 615.25 us | 620.14 us | 615.04 us | 600.58 us | 696.59 us | 700.52 us | 1.062 ms | 684.09 us | 568.35 us | 562.35 us | 630.83 us | 770.83 us | 579.56 us | 0.92x | 0.92x | 0.92x | 0.95x | 0.82x | 0.81x | 0.54x | 0.83x | 1.01x | 0.90x | 0.74x | 0.98x |
| `sat_dpll` | `idiomatic` | 6.721 ms | 6.423 ms | 6.596 ms | 6.580 ms | 10.120 ms | 7.753 ms | 8.222 ms | 8.675 ms | 7.660 ms | 7.597 ms | 10.587 ms | 11.580 ms | 8.593 ms | 1.14x | 1.19x | 1.16x | 1.16x | 0.76x | 0.99x | 0.93x | 0.88x | 1.01x | 0.72x | 0.66x | 0.89x |
| `sat_dpll` | `optimized` | 1.196 ms | 1.158 ms | 1.180 ms | 1.294 ms | 1.368 ms | 1.217 ms | 1.271 ms | 1.270 ms | 1.462 ms | 1.433 ms | 1.497 ms | 1.731 ms | 1.646 ms | 1.22x | 1.26x | 1.24x | 1.13x | 1.07x | 1.20x | 1.15x | 1.15x | 1.02x | 0.98x | 0.84x | 0.89x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 429.45 us | 510.07 us | 521.26 us | 653.36 us | 1.800 ms | 682.22 us | 3.363 ms | 2.194 ms | 728.00 us | 875.18 us | 6.776 ms | 4.528 ms | 1.358 ms | 1.70x | 1.43x | 1.40x | 1.11x | 0.40x | 1.07x | 0.22x | 0.33x | 0.83x | 0.11x | 0.16x | 0.54x |
| `bilateral_grid` | `optimized` | 446.06 us | 438.31 us | 447.81 us | 422.46 us | 1.588 ms | 489.68 us | 895.95 us | 1.421 ms | 680.86 us | 809.88 us | 883.62 us | 2.500 ms | 1.142 ms | 1.53x | 1.55x | 1.52x | 1.61x | 0.43x | 1.39x | 0.76x | 0.48x | 0.84x | 0.77x | 0.27x | 0.60x |
| `camera_pipe` | `idiomatic` | 1.165 ms | 1.292 ms | 1.576 ms | 1.810 ms | 4.690 ms | 1.574 ms | 4.218 ms | 4.191 ms | 2.804 ms | 2.382 ms | 9.981 ms | 20.402 ms | 3.464 ms | 2.41x | 2.17x | 1.78x | 1.55x | 0.60x | 1.78x | 0.66x | 0.67x | 1.18x | 0.28x | 0.14x | 0.81x |
| `camera_pipe` | `optimized` | 1.149 ms | 1.100 ms | 1.589 ms | 1.586 ms | 3.811 ms | 1.320 ms | 3.555 ms | 3.214 ms | 2.036 ms | 1.595 ms | 9.136 ms | 13.046 ms | 2.656 ms | 1.77x | 1.85x | 1.28x | 1.28x | 0.53x | 1.54x | 0.57x | 0.63x | 1.28x | 0.22x | 0.16x | 0.77x |
| `nl_means` | `idiomatic` | 1.269 ms | 1.730 ms | 1.822 ms | 1.804 ms | 3.700 ms | 1.756 ms | 18.520 ms | 6.204 ms | 1.569 ms | 2.250 ms | 14.475 ms | 18.835 ms | 2.252 ms | 1.24x | 0.91x | 0.86x | 0.87x | 0.42x | 0.89x | 0.08x | 0.25x | 0.70x | 0.11x | 0.08x | 0.70x |
| `nl_means` | `optimized` | 850.38 us | 840.21 us | 866.69 us | 892.75 us | 1.402 ms | 997.37 us | 9.872 ms | 1.421 ms | 890.25 us | 909.53 us | 1.433 ms | 12.998 ms | 10.517 ms | 1.05x | 1.06x | 1.03x | 1.00x | 0.64x | 0.89x | 0.09x | 0.63x | 0.98x | 0.62x | 0.07x | 0.08x |
| `jacobi_2d` | `idiomatic` | 1.490 ms | 1.550 ms | 2.615 ms | 1.546 ms | 3.314 ms | 1.549 ms | 6.628 ms | 5.322 ms | 1.582 ms | 1.544 ms | 10.928 ms | 17.252 ms | 4.883 ms | 1.06x | 1.02x | 0.60x | 1.02x | 0.48x | 1.02x | 0.24x | 0.30x | 1.02x | 0.14x | 0.09x | 0.32x |
| `jacobi_2d` | `optimized` | 1.421 ms | 1.363 ms | 1.353 ms | 1.289 ms | 2.292 ms | 1.238 ms | 6.361 ms | 2.142 ms | 1.576 ms | 1.559 ms | 2.944 ms | 25.861 ms | 25.661 ms | 1.11x | 1.16x | 1.16x | 1.22x | 0.69x | 1.27x | 0.25x | 0.74x | 1.01x | 0.54x | 0.06x | 0.06x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 324.30 us | 328.01 us | 327.65 us | 359.61 us | 911.70 us | 390.03 us | 1.427 ms | 789.79 us | 656.27 us | 369.93 us | 4.198 ms | 9.416 ms | 984.22 us | 2.02x | 2.00x | 2.00x | 1.82x | 0.72x | 1.68x | 0.46x | 0.83x | 1.77x | 0.16x | 0.07x | 0.67x |
| `blake3` | `optimized` | 155.11 us | 164.66 us | 113.57 us | 320.28 us | 539.95 us | 161.07 us | 634.48 us | 458.44 us | 520.18 us | 362.32 us | 2.495 ms | 18.799 ms | 2.684 ms | 3.35x | 3.16x | 4.58x | 1.62x | 0.96x | 3.23x | 0.82x | 1.13x | 1.44x | 0.21x | 0.03x | 0.19x |
| `bedcov` | `idiomatic` | 5.493 ms | 5.708 ms | 5.679 ms | 5.562 ms | 5.893 ms | 5.707 ms | 8.250 ms | 6.820 ms | 6.160 ms | 9.526 ms | 8.274 ms | 20.818 ms | 13.623 ms | 1.12x | 1.08x | 1.08x | 1.11x | 1.05x | 1.08x | 0.75x | 0.90x | 0.65x | 0.74x | 0.30x | 0.45x |
| `bedcov` | `optimized` | 3.996 ms | 4.171 ms | 4.193 ms | 4.189 ms | 5.245 ms | 4.187 ms | 5.935 ms | 4.848 ms | 5.586 ms | 5.343 ms | 5.359 ms | 6.388 ms | 5.171 ms | 1.40x | 1.34x | 1.33x | 1.33x | 1.06x | 1.33x | 0.94x | 1.15x | 1.05x | 1.04x | 0.87x | 1.08x |
| `gorilla` | `idiomatic` | 1.002 ms | 1.036 ms | 1.078 ms | 1.052 ms | 2.370 ms | 1.061 ms | 3.247 ms | 2.157 ms | 1.699 ms | 1.528 ms | 4.017 ms | 4.112 ms | 1.261 ms | 1.70x | 1.64x | 1.58x | 1.62x | 0.72x | 1.60x | 0.52x | 0.79x | 1.11x | 0.42x | 0.41x | 1.35x |
| `gorilla` | `optimized` | 819.19 us | 828.50 us | 800.00 us | 874.53 us | 1.447 ms | 838.47 us | 2.679 ms | 1.829 ms | 1.150 ms | 1.096 ms | 1.806 ms | 2.086 ms | 1.131 ms | 1.40x | 1.39x | 1.44x | 1.32x | 0.79x | 1.37x | 0.43x | 0.63x | 1.05x | 0.64x | 0.55x | 1.02x |
| `fannkuch_redux` | `idiomatic` | 1.562 ms | 1.314 ms | 1.480 ms | 1.283 ms | 1.688 ms | 1.087 ms | 1.420 ms | 1.460 ms | 1.462 ms | 1.504 ms | 1.668 ms | 2.086 ms | 1.832 ms | 0.94x | 1.11x | 0.99x | 1.14x | 0.87x | 1.34x | 1.03x | 1.00x | 0.97x | 0.88x | 0.70x | 0.80x |
| `fannkuch_redux` | `optimized` | 913.38 us | 896.40 us | 892.62 us | 838.50 us | 1.019 ms | 924.74 us | 1.054 ms | 1.012 ms | 1.123 ms | 988.21 us | 1.095 ms | 1.468 ms | 1.255 ms | 1.23x | 1.25x | 1.26x | 1.34x | 1.10x | 1.21x | 1.07x | 1.11x | 1.14x | 1.03x | 0.77x | 0.90x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Kova | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Kova | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 1.031 ms | 1.381 ms | 1.001 ms | 1.228 ms | 4.886 ms | 1.324 ms | 4.318 ms | 1.847 ms | 3.249 ms | 1.522 ms | 4.204 ms | 4.833 ms | 3.032 ms | 3.15x | 2.35x | 3.25x | 2.65x | 0.67x | 2.45x | 0.75x | 1.76x | 2.14x | 0.77x | 0.67x | 1.07x |
| `richards` | `optimized` | 913.88 us | 919.27 us | 866.59 us | 1.017 ms | 1.128 ms | 921.16 us | 1.233 ms | 1.320 ms | 1.544 ms | 1.356 ms | 1.976 ms | 2.377 ms | 1.691 ms | 1.69x | 1.68x | 1.78x | 1.52x | 1.37x | 1.68x | 1.25x | 1.17x | 1.14x | 0.78x | 0.65x | 0.91x |
| `havlak` | `idiomatic` | 899.93 us | 1.078 ms | 1.009 ms | 416.96 us | 1.126 ms | 1.198 ms | 1.435 ms | 916.08 us | 810.81 us | 1.775 ms | 2.484 ms | 7.772 ms | 1.485 ms | 0.90x | 0.75x | 0.80x | 1.94x | 0.72x | 0.68x | 0.57x | 0.89x | 0.46x | 0.33x | 0.10x | 0.55x |
| `havlak` | `optimized` | 380.26 us | 366.89 us | 384.61 us | 457.75 us | 783.64 us | 464.18 us | 496.23 us | 658.85 us | 668.90 us | 601.65 us | 690.86 us | 736.00 us | 604.18 us | 1.76x | 1.82x | 1.74x | 1.46x | 0.85x | 1.44x | 1.35x | 1.02x | 1.11x | 0.97x | 0.91x | 1.11x |
| `conjugate_gradient` | `idiomatic` | 2.748 ms | 3.402 ms | 2.750 ms | 3.063 ms | 3.442 ms | 3.091 ms | 4.293 ms | 3.361 ms | 3.099 ms | 3.033 ms | 5.746 ms | 5.740 ms | 3.013 ms | 1.13x | 0.91x | 1.13x | 1.01x | 0.90x | 1.00x | 0.72x | 0.92x | 1.02x | 0.54x | 0.54x | 1.03x |
| `conjugate_gradient` | `optimized` | 2.300 ms | 2.280 ms | 2.465 ms | 2.937 ms | 4.643 ms | 2.648 ms | 3.775 ms | 3.160 ms | 2.974 ms | 2.665 ms | 2.706 ms | 4.980 ms | 5.285 ms | 1.29x | 1.30x | 1.21x | 1.01x | 0.64x | 1.12x | 0.79x | 0.94x | 1.12x | 1.10x | 0.60x | 0.56x |
| `factor_rho` | `idiomatic` | 3.614 ms | 3.642 ms | 3.658 ms | 4.295 ms | 3.898 ms | 3.664 ms | 4.696 ms | 3.776 ms | 3.860 ms | 3.833 ms | 4.051 ms | 4.230 ms | 4.040 ms | 1.07x | 1.06x | 1.06x | 0.90x | 0.99x | 1.05x | 0.82x | 1.02x | 1.01x | 0.95x | 0.91x | 0.96x |
| `factor_rho` | `optimized` | 1.550 ms | 1.533 ms | 1.518 ms | 1.920 ms | 1.939 ms | 1.551 ms | 2.390 ms | 2.099 ms | 1.631 ms | 1.734 ms | 2.156 ms | 1.929 ms | 1.671 ms | 1.05x | 1.06x | 1.07x | 0.85x | 0.84x | 1.05x | 0.68x | 0.78x | 0.94x | 0.76x | 0.85x | 0.98x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, kova, dew, dew_cc, dew_rs, dew_zig, dew_k1).
