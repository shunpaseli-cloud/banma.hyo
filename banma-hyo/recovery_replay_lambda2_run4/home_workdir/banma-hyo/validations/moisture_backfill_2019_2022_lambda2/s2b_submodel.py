# -*- coding: utf-8 -*-
"""段階2の追加: ≤3歳の部分モデル（通常n・雨r・重hi）の選び分けが既存とどれだけ合うか（v3 と v4）。出力 s2_submodel_agreement.csv"""
import numpy as np,pandas as pd,os
OUT=os.path.dirname(os.path.abspath(__file__)); V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'; SRC=V+'/baseline_backfill_2019_2022_lambda2'
P2=np.load(f'{V}/feature29_importance_20261227/_wf_models.npz'); IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
mor=P2['model_of_row']; ok=mor>=0
ek=pd.Series(np.where(ok,P2['kind'][np.maximum(mor,0)],''),index=pd.MultiIndex.from_arrays([IDX.rid,IDX.u])).astype(str)[ok]
rows=[]
for lab,f in [('v3（前の開催日の最終レース）',f'{SRC}/C_horse_scores_v5.pkl'),('v4（直前レースの公式水分）',f'{OUT}/C_horse_scores_v5mb.pkl')]:
    S=pd.read_pickle(f); mk=S.set_index(['rid','umaban']).used_y.astype(str)
    j=ek.to_frame('e').join(mk.rename('m'),how='inner'); j=j[j.m!='']
    rows.append(dict(version=lab,rows=len(j),agree_rate=round((j.e==j.m).mean()*100,1),**{f'既存{a}→再現{b}':int(((j.e==a)&(j.m==b)).sum()) for a in ['n','r','hi'] for b in ['n','r','hi']}))
D=pd.DataFrame(rows); D.to_csv(f'{OUT}/s2_submodel_agreement.csv',index=False,encoding='utf-8-sig'); print(D.T.to_string())
