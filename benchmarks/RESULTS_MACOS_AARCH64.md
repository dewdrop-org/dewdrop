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
| Clang C | 131 | 1.0526× | 41 |
| Rust | 131 | 1.0203× | 45 |
| Zig | 131 | 0.9978× | 47 |
| Upstream Goose | 129 | 1.0065× | 49 |
| Faun | 131 | 0.5302× | 116 |
| Blood | 131 | 1.0014× | 52 |
| UltraLang | 131 | 0.2415× | 116 |
| Dewdrop C (`dew cc`) | 131 | 0.8616× | 86 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.03x | 1.05x | 1.04x | 1.99x | 1.05x | 4.36x | 1.05x | 1.22x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.04x | 1.10x | 0.96x | 2.02x | 1.01x | 4.13x | 1.00x | 1.03x |
| Best-Case Optimized | 64 | 1.00x | 1.02x | 1.01x | 1.14x | 1.95x | 1.09x | 4.61x | 1.11x | 1.47x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 0.93x | 0.93x | 1.04x | 1.44x | 0.98x | 229.64x | 1.21x | 1.61x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.06x | 0.95x | 1.02x | 1.91x | 1.03x | 5.66x | 1.11x | 1.10x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 0.95x | 1.10x | 1.62x | 1.08x | 1.53x | 1.28x | 1.23x |
| Sorting & Substring Search | 8 | 1.00x | 0.68x | 1.04x | 1.03x | 2.07x | 0.84x | 2.18x | 0.87x | 1.78x |
| Graph Algorithms | 6 | 1.00x | 0.86x | 0.98x | 0.92x | 2.03x | 1.09x | 1.79x | 0.92x | 1.40x |
| Standard Library & Data Structures | 9 | 1.00x | 1.17x | 1.37x | 1.04x | 1.85x | 0.92x | 1.56x | 0.79x | 1.25x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.33x | 1.02x | 3.33x | 1.07x | 12.92x | 1.08x | 1.34x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.29x | 0.98x | 1.05x | 1.69x | 1.16x | 1.76x | 1.21x | 1.35x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.98x | 1.00x | 1.07x | 2.10x | 1.06x | 1.98x | 0.94x | 0.90x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.20x | 1.17x | 1.04x | 2.01x | 1.05x | 1.81x | 0.89x | 0.86x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 0.97x | 0.99x | 0.95x | 1.85x | 1.09x | 2.11x | 0.71x | 1.23x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.13x | 1.06x | 0.96x | 1.59x | 1.14x | 4.90x | 0.67x | 0.63x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.04x | 1.01x | 1.06x | 1.77x | 1.08x | 1.42x | 1.25x | 1.26x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.07x | 1.24x | 1.20x | 3.58x | 1.18x | 47.08x | 1.46x | 1.41x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.00x | 0.97x | 1.09x | 2.10x | 0.99x | 2.47x | 1.51x | 1.42x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.10x | 1.02x | 1.06x | 2.08x | 1.15x | 4.40x | 1.34x | 1.27x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 452 ms / 66.6 KiB | 2957 ms / 466.6 KiB | 692 ms / 85.7 KiB | 466 ms / 74.9 KiB | 312 ms / 80.7 KiB | 719 ms / 197.6 KiB | 15 ms / 114.2 KiB | 650 ms / 450.9 KiB | 426 ms / 567.5 KiB |
| `02_int_crypto` | 457 ms / 66.6 KiB | 2356 ms / 451.3 KiB | 623 ms / 86.7 KiB | 550 ms / 74.5 KiB | 328 ms / 96.8 KiB | 473 ms / 197.6 KiB | 16 ms / 114.0 KiB | 372 ms / 434.6 KiB | 432 ms / 567.4 KiB |
| `03_parsing_codecs` | 396 ms / 67.5 KiB | 2392 ms / 452.0 KiB | 1556 ms / 119.9 KiB | 538 ms / 91.5 KiB | 282 ms / 96.8 KiB | 496 ms / 213.7 KiB | 8 ms / 65.5 KiB | 388 ms / 467.2 KiB | 427 ms / 567.8 KiB |
| `04_sorting_search` | 337 ms / 51.2 KiB | 2290 ms / 453.4 KiB | 905 ms / 87.8 KiB | 494 ms / 75.6 KiB | 170 ms / 80.7 KiB | 578 ms / 246.2 KiB | 6 ms / 65.8 KiB | 457 ms / 565.2 KiB | 420 ms / 567.7 KiB |
| `05_graphs` | 19 ms / 51.0 KiB | 2153 ms / 435.6 KiB | 720 ms / 118.8 KiB | 552 ms / 74.5 KiB | 161 ms / 80.7 KiB | 519 ms / 213.7 KiB | 5 ms / 49.3 KiB | 404 ms / 499.8 KiB | 436 ms / 567.4 KiB |
| `06_stdlib_collections` | 467 ms / 67.6 KiB | 2599 ms / 470.8 KiB | 914 ms / 88.8 KiB | 547 ms / 91.3 KiB | 259 ms / 129.1 KiB | 526 ms / 229.3 KiB | 7 ms / 65.7 KiB | 402 ms / 483.8 KiB | 426 ms / 567.9 KiB |
| `07_numerical_linalg` | 407 ms / 51.0 KiB | 2242 ms / 434.2 KiB | 533 ms / 86.6 KiB | 569 ms / 74.2 KiB | 197 ms / 64.6 KiB | 469 ms / 197.5 KiB | 12 ms / 81.7 KiB | 366 ms / 434.6 KiB | 413 ms / 567.5 KiB |
| `08_codecs_hashing` | 325 ms / 50.4 KiB | 2188 ms / 434.8 KiB | 492 ms / 69.5 KiB | 523 ms / 74.4 KiB | 163 ms / 64.6 KiB | 467 ms / 197.5 KiB | 6 ms / 49.3 KiB | 379 ms / 434.7 KiB | 428 ms / 567.5 KiB |
| `09_dp_search` | 345 ms / 51.3 KiB | 2180 ms / 434.3 KiB | 588 ms / 86.8 KiB | 604 ms / 74.2 KiB | 214 ms / 80.7 KiB | 467 ms / 197.6 KiB | 5 ms / 49.4 KiB | 373 ms / 434.7 KiB | 424 ms / 567.6 KiB |
| `10_text_encoding` | 19 ms / 52.0 KiB | 2342 ms / 450.9 KiB | 659 ms / 90.0 KiB | 1050 ms / 91.4 KiB | 221 ms / 80.7 KiB | 479 ms / 213.7 KiB | 8 ms / 65.7 KiB | 392 ms / 467.1 KiB | 420 ms / 568.5 KiB |
| `11_geometry_spatial` | 374 ms / 51.9 KiB | 2293 ms / 451.8 KiB | 8023 ms / 404.2 KiB | 690 ms / 91.2 KiB | 212 ms / 80.7 KiB | 476 ms / 213.7 KiB | 7 ms / 65.7 KiB | 409 ms / 532.2 KiB | 415 ms / 568.4 KiB |
| `12_math_sim` | 379 ms / 67.6 KiB | 2309 ms / 450.3 KiB | 658 ms / 87.0 KiB | 433 ms / 74.5 KiB | 203 ms / 80.7 KiB | 474 ms / 197.5 KiB | 15 ms / 97.9 KiB | 378 ms / 450.7 KiB | 456 ms / 567.9 KiB |
| `13_automata_sat` | 17 ms / 67.8 KiB | 2314 ms / 450.9 KiB | 603 ms / 87.9 KiB | 866 ms / 90.6 KiB | 346 ms / 129.1 KiB | 490 ms / 213.8 KiB | 7 ms / 65.6 KiB | 411 ms / 467.0 KiB | 454 ms / 568.1 KiB |
| `14_image_halide` | 663 ms / 67.8 KiB | 2533 ms / 451.2 KiB | 685 ms / 87.1 KiB | 850 ms / 91.3 KiB | 410 ms / 129.1 KiB | 498 ms / 229.8 KiB | 16 ms / 114.5 KiB | 402 ms / 499.2 KiB | 432 ms / 584.6 KiB |
| `15_crypto_combinatorics` | 495 ms / 67.3 KiB | 2345 ms / 451.3 KiB | 1034 ms / 103.6 KiB | 887 ms / 90.7 KiB | 396 ms / 129.1 KiB | 487 ms / 213.8 KiB | 16 ms / 114.2 KiB | 403 ms / 482.9 KiB | 436 ms / 567.9 KiB |
| `16_runtime_dispatch` | 504 ms / 68.4 KiB | 2561 ms / 453.6 KiB | 857 ms / 103.6 KiB | 1387 ms / 107.5 KiB | 353 ms / 129.1 KiB | 498 ms / 213.8 KiB | 19 ms / 130.8 KiB | 415 ms / 547.6 KiB | 432 ms / 585.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 2.574 ms | 1.493 ms | 2.116 ms | 2.506 ms | 2.784 ms | 1.379 ms | 911.544 ms | 2.555 ms | 2.585 ms | 0.99x | 1.71x | 1.21x | 1.02x | 0.92x | 1.85x | 0.00x | 0.99x |
| `nbody` | `optimized` | 1.193 ms | 1.228 ms | 1.274 ms | 1.228 ms | 1.350 ms | 1.198 ms | 889.559 ms | 2.229 ms | 2.582 ms | 1.87x | 1.82x | 1.75x | 1.81x | 1.65x | 1.86x | 0.00x | 0.86x |
| `mandelbrot` | `idiomatic` | 12.967 ms | 13.778 ms | 13.791 ms | 13.780 ms | 15.757 ms | 13.751 ms | 604.277 ms | 6.822 ms | 6.830 ms | 0.53x | 0.50x | 0.49x | 0.50x | 0.43x | 0.50x | 0.01x | 1.00x |
| `mandelbrot` | `optimized` | 512.89 us | 545.66 us | 548.69 us | 582.46 us | 831.44 us | 569.82 us | 63.417 ms | 769.50 us | 1.120 ms | 1.50x | 1.41x | 1.40x | 1.32x | 0.93x | 1.35x | 0.01x | 0.69x |
| `matmul` | `idiomatic` | 1.558 ms | 1.248 ms | 1.253 ms | 1.151 ms | 2.089 ms | 1.925 ms | 59.563 ms | 784.37 us | 785.00 us | 0.50x | 0.63x | 0.63x | 0.68x | 0.38x | 0.41x | 0.01x | 1.00x |
| `matmul` | `optimized` | 100.33 us | 98.89 us | 103.83 us | 175.73 us | 354.93 us | 143.64 us | 53.385 ms | 331.30 us | 785.11 us | 3.30x | 3.35x | 3.19x | 1.89x | 0.93x | 2.31x | 0.01x | 0.42x |
| `spectral_norm` | `idiomatic` | 7.217 ms | 5.486 ms | 5.423 ms | 5.529 ms | 5.762 ms | 5.447 ms | 1.346 s | 7.402 ms | 7.635 ms | 1.03x | 1.35x | 1.36x | 1.34x | 1.28x | 1.36x | 0.01x | 0.97x |
| `spectral_norm` | `optimized` | 1.308 ms | 1.291 ms | 1.303 ms | 1.345 ms | 2.953 ms | 1.305 ms | 1.246 s | 2.445 ms | 7.635 ms | 1.87x | 1.89x | 1.88x | 1.82x | 0.83x | 1.87x | 0.00x | 0.32x |
| `raytrace_spheres` | `idiomatic` | 483.17 us | 564.90 us | 565.60 us | 629.41 us | 688.33 us | 603.68 us | 130.449 ms | 458.10 us | 499.10 us | 0.95x | 0.81x | 0.81x | 0.73x | 0.67x | 0.76x | 0.00x | 0.92x |
| `raytrace_spheres` | `optimized` | 272.29 us | 275.80 us | 185.94 us | 248.02 us | 360.86 us | 205.87 us | 74.784 ms | 398.58 us | 504.38 us | 1.46x | 1.45x | 2.14x | 1.61x | 1.10x | 1.94x | 0.01x | 0.79x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 1.034 ms | 1.179 ms | 1.254 ms | 826.09 us | 2.279 ms | 1.748 ms | 2.013 ms | 753.20 us | 752.64 us | 0.73x | 0.64x | 0.60x | 0.91x | 0.33x | 0.43x | 0.37x | 1.00x |
| `sieve` | `optimized` | 314.57 us | 312.85 us | 315.44 us | 469.80 us | 837.98 us | 352.27 us | 761.35 us | 234.22 us | 166.15 us | 0.74x | 0.75x | 0.74x | 0.50x | 0.28x | 0.66x | 0.31x | 1.41x |
| `sha256` | `idiomatic` | 1.193 ms | 1.217 ms | 1.176 ms | 1.248 ms | 1.657 ms | 1.250 ms | 2.185 ms | 1.074 ms | 1.188 ms | 0.90x | 0.88x | 0.91x | 0.86x | 0.65x | 0.86x | 0.49x | 0.90x |
| `sha256` | `optimized` | 733.90 us | 1.262 ms | 765.63 us | 764.37 us | 1.191 ms | 731.99 us | 1.318 ms | 1.022 ms | 940.73 us | 1.39x | 0.81x | 1.34x | 1.34x | 0.86x | 1.40x | 0.78x | 1.09x |
| `chacha20` | `idiomatic` | 1.592 ms | 1.591 ms | 1.592 ms | 1.591 ms | 3.350 ms | 1.594 ms | 6.998 ms | 2.018 ms | 1.861 ms | 1.27x | 1.27x | 1.27x | 1.27x | 0.60x | 1.27x | 0.29x | 1.08x |
| `chacha20` | `optimized` | 764.53 us | 835.01 us | 504.11 us | 620.39 us | 2.178 ms | 504.37 us | 3.368 ms | 1.813 ms | 1.893 ms | 2.37x | 2.17x | 3.60x | 2.92x | 0.83x | 3.59x | 0.54x | 0.96x |
| `fft` | `idiomatic` | 136.26 us | 147.66 us | 144.51 us | 146.72 us | 252.08 us | 152.22 us | 9.368 ms | 165.13 us | 166.12 us | 1.21x | 1.12x | 1.14x | 1.13x | 0.66x | 1.08x | 0.02x | 0.99x |
| `fft` | `optimized` | 76.52 us | 52.84 us | 58.13 us | 80.76 us | 94.27 us | 65.62 us | 3.905 ms | 72.00 us | 96.10 us | 0.94x | 1.36x | 1.24x | 0.89x | 0.76x | 1.10x | 0.02x | 0.75x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 149.22 us | 87.33 us | 83.97 us | 201.12 us | 180.65 us | 110.69 us | 205.43 us | 161.94 us | 173.27 us | 1.09x | 1.85x | 1.93x | 0.81x | 0.90x | 1.46x | 0.79x | 0.93x |
| `json_parse` | `optimized` | 77.97 us | 76.94 us | 72.08 us | 67.62 us | 148.49 us | 72.16 us | 174.96 us | 141.30 us | 173.14 us | 1.81x | 1.84x | 1.96x | 2.09x | 0.95x | 1.96x | 0.81x | 0.82x |
| `csv_parse` | `idiomatic` | 457.06 us | 628.57 us | 505.32 us | 593.79 us | 976.12 us | 880.06 us | 876.63 us | 730.95 us | 519.93 us | 1.60x | 1.16x | 1.45x | 1.23x | 0.75x | 0.83x | 0.83x | 1.41x |
| `csv_parse` | `optimized` | 425.88 us | 428.99 us | 439.45 us | 472.35 us | 582.38 us | 415.99 us | 701.64 us | 632.35 us | 519.86 us | 1.48x | 1.47x | 1.44x | 1.34x | 1.09x | 1.52x | 0.90x | 1.22x |
| `base64` | `idiomatic` | 268.48 us | 329.25 us | 279.89 us | 305.81 us | 431.71 us | 353.69 us | 427.45 us | 311.14 us | 317.52 us | 1.16x | 0.94x | 1.11x | 1.02x | 0.72x | 0.88x | 0.73x | 0.98x |
| `base64` | `optimized` | 237.85 us | 242.11 us | 247.53 us | 247.66 us | 302.32 us | 249.97 us | 286.43 us | 241.93 us | 271.00 us | 1.02x | 1.00x | 0.98x | 0.98x | 0.80x | 0.97x | 0.84x | 0.89x |
| `lz_compress` | `idiomatic` | 301.93 us | 343.33 us | 307.09 us | 346.20 us | 537.69 us | 384.88 us | 464.15 us | 366.28 us | 370.66 us | 1.21x | 1.07x | 1.19x | 1.06x | 0.68x | 0.95x | 0.79x | 0.99x |
| `lz_compress` | `optimized` | 243.52 us | 257.84 us | 245.79 us | 302.04 us | 442.43 us | 256.90 us | 273.02 us | 311.48 us | 267.81 us | 1.28x | 1.21x | 1.27x | 1.03x | 0.70x | 1.21x | 1.14x | 1.16x |
| `expr_eval` | `idiomatic` | 496.72 us | 462.33 us | 445.44 us | 405.61 us | 822.31 us | 414.07 us | 700.39 us | 574.76 us | 485.87 us | 1.16x | 1.24x | 1.29x | 1.42x | 0.70x | 1.39x | 0.82x | 1.18x |
| `expr_eval` | `optimized` | 375.69 us | 408.51 us | 379.62 us | 414.94 us | 641.28 us | 420.95 us | 586.99 us | 458.19 us | 486.57 us | 1.22x | 1.12x | 1.21x | 1.10x | 0.71x | 1.09x | 0.78x | 0.94x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 4.439 ms | 1.011 ms | 2.739 ms | 1.430 ms | 5.506 ms | 844.90 us | 5.445 ms | 1.161 ms | 4.721 ms | 0.26x | 1.15x | 0.42x | 0.81x | 0.21x | 1.37x | 0.21x | 0.25x |
| `sort_u64` | `optimized` | 562.68 us | 507.92 us | 564.09 us | 547.00 us | 883.24 us | 587.53 us | 818.90 us | 1.111 ms | 702.85 us | 1.97x | 2.19x | 1.97x | 2.03x | 1.26x | 1.89x | 1.36x | 1.58x |
| `sort_u32` | `idiomatic` | 4.393 ms | 966.11 us | 2.559 ms | 1.399 ms | 5.338 ms | 525.64 us | 5.409 ms | 1.003 ms | 4.728 ms | 0.23x | 1.04x | 0.39x | 0.72x | 0.19x | 1.91x | 0.19x | 0.21x |
| `sort_u32` | `optimized` | 368.25 us | 306.96 us | 368.03 us | 334.83 us | 526.95 us | 333.43 us | 499.71 us | 765.53 us | 392.53 us | 2.08x | 2.49x | 2.08x | 2.29x | 1.45x | 2.30x | 1.53x | 1.95x |
| `binary_search` | `idiomatic` | 7.849 ms | 7.857 ms | 7.912 ms | 7.812 ms | 12.928 ms | 7.753 ms | 8.250 ms | 8.295 ms | 9.040 ms | 1.06x | 1.06x | 1.05x | 1.06x | 0.64x | 1.07x | 1.01x | 0.92x |
| `binary_search` | `optimized` | 1.598 ms | 1.591 ms | 1.574 ms | 1.471 ms | 9.368 ms | 2.282 ms | 8.386 ms | 869.69 us | 1.626 ms | 0.54x | 0.55x | 0.55x | 0.59x | 0.09x | 0.38x | 0.10x | 0.53x |
| `string_search` | `idiomatic` | 3.305 ms | 4.449 ms | 4.877 ms | 3.551 ms | 7.480 ms | 4.431 ms | 6.758 ms | 2.483 ms | 9.178 ms | 0.75x | 0.56x | 0.51x | 0.70x | 0.33x | 0.56x | 0.37x | 0.27x |
| `string_search` | `optimized` | 445.97 us | 409.88 us | 1.196 ms | 6.350 ms | 2.041 ms | 2.632 ms | 6.865 ms | 1.380 ms | 9.176 ms | 3.09x | 3.37x | 1.15x | 0.22x | 0.68x | 0.52x | 0.20x | 0.15x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 623.36 us | 774.46 us | 642.86 us | 740.08 us | 1.172 ms | 677.00 us | 1.259 ms | 801.83 us | 1.030 ms | 1.29x | 1.04x | 1.25x | 1.08x | 0.68x | 1.18x | 0.64x | 0.78x |
| `dijkstra` | `optimized` | 421.87 us | 423.53 us | 414.97 us | 444.29 us | 1.038 ms | 474.03 us | 1.031 ms | 250.25 us | 663.90 us | 0.59x | 0.59x | 0.60x | 0.56x | 0.24x | 0.53x | 0.24x | 0.38x |
| `kruskal_mst` | `idiomatic` | 2.658 ms | 740.31 us | 1.783 ms | 994.86 us | 4.381 ms | 2.384 ms | 3.291 ms | 955.07 us | 2.915 ms | 0.36x | 1.29x | 0.54x | 0.96x | 0.22x | 0.40x | 0.29x | 0.33x |
| `kruskal_mst` | `optimized` | 245.80 us | 224.89 us | 250.78 us | 262.53 us | 602.08 us | 285.39 us | 383.55 us | 318.58 us | 328.33 us | 1.30x | 1.42x | 1.27x | 1.21x | 0.53x | 1.12x | 0.83x | 0.97x |
| `graph_scc_bfs` | `idiomatic` | 414.30 us | 487.19 us | 462.61 us | 452.46 us | 864.42 us | 477.69 us | 797.21 us | 600.86 us | 615.50 us | 1.45x | 1.23x | 1.30x | 1.33x | 0.70x | 1.26x | 0.75x | 0.98x |
| `graph_scc_bfs` | `optimized` | 321.34 us | 340.64 us | 359.54 us | 364.47 us | 579.02 us | 374.03 us | 578.20 us | 390.59 us | 424.74 us | 1.22x | 1.15x | 1.09x | 1.07x | 0.67x | 1.04x | 0.68x | 0.92x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.192 ms | 1.611 ms | 4.636 ms | 2.573 ms | 4.115 ms | 959.66 us | 3.210 ms | 3.229 ms | 3.526 ms | 1.47x | 2.00x | 0.70x | 1.25x | 0.78x | 3.37x | 1.01x | 0.92x |
| `hashmap_u64` | `optimized` | 1.187 ms | 1.132 ms | 1.201 ms | 1.131 ms | 1.991 ms | 1.279 ms | 1.444 ms | 2.564 ms | 1.330 ms | 2.16x | 2.26x | 2.13x | 2.27x | 1.29x | 2.00x | 1.78x | 1.93x |
| `hashmap_str` | `idiomatic` | 420.06 us | 2.202 ms | 420.94 us | 300.56 us | 2.001 ms | 478.39 us | 1.203 ms | 743.00 us | 781.28 us | 1.77x | 0.34x | 1.77x | 2.47x | 0.37x | 1.55x | 0.62x | 0.95x |
| `hashmap_str` | `optimized` | 193.85 us | 174.26 us | 180.60 us | 195.94 us | 355.69 us | 182.60 us | 256.27 us | 175.95 us | 212.33 us | 0.91x | 1.01x | 0.97x | 0.90x | 0.49x | 0.96x | 0.69x | 0.83x |
| `btree_ordered` | `stdlib` | 4.231 ms | 4.442 ms | 4.591 ms | 4.512 ms | 8.548 ms | 3.725 ms | 5.782 ms | 5.665 ms | 6.048 ms | 1.34x | 1.28x | 1.23x | 1.26x | 0.66x | 1.52x | 0.98x | 0.94x |
| `bitset_ops` | `idiomatic` | 2.098 ms | 1.600 ms | 3.085 ms | 2.123 ms | 4.177 ms | 1.614 ms | 4.066 ms | 1.093 ms | 1.089 ms | 0.52x | 0.68x | 0.35x | 0.52x | 0.26x | 0.68x | 0.27x | 1.00x |
| `bitset_ops` | `optimized` | 669.70 us | 658.67 us | 633.83 us | 646.76 us | 645.97 us | 561.75 us | 726.97 us | 6.69 us | 760.42 us | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 525.46 us | 813.11 us | 2.908 ms | 888.40 us | 988.34 us | 838.18 us | 1.252 ms | 1.080 ms | 920.87 us | 2.06x | 1.33x | 0.37x | 1.22x | 1.09x | 1.29x | 0.86x | 1.17x |
| `fenwick_tree` | `stdlib` | 2.406 ms | 2.427 ms | 2.442 ms | 2.461 ms | 3.069 ms | 2.416 ms | 2.830 ms | 3.968 ms | 3.417 ms | 1.65x | 1.64x | 1.62x | 1.61x | 1.29x | 1.64x | 1.40x | 1.16x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 137.94 us | 483.33 us | 305.55 us | 141.40 us | 1.765 ms | 140.18 us | 31.584 ms | 211.16 us | 216.13 us | 1.53x | 0.44x | 0.69x | 1.49x | 0.12x | 1.51x | 0.01x | 0.98x |
| `lu_solve` | `optimized` | 129.29 us | 123.19 us | 129.66 us | 133.76 us | 233.90 us | 120.85 us | 29.558 ms | 245.88 us | 179.78 us | 1.90x | 2.00x | 1.90x | 1.84x | 1.05x | 2.03x | 0.01x | 1.37x |
| `conv2d_blur` | `idiomatic` | 269.27 us | 261.64 us | 787.82 us | 279.12 us | 1.915 ms | 273.65 us | 1.803 ms | 277.50 us | 281.39 us | 1.03x | 1.06x | 0.35x | 0.99x | 0.14x | 1.01x | 0.15x | 0.99x |
| `conv2d_blur` | `optimized` | 196.72 us | 195.87 us | 192.25 us | 181.79 us | 278.03 us | 247.64 us | 1.274 ms | 207.04 us | 234.34 us | 1.05x | 1.06x | 1.08x | 1.14x | 0.74x | 0.84x | 0.16x | 0.88x |
| `prefix_hist` | `idiomatic` | 481.00 us | 244.31 us | 611.26 us | 503.95 us | 879.43 us | 320.12 us | 413.88 us | 172.00 us | 404.56 us | 0.36x | 0.70x | 0.28x | 0.34x | 0.20x | 0.54x | 0.42x | 0.43x |
| `prefix_hist` | `optimized` | 121.84 us | 115.79 us | 150.42 us | 131.26 us | 851.99 us | 151.98 us | 206.91 us | 117.55 us | 136.38 us | 0.96x | 1.02x | 0.78x | 0.90x | 0.14x | 0.77x | 0.57x | 0.86x |
| `monte_carlo_pi` | `idiomatic` | 4.272 ms | 4.340 ms | 4.342 ms | 4.343 ms | 12.126 ms | 4.343 ms | 196.805 ms | 4.473 ms | 4.726 ms | 1.05x | 1.03x | 1.03x | 1.03x | 0.37x | 1.03x | 0.02x | 0.95x |
| `monte_carlo_pi` | `optimized` | 1.299 ms | 2.287 ms | 1.290 ms | — | 2.299 ms | 2.233 ms | 6.611 ms | 2.124 ms | 4.727 ms | 1.64x | 0.93x | 1.65x | — | 0.92x | 0.95x | 0.32x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.621 ms | 2.621 ms | 2.621 ms | 2.620 ms | 2.622 ms | 2.622 ms | 2.653 ms | 2.510 ms | 2.316 ms | 0.96x | 0.96x | 0.96x | 0.96x | 0.96x | 0.96x | 0.95x | 1.08x |
| `crc32` | `optimized` | 321.59 us | 604.86 us | 322.17 us | 331.52 us | 402.09 us | 289.68 us | 482.66 us | 341.19 us | 485.07 us | 1.06x | 0.56x | 1.06x | 1.03x | 0.85x | 1.18x | 0.71x | 0.70x |
| `xxhash64` | `idiomatic` | 71.75 us | 340.34 us | 71.75 us | 71.84 us | 378.71 us | 301.38 us | 375.25 us | 71.80 us | 71.79 us | 1.00x | 0.21x | 1.00x | 1.00x | 0.19x | 0.24x | 0.19x | 1.00x |
| `xxhash64` | `optimized` | 71.69 us | 71.65 us | 71.74 us | 71.89 us | 63.69 us | 71.82 us | 118.34 us | 71.85 us | 73.74 us | 1.00x | 1.00x | 1.00x | 1.00x | 1.13x | 1.00x | 0.61x | 0.97x |
| `varint_codec` | `idiomatic` | 1.274 ms | 1.312 ms | 1.270 ms | 1.367 ms | 1.882 ms | 1.480 ms | 1.422 ms | 1.609 ms | 1.454 ms | 1.26x | 1.23x | 1.27x | 1.18x | 0.86x | 1.09x | 1.13x | 1.11x |
| `varint_codec` | `optimized` | 935.40 us | 912.73 us | 997.57 us | 1.101 ms | 1.682 ms | 953.12 us | 1.359 ms | 1.192 ms | 1.306 ms | 1.27x | 1.31x | 1.20x | 1.08x | 0.71x | 1.25x | 0.88x | 0.91x |
| `utf8_count` | `idiomatic` | 219.07 us | 211.46 us | 216.00 us | 215.71 us | 384.89 us | 266.67 us | 343.73 us | 308.36 us | 281.08 us | 1.41x | 1.46x | 1.43x | 1.43x | 0.80x | 1.16x | 0.90x | 1.10x |
| `utf8_count` | `optimized` | 72.01 us | 65.82 us | 57.93 us | 80.34 us | 177.53 us | 44.70 us | 199.10 us | 147.39 us | 280.87 us | 2.05x | 2.24x | 2.54x | 1.83x | 0.83x | 3.30x | 0.74x | 0.52x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 370.62 us | 435.83 us | 374.40 us | 196.74 us | 972.70 us | 433.73 us | 499.63 us | 60.98 us | 58.54 us | 0.16x | 0.14x | 0.16x | 0.31x | 0.06x | 0.14x | 0.12x | 1.04x |
| `knapsack_dp` | `optimized` | 64.11 us | 53.79 us | 63.97 us | 178.42 us | 640.68 us | 82.09 us | 350.10 us | 178.59 us | 50.43 us | 2.79x | 3.32x | 2.79x | 1.00x | 0.28x | 2.18x | 0.51x | 3.54x |
| `edit_distance` | `idiomatic` | 363.62 us | 362.43 us | 363.23 us | 362.90 us | 1.016 ms | 382.45 us | 1.138 ms | 373.36 us | 385.84 us | 1.03x | 1.03x | 1.03x | 1.03x | 0.37x | 0.98x | 0.33x | 0.97x |
| `edit_distance` | `optimized` | 18.65 us | 19.25 us | 19.08 us | 19.05 us | 20.98 us | 18.62 us | 21.65 us | 17.32 us | 17.35 us | 0.93x | 0.90x | 0.91x | 0.91x | 0.83x | 0.93x | 0.80x | 1.00x |
| `nqueens_bt` | `idiomatic` | 33.500 ms | 33.777 ms | 33.863 ms | 33.610 ms | 48.038 ms | 33.770 ms | 44.084 ms | 43.801 ms | 41.101 ms | 1.31x | 1.30x | 1.29x | 1.30x | 0.91x | 1.30x | 0.99x | 1.07x |
| `nqueens_bt` | `optimized` | 2.119 ms | 2.165 ms | 2.163 ms | — | 2.234 ms | 2.210 ms | 2.642 ms | 2.406 ms | 2.772 ms | 1.14x | 1.11x | 1.11x | — | 1.08x | 1.09x | 0.91x | 0.87x |
| `astar_grid` | `idiomatic` | 1.492 ms | 1.202 ms | 1.488 ms | 1.539 ms | 2.066 ms | 1.378 ms | 3.397 ms | 2.043 ms | 2.314 ms | 1.37x | 1.70x | 1.37x | 1.33x | 0.99x | 1.48x | 0.60x | 0.88x |
| `astar_grid` | `optimized` | 952.43 us | 932.53 us | 928.80 us | 996.43 us | 2.082 ms | 1.008 ms | 2.221 ms | 652.27 us | 1.355 ms | 0.68x | 0.70x | 0.70x | 0.65x | 0.31x | 0.65x | 0.29x | 0.48x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.021 ms | 3.131 ms | 2.863 ms | 3.086 ms | 4.147 ms | 2.849 ms | 3.567 ms | 3.409 ms | 3.285 ms | 1.13x | 1.09x | 1.19x | 1.10x | 0.82x | 1.20x | 0.96x | 1.04x |
| `huffman_codec` | `optimized` | 577.88 us | 569.41 us | 599.04 us | 583.36 us | 741.48 us | 581.90 us | 842.70 us | 521.48 us | 617.22 us | 0.90x | 0.92x | 0.87x | 0.89x | 0.70x | 0.90x | 0.62x | 0.84x |
| `hex_codec` | `idiomatic` | 1.300 ms | 1.747 ms | 1.638 ms | 458.00 us | 5.197 ms | 462.01 us | 4.592 ms | 2.135 ms | 211.92 us | 1.64x | 1.22x | 1.30x | 4.66x | 0.41x | 4.62x | 0.47x | 10.08x |
| `hex_codec` | `optimized` | 336.45 us | 384.04 us | 413.03 us | 330.58 us | 1.074 ms | 334.30 us | 678.41 us | 197.23 us | 211.80 us | 0.59x | 0.51x | 0.48x | 0.60x | 0.18x | 0.59x | 0.29x | 0.93x |
| `glob_match` | `idiomatic` | 83.223 ms | 108.666 ms | 96.399 ms | 124.902 ms | 188.278 ms | 119.994 ms | 135.523 ms | 61.829 ms | 68.320 ms | 0.74x | 0.57x | 0.64x | 0.50x | 0.33x | 0.52x | 0.46x | 0.90x |
| `glob_match` | `optimized` | 1.409 ms | 1.471 ms | 1.430 ms | 1.837 ms | 2.112 ms | 1.761 ms | 2.308 ms | 389.66 us | 1.991 ms | 0.28x | 0.26x | 0.27x | 0.21x | 0.18x | 0.22x | 0.17x | 0.20x |
| `ip_cidr_match` | `idiomatic` | 3.123 ms | 5.926 ms | 5.542 ms | 5.763 ms | 8.673 ms | 6.798 ms | 7.311 ms | 6.019 ms | 5.503 ms | 1.93x | 1.02x | 1.09x | 1.04x | 0.69x | 0.89x | 0.82x | 1.09x |
| `ip_cidr_match` | `optimized` | 252.42 us | 270.07 us | 278.39 us | 261.25 us | 320.44 us | 273.96 us | 384.92 us | 255.11 us | 297.90 us | 1.01x | 0.94x | 0.92x | 0.98x | 0.80x | 0.93x | 0.66x | 0.86x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.831 ms | 1.643 ms | 2.808 ms | 1.907 ms | 5.230 ms | 4.020 ms | 4.712 ms | 1.866 ms | 4.106 ms | 0.49x | 1.14x | 0.66x | 0.98x | 0.36x | 0.46x | 0.40x | 0.45x |
| `convex_hull` | `optimized` | 209.60 us | 209.56 us | 208.46 us | 209.97 us | 221.75 us | 212.54 us | 247.53 us | 123.45 us | 301.31 us | 0.59x | 0.59x | 0.59x | 0.59x | 0.56x | 0.58x | 0.50x | 0.41x |
| `aabb_broadphase` | `idiomatic` | 2.545 ms | 2.734 ms | 2.572 ms | 2.523 ms | 4.779 ms | 2.694 ms | 8.071 ms | 516.53 us | 506.10 us | 0.20x | 0.19x | 0.20x | 0.20x | 0.11x | 0.19x | 0.06x | 1.02x |
| `aabb_broadphase` | `optimized` | 29.02 us | 41.98 us | 28.96 us | 28.60 us | 59.52 us | 40.65 us | 71.66 us | 21.78 us | 51.27 us | 0.75x | 0.52x | 0.75x | 0.76x | 0.37x | 0.54x | 0.30x | 0.42x |
| `kdtree_nn` | `idiomatic` | 33.592 ms | 41.618 ms | 41.645 ms | 31.676 ms | 60.685 ms | 40.841 ms | 53.912 ms | 43.395 ms | 43.797 ms | 1.29x | 1.04x | 1.04x | 1.37x | 0.72x | 1.06x | 0.80x | 0.99x |
| `kdtree_nn` | `optimized` | 1.545 ms | 1.507 ms | 1.474 ms | 1.597 ms | 2.961 ms | 1.558 ms | 2.942 ms | 772.44 us | 2.044 ms | 0.50x | 0.51x | 0.52x | 0.48x | 0.26x | 0.50x | 0.26x | 0.38x |
| `triangle_raster` | `idiomatic` | 2.040 ms | 2.025 ms | 2.047 ms | 2.010 ms | 4.958 ms | 1.945 ms | 4.903 ms | 2.349 ms | 2.401 ms | 1.15x | 1.16x | 1.15x | 1.17x | 0.47x | 1.21x | 0.48x | 0.98x |
| `triangle_raster` | `optimized` | 495.10 us | 495.13 us | 542.40 us | 702.14 us | 1.423 ms | 545.13 us | 2.307 ms | 973.86 us | 2.370 ms | 1.97x | 1.97x | 1.80x | 1.39x | 0.68x | 1.79x | 0.42x | 0.41x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 3.024 ms | 3.037 ms | 3.036 ms | 3.036 ms | 1.682 ms | 3.018 ms | 2.155 ms | 1.504 ms | 2.215 ms | 0.50x | 0.50x | 0.50x | 0.50x | 0.89x | 0.50x | 0.70x | 0.68x |
| `bigint_mul` | `optimized` | 570.65 us | 561.81 us | 576.16 us | 566.96 us | 915.95 us | 888.90 us | 1.083 ms | 454.33 us | 464.88 us | 0.80x | 0.81x | 0.79x | 0.80x | 0.50x | 0.51x | 0.42x | 0.98x |
| `game_of_life` | `idiomatic` | 15.512 ms | 30.222 ms | 22.868 ms | 8.295 ms | 28.405 ms | 17.081 ms | 34.974 ms | 15.690 ms | 997.78 us | 1.01x | 0.52x | 0.69x | 1.89x | 0.55x | 0.92x | 0.45x | 15.72x |
| `game_of_life` | `optimized` | 264.69 us | 243.18 us | 260.80 us | 284.77 us | 309.11 us | 294.33 us | 517.38 us | 138.74 us | 144.02 us | 0.52x | 0.57x | 0.53x | 0.49x | 0.45x | 0.47x | 0.27x | 0.96x |
| `sparse_spmv` | `idiomatic` | 2.652 ms | 3.726 ms | 2.645 ms | 2.677 ms | 7.145 ms | 3.179 ms | 209.204 ms | 3.512 ms | 2.947 ms | 1.32x | 0.94x | 1.33x | 1.31x | 0.49x | 1.10x | 0.02x | 1.19x |
| `sparse_spmv` | `optimized` | 890.81 us | 831.50 us | 832.00 us | 937.73 us | 2.790 ms | 1.092 ms | 189.937 ms | 180.40 us | 1.254 ms | 0.20x | 0.22x | 0.22x | 0.19x | 0.06x | 0.17x | 0.00x | 0.14x |
| `bloom_filter` | `idiomatic` | 1.505 ms | 1.713 ms | 1.824 ms | 1.866 ms | 2.681 ms | 1.501 ms | 2.518 ms | 782.05 us | 791.50 us | 0.52x | 0.46x | 0.43x | 0.42x | 0.29x | 0.52x | 0.31x | 0.99x |
| `bloom_filter` | `optimized` | 584.84 us | 568.02 us | 557.58 us | 559.62 us | 815.38 us | 593.45 us | 1.165 ms | 780.28 us | 844.88 us | 1.33x | 1.37x | 1.40x | 1.39x | 0.96x | 1.31x | 0.67x | 0.92x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 1.016 ms | 1.131 ms | 957.30 us | 931.70 us | 1.472 ms | 921.33 us | 965.49 us | 989.38 us | 1.123 ms | 0.97x | 0.87x | 1.03x | 1.06x | 0.67x | 1.07x | 1.02x | 0.88x |
| `aho_corasick` | `optimized` | 273.73 us | 304.46 us | 304.50 us | 307.40 us | 560.42 us | 315.63 us | 308.72 us | 327.19 us | 308.82 us | 1.20x | 1.07x | 1.07x | 1.06x | 0.58x | 1.04x | 1.06x | 1.06x |
| `suffix_array` | `idiomatic` | 622.64 us | 750.97 us | 660.10 us | 823.82 us | 1.377 ms | 794.68 us | 1.514 ms | 913.80 us | 1.021 ms | 1.47x | 1.22x | 1.38x | 1.11x | 0.66x | 1.15x | 0.60x | 0.89x |
| `suffix_array` | `optimized` | 501.89 us | 514.64 us | 519.58 us | 500.71 us | 1.099 ms | 557.06 us | 1.035 ms | 656.41 us | 771.17 us | 1.31x | 1.28x | 1.26x | 1.31x | 0.60x | 1.18x | 0.63x | 0.85x |
| `regex_nfa` | `idiomatic` | 3.905 ms | 3.885 ms | 3.919 ms | 4.405 ms | 9.151 ms | 3.661 ms | 5.581 ms | 7.994 ms | 5.771 ms | 2.05x | 2.06x | 2.04x | 1.81x | 0.87x | 2.18x | 1.43x | 1.39x |
| `regex_nfa` | `optimized` | 615.75 us | 618.93 us | 615.08 us | 600.46 us | 739.25 us | 700.90 us | 813.29 us | 574.32 us | 614.54 us | 0.93x | 0.93x | 0.93x | 0.96x | 0.78x | 0.82x | 0.71x | 0.93x |
| `sat_dpll` | `idiomatic` | 6.715 ms | 6.422 ms | 6.590 ms | 6.580 ms | 10.944 ms | 7.750 ms | 9.611 ms | 7.664 ms | 7.590 ms | 1.14x | 1.19x | 1.16x | 1.16x | 0.70x | 0.99x | 0.80x | 1.01x |
| `sat_dpll` | `optimized` | 1.200 ms | 1.163 ms | 1.182 ms | 1.301 ms | 1.728 ms | 1.228 ms | 1.359 ms | 1.441 ms | 1.422 ms | 1.20x | 1.24x | 1.22x | 1.11x | 0.83x | 1.17x | 1.06x | 1.01x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 437.56 us | 513.71 us | 528.58 us | 667.64 us | 2.246 ms | 682.11 us | 80.760 ms | 761.09 us | 876.80 us | 1.74x | 1.48x | 1.44x | 1.14x | 0.34x | 1.12x | 0.01x | 0.87x |
| `bilateral_grid` | `optimized` | 445.23 us | 438.36 us | 448.00 us | 422.26 us | 1.998 ms | 491.04 us | 1.281 ms | 754.53 us | 825.76 us | 1.69x | 1.72x | 1.68x | 1.79x | 0.38x | 1.54x | 0.59x | 0.91x |
| `camera_pipe` | `idiomatic` | 1.165 ms | 1.316 ms | 1.579 ms | 1.827 ms | 6.897 ms | 1.558 ms | 6.603 ms | 2.871 ms | 2.494 ms | 2.47x | 2.18x | 1.82x | 1.57x | 0.42x | 1.84x | 0.43x | 1.15x |
| `camera_pipe` | `optimized` | 1.146 ms | 1.102 ms | 1.586 ms | 1.586 ms | 6.023 ms | 1.323 ms | 5.502 ms | 2.065 ms | 1.577 ms | 1.80x | 1.87x | 1.30x | 1.30x | 0.34x | 1.56x | 0.38x | 1.31x |
| `nl_means` | `idiomatic` | 1.290 ms | 1.761 ms | 1.847 ms | 1.842 ms | 4.262 ms | 1.782 ms | 276.983 ms | 1.590 ms | 1.434 ms | 1.23x | 0.90x | 0.86x | 0.86x | 0.37x | 0.89x | 0.01x | 1.11x |
| `nl_means` | `optimized` | 867.31 us | 856.39 us | 882.38 us | 892.25 us | 1.596 ms | 1.006 ms | 197.105 ms | 920.19 us | 926.47 us | 1.06x | 1.07x | 1.04x | 1.03x | 0.58x | 0.91x | 0.00x | 0.99x |
| `jacobi_2d` | `idiomatic` | 1.491 ms | 1.554 ms | 2.621 ms | 1.545 ms | 4.245 ms | 1.551 ms | 269.765 ms | 1.617 ms | 1.558 ms | 1.08x | 1.04x | 0.62x | 1.05x | 0.38x | 1.04x | 0.01x | 1.04x |
| `jacobi_2d` | `optimized` | 1.422 ms | 1.395 ms | 1.355 ms | 1.289 ms | 3.081 ms | 1.238 ms | 268.991 ms | 1.605 ms | 1.620 ms | 1.13x | 1.15x | 1.18x | 1.25x | 0.52x | 1.30x | 0.01x | 0.99x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 324.16 us | 327.77 us | 327.69 us | 359.71 us | 1.414 ms | 390.05 us | 1.608 ms | 643.54 us | 410.90 us | 1.99x | 1.96x | 1.96x | 1.79x | 0.46x | 1.65x | 0.40x | 1.57x |
| `blake3` | `optimized` | 155.19 us | 164.66 us | 114.39 us | 320.27 us | 924.15 us | 164.04 us | 863.51 us | 535.92 us | 409.36 us | 3.45x | 3.25x | 4.69x | 1.67x | 0.58x | 3.27x | 0.62x | 1.31x |
| `bedcov` | `idiomatic` | 5.463 ms | 5.730 ms | 5.683 ms | 5.537 ms | 6.355 ms | 5.710 ms | 8.865 ms | 6.750 ms | 9.603 ms | 1.24x | 1.18x | 1.19x | 1.22x | 1.06x | 1.18x | 0.76x | 0.70x |
| `bedcov` | `optimized` | 3.999 ms | 4.165 ms | 4.197 ms | 4.181 ms | 5.506 ms | 4.160 ms | 6.172 ms | 5.285 ms | 5.493 ms | 1.32x | 1.27x | 1.26x | 1.26x | 0.96x | 1.27x | 0.86x | 0.96x |
| `gorilla` | `idiomatic` | 1.002 ms | 1.036 ms | 1.078 ms | 1.021 ms | 2.628 ms | 1.055 ms | 4.601 ms | 1.651 ms | 1.518 ms | 1.65x | 1.59x | 1.53x | 1.62x | 0.63x | 1.57x | 0.36x | 1.09x |
| `gorilla` | `optimized` | 819.50 us | 828.73 us | 801.94 us | 867.40 us | 1.864 ms | 835.49 us | 3.009 ms | 1.069 ms | 1.087 ms | 1.30x | 1.29x | 1.33x | 1.23x | 0.57x | 1.28x | 0.36x | 0.98x |
| `fannkuch_redux` | `idiomatic` | 1.565 ms | 1.318 ms | 1.481 ms | 1.278 ms | 2.075 ms | 1.039 ms | 1.591 ms | 1.438 ms | 1.509 ms | 0.92x | 1.09x | 0.97x | 1.12x | 0.69x | 1.38x | 0.90x | 0.95x |
| `fannkuch_redux` | `optimized` | 913.19 us | 896.99 us | 892.88 us | 838.56 us | 1.050 ms | 869.76 us | 1.076 ms | 1.109 ms | 985.00 us | 1.21x | 1.24x | 1.24x | 1.32x | 1.06x | 1.28x | 1.03x | 1.13x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 1.031 ms | 1.384 ms | 1.001 ms | 1.234 ms | 5.660 ms | 1.330 ms | 4.533 ms | 1.947 ms | 1.479 ms | 1.89x | 1.41x | 1.95x | 1.58x | 0.34x | 1.46x | 0.43x | 1.32x |
| `richards` | `optimized` | 915.88 us | 920.01 us | 862.65 us | 1.015 ms | 1.452 ms | 925.65 us | 1.333 ms | 1.542 ms | 1.285 ms | 1.68x | 1.68x | 1.79x | 1.52x | 1.06x | 1.67x | 1.16x | 1.20x |
| `havlak` | `idiomatic` | 894.00 us | 1.053 ms | 1.010 ms | 417.19 us | 1.583 ms | 1.213 ms | 1.369 ms | 856.40 us | 1.294 ms | 0.96x | 0.81x | 0.85x | 2.05x | 0.54x | 0.71x | 0.63x | 0.66x |
| `havlak` | `optimized` | 380.49 us | 366.75 us | 384.81 us | 457.81 us | 1.349 ms | 458.13 us | 689.00 us | 797.83 us | 603.13 us | 2.10x | 2.18x | 2.07x | 1.74x | 0.59x | 1.74x | 1.16x | 1.32x |
| `conjugate_gradient` | `idiomatic` | 2.698 ms | 3.446 ms | 2.829 ms | 3.076 ms | 6.080 ms | 3.000 ms | 160.438 ms | 2.983 ms | 2.899 ms | 1.11x | 0.87x | 1.05x | 0.97x | 0.49x | 0.99x | 0.02x | 1.03x |
| `conjugate_gradient` | `optimized` | 2.322 ms | 2.454 ms | 2.487 ms | 2.938 ms | 4.756 ms | 2.921 ms | 167.765 ms | 2.698 ms | 2.358 ms | 1.16x | 1.10x | 1.08x | 0.92x | 0.57x | 0.92x | 0.02x | 1.14x |
| `factor_rho` | `idiomatic` | 3.613 ms | 3.701 ms | 3.662 ms | 4.299 ms | 3.972 ms | 3.681 ms | 4.218 ms | 3.867 ms | 3.952 ms | 1.07x | 1.04x | 1.06x | 0.90x | 0.97x | 1.05x | 0.92x | 0.98x |
| `factor_rho` | `optimized` | 1.548 ms | 1.535 ms | 1.520 ms | 1.911 ms | 1.995 ms | 1.546 ms | 2.449 ms | 1.856 ms | 1.887 ms | 1.20x | 1.21x | 1.22x | 0.97x | 0.93x | 1.20x | 0.76x | 0.98x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc).
