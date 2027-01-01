import json
p='/home/workdir/banma-hyo/ops/prod/h_static_prod.json'; c=json.load(open(p))
assert c['enabled'] is False
c['h_layers']['≥4歳平場']='ops/h_daily/out/<YYYYMMDD>/age4flat_scores.csv（ラムダ2 age4flat_daily.py、O_H50＋class_up、11月凍結。run_h_static_morning.py が毎朝作る）。無い日は本番コードで代用'
c.setdefault('history',[]).append({'at':'2027-01-01T22:10:00+09:00','event':'note_updated（≥4歳平場をラムダ2の毎朝計算に）','enabled':False})
json.dump(c,open(p,'w'),ensure_ascii=False,indent=1); print('ok', c['enabled'], c['variant'])
