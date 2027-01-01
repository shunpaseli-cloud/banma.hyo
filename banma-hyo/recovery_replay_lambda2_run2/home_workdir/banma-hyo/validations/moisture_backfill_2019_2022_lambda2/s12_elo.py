#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Elo の作り直し（stageB_features_*.py の R5_elo と同じ手順の写し。履歴は2019年から）に、K・新馬の初期値 R0・平均への戻り（最後の出走からの日数の半減期）を足した。
その日より前の結果だけで作り、同じ日の結果は日が終わってから反映する（元と同じ）。平均への戻りは「1500 へ向けて、最後の出走からの経過日数の半減期で縮める」。
使い方: python3 s12_elo.py K R0 HALF(0=なし) [start]  →  s12_elo/elo_K{K}_R{R0}_H{HALF}[_start].npz（B_feat_v5mb の行順の elo_0, elo_1。既存は作り直さない）"""
import os, sys, numpy as np, pandas as pd
from collections import defaultdict
OUT=os.path.dirname(os.path.abspath(__file__)); SRC='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'
K=float(sys.argv[1]); R0=float(sys.argv[2]); HALF=float(sys.argv[3]); START=sys.argv[4] if len(sys.argv)>4 else '2019-01-01'
os.makedirs(f'{OUT}/s12_elo',exist_ok=True)
p=f'{OUT}/s12_elo/elo_K{int(K)}_R{int(R0)}_H{int(HALF)}'+('' if START=='2019-01-01' else '_'+START)+'.npz'
if os.path.exists(p): raise SystemExit(0)
R=pd.read_pickle(f'{SRC}/A_races.pkl'); H=pd.read_pickle(f'{SRC}/A_horses.pkl')
ST=pd.read_csv('/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/data_dig_lambda2/outputs/d_status_history_v4.csv',usecols=['rid','umaban','post_status'])
H=H.merge(ST,on=['rid','umaban'],how='left'); H['status2']=H.post_status.fillna(H.status)
H['starter']=H.status2.isin(['finished','dnf','disqualified']); H['dnf']=H.status2.isin(['dnf','disqualified'])
R=R[R.date.astype(str)>=START].copy(); H=H[H.rid.isin(set(R.rid))].copy(); R=R.set_index('rid')
days=sorted(R.date.astype(str).unique())
byday=defaultdict(list)
for rid,g in H.sort_values(['rid','umaban']).groupby('rid',sort=True):
    st=g[g.starter]
    if len(st): byday[str(R.at[rid,'date'])].append((rid,st.key.values,st.umaban.values.astype(int),np.where(st.dnf.values|np.isnan(st.finish.values.astype(float)),len(st)+1,st.finish.values.astype(float))))
elo={}; last={}
def cur(k,dn):
    r=elo.get(k,R0)
    if HALF>0 and k in last: r=1500+(r-1500)*0.5**((dn-last[k])/HALF)
    return r
out={}
for d in days:
    dn=(pd.Timestamp(d)-pd.Timestamp('2019-01-01')).days; new={}
    for rid,keys,ums,rk in byday.get(d,[]):
        E=np.array([cur(k,dn) for k in keys]); n=len(keys)
        for j in range(n):
            o=np.delete(E,j)
            out[(rid,int(ums[j]))]=((E[j]-o.mean())/100,(E[j]-np.sort(o)[::-1][:3].mean())/100) if len(o) else (0.0,0.0)
        if n>=2:
            for i in range(n):
                oth=np.arange(n)!=i; S=(np.sum(rk[oth]>rk[i])+0.5*np.sum(rk[oth]==rk[i]))/(n-1); Ee=np.mean(1/(1+10**((E[oth]-E[i])/400)))
                new[keys[i]]=E[i]+K*(S-Ee)
        for k in keys: last[k]=dn
    elo.update(new)
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl')
v=np.array([out.get((r,int(u)),(np.nan,np.nan)) for r,u in zip(F.rid,F.umaban)],float)
np.savez(p,elo_0=v[:,0],elo_1=v[:,1]); print('saved',p)
