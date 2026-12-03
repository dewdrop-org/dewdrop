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
| **All benchmarks** | 51 | 1.00x | 0.91x | 1.19x | 3.72x |
| Idiomatic / Stdlib | 27 | 1.00x | 0.81x | 0.92x | 2.95x |
| Best-Case Optimized | 24 | 1.00x | 1.03x | 1.59x | 4.84x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.65x | 3.92x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.98x | 1.28x | 3.49x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.00x | 1.30x | 5.75x |
| Sorting & Substring Search | 8 | 1.00x | 0.54x | 0.74x | 2.04x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 3.22x |
| Standard Library & Data Structures | 9 | 1.00x | 1.20x | 1.34x | 4.30x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 426 ms / 48.7 KiB | 2082 ms / 1993.7 KiB | 457 ms / 94.9 KiB | 544 ms / 323.0 KiB |
| `02_int_crypto` | 465 ms / 32.6 KiB | 1913 ms / 1967.2 KiB | 457 ms / 94.7 KiB | 543 ms / 312.5 KiB |
| `03_parsing_codecs` | 377 ms / 33.0 KiB | 1981 ms / 1982.9 KiB | 659 ms / 99.0 KiB | 541 ms / 300.0 KiB |
| `04_sorting_search` | 388 ms / 41.0 KiB | 2000 ms / 1994.2 KiB | 462 ms / 91.2 KiB | 538 ms / 288.8 KiB |
| `05_graphs` | 213 ms / 33.2 KiB | 1847 ms / 1969.7 KiB | 411 ms / 90.6 KiB | 538 ms / 291.4 KiB |
| `06_stdlib_collections` | 451 ms / 41.2 KiB | 2149 ms / 2022.3 KiB | 560 ms / 95.0 KiB | 551 ms / 289.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.323 ms | 1.716 ms | 2.307 ms | 13.680 ms | 10.34x | 5.93x |
| `nbody` | `optimized` | 1.993 ms | 2.129 ms | 2.301 ms | 8.654 ms | 4.34x | 3.76x |
| `mandelbrot` | `idiomatic` | 8.214 ms | 8.418 ms | 8.457 ms | 9.678 ms | 1.18x | 1.14x |
| `mandelbrot` | `optimized` | 583.81 us | 614.75 us | 1.330 ms | 2.260 ms | 3.87x | 1.70x |
| `matmul` | `idiomatic` | 1.399 ms | 1.430 ms | 1.485 ms | 2.105 ms | 1.50x | 1.42x |
| `matmul` | `optimized` | 94.33 us | 137.90 us | 510.19 us | 767.54 us | 8.14x | 1.50x |
| `spectral_norm` | `idiomatic` | 5.897 ms | 4.005 ms | 6.519 ms | 7.510 ms | 1.27x | 1.15x |
| `spectral_norm` | `optimized` | 1.842 ms | 1.891 ms | 6.154 ms | 5.270 ms | 2.86x | 0.86x |
| `raytrace_spheres` | `idiomatic` | 464.47 us | 507.06 us | 583.60 us | 8.617 ms | 18.55x | 14.77x |
| `raytrace_spheres` | `optimized` | 350.89 us | 409.38 us | 419.42 us | 1.766 ms | 5.03x | 4.21x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 620.46 us | 678.12 us | 962.35 us | 3.578 ms | 5.77x | 3.72x |
| `sieve` | `optimized` | 438.80 us | 455.82 us | 511.60 us | 1.363 ms | 3.11x | 2.66x |
| `sha256` | `idiomatic` | 951.12 us | 711.16 us | 626.28 us | 1.364 ms | 1.43x | 2.18x |
| `sha256` | `optimized` | 615.52 us | 652.27 us | 623.24 us | 1.547 ms | 2.51x | 2.48x |
| `chacha20` | `idiomatic` | 1.172 ms | 1.233 ms | 1.461 ms | 4.783 ms | 4.08x | 3.27x |
| `chacha20` | `optimized` | 177.70 us | 171.73 us | 505.75 us | 1.323 ms | 7.45x | 2.62x |
| `fft` | `idiomatic` | 112.36 us | 128.29 us | 135.37 us | 333.39 us | 2.97x | 2.46x |
| `fft` | `optimized` | 79.58 us | 63.50 us | 112.54 us | 301.43 us | 3.79x | 2.68x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 105.79 us | 57.12 us | 69.19 us | 252.82 us | 2.39x | 3.65x |
| `json_parse` | `optimized` | 55.50 us | 53.32 us | 93.69 us | 511.22 us | 9.21x | 5.46x |
| `csv_parse` | `idiomatic` | 415.36 us | 460.35 us | 380.32 us | 1.222 ms | 2.94x | 3.21x |
| `csv_parse` | `optimized` | 253.82 us | 263.77 us | 456.71 us | 1.228 ms | 4.84x | 2.69x |
| `base64` | `idiomatic` | 206.55 us | 244.07 us | 250.06 us | 2.064 ms | 9.99x | 8.25x |
| `base64` | `optimized` | 191.87 us | 195.28 us | 372.73 us | 896.96 us | 4.67x | 2.41x |
| `lz_compress` | `idiomatic` | 174.55 us | 233.04 us | 248.23 us | 757.82 us | 4.34x | 3.05x |
| `lz_compress` | `optimized` | 164.35 us | 168.98 us | 258.15 us | 769.03 us | 4.68x | 2.98x |
| `expr_eval` | `idiomatic` | 248.76 us | 248.35 us | 315.24 us | 3.384 ms | 13.60x | 10.73x |
| `expr_eval` | `optimized` | 233.46 us | 248.80 us | 264.56 us | 2.289 ms | 9.80x | 8.65x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.246 ms | 895.72 us | 1.309 ms | 7.625 ms | 1.05x | 5.83x |
| `sort_u64` | `optimized` | 605.04 us | 622.42 us | 730.12 us | 2.171 ms | 3.59x | 2.97x |
| `sort_u32` | `idiomatic` | 7.248 ms | 877.01 us | 1.284 ms | 7.030 ms | 0.97x | 5.47x |
| `sort_u32` | `optimized` | 276.41 us | 281.65 us | 344.32 us | 1.059 ms | 3.83x | 3.07x |
| `binary_search` | `idiomatic` | 5.768 ms | 1.863 ms | 6.059 ms | 7.224 ms | 1.25x | 1.19x |
| `binary_search` | `optimized` | 5.561 ms | 6.435 ms | 1.933 ms | 2.945 ms | 0.53x | 1.52x |
| `string_search` | `idiomatic` | 2.599 ms | 2.897 ms | 2.318 ms | 10.474 ms | 4.03x | 4.52x |
| `string_search` | `optimized` | 337.63 us | 378.68 us | 1.875 ms | 2.675 ms | 7.92x | 1.43x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 875.82 us | 668.96 us | 658.65 us | 1.325 ms | 1.51x | 2.01x |
| `dijkstra` | `optimized` | 332.66 us | 348.43 us | 378.75 us | 741.62 us | 2.23x | 1.96x |
| `kruskal_mst` | `idiomatic` | 4.277 ms | 652.08 us | 917.69 us | 4.857 ms | 1.14x | 5.29x |
| `kruskal_mst` | `optimized` | 173.84 us | 199.10 us | 209.18 us | 1.696 ms | 9.76x | 8.11x |
| `graph_scc_bfs` | `idiomatic` | 265.04 us | 354.88 us | 427.54 us | 1.836 ms | 6.93x | 4.29x |
| `graph_scc_bfs` | `optimized` | 364.41 us | 235.23 us | 380.67 us | 1.583 ms | 4.34x | 4.16x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.601 ms | 4.320 ms | 2.050 ms | 5.089 ms | 1.96x | 2.48x |
| `hashmap_u64` | `optimized` | 994.41 us | 1.020 ms | 1.003 ms | 3.070 ms | 3.09x | 3.06x |
| `hashmap_str` | `idiomatic` | 292.44 us | 1.185 ms | 296.81 us | 4.869 ms | 16.65x | 16.40x |
| `hashmap_str` | `optimized` | 112.55 us | 117.17 us | 236.61 us | 3.451 ms | 30.67x | 14.59x |
| `btree_ordered` | `stdlib` | 3.827 ms | 3.378 ms | 3.791 ms | 5.543 ms | 1.45x | 1.46x |
| `bitset_ops` | `idiomatic` | 847.37 us | 878.42 us | 4.090 ms | 816.32 us | 0.96x | 0.20x |
| `bitset_ops` | `optimized` | 152.00 us | 163.16 us | 387.38 us | 1.917 ms | 12.61x | 4.95x |
| `lru_cache` | `stdlib` | 245.72 us | 272.39 us | 265.25 us | 2.612 ms | 10.63x | 9.85x |
| `fenwick_tree` | `stdlib` | 3.544 ms | 2.276 ms | 2.287 ms | 3.116 ms | 0.88x | 1.36x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
