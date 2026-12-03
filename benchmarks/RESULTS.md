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
| **All benchmarks** | 51 | 1.00x | 0.91x | 1.19x | 4.71x |
| Idiomatic / Stdlib | 27 | 1.00x | 0.83x | 0.93x | 4.00x |
| Best-Case Optimized | 24 | 1.00x | 1.02x | 1.57x | 5.67x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.63x | 5.19x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.33x | 5.05x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.00x | 1.28x | 8.04x |
| Sorting & Substring Search | 8 | 1.00x | 0.53x | 0.74x | 2.24x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.86x | 3.70x |
| Standard Library & Data Structures | 9 | 1.00x | 1.21x | 1.35x | 5.01x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 423 ms / 48.7 KiB | 1996 ms / 1993.7 KiB | 460 ms / 94.9 KiB | 547 ms / 331.6 KiB |
| `02_int_crypto` | 461 ms / 32.6 KiB | 1857 ms / 1967.2 KiB | 448 ms / 94.7 KiB | 543 ms / 317.5 KiB |
| `03_parsing_codecs` | 385 ms / 33.0 KiB | 1918 ms / 1982.9 KiB | 638 ms / 99.0 KiB | 547 ms / 317.6 KiB |
| `04_sorting_search` | 394 ms / 41.0 KiB | 1939 ms / 1994.2 KiB | 461 ms / 91.2 KiB | 546 ms / 305.6 KiB |
| `05_graphs` | 204 ms / 33.2 KiB | 1745 ms / 1969.7 KiB | 411 ms / 90.6 KiB | 541 ms / 308.2 KiB |
| `06_stdlib_collections` | 446 ms / 41.2 KiB | 2099 ms / 2022.3 KiB | 549 ms / 95.0 KiB | 543 ms / 307.1 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.366 ms | 1.711 ms | 2.235 ms | 30.809 ms | 22.55x | 13.78x |
| `nbody` | `optimized` | 1.990 ms | 2.233 ms | 2.316 ms | 9.012 ms | 4.53x | 3.89x |
| `mandelbrot` | `idiomatic` | 8.205 ms | 8.501 ms | 8.482 ms | 9.507 ms | 1.16x | 1.12x |
| `mandelbrot` | `optimized` | 592.49 us | 615.42 us | 1.313 ms | 2.351 ms | 3.97x | 1.79x |
| `matmul` | `idiomatic` | 1.395 ms | 1.428 ms | 1.492 ms | 2.084 ms | 1.49x | 1.40x |
| `matmul` | `optimized` | 93.13 us | 142.41 us | 510.77 us | 766.44 us | 8.23x | 1.50x |
| `spectral_norm` | `idiomatic` | 5.970 ms | 3.902 ms | 6.410 ms | 8.037 ms | 1.35x | 1.25x |
| `spectral_norm` | `optimized` | 1.844 ms | 1.846 ms | 6.238 ms | 5.723 ms | 3.10x | 0.92x |
| `raytrace_spheres` | `idiomatic` | 465.95 us | 512.43 us | 584.35 us | 51.579 ms | 110.70x | 88.27x |
| `raytrace_spheres` | `optimized` | 352.08 us | 410.71 us | 409.84 us | 1.859 ms | 5.28x | 4.54x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 641.66 us | 659.02 us | 985.29 us | 6.132 ms | 9.56x | 6.22x |
| `sieve` | `optimized` | 441.82 us | 454.30 us | 500.68 us | 1.136 ms | 2.57x | 2.27x |
| `sha256` | `idiomatic` | 622.56 us | 732.64 us | 625.86 us | 1.404 ms | 2.26x | 2.24x |
| `sha256` | `optimized` | 627.13 us | 631.54 us | 625.70 us | 1.567 ms | 2.50x | 2.50x |
| `chacha20` | `idiomatic` | 1.154 ms | 1.231 ms | 1.421 ms | 17.664 ms | 15.30x | 12.43x |
| `chacha20` | `optimized` | 171.78 us | 173.90 us | 516.98 us | 3.263 ms | 19.00x | 6.31x |
| `fft` | `idiomatic` | 115.93 us | 125.64 us | 133.66 us | 340.35 us | 2.94x | 2.55x |
| `fft` | `optimized` | 85.62 us | 64.19 us | 109.68 us | 306.02 us | 3.57x | 2.79x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 108.46 us | 57.24 us | 65.33 us | 266.09 us | 2.45x | 4.07x |
| `json_parse` | `optimized` | 56.49 us | 53.31 us | 94.89 us | 618.93 us | 10.96x | 6.52x |
| `csv_parse` | `idiomatic` | 417.01 us | 473.17 us | 375.95 us | 1.383 ms | 3.32x | 3.68x |
| `csv_parse` | `optimized` | 259.19 us | 264.09 us | 460.09 us | 1.553 ms | 5.99x | 3.37x |
| `base64` | `idiomatic` | 207.31 us | 244.60 us | 250.52 us | 5.281 ms | 25.47x | 21.08x |
| `base64` | `optimized` | 187.43 us | 201.57 us | 358.91 us | 887.97 us | 4.74x | 2.47x |
| `lz_compress` | `idiomatic` | 176.70 us | 232.62 us | 248.01 us | 1.293 ms | 7.32x | 5.21x |
| `lz_compress` | `optimized` | 165.94 us | 166.78 us | 264.69 us | 1.242 ms | 7.48x | 4.69x |
| `expr_eval` | `idiomatic` | 249.90 us | 248.51 us | 315.14 us | 7.141 ms | 28.58x | 22.66x |
| `expr_eval` | `optimized` | 236.84 us | 250.54 us | 267.30 us | 2.668 ms | 11.27x | 9.98x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.110 ms | 899.21 us | 1.306 ms | 7.631 ms | 1.07x | 5.84x |
| `sort_u64` | `optimized` | 604.94 us | 606.04 us | 748.72 us | 2.585 ms | 4.27x | 3.45x |
| `sort_u32` | `idiomatic` | 7.140 ms | 879.69 us | 1.285 ms | 7.424 ms | 1.04x | 5.78x |
| `sort_u32` | `optimized` | 289.85 us | 285.58 us | 334.59 us | 1.269 ms | 4.38x | 3.79x |
| `binary_search` | `idiomatic` | 5.846 ms | 1.878 ms | 6.299 ms | 7.377 ms | 1.26x | 1.17x |
| `binary_search` | `optimized` | 5.599 ms | 6.233 ms | 1.907 ms | 3.494 ms | 0.62x | 1.83x |
| `string_search` | `idiomatic` | 2.533 ms | 2.950 ms | 2.359 ms | 11.427 ms | 4.51x | 4.84x |
| `string_search` | `optimized` | 355.72 us | 361.83 us | 1.929 ms | 3.006 ms | 8.45x | 1.56x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 878.01 us | 667.49 us | 665.52 us | 1.359 ms | 1.55x | 2.04x |
| `dijkstra` | `optimized` | 343.60 us | 340.61 us | 374.16 us | 1.036 ms | 3.02x | 2.77x |
| `kruskal_mst` | `idiomatic` | 4.203 ms | 672.02 us | 920.85 us | 5.382 ms | 1.28x | 5.84x |
| `kruskal_mst` | `optimized` | 174.05 us | 204.05 us | 213.74 us | 2.033 ms | 11.68x | 9.51x |
| `graph_scc_bfs` | `idiomatic` | 260.94 us | 359.97 us | 434.95 us | 1.967 ms | 7.54x | 4.52x |
| `graph_scc_bfs` | `optimized` | 363.45 us | 239.38 us | 393.54 us | 1.781 ms | 4.90x | 4.53x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.869 ms | 4.647 ms | 2.062 ms | 5.266 ms | 1.84x | 2.55x |
| `hashmap_u64` | `optimized` | 988.59 us | 1.041 ms | 1.008 ms | 3.365 ms | 3.40x | 3.34x |
| `hashmap_str` | `idiomatic` | 297.64 us | 1.184 ms | 296.26 us | 5.922 ms | 19.90x | 19.99x |
| `hashmap_str` | `optimized` | 111.50 us | 114.86 us | 235.84 us | 4.261 ms | 38.21x | 18.07x |
| `btree_ordered` | `stdlib` | 3.721 ms | 3.385 ms | 3.902 ms | 5.950 ms | 1.60x | 1.53x |
| `bitset_ops` | `idiomatic` | 851.47 us | 923.42 us | 4.120 ms | 998.94 us | 1.17x | 0.24x |
| `bitset_ops` | `optimized` | 152.86 us | 164.34 us | 385.00 us | 3.068 ms | 20.07x | 7.97x |
| `lru_cache` | `stdlib` | 247.09 us | 272.80 us | 264.75 us | 2.961 ms | 11.98x | 11.18x |
| `fenwick_tree` | `stdlib` | 3.370 ms | 2.271 ms | 2.357 ms | 3.120 ms | 0.93x | 1.32x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
