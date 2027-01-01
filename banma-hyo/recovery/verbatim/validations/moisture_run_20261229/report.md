# ばん馬表 水分予測 12月29日 朝9時回（代行実行）

- v1: 20261229 R01〜R12 の12件を 2026-12-29T08:59:04+09:00 に保存（全R 2.4%、発走前）。未保存 0件。
- 実測追記: 20261228 R01〜R12 の12件（NAR公式 3.1%）。他に実測待ちだった保存済みレースはなし。
- v2 stage1: 12Rとも 2.4%（raw 2.43672）、status saved_fallback_v1、理由 anchor_stale_crosses_tuesday（対象日が火曜）。保存 08:59:15 JST。
- v1 metrics: N=197, MAE=0.5523, RMSE=0.6476, bias=-0.3289
- v2 metrics: effective N=144 MAE=0.0931 / stage1_only N=12 MAE=0.2750 / stage2 N=132 MAE=0.0765
- 12月28日単日: v1 MAE 0.70、v2 effective MAE 0.0917
- 公開: gh-pages 465346b8067233edfdaefd9dbb22646ffbf072d3（1c00d51 から通常push）。live ファイルは正本と sha256 一致 f405cca0...
- 保護モデル3ファイル sha256 不変。
- バックアップ: /home/workdir/banma-hyo/validations/moisture_backup_20261229/moisture_prediction_log.pre_085803.json
