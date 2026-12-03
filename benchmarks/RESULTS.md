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
| **All benchmarks** | 51 | 1.00x | 0.92x | 1.20x | 4.19x |
| Idiomatic / Stdlib | 27 | 1.00x | 0.83x | 0.93x | 3.37x |
| Best-Case Optimized | 24 | 1.00x | 1.03x | 1.58x | 5.35x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.04x | 1.60x | 4.48x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.06x | 1.36x | 3.89x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.30x | 6.97x |
| Sorting & Substring Search | 8 | 1.00x | 0.53x | 0.74x | 2.13x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 3.47x |
| Standard Library & Data Structures | 9 | 1.00x | 1.22x | 1.36x | 4.88x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 458 ms / 48.7 KiB | 2211 ms / 1993.7 KiB | 480 ms / 94.9 KiB | 551 ms / 342.5 KiB |
| `02_int_crypto` | 477 ms / 32.6 KiB | 1997 ms / 1967.2 KiB | 475 ms / 94.7 KiB | 554 ms / 326.7 KiB |
| `03_parsing_codecs` | 402 ms / 33.0 KiB | 2066 ms / 1982.9 KiB | 680 ms / 99.0 KiB | 552 ms / 314.9 KiB |
| `04_sorting_search` | 404 ms / 41.0 KiB | 2069 ms / 1994.2 KiB | 473 ms / 91.2 KiB | 548 ms / 302.2 KiB |
| `05_graphs` | 213 ms / 33.2 KiB | 1885 ms / 1969.7 KiB | 421 ms / 90.6 KiB | 547 ms / 305.3 KiB |
| `06_stdlib_collections` | 456 ms / 41.2 KiB | 2213 ms / 2022.3 KiB | 559 ms / 95.0 KiB | 597 ms / 303.8 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.438 ms | 1.748 ms | 2.302 ms | 14.561 ms | 10.13x | 6.32x |
| `nbody` | `optimized` | 2.132 ms | 2.193 ms | 2.341 ms | 9.292 ms | 4.36x | 3.97x |
| `mandelbrot` | `idiomatic` | 8.856 ms | 8.750 ms | 8.583 ms | 9.459 ms | 1.07x | 1.10x |
| `mandelbrot` | `optimized` | 623.42 us | 622.33 us | 1.346 ms | 2.375 ms | 3.81x | 1.76x |
| `matmul` | `idiomatic` | 1.450 ms | 1.477 ms | 1.468 ms | 2.119 ms | 1.46x | 1.44x |
| `matmul` | `optimized` | 95.57 us | 143.43 us | 524.78 us | 781.83 us | 8.18x | 1.49x |
| `spectral_norm` | `idiomatic` | 6.081 ms | 3.920 ms | 6.474 ms | 7.786 ms | 1.28x | 1.20x |
| `spectral_norm` | `optimized` | 1.890 ms | 1.885 ms | 6.413 ms | 5.660 ms | 2.99x | 0.88x |
| `raytrace_spheres` | `idiomatic` | 475.64 us | 520.32 us | 595.97 us | 37.845 ms | 79.57x | 63.50x |
| `raytrace_spheres` | `optimized` | 368.88 us | 414.11 us | 436.00 us | 1.848 ms | 5.01x | 4.24x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 649.33 us | 692.00 us | 1.027 ms | 3.909 ms | 6.02x | 3.81x |
| `sieve` | `optimized` | 449.61 us | 472.23 us | 512.86 us | 1.108 ms | 2.46x | 2.16x |
| `sha256` | `idiomatic` | 628.51 us | 730.62 us | 646.07 us | 1.394 ms | 2.22x | 2.16x |
| `sha256` | `optimized` | 606.26 us | 645.30 us | 631.65 us | 1.577 ms | 2.60x | 2.50x |
| `chacha20` | `idiomatic` | 1.166 ms | 1.325 ms | 1.456 ms | 4.926 ms | 4.22x | 3.38x |
| `chacha20` | `optimized` | 174.31 us | 181.48 us | 515.11 us | 2.428 ms | 13.93x | 4.71x |
| `fft` | `idiomatic` | 116.68 us | 134.88 us | 138.46 us | 333.71 us | 2.86x | 2.41x |
| `fft` | `optimized` | 84.12 us | 68.43 us | 114.50 us | 303.09 us | 3.60x | 2.65x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 110.30 us | 58.74 us | 68.81 us | 265.15 us | 2.40x | 3.85x |
| `json_parse` | `optimized` | 56.21 us | 54.30 us | 96.35 us | 602.42 us | 10.72x | 6.25x |
| `csv_parse` | `idiomatic` | 389.90 us | 474.64 us | 379.26 us | 1.372 ms | 3.52x | 3.62x |
| `csv_parse` | `optimized` | 261.78 us | 271.79 us | 471.62 us | 1.562 ms | 5.97x | 3.31x |
| `base64` | `idiomatic` | 217.36 us | 253.49 us | 253.17 us | 4.616 ms | 21.24x | 18.23x |
| `base64` | `optimized` | 192.46 us | 204.99 us | 369.82 us | 929.65 us | 4.83x | 2.51x |
| `lz_compress` | `idiomatic` | 183.36 us | 246.43 us | 259.60 us | 884.56 us | 4.82x | 3.41x |
| `lz_compress` | `optimized` | 168.55 us | 176.99 us | 266.84 us | 829.65 us | 4.92x | 3.11x |
| `expr_eval` | `idiomatic` | 249.84 us | 259.63 us | 327.29 us | 4.750 ms | 19.01x | 14.51x |
| `expr_eval` | `optimized` | 239.69 us | 271.84 us | 270.43 us | 2.599 ms | 10.84x | 9.61x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.311 ms | 904.77 us | 1.313 ms | 7.730 ms | 1.06x | 5.89x |
| `sort_u64` | `optimized` | 621.00 us | 616.92 us | 746.98 us | 2.559 ms | 4.12x | 3.43x |
| `sort_u32` | `idiomatic` | 7.166 ms | 903.88 us | 1.298 ms | 7.321 ms | 1.02x | 5.64x |
| `sort_u32` | `optimized` | 290.65 us | 284.04 us | 355.31 us | 1.244 ms | 4.28x | 3.50x |
| `binary_search` | `idiomatic` | 6.201 ms | 1.840 ms | 6.454 ms | 7.415 ms | 1.20x | 1.15x |
| `binary_search` | `optimized` | 5.875 ms | 6.284 ms | 2.079 ms | 3.105 ms | 0.53x | 1.49x |
| `string_search` | `idiomatic` | 2.596 ms | 2.957 ms | 2.412 ms | 11.562 ms | 4.45x | 4.79x |
| `string_search` | `optimized` | 365.99 us | 392.56 us | 1.954 ms | 2.901 ms | 7.93x | 1.48x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 882.95 us | 689.76 us | 681.55 us | 1.248 ms | 1.41x | 1.83x |
| `dijkstra` | `optimized` | 341.37 us | 350.50 us | 389.77 us | 1.052 ms | 3.08x | 2.70x |
| `kruskal_mst` | `idiomatic` | 4.314 ms | 653.37 us | 946.27 us | 5.335 ms | 1.24x | 5.64x |
| `kruskal_mst` | `optimized` | 178.88 us | 199.60 us | 213.88 us | 2.101 ms | 11.75x | 9.82x |
| `graph_scc_bfs` | `idiomatic` | 271.19 us | 359.89 us | 425.25 us | 1.623 ms | 5.98x | 3.82x |
| `graph_scc_bfs` | `optimized` | 364.71 us | 241.70 us | 384.23 us | 1.672 ms | 4.59x | 4.35x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.712 ms | 4.422 ms | 2.105 ms | 5.078 ms | 1.87x | 2.41x |
| `hashmap_u64` | `optimized` | 980.35 us | 1.049 ms | 1.022 ms | 4.314 ms | 4.40x | 4.22x |
| `hashmap_str` | `idiomatic` | 297.40 us | 1.180 ms | 301.17 us | 5.782 ms | 19.44x | 19.20x |
| `hashmap_str` | `optimized` | 114.20 us | 118.84 us | 234.77 us | 3.919 ms | 34.31x | 16.69x |
| `btree_ordered` | `stdlib` | 3.940 ms | 3.543 ms | 3.913 ms | 5.875 ms | 1.49x | 1.50x |
| `bitset_ops` | `idiomatic` | 843.35 us | 904.97 us | 4.302 ms | 1.022 ms | 1.21x | 0.24x |
| `bitset_ops` | `optimized` | 155.22 us | 169.43 us | 385.32 us | 2.360 ms | 15.21x | 6.13x |
| `lru_cache` | `stdlib` | 247.16 us | 268.42 us | 267.34 us | 2.755 ms | 11.15x | 10.31x |
| `fenwick_tree` | `stdlib` | 3.408 ms | 2.417 ms | 2.313 ms | 3.170 ms | 0.93x | 1.37x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
