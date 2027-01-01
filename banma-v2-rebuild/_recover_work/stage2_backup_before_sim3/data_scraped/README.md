# ばんえい公開データ収集

作成: 2027年1月1日（日本時間）
作業場所: `/home/workdir/banma-v2-rebuild/data_scraped/`
取得元: ばんえい十勝公式サイト `https://banei-keiba.or.jp/`。`robots.txt` は HTML の案内ページを返し、クロール禁止の指定は確認できなかった。
keiba.go.jp は `robots.txt` が `/KeibaWeb/TodayRaceInfo/` などを禁止しているため取得していない。
取得間隔は 1.5 秒以上。ログインはしていない。

結合キーは `data_ro/` と同じ `rid`（`YYYYMMDD-RNN`）と `umaban`。補助キー `horse_id` は `rid-NN`。

## 1. body_weight_20261228_20261230.csv

- 内容: 2026年12月28日〜30日の各出走馬の当日公式馬体重。次走の「前走馬体重」として使う想定。
- 行数: 348（36レース）
- 期間: 2026年12月28日〜30日
- キー: `(rid, umaban)`
- 取得元:
  - 12月28日 `https://banei-keiba.or.jp/data/shpdf/000000/18/0000001801/res2.pdf`（取得 2027年1月1日 08:46 日本時間）
  - 12月29日 `https://banei-keiba.or.jp/data/shpdf/000000/18/0000001802/res2.pdf`（取得 2027年1月1日 08:55 日本時間、Last-Modified 12月29日 20:42 日本時間）
  - 12月30日 `https://banei-keiba.or.jp/data/shpdf/000000/18/0000001803/res2.pdf`（取得 2027年1月1日 08:55 日本時間、Last-Modified 12月30日 20:49 日本時間）
- 方法: 成績表PDFを pdfplumber の文字座標で読み取り（`scripts/parse_results.py`, `scripts/build_recent.py`）。
- 列:
  - `rid, date, race_no, umaban, horse_id, horse, gate, sex, age`
  - `body_weight_today`: そのレース当日の公式馬体重（kg）。0 または空は空欄。
  - `body_weight_raw`: PDF上の値。12月29日R11の7番ハゴロモゴールドは競走除外で 0。
  - `sled_weight`: ばんえい重量
  - `weight_reduction_mark`: ☆ / △
  - `finish, status_ref, time_raw, time_sec`: 発走後の結果
  - `source_url`
- 照合（`data_ro/results_20261228_20261230.csv`、`validation_recent.json`）:
  - キー 348/348、馬名 348/348、着順 348/348、タイム 347/348
  - タイム不一致1件: 12月29日R01の3番ビックストーン（失格）。PDFは `4.24.1`、参照側の time_sec は空欄。
  - 三連単の組番 36/36、払戻 36/36、成績表見出しの水分 36/36
- 注意: 当日馬体重は、そのレースの発走前特徴量には使えない。次の出走の「前走公式馬体重」としてのみ使う。`finish`・`time_*`・`status_ref` は発走後情報。
- 読み取り修正: 10歳以上の馬で年齢の2桁目が馬体重に混ざっていた。修正後、10歳以上の4頭はミントエース 1032、サカノダイヤ 1199、ドラゴンボーイ 1106、マオノダイマオー 1088。

## 2. results_races_20261228_20261230.csv

- 内容: 同じ3日のレース単位の成績。36行。
- 列: `rid, date, race_no, post_time, weather, moisture_pct_postrace, n_listed, trifecta_combos, trifecta_yen_per_100, source_url`
- `moisture_pct_postrace` は成績表の見出しにある水分で、レース後に公表された値。発走前の特徴量には使えない。

## 3. racecard_20270102.csv

- 内容: 2027年1月2日の出走表。115頭、12レース。
- 取得元: `https://banei-keiba.or.jp/data/shpdf/000000/18/0000001805/run1.pdf` と `run2.pdf`（取得 2027年1月1日 08:47 日本時間、Last-Modified 2026年12月31日 14:19 日本時間）
- 方法: `scripts/parse_racecard.py`。run1 と run2 は同じレースの別レイアウトで、どちらも115頭。
- 列: `rid, date, race_no, umaban, horse_id, post_time, gate_pdf, gate_lambda, horse, sex, age, coat, sled_weight, weight_reduction_mark, jockey, jockey_abbr_lambda, race_name_lambda, source_url`
- Lambda の `data_ro/racecards_20261228_20270102.csv` の1月2日分との照合（`validation_racecard_20270102.json`）:
  - キー 115/115、馬名 115/115、ばんえい重量 115/115、減量記号 115/115、発走時刻 115/115
  - 騎手は略称との前方一致で 115/115
  - 取消・騎手変更の差はなし
