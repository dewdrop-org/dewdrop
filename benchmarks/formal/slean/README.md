# `slean` Formal Verification Benchmarks

[`slean`](https://github.com/vjeux/slean) is a pure-Rust, drop-in replacement for the Lean 4 toolchain (`lean`, `lake`, `leanc`, `leanchecker`, `leanexport`, `leanir`, and `repl`).

## How Benchmarks Run

Because `slean` is a drop-in replacement for `lean`, `benchmarks/formal/run_formal_benchmarks.py` runs `slean` directly on the exact same 10 Lean 4 source files under [`benchmarks/formal/lean/`](../lean/) with zero modifications:

- **Cases `01`–`09` (positive):** `slean <file.lean>` must elaborate and type-check cleanly with exit code `0`.
- **Case `10_neg_bad_postcondition` (negative):** `slean <file.lean>` must fail with a non-zero exit code and an `omega` / proof error diagnostic.
- **First-run stdlib pack:** On the very first invocation after installation, `slean` builds its local `lib/lean/core.slean` cache once per install; the harness's warmup pass (`--warmup 1`) ensures steady-state cold process invocations are measured.

## Installing `slean`

Using a pre-built release archive (Linux `x86_64` PGO build):

```sh
gh release download v4.37.0-slean.1.12.0 -R vjeux/slean \
    -p "slean-4.37.0-slean.1.12.0-linux.tar.zst" -p "SHA256SUMS"
grep "slean-4.37.0-slean.1.12.0-linux.tar.zst" SHA256SUMS | sha256sum -c -
mkdir -p ~/.local/slean
tar --zstd -xf slean-4.37.0-slean.1.12.0-linux.tar.zst --strip-components=1 -C ~/.local/slean
ln -sf ~/.local/slean/bin/lean ~/.local/bin/slean
```

Or via `elan`:

```sh
elan toolchain install vjeux/slean:v4.37.0-slean.1.12.0
```

`run_formal_benchmarks.py` auto-detects `SLEAN`, `slean` on `PATH`, `~/.local/bin/slean`, `~/.local/slean/bin/lean`, `~/.elan/toolchains/*slean*/bin/lean`, or `build/formal-tools/slean/**/bin/lean`.
