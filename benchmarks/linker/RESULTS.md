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
| **All workloads** | 0.52× | 0.82× | 0.54× | 0.50× | 0.39× |
| **Small** | 0.17× | 0.31× | 0.18× | 0.18× | 0.35× |
| **Medium & Large** | 1.22× | 1.69× | 1.25× | 1.11× | 0.41× |

## Wall Time by Workload (Median ms)

| Tier | Workload | Objects | Input Size | `dewlink` | `mold 3.1.0` | `mold (1T)` | `ld.lld` | `ld.lld (1T)` | `ld.bfd` | `dewlink` / `mold` | `dewlink` / `lld` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | `tiny_2_objs` | 2 | 1.7 KiB | 0.60 ms | 3.72 ms | 2.80 ms | 5.01 ms | 5.28 ms | 1.98 ms | 0.16× | 0.12× |
| Small | `small_dew_hello` | 10 | 190.6 KiB | 1.11 ms | 6.20 ms | 3.17 ms | 5.31 ms | 5.04 ms | 2.75 ms | 0.18× | 0.21× |
| Small | `small_20_objs` | 21 | 85.5 KiB | 1.27 ms | 8.05 ms | 3.15 ms | 5.85 ms | 5.73 ms | 3.55 ms | 0.16× | 0.22× |
| Medium | `medium_200_objs` | 201 | 1.47 MiB | 7.80 ms | 11.82 ms | 6.86 ms | 9.31 ms | 9.86 ms | 21.28 ms | 0.66× | 0.84× |
| Large | `large_dew_selfhost` | 11 | 14.45 MiB | 14.86 ms | 14.51 ms | 8.12 ms | 13.55 ms | 14.54 ms | 23.43 ms | 1.02× | 1.10× |
| Large | `large_500_objs` | 501 | 4.65 MiB | 25.55 ms | 21.23 ms | 12.78 ms | 17.09 ms | 19.63 ms | 68.68 ms | 1.20× | 1.50× |
| Large | `xlarge_1500_objs` | 1501 | 20.58 MiB | 101.94 ms | 37.27 ms | 52.55 ms | 56.82 ms | 71.11 ms | 301.01 ms | 2.74× | 1.79× |

## Peak RSS (MiB) & Output Binary Size (KiB)

| Workload | `dewlink` RSS / Out | `mold 3.1.0` RSS / Out | `ld.lld` RSS / Out | `ld.bfd` RSS / Out |
| --- | ---: | ---: | ---: | ---: |
| `tiny_2_objs` | 0.9 MiB / 4.7 KiB | 6.5 MiB / 2.8 KiB | 29.0 MiB / 1.1 KiB | 5.1 MiB / 4.8 KiB |
| `small_dew_hello` | 1.2 MiB / 170.1 KiB | 6.7 MiB / 172.7 KiB | 28.8 MiB / 171.0 KiB | 5.6 MiB / 174.7 KiB |
| `small_20_objs` | 1.1 MiB / 44.6 KiB | 6.5 MiB / 43.2 KiB | 28.7 MiB / 41.6 KiB | 6.2 MiB / 46.5 KiB |
| `medium_200_objs` | 1.7 MiB / 765.0 KiB | 8.5 MiB / 780.2 KiB | 32.6 MiB / 778.5 KiB | 18.2 MiB / 783.2 KiB |
| `large_dew_selfhost` | 11.1 MiB / 10.11 MiB | 6.7 MiB / 10.29 MiB | 59.2 MiB / 10.29 MiB | 20.4 MiB / 10.30 MiB |
| `large_500_objs` | 3.2 MiB / 2.50 MiB | 8.5 MiB / 2.54 MiB | 43.4 MiB / 2.54 MiB | 41.4 MiB / 2.54 MiB |
| `xlarge_1500_objs` | 8.8 MiB / 13.09 MiB | 10.6 MiB / 13.23 MiB | 87.6 MiB / 13.22 MiB | 115.9 MiB / 13.23 MiB |
