# Compile-Time Spike Profiling & Quadratic Audit Baseline

Baseline measurement and static $O(N^2)$ root-cause audit of the self-hosted Dewdrop compiler (`build/dewdrop-dew`) on Linux `x86_64`, establishing exact per-pass numbers, separating genuine compiler spikes from historical cold-link artifacts, and providing a line-cited linear-time replacement plan for PR-08.

---

## 1. Environment, Commit & Instrumentation Audit

### Measurement Environment
- **Measured Commit:** `f2e356c10c92848f13e089bf12706e9d264c0c5d` *(all source line citations re-verified against rebased HEAD `049130c0baedf3d556538c3bec0e90181c6fdfa9`)*
- **OS / Kernel:** `Linux 7.2.15-4-omarchy #1 SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- **CPU:** `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics` (8 cores / 16 hardware threads)
- **Compiler binary:** `build/dewdrop-dew` built via `just self-host` (3-stage native fixed-point, 4.8 MiB)
- **Native linker:** `build/dewlink` built via `just tools` (used only for the cold vs. warm link isolation probe in §2.2)
- **Trial protocol:** 1 warmup run followed by **5 timed trials**; all reported times and RSS values are the **median of 5 trials**. Peak RSS is measured via `/usr/bin/time -f "MAXRSS_KB=%M"`.

### How `--time-passes` Works (Verified in Source)
Pass profiling is implemented in [`runtime/driver/time_passes.dew`](../../runtime/driver/time_passes.dew) (driven by `dh_compiler_phase` at lines 191–284), phase string names in [`runtime/driver/text.json`](../../runtime/driver/text.json#L197-L250), and sub-pass constants (`PHASE_SUB_*`, 30 sub-pass slots `0..29` plus outer wrappers `30..31`) in [`self_host/ir_opcodes.dew`](../../self_host/ir_opcodes.dew#L574-L615):

- **`--time-passes` (summary, mode bit `1024`):** Records top-level phases `parse` (1), `index` (2), `layout` (3), `analyze` (4), `emit` (5), and `total` (6) in [`self_host/module.dew`](../../self_host/module.dew#L4450-L4716). **Keeps parallel function finishing and parallel native emission enabled**, matching production wall-clock compile times.
- **`--time-passes=detail` (mode bit `2048`):** Enables exclusive self-time accounting across 30 `plan_scalar.*` / `encode_native.*` sub-passes plus `emit.other`, and records the top 16 slowest functions with tape word counts via `encode_native_into` ([`self_host/elf.dew`](../../self_host/elf.dew#L839-L860)). **Important:** `time_passes_detail(module)` explicitly disables parallel finishing ([`self_host/module.dew`](../../self_host/module.dew#L2931), [`self_host/module.dew`](../../self_host/module.dew#L4372)) and parallel native emission ([`self_host/elf.dew`](../../self_host/elf.dew#L1823)) so sub-pass self-times sum deterministically on one thread.
- **`--time-passes=folded` (mode bit `4096`):** Emits flamegraph-ready folded stack lines in microseconds (`emit;plan_scalar;<subpass>`, `emit;encode_native;<subpass>`, etc., [`runtime/driver/time_passes.dew`](../../runtime/driver/time_passes.dew#L163-L188)).

Because `--time-passes=detail` runs single-threaded while `--time-passes` runs multi-threaded, **both** are reported below so neither production wall-time nor single-threaded CPU work is obscured.

### Exact Command Lines
Every benchmark suite uses the exact source list from [`benchmarks/run_benchmarks.py`](../../benchmarks/run_benchmarks.py#L66-L173):
```sh
BASE="stdlib/time.dew stdlib/types.dew stdlib/bytes.dew stdlib/io.dew benchmarks/dew/bench_common.dew"

# Summary (parallel, default worker count) and detail (single-threaded) runs:
/usr/bin/time -f "MAXRSS_KB=%M" ./build/dewdrop-dew -Dtarget=x86_64 -Dos=linux --time-passes        $BASE <suite_stdlib...> benchmarks/dew/<suite>.dew > /dev/null
/usr/bin/time -f "MAXRSS_KB=%M" ./build/dewdrop-dew -Dtarget=x86_64 -Dos=linux --time-passes=detail $BASE <suite_stdlib...> benchmarks/dew/<suite>.dew > /dev/null

