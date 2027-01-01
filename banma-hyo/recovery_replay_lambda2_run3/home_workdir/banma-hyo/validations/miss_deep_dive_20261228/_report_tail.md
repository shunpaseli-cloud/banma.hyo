
### 判定

| ゲート | 2026年テスト 的中率 / 回収率（基準 7.90% / 123.57%） | 維持率 | 2026年 CI（的中率・回収率） | 判定 |
|---|---|---:|---|---|
| 単一: 上位3頭占有率 > 0.6867 | 8.40% / 136.53% | 49.1% | 的中率 −0.81〜+1.81pt、回収率 −28.38〜+70.85pt（レース単位） | 点推定は改善だが未確定。`≥4歳平場` 2026年は悪化（10.00%→9.43%、84.85%→66.39%）。採用見送り |
| **2条件: 上位3頭占有率 > 0.6583 かつ 1位−2位差 < 1.0448SD** | **9.09% / 156.02%** | **51.0%** | 的中率 +0.05〜+2.49pt（レース単位）、−0.08〜+2.39pt（日別）。回収率 −8.07〜+86.25pt、−11.67〜+96.43pt | 点推定は両指標改善、全期間では両CI 0超え。ただし2026年の回収率CIは0をまたぐ。**本番反映は保留、前向き確認候補** |
| 本番推奨ゲート（近似） | 8.03% / 131.51% | 25.0% | 的中率 −2.03〜+2.35pt、回収率 −59.51〜+67.57pt | 維持率が低く、改善は未確定 |
| 参考: 維持率70%以上の2条件 | 8.61% / 144.93% | 76.5% | 回収率 +7.19〜+38.62pt（レース単位） | 副次候補。2025年で維持率条件を後付けして選んだため主判定外。前向き確認向き |

- 2条件ゲートは購入レースを約半分に絞るため、見送った側に2026年テストで的中57R（見送り側の回収率89.79%）、全期間で161R（66.59%）が残る。的中数そのものは減る（2026年 138→81、全期間 456→295）。「的中率と回収率」を購入レースあたりで上げる代わりに、拾える的中の総数は減る点に注意。
- 層別では、2条件ゲートの `≥4歳平場` 2026年は的中率 10.00%→10.67% だが回収率 84.85%→83.30% とほぼ横ばい。改善の中心は `≤3歳`（2026年 6.42%→8.03%、155.66%→215.96%）。

## 保護ファイル確認

- 保護モデル3ファイルを含む `learned_model*.json` 102ファイルの sha256 を作業開始前（`protected_before.txt`）と完了後（`protected_after_final.txt`）で比較し、全件一致。
- `learned_model.json`: `e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893`（17コピー全て一致）
- `learned_model_y_signals_p9.json`: `5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3`（17コピー全て一致）
- `learned_model_rain.json`: `470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b`（17コピー全て一致）
- 本番への反映は行っていない。

## ファイル

- 本レポート: `/home/workdir/banma-hyo/validations/miss_deep_dive_20261228/report.md`
- テーマ1: `t1_involvement_breakdown.csv`, `t1_by_year.csv`
- テーマ2: `t2_race_factors_train_test.csv`, `t2_box_horse_factors_train_test.csv`, `t2_failed_box_finish_dist.csv`, `t2_box_rank_fail_rate.csv`
- テーマ3: `t3_intruder_types.csv`, `t3_race_type_presence.csv`, `t3_D_flags_vs_base.csv`, `t3_intruder_rank_dist.csv`, `t3b_contrib_decomposition.csv`, `t3b_contrib_pivot.csv`, `t3b_feature_gap_vs_box.csv`
- テーマ4: `t4_single_candidates_learn.csv`, `t4_pair_candidates_learn.csv`, `t4_selection.json`, `t4_gate_metrics_by_period_layer.csv`, `t4_gate_bootstrap.csv`
- スクリプト: `build_dataset.py`, `build_dataset2.py`, `analyze_123.py`, `t3b_contrib.py`, `t3b_features.py`, `t4_gates.py`, `t4_eval.py`, `make_report.py`
