# Kujo 8-Workload Benchmark Suite

Head-to-head benchmark comparing **Dewdrop**, **Kujo v1.12-pre** (`bench/grace-ichor`), **Kujo v1.11.0** (`--auto-jit`), and **Clang C** (`-O3 -march=x86-64-v3`) on Kujo's own 8-workload benchmark suite from [`kujolang/kujo/benchmarks/grace-ichor`](https://github.com/kujolang/kujo/tree/bench/grace-ichor/benchmarks/grace-ichor).

## Workloads

| Workload | Description | Expected Output |
| --- | --- | --- |
| `tail_lcg` | 50,000,000-step LCG (`state = (state * 1103515245 + 12345) % 2147483648`) | `1042931114` |
| `vec_sum` | 1,000,000-element vector summed 500 times | `248998078500` |
| `json` | Read 7,827,791-byte `payload.json` (100k JSON objects), validate & count elements | `100000` |
| `sort` | Fill, sort, verify, and checksum 2,000,000 LCG integers | `529663518` |
| `collatz` | Total Collatz steps for `1..=1,000,000` | `131434424` |
| `mandelbrot` | 2000×2000 Mandelbrot grid (`max_iter = 200`, strict IEEE-754 parity) | `329048732` |
| `base64` | 32 MiB Base64 encode + decode roundtrip & page-header checksum | `33595392` |
| `sha256` | 64 MiB SHA-256 hex digest | `c46af5afefd58e2679edfeb6c3823706b8796e6494d8c9c76d3d8dfdde43fc11` |

## Running

```sh
just bench-kujo-workloads
# or directly:
python3 benchmarks/kujo_workloads/run_kujo_workloads.py --rounds 3 --cpu 4
```

See [`RESULTS.md`](RESULTS.md) for the measured numbers.
