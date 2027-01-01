import pandas as pd, ast
B='/home/workdir/banma-hyo/validations/'
h=pd.read_csv(B+'one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
H=pd.read_pickle(B+'miss_deep_dive_20261228/_horses.pkl')
m=h.merge(H[['rid','umaban','status','horse']],on=['rid','umaban'],how='left')
print(pd.crosstab(m.status.fillna('NA'), m.finish.isna()))
print(m[m.finish.isna()].groupby(m.date.str[:4]).size())
# are NaN finish horses ever in top3set?
r=pd.read_csv(B+'one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid')
cnt=0
for _,x in m[m.finish.isna()].iterrows():
    if x.umaban in ast.literal_eval(r.loc[x.rid,'top3set']): cnt+=1
print('NaN finish in top3set', cnt)
# in stored box
cnt=sum(str(x.umaban) in r.loc[x.rid,'box'].split('-') for _,x in m[m.finish.isna()].iterrows())
print('NaN finish in stored box', cnt, 'of', m.finish.isna().sum())
