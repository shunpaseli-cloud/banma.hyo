import pandas as pd, numpy as np, datetime
F=pd.read_pickle('/workspace/banma_alt_methods_20261214/ltr/outputs/horses.pkl')
DS='/home/workdir/banma-hyo/data/banei_dataset_2023_20261214/'
E=pd.read_csv(DS+'entries_pre.csv',low_memory=False); B=pd.read_csv(DS+'entries_raceday_bodyweight.csv'); L=pd.read_csv(DS+'labels_results_horse.csv',low_memory=False)
X=E[['rid','date','race_no','horse_no','derived_horse_identity','sled_weight_kg']].merge(B[['rid','horse_no','raceday_body_weight_kg','raceday_body_weight_change_kg']],on=['rid','horse_no'],how='left').merge(L[['rid','horse_no','label_finish','label_status','label_actual_starter','label_finish_time_raw']],on=['rid','horse_no'],how='left')
X=X[X.date<='2026-11-07']
X=X.sort_values(['derived_horse_identity','date','race_no']).reset_index(drop=True)
g=X.groupby('derived_horse_identity')
for k in range(1,6): X[f'pw{k}']=g.raceday_body_weight_kg.shift(k)
X['pbw']=X.pw1
fb=X.raceday_body_weight_kg-X.raceday_body_weight_change_kg
m=X.pbw.isna()&fb.notna(); X.loc[m,'pbw']=fb[m]
X['bwl']=X.pw1-X.pw2
X['bwt']=X.pw1-X[['pw2','pw3','pw4']].mean(axis=1,skipna=True)
Y=F.merge(X.rename(columns={'horse_no':'umaban'}),on=['rid','umaban'],how='left')
def cmp(a,b):
    ok=Y[a].notna()&Y[b].notna(); print(a,'match',round(np.isclose(Y[a][ok],Y[b][ok],atol=1e-6).mean(),4),'nan F',Y[a].isna().mean().round(4),'nan rec',Y[b].isna().mean().round(4))
for a,b in [('prev_body_weight','pbw'),('bw_last_change','bwl'),('bw_trend3','bwt')]: cmp(a,b)
# history of finishes: only actual starters?
print(X.label_actual_starter.value_counts())
Xs=X[X.label_actual_starter==True].sort_values(['derived_horse_identity','date','race_no']).copy()
g=Xs.groupby('derived_horse_identity')
for k in range(1,6): Xs[f'pw{k}']=g.raceday_body_weight_kg.shift(k)
Xs['bwl']=Xs.pw1-Xs.pw2
Xs['bwt']=Xs.pw1-Xs[['pw2','pw3','pw4']].mean(axis=1,skipna=True)
Y=F.merge(Xs.rename(columns={'horse_no':'umaban'}),on=['rid','umaban'],how='left')
for a,b in [('bw_last_change','bwl'),('bw_trend3','bwt')]: cmp(a,b)
