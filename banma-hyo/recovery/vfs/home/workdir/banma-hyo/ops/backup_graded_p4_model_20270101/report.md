# 本番の重賞を P4_basebag+P3rank に変更、NP_blend は影の記録へ

確認時刻: 2027年1月1日 16時22分（日本時間）
判断: 2027年1月1日 16:12 ユーザー「本番の重賞には P4_basebag+P3rank を使う」

## 変更
- ops/prod/graded_p4_apply.py: model 列に対象モデル（既定 P4_basebag+P3rank、環境変数 BANMA_GRADED_PROD_MODEL または --model）を含む行だけ使う。NFKC・小文字・空白除去の部分一致。同じレースの複数モデル行を保持。対象行が無い日・レースは本番のまま skip ログ。--copy-data-ro-after で data_ro/prod_scores_<日付>/ に graded_p4_boxes.csv と manifest を追加（既存は上書きしない）。
- ops/run_prod_prediction_save.sh: --copy-data-ro-after を付けて実行。
- 新規 ops/prod/graded_npblend_shadow.py: 影の記録 shadow_graded_npblend（NP_blend 行で重賞を差し替え）。
- ops/prod/added_shadows_save.py: 既定に shadow_graded_npblend を追加、--only graded_npblend。
- ops/prod/added_shadows_settle.py: KINDS に shadow_graded_npblend を追加。
- ops/PUBLISH_PREDICTIONS.md: 追記。
- 変更前のコピーはこのフォルダ。

## 試運転 shadow_records/_dryrun/graded_p4_model_20270101/
- real（正式 share、model=P4_layer_rule(Split2選別=NP_blend)、8Rのみ）: 本番は 8R 4-5-6、12R 1-3-8 のまま。skip ログ target_model_rows_missing_for_day。影 shadow_graded_npblend は 8R を 3-4-5 に。12R は行が無いので本番のまま。
- dummy（/tmp、NP_blend と P4_basebag＋P3rank / p4_basebag + p3rank）: 本番は 8R 2-4-7、12R 1-2-5 に差し替え。影は 8R 3-4-5、12R 2-3-9。
- envswitch（BANMA_GRADED_PROD_MODEL=NP_blend）: 8R 3-4-5。data_ro 側の既存ファイルは上書きせず。
- data_ro コピーは試運転用フォルダで確認。正式 data_ro は不変。
- 精算は合成結果（テスト専用）。

## salvage候補
- 1月2日以降、本番（P4_basebag+P3rank）と shadow_graded_npblend を重賞で並べて的中数と回収率を比べる。
