# Dewdrop vs C vs Rust vs Zig vs Goose vs Dewdrop C — Algorithmic Benchmark Suite

A comprehensive, checksum-verified 6-column benchmark suite comparing **Dewdrop** (self-hosted `build/dewdrop-dew`, direct-to-SSA static zero-libc native binaries) and **Dewdrop C (`dew_cc`)** (self-hosted `build/dew cc -O3` compiling the `benchmarks/c/*.c` C99 corpus direct-to-SSA with pure-Dew libc) against **C** (`clang -O3 -march=x86-64-v3 -fno-math-errno -lm` on x86-64; `zig cc -O3` cross-compiled on ARM64/RISC-V), **Rust** (`rustc -C opt-level=3 -C lto=fat -C codegen-units=1`), **Zig** (`zig build-exe -OReleaseFast`), and **upstream Goose** (the release pinned in `.mise.toml`, built with `goose build -O2`).

Across **12 suites**, the benchmark covers **51 algorithms** and **99 distinct cases** (both **idiomatic** and **best-case optimized** implementations, plus 3 **stdlib** collection benchmarks) × 6 columns = **594 native benchmark results per full run**.

## Suites & Benchmark Catalog

| Suite | Algorithms & Variants |
| --- | --- |
| `01_float_sci` | `nbody` (5-body solar system, 50k steps — AoS/SoA scalar vs register-resident 3-batch AVX2 planet-rotation with exact `sqrt`/`div`), `mandelbrot` (256×256×256 — scalar vs conjugate y-axis symmetry + 3-way cardioid/bulb skip + 4-wide SIMD sticky mask), `matmul` (128×128 `f64` — scalar `i-j-k` vs 4×8 register-blocked AVX2+FMA microkernel), `spectral_norm` (N=400, 10 power iterations — direct `eval_a` vs 2×-unrolled pure-`f64x4` denominator recurrence), `raytrace_spheres` (128×128, 8 spheres, shadows — scalar vs 4-ray AVX2 SIMD packet raytracer) |
| `02_int_crypto` | `sieve` (primes ≤ 1,000,000 — `n+1` byte sieve vs 32 KiB L1-segmented odd-byte `{3,5,7}` wheel + 4× unroll + AVX2 scan), `sha256` (256 KiB buffer — FIPS 180-4 64-word schedule vs unrolled schedule), `chacha20` (1 MiB / 16,384 blocks — array quarter-rounds vs 8-block-parallel AVX2), `fft` (8,192-point iterative Cooley-Tukey radix-2 FFT — recurrence twiddles vs fused stage 1+2 + stage-packed contiguous twiddles + AVX2 butterflies) |
| `03_parsing_codecs` | `json_parse` (1,000 nested JSON objects with escapes — byte scanner vs 32-byte AVX2 simdjson structural indexer / `checkfree` LUT), `csv_parse` (20k rows × 6 cols with quoted commas — state machine vs 2× AVX2 delimiter scan + Lemire SWAR 8-digit integer parser), `base64` (128 KiB encode+decode — byte loop vs 12-bit 4096-entry encode LUT + 1024-entry decode LUT + 64-bit word I/O), `lz_compress` (128 KiB structured logs — byte LZ77 vs 64-bit word compare + 8-byte wild-copy decompression), `expr_eval` (5,000 parenthesized expressions — recursive descent vs register-cached TOS masked-index shunting-yard) |
| `04_sorting_search` | `sort_u64` (100k `u64` — inlined comparison sort vs 2-level L1-blocked 8-bit MSD radix sort + insertion sort), `sort_u32` (100k `u32` — inlined comparison sort vs 4-pass 8-bit LSD radix sort), `binary_search` (100k mixed hit/miss queries — 3-way branching vs single-query branchless CMOV), `string_search` (512 KiB log corpus × 16 patterns — scalar first-byte scan vs 4×-unrolled 128B AVX2 first+last combined-movemask prefilter) |
| `05_graphs` | `dijkstra` (8k nodes, 48k edges — binary heap with hole-sifting vs 4-ary d-heap with packed `(dist<<16)\|node`), `kruskal_mst` (10k nodes, 60k edges — inlined comparison sort + DSU vs 2-pass 8-bit LSD radix sort + path-halving DSU), `graph_scc_bfs` (16k nodes, 48k edges — multi-array iterative Tarjan SCC + queue BFS vs sentinel-Tarjan + level-synchronous BFS) |
| `06_stdlib_collections` | `hashmap_u64` (50k inserts, 100k lookups, 25k deletes, 50k lookups — dynamically grown non-crypto map vs pre-sized flat open-addressed Fibonacci table), `hashmap_str` (80k word-frequency counts on 1,024 8-byte slice keys — general slice map vs interleaved `[key, val]` Fibonacci table reading byte pool), `btree_ordered` (30k inserts, 30k lookups, 2k pop_min, 2k pop_max — dynamically allocated B-tree / `BTreeMap` / `stdlib/btree.dew`), `bitset_ops` (262,144 bits × 40 round-varying iterations — 64-bit scan loop vs fused 1-pass SIMD + 4-word zero-skip + `ctz`), `lru_cache` (cap 2,048, 100k hot/cold ops — heap-backed non-crypto hash + intrusive DLL / `stdlib/lru.dew`), `fenwick_tree` (N=65,536, 100k updates + 100k prefix sums — BIT / `stdlib/fenwick.dew`) |
| `07_numerical_linalg` | `lu_solve` (128×128 `f64` partial-pivoting LU — scalar vs branchless 2-row AVX2), `conv2d_blur` (256×256 9-tap Gaussian blur × 10 rounds — 2D 9-tap vs separable AVX2 + perimeter border copy), `prefix_hist` (262k `u64` prefix sum + 256-bin histogram — zero-init indexed vs split histograms + AVX2), `monte_carlo_pi` (2M samples across 4 streams — sequential `f64` vs 4-wide vectorized) |
| `08_codecs_hashing` | `crc32` (1 MiB — 1-byte LUT vs Slicing-by-16), `xxhash64` (1 MiB — standard helper vs 2-stripe 64-byte unrolled), `varint_codec` (262k unsigned LEB128 values — byte loop vs single-stream 1..3-byte branchless fast path), `utf8_count` (512 KiB mixed ASCII/multibyte — 1-byte/iter validator vs 32-byte AVX2 SIMD validator + `popcnt`) |
| `09_dp_search` | `knapsack_dp` (160 items, capacity 4,096 — scalar reverse 1D DP vs 8-wide AVX2 `u32x8` + `cur_max`), `edit_distance` (64 pairs × 64B — 2-row Wagner-Fischer DP vs Myers' 64-bit bit-parallel DP), `nqueens_bt` (N=12 — array backtracking vs bitmask + mirror symmetry + 3-ply unrolled leaf solver), `astar_grid` (128×128 grid × 4 queries — binary heap vs pre-allocated 4-ary min-heap) |
| `10_text_encoding` | `huffman_codec` (128 KiB 64-symbol canonical Huffman — bit-by-bit tree decode vs 64-bit bit-buffer + 10-bit 1024-entry direct LUT), `hex_codec` (512 KiB encode+decode — nibble loop vs 256-entry 16-bit pair LUT + hi/lo LUTs + 64-bit word I/O), `glob_match` (4,096 paths × 16 wildcard patterns — 2-row DP vs literal-prefix skip + two-pointer linear matcher), `ip_cidr_match` (2,048 `/8`..`/24` IPv4 routes × 100k lookups — binary prefix trie vs DIR-24-8 multi-bit stride table) |
| `11_geometry_spatial` | `convex_hull` (65,536 2D integer points — comparison sort + Andrew's monotone chain vs Akl-Toussaint 4-extreme interior pruning + radix sort + monotone chain), `aabb_broadphase` (2,048 2D AABBs — O(N²) pairwise overlap vs radix-sorted X-axis Sweep-and-Prune), `kdtree_nn` (16,383 points, 16,384 exact NN queries — explicit-child left-then-right KD-tree vs implicit BFS heap-indexed KD-tree with near-child-first pruning), `triangle_raster` (256×256 framebuffer, 1,024 triangles — per-pixel edge functions vs incremental edge-stepper + 8-wide AVX2 SIMD spans) |
| `12_math_sim` | `bigint_mul` (32 pairs of 256-limb × 256-limb `u32` = 8192-bit multiply — schoolbook O(N²) vs 2-level Karatsuba + 4×-unrolled delayed-carry basecase), `game_of_life` (256×256 toroidal grid × 100 generations — byte-per-cell 8-neighbor loop vs 64-bit bit-parallel SWAR carry-save full-adder), `sparse_spmv` (16,384×16,384 CSR with 262k dyadic nonzeros × 20 passes — scalar CSR vs 4-pass blocked AVX2+FMA), `bloom_filter` (131,072 bits, K=4 double-hashing, 16k inserts + 200k queries — single-query early-exit vs 4-wide batched branchless MLP queries) |

## Methodology & Fairness Guarantees

1. **Algorithmic Parity per Variant**: All 6 columns (5 languages, with C compiled by both Clang/`zig cc` and `dew cc`) implement the **same core algorithm** in `idiomatic` and the **same optimized algorithm** in `optimized` (no hidden symmetry halving, Dial's queues, slicing-width mismatches, or `qsort`/`noinline`/SipHash handicaps).
2. **Aligned ISA Tier & Flags**: C (`-O3 -march=x86-64-v3 -fno-math-errno`), Rust (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`), Zig (`-OReleaseFast -mcpu=x86_64_v3`), Dewdrop (`--target=x86_64`), and Dewdrop C (`dew cc -O3 --target=x86_64`) all target the exact same `x86-64-v3` (AVX2+FMA+BMI2) instruction tier, while Goose uses its upstream `goose build -O2` multi-versioning pipeline.
3. **Deterministic Checksum Parity**: Every benchmark computes a deterministic 64-bit checksum (`RESULT <name> <variant> <checksum> <batch> <median_ns> <min_ns> <p95_ns>`). `benchmarks/run_benchmarks.py` automatically verifies that **all six columns and both idiomatic/optimized variants agree** on every single case.
4. **Uniform Warmup, Anti-Hoisting & Calibration**: All five harnesses pass inputs and outputs through optimization barriers (`black_box` / inline asm clobber / volatile sink), run 1 calibration call + 2 extra warmups, calibrate batch size toward 15 ms per sample, and collect 15 timed monotonic-nanosecond samples (reporting median, min, and p95).
5. **Clean Build Hygiene**: All compiled binaries, JSON results (`build/benchmarks/results.json`), and HTML dashboards (`build/benchmarks/report.html`) live under `build/benchmarks/` (gitignored).

## Running the Benchmarks

Benchmark-only compilers (`zig`, `clang`, `rust`) are pinned in [`benchmarks/.mise.toml`](.mise.toml) (inheriting `goose` from the root [`.mise.toml`](../.mise.toml)) so the core Dewdrop compiler toolchain stays Zig-free:

```sh
# Install pinned benchmark compilers (zig, clang, rust)
mise trust benchmarks/.mise.toml && mise -C benchmarks install

# Run all 12 suites across all 6 columns locally and regenerate benchmarks/RESULTS.md + build/benchmarks/report.html
python3 benchmarks/run_benchmarks.py --cpu 4

# Orchestrate multi-machine collection (local x86-64 Linux + remote RISC-V + remote Apple Silicon macOS)
python3 benchmarks/collect_all.py \
  --riscv-ssh root@visionfive2 \
  --mac-ssh jtenner@Joshuas-MacBook-Air.local \
  --ssh-key ~/.ssh/id_ed25519_box

# Optional: also include a Linux AArch64 device (e.g., Android Termux over SSH port 8022)
python3 benchmarks/collect_all.py \
  --riscv-ssh root@visionfive2 \
  --mac-ssh jtenner@Joshuas-MacBook-Air.local \
  --aarch64-ssh u0_a123@oneplus-8-5g --aarch64-ssh-port 8022 \
  --ssh-key ~/.ssh/id_ed25519_box

# Preview the orchestration plan without running anything
python3 benchmarks/collect_all.py --dry-run --riscv-ssh root@visionfive2 --mac-ssh jtenner@Joshuas-MacBook-Air.local

# Filter by suite or language (e.g. compare Clang C, Dewdrop, and Dewdrop C)
python3 benchmarks/run_benchmarks.py --suite 01_float_sci --suite 10_text_encoding
python3 benchmarks/run_benchmarks.py --suite 04_sorting_search --lang c --lang dew --lang dew_cc

# Compile everything without executing
python3 benchmarks/run_benchmarks.py --build-only
```

`benchmarks/collect_all.py` rebuilds `build/dewdrop-dew`, `build/dewlink`, and `build/dew` (unless `--skip-build` is passed), runs local x86-64 benchmarks isolated first so remote cross-builds cannot perturb local timings, then builds and executes remote targets in parallel (unless `--sequential` is passed). Unfiltered runs update [`RESULTS.md`](RESULTS.md), [`RESULTS_MACOS_AARCH64.md`](RESULTS_MACOS_AARCH64.md), [`RESULTS_RISCV64.md`](RESULTS_RISCV64.md), and [`RESULTS_AARCH64.md`](RESULTS_AARCH64.md), plus a combined dashboard at `build/benchmarks/report_all.html`.
Filtered runs keep their output under `build/benchmarks/filtered/<target>/<languages>/<suite numbers>/`.
Use `--no-report` with `run_benchmarks.py` to write only JSON.
