# Rocq Prover Formal Verification Benchmarks

18 exact-equivalent formal verification benchmarks for the [Rocq Prover](https://rocq-prover.org/) (formerly Coq), written purely against Rocq's built-in `Corelib` (`Init`, `Wf`, `PrimInt63`) with zero external libraries or `rocq-stdlib` dependency.

## Verification Model

- **Invocation:** `rocq compile -q -noglob -o <tmp/out.vo> <file.v>` (cold CLI process invocation per benchmark; `.vo` and `.aux` artifacts are written to an ephemeral temporary directory).
- **Positive cases (`01`–`09`, `11`–`16`):** Axiom-free, kernel-checked `Qed.` proofs (well-founded `Fix lt_wf` recursion for loops/termination, constructive arithmetic & bitvector proofs for contracts/algebra/XOR-swap, and `vm_compute` bytecode-VM kernel reflection for exhaustive 256/4096-state BMC and concrete specification checks). Must exit with code `0`.
- **Negative cases (`10_neg_bad_postcondition`, `17_neg_overflow_midpoint`, `18_neg_oob_index`):** Well-typed theorem statements expressing the broken contracts. Verification must fail with non-zero exit code and a proof-failure diagnostic (`Error:`).

## Installing Rocq

On Arch Linux:

```sh
sudo pacman -S rocq
```

Or via `opam` / your system package manager (`rocq` / `coqc`). `run_formal_benchmarks.py` auto-detects `ROCQ`, `rocq` on `PATH`, or `build/formal-tools/rocq/**/bin/rocq`.
