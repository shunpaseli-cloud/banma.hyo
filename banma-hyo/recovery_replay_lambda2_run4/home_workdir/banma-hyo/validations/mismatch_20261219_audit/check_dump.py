import json
P=json.load(open('prod_features_1219.json'))
rows=json.load(open('../predictions_20261219_21/gen/rows_prevday19.json'))['rows']
fn=P['20261219-R03']['feat']
bad=0;tot=0
for r in rows:
  if r['race_date']!='2026-12-19': continue
  H={h['u']:h for h in P[r['race_id']]['horses']}
  for p in r['predictions']:
    h=H[int(p['horse_id'][-2:])]
    for c in p['top_contribs']:
      if c['name'] in fn:
        tot+=1; v=h['x29'][fn.index(c['name'])]
        if v is None or abs(v-c['value'])>1e-3: bad+=1; print('mismatch',r['race_id'],h['u'],c,v)
print('checked',tot,'bad',bad)
