from pathlib import Path
root=Path('/home/workdir/banma-hyo/ops')
p=root/'run_prod_prediction_save.sh'
s=p.read_text()
ins=r'''# 2027年1月1日追加: 重賞自信度フィルタと雨帯×slow×4頭目（補う版）。既存の保存処理の後に実行。
if [[ " @BANMA_PROD_EXTRA_BR@ " != *" --no-shadows "* ]] && [ -f "/home/workdir/banma-hyo/shadow_records/prod/DD/races.csv" ]; then
  ADDED=@@(PYTHONDONTWRITEBYTECODE=1 python3 "@@OPS/prod/added_shadows_save.py" --date "@@D" --mode live 2>>"@@LOG"); ADDED_RC=@@?
  echo "@@ADDED" | tee -a "@@LOG"
  if [ "@@RC" -eq 0 ] && [ "@@ADDED_RC" -ne 0 ]; then RC=@@ADDED_RC; fi
fi
'''
ins=ins.replace('@BANMA_PROD_EXTRA_BR@','$'+'{BANMA_PROD_EXTRA:-}').replace('/DD/', '/'+'$'+'{D//-/}/').replace('@@','$')
assert s.endswith('exit $RC\n')
p.write_text(s[:-len('exit $RC\n')]+ins+'exit $RC\n')

p=root/'run_shadow_settle.sh'
s=p.read_text()
idx=s.rfind('python3 "$OPS/prod/settle.py"')
assert idx>=0
tail=r'''# 2027年1月1日追加: 重賞自信度フィルタと雨帯×slow×4頭目（補う版）を実際の賭け金で精算。
SETTLE_RC=@@?
PYTHONDONTWRITEBYTECODE=1 python3 "@@OPS/prod/added_shadows_settle.py" --date "@@D" --since "@@ADDED_SINCE" --wrapper
ADDED_RC=@@?
if [ "@@SETTLE_RC" -ne 0 ]; then exit "@@SETTLE_RC"; fi
exit "@@ADDED_RC"
'''.replace('@@','$')
p.write_text(s[:idx]+'ADDED_SINCE=$(date +%s.%N)\n'+s[idx:]+tail)

p=root/'prod/added_shadows_settle.py'
s=p.read_text()
old="""    D=datetime.strptime(a.date,'%Y-%m-%d').strftime('%Y-%m-%d'); DN=D.replace('-','')
    root=pathlib.Path(a.root).resolve()"""
new="""    if a.wrapper:
        import shlex
        extra=argparse.ArgumentParser(add_help=False)
        extra.add_argument('--root'); extra.add_argument('--results'); extra.add_argument('--date')
        e,_=extra.parse_known_args(shlex.split(os.environ.get('BANMA_SETTLE_EXTRA','')))
        if e.root: a.root=e.root
        if e.results: a.results=e.results
        if e.date: a.date=e.date
    D=datetime.strptime(a.date,'%Y-%m-%d').strftime('%Y-%m-%d'); DN=D.replace('-','')
    root=pathlib.Path(a.root).resolve()"""
assert old in s
s=s.replace(old,new)
s=s.replace("    a=ap.parse_args()\n","    ap.add_argument('--wrapper',action='store_true',help=argparse.SUPPRESS)\n    a=ap.parse_args()\n",1)
p.write_text(s)
compile(s,str(p),'exec')
