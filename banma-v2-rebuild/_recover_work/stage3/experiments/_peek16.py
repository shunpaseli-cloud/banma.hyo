import pandas as pd, ast
B='/home/workdir/banma-hyo/validations/'
r=pd.read_csv(B+'one_hit_vs_zero_hit_20261228/_baseline_race.csv')
h=pd.read_csv(B+'one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
H=pd.read_pickle(B+'miss_deep_dive_20261228/_horses.pkl')
for rid in ['20261123-R04','20261130-R10','20261204-R08','20261205-R09']:
    print(r[r.rid==rid][['rid','layer','pays','top3set','box','hit','pay','zero']].to_string())
    print(h[h.rid==rid].sort_values('score',ascending=False).to_string())
print('finish NaN in baseline horse csv', h.finish.isna().sum())
print(h[h.finish.isna()].rid.nunique())
# scratched horses that finished? check if NaN finish horses are in box
