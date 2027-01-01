# shadow_rule.py の使い方

層別ハイブリッド（≤3歳＝本番アプリの保存BOX、≥4歳平場と重賞＝再建 P4_layer_rule の毎日のBOX）を作る。

    python3 shadow_rule.py 2027-01-02 [--prod-dir DIR] [--p4 PATH] [--out DIR]

- 出力: shadow_out/<YYYYMMDD>/boxes.csv, boxes.json（既定）。既存の出力先には書かない。このフォルダの外は拒否。
- 本番の保存 shadow_records/prod/<date>/ が無い日は、prod_backfill_20261228_30、_dryrun/prod、_dryrun/live_test_20270101/prod の順に探す。
- 再建は share_for_lambda/daily_<YYYYMMDD>/box.csv、無ければ experiments/outputs/forward_predictions_all.csv。
- 入力が無ければ missing_input を出して終了コード2。
- 注意: 本番側は本番アプリの予想で、検証基準 H_prev_all3 とは別物。
