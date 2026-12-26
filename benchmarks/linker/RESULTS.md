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
| **All workloads** | 0.56× | 0.83× | 0.57× | 0.54× | 0.41× |
| **Small** | 0.18× | 0.34× | 0.20× | 0.21× | 0.38× |
| **Medium & Large** | 1.32× | 1.60× | 1.24× | 1.11× | 0.43× |

## Wall Time by Workload (Median ms)

| Tier | Workload | Objects | Input Size | `dewlink` | `mold 3.1.0` | `mold (1T)` | `ld.lld` | `ld.lld (1T)` | `ld.bfd` | `dewlink` / `mold` | `dewlink` / `lld` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | `tiny_2_objs` | 2 | 1.7 KiB | 0.68 ms | 3.67 ms | 2.83 ms | 4.95 ms | 4.88 ms | 2.19 ms | 0.19× | 0.14× |
| Small | `small_dew_hello` | 10 | 195.2 KiB | 1.33 ms | 6.65 ms | 3.22 ms | 5.48 ms | 5.15 ms | 2.92 ms | 0.20× | 0.24× |
| Small | `small_20_objs` | 21 | 85.5 KiB | 1.33 ms | 8.38 ms | 3.29 ms | 5.32 ms | 5.17 ms | 3.53 ms | 0.16× | 0.25× |
| Medium | `medium_200_objs` | 201 | 1.47 MiB | 8.87 ms | 11.61 ms | 7.97 ms | 10.66 ms | 11.36 ms | 24.64 ms | 0.76× | 0.83× |
| Large | `large_dew_selfhost` | 11 | 17.14 MiB | 17.46 ms | 15.23 ms | 10.54 ms | 16.07 ms | 16.52 ms | 27.45 ms | 1.15× | 1.09× |
| Large | `large_500_objs` | 501 | 4.65 MiB | 23.32 ms | 19.26 ms | 12.82 ms | 17.61 ms | 19.78 ms | 61.25 ms | 1.21× | 1.32× |
| Large | `xlarge_1500_objs` | 1501 | 20.58 MiB | 95.40 ms | 33.77 ms | 48.84 ms | 48.83 ms | 61.13 ms | 237.14 ms | 2.82× | 1.95× |

## Peak RSS (MiB) & Output Binary Size (KiB)

| Workload | `dewlink` RSS / Out | `mold 3.1.0` RSS / Out | `ld.lld` RSS / Out | `ld.bfd` RSS / Out |
| --- | ---: | ---: | ---: | ---: |
| `tiny_2_objs` | 0.9 MiB / 4.7 KiB | 6.5 MiB / 2.8 KiB | 28.7 MiB / 1.1 KiB | 5.1 MiB / 4.8 KiB |
| `small_dew_hello` | 1.2 MiB / 178.2 KiB | 6.7 MiB / 178.4 KiB | 29.2 MiB / 176.7 KiB | 5.5 MiB / 183.2 KiB |
| `small_20_objs` | 1.1 MiB / 44.6 KiB | 6.5 MiB / 43.2 KiB | 28.9 MiB / 41.6 KiB | 6.1 MiB / 46.5 KiB |
| `medium_200_objs` | 2.0 MiB / 765.0 KiB | 8.6 MiB / 780.2 KiB | 32.7 MiB / 778.5 KiB | 18.3 MiB / 783.2 KiB |
| `large_dew_selfhost` | 13.1 MiB / 12.02 MiB | 6.7 MiB / 12.24 MiB | 65.0 MiB / 12.23 MiB | 23.1 MiB / 12.24 MiB |
| `large_500_objs` | 3.2 MiB / 2.50 MiB | 8.5 MiB / 2.54 MiB | 43.5 MiB / 2.54 MiB | 41.4 MiB / 2.54 MiB |
| `xlarge_1500_objs` | 8.7 MiB / 13.09 MiB | 10.5 MiB / 13.23 MiB | 87.6 MiB / 13.22 MiB | 115.9 MiB / 13.23 MiB |
