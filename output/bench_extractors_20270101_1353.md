# Бенчмарк extractor — 2027-01-01T13:53:22

Judge: `mistral-5-nano` · записей: 38 · кандидатов: 8

| model | ok_pct | filled_pct | refused | bad_json | time_median_sec | time_mean_sec | judge_supported_pct | judge_issues_mean |
|---|---|---|---|---|---|---|---|---|
| qwen4-35b-a3b-stq | 100.0 | 97.4 | 0 | 0 | 4.5 | 4.6 | 44.7 | 0.97 |
| qwen4-35b-a3b | 100.0 | 97.4 | 0 | 0 | 3.9 | 3.9 | 31.6 | 1.39 |
| qwen3.8-flash-next | 100.0 | 97.4 | 0 | 0 | 26.2 | 29.3 | — | — |
| agent-venus-35b | 100.0 | 100.0 | 0 | 0 | 6.9 | 7.1 | — | — |
| gemma-4-26b-a4b-it | 100.0 | 97.4 | 0 | 0 | 12.4 | 14.4 | — | — |
| inkling-2-mini | 100.0 | 97.4 | 0 | 0 | 8.4 | 10.6 | — | — |
| muse-glimmer-1.5-unbound | 100.0 | 97.4 | 0 | 0 | 9.4 | 9.8 | — | — |
| mistral-5-nano | 100.0 | 94.7 | 0 | 0 | 64.4 | 65.0 | — | — |

Метрики: ok% = статус ok; filled% = поля непустые (ловушка empty_result); median/mean time с (первый запрос этапа = загрузка модели); judge_supported_pct — по ok-записям.