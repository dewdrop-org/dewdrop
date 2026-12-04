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
| **All benchmarks** | 51 | 1.00x | 0.91x | 1.19x | 2.98x |
| Idiomatic / Stdlib | 27 | 1.00x | 0.82x | 0.94x | 2.34x |
| Best-Case Optimized | 24 | 1.00x | 1.03x | 1.57x | 3.91x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.63x | 2.94x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.34x | 3.22x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.00x | 1.28x | 4.19x |
| Sorting & Substring Search | 8 | 1.00x | 0.53x | 0.74x | 1.59x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.86x | 2.76x |
| Standard Library & Data Structures | 9 | 1.00x | 1.18x | 1.35x | 3.54x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 421 ms / 48.7 KiB | 2008 ms / 1993.7 KiB | 477 ms / 94.9 KiB | 560 ms / 306.8 KiB |
| `02_int_crypto` | 459 ms / 32.6 KiB | 1851 ms / 1967.2 KiB | 453 ms / 94.7 KiB | 546 ms / 285.5 KiB |
| `03_parsing_codecs` | 383 ms / 33.0 KiB | 1911 ms / 1982.9 KiB | 640 ms / 99.0 KiB | 558 ms / 288.6 KiB |
| `04_sorting_search` | 391 ms / 41.0 KiB | 1920 ms / 1994.2 KiB | 461 ms / 91.2 KiB | 540 ms / 275.9 KiB |
| `05_graphs` | 204 ms / 33.2 KiB | 1768 ms / 1969.7 KiB | 408 ms / 90.6 KiB | 542 ms / 278.9 KiB |
| `06_stdlib_collections` | 442 ms / 41.2 KiB | 2060 ms / 2022.3 KiB | 543 ms / 95.0 KiB | 541 ms / 277.2 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.328 ms | 1.761 ms | 2.220 ms | 9.606 ms | 7.24x | 4.33x |
| `nbody` | `optimized` | 2.068 ms | 2.109 ms | 2.295 ms | 5.075 ms | 2.45x | 2.21x |
| `mandelbrot` | `idiomatic` | 8.616 ms | 8.383 ms | 8.843 ms | 9.310 ms | 1.08x | 1.05x |
| `mandelbrot` | `optimized` | 577.49 us | 628.96 us | 1.313 ms | 1.937 ms | 3.35x | 1.48x |
| `matmul` | `idiomatic` | 1.395 ms | 1.420 ms | 1.446 ms | 1.969 ms | 1.41x | 1.36x |
| `matmul` | `optimized` | 93.39 us | 138.64 us | 517.89 us | 661.34 us | 7.08x | 1.28x |
| `spectral_norm` | `idiomatic` | 5.788 ms | 4.010 ms | 6.355 ms | 7.222 ms | 1.25x | 1.14x |
| `spectral_norm` | `optimized` | 1.910 ms | 1.809 ms | 6.114 ms | 4.561 ms | 2.39x | 0.75x |
| `raytrace_spheres` | `idiomatic` | 464.17 us | 504.98 us | 600.79 us | 2.604 ms | 5.61x | 4.33x |
| `raytrace_spheres` | `optimized` | 350.83 us | 419.22 us | 406.92 us | 1.586 ms | 4.52x | 3.90x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 625.27 us | 665.39 us | 969.11 us | 2.970 ms | 4.75x | 3.06x |
| `sieve` | `optimized` | 436.64 us | 458.95 us | 499.09 us | 957.27 us | 2.19x | 1.92x |
| `sha256` | `idiomatic` | 608.84 us | 709.50 us | 628.88 us | 1.252 ms | 2.06x | 1.99x |
| `sha256` | `optimized` | 598.55 us | 629.66 us | 615.63 us | 1.285 ms | 2.15x | 2.09x |
| `chacha20` | `idiomatic` | 1.133 ms | 1.256 ms | 1.424 ms | 5.447 ms | 4.81x | 3.83x |
| `chacha20` | `optimized` | 171.71 us | 171.76 us | 504.69 us | 1.365 ms | 7.95x | 2.70x |
| `fft` | `idiomatic` | 114.51 us | 124.91 us | 131.01 us | 228.91 us | 2.00x | 1.75x |
| `fft` | `optimized` | 82.66 us | 65.20 us | 109.20 us | 270.65 us | 3.27x | 2.48x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 108.33 us | 57.41 us | 64.81 us | 223.56 us | 2.06x | 3.45x |
| `json_parse` | `optimized` | 55.46 us | 52.98 us | 95.73 us | 332.97 us | 6.00x | 3.48x |
| `csv_parse` | `idiomatic` | 411.38 us | 473.61 us | 374.05 us | 786.43 us | 1.91x | 2.10x |
| `csv_parse` | `optimized` | 259.22 us | 262.83 us | 455.24 us | 1.078 ms | 4.16x | 2.37x |
| `base64` | `idiomatic` | 206.39 us | 243.45 us | 256.88 us | 896.33 us | 4.34x | 3.49x |
| `base64` | `optimized` | 186.61 us | 200.90 us | 368.66 us | 822.66 us | 4.41x | 2.23x |
| `lz_compress` | `idiomatic` | 183.85 us | 232.43 us | 248.85 us | 579.08 us | 3.15x | 2.33x |
| `lz_compress` | `optimized` | 168.26 us | 167.45 us | 258.52 us | 608.70 us | 3.62x | 2.35x |
| `expr_eval` | `idiomatic` | 252.33 us | 248.78 us | 326.13 us | 3.114 ms | 12.34x | 9.55x |
| `expr_eval` | `optimized` | 238.14 us | 252.43 us | 261.14 us | 1.498 ms | 6.29x | 5.74x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.243 ms | 897.55 us | 1.300 ms | 5.972 ms | 0.82x | 4.59x |
| `sort_u64` | `optimized` | 597.64 us | 613.94 us | 722.64 us | 1.413 ms | 2.36x | 1.95x |
| `sort_u32` | `idiomatic` | 7.072 ms | 877.50 us | 1.279 ms | 5.828 ms | 0.82x | 4.56x |
| `sort_u32` | `optimized` | 284.16 us | 281.73 us | 336.77 us | 713.28 us | 2.51x | 2.12x |
| `binary_search` | `idiomatic` | 5.714 ms | 1.820 ms | 6.291 ms | 6.836 ms | 1.20x | 1.09x |
| `binary_search` | `optimized` | 5.501 ms | 6.372 ms | 1.921 ms | 2.887 ms | 0.52x | 1.50x |
| `string_search` | `idiomatic` | 2.592 ms | 2.893 ms | 2.386 ms | 6.012 ms | 2.32x | 2.52x |
| `string_search` | `optimized` | 353.64 us | 361.34 us | 1.871 ms | 2.501 ms | 7.07x | 1.34x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 869.06 us | 673.73 us | 663.40 us | 1.103 ms | 1.27x | 1.66x |
| `dijkstra` | `optimized` | 330.95 us | 337.72 us | 387.69 us | 682.36 us | 2.06x | 1.76x |
| `kruskal_mst` | `idiomatic` | 4.290 ms | 653.54 us | 947.59 us | 4.120 ms | 0.96x | 4.35x |
| `kruskal_mst` | `optimized` | 173.93 us | 201.87 us | 214.14 us | 1.276 ms | 7.34x | 5.96x |
| `graph_scc_bfs` | `idiomatic` | 259.07 us | 349.63 us | 420.63 us | 1.488 ms | 5.74x | 3.54x |
| `graph_scc_bfs` | `optimized` | 367.50 us | 240.01 us | 384.90 us | 1.536 ms | 4.18x | 3.99x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.598 ms | 4.297 ms | 2.143 ms | 4.417 ms | 1.70x | 2.06x |
| `hashmap_u64` | `optimized` | 922.94 us | 1.012 ms | 999.71 us | 2.777 ms | 3.01x | 2.78x |
| `hashmap_str` | `idiomatic` | 299.58 us | 1.190 ms | 297.37 us | 2.632 ms | 8.79x | 8.85x |
| `hashmap_str` | `optimized` | 113.75 us | 117.17 us | 233.60 us | 1.973 ms | 17.34x | 8.45x |
| `btree_ordered` | `stdlib` | 3.713 ms | 3.362 ms | 3.983 ms | 5.328 ms | 1.44x | 1.34x |
| `bitset_ops` | `idiomatic` | 861.80 us | 862.78 us | 4.082 ms | 737.33 us | 0.86x | 0.18x |
| `bitset_ops` | `optimized` | 156.67 us | 169.25 us | 376.39 us | 1.811 ms | 11.56x | 4.81x |
| `lru_cache` | `stdlib` | 254.94 us | 271.15 us | 268.86 us | 2.372 ms | 9.30x | 8.82x |
| `fenwick_tree` | `stdlib` | 3.612 ms | 2.097 ms | 2.226 ms | 3.066 ms | 0.85x | 1.38x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
