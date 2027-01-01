# 固定候補 P4_layer_rule

固定日: 2027年1月1日

## 中身
- `p_*` とその派生列（19列）を除いたモデル。
- 基準は除去後に再構成した Phase 2 ゲート。除去後は全分割の選別期間でブレンド（`NP_P2_base_bag` と `NP_P2_rank_feat_bag` のレース内順位百分位の等重み平均）が選ばれた。
- 事前登録した層別ルール `P4_layer_rule` は、選別期間のその層で `P4_basebag+P3rank` が基準を的中率・参考回収率とも上回った層だけ候補に差し替える。
- 前向き期間に使う分割は Split 2（選別2026年前半）。この分割では全層が基準のままなので、前向きの予測は `NP_blend` と同じ。
- 最終モデルは 2023年1月2日〜2026年12月21日で学習。CatBoost 2スレッド、シード 42/7/123/2024/99。

## ファイル
- `NP_P2_base_bag_seed*.cbm`, `NP_P2_base_bag_preprocessor.pkl`
- `NP_P2_rank_feat_bag_seed*.cbm`, `NP_P2_rank_feat_bag_preprocessor.pkl`
- `model_meta.json`: 学習期間、シード、除去列
- `phase4_scores.csv.gz`: 各分割のスコア
- `phase4_gate_choices.json`, `phase4_layer_rule_choices.json`

## 成績（OOS連結 5,191R）
393的中（7.57%）/ 参考回収率 92.66% / 0頭絡み 388R。
Phase 2 最良 367（7.07%）/ 86.12% / 398R。本番 362（6.97%）/ 96.59% / 532R。

注意: Split 2 テスト2026年後半では 65的中（7.26%）/ 95.69% で、Phase 2 最良の 73（8.16%）/ 119.57% を下回る。全カットで安定して上回ってはいない。
