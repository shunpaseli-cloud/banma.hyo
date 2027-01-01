# 29特徴量の寄与度ランキング（的中・回収率、時系列分離・リークなし）2026年12月27日

## 結論
- ベースライン（本番再現 `6c468e3` 相当、≤3歳のみ低3着内率3騎手 -0.05×レース内SD）を完全再現: 通算 463/6,979R、train（2023〜2025年）323/5,232R・0頭絡み503・回収率77.13%、2026年確認test（2026年1月1日〜12月21日）140/1,747R・0頭絡み175・回収率100.93%。
- 29特徴量がBOX選定に効くのは `method=top3` の≤3歳レース。≥4歳平場（大半が `age4_pl`）と重賞（`graded_top3` 等）のスコアは、このY層ウォークフォワードモデル（29特徴量＋追加7信号）の出力ではないため、本検証では29特徴量の寄与を切り出せず、スコアをベースラインのまま固定した（したがって≥4歳平場・重賞のΔは構造上すべて0）。≤3歳以外の `method=top3` も同様に固定した（下記）。
- **再現あり（的中・回収率の両方でtrain/testとも正）**: last5_fin_mean（1位）、body_weight（3位）、jockey_win_rate_100（4位）、last5_fin_std（6位）、sled_change_vs_last3mean（9位）、sled_change_prev（10位）、same_moist_bucket_fin_mean（13位）、moist_x_sled（14位）、horse_win_streak（15位）、horse_win_rate_10（16位）、age（18位）、same_moist_bucket_n（19位）
- **片軸再現**: gate（2位）、umaban（5位）、same_jockey_fin_mean（7位）、sex_male（8位）、horse_starts（11位）、jockey_win_streak（12位）、body_x_sled（17位）、jockey_count（20位）、moist_x_body（27位）、same_jockey_n（28位）／回収率のみ: なし
- **寄与ほぼゼロ**: est_moist（23位）、field（24位）、race_no（25位）、is_grade（26位）、sex_gelding（29位）
- **過学習・不安定**: horse_prev_fin_mean（21位）、sled_weight（22位）
- 本番反映の判断材料であり、本番リポジトリ・保護モデルは変更していない。

## データと再現範囲
- 主軸: `_wf_models.npz`（930モデル: n 564 / r 331 / hi 35）と `_wf_rows.csv`。各≤3歳出走馬について、そのレース日より前だけで学習したウォークフォワードモデル（B_cur = 本番 y_signals_p9 の再現）と設計行を保持。
- 設計行は **29特徴量 + 追加7信号 = 36列**（form_last1, form_slope, top3_streak, class_up, class_down, wet_x_class_up, sled_rel_band）。hi（高水分）モデルは [x, x×(高水分)] の72列で、特徴量 j の寄与 = b_j·z_j + b_(36+j)·z_(36+j)。
- 係数適用式: raw = b0 + Σ b_k·z_k、z_k = (欠損はμで補完した x_k − μ_k)/max(sd_k, 1e-9)。
- 連勝ペナルティ: score(s0) = max(raw, 0.001) − 0.05×min(horse_win_streak, 3)。≤3歳騎手減点: s = s0 − 0.05×std(s0)（中山直樹・松本秀克・村上章、メムロボブサップ除外）。std は変更後の s0 から毎回再計算。
- 再構成検証: キット期間の≤3歳 3,795R・35,658頭で s0 を最大誤差 7.8e-16 で再現。
- **制約**: 2026年11月8日〜12月21日の保存予測期間の≤3歳 151R は、ウォークフォワード設計行（追加7信号を含む36列）が保存されていないため、指示どおり深追いせずスコアをベースラインのまま固定した。したがって2026年testのΔは、キット期間の≤3歳 831R から生じた変化だけを反映する（test ≤3歳 982R のうち151Rは不変）。train は≤3歳 2,964R すべてが対象。
- ≤3歳以外で `method=top3` のレースは、キット期間の重賞37Rと保存予測期間の29R。いずれもY層ウォークフォワード設計行を持たないため固定した（前者は29特徴量の寄与を切り出せない）。

## 手法
[10,050 chars — full output in outputs[3] (this session; oldest evicted); filter/slice in code instead of printing raw payloads]
| 7 | top3_streak | 2. 片軸再現（的中のみ） | 2 | 2 | 2.57 (4.95) | 2.27 (1.55) | -0.45 | 1.81 | 0.59 (2.59) | 1.79 (3.36) | 6/0 | -0.33/-1.50 |  |  |

## 読み方の注意
- est_moist・field・race_no・is_grade は同一レース内で全馬同値のため、寄与を除いてもレース内の順位が変わらず、Δは厳密に0。モデル係数が0という意味ではない。
- sex_gelding は変動が小さく、わずかに負（除去すると的中が微増）。
- gate と umaban は的中への寄与が大きいが、2026年testの回収率では手法により符号が割れる（gate は A −2.72pt / B −1.26pt）。
- horse_prev_fin_mean は train で正、2026年testで負（A 回収率 −24.69pt）で符号が逆転。
- 特徴量間に相関（例: umaban と gate、body_weight と body_x_sled）があるため、1特徴量ずつの除去・シャッフルの寄与は互いに独立ではない。
- 回収率Δは高配当1件の影響を受けやすく、手法Bの回収率SDは test で数pt〜10pt超ある。

## 保護対象
- learned_model.json e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893
- learned_model_y_signals_p9.json 5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3
- learned_model_rain.json 470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b
- いずれも作業前後で一致。本番リポジトリ（proposal1_prod_20261227/repo）は HEAD 204e96e のまま、git status の内容も作業前後で同一。

## ファイル
- run_feature29_importance.py（手法A・B本体。最後に rank_feature29.py を実行）
- rank_feature29.py（ランキング・分類・sha256確認）
- feature29_ranking.csv（29特徴量1〜29位＋追加7信号）
- methodA_ablation_detail.csv / methodB_permutation_summary.csv / methodB_permutation_by_seed.csv / coverage_by_layer_method.csv