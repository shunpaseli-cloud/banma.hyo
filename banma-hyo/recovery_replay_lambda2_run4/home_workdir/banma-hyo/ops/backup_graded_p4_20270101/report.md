# 重賞を再建 P4_layer_rule のBOXに差し替え（本番保存）

確認時刻: 2027年1月1日 16時16分（日本時間）
決定: 2027年1月1日 16:10 ユーザー「重賞は再建のを使おう」

## 変更
- 新規 ops/prod/graded_p4_apply.py
- ops/run_prod_prediction_save.sh: 本番保存の直後（追加の影より前）に graded_p4_apply.py を実行。
- ops/prod/settle.py: 本番 prod_H_prev_all3 を graded_p4_boxes.csv の box で精算し、差し替え前を prod_orig として精算。
- ops/PUBLISH_PREDICTIONS.md: 公開時は graded_p4_boxes.csv の box に合わせる手順を追記。
- 変更前のコピーはこのフォルダ（SHA256SUMS）。

## 出力
shadow_records/prod/<YYYYMMDD>/graded_p4_boxes.csv（新規）と graded_p4_manifest.json。
box=差し替え後、prod_orig_box=差し替え前、box_source=prod / rebuild_p4_graded。元の races.csv・horses.csv・rows.json は変更しない。
再建ファイルが無い・読めない日は本番のまま記録し、ops/runs/graded_p4/skip_<YYYYMMDD>.jsonl に残す（終了コード0）。

## 試運転（shadow_records/_dryrun/graded_p4_20270101/、入力は live_test_20270101 の1月2日本番保存のコピー）
- real: 正式 share の box_p4_graded.csv（8Rのみ、3-4-5）。本番の重賞は8R・12R。8R 4-5-6 → 3-4-5 に差し替え、12R は再建ファイルに無いので本番 1-3-8 のまま。
- missing: 本番のまま、skip ログ記録、終了コード0。
- dummy（/tmp/graded_p4_dummy、race_id 列）: 8R・12R とも差し替え。1R はファイルにあっても重賞でないので本番のまま。
- dummy_altcols（レース番号・BOX・層）: 列名対応の修正後、8R を差し替え。
- 精算: 合成の結果（テスト専用、実際の結果ではない）で、本番が差し替え後、prod_orig が差し替え前のBOXを使うことを確認。
- 1月2日の本番予想を新しく作り直す試運転は、水分ログに発走前の予報が無いという理由で保存されなかった（差し替え処理とは無関係）。

## 重賞判定
本番 prod_predict.layer_of は selection_meta.is_grade が真なら重賞。is_grade は gradedScoreAge4.isGradedRace: grade が BG1〜BG3、レース名に BG1〜3、または grade_races.json の name_keywords の部分一致。
「ばんえい記念」がキーワードにあるため「ばんえい記念まであと○日」も重賞になる。
1月2日の本番の重賞: 8R 重賞 帯広記念4歳以上オープン別定、12R ばんえい記念まであと７８日Ｂ３－３。再建側は12Rを≥4歳平場とする。

## salvage候補
- 12R のようなカウントダウン名を本番の重賞に含めるかは、過去の同名レースの成績で層別に確かめる価値がある。
- 再建 box_p4_graded.csv の model 列は「P4_layer_rule(Split2選別=NP_blend)」。前向き期間のP4は基準ブレンドと同じ、と再建READMEにある。
