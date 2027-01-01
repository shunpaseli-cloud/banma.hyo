# 最新水分の常時反映 — 最小設計案 (2026-12-21 調査)

## 現状の水分参照経路
- prediction-snapshot 生成 CLI: frontend/scripts/generate_prediction_snapshot.mjs
  - 既定は meta.weather.raw（Open-Meteo 取得値）から v1 推定 estimateMoisture()。12/21 は 2.2%（12/20 04:22 取得）。
  - --moisture-v2-log <moisture_prediction_log.json> 指定時のみ moistureV2.effectiveV2Map() の v2 effective（発走前保存の stage2 > stage1）を渡す。
- calculateSnapshot.calculateRows: track_moisture（公式実測）> track_moisture_v2 > v1 推定。moisture.source は moisture_v2。
- モデル選択・≤3歳 +9 の帯（<1.8 / 1.8–3.0 / ≥3.0）: learnScore.modelFor が同じ優先順の水分を使う。
- 特徴量 track_moisture / moisture_form: feedback.js → resolveMoisture（同じ優先順）。
- 特徴量 est_moist・moist_x_*: learnCore.js が estimateMoisture(date)（v1 気象推定）を直接使用。v2 を渡しても天気取得値で動く。
- ≥4歳平場 age4ClassUpWet v3 / ≤3歳 age3ClassUpHeavy: gateMoisture は band_source='prevday' 固定 → src/data/band_prevday.json の yhat。v2 も実測も見ない。
- ブラウザ: predictionSnapshot.refreshSnapshot が gh-pages の moisture_prediction_log.json を読み、v2 fingerprint が保存版と違えば全レースを再計算する（過去日も含む）。
  - 現状 fingerprint は常に不一致（ログ側 132R に v2、保存版側 72R）→ 表示時に全レース再計算が走る。
  - 12:15頃の再現: 過去日 BOX が保存版と 100R 相違、12/20 の水分表示 2.1→2.0/2.3。12/21 は BOX・推奨不変だが、est_moist が現在の気象（v1 2.1）で変わるためスコアが微変。

## 手動で行った 12/21 反映（再現手順）
1. 正本ログをコピーし、effectiveV2Map で 12/21 の 12R だけ v2 を取り出す。
2. 保存版 meta.weather.raw を使い calculateRows(races, raw, now, {moistureV2: 12/21のみ})。
3. 保存版の 12/21 行だけ差し替え（発走前であることを確認）。12/20 以前は snapshot_version スタンプ以外不変。
4. 旧版を prediction-history/<旧version>/ に保存。npm run build。
5. main push。gh-pages は origin/gh-pages を取り込んでから dist を反映し、moisture_prediction_log.json は origin/gh-pages のものを維持。

## 自動化案（朝 stage1 保存後 / 1R後 stage2 保存後）
- scripts/refresh_unstarted_with_latest_moisture.mjs（新規、保護モデルは読むだけ）
  1. gh-pages 最新を fetch。正本ログ sha と gh-pages の moisture_prediction_log.json sha が一致することを確認。
  2. 対象 = 当日かつ scheduled_start_at > now の行のみ。対象ごとにログの v2 effective（無ければ何もしない）。
  3. 対象行の moisture.v2（value/stage/saved_at）がログと同一なら no-op で終了。
  4. 保存版の weather.raw で再計算し、対象行だけ差し替え。過去・発走済み行は内容不変を assert。
  5. 前日帯ゲートは band_prevday のまま（stage1 へ切り替えない）。
  6. 旧版アーカイブ → build → main / gh-pages push（水分ログ保持）→ 公開確認。
  7. 差分（BOX・推奨・水分値、3層別）をログ出力。
- 呼び出し: 朝の水分ルーチン（stage1 保存・公開の直後）、v2-1r-2r ルーチン（stage2 保存・公開の直後）。
- 前提の修正（要承認）: ブラウザの全レース再計算を「未発走の当日行だけ差し替え、それ以外は保存行を表示」に変えないと、公開した保存版と表示が一致しない。あわせて fingerprint 比較も対象行だけにする。
