# Pace 12-Program Benchmark Suite

Head-to-head measurement of Pace's official 12-program native benchmark suite (imported verbatim from [`pace-lang/pace/benchmarks`](https://github.com/pace-lang/pace/tree/main/benchmarks), documented at [pacelang.dev/docs/guides/benchmarks](https://pacelang.dev/docs/guides/benchmarks/)) comparing **Dewdrop**, **Pace v0.5.0**, **Clang C** (`-O3 -march=x86-64-v3`), and **GCC C** (`-O3`).

Every single run is verified against Pace's exact SHA-256 stdout digests in [`expected.json`](expected.json).

## Running

```sh
just bench-pace-workloads
# or directly:
python3 benchmarks/pace_workloads/run_pace_workloads.py --rounds 3 --cpu 4
```

See [`RESULTS.md`](RESULTS.md) for the measured numbers.
