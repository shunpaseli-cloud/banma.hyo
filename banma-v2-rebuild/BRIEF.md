# ばん馬表 並行ベース再建（高自由度・独立環境）

## 目的
複数の時系列分割（学習窓をずらしたロール／拡張ウォークフォワード等）で安定して通用する、新しいばんえい競馬予想の特徴量ベース・モデルをゼロベースから自由に構築し、現行本番（`H_prev_all3`）と並走比較すること。

## 自由裁量（あなたに一任）
- 特徴量の設計・取捨選択・組み合わせ
- モデル構造・学習アルゴリズム・目的関数・アンサンブル・検証の進め方
- 既存の特徴量や現行モデルの重みに縛られず、最も筋が良いと思うやり方で自由に組み立ててよい。

## 厳守する制約（これだけは破らないこと）
1. **作業フォルダ分離：** 書き込み・保存は `/home/workdir/banma-v2-rebuild/` 配下のみ。
2. **本番・保護ファイル非接触：** `/home/workdir/banma-hyo/` 配下、本番リポジトリ（`shunpaseli-cloud/banma.hyo`）、保護モデル3ファイル（`learned_model*.json`）、`moisture_prediction_log.json` への変更・push・デプロイは一切禁止（既存データは読み取り専用で参照のみ可）。
3. **発走前情報のみ（Point-in-time strict）：** 当日オッズ・人気・発走後情報・当日計量馬体重は使用禁止。前走公式馬体重（欠損時は学習平均補完）は使用可。
4. **単一カット採用禁止：** 複数の時系列分割（学習窓をずらしたカット）で安定して通用するかを確認すること。

## 評価指標・報告ルール
- **的中率**と**参考回収率（600円/R・三連単3頭BOX）**を同等重視。
- **0頭絡み件数**・**対象レース数**・**3層別（`≤3歳`, `≥4歳平場`, `重賞`）＋合計**・95%信頼区間を併記。
- 日付は必ず「12月28日」のように月名を明記し、実測値のみ報告すること。

## 読み取り専用で参照できるデータと現行基準
- データ例（読み取り専用）：
  - `/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv`
  - `/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv`
  - `/home/workdir/banma-hyo/validations/miss_deep_dive_20261228/_race_features.pkl`
  - `/home/workdir/banma-hyo/validations/miss_deep_dive_20261228/_horses.pkl`
  - `/home/workdir/banma-hyo/validations/jockey_and_sled_affinity_20261228/_starts_features.pkl`
  - `/home/workdir/banma-hyo/validations/zero_base_raw_features_20261228/_zb_horses.pkl`
- 現行本番 `H_prev_all3` 参考値（2023年1月2日〜2026年12月21日・6,979R）：
  - 2026年テスト（1,747R）：138的中（7.90%）/ 123.57% / 0頭絡み 173R
  - 確認期間（2025年1月1日〜2026年11月7日・3,175R）：257的中（8.09%）/ 106.62% / 0頭絡み 314R
  - 通算（6,979R）：456的中（6.53%）/ 89.21% / 0頭絡み 691R
