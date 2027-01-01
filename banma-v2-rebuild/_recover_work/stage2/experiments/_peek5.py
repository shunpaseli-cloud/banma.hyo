import pandas as pd, ast
r=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
h=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
for rid in ['20250108-R04','20230218-R11','20230917-R11']:
    print(r[r.rid==rid].T)
    print(h[h.rid==rid].sort_values('umaban').to_string())
# mem races: is mem always outside top3 by score?
for rid in h[h.mem].rid.unique()[:46]:
    g=h[h.rid==rid].sort_values(['score','umaban'],ascending=[False,True])
    rk=list(g.umaban).index(int(h[(h.rid==rid)&h.mem].umaban.iloc[0]))+1
    if rk<=3: print('mem inside top3', rid, rk)
print('done')
# zero vs k_placed
rf=pd.read_pickle('/home/workdir/banma-hyo/validations/miss_deep_dive_20261228/_race_features.pkl')
mm=r.merge(rf[['rid','k_placed','cat','placed','k']],on='rid')
print(pd.crosstab(mm.zero, mm.cat))
print(pd.crosstab(mm.k_placed, mm.cat))
print((mm.zero==r.zero).all(), (mm.hit==r.hit).all())
