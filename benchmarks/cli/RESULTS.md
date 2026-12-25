# Dewdrop CLI Tools Benchmark Results

Corpus: `cli-suite-corpus-v3` · Runs: `7` (pinned CPU `4`), `LC_ALL=C`, upfront SHA-256 stdout + exit-code parity gate · Total Dewdrop build: `787.3 ms`.

| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Kujo (`kujo-*`) | Kova (`kjq`) | Dew / Rival | Dew / Blood |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `grep` | `log_count` | 5.39 ms (rg) | 11.61 ms | 4.10 ms | 129.10 ms | 6.41 ms | — | 2.15× | 2.83× |
| `grep` | `tree_count` | 60.00 ms (rg) | 44.35 ms | 34.41 ms | — | 52.18 ms | — | 0.74× | 1.29× |
| `fd` | `tree_ext` | 9.97 ms (fd) | 3.31 ms | 3.56 ms | 3.83 ms | 4.06 ms | — | 0.33× | 0.93× |
| `fd` | `tree_match` | 10.11 ms (fd) | 3.21 ms | 3.43 ms | 3.72 ms | 3.78 ms | — | 0.32× | 0.94× |
| `jq` | `ndjson_levels` | 168.36 ms (jq) | 12.46 ms | 19.41 ms | 432.61 ms | 1303.17 ms | 23.22 ms | 0.07× | 0.64× |
| `jq` | `ndjson_select` | 202.50 ms (jq) | 14.09 ms | 21.61 ms | — | 3564.44 ms | 33.89 ms | 0.07× | 0.65× |
| `jq` | `json_array_select` | 286.94 ms (jq) | 11.16 ms | 17.97 ms | — | — | 38.58 ms | 0.04× | 0.62× |
| `diff` | `unified50k` | 7.14 ms (diff) | 2.83 ms | 2.79 ms | 18.95 ms | — | — | 0.40× | 1.01× |
| `wc` | `log_lines` | 4.60 ms (wc) | 4.32 ms | 4.96 ms | — | — | — | 0.94× | 0.87× |
| `wc` | `log_chars` | 0.99 ms (wc) | 0.68 ms | 1.03 ms | — | — | — | 0.69× | 0.66× |
| `wc` | `tsv_words` | 16.59 ms (wc) | 1.92 ms | 2.41 ms | — | — | — | 0.12× | 0.80× |
| `sed` | `log_sub` | 55.21 ms (sed) | 14.10 ms | 5.97 ms | 237.01 ms | — | — | 0.26× | 2.36× |
| `sed` | `log_delete` | 55.99 ms (sed) | 16.43 ms | 8.83 ms | 261.90 ms | — | — | 0.29× | 1.86× |
| `sed` | `log_filter` | 46.58 ms (sed) | 16.76 ms | 9.20 ms | 156.59 ms | — | — | 0.36× | 1.82× |
| `sed` | `log_ere_multi` | 295.92 ms (sed) | 43.38 ms | 53.27 ms | 1404.55 ms | — | — | 0.15× | 0.81× |
| `sort` | `lex_1t` | 134.07 ms (sort) | 138.51 ms | 44.87 ms | 27427.22 ms | — | — | 1.03× | 3.09× |
| `sort` | `numeric_1t` | 173.78 ms (sort) | 19.71 ms | 14.97 ms | 27487.97 ms | — | — | 0.11× | 1.32× |
| `sort` | `unique_1t` | 96.95 ms (sort) | 18.67 ms | 15.60 ms | 27346.25 ms | — | — | 0.19× | 1.20× |
| `sort` | `reverse_1t` | 99.68 ms (sort) | 20.27 ms | 16.24 ms | 27351.86 ms | — | — | 0.20× | 1.25× |
| `du` | `tree_sb_1t` | 11.76 ms (du) | 11.85 ms | 12.27 ms | — | 11.77 ms | — | 1.01× | 0.97× |
| `du` | `tree_sk_1t` | 11.80 ms (du) | 11.65 ms | 13.09 ms | — | 11.95 ms | — | 0.99× | 0.89× |
| `du` | `tree_b_1t` | 12.76 ms (du) | 10.47 ms | 11.92 ms | — | 11.94 ms | — | 0.82× | 0.88× |
| `hash` | `sha256_log50m` | 31.18 ms (sha256sum) | 141.22 ms | 24.55 ms | 333.41 ms | — | — | 4.53× | 5.75× |
| `hash` | `sha256_batch` | 60.60 ms (sha256sum) | 316.35 ms | 55.79 ms | 701.95 ms | — | — | 5.22× | 5.67× |
| `hash` | `blake3_log50m` | — (—) | 45.71 ms | 15.25 ms | — | — | — | — | 3.00× |
| `awk` | `tsv_sum` | 65.30 ms (gawk) | 8.19 ms | 17.92 ms | 79.45 ms | 25970.92 ms | — | 0.13× | 0.46× |
| `awk` | `csv_errors` | 84.29 ms (gawk) | 6.15 ms | 30.68 ms | 154.23 ms | 48693.70 ms | — | 0.07× | 0.20× |
