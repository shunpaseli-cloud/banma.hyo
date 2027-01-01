# 1月2日 発走前予測（固定候補）

- 作成: 2027年1月1日（日本時間）。発走前情報のみ（前走公式馬体重、前走・前開催日の公表水分を含む。当日オッズ・人気・当日馬体重・当該レース水分は不使用）。
- 前向き期間は Split 2 の選別結果を使うため、P4_layer_rule は全層で基準（NP_P2_gate のブレンド）のままになる。よって P4_layer_rule と NP_P2_gate の前向き予測は同一。
- `horse_scores.csv`: 馬ごとのスコア（レース内正規化、1.0が最上位）と順位。全115頭。元は `experiments/outputs/forward_predictions_all.csv`（水分反映のv2）。
- `box.csv`: レースごとの三連単3頭BOX。
