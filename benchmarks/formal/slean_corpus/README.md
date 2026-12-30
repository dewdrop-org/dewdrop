# Large-Scale Lean 4 Corpus Benchmarks (`slean` vs Lean 4 + Dewdrop Diagnostics)

Reproducible benchmark harness measuring the large-scale Lean 4 projects highlighted by [slean 1.29.0](https://github.com/vjeux/slean) on identical hardware, plus systematic compatibility diagnostics for Dewdrop's native zero-AST Lean 4 frontend (`dew lean` / `dew lake`):

1. **Fermat's Last Theorem** — [`ImperialCollegeLondon/FLT`](https://github.com/ImperialCollegeLondon/FLT) (pinned v4.36.0 commit `c507a322`, 261 modules, Mathlib `fc4f59e5` cache).
2. **OpenSSL Verification** — [`AxiomMath/lean-openssl`](https://github.com/AxiomMath/lean-openssl) (pinned v4.35.0 commit `a539d749`, 226+ modules, pure Lean 4 core + `lean4-base64`, zero Mathlib).
3. **Lean 4 Benchmark Suite** — [`vjeux/lean-bench`](https://github.com/vjeux/lean-bench) (Lean v4.36.0, core + compiled + tactic + kernel benchmarks).

## Running

```sh
just bench-slean-corpus
# or filter specific targets:
python3 benchmarks/formal/slean_corpus/run_slean_corpus.py --target flt --target openssl --target lean-bench --diagnose-dew
```

See [`RESULTS.md`](RESULTS.md) for measured timings, peak RSS, and the layer-by-layer `dew lean` / `dew lake` diagnostic report.