- 枠番は比較していない。PDFは同じ枠の2頭目の枠番を空欄にするため。
- 1月2日は未開催のため、成績と三連単払戻はない。
- PDF注記: 病気・事故等による出走取消、騎手変更、重量変更は出馬掲示板に公示する。

## 4. 水分が発走前に公表されているか

結論: **未確認**。

確認したこと:
- 成績表PDFの見出し「水分 x.x%」はレース後の成績表に載る値。発走前の特徴量には使えない。12月28日の成績表の Last-Modified はレース後。
- 1月2日の出走表PDF（`run1.pdf` / `run2.pdf`）に水分の記載はない。取消などは出馬掲示板に公示する、との注記はあるが、水分の記載はない。
  - https://banei-keiba.or.jp/data/shpdf/000000/18/0000001805/run2.pdf
- 公式の出走予定馬ページ `https://banei-keiba.or.jp/race_starting.php`（2027年1月1日 09:02 日本時間取得）に「水分」の文字はない。
- 公式トップ `https://banei-keiba.or.jp/` にも水分の数値はない。
- よくある質問 `https://banei-keiba.or.jp/faq.php` は、コースの水分量が馬券検討のポイントになる、と書くだけで、公表時刻は書いていない。
- 公式X（ばんえい十勝 `banei_tokachi`）には、能力検査の日に「■馬場水分」「○時○分現在」として水分を投稿した例がある。投稿時刻は記載の時刻とほぼ同じ。
  - 2026年4月12日 09:58 日本時間の投稿「9:55現在 … 1.7％」 https://x.com/banei_tokachi/status/2043131541933703422
  - 2026年4月12日 12:58 日本時間の投稿「13:00現在 … 1.7％」 https://x.com/banei_tokachi/status/2043177022021853526
  - 2026年4月24日 08:50 日本時間の投稿「8:50現在 … 2.0％」 https://x.com/banei_tokachi/status/2047463199356969123
  - いずれも能力検査の投稿で、通常開催日の発走前公表とは確認できていない。
- 公式Xは、場内の電光掲示板に馬場水分の表示箇所があることにも触れている。掲示の時刻が発走前かどうかは、この投稿からは分からない。
  - https://x.com/banei_tokachi/status/1893982665432527256
- 「出馬掲示板」そのもののウェブページは、公式サイトの確認範囲では見つからなかった。keiba.go.jp の当日レース情報は robots.txt により取得していない。

このため、発走前に公表された水分の履歴は収集していない。

## 5. history_2019_2021.csv / history_races_2019_2021.csv

- 内容: 2019年1月1日〜2021年12月30日の帯広開催の成績表から作った走歴。
- 開催日: 453日（2019年 150、2020年 151、2021年 152）。対象PDFはすべて取得済み（エラー 0）。
- 馬行: 47,413。レース行: 5,149。
  - 2019年: 1,668レース、15,224頭
  - 2020年: 1,722レース、15,887頭
  - 2021年: 1,759レース、16,302頭
- キー: `(rid, umaban)`。補助 `horse_id`。
- 取得元: `https://banei-keiba.or.jp/race_starting_pdf.php?y=<年度>` から辿った各日の `res2.pdf`。各行の `source_url` に記載。
- 方法: `scripts/parse_results.py` と `scripts/build_history.py`。
- 馬の列: `rid, date, race_no, umaban, horse_id, horse, gate, sex, age, finish, status, field_size_listed, field_size_started, body_weight, body_weight_raw, sled_weight, weight_reduction_mark, time_raw, time_sec, race_status, moisture_pct_postrace, parse_flag, source_url`
- レースの列: `rid, date, race_no, race_status, post_time, weather, moisture_pct_postrace, n_listed, n_started, trifecta_combos, trifecta_yen_per_100, parse_flag, parse_ok, source_url`
- `status`: `finished` / `no_finish`（馬体重ありで着順なし。中止など） / `no_finish_no_weight`（馬体重0で着順なし。取消・除外が多い） / `cancelled_race`
- `field_size_listed`: 成績表に載った頭数。`field_size_started`: そのうち、馬体重0かつ着順なしを除いた頭数。
- 読み取り成功率（`validation_history_2019_2021.json`）:
  - レース 5,149/5,149（100%）。馬 47,413/47,413（100%）。列ずれ・馬名異常・範囲外の馬体重やばいえい重量は、修正後の点検では 0 件。
  - 取り止め: 2019年11月24日のR04〜R11の8レース、73頭。`parse_flag=cancelled_race`。成績としては使わない。
  - 2019年7月29日R10は出走3頭のため三連単の発売がなく、払戻欄に三連単がない。`parse_flag=trifecta_not_sold`。読み取り失敗ではない。
