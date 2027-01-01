# Phase 1 データ監査・リーク検査レポート

作成: 2026年12月28日（日本時間）／スクリプト: `experiments/audit_data.py`／明細: `experiments/outputs/audit_results.json`, `experiments/outputs/audit_column_classification.csv`

## 1. 結論
- 許可された読み取り専用6ファイルは、レースキー `rid`（6,979R）と馬キー（`rid`, `umaban`）で整合しており、期間はすべて2023年1月2日〜2026年12月21日（583開催日）。
- 馬の累積成績・前走情報・前走公式馬体重・騎手累積成績・相手関係は、実データ検証で「当該レースを含まない strict point-in-time」であることを確認した。
- 当該レースの馬場水分は出典が「NAR公式 status=final」等で、発走前公表値か確定後の値かを本データだけでは確認できないため**要注意として除外**し、同日1つ前のレースの水分・前開催日平均水分のみを採用した。
- 現行本番 `H_prev_all3` のスコア・順位・オーバーレイ・BOX由来の列は、ベンチマーク評価専用とし、ゼロベース特徴量には一切入れていない。

## 2. ファイル形状・期間・結合整合性

| ファイル | 行数 | 列数 | 期間 | 開催日数 | レース数 | キー重複 |
|---|---|---|---|---|---|---|
| `_baseline_race.csv` | 6,979 | 12 | 2023年1月2日〜2026年12月21日 | 583 | 6,979 | ― |
| `_baseline_horse_scores.csv` | 65,068 | 9 | 同上 | 583 | 6,979 | (`rid`,`umaban`) 0 |
| `_race_features.pkl` | 6,979 | 78 | 同上 | 583 | 6,979 | ― |
| `_horses.pkl` | 65,068 | 104 | 同上 | 583 | 6,979 | 0 |
| `_starts_features.pkl` | 65,063 | 83 | 同上 | 583 | 6,979 | 0 |
| `_zb_horses.pkl` | 65,063 | 234 | 同上 | 583 | 6,979 | 0 |

結合チェック（実測）:
- `_baseline_race.rid` ＝ `_baseline_horse_scores.rid` ＝ `_race_features.rid`（完全一致）
- `_baseline_horse_scores` のキー ＝ `_horses` のキー（完全一致）、score一致率 1.0、finish一致率 1.0
- `_zb_horses` ⊂ `_horses`、`_starts_features` のキー ＝ `_zb_horses` のキー（完全一致）
- `_zb_horses` と `_horses` の共通列で不一致のある列: なし。層（layer）一致率 1.0
- `_horses` にあって `_zb_horses` にない5行: 2026年11月23日R04 4番、2026年11月30日R10 3番・10番、2026年12月4日R08 2番、2026年12月5日R09 1番。いずれも馬名・特徴量・着順が欠損（うち2件は本番BOXに含まれていた）。評価母集団（本番と同じ65,068行）には残し、特徴量は欠損として扱う。

年別レース数: 2023年 1,788R／2024年 1,788R／2025年 1,656R／2026年 1,747R。層別（通算）: ≤3歳 3,946R／≥4歳平場 2,927R／重賞 106R。

欠損: 着順欠損 454行（競走中止 did_not_finish 335、失格 disqualified 96、dnf 18、情報なし 5）。`prev_margin_sec` は全欠損（使用不可）。`sex` 欠損 2,063行。`prev_bw` 欠損率 2.96%。当該レース水分の欠損は2026年の35R。

## 3. カラム3分類（棚卸し）

| ファイル | 安全 | 要注意 | 禁止 |
|---|---|---|---|
| `_baseline_race.csv` | 4 | 0 | 8 |
| `_baseline_horse_scores.csv` | 4 | 0 | 5 |
| `_race_features.pkl` | 15 | 4 | 59 |
| `_horses.pkl` | 72 | 9 | 23 |
| `_starts_features.pkl` | 71 | 4 | 8 |
| `_zb_horses.pkl` | 196 | 15 | 23 |

### 禁止（特徴量に使わない）
- 現行本番由来: `score`, `model_rank`, `rank`, `sd_race`, `mem`, `mem_s`, `in_box`, `lowj`, `modeled`, `box`, `prod_reco`、および本番スコア/BOXに依存するレース特徴（`sd`, `gap12_sd`〜`gap36_sd`, `top3_vs_rest_sd`, `entropy`, `top3_mass`, `box_*`, `axis_*`, `race_mem`, `axis_rank_is_box`, `out_prevbad_n`）
- 当日計量馬体重: `bw_today`, `bw_today_ref`
- 発走後情報: `finish`, `status`, `top3`, `win`, `is_top3`, `is_win`, `fin_eff`, `finished`, `fin_score`, `bucket3`, `placed`, `cat`, `trifecta_pay`, `tri_yen`, `pays`, `top3set`, `hit`, `pay`, `zero`, `deadheat`, `k`, `k_placed`, `n_placed`, `archetype`, `archetype_code`（外れ分析の類型で本番順位と結果から作成）
- 期間フラグ（評価用）: `p_train2325`, `p_learn2324`, `p_val2025`, `p_test2026`, `p_check`

