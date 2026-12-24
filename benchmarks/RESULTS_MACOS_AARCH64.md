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
| Clang C | 131 | 1.0504× | 41 |
| Rust | 131 | 1.0163× | 44 |
| Zig | 131 | 0.9955× | 47 |
| Upstream Goose | 129 | 1.0039× | 49 |
| Faun | 131 | 0.5289× | 116 |
| Blood | 131 | 0.9968× | 52 |
| UltraLang | 131 | 0.2410× | 118 |
| Dewdrop C (`dew cc`) | 131 | 0.8593× | 86 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.03x | 1.06x | 1.04x | 1.99x | 1.05x | 4.36x | 1.05x | 1.22x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.05x | 1.10x | 0.96x | 2.02x | 1.02x | 4.14x | 1.00x | 1.03x |
| Best-Case Optimized | 64 | 1.00x | 1.02x | 1.01x | 1.13x | 1.95x | 1.09x | 4.60x | 1.11x | 1.47x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 0.92x | 0.93x | 1.03x | 1.43x | 0.97x | 228.26x | 1.20x | 1.60x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.06x | 0.95x | 1.02x | 1.91x | 1.03x | 5.66x | 1.11x | 1.10x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.01x | 0.95x | 1.10x | 1.62x | 1.09x | 1.53x | 1.28x | 1.23x |
| Sorting & Substring Search | 8 | 1.00x | 0.68x | 1.05x | 1.03x | 2.07x | 0.84x | 2.19x | 0.87x | 1.78x |
| Graph Algorithms | 6 | 1.00x | 0.86x | 0.98x | 0.93x | 2.04x | 1.10x | 1.80x | 0.93x | 1.40x |
| Standard Library & Data Structures | 9 | 1.00x | 1.18x | 1.36x | 1.04x | 1.86x | 0.92x | 1.56x | 0.79x | 1.25x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.17x | 1.34x | 1.03x | 3.39x | 1.09x | 13.01x | 1.09x | 1.34x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.29x | 0.98x | 1.05x | 1.69x | 1.16x | 1.76x | 1.21x | 1.35x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.00x | 1.07x | 2.10x | 1.06x | 1.97x | 0.94x | 0.89x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.21x | 1.17x | 1.04x | 2.01x | 1.05x | 1.82x | 0.89x | 0.86x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 0.99x | 1.00x | 0.95x | 1.85x | 1.11x | 2.10x | 0.71x | 1.23x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.13x | 1.05x | 0.95x | 1.56x | 1.13x | 4.88x | 0.67x | 0.63x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.04x | 1.03x | 1.07x | 1.78x | 1.10x | 1.43x | 1.26x | 1.27x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.07x | 1.24x | 1.20x | 3.58x | 1.19x | 47.12x | 1.45x | 1.42x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.00x | 0.97x | 1.09x | 2.10x | 0.99x | 2.47x | 1.51x | 1.42x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.08x | 1.02x | 1.06x | 2.08x | 1.15x | 4.38x | 1.30x | 1.28x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 432 ms / 66.6 KiB | 2975 ms / 466.6 KiB | 648 ms / 85.7 KiB | 1501 ms / 74.9 KiB | 305 ms / 80.7 KiB | 733 ms / 197.6 KiB | 16 ms / 114.2 KiB | 647 ms / 484.1 KiB | 417 ms / 600.7 KiB |
| `02_int_crypto` | 464 ms / 66.6 KiB | 2356 ms / 451.3 KiB | 639 ms / 86.7 KiB | 530 ms / 74.5 KiB | 319 ms / 96.8 KiB | 476 ms / 197.6 KiB | 16 ms / 114.0 KiB | 379 ms / 467.7 KiB | 428 ms / 600.5 KiB |
| `03_parsing_codecs` | 384 ms / 67.5 KiB | 2387 ms / 452.0 KiB | 1418 ms / 119.9 KiB | 529 ms / 91.5 KiB | 254 ms / 96.8 KiB | 486 ms / 213.7 KiB | 8 ms / 65.5 KiB | 399 ms / 516.5 KiB | 439 ms / 601.0 KiB |
| `04_sorting_search` | 344 ms / 51.2 KiB | 2293 ms / 453.4 KiB | 920 ms / 87.8 KiB | 549 ms / 75.6 KiB | 169 ms / 80.7 KiB | 581 ms / 246.2 KiB | 6 ms / 65.8 KiB | 441 ms / 598.3 KiB | 420 ms / 584.8 KiB |
| `05_graphs` | 176 ms / 51.0 KiB | 2150 ms / 435.6 KiB | 793 ms / 118.8 KiB | 586 ms / 74.5 KiB | 164 ms / 80.7 KiB | 516 ms / 213.7 KiB | 7 ms / 49.3 KiB | 410 ms / 532.9 KiB | 419 ms / 584.4 KiB |
| `06_stdlib_collections` | 423 ms / 67.6 KiB | 2598 ms / 470.8 KiB | 884 ms / 88.8 KiB | 566 ms / 91.3 KiB | 270 ms / 129.1 KiB | 526 ms / 229.3 KiB | 7 ms / 65.7 KiB | 403 ms / 516.9 KiB | 443 ms / 601.0 KiB |
| `07_numerical_linalg` | 424 ms / 51.0 KiB | 2237 ms / 434.2 KiB | 559 ms / 86.6 KiB | 577 ms / 74.2 KiB | 195 ms / 64.6 KiB | 468 ms / 197.5 KiB | 12 ms / 81.7 KiB | 371 ms / 467.7 KiB | 423 ms / 584.5 KiB |
| `08_codecs_hashing` | 318 ms / 50.4 KiB | 2189 ms / 434.8 KiB | 496 ms / 69.5 KiB | 514 ms / 74.4 KiB | 163 ms / 64.6 KiB | 470 ms / 197.5 KiB | 5 ms / 49.3 KiB | 377 ms / 467.8 KiB | 417 ms / 584.5 KiB |
| `09_dp_search` | 359 ms / 51.3 KiB | 2179 ms / 434.3 KiB | 528 ms / 86.8 KiB | 544 ms / 74.2 KiB | 190 ms / 80.7 KiB | 469 ms / 197.6 KiB | 6 ms / 49.4 KiB | 369 ms / 467.8 KiB | 423 ms / 584.6 KiB |
| `10_text_encoding` | 211 ms / 52.0 KiB | 2335 ms / 450.9 KiB | 646 ms / 90.0 KiB | 983 ms / 91.4 KiB | 219 ms / 80.7 KiB | 476 ms / 213.7 KiB | 7 ms / 65.7 KiB | 385 ms / 500.3 KiB | 418 ms / 601.6 KiB |
| `11_geometry_spatial` | 390 ms / 51.9 KiB | 2298 ms / 451.8 KiB | 8232 ms / 404.2 KiB | 767 ms / 91.2 KiB | 216 ms / 80.7 KiB | 481 ms / 213.7 KiB | 7 ms / 65.7 KiB | 413 ms / 565.4 KiB | 428 ms / 585.4 KiB |
| `12_math_sim` | 395 ms / 67.6 KiB | 2310 ms / 450.3 KiB | 721 ms / 87.0 KiB | 437 ms / 74.5 KiB | 217 ms / 80.7 KiB | 471 ms / 197.5 KiB | 15 ms / 97.9 KiB | 378 ms / 467.7 KiB | 421 ms / 601.0 KiB |
| `13_automata_sat` | 264 ms / 67.8 KiB | 2312 ms / 450.9 KiB | 559 ms / 87.9 KiB | 924 ms / 90.6 KiB | 333 ms / 129.1 KiB | 492 ms / 213.8 KiB | 8 ms / 65.6 KiB | 387 ms / 500.1 KiB | 426 ms / 601.2 KiB |
| `14_image_halide` | 633 ms / 67.8 KiB | 2534 ms / 451.2 KiB | 662 ms / 87.1 KiB | 852 ms / 91.3 KiB | 413 ms / 129.1 KiB | 497 ms / 229.8 KiB | 16 ms / 114.5 KiB | 398 ms / 516.2 KiB | 430 ms / 601.6 KiB |
| `15_crypto_combinatorics` | 503 ms / 67.3 KiB | 2347 ms / 451.3 KiB | 949 ms / 103.6 KiB | 876 ms / 90.7 KiB | 401 ms / 129.1 KiB | 496 ms / 213.8 KiB | 17 ms / 114.2 KiB | 401 ms / 516.1 KiB | 430 ms / 601.1 KiB |
| `16_runtime_dispatch` | 507 ms / 68.4 KiB | 2519 ms / 453.6 KiB | 916 ms / 103.6 KiB | 1623 ms / 107.5 KiB | 352 ms / 129.1 KiB | 502 ms / 213.8 KiB | 18 ms / 130.8 KiB | 403 ms / 580.8 KiB | 438 ms / 602.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 2.591 ms | 1.492 ms | 2.119 ms | 2.507 ms | 2.789 ms | 1.380 ms | 912.500 ms | 2.543 ms | 2.586 ms | 0.98x | 1.70x | 1.20x | 1.01x | 0.91x | 1.84x | 0.00x | 0.98x |
| `nbody` | `optimized` | 1.194 ms | 1.228 ms | 1.274 ms | 1.229 ms | 1.350 ms | 1.199 ms | 890.587 ms | 2.229 ms | 2.556 ms | 1.87x | 1.82x | 1.75x | 1.81x | 1.65x | 1.86x | 0.00x | 0.87x |
| `mandelbrot` | `idiomatic` | 12.975 ms | 13.774 ms | 13.796 ms | 13.790 ms | 15.765 ms | 13.758 ms | 604.274 ms | 6.821 ms | 6.830 ms | 0.53x | 0.50x | 0.49x | 0.49x | 0.43x | 0.50x | 0.01x | 1.00x |
| `mandelbrot` | `optimized` | 512.19 us | 542.39 us | 549.08 us | 582.79 us | 832.08 us | 569.82 us | 63.427 ms | 775.22 us | 1.120 ms | 1.51x | 1.43x | 1.41x | 1.33x | 0.93x | 1.36x | 0.01x | 0.69x |
| `matmul` | `idiomatic` | 1.562 ms | 1.248 ms | 1.252 ms | 1.152 ms | 2.090 ms | 1.924 ms | 59.288 ms | 783.55 us | 785.41 us | 0.50x | 0.63x | 0.63x | 0.68x | 0.37x | 0.41x | 0.01x | 1.00x |
| `matmul` | `optimized` | 105.17 us | 98.62 us | 103.51 us | 175.83 us | 354.73 us | 143.68 us | 53.360 ms | 331.93 us | 785.33 us | 3.16x | 3.37x | 3.21x | 1.89x | 0.94x | 2.31x | 0.01x | 0.42x |
| `spectral_norm` | `idiomatic` | 7.218 ms | 5.487 ms | 5.426 ms | 5.532 ms | 5.764 ms | 5.449 ms | 1.347 s | 7.402 ms | 7.635 ms | 1.03x | 1.35x | 1.36x | 1.34x | 1.28x | 1.36x | 0.01x | 0.97x |
| `spectral_norm` | `optimized` | 1.308 ms | 1.292 ms | 1.304 ms | 1.346 ms | 2.956 ms | 1.305 ms | 1.246 s | 2.492 ms | 7.635 ms | 1.91x | 1.93x | 1.91x | 1.85x | 0.84x | 1.91x | 0.00x | 0.33x |
| `raytrace_spheres` | `idiomatic` | 483.23 us | 564.52 us | 565.88 us | 629.91 us | 689.29 us | 603.50 us | 130.433 ms | 458.10 us | 499.24 us | 0.95x | 0.81x | 0.81x | 0.73x | 0.66x | 0.76x | 0.00x | 0.92x |
| `raytrace_spheres` | `optimized` | 272.70 us | 276.06 us | 186.04 us | 248.13 us | 361.07 us | 205.64 us | 74.798 ms | 398.61 us | 499.31 us | 1.46x | 1.44x | 2.14x | 1.61x | 1.10x | 1.94x | 0.01x | 0.80x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 1.034 ms | 1.179 ms | 1.249 ms | 825.27 us | 2.280 ms | 1.745 ms | 1.940 ms | 755.83 us | 752.64 us | 0.73x | 0.64x | 0.61x | 0.92x | 0.33x | 0.43x | 0.39x | 1.00x |
| `sieve` | `optimized` | 314.81 us | 313.58 us | 315.39 us | 470.00 us | 837.16 us | 352.26 us | 762.42 us | 234.07 us | 166.05 us | 0.74x | 0.75x | 0.74x | 0.50x | 0.28x | 0.66x | 0.31x | 1.41x |
| `sha256` | `idiomatic` | 1.194 ms | 1.219 ms | 1.175 ms | 1.247 ms | 1.657 ms | 1.250 ms | 2.185 ms | 1.075 ms | 1.187 ms | 0.90x | 0.88x | 0.91x | 0.86x | 0.65x | 0.86x | 0.49x | 0.91x |
| `sha256` | `optimized` | 734.05 us | 1.262 ms | 765.16 us | 764.37 us | 1.190 ms | 731.95 us | 1.318 ms | 1.022 ms | 940.80 us | 1.39x | 0.81x | 1.34x | 1.34x | 0.86x | 1.40x | 0.78x | 1.09x |
| `chacha20` | `idiomatic` | 1.592 ms | 1.591 ms | 1.592 ms | 1.591 ms | 3.349 ms | 1.594 ms | 7.075 ms | 2.018 ms | 1.863 ms | 1.27x | 1.27x | 1.27x | 1.27x | 0.60x | 1.27x | 0.29x | 1.08x |
| `chacha20` | `optimized` | 764.37 us | 835.02 us | 504.03 us | 620.38 us | 2.178 ms | 504.18 us | 3.369 ms | 1.820 ms | 1.894 ms | 2.38x | 2.18x | 3.61x | 2.93x | 0.84x | 3.61x | 0.54x | 0.96x |
| `fft` | `idiomatic` | 136.20 us | 147.65 us | 144.47 us | 146.67 us | 251.89 us | 152.22 us | 9.374 ms | 165.17 us | 165.99 us | 1.21x | 1.12x | 1.14x | 1.13x | 0.66x | 1.09x | 0.02x | 1.00x |
| `fft` | `optimized` | 76.47 us | 52.88 us | 58.07 us | 80.86 us | 94.24 us | 65.64 us | 3.979 ms | 72.37 us | 96.10 us | 0.95x | 1.37x | 1.25x | 0.89x | 0.77x | 1.10x | 0.02x | 0.75x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 149.25 us | 87.47 us | 83.95 us | 201.14 us | 181.50 us | 110.73 us | 206.32 us | 160.94 us | 172.03 us | 1.08x | 1.84x | 1.92x | 0.80x | 0.89x | 1.45x | 0.78x | 0.94x |
| `json_parse` | `optimized` | 77.98 us | 76.91 us | 72.08 us | 67.63 us | 149.10 us | 71.99 us | 175.21 us | 140.08 us | 172.01 us | 1.80x | 1.82x | 1.94x | 2.07x | 0.94x | 1.95x | 0.80x | 0.81x |
| `csv_parse` | `idiomatic` | 456.38 us | 628.54 us | 505.11 us | 593.21 us | 974.38 us | 879.34 us | 875.47 us | 725.90 us | 516.43 us | 1.59x | 1.15x | 1.44x | 1.22x | 0.74x | 0.83x | 0.83x | 1.41x |
| `csv_parse` | `optimized` | 426.37 us | 429.29 us | 439.48 us | 472.87 us | 582.19 us | 415.41 us | 700.68 us | 629.48 us | 516.61 us | 1.48x | 1.47x | 1.43x | 1.33x | 1.08x | 1.52x | 0.90x | 1.22x |
| `base64` | `idiomatic` | 266.60 us | 329.38 us | 279.87 us | 305.39 us | 431.02 us | 353.39 us | 426.73 us | 308.92 us | 315.74 us | 1.16x | 0.94x | 1.10x | 1.01x | 0.72x | 0.87x | 0.72x | 0.98x |
| `base64` | `optimized` | 235.75 us | 238.04 us | 247.81 us | 247.58 us | 301.54 us | 249.82 us | 286.19 us | 240.10 us | 269.92 us | 1.02x | 1.01x | 0.97x | 0.97x | 0.80x | 0.96x | 0.84x | 0.89x |
| `lz_compress` | `idiomatic` | 301.78 us | 332.48 us | 303.53 us | 345.97 us | 537.13 us | 384.57 us | 464.48 us | 364.52 us | 368.86 us | 1.21x | 1.10x | 1.20x | 1.05x | 0.68x | 0.95x | 0.78x | 0.99x |
| `lz_compress` | `optimized` | 243.53 us | 249.92 us | 245.50 us | 301.54 us | 441.57 us | 256.63 us | 273.00 us | 309.85 us | 267.57 us | 1.27x | 1.24x | 1.26x | 1.03x | 0.70x | 1.21x | 1.13x | 1.16x |
| `expr_eval` | `idiomatic` | 496.83 us | 457.96 us | 443.47 us | 405.25 us | 822.27 us | 413.76 us | 699.37 us | 571.88 us | 485.76 us | 1.15x | 1.25x | 1.29x | 1.41x | 0.70x | 1.38x | 0.82x | 1.18x |
| `expr_eval` | `optimized` | 375.67 us | 408.59 us | 379.46 us | 414.69 us | 640.72 us | 420.78 us | 587.25 us | 455.38 us | 486.80 us | 1.21x | 1.11x | 1.20x | 1.10x | 0.71x | 1.08x | 0.78x | 0.94x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 4.444 ms | 1.018 ms | 2.745 ms | 1.430 ms | 5.519 ms | 851.48 us | 5.442 ms | 1.160 ms | 4.718 ms | 0.26x | 1.14x | 0.42x | 0.81x | 0.21x | 1.36x | 0.21x | 0.25x |
| `sort_u64` | `optimized` | 563.52 us | 506.27 us | 565.00 us | 545.96 us | 887.63 us | 592.66 us | 825.34 us | 1.110 ms | 703.00 us | 1.97x | 2.19x | 1.96x | 2.03x | 1.25x | 1.87x | 1.34x | 1.58x |
| `sort_u32` | `idiomatic` | 4.392 ms | 972.32 us | 2.605 ms | 1.397 ms | 5.336 ms | 525.44 us | 5.397 ms | 1.004 ms | 4.724 ms | 0.23x | 1.03x | 0.39x | 0.72x | 0.19x | 1.91x | 0.19x | 0.21x |
| `sort_u32` | `optimized` | 369.58 us | 307.39 us | 367.97 us | 335.00 us | 526.49 us | 333.26 us | 499.97 us | 764.53 us | 392.68 us | 2.07x | 2.49x | 2.08x | 2.28x | 1.45x | 2.29x | 1.53x | 1.95x |
| `binary_search` | `idiomatic` | 7.849 ms | 7.851 ms | 7.888 ms | 7.804 ms | 13.047 ms | 7.751 ms | 8.253 ms | 8.266 ms | 9.030 ms | 1.05x | 1.05x | 1.05x | 1.06x | 0.63x | 1.07x | 1.00x | 0.92x |
| `binary_search` | `optimized` | 1.598 ms | 1.590 ms | 1.575 ms | 1.472 ms | 9.346 ms | 2.282 ms | 8.408 ms | 873.19 us | 1.627 ms | 0.55x | 0.55x | 0.55x | 0.59x | 0.09x | 0.38x | 0.10x | 0.54x |
| `string_search` | `idiomatic` | 3.308 ms | 4.449 ms | 4.875 ms | 3.551 ms | 7.474 ms | 4.431 ms | 6.835 ms | 2.483 ms | 9.176 ms | 0.75x | 0.56x | 0.51x | 0.70x | 0.33x | 0.56x | 0.36x | 0.27x |
| `string_search` | `optimized` | 446.42 us | 401.97 us | 1.195 ms | 6.353 ms | 2.041 ms | 2.633 ms | 6.865 ms | 1.382 ms | 9.176 ms | 3.10x | 3.44x | 1.16x | 0.22x | 0.68x | 0.53x | 0.20x | 0.15x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 609.57 us | 776.67 us | 644.78 us | 739.82 us | 1.173 ms | 676.09 us | 1.256 ms | 803.17 us | 1.034 ms | 1.32x | 1.03x | 1.25x | 1.09x | 0.68x | 1.19x | 0.64x | 0.78x |
| `dijkstra` | `optimized` | 421.42 us | 430.07 us | 413.79 us | 444.93 us | 1.036 ms | 473.47 us | 1.031 ms | 251.81 us | 663.90 us | 0.60x | 0.59x | 0.61x | 0.57x | 0.24x | 0.53x | 0.24x | 0.38x |
| `kruskal_mst` | `idiomatic` | 2.661 ms | 739.35 us | 1.778 ms | 997.07 us | 4.385 ms | 2.382 ms | 3.292 ms | 949.27 us | 2.913 ms | 0.36x | 1.28x | 0.53x | 0.95x | 0.22x | 0.40x | 0.29x | 0.33x |
| `kruskal_mst` | `optimized` | 246.13 us | 224.46 us | 249.67 us | 262.15 us | 602.17 us | 285.13 us | 384.92 us | 313.73 us | 328.89 us | 1.27x | 1.40x | 1.26x | 1.20x | 0.52x | 1.10x | 0.82x | 0.95x |
| `graph_scc_bfs` | `idiomatic` | 416.39 us | 486.64 us | 461.91 us | 451.36 us | 863.11 us | 478.38 us | 799.83 us | 597.82 us | 614.62 us | 1.44x | 1.23x | 1.29x | 1.32x | 0.69x | 1.25x | 0.75x | 0.97x |
| `graph_scc_bfs` | `optimized` | 321.66 us | 339.28 us | 359.94 us | 366.53 us | 578.06 us | 375.04 us | 577.20 us | 392.59 us | 425.35 us | 1.22x | 1.16x | 1.09x | 1.07x | 0.68x | 1.05x | 0.68x | 0.92x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.188 ms | 1.609 ms | 4.627 ms | 2.571 ms | 4.133 ms | 959.55 us | 3.248 ms | 3.226 ms | 3.522 ms | 1.47x | 2.00x | 0.70x | 1.25x | 0.78x | 3.36x | 0.99x | 0.92x |
| `hashmap_u64` | `optimized` | 1.188 ms | 1.137 ms | 1.199 ms | 1.130 ms | 2.025 ms | 1.280 ms | 1.443 ms | 2.567 ms | 1.328 ms | 2.16x | 2.26x | 2.14x | 2.27x | 1.27x | 2.01x | 1.78x | 1.93x |
| `hashmap_str` | `idiomatic` | 412.56 us | 2.214 ms | 420.85 us | 300.75 us | 2.003 ms | 479.20 us | 1.204 ms | 746.53 us | 781.39 us | 1.81x | 0.34x | 1.77x | 2.48x | 0.37x | 1.56x | 0.62x | 0.96x |
| `hashmap_str` | `optimized` | 197.07 us | 177.26 us | 176.70 us | 201.87 us | 355.79 us | 182.88 us | 255.99 us | 175.79 us | 212.33 us | 0.89x | 0.99x | 0.99x | 0.87x | 0.49x | 0.96x | 0.69x | 0.83x |
| `btree_ordered` | `stdlib` | 4.228 ms | 4.431 ms | 4.592 ms | 4.519 ms | 8.537 ms | 3.728 ms | 5.780 ms | 5.669 ms | 6.019 ms | 1.34x | 1.28x | 1.23x | 1.25x | 0.66x | 1.52x | 0.98x | 0.94x |
| `bitset_ops` | `idiomatic` | 2.100 ms | 1.605 ms | 3.080 ms | 2.109 ms | 4.171 ms | 1.613 ms | 4.069 ms | 1.094 ms | 1.088 ms | 0.52x | 0.68x | 0.36x | 0.52x | 0.26x | 0.68x | 0.27x | 1.01x |
| `bitset_ops` | `optimized` | 669.95 us | 675.72 us | 630.50 us | 641.62 us | 646.44 us | 558.96 us | 727.36 us | 6.74 us | 751.79 us | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 526.29 us | 838.25 us | 2.903 ms | 887.27 us | 992.90 us | 838.99 us | 1.243 ms | 1.079 ms | 919.80 us | 2.05x | 1.29x | 0.37x | 1.22x | 1.09x | 1.29x | 0.87x | 1.17x |
| `fenwick_tree` | `stdlib` | 2.401 ms | 2.422 ms | 2.447 ms | 2.461 ms | 3.069 ms | 2.410 ms | 2.826 ms | 3.934 ms | 3.406 ms | 1.64x | 1.62x | 1.61x | 1.60x | 1.28x | 1.63x | 1.39x | 1.16x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 138.24 us | 481.66 us | 305.97 us | 141.38 us | 1.766 ms | 139.86 us | 31.557 ms | 210.20 us | 216.37 us | 1.52x | 0.44x | 0.69x | 1.49x | 0.12x | 1.50x | 0.01x | 0.97x |
| `lu_solve` | `optimized` | 129.38 us | 121.21 us | 129.57 us | 133.77 us | 233.90 us | 121.30 us | 29.533 ms | 241.55 us | 178.96 us | 1.87x | 1.99x | 1.86x | 1.81x | 1.03x | 1.99x | 0.01x | 1.35x |
| `conv2d_blur` | `idiomatic` | 268.64 us | 261.98 us | 788.47 us | 281.18 us | 1.915 ms | 272.40 us | 1.808 ms | 276.62 us | 278.67 us | 1.03x | 1.06x | 0.35x | 0.98x | 0.14x | 1.02x | 0.15x | 0.99x |
| `conv2d_blur` | `optimized` | 196.13 us | 195.82 us | 191.22 us | 181.93 us | 278.12 us | 247.39 us | 1.273 ms | 208.23 us | 230.02 us | 1.06x | 1.06x | 1.09x | 1.14x | 0.75x | 0.84x | 0.16x | 0.91x |
| `prefix_hist` | `idiomatic` | 451.36 us | 296.74 us | 610.78 us | 497.62 us | 955.33 us | 331.53 us | 409.84 us | 173.51 us | 398.56 us | 0.38x | 0.58x | 0.28x | 0.35x | 0.18x | 0.52x | 0.42x | 0.44x |
| `prefix_hist` | `optimized` | 122.23 us | 115.93 us | 148.83 us | 132.42 us | 851.45 us | 151.70 us | 206.78 us | 121.99 us | 135.54 us | 1.00x | 1.05x | 0.82x | 0.92x | 0.14x | 0.80x | 0.59x | 0.90x |
| `monte_carlo_pi` | `idiomatic` | 4.279 ms | 4.341 ms | 4.341 ms | 4.342 ms | 12.122 ms | 4.342 ms | 196.715 ms | 4.469 ms | 4.726 ms | 1.04x | 1.03x | 1.03x | 1.03x | 0.37x | 1.03x | 0.02x | 0.95x |
| `monte_carlo_pi` | `optimized` | 1.299 ms | 2.287 ms | 1.290 ms | — | 2.300 ms | 2.234 ms | 6.613 ms | 2.124 ms | 4.728 ms | 1.64x | 0.93x | 1.65x | — | 0.92x | 0.95x | 0.32x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.622 ms | 2.621 ms | 2.621 ms | 2.621 ms | 2.623 ms | 2.621 ms | 2.648 ms | 2.510 ms | 2.320 ms | 0.96x | 0.96x | 0.96x | 0.96x | 0.96x | 0.96x | 0.95x | 1.08x |
| `crc32` | `optimized` | 321.44 us | 605.31 us | 322.11 us | 331.41 us | 401.88 us | 289.70 us | 482.73 us | 334.71 us | 485.00 us | 1.04x | 0.55x | 1.04x | 1.01x | 0.83x | 1.16x | 0.69x | 0.69x |
| `xxhash64` | `idiomatic` | 71.77 us | 340.32 us | 71.74 us | 71.84 us | 378.70 us | 301.23 us | 375.31 us | 71.79 us | 71.75 us | 1.00x | 0.21x | 1.00x | 1.00x | 0.19x | 0.24x | 0.19x | 1.00x |
| `xxhash64` | `optimized` | 71.66 us | 71.65 us | 71.71 us | 71.87 us | 63.69 us | 71.81 us | 118.34 us | 71.84 us | 73.73 us | 1.00x | 1.00x | 1.00x | 1.00x | 1.13x | 1.00x | 0.61x | 0.97x |
| `varint_codec` | `idiomatic` | 1.281 ms | 1.311 ms | 1.269 ms | 1.380 ms | 1.890 ms | 1.481 ms | 1.452 ms | 1.616 ms | 1.448 ms | 1.26x | 1.23x | 1.27x | 1.17x | 0.86x | 1.09x | 1.11x | 1.12x |
| `varint_codec` | `optimized` | 935.53 us | 912.70 us | 997.07 us | 1.102 ms | 1.683 ms | 953.44 us | 1.358 ms | 1.192 ms | 1.311 ms | 1.27x | 1.31x | 1.20x | 1.08x | 0.71x | 1.25x | 0.88x | 0.91x |
| `utf8_count` | `idiomatic` | 219.70 us | 211.46 us | 216.12 us | 215.57 us | 384.86 us | 266.59 us | 343.06 us | 308.48 us | 281.10 us | 1.40x | 1.46x | 1.43x | 1.43x | 0.80x | 1.16x | 0.90x | 1.10x |
| `utf8_count` | `optimized` | 72.00 us | 65.82 us | 57.93 us | 80.35 us | 177.54 us | 44.68 us | 199.13 us | 147.42 us | 281.09 us | 2.05x | 2.24x | 2.55x | 1.83x | 0.83x | 3.30x | 0.74x | 0.52x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 370.54 us | 435.81 us | 374.20 us | 196.24 us | 972.59 us | 432.42 us | 501.74 us | 60.97 us | 57.43 us | 0.16x | 0.14x | 0.16x | 0.31x | 0.06x | 0.14x | 0.12x | 1.06x |
| `knapsack_dp` | `optimized` | 64.08 us | 53.83 us | 63.92 us | 178.58 us | 640.91 us | 80.66 us | 357.38 us | 178.72 us | 49.52 us | 2.79x | 3.32x | 2.80x | 1.00x | 0.28x | 2.22x | 0.50x | 3.61x |
| `edit_distance` | `idiomatic` | 363.68 us | 362.47 us | 363.20 us | 362.80 us | 1.016 ms | 382.47 us | 1.140 ms | 373.36 us | 385.66 us | 1.03x | 1.03x | 1.03x | 1.03x | 0.37x | 0.98x | 0.33x | 0.97x |
| `edit_distance` | `optimized` | 18.64 us | 19.25 us | 19.07 us | 19.05 us | 20.98 us | 18.63 us | 20.16 us | 17.32 us | 17.35 us | 0.93x | 0.90x | 0.91x | 0.91x | 0.83x | 0.93x | 0.86x | 1.00x |
| `nqueens_bt` | `idiomatic` | 33.516 ms | 33.784 ms | 33.867 ms | 33.624 ms | 48.018 ms | 33.750 ms | 44.089 ms | 43.785 ms | 41.085 ms | 1.31x | 1.30x | 1.29x | 1.30x | 0.91x | 1.30x | 0.99x | 1.07x |
| `nqueens_bt` | `optimized` | 2.122 ms | 2.163 ms | 2.166 ms | — | 2.234 ms | 2.195 ms | 2.640 ms | 2.403 ms | 2.726 ms | 1.13x | 1.11x | 1.11x | — | 1.08x | 1.09x | 0.91x | 0.88x |
| `astar_grid` | `idiomatic` | 1.487 ms | 1.190 ms | 1.483 ms | 1.544 ms | 2.067 ms | 1.380 ms | 3.391 ms | 2.041 ms | 2.274 ms | 1.37x | 1.72x | 1.38x | 1.32x | 0.99x | 1.48x | 0.60x | 0.90x |
| `astar_grid` | `optimized` | 954.50 us | 931.56 us | 929.00 us | 997.14 us | 2.087 ms | 1.008 ms | 2.222 ms | 643.90 us | 1.354 ms | 0.67x | 0.69x | 0.69x | 0.65x | 0.31x | 0.64x | 0.29x | 0.48x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.015 ms | 3.141 ms | 2.854 ms | 3.076 ms | 4.161 ms | 2.845 ms | 3.637 ms | 3.405 ms | 3.284 ms | 1.13x | 1.08x | 1.19x | 1.11x | 0.82x | 1.20x | 0.94x | 1.04x |
| `huffman_codec` | `optimized` | 578.00 us | 568.70 us | 599.00 us | 583.12 us | 741.19 us | 581.81 us | 841.90 us | 522.78 us | 617.43 us | 0.90x | 0.92x | 0.87x | 0.90x | 0.71x | 0.90x | 0.62x | 0.85x |
| `hex_codec` | `idiomatic` | 1.301 ms | 1.747 ms | 1.641 ms | 457.97 us | 5.180 ms | 462.16 us | 4.630 ms | 2.122 ms | 211.28 us | 1.63x | 1.21x | 1.29x | 4.63x | 0.41x | 4.59x | 0.46x | 10.04x |
| `hex_codec` | `optimized` | 336.32 us | 391.35 us | 413.03 us | 330.49 us | 1.075 ms | 334.29 us | 678.32 us | 197.27 us | 211.53 us | 0.59x | 0.50x | 0.48x | 0.60x | 0.18x | 0.59x | 0.29x | 0.93x |
| `glob_match` | `idiomatic` | 83.291 ms | 110.743 ms | 96.418 ms | 125.002 ms | 188.333 ms | 120.163 ms | 135.334 ms | 61.443 ms | 68.359 ms | 0.74x | 0.55x | 0.64x | 0.49x | 0.33x | 0.51x | 0.45x | 0.90x |
| `glob_match` | `optimized` | 1.409 ms | 1.470 ms | 1.429 ms | 1.838 ms | 2.111 ms | 1.762 ms | 2.311 ms | 390.63 us | 1.990 ms | 0.28x | 0.27x | 0.27x | 0.21x | 0.19x | 0.22x | 0.17x | 0.20x |
| `ip_cidr_match` | `idiomatic` | 3.117 ms | 5.921 ms | 5.545 ms | 5.763 ms | 8.674 ms | 6.797 ms | 7.313 ms | 6.019 ms | 5.487 ms | 1.93x | 1.02x | 1.09x | 1.04x | 0.69x | 0.89x | 0.82x | 1.10x |
| `ip_cidr_match` | `optimized` | 250.55 us | 269.58 us | 279.21 us | 258.70 us | 320.84 us | 279.78 us | 381.60 us | 249.49 us | 297.02 us | 1.00x | 0.93x | 0.89x | 0.96x | 0.78x | 0.89x | 0.65x | 0.84x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.821 ms | 1.644 ms | 2.819 ms | 1.907 ms | 5.217 ms | 4.019 ms | 4.711 ms | 1.865 ms | 4.103 ms | 0.49x | 1.13x | 0.66x | 0.98x | 0.36x | 0.46x | 0.40x | 0.45x |
| `convex_hull` | `optimized` | 209.63 us | 209.55 us | 209.70 us | 210.16 us | 221.51 us | 212.45 us | 247.57 us | 123.59 us | 301.29 us | 0.59x | 0.59x | 0.59x | 0.59x | 0.56x | 0.58x | 0.50x | 0.41x |
| `aabb_broadphase` | `idiomatic` | 2.544 ms | 2.734 ms | 2.571 ms | 2.524 ms | 4.784 ms | 2.692 ms | 8.005 ms | 512.32 us | 505.14 us | 0.20x | 0.19x | 0.20x | 0.20x | 0.11x | 0.19x | 0.06x | 1.01x |
| `aabb_broadphase` | `optimized` | 29.17 us | 47.33 us | 29.42 us | 28.76 us | 59.43 us | 47.38 us | 70.58 us | 21.82 us | 51.33 us | 0.75x | 0.46x | 0.74x | 0.76x | 0.37x | 0.46x | 0.31x | 0.43x |
| `kdtree_nn` | `idiomatic` | 33.554 ms | 41.616 ms | 41.654 ms | 31.687 ms | 60.491 ms | 40.822 ms | 53.876 ms | 43.478 ms | 43.841 ms | 1.30x | 1.04x | 1.04x | 1.37x | 0.72x | 1.07x | 0.81x | 0.99x |
| `kdtree_nn` | `optimized` | 1.532 ms | 1.504 ms | 1.475 ms | 1.596 ms | 2.967 ms | 1.555 ms | 2.935 ms | 770.61 us | 2.045 ms | 0.50x | 0.51x | 0.52x | 0.48x | 0.26x | 0.50x | 0.26x | 0.38x |
| `triangle_raster` | `idiomatic` | 2.038 ms | 2.025 ms | 2.046 ms | 2.011 ms | 4.955 ms | 1.945 ms | 4.902 ms | 2.348 ms | 2.402 ms | 1.15x | 1.16x | 1.15x | 1.17x | 0.47x | 1.21x | 0.48x | 0.98x |
| `triangle_raster` | `optimized` | 495.00 us | 485.45 us | 542.56 us | 701.57 us | 1.423 ms | 537.34 us | 2.305 ms | 973.43 us | 2.370 ms | 1.97x | 2.01x | 1.79x | 1.39x | 0.68x | 1.81x | 0.42x | 0.41x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 3.025 ms | 3.037 ms | 3.036 ms | 3.036 ms | 1.651 ms | 3.019 ms | 2.154 ms | 1.534 ms | 2.257 ms | 0.51x | 0.50x | 0.51x | 0.51x | 0.93x | 0.51x | 0.71x | 0.68x |
| `bigint_mul` | `optimized` | 569.72 us | 573.37 us | 576.16 us | 556.58 us | 898.72 us | 889.14 us | 1.082 ms | 454.38 us | 465.41 us | 0.80x | 0.79x | 0.79x | 0.82x | 0.51x | 0.51x | 0.42x | 0.98x |
| `game_of_life` | `idiomatic` | 15.515 ms | 30.813 ms | 22.861 ms | 8.177 ms | 27.892 ms | 17.080 ms | 34.966 ms | 15.994 ms | 997.93 us | 1.03x | 0.52x | 0.70x | 1.96x | 0.57x | 0.94x | 0.46x | 16.03x |
| `game_of_life` | `optimized` | 265.00 us | 247.87 us | 260.94 us | 284.37 us | 309.12 us | 294.33 us | 517.31 us | 138.75 us | 143.97 us | 0.52x | 0.56x | 0.53x | 0.49x | 0.45x | 0.47x | 0.27x | 0.96x |
| `sparse_spmv` | `idiomatic` | 2.650 ms | 3.724 ms | 2.645 ms | 2.675 ms | 7.010 ms | 3.181 ms | 209.204 ms | 3.503 ms | 2.946 ms | 1.32x | 0.94x | 1.32x | 1.31x | 0.50x | 1.10x | 0.02x | 1.19x |
| `sparse_spmv` | `optimized` | 894.38 us | 830.08 us | 832.41 us | 934.88 us | 2.738 ms | 1.093 ms | 189.791 ms | 180.39 us | 1.253 ms | 0.20x | 0.22x | 0.22x | 0.19x | 0.07x | 0.17x | 0.00x | 0.14x |
| `bloom_filter` | `idiomatic` | 1.531 ms | 1.748 ms | 1.816 ms | 1.832 ms | 2.678 ms | 1.499 ms | 2.505 ms | 797.11 us | 806.61 us | 0.52x | 0.46x | 0.44x | 0.44x | 0.30x | 0.53x | 0.32x | 0.99x |
| `bloom_filter` | `optimized` | 595.83 us | 568.13 us | 557.54 us | 548.23 us | 799.97 us | 592.21 us | 1.165 ms | 795.55 us | 861.00 us | 1.34x | 1.40x | 1.43x | 1.45x | 0.99x | 1.34x | 0.68x | 0.92x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 950.00 us | 927.41 us | 950.30 us | 934.00 us | 1.463 ms | 980.06 us | 965.84 us | 990.75 us | 1.121 ms | 1.04x | 1.07x | 1.04x | 1.06x | 0.68x | 1.01x | 1.03x | 0.88x |
| `aho_corasick` | `optimized` | 271.00 us | 326.74 us | 304.93 us | 307.58 us | 560.53 us | 315.59 us | 308.41 us | 327.35 us | 309.16 us | 1.21x | 1.00x | 1.07x | 1.06x | 0.58x | 1.04x | 1.06x | 1.06x |
| `suffix_array` | `idiomatic` | 623.04 us | 750.93 us | 664.23 us | 824.06 us | 1.377 ms | 796.43 us | 1.513 ms | 913.40 us | 1.023 ms | 1.47x | 1.22x | 1.38x | 1.11x | 0.66x | 1.15x | 0.60x | 0.89x |
| `suffix_array` | `optimized` | 500.78 us | 517.07 us | 522.18 us | 500.61 us | 1.099 ms | 556.91 us | 1.036 ms | 656.68 us | 770.33 us | 1.31x | 1.27x | 1.26x | 1.31x | 0.60x | 1.18x | 0.63x | 0.85x |
| `regex_nfa` | `idiomatic` | 3.912 ms | 3.888 ms | 3.920 ms | 4.461 ms | 9.146 ms | 3.685 ms | 5.570 ms | 7.980 ms | 5.878 ms | 2.04x | 2.05x | 2.04x | 1.79x | 0.87x | 2.17x | 1.43x | 1.36x |
| `regex_nfa` | `optimized` | 615.25 us | 619.05 us | 615.58 us | 600.58 us | 743.39 us | 700.65 us | 803.86 us | 574.44 us | 614.39 us | 0.93x | 0.93x | 0.93x | 0.96x | 0.77x | 0.82x | 0.71x | 0.93x |
| `sat_dpll` | `idiomatic` | 6.720 ms | 6.423 ms | 6.596 ms | 6.585 ms | 10.947 ms | 7.747 ms | 9.605 ms | 7.666 ms | 7.589 ms | 1.14x | 1.19x | 1.16x | 1.16x | 0.70x | 0.99x | 0.80x | 1.01x |
| `sat_dpll` | `optimized` | 1.191 ms | 1.163 ms | 1.184 ms | 1.300 ms | 1.727 ms | 1.226 ms | 1.358 ms | 1.439 ms | 1.426 ms | 1.21x | 1.24x | 1.22x | 1.11x | 0.83x | 1.17x | 1.06x | 1.01x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 434.33 us | 513.05 us | 528.05 us | 668.14 us | 2.245 ms | 682.43 us | 80.774 ms | 750.27 us | 894.00 us | 1.73x | 1.46x | 1.42x | 1.12x | 0.33x | 1.10x | 0.01x | 0.84x |
| `bilateral_grid` | `optimized` | 446.37 us | 438.36 us | 447.90 us | 422.18 us | 1.995 ms | 491.11 us | 1.275 ms | 741.16 us | 841.82 us | 1.66x | 1.69x | 1.65x | 1.76x | 0.37x | 1.51x | 0.58x | 0.88x |
| `camera_pipe` | `idiomatic` | 1.164 ms | 1.312 ms | 1.582 ms | 1.813 ms | 6.892 ms | 1.558 ms | 6.609 ms | 2.822 ms | 2.543 ms | 2.42x | 2.15x | 1.78x | 1.56x | 0.41x | 1.81x | 0.43x | 1.11x |
| `camera_pipe` | `optimized` | 1.147 ms | 1.104 ms | 1.585 ms | 1.582 ms | 6.024 ms | 1.325 ms | 5.504 ms | 2.028 ms | 1.605 ms | 1.77x | 1.84x | 1.28x | 1.28x | 0.34x | 1.53x | 0.37x | 1.26x |
| `nl_means` | `idiomatic` | 1.283 ms | 1.762 ms | 1.848 ms | 1.840 ms | 4.261 ms | 1.776 ms | 277.013 ms | 1.594 ms | 1.434 ms | 1.24x | 0.90x | 0.86x | 0.87x | 0.37x | 0.90x | 0.01x | 1.11x |
| `nl_means` | `optimized` | 866.56 us | 856.40 us | 880.12 us | 892.12 us | 1.594 ms | 1.006 ms | 197.072 ms | 918.75 us | 926.67 us | 1.06x | 1.07x | 1.04x | 1.03x | 0.58x | 0.91x | 0.00x | 0.99x |
| `jacobi_2d` | `idiomatic` | 1.491 ms | 1.554 ms | 2.616 ms | 1.555 ms | 4.247 ms | 1.553 ms | 269.716 ms | 1.621 ms | 1.558 ms | 1.09x | 1.04x | 0.62x | 1.04x | 0.38x | 1.04x | 0.01x | 1.04x |
| `jacobi_2d` | `optimized` | 1.423 ms | 1.367 ms | 1.351 ms | 1.289 ms | 3.080 ms | 1.239 ms | 269.034 ms | 1.605 ms | 1.620 ms | 1.13x | 1.17x | 1.19x | 1.25x | 0.52x | 1.30x | 0.01x | 0.99x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 324.06 us | 328.19 us | 327.69 us | 359.11 us | 1.421 ms | 389.71 us | 1.608 ms | 643.77 us | 411.10 us | 1.99x | 1.96x | 1.96x | 1.79x | 0.45x | 1.65x | 0.40x | 1.57x |
| `blake3` | `optimized` | 155.14 us | 164.68 us | 114.77 us | 320.28 us | 924.17 us | 163.97 us | 863.51 us | 540.74 us | 409.14 us | 3.49x | 3.28x | 4.71x | 1.69x | 0.59x | 3.30x | 0.63x | 1.32x |
| `bedcov` | `idiomatic` | 5.479 ms | 5.736 ms | 5.676 ms | 5.550 ms | 6.353 ms | 5.722 ms | 8.850 ms | 6.673 ms | 9.554 ms | 1.22x | 1.16x | 1.18x | 1.20x | 1.05x | 1.17x | 0.75x | 0.70x |
| `bedcov` | `optimized` | 3.997 ms | 4.262 ms | 4.198 ms | 4.182 ms | 5.422 ms | 4.163 ms | 6.170 ms | 5.217 ms | 5.451 ms | 1.31x | 1.22x | 1.24x | 1.25x | 0.96x | 1.25x | 0.85x | 0.96x |
| `gorilla` | `idiomatic` | 1.002 ms | 1.036 ms | 1.079 ms | 1.023 ms | 2.626 ms | 1.057 ms | 4.596 ms | 1.655 ms | 1.517 ms | 1.65x | 1.60x | 1.54x | 1.62x | 0.63x | 1.57x | 0.36x | 1.09x |
| `gorilla` | `optimized` | 819.69 us | 829.64 us | 802.06 us | 864.93 us | 1.863 ms | 836.99 us | 3.007 ms | 1.069 ms | 1.087 ms | 1.30x | 1.29x | 1.33x | 1.24x | 0.57x | 1.28x | 0.36x | 0.98x |
| `fannkuch_redux` | `idiomatic` | 1.565 ms | 1.320 ms | 1.474 ms | 1.278 ms | 2.085 ms | 1.039 ms | 1.592 ms | 1.438 ms | 1.510 ms | 0.92x | 1.09x | 0.98x | 1.12x | 0.69x | 1.38x | 0.90x | 0.95x |
| `fannkuch_redux` | `optimized` | 913.81 us | 898.05 us | 892.81 us | 839.88 us | 1.050 ms | 872.95 us | 1.076 ms | 1.110 ms | 985.07 us | 1.21x | 1.24x | 1.24x | 1.32x | 1.06x | 1.27x | 1.03x | 1.13x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 1.030 ms | 1.384 ms | 1.002 ms | 1.240 ms | 5.660 ms | 1.326 ms | 4.536 ms | 1.947 ms | 1.481 ms | 1.89x | 1.41x | 1.94x | 1.57x | 0.34x | 1.47x | 0.43x | 1.31x |
| `richards` | `optimized` | 914.12 us | 923.58 us | 864.59 us | 1.016 ms | 1.453 ms | 920.97 us | 1.333 ms | 1.512 ms | 1.285 ms | 1.65x | 1.64x | 1.75x | 1.49x | 1.04x | 1.64x | 1.13x | 1.18x |
| `havlak` | `idiomatic` | 888.25 us | 1.049 ms | 1.009 ms | 432.15 us | 1.596 ms | 1.214 ms | 1.369 ms | 836.69 us | 1.284 ms | 0.94x | 0.80x | 0.83x | 1.94x | 0.52x | 0.69x | 0.61x | 0.65x |
| `havlak` | `optimized` | 381.89 us | 367.27 us | 384.94 us | 457.94 us | 1.335 ms | 457.14 us | 686.47 us | 672.19 us | 603.74 us | 1.76x | 1.83x | 1.75x | 1.47x | 0.50x | 1.47x | 0.98x | 1.11x |
| `conjugate_gradient` | `idiomatic` | 2.769 ms | 3.456 ms | 2.836 ms | 3.075 ms | 6.074 ms | 3.112 ms | 160.397 ms | 2.926 ms | 2.896 ms | 1.06x | 0.85x | 1.03x | 0.95x | 0.48x | 0.94x | 0.02x | 1.01x |
| `conjugate_gradient` | `optimized` | 2.359 ms | 2.284 ms | 2.494 ms | 2.953 ms | 4.806 ms | 2.941 ms | 167.727 ms | 2.666 ms | 2.623 ms | 1.13x | 1.17x | 1.07x | 0.90x | 0.55x | 0.91x | 0.02x | 1.02x |
| `factor_rho` | `idiomatic` | 3.615 ms | 3.694 ms | 3.670 ms | 4.297 ms | 3.972 ms | 3.686 ms | 4.217 ms | 3.867 ms | 3.951 ms | 1.07x | 1.05x | 1.05x | 0.90x | 0.97x | 1.05x | 0.92x | 0.98x |
| `factor_rho` | `optimized` | 1.549 ms | 1.536 ms | 1.521 ms | 1.913 ms | 1.994 ms | 1.548 ms | 2.448 ms | 1.856 ms | 1.888 ms | 1.20x | 1.21x | 1.22x | 0.97x | 0.93x | 1.20x | 0.76x | 0.98x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc).
