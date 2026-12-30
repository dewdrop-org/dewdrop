# Leaner (`Leaner (Lean 4)`) Verification Benchmarks

[Leaner](https://github.com/Uncharted-Intelligence/leaner) is a modified distribution of Lean 4 (`v4.35.0`, Leaner `0.7.0`) by Uncharted Intelligence adding compiler, runtime, and kernel fast paths (binder reuse, closure reduction, universe substitution caching, PGO) plus a resident `leaner check` batch server for amortizing shared imports like Mathlib.

Published releases support **Linux x86-64**, **Linux ARM64**, and **macOS Apple Silicon (ARM64)**.

## Invocation in This Suite

To keep cold single-file comparisons apples-to-apples with stock `lean`, `leap` (`front/bin/lean`), and `slean` (avoiding the extra bash launcher and resident worker-pool spawn overhead of `leaner check` on a single cold file), `benchmarks/formal/run_formal_benchmarks.py` invokes Leaner's patched `current/bin/lean <file.lean>` binary directly on every `.lean` case in [`../lean/`](../lean/).

## Imported Non-Duplicate Leaner Benchmarks (`28`–`34`)

7 standalone, non-Mathlib proof and kernel benchmarks from `Uncharted-Intelligence/leaner` (excluding trivial arithmetic duplicates already covered by `01`–`27`) are included in [`../lean/`](../lean/), with verified Dew equivalents in [`../dew/`](../dew/) for the two arithmetic/modular cases (`29`, `30`):

| # | Case | Source in `Uncharted-Intelligence/leaner` | Property |
| --- | --- | --- | --- |
| 28 | `28_leaner_list_reverse` | `examples/first-steps/lists.lean` & `tests/corpus.jsonl` (`simp`) | List length evaluation & `List.reverse` involution (`xs.reverse.reverse = xs`) |
| 29 | `29_leaner_nat_parity` | `profiles/training-tactics.jsonl` (`m13`) | Inductive parity of consecutive naturals (`n * (n + 1) % 2 = 0`) |
| 30 | `30_leaner_mod_linear` | `profiles/training-tactics.jsonl` (`m5`, `m6`) | Modular congruence (`n % 4 = 3 => n % 2 = 1`) & linear system (`a + b = 10, a - b = 2 => a = 6`) |
| 31 | `31_leaner_aux_chain` | `tests/proof-terms-aux.jsonl` (`aux32`) | 32-deep `as_aux_lemma` auxiliary declaration & proof-term replay chain |
| 32 | `32_leaner_classical_em` | `tests/corpus.jsonl` (`classical`) | Classical excluded middle (`∀ p : Prop, p ∨ ¬p := Classical.em p`) & `Classical.choice` tracking |
| 33 | `33_leaner_wide_inductive` | `compiler/tests/elab/kernel_wide_parameters.lean` | 16-parameter & dependent recursive inductive constructors (`Wide`, `DependentWide`) |
| 34 | `34_leaner_reduction_rules` | `compiler/tests/elab/kernelReductionRules.lean` | 8-ary polymorphic, dependent `Fin`, pair-projection, and opaque kernel reduction rules |

## Installing Leaner

```sh
# Install the default v4.35.0 toolchain locally under build/formal-tools/leaner
LEANER_HOME="$PWD/build/formal-tools/leaner" LEANER_TOOLCHAIN=v4.35.0 \
  sh -c "$(curl -fsSL https://raw.githubusercontent.com/Uncharted-Intelligence/leaner/main/install.sh)"
```
