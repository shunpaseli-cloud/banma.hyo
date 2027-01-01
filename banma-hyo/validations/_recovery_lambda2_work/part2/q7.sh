cd /workspace/banma-hyo/validations/_recovery_lambda2_work/part2/calls
grep -oh "b_runner_prerace_attrs_2019_2026_v2.csv[^)]\{0,200\}" 0*_TS.txt | sort | uniq -c | head
echo ===
grep -oh "race_dataset.csv[^\n]\{0,160\}" 00{113..430}_TS.txt | sort | uniq -c | head
echo ===
grep -oh "a_history_2019_2022_v2.csv[^\n]\{0,160\}" 00{113..430}_TS.txt | sort | uniq -c | head
echo ===
grep -oh "_baseline_race.csv[^\n]\{0,120\}" 00{113..430}_TS.txt | sort | uniq -c | head
ls /workspace/banma-hyo/data_dig_lambda2/official/cache | head -3; ls /workspace/banma_confidence_backtest_2023_2026/cache | grep races | wc -l; ls /workspace/banma_relative_weight_2024_2025/cache | grep races | wc -l; ls /workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/official/cache
