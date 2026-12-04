# Dewdrop vs C vs Rust vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=native -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=native -C lto=fat -C codegen-units=1`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, GCC backend + multi-version `simd fn`)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64` (direct-to-SSA ELF64, static zero-libc Linux binary)

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 51 | 1.00x | 0.92x | 1.19x | 3.17x |
| Idiomatic / Stdlib | 27 | 1.00x | 0.82x | 0.93x | 2.56x |
| Best-Case Optimized | 24 | 1.00x | 1.04x | 1.58x | 4.04x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.08x | 1.65x | 3.12x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.33x | 3.13x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.01x | 1.28x | 4.66x |
| Sorting & Substring Search | 8 | 1.00x | 0.56x | 0.74x | 1.74x |
| Graph Algorithms | 6 | 1.00x | 0.69x | 0.84x | 2.89x |
| Standard Library & Data Structures | 9 | 1.00x | 1.18x | 1.35x | 3.89x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 425 ms / 48.7 KiB | 2036 ms / 1993.7 KiB | 469 ms / 94.9 KiB | 565 ms / 321.0 KiB |
| `02_int_crypto` | 464 ms / 32.6 KiB | 1848 ms / 1967.2 KiB | 452 ms / 94.7 KiB | 539 ms / 297.5 KiB |
| `03_parsing_codecs` | 372 ms / 33.0 KiB | 1929 ms / 1982.9 KiB | 639 ms / 99.0 KiB | 555 ms / 302.2 KiB |
| `04_sorting_search` | 391 ms / 41.0 KiB | 1923 ms / 1994.2 KiB | 458 ms / 91.2 KiB | 543 ms / 288.3 KiB |
| `05_graphs` | 211 ms / 33.2 KiB | 1738 ms / 1969.7 KiB | 410 ms / 90.6 KiB | 538 ms / 291.1 KiB |
| `06_stdlib_collections` | 442 ms / 41.2 KiB | 2065 ms / 2022.3 KiB | 568 ms / 95.0 KiB | 546 ms / 289.2 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.320 ms | 1.775 ms | 2.226 ms | 10.393 ms | 7.87x | 4.67x |
| `nbody` | `optimized` | 2.019 ms | 2.101 ms | 2.308 ms | 5.060 ms | 2.51x | 2.19x |
| `mandelbrot` | `idiomatic` | 8.209 ms | 8.391 ms | 8.786 ms | 9.298 ms | 1.13x | 1.06x |
| `mandelbrot` | `optimized` | 575.39 us | 640.62 us | 1.313 ms | 2.193 ms | 3.81x | 1.67x |
| `matmul` | `idiomatic` | 1.407 ms | 1.447 ms | 1.449 ms | 1.600 ms | 1.14x | 1.10x |
| `matmul` | `optimized` | 93.68 us | 137.95 us | 517.55 us | 628.46 us | 6.71x | 1.21x |
| `spectral_norm` | `idiomatic` | 5.795 ms | 3.999 ms | 6.393 ms | 7.500 ms | 1.29x | 1.17x |
| `spectral_norm` | `optimized` | 1.846 ms | 1.880 ms | 6.075 ms | 4.670 ms | 2.53x | 0.77x |
| `raytrace_spheres` | `idiomatic` | 464.39 us | 505.17 us | 599.00 us | 4.368 ms | 9.40x | 7.29x |
| `raytrace_spheres` | `optimized` | 351.03 us | 415.97 us | 407.66 us | 1.513 ms | 4.31x | 3.71x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 652.28 us | 671.39 us | 958.67 us | 3.065 ms | 4.70x | 3.20x |
| `sieve` | `optimized` | 438.55 us | 459.37 us | 500.51 us | 954.54 us | 2.18x | 1.91x |
| `sha256` | `idiomatic` | 622.94 us | 737.85 us | 640.61 us | 1.239 ms | 1.99x | 1.93x |
| `sha256` | `optimized` | 607.07 us | 629.98 us | 615.84 us | 1.246 ms | 2.05x | 2.02x |
| `chacha20` | `idiomatic` | 1.135 ms | 1.274 ms | 1.443 ms | 5.328 ms | 4.70x | 3.69x |
| `chacha20` | `optimized` | 171.45 us | 172.03 us | 510.44 us | 1.325 ms | 7.73x | 2.60x |
| `fft` | `idiomatic` | 118.80 us | 127.02 us | 132.44 us | 224.00 us | 1.89x | 1.69x |
| `fft` | `optimized` | 82.42 us | 66.47 us | 109.84 us | 268.65 us | 3.26x | 2.45x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 107.08 us | 57.56 us | 65.01 us | 234.24 us | 2.19x | 3.60x |
| `json_parse` | `optimized` | 55.35 us | 53.16 us | 95.69 us | 393.96 us | 7.12x | 4.12x |
| `csv_parse` | `idiomatic` | 411.90 us | 472.08 us | 371.79 us | 1.144 ms | 2.78x | 3.08x |
| `csv_parse` | `optimized` | 259.05 us | 262.94 us | 455.28 us | 1.119 ms | 4.32x | 2.46x |
| `base64` | `idiomatic` | 206.12 us | 244.38 us | 255.07 us | 1.071 ms | 5.20x | 4.20x |
| `base64` | `optimized` | 186.51 us | 200.66 us | 358.57 us | 826.44 us | 4.43x | 2.30x |
| `lz_compress` | `idiomatic` | 175.38 us | 232.70 us | 247.12 us | 643.77 us | 3.67x | 2.61x |
| `lz_compress` | `optimized` | 164.78 us | 166.54 us | 257.78 us | 596.55 us | 3.62x | 2.31x |
| `expr_eval` | `idiomatic` | 251.20 us | 249.09 us | 313.92 us | 3.118 ms | 12.41x | 9.93x |
| `expr_eval` | `optimized` | 237.48 us | 248.40 us | 263.05 us | 1.617 ms | 6.81x | 6.15x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.070 ms | 898.38 us | 1.341 ms | 6.686 ms | 0.95x | 4.98x |
| `sort_u64` | `optimized` | 598.06 us | 615.39 us | 734.62 us | 1.411 ms | 2.36x | 1.92x |
| `sort_u32` | `idiomatic` | 7.162 ms | 881.62 us | 1.299 ms | 6.427 ms | 0.90x | 4.95x |
| `sort_u32` | `optimized` | 280.38 us | 283.47 us | 343.86 us | 727.72 us | 2.60x | 2.12x |
| `binary_search` | `idiomatic` | 5.727 ms | 2.008 ms | 6.055 ms | 6.737 ms | 1.18x | 1.11x |
| `binary_search` | `optimized` | 5.688 ms | 6.474 ms | 1.947 ms | 2.919 ms | 0.51x | 1.50x |
| `string_search` | `idiomatic` | 2.546 ms | 2.995 ms | 2.267 ms | 8.472 ms | 3.33x | 3.74x |
| `string_search` | `optimized` | 339.01 us | 405.01 us | 1.873 ms | 2.713 ms | 8.00x | 1.45x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 871.41 us | 669.50 us | 660.43 us | 1.183 ms | 1.36x | 1.79x |
| `dijkstra` | `optimized` | 345.20 us | 338.15 us | 381.85 us | 679.23 us | 1.97x | 1.78x |
| `kruskal_mst` | `idiomatic` | 4.227 ms | 653.85 us | 917.09 us | 4.450 ms | 1.05x | 4.85x |
| `kruskal_mst` | `optimized` | 175.57 us | 197.82 us | 208.04 us | 1.275 ms | 7.26x | 6.13x |
| `graph_scc_bfs` | `idiomatic` | 267.95 us | 347.23 us | 423.52 us | 1.823 ms | 6.80x | 4.31x |
| `graph_scc_bfs` | `optimized` | 361.71 us | 237.77 us | 379.54 us | 1.531 ms | 4.23x | 4.03x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.603 ms | 4.310 ms | 2.120 ms | 4.753 ms | 1.83x | 2.24x |
| `hashmap_u64` | `optimized` | 922.71 us | 1.021 ms | 1.001 ms | 2.890 ms | 3.13x | 2.89x |
| `hashmap_str` | `idiomatic` | 304.37 us | 1.185 ms | 300.42 us | 3.240 ms | 10.65x | 10.79x |
| `hashmap_str` | `optimized` | 113.33 us | 117.09 us | 235.47 us | 2.168 ms | 19.13x | 9.21x |
| `btree_ordered` | `stdlib` | 3.716 ms | 3.365 ms | 3.832 ms | 5.453 ms | 1.47x | 1.42x |
| `bitset_ops` | `idiomatic` | 855.82 us | 856.89 us | 4.125 ms | 782.15 us | 0.91x | 0.19x |
| `bitset_ops` | `optimized` | 151.50 us | 164.11 us | 377.71 us | 2.208 ms | 14.57x | 5.85x |
| `lru_cache` | `stdlib` | 258.60 us | 265.71 us | 270.49 us | 2.510 ms | 9.71x | 9.28x |
| `fenwick_tree` | `stdlib` | 3.575 ms | 2.167 ms | 2.264 ms | 3.268 ms | 0.91x | 1.44x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
