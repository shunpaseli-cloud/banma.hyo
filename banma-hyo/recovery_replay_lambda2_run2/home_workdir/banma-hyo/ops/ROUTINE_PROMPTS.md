# ルーチン用プロンプト書き換え案（提案のみ・ルーチン本体は未変更）

作成: 2027年1月1日（JST）ラムダ。どのルーチンも「スクリプトを1本実行して最終行のJSONを伝える」だけにする。
判断ロジック（開催有無・発走前チェック・追記専用・公開）はすべてスクリプト側にある。

## 共通ルール（すべてのプロンプトの先頭に入れる）
- 最初に使用量を確認する。90%以上なら何も実行せず「使用量90%到達のため停止」とだけ報告する（ユーザーが明示指示した場合を除く）。
- シェルやファイルを扱うツールがこの実行環境にない場合は、自分で代わりの処理をしない。
  親エージェント（Grok Bot本体）に次の文面をそのまま送って終了する:
  「ボックスで `bash <スクリプトのフルパス>` を実行して、最終行のJSONを報告して」
- 自分で水分ログ／予想JSONを編集したり、gh-pagesへ手でpushしたりしない。
- exit code: 0=正常（開催なし・処理不要も含む）、10=要確認（verify NG／公開失敗）、11=ロック中（別の実行が進行中なので5分後に1回だけ再実行）、12=今日以外の日付

## 1. 水分朝（毎日 9:00 JST）
```
使用量を確認し、90%以上なら停止と報告して終了。
ボックスで次を実行: bash /home/workdir/banma-hyo/ops/run_moisture_morning.sh
最終行のJSON（status / saved_v1 / saved_v2 / publish）をそのまま報告する。
status が no_races なら「開催なし」と一言だけ書く。exit 10 のときは run_dir の summary.json を添えて要確認と報告する。
ツールがない場合は親に「ボックスで bash /home/workdir/banma-hyo/ops/run_moisture_morning.sh を実行して最終行のJSONを報告して」と送る。
```

## 2. 本番予想の保存（毎日 9:15 JST・水分朝のあと）
```
使用量を確認し、90%以上なら停止と報告して終了（ユーザー指示があるときだけ実行）。
ボックスで次を実行: bash /home/workdir/banma-hyo/ops/run_prod_prediction_save.sh
最終行のJSON（status / races / b1 / add4）を報告する。gh-pagesへの公開はしない（公開は ops/PUBLISH_PREDICTIONS.md の手順で、別途指示があったときだけ）。
ツールがない場合は親に「ボックスで bash /home/workdir/banma-hyo/ops/run_prod_prediction_save.sh を実行して最終行のJSONを報告して」と送る。
```

## 3. 水分v2 1R補正（2R発走前。1月2日は 13:00 JST、1R 12:45 / 2R 13:20）
```
使用量を確認し、90%以上なら停止と報告して終了。
ボックスで次を実行: bash /home/workdir/banma-hyo/ops/run_moisture_1r_correction.sh
status が no_change で reason が anchor_not_published のときは、10分後に1回だけ再実行する（2R発走を過ぎればスクリプトが after_2r_start_no_save で何もせず終わる）。
ツールがない場合は親に「ボックスで bash /home/workdir/banma-hyo/ops/run_moisture_1r_correction.sh を実行して最終行のJSONを報告して」と送る。
```
※ 開催日ごとに1R発走時刻が変わる（12月29日は14:05）。固定時刻にするなら「13:00と14:30の2回」など複数回にしても安全（冪等・2R発走後は何もしない）。

## 4. 水分夜＋シャドウ精算（毎日 22:00 JST）
```
使用量を確認し、90%以上なら停止と報告して終了。
ボックスで順に実行:
  bash /home/workdir/banma-hyo/ops/run_moisture_night.sh
  bash /home/workdir/banma-hyo/ops/run_shadow_settle.sh
それぞれ最終行のJSONを報告する。精算は summary_<時刻>.md（本番・B1・4頭目追加・再建BOXの層別表）の中身を貼る。
ツールがない場合は親に「ボックスで run_moisture_night.sh と run_shadow_settle.sh（/home/workdir/banma-hyo/ops/）を順に実行して最終行のJSONを報告して」と送る。
```

## 以前の止まり方（参考）
「帯広の公式レース一覧あり。水分予測の保存/実測追記ルーチンを手動で実行してください。」という文言は、ボックス上のどのスクリプトにもない。
ルーチン実行がツールのない環境で動いたとき、ルーチン自身が出していた返答（12月6日22:00にも同じ文言あり）。上の案では、その場合に親へ具体的なコマンドを渡して起こすようにした。
