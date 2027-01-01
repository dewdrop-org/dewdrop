# Dewdrop CLI Tools Benchmark Results

Corpus: `cli-suite-corpus-v3` · Runs: `7` (pinned CPU `4`), `LC_ALL=C`, upfront SHA-256 stdout + exit-code parity gate · Total Dewdrop build: `806.9 ms`.

| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Kujo (`kujo-*`) | Kova (`kjq`) | Dew / Rival | Dew / Blood |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `grep` | `log_count` | 5.32 ms (rg) | 11.10 ms | 3.86 ms | 5.75 ms | 6.55 ms | — | 2.09× | 2.88× |
| `grep` | `tree_count` | 60.00 ms (rg) | 108.62 ms | 34.72 ms | — | 53.16 ms | — | 1.81× | 3.13× |
| `fd` | `tree_ext` | 10.14 ms (fd) | 66.87 ms | — | 3.27 ms | 4.06 ms | — | 6.59× | — |
| `fd` | `tree_match` | 10.52 ms (fd) | 67.96 ms | — | 3.53 ms | 3.89 ms | — | 6.46× | — |
| `jq` | `ndjson_levels` | 169.03 ms (jq) | 9.72 ms | 18.02 ms | 89.88 ms | 1332.84 ms | — | 0.06× | 0.54× |
| `jq` | `ndjson_select` | 203.57 ms (jq) | 12.72 ms | 19.97 ms | — | 3651.28 ms | — | 0.06× | 0.64× |
| `jq` | `json_array_select` | 290.43 ms (jq) | 9.78 ms | 17.21 ms | — | — | — | 0.03× | 0.57× |
| `diff` | `unified50k` | 7.60 ms (diff) | 3.30 ms | — | 24.31 ms | — | — | 0.43× | — |
| `wc` | `log_lines` | 6.62 ms (wc) | 4.91 ms | 5.14 ms | — | — | — | 0.74× | 0.96× |
| `wc` | `log_chars` | 0.98 ms (wc) | 0.86 ms | 1.04 ms | — | — | — | 0.88× | 0.83× |
| `wc` | `tsv_words` | 17.15 ms (wc) | 2.37 ms | 2.69 ms | — | — | — | 0.14× | 0.88× |
| `sed` | `log_sub` | 60.05 ms (sed) | 16.67 ms | 8.43 ms | 9.53 ms | — | — | 0.28× | 1.98× |
| `sed` | `log_delete` | 55.53 ms (sed) | 14.52 ms | 8.69 ms | 7.36 ms | — | — | 0.26× | 1.67× |
| `sed` | `log_filter` | 41.54 ms (sed) | 14.94 ms | 7.69 ms | 8.83 ms | — | — | 0.36× | 1.94× |
| `sed` | `log_ere_multi` | 296.14 ms (sed) | 42.29 ms | 53.34 ms | 738.83 ms | — | — | 0.14× | 0.79× |
| `sort` | `lex_1t` | 141.01 ms (sort) | 139.32 ms | 44.47 ms | 189.06 ms | — | — | 0.99× | 3.13× |
| `sort` | `numeric_1t` | 173.37 ms (sort) | 18.76 ms | 14.88 ms | 27345.43 ms | — | — | 0.11× | 1.26× |
| `sort` | `unique_1t` | 99.56 ms (sort) | 18.00 ms | 15.57 ms | 66.84 ms | — | — | 0.18× | 1.16× |
| `sort` | `reverse_1t` | 97.48 ms (sort) | 18.85 ms | 13.19 ms | 53.35 ms | — | — | 0.19× | 1.43× |
| `du` | `tree_sb_1t` | 14.85 ms (du) | 14.45 ms | 14.18 ms | — | 15.21 ms | — | 0.97× | 1.02× |
| `du` | `tree_sk_1t` | 12.60 ms (du) | 11.50 ms | 11.57 ms | — | 12.08 ms | — | 0.91× | 0.99× |
| `du` | `tree_b_1t` | 11.95 ms (du) | 11.56 ms | 12.03 ms | — | 11.44 ms | — | 0.97× | 0.96× |
| `hash` | `sha256_log50m` | 28.26 ms (sha256sum) | 128.90 ms | 24.38 ms | 203.09 ms | — | — | 4.56× | 5.29× |
| `hash` | `sha256_batch` | 60.08 ms (sha256sum) | 296.98 ms | 53.11 ms | 455.38 ms | — | — | 4.94× | 5.59× |
| `hash` | `blake3_log50m` | — (—) | 44.30 ms | 13.93 ms | — | — | — | — | 3.18× |
| `awk` | `tsv_sum` | 63.18 ms (gawk) | 7.56 ms | — | 34.11 ms | 26141.35 ms | — | 0.12× | — |
| `awk` | `csv_errors` | 85.36 ms (gawk) | 6.72 ms | — | 76.78 ms | 48502.64 ms | — | 0.08× | — |

## Peak RSS (MiB)

| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Kujo (`kujo-*`) | Kova (`kjq`) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `grep` | `log_count` | 54.2 MiB (rg) | 0.7 MiB | 52.8 MiB | 0.7 MiB | 4.4 MiB | — |
| `grep` | `tree_count` | 6.2 MiB (rg) | 0.7 MiB | 5.2 MiB | — | 5.2 MiB | — |
| `fd` | `tree_ext` | 10.2 MiB (fd) | 0.7 MiB | — | 0.7 MiB | 3.7 MiB | — |
| `fd` | `tree_match` | 9.8 MiB (fd) | 0.7 MiB | — | 0.7 MiB | 3.5 MiB | — |
| `jq` | `ndjson_levels` | 3.6 MiB (jq) | 1.1 MiB | 19.2 MiB | 32.2 MiB | 14.8 MiB | — |
| `jq` | `ndjson_select` | 3.6 MiB (jq) | 1.1 MiB | 19.3 MiB | — | 15.7 MiB | — |
| `jq` | `json_array_select` | 148.2 MiB (jq) | 1.0 MiB | 19.3 MiB | — | — | — |
| `diff` | `unified50k` | 8.6 MiB (diff) | 3.1 MiB | — | 12.8 MiB | — | — |
| `wc` | `log_lines` | 2.3 MiB (wc) | 0.7 MiB | 3.4 MiB | — | — | — |
| `wc` | `log_chars` | 2.1 MiB (wc) | 0.7 MiB | 2.9 MiB | — | — | — |
| `wc` | `tsv_words` | 2.2 MiB (wc) | 0.7 MiB | 3.1 MiB | — | — | — |
| `sed` | `log_sub` | 2.1 MiB (sed) | 1.5 MiB | 3.4 MiB | 0.7 MiB | — | — |
| `sed` | `log_delete` | 2.0 MiB (sed) | 1.5 MiB | 4.4 MiB | 0.7 MiB | — | — |
| `sed` | `log_filter` | 2.1 MiB (sed) | 1.5 MiB | 3.9 MiB | 0.7 MiB | — | — |
| `sed` | `log_ere_multi` | 2.1 MiB (sed) | 2.0 MiB | 5.0 MiB | 256.0 MiB | — | — |
| `sort` | `lex_1t` | 72.9 MiB (sort) | 62.6 MiB | 59.5 MiB | 152.0 MiB | — | — |
| `sort` | `numeric_1t` | 27.9 MiB (sort) | 8.1 MiB | 13.6 MiB | 120.1 MiB | — | — |
| `sort` | `unique_1t` | 27.9 MiB (sort) | 12.8 MiB | 17.4 MiB | 25.1 MiB | — | — |
| `sort` | `reverse_1t` | 27.9 MiB (sort) | 12.8 MiB | 17.4 MiB | 25.1 MiB | — | — |
| `du` | `tree_sb_1t` | 1.8 MiB (du) | 0.7 MiB | 3.6 MiB | — | 2.7 MiB | — |
| `du` | `tree_sk_1t` | 1.9 MiB (du) | 0.7 MiB | 3.8 MiB | — | 2.7 MiB | — |
| `du` | `tree_b_1t` | 1.9 MiB (du) | 0.7 MiB | 3.7 MiB | — | 2.7 MiB | — |
| `hash` | `sha256_log50m` | 4.2 MiB (sha256sum) | 0.8 MiB | 50.9 MiB | 0.7 MiB | — | — |
| `hash` | `sha256_batch` | 4.2 MiB (sha256sum) | 1.8 MiB | 51.2 MiB | 0.7 MiB | — | — |
| `hash` | `blake3_log50m` | — (—) | 1.0 MiB | 3.1 MiB | — | — | — |
| `awk` | `tsv_sum` | 4.4 MiB (gawk) | 1.0 MiB | — | 0.7 MiB | 16.4 MiB | — |
| `awk` | `csv_errors` | 4.4 MiB (gawk) | 1.0 MiB | — | 0.7 MiB | 16.4 MiB | — |

## Dewdrop Build Times & Static Binary Sizes

| Tool | Binary | Build Time | Static Size |
| --- | --- | ---: | ---: |
| `grep` | `dwgrep` | 121.2 ms | 222.6 KiB |
| `fd` | `dwfd` | 35.1 ms | 218.6 KiB |
| `jq` | `dwjq` | 105.5 ms | 415.2 KiB |
| `diff` | `dwdiff` | 73.4 ms | 251.8 KiB |
| `wc` | `dwwc` | 22.6 ms | 186.5 KiB |
| `sed` | `dwsed` | 39.2 ms | 278.6 KiB |
| `sort` | `dwsort` | 74.3 ms | 236.5 KiB |
| `du` | `dwdu` | 38.4 ms | 102.8 KiB |
| `hash` | `dwhash` | 218.7 ms | 234.9 KiB |
| `awk` | `dwawk` | 78.5 ms | 475.9 KiB |
