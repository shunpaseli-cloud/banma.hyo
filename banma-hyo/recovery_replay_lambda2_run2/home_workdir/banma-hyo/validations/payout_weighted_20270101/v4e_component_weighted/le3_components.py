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
kind=sys.argv[1]; dst=f'{OUT}/le3_{kind}.npz'
if os.path.exists(dst): raise SystemExit('exists')
src=open(f'{MB}/s5_y_variants.py',encoding='utf-8').read().split('VARIANTS={')[0]
G={'__file__':f'{MB}/s5_y_variants.py','__name__':'s5lib'}; exec(compile(src,'s5_y_variants.py','exec'),G)
F=G['F']; y=G['y']; is_y=G['is_y']; pred=G['pred']; own=G['own']; lag=G['lag']; S2=G['S2']; fit=G['fit_ridge']; apply=G['apply']
n=len(F); dates=F.date.values.astype(str); PW=pw_of(F.rid.values,kind)
Z=np.load(f'{MB}/s6_v4d_inputs.npz'); XA=Z['XA']; XBj=Z['XBj']; BWS=Z['BWS']
COLS=G['F29']+G['EX7']
ib,imb,ibs,iem,isl=[COLS.index(c) for c in ['body_weight','moist_x_body','body_x_sled','est_moist','sled_weight']]
def sameday(X):
    X=X.copy(); X[:,ib]=BWS; X[:,imb]=X[:,iem]*BWS; X[:,ibs]=BWS*X[:,isl]; return X
SEGS=[('2019-01-01','2021-01-01','2022-12-31',sameday(XBj),XBj),('2022-01-02','2023-01-01','9999',sameday(XA),XA)]
t=time.time()
raw=np.full(n,np.nan); used=np.array(['']*n,dtype=object)
trown=np.where(np.isfinite(own),own,lag); hl=trown>=3.0; lamd=0.92; rg=1.0
for (st,plo,phi,Xt,Xp) in SEGS:
    keep=dates>=st; predseg=pred&keep&(dates>=plo)&(dates<=phi)
    days=sorted(set(dates[keep])); di={d:i for i,d in enumerate(days)}; DN=np.array([di.get(d,-1) for d in dates])
    tr=is_y&np.isfinite(y)&keep
    def sh(mask):
        c=np.zeros(len(days),bool); c[np.unique(DN[mask])]=True; return np.cumsum(c)-c
    db=sh(tr); rb=sh(tr&(trown>=1.8)); hb=sh(tr&hl); XiT=np.hstack([Xt,Xt*hl[:,None]])
    for i in range(len(days)):
        cur=(DN==i)&predseg
        if db[i]<10 or not cur.any(): continue
        past=tr&(DN<i)&(DN>=0); w=(lamd**((i-1-DN).astype(float)))*PW
        mn=fit(Xt[past],y[past],w[past],rg)
        if mn is None: continue
        raw[cur]=apply(mn,Xp[cur]); used[cur]='n'
        if rb[i]>=10:
            pr=past&(trown>=1.8)
            if pr.sum()>=10:
                mr=fit(Xt[pr],y[pr],w[pr],rg)
                if mr is not None:
                    rc=cur&(lag>=1.8)
                    if rc.any(): raw[rc]=apply(mr,Xp[rc]); used[rc]='r'
        if hb[i]>=10 and (past&hl).any():
            mh=fit(XiT[past],y[past],w[past],1.0)
            if mh is not None:
                hc=cur&(S2>=3.0)
                if hc.any(): raw[hc]=apply(mh,np.hstack([Xp[hc],Xp[hc]])); used[hc]='hi'
with open(dst,'xb') as f: np.savez(f,raw=raw,used=used.astype(str),rid=F.rid.values.astype(str),umaban=F.umaban.values)
if kind=='none':
    b=np.load(f'/home/workdir/banma-hyo/validations/loop_redo_protocol_20270101/real_run_prep/v4d_y_base.npz',allow_pickle=True)['raw']; m=np.isfinite(raw)
    print('v4d_y_base との最大差(2021+)',float(np.nanmax(np.abs(raw[m]-b[m]))),'nan不一致',int((np.isfinite(b)&(dates>='2021-01-01')&pred&~m).sum()))
print(kind,'done',round(time.time()-t,1))
