# Dewdrop CLI Tools Benchmark Results

Corpus: `cli-suite-corpus-v3` · Runs: `7` (pinned CPU `4`), `LC_ALL=C`, upfront SHA-256 stdout + exit-code parity gate · Total Dewdrop build: `529.4 ms`.

| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Kujo (`kujo-*`) | Kova (`kjq`) | Dew / Rival | Dew / Blood |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `grep` | `log_count` | 5.59 ms (rg) | 11.66 ms | 4.30 ms | 131.92 ms | 7.85 ms | — | 2.09× | 2.71× |
| `grep` | `tree_count` | 68.67 ms (rg) | 51.24 ms | 42.08 ms | — | 59.84 ms | — | 0.75× | 1.22× |
| `fd` | `tree_ext` | 9.81 ms (fd) | 3.36 ms | 3.60 ms | 3.72 ms | 3.89 ms | — | 0.34× | 0.93× |
| `fd` | `tree_match` | 9.87 ms (fd) | 3.28 ms | 3.50 ms | 3.70 ms | 3.79 ms | — | 0.33× | 0.94× |
| `jq` | `ndjson_levels` | 167.03 ms (jq) | 11.96 ms | 20.19 ms | 460.72 ms | 1290.22 ms | 24.00 ms | 0.07× | 0.59× |
| `jq` | `ndjson_select` | 202.81 ms (jq) | 13.77 ms | 20.57 ms | — | 3597.33 ms | 33.70 ms | 0.07× | 0.67× |
| `jq` | `json_array_select` | 282.28 ms (jq) | 9.81 ms | 18.50 ms | — | — | 38.85 ms | 0.03× | 0.53× |
| `diff` | `unified50k` | 7.08 ms (diff) | 2.94 ms | 2.83 ms | 17.05 ms | — | — | 0.42× | 1.04× |
| `wc` | `log_lines` | 4.72 ms (wc) | 4.26 ms | 4.72 ms | — | — | — | 0.90× | 0.90× |
| `wc` | `log_chars` | 1.01 ms (wc) | 0.76 ms | 1.08 ms | — | — | — | 0.75× | 0.70× |
| `wc` | `tsv_words` | 16.34 ms (wc) | 2.04 ms | 2.70 ms | — | — | — | 0.12× | 0.76× |
| `sed` | `log_sub` | 54.40 ms (sed) | 13.91 ms | 7.51 ms | 249.94 ms | — | — | 0.26× | 1.85× |
| `sed` | `log_delete` | 52.05 ms (sed) | 12.87 ms | 7.71 ms | 245.83 ms | — | — | 0.25× | 1.67× |
| `sed` | `log_filter` | 44.52 ms (sed) | 16.80 ms | 8.95 ms | 167.99 ms | — | — | 0.38× | 1.88× |
| `sed` | `log_ere_multi` | 293.07 ms (sed) | 46.01 ms | 52.33 ms | 1515.53 ms | — | — | 0.16× | 0.88× |
| `sort` | `lex_1t` | 131.19 ms (sort) | 130.85 ms | 44.56 ms | 27572.78 ms | — | — | 1.00× | 2.94× |
| `sort` | `numeric_1t` | 171.08 ms (sort) | 21.10 ms | 15.10 ms | 30953.78 ms | — | — | 0.12× | 1.40× |
| `sort` | `unique_1t` | 97.03 ms (sort) | 18.56 ms | 15.19 ms | 33669.00 ms | — | — | 0.19× | 1.22× |
| `sort` | `reverse_1t` | 97.33 ms (sort) | 19.33 ms | 14.04 ms | 34015.72 ms | — | — | 0.20× | 1.38× |
| `du` | `tree_sb_1t` | 13.76 ms (du) | 10.99 ms | 12.05 ms | — | 12.13 ms | — | 0.80× | 0.91× |
| `du` | `tree_sk_1t` | 12.54 ms (du) | 10.68 ms | 12.79 ms | — | 11.85 ms | — | 0.85× | 0.84× |
| `du` | `tree_b_1t` | 13.05 ms (du) | 11.06 ms | 12.46 ms | — | 13.18 ms | — | 0.85× | 0.89× |
| `hash` | `sha256_log50m` | 28.61 ms (sha256sum) | 145.89 ms | 25.78 ms | 342.05 ms | — | — | 5.10× | 5.66× |
| `hash` | `sha256_batch` | 61.27 ms (sha256sum) | 316.93 ms | 55.91 ms | 701.56 ms | — | — | 5.17× | 5.67× |
| `hash` | `blake3_log50m` | — (—) | 45.07 ms | 14.60 ms | — | — | — | — | 3.09× |
| `awk` | `tsv_sum` | 63.77 ms (gawk) | 8.10 ms | 17.94 ms | 84.11 ms | 25710.88 ms | — | 0.13× | 0.45× |
| `awk` | `csv_errors` | 84.81 ms (gawk) | 6.26 ms | 30.84 ms | 156.24 ms | 48873.24 ms | — | 0.07× | 0.20× |

## Peak RSS (MiB)

| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Kujo (`kujo-*`) | Kova (`kjq`) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `grep` | `log_count` | 54.0 MiB (rg) | 0.7 MiB | 53.5 MiB | 128.1 MiB | 4.2 MiB | — |
| `grep` | `tree_count` | 6.3 MiB (rg) | 0.7 MiB | 6.2 MiB | — | 5.2 MiB | — |
| `fd` | `tree_ext` | 10.1 MiB (fd) | 0.6 MiB | 4.4 MiB | 0.7 MiB | 3.6 MiB | — |
| `fd` | `tree_match` | 9.6 MiB (fd) | 0.6 MiB | 4.4 MiB | 0.7 MiB | 3.7 MiB | — |
| `jq` | `ndjson_levels` | 3.7 MiB (jq) | 1.2 MiB | 19.7 MiB | 512.9 MiB | 14.8 MiB | 5.5 MiB |
| `jq` | `ndjson_select` | 3.6 MiB (jq) | 1.2 MiB | 19.5 MiB | — | 15.7 MiB | 5.6 MiB |
| `jq` | `json_array_select` | 148.1 MiB (jq) | 1.1 MiB | 19.6 MiB | — | — | 59.9 MiB |
| `diff` | `unified50k` | 8.5 MiB (diff) | 3.1 MiB | 7.7 MiB | 15.8 MiB | — | — |
| `wc` | `log_lines` | 2.3 MiB (wc) | 0.7 MiB | 3.4 MiB | — | — | — |
| `wc` | `log_chars` | 2.1 MiB (wc) | 0.7 MiB | 2.8 MiB | — | — | — |
| `wc` | `tsv_words` | 2.2 MiB (wc) | 0.7 MiB | 3.1 MiB | — | — | — |
| `sed` | `log_sub` | 2.1 MiB (sed) | 1.4 MiB | 3.6 MiB | 256.0 MiB | — | — |
| `sed` | `log_delete` | 2.1 MiB (sed) | 1.4 MiB | 4.5 MiB | 256.0 MiB | — | — |
| `sed` | `log_filter` | 2.0 MiB (sed) | 1.4 MiB | 4.0 MiB | 136.0 MiB | — | — |
| `sed` | `log_ere_multi` | 2.1 MiB (sed) | 1.9 MiB | 4.9 MiB | 256.0 MiB | — | — |
| `sort` | `lex_1t` | 72.9 MiB (sort) | 62.8 MiB | 59.5 MiB | 357.8 MiB | — | — |
| `sort` | `numeric_1t` | 27.9 MiB (sort) | 8.1 MiB | 13.7 MiB | 168.4 MiB | — | — |
| `sort` | `unique_1t` | 27.7 MiB (sort) | 13.9 MiB | 17.5 MiB | 135.4 MiB | — | — |
| `sort` | `reverse_1t` | 27.7 MiB (sort) | 13.9 MiB | 17.5 MiB | 135.4 MiB | — | — |
| `du` | `tree_sb_1t` | 1.9 MiB (du) | 0.7 MiB | 4.0 MiB | — | 2.6 MiB | — |
| `du` | `tree_sk_1t` | 1.9 MiB (du) | 0.6 MiB | 4.0 MiB | — | 2.8 MiB | — |
| `du` | `tree_b_1t` | 1.9 MiB (du) | 0.6 MiB | 4.0 MiB | — | 2.8 MiB | — |
| `hash` | `sha256_log50m` | 4.2 MiB (sha256sum) | 0.8 MiB | 50.9 MiB | 128.2 MiB | — | — |
| `hash` | `sha256_batch` | 4.2 MiB (sha256sum) | 1.8 MiB | 51.2 MiB | 264.2 MiB | — | — |
| `hash` | `blake3_log50m` | — (—) | 1.1 MiB | 3.2 MiB | — | — | — |
| `awk` | `tsv_sum` | 4.4 MiB (gawk) | 1.1 MiB | 4.8 MiB | 32.4 MiB | 16.5 MiB | — |
| `awk` | `csv_errors` | 4.4 MiB (gawk) | 1.1 MiB | 4.7 MiB | 32.4 MiB | 16.4 MiB | — |

## Dewdrop Build Times & Static Binary Sizes

| Tool | Binary | Build Time | Static Size |
| --- | --- | ---: | ---: |
| `grep` | `dwgrep` | 52.4 ms | 263.1 KiB |
| `fd` | `dwfd` | 25.7 ms | 263.1 KiB |
| `jq` | `dwjq` | 90.0 ms | 495.8 KiB |
| `diff` | `dwdiff` | 69.8 ms | 316.4 KiB |
| `wc` | `dwwc` | 17.3 ms | 223.1 KiB |
| `sed` | `dwsed` | 29.3 ms | 319.1 KiB |
| `sort` | `dwsort` | 75.7 ms | 346.4 KiB |
| `du` | `dwdu` | 33.9 ms | 127.4 KiB |
| `hash` | `dwhash` | 73.8 ms | 315.4 KiB |
| `awk` | `dwawk` | 61.5 ms | 560.4 KiB |
