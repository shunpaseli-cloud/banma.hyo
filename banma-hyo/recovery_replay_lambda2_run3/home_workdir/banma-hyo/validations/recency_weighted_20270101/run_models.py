#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""直近重視の学習（事前登録 preregistered.json の M1〜M6）。v4e の構造・特徴量はそのまま、学習の重みと窓だけ変える。
Y（≤3歳）: moisture_backfill_2019_2022_lambda2/s9_longhist2.py の日次 ridge（0.92^n 重み・S2切替）の写しに、窓と「暦の半減期で置換」を足したもの。
  区間は v4e と同じ: 2021〜2022年は2019年起点（学習行その日の馬体重・予測行は前走）、2023年以降は2022年1月2日起点（a22）。
O（≥4歳平場・全頭4歳以上の重賞）: s10_orun.py の orun（月次 PL・季節重み H50）に半減期・窓を渡す。区間は 2021〜2022年=2019年起点の特徴、2023年以降=a22（学習も2022年1月2日から）。
既存の中間結果は読むだけ。出力: cache/Y_*.npz, cache/O_*.npz"""
import os, sys, time, numpy as np, pandas as pd
N=os.path.dirname(os.path.abspath(__file__)); OLD='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2'; C=f'{N}/cache'; os.makedirs(C,exist_ok=True)
which=sys.argv[1]
if which.startswith('Y'):
    src=open(f'{OLD}/s9_longhist2.py',encoding='utf-8').read().split('RUNS=[]')[0]
    G={'__file__':f'{OLD}/s9_longhist2.py','__name__':'rwY'}; exec(compile(src,'s9_defs','exec'),G)
    S6=G['G']; n=G['n']; dates=G['dates']; own=G['own']; lag=G['lag']; S2=G['S2']; fit=G['fit']; apply=G['apply']; is_y=G['is_y']; y=G['y']; pred=G['pred']
    sameday=G['sameday']; XBj=G['XBj']; XA=S6['XA']
    def yrun(st,Xt,Xp,plo,phi,roll=None,calhalf=None):
        raw=np.full(n,np.nan); used=np.array(['']*n,dtype=object)
        trown=np.where(np.isfinite(own),own,lag); hl=trown>=3.0
        keep=dates>=st; predseg=pred&keep&(dates>=plo)&(dates<=phi)
        days=sorted(set(dates[keep])); di={d:i for i,d in enumerate(days)}; DN=np.array([di.get(d,-1) for d in dates])
        dts=pd.to_datetime(pd.Series(days)).values; dday=((dts-dts[0])/np.timedelta64(1,'D')).astype(float)
        tr=is_y&np.isfinite(y)&keep; XiT=np.hstack([Xt,Xt*hl[:,None]])
        for i in range(len(days)):
            cur=(DN==i)&predseg
            if not cur.any(): continue
            past=tr&(DN<i)&(DN>=0)
            if roll:
                lo=np.searchsorted(dts,dts[i]-np.timedelta64(roll,'D')); past&=(DN>=lo)
            if len(np.unique(DN[past]))<10: continue
            if calhalf: w=np.where(DN>=0,0.5**((dday[i]-dday[np.maximum(DN,0)])/(365.0*calhalf)),0.0)
            else: w=0.92**((i-1-DN).astype(float))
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
    cfg={'Y_base':{},'Y_roll365':{'roll':365},'Y_roll730':{'roll':730},'Y_cal05':{'calhalf':0.5}}[which]
    p=f'{C}/{which}.npz'
    if not os.path.exists(p):
        t=time.time()
        r1,u1=yrun('2019-01-01',sameday(XBj),XBj,'2021-01-01','2022-12-31',**cfg)
        r2,u2=yrun('2022-01-02',sameday(XA),XA,'2023-01-01','2026-12-31',**cfg)
        raw=np.where(np.isfinite(r1),r1,r2); used=np.where(np.isfinite(r1),u1,u2)
        np.savez(p,raw=raw,used=used); print(which,'done',round(time.time()-t,1),int(np.isfinite(raw).sum()),flush=True)
else:
    src=open(f'{OLD}/s10_orun.py',encoding='utf-8').read().split('_fx={}')[0]
    G={'__file__':f'{OLD}/s10_orun.py','__name__':'rwO'}; exec(compile(src,'s10_defs','exec'),G)
    F=G['F']; FA=pd.read_pickle(f'{OLD}/B_feat_v5mb_a22.pkl')
    cfg={'O_base':{},'O_half05':{'half':0.5},'O_half1':{'half':1},'O_half2':{'half':2},'O_roll365':{'roll':365},'O_roll730':{'roll':730}}[which]
    p=f'{C}/{which}.npz'
    if not os.path.exists(p):
        t=time.time()
        a=G['orun'](F,'2019-01-01','2021-01-01','2022-12-31',cfg.get('roll'),cfg.get('half'),True,True)
        b=G['orun'](FA,'2022-01-02','2023-01-01','2026-12-31',cfg.get('roll'),cfg.get('half'),True,True)
        so=np.where(np.isfinite(a),a,b); np.savez(p,so=so); print(which,'done',round(time.time()-t,1),int(np.isfinite(so).sum()),flush=True)
