import pathlib
p=pathlib.Path('ops/run_prod_prediction_save.sh'); s=p.read_text()
old='python3 "$OPS/prod/graded_p4_apply.py" --date "$D" --mode live --prod-dir "$GRADED_PROD"'
assert s.count(old)==1
s=s.replace(old, old+' --copy-data-ro-after')
s=s.replace('# 2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」: 本番保存の後、重賞だけ再建 P4_layer_rule の3頭BOXへ差し替えた記録',
 '# 2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」、16:12 本番の重賞は P4_basebag+P3rank: 本番保存の後、重賞だけ再建 box_p4_graded.csv の対象モデル行の3頭BOXへ差し替えた記録')
s=s.replace('# （prod/<YYYYMMDD>/graded_p4_boxes.csv、元の races.csv は変更しない）を書く。',
 '# （prod/<YYYYMMDD>/graded_p4_boxes.csv、元の races.csv は変更しない）を書き、data_ro/prod_scores_<YYYYMMDD>/ にも差し替え後のファイルを追加する。')
p.write_text(s)
