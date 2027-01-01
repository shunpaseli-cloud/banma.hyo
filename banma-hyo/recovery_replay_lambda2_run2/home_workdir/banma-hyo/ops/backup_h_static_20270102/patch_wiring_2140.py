import pathlib
p=pathlib.Path('/home/workdir/banma-hyo/ops/run_prod_prediction_save.sh'); s=p.read_text()
old='HDO=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/h_daily/run_h_daily.py" --date "$D" --prod-dir "$GRADED_PROD" 2>>"$LOG"); HD_RC=$?'
new='''# 21:40 変更: run_h_static_morning.py が 前日結果の日次JSON→≤3歳 静的H→≥4歳平場（ラムダ2 age4flat_daily.py）→影(a) ≥4歳平場H2M減点 を順に実行する。
  HDO=$(PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/h_daily/run_h_static_morning.py" --date "$D" --prod-dir "$GRADED_PROD" 2>>"$LOG"); HD_RC=$?'''
assert old in s and 'run_h_static_morning' not in s; p.write_text(s.replace(old,new))
q=pathlib.Path('/home/workdir/banma-hyo/ops/run_shadow_settle.sh'); t=q.read_text()
old2='SETTLE_RC=$?\n'
new2='''SETTLE_RC=$?
# 2027年1月1日 21:40 追加: 精算が保存した競走成績ページ（/tmp/banma_raw_<日付>）から、公式月次ZIPと同じ形の日次JSONを作る
# （ops/h_daily/official_daily/。翌朝の静的H・≥4歳平場が前日の結果として読む。1月分の月次ZIPが出るまでの代わり）。失敗しても精算は止めない。
PYTHONDONTWRITEBYTECODE=1 python3 "$OPS/h_daily/build_official_daily.py" --date "$D" --fetch || echo '{"status":"official_daily_failed"}'
'''
assert t.count(old2)==1 and 'build_official_daily' not in t; q.write_text(t.replace(old2,new2)); print('ok')
