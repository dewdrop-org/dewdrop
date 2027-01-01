# Linker Benchmark Results: `dewlink` vs `mold v3.1.0` vs `ld.lld` vs `ld.bfd`

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics` (16 logical CPUs)
- **Runs**: `11` timed runs per linker (rotated order, `2` warmups); peak RSS via `scripts/measure_process.c`.
- **Methodology**: Every linker links the **exact same pre-compiled ELF64 `.o` files** (`-static -nostdlib -e _start` vs `dewlink --os none --target x86_64`) and every produced executable is executed and verified before timing.

## Linker Versions

- **dewlink**: `dewdrop 0.8.0 (self-hosted)`
- **mold 3.1.0**: `mold 3.1.0 (8293c8b8f50c0fddb35cfb02ec1af445732841c0; compatible with GNU ld)`
- **mold (1T)**: `mold 3.1.0 (8293c8b8f50c0fddb35cfb02ec1af445732841c0; compatible with GNU ld)`
- **ld.lld**: `LLD 24.0.0 (/b/s/w/ir/cache/git/chromium.googlesource.com-external-github.com-llvm-llvm--project 83ee07799c341b60965f07892f7bb3d175da05be) (compatible with GNU linkers)`
- **ld.lld (1T)**: `LLD 24.0.0 (/b/s/w/ir/cache/git/chromium.googlesource.com-external-github.com-llvm-llvm--project 83ee07799c341b60965f07892f7bb3d175da05be) (compatible with GNU linkers)`
- **GNU ld.bfd**: `GNU ld (GNU Binutils) 2.47`

## Geometric Mean Ratio (`dewlink` / competitor, lower means `dewlink` is faster)

| Scope | vs `mold 3.1.0` | vs `mold (1T)` | vs `ld.lld` | vs `ld.lld (1T)` | vs `GNU ld.bfd` |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All workloads** | 0.71× | 1.06× | 0.70× | 0.71× | 0.55× |
| **Small** | 0.25× | 0.45× | 0.25× | 0.28× | 0.51× |
| **Medium & Large** | 1.58× | 2.02× | 1.53× | 1.41× | 0.58× |

## Wall Time by Workload (Median ms)

| Tier | Workload | Objects | Input Size | `dewlink` | `mold 3.1.0` | `mold (1T)` | `ld.lld` | `ld.lld (1T)` | `ld.bfd` | `dewlink` / `mold` | `dewlink` / `lld` |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | `tiny_2_objs` | 2 | 1.8 KiB | 0.90 ms | 3.77 ms | 2.81 ms | 5.72 ms | 4.73 ms | 2.20 ms | 0.24× | 0.16× |
| Small | `small_dew_hello` | 9 | 70.2 KiB | 1.54 ms | 5.94 ms | 3.15 ms | 5.43 ms | 4.85 ms | 2.53 ms | 0.26× | 0.28× |
| Small | `small_20_objs` | 21 | 87.5 KiB | 1.97 ms | 8.28 ms | 3.37 ms | 5.87 ms | 5.27 ms | 3.70 ms | 0.24× | 0.34× |
| Medium | `medium_200_objs` | 201 | 1.48 MiB | 11.76 ms | 13.65 ms | 6.87 ms | 9.48 ms | 9.89 ms | 20.51 ms | 0.86× | 1.24× |
| Large | `large_dew_selfhost` | 11 | 22.88 MiB | 24.53 ms | 16.96 ms | 12.73 ms | 20.99 ms | 21.40 ms | 27.40 ms | 1.45× | 1.17× |
| Large | `large_500_objs` | 501 | 4.69 MiB | 31.19 ms | 19.03 ms | 12.93 ms | 17.15 ms | 19.49 ms | 62.55 ms | 1.64× | 1.82× |
| Large | `xlarge_1500_objs` | 1501 | 20.72 MiB | 102.81 ms | 33.54 ms | 49.33 ms | 49.19 ms | 57.10 ms | 230.79 ms | 3.07× | 2.09× |

## Peak RSS (MiB) & Output Binary Size (KiB)

| Workload | `dewlink` RSS / Out | `mold 3.1.0` RSS / Out | `ld.lld` RSS / Out | `ld.bfd` RSS / Out |
| --- | ---: | ---: | ---: | ---: |
| `tiny_2_objs` | 0.7 MiB / 4.7 KiB | 6.3 MiB / 2.9 KiB | 28.9 MiB / 1.2 KiB | 5.2 MiB / 4.9 KiB |
| `small_dew_hello` | 0.9 MiB / 67.0 KiB | 6.4 MiB / 63.8 KiB | 28.8 MiB / 62.1 KiB | 5.3 MiB / 66.9 KiB |
| `small_20_objs` | 0.9 MiB / 44.6 KiB | 6.2 MiB / 43.3 KiB | 28.7 MiB / 41.6 KiB | 6.2 MiB / 46.6 KiB |
| `medium_200_objs` | 1.6 MiB / 765.0 KiB | 8.3 MiB / 780.3 KiB | 32.4 MiB / 778.6 KiB | 18.3 MiB / 783.3 KiB |
| `large_dew_selfhost` | 20.7 MiB / 19.44 MiB | 6.5 MiB / 19.89 MiB | 76.2 MiB / 19.88 MiB | 29.9 MiB / 19.89 MiB |
| `large_500_objs` | 3.1 MiB / 2.50 MiB | 8.3 MiB / 2.54 MiB | 43.3 MiB / 2.54 MiB | 41.4 MiB / 2.54 MiB |
| `xlarge_1500_objs` | 8.8 MiB / 13.09 MiB | 10.4 MiB / 13.23 MiB | 87.4 MiB / 13.22 MiB | 116.0 MiB / 13.23 MiB |
