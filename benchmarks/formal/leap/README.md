# Leap & `leap-kernel` Lean 4 Verification Benchmarks

[Leap](https://github.com/zksecurity/leap) is an experimental, fast Lean 4 toolchain written in Rust consisting of two independently benchmarked verification components:

1. **`leap` (`Leap (Lean 4)`):** Full Rust Lean 4 parser, elaborator, tactic/metaprogramming runtime, and kernel (`leap` / `front/bin/lean <file.lean>`). Published releases support Linux `x86_64` (AVX2) and Linux `aarch64`.
2. **`leap_kernel` (`Leap Kernel (Lean 4)`):** Standalone safe-Rust (`unsafe_code = "forbid"`) Lean 4 kernel export checker with a machine-checked soundness and consistency proof (`leap-kernel < <file.ndjson>`). Builds natively from source via Cargo on **Linux x86-64**, **macOS Apple Silicon ARM64**, and **Linux RISC-V 64**.

## Imported Leap Benchmarks (`19`–`27`)

All 9 standalone verification/kernel benchmarks from `zksecurity/leap` are included verbatim in [`../lean/`](../lean/) (with verified Dew equivalents in [`../dew/`](../dew/) for the 4 arithmetic/algorithmic cases):

| # | Case | Source in `zksecurity/leap` | Property |
| --- | --- | --- | --- |
| 19 | `19_leap_borrow` | `kernel/tests/slices/Borrow.lean` | 4-limb 256-bit subtraction carry/borrow equivalence (`borrow_eq_one_iff`) |
| 20 | `20_leap_enumeration` | `kernel/tests/slices/Enumeration.lean` | 128-element bounded digit enumeration (`resolve_max_zero`) |
| 21 | `21_leap_trace` | `kernel/tests/slices/Trace.lean` | KoalaBear prime-field repeated squaring trace certificate (`trace_chain`, 258 steps) |
| 22 | `22_leap_probe` | `kernel/tests/slices/Probe.lean` | Conversion probe-after-miss & repeated-head avoidance (`probeAfterMiss`, `probeRepeatedHead`) |
| 23 | `23_leap_tail` | `kernel/tests/slices/Tail.lean` | 2100-deep `passNat` call-chain tail conversion (`tailEq`) |
| 24 | `24_leap_probe_depth` | `kernel/tests/fixtures/sources/ProbeDepth.lean` | Predecessor-chain conversion depth control (`depthControl`, `depthControlSwapped`) |
| 25 | `25_leap_same_head` | `bench/leap-build/regressions/SameHead.lean` | Exponential `2^13` binary-tree same-head conversion (`checkTree`) |
| 26 | `26_leap_same_head_body` | `bench/leap-build/regressions/SameHeadBody.lean` | Structure-projected `2^13` binary-tree same-head conversion (`SameHeadBody.checkBody`) |
| 27 | `27_leap_same_head_stuck` | `bench/leap-build/regressions/SameHeadStuck.lean` | Stuck-recursor `2^13` binary-tree same-head conversion (`checkTree`) |

## Cold Invocation & Export Sharing

- **`leap`:** `run_formal_benchmarks.py` runs each invocation with a fresh temporary `HOME` whose `.cache/leap/toolchains` links to the installed Leap toolchain, preventing per-file `.oleap`/index cache reuse across iterations.
- **`leap_kernel`:** Shares the cached `leanexport` `.ndjson` files under `build/benchmarks/formal/bee_lean/` with `bee-lean` and `doppio`, feeding each export via stdin (`rc == 0` accept, `rc == 1` reject).

## Installing

```sh
# Full Leap toolchain (Linux x86-64 AVX2 / aarch64)
HOME="$PWD/build/formal-tools/leap-home" LEAP_HOME="$PWD/build/formal-tools/leap" \
  sh -c "$(curl -fsSL https://raw.githubusercontent.com/zksecurity/leap/main/install.sh)"

# Standalone leap-kernel (Linux x86-64, macOS ARM64, Linux RISC-V 64)
git clone --depth 1 https://github.com/zksecurity/leap.git build/leap-src
cargo build --release --manifest-path build/leap-src/kernel/Cargo.toml
mkdir -p build/formal-tools/leap-kernel
cp build/leap-src/kernel/target/release/leap-kernel build/formal-tools/leap-kernel/leap-kernel
```
