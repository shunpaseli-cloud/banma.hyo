# 重賞用候補 P4_basebag+P3rank（最終学習・固定）

固定日: 2027年1月1日

## 定義
- `P4_basebag+P3rank` = `NP_P2_base_bag` と `NP_P3_rank_bag` の、それぞれレース内順位百分位の等重み平均（`experiments/phase4_rules.py`）。
- `NP_P2_base_bag`: top3 分類（CatBoostClassifier）、追加特徴なし。
- `NP_P3_rank_bag`: YetiRank（CatBoostRanker）、追加特徴 = Phase 2 追加特徴 28列 + Phase 3 追加特徴 15列（直接対決 h2h_*、sled_per_bw、sled_vs_first、sled_vs_prior_max、sled_per_age とレース内相対）。
- どちらも `p_*` とその派生列（19列）を除去。
- 各バッグはシードごとにレース内順位百分位にしてから5シード平均。その後もう一度レース内順位百分位にして平均する。
- 上位3頭の並び: スコア降順、同点は馬番昇順。

## 学習設定（既存の固定候補と同じ）
- 学習期間: 2023年1月2日〜2026年12月21日（65,068行、6,979R）
- CatBoost 2スレッド、シード 42/7/123/2024/99
- depth 4、learning_rate 0.05、iterations 800、l2_leaf_reg 5.0

## ファイル
- `NP_P2_base_bag_seed*.cbm`, `NP_P2_base_bag_preprocessor.pkl`
- `NP_P3_rank_bag_seed*.cbm`, `NP_P3_rank_bag_preprocessor.pkl`
- `model_meta.json`: 学習期間、シード、除去列、特徴量
- `train_graded_cand.py`: 最終学習（final）と分割の再現確認（repro）
- `graded_features.py`: 前向き特徴量に Phase 3 追加特徴を point-in-time で付ける（対象日当日の結果は使わない）
- `repro_check.json`, `repro_split_scores.csv.gz`: 再現確認の結果
- 予測スクリプト: `experiments/run_graded_cand.py <YYYYMMDD>`

## 使い方
```
cd /home/workdir/banma-v2-rebuild/experiments
../.venv/bin/python run_graded_cand.py 20270102
```
- 前向き特徴量 `outputs/forward_features.csv.gz` にその日の行が必要（`rebuild_features.py` で作成）。
- 出力: `share_for_lambda/daily_<YYYYMMDD>/box_p4_graded.csv`（重賞ごとに `P4_basebag+P3rank` と `NP_blend` の2行。重賞0Rなら見出しのみ）
- 出力: `experiments/outputs/forward_pred_graded_cand_<YYYYMMDD>.csv`（その日の全馬スコア）
- NP_blend の行は `outputs/forward_pred_<YYYYMMDD>.csv`（無ければ `outputs/forward_predictions_all.csv` のその日の行）の重賞上位3頭。
- 既存ファイルは上書きしない。同じ内容なら変更なし、違う内容なら `*_new_<時刻>.csv` に保存して終了コード3。

## 注意
- 層（重賞）は前向き特徴量の `layer` 列。レース名に「第N回」と重賞名があり「まであと」を含まない場合に重賞（`rebuild_features.py` の is_graded）。

## 再現確認（2027年1月1日）
Phase 4 と同じ手順で Split2 テスト2026年後半 と Split1 テスト2026年 を学習し直し、`frozen_candidate/phase4_scores.csv.gz` の `P4_basebag+P3rank` と比べた。

| 分割 | 行 | スコア一致 | 上位3頭の組一致 | 上位3頭の並び一致 | 全順位一致 | 重賞の上位3頭一致 |
|---|---:|---:|---:|---:|---:|---:|
| Split2 テスト2026年後半 | 8,647 | 8,617（99.653%） | 895/895R | 895/895R | 892/895R | 12/12R |
| Split1 テスト2026年 | 16,443 | 16,389（99.672%） | 1,747/1,747R | 1,747/1,747R | 1,742/1,747R | 25/25R |

スコアと4位以下の並びの不一致は、ごく一部のレースで同点の扱いが違うことによる。上位3頭には影響していない。
最終学習した `NP_P2_base_bag` は、既存の固定候補の同名モデルと予測値が完全一致（5シードとも最大差 0）。ファイルのバイト差は保存時刻のみ。
Phase 3 追加特徴は、履歴期間で作り直すと Phase 3 学習テーブルと全列一致（100%）。
詳細: `repro_check.json`, `repro_check_detail.json`。

## 1月2日
R08 帯広記念: `P4_basebag+P3rank` 5-3-4、`NP_blend` 5-3-4（予測順位の順）。
