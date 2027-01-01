# v3 重み・係数スイープ（2026-12-13）— 結果: 合格（的中>257 かつ選定で選ばれた案）0件

## 前提
- 本番v3の再現: 確認期間 257本（≤3歳122 / ≥4歳平場131 / 重賞4）、ROI 93.29%、選定期間188本（Y84/O99/重賞5）。スクリプト: scripts/sweeplib.py（再現確認済み）
- 特徴量・構造は不変（新特徴/2-way項なし）。point-in-timeのみ。S2は既存の ≤3歳 heavy-int ゲート（本番どおり）のみ。人気・オッズ・v5d_TIOP・発走後情報は不使用。
- 係数乗数 = ウォークフォワードで毎回再学習された係数 β_k に対する事後スケーリング（切片は不変）。これは「再学習した係数を動かす」ので当てはめ過多のリスクが高い。
- 事前登録: preregistration_v3_weight_sweep.json（sha256 e64ba69e…）。選定結果 outputs/selection_picks.json は確認期間スキャンより前に保存。

## 試行数
| 区分 | 試行 | 選定で本番超え | 確認で>257 | =257 | <257 |
|---|---:|---:|---:|---:|---:|
| F1 ≥4歳 class_up 段別重み・閾値 | 270 | 70 | 3 | 10 | 257 |
| F2 ≤3歳 heavy class_up 重み×閾値 | 15 | 0 | 0 | 2 | 13 |
| F3 ≤3歳 streak罰・雨/heavyゲート閾値 | 45 | 26 | 0 | 1 | 44 |
| F4 係数乗数 OAT Y通常 | 144 | 31 | 23 | 43 | 78 |
| F4 OAT Y雨 | 144 | 42 | 9 | 41 | 94 |
| F4 OAT Y heavy-int | 144 | 0 | 10 | 94 | 40 |
| F4 OAT ≥4歳(elo17+2) | 76 | 21 | 11 | 25 | 40 |
| F5 座標降下 Y / O | 2 | 2 | 0 | 0 | 2 |
合計840 +組合せ1 = 841。選定で進めた(advanced)28案のうち確認で>257は0。確認で>257は56案すべて post-hoc。

## 選定で選ばれた案の確認結果（要点）
F5 座標降下: Y 選定+35 → 確認 244（−13）、O 選定+19 → 確認 246（−11）、COMBO_SEL（両方）選定+54 → 233（−24）。選定でのgainと確認のdiffの相関 0.09、選定で本番超えだった192案の確認平均diff −3.4。→ 過学習。

## 確認で>257 の56案（全て post-hoc、outputs/variants_gt257_POSTHOC.csv）
最大 +4（261本）: Y雨 wet_x_class_up×1.5（選定+1, 95%CI +0.03〜+0.25pt, 片側p 0.021）、Y通常 same_jockey_fin_mean×1.25（選定−2, CI 0〜+0.28, p 0.043）。全試行841で補正すると p≈1.0。
中央値 255（本番より −2）、全試行の平均diff −2.5。>257は全体の6.7%で、係数を動かすと平均的に悪化し、上振れは偶然の範囲。Y heavy-int の10案は同一の1レースが変わっただけ。

## 確認
- リーク: 2025年以降の着順/タイムをシャッフルして再学習 → 2025年より前の寄与は一致（Y 最大差 4e-9=float32丸め, O 0）。stage1に確認列なし。
- 全案 的中率≥5.0%（5%未満0件）。
- 本番リポジトリ、learned_model*.json（e657cd39…/5194e13b…/470165d1…）、水分ログは未変更。コミット/デプロイなし。

## ファイル
outputs/coefficients_current.csv, all_trials_REFERENCE_con_included.csv, variants_gt257_POSTHOC.csv, selection_picks.json, cd_final_multipliers.json, confirm_summary.json, leak_check.json, bootstrap_gt257.json, protected_before/after.txt; scripts/00〜23
