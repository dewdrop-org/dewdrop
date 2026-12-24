# Dewdrop CLI Tools Benchmark Results

Corpus: `cli-suite-corpus-v3` · Runs: `7` (pinned CPU `4`), `LC_ALL=C`, upfront SHA-256 stdout + exit-code parity gate · Total Dewdrop build: `686.7 ms`.

| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Kujo (`kujo-*`) | Dew / Rival | Dew / Blood |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `grep` | `log_count` | 8.85 ms (rg) | 13.22 ms | 6.73 ms | 150.40 ms | 8.70 ms | 1.49× | 1.96× |
| `grep` | `tree_count` | 69.01 ms (rg) | 52.99 ms | 41.12 ms | — | 60.28 ms | 0.77× | 1.29× |
| `fd` | `tree_ext` | 11.33 ms (fd) | 3.49 ms | 3.75 ms | 3.88 ms | 4.24 ms | 0.31× | 0.93× |
| `fd` | `tree_match` | 11.20 ms (fd) | 3.43 ms | 3.61 ms | 3.78 ms | 3.91 ms | 0.31× | 0.95× |
| `jq` | `ndjson_levels` | 172.40 ms (jq) | 18.41 ms | 21.23 ms | 510.34 ms | 1306.08 ms | 0.11× | 0.87× |
| `jq` | `ndjson_select` | 393.97 ms (jq) | 40.64 ms | 40.86 ms | — | 4081.43 ms | 0.10× | 0.99× |
| `jq` | `json_array_select` | 636.82 ms (jq) | 31.55 ms | 31.76 ms | — | — | 0.05× | 0.99× |
| `diff` | `unified50k` | 13.25 ms (diff) | 4.97 ms | 4.32 ms | 37.79 ms | — | 0.38× | 1.15× |
| `wc` | `log_lines` | 7.83 ms (wc) | 7.72 ms | 8.39 ms | — | — | 0.99× | 0.92× |
| `wc` | `log_chars` | 1.28 ms (wc) | 0.85 ms | 1.33 ms | — | — | 0.66× | 0.64× |
| `wc` | `tsv_words` | 29.35 ms (wc) | 3.25 ms | 3.56 ms | — | — | 0.11× | 0.91× |
| `sed` | `log_sub` | 110.09 ms (sed) | 25.31 ms | 10.42 ms | 424.75 ms | — | 0.23× | 2.43× |
| `sed` | `log_delete` | 100.92 ms (sed) | 24.13 ms | 9.85 ms | 419.68 ms | — | 0.24× | 2.45× |
| `sed` | `log_filter` | 50.11 ms (sed) | 17.06 ms | 10.42 ms | 163.04 ms | — | 0.34× | 1.64× |
| `sed` | `log_ere_multi` | 306.55 ms (sed) | 48.62 ms | 57.47 ms | 1502.15 ms | — | 0.16× | 0.85× |
| `sort` | `lex_1t` | 163.74 ms (sort) | 175.31 ms | 62.86 ms | 29419.23 ms | — | 1.07× | 2.79× |
| `sort` | `numeric_1t` | 184.60 ms (sort) | 21.23 ms | 17.74 ms | 28298.86 ms | — | 0.12× | 1.20× |
| `sort` | `unique_1t` | 101.03 ms (sort) | 21.23 ms | 17.39 ms | 27761.86 ms | — | 0.21× | 1.22× |
| `sort` | `reverse_1t` | 102.87 ms (sort) | 20.66 ms | 18.10 ms | 27532.15 ms | — | 0.20× | 1.14× |
| `du` | `tree_sb_1t` | 16.80 ms (du) | 12.98 ms | 14.05 ms | — | 14.27 ms | 0.77× | 0.92× |
| `du` | `tree_sk_1t` | 14.24 ms (du) | 13.08 ms | 12.76 ms | — | 15.14 ms | 0.92× | 1.03× |
| `du` | `tree_b_1t` | 13.28 ms (du) | 12.73 ms | 14.28 ms | — | 13.95 ms | 0.96× | 0.89× |
| `hash` | `sha256_log50m` | 31.66 ms (sha256sum) | 141.05 ms | 25.88 ms | 327.69 ms | — | 4.46× | 5.45× |
| `hash` | `sha256_batch` | 65.00 ms (sha256sum) | 319.42 ms | 55.44 ms | 716.40 ms | — | 4.91× | 5.76× |
| `hash` | `blake3_log50m` | — (—) | 49.25 ms | 18.41 ms | — | — | — | 2.68× |
| `awk` | `tsv_sum` | 66.10 ms (gawk) | 8.05 ms | 18.83 ms | 82.73 ms | 25813.22 ms | 0.12× | 0.43× |
| `awk` | `csv_errors` | 85.70 ms (gawk) | 5.94 ms | 30.89 ms | 155.56 ms | 48133.35 ms | 0.07× | 0.19× |
