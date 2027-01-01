# moist_x_body 単体検証（2026年12月28日 JST）

作業場所: `/home/workdir/banma-hyo/validations/moist_x_body_ablation_20261228/`。再現: `python3 moist_x_body_ablation.py`（約28秒）。
入力は保存済みキャッシュのみ（読み取り専用）: `feature29_importance_20261227/_wf_models.npz`（保護モデル相当の日次ウォークフォワードモデル）、`retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz`・`_wf_null_jkhist.npz`（前走公式馬体重／null の設計行列）、`_race_boxes_by_condition.csv`（保存BOX）。再学習はしていない。

## 結論
- **採用価値: 現状維持が最良。`moist_x_body` は新本番 `H_prev_all3` の中で効いているので残すべき。除去・倍率変更・単体投入のいずれも採用しない。**
- ① `H_prev_all3` から `moist_x_body` だけ除去（null化＝重み0、BOX完全一致を確認）すると、通算 **456→439的中（−17）**、回収率 **89.21%→85.45%（−3.76pt）**、0頭絡み **691→700（+9）**。train −13的中/−3.54pt、2026年test −4的中/−4.41pt で、両期間とも悪化。除去で新たに的中したのは通算6R、失ったのは23R。
- ② 倍率スイープ: **train（2023〜2025年）の最良倍率は 1.0（現行）**。的中数・回収率とも train で 1.0 が単独最良。その倍率の2026年testは基準Aと同じ **138的中・123.57%・0頭絡み173**。test では 1.25 と 1.5 が 142的中・128.70% と上回るが、train では 1.25 が −4的中/−3.24pt、1.5 が −8的中/−4.01pt と悪化しており、train選定→test評価の手順では選ばれない（test を見て選ぶのはリーク）。
- ③ 旧本番 `①b`（馬体重3特徴null）に `moist_x_body` だけ前走値を入れると、①b比で通算 **432→435的中（+3）**、回収率 **77.18%→78.50%（+1.33pt）**。ただし train は −3的中/−2.03pt と悪化し、改善は2026年test（+6的中/+11.39pt）だけ。新本番A比では通算 −21的中/−10.71pt で、A に遠く及ばない。
- ④ 参考: T-144 の `H_prev_moist_x_body_only` は `body_weight`・`body_x_sled` を**当日**馬体重のまま残して `moist_x_body` だけ前走値にしたもの（通算461的中・82.69%、test 141的中・101.34%）で、③は同じ2特徴を**null**にした点が違う。当日馬体重は今回の前提（前走公式馬体重ベース）の対象外。
- 差はすべて `≤3歳`（再計算対象）由来で、`≥4歳平場`・`重賞` は全条件で同一。

## 前提
- 対象: 2023年1月2日〜2026年12月21日の 6,979R（train 2023〜2025年 5,232R / 2026年test 1,747R）。時系列ウォークフォワード（各開催日は前日までの行だけで学習したモデル）で、前走馬体重は同一馬の直近の過去開催日の公式計量値（strict < 当日）。前走欠損は再計算対象 36,022行中 1,126行で null（平均補完）扱い。
- スコア: 保護モデルのまま raw = b0 + Σ b_j z_j、最終スコア = max(raw,0.001) − 連勝ペナルティ − 低信頼騎手ペナルティ（≤3歳）。倍率は `moist_x_body` の寄与（高水分 hi モデルは前半＋後半）にだけ掛ける。
- 指標表記: 的中数（的中率）/ 参考回収率（600円/R、三連単3頭BOX）/ 0頭絡み数。
- 再現確認: 基準A 通算456的中・89.21%・0頭絡み691、test 138的中・123.57%（既知値と一致）。基準B ①b 通算432的中・77.18%、test 133的中・106.81%（既知値と一致、保存BOXとも完全一致）。当日馬体重条件②も保存BOXと完全一致。

## 比較表（基準・①・③・参考）

undefined

### 基準A との差（的中 / 回収率pt / 0頭絡み）

undefined

### ③ と基準B ①b との差（的中 / 回収率pt / 0頭絡み）

undefined

## ② moist_x_body 重み倍率スイープ（H_prev_all3 ベース、3層合計）

undefined

- 選定手順: train 2023〜2025年の3層合計の的中数を最大化（同数なら参考回収率、さらに同点なら1.0に近い倍率）。結果は **1.0**（同率なし）。train の回収率で選んでも **1.0**。
- 選定倍率 1.0 の2026年test: **138的中（7.90%）/ 123.57% / 0頭絡み173**（基準Aと同一）。
- 0頭絡みは倍率を上げると train でやや減る（1.25 で −5）が、的中・回収率が落ちる。

### スイープの層別内訳

undefined

## 保護確認
保護モデル3ファイルの sha256 は作業前後で一致・無変更（`protected_before.txt` / `protected_after.txt`）:
- `learned_model.json`: `e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893`
- `learned_model_y_signals_p9.json`: `5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3`
- `learned_model_rain.json`: `470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b`

確認対象: `pipeline_deploy_20261228/repo`、`proposal1_prod_20261227/repo`、`prev_weight_prod_deploy_20261228/repo` の各 `frontend/src/data/`。本番リポジトリは変更していない。

## 出力ファイル
- `moist_x_body_ablation.py` / `run.log` / `_run_info.json`
- `metrics_by_condition.csv`（全条件 × 期間 × 層、基準A・Bとの差、BOX変化数）
- `sweep_moist_x_body_multiplier.csv`（倍率 × 期間 × 層）
- `race_boxes_by_condition.csv`（6,979R のレース別BOX・的中・払戻・0頭絡み）
- `protected_before.txt` / `protected_after.txt`
