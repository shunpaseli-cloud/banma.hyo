# age4flat_daily.py：≥4歳平場（H_prev_all3 凍結版）の毎朝スコア
1月1日21:30に /home/workdir が消えたため、/workspace 上に作り直した版です。/home/workdir は使いません。

## 何をするか
- 出走表、前日までの結果、前日帯の水分 yhat から、≥4歳平場の各馬のスコア・順位・3頭BOXを出します。
- 計算は凍結した O_H50（2026年11月のモデル、frozen_model_oct_nov2026.json）に、class_up 補正（−0.605×w×レース内z）を加えたものです。w は yhat が2.5以上で0.5、1.8以上で0.25です。BOXは PL（Plackett-Luce）の3頭です。再学習はしません。
- 対象レースは、出走表の layer が O_normal のレースと、カウントダウン平場（「ばんえい記念まであと○日」など。出走表では O_graded）です。どちらも全頭4歳以上のレースに限ります。
  - それ以外の重賞（例：1月3日11Rの天馬賞）は除外し、meta.json の skipped に記録します。
- 出力先は `/workspace/banma-hyo/ops/h_daily/out/<YYYYMMDD>/age4flat_scores.csv` と、同じ場所の `age4flat_scores.meta.json` です。
  - 列：日付、レース、馬、スコア、順位、BOXの3頭、O_H50基礎、class_up、水分_前日帯yhat、補正重み、暫定。
  - 同名ファイルが既にあるときは、上書きせずに終了コード3で止まります。

## 必要な前提ファイル（すべて読むだけ）
- 出走表：`fetch_racecard_kit.py` の `entries_YYYYMMDD.csv`。既定の場所は `age4flat_lambda2/racecard/YYYYMMDD/` で、`--card-dir` で変更できます。
  - 取得例：`python3 -B ../racecard_grokbot/fetch_racecard_kit.py --date 2027-01-03 --out racecard/20270103`
- 結果の履歴
  - `/workspace/banma_card_horse_score_experiment/races_unified.json`（〜11月8日）
  - `age4flat_lambda2/official/obihiro_2026_11.json`・`obihiro_2026_12.json`（公式月次ZIPを取り直したもの。既定で読み込み）
  - それ以降の結果は、公式月次JSON（tables 形式、同じ構造）を `--official-json` で渡します。`--fetch-official` を使えば月次ZIPの取得も任意でできます（未検証）。
- 凍結係数：`age4flat_lambda2/frozen_model_oct_nov2026.json`
- コード：`/workspace/banma_card_horse_score_experiment/pipeline.py`、`/workspace/banma_fieldlevel/scripts/fl_features.py`

## 水分 yhat
- `--yhat 2.27` のように渡すと、その値を使います。本番の band_prevday の値を使う場合も、ここで渡してください。
- 渡さないときは 0.777＋0.485×L＋0.322×log1p(P0) で自動計算します。
  - L は、前の開催日の最終レースの公式水分です（取り込んだ結果から取ります）。
  - P0 は、Open-Meteo の previous_day1（前日発行の予報、帯広、0〜23時の合計）です。取得できなければ yhat＝L とします。

## 仮の値の扱い
- 前日の出走表が `racecard/<前日>/` にあるのに、その日の結果が取り込まれていないときは「仮の値」として扱います。
- その場合は、CSVの「暫定」列と meta.json の provisional / provisional_note に明記し、ログにも【仮の値】と出します。

## コマンド例
```
cd /workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2
python3 age4flat_daily.py --date 2027-01-03 --official-json /path/to/obihiro_2027_01.json
python3 age4flat_daily.py --date 2027-01-03 --official-json /path/to/obihiro_2027_01.json --yhat 2.31
python3 age4flat_daily.py --date 2027-01-03 --out /workspace/banma-hyo/ops/h_daily/out/20270103_final/age4flat_scores.csv
```

## 朝の手順（例：1月3日）
1. 1月2日の結果を、公式月次JSON（2027年1月分。tables 形式で racelist・horselist・payback を含むもの）として用意します。
   - 例：`python3 fetch_official.py 2027-01` を実行すると `official/obihiro_2027_01.json` ができます（出力先は age4flat_lambda2/official/）。
2. 当日の出走表がまだ無ければ取得します（上記の取得例）。
3. 実行：`python3 age4flat_daily.py --date 2027-01-03 --official-json official/obihiro_2027_01.json --out <確定版の出力先>`
   - 試運転の `ops/h_daily/out/20270103/` が既にあるため、同じ場所だと止まります。別の場所を `--out` で指定するか、試運転分を退避してください（退避は人の判断です）。
4. ログに【仮の値】が出ていないこと、meta.json の history_last_date が 2027-01-02 になっていることを確認します。

## 確認済みのこと（1月1日、作り直し後）
- 特徴量を全期間で作り直し、既存 8,498レース・79,026行が凍結フレームと差0で一致しました。
- 10月と11月1〜7日の 63レース・605頭で、スコアの最大差は 5.5e-5、BOXは 63/63 一致しました。
- 1月3日の試運転の出力は、同じ計算で別の場所に出した写しと最大差0.0でした。12RのBOX（1月2日 1-3-5、1月3日 1-4-9）と yhat（2.5046、2.269）は、消失前の結果と同じです。
