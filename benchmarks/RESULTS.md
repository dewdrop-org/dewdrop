# Dewdrop Benchmark Results

Languages: c, rust, zig, goose, faun, blood, ultra, dew, dew_cc. Suites: 01_float_sci, 02_int_crypto, 03_parsing_codecs, 04_sorting_search, 05_graphs, 06_stdlib_collections, 07_numerical_linalg, 08_codecs_hashing, 09_dp_search, 10_text_encoding, 11_geometry_spatial, 12_math_sim, 13_automata_sat, 14_image_halide, 15_crypto_combinatorics, 16_runtime_dispatch.

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.7 (https://github.com/conda-forge/clangdev-feedstock cd9c8ad0adf2df63cc4dc1af6b42442fb303bcb6)` (`-O3 -march=x86-64-v3 -fno-math-errno -lm`)
- **Rust**: `rustc 1.100.1 (20ddd0171 2026-11-25)` (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`)
- **Zig**: `0.17.1` (`zig build-exe -OReleaseFast -mcpu=x86_64_v3`)
- **Goose**: `goose v2026.6 (runtime 7dae532b125a)` (`goose build -O2`, upstream release)
- **Faun**: `faun 0.1.0` (`faun build --target=x86_64-linux --level=x86-64-v3`)
- **Blood**: `blood 0.0.19 (#5e13f0cd, store vintage #c0ae8ad1)` (`blood build --release --opt 3`, `BLOOD_CPU=x86-64-v3`)
- **UltraLang**: `ultralang v0.83.0` (`ultrac build --native --target linux-x86_64`, zero-libc, soft-float `std/float64`)
- **Dewdrop**: Self-hosted `build/dewdrop-dew --target=x86_64` (x86-64-v3, static zero-libc Linux binary)
- **Dewdrop C**: Self-hosted `build/dew cc -O3 --target=x86_64 --os=linux` (C99 + `<immintrin.h>` AVX2/FMA direct-to-SSA + pure-Dew libc, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians over cases where both languages produced matching checksums and nonzero medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 131 | 0.9421× | 49 |
| Rust | 131 | 0.9077× | 55 |
| Zig | 131 | 0.8619× | 58 |
| Upstream Goose | 131 | 0.7814× | 80 |
| Faun | 131 | 0.4207× | 125 |
| Blood | 131 | 0.8764× | 70 |
| UltraLang | 131 | 0.1616× | 129 |
| Dewdrop C (`dew cc`) | 131 | 0.9042× | 85 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 131 | 1.00x | 1.04x | 1.09x | 1.21x | 2.24x | 1.07x | 5.83x | 0.94x | 1.04x |
| Idiomatic / Stdlib | 67 | 1.00x | 1.07x | 1.19x | 1.07x | 2.10x | 1.01x | 5.29x | 0.88x | 0.92x |
| Best-Case Optimized | 64 | 1.00x | 1.01x | 1.00x | 1.37x | 2.40x | 1.15x | 6.45x | 1.01x | 1.18x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.08x | 1.04x | 1.33x | 1.63x | 1.14x | 240.55x | 0.70x | 0.76x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.99x | 1.09x | 1.22x | 2.18x | 1.18x | 10.40x | 1.03x | 1.16x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 0.97x | 1.13x | 1.99x | 1.19x | 2.08x | 1.12x | 1.29x |
| Sorting & Substring Search | 8 | 1.00x | 0.74x | 1.00x | 1.05x | 2.19x | 0.80x | 2.77x | 0.60x | 1.36x |
| Graph Algorithms | 6 | 1.00x | 1.01x | 1.20x | 1.09x | 2.76x | 1.18x | 2.90x | 1.05x | 1.52x |
| Standard Library & Data Structures | 9 | 1.00x | 1.06x | 1.34x | 1.16x | 2.20x | 0.96x | 1.84x | 0.96x | 1.06x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.14x | 1.52x | 1.40x | 3.62x | 0.98x | 23.09x | 0.83x | 1.17x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.30x | 1.02x | 1.45x | 2.29x | 1.31x | 2.60x | 1.04x | 1.04x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.96x | 1.02x | 1.04x | 1.88x | 1.10x | 2.45x | 0.81x | 0.84x |
| Compression, Hex Codecs, Wildcards & IP Routing | 8 | 1.00x | 1.09x | 0.98x | 1.04x | 1.99x | 0.95x | 1.85x | 0.78x | 0.66x |
| Computational Geometry, Spatial Indexing & Rasterization | 8 | 1.00x | 1.03x | 1.15x | 1.08x | 2.05x | 1.16x | 2.55x | 0.64x | 0.91x |
| Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters | 8 | 1.00x | 1.16x | 1.05x | 1.57x | 2.56x | 1.29x | 9.98x | 0.93x | 0.65x |
| Automata, Suffix Arrays, Regex NFA & 3-SAT | 8 | 1.00x | 1.02x | 1.00x | 1.01x | 1.83x | 1.00x | 1.84x | 1.24x | 1.16x |
| Halide Image Pipelines & 2D Stencils | 8 | 1.00x | 0.95x | 1.26x | 1.67x | 3.30x | 1.01x | 45.37x | 1.17x | 1.23x |
| BLAKE3, Interval Trees, Gorilla Compression & Combinatorics | 8 | 1.00x | 1.01x | 1.01x | 1.17x | 2.28x | 0.97x | 3.11x | 1.30x | 1.24x |
| Schedulers, Loop Nesting, Conjugate Gradient & Factorization | 8 | 1.00x | 1.11x | 1.03x | 1.07x | 2.22x | 1.11x | 6.35x | 1.36x | 1.23x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Zig Build / Size | Goose Build / Size | Faun Build / Size | Blood Build / Size | UltraLang Build / Size | Dewdrop Build / Size | Dewdrop C Build / Size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `01_float_sci` | 408 ms / 41.2 KiB | 2298 ms / 1998.7 KiB | 749 ms / 1219.2 KiB | 546 ms / 111.5 KiB | 273 ms / 65.0 KiB | 8 ms / 226.2 KiB | 15 ms / 112.1 KiB | 16 ms / 226.1 KiB | 32 ms / 143.4 KiB |
| `02_int_crypto` | 453 ms / 33.3 KiB | 2086 ms / 1971.9 KiB | 703 ms / 1191.1 KiB | 510 ms / 99.2 KiB | 294 ms / 76.9 KiB | 8 ms / 222.2 KiB | 15 ms / 114.9 KiB | 20 ms / 206.1 KiB | 40 ms / 131.8 KiB |
| `03_parsing_codecs` | 402 ms / 33.7 KiB | 2140 ms / 1990.6 KiB | 1479 ms / 1425.0 KiB | 637 ms / 99.5 KiB | 246 ms / 82.7 KiB | 8 ms / 246.2 KiB | 7 ms / 68.1 KiB | 26 ms / 226.1 KiB | 33 ms / 127.6 KiB |
| `04_sorting_search` | 369 ms / 29.6 KiB | 2314 ms / 1983.4 KiB | 957 ms / 1215.1 KiB | 510 ms / 95.8 KiB | 153 ms / 64.3 KiB | 8 ms / 310.2 KiB | 6 ms / 51.2 KiB | 100 ms / 437.2 KiB | 27 ms / 115.6 KiB |
| `05_graphs` | 201 ms / 33.3 KiB | 1998 ms / 1969.4 KiB | 786 ms / 1231.3 KiB | 612 ms / 95.0 KiB | 155 ms / 59.4 KiB | 9 ms / 242.2 KiB | 5 ms / 46.3 KiB | 30 ms / 270.1 KiB | 30 ms / 119.5 KiB |
| `06_stdlib_collections` | 436 ms / 33.7 KiB | 2386 ms / 2002.2 KiB | 1112 ms / 1268.1 KiB | 716 ms / 99.5 KiB | 232 ms / 106.5 KiB | 12 ms / 226.2 KiB | 7 ms / 63.6 KiB | 24 ms / 234.1 KiB | 37 ms / 131.6 KiB |
| `07_numerical_linalg` | 406 ms / 33.7 KiB | 2117 ms / 1977.2 KiB | 666 ms / 1168.8 KiB | 430 ms / 95.3 KiB | 197 ms / 49.9 KiB | 8 ms / 226.2 KiB | 11 ms / 83.4 KiB | 15 ms / 202.1 KiB | 33 ms / 123.5 KiB |
| `08_codecs_hashing` | 340 ms / 25.2 KiB | 2129 ms / 1972.7 KiB | 572 ms / 1136.4 KiB | 403 ms / 87.1 KiB | 182 ms / 45.5 KiB | 7 ms / 214.2 KiB | 4 ms / 47.2 KiB | 13 ms / 186.1 KiB | 31 ms / 115.4 KiB |
| `09_dp_search` | 368 ms / 33.6 KiB | 2089 ms / 1978.1 KiB | 731 ms / 1157.5 KiB | 495 ms / 91.2 KiB | 181 ms / 60.8 KiB | 7 ms / 214.2 KiB | 4 ms / 45.3 KiB | 14 ms / 190.1 KiB | 28 ms / 119.6 KiB |
| `10_text_encoding` | 277 ms / 38.4 KiB | 2250 ms / 1984.0 KiB | 852 ms / 1194.4 KiB | 687 ms / 107.9 KiB | 234 ms / 74.4 KiB | 8 ms / 246.2 KiB | 8 ms / 66.0 KiB | 17 ms / 214.1 KiB | 30 ms / 124.0 KiB |
| `11_geometry_spatial` | 419 ms / 38.2 KiB | 2188 ms / 1987.3 KiB | 10798 ms / 4138.6 KiB | 769 ms / 107.5 KiB | 190 ms / 66.4 KiB | 8 ms / 254.2 KiB | 6 ms / 61.2 KiB | 33 ms / 298.1 KiB | 29 ms / 119.4 KiB |
| `12_math_sim` | 468 ms / 38.0 KiB | 2311 ms / 1980.7 KiB | 780 ms / 1187.3 KiB | 446 ms / 95.2 KiB | 194 ms / 65.6 KiB | 7 ms / 226.2 KiB | 14 ms / 95.2 KiB | 16 ms / 202.1 KiB | 31 ms / 123.5 KiB |
| `13_automata_sat` | 303 ms / 38.2 KiB | 2149 ms / 1988.1 KiB | 644 ms / 1166.8 KiB | 824 ms / 103.2 KiB | 286 ms / 114.5 KiB | 8 ms / 238.2 KiB | 7 ms / 66.7 KiB | 19 ms / 222.1 KiB | 31 ms / 124.0 KiB |
| `14_image_halide` | 832 ms / 102.1 KiB | 2451 ms / 2005.3 KiB | 768 ms / 1188.6 KiB | 865 ms / 111.8 KiB | 386 ms / 110.0 KiB | 10 ms / 274.2 KiB | 16 ms / 112.4 KiB | 26 ms / 238.1 KiB | 43 ms / 139.6 KiB |
| `15_crypto_combinatorics` | 501 ms / 37.7 KiB | 2218 ms / 1982.5 KiB | 1046 ms / 1292.9 KiB | 1001 ms / 111.2 KiB | 377 ms / 105.4 KiB | 9 ms / 238.2 KiB | 16 ms / 115.3 KiB | 24 ms / 238.1 KiB | 39 ms / 139.8 KiB |
| `16_runtime_dispatch` | 492 ms / 42.5 KiB | 2371 ms / 2002.8 KiB | 1049 ms / 1309.4 KiB | 1121 ms / 123.6 KiB | 309 ms / 110.0 KiB | 8 ms / 250.2 KiB | 16 ms / 129.3 KiB | 21 ms / 278.1 KiB | 38 ms / 140.1 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.602 ms | 2.036 ms | 1.614 ms | 2.428 ms | 2.607 ms | 1.515 ms | 772.977 ms | 2.578 ms | 2.415 ms | 1.61x | 1.27x | 1.60x | 1.06x | 0.99x | 1.70x | 0.00x | 1.07x |
| `nbody` | `optimized` | 1.075 ms | 1.131 ms | 1.196 ms | 2.151 ms | 2.220 ms | 996.75 us | 746.828 ms | 1.092 ms | 1.231 ms | 1.02x | 0.97x | 0.91x | 0.51x | 0.49x | 1.10x | 0.00x | 0.89x |
| `mandelbrot` | `idiomatic` | 8.245 ms | 10.184 ms | 9.737 ms | 9.211 ms | 8.780 ms | 9.940 ms | 519.410 ms | 2.284 ms | 2.274 ms | 0.28x | 0.22x | 0.23x | 0.25x | 0.26x | 0.23x | 0.00x | 1.00x |
| `mandelbrot` | `optimized` | 329.75 us | 393.06 us | 365.03 us | 754.28 us | 559.52 us | 433.76 us | 53.382 ms | 316.15 us | 355.92 us | 0.96x | 0.80x | 0.87x | 0.42x | 0.57x | 0.73x | 0.01x | 0.89x |
| `matmul` | `idiomatic` | 1.789 ms | 1.541 ms | 1.520 ms | 1.641 ms | 1.960 ms | 2.286 ms | 55.386 ms | 193.53 us | 192.59 us | 0.11x | 0.13x | 0.13x | 0.12x | 0.10x | 0.08x | 0.00x | 1.00x |
| `matmul` | `optimized` | 92.04 us | 77.96 us | 68.73 us | 93.21 us | 357.43 us | 187.04 us | 52.117 ms | 67.79 us | 79.94 us | 0.74x | 0.87x | 0.99x | 0.73x | 0.19x | 0.36x | 0.00x | 0.85x |
| `spectral_norm` | `idiomatic` | 6.352 ms | 6.585 ms | 6.660 ms | 7.504 ms | 6.583 ms | 6.457 ms | 1.103 s | 5.749 ms | 5.727 ms | 0.91x | 0.87x | 0.86x | 0.77x | 0.87x | 0.89x | 0.01x | 1.00x |
| `spectral_norm` | `optimized` | 1.584 ms | 1.574 ms | 1.693 ms | 1.639 ms | 2.232 ms | 1.559 ms | 1.043 s | 1.554 ms | 1.543 ms | 0.98x | 0.99x | 0.92x | 0.95x | 0.70x | 1.00x | 0.00x | 1.01x |
| `raytrace_spheres` | `idiomatic` | 495.89 us | 621.00 us | 644.01 us | 611.62 us | 723.04 us | 549.96 us | 109.022 ms | 525.15 us | 614.13 us | 1.06x | 0.85x | 0.82x | 0.86x | 0.73x | 0.95x | 0.00x | 0.86x |
| `raytrace_spheres` | `optimized` | 144.87 us | 164.14 us | 162.26 us | 239.59 us | 355.12 us | 138.86 us | 62.425 ms | 126.16 us | 173.99 us | 0.87x | 0.77x | 0.78x | 0.53x | 0.36x | 0.91x | 0.00x | 0.73x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 692.87 us | 747.86 us | 1.580 ms | 1.050 ms | 1.941 ms | 1.357 ms | 2.203 ms | 583.10 us | 532.88 us | 0.84x | 0.78x | 0.37x | 0.56x | 0.30x | 0.43x | 0.26x | 1.09x |
| `sieve` | `optimized` | 137.05 us | 134.05 us | 136.19 us | 260.70 us | 338.11 us | 205.39 us | 831.39 us | 149.31 us | 161.05 us | 1.09x | 1.11x | 1.10x | 0.57x | 0.44x | 0.73x | 0.18x | 0.93x |
| `sha256` | `idiomatic` | 714.59 us | 714.98 us | 696.25 us | 632.26 us | 925.74 us | 753.49 us | 3.422 ms | 737.49 us | 866.07 us | 1.03x | 1.03x | 1.06x | 1.17x | 0.80x | 0.98x | 0.22x | 0.85x |
| `sha256` | `optimized` | 624.11 us | 634.83 us | 589.92 us | 648.68 us | 813.95 us | 625.70 us | 1.950 ms | 627.99 us | 1.228 ms | 1.01x | 0.99x | 1.06x | 0.97x | 0.77x | 1.00x | 0.32x | 0.51x |
| `chacha20` | `idiomatic` | 1.241 ms | 1.214 ms | 1.180 ms | 1.584 ms | 3.295 ms | 1.209 ms | 10.336 ms | 1.536 ms | 1.451 ms | 1.24x | 1.27x | 1.30x | 0.97x | 0.47x | 1.27x | 0.15x | 1.06x |
| `chacha20` | `optimized` | 251.62 us | 250.57 us | 248.88 us | 274.42 us | 1.353 ms | 254.16 us | 3.650 ms | 267.26 us | 298.36 us | 1.06x | 1.07x | 1.07x | 0.97x | 0.20x | 1.05x | 0.07x | 0.90x |
| `fft` | `idiomatic` | 131.51 us | 132.76 us | 133.26 us | 121.65 us | 208.41 us | 150.95 us | 7.986 ms | 130.29 us | 135.96 us | 0.99x | 0.98x | 0.98x | 1.07x | 0.63x | 0.86x | 0.02x | 0.96x |
| `fft` | `optimized` | 58.28 us | 51.51 us | 57.75 us | 84.65 us | 114.18 us | 64.56 us | 3.772 ms | 58.32 us | 60.17 us | 1.00x | 1.13x | 1.01x | 0.69x | 0.51x | 0.90x | 0.02x | 0.97x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.11 us | 58.34 us | 67.37 us | 68.48 us | 147.10 us | 88.56 us | 191.10 us | 109.64 us | 108.83 us | 0.94x | 1.88x | 1.63x | 1.60x | 0.75x | 1.24x | 0.57x | 1.01x |
| `json_parse` | `optimized` | 54.04 us | 52.36 us | 50.33 us | 60.95 us | 100.70 us | 56.87 us | 150.43 us | 78.15 us | 70.05 us | 1.45x | 1.49x | 1.55x | 1.28x | 0.78x | 1.37x | 0.52x | 1.12x |
| `csv_parse` | `idiomatic` | 421.84 us | 597.18 us | 455.51 us | 393.29 us | 693.48 us | 611.08 us | 770.02 us | 368.23 us | 391.07 us | 0.87x | 0.62x | 0.81x | 0.94x | 0.53x | 0.60x | 0.48x | 0.94x |
| `csv_parse` | `optimized` | 217.81 us | 212.34 us | 264.19 us | 376.31 us | 461.49 us | 255.50 us | 713.85 us | 248.91 us | 215.23 us | 1.14x | 1.17x | 0.94x | 0.66x | 0.54x | 0.97x | 0.35x | 1.16x |
| `base64` | `idiomatic` | 219.61 us | 274.21 us | 214.04 us | 247.00 us | 453.12 us | 291.59 us | 463.56 us | 283.02 us | 207.41 us | 1.29x | 1.03x | 1.32x | 1.15x | 0.62x | 0.97x | 0.61x | 1.36x |
| `base64` | `optimized` | 195.99 us | 196.85 us | 201.54 us | 182.80 us | 354.91 us | 213.14 us | 308.54 us | 131.68 us | 198.26 us | 0.67x | 0.67x | 0.65x | 0.72x | 0.37x | 0.62x | 0.43x | 0.66x |
| `lz_compress` | `idiomatic` | 190.02 us | 253.50 us | 197.17 us | 265.29 us | 467.13 us | 279.39 us | 476.73 us | 259.66 us | 464.12 us | 1.37x | 1.02x | 1.32x | 0.98x | 0.56x | 0.93x | 0.54x | 0.56x |
| `lz_compress` | `optimized` | 170.81 us | 167.65 us | 164.88 us | 214.02 us | 361.89 us | 179.19 us | 214.02 us | 188.21 us | 350.48 us | 1.10x | 1.12x | 1.14x | 0.88x | 0.52x | 1.05x | 0.88x | 0.54x |
| `expr_eval` | `idiomatic` | 251.22 us | 255.95 us | 236.97 us | 329.66 us | 734.05 us | 343.72 us | 549.15 us | 354.14 us | 379.46 us | 1.41x | 1.38x | 1.49x | 1.07x | 0.48x | 1.03x | 0.64x | 0.93x |
| `expr_eval` | `optimized` | 199.02 us | 244.24 us | 225.91 us | 269.93 us | 416.68 us | 276.89 us | 489.90 us | 243.74 us | 316.30 us | 1.22x | 1.00x | 1.08x | 0.90x | 0.58x | 0.88x | 0.50x | 0.77x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 3.823 ms | 938.46 us | 3.866 ms | 1.332 ms | 4.897 ms | 758.73 us | 5.160 ms | 997.04 us | 3.992 ms | 0.26x | 1.06x | 0.26x | 0.75x | 0.20x | 1.31x | 0.19x | 0.25x |
| `sort_u64` | `optimized` | 474.15 us | 493.18 us | 479.04 us | 561.71 us | 1.243 ms | 575.88 us | 1.096 ms | 374.89 us | 614.20 us | 0.79x | 0.76x | 0.78x | 0.67x | 0.30x | 0.65x | 0.34x | 0.61x |
| `sort_u32` | `idiomatic` | 3.763 ms | 932.11 us | 3.503 ms | 1.330 ms | 4.512 ms | 472.98 us | 5.385 ms | 912.57 us | 3.956 ms | 0.24x | 0.98x | 0.26x | 0.69x | 0.20x | 1.93x | 0.17x | 0.23x |
| `sort_u32` | `optimized` | 309.85 us | 318.09 us | 315.21 us | 365.53 us | 809.29 us | 335.60 us | 939.51 us | 323.86 us | 476.08 us | 1.05x | 1.02x | 1.03x | 0.89x | 0.40x | 0.97x | 0.34x | 0.68x |
| `binary_search` | `idiomatic` | 6.410 ms | 6.337 ms | 6.546 ms | 6.502 ms | 10.633 ms | 6.409 ms | 7.124 ms | 6.982 ms | 7.182 ms | 1.09x | 1.10x | 1.07x | 1.07x | 0.66x | 1.09x | 0.98x | 0.97x |
| `binary_search` | `optimized` | 1.848 ms | 1.834 ms | 1.827 ms | 2.031 ms | 2.831 ms | 6.414 ms | 7.355 ms | 1.913 ms | 1.889 ms | 1.04x | 1.04x | 1.05x | 0.94x | 0.68x | 0.30x | 0.26x | 1.01x |
| `string_search` | `idiomatic` | 2.714 ms | 3.916 ms | 2.636 ms | 2.411 ms | 5.266 ms | 3.061 ms | 6.475 ms | 1.367 ms | 7.756 ms | 0.50x | 0.35x | 0.52x | 0.57x | 0.26x | 0.45x | 0.21x | 0.18x |
| `string_search` | `optimized` | 244.33 us | 247.17 us | 247.65 us | 2.055 ms | 2.478 ms | 331.48 us | 5.916 ms | 138.78 us | 410.82 us | 0.57x | 0.56x | 0.56x | 0.07x | 0.06x | 0.42x | 0.02x | 0.34x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 486.81 us | 697.48 us | 846.95 us | 824.45 us | 1.110 ms | 521.61 us | 1.519 ms | 768.32 us | 895.52 us | 1.58x | 1.10x | 0.91x | 0.93x | 0.69x | 1.47x | 0.51x | 0.86x |
| `dijkstra` | `optimized` | 362.10 us | 362.00 us | 360.77 us | 392.19 us | 925.51 us | 428.40 us | 1.033 ms | 365.97 us | 413.65 us | 1.01x | 1.01x | 1.01x | 0.93x | 0.40x | 0.85x | 0.35x | 0.88x |
| `kruskal_mst` | `idiomatic` | 2.380 ms | 680.85 us | 2.403 ms | 934.67 us | 4.062 ms | 2.120 ms | 3.444 ms | 747.31 us | 2.487 ms | 0.31x | 1.10x | 0.31x | 0.80x | 0.18x | 0.35x | 0.22x | 0.30x |
| `kruskal_mst` | `optimized` | 199.37 us | 199.03 us | 201.06 us | 214.49 us | 729.48 us | 252.88 us | 493.47 us | 218.53 us | 265.86 us | 1.10x | 1.10x | 1.09x | 1.02x | 0.30x | 0.86x | 0.44x | 0.82x |
| `graph_scc_bfs` | `idiomatic` | 254.36 us | 354.52 us | 464.42 us | 399.40 us | 772.67 us | 364.73 us | 1.069 ms | 571.52 us | 481.35 us | 2.25x | 1.61x | 1.23x | 1.43x | 0.74x | 1.57x | 0.53x | 1.19x |
| `graph_scc_bfs` | `optimized` | 107.03 us | 205.28 us | 98.17 us | 146.66 us | 425.59 us | 144.24 us | 475.87 us | 116.53 us | 242.44 us | 1.09x | 0.57x | 1.19x | 0.79x | 0.27x | 0.81x | 0.24x | 0.48x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 3.232 ms | 1.825 ms | 4.464 ms | 2.279 ms | 5.527 ms | 1.364 ms | 4.115 ms | 2.556 ms | 3.174 ms | 0.79x | 1.40x | 0.57x | 1.12x | 0.46x | 1.87x | 0.62x | 0.81x |
| `hashmap_u64` | `optimized` | 1.045 ms | 1.058 ms | 1.046 ms | 1.100 ms | 3.071 ms | 1.227 ms | 1.617 ms | 1.099 ms | 1.240 ms | 1.05x | 1.04x | 1.05x | 1.00x | 0.36x | 0.90x | 0.68x | 0.89x |
| `hashmap_str` | `idiomatic` | 371.50 us | 1.673 ms | 324.10 us | 273.70 us | 2.057 ms | 453.71 us | 1.384 ms | 444.45 us | 617.01 us | 1.20x | 0.27x | 1.37x | 1.62x | 0.22x | 0.98x | 0.32x | 0.72x |
| `hashmap_str` | `optimized` | 167.19 us | 155.68 us | 146.50 us | 242.29 us | 340.50 us | 162.98 us | 294.80 us | 153.09 us | 167.87 us | 0.92x | 0.98x | 1.04x | 0.63x | 0.45x | 0.94x | 0.52x | 0.91x |
| `btree_ordered` | `stdlib` | 4.163 ms | 3.586 ms | 4.330 ms | 4.115 ms | 8.498 ms | 4.745 ms | 7.293 ms | 3.691 ms | 4.660 ms | 0.89x | 1.03x | 0.85x | 0.90x | 0.43x | 0.78x | 0.51x | 0.79x |
| `bitset_ops` | `idiomatic` | 735.36 us | 742.41 us | 2.132 ms | 2.911 ms | 4.632 ms | 753.17 us | 4.092 ms | 543.15 us | 573.36 us | 0.74x | 0.73x | 0.25x | 0.19x | 0.12x | 0.72x | 0.13x | 0.95x |
| `bitset_ops` | `optimized` | 564.97 us | 560.30 us | 564.91 us | 468.14 us | 601.74 us | 422.27 us | 683.63 us | 456.29 us | 567.71 us | 0.81x | 0.81x | 0.81x | 0.97x | 0.76x | 1.08x | 0.67x | 0.80x |
| `lru_cache` | `stdlib` | 598.97 us | 670.05 us | 2.647 ms | 912.76 us | 1.172 ms | 1.062 ms | 1.212 ms | 1.209 ms | 841.18 us | 2.02x | 1.80x | 0.46x | 1.33x | 1.03x | 1.14x | 1.00x | 1.44x |
| `fenwick_tree` | `stdlib` | 3.648 ms | 2.753 ms | 3.642 ms | 3.652 ms | 2.852 ms | 2.775 ms | 2.855 ms | 2.713 ms | 2.525 ms | 0.74x | 0.99x | 0.75x | 0.74x | 0.95x | 0.98x | 0.95x | 1.07x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.00 us | 353.55 us | 232.13 us | 184.86 us | 401.66 us | 105.30 us | 26.300 ms | 154.54 us | 165.45 us | 1.46x | 0.44x | 0.67x | 0.84x | 0.38x | 1.47x | 0.01x | 0.93x |
| `lu_solve` | `optimized` | 86.08 us | 79.13 us | 68.94 us | 174.47 us | 295.34 us | 84.47 us | 24.015 ms | 94.04 us | 97.63 us | 1.09x | 1.19x | 1.36x | 0.54x | 0.32x | 1.11x | 0.00x | 0.96x |
| `conv2d_blur` | `idiomatic` | 262.00 us | 262.24 us | 842.93 us | 556.19 us | 2.008 ms | 156.22 us | 2.918 ms | 172.65 us | 177.63 us | 0.66x | 0.66x | 0.20x | 0.31x | 0.09x | 1.11x | 0.06x | 0.97x |
| `conv2d_blur` | `optimized` | 115.48 us | 117.57 us | 109.48 us | 122.48 us | 428.13 us | 146.54 us | 1.915 ms | 99.41 us | 132.33 us | 0.86x | 0.85x | 0.91x | 0.81x | 0.23x | 0.68x | 0.05x | 0.75x |
| `prefix_hist` | `idiomatic` | 122.65 us | 136.58 us | 705.90 us | 137.48 us | 787.38 us | 136.35 us | 1.015 ms | 96.70 us | 177.02 us | 0.79x | 0.71x | 0.14x | 0.70x | 0.12x | 0.71x | 0.10x | 0.55x |
| `prefix_hist` | `optimized` | 93.81 us | 95.63 us | 102.01 us | 89.05 us | 239.10 us | 128.31 us | 333.55 us | 119.85 us | 126.59 us | 1.28x | 1.25x | 1.17x | 1.35x | 0.50x | 0.93x | 0.36x | 0.95x |
| `monte_carlo_pi` | `idiomatic` | 3.789 ms | 3.143 ms | 3.149 ms | 3.670 ms | 8.995 ms | 3.148 ms | 180.393 ms | 1.211 ms | 4.277 ms | 0.32x | 0.39x | 0.38x | 0.33x | 0.13x | 0.38x | 0.01x | 0.28x |
| `monte_carlo_pi` | `optimized` | 1.333 ms | 1.337 ms | 1.332 ms | 2.422 ms | 2.744 ms | 1.202 ms | 6.008 ms | 1.047 ms | 1.562 ms | 0.79x | 0.78x | 0.79x | 0.43x | 0.38x | 0.87x | 0.17x | 0.67x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.757 ms | 1.758 ms | 1.759 ms | 1.760 ms | 1.991 ms | 1.771 ms | 2.012 ms | 1.769 ms | 1.776 ms | 1.01x | 1.01x | 1.01x | 1.01x | 0.89x | 1.00x | 0.88x | 1.00x |
| `crc32` | `optimized` | 317.57 us | 491.96 us | 311.26 us | 289.87 us | 413.45 us | 328.33 us | 627.78 us | 323.70 us | 362.40 us | 1.02x | 0.66x | 1.04x | 1.12x | 0.78x | 0.99x | 0.52x | 0.89x |
| `xxhash64` | `idiomatic` | 56.54 us | 229.78 us | 56.57 us | 196.87 us | 396.14 us | 236.04 us | 649.49 us | 56.48 us | 56.98 us | 1.00x | 0.25x | 1.00x | 0.29x | 0.14x | 0.24x | 0.09x | 0.99x |
| `xxhash64` | `optimized` | 56.27 us | 56.62 us | 56.53 us | 185.63 us | 95.31 us | 72.47 us | 109.10 us | 56.67 us | 56.94 us | 1.01x | 1.00x | 1.00x | 0.31x | 0.59x | 0.78x | 0.52x | 1.00x |
| `varint_codec` | `idiomatic` | 1.079 ms | 1.227 ms | 1.112 ms | 1.253 ms | 1.886 ms | 1.265 ms | 1.488 ms | 1.258 ms | 1.197 ms | 1.17x | 1.03x | 1.13x | 1.00x | 0.67x | 0.99x | 0.85x | 1.05x |
| `varint_codec` | `optimized` | 843.12 us | 854.49 us | 857.29 us | 753.87 us | 1.497 ms | 870.07 us | 1.358 ms | 897.19 us | 818.05 us | 1.06x | 1.05x | 1.05x | 1.19x | 0.60x | 1.03x | 0.66x | 1.10x |
| `utf8_count` | `idiomatic` | 158.43 us | 188.25 us | 179.13 us | 128.25 us | 453.94 us | 179.10 us | 335.30 us | 153.03 us | 147.99 us | 0.97x | 0.81x | 0.85x | 1.19x | 0.34x | 0.85x | 0.46x | 1.03x |
| `utf8_count` | `optimized` | 23.18 us | 22.32 us | 22.88 us | 51.35 us | 110.73 us | 26.31 us | 204.58 us | 25.04 us | 27.00 us | 1.08x | 1.12x | 1.09x | 0.49x | 0.23x | 0.95x | 0.12x | 0.93x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.80 us | 294.25 us | 310.80 us | 229.75 us | 781.25 us | 354.11 us | 628.97 us | 51.70 us | 49.38 us | 0.18x | 0.18x | 0.17x | 0.23x | 0.07x | 0.15x | 0.08x | 1.05x |
| `knapsack_dp` | `optimized` | 42.95 us | 42.44 us | 40.67 us | 150.34 us | 532.96 us | 53.33 us | 451.31 us | 44.42 us | 41.04 us | 1.03x | 1.05x | 1.09x | 0.30x | 0.08x | 0.83x | 0.10x | 1.08x |
| `edit_distance` | `idiomatic` | 550.19 us | 535.43 us | 519.29 us | 262.23 us | 432.31 us | 586.89 us | 1.160 ms | 289.30 us | 286.38 us | 0.53x | 0.54x | 0.56x | 1.10x | 0.67x | 0.49x | 0.25x | 1.01x |
| `edit_distance` | `optimized` | 12.10 us | 11.81 us | 12.30 us | 12.20 us | 15.50 us | 12.36 us | 18.12 us | 13.23 us | 13.26 us | 1.09x | 1.12x | 1.08x | 1.08x | 0.85x | 1.07x | 0.73x | 1.00x |
| `nqueens_bt` | `idiomatic` | 26.678 ms | 28.785 ms | 27.738 ms | 27.957 ms | 41.493 ms | 27.619 ms | 40.505 ms | 35.063 ms | 36.290 ms | 1.31x | 1.22x | 1.26x | 1.25x | 0.85x | 1.27x | 0.87x | 0.97x |
| `nqueens_bt` | `optimized` | 1.709 ms | 1.712 ms | 1.895 ms | 1.618 ms | 1.828 ms | 1.824 ms | 2.550 ms | 2.043 ms | 2.067 ms | 1.19x | 1.19x | 1.08x | 1.26x | 1.12x | 1.12x | 0.80x | 0.99x |
| `astar_grid` | `idiomatic` | 1.480 ms | 1.051 ms | 1.644 ms | 1.362 ms | 1.849 ms | 1.504 ms | 4.977 ms | 1.448 ms | 2.026 ms | 0.98x | 1.38x | 0.88x | 1.06x | 0.78x | 0.96x | 0.29x | 0.71x |
| `astar_grid` | `optimized` | 887.68 us | 846.62 us | 834.39 us | 953.31 us | 1.909 ms | 971.99 us | 2.033 ms | 1.021 ms | 974.93 us | 1.15x | 1.21x | 1.22x | 1.07x | 0.54x | 1.05x | 0.50x | 1.05x |

## Compression, Hex Codecs, Wildcards & IP Routing (`10_text_encoding`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `huffman_codec` | `idiomatic` | 2.359 ms | 2.495 ms | 2.293 ms | 2.321 ms | 4.081 ms | 2.363 ms | 3.168 ms | 2.622 ms | 2.720 ms | 1.11x | 1.05x | 1.14x | 1.13x | 0.64x | 1.11x | 0.83x | 0.96x |
| `huffman_codec` | `optimized` | 384.14 us | 432.44 us | 413.39 us | 450.72 us | 592.70 us | 454.98 us | 676.41 us | 384.89 us | 509.09 us | 1.00x | 0.89x | 0.93x | 0.85x | 0.65x | 0.85x | 0.57x | 0.76x |
| `hex_codec` | `idiomatic` | 3.311 ms | 3.709 ms | 3.507 ms | 3.166 ms | 4.772 ms | 348.32 us | 4.734 ms | 1.763 ms | 216.59 us | 0.53x | 0.48x | 0.50x | 0.56x | 0.37x | 5.06x | 0.37x | 8.14x |
| `hex_codec` | `optimized` | 391.42 us | 409.94 us | 454.85 us | 415.73 us | 1.258 ms | 400.55 us | 1.093 ms | 157.45 us | 234.87 us | 0.40x | 0.38x | 0.35x | 0.38x | 0.13x | 0.39x | 0.14x | 0.67x |
| `glob_match` | `idiomatic` | 81.497 ms | 99.740 ms | 66.271 ms | 73.447 ms | 155.487 ms | 109.398 ms | 124.097 ms | 36.595 ms | 32.582 ms | 0.45x | 0.37x | 0.55x | 0.50x | 0.24x | 0.33x | 0.29x | 1.12x |
| `glob_match` | `optimized` | 1.499 ms | 1.483 ms | 1.122 ms | 1.295 ms | 2.587 ms | 1.436 ms | 1.979 ms | 1.560 ms | 1.561 ms | 1.04x | 1.05x | 1.39x | 1.20x | 0.60x | 1.09x | 0.79x | 1.00x |
| `ip_cidr_match` | `idiomatic` | 3.065 ms | 3.314 ms | 3.373 ms | 4.729 ms | 6.485 ms | 4.495 ms | 6.402 ms | 3.680 ms | 3.632 ms | 1.20x | 1.11x | 1.09x | 0.78x | 0.57x | 0.82x | 0.57x | 1.01x |
| `ip_cidr_match` | `optimized` | 104.50 us | 111.96 us | 106.64 us | 101.52 us | 297.04 us | 276.36 us | 369.12 us | 107.77 us | 133.99 us | 1.03x | 0.96x | 1.01x | 1.06x | 0.36x | 0.39x | 0.29x | 0.80x |

## Computational Geometry, Spatial Indexing & Rasterization (`11_geometry_spatial`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `convex_hull` | `idiomatic` | 3.366 ms | 1.461 ms | 3.354 ms | 1.705 ms | 4.702 ms | 3.625 ms | 4.414 ms | 1.556 ms | 3.390 ms | 0.46x | 1.07x | 0.46x | 0.91x | 0.33x | 0.43x | 0.35x | 0.46x |
| `convex_hull` | `optimized` | 211.73 us | 205.62 us | 239.72 us | 229.70 us | 299.94 us | 215.85 us | 276.36 us | 51.41 us | 264.56 us | 0.24x | 0.25x | 0.21x | 0.22x | 0.17x | 0.24x | 0.19x | 0.19x |
| `aabb_broadphase` | `idiomatic` | 1.565 ms | 2.251 ms | 1.811 ms | 1.839 ms | 2.528 ms | 2.459 ms | 5.187 ms | 272.68 us | 323.03 us | 0.17x | 0.12x | 0.15x | 0.15x | 0.11x | 0.11x | 0.05x | 0.84x |
| `aabb_broadphase` | `optimized` | 17.46 us | 19.96 us | 23.51 us | 20.13 us | 28.48 us | 17.99 us | 39.86 us | 19.25 us | 25.42 us | 1.10x | 0.96x | 0.82x | 0.96x | 0.68x | 1.07x | 0.48x | 0.76x |
| `kdtree_nn` | `idiomatic` | 29.763 ms | 33.674 ms | 29.733 ms | 28.394 ms | 48.348 ms | 30.917 ms | 51.534 ms | 36.942 ms | 33.813 ms | 1.24x | 1.10x | 1.24x | 1.30x | 0.76x | 1.19x | 0.72x | 1.09x |
| `kdtree_nn` | `optimized` | 1.524 ms | 1.413 ms | 1.551 ms | 1.475 ms | 2.580 ms | 1.366 ms | 2.558 ms | 1.459 ms | 1.507 ms | 0.96x | 1.03x | 0.94x | 0.99x | 0.57x | 1.07x | 0.57x | 0.97x |
| `triangle_raster` | `idiomatic` | 1.001 ms | 1.651 ms | 1.717 ms | 1.074 ms | 5.458 ms | 1.767 ms | 6.187 ms | 1.032 ms | 1.005 ms | 1.03x | 0.63x | 0.60x | 0.96x | 0.19x | 0.58x | 0.17x | 1.03x |
| `triangle_raster` | `optimized` | 315.72 us | 326.48 us | 305.19 us | 804.92 us | 1.284 ms | 344.65 us | 2.416 ms | 332.04 us | 361.80 us | 1.05x | 1.02x | 1.09x | 0.41x | 0.26x | 0.96x | 0.14x | 0.92x |

## Multi-Precision Math, Cellular Automata, Sparse Linear Algebra & Bloom Filters (`12_math_sim`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bigint_mul` | `idiomatic` | 1.006 ms | 1.069 ms | 1.006 ms | 1.080 ms | 1.841 ms | 1.159 ms | 4.263 ms | 1.137 ms | 1.266 ms | 1.13x | 1.06x | 1.13x | 1.05x | 0.62x | 0.98x | 0.27x | 0.90x |
| `bigint_mul` | `optimized` | 352.75 us | 350.19 us | 313.78 us | 519.30 us | 985.58 us | 768.72 us | 1.832 ms | 291.96 us | 291.73 us | 0.83x | 0.83x | 0.93x | 0.56x | 0.30x | 0.38x | 0.16x | 1.00x |
| `game_of_life` | `idiomatic` | 13.366 ms | 25.745 ms | 17.674 ms | 13.234 ms | 24.179 ms | 13.845 ms | 42.648 ms | 14.596 ms | 581.58 us | 1.09x | 0.57x | 0.83x | 1.10x | 0.60x | 1.05x | 0.34x | 25.10x |
| `game_of_life` | `optimized` | 99.45 us | 94.19 us | 95.49 us | 438.31 us | 356.02 us | 94.26 us | 828.58 us | 55.90 us | 56.06 us | 0.56x | 0.59x | 0.59x | 0.13x | 0.16x | 0.59x | 0.07x | 1.00x |
| `sparse_spmv` | `idiomatic` | 1.694 ms | 2.771 ms | 1.887 ms | 3.699 ms | 6.268 ms | 2.434 ms | 192.552 ms | 2.560 ms | 2.142 ms | 1.51x | 0.92x | 1.36x | 0.69x | 0.41x | 1.05x | 0.01x | 1.19x |
| `sparse_spmv` | `optimized` | 548.48 us | 552.51 us | 547.61 us | 989.64 us | 2.764 ms | 921.11 us | 173.675 ms | 570.02 us | 698.74 us | 1.04x | 1.03x | 1.04x | 0.58x | 0.21x | 0.62x | 0.00x | 0.82x |
| `bloom_filter` | `idiomatic` | 1.251 ms | 1.285 ms | 1.210 ms | 1.317 ms | 2.377 ms | 1.383 ms | 2.259 ms | 645.56 us | 664.67 us | 0.52x | 0.50x | 0.53x | 0.49x | 0.27x | 0.47x | 0.29x | 0.97x |
| `bloom_filter` | `optimized` | 560.90 us | 559.24 us | 677.22 us | 736.92 us | 889.70 us | 647.22 us | 1.454 ms | 646.17 us | 791.11 us | 1.15x | 1.16x | 0.95x | 0.88x | 0.73x | 1.00x | 0.44x | 0.82x |

## Automata, Suffix Arrays, Regex NFA & 3-SAT (`13_automata_sat`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `aho_corasick` | `idiomatic` | 828.22 us | 793.95 us | 993.95 us | 782.76 us | 1.657 ms | 801.55 us | 1.369 ms | 1.003 ms | 1.017 ms | 1.21x | 1.26x | 1.01x | 1.28x | 0.61x | 1.25x | 0.73x | 0.99x |
| `aho_corasick` | `optimized` | 330.07 us | 331.87 us | 310.94 us | 320.68 us | 644.97 us | 317.29 us | 475.64 us | 355.25 us | 417.89 us | 1.08x | 1.07x | 1.14x | 1.11x | 0.55x | 1.12x | 0.75x | 0.85x |
| `suffix_array` | `idiomatic` | 521.31 us | 636.40 us | 658.46 us | 597.01 us | 1.150 ms | 550.74 us | 1.918 ms | 819.32 us | 787.40 us | 1.57x | 1.29x | 1.24x | 1.37x | 0.71x | 1.49x | 0.43x | 1.04x |
| `suffix_array` | `optimized` | 413.27 us | 414.00 us | 421.21 us | 431.65 us | 1.046 ms | 448.76 us | 1.141 ms | 518.78 us | 549.78 us | 1.26x | 1.25x | 1.23x | 1.20x | 0.50x | 1.16x | 0.45x | 0.94x |
| `regex_nfa` | `idiomatic` | 3.297 ms | 3.559 ms | 2.442 ms | 3.042 ms | 6.809 ms | 2.528 ms | 5.335 ms | 5.735 ms | 3.184 ms | 1.74x | 1.61x | 2.35x | 1.88x | 0.84x | 2.27x | 1.07x | 1.80x |
| `regex_nfa` | `optimized` | 518.84 us | 510.75 us | 487.43 us | 548.19 us | 597.93 us | 517.09 us | 643.75 us | 507.96 us | 488.82 us | 0.98x | 0.99x | 1.04x | 0.93x | 0.85x | 0.98x | 0.79x | 1.04x |
| `sat_dpll` | `idiomatic` | 5.745 ms | 5.536 ms | 5.809 ms | 5.365 ms | 8.874 ms | 6.385 ms | 10.857 ms | 5.931 ms | 5.859 ms | 1.03x | 1.07x | 1.02x | 1.11x | 0.67x | 0.93x | 0.55x | 1.01x |
| `sat_dpll` | `optimized` | 1.010 ms | 995.76 us | 948.34 us | 1.056 ms | 1.598 ms | 1.085 ms | 1.471 ms | 1.227 ms | 1.124 ms | 1.21x | 1.23x | 1.29x | 1.16x | 0.77x | 1.13x | 0.83x | 1.09x |

## Halide Image Pipelines & 2D Stencils (`14_image_halide`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bilateral_grid` | `idiomatic` | 579.04 us | 655.05 us | 644.88 us | 995.32 us | 2.005 ms | 615.25 us | 72.258 ms | 758.78 us | 822.01 us | 1.31x | 1.16x | 1.18x | 0.76x | 0.38x | 1.23x | 0.01x | 0.92x |
| `bilateral_grid` | `optimized` | 400.85 us | 420.09 us | 706.92 us | 744.30 us | 1.540 ms | 463.94 us | 1.426 ms | 743.13 us | 771.21 us | 1.85x | 1.77x | 1.05x | 1.00x | 0.48x | 1.60x | 0.52x | 0.96x |
| `camera_pipe` | `idiomatic` | 2.178 ms | 1.501 ms | 1.985 ms | 1.984 ms | 5.743 ms | 1.421 ms | 7.645 ms | 2.470 ms | 3.019 ms | 1.13x | 1.65x | 1.24x | 1.25x | 0.43x | 1.74x | 0.32x | 0.82x |
| `camera_pipe` | `optimized` | 1.432 ms | 867.40 us | 1.660 ms | 1.669 ms | 4.996 ms | 1.439 ms | 5.825 ms | 1.873 ms | 1.733 ms | 1.31x | 2.16x | 1.13x | 1.12x | 0.37x | 1.30x | 0.32x | 1.08x |
| `nl_means` | `idiomatic` | 1.066 ms | 1.886 ms | 2.217 ms | 2.285 ms | 5.300 ms | 1.901 ms | 237.848 ms | 1.281 ms | 1.190 ms | 1.20x | 0.68x | 0.58x | 0.56x | 0.24x | 0.67x | 0.01x | 1.08x |
| `nl_means` | `optimized` | 638.95 us | 558.77 us | 568.20 us | 1.401 ms | 1.504 ms | 712.56 us | 165.788 ms | 745.90 us | 703.64 us | 1.17x | 1.33x | 1.31x | 0.53x | 0.50x | 1.05x | 0.00x | 1.06x |
| `jacobi_2d` | `idiomatic` | 1.329 ms | 1.263 ms | 2.539 ms | 2.308 ms | 4.185 ms | 996.10 us | 257.950 ms | 1.008 ms | 1.083 ms | 0.76x | 0.80x | 0.40x | 0.44x | 0.24x | 1.01x | 0.00x | 0.93x |
| `jacobi_2d` | `optimized` | 1.023 ms | 957.40 us | 881.14 us | 2.275 ms | 3.220 ms | 951.49 us | 257.867 ms | 959.77 us | 1.194 ms | 0.94x | 1.00x | 1.09x | 0.42x | 0.30x | 1.01x | 0.00x | 0.80x |

## BLAKE3, Interval Trees, Gorilla Compression & Combinatorics (`15_crypto_combinatorics`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `blake3` | `idiomatic` | 293.14 us | 323.04 us | 319.66 us | 496.93 us | 1.204 ms | 353.80 us | 2.412 ms | 638.91 us | 391.98 us | 2.18x | 1.98x | 2.00x | 1.29x | 0.53x | 1.81x | 0.26x | 1.63x |
| `blake3` | `optimized` | 72.50 us | 73.70 us | 67.25 us | 289.60 us | 1.123 ms | 105.62 us | 1.286 ms | 105.95 us | 117.77 us | 1.46x | 1.44x | 1.58x | 0.37x | 0.09x | 1.00x | 0.08x | 0.90x |
| `bedcov` | `idiomatic` | 4.113 ms | 4.296 ms | 4.253 ms | 3.855 ms | 5.583 ms | 4.597 ms | 9.046 ms | 7.287 ms | 5.945 ms | 1.77x | 1.70x | 1.71x | 1.89x | 1.31x | 1.58x | 0.81x | 1.23x |
| `bedcov` | `optimized` | 3.494 ms | 3.459 ms | 3.440 ms | 3.155 ms | 5.367 ms | 3.358 ms | 6.102 ms | 4.079 ms | 4.607 ms | 1.17x | 1.18x | 1.19x | 1.29x | 0.76x | 1.21x | 0.67x | 0.89x |
| `gorilla` | `idiomatic` | 1.260 ms | 1.325 ms | 1.491 ms | 1.007 ms | 2.565 ms | 1.039 ms | 4.207 ms | 1.346 ms | 1.482 ms | 1.07x | 1.02x | 0.90x | 1.34x | 0.52x | 1.30x | 0.32x | 0.91x |
| `gorilla` | `optimized` | 831.62 us | 869.54 us | 785.67 us | 870.77 us | 1.932 ms | 876.10 us | 2.860 ms | 1.020 ms | 1.042 ms | 1.23x | 1.17x | 1.30x | 1.17x | 0.53x | 1.16x | 0.36x | 0.98x |
| `fannkuch_redux` | `idiomatic` | 1.442 ms | 1.245 ms | 1.512 ms | 1.155 ms | 1.743 ms | 814.42 us | 1.673 ms | 1.332 ms | 1.374 ms | 0.92x | 1.07x | 0.88x | 1.15x | 0.76x | 1.64x | 0.80x | 0.97x |
| `fannkuch_redux` | `optimized` | 880.89 us | 853.17 us | 792.12 us | 821.02 us | 854.76 us | 748.68 us | 1.036 ms | 887.91 us | 840.06 us | 1.01x | 1.04x | 1.12x | 1.08x | 1.04x | 1.19x | 0.86x | 1.06x |

## Schedulers, Loop Nesting, Conjugate Gradient & Factorization (`16_runtime_dispatch`)

| Benchmark | Variant | C | Rust | Zig | Goose | Faun | Blood | UltraLang | Dewdrop | Dewdrop C | Dew / C | Dew / Rust | Dew / Zig | Dew / Goose | Dew / Faun | Dew / Blood | Dew / UltraLang | Dew / Dewdrop C |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `richards` | `idiomatic` | 779.29 us | 1.247 ms | 802.70 us | 870.43 us | 4.154 ms | 925.27 us | 3.536 ms | 1.197 ms | 1.018 ms | 1.54x | 0.96x | 1.49x | 1.38x | 0.29x | 1.29x | 0.34x | 1.18x |
| `richards` | `optimized` | 692.31 us | 629.33 us | 580.89 us | 707.00 us | 1.234 ms | 790.14 us | 1.452 ms | 1.242 ms | 936.83 us | 1.79x | 1.97x | 2.14x | 1.76x | 1.01x | 1.57x | 0.85x | 1.33x |
| `havlak` | `idiomatic` | 789.49 us | 1.056 ms | 986.85 us | 362.06 us | 1.388 ms | 845.65 us | 3.528 ms | 1.207 ms | 909.58 us | 1.53x | 1.14x | 1.22x | 3.33x | 0.87x | 1.43x | 0.34x | 1.33x |
| `havlak` | `optimized` | 369.18 us | 336.40 us | 397.26 us | 376.40 us | 1.188 ms | 414.63 us | 685.96 us | 605.68 us | 509.01 us | 1.64x | 1.80x | 1.52x | 1.61x | 0.51x | 1.46x | 0.88x | 1.19x |
| `conjugate_gradient` | `idiomatic` | 1.336 ms | 1.730 ms | 1.522 ms | 2.085 ms | 3.336 ms | 1.629 ms | 140.270 ms | 1.731 ms | 1.813 ms | 1.29x | 1.00x | 1.14x | 0.83x | 0.52x | 1.06x | 0.01x | 0.95x |
| `conjugate_gradient` | `optimized` | 960.56 us | 917.98 us | 935.98 us | 1.259 ms | 3.070 ms | 1.069 ms | 156.294 ms | 1.148 ms | 1.035 ms | 1.20x | 1.25x | 1.23x | 0.91x | 0.37x | 1.07x | 0.01x | 1.11x |
| `factor_rho` | `idiomatic` | 2.948 ms | 2.987 ms | 2.973 ms | 3.322 ms | 3.081 ms | 2.966 ms | 3.120 ms | 3.303 ms | 3.335 ms | 1.12x | 1.11x | 1.11x | 0.99x | 1.07x | 1.11x | 1.06x | 0.99x |
| `factor_rho` | `optimized` | 1.084 ms | 1.106 ms | 1.081 ms | 1.505 ms | 1.446 ms | 1.084 ms | 2.004 ms | 1.080 ms | 1.246 ms | 1.00x | 0.98x | 1.00x | 0.72x | 0.75x | 1.00x | 0.54x | 0.87x |

## Checksum Verification

Checksum checks passed for the reported cases (c, rust, zig, goose, faun, blood, ultra, dew, dew_cc).