# Full self-hosted compiler (61 source files in self_host/sources.txt):
/usr/bin/time -f "MAXRSS_KB=%M" ./build/dewdrop-dew -Dtarget=x86_64 -Dos=linux --time-passes        $(sed 's|^|self_host/|' self_host/sources.txt) > /dev/null
/usr/bin/time -f "MAXRSS_KB=%M" ./build/dewdrop-dew -Dtarget=x86_64 -Dos=linux --time-passes=detail $(sed 's|^|self_host/|' self_host/sources.txt) > /dev/null
```

---

## 2. Measured Baseline (`f2e356c1`, Median of 5 Trials)

### 2.1 Compiler-Only Baseline (`build/dewdrop-dew`)

| Target | Sources | Par Total (ms) | Par Analyze (ms) | Par Emit (ms) | Par Peak RSS | Detail Total (ms, 1-th) | Detail Analyze (ms) | Detail Emit (ms) | Detail Peak RSS | Historical `RESULTS.md` (`a3c0c689`, compile+link) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`01_float_sci`** | 6 | **9.66** | 5.48 | 2.62 | 5,560 KiB | **18.70** | 5.23 | 11.87 | 4,592 KiB | 160 ms *(historical)* |
| **`04_sorting_search`** | 9 | **45.52** | **32.22** | **10.69** | 7,424 KiB | **91.45** | **32.06** | **56.59** | 5,568 KiB | 76 ms *(historical)* |
| **`11_geometry_spatial`** | 10 | **43.54** | **32.94** | **6.97** | 7,676 KiB | **73.86** | **33.07** | **37.75** | 5,692 KiB | 50 ms *(historical)* |
| **`06_stdlib_collections`** | 12 | **8.72** | 5.01 | 2.28 | 5,328 KiB | **13.16** | 4.78 | 6.62 | 4,720 KiB | 44 ms *(historical)* |
| **`05_graphs`** | 14 | **40.82** | **32.31** | **5.97** | 7,300 KiB | **66.26** | **32.05** | **31.22** | 5,488 KiB | 39 ms *(historical)* |
| `02_int_crypto` *(fast baseline)* | 8 | 9.88 | 6.02 | 2.80 | 5,464 KiB | 17.14 | 5.59 | 10.34 | 4,720 KiB | 11 ms *(historical)* |
| `03_parsing_codecs` *(medium baseline)* | 10 | 15.66 | 10.01 | 3.56 | 5,960 KiB | 30.10 | 10.97 | 16.48 | 4,848 KiB | 11 ms *(historical)* |
| `07_numerical_linalg` *(fast baseline)* | 8 | 9.15 | 4.97 | 3.08 | 5,424 KiB | 17.00 | 4.46 | 11.15 | 4,592 KiB | 9 ms *(historical)* |
| `08_codecs_hashing` *(fast baseline)* | 8 | 7.79 | 4.82 | 1.85 | 5,420 KiB | 13.71 | 4.37 | 7.78 | 4,592 KiB | 9 ms *(historical)* |
| **`self_host` (full compiler)** | 61 | **571.48** | **244.97** | **309.71** | 29,568 KiB | **2,109.32** | **313.95** | **1,779.47** | 19,552 KiB | — |

### 2.2 Separating Verified `f2e356c1` Measurements from Earlier `RESULTS.md` Claims

[`benchmarks/RESULTS.md`](../../benchmarks/RESULTS.md#L47-L63) was last regenerated at commit `a3c0c689` (PR #79) and reports **`ms_compile + ms_link`** from [`benchmarks/run_benchmarks.py`](../../benchmarks/run_benchmarks.py#L312-L356). Running `build/dewdrop-dew` + `build/dewlink` against a fresh `XDG_CACHE_HOME` in suite order on `f2e356c1` proves how the five historically elevated suites actually behave today:

| Suite | Compiler (`dewdrop-dew`) | `dewlink` 1st run (cold cache) | `dewlink` 2nd run (warm cache) | Cold End-to-End | Warm End-to-End | Verdict on `f2e356c1` |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `01_float_sci` | 11.3 ms | 23.7 ms | 2.5 ms | 35.0 ms | 13.7 ms | **No longer a compiler spike.** Historical 160 ms at `a3c0c689` was unverified against `f2e356c1` and included Suite #1 cold runtime-cache compilation plus pre-PR #102 x86 codegen. |
| `02_int_crypto` | 11.5 ms | 1.8 ms | 2.2 ms | 13.4 ms | 13.7 ms | Fast baseline (hits cached runtime from `01_float_sci`). |
| `04_sorting_search` | 47.3 ms | 41.7 ms | 2.7 ms | 89.0 ms | 50.0 ms | **Genuine compiler spike** (+ cold runtime-cache miss on first run for its distinct runtime feature mask). |
| `05_graphs` | 42.2 ms | 2.6 ms | 2.3 ms | 44.8 ms | 44.5 ms | **Genuine compiler spike** (dominated by `stdlib/sort.dew` `analyze` + `emit`). |
| `06_stdlib_collections` | 9.4 ms | 44.0 ms | 2.4 ms | 53.4 ms | 11.8 ms | **Cold `dewlink` cache miss, NOT a compiler spike.** First suite to pull `collections_hash.dew` + `collections_ordered.dew` into the content-addressed runtime cache. |
| `11_geometry_spatial` | 45.2 ms | 2.0 ms | 2.2 ms | 47.2 ms | 47.4 ms | **Genuine compiler spike** (dominated by `stdlib/sort.dew` `analyze` + `emit`). |

*(Note: `RESULTS_AARCH64.md`, regenerated later at PR #103 `bba2b267`, already showed the same split: `01_float_sci` 11 ms and `06_stdlib_collections` 12 ms vs. `04_sorting_search` 46 ms, `05_graphs` 43 ms, and `11_geometry_spatial` 46 ms. `RESULTS_RISCV64.md` is ~427–465 ms across all suites because `run_benchmarks.py:326` bypasses `dewlink` and falls back to Python `scripts/link_native.py` for `riscv64`.)*

### 2.3 Isolation of the 32 ms `analyze` Spike (`stdlib/sort.dew`)

Compiling a minimal 1-line `pub fn main() -> U32 { 0 }` with and without `stdlib/sort.dew` (zero calls into `sort.dew`):

| Input | `parse` | `layout` | `analyze` | `emit` | `total` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `main.dew` alone | 0.048 ms | 0.016 ms | **0.041 ms** | 0.027 ms | 0.167 ms |
| `stdlib/sort.dew` + `main.dew` (uncalled) | 0.179 ms | 0.040 ms | **26.823 ms** | 0.021 ms | **27.103 ms** |

**Root cause (verified):** [`stdlib/sort.dew`](../../stdlib/sort.dew) (2,348 lines, 120 KiB) defines 23 generic sorting networks (`sort_batch_2<T>` .. `sort_batch_24<T>`) plus 11 other generic helpers (34 generic functions total) and 5 public wrappers (`sort_u32`, `sort_i32`, `sort_u64`, `sort_i64`, `sort_u8`). In [`self_host/module.dew`](../../self_host/module.dew#L4374-L4400), `evaluate_all_functions` evaluates all top-level non-generic functions and then evaluates **every queued generic specialization** before [`plan_reachability`](../../self_host/module.dew#L4680) runs. Thus every build containing `stdlib/sort.dew` (`04_sorting_search`, `05_graphs`, `11_geometry_spatial`) eagerly parses, lowers, and finishes **5 × 23 = 115** sorting-network specializations (up to **5 × 34 = 170** generic specializations total across `sort.dew`) during `analyze`, accounting for **~83% of `analyze` time** even when 3–4 of the 5 public wrappers are dead!

### 2.4 Top `--time-passes=detail` Sub-Passes & Slowest Functions (Median of 5 Trials)

#### `04_sorting_search` (91.45 ms detail: `analyze` 32.06 ms, `emit` 56.59 ms)
- **Top sub-passes:** `plan_scalar.assign_fixed_homes` **10.360 ms** (91 calls), `encode_native.bw_phase1_forward` **7.064 ms** (105), `encode_native.pre_plan` **5.843 ms** (105), `encode_native.assign_volatile_gp_homes` **5.819 ms** (105), `encode_native.bw_phase2_backward` **5.091 ms** (105), `encode_native.plan_slot_hoists` **4.840 ms** (105), `encode_native.prioritize_gp_homes` **3.076 ms** (105), `encode_native.other` **2.085 ms**, `emit.other` **1.841 ms**, `plan_scalar.cse_dominating_loads` **1.619 ms** (105).
- **Top functions:** `sort_batch_24` (×2, U32 & U64): 1.808 ms (17,836 words) and 1.731 ms (17,850 words); `sort_batch_23` (×2): 1.710 ms / 1.680 ms (~17,150 words); `sort_batch_22` (×2): 1.564 ms / 1.559 ms (~16,120 words).

#### `11_geometry_spatial` (73.86 ms detail: `analyze` 33.07 ms, `emit` 37.75 ms)
- **Top sub-passes:** `plan_scalar.assign_fixed_homes` **5.770 ms** (64), `encode_native.bw_phase1_forward` **4.379 ms** (73), `encode_native.pre_plan` **4.148 ms** (73), `encode_native.assign_volatile_gp_homes` **3.783 ms** (73), `encode_native.plan_slot_hoists` **3.610 ms** (73), `encode_native.bw_phase2_backward` **3.568 ms** (73), `encode_native.prioritize_gp_homes` **1.918 ms** (73), `encode_native.other` **1.498 ms**, `plan_scalar.schedule_blocks` **1.264 ms** (73).
- **Top functions:** `bench_triangle_raster_optimized` 1.891 ms (7,077 words), `sort_batch_24` 1.736 ms (17,857 words), `sort_batch_23` 1.680 ms (17,171 words), `sort_batch_22` 1.563 ms (16,128 words).

#### `05_graphs` (66.26 ms detail: `analyze` 32.05 ms, `emit` 31.22 ms)
- **Top sub-passes:** `plan_scalar.assign_fixed_homes` **5.403 ms** (55), `encode_native.bw_phase1_forward` **3.822 ms** (64), `encode_native.pre_plan` **3.350 ms** (64), `encode_native.assign_volatile_gp_homes` **3.203 ms** (64), `encode_native.bw_phase2_backward` **2.866 ms** (64), `encode_native.plan_slot_hoists` **2.503 ms** (64), `encode_native.prioritize_gp_homes` **1.670 ms** (64).
- **Top functions:** `sort_batch_24` 1.737 ms (17,864 words), `sort_batch_23` 1.657 ms (17,178 words), `sort_batch_22` 1.556 ms (16,135 words), `sort_core` 1.250 ms (8,701 words).

#### `01_float_sci` (18.70 ms detail: `analyze` 5.23 ms, `emit` 11.87 ms)
- **Top sub-passes:** `encode_native.bw_phase2_backward` **1.503 ms** (38), `encode_native.pre_plan` **1.326 ms** (38), `encode_native.plan_slot_hoists` **1.209 ms** (38), `encode_native.bw_phase1_forward` **1.150 ms** (38), `encode_native.assign_volatile_gp_homes` **1.021 ms** (37), `plan_scalar.assign_fixed_homes` **0.742 ms** (29), `encode_native.bw_phase1_vec_loops` **0.606 ms** (67), `encode_native.prioritize_gp_homes` **0.525 ms** (38).
- **Top functions:** `rt_packet_render` 1.608 ms (10,080 words), `bench_matmul_optimized` 1.019 ms (3,514 words), `nbody_advance` 0.942 ms (6,132 words), `rt_render_scene` 0.789 ms (5,383 words).

#### `06_stdlib_collections` (13.16 ms detail: `analyze` 4.78 ms, `emit` 6.62 ms)
- **Top sub-passes:** `encode_native.pre_plan` **0.781 ms** (35), `encode_native.bw_phase2_backward` **0.765 ms** (35), `encode_native.bw_phase1_forward` **0.718 ms** (35), `encode_native.assign_volatile_gp_homes` **0.594 ms** (35), `encode_native.other` **0.499 ms**, `plan_scalar.assign_fixed_homes` **0.402 ms** (24), `encode_native.plan_slot_hoists` **0.367 ms** (35), `encode_native.bw_phase1_vec_loops` **0.364 ms** (55).
- **Top functions:** `main` 1.893 ms (11,312 words), `bench_hashmap_str_optimized` 0.512 ms (2,681 words).

#### `self_host` (2,109.32 ms detail: `analyze` 313.95 ms, `emit` 1,779.47 ms)
- **Top sub-passes:**
  1. `encode_native.plan_slot_hoists`: **238.755 ms** (2,398 calls — includes `x86_elide_proven_bounds`)
  2. `encode_native.pre_plan`: **238.341 ms** (2,398 calls — `native_run_ssa_mid_end`, including `native_elide_redundant_masks` and `native_loop_licm_ivsr`)
  3. `encode_native.bw_phase2_backward`: **203.184 ms** (2,398 calls — up to 3× `bw_pass` re-emission)
  4. `encode_native.bw_phase1_forward`: **189.302 ms** (2,398 calls)
  5. `plan_scalar.assign_fixed_homes`: **145.433 ms** (2,254 calls — `sl_assign_fixed_homes`)
  6. `encode_native.assign_volatile_gp_homes`: **144.788 ms** (2,371 calls)
  7. `encode_native.other`: **114.658 ms**
  8. `encode_native.prioritize_gp_homes`: **71.500 ms** (2,398 calls)
  9. `plan_scalar.cse_dominating_loads`: **67.919 ms** (2,398 calls)
  10. `emit.other`: **45.947 ms**
- **Top functions (showing super-linear blowup on large functions):**
  - `x86_emit_backward_function`: **172.764 ms** (579,649 words = 82,807 SSA rows → **2.09 µs/row**)
  - `encode_native`: **88.175 ms** (382,795 words = 54,685 SSA rows → **1.61 µs/row**)
  - `x86_assign_volatile_gp_homes`: **76.704 ms** (186,347 words = 26,621 SSA rows → **2.88 µs/row**)
  - `x86_elide_proven_bounds`: **31.862 ms** (161,560 words = 23,080 SSA rows → **1.38 µs/row**)
  - *(For comparison, medium functions like `sort_batch_24` at 17,850 words = 2,550 rows take 1.77 ms → **0.69 µs/row**, and small functions average ~0.3–0.5 µs/row — a **4×–6× per-row slowdown** on large functions.)*

---

## 3. Root-Cause Audit of Super-Linear & $O(N^2)$ Sites (Verified Against `049130c0`)

Notation: $N$ = SSA tape rows (`tape.length / 7`), $B$ = basic blocks, $E$ = CFG edges, $L$ = loops, $D$ = loop nesting depth, $A$ = hoisted memory actions, $G$ = active loop guards (`lguards`), $H$ = scalar/GP homes, $I$ = liveness items, $R$ = coalesced liveness roots, $M_{ev}$ = mutation events.

### 3.1 `self_host/native_x86.dew` — Dominant Super-Linear Cluster (#1, #2, #6, #8 on `self_host`)

| # | Function & Exact Lines | Measured Pass | Complexity | Root Cause | Linear-Time Replacement (PR-08) |
| --- | --- | --- | --- | --- | --- |
| **X1** | `x86_known_idx_phi` ([L6167–6307](../../self_host/native_x86.dew#L6167-L6307)) → `x86_known_idx_phi_once` ([L6079–6165](../../self_host/native_x86.dew#L6079-L6165)) → `x86_known_idx_guard` ([L5877–6043](../../self_host/native_x86.dew#L5877-L6043)) → `x86_const_step_phi` ([L6439–6490](../../self_host/native_x86.dew#L6439-L6490)) / `x86_safe_step_phi` ([L6606–6656](../../self_host/native_x86.dew#L6606-L6656)) / `x86_unwrap_passthrough_phi` ([L6406–6437](../../self_host/native_x86.dew#L6406-L6437)) | `plan_slot_hoists` (238.8 ms) & `pre_plan` (238.3 ms) | **$O(A \cdot N^2)$ to $O(A \cdot N^3)$** | Every bounds query in `x86_elide_proven_bounds` (called at `native_x86.dew:3591`) and `native_elide_redundant_masks` (`native_ssa_opt.dew:813`) invokes `x86_known_idx_phi`, which scans `while scan < tape.length` ([L6175](../../self_host/native_x86.dew#L6175)) to find `OP_EDGE` rows targeting `hdr`. Inside that loop, it runs a nested `while jsc < tape.length` ([L6226](../../self_host/native_x86.dew#L6226)) calling `x86_known_idx_phi_once` ([L6234](../../self_host/native_x86.dew#L6234), a 3rd nested full-tape scan at [L6087](../../self_host/native_x86.dew#L6087)), calls `x86_shrinking_self_phi` ([L6061](../../self_host/native_x86.dew#L6061) → $O(N^2)$ `x86_branch_proves_ge_u32`), and calls `x86_known_idx_guard` (looping over `lguards` at [L5911](../../self_host/native_x86.dew#L5911) with full-tape scans at [L5933](../../self_host/native_x86.dew#L5933), `x86_const_step_phi` [L6466](../../self_host/native_x86.dew#L6466), `x86_safe_step_phi` [L6635](../../self_host/native_x86.dew#L6635), and `x86_unwrap_passthrough_phi` [L6415](../../self_host/native_x86.dew#L6415)). Same unindexed `OP_EDGE` scan repeats in `x86_sub_guard_phi` ([L6583](../../self_host/native_x86.dew#L6583)), `x86_sub_clamp_source` ([L8101](../../self_host/native_x86.dew#L8101)), `x86_strided_loop_max` ([L8280](../../self_host/native_x86.dew#L8280)), and `x86_safe_step_phi_with_guard` ([L8479](../../self_host/native_x86.dew#L8479), [L8493](../../self_host/native_x86.dew#L8493)). | **Pre-index incoming `OP_EDGE` CSR per block** in `tidx` (header slot 10) during `tape_index_build` ($O(N)$ once per function) + memoize `known_idx_max[n_rows]` per query pass. Replaces every `while scan < tape.length` edge scan with $O(\text{indeg}(hdr))$ direct iteration. |
| **X2** | `x86_branch_proves_ge_u32` ([L4982–5069](../../self_host/native_x86.dew#L4982-L5069)) & `x86_single_pred_block` ([L8043–8055](../../self_host/native_x86.dew#L8043-L8055)) | `plan_slot_hoists` | **$O(N^2)$ per call** (nested in `x86_elide_proven_bounds` [L9045](../../self_host/native_x86.dew#L9045) / `x86_desc_loop_bound` [L7962–7963](../../self_host/native_x86.dew#L7962-L7963)) | `x86_branch_proves_ge_u32` scans `br = 7..bound` ([L4985](../../self_host/native_x86.dew#L4985)) and for every matching `OP_BRANCH` scans the entire tape `scan = 7..end` ([L5012](../../self_host/native_x86.dew#L5012), [L5051](../../self_host/native_x86.dew#L5051)) to prove no external jump enters `(br, bound]`. `x86_single_pred_block` scans `7..tape.length` ([L8046](../../self_host/native_x86.dew#L8046)) even though `tidx_single_pred_block` already exists! | Replace `x86_single_pred_block` with `tidx_single_pred_block` ($O(1)$). Replace `x86_branch_proves_ge_u32` inner dominance check with `tidx` `bchunks` (`TIDX_BCHUNKS_OFF`) / `TIDX_F_DOM_MAX` range queries ($O(B/32)$ or $O(1)$). |
| **X3** | `x86_handle_never_shrunk_after` ([L6828–6868](../../self_host/native_x86.dew#L6828-L6868)) & `x86_last_len_invalidation_for` ([L6873–6902](../../self_host/native_x86.dew#L6873-L6902)) | `plan_slot_hoists` | **$O(B_{len} \cdot N)$** | Called inside branch/guard collection loops (`x86_asserted_entry_len` [L6934, L6947](../../self_host/native_x86.dew#L6910-L6952), `x86_record_branch_klens` [L7027, L7042](../../self_host/native_x86.dew#L6954-L7056), `x86_collect_guard_lengths` [L7344](../../self_host/native_x86.dew#L7318-L7372)), each scanning `scan = start..end` / `7..end`. | Compute a single per-function `last_shrink_row` and compact list of shrinking calls/services in one $O(N)$ pass; query in $O(\log S_{shrink})$. |
| **X4** | `x86_assign_volatile_gp_homes` ([L14860–16307](../../self_host/native_x86.dew#L14860-L16307)) | `assign_volatile_gp_homes` (144.8 ms on `self_host`, 5.82 ms on `04_sorting_search`) | **$O(H^2 + N_{spilled}^2 + W_{phi} \cdot N + L^2 + P^2)$** | (a) **Phase 1 coloring** ([L15978–16024](../../self_host/native_x86.dew#L15978-L16024)): for every home `best` in `ord`, walks the unsorted per-register linked list `v_head[vr]` ([L16002–16010](../../self_host/native_x86.dew#L16002-L16010)) checking interval overlap → $O(H^2)$. (b) **Phase 2 per-row coloring** ([L16265–16305](../../self_host/native_x86.dew#L16265-L16305)): walks the same unsorted `v_head[vr]` list ([L16283–16291](../../self_host/native_x86.dew#L16283-L16291)) for every single-block spilled integer SSA row (`p2_ord`) → **$O(N_{spilled}^2)$** (primary driver of the 144.8 ms total and 2.88 µs/row spike). (c) Phi-web splitting ([L15566–15695](../../self_host/native_x86.dew#L15566-L15695)): rescans `wr_s = wlo..whi` ([L15650](../../self_host/native_x86.dew#L15650)) and `rw_r = wlo_rw..whi_rw` ([L16044](../../self_host/native_x86.dew#L16044)) per web. (d) Inner-loop detection for `%rcx` ([L15881–15889](../../self_host/native_x86.dew#L15881-L15889)) is $O(L^2)$, and `rdi_probes`/`rcx_probes` dedup ([L15820–15830](../../self_host/native_x86.dew#L15820-L15830), [L15867–15877](../../self_host/native_x86.dew#L15867-L15877)) is $O(P^2)$. | (a–b) Keep per-register intervals sorted or use a binary-searched disjoint-interval array / sweep-line coloring ($O((H + N_{spilled}) \log N)$). (c) Compute web weights directly from `dh_head[dh]` def-use list + prefix-summed loop weights instead of scanning `[wlo, whi]`. (d) Use precomputed `loop_has_inner[L]` bitset from `tidx` ($O(1)$) and sort+unique probe sites ($O(P \log P)$). |
| **X5** | `x86_prioritize_gp_homes` ([L17180–17959](../../self_host/native_x86.dew#L17180-L17959)) | `prioritize_gp_homes` (71.5 ms on `self_host`, 3.08 ms on `04_sorting_search`) | **$O(H^2)$** | Linear-scan GP coloring ([L17832–17871](../../self_host/native_x86.dew#L17832-L17871)): for every home `best` in `gp_ord`, for each GP register `dst < reg_budget`, walks the entire unsorted linked list `reg_head[dst]` ([L17851–17858](../../self_host/native_x86.dew#L17851-L17858)) checking interval overlap. | Maintain per-register sorted interval sets (binary search predecessor/successor for overlap) or sweep in ascending `h_lo` order with min-end tracking → $O(H \log H)$. |
| **X6** | `x86_plan_loop_base_licm` ([L19572–19833](../../self_host/native_x86.dew#L19572-L19833)) | `encode_native.other` (114.7 ms on `self_host`) | **$O(L \cdot N + N_{mem} \cdot A)$** | Outer `while li < llen` ([L19588](../../self_host/native_x86.dew#L19588)) calls `x86_rcx_live_in_span` ([L19596](../../self_host/native_x86.dew#L19596) → full-tape scan at [L14794](../../self_host/native_x86.dew#L14794)), runs a second full-tape scan `while !rcx_outer && rr_c < end` ([L19614–19630](../../self_host/native_x86.dew#L19614-L19630)), and inside `while r < lb` ([L19636](../../self_host/native_x86.dew#L19636)) linearly scans the entire `actions` array (`while ai_c < actions.length`, [L19651](../../self_host/native_x86.dew#L19651)) instead of binary searching `actions`. | Precompute sorted `%rcx` live intervals once before the loop ($O(N)$), query overlap in $O(\log K_{rcx})$, and replace [L19651](../../self_host/native_x86.dew#L19651) with `x86_find_action(actions, r)` ($O(\log A)$). |
| **X7** | `x86_collect_bottom_counted_loops` ([L12357–12883](../../self_host/native_x86.dew#L12357-L12883)), `x86_collect_bottom_load_loops` ([L12948–13120](../../self_host/native_x86.dew#L12948-L13120)) & `x86_collect_fast_push_loops` ([L13124–13355](../../self_host/native_x86.dew#L13124-L13355)) | `collect_bot_loops`, `collect_fast_push` | **$O(L \cdot (N + A + P))$** | Per candidate loop: `x86_collect_bottom_counted_loops` scans `urow = 7..end` ([L12689–12709](../../self_host/native_x86.dew#L12689-L12709)) to check if `iv` has any other uses; `x86_collect_bottom_load_loops` linearly scans `actions` ([L12974](../../self_host/native_x86.dew#L12974)) and `probes` ([L13048](../../self_host/native_x86.dew#L13048), [L13093](../../self_host/native_x86.dew#L13093)); `x86_collect_fast_push_loops` linearly scans `actions` twice ([L13199](../../self_host/native_x86.dew#L13199), [L13225](../../self_host/native_x86.dew#L13225)) and scans `scan = 7..end` ([L13281–13315](../../self_host/native_x86.dew#L13281-L13315)) to build live GP register mask `lmask`. | Check `tape[iv + 3]` use count (exact count = 2: `cmp_r` + `inc_r`) instead of scanning `7..end`; replace linear `actions` scans with `x86_find_action` ($O(\log A)$); precompute per-loop live GP register bitmask in one $O(N + L)$ sweep. |
| **X8** | `x86_cache_body_fp_consts` ([L13565–13623](../../self_host/native_x86.dew#L13565-L13623)) & `x86_cache_leaf_fp_consts` ([L13625–13688](../../self_host/native_x86.dew#L13625-L13688)) | `assign_float_homes` | **$O(C_{fp} \cdot N)$** (capped at 13 cached regs in body / up to 14 in leaf, `xmm2..15`, but `scan2` at L13660 runs for every non-cached FP constant!) | In `x86_cache_leaf_fp_consts` when `loops.length == 0`, every single-use FP constant triggers a forward scan `scan2 = row..end` ([L13660–13668](../../self_host/native_x86.dew#L13660-L13668)) looking for duplicates; each cached constant also rescans `row..end` ([L13611](../../self_host/native_x86.dew#L13611), [L13674](../../self_host/native_x86.dew#L13674)). | Group FP constants by `(wide, bits)` in a single small hash table pass ($O(N)$). |
| **X9** | `x86_assign_cold_call_gp_homes` ([L19835–20439](../../self_host/native_x86.dew#L19835-L20439)) | `assign_cold_call_gp_homes` (32.56 ms on `self_host`, 2,021 calls) | **$O(C_{calls} \cdot (L + N_{loop}) + H \cdot (P + A + N + H))$** | (a) For every call in `save_calls` ([L20219–20253](../../self_host/native_x86.dew#L20219-L20253)), linearly scans `loops` ([L20224](../../self_host/native_x86.dew#L20224)) and `br_s = best_ls+7..cblk` ([L20239](../../self_host/native_x86.dew#L20239)). (b) For every candidate home in `order` ([L20306–20385](../../self_host/native_x86.dew#L20306-L20385)), linearly scans `probes` ([L20318](../../self_host/native_x86.dew#L20318)), `actions` ([L20325](../../self_host/native_x86.dew#L20325)), tape rows `[clo, chi]` for `%rdi`/`%rcx` clobbers ([L20336](../../self_host/native_x86.dew#L20336), [L20356](../../self_host/native_x86.dew#L20356)), and linearly scans all `used_reg` intervals ([L20369–20374](../../self_host/native_x86.dew#L20369-L20374)). | Precompute innermost loop via `tidx` `loop_id[n_rows]`; reuse sorted `rdi_rows`/`rcx_rows` arrays (binary-searched via `x86_span_clobbers_sorted_rows`) instead of scanning `[clo, chi]`; use per-register sorted intervals for `used_reg` conflict checks. |

---

### 3.2 `self_host/x86_backward.dew` — Re-Emission Multiplier & Loop Scans (#3 & #4 on `self_host`)

| # | Function & Exact Lines | Measured Pass | Complexity | Root Cause | Linear-Time Replacement (PR-08) |
| --- | --- | --- | --- | --- | --- |
| **B1** | `x86_emit_backward_function` `while bw_pass < 3` ([L7035–8541](../../self_host/x86_backward.dew#L7035-L8541), redo check [L8477–8539](../../self_host/x86_backward.dew#L8477-L8539)) | `bw_phase2_backward` (203.2 ms on `self_host`, 5.09 ms on `04_sorting_search`, **#1** on `01_float_sci` at 1.50 ms) | **2×–3× full-function emission multiplier** | Whenever `align_targets.length != 0` (every x86-64-v3 function with any inner call-free loop, [L4850–4889](../../self_host/x86_backward.dew#L4850-L4889)), Phase 2 emits the **entire function's machine code** from epilogue to prologue (`bw_pass = 0`), discovers alignment padding deltas (`need_redo = true`), discards `bcode`/`fixups`/`stubs`, and re-emits the **entire function** a 2nd and up to 3rd time (`bw_pass = 1, 2`). On `x86_emit_backward_function` (82,807 SSA rows), this emits ~250K rows of x86 bytes just to align loop headers. | Emit Phase 2 **once** into segment chunks (or record alignment-padding splice points in `bcode`), then compute exact NOP padding in one forward relaxation pass over `align_targets` + branch-displacement fixups without re-lowering SSA rows. |
| **B2** | `x86_hoist_blsr_inv_adds` ([L3997–4239](../../self_host/x86_backward.dew#L3997-L4239)) | `collect_bot_loops` | **$O(L_{blsr} \cdot N + L_{blsr} \cdot M_{moves} \cdot N_{loop})$** | Outer `while bi < bot_loops.length` ([L4000](../../self_host/x86_backward.dew#L4000)): (a) scans the **entire tape** `sr = 7..end` ([L4035–4047](../../self_host/x86_backward.dew#L4035-L4047)) to check no other branch/edge targets `body_blk`; (b) scans `sr = hdr+7..lb` ([L4053–4073](../../self_host/x86_backward.dew#L4053-L4073)); (c) inside `while lm != 0` ([L4092](../../self_host/x86_backward.dew#L4092)), scans `ur = hdr+7..lb` ([L4144–4163](../../self_host/x86_backward.dew#L4144-L4163)) per accumulator move to verify `acc` has no other uses in the loop. | (a) Replace [L4035–4047](../../self_host/x86_backward.dew#L4035-L4047) with `tidx_single_pred_block(tape, tidx, body_blk, br_r)` ($O(1)$). (b) Use per-row use counts (`tape[acc + 3]`) or def-use index instead of [L4144–4163](../../self_host/x86_backward.dew#L4144-L4163). |
| **B3** | `x86_emit_backward_function` Phase 1 loop scans ([L4711–4889](../../self_host/x86_backward.dew#L4711-L4889)) & `bw_extend_interval_loops` ([L270–288](../../self_host/x86_backward.dew#L270-L288)) | `bw_phase1_forward` (189.3 ms on `self_host`) & `bw_phase1_vec_loops` (1.05 ms on `04_sorting_search`) | **$O(D \cdot N + N_{vgp} \cdot D \cdot L)$ + 28-recognizer cascade** | For every loop header `fwd_row`, Phase 1 scans `[fwd_row+7, lb)` for `OP_CALL` at [L4730–4743](../../self_host/x86_backward.dew#L4730-L4743), and then scans `[fwd_row+7, lb)` for `OP_CALL` **again** at [L4865–4868](../../self_host/x86_backward.dew#L4865-L4868) and [L4879–4882](../../self_host/x86_backward.dew#L4879-L4882) (for nested loops of depth $D$, each scan walks all inner loops). Also checks `bot_loops` linearly at [L4701](../../self_host/x86_backward.dew#L4701), [L4817](../../self_host/x86_backward.dew#L4817), [L4855](../../self_host/x86_backward.dew#L4855), [L4873](../../self_host/x86_backward.dew#L4873), and `bw_compute_seg_pools` calls fixed-point `bw_extend_interval_loops` ([L270–288](../../self_host/x86_backward.dew#L270-L288)) per volatile interval. | Add a 1-word `call_prefix[n_rows]` prefix sum to `tidx` (header slot 11): `call_prefix[lb/7] != call_prefix[hdr/7]` answers `loop_has_call` in **$O(1)$**. Index `bot_loops` by block row (`bot_loop_of[n_rows]`) for $O(1)$ lookup, and replace `bw_extend_interval_loops` with `x86_widen_interval_end` / `tidx` loop table. |
| **B4** | `x86_emit_backward_function` Phase 3 cold fixup scans ([L8708–8719](../../self_host/x86_backward.dew#L8708-L8719), [L8735–8746](../../self_host/x86_backward.dew#L8735-L8746)) & `bw_sort_fixups` ([L3833–3876](../../self_host/x86_backward.dew#L3833-L3876)) | `bw_phase3_finalize` (29.66 ms on `self_host`, 2,398 calls) | **$O((C_{cold} + E_{cold}) \cdot F + F^2)$** | For each `cold_calls` entry ([L8708](../../self_host/x86_backward.dew#L8708)) and `cold_exits` entry ([L8735](../../self_host/x86_backward.dew#L8735)), Phase 3 linearly scans the entire `fixups` array ([L8713](../../self_host/x86_backward.dew#L8713), [L8740](../../self_host/x86_backward.dew#L8740)) to patch kind-2 jumps. Then `bw_sort_fixups` sorts remaining fixups with an $O(F^2)$ insertion sort ([L3860–3875](../../self_host/x86_backward.dew#L3860-L3875)) when stubs/pre-chunks/cold-calls interleave out of order. | Index unresolved kind-2 fixups by target block row (linked list or per-target bucket) to patch cold blocks in $O(\text{deg}(blk))$, and replace insertion sort in `bw_sort_fixups` with bottom-up merge sort ($O(F \log F)$). |

---

### 3.3 `self_host/seg_liveness.dew` — #1 Sub-Pass on `04_sorting_search` (10.36 ms) & #5 on `self_host` (145.4 ms)

| # | Function & Exact Lines | Measured Pass | Complexity | Root Cause | Linear-Time Replacement (PR-08) |
| --- | --- | --- | --- | --- | --- |
| **S1** | `sl_assign_fixed_homes` greedy coloring ([L1527–1598](../../self_host/seg_liveness.dew#L1527-L1598)) | `plan_scalar.assign_fixed_homes` (10.36 ms on `04_sorting_search`, 145.4 ms on `self_host`) | **$O(R \cdot H) = O(R^2)$** | Despite the comment `O(R log R)` at [L1505](../../self_host/seg_liveness.dew#L1505), step 6 walks a per-kind singly-linked list `kh[ikind]` linearly (`while hi != U32_MAX`, [L1562–1575](../../self_host/seg_liveness.dew#L1562-L1575), and `while hi < h_cnt`, [L1545–1558](../../self_host/seg_liveness.dew#L1545-L1558) when `collect_warns`) for every root `k`. In sorting networks (`sort_batch_24` has ~25+ simultaneously live roots) and giant compiler functions (`x86_emit_backward_function` has hundreds), every root traverses the full active home list. | Replace the linear `kh[ikind]` scan with a per-kind **min-heap keyed by `hst[hi].end`** (plus a separate free list for call-bridge-eligible homes): peek the minimum-end home in $O(1)$, pop/re-push in $O(\log H)$ → true **$O(R \log H)$**. |
| **S2** | `sl_build_segments` backward CFG propagation ([L785–1018](../../self_host/seg_liveness.dew#L785-L1018)) | `plan_scalar.assign_fixed_homes` | **$O(I \cdot (B + E))$** | For every cross-block liveness item `ii`, [L909–956](../../self_host/seg_liveness.dew#L909-L956) runs a separate backward worklist over CFG predecessors (`while wl_len != 0`), and when `has_multi_def` is true scans all defs `d_heads[ii]` ([L873–882](../../self_host/seg_liveness.dew#L873-L882), [L922–931](../../self_host/seg_liveness.dew#L922-L931)). On `sort_batch_24` (hundreds of compare-swap blocks with ~24 live array-element values spanning the whole network), every live value walks the entire CFG independently. | Batch 64 items per word using **64-bit bitset backward dataflow** (`live_in[B]`, `live_out[B]` in 64-item chunks) or compute a dominator-tree / loop-nest interval hull first, reducing $O(I \cdot (B + E))$ to $O(\lceil I/64 \rceil \cdot (B + E))$ — a ~30–64× speedup on wide-live-set functions like `sort_batch_24`. |

---

### 3.4 `self_host/scalar_tape.dew` — #9 Sub-Pass on `self_host` (67.9 ms)

| # | Function & Exact Lines | Measured Pass | Complexity | Root Cause | Linear-Time Replacement (PR-08) |
| --- | --- | --- | --- | --- | --- |
| **C1** | `x86_cse_dominating_loads` ([L4587–5104](../../self_host/scalar_tape.dew#L4587-L5104)) → `mvn_dom_event_safe` ([L4494–4543](../../self_host/scalar_tape.dew#L4494-L4543)) | `plan_scalar.cse_dominating_loads` (67.9 ms on `self_host`, 1.62 ms on `04_sorting_search`) | **$O(N_{loads} \cdot (L + M_{ev})) = O(N^2)$** | For each load hitting a dominating candidate in the 256-bucket `dom_loads` hash chain ([L4824–4838](../../self_host/scalar_tape.dew#L4824-L4838)), `mvn_dom_event_safe` (a) linearly scans ALL `loops` ([L4503–4508](../../self_host/scalar_tape.dew#L4503-L4508)) to widen `chk_end`, and (b) linearly scans ALL mutation events `mut_ev` in `(def_row, chk_end)` ([L4520–4541](../../self_host/scalar_tape.dew#L4520-L4541)). In store-heavy functions (`x86_emit_backward_function`, `sort_batch_24`), every dominating load query walks hundreds of intervening `set`/`push` events. | (a) Replace `loops` scan with $O(1)$ loop-end widening via `tidx` loop table / binary search. (b) Maintain per-owner mutation-epoch counters (plus global hard-clobber / unknown-call epoch) so `mvn_dom_event_safe` rejects or accepts disjoint-owner / unchanged-owner queries in **$O(1)$**, falling back to `mut_ev` scan only for same-owner constant-offset index disambiguation with a bounded window. |

---

### 3.5 `self_host/native_ssa_opt.dew` — Part of `encode_native.pre_plan` (#2 on `self_host`, 238.3 ms)

| # | Function & Exact Lines | Measured Pass | Complexity | Root Cause | Linear-Time Replacement (PR-08) |
| --- | --- | --- | --- | --- | --- |
| **O1** | `native_loop_licm_ivsr` ([L1625–1654](../../self_host/native_ssa_opt.dew#L1625-L1654)) & `native_loop_licm_ivsr_once` ([L964–1623](../../self_host/native_ssa_opt.dew#L964-L1623)) | `encode_native.pre_plan` | **$O(8 \cdot N + M_{mul} \cdot N_{loop})$** | (a) Rebuilds and copies the **entire tape** (`while r < end`, [L1408](../../self_host/native_ssa_opt.dew#L1408)) after hoisting a single loop, returning to `native_loop_licm_ivsr` which repeats up to 4 inner + 4 outer passes (up to 8 full-tape copies/remaps). (b) Inside the IVSR scan (`while r < lb`, [L1213](../../self_host/native_ssa_opt.dew#L1213)), every matching single-use `mul` scans `urow = r+7..lb` ([L1266–1285](../../self_host/native_ssa_opt.dew#L1266-L1285)) and calls `native_licm_feeds_cmp` ([L917–927](../../self_host/native_ssa_opt.dew#L917-L927), called at [L1292](../../self_host/native_ssa_opt.dew#L1292)) which scans `s = aff_root+7..lb` again. *(Note: the `llist` inner-loop check at [L1074–1077](../../self_host/native_ssa_opt.dew#L1074-L1077) starts at `ni = li` on sorted `hdr`, breaking in 0–1 steps on structured loops → $O(L)$.)* | Batch hoist/IVSR plans for all eligible non-overlapping loops in one analysis pass and perform **at most one** tape rebuild per inner/outer phase. Precompute single-use consumer row (`sole_use[n_rows]`) during `native_licm_build_ucnt` ([L933](../../self_host/native_ssa_opt.dew#L933)) to turn [L1266](../../self_host/native_ssa_opt.dew#L1266) and [L1292](../../self_host/native_ssa_opt.dew#L1292) into $O(1)$ lookups. |
| **O2** | `native_elide_redundant_masks` ([L687–831](../../self_host/native_ssa_opt.dew#L687-L831)) | `encode_native.pre_plan` | **$O(C_{mask} \cdot N^2)$** | For each mask candidate `ci` ([L807–820](../../self_host/native_ssa_opt.dew#L807-L820)), calls `native_known_idx_max_v3` ([L813](../../self_host/native_ssa_opt.dew#L813)) → `x86_known_idx_piece_v3` → `x86_known_idx_phi` / `x86_known_idx_guard` (triggering the full-tape `OP_EDGE` scans from **X1** during `pre_plan`, BEFORE `tidx` is even built!). | Build lightweight incoming-edge CSR before `native_elide_redundant_masks` (or share a single pre-plan index / memoized upper-bound table) so mask queries run in $O(1)$–$O(\text{indeg})$. |

---

### 3.6 `self_host/guards.dew` — Analyze / Guard Elision Pass

| # | Function & Exact Lines | Measured Pass | Complexity | Root Cause | Linear-Time Replacement (PR-08) |
| --- | --- | --- | --- | --- | --- |
| **G1** | `elide_proven_guard_panics` ([L1130–1167](../../self_host/guards.dew#L1130-L1167)) → `guard_row_used_outside` ([L1066–1113](../../self_host/guards.dew#L1066-L1113)) | `analyze` (functions with proven top-of-function guards) | **$O(N^2)$** | Whenever at least one `OP_GUARD_TRUE` is tombstoned, [L1150–1156](../../self_host/guards.dew#L1150-L1156) calls `guard_row_used_outside(tape, r, 0, 0)` for **every** `OP_I32_EQ..OP_I32_GE_U` row and [L1158–1165](../../self_host/guards.dew#L1158-L1165) calls it for **every** guarded-param array-length row. Each call scans the entire tape `r = 7..end` ([L1067–1111](../../self_host/guards.dew#L1067-L1111)). | Build a 1-pass `use_cnt[n_rows]` array ($O(N)$), decrement operand counts when tombstoning guards and comparisons, and tombstone any comparison/length row whose `use_cnt[r / 7] == 0` in $O(1)$. |

---

### 3.7 `self_host/loop_rewrites.dew` — Lowering-Time Loop Rewrites

| # | Function & Exact Lines | Measured Pass | Complexity | Root Cause | Linear-Time Replacement (PR-08) |
| --- | --- | --- | --- | --- | --- |
| **L1** | `rv_flatten_loop_cond_inc` ([L2004–2177](../../self_host/loop_rewrites.dew#L2004-L2177)) | `analyze` (RV64/AArch64/x86 counted loops) | **$O(B_{diamond} \cdot N_{loop}) = O(N^2)$** | Inside `while row < shape.end` ([L2009](../../self_host/loop_rewrites.dew#L2009)), for every candidate diamond branch targeting `join`, [L2079–2086](../../self_host/loop_rewrites.dew#L2079-L2086) scans `pr = join + 7` all the way to **`shape.end`** (never breaking at the next `OP_BLOCK`) to verify no other phi belongs to `join`. | Stop the `pr` scan at the first non-phi/non-metadata row after `join` (phis are contiguous at block entry, turning it into $O(1)$), or pre-count `join_phi_count` per block in one linear pass over `shape.body..shape.end`. |
| **L2** | `loop_version_outer_const_inputs` ([L1416–1598](../../self_host/loop_rewrites.dew#L1416-L1598)) | `analyze` (nested loops) | $O(D \cdot N_{loop} + K_{inner} \cdot N_{loop})$ *(capped at $N_{loop} \le 1755$, $D \le 2$ at [L1418](../../self_host/loop_rewrites.dew#L1418))* | Inside `while row < end` ([L1461](../../self_host/loop_rewrites.dew#L1461)), each inner header branch scans `scan_c = hdr+7..row` ([L1488](../../self_host/loop_rewrites.dew#L1488)) and `scan_b = inner_body_blk+7..inner_done` ([L1506](../../self_host/loop_rewrites.dew#L1506)), and every `OP_RUNTIME_CALL` linearly searches `inner_ivs` ([L1570](../../self_host/loop_rewrites.dew#L1570)). Bounded by the span/depth cap at [L1418](../../self_host/loop_rewrites.dew#L1418). | Low priority (already capped); if the span cap is ever raised, track active enclosing inner loops on a small depth stack (`O(D)`). |

---

### 3.8 `self_host/native_vec_loops.dew` & `self_host/native_vec_loops_ext.dew` — AVX2 Loop Recognizers

| # | Function & Exact Lines | Measured Pass | Complexity | Root Cause | Linear-Time Replacement (PR-08) |
| --- | --- | --- | --- | --- | --- |
| **V1** | `x86_vec_can_defer_vzeroupper` ([L5854–5900](../../self_host/native_vec_loops.dew#L5854-L5900)) | `bw_phase1_vec_loops` | **$O(D \cdot N)$ to $O(N^2)$ fixed-point** | `while chg { sc = min_t; while sc < end { ... } }` ([L5858–5874](../../self_host/native_vec_loops.dew#L5858-L5874)) rescans `min_t..end` from scratch every time a backward edge/branch lowers `min_t`, then scans `min_t..end` again ([L5881–5898](../../self_host/native_vec_loops.dew#L5881-L5898)) checking calls/runtime ops. | Compute outermost enclosing loop header in $O(1)$ from `tidx` loop table and check `call_prefix[end/7] != call_prefix[min_t/7]` in $O(1)$. |
| **V2** | `x86_try_avx2_int_loops` ([L18724–18761](../../self_host/native_vec_loops.dew#L18724-L18761)) | `bw_phase1_vec_loops` (0.36–1.08 ms across benchmark suites) | **$28 \times O(N_{loop})$ linear cascade** | Calls **28 distinct AVX2 integer loop recognizers** sequentially on every call-free inner loop header, each independently re-parsing the loop header, induction phis, exit branch, and body rows. | Extract a single shared 1-pass `VecLoopSummary` (header branch, IV phi, opcode bitmask, load/store count, branch count) before dispatching; gate each recognizer on its required opcode bitmask in $O(1)$ so non-matching loops reject without rescanning the body 28 times. |
| **V3** | `x86_try_vec_f64_idx_reduce` ([L9552–9567](../../self_host/native_vec_loops.dew#L9552-L9567)) & `x86_soa_parse_region` ([L10870–10888](../../self_host/native_vec_loops.dew#L10870-L10888)) | `bw_phase1_vec_loops` | $O(K_{streams} \cdot N_{loop})$ *(bounded: $K \le 2$ / `F64_SOA_MAX_STREAMS`)* | For each `GET64` load in the loop body, scans forward `f_row = r+7..lb` to locate its `OP_F64_REINTERPRET_I64` consumer. | Use def-use / `tape[r + 4]` (sole consumer row is already stored in word 4 when use count == 1!) for $O(1)$ lookup. |
| **V4** | `x86_try_vec_u64_sumdiff_extremes` ([`native_vec_loops_ext.dew:L1635–1670`](../../self_host/native_vec_loops_ext.dew#L1635-L1670)) | `bw_phase1_vec_loops` | $O(N_{loop})$ *(linear; monotonic across disjoint blocks)* | Walks `ki < k_cnt` extremum diamonds; inside each step scans `r = cur_blk+7..lb` ([L1639](../../self_host/native_vec_loops_ext.dew#L1639)) and calls `x86_u8_phi_single_edge` twice ([L1668–1669](../../self_host/native_vec_loops_ext.dew#L1668-L1669)). Because `cur_blk` advances strictly monotonically across disjoint blocks and any mismatch returns `false` immediately, total rows visited is $O(N_{loop})$. | Gate entry on `VecLoopSummary` opcode/branch-count bitmask (**V2**) so non-matching loops never enter. |

---

### 3.9 `self_host/module.dew` — Eager Monomorphization Before Reachability (`analyze` Spike)

| # | Function & Exact Lines | Measured Pass | Complexity / Cost | Root Cause | Replacement (PR-08 / Follow-up) |
| --- | --- | --- | --- | --- | --- |
| **M1** | `evaluate_all_functions` ([L4369–4428](../../self_host/module.dew#L4369-L4428)) vs. `plan_reachability` ([L4680](../../self_host/module.dew#L4680)) | `analyze` (**26.8 ms** of the 32.2 ms on `04_sorting_search` / `05_graphs` / `11_geometry_spatial`) | $O(\text{all module generics})$ regardless of call reachability | Evaluates every `pub fn` in stdlib files (e.g. all 5 `sort_u32/i32/u64/i64/u8` wrappers in `stdlib/sort.dew`) and all 115 sorting-network (up to 170 total) generic instantiations they queue on `module[module_info(module) + 11]` before dead-code reachability runs. | Defer generic monomorphization of unreachable stdlib `pub fn` bodies until reachability demands them (preserving full type-checking on user-defined functions and reachable stdlib call graphs), or split `stdlib/sort.dew` generic dispatch so unused element widths never instantiate `sort_batch_2..24`. |

---

### 3.10 Verified Non-Quadratic Sites (Cleared During Audit)

To prevent PR-08 from wasting effort on false positives, the following nested loops were inspected directly and confirmed **linear or $O(1)$-bounded**:
- **`self_host/guards.dew:L724–775` (`inject_guard_facts`):** `while r < tape.length` ([L754](../../self_host/guards.dew#L754), [L765](../../self_host/guards.dew#L765)) starts at `r = fact_start` (not `7`), scanning only the rows emitted for the current guard condition → linear $O(\text{total guard rows})$.
- **`self_host/scalar_tape.dew:L1186–1532` (`canonicalize_nodes`):** All 7 `value_regions` call sites ([L1325, L1369, L1436, L1461, L1465, L1479, L1507](../../self_host/scalar_tape.dew#L1325-L1507)) are guarded by `if regions.length == 0`, so dominator regions are computed lazily **at most once** per function.
- **`self_host/loop_rewrites.dew:L1668–1746` (`rv_cse_unrolled_loads`):** `tab` is strictly capped at `tab.length < 160` (32 entries, [L1712](../../self_host/loop_rewrites.dew#L1712)) → $O(32 \cdot N_{loop})$.
- **`self_host/native_ssa_opt.dew:L1657–1740` (`native_local_pure_cse`):** `tab` is strictly capped at `tab_len < 240` (48 entries, [L1726](../../self_host/native_ssa_opt.dew#L1726)) and reset on every control/effect boundary → $O(48 \cdot N)$.
- **`self_host/scalar_tape.dew:L3868–4013` (`x86_schedule_late` / `x86_request_late`):** Ring buffer is strictly capped at `LATE_SCHED_RING_CAP` and `LATE_SCHED_MAX_SPAN_ROWS` → bounded $O(N)$.
- **`self_host/native_x86.dew:L14286–14341` (`x86_vgp_call_reaches_val`):** Hard-capped at `q.length > 16` ([L14300](../../self_host/native_x86.dew#L14300)) and `steps > 256` ([L14306](../../self_host/native_x86.dew#L14306)) → $O(1)$ per call check.

---

## 4. Pre-Indexed Replacement Architecture for PR-08

[`self_host/tape_index.dew`](../../self_host/tape_index.dew#L5-L51) already builds a single-pass post-`plan_scalar` `tidx` table with `TIDX_F_PRED_CNT`, `TIDX_F_FIRST_PRED`, `TIDX_F_LAST_PRED`, `TIDX_F_DOM_MAX`, sorted `loops`, sorted `blocks`, `bchunks`, and `lnest` — and explicitly leaves header slots **`10..13` reserved**. PR-08 can eliminate almost all backend $O(N^2)$ scans by populating those reserved slots once per function in $O(N)$ (preserving `OP_DEBUG` invariance):

1. **Slot 10 — Incoming `OP_EDGE` CSR per block (`pred_edge_head[n_blocks]`, `pred_edge_pool[n_edges]`):** Eliminates **X1** (`x86_known_idx_phi`, `x86_known_idx_phi_once`, `x86_known_idx_guard`, `x86_const_step_phi`, `x86_safe_step_phi`, `x86_sub_guard_phi`, `x86_unwrap_passthrough_phi`, `x86_sub_clamp_source`, `x86_strided_loop_max`, `x86_safe_step_phi_with_guard`). Also build a lightweight pre-`plan_scalar` incoming-edge CSR (or memoized `known_idx_max`) for **O2** (`native_elide_redundant_masks`).
2. **Slot 11 — Call/Effect/Shrink Prefix Sums (`call_prefix[n_rows]`):** Eliminates **B3** (three redundant `OP_CALL` loop scans in `bw_phase1_forward`), **V1** (`x86_vec_can_defer_vzeroupper`), and **X3** (`x86_handle_never_shrunk_after` / `x86_last_len_invalidation_for`).
3. **Slot 12 — Loop-Membership & Inner-Loop Bitset (`loop_id[n_rows]`, `loop_has_inner[L]`):** Eliminates **X4(d)**, **X9(a)**, and enables $O(1)$ enclosing-loop widening in **C1** (`mvn_dom_event_safe`), **B3** (`bw_extend_interval_loops`), and **X6** (`x86_plan_loop_base_licm`).
4. **Already-present `TIDX_F_PRED_CNT` / `tidx_single_pred_block` / `TIDX_BCHUNKS_OFF`:** Wire directly into **X2** (`x86_single_pred_block`, `x86_branch_proves_ge_u32`) and **B2** (`x86_hoist_blsr_inv_adds`).
5. **Heap / Sorted-Interval Coloring + 64-bit Bitset Liveness:** Replace linear linked-list scans in **S1** (`sl_assign_fixed_homes`), **X4(a–b)** (`x86_assign_volatile_gp_homes` Phases 1 & 2), **X5** (`x86_prioritize_gp_homes`), and **X9(b)** (`x86_assign_cold_call_gp_homes`) with $O(H \log H)$ / $O(N_{spilled} \log N)$ structures, and batch **S2** (`sl_build_segments`) into 64-item bitset words.
6. **Single-Pass Backward Alignment Relaxation & Indexed Fixup Finalization:** Replace `while bw_pass < 3` full-function re-emission (**B1**) with single-pass emission + alignment-pad relaxation, and index kind-2 fixups + merge-sort in `bw_phase3_finalize` (**B4**).
7. **Demand-Driven Stdlib Generic Instantiation:** Eliminate the 26.8 ms dead `stdlib/sort.dew` `analyze` overhead (**M1**).

---

## 5. Complexity Budgets & PR-08 Acceptance Targets

Every optimization in PR-08 must satisfy **all** of the following budgets (verified via 5-trial medians on the same class of x86-64 hardware):

| Metric / Suite | `f2e356c1` Baseline | PR-08 Target | Notes |
| --- | ---: | ---: | --- |
| **`01_float_sci`** (parallel compiler / cold end-to-end) | 9.66 ms / 35.0 ms | **< 10 ms compile / < 35 ms cold end-to-end** (`< 14 ms` single-threaded detail) | Already meets `< 35 ms` end-to-end; preserve and trim `bw_phase2_backward` via **B1**. |
| **`04_sorting_search`** (parallel compiler / detail 1-th) | 45.52 ms / 91.45 ms | **< 25 ms parallel / < 45 ms detail** | Requires **M1** (lazy/reachable stdlib sort generics) + **S1/S2/X4/X5/B1**. |
| **`05_graphs`** (parallel compiler / detail 1-th) | 40.82 ms / 66.26 ms | **< 20 ms parallel / < 35 ms detail** | Drops ~26 ms from **M1** alone plus emitter wins. |
| **`11_geometry_spatial`** (parallel compiler / detail 1-th) | 43.54 ms / 73.86 ms | **< 22 ms parallel / < 40 ms detail** | Same `stdlib/sort.dew` `analyze` + `emit` profile. |
| **`self_host`** (parallel total / detail 1-th emit) | 571.48 ms / 1,779.47 ms | **< 350 ms parallel / < 900 ms detail emit** | Driven by **X1–X9**, **B1–B4**, **S1–S2**, **C1**, **O1–O2**. |
| **Per-row scaling slope** (`x86_emit_backward_function` 82.8K rows vs. 2.5K-row fn) | 2.09 µs/row vs. 0.69 µs/row (**3.0×**) | **≤ 1.3×** (near-linear $O(N \log N)$ ceiling) | Proves elimination of quadratic blowup on large functions. |
| **Per-pass asymptotic complexity** | $O(A \cdot N^3)$, $O(N_{spilled}^2)$, $O(H^2)$, $O(R \cdot H)$, $O(N^2)$ | **Strict $O(N \log N)$ ceiling** across all mid-end, liveness, hoist, regalloc, and emission passes | No unindexed `while scan < tape.length` inside per-row/per-loop/per-action loops. |
| **Runtime benchmark regression (`benchmarks/RESULTS.md` 99 cases)** | 0.8146× vs. Clang C | **0.0% runtime regression** (within measurement noise) | Byte-identical codegen where algorithmic-only; re-benchmark if alignment relaxation (**B1**) changes NOP placement. |
| **Fixed-point & `OP_DEBUG` invariants** | Passing | **Byte-identical `just check-self-host-native-rebuild`** & byte-identical `.text` for `--opt=release` vs. `--opt=release --debug-info=full` | Hard CI gate. |

---

## 6. After PR-08

### 6.1 Summary of Algorithmic Fixes Implemented

The high-impact verified superlinear sites cataloged in Section 3 have been replaced with indexed $O(N)$ / $O(N \log N)$ algorithms while preserving retained-tape packing, backend isolation, IR schema constants, and `OP_DEBUG` `.text` byte-identity:

- **`M1` (`self_host/module.dew`, `self_host/guards.dew`, `self_host/scalar_wasm.dew`, `self_host/tasks.dew`):** Two-phase `evaluate_all_functions` when unused `pub fn` pruning is active — evaluates the reachable call graph from executable roots first, then type-checks unreachable non-generic declarations with `INFO_DEFER_DEAD_GEN_BIT` set so dead generic specializations referenced only from unreachable code (such as unused element widths in `stdlib/sort.dew`) are not instantiated or lowered. Diagnostics remain preserved on all reachable code and all unreachable non-generic declarations (dead generic bodies are only checked when instantiated from reachable code).
- **`tidx` Slots 10–13 + Interval/Loop Indexing (`self_host/tape_index.dew`):** Populated header slots 10–13 in a single $O(N)$ pass (`TIDX_EDGE_HEAD_OFF`, `TIDX_EDGE_POOL_OFF`, `TIDX_CALL_PREFIX_OFF`, `TIDX_LOOP_META_OFF` storing `[n_loops packed (parent<<1)|has_inner]` followed by `[n_rows+1 encl_loop]`), plus a 3-level hierarchical bitset (`tidx_ivset_*`), $O(D)$ `tidx_widen_interval_end`, $O(K \log K)$ `tidx_sort_u64` / `tidx_sort_unique_u32` / `tidx_sort_merge_spans`, and $O(K \log K)$ sweep-line `tidx_peak_concurrency`.
- **`X1–X3` (`self_host/native_x86.dew`), `O2` (`self_host/native_ssa_opt.dew`), `B2` (`self_host/x86_backward.dew`), `V1` (`self_host/native_vec_loops.dew`):** Replaced per-row full-tape scans in `x86_known_idx_phi*`, `x86_known_idx_guard`, `x86_const_step_phi`, `x86_safe_step_phi*`, `x86_sub_guard_phi`, `x86_unwrap_passthrough_phi`, `x86_sub_clamp_source`, `x86_strided_loop_max`, `x86_branch_proves_ge_u32`, `x86_single_pred_block`, `x86_handle_never_shrunk_after`, `x86_last_len_invalidation_for`, `native_elide_redundant_masks`, and `x86_hoist_blsr_inv_adds` (dominance check via `tidx_region_dominated`; bounded per-spine use scan retained) with $O(\text{deg})$ edge lists, $O(1)$ call-prefix / compact `shrink_ops` binary searches (conservatively including indirect `OP_CALL`s), and $O(1)$ enclosing-loop checks; replaced the quadratic fixed-point rescan in `x86_vec_can_defer_vzeroupper` (`V1`) with a single-pass shrinking-window $O(N)$ scan (`scan_hi = min_t`).
- **`S1–S2` (`self_host/seg_liveness.dew`) & `X4–X9` (`self_host/native_x86.dew`):** Replaced linear active-set scans in `sl_assign_fixed_homes` with per-kind min-heaps plus a split `free0` / `free0_cold` heap that preserves exact `avoid_bridge` call-crossing semantics in $O(R \log H)$ for arbitrary home counts (`S1`); batched `sl_build_segments` dataflow into 64-item bitsets with $O(1)$/binary-searched predecessor kills (`S2`); eliminated quadratic overlap/clobber/loop/constant scans in `x86_assign_volatile_gp_homes` (`X4`), `x86_prioritize_gp_homes` (`X5`), `x86_plan_loop_base_licm` (`X6`), `x86_assign_xmm_loop_homes` (`X7`), `x86_collect_fp_consts` (`X8`), `x86_assign_cold_call_gp_homes` (`X9`), and `x86_collect_fast_push_loops`.
- **`B1`, `B3`, `B4` (`self_host/x86_backward.dew`):** Eliminated `while bw_pass < 3` full-function re-emission in favor of single-pass backward emission plus Phase 3 alignment NOP splicing (`bw_prepend_ins_spliced`, `bw_patch_rel8`, $O(\log M)$ `bw_pad_shift`, per-`raw_fwd` alignment deduplication, `B1`); replaced `bw_extend_interval_loops` with $O(D)$ `tidx_widen_interval_end` and loop-body `OP_CALL` scans with `tidx_has_call_in_range` (`B3`; small `bot_loops` lookups remain bounded by rotated loop count); indexed kind-2 jump fixups (`k2_head`/`k2_pool`) and replaced insertion sort with $O(F \log F)$ bottom-up merge sort in `bw_phase3_finalize` (`B4`).
- **`C1` (`self_host/scalar_tape.dew`), `O1` (`self_host/native_ssa_opt.dew`), `G1` (`self_host/guards.dew`), `L1` (`self_host/loop_rewrites.dew`), `V2–V3` (`self_host/native_vec_loops.dew`):** Added lazy on-demand `mvn_build_dom_index` (gated at `dom_queries >= 8`, with enclosing-loop table, hard/unknown prefix sums, and sorted per-owner CSR + binary search) plus an $O(1)$-bounded small-function fast path (`C1`); added `sole_use` $O(1)$ lookup and up-to-4 disjoint-loop batching in `native_loop_licm_ivsr_once` plus tighter `native_reassoc_int_adds` pre-gating (`O1`); replaced `guard_row_used_outside` scans with a single-pass `use_cnt` table pinning the tail result row (`G1`); bounded join-phi scanning (`L1`); added a single-pass header/body opcode bitmask gate before the 28-recognizer `x86_try_avx2_int_loops` cascade (`V2`) and $O(1)$ sole-use `tape[r + 4]` lookup for `OP_F64_REINTERPRET_I64` (`V3`).

### 6.2 Measured Before vs. After (Back-to-Back A/B on Top of PR #125 `tape_normalize.dew`)

Measured back-to-back on the same host (5 trials after 1 warmup, median reported, `build/dewdrop-dew -Dtarget=x86_64 -Dos=linux`, `/usr/bin/time -f %M` for peak RSS) comparing `origin/master` (with PR #125 `tape_normalize.dew` merged) vs. `HEAD` (PR #125 + PR-08):

| Target | Mode | `origin/master` (PR #125) | After PR-08 | Delta | Analyze (Before → After) | Emit (Before → After) | Peak RSS (Before → After) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_float_sci` | parallel (`--time-passes`) | 10.97 ms | **11.25 ms** | +2.6% | 7.34 → 7.42 ms | 2.28 → 2.45 ms | 5,468 → 5,968 KiB |
| `01_float_sci` | detail (1-thread) | 19.30 ms | **18.78 ms** | **-2.7%** | 7.04 → 7.08 ms | 10.95 → 10.14 ms | 4,880 → 5,080 KiB |
| `04_sorting_search` | parallel (`--time-passes`) | 57.35 ms | **36.85 ms** | **-35.7%** | 43.57 → 22.75 ms | 10.79 → 11.61 ms | 7,344 → 7,512 KiB |
| `04_sorting_search` | detail (1-thread) | 96.89 ms | **70.64 ms** | **-27.1%** | 43.28 → 21.80 ms | 50.64 → 46.16 ms | 5,516 → 5,452 KiB |
| `05_graphs` | parallel (`--time-passes`) | 51.14 ms | **24.62 ms** | **-51.9%** | 42.47 → 15.11 ms | 5.94 → 6.54 ms | 7,280 → 7,268 KiB |
| `05_graphs` | detail (1-thread) | 73.03 ms | **42.44 ms** | **-41.9%** | 42.78 → 14.44 ms | 27.43 → 25.19 ms | 5,516 → 5,244 KiB |
| `06_stdlib_collections` | parallel (`--time-passes`) | 10.20 ms | **10.47 ms** | +2.7% | 6.76 → 7.19 ms | 2.10 → 1.71 ms | 5,252 → 5,852 KiB |
| `06_stdlib_collections` | detail (1-thread) | 13.95 ms | **14.18 ms** | +1.6% | 6.50 → 7.01 ms | 5.74 → 5.38 ms | 4,880 → 4,888 KiB |
| `11_geometry_spatial` | parallel (`--time-passes`) | 53.98 ms | **26.46 ms** | **-51.0%** | 43.65 → 16.09 ms | 6.94 → 7.09 ms | 7,332 → 7,440 KiB |
| `11_geometry_spatial` | detail (1-thread) | 78.89 ms | **48.72 ms** | **-38.2%** | 43.04 → 15.54 ms | 32.17 → 29.41 ms | 5,520 → 5,336 KiB |
| `self_host` (2,410 fns) | parallel (`--time-passes`) | 812.27 ms | **688.76 ms** | **-15.2%** | 379.42 → 398.45 ms | 326.92 → 293.43 ms | 25,024 → 25,336 KiB |
| `self_host` (2,410 fns) | detail (1-thread, quiet interleaved) | 1,959.96 ms | **1,785.23 ms** | **-8.9%** | 440.73 → 451.57 ms | 1,501.20 → 1,316.26 ms | 14,960 → 15,880 KiB |

