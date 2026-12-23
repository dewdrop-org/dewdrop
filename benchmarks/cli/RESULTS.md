# Dewdrop CLI Tools Benchmark Results

Corpus: `cli-suite-corpus-v3` · Runs: `7` (pinned CPU `4`), `LC_ALL=C`, upfront SHA-256 stdout + exit-code parity gate · Total Dewdrop build: `546.3 ms`.

| Lane | Workload | System Rival | Dewdrop (`dw*`) | Blood (`b*`) | UltraLang (`ultra*`) | Dew / Rival | Dew / Blood |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `grep` | `log_count` | 5.32 ms (rg) | 11.70 ms | 4.12 ms | 133.59 ms | 2.20× | 2.84× |
| `grep` | `tree_count` | 59.69 ms (rg) | 44.39 ms | 34.22 ms | — | 0.74× | 1.30× |
| `fd` | `tree_ext` | 10.61 ms (fd) | 3.56 ms | 3.86 ms | — | 0.34× | 0.92× |
| `fd` | `tree_match` | 10.45 ms (fd) | 3.45 ms | 3.74 ms | — | 0.33× | 0.92× |
| `jq` | `ndjson_levels` | 171.91 ms (jq) | 17.53 ms | 18.90 ms | 427.79 ms | 0.10× | 0.93× |
| `jq` | `ndjson_select` | 207.95 ms (jq) | 20.30 ms | 21.40 ms | — | 0.10× | 0.95× |
| `jq` | `json_array_select` | 288.42 ms (jq) | 16.57 ms | 18.63 ms | — | 0.06× | 0.89× |
| `diff` | `unified50k` | 7.30 ms (diff) | 2.94 ms | 2.83 ms | — | 0.40× | 1.04× |
| `wc` | `log_lines` | 4.62 ms (wc) | 4.12 ms | 4.70 ms | — | 0.89× | 0.88× |
| `wc` | `log_chars` | 1.00 ms (wc) | 0.72 ms | 1.10 ms | — | 0.72× | 0.65× |
| `wc` | `tsv_words` | 16.93 ms (wc) | 2.22 ms | 2.63 ms | — | 0.13× | 0.84× |
| `sed` | `log_sub` | 54.86 ms (sed) | 15.20 ms | 5.97 ms | 237.35 ms | 0.28× | 2.55× |
| `sed` | `log_delete` | 52.58 ms (sed) | 13.43 ms | 6.31 ms | 233.77 ms | 0.26× | 2.13× |
| `sed` | `log_filter` | 40.58 ms (sed) | 12.59 ms | 6.23 ms | 140.64 ms | 0.31× | 2.02× |
| `sed` | `log_ere_multi` | 301.16 ms (sed) | 44.55 ms | 54.45 ms | — | 0.15× | 0.82× |
| `sort` | `lex_1t` | 137.72 ms (sort) | 133.66 ms | 44.64 ms | 28751.57 ms | 0.97× | 2.99× |
| `sort` | `numeric_1t` | 179.81 ms (sort) | 20.06 ms | 15.79 ms | 28358.81 ms | 0.11× | 1.27× |
| `sort` | `unique_1t` | 101.57 ms (sort) | 18.42 ms | 15.67 ms | 28263.52 ms | 0.18× | 1.18× |
| `sort` | `reverse_1t` | 102.78 ms (sort) | 19.72 ms | 14.06 ms | 28352.61 ms | 0.19× | 1.40× |
| `du` | `tree_sb_1t` | 12.87 ms (du) | 12.64 ms | 13.13 ms | — | 0.98× | 0.96× |
| `du` | `tree_sk_1t` | 13.02 ms (du) | 11.77 ms | 12.92 ms | — | 0.90× | 0.91× |
| `du` | `tree_b_1t` | 12.97 ms (du) | 11.75 ms | 13.08 ms | — | 0.91× | 0.90× |
| `hash` | `sha256_log50m` | 27.78 ms (sha256sum) | 142.77 ms | 24.40 ms | 324.46 ms | 5.14× | 5.85× |
| `hash` | `sha256_batch` | 59.46 ms (sha256sum) | 321.94 ms | 53.33 ms | 713.22 ms | 5.41× | 6.04× |
| `hash` | `blake3_log50m` | — (—) | 45.27 ms | 14.14 ms | — | — | 3.20× |
| `awk` | `tsv_sum` | 64.08 ms (gawk) | 7.81 ms | 18.83 ms | 81.32 ms | 0.12× | 0.41× |
| `awk` | `csv_errors` | 86.95 ms (gawk) | 5.92 ms | 31.28 ms | 158.64 ms | 0.07× | 0.19× |
