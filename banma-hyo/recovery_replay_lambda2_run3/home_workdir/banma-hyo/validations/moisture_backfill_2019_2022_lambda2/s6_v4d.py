#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階6: 発走前に再現できる手順で ≤3歳 を作り直す（v4d 候補）。既存の値は一切写さない（自分のデータだけ）。
 規則1 馬体重: 学習行は「その日の公式馬体重」（過去のレースなので既知）、予測行は「前走の公式馬体重」（発走前に分かる）。本番 H_prev_all3 と同じ扱い。
 規則2 履歴の始まり: 2023年以降のレースは2022年1月2日からの履歴で特徴量を作る（B_feat_v5mb_a22）。2022年以前のレースは2019年1月1日から（v5mb）。学習も同じ区切り（anchor2022）。
 規則3 騎手出走数: 「前の開催日までの騎乗（出走した分）の数」。同じ日の前のレースは数えない（既存の定義と100%一致を確認）。
 重馬場の切替は S2（v4c と同じ）。出力: s6_cache/W*.npz"""
import os, sys, time, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); SRC='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'
src=open(f'{OUT}/s5_y_variants.py',encoding='utf-8').read().split('VARIANTS={')[0]
G={'__file__':f'{OUT}/s5_y_variants.py','__name__':'s5lib'}; exec(compile(src,'s5_y_variants.py','exec'),G)
F=G['F']; COLS=G['F29']+G['EX7']; y=G['y']; is_y=G['is_y']; pred=G['pred']; own=G['own']; lag=G['lag']; S2=G['S2']; fit=G['fit_ridge']; apply=G['apply']
n=len(F); dates=F.date.values.astype(str); XB=G['X0'].copy()
A0=pd.read_pickle(f'{SRC}/A_horses.pkl'); R=pd.read_pickle(f'{SRC}/A_races.pkl').set_index('rid'); A0['date']=A0.rid.map(R.date).astype(str)
# 規則3（2019年起点、v5mb 側）
A=A0[A0.starter&(A0.jockey.fillna('').str.len()>0)]
cnt=A.groupby(['jockey','date']).size(); cum=(cnt.groupby(level=0).cumsum()-cnt)
J=A0.set_index(['rid','umaban']).jockey
def jc(r,u,dd):
    j=J.get((r,int(u)))
    if not isinstance(j,str) or not j: return np.nan
    if (j,dd) in cum.index: return float(cum[(j,dd)])
    try: s=cnt.loc[j]; return float(s[s.index<dd].sum())
    except KeyError: return 0.0
JC19=np.array([jc(r,u,dd) for r,u,dd in zip(F.rid,F.umaban,dates)])
# a22 の特徴量を v5mb の行順に
FA=pd.read_pickle(f'{OUT}/B_feat_v5mb_a22.pkl'); pos={(r,int(u)):i for i,(r,u) in enumerate(zip(FA.rid,FA.umaban))}
ja=np.array([pos.get((r,int(u)),-1) for r,u in zip(F.rid,F.umaban)])
XA=np.full_like(XB,np.nan); XA[ja>=0]=FA[COLS].values.astype(float)[ja[ja>=0]]
print('2022年1月2日以降の行で a22 が無い行',int(((dates>='2022-01-02')&(ja<0)).sum()))
# 規則1 学習用（その日の公式馬体重）
A0['bw']=pd.to_numeric(A0.body_weight,errors='coerce'); bwm={(r,int(u)):v for r,u,v in zip(A0.rid,A0.umaban,A0.bw)}
BWS=np.array([bwm.get((r,int(u)),np.nan) for r,u in zip(F.rid,F.umaban)])
ib,imb,ibs,iem,isl=[COLS.index(c) for c in ['body_weight','moist_x_body','body_x_sled','est_moist','sled_weight']]
def sameday(X):
    X=X.copy(); X[:,ib]=BWS; X[:,imb]=X[:,iem]*BWS; X[:,ibs]=BWS*X[:,isl]; return X
def run(Xtr,Xpr,segs):
    raw=np.full(n,np.nan); used=np.array(['']*n,dtype=object)
    trown=np.where(np.isfinite(own),own,lag); hl=trown>=3.0
    for (st,plo,phi,Xt,Xp) in segs:
        keep=dates>=st; predseg=pred&keep&(dates>=plo)&(dates<=phi)
        days=sorted(set(dates[keep])); di={d:i for i,d in enumerate(days)}; DN=np.array([di.get(d,-1) for d in dates])
        tr=is_y&np.isfinite(y)&keep
        def sh(mask):
            c=np.zeros(len(days),bool); c[np.unique(DN[mask])]=True; return np.cumsum(c)-c
        db=sh(tr); rb=sh(tr&(trown>=1.8)); hb=sh(tr&hl); XiT=np.hstack([Xt,Xt*hl[:,None]])
        for i in range(len(days)):
            cur=(DN==i)&predseg
            if db[i]<10 or not cur.any(): continue
            past=tr&(DN<i)&(DN>=0); w=0.92**((i-1-DN).astype(float))
            mn=fit(Xt[past],y[past],w[past]); 
            if mn is None: continue
            raw[cur]=apply(mn,Xp[cur]); used[cur]='n'
            if rb[i]>=10:
                pr=past&(trown>=1.8)
                if pr.sum()>=10:
                    mr=fit(Xt[pr],y[pr],w[pr]); rc=cur&(lag>=1.8)
                    if mr is not None and rc.any(): raw[rc]=apply(mr,Xp[rc]); used[rc]='r'
            if hb[i]>=10:
                hc=cur&(S2>=3.0)
                if hc.any() and (past&hl).any():
                    mh=fit(XiT[past],y[past],w[past],1.0)
                    if mh is not None: raw[hc]=apply(mh,np.hstack([Xp[hc],Xp[hc]])); used[hc]='hi'
    return raw,used.astype(str)
XBj=XB.copy(); XBj[:,COLS.index('jockey_count')]=JC19
ALL=[('2019-01-01','0000','9999')]
def seg2(XtB,XpB,XtA,XpA): return [('2019-01-01','0000','2022-12-31',XtB,XpB),('2022-01-02','2023-01-01','9999',XtA,XpA)]
RUNS={
 'W0':[('2019-01-01','0000','9999',XB,XB)],                      # = V3 の確認
 'W1':[('2019-01-01','0000','9999',sameday(XB),XB)],             # 規則1だけ
 'W2':[('2019-01-01','0000','9999',XBj,XBj)],                    # 規則3だけ（2019年起点）
 'W3':seg2(XB,XB,XA,XA),                                         # 規則2（＋a22側の規則3）
 'W4':seg2(sameday(XBj),XBj,sameday(XA),XA),                     # 規則1＋2＋3 = v4d 候補
 'W5':seg2(XB,XB,sameday(XA),XA),                                # 2022年以前は v4c のまま、2023年以降だけ規則1＋2＋3
}
C=f'{OUT}/s6_cache'
for nm,segs in RUNS.items():
    p=f'{C}/{nm}.npz'
    if os.path.exists(p): continue
    t=time.time(); raw,used=run(None,None,segs); np.savez(p,raw=raw,used=used); print(nm,'done',round(time.time()-t,1),flush=True)
np.savez(f'{OUT}/s6_v4d_inputs.npz',XA=XA,XBj=XBj,BWS=BWS,JC19=JC19)
