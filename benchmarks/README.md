# Dewdrop vs C vs Rust vs Zig vs Goose vs Faun vs Blood vs UltraLang vs Kujo vs k1 vs CleverLang vs Kova vs Pace vs Dewdrop C/Rust/Zig/K1 — Algorithmic Benchmark Suite

A comprehensive, checksum-verified 17-column benchmark suite comparing **Dewdrop** (self-hosted `build/dewdrop-dew`, direct-to-SSA static zero-libc native binaries) and Dewdrop's native polyglot frontends — **Dewdrop C (`dew_cc`)** (`build/dew cc -O3`), **Dewdrop Rust (`dew_rs`)** (`build/dew build --opt=release` on `benchmarks/rust/*.rs`), **Dewdrop Zig (`dew_zig`)** (`build/dew build --opt=release` on `benchmarks/zig/*.zig`), and **Dewdrop K1 (`dew_k1`)** (`build/dew build --opt=release` on `benchmarks/k1/*.k1`) — against **C** (`clang -O3 -march=x86-64-v3 -fno-math-errno -lm` on x86-64; `zig cc -O3 -mcpu=apple_m1` on Apple M1; `zig cc -O3` on RISC-V 64), **Rust** (`rustc 1.101.0`, `-C opt-level=3 -C lto=fat -C codegen-units=1`, with explicit AVX2 on x86-64 and 128-bit NEON on AArch64), **Zig** (`0.17.1`, `zig build-exe -OReleaseFast`, portable `@Vector`), **upstream Goose** (`v2026.8`, `goose build -O2` with `-march=x86-64-v3` on x86-64 and `-mcpu=apple_m1` on Apple M1), **Faun** (`faun build --target=x86_64-linux --level=x86-64-v3` on Linux x86-64; `--target=aarch64-macos` on Apple M1), **Blood** (`v0.0.30`, `blood build --release --opt 3`, `BLOOD_CPU=x86-64-v3` / `apple-m1`), **UltraLang** (`v0.89`, `ultra build`, zero-libc native binaries with native FP64 `std/float64`), **Kujo** (`v1.12.0`, `kujo run` bytecode VM on Linux x86-64), **k1** (`v0.1.0` / `v2026.12.03`, `k1 build --optimize`, `cpu = "x86-64-v3"`, LLVM native binaries on Linux x86-64), **CleverLang** (`v0.5.0`, `clever build --release --via-c`, `clang -O3 -march=x86-64-v3 -fno-math-errno` ThinLTO native binaries on Linux x86-64), **Kova** (`v0.4.0`, `kova build --release --no-cache`, custom native backend and linker with no LLVM on Linux x86-64 and Apple M1), and **Pace** (`v0.5.0`, `pace build --release`, C11 backend via `clang -O3 -march=x86-64-v3 -fno-math-errno` + mimalloc on Linux x86-64).

Across **16 suites**, the benchmark covers **67 algorithms** and **131 distinct cases** (both **idiomatic** and **best-case optimized** implementations, plus 3 **stdlib** collection benchmarks) × 17 columns = **2,227 benchmark results per full run** on `x86_64` (13 columns / 1,703 results on `macos-aarch64`, 10 columns / 1,310 results on `riscv64`).

- For the 10-tool native CLI utilities benchmark suite (`dw*`, Blood `b*`, UltraLang `ultra*`, Kujo `kujo-*`, and Kova `kjq` against system rivals), see [`benchmarks/cli/RESULTS.md`](cli/RESULTS.md).
- For the ELF64 static linker benchmark suite (`dewlink` vs `mold v3.1.0` vs `ld.lld` vs GNU `ld.bfd` on small, medium, and large workloads), see [`benchmarks/linker/RESULTS.md`](linker/RESULTS.md).
- For Kujo's own 8-workload benchmark suite (`tail_lcg`, `vec_sum`, `json`, `sort`, `collatz`, `mandelbrot`, `base64`, `sha256` comparing Dewdrop vs Kujo v1.12-pre vs Kujo v1.11.0 vs Clang C), see [`benchmarks/kujo_workloads/RESULTS.md`](kujo_workloads/RESULTS.md).
- For Pace's own 12-program benchmark suite (`lists`, `floyd`, `trees`, `mandelbrot`, `vecsum`, `sha256`, `collatz`, `sieve`, `quicksort`, `lru-cache`, `n-queens`, `loop` comparing Dewdrop vs Pace v0.5.0 vs Clang C vs GCC C), see [`benchmarks/pace_workloads/RESULTS.md`](pace_workloads/RESULTS.md).

