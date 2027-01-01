# ばん馬表 水分予測 1月1日 朝9時回（代行実行）

- 実行時刻: 2027年1月1日 08:52〜08:56 JST
- バックアップ: /home/workdir/banma-hyo/validations/moisture_backup_20270101/moisture_prediction_log.pre_085207.json （sha256 0305cbbe65784d0a74c828d583f83156247794be4356fbc71fb28653e8701bc3）

## 1月1日の予測保存
- 保存 0件。1月1日（金）は帯広の開催なし。
- NAR公式レース一覧 `RaceList?k_raceDate=2027/01/01&k_babaCode=3` は「ご指定のレース一覧の情報がありません」。
- NAR月別開催日程（2027年1月）の帯広は1月1日が空欄、1月2日（土）から開催。
- ばんえい公式サイトも「1.01 金 ばんえい競馬の レースはありません」。次回開催は1月2日（土）1R 12:45。
- v1 CLI: `No authoritative race schedule for requested date; no rows fabricated`（exit 2）。レコードは作っていない。
- v2 stage1: `no official schedule for date; nothing fabricated`（exit 2）。v2欄の追記なし。値なし。

## 実測追記
- 12月29日: R01〜R12 の12件。NAR公式 全R 2.9%。予測は 2.4% のまま。
- 12月30日: R01〜R12 の12件。NAR公式 全R 2.9%。予測は作らず、status は missed_prestart、predicted_moisture は null。
- 12月31日も開催なし（公式一覧なし）。

## 誤差
- v1 通算: N=209, MAE=0.5493, RMSE=0.6401, bias=-0.3388（追記前 N=197, MAE=0.5523）
- 12月29日単日 v1: N=12, MAE=0.50（2.4 vs 2.9）
- 12月29日単日 v2 stage1: N=12, MAE=0.50
- 12月29日単日 v2 effective: N=12, MAE=0.0417（1Rのみ 2.4、2R〜12Rは stage2 の 2.9）
- 保存済み metrics_v2 は v2 スクリプト未実行のため更新していない（effective N=144, MAE=0.0931 のまま）。再計算した v2 effective は N=156, MAE=0.0891。

## 公開
- gh-pages 1b7ca19 → 1f76a855d9d64223296567c450aca4b6eeaf85ba 通常push成功。変更ファイルは moisture_prediction_log.json のみ。
- live https://shunpaseli-cloud.github.io/banma.hyo/moisture_prediction_log.json は正本と sha256 一致 fd7fc356fd99d5642b05c5056a5b03979ead903f750573a2786906883ac1b810。
- live に 20270101 のレース記録はない（未開催のため）。12月29日・12月30日の実測 2.9% は反映済み。

## 保全
- 既存の予測値・保存時刻・v2欄は変更なし。
- 保護モデル3ファイルの sha256 は作業前後で一致。
  - learned_model.json e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893
  - learned_model_y_signals_p9.json 5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3
  - learned_model_rain.json 470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b

## salvage候補
- 1月1日は未開催なので、朝予測の欠測ではない。次の朝9時保存対象は1月2日（土）。
- 12月30日は予測なし・実測のみ。予測精度の評価対象には入れない。
