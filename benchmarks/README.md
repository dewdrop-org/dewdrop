# Dewdrop vs C vs Rust vs Goose — Algorithmic Benchmark Suite

A comprehensive, checksum-verified 4-language benchmark suite comparing **Dewdrop** (self-hosted `build/dewdrop-dew`, direct-to-SSA ELF64, static zero-libc Linux binaries) against **C** (`clang -O3 -march=native`), **Rust** (`rustc -C opt-level=3 -C target-cpu=native -C lto=fat`), and **upstream Goose** (the release pinned in `.mise.toml`, built with `goose build -O2` with automatic multi-version `simd fn` and `checkfree fn` bounds-check elimination).

Across **9 suites**, the benchmark covers **39 algorithms** and **75 distinct cases** (both **idiomatic** and **best-case optimized** implementations) × 4 languages = **300 native benchmark results per full run**.

## Suites & Benchmark Catalog

| Suite | Algorithms & Variants |
| --- | --- |
| `01_float_sci` | `nbody` (5-body solar system, 50k steps — idiomatic SoA/struct vs register/SIMD rsqrt), `mandelbrot` (256×256×256 — scalar vs cardioid/bulb skip + AVX2/F64x2 SIMD), `matmul` (128×128 `f64` — `i-j-k` vs tiled `i-k-j` + AVX2/F64x2 register blocking), `spectral_norm` (N=400, 10 power iterations — direct vs vectorized incremental index), `raytrace_spheres` (128×128, 8 spheres, shadows — `Vec3` structs vs precomputed SoA/scalarized rsqrt) |
| `02_int_crypto` | `sieve` (primes ≤ 1,000,000 — byte sieve vs odd-only 32 KiB L1 segmented bit-packed sieve), `sha256` (256 KiB buffer — FIPS 180-4 64-word schedule vs rolling 16-word unrolled schedule), `chacha20` (1 MiB / 16,384 blocks — array quarter-rounds vs AVX2 8-block / register-resident 20-round), `fft` (8,192-point iterative Cooley-Tukey radix-2 FFT — recurrence twiddles vs fused stage 1+2 + precomputed twiddles + SIMD butterflies) |
| `03_parsing_codecs` | `json_parse` (1,000 nested JSON objects with escapes — byte scanner vs AVX2 simdjson-style Stage-1+2 / SWAR / Dew `stdlib/json.dew` `ds_json_scan`), `csv_parse` (20k rows × 6 cols with quoted commas — state machine vs AVX2/SWAR delimiter scanner), `base64` (128 KiB encode+decode — byte loop vs unrolled / Goose `base64::encode` `simd fn` / Dew `stdlib/base64.dew`), `lz_compress` (128 KiB structured logs — byte LZ77 vs 64-bit word compare / rolling shift-register hash), `expr_eval` (5,000 parenthesized expressions — recursive descent vs iterative flat-stack shunting-yard) |
| `04_sorting_search` | `sort_u64` (100k `u64` — comparison sort `qsort`/`sort_unstable`/`sort`/`sort_u64` vs 8-pass LSD radix sort / Dew `fast_sort_u64`), `sort_u32` (100k `u32` — comparison sort vs 4-pass LSD radix sort / Dew `fast_sort_u32`), `binary_search` (100k mixed hit/miss queries — branching vs branchless / Dew `binary_search_u64_pos`), `string_search` (512 KiB log corpus × 16 patterns — naive scan vs AVX2 first+last prefilter / Boyer-Moore-Horspool) |
| `05_graphs` | `dijkstra` (8k nodes, 48k edges — binary heap vs 4-ary d-heap with packed `(dist<<16)\|node` / Dew `stdlib/heap.dew`), `kruskal_mst` (10k nodes, 60k edges — comparison sort + DSU vs radix sort + path-halving DSU / Dew `fast_sort_u64` + `stdlib/disjoint_set.dew`), `graph_scc_bfs` (16k nodes, 48k edges — iterative Tarjan SCC + queue BFS vs bitset-packed Tarjan + level-synchronous BFS) |
| `06_stdlib_collections` | `hashmap_u64` (50k inserts, 100k lookups, 25k deletes, 50k lookups — idiomatic vs pre-sized / Dew Swiss-SWAR `stdlib/hash.dew`), `hashmap_str` (80k word-frequency counts on 1,024 keys — slice map vs register-packed small-key fast path), `btree_ordered` (30k inserts, 30k lookups, 2k pop_min, 2k pop_max — C/Goose order-16 B-tree, Rust `BTreeMap`, Dew `stdlib/btree.dew`), `bitset_ops` (262,144 bits × 40 rounds bulk `OR`/`XOR`/`AND`/popcnt/sparse-iter — scalar vs AVX2 / `simd fn` / Dew 128-bit SIMD `stdlib/bitset.dew`), `lru_cache` (cap 2,048, 100k hot/cold ops — O(1) hash+DLL / Dew `stdlib/lru.dew`), `fenwick_tree` (N=65,536, 100k updates + 100k prefix sums — BIT / Dew `stdlib/fenwick.dew`) |
| `07_numerical_linalg` | LU solve with pivoting, 2D Gaussian blur, prefix sum with histogram, Monte Carlo π |
| `08_codecs_hashing` | CRC-32, xxHash64, unsigned LEB128 encode/decode, UTF-8 validation and codepoint counting |
| `09_dp_search` | 0/1 knapsack, edit distance, N-queens backtracking, grid pathfinding |

## Methodology & Verification Guarantees

1. **Deterministic Checksum Parity**: Every benchmark computes a deterministic 64-bit checksum (`RESULT <name> <variant> <checksum> <batch> <median_ns> <min_ns> <p95_ns>`). `benchmarks/run_benchmarks.py` automatically verifies that **all four languages and both idiomatic/optimized variants agree** on every single case.
2. **Anti-Hoisting & Calibration**: All four harnesses pass inputs through optimization barriers (`black_box`, inline asm clobber, or global sink) so compilers cannot hoist pure benchmarks out of timing loops. Each case runs a warmup, calibrates its batch size toward 15 ms per sample, and collects 15 timed monotonic-nanosecond samples (reporting median, min, and p95).
3. **Clean Build Hygiene**: All compiled binaries, JSON results (`build/benchmarks/results.json`), and HTML dashboards (`build/benchmarks/report.html`) live under `build/benchmarks/` (gitignored).

## Running the Benchmarks

```sh
# Run all 9 suites across all 4 languages and regenerate benchmarks/RESULTS.md + build/benchmarks/report.html
python3 benchmarks/run_benchmarks.py

# Pin timed processes to logical CPU 4 and rotate language order between suites.
python3 benchmarks/run_benchmarks.py --cpu 4

# Filter by suite or language
python3 benchmarks/run_benchmarks.py --suite 01_float_sci --suite 06_stdlib_collections
python3 benchmarks/run_benchmarks.py --suite 04_sorting_search --lang c --lang dew

# Compile everything without executing
python3 benchmarks/run_benchmarks.py --build-only
```

The runner writes the measured tables to [`RESULTS.md`](RESULTS.md) after a successful run. Use `--no-report` to keep results under `build/benchmarks/`.
