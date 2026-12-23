# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, blood, ultra, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `Apple M1 (macOS 27.3 arm64)`
- **C**: `clang version 22.1.8` (`zig cc -target aarch64-macos -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`--edition=2021 -C opt-level=3 -C lto=fat -C codegen-units=1`, native aarch64-apple-darwin)
- **Zig**: `0.17.1` (`zig build-exe -target aarch64-macos -OReleaseFast -lc`)
- **Goose**: `goose v2026.6 (runtime 7dae532b125a)` (`goose build -O2` via `zig cc -target aarch64-macos`, upstream release)
- **Faun**: `faun 0.1.0` (`faun build --target=aarch64-macos`)
- **Blood**: `blood 0.0.19 (#5e13f0cd, store vintage #c0ae8ad1)` (`blood build --release --opt 3`, native aarch64-apple-darwin)
- **UltraLang**: `ultralang v0.83.0` (`ultrac build --native --target macos-arm64`, zero-libc Mach-O)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=aarch64 --os=macos` (128-bit NEON, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=aarch64 --os=macos` (direct-to-SSA C99 + pure-Dew libc, Mach-O arm64 `-nostdlib -lSystem`)

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 1.0549× | 39 |
| Rust | 131 | 1.0227× | 43 |
| Zig | 131 | 0.9996× | 46 |
| Upstream Goose | 129 | 1.0088× | 49 |
| Faun | 131 | 0.5309× | 116 |
| Blood | 131 | 1.0025× | 52 |
| UltraLang | 131 | 0.2418× | 116 |
| Dewdrop C (`dew cc`) | 131 | 0.8809× | 89 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.03x | 1.06x | 1.04x | 1.99x | 1.05x | 4.36x | 1.05x | 1.20x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.04x | 1.10x | 0.96x | 2.02x | 1.02x | 4.14x | 1.00x | 1.01x |
| Best-Case Optimized | 64 | 1.00x | 1.02x | 1.01x | 1.13x | 1.95x | 1.09x | 4.61x | 1.11x | 1.44x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 0.93x | 0.93x | 1.04x | 1.45x | 0.98x | 229.78x | 1.20x | 1.61x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.06x | 0.95x | 1.02x | 1.91x | 1.03x | 5.65x | 1.11x | 1.10x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.01x | 0.95x | 1.10x | 1.62x | 1.08x | 1.53x | 1.27x | 1.23x |
| Sorting & Substring Search | 8 | 1.00x | 0.68x | 1.05x | 1.03x | 2.07x | 0.84x | 2.19x | 0.87x | 1.26x |
| Graph Algorithms | 6 | 1.00x | 0.86x | 0.98x | 0.93x | 2.04x | 1.10x | 1.80x | 0.93x | 1.42x |
| Standard Library & Data Structures | 9 | 1.00x | 1.17x | 1.37x | 1.04x | 1.85x | 0.92x | 1.56x | 0.81x | 1.25x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.18x | 1.35x | 1.03x | 3.41x | 1.09x | 13.10x | 1.09x | 1.35x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.29x | 0.98x | 1.05x | 1.69x | 1.16x | 1.76x | 1.21x | 1.35x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.00x | 1.07x | 2.10x | 1.06x | 1.97x | 0.94x | 0.89x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.20x | 1.17x | 1.04x | 2.01x | 1.05x | 1.82x | 0.89x | 0.87x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 0.99x | 1.00x | 0.95x | 1.85x | 1.11x | 2.11x | 0.74x | 1.21x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.12x | 1.06x | 0.95x | 1.56x | 1.13x | 4.91x | 0.66x | 0.63x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.01x | 1.01x | 1.05x | 1.76x | 1.08x | 1.41x | 1.25x | 1.25x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.06x | 1.23x | 1.20x | 3.56x | 1.18x | 47.20x | 1.47x | 1.42x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.01x | 0.97x | 1.09x | 2.10x | 0.99x | 2.47x | 1.52x | 1.43x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.09x | 1.02x | 1.06x | 2.09x | 1.16x | 4.41x | 1.30x | 1.29x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 414 ms / 66.6 KiB | 3021 ms / 466.6 KiB | 606 ms / 85.7 KiB | 412 ms / 74.9 KiB | 280 ms / 80.7 KiB | 1018 ms / 197.6 KiB | 17 ms / 114.2 KiB | 375 ms / 485.0 KiB | 424 ms / 585.4 KiB |
| `02_int_crypto` | 438 ms / 66.6 KiB | 2357 ms / 451.3 KiB | 591 ms / 86.7 KiB | 488 ms / 74.5 KiB | 301 ms / 96.8 KiB | 791 ms / 197.6 KiB | 16 ms / 114.0 KiB | 371 ms / 468.7 KiB | 414 ms / 585.3 KiB |
| `03_parsing_codecs` | 372 ms / 67.5 KiB | 2396 ms / 452.0 KiB | 1299 ms / 119.9 KiB | 494 ms / 91.5 KiB | 239 ms / 96.8 KiB | 941 ms / 213.7 KiB | 8 ms / 81.7 KiB | 384 ms / 485.2 KiB | 394 ms / 510.2 KiB |
| `04_sorting_search` | 348 ms / 51.2 KiB | 2287 ms / 453.4 KiB | 834 ms / 87.8 KiB | 510 ms / 75.6 KiB | 172 ms / 80.7 KiB | 1015 ms / 246.2 KiB | 7 ms / 65.8 KiB | 433 ms / 583.1 KiB | 382 ms / 510.2 KiB |
| `05_graphs` | 182 ms / 51.0 KiB | 2151 ms / 435.6 KiB | 687 ms / 118.8 KiB | 551 ms / 74.5 KiB | 157 ms / 80.7 KiB | 928 ms / 213.7 KiB | 5 ms / 49.3 KiB | 399 ms / 533.8 KiB | 386 ms / 509.9 KiB |
| `06_stdlib_collections` | 433 ms / 67.6 KiB | 2606 ms / 470.8 KiB | 894 ms / 88.8 KiB | 578 ms / 91.3 KiB | 241 ms / 129.1 KiB | 1794 ms / 229.3 KiB | 7 ms / 65.7 KiB | 396 ms / 501.7 KiB | 399 ms / 526.4 KiB |
| `07_numerical_linalg` | 402 ms / 51.0 KiB | 2239 ms / 434.2 KiB | 523 ms / 86.6 KiB | 552 ms / 74.2 KiB | 195 ms / 64.6 KiB | 754 ms / 197.5 KiB | 12 ms / 81.7 KiB | 356 ms / 468.6 KiB | 408 ms / 585.4 KiB |
| `08_codecs_hashing` | 314 ms / 50.4 KiB | 2190 ms / 434.8 KiB | 465 ms / 69.5 KiB | 495 ms / 74.4 KiB | 148 ms / 64.6 KiB | 467 ms / 197.5 KiB | 5 ms / 49.3 KiB | 390 ms / 452.6 KiB | 401 ms / 509.9 KiB |
| `09_dp_search` | 343 ms / 51.3 KiB | 2181 ms / 434.3 KiB | 541 ms / 86.8 KiB | 537 ms / 74.2 KiB | 193 ms / 80.7 KiB | 681 ms / 197.6 KiB | 5 ms / 49.4 KiB | 370 ms / 452.6 KiB | 383 ms / 510.0 KiB |
| `10_text_encoding` | 200 ms / 52.0 KiB | 2336 ms / 450.9 KiB | 615 ms / 90.0 KiB | 881 ms / 91.4 KiB | 198 ms / 80.7 KiB | 941 ms / 213.7 KiB | 8 ms / 65.7 KiB | 377 ms / 485.1 KiB | 391 ms / 510.9 KiB |
| `11_geometry_spatial` | 353 ms / 51.9 KiB | 2293 ms / 451.8 KiB | 7255 ms / 404.2 KiB | 708 ms / 91.2 KiB | 215 ms / 80.7 KiB | 922 ms / 213.7 KiB | 7 ms / 65.7 KiB | 405 ms / 550.1 KiB | 392 ms / 510.8 KiB |
| `12_math_sim` | 386 ms / 67.6 KiB | 2310 ms / 450.3 KiB | 631 ms / 87.0 KiB | 411 ms / 74.5 KiB | 202 ms / 80.7 KiB | 792 ms / 197.5 KiB | 15 ms / 97.9 KiB | 366 ms / 468.7 KiB | 398 ms / 510.3 KiB |
| `13_automata_sat` | 229 ms / 67.8 KiB | 2313 ms / 450.9 KiB | 505 ms / 87.9 KiB | 772 ms / 90.6 KiB | 297 ms / 129.1 KiB | 912 ms / 213.8 KiB | 7 ms / 65.6 KiB | 370 ms / 484.9 KiB | 383 ms / 510.5 KiB |
| `14_image_halide` | 585 ms / 67.8 KiB | 2535 ms / 451.2 KiB | 624 ms / 87.1 KiB | 760 ms / 91.3 KiB | 371 ms / 129.1 KiB | 1190 ms / 229.8 KiB | 16 ms / 114.5 KiB | 397 ms / 517.1 KiB | 415 ms / 602.5 KiB |
| `15_crypto_combinatorics` | 474 ms / 67.3 KiB | 2350 ms / 451.3 KiB | 888 ms / 103.6 KiB | 760 ms / 90.7 KiB | 365 ms / 129.1 KiB | 1259 ms / 213.8 KiB | 17 ms / 114.2 KiB | 387 ms / 500.9 KiB | 415 ms / 585.8 KiB |
| `16_runtime_dispatch` | 475 ms / 68.4 KiB | 2524 ms / 453.6 KiB | 876 ms / 103.6 KiB | 1335 ms / 107.5 KiB | 344 ms / 129.1 KiB | 1025 ms / 213.8 KiB | 17 ms / 130.8 KiB | 413 ms / 565.5 KiB | 434 ms / 602.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 2.420 ms | 1.492 ms | 2.119 ms | 2.506 ms | 2.785 ms | 1.380 ms | 912.424 ms | 2.544 ms | 2.570 ms | 1.05x | 1.71x | 1.20x | 1.02x | 0.91x | 1.84x | 0.00x | 0.99x |
| `nbody` | `optimized` | 1.194 ms | 1.228 ms | 1.273 ms | 1.229 ms | 1.350 ms | 1.199 ms | 890.669 ms | 2.230 ms | 2.564 ms | 1.87x | 1.82x | 1.75x | 1.81x | 1.65x | 1.86x | 0.00x | 0.87x |
| `mandelbrot` | `idiomatic` | 12.978 ms | 13.773 ms | 13.795 ms | 13.786 ms | 15.764 ms | 13.763 ms | 604.254 ms | 6.822 ms | 6.823 ms | 0.53x | 0.50x | 0.49x | 0.49x | 0.43x | 0.50x | 0.01x | 1.00x |
| `mandelbrot` | `optimized` | 513.27 us | 542.40 us | 548.27 us | 583.33 us | 832.03 us | 569.12 us | 63.403 ms | 771.55 us | 1.119 ms | 1.50x | 1.42x | 1.41x | 1.32x | 0.93x | 1.36x | 0.01x | 0.69x |
| `matmul` | `idiomatic` | 1.563 ms | 1.248 ms | 1.252 ms | 1.151 ms | 2.102 ms | 1.923 ms | 59.242 ms | 785.55 us | 787.22 us | 0.50x | 0.63x | 0.63x | 0.68x | 0.37x | 0.41x | 0.01x | 1.00x |
| `matmul` | `optimized` | 105.34 us | 97.69 us | 103.08 us | 175.82 us | 356.45 us | 143.68 us | 53.369 ms | 330.58 us | 785.28 us | 3.14x | 3.38x | 3.21x | 1.88x | 0.93x | 2.30x | 0.01x | 0.42x |
| `spectral_norm` | `idiomatic` | 7.216 ms | 5.488 ms | 5.426 ms | 5.532 ms | 5.798 ms | 5.449 ms | 1.346 s | 7.401 ms | 7.635 ms | 1.03x | 1.35x | 1.36x | 1.34x | 1.28x | 1.36x | 0.01x | 0.97x |
| `spectral_norm` | `optimized` | 1.308 ms | 1.291 ms | 1.304 ms | 1.346 ms | 2.954 ms | 1.306 ms | 1.247 s | 2.329 ms | 7.635 ms | 1.78x | 1.80x | 1.79x | 1.73x | 0.79x | 1.78x | 0.00x | 0.31x |
| `raytrace_spheres` | `idiomatic` | 483.10 us | 565.18 us | 565.72 us | 629.87 us | 688.66 us | 603.67 us | 130.434 ms | 458.00 us | 499.50 us | 0.95x | 0.81x | 0.81x | 0.73x | 0.67x | 0.76x | 0.00x | 0.92x |
| `raytrace_spheres` | `optimized` | 271.98 us | 275.86 us | 186.04 us | 248.58 us | 361.02 us | 205.53 us | 74.791 ms | 398.64 us | 499.24 us | 1.47x | 1.45x | 2.14x | 1.60x | 1.10x | 1.94x | 0.01x | 0.80x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 1.034 ms | 1.180 ms | 1.250 ms | 825.64 us | 2.277 ms | 1.745 ms | 1.991 ms | 751.45 us | 752.50 us | 0.73x | 0.64x | 0.60x | 0.91x | 0.33x | 0.43x | 0.38x | 1.00x |
| `sieve` | `optimized` | 315.26 us | 312.82 us | 314.72 us | 470.13 us | 837.23 us | 352.01 us | 761.00 us | 233.90 us | 166.64 us | 0.74x | 0.75x | 0.74x | 0.50x | 0.28x | 0.66x | 0.31x | 1.40x |
| `sha256` | `idiomatic` | 1.194 ms | 1.219 ms | 1.175 ms | 1.247 ms | 1.657 ms | 1.250 ms | 2.184 ms | 1.075 ms | 1.188 ms | 0.90x | 0.88x | 0.91x | 0.86x | 0.65x | 0.86x | 0.49x | 0.90x |
| `sha256` | `optimized` | 734.00 us | 1.261 ms | 765.16 us | 764.26 us | 1.190 ms | 731.75 us | 1.318 ms | 1.022 ms | 940.80 us | 1.39x | 0.81x | 1.34x | 1.34x | 0.86x | 1.40x | 0.78x | 1.09x |
| `chacha20` | `idiomatic` | 1.591 ms | 1.591 ms | 1.592 ms | 1.591 ms | 3.349 ms | 1.593 ms | 6.999 ms | 2.019 ms | 1.861 ms | 1.27x | 1.27x | 1.27x | 1.27x | 0.60x | 1.27x | 0.29x | 1.08x |
| `chacha20` | `optimized` | 764.53 us | 834.74 us | 504.07 us | 620.42 us | 2.178 ms | 504.21 us | 3.368 ms | 1.820 ms | 1.893 ms | 2.38x | 2.18x | 3.61x | 2.93x | 0.84x | 3.61x | 0.54x | 0.96x |
| `fft` | `idiomatic` | 136.24 us | 147.68 us | 144.45 us | 146.71 us | 251.99 us | 152.29 us | 9.372 ms | 165.15 us | 166.04 us | 1.21x | 1.12x | 1.14x | 1.13x | 0.66x | 1.08x | 0.02x | 0.99x |
| `fft` | `optimized` | 76.48 us | 52.74 us | 57.91 us | 80.75 us | 94.24 us | 65.89 us | 3.907 ms | 72.05 us | 96.71 us | 0.94x | 1.37x | 1.24x | 0.89x | 0.76x | 1.09x | 0.02x | 0.75x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 149.12 us | 87.33 us | 83.93 us | 201.14 us | 181.40 us | 110.61 us | 204.94 us | 159.95 us | 171.80 us | 1.07x | 1.83x | 1.91x | 0.80x | 0.88x | 1.45x | 0.78x | 0.93x |
| `json_parse` | `optimized` | 78.28 us | 76.78 us | 72.08 us | 67.63 us | 148.30 us | 71.99 us | 157.30 us | 140.37 us | 171.76 us | 1.79x | 1.83x | 1.95x | 2.08x | 0.95x | 1.95x | 0.89x | 0.82x |
| `csv_parse` | `idiomatic` | 456.28 us | 628.78 us | 505.54 us | 593.38 us | 974.75 us | 879.33 us | 875.62 us | 725.90 us | 516.25 us | 1.59x | 1.15x | 1.44x | 1.22x | 0.74x | 0.83x | 0.83x | 1.41x |
| `csv_parse` | `optimized` | 426.26 us | 429.21 us | 439.36 us | 472.97 us | 581.73 us | 415.42 us | 700.64 us | 629.48 us | 516.89 us | 1.48x | 1.47x | 1.43x | 1.33x | 1.08x | 1.52x | 0.90x | 1.22x |
| `base64` | `idiomatic` | 266.46 us | 329.28 us | 279.87 us | 305.46 us | 431.08 us | 353.32 us | 426.75 us | 309.11 us | 317.66 us | 1.16x | 0.94x | 1.10x | 1.01x | 0.72x | 0.87x | 0.72x | 0.97x |
| `base64` | `optimized` | 235.73 us | 237.94 us | 247.53 us | 247.66 us | 301.60 us | 249.74 us | 286.22 us | 240.18 us | 269.87 us | 1.02x | 1.01x | 0.97x | 0.97x | 0.80x | 0.96x | 0.84x | 0.89x |
| `lz_compress` | `idiomatic` | 301.72 us | 332.63 us | 303.87 us | 345.97 us | 537.25 us | 384.67 us | 470.82 us | 364.08 us | 372.28 us | 1.21x | 1.09x | 1.20x | 1.05x | 0.68x | 0.95x | 0.77x | 0.98x |
| `lz_compress` | `optimized` | 243.98 us | 249.92 us | 245.45 us | 301.91 us | 441.53 us | 256.81 us | 274.82 us | 309.56 us | 267.80 us | 1.27x | 1.24x | 1.26x | 1.03x | 0.70x | 1.21x | 1.13x | 1.16x |
| `expr_eval` | `idiomatic` | 499.27 us | 456.94 us | 442.78 us | 405.23 us | 821.85 us | 413.69 us | 700.72 us | 571.69 us | 485.27 us | 1.15x | 1.25x | 1.29x | 1.41x | 0.70x | 1.38x | 0.82x | 1.18x |
| `expr_eval` | `optimized` | 375.79 us | 408.62 us | 379.41 us | 414.54 us | 640.42 us | 420.78 us | 633.01 us | 455.50 us | 486.53 us | 1.21x | 1.11x | 1.20x | 1.10x | 0.71x | 1.08x | 0.72x | 0.94x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 4.439 ms | 1.010 ms | 2.745 ms | 1.430 ms | 5.514 ms | 842.43 us | 5.436 ms | 1.166 ms | 4.710 ms | 0.26x | 1.15x | 0.42x | 0.82x | 0.21x | 1.38x | 0.21x | 0.25x |
| `sort_u64` | `optimized` | 558.23 us | 508.92 us | 564.68 us | 546.96 us | 889.64 us | 588.16 us | 817.67 us | 1.109 ms | 700.45 us | 1.99x | 2.18x | 1.96x | 2.03x | 1.25x | 1.89x | 1.36x | 1.58x |
| `sort_u32` | `idiomatic` | 4.391 ms | 966.42 us | 2.565 ms | 1.402 ms | 5.337 ms | 525.47 us | 5.393 ms | 998.07 us | 4.694 ms | 0.23x | 1.03x | 0.39x | 0.71x | 0.19x | 1.90x | 0.19x | 0.21x |
| `sort_u32` | `optimized` | 369.08 us | 307.15 us | 368.33 us | 334.67 us | 526.12 us | 333.35 us | 499.77 us | 766.89 us | 350.35 us | 2.08x | 2.50x | 2.08x | 2.29x | 1.46x | 2.30x | 1.53x | 2.19x |
| `binary_search` | `idiomatic` | 7.839 ms | 7.865 ms | 7.883 ms | 7.815 ms | 12.993 ms | 7.754 ms | 8.228 ms | 8.275 ms | 8.987 ms | 1.06x | 1.05x | 1.05x | 1.06x | 0.64x | 1.07x | 1.01x | 0.92x |
| `binary_search` | `optimized` | 1.598 ms | 1.590 ms | 1.575 ms | 1.471 ms | 9.347 ms | 2.282 ms | 8.450 ms | 872.81 us | 1.607 ms | 0.55x | 0.55x | 0.55x | 0.59x | 0.09x | 0.38x | 0.10x | 0.54x |
| `string_search` | `idiomatic` | 3.307 ms | 4.453 ms | 4.884 ms | 3.555 ms | 7.479 ms | 4.430 ms | 6.804 ms | 2.485 ms | 2.477 ms | 0.75x | 0.56x | 0.51x | 0.70x | 0.33x | 0.56x | 0.37x | 1.00x |
| `string_search` | `optimized` | 447.71 us | 406.15 us | 1.194 ms | 6.361 ms | 2.040 ms | 2.632 ms | 6.864 ms | 1.400 ms | 2.476 ms | 3.13x | 3.45x | 1.17x | 0.22x | 0.69x | 0.53x | 0.20x | 0.57x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 610.71 us | 776.03 us | 640.50 us | 738.50 us | 1.176 ms | 676.08 us | 1.255 ms | 791.08 us | 1.037 ms | 1.30x | 1.02x | 1.24x | 1.07x | 0.67x | 1.17x | 0.63x | 0.76x |
| `dijkstra` | `optimized` | 421.68 us | 421.76 us | 414.77 us | 444.48 us | 1.035 ms | 473.76 us | 1.030 ms | 251.40 us | 669.25 us | 0.60x | 0.60x | 0.61x | 0.57x | 0.24x | 0.53x | 0.24x | 0.38x |
| `kruskal_mst` | `idiomatic` | 2.658 ms | 738.98 us | 1.784 ms | 996.78 us | 4.388 ms | 2.384 ms | 3.282 ms | 952.87 us | 2.919 ms | 0.36x | 1.29x | 0.53x | 0.96x | 0.22x | 0.40x | 0.29x | 0.33x |
| `kruskal_mst` | `optimized` | 246.00 us | 225.57 us | 249.73 us | 261.94 us | 601.82 us | 284.02 us | 385.21 us | 315.91 us | 340.84 us | 1.28x | 1.40x | 1.27x | 1.21x | 0.52x | 1.11x | 0.82x | 0.93x |
| `graph_scc_bfs` | `idiomatic` | 414.43 us | 487.24 us | 460.69 us | 451.88 us | 862.87 us | 478.30 us | 802.77 us | 628.38 us | 609.28 us | 1.52x | 1.29x | 1.36x | 1.39x | 0.73x | 1.31x | 0.78x | 1.03x |
| `graph_scc_bfs` | `optimized` | 318.18 us | 340.51 us | 361.16 us | 366.94 us | 579.43 us | 374.68 us | 578.59 us | 383.70 us | 430.63 us | 1.21x | 1.13x | 1.06x | 1.05x | 0.66x | 1.02x | 0.66x | 0.89x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.183 ms | 1.613 ms | 4.625 ms | 2.568 ms | 4.139 ms | 958.11 us | 3.224 ms | 3.297 ms | 3.519 ms | 1.51x | 2.04x | 0.71x | 1.28x | 0.80x | 3.44x | 1.02x | 0.94x |
| `hashmap_u64` | `optimized` | 1.189 ms | 1.131 ms | 1.197 ms | 1.131 ms | 2.003 ms | 1.283 ms | 1.445 ms | 2.557 ms | 1.328 ms | 2.15x | 2.26x | 2.14x | 2.26x | 1.28x | 1.99x | 1.77x | 1.93x |
| `hashmap_str` | `idiomatic` | 412.09 us | 2.202 ms | 420.61 us | 299.64 us | 2.003 ms | 479.18 us | 1.204 ms | 741.63 us | 780.22 us | 1.80x | 0.34x | 1.76x | 2.48x | 0.37x | 1.55x | 0.62x | 0.95x |
| `hashmap_str` | `optimized` | 194.49 us | 172.89 us | 180.09 us | 195.81 us | 355.31 us | 183.22 us | 255.97 us | 177.78 us | 211.87 us | 0.91x | 1.03x | 0.99x | 0.91x | 0.50x | 0.97x | 0.69x | 0.84x |
| `btree_ordered` | `stdlib` | 4.232 ms | 4.436 ms | 4.592 ms | 4.511 ms | 8.567 ms | 3.733 ms | 5.778 ms | 5.642 ms | 6.035 ms | 1.33x | 1.27x | 1.23x | 1.25x | 0.66x | 1.51x | 0.98x | 0.93x |
| `bitset_ops` | `idiomatic` | 2.096 ms | 1.600 ms | 3.079 ms | 2.098 ms | 4.175 ms | 1.611 ms | 4.061 ms | 1.094 ms | 1.093 ms | 0.52x | 0.68x | 0.36x | 0.52x | 0.26x | 0.68x | 0.27x | 1.00x |
| `bitset_ops` | `optimized` | 670.85 us | 660.87 us | 630.77 us | 641.43 us | 642.89 us | 558.65 us | 726.99 us | 6.66 us | 753.21 us | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 535.32 us | 811.79 us | 2.905 ms | 887.47 us | 992.78 us | 837.43 us | 1.243 ms | 1.419 ms | 916.87 us | 2.65x | 1.75x | 0.49x | 1.60x | 1.43x | 1.69x | 1.14x | 1.55x |
| `fenwick_tree` | `stdlib` | 2.399 ms | 2.432 ms | 2.436 ms | 2.454 ms | 3.069 ms | 2.411 ms | 2.824 ms | 3.882 ms | 3.399 ms | 1.62x | 1.60x | 1.59x | 1.58x | 1.27x | 1.61x | 1.37x | 1.14x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 135.56 us | 483.95 us | 305.36 us | 138.72 us | 1.765 ms | 137.65 us | 31.598 ms | 212.30 us | 214.64 us | 1.57x | 0.44x | 0.70x | 1.53x | 0.12x | 1.54x | 0.01x | 0.99x |
| `lu_solve` | `optimized` | 126.96 us | 121.00 us | 127.30 us | 131.24 us | 229.90 us | 118.85 us | 29.553 ms | 246.34 us | 176.13 us | 1.94x | 2.04x | 1.94x | 1.88x | 1.07x | 2.07x | 0.01x | 1.40x |
| `conv2d_blur` | `idiomatic` | 264.43 us | 256.38 us | 787.71 us | 274.08 us | 1.915 ms | 267.74 us | 1.806 ms | 273.00 us | 279.93 us | 1.03x | 1.06x | 0.35x | 1.00x | 0.14x | 1.02x | 0.15x | 0.98x |
| `conv2d_blur` | `optimized` | 192.22 us | 192.18 us | 188.16 us | 178.76 us | 278.48 us | 242.81 us | 1.273 ms | 203.88 us | 229.12 us | 1.06x | 1.06x | 1.08x | 1.14x | 0.73x | 0.84x | 0.16x | 0.89x |
| `prefix_hist` | `idiomatic` | 452.48 us | 302.01 us | 614.45 us | 506.55 us | 938.48 us | 326.69 us | 413.47 us | 164.08 us | 401.36 us | 0.36x | 0.54x | 0.27x | 0.32x | 0.17x | 0.50x | 0.40x | 0.41x |
| `prefix_hist` | `optimized` | 120.77 us | 113.77 us | 144.73 us | 127.93 us | 851.26 us | 151.67 us | 202.80 us | 115.33 us | 136.09 us | 0.95x | 1.01x | 0.80x | 0.90x | 0.14x | 0.76x | 0.57x | 0.85x |
| `monte_carlo_pi` | `idiomatic` | 4.271 ms | 4.341 ms | 4.341 ms | 4.342 ms | 12.109 ms | 4.342 ms | 193.013 ms | 4.469 ms | 4.730 ms | 1.05x | 1.03x | 1.03x | 1.03x | 0.37x | 1.03x | 0.02x | 0.94x |
| `monte_carlo_pi` | `optimized` | 1.299 ms | 2.287 ms | 1.290 ms | — | 2.300 ms | 2.233 ms | 6.610 ms | 2.124 ms | 4.728 ms | 1.64x | 0.93x | 1.65x | — | 0.92x | 0.95x | 0.32x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.620 ms | 2.621 ms | 2.621 ms | 2.621 ms | 2.623 ms | 2.624 ms | 2.650 ms | 2.510 ms | 2.317 ms | 0.96x | 0.96x | 0.96x | 0.96x | 0.96x | 0.96x | 0.95x | 1.08x |
| `crc32` | `optimized` | 321.43 us | 604.88 us | 322.22 us | 331.27 us | 402.38 us | 289.43 us | 482.65 us | 335.12 us | 485.00 us | 1.04x | 0.55x | 1.04x | 1.01x | 0.83x | 1.16x | 0.69x | 0.69x |
| `xxhash64` | `idiomatic` | 71.78 us | 340.39 us | 71.73 us | 71.84 us | 378.70 us | 301.43 us | 375.40 us | 71.78 us | 71.80 us | 1.00x | 0.21x | 1.00x | 1.00x | 0.19x | 0.24x | 0.19x | 1.00x |
| `xxhash64` | `optimized` | 71.66 us | 71.65 us | 71.73 us | 71.92 us | 63.69 us | 71.80 us | 118.31 us | 71.84 us | 73.81 us | 1.00x | 1.00x | 1.00x | 1.00x | 1.13x | 1.00x | 0.61x | 0.97x |
| `varint_codec` | `idiomatic` | 1.275 ms | 1.310 ms | 1.272 ms | 1.379 ms | 1.882 ms | 1.481 ms | 1.415 ms | 1.617 ms | 1.447 ms | 1.27x | 1.23x | 1.27x | 1.17x | 0.86x | 1.09x | 1.14x | 1.12x |
| `varint_codec` | `optimized` | 934.87 us | 912.79 us | 997.64 us | 1.102 ms | 1.683 ms | 953.24 us | 1.362 ms | 1.192 ms | 1.301 ms | 1.28x | 1.31x | 1.19x | 1.08x | 0.71x | 1.25x | 0.88x | 0.92x |
| `utf8_count` | `idiomatic` | 219.48 us | 211.56 us | 218.97 us | 215.36 us | 384.84 us | 266.58 us | 343.01 us | 308.21 us | 281.19 us | 1.40x | 1.46x | 1.41x | 1.43x | 0.80x | 1.16x | 0.90x | 1.10x |
| `utf8_count` | `optimized` | 71.98 us | 65.84 us | 57.90 us | 80.33 us | 177.48 us | 44.69 us | 199.18 us | 147.37 us | 281.12 us | 2.05x | 2.24x | 2.55x | 1.83x | 0.83x | 3.30x | 0.74x | 0.52x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 370.58 us | 435.80 us | 374.23 us | 196.93 us | 972.52 us | 432.82 us | 501.54 us | 60.53 us | 58.48 us | 0.16x | 0.14x | 0.16x | 0.31x | 0.06x | 0.14x | 0.12x | 1.04x |
| `knapsack_dp` | `optimized` | 64.09 us | 52.77 us | 63.92 us | 178.48 us | 641.84 us | 80.58 us | 357.22 us | 175.24 us | 50.03 us | 2.73x | 3.32x | 2.74x | 0.98x | 0.27x | 2.17x | 0.49x | 3.50x |
| `edit_distance` | `idiomatic` | 363.57 us | 362.45 us | 363.23 us | 362.80 us | 1.014 ms | 382.57 us | 1.139 ms | 373.41 us | 385.84 us | 1.03x | 1.03x | 1.03x | 1.03x | 0.37x | 0.98x | 0.33x | 0.97x |
| `edit_distance` | `optimized` | 18.64 us | 19.25 us | 19.07 us | 19.09 us | 20.98 us | 18.63 us | 20.86 us | 17.32 us | 17.36 us | 0.93x | 0.90x | 0.91x | 0.91x | 0.83x | 0.93x | 0.83x | 1.00x |
| `nqueens_bt` | `idiomatic` | 33.511 ms | 33.781 ms | 33.851 ms | 33.634 ms | 48.046 ms | 33.752 ms | 44.091 ms | 43.712 ms | 40.637 ms | 1.30x | 1.29x | 1.29x | 1.30x | 0.91x | 1.30x | 0.99x | 1.08x |
| `nqueens_bt` | `optimized` | 2.132 ms | 2.166 ms | 2.162 ms | — | 2.232 ms | 2.194 ms | 2.639 ms | 2.403 ms | 2.692 ms | 1.13x | 1.11x | 1.11x | — | 1.08x | 1.10x | 0.91x | 0.89x |
| `astar_grid` | `idiomatic` | 1.489 ms | 1.187 ms | 1.492 ms | 1.543 ms | 2.067 ms | 1.375 ms | 3.397 ms | 2.033 ms | 2.269 ms | 1.37x | 1.71x | 1.36x | 1.32x | 0.98x | 1.48x | 0.60x | 0.90x |
| `astar_grid` | `optimized` | 951.43 us | 929.98 us | 930.93 us | 996.57 us | 2.087 ms | 1.006 ms | 2.225 ms | 651.90 us | 1.343 ms | 0.69x | 0.70x | 0.70x | 0.65x | 0.31x | 0.65x | 0.29x | 0.49x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.010 ms | 3.145 ms | 2.858 ms | 3.092 ms | 4.148 ms | 2.846 ms | 3.649 ms | 3.405 ms | 3.258 ms | 1.13x | 1.08x | 1.19x | 1.10x | 0.82x | 1.20x | 0.93x | 1.05x |
| `huffman_codec` | `optimized` | 578.88 us | 568.90 us | 598.96 us | 583.68 us | 741.97 us | 581.88 us | 841.99 us | 530.96 us | 617.09 us | 0.92x | 0.93x | 0.89x | 0.91x | 0.72x | 0.91x | 0.63x | 0.86x |
| `hex_codec` | `idiomatic` | 1.300 ms | 1.747 ms | 1.641 ms | 457.70 us | 5.172 ms | 462.21 us | 4.624 ms | 2.122 ms | 211.20 us | 1.63x | 1.21x | 1.29x | 4.64x | 0.41x | 4.59x | 0.46x | 10.05x |
| `hex_codec` | `optimized` | 336.43 us | 384.04 us | 413.00 us | 330.40 us | 1.075 ms | 334.35 us | 678.30 us | 197.16 us | 211.50 us | 0.59x | 0.51x | 0.48x | 0.60x | 0.18x | 0.59x | 0.29x | 0.93x |
| `glob_match` | `idiomatic` | 83.309 ms | 108.801 ms | 96.515 ms | 125.004 ms | 188.336 ms | 120.034 ms | 135.446 ms | 60.722 ms | 68.651 ms | 0.73x | 0.56x | 0.63x | 0.49x | 0.32x | 0.51x | 0.45x | 0.88x |
| `glob_match` | `optimized` | 1.410 ms | 1.470 ms | 1.430 ms | 1.838 ms | 2.110 ms | 1.762 ms | 2.305 ms | 383.26 us | 2.339 ms | 0.27x | 0.26x | 0.27x | 0.21x | 0.18x | 0.22x | 0.17x | 0.16x |
| `ip_cidr_match` | `idiomatic` | 3.124 ms | 5.926 ms | 5.547 ms | 5.763 ms | 8.661 ms | 6.796 ms | 7.310 ms | 6.017 ms | 5.486 ms | 1.93x | 1.02x | 1.08x | 1.04x | 0.69x | 0.89x | 0.82x | 1.10x |
| `ip_cidr_match` | `optimized` | 249.79 us | 270.93 us | 278.79 us | 262.65 us | 319.93 us | 273.10 us | 389.48 us | 253.95 us | 297.98 us | 1.02x | 0.94x | 0.91x | 0.97x | 0.79x | 0.93x | 0.65x | 0.85x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.822 ms | 1.639 ms | 2.783 ms | 1.905 ms | 5.208 ms | 4.016 ms | 4.711 ms | 1.856 ms | 4.128 ms | 0.49x | 1.13x | 0.67x | 0.97x | 0.36x | 0.46x | 0.39x | 0.45x |
| `convex_hull` | `optimized` | 209.41 us | 209.59 us | 209.96 us | 210.06 us | 221.66 us | 212.44 us | 247.48 us | 123.37 us | 301.08 us | 0.59x | 0.59x | 0.59x | 0.59x | 0.56x | 0.58x | 0.50x | 0.41x |
| `aabb_broadphase` | `idiomatic` | 2.544 ms | 2.734 ms | 2.570 ms | 2.522 ms | 4.776 ms | 2.694 ms | 8.005 ms | 511.86 us | 503.76 us | 0.20x | 0.19x | 0.20x | 0.20x | 0.11x | 0.19x | 0.06x | 1.02x |
| `aabb_broadphase` | `optimized` | 28.73 us | 46.05 us | 28.91 us | 28.98 us | 59.41 us | 44.27 us | 70.05 us | 30.09 us | 43.20 us | 1.05x | 0.65x | 1.04x | 1.04x | 0.51x | 0.68x | 0.43x | 0.70x |
| `kdtree_nn` | `idiomatic` | 33.438 ms | 41.763 ms | 41.884 ms | 31.669 ms | 60.597 ms | 40.826 ms | 53.885 ms | 42.920 ms | 43.879 ms | 1.28x | 1.03x | 1.02x | 1.36x | 0.71x | 1.05x | 0.80x | 0.98x |
| `kdtree_nn` | `optimized` | 1.546 ms | 1.557 ms | 1.475 ms | 1.596 ms | 2.967 ms | 1.557 ms | 2.947 ms | 756.22 us | 2.046 ms | 0.49x | 0.49x | 0.51x | 0.47x | 0.25x | 0.49x | 0.26x | 0.37x |
| `triangle_raster` | `idiomatic` | 2.040 ms | 2.024 ms | 2.048 ms | 2.010 ms | 4.957 ms | 1.946 ms | 4.906 ms | 2.349 ms | 2.401 ms | 1.15x | 1.16x | 1.15x | 1.17x | 0.47x | 1.21x | 0.48x | 0.98x |
| `triangle_raster` | `optimized` | 484.96 us | 485.14 us | 541.92 us | 688.95 us | 1.421 ms | 537.53 us | 2.304 ms | 973.21 us | 2.369 ms | 2.01x | 2.01x | 1.80x | 1.41x | 0.69x | 1.81x | 0.42x | 0.41x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 3.034 ms | 3.037 ms | 3.036 ms | 3.038 ms | 1.649 ms | 3.018 ms | 2.154 ms | 1.504 ms | 2.215 ms | 0.50x | 0.50x | 0.50x | 0.50x | 0.91x | 0.50x | 0.70x | 0.68x |
| `bigint_mul` | `optimized` | 569.62 us | 562.68 us | 576.36 us | 556.46 us | 898.62 us | 889.16 us | 1.083 ms | 445.79 us | 465.44 us | 0.78x | 0.79x | 0.77x | 0.80x | 0.50x | 0.50x | 0.41x | 0.96x |
| `game_of_life` | `idiomatic` | 15.510 ms | 30.215 ms | 22.890 ms | 8.140 ms | 27.878 ms | 17.080 ms | 34.969 ms | 15.692 ms | 997.71 us | 1.01x | 0.52x | 0.69x | 1.93x | 0.56x | 0.92x | 0.45x | 15.73x |
| `game_of_life` | `optimized` | 264.69 us | 243.21 us | 260.94 us | 284.41 us | 311.23 us | 294.34 us | 517.02 us | 138.71 us | 138.83 us | 0.52x | 0.57x | 0.53x | 0.49x | 0.45x | 0.47x | 0.27x | 1.00x |
| `sparse_spmv` | `idiomatic` | 2.648 ms | 3.658 ms | 2.651 ms | 2.627 ms | 7.011 ms | 3.119 ms | 209.336 ms | 3.441 ms | 2.940 ms | 1.30x | 0.94x | 1.30x | 1.31x | 0.49x | 1.10x | 0.02x | 1.17x |
| `sparse_spmv` | `optimized` | 890.44 us | 816.33 us | 834.35 us | 919.31 us | 2.738 ms | 1.072 ms | 189.838 ms | 176.78 us | 1.249 ms | 0.20x | 0.22x | 0.21x | 0.19x | 0.06x | 0.16x | 0.00x | 0.14x |
| `bloom_filter` | `idiomatic` | 1.506 ms | 1.705 ms | 1.822 ms | 1.827 ms | 2.682 ms | 1.499 ms | 2.515 ms | 782.05 us | 791.39 us | 0.52x | 0.46x | 0.43x | 0.43x | 0.29x | 0.52x | 0.31x | 0.99x |
| `bloom_filter` | `optimized` | 584.84 us | 557.53 us | 557.42 us | 549.42 us | 799.94 us | 592.53 us | 1.173 ms | 780.16 us | 846.35 us | 1.33x | 1.40x | 1.40x | 1.42x | 0.98x | 1.32x | 0.67x | 0.92x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 1.060 ms | 925.89 us | 950.30 us | 932.70 us | 1.466 ms | 919.76 us | 965.09 us | 989.78 us | 1.138 ms | 0.93x | 1.07x | 1.04x | 1.06x | 0.68x | 1.08x | 1.03x | 0.87x |
| `aho_corasick` | `optimized` | 273.84 us | 304.48 us | 304.91 us | 307.20 us | 560.33 us | 315.59 us | 308.82 us | 327.65 us | 300.75 us | 1.20x | 1.08x | 1.07x | 1.07x | 0.58x | 1.04x | 1.06x | 1.09x |
| `suffix_array` | `idiomatic` | 623.00 us | 750.01 us | 660.28 us | 823.65 us | 1.376 ms | 795.15 us | 1.513 ms | 912.87 us | 1.021 ms | 1.47x | 1.22x | 1.38x | 1.11x | 0.66x | 1.15x | 0.60x | 0.89x |
| `suffix_array` | `optimized` | 504.19 us | 511.44 us | 520.69 us | 500.96 us | 1.100 ms | 557.36 us | 1.035 ms | 655.27 us | 772.00 us | 1.30x | 1.28x | 1.26x | 1.31x | 0.60x | 1.18x | 0.63x | 0.85x |
| `regex_nfa` | `idiomatic` | 3.901 ms | 3.887 ms | 3.916 ms | 4.431 ms | 9.155 ms | 3.646 ms | 5.572 ms | 8.358 ms | 5.837 ms | 2.14x | 2.15x | 2.13x | 1.89x | 0.91x | 2.29x | 1.50x | 1.43x |
| `regex_nfa` | `optimized` | 615.25 us | 618.91 us | 614.96 us | 600.62 us | 739.67 us | 700.67 us | 812.80 us | 573.96 us | 614.39 us | 0.93x | 0.93x | 0.93x | 0.96x | 0.78x | 0.82x | 0.71x | 0.93x |
| `sat_dpll` | `idiomatic` | 6.720 ms | 6.424 ms | 6.594 ms | 6.581 ms | 10.948 ms | 7.746 ms | 9.602 ms | 7.625 ms | 7.589 ms | 1.13x | 1.19x | 1.16x | 1.16x | 0.70x | 0.98x | 0.79x | 1.00x |
| `sat_dpll` | `optimized` | 1.195 ms | 1.173 ms | 1.183 ms | 1.294 ms | 1.722 ms | 1.235 ms | 1.357 ms | 1.431 ms | 1.435 ms | 1.20x | 1.22x | 1.21x | 1.11x | 0.83x | 1.16x | 1.05x | 1.00x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 429.65 us | 508.68 us | 522.26 us | 667.78 us | 2.246 ms | 682.21 us | 80.884 ms | 747.92 us | 877.27 us | 1.74x | 1.47x | 1.43x | 1.12x | 0.33x | 1.10x | 0.01x | 0.85x |
| `bilateral_grid` | `optimized` | 445.16 us | 438.31 us | 447.48 us | 422.57 us | 1.986 ms | 491.07 us | 1.276 ms | 740.50 us | 825.76 us | 1.66x | 1.69x | 1.65x | 1.75x | 0.37x | 1.51x | 0.58x | 0.90x |
| `camera_pipe` | `idiomatic` | 1.165 ms | 1.294 ms | 1.582 ms | 1.812 ms | 6.894 ms | 1.557 ms | 6.603 ms | 3.191 ms | 2.484 ms | 2.74x | 2.47x | 2.02x | 1.76x | 0.46x | 2.05x | 0.48x | 1.28x |
| `camera_pipe` | `optimized` | 1.147 ms | 1.102 ms | 1.585 ms | 1.584 ms | 6.024 ms | 1.324 ms | 5.501 ms | 2.029 ms | 1.592 ms | 1.77x | 1.84x | 1.28x | 1.28x | 0.34x | 1.53x | 0.37x | 1.27x |
| `nl_means` | `idiomatic` | 1.283 ms | 1.728 ms | 1.815 ms | 1.811 ms | 4.262 ms | 1.747 ms | 277.085 ms | 1.560 ms | 1.454 ms | 1.22x | 0.90x | 0.86x | 0.86x | 0.37x | 0.89x | 0.01x | 1.07x |
| `nl_means` | `optimized` | 867.56 us | 840.25 us | 864.50 us | 878.12 us | 1.567 ms | 987.63 us | 197.072 ms | 914.56 us | 927.00 us | 1.05x | 1.09x | 1.06x | 1.04x | 0.58x | 0.93x | 0.00x | 0.99x |
| `jacobi_2d` | `idiomatic` | 1.491 ms | 1.553 ms | 2.615 ms | 1.543 ms | 4.166 ms | 1.551 ms | 269.657 ms | 1.618 ms | 1.559 ms | 1.09x | 1.04x | 0.62x | 1.05x | 0.39x | 1.04x | 0.01x | 1.04x |
| `jacobi_2d` | `optimized` | 1.423 ms | 1.366 ms | 1.355 ms | 1.289 ms | 3.022 ms | 1.239 ms | 269.322 ms | 1.605 ms | 1.624 ms | 1.13x | 1.17x | 1.18x | 1.25x | 0.53x | 1.30x | 0.01x | 0.99x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 324.03 us | 328.04 us | 327.79 us | 359.21 us | 1.419 ms | 389.77 us | 1.609 ms | 655.71 us | 411.00 us | 2.02x | 2.00x | 2.00x | 1.83x | 0.46x | 1.68x | 0.41x | 1.60x |
| `blake3` | `optimized` | 155.03 us | 164.64 us | 113.57 us | 320.26 us | 924.18 us | 161.07 us | 864.14 us | 545.26 us | 409.81 us | 3.52x | 3.31x | 4.80x | 1.70x | 0.59x | 3.39x | 0.63x | 1.33x |
| `bedcov` | `idiomatic` | 5.479 ms | 5.742 ms | 5.672 ms | 5.543 ms | 6.350 ms | 5.728 ms | 8.762 ms | 6.816 ms | 9.581 ms | 1.24x | 1.19x | 1.20x | 1.23x | 1.07x | 1.19x | 0.78x | 0.71x |
| `bedcov` | `optimized` | 3.995 ms | 4.262 ms | 4.192 ms | 4.179 ms | 5.500 ms | 4.160 ms | 6.162 ms | 5.222 ms | 5.462 ms | 1.31x | 1.23x | 1.25x | 1.25x | 0.95x | 1.26x | 0.85x | 0.96x |
| `gorilla` | `idiomatic` | 1.005 ms | 1.036 ms | 1.076 ms | 1.022 ms | 2.626 ms | 1.059 ms | 4.593 ms | 1.675 ms | 1.546 ms | 1.67x | 1.62x | 1.56x | 1.64x | 0.64x | 1.58x | 0.36x | 1.08x |
| `gorilla` | `optimized` | 818.56 us | 830.74 us | 801.24 us | 864.75 us | 1.867 ms | 836.25 us | 3.008 ms | 1.074 ms | 1.090 ms | 1.31x | 1.29x | 1.34x | 1.24x | 0.58x | 1.28x | 0.36x | 0.98x |
| `fannkuch_redux` | `idiomatic` | 1.564 ms | 1.319 ms | 1.475 ms | 1.278 ms | 2.081 ms | 1.038 ms | 1.592 ms | 1.437 ms | 1.505 ms | 0.92x | 1.09x | 0.97x | 1.12x | 0.69x | 1.38x | 0.90x | 0.95x |
| `fannkuch_redux` | `optimized` | 913.87 us | 898.30 us | 893.25 us | 838.69 us | 1.050 ms | 870.74 us | 1.076 ms | 1.109 ms | 987.36 us | 1.21x | 1.24x | 1.24x | 1.32x | 1.06x | 1.27x | 1.03x | 1.12x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 1.030 ms | 1.384 ms | 1.001 ms | 1.238 ms | 5.656 ms | 1.324 ms | 4.531 ms | 1.946 ms | 1.482 ms | 1.89x | 1.41x | 1.94x | 1.57x | 0.34x | 1.47x | 0.43x | 1.31x |
| `richards` | `optimized` | 914.56 us | 920.01 us | 863.29 us | 1.019 ms | 1.453 ms | 922.43 us | 1.331 ms | 1.511 ms | 1.286 ms | 1.65x | 1.64x | 1.75x | 1.48x | 1.04x | 1.64x | 1.14x | 1.18x |
| `havlak` | `idiomatic` | 894.87 us | 1.070 ms | 1.008 ms | 416.85 us | 1.579 ms | 1.212 ms | 1.378 ms | 838.78 us | 1.262 ms | 0.94x | 0.78x | 0.83x | 2.01x | 0.53x | 0.69x | 0.61x | 0.66x |
| `havlak` | `optimized` | 382.40 us | 366.46 us | 390.66 us | 457.42 us | 1.334 ms | 456.96 us | 684.71 us | 671.90 us | 599.70 us | 1.76x | 1.83x | 1.72x | 1.47x | 0.50x | 1.47x | 0.98x | 1.12x |
| `conjugate_gradient` | `idiomatic` | 2.715 ms | 3.462 ms | 2.805 ms | 3.076 ms | 6.074 ms | 3.124 ms | 160.229 ms | 2.906 ms | 2.924 ms | 1.07x | 0.84x | 1.04x | 0.94x | 0.48x | 0.93x | 0.02x | 0.99x |
| `conjugate_gradient` | `optimized` | 2.250 ms | 2.297 ms | 2.437 ms | 2.943 ms | 4.760 ms | 2.900 ms | 167.712 ms | 2.579 ms | 2.607 ms | 1.15x | 1.12x | 1.06x | 0.88x | 0.54x | 0.89x | 0.02x | 0.99x |
| `factor_rho` | `idiomatic` | 3.612 ms | 3.693 ms | 3.663 ms | 4.299 ms | 3.973 ms | 3.685 ms | 4.215 ms | 3.865 ms | 3.958 ms | 1.07x | 1.05x | 1.06x | 0.90x | 0.97x | 1.05x | 0.92x | 0.98x |
| `factor_rho` | `optimized` | 1.548 ms | 1.537 ms | 1.520 ms | 1.913 ms | 1.993 ms | 1.549 ms | 2.447 ms | 1.857 ms | 1.886 ms | 1.20x | 1.21x | 1.22x | 0.97x | 0.93x | 1.20x | 0.76x | 0.98x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc).
