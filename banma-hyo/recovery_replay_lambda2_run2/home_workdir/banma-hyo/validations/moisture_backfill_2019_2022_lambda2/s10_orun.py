#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""長い履歴の診断（≥4歳平場）: O層 PL（card F1＋R5_elo、月次、季節重み H50）を条件を変えて作る。s9_longhist2.py の orun と同じ学習（写し）に、
学習行の年齢減衰（半減期）、季節重みの有無、Elo 2列の有無、移動窓の長さを足した。出力: s10_cache/<版>.npz（既存は作り直さない）"""
import os, sys, time, numpy as np, pandas as pd
from scipy.optimize import minimize
OUT=os.path.dirname(os.path.abspath(__file__)); C=f'{OUT}/s10_cache'; os.makedirs(C,exist_ok=True)
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
FO=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist','elo_0','elo_1']
def pl_negll_w(beta,X,M,O,lam,rw):
    U=X@beta; U=np.where(M,U,-1e9); ll=0.0; Gd=np.zeros_like(beta); avail=M.copy(); R=np.arange(len(X))
    for k in range(3):
        Ua=np.where(avail,U,-1e9); mx=Ua.max(1,keepdims=True); E=np.exp(Ua-mx)*avail; S=E.sum(1,keepdims=True); Pp=E/S; ch=O[:,k]
        ll+=(rw*(U[R,ch]-(mx[:,0]+np.log(S[:,0])))).sum(); Gd+=(rw[:,None]*X[R,ch]).sum(0)-np.einsum('r,ri,rif->f',rw,Pp,X); avail[R,ch]=False
    return -ll+lam*beta@beta, -Gd+2*lam*beta
isW=lambda d: d[5:7] in ('12','01','02')
def orun(FX,st,plo,phi,roll=None,half=None,season=True,elo=True):
    cols=FO if elo else FO[:-2]
    FX=FX.copy(); FX['date']=FX.rid.map(RR.date).astype(str); FX['sub']=FX.rid.map(RR['sub']); FX['layer']=FX.rid.map(RR.layer)
    FX=FX[FX.date>=st]
    races=[dict(rid=rid,date=g.date.iloc[0],sub=g['sub'].iloc[0],layer=g.layer.iloc[0],u=g.umaban.values.astype(int),Xf=np.nan_to_num(g[cols].values.astype(float)),fin=g.finish.values) for rid,g in FX.groupby('rid',sort=True)]
    out={}
    for mo in sorted({r['date'][:7] for r in races if plo<=r['date']<=phi}):
        start=mo+'-01'; s=isW(start); t0=pd.Timestamp(start); lo=str((t0-pd.Timedelta(days=roll)).date()) if roll else '0000'
        trr=[r for r in races if lo<=r['date']<start and r['sub']=='pure_O']
        ev=[r for r in races if r['date'][:7]==mo and plo<=r['date']<=phi and r['layer'] in ('≥4歳平場','重賞')]
        if not ev or len(trr)<30: continue
        A=np.vstack([r['Xf'] for r in trr]); mu=A.mean(0); sd=A.std(0); sd[sd<1e-9]=1.0
        X=[];M=[];Oo=[];W=[]
        for r in trr:
            fin=r['fin']; o=[i for _,i in sorted((f,i) for i,f in enumerate(fin) if f==f)]
            if len(o)<3 or len(fin)<3: continue
            x=np.zeros((10,len(cols))); m=np.zeros(10,bool); k=min(len(fin),10); x[:k]=(r['Xf'][:k]-mu)/sd; m[:k]=True
            o=[i for i in o if i<10]
            if len(o)<3: continue
            w=(1.0 if isW(r['date'])==s else 0.5) if season else 1.0
            if half: w*=0.5**(((t0-pd.Timestamp(r['date'])).days/365.0)/half)
            X.append(x);M.append(m);Oo.append(o[:3]);W.append(w)
        beta=minimize(pl_negll_w,np.zeros(len(cols)),args=(np.array(X),np.array(M),np.array(Oo),1.0,np.array(W)),jac=True,method='L-BFGS-B',options=dict(maxiter=500)).x
        for r in ev:
            for uu,v in zip(r['u'],((r['Xf']-mu)/sd)@beta): out[(r['rid'],int(uu))]=float(v)
    return np.array([out.get((r,int(u)),np.nan) for r,u in zip(F.rid,F.umaban)])
_fx={}
def fx(tag):
    if tag not in _fx: _fx[tag]=F if tag=='L' else pd.read_pickle(f'{OUT}/B_feat_v5mb_{tag}.pkl')
    return _fx[tag]
ANC={'a20':'2020-01-02','a21':'2021-01-02','a22':'2022-01-02','a23':'2023-01-02','a24':'2024-01-02','a25':'2025-01-02'}
V={}
V['L19']=dict(tag='L',st='2019-01-01',plo='2021-01-01')
V['A20']=dict(tag='a20',st=ANC['a20'],plo='2021-01-01')
V['A21']=dict(tag='a21',st=ANC['a21'],plo='2022-01-01')
V['A22']=dict(tag='a22',st=ANC['a22'],plo='2023-01-01')
for h in [1,2,3]: V[f'L19_half{h}']=dict(tag='L',st='2019-01-01',plo='2021-01-01',half=h)
V['L19_noseason']=dict(tag='L',st='2019-01-01',plo='2021-01-01',season=False)
V['L19_noelo']=dict(tag='L',st='2019-01-01',plo='2021-01-01',elo=False)
for y in [2,3]: V[f'L19_roll{y}y']=dict(tag='L',st='2019-01-01',plo='2021-01-01',roll=365*y)
for yr in range(2021,2027):
    tag='a%02d'%(yr-2001)
    V[f'P_{yr}']=dict(tag=tag,st=ANC[tag],plo=f'{yr}-01-01',phi=f'{yr}-12-31')
    V[f'P_noseason_{yr}']=dict(tag=tag,st=ANC[tag],plo=f'{yr}-01-01',phi=f'{yr}-12-31',season=False)
    V[f'P_noelo_{yr}']=dict(tag=tag,st=ANC[tag],plo=f'{yr}-01-01',phi=f'{yr}-12-31',elo=False)
which=sys.argv[1:]
for nm,c in V.items():
    if which and not any(w==nm or (w.endswith('*') and nm.startswith(w[:-1])) for w in which): continue
    p=f'{C}/{nm}.npz'
    if os.path.exists(p): continue
    t=time.time(); so=orun(fx(c['tag']),c['st'],c['plo'],c.get('phi','2026-12-31'),c.get('roll'),c.get('half'),c.get('season',True),c.get('elo',True))
    np.savez(p,so=so); print(nm,'done',round(time.time()-t,1),int(np.isfinite(so).sum()),flush=True)
