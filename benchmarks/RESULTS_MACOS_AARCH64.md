# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, blood, ultra, dew, dew_cc, dew_rs, dew_zig, dew_k1. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `Apple M1 (macOS 27.3 arm64)`
- **C**: `clang version 22.1.8` (`zig cc -target aarch64-macos -O3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`--edition=2021 -C opt-level=3 -C lto=fat -C codegen-units=1`, native aarch64-apple-darwin)
- **Zig**: `0.17.1` (`zig build-exe -target aarch64-macos -OReleaseFast -lc`)
- **Goose**: `goose v2026.6 (runtime 7dae532b125a)` (`goose build -O2` via `zig cc -target aarch64-macos`, upstream release)
- **Faun**: `faun 0.1.0` (`faun build --target=aarch64-macos`)
- **Blood**: `blood 0.0.26 (#9278c48e, store vintage #33f2e756)` (`blood build --release --opt 3`, native aarch64-apple-darwin)
- **UltraLang**: `ultralang v0.83.0` (`ultrac build --native --target macos-arm64`, zero-libc Mach-O)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=aarch64 --os=macos` (128-bit NEON, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=aarch64 --os=macos` (direct-to-SSA C99 + pure-Dew libc, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop Rust**: Self-hosted `build/dew build --opt=release --target=aarch64 --os=macos` (direct-to-SSA Rust + `stdlib/rust_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop Zig**: Self-hosted `build/dew build --opt=release --zig-lib-dir <zig/lib> --target=aarch64 --os=macos` (direct-to-SSA Zig 0.17.1 + `stdlib/zig_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)
- **Dewdrop K1**: Self-hosted `build/dew build --opt=release --target=aarch64 --os=macos` (direct-to-SSA K1 + `stdlib/k1_rt.dew`, Mach-O arm64 `-nostdlib -lSystem`)

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 1.0905× | 40 |
| Rust | 131 | 1.0582× | 44 |
| Zig | 131 | 1.0364× | 48 |
| Upstream Goose | 129 | 1.0428× | 46 |
| Faun | 131 | 0.5519× | 114 |
| Blood | 131 | 1.0442× | 52 |
| UltraLang | 131 | 0.2504× | 118 |
| Dewdrop C (`dew cc`) | 131 | 0.8362× | 84 |
| Dewdrop Rust | 131 | 0.5026× | 113 |
| Dewdrop Zig | 131 | 0.2423× | 128 |
| Dewdrop K1 | 131 | 0.5056× | 111 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.03x | 1.05x | 1.04x | 1.98x | 1.04x | 4.35x | 1.09x | 1.30x | 2.17x | 4.50x | 2.16x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.04x | 1.09x | 0.96x | 2.01x | 1.00x | 4.13x | 1.04x | 1.15x | 2.57x | 4.05x | 1.59x |
| Best-Case Optimized | 64 | 1.00x | 1.02x | 1.01x | 1.14x | 1.94x | 1.09x | 4.61x | 1.15x | 1.48x | 1.82x | 5.03x | 2.96x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 0.89x | 0.90x | 1.00x | 1.39x | 0.94x | 220.83x | 1.20x | 1.55x | 1.93x | 6.97x | 5.00x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.06x | 0.95x | 1.02x | 1.91x | 1.03x | 5.67x | 1.11x | 1.10x | 3.12x | 12.29x | 2.36x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 0.96x | 1.11x | 1.64x | 1.08x | 1.56x | 1.30x | 1.24x | 1.72x | 3.26x | 1.69x |
| Sorting & Substring Search | 8 | 1.00x | 0.68x | 1.02x | 1.07x | 1.95x | 0.85x | 2.13x | 0.98x | 1.76x | 1.63x | 4.09x | 1.87x |
| Graph Algorithms | 6 | 1.00x | 0.86x | 0.98x | 0.93x | 2.04x | 1.10x | 1.78x | 0.95x | 1.44x | 1.83x | 2.44x | 1.42x |
| Standard Library & Data Structures | 9 | 1.00x | 1.17x | 1.37x | 1.04x | 1.86x | 0.93x | 1.55x | 0.79x | 1.48x | 1.79x | 5.74x | 1.66x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.13x | 1.34x | 1.02x | 3.40x | 0.99x | 13.08x | 1.13x | 1.34x | 3.03x | 10.02x | 5.66x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 0.98x | 1.05x | 1.69x | 1.17x | 1.76x | 1.21x | 1.35x | 2.70x | 5.00x | 1.52x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.97x | 1.00x | 1.07x | 2.10x | 1.06x | 1.97x | 0.94x | 0.89x | 1.62x | 2.57x | 2.14x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.21x | 1.17x | 1.04x | 2.01x | 1.04x | 1.82x | 1.04x | 1.29x | 2.38x | 2.64x | 1.59x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 0.99x | 1.00x | 0.95x | 1.85x | 1.06x | 2.13x | 0.71x | 1.76x | 1.66x | 4.31x | 2.14x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.13x | 1.06x | 0.95x | 1.57x | 1.15x | 4.94x | 0.68x | 0.65x | 1.64x | 2.72x | 1.57x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.03x | 1.02x | 1.06x | 1.77x | 1.10x | 1.42x | 1.28x | 1.25x | 1.89x | 2.27x | 1.43x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 1.08x | 1.24x | 1.20x | 3.57x | 1.18x | 47.51x | 1.67x | 1.49x | 5.29x | 12.37x | 4.04x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.01x | 0.97x | 1.09x | 2.10x | 1.00x | 2.50x | 1.57x | 1.44x | 2.87x | 5.15x | 2.17x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.11x | 1.02x | 1.06x | 2.08x | 1.14x | 4.41x | 1.35x | 1.34x | 1.90x | 2.47x | 1.61x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size | Dewdrop Rust Build / Size | Dewdrop Zig Build / Size | Dewdrop K1 Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 21 ms / 66.6 KiB | 3019 ms / 466.6 KiB | 1383 ms / 85.7 KiB | 869 ms / 75.0 KiB | 702 ms / 80.7 KiB | 663 ms / 214.3 KiB | 36 ms / 114.2 KiB | 732 ms / 452.8 KiB | 735 ms / 470.6 KiB | 868 ms / 421.3 KiB | 2160 ms / 923.1 KiB | 874 ms / 486.3 KiB |
| `02_int_crypto` | 23 ms / 66.6 KiB | 2350 ms / 451.3 KiB | 1294 ms / 86.7 KiB | 1069 ms / 74.6 KiB | 681 ms / 96.8 KiB | 427 ms / 214.4 KiB | 30 ms / 114.1 KiB | 737 ms / 436.4 KiB | 761 ms / 471.1 KiB | 882 ms / 437.3 KiB | 2107 ms / 1038.0 KiB | 883 ms / 453.6 KiB |
| `03_parsing_codecs` | 25 ms / 67.5 KiB | 2392 ms / 452.0 KiB | 3419 ms / 119.9 KiB | 1081 ms / 91.5 KiB | 546 ms / 96.8 KiB | 438 ms / 230.5 KiB | 28 ms / 81.7 KiB | 717 ms / 452.9 KiB | 796 ms / 471.3 KiB | 852 ms / 438.2 KiB | 2271 ms / 1538.4 KiB | 450 ms / 421.8 KiB |
| `04_sorting_search` | 24 ms / 51.2 KiB | 2288 ms / 453.4 KiB | 1892 ms / 87.8 KiB | 1013 ms / 75.7 KiB | 387 ms / 80.7 KiB | 523 ms / 262.9 KiB | 15 ms / 65.9 KiB | 745 ms / 485.6 KiB | 759 ms / 470.9 KiB | 441 ms / 421.6 KiB | 10543 ms / 45172.6 KiB | 433 ms / 405.8 KiB |
| `05_graphs` | 26 ms / 51.0 KiB | 2151 ms / 435.6 KiB | 1490 ms / 118.8 KiB | 1141 ms / 74.6 KiB | 350 ms / 80.7 KiB | 429 ms / 214.3 KiB | 18 ms / 49.3 KiB | 714 ms / 452.8 KiB | 737 ms / 471.1 KiB | 481 ms / 405.2 KiB | 2510 ms / 2940.5 KiB | 497 ms / 389.1 KiB |
| `06_stdlib_collections` | 23 ms / 67.6 KiB | 2609 ms / 470.8 KiB | 1882 ms / 88.8 KiB | 1138 ms / 91.4 KiB | 568 ms / 129.1 KiB | 454 ms / 262.9 KiB | 13 ms / 65.8 KiB | 744 ms / 485.5 KiB | 779 ms / 487.8 KiB | 502 ms / 422.3 KiB | 3396 ms / 6799.7 KiB | 469 ms / 406.2 KiB |
| `07_numerical_linalg` | 28 ms / 51.0 KiB | 2241 ms / 434.2 KiB | 1107 ms / 86.6 KiB | 1081 ms / 74.3 KiB | 465 ms / 64.6 KiB | 411 ms / 214.3 KiB | 24 ms / 97.9 KiB | 727 ms / 436.3 KiB | 801 ms / 471.2 KiB | 466 ms / 405.0 KiB | 2794 ms / 4649.7 KiB | 508 ms / 421.4 KiB |
| `08_codecs_hashing` | 24 ms / 50.4 KiB | 2190 ms / 434.8 KiB | 1014 ms / 69.5 KiB | 1043 ms / 74.5 KiB | 352 ms / 64.6 KiB | 400 ms / 214.3 KiB | 11 ms / 49.4 KiB | 702 ms / 436.4 KiB | 749 ms / 470.5 KiB | 480 ms / 405.2 KiB | 2896 ms / 5131.5 KiB | 444 ms / 405.1 KiB |
| `09_dp_search` | 24 ms / 51.3 KiB | 2180 ms / 434.3 KiB | 1166 ms / 86.8 KiB | 1190 ms / 74.2 KiB | 472 ms / 80.7 KiB | 404 ms / 214.4 KiB | 18 ms / 49.5 KiB | 701 ms / 436.4 KiB | 735 ms / 471.3 KiB | 513 ms / 405.2 KiB | 2022 ms / 1118.4 KiB | 479 ms / 405.5 KiB |
| `10_text_encoding` | 23 ms / 52.0 KiB | 2337 ms / 450.9 KiB | 1408 ms / 90.0 KiB | 2044 ms / 91.4 KiB | 496 ms / 80.7 KiB | 416 ms / 230.5 KiB | 15 ms / 81.9 KiB | 687 ms / 468.9 KiB | 761 ms / 471.5 KiB | 544 ms / 421.3 KiB | 1949 ms / 570.3 KiB | 517 ms / 405.4 KiB |
| `11_geometry_spatial` | 24 ms / 51.9 KiB | 2293 ms / 451.8 KiB | 11619 ms / 404.2 KiB | 1450 ms / 91.2 KiB | 443 ms / 80.7 KiB | 406 ms / 230.5 KiB | 16 ms / 65.7 KiB | 756 ms / 485.2 KiB | 721 ms / 471.4 KiB | 528 ms / 421.3 KiB | 2036 ms / 555.8 KiB | 478 ms / 405.5 KiB |
| `12_math_sim` | 23 ms / 67.6 KiB | 2315 ms / 450.3 KiB | 1426 ms / 87.0 KiB | 882 ms / 74.5 KiB | 488 ms / 80.7 KiB | 405 ms / 214.3 KiB | 26 ms / 98.0 KiB | 697 ms / 452.5 KiB | 780 ms / 471.5 KiB | 466 ms / 421.4 KiB | 2841 ms / 5794.8 KiB | 460 ms / 405.4 KiB |
| `13_automata_sat` | 20 ms / 67.8 KiB | 2315 ms / 450.9 KiB | 1196 ms / 87.9 KiB | 1900 ms / 90.7 KiB | 706 ms / 129.1 KiB | 428 ms / 230.6 KiB | 13 ms / 81.8 KiB | 771 ms / 468.7 KiB | 750 ms / 471.7 KiB | 474 ms / 421.4 KiB | 2083 ms / 1763.3 KiB | 451 ms / 405.6 KiB |
| `14_image_halide` | 23 ms / 67.8 KiB | 2538 ms / 451.2 KiB | 1403 ms / 87.1 KiB | 1732 ms / 91.3 KiB | 916 ms / 129.1 KiB | 426 ms / 246.6 KiB | 39 ms / 114.6 KiB | 885 ms / 468.7 KiB | 838 ms / 488.3 KiB | 504 ms / 454.0 KiB | 2311 ms / 3102.5 KiB | 472 ms / 438.0 KiB |
| `15_crypto_combinatorics` | 18 ms / 67.3 KiB | 2347 ms / 451.3 KiB | 2027 ms / 103.6 KiB | 1696 ms / 90.8 KiB | 850 ms / 129.1 KiB | 425 ms / 230.6 KiB | 43 ms / 114.2 KiB | 728 ms / 484.8 KiB | 807 ms / 487.7 KiB | 469 ms / 437.9 KiB | 2378 ms / 3957.4 KiB | 496 ms / 453.7 KiB |
| `16_runtime_dispatch` | 18 ms / 68.4 KiB | 2524 ms / 453.6 KiB | 1688 ms / 103.6 KiB | 2411 ms / 107.6 KiB | 749 ms / 129.1 KiB | 437 ms / 230.6 KiB | 32 ms / 130.8 KiB | 799 ms / 533.3 KiB | 826 ms / 488.7 KiB | 475 ms / 438.0 KiB | 1773 ms / 909.4 KiB | 454 ms / 438.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 3.461 ms | 1.494 ms | 2.120 ms | 2.462 ms | 2.784 ms | 1.380 ms | 920.358 ms | 2.546 ms | 2.611 ms | 3.018 ms | 3.578 ms | 2.539 ms | 0.74x | 1.70x | 1.20x | 1.03x | 0.91x | 1.84x | 0.00x | 0.98x | 0.84x | 0.71x | 1.00x |
| `nbody` | `optimized` | 1.195 ms | 1.228 ms | 1.273 ms | 1.229 ms | 1.350 ms | 1.199 ms | 888.200 ms | 2.231 ms | 2.575 ms | 2.093 ms | 20.467 ms | 20.341 ms | 1.87x | 1.82x | 1.75x | 1.82x | 1.65x | 1.86x | 0.00x | 0.87x | 1.07x | 0.11x | 0.11x |
| `mandelbrot` | `idiomatic` | 12.979 ms | 13.775 ms | 13.799 ms | 13.791 ms | 15.766 ms | 13.783 ms | 601.672 ms | 6.819 ms | 6.825 ms | 13.065 ms | 14.419 ms | 14.289 ms | 0.53x | 0.50x | 0.49x | 0.49x | 0.43x | 0.49x | 0.01x | 1.00x | 0.52x | 0.47x | 0.48x |
| `mandelbrot` | `optimized` | 511.85 us | 542.21 us | 549.50 us | 583.50 us | 832.55 us | 577.13 us | 62.997 ms | 1.180 ms | 1.120 ms | 1.120 ms | 10.444 ms | 5.801 ms | 2.31x | 2.18x | 2.15x | 2.02x | 1.42x | 2.04x | 0.02x | 1.05x | 1.05x | 0.11x | 0.20x |
| `matmul` | `idiomatic` | 1.559 ms | 1.247 ms | 1.251 ms | 1.151 ms | 2.090 ms | 1.924 ms | 59.039 ms | 785.50 us | 784.94 us | 2.826 ms | 4.706 ms | 1.790 ms | 0.50x | 0.63x | 0.63x | 0.68x | 0.38x | 0.41x | 0.01x | 1.00x | 0.28x | 0.17x | 0.44x |
| `matmul` | `optimized` | 107.16 us | 97.70 us | 103.82 us | 175.83 us | 354.77 us | 143.69 us | 52.918 ms | 330.82 us | 784.72 us | 324.53 us | 3.309 ms | 3.636 ms | 3.09x | 3.39x | 3.19x | 1.88x | 0.93x | 2.30x | 0.01x | 0.42x | 1.02x | 0.10x | 0.09x |
| `spectral_norm` | `idiomatic` | 7.218 ms | 5.487 ms | 5.427 ms | 5.532 ms | 5.765 ms | 5.449 ms | 1.346 s | 7.410 ms | 7.636 ms | 14.094 ms | 14.070 ms | 6.118 ms | 1.03x | 1.35x | 1.37x | 1.34x | 1.29x | 1.36x | 0.01x | 0.97x | 0.53x | 0.53x | 1.21x |
| `spectral_norm` | `optimized` | 1.308 ms | 1.291 ms | 1.304 ms | 1.346 ms | 2.955 ms | 1.305 ms | 1.244 s | 2.461 ms | 7.635 ms | 1.340 ms | 24.148 ms | 31.681 ms | 1.88x | 1.91x | 1.89x | 1.83x | 0.83x | 1.89x | 0.00x | 0.32x | 1.84x | 0.10x | 0.08x |
| `raytrace_spheres` | `idiomatic` | 483.27 us | 564.42 us | 565.96 us | 629.96 us | 689.08 us | 603.43 us | 129.987 ms | 459.37 us | 499.10 us | 4.580 ms | 4.528 ms | 3.358 ms | 0.95x | 0.81x | 0.81x | 0.73x | 0.67x | 0.76x | 0.00x | 0.92x | 0.10x | 0.10x | 0.14x |
| `raytrace_spheres` | `optimized` | 272.63 us | 275.77 us | 185.90 us | 248.44 us | 361.11 us | 205.68 us | 74.726 ms | 352.27 us | 499.31 us | 547.96 us | 5.860 ms | 3.103 ms | 1.29x | 1.28x | 1.89x | 1.42x | 0.98x | 1.71x | 0.00x | 0.71x | 0.64x | 0.06x | 0.11x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 1.034 ms | 1.179 ms | 1.254 ms | 825.36 us | 2.278 ms | 1.749 ms | 2.006 ms | 752.45 us | 755.58 us | 4.824 ms | 3.571 ms | 1.486 ms | 0.73x | 0.64x | 0.60x | 0.91x | 0.33x | 0.43x | 0.38x | 1.00x | 0.16x | 0.21x | 0.51x |
| `sieve` | `optimized` | 314.38 us | 314.65 us | 316.49 us | 470.30 us | 838.25 us | 352.06 us | 760.22 us | 233.65 us | 165.95 us | 445.61 us | 1.270 ms | 608.26 us | 0.74x | 0.74x | 0.74x | 0.50x | 0.28x | 0.66x | 0.31x | 1.41x | 0.52x | 0.18x | 0.38x |
| `sha256` | `idiomatic` | 1.194 ms | 1.218 ms | 1.168 ms | 1.247 ms | 1.657 ms | 1.250 ms | 2.184 ms | 1.077 ms | 1.188 ms | 3.777 ms | 19.430 ms | 1.240 ms | 0.90x | 0.88x | 0.92x | 0.86x | 0.65x | 0.86x | 0.49x | 0.91x | 0.29x | 0.06x | 0.87x |
| `sha256` | `optimized` | 734.05 us | 1.261 ms | 765.16 us | 764.26 us | 1.188 ms | 731.84 us | 1.319 ms | 1.024 ms | 930.81 us | 4.971 ms | 20.916 ms | 949.73 us | 1.40x | 0.81x | 1.34x | 1.34x | 0.86x | 1.40x | 0.78x | 1.10x | 0.21x | 0.05x | 1.08x |
| `chacha20` | `idiomatic` | 1.592 ms | 1.591 ms | 1.592 ms | 1.592 ms | 3.316 ms | 1.593 ms | 6.975 ms | 2.016 ms | 1.861 ms | 11.427 ms | 48.468 ms | 2.014 ms | 1.27x | 1.27x | 1.27x | 1.27x | 0.61x | 1.27x | 0.29x | 1.08x | 0.18x | 0.04x | 1.00x |
| `chacha20` | `optimized` | 764.26 us | 835.01 us | 504.10 us | 620.46 us | 2.177 ms | 504.31 us | 3.368 ms | 1.844 ms | 1.862 ms | 2.711 ms | 84.037 ms | 10.728 ms | 2.41x | 2.21x | 3.66x | 2.97x | 0.85x | 3.66x | 0.55x | 0.99x | 0.68x | 0.02x | 0.17x |
| `fft` | `idiomatic` | 136.18 us | 147.65 us | 144.58 us | 146.73 us | 252.03 us | 151.06 us | 9.438 ms | 164.84 us | 166.24 us | 230.90 us | 355.26 us | 298.13 us | 1.21x | 1.12x | 1.14x | 1.12x | 0.65x | 1.09x | 0.02x | 0.99x | 0.71x | 0.46x | 0.55x |
| `fft` | `optimized` | 76.60 us | 52.82 us | 57.88 us | 80.87 us | 94.19 us | 65.07 us | 3.960 ms | 72.28 us | 96.39 us | 112.11 us | 707.70 us | 513.50 us | 0.94x | 1.37x | 1.25x | 0.89x | 0.77x | 1.11x | 0.02x | 0.75x | 0.64x | 0.10x | 0.14x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 149.12 us | 87.33 us | 83.93 us | 201.04 us | 180.56 us | 89.63 us | 224.30 us | 160.99 us | 173.07 us | 225.25 us | 243.91 us | 167.40 us | 1.08x | 1.84x | 1.92x | 0.80x | 0.89x | 1.80x | 0.72x | 0.93x | 0.71x | 0.66x | 0.96x |
| `json_parse` | `optimized` | 77.92 us | 76.79 us | 71.95 us | 67.62 us | 148.33 us | 72.27 us | 174.88 us | 140.00 us | 172.73 us | 194.30 us | 2.260 ms | 328.39 us | 1.80x | 1.82x | 1.95x | 2.07x | 0.94x | 1.94x | 0.80x | 0.81x | 0.72x | 0.06x | 0.43x |
| `csv_parse` | `idiomatic` | 456.50 us | 628.54 us | 505.44 us | 593.00 us | 975.07 us | 878.91 us | 875.30 us | 725.85 us | 516.43 us | 1.254 ms | 1.767 ms | 821.35 us | 1.59x | 1.15x | 1.44x | 1.22x | 0.74x | 0.83x | 0.83x | 1.41x | 0.58x | 0.41x | 0.88x |
| `csv_parse` | `optimized` | 426.38 us | 429.17 us | 439.48 us | 473.32 us | 581.85 us | 415.56 us | 700.54 us | 629.13 us | 516.61 us | 717.60 us | 4.096 ms | 1.102 ms | 1.48x | 1.47x | 1.43x | 1.33x | 1.08x | 1.51x | 0.90x | 1.22x | 0.88x | 0.15x | 0.57x |
| `base64` | `idiomatic` | 266.51 us | 329.28 us | 279.96 us | 305.38 us | 431.06 us | 346.50 us | 426.81 us | 310.66 us | 309.07 us | 662.00 us | 820.15 us | 401.31 us | 1.17x | 0.94x | 1.11x | 1.02x | 0.72x | 0.90x | 0.73x | 1.01x | 0.47x | 0.38x | 0.77x |
| `base64` | `optimized` | 235.81 us | 238.00 us | 247.65 us | 247.68 us | 301.47 us | 249.48 us | 286.15 us | 240.22 us | 271.76 us | 250.98 us | 459.55 us | 245.25 us | 1.02x | 1.01x | 0.97x | 0.97x | 0.80x | 0.96x | 0.84x | 0.88x | 0.96x | 0.52x | 0.98x |
| `lz_compress` | `idiomatic` | 301.80 us | 332.43 us | 303.72 us | 345.85 us | 537.33 us | 385.11 us | 463.52 us | 364.15 us | 369.92 us | 609.39 us | 822.80 us | 378.03 us | 1.21x | 1.10x | 1.20x | 1.05x | 0.68x | 0.95x | 0.79x | 0.98x | 0.60x | 0.44x | 0.96x |
| `lz_compress` | `optimized` | 243.75 us | 249.75 us | 245.45 us | 301.60 us | 441.72 us | 272.25 us | 272.95 us | 309.64 us | 267.57 us | 295.06 us | 434.35 us | 266.98 us | 1.27x | 1.24x | 1.26x | 1.03x | 0.70x | 1.14x | 1.13x | 1.16x | 1.05x | 0.71x | 1.16x |
| `expr_eval` | `idiomatic` | 453.64 us | 455.18 us | 443.21 us | 405.14 us | 822.21 us | 413.73 us | 693.38 us | 634.96 us | 478.42 us | 601.71 us | 820.72 us | 1.251 ms | 1.40x | 1.39x | 1.43x | 1.57x | 0.77x | 1.53x | 0.92x | 1.33x | 1.06x | 0.77x | 0.51x |
| `expr_eval` | `optimized` | 375.69 us | 408.51 us | 379.59 us | 414.63 us | 640.51 us | 420.73 us | 587.14 us | 455.66 us | 486.73 us | 576.32 us | 552.62 us | 536.63 us | 1.21x | 1.12x | 1.20x | 1.10x | 0.71x | 1.08x | 0.78x | 0.94x | 0.79x | 0.82x | 0.85x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 53.343 ms | 12.061 ms | 30.774 ms | 16.656 ms | 66.539 ms | 7.856 ms | 65.412 ms | 18.866 ms | 55.978 ms | 58.795 ms | 207.352 ms | 61.803 ms | 0.35x | 1.56x | 0.61x | 1.13x | 0.28x | 2.40x | 0.29x | 0.34x | 0.32x | 0.09x | 0.31x |
| `sort_u64` | `optimized` | 10.053 ms | 9.758 ms | 9.937 ms | 10.239 ms | 14.609 ms | 10.610 ms | 16.363 ms | 10.721 ms | 13.322 ms | 12.843 ms | 21.839 ms | 12.876 ms | 1.07x | 1.10x | 1.08x | 1.05x | 0.73x | 1.01x | 0.66x | 0.80x | 0.83x | 0.49x | 0.83x |
| `sort_u32` | `idiomatic` | 54.301 ms | 11.410 ms | 28.234 ms | 15.800 ms | 63.807 ms | 7.711 ms | 65.746 ms | 17.963 ms | 57.474 ms | 59.437 ms | 193.117 ms | 63.028 ms | 0.33x | 1.57x | 0.64x | 1.14x | 0.28x | 2.33x | 0.27x | 0.31x | 0.30x | 0.09x | 0.29x |
| `sort_u32` | `optimized` | 4.003 ms | 3.377 ms | 4.008 ms | 3.842 ms | 5.191 ms | 3.803 ms | 5.017 ms | 14.167 ms | 3.830 ms | 5.707 ms | 8.115 ms | 4.767 ms | 3.54x | 4.20x | 3.53x | 3.69x | 2.73x | 3.73x | 2.82x | 3.70x | 2.48x | 1.75x | 2.97x |
| `binary_search` | `idiomatic` | 10.532 ms | 10.489 ms | 10.666 ms | 10.460 ms | 16.710 ms | 10.533 ms | 11.053 ms | 11.016 ms | 12.032 ms | 11.746 ms | 12.795 ms | 11.591 ms | 1.05x | 1.05x | 1.03x | 1.05x | 0.66x | 1.05x | 1.00x | 0.92x | 0.94x | 0.86x | 0.95x |
| `binary_search` | `optimized` | 2.642 ms | 2.648 ms | 2.646 ms | 3.405 ms | 11.984 ms | 3.758 ms | 11.132 ms | 2.162 ms | 2.702 ms | 2.653 ms | 6.365 ms | 5.055 ms | 0.82x | 0.82x | 0.82x | 0.63x | 0.18x | 0.58x | 0.19x | 0.80x | 0.81x | 0.34x | 0.43x |
| `string_search` | `idiomatic` | 3.306 ms | 4.452 ms | 4.879 ms | 3.503 ms | 7.509 ms | 5.239 ms | 6.772 ms | 2.482 ms | 9.022 ms | 21.165 ms | 15.880 ms | 9.548 ms | 0.75x | 0.56x | 0.51x | 0.71x | 0.33x | 0.47x | 0.37x | 0.28x | 0.12x | 0.16x | 0.26x |
| `string_search` | `optimized` | 447.50 us | 404.09 us | 1.195 ms | 6.356 ms | 2.042 ms | 2.646 ms | 6.876 ms | 1.382 ms | 9.023 ms | 1.382 ms | 41.279 ms | 5.386 ms | 3.09x | 3.42x | 1.16x | 0.22x | 0.68x | 0.52x | 0.20x | 0.15x | 1.00x | 0.03x | 0.26x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 614.86 us | 777.06 us | 641.00 us | 748.58 us | 1.179 ms | 668.77 us | 1.255 ms | 773.42 us | 1.024 ms | 1.825 ms | 1.237 ms | 1.004 ms | 1.26x | 1.00x | 1.21x | 1.03x | 0.66x | 1.16x | 0.62x | 0.76x | 0.42x | 0.63x | 0.77x |
| `dijkstra` | `optimized` | 425.43 us | 421.99 us | 414.38 us | 444.61 us | 1.039 ms | 474.62 us | 1.032 ms | 249.92 us | 663.60 us | 655.33 us | 861.00 us | 703.40 us | 0.59x | 0.59x | 0.60x | 0.56x | 0.24x | 0.53x | 0.24x | 0.38x | 0.38x | 0.29x | 0.36x |
| `kruskal_mst` | `idiomatic` | 2.658 ms | 738.92 us | 1.777 ms | 996.57 us | 4.387 ms | 2.382 ms | 3.271 ms | 1.258 ms | 2.921 ms | 3.420 ms | 11.144 ms | 3.195 ms | 0.47x | 1.70x | 0.71x | 1.26x | 0.29x | 0.53x | 0.38x | 0.43x | 0.37x | 0.11x | 0.39x |
| `kruskal_mst` | `optimized` | 245.68 us | 225.12 us | 251.21 us | 262.92 us | 602.11 us | 288.88 us | 381.23 us | 306.18 us | 385.57 us | 356.16 us | 590.78 us | 323.95 us | 1.25x | 1.36x | 1.22x | 1.16x | 0.51x | 1.06x | 0.80x | 0.79x | 0.86x | 0.52x | 0.95x |
| `graph_scc_bfs` | `idiomatic` | 414.48 us | 487.61 us | 461.61 us | 452.46 us | 865.38 us | 475.82 us | 782.97 us | 606.54 us | 612.33 us | 1.281 ms | 1.036 ms | 625.26 us | 1.46x | 1.24x | 1.31x | 1.34x | 0.70x | 1.27x | 0.77x | 0.99x | 0.47x | 0.59x | 0.97x |
| `graph_scc_bfs` | `optimized` | 317.72 us | 337.89 us | 360.27 us | 365.39 us | 580.37 us | 375.97 us | 562.25 us | 357.00 us | 421.23 us | 458.43 us | 658.14 us | 412.20 us | 1.12x | 1.06x | 0.99x | 0.98x | 0.62x | 0.95x | 0.63x | 0.85x | 0.78x | 0.54x | 0.87x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.192 ms | 1.615 ms | 4.625 ms | 2.570 ms | 4.139 ms | 1.127 ms | 3.194 ms | 2.697 ms | 3.521 ms | 4.335 ms | 92.371 ms | 5.925 ms | 1.23x | 1.67x | 0.58x | 1.05x | 0.65x | 2.39x | 0.84x | 0.77x | 0.62x | 0.03x | 0.46x |
| `hashmap_u64` | `optimized` | 1.187 ms | 1.129 ms | 1.197 ms | 1.141 ms | 2.019 ms | 1.283 ms | 1.456 ms | 2.558 ms | 1.329 ms | 1.398 ms | 1.550 ms | 1.331 ms | 2.15x | 2.27x | 2.14x | 2.24x | 1.27x | 1.99x | 1.76x | 1.92x | 1.83x | 1.65x | 1.92x |
| `hashmap_str` | `idiomatic` | 411.38 us | 2.204 ms | 420.24 us | 299.93 us | 2.001 ms | 464.60 us | 1.179 ms | 793.39 us | 780.50 us | 1.033 ms | 25.091 ms | 1.350 ms | 1.93x | 0.36x | 1.89x | 2.65x | 0.40x | 1.71x | 0.67x | 1.02x | 0.77x | 0.03x | 0.59x |
| `hashmap_str` | `optimized` | 193.67 us | 174.59 us | 177.31 us | 195.99 us | 355.24 us | 179.18 us | 254.31 us | 175.92 us | 211.08 us | 215.11 us | 319.93 us | 204.42 us | 0.91x | 1.01x | 0.99x | 0.90x | 0.50x | 0.98x | 0.69x | 0.83x | 0.82x | 0.55x | 0.86x |
| `btree_ordered` | `stdlib` | 4.243 ms | 4.442 ms | 4.589 ms | 4.510 ms | 8.539 ms | 3.705 ms | 5.762 ms | 5.763 ms | 6.087 ms | 8.144 ms | 8.440 ms | 5.985 ms | 1.36x | 1.30x | 1.26x | 1.28x | 0.67x | 1.56x | 1.00x | 0.95x | 0.71x | 0.68x | 0.96x |
| `bitset_ops` | `idiomatic` | 2.097 ms | 1.601 ms | 3.083 ms | 2.099 ms | 4.180 ms | 1.608 ms | 4.068 ms | 1.093 ms | 4.785 ms | 5.229 ms | 6.476 ms | 3.967 ms | 0.52x | 0.68x | 0.35x | 0.52x | 0.26x | 0.68x | 0.27x | 0.23x | 0.21x | 0.17x | 0.28x |
| `bitset_ops` | `optimized` | 672.00 us | 658.24 us | 634.43 us | 644.28 us | 644.09 us | 561.68 us | 713.45 us | 6.84 us | 767.79 us | 707.05 us | 1.131 ms | 1.125 ms | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x | 0.01x |
| `lru_cache` | `stdlib` | 530.56 us | 813.70 us | 2.905 ms | 889.33 us | 995.50 us | 823.21 us | 1.242 ms | 1.108 ms | 910.40 us | 2.496 ms | 39.891 ms | 786.88 us | 2.09x | 1.36x | 0.38x | 1.25x | 1.11x | 1.35x | 0.89x | 1.22x | 0.44x | 0.03x | 1.41x |
| `fenwick_tree` | `stdlib` | 2.403 ms | 2.427 ms | 2.434 ms | 2.456 ms | 3.062 ms | 2.421 ms | 2.807 ms | 4.069 ms | 3.402 ms | 2.997 ms | 3.756 ms | 3.340 ms | 1.69x | 1.68x | 1.67x | 1.66x | 1.33x | 1.68x | 1.45x | 1.20x | 1.36x | 1.08x | 1.22x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 135.75 us | 482.05 us | 305.94 us | 141.17 us | 1.765 ms | 138.11 us | 31.571 ms | 208.50 us | 217.77 us | 925.27 us | 1.698 ms | 205.59 us | 1.54x | 0.43x | 0.68x | 1.48x | 0.12x | 1.51x | 0.01x | 0.96x | 0.23x | 0.12x | 1.01x |
| `lu_solve` | `optimized` | 126.93 us | 120.98 us | 127.28 us | 133.55 us | 229.58 us | 118.75 us | 29.569 ms | 317.63 us | 178.70 us | 203.28 us | 1.200 ms | 1.318 ms | 2.50x | 2.63x | 2.50x | 2.38x | 1.38x | 2.67x | 0.01x | 1.78x | 1.56x | 0.26x | 0.24x |
| `conv2d_blur` | `idiomatic` | 263.33 us | 256.90 us | 787.17 us | 273.94 us | 1.915 ms | 267.44 us | 1.806 ms | 271.89 us | 277.64 us | 3.828 ms | 8.156 ms | 1.437 ms | 1.03x | 1.06x | 0.35x | 0.99x | 0.14x | 1.02x | 0.15x | 0.98x | 0.07x | 0.03x | 0.19x |
| `conv2d_blur` | `optimized` | 192.58 us | 194.26 us | 189.72 us | 179.12 us | 277.62 us | 243.38 us | 1.273 ms | 215.95 us | 229.04 us | 356.89 us | 3.691 ms | 3.087 ms | 1.12x | 1.11x | 1.14x | 1.21x | 0.78x | 0.89x | 0.17x | 0.94x | 0.61x | 0.06x | 0.07x |
| `prefix_hist` | `idiomatic` | 484.60 us | 230.82 us | 608.74 us | 501.48 us | 985.98 us | 181.24 us | 427.59 us | 167.68 us | 400.19 us | 1.253 ms | 627.73 us | 353.22 us | 0.35x | 0.73x | 0.28x | 0.33x | 0.17x | 0.93x | 0.39x | 0.42x | 0.13x | 0.27x | 0.47x |
| `prefix_hist` | `optimized` | 120.58 us | 114.29 us | 150.28 us | 127.20 us | 850.38 us | 145.18 us | 207.50 us | 121.91 us | 135.98 us | 323.27 us | 1.531 ms | 5.060 ms | 1.01x | 1.07x | 0.81x | 0.96x | 0.14x | 0.84x | 0.59x | 0.90x | 0.38x | 0.08x | 0.02x |
| `monte_carlo_pi` | `idiomatic` | 4.276 ms | 4.340 ms | 4.341 ms | 4.343 ms | 12.107 ms | 4.342 ms | 193.068 ms | 4.468 ms | 4.728 ms | 7.246 ms | 12.300 ms | 4.711 ms | 1.04x | 1.03x | 1.03x | 1.03x | 0.37x | 1.03x | 0.02x | 0.95x | 0.62x | 0.36x | 0.95x |
| `monte_carlo_pi` | `optimized` | 1.299 ms | 2.286 ms | 1.290 ms | — | 2.300 ms | 2.233 ms | 6.612 ms | 2.124 ms | 4.726 ms | 2.641 ms | 39.738 ms | 29.451 ms | 1.63x | 0.93x | 1.65x | — | 0.92x | 0.95x | 0.32x | 0.45x | 0.80x | 0.05x | 0.07x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 2.621 ms | 2.621 ms | 2.620 ms | 2.620 ms | 2.623 ms | 2.622 ms | 2.648 ms | 2.510 ms | 2.317 ms | 3.391 ms | 3.396 ms | 3.282 ms | 0.96x | 0.96x | 0.96x | 0.96x | 0.96x | 0.96x | 0.95x | 1.08x | 0.74x | 0.74x | 0.76x |
| `crc32` | `optimized` | 321.59 us | 605.14 us | 322.15 us | 331.34 us | 402.39 us | 289.66 us | 482.65 us | 332.83 us | 492.83 us | 834.41 us | 638.17 us | 462.91 us | 1.03x | 0.55x | 1.03x | 1.00x | 0.83x | 1.15x | 0.69x | 0.68x | 0.40x | 0.52x | 0.72x |
| `xxhash64` | `idiomatic` | 71.75 us | 341.53 us | 71.72 us | 71.84 us | 378.69 us | 301.19 us | 374.88 us | 71.77 us | 71.78 us | 955.07 us | 1.068 ms | 77.67 us | 1.00x | 0.21x | 1.00x | 1.00x | 0.19x | 0.24x | 0.19x | 1.00x | 0.08x | 0.07x | 0.92x |
| `xxhash64` | `optimized` | 71.66 us | 71.65 us | 71.71 us | 71.88 us | 63.68 us | 71.79 us | 118.31 us | 71.85 us | 73.91 us | 560.19 us | 1.070 ms | 74.11 us | 1.00x | 1.00x | 1.00x | 1.00x | 1.13x | 1.00x | 0.61x | 0.97x | 0.13x | 0.07x | 0.97x |
| `varint_codec` | `idiomatic` | 1.275 ms | 1.308 ms | 1.268 ms | 1.380 ms | 1.881 ms | 1.506 ms | 1.417 ms | 1.605 ms | 1.408 ms | 1.594 ms | 1.899 ms | 1.525 ms | 1.26x | 1.23x | 1.27x | 1.16x | 0.85x | 1.07x | 1.13x | 1.14x | 1.01x | 0.85x | 1.05x |
| `varint_codec` | `optimized` | 935.47 us | 912.75 us | 997.28 us | 1.102 ms | 1.682 ms | 953.26 us | 1.362 ms | 1.228 ms | 1.296 ms | 1.315 ms | 2.837 ms | 1.204 ms | 1.31x | 1.35x | 1.23x | 1.11x | 0.73x | 1.29x | 0.90x | 0.95x | 0.93x | 0.43x | 1.02x |
| `utf8_count` | `idiomatic` | 218.03 us | 211.38 us | 216.00 us | 214.15 us | 384.83 us | 266.52 us | 342.97 us | 308.38 us | 286.04 us | 538.22 us | 703.75 us | 389.95 us | 1.41x | 1.46x | 1.43x | 1.44x | 0.80x | 1.16x | 0.90x | 1.08x | 0.57x | 0.44x | 0.79x |
| `utf8_count` | `optimized` | 71.97 us | 65.82 us | 57.91 us | 80.34 us | 177.54 us | 44.69 us | 199.17 us | 146.90 us | 284.81 us | 132.27 us | 3.386 ms | 368.45 us | 2.04x | 2.23x | 2.54x | 1.83x | 0.83x | 3.29x | 0.74x | 0.52x | 1.11x | 0.04x | 0.40x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 370.79 us | 436.65 us | 373.44 us | 199.28 us | 972.53 us | 436.08 us | 502.61 us | 61.08 us | 58.47 us | 886.40 us | 1.315 ms | 562.67 us | 0.16x | 0.14x | 0.16x | 0.31x | 0.06x | 0.14x | 0.12x | 1.04x | 0.07x | 0.05x | 0.11x |
| `knapsack_dp` | `optimized` | 64.07 us | 52.77 us | 63.86 us | 178.84 us | 641.20 us | 80.61 us | 357.49 us | 176.77 us | 50.36 us | 122.08 us | 679.67 us | 1.643 ms | 2.76x | 3.35x | 2.77x | 0.99x | 0.28x | 2.19x | 0.49x | 3.51x | 1.45x | 0.26x | 0.11x |
| `edit_distance` | `idiomatic` | 363.80 us | 362.56 us | 363.10 us | 362.82 us | 1.014 ms | 382.50 us | 1.138 ms | 374.79 us | 385.81 us | 865.29 us | 951.33 us | 564.85 us | 1.03x | 1.03x | 1.03x | 1.03x | 0.37x | 0.98x | 0.33x | 0.97x | 0.43x | 0.39x | 0.66x |
| `edit_distance` | `optimized` | 18.65 us | 19.25 us | 19.07 us | 19.06 us | 20.98 us | 18.63 us | 20.19 us | 17.39 us | 17.43 us | 17.96 us | 25.41 us | 18.24 us | 0.93x | 0.90x | 0.91x | 0.91x | 0.83x | 0.93x | 0.86x | 1.00x | 0.97x | 0.68x | 0.95x |
| `nqueens_bt` | `idiomatic` | 33.554 ms | 33.790 ms | 33.858 ms | 33.623 ms | 47.997 ms | 33.713 ms | 44.405 ms | 43.608 ms | 41.186 ms | 46.991 ms | 50.860 ms | 45.905 ms | 1.30x | 1.29x | 1.29x | 1.30x | 0.91x | 1.29x | 0.98x | 1.06x | 0.93x | 0.86x | 0.95x |
| `nqueens_bt` | `optimized` | 2.132 ms | 2.163 ms | 2.166 ms | — | 2.233 ms | 2.196 ms | 2.644 ms | 2.391 ms | 2.673 ms | 2.443 ms | 2.621 ms | 3.708 ms | 1.12x | 1.11x | 1.10x | — | 1.07x | 1.09x | 0.90x | 0.89x | 0.98x | 0.91x | 0.64x |
| `astar_grid` | `idiomatic` | 1.488 ms | 1.186 ms | 1.490 ms | 1.540 ms | 2.068 ms | 1.375 ms | 3.390 ms | 2.101 ms | 2.264 ms | 2.760 ms | 5.546 ms | 3.156 ms | 1.41x | 1.77x | 1.41x | 1.36x | 1.02x | 1.53x | 0.62x | 0.93x | 0.76x | 0.38x | 0.67x |
| `astar_grid` | `optimized` | 951.50 us | 929.71 us | 929.80 us | 995.43 us | 2.081 ms | 1.006 ms | 2.219 ms | 646.27 us | 1.350 ms | 1.481 ms | 1.947 ms | 1.428 ms | 0.68x | 0.70x | 0.70x | 0.65x | 0.31x | 0.64x | 0.29x | 0.48x | 0.44x | 0.33x | 0.45x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 3.022 ms | 3.133 ms | 2.856 ms | 3.077 ms | 4.147 ms | 2.862 ms | 3.369 ms | 3.415 ms | 3.279 ms | 4.322 ms | 4.228 ms | 3.667 ms | 1.13x | 1.09x | 1.20x | 1.11x | 0.82x | 1.19x | 1.01x | 1.04x | 0.79x | 0.81x | 0.93x |
| `huffman_codec` | `optimized` | 579.32 us | 568.96 us | 599.00 us | 582.56 us | 741.13 us | 585.87 us | 841.25 us | 525.63 us | 617.39 us | 717.25 us | 925.93 us | 616.78 us | 0.91x | 0.92x | 0.88x | 0.90x | 0.71x | 0.90x | 0.62x | 0.85x | 0.73x | 0.57x | 0.85x |
| `hex_codec` | `idiomatic` | 1.300 ms | 1.746 ms | 1.636 ms | 459.35 us | 5.208 ms | 462.02 us | 4.587 ms | 4.255 ms | 3.829 ms | 7.107 ms | 6.383 ms | 5.118 ms | 3.27x | 2.44x | 2.60x | 9.26x | 0.82x | 9.21x | 0.93x | 1.11x | 0.60x | 0.67x | 0.83x |
| `hex_codec` | `optimized` | 336.48 us | 391.31 us | 413.08 us | 336.56 us | 1.076 ms | 334.32 us | 678.35 us | 383.51 us | 311.00 us | 1.402 ms | 1.616 ms | 614.29 us | 1.14x | 0.98x | 0.93x | 1.14x | 0.36x | 1.15x | 0.57x | 1.23x | 0.27x | 0.24x | 0.62x |
| `glob_match` | `idiomatic` | 83.241 ms | 110.568 ms | 96.370 ms | 124.886 ms | 188.269 ms | 114.868 ms | 135.745 ms | 61.133 ms | 70.025 ms | 218.985 ms | 263.596 ms | 127.586 ms | 0.73x | 0.55x | 0.63x | 0.49x | 0.32x | 0.53x | 0.45x | 0.87x | 0.28x | 0.23x | 0.48x |
| `glob_match` | `optimized` | 1.409 ms | 1.470 ms | 1.429 ms | 1.839 ms | 2.111 ms | 1.764 ms | 2.314 ms | 369.30 us | 1.983 ms | 3.761 ms | 4.276 ms | 1.934 ms | 0.26x | 0.25x | 0.26x | 0.20x | 0.17x | 0.21x | 0.16x | 0.19x | 0.10x | 0.09x | 0.19x |
| `ip_cidr_match` | `idiomatic` | 3.124 ms | 5.920 ms | 5.544 ms | 5.767 ms | 8.669 ms | 6.809 ms | 7.884 ms | 5.975 ms | 5.487 ms | 7.379 ms | 8.928 ms | 6.111 ms | 1.91x | 1.01x | 1.08x | 1.04x | 0.69x | 0.88x | 0.76x | 1.09x | 0.81x | 0.67x | 0.98x |
| `ip_cidr_match` | `optimized` | 252.45 us | 270.43 us | 278.30 us | 255.47 us | 320.33 us | 272.94 us | 389.65 us | 251.46 us | 300.02 us | 394.85 us | 416.44 us | 268.29 us | 1.00x | 0.93x | 0.90x | 0.98x | 0.79x | 0.92x | 0.65x | 0.84x | 0.64x | 0.60x | 0.94x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.816 ms | 1.646 ms | 2.789 ms | 1.907 ms | 5.234 ms | 4.014 ms | 4.712 ms | 2.173 ms | 4.108 ms | 4.814 ms | 13.538 ms | 4.436 ms | 0.57x | 1.32x | 0.78x | 1.14x | 0.42x | 0.54x | 0.46x | 0.53x | 0.45x | 0.16x | 0.49x |
| `convex_hull` | `optimized` | 209.57 us | 209.51 us | 209.73 us | 210.03 us | 221.82 us | 212.44 us | 246.43 us | 123.51 us | 305.96 us | 320.09 us | 733.45 us | 309.48 us | 0.59x | 0.59x | 0.59x | 0.59x | 0.56x | 0.58x | 0.50x | 0.40x | 0.39x | 0.17x | 0.40x |
| `aabb_broadphase` | `idiomatic` | 2.544 ms | 2.734 ms | 2.570 ms | 2.522 ms | 4.784 ms | 2.645 ms | 8.027 ms | 516.00 us | 8.330 ms | 5.590 ms | 6.000 ms | 7.655 ms | 0.20x | 0.19x | 0.20x | 0.20x | 0.11x | 0.20x | 0.06x | 0.06x | 0.09x | 0.09x | 0.07x |
| `aabb_broadphase` | `optimized` | 28.99 us | 45.66 us | 29.54 us | 28.63 us | 59.84 us | 31.20 us | 74.71 us | 21.58 us | 51.21 us | 80.93 us | 88.58 us | 55.78 us | 0.74x | 0.47x | 0.73x | 0.75x | 0.36x | 0.69x | 0.29x | 0.42x | 0.27x | 0.24x | 0.39x |
| `kdtree_nn` | `idiomatic` | 33.601 ms | 41.360 ms | 41.885 ms | 31.672 ms | 60.513 ms | 40.969 ms | 53.797 ms | 42.938 ms | 43.637 ms | 57.834 ms | 92.608 ms | 48.881 ms | 1.28x | 1.04x | 1.03x | 1.36x | 0.71x | 1.05x | 0.80x | 0.98x | 0.74x | 0.46x | 0.88x |
| `kdtree_nn` | `optimized` | 1.541 ms | 1.567 ms | 1.476 ms | 1.597 ms | 2.964 ms | 1.558 ms | 2.955 ms | 781.17 us | 2.041 ms | 2.075 ms | 2.970 ms | 1.823 ms | 0.51x | 0.50x | 0.53x | 0.49x | 0.26x | 0.50x | 0.26x | 0.38x | 0.38x | 0.26x | 0.43x |
| `triangle_raster` | `idiomatic` | 2.039 ms | 2.024 ms | 2.047 ms | 2.010 ms | 4.955 ms | 1.946 ms | 4.904 ms | 2.413 ms | 2.463 ms | 2.611 ms | 19.264 ms | 2.438 ms | 1.18x | 1.19x | 1.18x | 1.20x | 0.49x | 1.24x | 0.49x | 0.98x | 0.92x | 0.13x | 0.99x |
| `triangle_raster` | `optimized` | 485.03 us | 485.32 us | 542.58 us | 688.67 us | 1.425 ms | 538.79 us | 2.352 ms | 814.35 us | 2.370 ms | 788.22 us | 12.960 ms | 10.479 ms | 1.68x | 1.68x | 1.50x | 1.18x | 0.57x | 1.51x | 0.35x | 0.34x | 1.03x | 0.06x | 0.08x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 3.024 ms | 3.037 ms | 3.036 ms | 3.036 ms | 1.649 ms | 3.018 ms | 2.155 ms | 1.534 ms | 2.256 ms | 3.442 ms | 5.320 ms | 1.618 ms | 0.51x | 0.51x | 0.51x | 0.51x | 0.93x | 0.51x | 0.71x | 0.68x | 0.45x | 0.29x | 0.95x |
| `bigint_mul` | `optimized` | 569.65 us | 573.46 us | 576.04 us | 556.92 us | 898.72 us | 889.00 us | 1.082 ms | 456.28 us | 553.77 us | 830.65 us | 1.685 ms | 771.84 us | 0.80x | 0.80x | 0.79x | 0.82x | 0.51x | 0.51x | 0.42x | 0.82x | 0.55x | 0.27x | 0.59x |
| `game_of_life` | `idiomatic` | 15.509 ms | 30.241 ms | 22.843 ms | 8.140 ms | 27.877 ms | 17.062 ms | 35.039 ms | 15.993 ms | 997.57 us | 31.765 ms | 64.789 ms | 17.134 ms | 1.03x | 0.53x | 0.70x | 1.96x | 0.57x | 0.94x | 0.46x | 16.03x | 0.50x | 0.25x | 0.93x |
| `game_of_life` | `optimized` | 264.78 us | 247.84 us | 260.94 us | 284.35 us | 309.45 us | 294.22 us | 517.48 us | 138.81 us | 138.81 us | 472.29 us | 396.68 us | 310.15 us | 0.52x | 0.56x | 0.53x | 0.49x | 0.45x | 0.47x | 0.27x | 1.00x | 0.29x | 0.35x | 0.45x |
| `sparse_spmv` | `idiomatic` | 2.593 ms | 3.722 ms | 2.598 ms | 2.633 ms | 7.011 ms | 3.192 ms | 209.532 ms | 3.507 ms | 2.952 ms | 7.353 ms | 5.771 ms | 2.967 ms | 1.35x | 0.94x | 1.35x | 1.33x | 0.50x | 1.10x | 0.02x | 1.19x | 0.48x | 0.61x | 1.18x |
| `sparse_spmv` | `optimized` | 872.19 us | 829.67 us | 831.71 us | 935.47 us | 2.737 ms | 1.099 ms | 190.573 ms | 179.50 us | 1.255 ms | 1.176 ms | 14.936 ms | 20.177 ms | 0.21x | 0.22x | 0.22x | 0.19x | 0.07x | 0.16x | 0.00x | 0.14x | 0.15x | 0.01x | 0.01x |
| `bloom_filter` | `idiomatic` | 1.503 ms | 1.689 ms | 1.822 ms | 1.832 ms | 2.672 ms | 1.480 ms | 2.516 ms | 797.11 us | 806.50 us | 2.131 ms | 2.083 ms | 1.775 ms | 0.53x | 0.47x | 0.44x | 0.44x | 0.30x | 0.54x | 0.32x | 0.99x | 0.37x | 0.38x | 0.45x |
| `bloom_filter` | `optimized` | 584.75 us | 568.02 us | 557.54 us | 548.27 us | 800.30 us | 600.24 us | 1.174 ms | 794.84 us | 861.94 us | 919.25 us | 1.029 ms | 738.95 us | 1.36x | 1.40x | 1.43x | 1.45x | 0.99x | 1.32x | 0.68x | 0.92x | 0.86x | 0.77x | 1.08x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 1.005 ms | 925.25 us | 949.90 us | 933.70 us | 1.466 ms | 942.79 us | 966.90 us | 993.55 us | 1.142 ms | 1.440 ms | 1.363 ms | 1.095 ms | 0.99x | 1.07x | 1.05x | 1.06x | 0.68x | 1.05x | 1.03x | 0.87x | 0.69x | 0.73x | 0.91x |
| `aho_corasick` | `optimized` | 270.73 us | 318.66 us | 304.44 us | 307.33 us | 560.11 us | 315.40 us | 309.10 us | 323.93 us | 299.32 us | 347.27 us | 405.65 us | 349.97 us | 1.20x | 1.02x | 1.06x | 1.05x | 0.58x | 1.03x | 1.05x | 1.08x | 0.93x | 0.80x | 0.93x |
| `suffix_array` | `idiomatic` | 623.18 us | 750.25 us | 659.76 us | 823.41 us | 1.375 ms | 796.32 us | 1.512 ms | 917.88 us | 1.019 ms | 1.920 ms | 2.260 ms | 980.14 us | 1.47x | 1.22x | 1.39x | 1.11x | 0.67x | 1.15x | 0.61x | 0.90x | 0.48x | 0.41x | 0.94x |
| `suffix_array` | `optimized` | 501.44 us | 514.57 us | 520.38 us | 500.69 us | 1.099 ms | 556.99 us | 1.039 ms | 650.09 us | 772.39 us | 829.59 us | 913.09 us | 742.78 us | 1.30x | 1.26x | 1.25x | 1.30x | 0.59x | 1.17x | 0.63x | 0.84x | 0.78x | 0.71x | 0.88x |
| `regex_nfa` | `idiomatic` | 3.898 ms | 3.935 ms | 3.915 ms | 4.392 ms | 9.156 ms | 3.994 ms | 5.568 ms | 9.390 ms | 5.771 ms | 34.116 ms | 65.783 ms | 12.602 ms | 2.41x | 2.39x | 2.40x | 2.14x | 1.03x | 2.35x | 1.69x | 1.63x | 0.28x | 0.14x | 0.75x |
| `regex_nfa` | `optimized` | 615.79 us | 620.21 us | 615.04 us | 600.54 us | 739.45 us | 700.81 us | 801.83 us | 574.96 us | 574.88 us | 630.74 us | 771.00 us | 580.24 us | 0.93x | 0.93x | 0.93x | 0.96x | 0.78x | 0.82x | 0.72x | 1.00x | 0.91x | 0.75x | 0.99x |
| `sat_dpll` | `idiomatic` | 6.721 ms | 6.426 ms | 6.592 ms | 6.581 ms | 10.950 ms | 7.754 ms | 9.581 ms | 7.677 ms | 7.657 ms | 10.566 ms | 11.577 ms | 8.524 ms | 1.14x | 1.19x | 1.16x | 1.17x | 0.70x | 0.99x | 0.80x | 1.00x | 0.73x | 0.66x | 0.90x |
| `sat_dpll` | `optimized` | 1.196 ms | 1.165 ms | 1.185 ms | 1.297 ms | 1.724 ms | 1.228 ms | 1.352 ms | 1.461 ms | 1.437 ms | 1.498 ms | 1.728 ms | 1.638 ms | 1.22x | 1.25x | 1.23x | 1.13x | 0.85x | 1.19x | 1.08x | 1.02x | 0.98x | 0.85x | 0.89x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 429.83 us | 518.19 us | 521.83 us | 667.50 us | 2.246 ms | 682.06 us | 81.071 ms | 740.85 us | 876.91 us | 6.791 ms | 4.530 ms | 1.358 ms | 1.72x | 1.43x | 1.42x | 1.11x | 0.33x | 1.09x | 0.01x | 0.84x | 0.11x | 0.16x | 0.55x |
| `bilateral_grid` | `optimized` | 447.00 us | 446.78 us | 446.81 us | 422.00 us | 1.986 ms | 490.02 us | 1.277 ms | 704.62 us | 821.00 us | 883.69 us | 2.500 ms | 1.144 ms | 1.58x | 1.58x | 1.58x | 1.67x | 0.35x | 1.44x | 0.55x | 0.86x | 0.80x | 0.28x | 0.62x |
| `camera_pipe` | `idiomatic` | 1.164 ms | 1.316 ms | 1.577 ms | 1.811 ms | 6.892 ms | 1.579 ms | 6.761 ms | 4.756 ms | 2.428 ms | 9.974 ms | 20.412 ms | 3.462 ms | 4.08x | 3.61x | 3.02x | 2.63x | 0.69x | 3.01x | 0.70x | 1.96x | 0.48x | 0.23x | 1.37x |
| `camera_pipe` | `optimized` | 1.141 ms | 1.123 ms | 1.586 ms | 1.584 ms | 6.023 ms | 1.316 ms | 5.605 ms | 3.915 ms | 1.589 ms | 9.140 ms | 13.045 ms | 2.646 ms | 3.43x | 3.49x | 2.47x | 2.47x | 0.65x | 2.97x | 0.70x | 2.46x | 0.43x | 0.30x | 1.48x |
| `nl_means` | `idiomatic` | 1.324 ms | 1.763 ms | 1.843 ms | 1.839 ms | 4.258 ms | 1.738 ms | 276.603 ms | 1.586 ms | 2.266 ms | 14.478 ms | 18.820 ms | 2.252 ms | 1.20x | 0.90x | 0.86x | 0.86x | 0.37x | 0.91x | 0.01x | 0.70x | 0.11x | 0.08x | 0.70x |
| `nl_means` | `optimized` | 850.71 us | 856.35 us | 877.69 us | 892.19 us | 1.566 ms | 987.29 us | 197.077 ms | 919.44 us | 928.94 us | 1.432 ms | 12.993 ms | 10.524 ms | 1.08x | 1.07x | 1.05x | 1.03x | 0.59x | 0.93x | 0.00x | 0.99x | 0.64x | 0.07x | 0.09x |
| `jacobi_2d` | `idiomatic` | 1.464 ms | 1.549 ms | 2.618 ms | 1.543 ms | 4.167 ms | 1.552 ms | 269.838 ms | 1.623 ms | 1.559 ms | 10.915 ms | 17.250 ms | 4.882 ms | 1.11x | 1.05x | 0.62x | 1.05x | 0.39x | 1.05x | 0.01x | 1.04x | 0.15x | 0.09x | 0.33x |
| `jacobi_2d` | `optimized` | 1.421 ms | 1.369 ms | 1.355 ms | 1.289 ms | 3.052 ms | 1.238 ms | 269.243 ms | 1.604 ms | 1.624 ms | 2.944 ms | 25.867 ms | 25.687 ms | 1.13x | 1.17x | 1.18x | 1.24x | 0.53x | 1.30x | 0.01x | 0.99x | 0.54x | 0.06x | 0.06x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 323.87 us | 327.88 us | 327.72 us | 359.04 us | 1.418 ms | 389.91 us | 1.608 ms | 677.27 us | 418.55 us | 4.176 ms | 9.454 ms | 993.90 us | 2.09x | 2.07x | 2.07x | 1.89x | 0.48x | 1.74x | 0.42x | 1.62x | 0.16x | 0.07x | 0.68x |
| `blake3` | `optimized` | 155.07 us | 164.65 us | 113.59 us | 320.28 us | 924.56 us | 161.03 us | 863.97 us | 550.37 us | 417.74 us | 2.495 ms | 18.824 ms | 2.678 ms | 3.55x | 3.34x | 4.85x | 1.72x | 0.60x | 3.42x | 0.64x | 1.32x | 0.22x | 0.03x | 0.21x |
| `bedcov` | `idiomatic` | 5.471 ms | 5.723 ms | 5.681 ms | 5.553 ms | 6.366 ms | 5.698 ms | 8.844 ms | 6.748 ms | 9.710 ms | 8.266 ms | 20.806 ms | 13.587 ms | 1.23x | 1.18x | 1.19x | 1.22x | 1.06x | 1.18x | 0.76x | 0.69x | 0.82x | 0.32x | 0.50x |
| `bedcov` | `optimized` | 3.994 ms | 4.263 ms | 4.193 ms | 4.179 ms | 5.411 ms | 4.152 ms | 6.334 ms | 5.623 ms | 5.332 ms | 5.397 ms | 6.444 ms | 5.274 ms | 1.41x | 1.32x | 1.34x | 1.35x | 1.04x | 1.35x | 0.89x | 1.05x | 1.04x | 0.87x | 1.07x |
| `gorilla` | `idiomatic` | 1.001 ms | 1.035 ms | 1.079 ms | 1.022 ms | 2.633 ms | 1.059 ms | 4.693 ms | 1.710 ms | 1.573 ms | 3.961 ms | 4.076 ms | 1.264 ms | 1.71x | 1.65x | 1.58x | 1.67x | 0.65x | 1.61x | 0.36x | 1.09x | 0.43x | 0.42x | 1.35x |
| `gorilla` | `optimized` | 818.62 us | 828.41 us | 799.41 us | 864.06 us | 1.868 ms | 842.89 us | 3.055 ms | 1.196 ms | 1.119 ms | 1.770 ms | 2.093 ms | 1.138 ms | 1.46x | 1.44x | 1.50x | 1.38x | 0.64x | 1.42x | 0.39x | 1.07x | 0.68x | 0.57x | 1.05x |
| `fannkuch_redux` | `idiomatic` | 1.563 ms | 1.318 ms | 1.479 ms | 1.278 ms | 2.084 ms | 1.079 ms | 1.621 ms | 1.436 ms | 1.507 ms | 1.665 ms | 2.109 ms | 1.843 ms | 0.92x | 1.09x | 0.97x | 1.12x | 0.69x | 1.33x | 0.89x | 0.95x | 0.86x | 0.68x | 0.78x |
| `fannkuch_redux` | `optimized` | 911.69 us | 898.85 us | 891.69 us | 838.88 us | 1.049 ms | 925.86 us | 1.072 ms | 1.116 ms | 994.36 us | 1.094 ms | 1.467 ms | 1.251 ms | 1.22x | 1.24x | 1.25x | 1.33x | 1.06x | 1.21x | 1.04x | 1.12x | 1.02x | 0.76x | 0.89x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dewdrop Rust | Dewdrop Zig | Dewdrop K1 | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C | Dew / Dewdrop Rust | Dew / Dewdrop Zig | Dew / Dewdrop K1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 1.030 ms | 1.408 ms | 1.001 ms | 1.242 ms | 5.658 ms | 1.315 ms | 4.529 ms | 2.757 ms | 1.524 ms | 4.204 ms | 4.836 ms | 3.028 ms | 2.68x | 1.96x | 2.75x | 2.22x | 0.49x | 2.10x | 0.61x | 1.81x | 0.66x | 0.57x | 0.91x |
| `richards` | `optimized` | 916.12 us | 919.74 us | 864.24 us | 1.022 ms | 1.453 ms | 948.60 us | 1.333 ms | 1.544 ms | 1.367 ms | 1.979 ms | 2.372 ms | 1.688 ms | 1.69x | 1.68x | 1.79x | 1.51x | 1.06x | 1.63x | 1.16x | 1.13x | 0.78x | 0.65x | 0.91x |
| `havlak` | `idiomatic` | 894.77 us | 1.073 ms | 1.012 ms | 418.21 us | 1.583 ms | 1.183 ms | 1.350 ms | 876.92 us | 1.811 ms | 2.450 ms | 7.923 ms | 1.573 ms | 0.98x | 0.82x | 0.87x | 2.10x | 0.55x | 0.74x | 0.65x | 0.48x | 0.36x | 0.11x | 0.56x |
| `havlak` | `optimized` | 380.31 us | 373.71 us | 384.91 us | 457.44 us | 1.340 ms | 460.91 us | 694.33 us | 670.76 us | 596.50 us | 690.05 us | 737.33 us | 603.48 us | 1.76x | 1.79x | 1.74x | 1.47x | 0.50x | 1.46x | 0.97x | 1.12x | 0.97x | 0.91x | 1.11x |
| `conjugate_gradient` | `idiomatic` | 2.735 ms | 3.520 ms | 2.848 ms | 3.031 ms | 6.082 ms | 3.011 ms | 162.911 ms | 2.892 ms | 2.973 ms | 5.745 ms | 5.728 ms | 2.903 ms | 1.06x | 0.82x | 1.02x | 0.95x | 0.48x | 0.96x | 0.02x | 0.97x | 0.50x | 0.50x | 1.00x |
| `conjugate_gradient` | `optimized` | 2.315 ms | 2.445 ms | 2.465 ms | 2.939 ms | 4.753 ms | 2.829 ms | 171.001 ms | 2.790 ms | 2.653 ms | 2.699 ms | 4.996 ms | 5.478 ms | 1.21x | 1.14x | 1.13x | 0.95x | 0.59x | 0.99x | 0.02x | 1.05x | 1.03x | 0.56x | 0.51x |
| `factor_rho` | `idiomatic` | 3.618 ms | 3.693 ms | 3.658 ms | 4.301 ms | 3.972 ms | 3.666 ms | 4.218 ms | 3.862 ms | 3.958 ms | 4.049 ms | 4.216 ms | 4.032 ms | 1.07x | 1.05x | 1.06x | 0.90x | 0.97x | 1.05x | 0.92x | 0.98x | 0.95x | 0.92x | 0.96x |
| `factor_rho` | `optimized` | 1.547 ms | 1.535 ms | 1.519 ms | 1.912 ms | 1.995 ms | 1.551 ms | 2.448 ms | 1.646 ms | 1.721 ms | 2.155 ms | 1.932 ms | 1.668 ms | 1.06x | 1.07x | 1.08x | 0.86x | 0.83x | 1.06x | 0.67x | 0.96x | 0.76x | 0.85x | 0.99x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc, dew_rs, dew_zig, dew_k1).
