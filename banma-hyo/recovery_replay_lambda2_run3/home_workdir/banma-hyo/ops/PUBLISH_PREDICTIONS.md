

## 雨帯合議BOX（2027年1月1日 19:37 ユーザー承認「本番に反映して」）
朝の保存（run_prod_prediction_save.sh）は、重賞差し替え（graded_p4_apply.py）の後に ops/prod/consensus_rain_apply.py を実行し、
shadow_records/prod/<YYYYMMDD>/consensus_rain_boxes.csv と consensus_rain_manifest.json を新しく書く。同時に、今のやり方のBOXを影 shadow_records/shadow_current_prod/<YYYYMMDD>/ に保存する。
- **公開するBOXは consensus_rain_boxes.csv の box 列（並び順は box_source=consensus_r1 のレースなら r1_order）。** graded_p4_boxes.csv より優先する。重賞行は graded_p4_boxes.csv と同じ値が入っている。
- box_source=consensus_r1 かつ changed=1 のレースは、rows.json の selection_meta.top3・box_horses・tickets を r1_order の3頭に置き換え、selection_meta.consensus_rain（mark: 雨帯合議BOX）を付け、コラムを COMMENT_BRIEF.md の型で書き直す（冒頭に【雨帯の合議BOX】）。自信度・推奨・軸は本番のまま。手本: validations/consensus_rain_prod_20270101/apply_0102_consensus.py。
- consensus_rain_boxes.csv が無い日は graded_p4_boxes.csv（それも無ければ rows.json）のまま。
- 設定 ops/prod/consensus_rain_prod.json の enabled=false（または層が disabled_layers）なら、その分は本番アプリのBOXのまま記録される（夜の精算でロールバック条件を満たすと自動で書き換わる）。
