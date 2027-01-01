=== extended_training report.md ===
# ばん馬表 本番v3 学習期間拡張・再学習・再評価（2026-12-17 JST、読み取り専用）

既存ファイルの変更・commit・push・デプロイはしていません。出力はこのフォルダだけです。保護3ファイルの sha256 は作業前後で一致しました（outputs/protected_before.txt / protected_after.txt）。

## 0. 結論
- **本番v3はもともと walk-forward で学習している**ため、学習窓の終端を延ばしても確認期間（2025-01-01〜2026-11-07）の予想は1件も変わりません。≤3歳は開催日ごとの日次再学習で、各日はその前日までの全行で学習します。≥4歳平場は月次の拡張学習です。再学習後も確認期間は **257本（122/131/4）、ROI 93.28976%、合成 303.645** で、本番と完全に同じです（Y の生スコア最大差 0.0、O の最大差 1.3e-15）。
- **11/08〜12/14 区間は v3 ハーネスで採点できませんでした。** データセットは 12/14 までありますが、v3 の特徴量（29特徴＋ex、moisture_sources、kit races.csv の class_up z と前日水分予測、card 17特徴、Elo）が 2026-11-07 で終わっているためです（outputs/coverage.json）。表Bには、サイトに保存された実運用予想の実績（v3ハーネスとは別物）を参考として載せています。
- 選定ゲートの代替案を4種類、事前登録してから試しました（23–24年の一発選定、半年ブロックCV、毎月の rolling-origin 拡張、24か月スライド）。正則化グリッドは ridge λ 1/10/100/1000、PL λ 1/4/16/64、O の日次再学習です。**4つのゲートはどれも本番以下**でした（250〜255本）。合格した案はありません。
- 単独で見ると O_DAILY（≥4歳平場を毎開催日に再学習）が 259本でした。ただしどのゲートでも選ばれていないので **事後の扱い（採用対象外）** です。

## 1. 拡張と walk-forward の内容
| 項目 | 内容 |
|---|---|
| データ終端 | データセットは 2026-12-14 まで。v3 ハーネスの特徴量は 2026-11-07 まで（O の card 特徴だけ 11/08 の1日分あり） |
| ≤3歳 | ridge N/R/H、各開催日で「その日より前」の行だけで再学習（564回）。減衰 0.92、雨ゲート LAG≥1.8、heavy-int ゲート S2≥3.0 は本番どおり |
| ≥4歳平場 | PL を毎月1日に、その日より前のレースで再学習（47回）。O_DAILY は開催日ごと（564回） |
| 学習行数 ≤3歳（馬行） | 最初 2023-01-02 は 9,499行。2025-01-03 は 28,696行。最後 2026-11-07 は 45,131行 |
| 学習行数 ≥4歳平場（レース） | 最初 2023-01 は 707R。最後 2026-11 は 3,610R（O_DAILY の 11/08 は 3,626R） |
| 重賞 | 全案で本番の重賞モデルをそのまま使用 |
| 上乗せ係数 | class_up の COEF・閾値と streak 罰は本番値で固定 |

## 2. 表A 確認期間 2025-01-01〜2026-11-07（3,175R＝1,766/1,377/32、600円/R）
合成スコア＝的中数＋0.5×ROI%。bootstrap は開催日ブロック1000回（seed 20261206）で、本番との的中差の95%CIと片側pを出しています。

| 案 | 区分 | ≤3歳 的中/ROI | ≥4歳平場 的中/ROI | 重賞 的中/ROI | 合計 | 的中率 | ROI | 合成 | 差 | 95%CI | p | 選定期間 合計 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 本番v3（既存） | 本番 | 122 / 110.92% | 131 / 72.14% | 4 / 30.31% | 257 | 8.09% | 93.29% | 303.645 | 0 | – | – | 188 |
| 拡張再学習版（Y_L1＋O_L1） | 事前登録 | 122 / 110.92% | 131 / 72.14% | 4 / 30.31% | 257 | 8.09% | 93.29% | 303.645 | 0 | [0,0] | – | 188 |
| GATE_B 半年ブロックCV（主）→ Y_L10＋O_L4 | 事前登録 | 116 / 108.29% | 130 / 71.92% | 4 / 30.31% | 250 | 7.87% | 91.73% | 295.865 | −7 | [−16,+1] | 0.969 | 192 |
[11,399 chars — full output in outputs[1] (this session; oldest evicted); filter/slice in code instead of printing raw payloads]
470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b  /home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/learned_model_rain.json
c153233fa0a04901db7a43a9bf3c5124502c961c30734524c817be2407cef3b9  /home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/learned_model_y_signals.json
5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3  /home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/learned_model_y_signals_p9.json
e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893  /workspace/banma-confidence-dates/frontend/src/data/learned_model.json
470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b  /workspace/banma-confidence-dates/frontend/src/data/learned_model_rain.json
=== extended_training scripts ===
total 40
drwxr-xr-x 2 box box 4096 Dec 17 21:00 .
drwxr-xr-x 4 box box 4096 Dec 17 21:04 ..
-rw-r--r-- 1 box box 1803 Dec 17 21:00 01_coverage.py
-rw-r--r-- 1 box box 3522 Dec 17 21:00 02_y_walk.py
-rw-r--r-- 1 box box 3105 Dec 17 20:57 03_o_walk.py
-rw-r--r-- 1 box box 7684 Dec 17 20:59 04_eval.py
-rw-r--r-- 1 box box 2743 Dec 17 21:00 05_leak.py
-rwxr-xr-x 1 box box  873 Dec 17 20:58 run_all.sh
-rwxr-xr-x 1 box box  487 Dec 17 21:00 run_y.sh
=== seasonal_v3 scripts ===
total 32
drwxr-xr-x 2 box box 4096 Dec 14 23:08 .
drwxr-xr-x 4 box box 4096 Dec 14 23:08 ..
-rw-r--r-- 1 box box 3466 Dec 14 23:04 01_y_walk.py
-rw-r--r-- 1 box box 3230 Dec 14 23:04 02_o_walk.py
-rw-r--r-- 1 box box 5510 Dec 14 23:05 03_eval.py
-rw-r--r-- 1 box box 3660 Dec 14 23:07 04_leak.py
-rw-r--r-- 1 box box 1192 Dec 14 23:08 05_chart.py
=== losing_streak_20261215 ===
total 48
drwxr-xr-x  5 box box  4096 Dec 15 09:04 .
drwxr-xr-x 13 box box  4096 Dec 20 06:40 ..
drwxr-xr-x  2 box box  4096 Dec 15 09:05 outputs
-rw-r--r--  1 box box 25298 Dec 15 09:05 report.md
drwxr-xr-x  2 box box  4096 Dec 15 09:03 scripts
drwxr-xr-x  3 box box  4096 Dec 15 08:56 work