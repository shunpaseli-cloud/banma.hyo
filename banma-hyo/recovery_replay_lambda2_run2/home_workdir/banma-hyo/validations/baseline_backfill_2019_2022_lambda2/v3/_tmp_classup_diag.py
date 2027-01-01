import numpy as np,pandas as pd
OUT='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'; V='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations'
F=pd.read_pickle(f'{OUT}/B_feat_v4.pkl'); R=pd.read_pickle(f'{OUT}/A_races.pkl').set_index('rid'); RR=pd.read_pickle(f'{OUT}/B_race_v3.pkl').set_index('rid')
key={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
P2=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz'); IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
ok=P2['model_of_row']>=0; ii=np.where(ok)[0]
fi=np.array([key.get((r,int(u)),-1) for r,u in zip(IDX.rid.values[ii],IDX.u.values[ii])]); m=fi>=0; ii=ii[m]; fi=fi[m]
a=P2['design'][ii,32].astype(float); b=F.class_up.values[fi]
rid=F.rid.values[fi]
for lab,mask in [('既存NaN・再現あり',np.isnan(a)&~np.isnan(b)),('既存あり・再現NaN',~np.isnan(a)&np.isnan(b)),('両方あり・値違い',~np.isnan(a)&~np.isnan(b)&(a!=b))]:
    print(lab,int(mask.sum()))
    t=pd.Series(rid[mask]).value_counts().index[:6]
    for r in t: print('  ',r,R.name.get(r),RR.ctype.get(r),RR.cval.get(r))
