
import pandas as pd, numpy as np, sys
V='/home/workdir/banma-hyo/validations'
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import baseline_check as BC
races=BC.load_races()
B=BC.evaluate(races, BC.base_scores(races))
print(B.hit.sum(), B.pay.sum()/len(B)/6, (B.cat=='0頭絡み').sum())
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
rows=[]
for rc,s in zip(races, BC.base_scores(races)):
    for u,ss in zip(rc['u'], s): rows.append((rc['rid'],u,ss))
S=pd.DataFrame(rows, columns=['rid','umaban','s'])
m=BH.merge(S,on=['rid','umaban'])
print(len(m), np.abs(m.score-m.s).max(), (np.abs(m.score-m.s)<1e-9).mean())
BR=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
mm=B.merge(BR,on='rid'); print((mm.box_x==mm.box_y).mean(), mm.zero.sum(), B.cat.value_counts().to_dict())
print(pd.Series([r['method'] for r in races]).value_counts())
R=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv')
print(R.band_prerace.value_counts(dropna=False), R.half.value_counts())
print(R.prerace_moist.isna().sum())
