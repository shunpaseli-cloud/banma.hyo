# ≥4歳平場（H_prev_all3）凍結版延長の作り直し（1月1日 21:47〜 JST）

## 結論
- 作り直した延長版の一致を確認しました。凍結版との差は事実上ゼロです。
  - 11月1・2・6・7日：16レース・153頭。O_H50 の最大差 0.0、class_up 補正後の最大差 5.5e-5、BOXは16/16一致。
  - 10月3日〜31日：47レース・452頭。同じく最大差 0.0 と 5.5e-5、BOXは47/47一致。
  - class_up の再計算はキットの列と100%一致しました（agree.json）。
- 特徴量を全期間で作り直した結果、8,498レース・79,026行が差0で一致しました（verify_features.json）。
- 毎朝のスクリプトと、1月3日分の試運転（仮の値）は動いています。

## ファイル（/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2/）
- age4flat_daily.py、README_daily.md：毎朝のスクリプトと使い方
- fetch_official.py、official/obihiro_2026_11.json・_12.json：公式月次ZIPを取り直したもの（keiba.go.jp、1月1日21:48 JST）
- racecard/20270102/、racecard/20270103/：NAR 公式の出馬表ページ（DebaTable）から、racecard_grokbot/fetch_racecard_kit.py で取得（1月1日21:48ごろ JST）
- s1_extend.py、frozen_model_oct_nov2026.json、verify_features.json：特徴量の照合と、10月・11月の月次モデルの再現
- s2_score.py、agree.json、agree_horse_oct_nov7.csv、agree_race_oct_nov7.csv：一致確認
- s3_newcsv.py
  - age4flat_scores_20261108_20261230.csv：818頭・85レース・22開催日
  - age4flat_race_summary_20261108_20261230.csv、strata_20261108_20261230.json
  - age4flat_scores_20270102_20270103_provisional.csv：14レース・135頭
  - age4flat_scores_20270102_20270103_R12_addendum.csv：2レース・19頭
- /workspace/banma-hyo/ops/h_daily/out/20270103/age4flat_scores.csv と .meta.json：試運転（7レース・67頭、仮の値）

## 対象レースの変更（消失前の83Rから85Rへ）
- キット（H_prev の凍結フレーム）では、「ばんえい記念まであと○日」は O_normal です（過去50レースすべて）。
- 消失前の83Rは、出走表スクリプトの重賞判定で、このうち2レース（12月21日12R、12月29日12R）を外していました。今回はこの2レースを含めて85Rにしました。
- 消失前と同じ83Rに絞った値も一致します（7的中、116.5%）。

## 11月8日〜12月30日の成績（600円/R）
| 区分 | R | 的中 | 的中率 | 回収率 | 0/1/2/3頭 | 朝S1版 的中・回収率 |
|---|---|---|---|---|---|---|
| 全体 | 85 | 7 | 8.2% | 113.7% | 6/31/41/7 | 8・121.5% |
| カウントダウン平場（12月21日・29日の12Rを含む4R） | 4 | 0 | 0% | 0% | 0/2/2/0 | 0 |
| 公式水分 1.8未満 | 9 | 1 | 11.1% | 108.7% | 0/3/5/1 | 2・181.5% |
| 公式水分 1.8〜3.0 | 54 | 4 | 7.4% | 130.5% | 4/19/27/4 | 4・130.5% |
| 公式水分 3.0以上 | 22 | 2 | 9.1% | 74.8% | 2/9/9/2 | 2・74.8% |
- 朝S1版とBOXが違うのは11レースです。
- 朝S1の出所：52Rは本番ログ（banma_results_20261228_publish/live/moisture_prediction_log.json の v2.stage1、発走前に保存されたもの）。残り33Rは、前の開催日の最終の公式水分で代用しました。このログは12月28日までしかないため、12月29日・30日は全レースが代用です。

## 1月2日・3日
- 1月2日：7レース（12Rを含む）。yhat 2.5046（前の開催日の水分2.9、雨予報1.7mm）で、重み0.5。12RのBOXは 1-3-5。
- 1月3日：7レース（12Rを含む）。yhat 2.269（水分2.9、雨予報0.3mm）で、重み0.25。12RのBOXは 1-4-9。1月2日の結果が入っていない仮の値です。
- 11Rの天馬賞は重賞のため対象外です。

## 保護モデル3ファイル
- 見つかった場所と sha256（protected_3files_start.sha256）
  - /workspace/banma-hyo-recover-main/frontend/src/data/：learned_model.json は e657cd39…、learned_model_y_signals_p9.json は 5194e13b…、learned_model_rain.json は 470165d1…
  - /workspace/banma_results_20261228_publish/repo/frontend/src/data/ も同じ値です。
- 3つの値はすべて存在します。ただし、ご指示の並び（p9＝470165d1、rain＝5194e13b）とは、p9 と rain が入れ替わっています。実際は p9 が 5194e13b、rain が 470165d1 です。
- 変更はしていません。
- behavior_norms.md は見つかりませんでした。

## 未解決
- 1月3日朝の確定版は、試運転の出力が同じ場所にあるため、--out で別の場所に出す必要があります。
- --fetch-official と fetch_official.py での 2027年1月分の取得は、まだ試せていません。
- ドリームエイジカップ（11月22日11R、名前に BG が無い）は、出走表スクリプトの重賞判定に合わせて除外しました。キットの過去の扱い（BG の無い重賞は O_normal）に合わせるなら、含めるべき可能性があります。
- 凍結しているのは11月のモデルなので、12月以降は冬の季節重みがずれます。

## salvage候補
- 朝S1版は+1的中でした（偶然の範囲）。
- カウントダウン平場の4Rはすべて外れました（件数が少ない）。
- 重賞判定の規則を、キットと本番（grade_races.json）のどちらに揃えるか決める。

## 次点テーマ
- 1月3日の確定版の出力と、本番の ≥4歳平場スコアとのBOX差の記録。
