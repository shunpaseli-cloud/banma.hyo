
## リーク確認・保護ファイル
- 2025-01-01以降の着順・目的変数・三連単配当をスクランブルして全R系統モデルを再学習 → 2025年前の Y N/R/H 生スコア最大差 0.0（9モデル）、O 生スコア最大差 0.0（7モデル）、2025年前の全63モデル×S2あり/なし BOX 450,576行で不一致 0件、選定期間の成績・勝者も完全一致。スクランブルにより2025年以降の予測は大きく変化（スクランブルが有効であることの確認）。`outputs/leak_check.json`（all_pass=true）。
- 保護3ファイル sha256（`sel_pick_deploy_20261217/repo/frontend/src/data/`）は作業前後で完全一致: learned_model.json `e657cd39…3893`、learned_model_y_signals_p9.json `5194e13b…1ca3`、learned_model_rain.json `470165d1…255b`（`outputs/protected_before.txt` / `protected_after.txt`）。

## ファイル
- レポート: `/home/workdir/banma-hyo/validations/selpick_r_series_20261220/report.md`
- 集計: `outputs/summary.json`、`candidates_table.csv`、`per_race_all.csv`、`selection.json`、`eval_results.json`、`leak_check.json`
- 図: `outputs/selpick_r_series_chart.png`
- 事前登録: `scripts/preregistration.json`（候補採点前に作成）
