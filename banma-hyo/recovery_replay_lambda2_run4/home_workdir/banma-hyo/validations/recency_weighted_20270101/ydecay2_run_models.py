#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ydecay2: 通常・雨の重み dec^n と重の重み dech^n を別々に指定（preregistered_ydecay2.json）。ydecay_run_models.py の写し。 Y（≤3歳）の重み d^n を 0.88/0.90/0.92 で再計算（preregistered_ydecay.json）。run_models.py の Y 部分の写しで、重みの底だけを引数にした。出力 cache/ydecay2_Y_nXXX_hYYY.npz（新規名、既存は上書きしない）"""
import os, sys, time, numpy as np, pandas as pd
N=os.path.dirname(os.path.abspath(__file__)); OLD='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2'; C=f'{N}/cache'
dec=float(sys.argv[1]); dech=float(sys.argv[2]); p=f'{C}/ydecay2_Y_n{int(round(dec*100)):03d}_h{int(round(dech*100)):03d}.npz'
if os.path.exists(p): print('exists, skip',p); sys.exit(0)
src=open(f'{OLD}/s9_longhist2.py',encoding='utf-8').read().split('RUNS=[]')[0]
G={'__file__':f'{OLD}/s9_longhist2.py','__name__':'yd2Y'}; exec(compile(src,'s9_defs','exec'),G)
S6=G['G']; n=G['n']; dates=G['dates']; own=G['own']; lag=G['lag']; S2=G['S2']; fit=G['fit']; apply=G['apply']; is_y=G['is_y']; y=G['y']; pred=G['pred']
sameday=G['sameday']; XBj=G['XBj']; XA=S6['XA']
def yrun(st,Xt,Xp,plo,phi):
    raw=np.full(n,np.nan); used=np.array(['']*n,dtype=object)
    trown=np.where(np.isfinite(own),own,lag); hl=trown>=3.0
    keep=dates>=st; predseg=pred&keep&(dates>=plo)&(dates<=phi)
    days=sorted(set(dates[keep])); di={d:i for i,d in enumerate(days)}; DN=np.array([di.get(d,-1) for d in dates])
    tr=is_y&np.isfinite(y)&keep; XiT=np.hstack([Xt,Xt*hl[:,None]])
    for i in range(len(days)):
        cur=(DN==i)&predseg
        if not cur.any(): continue
        past=tr&(DN<i)&(DN>=0)
        if len(np.unique(DN[past]))<10: continue
        w=dec**((i-1-DN).astype(float)); wh=dech**((i-1-DN).astype(float))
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
                mh=fit(XiT[past],y[past],wh[past],1.0)
                if mh is not None: raw[hc]=apply(mh,np.hstack([Xp[hc],Xp[hc]])); used[hc]='hi'
    return raw,used.astype(str)
t=time.time()
r1,u1=yrun('2019-01-01',sameday(XBj),XBj,'2021-01-01','2022-12-31')
r2,u2=yrun('2022-01-02',sameday(XA),XA,'2023-01-01','2026-12-31')
raw=np.where(np.isfinite(r1),r1,r2); used=np.where(np.isfinite(r1),u1,u2)
np.savez(p,raw=raw,used=used); print(dec,dech,'done',round(time.time()-t,1),int(np.isfinite(raw).sum()),flush=True)
