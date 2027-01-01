import numpy as np,pandas as pd
V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'; B=V+'/baseline_backfill_2019_2022_lambda2'
A=pd.read_pickle(B+'/A_races.pkl').sort_values(['date','race_no'])
A=A[A.moist.notna()]
A['prev_race_moist']=A.moist.shift(1)
P2=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz'); IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
IDX['est']=P2['design'][:,0]; g=IDX.groupby('rid').agg(date=('date','first'),est=('est','first')).reset_index()
g=g.merge(A[['rid','prev_race_moist']],on='rid',how='left'); m=g.est.notna()&g.prev_race_moist.notna()
print('n',m.sum(),'完全一致',round(np.isclose(g.est[m],g.prev_race_moist[m]).mean(),4),'corr',round(g.est[m].corr(g.prev_race_moist[m]),4))
x=g[m&~np.isclose(g.est,g.prev_race_moist)]; print(len(x)); print(x.head(10).to_string())
