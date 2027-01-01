=== coverage.json ===
{
 "dataset races_pre.csv": "2026-12-14",
 "Y 29+ex features horse_arrays.npz (horse_index.csv)": "2026-11-07",
 "kit races.csv (O/G eval, class_up z, pred_prevday_moisture)": "2026-11-07",
 "race_targets.json (Y labels)": "20261107",
 "anauma horse_rows.json (JS 29-feature dump)": "2026-11-07",
 "card features.json (O 17 features)": "2026-11-08",
 "canonical_races.json (JS featurizer input)": "2026-11-07",
 "moisture_sources.npz (LAG/S2/OWNTR) rows": 78909,
 "horse_index rows": 78909
}
=== lsRes stdout ===
=== PROTECTED FILES ===
877b650d3f340d403ad61667c415c8ee2f1967e76a928466ee31d4436edb55a5  /workspace/banma-comments-baseline/learned_model.json
877b650d3f340d403ad61667c415c8ee2f1967e76a928466ee31d4436edb55a5  /workspace/banma_box4_analysis/recovered/data/learned_model.json
f50896e88bffe77475904d32d12280178b150f6c3cc18a5eeea5ad71dc57250f  /workspace/banma-nearest-confidence/baseline/learned_model.json
c86bafb1d79947e369a1651b73f4d6cac1ddec33d28c79aefaea8c407c38fc5a  /workspace/banma-table-restore/baseline/learned_model.json
877b650d3f340d403ad61667c415c8ee2f1967e76a928466ee31d4436edb55a5  /workspace/banma_confidence_backtest_2023_2026/engine/data/learned_model.json
e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893  /workspace/banma_weights/learned_model.json
877b650d3f340d403ad61667c415c8ee2f1967e76a928466ee31d4436edb55a5  /workspace/banma_confidence_formula_audit/frozen_models/learned_model.json
877b650d3f340d403ad61667c415c8ee2f1967e76a928466ee31d4436edb55a5  /workspace/banma_confidence_box4_gt08/engine/data/learned_model.json
470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b  /workspace/banma_box4_analysis/recovered/data/learned_model_rain.json
470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b  /workspace/banma_confidence_backtest_2023_2026/engine/data/learned_model_rain.json
470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b  /workspace/banma_confidence_formula_audit/frozen_models/learned_model_rain.json
470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b  /workspace/banma_confidence_box4_gt08/engine/data/learned_model_rain.json
=== DATASET 2023_20261214 ===
total 52712
drwxr-xr-x 5 box box     4096 Dec 14 23:52 .
drwxr-xr-x 4 box box     4096 Dec 14 23:02 ..
-rw-r--r-- 1 box box     5684 Dec 14 23:52 README.md
-rw-r--r-- 1 box box 18665181 Dec 14 23:49 entries_pre.csv
-rw-r--r-- 1 box box 10833661 Dec 14 23:49 entries_raceday_bodyweight.csv
-rw-r--r-- 1 box box  3788935 Dec 14 23:49 labels_payouts.csv
-rw-r--r-- 1 box box  3783857 Dec 14 23:49 labels_results_horse.csv
-rw-r--r-- 1 box box   427570 Dec 14 23:49 labels_results_race.csv
-rw-r--r-- 1 box box   179978 Dec 14 23:49 labels_trifecta_payouts_kitformat.csv
-rw-r--r-- 1 box box  9474946 Dec 14 23:49 market_BANNED_for_features.csv
-rw-r--r-- 1 box box  1725533 Dec 14 23:49 race_moisture_official.csv
-rw-r--r-- 1 box box  3873155 Dec 14 23:49 races_pre.csv
drwxr-xr-x 5 box box     4096 Dec 14 23:02 raw
drwxr-xr-x 2 box box     4096 Dec 14 23:52 scripts
-rw-r--r-- 1 box box     9675 Dec 14 23:52 validation_final.json
-rw-r--r-- 1 box box     7286 Dec 14 23:48 validation_report.json
-rw-r--r-- 1 box box  1156121 Dec 14 23:49 weather_prerace_jma.csv
drwxr-xr-x 2 box box     4096 Dec 14 23:46 work
=== SEASONAL V3 ===
total 44
drwxr-xr-x    4 box box  4096 Dec 14 23:08 .
drwxr-xr-x. 219 box box 20480 Dec 15 08:56 ..
drwxr-xr-x    2 box box  4096 Dec 14 23:08 outputs
-rw-r--r--    1 box box  2541 Dec 14 23:03 preregistration.json
-rw-r--r--    1 box box    87 Dec 14 23:03 preregistration.sha256
-rw-r--r--    1 box box  1387 Dec 14 23:08 report.md
drwxr-xr-x    2 box box  4096 Dec 14 23:08 scripts
=== VALIDATIONS ===
total 72
drwxr-xr-x 12 box box 4096 Dec 20 06:40 .
drwxr-xr-x 10 box box 4096 Dec 13 21:58 ..
drwxr-xr-x  4 box box 4096 Dec 13 21:56 2way_combo_20261213
-rw-r--r--  1 box box 5874 Dec 13 22:02 benchmark.py
-rw-r--r--  1 box box 2439 Dec 13 22:11 benchmark_result.json
drwxr-xr-x  4 box box 4096 Dec 15 04:56 composite_rule_20261215
drwxr-xr-x  4 box box 4096 Dec 15 08:57 composite_rule_roi05_20261215
drwxr-xr-x  4 box box 4096 Dec 17 21:04 extended_training_20261217
drwxr-xr-x  5 box box 4096 Dec 15 09:04 losing_streak_20261215
drwxr-xr-x  4 box box 4096 Dec 17 21:15 o_normal_analysis_20261217
drwxr-xr-x 12 box box 4096 Dec 20 04:26 predictions_20261219_21
-rw-r--r--  1 box box   68 Dec 13 21:53 repo_data_before.sha
-rw-r--r--  1 box box   68 Dec 13 21:53 repo_status_before.sha
drwxr-xr-x  5 box box 4096 Dec 17 21:17 sel_pick_deploy_20261217
-rw-r--r--  1 box box  224 Dec 13 22:13 test_run_20261213.txt
drwxr-xr-x  4 box box 4096 Dec 20 06:40 v3_replay_20261108_1214
drwxr-xr-x  4 box box 4096 Dec 13 22:08 v3_weight_sweep_20261213