## Suites & Benchmark Catalog

| Suite | Algorithms & Variants |
| --- | --- |
| `01_float_sci` | `nbody` (5-body solar system, 50k steps — AoS/SoA scalar vs register-resident 3-batch AVX2 planet-rotation with exact `sqrt`/`div`), `mandelbrot` (256×256×256 — scalar vs conjugate y-axis symmetry + 3-way cardioid/bulb skip + 4-wide SIMD sticky mask), `matmul` (128×128 `f64` — scalar `i-j-k` vs 4×8 register-blocked AVX2+FMA microkernel), `spectral_norm` (N=400, 10 power iterations — direct `eval_a` vs 2×-unrolled pure-`f64x4` denominator recurrence), `raytrace_spheres` (128×128, 8 spheres, shadows — scalar vs 4-ray AVX2 SIMD packet raytracer) |
| `02_int_crypto` | `sieve` (primes ≤ 1,000,000 — `n+1` byte sieve vs 32 KiB L1-segmented odd-byte `{3,5,7}` wheel + 4× unroll + AVX2 scan), `sha256` (256 KiB buffer — FIPS 180-4 64-word schedule vs unrolled schedule), `chacha20` (1 MiB / 16,384 blocks — array quarter-rounds vs 8-block-parallel AVX2), `fft` (8,192-point iterative Cooley-Tukey radix-2 FFT — recurrence twiddles vs fused stage 1+2 + stage-packed contiguous twiddles + AVX2 butterflies) |
| `03_parsing_codecs` | `json_parse` (1,000 nested JSON objects with escapes — byte scanner vs 32-byte AVX2 simdjson structural indexer / `checkfree` LUT), `csv_parse` (20k rows × 6 cols with quoted commas — state machine vs 2× AVX2 delimiter scan + Lemire SWAR 8-digit integer parser), `base64` (128 KiB encode+decode — byte loop vs 12-bit 4096-entry encode LUT + 1024-entry decode LUT + 64-bit word I/O), `lz_compress` (128 KiB structured logs — byte LZ77 vs 64-bit word compare + 8-byte wild-copy decompression), `expr_eval` (5,000 parenthesized expressions — recursive descent vs register-cached TOS masked-index shunting-yard) |
| `04_sorting_search` | `sort_u64` (1M `u64` / 8 MiB — inlined comparison sort vs 2-level L1-blocked 8-bit MSD radix sort + insertion sort), `sort_u32` (1M `u32` / 4 MiB — inlined comparison sort vs 4-pass 8-bit LSD radix sort), `binary_search` (100k mixed hit/miss queries into 1M sorted `u64` — 3-way branching vs single-query branchless CMOV), `string_search` (512 KiB log corpus × 16 patterns — scalar first-byte scan vs 4×-unrolled 128B AVX2 first+last combined-movemask prefilter) |
| `05_graphs` | `dijkstra` (8k nodes, 48k edges — binary heap with hole-sifting vs 4-ary d-heap with packed `(dist<<16)\|node`), `kruskal_mst` (10k nodes, 60k edges — inlined comparison sort + DSU vs 2-pass 8-bit LSD radix sort + path-halving DSU), `graph_scc_bfs` (16k nodes, 48k edges — multi-array iterative Tarjan SCC + queue BFS vs sentinel-Tarjan + level-synchronous BFS) |
| `06_stdlib_collections` | `hashmap_u64` (50k inserts, 100k lookups, 25k deletes, 50k lookups — dynamically grown non-crypto map vs pre-sized flat open-addressed Fibonacci table), `hashmap_str` (80k word-frequency counts on 1,024 8-byte slice keys — general slice map vs interleaved `[key, val]` Fibonacci table reading byte pool), `btree_ordered` (30k inserts, 30k lookups, 2k pop_min, 2k pop_max — dynamically allocated B-tree / `BTreeMap` / `stdlib/btree.dew`), `bitset_ops` (262,144 bits × 40 round-varying iterations — 64-bit scan loop vs fused 1-pass SIMD + 4-word zero-skip + `ctz`), `lru_cache` (cap 2,048, 100k hot/cold ops — heap-backed non-crypto hash + intrusive DLL / `stdlib/lru.dew`), `fenwick_tree` (N=65,536, 100k updates + 100k prefix sums — BIT / `stdlib/fenwick.dew`) |
| `07_numerical_linalg` | `lu_solve` (128×128 `f64` partial-pivoting LU — scalar vs branchless 2-row AVX2), `conv2d_blur` (256×256 9-tap Gaussian blur × 10 rounds — 2D 9-tap vs separable AVX2 + perimeter border copy), `prefix_hist` (262k `u64` prefix sum + 256-bin histogram — zero-init indexed vs split histograms + AVX2), `monte_carlo_pi` (2M samples across 4 streams — sequential `f64` vs 4-wide vectorized) |
| `08_codecs_hashing` | `crc32` (1 MiB — 1-byte LUT vs Slicing-by-16), `xxhash64` (1 MiB — standard helper vs 2-stripe 64-byte unrolled), `varint_codec` (262k unsigned LEB128 values — byte loop vs single-stream 1..3-byte branchless fast path), `utf8_count` (512 KiB mixed ASCII/multibyte — 1-byte/iter validator vs 32-byte AVX2 SIMD validator + `popcnt`) |
| `09_dp_search` | `knapsack_dp` (160 items, capacity 4,096 — scalar reverse 1D DP vs 8-wide AVX2 `u32x8` + `cur_max`), `edit_distance` (64 pairs × 64B — 2-row Wagner-Fischer DP vs Myers' 64-bit bit-parallel DP), `nqueens_bt` (N=12 — array backtracking vs bitmask + mirror symmetry + 3-ply unrolled leaf solver), `astar_grid` (128×128 grid × 4 queries — binary heap vs pre-allocated 4-ary min-heap) |
| `10_text_encoding` | `huffman_codec` (128 KiB 64-symbol canonical Huffman — bit-by-bit tree decode vs 64-bit bit-buffer + 10-bit 1024-entry direct LUT), `hex_codec` (512 KiB encode+decode — nibble loop vs 256-entry 16-bit pair LUT + hi/lo LUTs + 64-bit word I/O), `glob_match` (4,096 paths × 16 wildcard patterns — 2-row DP vs literal-prefix skip + two-pointer linear matcher), `ip_cidr_match` (2,048 `/8`..`/24` IPv4 routes × 100k lookups — binary prefix trie vs DIR-24-8 multi-bit stride table) |
| `11_geometry_spatial` | `convex_hull` (65,536 2D integer points — comparison sort + Andrew's monotone chain vs Akl-Toussaint 4-extreme interior pruning + radix sort + monotone chain), `aabb_broadphase` (2,048 2D AABBs — O(N²) pairwise overlap vs radix-sorted X-axis Sweep-and-Prune), `kdtree_nn` (16,383 points, 16,384 exact NN queries — explicit-child left-then-right KD-tree vs implicit BFS heap-indexed KD-tree with near-child-first pruning), `triangle_raster` (256×256 framebuffer, 1,024 triangles — per-pixel edge functions vs incremental edge-stepper + 8-wide AVX2 SIMD spans) |
| `12_math_sim` | `bigint_mul` (32 pairs of 256-limb × 256-limb `u32` = 8192-bit multiply — schoolbook O(N²) vs 2-level Karatsuba + 4×-unrolled delayed-carry basecase), `game_of_life` (256×256 toroidal grid × 100 generations — byte-per-cell 8-neighbor loop vs 64-bit bit-parallel SWAR carry-save full-adder), `sparse_spmv` (16,384×16,384 CSR with 262k dyadic nonzeros × 20 passes — scalar CSR vs 4-pass blocked AVX2+FMA), `bloom_filter` (131,072 bits, K=4 double-hashing, 16k inserts + 200k queries — single-query early-exit vs 4-wide batched branchless MLP queries) |
| `13_automata_sat` | Adapted from [`faun-lang/benchmarks`](https://github.com/faun-lang/benchmarks): `aho_corasick` (500 patterns, 8-letter alphabet, 131 KiB text — failure-link trie vs pre-collapsed complete DFA + 4× unrolled scan), `suffix_array` (N=16,384 repetitive text + Kasai LCP — prefix-doubling counting sort vs early-exit radix doubling), `regex_nfa` (4,096 × 64B log lines, 29-state Thompson NFA — state-set simulation vs 64-bit bitmask NFA with precomputed byte masks), `sat_dpll` (32 random 3-SAT instances, 36 vars / 153 clauses — clause-scanning DPLL vs flat literal-occurrence list + fast unit propagation) |
| `14_image_halide` | Adapted from [`faun-lang/benchmarks`](https://github.com/faun-lang/benchmarks) (Halide & PolyBench): `bilateral_grid` (256×256 image, `34×34×17` 3D grid — scalar splat/blur/slice vs unrolled fused separable blur & slice), `camera_pipe` (384×384 Bayer raw → 370×370 sharpened RGB — multi-stage pass pipeline vs fused strip/tiled demosaic + color matrix + sharpen), `nl_means` (96×96 grey image, 7×7 search × 7×7 patch — per-offset box blur vs sliding-window O(1) prefix-sum denoiser), `jacobi_2d` (256×256 `f64` × 30 steps — double-loop 5-point stencil vs tiled + AVX2/unrolled stencil) |
| `15_crypto_combinatorics` | Adapted from [`faun-lang/benchmarks`](https://github.com/faun-lang/benchmarks): `blake3` (256 KiB = 256 × 1024B chunks + Merkle tree — scalar 7-round compress vs register-unrolled / 8-chunk AVX2 BLAKE3), `bedcov` (32,768 intervals + 32,768 overlap queries — cgranges implicit augmented interval tree vs flat SoA pruned iterative query), `gorilla` (65,536 `(timestamp, f64)` points encode+decode roundtrip — bit-by-bit codec vs 64-bit word bit-buffer + `clz`/`ctz`), `fannkuch_redux` (N=8, 40,320 permutations — standard prefix-flip stepper vs unrolled small-prefix fast paths) |
| `16_runtime_dispatch` | Adapted from [`faun-lang/benchmarks`](https://github.com/faun-lang/benchmarks): `richards` (40,000 OS task scheduler steps — tagged task/packet dispatch vs flat SoA compact-state dispatch), `havlak` (6 nested-loop CFGs, iterative DFS + Union-Find loop discovery — standard maps/vectors vs flat CSR + path-halving UF + stamp array), `conjugate_gradient` (N=8,192 sparse SPD system × 30 CG steps — separate `spmv`/`dot`/`axpy`/`xpay` vs fused `axpy`+`dot` & unrolled SpMV), `factor_rho` (2,000 deterministic 31-bit odd integers — trial division + Miller-Rabin + Floyd rho vs wheel + Montgomery MR + Brent batched-GCD rho) |

## Methodology & Fairness Guarantees

1. **Algorithmic Parity per Variant**: All columns implement the **same core algorithm** in `idiomatic` and the **same optimized algorithm** in `optimized` (no hidden symmetry halving, Dial's queues, slicing-width mismatches, or `qsort`/`noinline`/SipHash handicaps). Dewdrop's polyglot frontends (`dew_cc`, `dew_rs`, `dew_zig`, `dew_k1`) compile the exact same `benchmarks/{c,rust,zig,k1}/*` source files used by the canonical compilers.
2. **Aligned ISA Tier & Flags**: C (`-O3 -march=x86-64-v3 -fno-math-errno`), Rust (`-C opt-level=3 -C target-cpu=x86-64-v3 -C lto=fat -C codegen-units=1`), Zig (`-OReleaseFast -mcpu=x86_64_v3`), Faun (`--target=x86_64-linux --level=x86-64-v3`), Dewdrop (`--target=x86_64`), and Dewdrop's polyglot frontends (`dew_cc`, `dew_rs`, `dew_zig`, `dew_k1`) all target the exact same `x86-64-v3` (AVX2+FMA+BMI2) instruction tier, while Goose uses its upstream `goose build -O2` multi-versioning pipeline.
3. **Deterministic Checksum Parity**: Every benchmark computes a deterministic 64-bit checksum (`RESULT <name> <variant> <checksum> <batch> <median_ns> <min_ns> <p95_ns>`). `benchmarks/run_benchmarks.py` automatically verifies that **all columns and both idiomatic/optimized variants agree** on every single case.
4. **Uniform Warmup, Anti-Hoisting & Calibration**: All language harnesses pass inputs and outputs through optimization barriers (`black_box` / inline asm clobber / volatile sink / Faun effect-ordered `t0 -> work -> t1` + `prev ^ chk0` chain), run 1 calibration call + 2 extra warmups, calibrate batch size toward 15 ms per sample, and collect 15 timed monotonic-nanosecond samples (reporting median, min, and p95), with adaptive per-case sample caps and a configurable `--suite-timeout` (default `180s`) so slow interpreter/software-FP columns cannot stall a multi-target run.
5. **Clean Build Hygiene**: All compiled binaries, JSON results (`build/benchmarks/results.json`), and HTML dashboards (`build/benchmarks/report.html`) live under `build/benchmarks/` (gitignored).

## Running the Benchmarks

Benchmark-only compilers (`zig`, `clang`, `rust`) are pinned in [`benchmarks/.mise.toml`](.mise.toml) (inheriting `goose` from the root [`.mise.toml`](../.mise.toml)) so the core Dewdrop compiler toolchain stays Zig-free. To include **Faun**, install `faun` on `PATH` (or `~/.local/bin/faun`, or set `FAUN=/path/to/faun`) from [`faun-lang/faun`](https://github.com/faun-lang/faun):

```sh
# Install pinned benchmark compilers (zig, clang, rust)
mise trust benchmarks/.mise.toml && mise -C benchmarks install

# Optional: build and install Faun from source into ~/.local/bin/faun
git clone --depth 1 https://github.com/faun-lang/faun.git /tmp/faun-src
(cd /tmp/faun-src && mise -C "$PWD" x rust@1.101.0 -- cargo build --release --bin faun && install -Dm755 target/release/faun ~/.local/bin/faun)

# Run all 16 suites across all installed languages (including Kujo) locally and regenerate benchmarks/RESULTS.md + build/benchmarks/report.html
just bench-algo --cpu 4

# Build/benchmark all native CLI tools (Dewdrop dw*, Blood b*, UltraLang ultra*, Kujo kujo-* vs system rivals)
just bench-cli --cpu 4

# Benchmark dewlink vs mold v3.1.0 vs ld.lld vs GNU ld.bfd on small, medium, and large ELF64 workloads
just bench-linker

# Run algorithmic + native CLI + linker suites in one command
just bench-all --x86-cpu 4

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

# Filter by suite or language (e.g. compare Clang C, Dewdrop, and Dewdrop's polyglot frontends)
python3 benchmarks/run_benchmarks.py --suite 01_float_sci --suite 10_text_encoding
python3 benchmarks/run_benchmarks.py --suite 04_sorting_search --lang c --lang dew --lang dew_cc --lang dew_rs --lang dew_zig --lang dew_k1

# Re-run selected columns and merge them into the existing RESULTS*.md report with a 180s per-suite cap
python3 benchmarks/run_benchmarks.py --lang dew --lang dew_cc --write-report --merge-existing --suite-timeout 180

# Compile everything without executing
python3 benchmarks/run_benchmarks.py --build-only
```

`benchmarks/collect_all.py` rebuilds `build/dewdrop-dew`, `build/dewlink`, and `build/dew` (unless `--skip-build` is passed), runs local x86-64 benchmarks isolated first so remote cross-builds cannot perturb local timings, then builds and executes remote targets in parallel (unless `--sequential` is passed). Unfiltered runs update [`RESULTS.md`](RESULTS.md), [`RESULTS_MACOS_AARCH64.md`](RESULTS_MACOS_AARCH64.md), [`RESULTS_RISCV64.md`](RESULTS_RISCV64.md), and [`RESULTS_AARCH64.md`](RESULTS_AARCH64.md), plus a combined dashboard at `build/benchmarks/report_all.html`.
Filtered runs keep their output under `build/benchmarks/filtered/<target>/<languages>/<suite numbers>/`.
Use `--no-report` with `run_benchmarks.py` to write only JSON.
