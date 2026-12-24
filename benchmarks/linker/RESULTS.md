# Linker Benchmark Results: `dewlink` vs `mold v3.1.0` vs `ld.lld` vs `ld.bfd`

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics` (16 logical CPUs)
- **Runs**: `11` timed runs per linker (rotated order, `2` warmups); peak RSS via `scripts/measure_process.c`.
- **Methodology**: Every linker links the **exact same pre-compiled ELF64 `.o` files** (`-static -nostdlib -e _start` vs `dewlink --os none --target x86_64`) and every produced executable is executed and verified before timing.

## Linker Versions

- **dewlink**: `dewdrop 0.6.0 (self-hosted)`
- **mold 3.1.0**: `mold 3.1.0 (8293c8b8f50c0fddb35cfb02ec1af445732841c0; compatible with GNU ld)`
- **mold (1T)**: `mold 3.1.0 (8293c8b8f50c0fddb35cfb02ec1af445732841c0; compatible with GNU ld)`
- **ld.lld**: `LLD 24.0.0 (/b/s/w/ir/cache/git/chromium.googlesource.com-external-github.com-llvm-llvm--project 83ee07799c341b60965f07892f7bb3d175da05be) (compatible with GNU linkers)`
- **ld.lld (1T)**: `LLD 24.0.0 (/b/s/w/ir/cache/git/chromium.googlesource.com-external-github.com-llvm-llvm--project 83ee07799c341b60965f07892f7bb3d175da05be) (compatible with GNU linkers)`
- **GNU ld.bfd**: `GNU ld (GNU Binutils) 2.47`

## Geometric Mean Ratio (`dewlink` / competitor, lower means `dewlink` is faster)

| Scope | vs `mold 3.1.0` | vs `mold (1T)` | vs `ld.lld` | vs `ld.lld (1T)` | vs `GNU ld.bfd` |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All workloads** | 0.52× | 0.81× | 0.56× | 0.54× | 0.41× |
| **Small** | 0.19× | 0.35× | 0.20× | 0.21× | 0.40× |
| **Medium & Large** | 1.14× | 1.54× | 1.19× | 1.09× | 0.42× |

## Wall Time by Workload (Median ms)

| Tier | Workload | Objects | Input Size | `dewlink` | `mold 3.1.0` | `mold (1T)` | `ld.lld` | `ld.lld (1T)` | `ld.bfd` | `dewlink` / `mold` | `dewlink` / `lld` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | `tiny_2_objs` | 2 | 1.7 KiB | 0.68 ms | 3.94 ms | 2.93 ms | 5.05 ms | 4.92 ms | 2.15 ms | 0.17× | 0.13× |
| Small | `small_dew_hello` | 10 | 189.1 KiB | 1.31 ms | 5.83 ms | 3.25 ms | 5.47 ms | 5.65 ms | 2.67 ms | 0.22× | 0.24× |
| Small | `small_20_objs` | 21 | 85.5 KiB | 1.48 ms | 8.91 ms | 3.29 ms | 5.79 ms | 4.91 ms | 3.67 ms | 0.17× | 0.26× |
| Medium | `medium_200_objs` | 201 | 1.47 MiB | 7.91 ms | 12.94 ms | 7.18 ms | 9.50 ms | 10.02 ms | 21.00 ms | 0.61× | 0.83× |
| Large | `large_dew_selfhost` | 11 | 14.72 MiB | 14.41 ms | 14.80 ms | 8.54 ms | 14.23 ms | 15.40 ms | 23.57 ms | 0.97× | 1.01× |
| Large | `large_500_objs` | 501 | 4.65 MiB | 23.69 ms | 22.07 ms | 14.54 ms | 17.59 ms | 19.69 ms | 65.21 ms | 1.07× | 1.35× |
| Large | `xlarge_1500_objs` | 1501 | 20.58 MiB | 92.64 ms | 34.77 ms | 49.65 ms | 51.77 ms | 58.15 ms | 246.81 ms | 2.66× | 1.79× |

## Peak RSS (MiB) & Output Binary Size (KiB)

| Workload | `dewlink` RSS / Out | `mold 3.1.0` RSS / Out | `ld.lld` RSS / Out | `ld.bfd` RSS / Out |
| --- | ---: | ---: | ---: | ---: |
| `tiny_2_objs` | 0.9 MiB / 4.7 KiB | 6.5 MiB / 2.8 KiB | 28.8 MiB / 1.1 KiB | 5.1 MiB / 4.8 KiB |
| `small_dew_hello` | 1.3 MiB / 170.1 KiB | 6.7 MiB / 172.3 KiB | 28.9 MiB / 170.6 KiB | 5.6 MiB / 174.8 KiB |
| `small_20_objs` | 1.2 MiB / 44.6 KiB | 6.4 MiB / 43.2 KiB | 28.8 MiB / 41.6 KiB | 6.2 MiB / 46.5 KiB |
| `medium_200_objs` | 1.9 MiB / 765.0 KiB | 8.5 MiB / 780.2 KiB | 32.4 MiB / 778.5 KiB | 18.3 MiB / 783.2 KiB |
| `large_dew_selfhost` | 11.4 MiB / 10.30 MiB | 6.7 MiB / 10.48 MiB | 59.7 MiB / 10.48 MiB | 20.5 MiB / 10.49 MiB |
| `large_500_objs` | 3.4 MiB / 2.50 MiB | 8.5 MiB / 2.54 MiB | 43.5 MiB / 2.54 MiB | 41.4 MiB / 2.54 MiB |
| `xlarge_1500_objs` | 8.9 MiB / 13.09 MiB | 10.6 MiB / 13.23 MiB | 87.4 MiB / 13.22 MiB | 116.0 MiB / 13.23 MiB |
