# Dewdrop CLI Tools Benchmark Results

Corpus: `cli-suite-corpus-v3` · Runs: `7` (pinned CPU `4`), `LC_ALL=C`, upfront SHA-256 stdout + exit-code parity gate.

| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Dew / Rival | Dew / Blood |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `grep` | `log_count` | 6.26 ms (rg) | 11.47 ms | 4.60 ms | 133.64 ms | 1.83× | 2.49× |
| `grep` | `tree_count` | 60.18 ms (rg) | 45.28 ms | 35.59 ms | — | 0.75× | 1.27× |
| `fd` | `tree_ext` | 10.08 ms (fd) | 3.30 ms | 3.76 ms | — | 0.33× | 0.88× |
| `fd` | `tree_match` | 10.66 ms (fd) | 3.22 ms | 3.55 ms | — | 0.30× | 0.91× |
| `jq` | `ndjson_levels` | 168.44 ms (jq) | 17.93 ms | 19.71 ms | 449.31 ms | 0.11× | 0.91× |
| `jq` | `ndjson_select` | 203.93 ms (jq) | 19.98 ms | 21.54 ms | — | 0.10× | 0.93× |
| `jq` | `json_array_select` | 295.94 ms (jq) | 16.91 ms | 18.77 ms | — | 0.06× | 0.90× |
| `diff` | `unified50k` | 7.38 ms (diff) | 2.96 ms | 3.20 ms | — | 0.40× | 0.92× |
| `wc` | `log_lines` | 4.73 ms (wc) | 4.33 ms | 4.95 ms | — | 0.92× | 0.87× |
| `wc` | `log_chars` | 0.96 ms (wc) | 0.73 ms | 1.04 ms | — | 0.76× | 0.70× |
| `wc` | `tsv_words` | 16.76 ms (wc) | 2.07 ms | 2.29 ms | — | 0.12× | 0.90× |
| `sed` | `log_sub` | 55.22 ms (sed) | 14.51 ms | 5.99 ms | 222.24 ms | 0.26× | 2.42× |
| `sed` | `log_delete` | 51.82 ms (sed) | 13.41 ms | 6.95 ms | 224.82 ms | 0.26× | 1.93× |
| `sed` | `log_filter` | 42.69 ms (sed) | 13.41 ms | 7.05 ms | 141.52 ms | 0.31× | 1.90× |
| `sed` | `log_ere_multi` | 296.05 ms (sed) | 45.07 ms | 54.06 ms | — | 0.15× | 0.83× |
| `sort` | `lex_1t` | 140.88 ms (sort) | 152.38 ms | 49.33 ms | 29426.33 ms | 1.08× | 3.09× |
| `sort` | `numeric_1t` | 178.29 ms (sort) | 21.03 ms | 16.26 ms | 32251.85 ms | 0.12× | 1.29× |
| `sort` | `unique_1t` | 97.57 ms (sort) | 18.61 ms | 16.13 ms | 28348.72 ms | 0.19× | 1.15× |
| `sort` | `reverse_1t` | 99.28 ms (sort) | 19.49 ms | 14.62 ms | 28461.86 ms | 0.20× | 1.33× |
| `du` | `tree_sb_1t` | 12.44 ms (du) | 11.56 ms | 12.87 ms | — | 0.93× | 0.90× |
| `du` | `tree_sk_1t` | 13.68 ms (du) | 11.99 ms | 13.44 ms | — | 0.88× | 0.89× |
| `du` | `tree_b_1t` | 15.14 ms (du) | 16.53 ms | 16.96 ms | — | 1.09× | 0.97× |
| `hash` | `sha256_log50m` | 29.33 ms (sha256sum) | 146.49 ms | 25.37 ms | 326.62 ms | 4.99× | 5.77× |
| `hash` | `sha256_batch` | 62.89 ms (sha256sum) | 321.58 ms | 55.46 ms | 711.24 ms | 5.11× | 5.80× |
| `hash` | `blake3_log50m` | — (—) | 46.22 ms | 14.92 ms | — | — | 3.10× |
| `awk` | `tsv_sum` | 70.69 ms (gawk) | 8.18 ms | 19.25 ms | 86.79 ms | 0.12× | 0.42× |
| `awk` | `csv_errors` | 86.59 ms (gawk) | 6.22 ms | 31.03 ms | 157.42 ms | 0.07× | 0.20× |
