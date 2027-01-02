# Upstream Lean 4 Differential & Adversarial Soundness Fixtures

This directory holds a self-contained curated suite (zero external imports beyond
Lean 4's core prelude) used by `scripts/check_lean_diff.py` (`just check-lean-diff`)
to compare Dewdrop's `dew lean --prove-strict` against upstream Lean 4.

## Layout

- `run/`: Valid upstream Lean 4 files that both upstream `lean` and Dewdrop accept
  (`PASS_AGREE`). Files annotated with `-- diff-exec: true` (or containing a top-level
  `IO` `def main`) are also differential-tested under `--exec` (`lean --run` vs compiling
  via `dew lean -o` and executing the resulting binary). Optional `-- diff-exec-rc: <int>`
  specifies the expected guest exit code (used in `--mode dew-only --exec`, default `0`,
  and cross-checked in `diff` mode when present).
- `fail/`: Adversarial soundness and negative proof fixtures that Dewdrop must reject
  fail-closed (`REJECT_AGREE`). Accepting any of these with exit code `0` is flagged
  as `P0_SOUNDNESS_ACCEPT`. Files marked `-- diff-expect: reject-strict` test strict
  prover policies (`sorry`, custom `axiom`) that upstream Lean accepts or warns on
  by default but `--prove-strict` forbids.
- `compat/`: Valid upstream Lean 4 files that Dewdrop currently rejects fail-closed
  (`COMPAT_GAP`). These form a tracked compatibility scoreboard grouped by diagnostic
  layer (`lean(cic)`, `lean(tactic)`, `lean(expr)`, `prover(undecided)`). They do not
  fail `check_lean_diff.py` unless `--strict-compat` is passed, and automatically
  promote to `PASS_AGREE` as future PRs close each gap.

## Usage

```bash
# Run curated differential suite (auto-detects `lean` on PATH or $LEAN):
just check-lean-diff

# Point at an explicit Lean 4 binary, enable --exec, and write JSON scoreboard:
just check-lean-diff --lean /path/to/lean --exec --json build/lean_diff.json

# Run against an external upstream Lean 4 test corpus (e.g. tests/lean/run/):
python3 scripts/check_lean_diff.py --corpus-dir /path/to/lean4/tests/lean/run --jobs 8

# Run curated manifest checks without upstream `lean` installed:
just check-lean-diff --mode dew-only
```
