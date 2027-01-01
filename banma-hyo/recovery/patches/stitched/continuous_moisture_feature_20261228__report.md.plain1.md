# ばん馬表 連続水分特徴と4バンド帯別モデルの比較検証（2026年12月28日）

作業場所: `/home/workdir/banma-hyo/validations/continuous_moisture_feature_20261228/`（隔離）。本番リポジトリと保護モデル3ファイルは読み取りのみ。push・デプロイなし。
再現: `python3 build_features.py && python3 run_continuous_moisture.py && python3 make_report.py`。

## 結論
- **連続水分特徴（C1・C2・C3）は、現行 `H_prev_all3` も4バンド帯別の B1 も上回らない。連続水分を帯分けせず入れる採用候補はなし。**
- **B1（4バンド同帯の馬別過去成績を追加）だけが、2025年内部検証・train・2026年test・通算のすべてで基準Aを上回った。** 通算 456→471的中（6.53%→6.75%）、回収率 89.21%→91.82%、0頭絡み 691→686。2026年test は 138→145的中、回収率 123.57%→128.45%（0頭絡みは 173→174 で +1）。2025年内部検証は 133→134的中。差はすべて再計算対象の ≤3歳 由来。
- C1（連続水分カーネル、h=1.0）は 2025年内部検証 134的中（+1）、train 319（+1）、2026年test 138（±0、回収率 124.73%、0頭絡み 169）、通算 457（+1）。改善は小さく、B1 には届かない。
- C2（傾き）は選定結果がほぼ基準と同じで、train 317（−1）、通算 455（−1）。交互作用を含む variant は2025年内部検証で基準を下回り選ばれなかった。
- B2（4バンド別に重みを学習）は強い正則化が選ばれ、基準とほぼ同じ（通算 +1的中、2026年test ±0）。
- C3（GBDT）は、どの特徴セットでも2025年内部検証で最良が α=0（基準のまま）だった。α>0 に限った参考候補も2025年内部検証ではすべて基準を下回る。帯分け one-hot と連続水分の純粋差も、GBDT では採用につながる差にならなかった。
- 注意: B1 の改善幅は通算 +15的中だが、2025年内部検証では +1的中にとどまる。前回の馬別×含水率4帯の調査でも、train で定義した馬別の帯適性は2026年にほとんど再現しなかった。B1 を採用候補として扱うなら、追加の前向き確認が望ましい。今回は本番へ反映していない。

## 現行モデルでの水分の使われ方
- `learnCore.js` の `featureVec` は、特徴 `est_moist` に **気象からの推定水分**（`estimateMoisture(date)`、無ければ1.6）を入れる。NAR公式の当日測定値ではない。過去走の水分帯 `same_moist_bucket_*` も同じ推定水分で、`moistBucket` は3分割（<1.5 / 1.5〜3 / ≥3）。表示用の4バンド（`selectionReason.js`、1.5 / 1.8 / 3.0）とは別。
- 交互作用: `moist_x_body = est_moist × 前走公式馬体重`、`moist_x_sled = est_moist × 橇重量`。この2つは馬ごとに変わるのでレース内順位に効く。`est_moist` 単体はレース内で全馬同値。
- モデル切替: `learnScore.js` の `modelFor` は、ゲート水分（公式実測 > v2保存値 > v1推定）が `learned_model_rain.json` の閾値 1.8% 以上なら雨モデル。≤3歳の y-signals p9（`learned_model_y_signals_p9.json`）は ≥3.0% で heavy 交互作用モデル（[x, x] の72列）、≥1.8% で雨モデル、それ以外は通常モデル。追加7信号の `wet_x_class_up` も ≥1.8% の判定を使う。
[19,507 chars — full output in outputs[2] (this session; oldest evicted); filter/slice in code instead of printing raw payloads]
| C3_cont_m | train_2023_2025 | 0 | 0 | +0 | 0 |
| C3_cont_m | test_2026 | 0 | 0 | +0 | 0 |
| C3_cont_m | all_2023_2026 | 0 | 0 | +0 | 0 |
| C3_cont_m_only | inner_val_2025 | 0 | 0 | +0 | 0 |
| C3_cont_m_only | train_2023_2025 | 0 | 0 | +0 | 0 |
| C3_cont_m_only | test_2026 | 0 | 0 | +0 | 0 |
| C3_cont_m_only | all_2023_2026 | 0 | 0 | +0 | 0 |
| C3_band4_onehot_only | inner_val_2025 | 0 | 0 | +0 | 0 |
| C3_band4_onehot_only | train_2023_2025 | 0 | 0 | +0 | 0 |
| C3_band4_onehot_only | test_2026 | 0 | 0 | +0 | 0 |
| C3_band4_onehot_only | all_2023_2026 | 0 | 0 | +0 | 0 |

## 保護確認
保護モデル3ファイルの sha256 は作業前後で一致し、既知の値とも一致:
- `learned_model.json` e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893（unchanged=True）
- `learned_model_y_signals_p9.json` 5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3（unchanged=True）
- `learned_model_rain.json` 470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b（unchanged=True）
照合した複製は pipeline_deploy_20261228 / proposal1_prod_20261227 / prev_weight_prod_deploy_20261228 の各 repo（計9ファイル、すべて unchanged）。

## ファイル
- `build_features.py`: 連続水分・4バンド特徴の構築（発走前）
- `run_continuous_moisture.py`: 学習・選定・評価
- `make_report.py`: 本レポート生成
- `engine.py`: 基準 H_prev_all3 の再計算エンジン（前回検証から複製）
- `candidate_metrics.csv`: 全候補の期間×3層別＋合計の成績、AUC
- `auc_by_candidate.csv`: AUC とレース内ペア一致率
- `selection_search_inner_val2025.csv`: 2025年内部検証での全探索点
- `race_boxes_by_candidate.csv`: レース別BOX・的中・払戻
- `race_diffs_vs_base.csv`: レース別の基準との差
- `race_diff_summary_vs_base.csv`: 基準との得失集計
- `protected_before.json / protected_after.json`: 保護ファイルの sha256
- `run.log`: 実行ログ