import pathlib
p=pathlib.Path('ops/run_prod_prediction_save.sh'); s=p.read_text()
old='exit $RC\n'
assert s.endswith(old)
add='''# 2027年1月1日 16:10 ユーザー決定「重賞は再建のを使おう」: 本番保存の後、重賞だけ再建 P4_layer_rule の3頭BOXへ差し替えた記録
# （prod/<YYYYMMDD>/graded_p4_boxes.csv、元の races.csv は変更しない）を書く。再建ファイルが無い日は本番のまま記録し skip ログだけ残す。
GRADED_PROD="/home/workdir/banma-hyo/shadow_records/prod/${D//-/}"
if [ -f "$GRADED_PROD/races.csv" ]; then
  GP4=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/prod/graded_p4_apply.py" --date "$D" --mode live --prod-dir "$GRADED_PROD" 2>>"$LOG"); GP4_RC=$?
  echo "$GP4" | tee -a "$LOG"
fi
'''
s=s[:-len(old)]+add+old
p.write_text(s)
