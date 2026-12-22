# Retained-tape scaling

> **Historical snapshot:** `scripts/benchmark_retained_tapes.py` was retired in PR #199 as part of removing non-CI Python scripts; the checked-in raw JSON datasets under `docs/benchmarks/` remain preserved below. For live compile-time and peak-RSS measurements on the current 98-file self-hosted compiler, run `just check-compile-budget` or `build/dewdrop-dew --time-passes`.

Measured 2026-11-30 with the Dew-written native compiler from commit
`152a88f987f951500fd6f415f78bd0323d4d6bdb`. The compiler binary SHA-256 was
`fe3f0b57f6e484e05c60c52e0674722f3efa87a71d599f266900847987b51e94`.

`scripts/benchmark_retained_tapes.py` generates public, input-dependent
routines of this fixed shape:

```dew
pub fn retained_000000(value:U32)->U32 {
    let shifted=value << 1;
    let mixed=(shifted + 1u32) ^ value;
    mixed + (value & 255u32)
}
```

The changing input prevents a constant return fact. Consequently each
analyzed body is saved through `save_body`, retained until reachability is
known, and restored by the selected emitter. The source grows by 129.57 bytes
per routine. Every measured artifact was stable across samples by SHA-256.

## Method

Runs used the self-hosted compiler identified by SHA-256 above on an AMD
Ryzen 7 8845HS under Linux 7.2.15, pinned with `taskset` to CPU 12 (physical
core 6); CPU 13, its SMT sibling, was not used by the benchmark. Each point
had three warmups followed by nine samples. The table reports median wall time
and maximum peak RSS. `scripts/measure_process.c` obtains both from the direct
compiler child using `clock_gettime(CLOCK_MONOTONIC)` and `wait4`/`ru_maxrss`,
so Python and fixture generation are outside the measurement.

```sh
python3 scripts/benchmark_retained_tapes.py \
  --counts 0,256,512,1024,2048,4096,8192,16384 \
  --samples 9 --warmups 3 --cpu 12 \
  --output build/retained-tape-scaling-final.json

python3 scripts/benchmark_retained_tapes.py \
  --counts 0,1024,4096,8192,16384 \
  --samples 9 --warmups 3 --cpu 12 --target x86_64 \
  --output build/retained-tape-scaling-x86_64.json
```

The checked-in raw reports for [Wasm](benchmarks/retained-tape-scaling-wasm32-2026-11-30.json)
and [x86-64](benchmarks/retained-tape-scaling-x86_64-2026-11-30.json) preserve
every wall-time and RSS sample, input and output size, artifact hash, compiler
hash, CPU, OS, affinity, and generator template.

## Wasm emission

| Routines | Input bytes | Output bytes | Median ms | Max RSS bytes |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 40 | 0.220 | 712,704 |
| 256 | 33,162 | 14,732 | 3.159 | 712,704 |
| 512 | 66,325 | 29,513 | 6.256 | 720,896 |
| 1,024 | 132,659 | 59,074 | 12.510 | 851,968 |
| 2,048 | 265,327 | 118,194 | 24.723 | 1,298,432 |
| 4,096 | 530,663 | 236,451 | 49.724 | 1,953,792 |
| 8,192 | 1,061,396 | 473,011 | 101.341 | 3,788,800 |
| 16,384 | 2,122,822 | 946,074 | 195.631 | 5,959,680 |

Least-squares fits over all points give 11.991 microseconds per routine for
wall time (R-squared 0.999718) and 335.52 bytes per routine for peak RSS
(R-squared 0.991144). The output grows by 57.75 bytes per routine. At 16,384
routines the incremental RSS over the empty module is 5,246,976 bytes, while
incremental source plus output is 3,068,856 bytes: a 1.71-times resident
multiplier.

## x86-64 emission

| Routines | Input bytes | Output bytes | Median ms | Max RSS bytes |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 664 | 0.215 | 712,704 |
| 1,024 | 132,659 | 145,048 | 14.176 | 983,040 |
| 4,096 | 530,663 | 578,200 | 57.451 | 2,215,936 |
| 8,192 | 1,061,396 | 1,155,736 | 114.630 | 3,825,664 |
| 16,384 | 2,122,822 | 2,310,808 | 223.315 | 8,052,736 |

The native fits give 13.638 microseconds per routine for wall time (R-squared
0.999803) and 449.60 bytes per routine for peak RSS (R-squared 0.993796).
Object output grows by exactly 141 bytes per routine. At 16,384 routines the
incremental RSS is 7,340,032 bytes versus 4,432,966 incremental source plus
output bytes, a 1.66-times resident multiplier.

## Result

Both emitters are linear in routine count and remain within a small, bounded
multiple of the generated program's source and output sizes. RSS has allocator
capacity steps, which explains its slightly lower fit quality, but its envelope
does not accelerate. The x86-64 curve is higher because its object and emission
workspace are larger; it has a slightly smaller resident-to-program-size
multiplier than Wasm at the endpoint.

This is a clean bill for the existing pair-mask/halfword retained-tape packing.
No packing or emitted-byte change is warranted by these measurements.

## Full compiler self-build, 2026-12-02 (historical 40-file snapshot)

*(Note: `self_host/` has since grown to 99 files across `00_schema/`..`40_driver/`, including the C99 frontend, `--prove` formal verifier, and `language_soundness.dew`; run `just check-compile-budget` for current self-build measurements.)*

Local master `5f95c2be` had 703,466 bytes of self-host source across 40
files. The tape and dead-code changes through `e920e4f` brought that to
714,070 bytes. The first two rows below measure each compiler building its
own revision. The other rows hold the input fixed to isolate changes in the
compiler. Both compilers emitted byte-identical artifacts for each fixed
source and target.

| Source | Output target | Previous compiler, ms | Updated compiler, ms | Previous peak RSS, KiB | Updated peak RSS, KiB |
| --- | --- | ---: | ---: | ---: | ---: |
| Each revision's own | x86-64 | 109.31 | 107.48 | 2,096 | 1,984 |
| Each revision's own | wasm32-wasi | 103.43 | 102.13 | 2,096 | 1,984 |
| Previous revision | x86-64 | 109.31 | 106.10 | 2,096 | 1,984 |
| Previous revision | wasm32-wasi | 103.43 | 101.02 | 2,096 | 1,984 |
| Updated revision | x86-64 | 110.35 | 107.48 | 2,224 | 1,984 |
| Updated revision | wasm32-wasi | 105.75 | 102.13 | 2,224 | 1,984 |

The native Linux x86-64 host compiled each manifest to stdout, with stdout
redirected to a file. Each target had one warm-up and 17 measured runs per
compiler/source pair on CPU 12 of an AMD Ryzen 7 8845HS. Run order rotated
and reversed across rounds. Times are medians, and RSS is the largest direct
compiler-child peak reported by `wait4`. Linking and executing the emitted
program were outside the timing. The [raw samples and SHA-256 hashes](benchmarks/self-host-tape-2026-12-02.json)
cover every compiler/source pair.

On the previous revision's source, an independent check recorded all 53
candidate replay bodies. They occupied 74,304 bytes before prefix/suffix
sharing and 56,636 bytes after it, including replay records. Nine needed no
saved copy. All eight replays that ran reconstructed the original packed
bytes exactly.
