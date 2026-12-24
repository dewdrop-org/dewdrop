# `bee-lean` Kernel Export Benchmarks

[`bee-lean`](https://github.com/ma4ypic4y/bee-lean) is a standalone Lean 4 kernel export checker written in Rust with hand-tuned x86-64 (AVX2/BMI2/ADX) assembly loops. It independently re-checks `.ndjson` proof exports produced by Lean 4's `leanexport` (format 3.1.0 / 3.2.0) with no shared code with Lean's kernel.

## Export Generation

To avoid committing ~30 MB of generated NDJSON exports to git, `benchmarks/formal/run_formal_benchmarks.py` automatically generates and caches all 10 `.ndjson` files under `build/benchmarks/formal/bee_lean/`:

- **Cases `01`–`09` (positive):** Compiled from [`../lean/`](../lean/) with `lean -o` and exported via `leanexport <Module> -- <decl...>` so only the benchmark theorems/definitions and their transitive `Init` dependencies are checked.
- **Case `10_neg_bad_postcondition` (negative):** Because Lean's `omega` tactic fails before producing an `.olean` for the false bound `a + b ≤ 50`, the harness elaborates the provable `a + b ≤ 200` theorem (`a ≤ 100`, `b ≤ 100`) and mutates only the claimed conclusion bound in the exported theorem type from `200` to `50`. `bee-lean` must type-check the proof term against `a + b ≤ 50` and reject it with exit code `1` (`reject: a term does not have the type that is wanted`).

Use `--refresh-exports` to force regenerating cached `.ndjson` files.

## Installing `bee-lean`

```sh
git clone https://github.com/ma4ypic4y/bee-lean.git ~/.local/bee-lean
cd ~/.local/bee-lean
./build.sh
ln -sf ~/.local/bee-lean/target/bee-lean ~/.local/bin/bee-lean
```

`run_formal_benchmarks.py` auto-detects `BEE_LEAN`, `bee-lean` on `PATH`, `~/.local/bin/bee-lean`, `~/.local/bee-lean/target/bee-lean`, or `build/formal-tools/bee-lean/**/bee-lean`.
