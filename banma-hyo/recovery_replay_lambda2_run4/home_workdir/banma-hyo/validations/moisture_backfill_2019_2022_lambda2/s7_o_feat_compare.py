#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階7(2)-1: ≥4歳平場の特徴量（card F1 17＋R5_elo 2）を、既存の学習フレーム（/workspace/banma_exp_age4_retrain/scripts/common.load_frame、読むだけ）と
v4d（B_feat_v5mb）・a22版（B_feat_v5mb_a22）で、同じ馬・同じレースで列ごとに突き合わせる。出力 s7_o_feat_compare.csv"""
import os, sys, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,'/workspace/banma_exp_age4_retrain/scripts')
from common import load_frame, FEATS_ELO
fr=load_frame()
FO=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist','elo_0','elo_1']
ex={}; 
for r in fr:
    if r['rtype']!='pure_O': continue
    for x in r['rows']:
        if x['band']=='O': ex[(r['rid'],int(x['no']))]=[x['f'][k] for k in FEATS_ELO]
keys=list(ex.keys()); E=np.array([ex[k] for k in keys],float); yr=np.array([k[0][:4] for k in keys])
out=[]
for nm,f in [('v4d(v5mb)','B_feat_v5mb.pkl'),('a22','B_feat_v5mb_a22.pkl')]:
    F=pd.read_pickle(f'{OUT}/{f}'); pos={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
    j=np.array([pos.get(k,-1) for k in keys]); ok=j>=0
    M=np.full_like(E,np.nan); M[ok]=np.nan_to_num(F[FO].values.astype(float))[j[ok]]
    print(nm,'対応',ok.sum(),'/',len(keys))
    for c in range(len(FO)):
        for y in ['all','2022','2023','2024','2025','2026']:
            m=ok&((yr==y) if y!='all' else True)
            a=E[m,c]; b=M[m,c]
            eq=np.isclose(a,b,rtol=1e-6,atol=1e-6).mean()*100
            cr=np.corrcoef(a,b)[0,1] if np.std(a)>0 and np.std(b)>0 else np.nan
            out.append(dict(src=nm,col=FO[c],year=y,rows=int(m.sum()),exact=round(eq,2),mae=float(np.mean(np.abs(a-b))),corr=round(cr,4)))
R=pd.DataFrame(out); R.to_csv(f'{OUT}/s7_o_feat_compare.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250)
print(R.pivot_table(index='col',columns=['src','year'],values='exact').reindex(FO).to_string())
