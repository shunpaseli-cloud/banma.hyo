# ばんえい競馬 当日出走表 → kit 形式 races.csv 変換（racecard_grokbot）

作成: 1月1日 20:52〜21:05 JST。1月1日 21:30頃の共有コンピュータ再作成で /home/workdir が消えたため、1月1日 21:47〜21:55 JST に /workspace へ再作成した（スクリプトは /workspace/gb8_racecard/ に残っていた控えから復元し、重賞キーワードの参照先だけ変更）。
実験用の出力で、本番・公開・gh-pages・保護モデルには触れていない。

## スクリプト
`fetch_racecard_kit.py`

## 使い方
```
python3 fetch_racecard_kit.py --date 2027-01-03 --out <出力ディレクトリ>
python3 fetch_racecard_kit.py --date 2027-01-03 --out <出力ディレクトリ>/races_20270103.csv   # ファイル名を指定する場合
# --delay 秒（既定 1.5）: リクエスト間の待ち時間
```
出力先の例: `/workspace/banma-hyo/validations/h_pipeline_extend_20270101/racecard_grokbot/`

出力（既存ファイルは上書きしない。あれば終了コード 6）:
- `races_<YYYYMMDD>.csv`: kit `races.csv` と同じ26列・同じ列順（UTF-8、BOMなし、LF）
- `entries_<YYYYMMDD>.csv`: 馬ごと（rid, date, race_no, race_name, post_time, layer, gate, umaban, name, sex, age, jockey, sled_weight, change_info, horse_id）
- `meta_<YYYYMMDD>.json`: 取得URL・取得時刻・応答sha256、レース名、層、空欄の列と理由

終了コード: 0=成功 / 2=取得失敗 / 3=その日の帯広開催なし、または出走表未公開（ファイルは作らない） / 4=解析失敗・日付不一致・レース一覧との不一致・日付形式不正 / 6=出力先が既にある

## 取得先
- 開催確認: `https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/RaceList?k_raceDate=YYYY%2fMM%2fDD&k_babaCode=3`（本番の schedule 取得と同じURL・同じ判定）
- 出馬表: `https://www.keiba.go.jp/KeibaWeb/TodayRaceInfo/DebaTable?k_raceDate=YYYY%2fMM%2fDD&k_raceNo=N&k_babaCode=3`（本番が性齢補正に使っていた NAR 出馬表と同じURL）
- 本番の出走表本体は ばんえい十勝公式PDF（banei-keiba.or.jp の run1/run2.pdf）で、NAR出馬表は性齢の補正に使っていた。今回は依頼どおり NAR 出馬表から作った。
- 1日あたり RaceList 1回＋DebaTable 最大12回。取得HTMLは保存しない。
- 重賞キーワード: `/workspace/banma-hyo-recover-main/frontend/src/data/grade_races.json`（読み取りのみ。旧 ops/work/main_ro の写しと同じ内容、sha256 ee580de6...）

## 列の扱い
埋まる列: `rid`（YYYYMMDD-Rnn）, `date`（YYYY-MM-DD）, `layer`（Y / O_normal / O_graded）, `field`（出馬表に載っている頭数）, `race_no`。

空欄の列（21列）:
- レース後に確定するもの: `own_harness_OWN`, `lag`, `top3`, `pays`, `band_official`, `prod_hit`, `prod_pay`, `official_moisture_pct`, `official_moisture_source`, `lag_moisture_pct`, `band_off`
- 出走表に無いもの: `prod_box`（本番予想）, `fc_prevday_P0_mm`, `fc_prevday_P1_mm`（前日発行の雨量予報）, `prev_meeting_last_moisture`, `prev_meeting_last_L`, `fc_pit_flag`, `pred_prevday_moisture`, `band_prev`
- `ri`: kit 内の通し番号。`period`: kit の検証区分（sel/con）で、新しい日付には当てはまらない。

オッズ・人気・馬体重は、出馬表の odds_weight セルを読まず、保存もしていない。kit の26列にはこれらを入れる列は無い。

## 層の判定（本番と同じ）
レース名が BG1/2/3 を含むか、`grade_races.json` の name_keywords を含めば O_graded。それ以外は出走馬の最小齢が3以下なら Y、残りは O_normal。
注意: 「ばんえい記念まであと○○日」のようなレース名も keyword「ばんえい記念」に当たるため O_graded になる。本番も同じ扱い（1月2日 12R は本番でも重賞だった）。

## 試運転（再作成後、1月1日 21:48〜21:50 JST）
| 日付 | レース数 | 頭数 | 照合 |
|---|---|---|---|
| 1月3日 | 12 | 117 | 公開済み。層・頭数は再作成前の結果と同じ。本番保存の1月3日分は無いので照合なし |
| 1月2日 | 12 | 115 | 層・頭数は再作成前の結果と同じ。本番保存（旧 shadow_records/prod_preview_20270102）は消失したため、本番との照合は再実行できていない |
| 11月7日（過去日） | 12 | 116 | kit `races.csv` の同日12行と rid・date・layer・field・race_no が全一致。kit `features.csv.gz` の116頭と馬名・齢・性・斤量が全一致 |

未公開・開催なしの確認: 1月1日で終了コード3、出力ファイルなし。既存出力への再実行は終了コード6で上書きしない。

再作成前の記録（再実行できていないもの）: 1月2日は本番保存と層・頭数 12/12 一致、馬115頭の馬名・齢・斤量・発走時刻も一致（性はセン2頭が本番表記「セ」との違いのみ）。保存済みの NAR 出馬表（12月28〜30日と1月2日の48レース・463頭）でも、馬名・斤量・枠番が本番PDF出走表と全一致し、層・頭数は本番 races.csv と全一致していた。

## 注意
- `field` は出馬表に載っている馬の数。12月29日11Rのように「競走除外」の馬も載っていれば数える（再作成前に本番の頭数と一致を確認）。取得後に取消が出た場合は再取得が必要。
- entries の騎手名は NAR 表記の短縮名（例: 阿部優）。本番PDFの正式名（阿部優哉）とは違う。
- entries の枠番は本番と同じ式で馬番と頭数から計算している。

## ファイル
- `test_20270103/`, `test_20270102/`, `test_past_20261107/`: 試運転出力
- `test_unpublished_check/`: 1月1日の失敗確認（ファイルなし）
- `validation.json`: 照合の詳細と、再実行できなかった照合の一覧
- `protected_before.sha256`, `protected_after.sha256`: /workspace にある learned_model*.json 187件の sha256
