#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階7(2): ≥4歳平場・重賞の O層スコア（card F1＋R5_elo の月次 PL、季節重み H50）を、2023年以降のレースは
a22版の特徴量（履歴2022年1月2日起点）と2022年1月以降の学習レースだけで作り直す。2022年以前は C_o_score_v5mb.npz のまま。
学習のしかたは stageC_scores_v5mb.py と同じ（コードの写し）。出力: s7_cache/O_a22.npz（既存は上書きしない）"""
import os, time, numpy as np, pandas as pd
from scipy.optimize import minimize
OUT=os.path.dirname(os.path.abspath(__file__)); C=f'{OUT}/s7_cache'; os.makedirs(C,exist_ok=True)
p=f'{C}/O_a22.npz'
if os.path.exists(p): raise SystemExit('O_a22.npz は既にある')
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
FA=pd.read_pickle(f'{OUT}/B_feat_v5mb_a22.pkl'); RA=pd.read_pickle(f'{OUT}/B_race_v3mb_a22.pkl').set_index('rid')
FO=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist','elo_0','elo_1']
def pl_negll_w(beta,X,M,O,lam,rw):
    U=X@beta; U=np.where(M,U,-1e9); ll=0.0; G=np.zeros_like(beta); avail=M.copy(); R=np.arange(len(X))
    for k in range(3):
        Ua=np.where(avail,U,-1e9); mx=Ua.max(1,keepdims=True); E=np.exp(Ua-mx)*avail; S=E.sum(1,keepdims=True); Pp=E/S; ch=O[:,k]
        ll+=(rw*(U[R,ch]-(mx[:,0]+np.log(S[:,0])))).sum(); G+=(rw[:,None]*X[R,ch]).sum(0)-np.einsum('r,ri,rif->f',rw,Pp,X); avail[R,ch]=False
    return -ll+lam*beta@beta, -G+2*lam*beta
FA['date']=FA.rid.map(RA.date).astype(str); FA['sub']=FA.rid.map(RA['sub']); FA['layer']=FA.rid.map(RA.layer)
races=[]
for rid,g in FA.groupby('rid',sort=True):
    races.append(dict(rid=rid,date=g.date.iloc[0],sub=g['sub'].iloc[0],layer=g.layer.iloc[0],idx=g.index.values,Xf=np.nan_to_num(g[FO].values.astype(float)),fin=g.finish.values))
isW=lambda d: d[5:7] in ('12','01','02')
t=time.time(); scoreA=np.full(len(FA),np.nan); info=[]
for mo in sorted({r['date'][:7] for r in races if r['date']>='2023-01-01'}):
    start=mo+'-01'; s=isW(start)
    trr=[r for r in races if r['date']<start and r['sub']=='pure_O']
    ev=[r for r in races if r['date'][:7]==mo and r['layer'] in ('≥4歳平場','重賞')]
    if not ev: continue
    A=np.vstack([r['Xf'] for r in trr]); mu=A.mean(0); sd=A.std(0); sd[sd<1e-9]=1.0
    X=[];M=[];Oo=[];W=[]
    for r in trr:
        fin=r['fin']; o=[i for _,i in sorted((f,i) for i,f in enumerate(fin) if f==f)]
        if len(o)<3 or len(fin)<3: continue
        x=np.zeros((10,len(FO))); m=np.zeros(10,bool); k=min(len(fin),10)
        x[:k]=(r['Xf'][:k]-mu)/sd; m[:k]=True
        o=[i for i in o if i<10]
        if len(o)<3: continue
        X.append(x);M.append(m);Oo.append(o[:3]);W.append(1.0 if isW(r['date'])==s else 0.5)
    X=np.array(X);M=np.array(M);Oo=np.array(Oo);W=np.array(W)
    beta=minimize(pl_negll_w,np.zeros(len(FO)),args=(X,M,Oo,1.0,W),jac=True,method='L-BFGS-B',options=dict(maxiter=500)).x
    for r in ev: scoreA[r['idx']]=((r['Xf']-mu)/sd)@beta
    info.append((mo,len(X)))
print('months',len(info),'first',info[:2],round(time.time()-t,1),'s')
base=np.load(f'{OUT}/C_o_score_v5mb.npz')['score'].copy()
pos={(r,int(u)):i for i,(r,u) in enumerate(zip(FA.rid,FA.umaban))}
d=F.rid.map(RR.date).astype(str).values
ja=np.array([pos.get((r,int(u)),-1) for r,u in zip(F.rid,F.umaban)])
m=(d>='2023-01-01')&(ja>=0); out=base.copy(); out[m]=scoreA[ja[m]]
print('置き換え行',int(m.sum()),'うち有限',int(np.isfinite(out[m]).sum()))
np.savez(p,score=out)
