# Doppio Verified Lean 4 Kernel Export Checker Benchmarks

[Doppio](https://leanprover.github.io/doppio/) is a formally verified x86-64 machine-code Lean 4 kernel export checker (from the Lean / AWS Automated Reasoning Lean Kernel Arena). It independently re-checks `.ndjson` proof exports produced by Lean 4's `leanexport` with zero shared code with Lean's C++ kernel.

## Export Sharing

`benchmarks/formal/run_formal_benchmarks.py` shares the same cached `leanexport` `.ndjson` files under `build/benchmarks/formal/bee_lean/` between `bee-lean` and `doppio`:

- **Positive cases:** Compiled from [`../lean/`](../lean/) with `lean -o` and exported via `leanexport <Module> -- <decl...>`. Doppio must print `verdict 0` and exit with code `0`.
- **Negative cases:** The harness elaborates the nearest valid theorem and mutates only the claimed conclusion in the exported theorem type to the false claim. Doppio must reject the forged proof term with a non-zero verdict (`verdict 1` / `verdict 2`, non-zero exit code).

## Installing `doppio`

Download the verified Linux x86-64 release binary (or set `DOPPIO=/path/to/doppio`):

```sh
mkdir -p build/formal-tools/doppio
curl -fsSL https://github.com/leanprover/doppio/raw/release-20261224/checker/bin/doppio \
  -o build/formal-tools/doppio/doppio
chmod +x build/formal-tools/doppio/doppio
echo "ad803a392c206e5ace44983dac0fac5e2b6b59371b280e47b41e69c58fa17bfa  build/formal-tools/doppio/doppio" | sha256sum -c -
```

`run_formal_benchmarks.py` auto-detects `DOPPIO`, `doppio` on `PATH`, `~/.local/bin/doppio`, or `build/formal-tools/doppio/**/doppio`.
