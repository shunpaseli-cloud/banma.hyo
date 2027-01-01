import pandas as pd, numpy as np, json
B='/home/workdir/banma-hyo/validations/'
U=json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'))
br=pd.read_csv(B+'one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid').layer
rows=[]
for r in U:
  if r['rid'] not in br.index: continue
  ages=[h.get('age') for h in r['horses'] if h.get('starter',True)]
  rows.append(dict(rid=r['rid'],cond=r.get('age_cond') or '', craw=r.get('craw'), name=r.get('name'), minage=min(a for a in ages if a is not None) if any(a is not None for a in ages) else None, layer=br[r['rid']]))
d=pd.DataFrame(rows)
print(d.columns.tolist()); print(U[100].get('ctype'),U[100].get('cval'),U[100].get('craw'))
d['c']=[str(x) for x in d.cond]
print(pd.crosstab(d.minage, d.layer))
print(d[(d.layer!='重賞')].groupby(['minage','layer']).size())
x=d[(d.minage>=4)&(d.layer=='≤3歳')]; print(x.head(5).to_string())
x=d[(d.minage<=3)&(d.layer=='≥4歳平場')]; print(len(x)); print(x.head(8).to_string())
