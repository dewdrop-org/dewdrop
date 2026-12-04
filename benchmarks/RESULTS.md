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
| **All benchmarks** | 51 | 1.00x | 0.92x | 1.19x | 3.37x |
| Idiomatic / Stdlib | 27 | 1.00x | 0.82x | 0.93x | 2.71x |
| Best-Case Optimized | 24 | 1.00x | 1.03x | 1.58x | 4.31x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.64x | 3.45x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.34x | 3.31x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.01x | 1.28x | 5.30x |
| Sorting & Substring Search | 8 | 1.00x | 0.54x | 0.74x | 1.81x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.84x | 2.79x |
| Standard Library & Data Structures | 9 | 1.00x | 1.21x | 1.36x | 4.00x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 419 ms / 48.7 KiB | 1993 ms / 1993.7 KiB | 455 ms / 94.9 KiB | 604 ms / 322.6 KiB |
| `02_int_crypto` | 457 ms / 32.6 KiB | 1843 ms / 1967.2 KiB | 465 ms / 94.7 KiB | 543 ms / 298.1 KiB |
| `03_parsing_codecs` | 382 ms / 33.0 KiB | 1900 ms / 1982.9 KiB | 639 ms / 99.0 KiB | 547 ms / 300.9 KiB |
| `04_sorting_search` | 391 ms / 41.0 KiB | 1932 ms / 1994.2 KiB | 454 ms / 91.2 KiB | 538 ms / 290.3 KiB |
| `05_graphs` | 208 ms / 33.2 KiB | 1760 ms / 1969.7 KiB | 406 ms / 90.6 KiB | 545 ms / 292.9 KiB |
| `06_stdlib_collections` | 446 ms / 41.2 KiB | 2061 ms / 2022.3 KiB | 547 ms / 95.0 KiB | 538 ms / 290.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.328 ms | 1.719 ms | 2.223 ms | 10.596 ms | 7.98x | 4.77x |
| `nbody` | `optimized` | 2.000 ms | 2.099 ms | 2.315 ms | 7.328 ms | 3.66x | 3.17x |
| `mandelbrot` | `idiomatic` | 8.197 ms | 8.387 ms | 8.606 ms | 9.285 ms | 1.13x | 1.08x |
| `mandelbrot` | `optimized` | 575.61 us | 620.42 us | 1.312 ms | 2.139 ms | 3.72x | 1.63x |
| `matmul` | `idiomatic` | 1.436 ms | 1.426 ms | 1.427 ms | 2.020 ms | 1.41x | 1.42x |
| `matmul` | `optimized` | 93.67 us | 138.45 us | 514.24 us | 739.77 us | 7.90x | 1.44x |
| `spectral_norm` | `idiomatic` | 5.779 ms | 3.947 ms | 6.374 ms | 7.520 ms | 1.30x | 1.18x |
| `spectral_norm` | `optimized` | 1.844 ms | 1.809 ms | 6.088 ms | 4.981 ms | 2.70x | 0.82x |
| `raytrace_spheres` | `idiomatic` | 463.75 us | 505.65 us | 596.23 us | 5.409 ms | 11.66x | 9.07x |
| `raytrace_spheres` | `optimized` | 351.12 us | 410.05 us | 407.60 us | 1.515 ms | 4.32x | 3.72x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 620.28 us | 658.35 us | 964.13 us | 3.152 ms | 5.08x | 3.27x |
| `sieve` | `optimized` | 441.82 us | 460.31 us | 499.27 us | 978.04 us | 2.21x | 1.96x |
| `sha256` | `idiomatic` | 606.70 us | 726.69 us | 626.73 us | 1.245 ms | 2.05x | 1.99x |
| `sha256` | `optimized` | 593.46 us | 631.90 us | 616.71 us | 1.256 ms | 2.12x | 2.04x |
| `chacha20` | `idiomatic` | 1.135 ms | 1.236 ms | 1.444 ms | 5.270 ms | 4.64x | 3.65x |
| `chacha20` | `optimized` | 171.27 us | 172.23 us | 510.95 us | 1.320 ms | 7.71x | 2.58x |
| `fft` | `idiomatic` | 121.47 us | 125.17 us | 133.40 us | 315.13 us | 2.59x | 2.36x |
| `fft` | `optimized` | 84.77 us | 63.46 us | 110.89 us | 269.18 us | 3.18x | 2.43x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 105.60 us | 57.97 us | 65.77 us | 224.01 us | 2.12x | 3.41x |
| `json_parse` | `optimized` | 56.45 us | 53.07 us | 93.62 us | 401.49 us | 7.11x | 4.29x |
| `csv_parse` | `idiomatic` | 417.69 us | 465.83 us | 372.09 us | 1.147 ms | 2.75x | 3.08x |
| `csv_parse` | `optimized` | 254.43 us | 269.93 us | 457.05 us | 1.102 ms | 4.33x | 2.41x |
| `base64` | `idiomatic` | 215.38 us | 243.68 us | 249.69 us | 2.038 ms | 9.46x | 8.16x |
| `base64` | `optimized` | 186.88 us | 195.44 us | 370.01 us | 858.22 us | 4.59x | 2.32x |
| `lz_compress` | `idiomatic` | 174.57 us | 242.12 us | 245.85 us | 708.78 us | 4.06x | 2.88x |
| `lz_compress` | `optimized` | 168.20 us | 168.04 us | 257.10 us | 697.15 us | 4.14x | 2.71x |
| `expr_eval` | `idiomatic` | 252.11 us | 245.08 us | 317.55 us | 3.456 ms | 13.71x | 10.88x |
| `expr_eval` | `optimized` | 233.19 us | 255.47 us | 262.94 us | 2.281 ms | 9.78x | 8.67x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.070 ms | 898.29 us | 1.289 ms | 6.686 ms | 0.95x | 5.19x |
| `sort_u64` | `optimized` | 595.06 us | 626.87 us | 727.20 us | 1.588 ms | 2.67x | 2.18x |
| `sort_u32` | `idiomatic` | 7.158 ms | 878.48 us | 1.302 ms | 6.423 ms | 0.90x | 4.93x |
| `sort_u32` | `optimized` | 277.62 us | 282.33 us | 340.42 us | 815.64 us | 2.94x | 2.40x |
| `binary_search` | `idiomatic` | 5.720 ms | 1.811 ms | 6.042 ms | 6.762 ms | 1.18x | 1.12x |
| `binary_search` | `optimized` | 5.512 ms | 6.154 ms | 1.903 ms | 2.897 ms | 0.53x | 1.52x |
| `string_search` | `idiomatic` | 2.555 ms | 2.903 ms | 2.364 ms | 9.359 ms | 3.66x | 3.96x |
| `string_search` | `optimized` | 349.96 us | 379.71 us | 1.872 ms | 2.679 ms | 7.65x | 1.43x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 888.51 us | 670.46 us | 660.07 us | 1.189 ms | 1.34x | 1.80x |
| `dijkstra` | `optimized` | 343.52 us | 338.62 us | 378.92 us | 692.92 us | 2.02x | 1.83x |
| `kruskal_mst` | `idiomatic` | 4.185 ms | 651.61 us | 916.18 us | 4.409 ms | 1.05x | 4.81x |
| `kruskal_mst` | `optimized` | 174.50 us | 199.30 us | 211.75 us | 1.407 ms | 8.06x | 6.65x |
| `graph_scc_bfs` | `idiomatic` | 265.60 us | 352.78 us | 425.73 us | 1.329 ms | 5.00x | 3.12x |
| `graph_scc_bfs` | `optimized` | 368.75 us | 241.22 us | 382.46 us | 1.524 ms | 4.13x | 3.99x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.602 ms | 4.899 ms | 2.133 ms | 4.782 ms | 1.84x | 2.24x |
| `hashmap_u64` | `optimized` | 924.18 us | 1.016 ms | 1.003 ms | 2.964 ms | 3.21x | 2.95x |
| `hashmap_str` | `idiomatic` | 296.39 us | 1.177 ms | 298.41 us | 3.845 ms | 12.97x | 12.88x |
| `hashmap_str` | `optimized` | 111.75 us | 116.13 us | 233.49 us | 2.855 ms | 25.54x | 12.23x |
| `btree_ordered` | `stdlib` | 3.700 ms | 3.364 ms | 3.935 ms | 5.553 ms | 1.50x | 1.41x |
| `bitset_ops` | `idiomatic` | 857.30 us | 855.17 us | 4.118 ms | 720.77 us | 0.84x | 0.18x |
| `bitset_ops` | `optimized` | 151.26 us | 168.36 us | 377.50 us | 1.828 ms | 12.09x | 4.84x |
| `lru_cache` | `stdlib` | 255.41 us | 263.46 us | 265.11 us | 2.583 ms | 10.11x | 9.74x |
| `fenwick_tree` | `stdlib` | 3.632 ms | 2.247 ms | 2.273 ms | 3.128 ms | 0.86x | 1.38x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
