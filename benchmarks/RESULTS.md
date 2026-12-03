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
| **All benchmarks** | 51 | 1.00x | 0.92x | 1.20x | 3.87x |
| Idiomatic / Stdlib | 27 | 1.00x | 0.82x | 0.93x | 3.09x |
| Best-Case Optimized | 24 | 1.00x | 1.04x | 1.59x | 4.97x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.64x | 4.25x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.35x | 3.78x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.01x | 1.28x | 5.90x |
| Sorting & Substring Search | 8 | 1.00x | 0.54x | 0.74x | 2.03x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.86x | 3.24x |
| Standard Library & Data Structures | 9 | 1.00x | 1.21x | 1.36x | 4.43x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 426 ms / 48.7 KiB | 2060 ms / 1993.7 KiB | 465 ms / 94.9 KiB | 549 ms / 338.1 KiB |
| `02_int_crypto` | 460 ms / 32.6 KiB | 1934 ms / 1967.2 KiB | 457 ms / 94.7 KiB | 543 ms / 317.0 KiB |
| `03_parsing_codecs` | 393 ms / 33.0 KiB | 1988 ms / 1982.9 KiB | 642 ms / 99.0 KiB | 539 ms / 303.9 KiB |
| `04_sorting_search` | 396 ms / 41.0 KiB | 2006 ms / 1994.2 KiB | 461 ms / 91.2 KiB | 552 ms / 292.9 KiB |
| `05_graphs` | 205 ms / 33.2 KiB | 1818 ms / 1969.7 KiB | 411 ms / 90.6 KiB | 539 ms / 295.2 KiB |
| `06_stdlib_collections` | 443 ms / 41.2 KiB | 2143 ms / 2022.3 KiB | 547 ms / 95.0 KiB | 537 ms / 294.2 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.339 ms | 1.718 ms | 2.300 ms | 13.675 ms | 10.21x | 5.95x |
| `nbody` | `optimized` | 1.984 ms | 2.201 ms | 2.304 ms | 8.649 ms | 4.36x | 3.75x |
| `mandelbrot` | `idiomatic` | 8.204 ms | 8.420 ms | 8.481 ms | 9.705 ms | 1.18x | 1.14x |
| `mandelbrot` | `optimized` | 591.28 us | 615.77 us | 1.329 ms | 2.267 ms | 3.83x | 1.71x |
| `matmul` | `idiomatic` | 1.400 ms | 1.447 ms | 1.437 ms | 2.072 ms | 1.48x | 1.44x |
| `matmul` | `optimized` | 94.01 us | 138.73 us | 513.99 us | 768.09 us | 8.17x | 1.49x |
| `spectral_norm` | `idiomatic` | 5.897 ms | 3.889 ms | 6.515 ms | 7.773 ms | 1.32x | 1.19x |
| `spectral_norm` | `optimized` | 1.832 ms | 1.870 ms | 6.078 ms | 5.601 ms | 3.06x | 0.92x |
| `raytrace_spheres` | `idiomatic` | 464.77 us | 506.97 us | 583.76 us | 18.237 ms | 39.24x | 31.24x |
| `raytrace_spheres` | `optimized` | 353.35 us | 410.02 us | 420.39 us | 1.762 ms | 4.99x | 4.19x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 631.05 us | 657.73 us | 990.67 us | 3.461 ms | 5.48x | 3.49x |
| `sieve` | `optimized` | 446.17 us | 457.51 us | 501.55 us | 1.086 ms | 2.43x | 2.17x |
| `sha256` | `idiomatic` | 609.37 us | 722.92 us | 627.32 us | 1.353 ms | 2.22x | 2.16x |
| `sha256` | `optimized` | 595.90 us | 634.99 us | 628.49 us | 1.547 ms | 2.60x | 2.46x |
| `chacha20` | `idiomatic` | 1.170 ms | 1.240 ms | 1.444 ms | 4.777 ms | 4.08x | 3.31x |
| `chacha20` | `optimized` | 171.57 us | 177.44 us | 511.64 us | 2.366 ms | 13.79x | 4.62x |
| `fft` | `idiomatic` | 115.18 us | 124.70 us | 139.80 us | 327.59 us | 2.84x | 2.34x |
| `fft` | `optimized` | 88.28 us | 61.76 us | 112.98 us | 298.54 us | 3.38x | 2.64x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 105.69 us | 57.53 us | 65.45 us | 253.38 us | 2.40x | 3.87x |
| `json_parse` | `optimized` | 56.24 us | 53.48 us | 93.97 us | 509.15 us | 9.05x | 5.42x |
| `csv_parse` | `idiomatic` | 421.45 us | 466.89 us | 373.72 us | 1.282 ms | 3.04x | 3.43x |
| `csv_parse` | `optimized` | 254.96 us | 274.48 us | 459.51 us | 1.263 ms | 4.95x | 2.75x |
| `base64` | `idiomatic` | 217.37 us | 247.09 us | 251.35 us | 2.070 ms | 9.52x | 8.24x |
| `base64` | `optimized` | 188.32 us | 198.03 us | 366.86 us | 899.85 us | 4.78x | 2.45x |
| `lz_compress` | `idiomatic` | 175.30 us | 245.05 us | 248.24 us | 763.66 us | 4.36x | 3.08x |
| `lz_compress` | `optimized` | 164.78 us | 167.52 us | 258.32 us | 774.70 us | 4.70x | 3.00x |
| `expr_eval` | `idiomatic` | 251.35 us | 248.64 us | 317.49 us | 4.146 ms | 16.50x | 13.06x |
| `expr_eval` | `optimized` | 233.24 us | 257.31 us | 263.60 us | 2.355 ms | 10.10x | 8.93x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.108 ms | 899.00 us | 1.296 ms | 7.031 ms | 0.99x | 5.43x |
| `sort_u64` | `optimized` | 606.96 us | 646.24 us | 725.27 us | 2.191 ms | 3.61x | 3.02x |
| `sort_u32` | `idiomatic` | 7.019 ms | 879.88 us | 1.293 ms | 6.945 ms | 0.99x | 5.37x |
| `sort_u32` | `optimized` | 273.91 us | 281.38 us | 346.08 us | 1.069 ms | 3.90x | 3.09x |
| `binary_search` | `idiomatic` | 5.883 ms | 1.853 ms | 6.046 ms | 7.244 ms | 1.23x | 1.20x |
| `binary_search` | `optimized` | 5.665 ms | 6.305 ms | 1.910 ms | 2.959 ms | 0.52x | 1.55x |
| `string_search` | `idiomatic` | 2.591 ms | 2.908 ms | 2.343 ms | 10.467 ms | 4.04x | 4.47x |
| `string_search` | `optimized` | 338.76 us | 365.28 us | 1.876 ms | 2.720 ms | 8.03x | 1.45x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 876.44 us | 693.87 us | 667.13 us | 1.329 ms | 1.52x | 1.99x |
| `dijkstra` | `optimized` | 339.91 us | 339.30 us | 401.15 us | 730.28 us | 2.15x | 1.82x |
| `kruskal_mst` | `idiomatic` | 4.306 ms | 652.01 us | 937.11 us | 4.906 ms | 1.14x | 5.24x |
| `kruskal_mst` | `optimized` | 173.74 us | 199.18 us | 206.29 us | 1.790 ms | 10.30x | 8.68x |
| `graph_scc_bfs` | `idiomatic` | 264.00 us | 362.33 us | 421.93 us | 1.846 ms | 6.99x | 4.37x |
| `graph_scc_bfs` | `optimized` | 358.82 us | 235.80 us | 387.44 us | 1.557 ms | 4.34x | 4.02x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.610 ms | 4.333 ms | 2.062 ms | 4.885 ms | 1.87x | 2.37x |
| `hashmap_u64` | `optimized` | 933.54 us | 1.021 ms | 1.007 ms | 3.089 ms | 3.31x | 3.07x |
| `hashmap_str` | `idiomatic` | 307.28 us | 1.179 ms | 297.26 us | 4.938 ms | 16.07x | 16.61x |
| `hashmap_str` | `optimized` | 112.17 us | 116.80 us | 235.12 us | 3.385 ms | 30.17x | 14.40x |
| `btree_ordered` | `stdlib` | 3.733 ms | 3.427 ms | 3.997 ms | 5.872 ms | 1.57x | 1.47x |
| `bitset_ops` | `idiomatic` | 843.73 us | 862.99 us | 4.155 ms | 819.69 us | 0.97x | 0.20x |
| `bitset_ops` | `optimized` | 152.10 us | 169.21 us | 378.60 us | 2.195 ms | 14.43x | 5.80x |
| `lru_cache` | `stdlib` | 246.77 us | 278.71 us | 265.73 us | 2.701 ms | 10.94x | 10.16x |
| `fenwick_tree` | `stdlib` | 3.422 ms | 2.157 ms | 2.228 ms | 3.094 ms | 0.90x | 1.39x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
