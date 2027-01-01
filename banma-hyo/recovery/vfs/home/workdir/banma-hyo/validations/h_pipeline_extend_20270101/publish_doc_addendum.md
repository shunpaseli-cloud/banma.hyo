

## 静的H（11月7日凍結モデル）への切り替え（1月1日 21時台追記、ラムダ）

- 設定: `ops/prod/h_static_prod.json`。`enabled`（既定 false）と `variant`（"B" または "C"）。
  - B: 乾き（水分<1.8）=F1（H基準）、雨帯（1.8〜2.9）=合議R1、重い（≥3.0）=H、重賞=再建P4＋メムロボブサップ固定。
  - C: B と同じで雨帯も H。
- 朝の生成は `ops/run_prod_prediction_save.sh` が consensus_rain_apply のあとに `ops/h_daily/run_h_daily.py`（H点数）→ `ops/prod/h_static_apply.py`（BOX決定）を実行する。
  - enabled=false の間は `h_static_boxes.csv` の box は現行 cur_box のまま。B/C は影として記録するだけ。
  - enabled=true で失敗したときだけ RC=13 で止まる。
- 公開する BOX: enabled=true のときは `shadow_records/prod/<日付>/h_static_boxes.csv` の `box` 列を最終BOXとする。
- ≥4歳平場の H 点数は `ops/h_daily/out/<日付>/age4flat_scores.csv`（ラムダ2の O_H50＋class_up）を使う。無いときは本番コードで代替し、manifest に `prod_code_substitute` と記録する。
  - 注意: 当日の水分yhatで朝に再計算する処理はまだ自動化していない。
- 夜の精算: `settle.py` が shadow_h_static_B / shadow_h_static_C を記録する。enabled=true のときは本番に box 列を使い、shadow_pre_h_static（切り替え前BOX）も記録する。
- 戻し方:
  1. `h_static_prod.json` の enabled を false にする（次回の生成から従来どおり）。
  2. スクリプトを丸ごと戻すときは `ops/backup_h_static_20270102/` から run_prod_prediction_save.sh・settle.py（prod_settle.py）・PUBLISH_PREDICTIONS.md を戻し、SHA256SUMS で確かめる。
  3. 発走後の差し替えは絶対にしない。
