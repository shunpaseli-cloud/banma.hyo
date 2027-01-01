#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階9(c): 2019年からの長い履歴が効くか（再現とは別の候補）。
≤3歳（Y: s6 の日次 ridge＋S2切替、学習行はその日の馬体重・予測行は前走馬体重）と ≥4歳平場・重賞（O: card F1＋R5_elo の月次 PL、季節重み H50）を、
 L = 履歴2019年から（B_feat_v5mb）／ S = 履歴はテスト年の前年1月2日から（a20/a21/a22。v4e の「2022年1月2日起点」を各分割に当てはめたもの）
 × 拡大型（学習の始まりを固定: L は2019年、S は起点）／移動窓（学習は予測日の直前365日）で、テスト年 2020〜2023年（＋参考 2024〜2026年）を予測する。
2020年は起点2019年1月2日＝データの始まりなので S と L は同じ。出力: s9_cache2/*.npz（s9_cache は学習行の欠け除外を入れた初版で、W4 と合わなかったため使わない。残してある）（既存は作り直さない）"""
import os, sys, time, numpy as np, pandas as pd
from scipy.optimize import minimize
OUT=os.path.dirname(os.path.abspath(__file__)); C9=f'{OUT}/s9_cache2'; os.makedirs(C9,exist_ok=True)
src=open(f'{OUT}/s6_v4d.py',encoding='utf-8').read().split('RUNS={')[0]
G={'__file__':f'{OUT}/s6_v4d.py','__name__':'s6lib'}; exec(compile(src,'s6_v4d_defs','exec'),G)
F=G['F']; COLS=G['COLS']; y=G['y']; is_y=G['is_y']; pred=G['pred']; own=G['own']; lag=G['lag']; S2=G['S2']; fit=G['fit']; apply=G['apply']
n=G['n']; dates=G['dates']; sameday=G['sameday']; XBj=G['XBj']
TAG={2021:('a20','2020-01-02'),2022:('a21','2021-01-02'),2023:('a22','2022-01-02')}
def load_tag(tag):
    FA=pd.read_pickle(f'{OUT}/B_feat_v5mb_{tag}.pkl'); pos={(r,int(u)):i for i,(r,u) in enumerate(zip(FA.rid,FA.umaban))}
    ja=np.array([pos.get((r,int(u)),-1) for r,u in zip(F.rid,F.umaban)]); return FA,ja
def yrun(st,Xt,Xp,plo,phi,roll=None):
    raw=np.full(n,np.nan); used=np.array(['']*n,dtype=object)
    trown=np.where(np.isfinite(own),own,lag); hl=trown>=3.0
    keep=dates>=st; predseg=pred&keep&(dates>=plo)&(dates<=phi)
    days=sorted(set(dates[keep])); di={d:i for i,d in enumerate(days)}; DN=np.array([di.get(d,-1) for d in dates])
    dts=pd.to_datetime(pd.Series(days)).values
    tr=is_y&np.isfinite(y)&keep
    XiT=np.hstack([Xt,Xt*hl[:,None]])
    for i in range(len(days)):
        cur=(DN==i)&predseg
        if not cur.any(): continue
        past=tr&(DN<i)&(DN>=0)
        if roll:
            lo=np.searchsorted(dts,dts[i]-np.timedelta64(roll,'D')); past&=(DN>=lo)
        if len(np.unique(DN[past]))<10: continue
        w=0.92**((i-1-DN).astype(float))
        mn=fit(Xt[past],y[past],w[past])
        if mn is None: continue
        raw[cur]=apply(mn,Xp[cur]); used[cur]='n'
        pr=past&(trown>=1.8)
        if len(np.unique(DN[pr]))>=10 and pr.sum()>=10:
            mr=fit(Xt[pr],y[pr],w[pr]); rc=cur&(lag>=1.8)
            if mr is not None and rc.any(): raw[rc]=apply(mr,Xp[rc]); used[rc]='r'
        if len(np.unique(DN[past&hl]))>=10:
            hc=cur&(S2>=3.0)
            if hc.any():
                mh=fit(XiT[past],y[past],w[past],1.0)
                if mh is not None: raw[hc]=apply(mh,np.hstack([Xp[hc],Xp[hc]])); used[hc]='hi'
    return raw,used.astype(str)
# ---- O ----
RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
FO=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist','elo_0','elo_1']
def pl_negll_w(beta,X,M,O,lam,rw):
    U=X@beta; U=np.where(M,U,-1e9); ll=0.0; Gd=np.zeros_like(beta); avail=M.copy(); R=np.arange(len(X))
    for k in range(3):
        Ua=np.where(avail,U,-1e9); mx=Ua.max(1,keepdims=True); E=np.exp(Ua-mx)*avail; S=E.sum(1,keepdims=True); Pp=E/S; ch=O[:,k]
        ll+=(rw*(U[R,ch]-(mx[:,0]+np.log(S[:,0])))).sum(); Gd+=(rw[:,None]*X[R,ch]).sum(0)-np.einsum('r,ri,rif->f',rw,Pp,X); avail[R,ch]=False
    return -ll+lam*beta@beta, -Gd+2*lam*beta
isW=lambda d: d[5:7] in ('12','01','02')
def orun(FX,st,plo,phi,roll=None):
    FX=FX.copy(); FX['date']=FX.rid.map(RR.date).astype(str); FX['sub']=FX.rid.map(RR['sub']); FX['layer']=FX.rid.map(RR.layer)
    FX=FX[FX.date>=st]
    races=[dict(rid=rid,date=g.date.iloc[0],sub=g['sub'].iloc[0],layer=g.layer.iloc[0],u=g.umaban.values.astype(int),Xf=np.nan_to_num(g[FO].values.astype(float)),fin=g.finish.values) for rid,g in FX.groupby('rid',sort=True)]
    out={}
    for mo in sorted({r['date'][:7] for r in races if plo<=r['date']<=phi}):
        start=mo+'-01'; s=isW(start); lo=str((pd.Timestamp(start)-pd.Timedelta(days=roll)).date()) if roll else '0000'
        trr=[r for r in races if lo<=r['date']<start and r['sub']=='pure_O']
        ev=[r for r in races if r['date'][:7]==mo and plo<=r['date']<=phi and r['layer'] in ('≥4歳平場','重賞')]
        if not ev or len(trr)<30: continue
        A=np.vstack([r['Xf'] for r in trr]); mu=A.mean(0); sd=A.std(0); sd[sd<1e-9]=1.0
        X=[];M=[];Oo=[];W=[]
        for r in trr:
            fin=r['fin']; o=[i for _,i in sorted((f,i) for i,f in enumerate(fin) if f==f)]
            if len(o)<3 or len(fin)<3: continue
            x=np.zeros((10,len(FO))); m=np.zeros(10,bool); k=min(len(fin),10); x[:k]=(r['Xf'][:k]-mu)/sd; m[:k]=True
            o=[i for i in o if i<10]
            if len(o)<3: continue
            X.append(x);M.append(m);Oo.append(o[:3]);W.append(1.0 if isW(r['date'])==s else 0.5)
        beta=minimize(pl_negll_w,np.zeros(len(FO)),args=(np.array(X),np.array(M),np.array(Oo),1.0,np.array(W)),jac=True,method='L-BFGS-B',options=dict(maxiter=500)).x
        for r in ev:
            for uu,v in zip(r['u'],((r['Xf']-mu)/sd)@beta): out[(r['rid'],int(uu))]=float(v)
    return np.array([out.get((r,int(u)),np.nan) for r,u in zip(F.rid,F.umaban)])
RUNS=[]
RUNS.append(('L_exp','2019-01-01','2020-01-01','2026-12-31',None,'L'))
RUNS.append(('L_roll','2019-01-01','2020-01-01','2026-12-31',365,'L'))
for yr,(tag,anc) in TAG.items():
    RUNS.append((f'S_exp_{yr}',anc,f'{yr}-01-01',f'{yr}-12-31',None,tag))
    RUNS.append((f'S_roll_{yr}',anc,f'{yr}-01-01',f'{yr}-12-31',365,tag))
which=sys.argv[1] if len(sys.argv)>1 else 'all'
for nm,st,plo,phi,roll,tag in RUNS:
    p=f'{C9}/{nm}.npz'
    if os.path.exists(p) or (which!='all' and which not in nm): continue
    t=time.time()
    if tag=='L':
        Xt=sameday(XBj); Xp=XBj; FX=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); hs=F.horse_win_streak.fillna(0).values
    else:
        FA,ja=load_tag(tag); XS=np.full_like(XBj,np.nan); XS[ja>=0]=FA[COLS].values.astype(float)[ja[ja>=0]]
        Xt=sameday(XS); Xp=XS; FX=FA
        hs=np.full(n,np.nan); hs[ja>=0]=FA.horse_win_streak.fillna(0).values[ja[ja>=0]]
    raw,used=yrun(st,Xt,Xp,plo,phi,roll)
    so=orun(FX,st,plo,phi,roll)
    np.savez(p,raw=raw,used=used,so=so,hs=hs); print(nm,'done',round(time.time()-t,1),'Y有限',int(np.isfinite(raw).sum()),'O有限',int(np.isfinite(so).sum()),flush=True)