### 要注意（除外）
- 当該レースの馬場水分 `moisture` と、それに依存する `band`, `moist_diff`（＝当該水分−前走水分）, `moist_absdiff`, `band_changed`, `band_fit_diff`, `band_n_cur`, `band_top3_cur`, `moist_absdiff_race`, `moist_jump_intraday`, `moist_jump_prevday`、およびそれらのレース内相対化列
- `_starts_features` の `abs_b`, `abs_side`（意味が特定できない区分のため未使用）
- `prev_margin_sec`（全欠損）

### 安全（発走前既知）
出走表情報（年齢・性別・馬番・頭数・レース番号・橇重量・層）、馬の過去成績（通算・直近5走・直近4走・連勝/連続複勝・フォーム傾き）、前走情報（前走着順・前走出走頭数・前走DNF・前走橇・前走水分・前走相手強度・間隔日数）、前走公式馬体重と前走からの増減、騎手・馬×騎手ペアの過去成績（当日より前まで）、相手関係（同レース他馬の過去成績平均）、同日1つ前のレースの水分・前開催日平均水分。

## 4. Point-in-time サンプル検証（実測）

| 検証項目 | 結果 |
|---|---|
| `h_n` ＝ データ内の当該馬の過去出走数 | 1.000 |
| `career_starts` ＝ データ内の当該馬の過去出走数 | 1.000 |
| `h_top3` と「前走まで」の複勝率の平均絶対差 | 0.000 |
| `h_top3` と「当該レース含む」の複勝率の平均絶対差 | 0.034 |
| `prev_rid` ＝ 同一馬の直前出走rid | 1.000 |
| `prev_date` < `date` | 1.000 |
| `prev_bw` ＝ 前走時の計量馬体重 | 0.99995 |
| `prev_bw` ＝ 当日計量馬体重（偶然一致含む） | 0.040 |
| `bw_before_prev` ＝ 前々走時の計量馬体重 | 1.000 |
| `prev_bw_change` ＝ `prev_bw` − `bw_before_prev` | 0.99995 |
| `last5_fs_mean` と前走まで直近5走平均の相関 | 0.974 |
| `last5_fs_mean` と当該レース含む直近5走平均の相関 | 0.843 |
| `prev_fs` と前走fin_scoreの相関 | 0.9996 |
| `j_n` ＝ 騎手の当日より前の騎乗数（同日先行レースも除外） | 1.000 |
| `opp_strength` ＝ 同レース他馬の `h_top3_sh` 平均 | 1.000 |
| `prev_opp_strength` ＝ 前走の `opp_strength` | 1.000 |
| `moist_diff` ＝ 当該レース水分 − 前走水分 | 1.000 |
| `moist_prev_race_same_day` ＝ 同日1つ前のレースの水分 | 1.000 |
| `moist_prevday_mean` ＝ 前開催日の平均水分 | 1.000 |
| 当該レース水分と同日1つ前のレース水分の相関 | 0.996 |

初出走の確認: データ内初出走 1,821行はすべて `h_n`＝0、`prev_bw` 欠損。2023年の初出走のうち695行は2022年以前の履歴（`last5_n`>0）を持つが、これは当該レースより前の履歴であり混入ではない。

連続出走馬の例（`outputs/audit_sample_history.csv`）: 2023年1月2日R11（初出走扱い、`h_n`=0、`prev_bw`欠損）→ 2023年1月16日R09（`h_n`=1、`prev_rid`=20230102-R11、`prev_bw`=1035＝前走時計量）→ 2023年2月4日R09（`h_n`=2、`prev_bw`=1039、`bw_before_prev`=1035）。各行の過去特徴量は直前までの出走のみを参照している。

## 5. 採用した特徴量
- 生の安全特徴量: 90列（出走表・過去成績・前走・前走公式馬体重・騎手/ペア・相手関係・前レース/前開催日の水分・月・性別欠損フラグ・前走馬体重欠損フラグ）
- レース内相対化: 29特徴 × 4種（z-score・順位百分位・平均差・首位との差）＝ 116列（同一レース内のみで計算、時間方向のリークなし）
- カテゴリ: 騎手（学習期間のみでfitするスムージング付きターゲット平均）、前走層（ダミー）
- モデル入力合計: 211列
- 欠損補完・標準化・ターゲットエンコードは各Foldの学習期間のみで fit。`prev_bw` 欠損は学習期間平均で補完。
- 既存の `__rp`/`__z` 列（`_zb_horses`）は使わず、同じ考え方の相対化を自前で再計算した。

一覧: `experiments/outputs/adopted_features.json`
