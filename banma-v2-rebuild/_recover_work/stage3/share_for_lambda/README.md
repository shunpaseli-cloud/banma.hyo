# ラムダ共有用

作成: 2027年1月1日

## 1. phase4_time_components.csv.gz
- 中身: 評価母集団 65,068行の、タイム系の素材と減量幅。
  - `pt_prev_margin`: 直前の完走出走の勝ち馬とのタイム差（秒）
  - `pt_best3_margin`: 直近3完走出走の勝ち馬とのタイム差の最小
  - `pt_prev_time`: 直前の完走タイム（秒）
  - `pt_best3_time`: 直近3完走出走の走破タイムの最小（秒）
  - `prev_start_moisture`, `prev_start_sled`: その直前出走時の水分と橇。補正タイムを学習期間だけで作り直すための素材
  - `red_kg`: 当該レースの減量幅（☆=10、△=20、なし=0）
- 結合キー: `(rid, umaban)`
- 期間: 2023年1月2日〜2026年12月21日
- 取得元: `data_ro/run_times_2022_2026.csv`, `data_ro/weight_reduction_marks.csv`（ラムダ提供）。馬名は許可ファイル `_zb_horses.pkl`。
- point-in-time: 各行の `date` より前の日付の完走出走だけを使用。`pt_prev_margin` はラムダの `prerace_time_features.prev_margin` と一致率 1.0（62,878行）。`pt_best3_margin` は `best3_margin` と一致率 0.9855。
- ラムダの `prev_adj_time` / `best3_adj_time` は補正係数が2023〜2024年推定で、2023年の行には将来期間が含まれうるため使っていない。
- 効果: タイム系・減量幅を加えた層別ルールは、選別期間で一度も候補を採用しなかった（全分割・全層で基準のまま）。単独の `NP_P3_rank_time_bag` は OOS連結 444的中（8.55%）/ 75.13% で、的中率は高いが回収率が低い。採用はしていない。

## 2. weight_reduction_marks_from_lambda.csv
- ラムダ提供の `weight_reduction_marks.csv` のコピー。結合キー `(rid, umaban)`。期間 2022年1月2日〜2027年1月2日。
- 禁止フラグ `lowj` とは一致しない別情報。
- 効果は上と同じ検証に含まれる。単独の効果は切り分けていない。
