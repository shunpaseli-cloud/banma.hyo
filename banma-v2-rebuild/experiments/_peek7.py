import pandas as pd
r=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid')
h=pd.read_csv('/home/workdir/banma-hyo/validations/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
d=h[h.duplicated(['rid','score'],keep=False)]
for rid,g in d.groupby('rid'):
    gg=h[h.rid==rid].sort_values(['score','umaban'],ascending=[False,True])
    print(rid, r.loc[rid,'box'], list(zip(gg.umaban, gg.score.round(4), gg.mem)))