- 読み取り修正:
  - 10歳以上の年齢の2桁目が馬体重に混ざる問題を修正。
  - ばんえい重量が1000kgの4桁のとき、先頭の1が馬体重に混ざる問題を修正（2019年3月24日など）。
  - 取り止めレースの後ろにある日次集計表を馬行として読んでいた問題を修正。
- タイムが `56` のように小数なしの行は 56.0 秒として `time_sec` に入れた（2019年11月18日R01 キタイヒメ、2019年12月28日R11 メジロゴーリキ）。
- 注意: `finish`、`time_*`、`body_weight`、`moisture_pct_postrace` はそのレースの発走後情報。過去走としてだけ使う。`moisture_pct_postrace` は成績表見出しのレース後公表値で、発走前特徴量には使えない。

## 6. 血統

未完了。公式の競走馬プロフィール `https://banei-keiba.or.jp/db_hourse.php` に 2,454 頭の詳細リンクがあり、詳細ページに父・母・母父がある。一覧は「現在」掲載の競走馬で、引退馬を含むかは未確認。

## スクリプト

- `scripts/fetch_lib.py`: 取得間隔 1.5 秒以上、キャッシュ、`raw/fetch_log.jsonl` に取得時刻を記録
- `scripts/download_pdfs.py`: 成績表PDFの取得
- `scripts/parse_results.py`: 成績表PDFの読み取り
- `scripts/parse_racecard.py`: 出走表PDFの読み取り
- `scripts/build_recent.py`: 12月28日〜30日の出力と照合
- `scripts/build_history.py`: 2019年〜2021年の走歴

## pedigree（血統）
- 公式の競走馬データベース（`https://banei-keiba.or.jp/db_hourse_detail.php?id=…`）の2,454頭分。取得は2027年1月1日 11時33分（日本時間）に完了し、エラーは0件。
- 列は `official_id, horse, sire, dam, dams_sire, sex, birth, color, source_url, fetch_status`。馬名・父・母・母父の空白は除去済み（`data_scraped/pedigree_clean.csv`、共有側は `pedigree.csv`）。
- 父・母・母父は2,454/2,454で取得。
- 許可ファイル `_zb_horses.pkl` の1,821頭のうち、馬名で1,762頭（96.8%）が一致し、1,762頭すべてで父・母・母父がそろう。
- 生年月日の一致は1,762頭中1,759頭。不一致3頭（サカノスピード、サカノダイジン、テシオヤマ）は、日付の1桁目が1日・3日・2日と読まれていて、読み取りずれの可能性がある。
- 一覧は現在掲載の馬だけなので、引退馬の59頭は含まれていない。

## pedigree（血統）
- 公式の競走馬データベース（`https://banei-keiba.or.jp/db_hourse_detail.php?id=…`）の2,454頭分。取得は2027年1月1日 11時33分（日本時間）に完了し、エラーは0件。
- 列は `official_id, horse, sire, dam, dams_sire, sex, birth, color, source_url, fetch_status`。馬名・父・母・母父の空白は除去済み（`data_scraped/pedigree_clean.csv`、共有側は `pedigree.csv`）。
- 父・母・母父は2,454/2,454で取得。
- 許可ファイル `_zb_horses.pkl` の1,821頭のうち、馬名で1,762頭（96.8%）が一致し、1,762頭すべてで父・母・母父がそろう。
- 生年月日の一致は1,762頭中1,759頭。不一致3頭（サカノスピード、サカノダイジン、テシオヤマ）は、日付の1桁目が1日・3日・2日と読まれていて、読み取りずれの可能性がある。
- 一覧は現在掲載の馬だけなので、引退馬の59頭は含まれていない。
