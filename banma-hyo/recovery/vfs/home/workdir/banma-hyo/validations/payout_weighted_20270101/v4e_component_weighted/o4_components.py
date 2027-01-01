import os, sys, numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; MB=f'{V}/moisture_backfill_2019_2022_lambda2'; OUT=os.path.dirname(os.path.abspath(__file__))
PAY=pd.read_pickle(f'{V}/baseline_backfill_2019_2022_lambda2/A_payouts.pkl').groupby('rid').yen.max()
C_SQRT=140.32205179928079; Q95=129080.0; C_CAP=134.25717778429498
def pw_of(rids,kind):
    y=np.array([PAY.get(r,np.nan) for r in rids],float)
    if kind=='none': return np.ones(len(y))
    v=np.sqrt(y)/C_SQRT if kind=='sqrt' else np.sqrt(np.minimum(y,Q95))/C_CAP
    return np.where(np.isfinite(v),v,1.0)

import time
from scipy.optimize import minimize
kind=sys.argv[1]; dst=f'{OUT}/o4_{kind}.npz'
if os.path.exists(dst): raise SystemExit('exists')
FO=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist','elo_0','elo_1']
def pl_negll_w(beta,X,M,O,lam,rw):
    U=X@beta; U=np.where(M,U,-1e9); ll=0.0; G=np.zeros_like(beta); avail=M.copy(); R=np.arange(len(X))
    for k in range(3):
        Ua=np.where(avail,U,-1e9); mx=Ua.max(1,keepdims=True); E=np.exp(Ua-mx)*avail; S=E.sum(1,keepdims=True); Pp=E/S; ch=O[:,k]
        ll+=(rw*(U[R,ch]-(mx[:,0]+np.log(S[:,0])))).sum(); G+=(rw[:,None]*X[R,ch]).sum(0)-np.einsum('r,ri,rif->f',rw,Pp,X); avail[R,ch]=False
    return -ll+lam*beta@beta, -G+2*lam*beta
isW=lambda d: d[5:7] in ('12','01','02')
F=pd.read_pickle(f'{MB}/B_feat_v5mb.pkl').reset_index(drop=True); RR=pd.read_pickle(f'{MB}/B_race_v3mb.pkl').set_index('rid')
out=np.full(len(F),np.nan); pos={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
t=time.time()
for seg,(fp,rp,mlo,mhi) in {'v5mb':('B_feat_v5mb.pkl','B_race_v3mb.pkl','2021-01','2022-12'),'a22':('B_feat_v5mb_a22.pkl','B_race_v3mb_a22.pkl','2023-01','2026-12')}.items():
    FA=pd.read_pickle(f'{MB}/{fp}').reset_index(drop=True); RA=pd.read_pickle(f'{MB}/{rp}').set_index('rid')
    FA['date']=FA.rid.map(RA.date).astype(str); FA['sub']=FA.rid.map(RA['sub']); FA['layer']=FA.rid.map(RA.layer)
    races=[]
    for rid,g in FA.groupby('rid',sort=True):
        races.append(dict(rid=rid,date=g.date.iloc[0],sub=g['sub'].iloc[0],layer=g.layer.iloc[0],idx=g.index.values,Xf=np.nan_to_num(g[FO].values.astype(float)),fin=g.finish.values,pw=float(pw_of([rid],kind)[0])))
    for mo in sorted({r['date'][:7] for r in races if mlo<=r['date'][:7]<=mhi}):
        start=mo+'-01'; s=isW(start)
        trr=[r for r in races if r['date']<start and r['sub']=='pure_O']
        ev=[r for r in races if r['date'][:7]==mo and r['layer']=='≥4歳平場']
        if not ev or len(trr)<30: continue
        A=np.vstack([r['Xf'] for r in trr]); mu=A.mean(0); sd=A.std(0); sd[sd<1e-9]=1.0
        X=[];M=[];Oo=[];W=[]
        for r in trr:
            fin=r['fin']; o=[i for _,i in sorted((f,i) for i,f in enumerate(fin) if f==f)]
            if len(o)<3 or len(fin)<3: continue
            x=np.zeros((10,len(FO))); m=np.zeros(10,bool); k=min(len(fin),10)
            x[:k]=(r['Xf'][:k]-mu)/sd; m[:k]=True
            o=[i for i in o if i<10]
            if len(o)<3: continue
            X.append(x);M.append(m);Oo.append(o[:3]);W.append((1.0 if isW(r['date'])==s else 0.5)*r['pw'])
        X=np.array(X);M=np.array(M);Oo=np.array(Oo);W=np.array(W)
        beta=minimize(pl_negll_w,np.zeros(len(FO)),args=(X,M,Oo,1.0,W),jac=True,method='L-BFGS-B',options=dict(maxiter=500)).x
        for r in ev:
            sc=((r['Xf']-mu)/sd)@beta
            for j,ii in enumerate(r['idx']):
                p=pos.get((r['rid'],int(FA.umaban.values[ii])),-1)
                if p>=0: out[p]=sc[j]
    print(seg,'done',round(time.time()-t,1),flush=True)
with open(dst,'xb') as f: np.savez(f,score_o=out,rid=F.rid.values.astype(str),umaban=F.umaban.values)
if kind=='none':
    E=pd.read_pickle(f'{MB}/C_horse_scores_v5e.pkl'); so=E.score_o.values.astype(float); k=np.isfinite(out)&np.isfinite(so)
    print('v4e score_o との最大差',float(np.max(np.abs(out[k]-so[k]))),'比較行',int(k.sum()))