*(Combined with PR #125 vs. pre-campaign baseline `1f944c4e` on the same host: `self_host` 1-thread detail dropped from **2,704.13 ms → 1,785.23 ms (-34.0%)**, detail emit dropped from **2,138.61 ms → 1,316.26 ms (-38.5%)**, and detail peak RSS dropped from **19,968 → 15,880 KiB (-20.5%)**.)*

### 6.3 `self_host` Subpass & Large-Function Scaling Drops (on Top of PR #125)

| Subpass (`self_host`, 1-thread detail) | `origin/master` (PR #125) | After PR-08 | Delta |
| --- | ---: | ---: | ---: |
| `encode_native.bw_phase2_backward` | 267.20 ms | **125.69 ms** | **-53.0%** |
| `encode_native.plan_slot_hoists` | 270.28 ms | **144.63 ms** | **-46.5%** |
| `encode_native.bw_phase3_finalize` | 43.42 ms | **26.04 ms** | **-40.0%** |
| `encode_native.pre_plan` | 221.39 ms | **147.24 ms** | **-33.5%** |
| `encode_native.bw_phase1_forward` | 213.96 ms | **160.45 ms** | **-25.0%** |
| `encode_native.assign_cold_call_gp_homes` | 33.83 ms | **26.16 ms** | **-22.7%** |
| `encode_native.assign_volatile_gp_homes` | 153.68 ms | **121.04 ms** | **-21.2%** |
| `plan_scalar.assign_fixed_homes` | 170.66 ms | **137.00 ms** | **-19.7%** |
| `encode_native.prioritize_gp_homes` | 76.90 ms | **63.14 ms** | **-17.9%** |
| `plan_scalar.cse_dominating_loads` | 67.71 ms | **61.27 ms** | **-9.5%** |
| `encode_native.tape_index` (slots 10–13) | 16.57 ms | **26.77 ms** | +10.2 ms (amortized) |

| Largest `self_host` Function | Rows (post-PR #125) | `origin/master` (PR #125) | After PR-08 | Delta |
| --- | ---: | ---: | ---: | ---: |
| `x86_emit_backward_function` | 42,854 | 166.25 ms (3.88 µs/row) | **82.59 ms** (1.93 µs/row) | **-50.3%** |
| `x86_assign_volatile_gp_homes` | 15,422 | 82.32 ms (5.34 µs/row) | **41.15 ms** (2.67 µs/row) | **-50.0%** |
| `x86_elide_proven_bounds` | 12,947 | 34.64 ms (2.68 µs/row) | **17.45 ms** (1.35 µs/row) | **-49.6%** |
| `encode_native` | 28,264 | 80.63 ms (2.85 µs/row) | **52.38 ms** (1.85 µs/row) | **-35.0%** |
| `x86_prioritize_gp_homes` | 8,978 | 19.79 ms (2.20 µs/row) | **12.77 ms** (1.42 µs/row) | **-35.5%** |
| `x86_assign_cold_call_gp_homes` | 6,492 | 20.18 ms (3.11 µs/row) | **13.67 ms** (2.11 µs/row) | **-32.3%** |
| `native_loop_licm_ivsr_once` | 5,764 | 17.53 ms (3.04 µs/row) | **9.96 ms** (1.73 µs/row) | **-43.2%** |

**Reconciliation vs. §5 Stretch Targets:**
- **Eliminated quadratic blowup:** All 10 targeted backend subpasses dropped **10–53%** on top of PR #125, and the largest functions in `self_host` dropped **32–50%** (`x86_emit_backward_function`: **190.65 ms → 82.59 ms**, **-56.7%** combined with PR #125; `x86_elide_proven_bounds`: **39.28 ms → 17.45 ms**, **-55.6%**).
- **Remaining gap vs. §5 wall-clock targets:** The stretch wall-clock targets in §5 (`self_host` `< 350 ms` parallel / `< 900 ms` detail emit; `04_sorting_search` `< 25 / < 45 ms`; `05_graphs` `< 20 / < 35 ms`; `11_geometry_spatial` `< 22 / < 40 ms`; `01_float_sci` `< 10 ms`) are not fully met on this shared host because: (1) PR #125 added a linear post-frontend `tape_normalize` pass in `analyze` (+70–90 ms on `self_host`, +6–8 ms on benchmark suites) that pays back heavily in `emit` and RSS; (2) `04_sorting_search` genuinely calls both `sort_u64` and `sort_u32` (2 of 5 `stdlib/sort.dew` generic widths), while `05_graphs` and `11_geometry_spatial` each call 1 width and shed 4 unused widths (`analyze` down **63–65%**); and (3) remaining `self_host` 1-thread emit time (`1,316 ms` across 2,410 functions) is now linear per-row constant factor across ~20 distinct linear optimization/emission passes rather than superlinear scaling. Further wall-clock reduction belongs to linear pass-fusion and `stdlib/sort.dew` factoring rather than quadratic elimination.

### 6.4 Runtime Neutrality & Invariant Verification

- **`.text` parity across all 12 benchmark suites (`01_float_sci`..`12_math_sim`):** 4 suites (`01_float_sci`, `02_int_crypto`, `09_dp_search`, `10_text_encoding`) have **0-byte** `.text` delta vs. pre-PR-08; 7 suites (`04`, `05`, `06`, `07`, `08`, `11`, `12`) are within **32–128 bytes** (32-byte loop-alignment padding); `03_parsing_codecs` (`dw_b64_dec_opt_body`) gained 57 AVX2 YMM instructions from `x86_try_vec_u64_b64_dec4_lut` and passes all 10 checksums.
- **Runtime benchmark verification:** All 51 cases across `01_float_sci`, `03_parsing_codecs`, `04_sorting_search`, `05_graphs`, `06_stdlib_collections`, and `11_geometry_spatial` pass checksum verification with neutral-to-faster runtimes (`nbody [opt]` 1.090 ms, `sort_u64 [opt]` 371.50 µs, `dijkstra [opt]` 355.36 µs, `hashmap_u64 [opt]` 1.090 ms, `kdtree_nn [opt]` 1.442 ms, `base64 [opt]` 132.46 µs).
- **`OP_DEBUG` invariance:** `build/dewdrop-dew -Dtarget=x86_64 -Dos=linux --opt=release` with `--debug-info=none` vs. `--debug-info=full` emits **byte-identical `.text`** across all functions of `self_host` (**4,748,279 vs. 4,748,279 bytes** on top of PR #125).
- **Complexity budgets enforced going forward:**
  - Any new pass over `tape` must remain **$O(N \log N)$ worst-case** (no unindexed `while scan < tape.length` inside per-row/per-loop/per-action loops); consume `tidx` slots 10–13 (`tidx_edge_first`, `tidx_has_call_in_range`, `tidx_loop_has_inner`, `tidx_widen_interval_end`, `tidx_ivset_*`) instead of rescanning.
  - Any per-function auxiliary index that allocates $O(N)$ words must be gated lazily or behind size/query thresholds so small functions pay zero setup overhead.
  - Any range check over `OP_*` constants must use exact named opcodes from `self_host/ir_opcodes.dew` and verify `--opt=release --debug-info=none` vs. `--opt=release --debug-info=full` `.text` byte-identity.
