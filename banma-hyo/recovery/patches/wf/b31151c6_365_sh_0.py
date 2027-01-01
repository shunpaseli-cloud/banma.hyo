import pathlib
p=pathlib.Path('h_daily/run_h_daily.py'); s=p.read_text()
old="    if out_dir.exists(): print(json.dumps(dict(status='exists', dir=str(out_dir)), ensure_ascii=False)); return 0"
new="    if (out_dir / 'h_horse_scores.csv').exists(): print(json.dumps(dict(status='exists', dir=str(out_dir)), ensure_ascii=False)); return 0   # 同じ場所に age4flat_scores.csv（ラムダ2）が先にあってもよい"
assert old in s; s=s.replace(old,new)
p.write_text(s)
