#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""≤3歳の係数差の切り分け（段階5）。v4b の ≤3歳（stageC_scores_v5mb.py の Y 部分）を基点に、学習の条件を1つずつ変えて、
既存 H_prev_all3 との BOX 一致（2023年1月2日〜2026年12月21日）を比べる。既存の学習コード（engine_base.py / engine_rr.py / capture_walkforward_models.py）は読むだけ。
すべての変種は「その日より前の行だけ」で学習・標準化する（未来の情報なし）。既存の係数の写しは診断用の参考だけ。
出力: s5_cache/<変種>.npz（再開用）, s5_variants.csv, s5_variants_by_year.csv, s5_variants_by_kind.csv"""
import os, sys, json, time
import numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations'; C=f'{OUT}/s5_cache'; os.makedirs(C,exist_ok=True)
sys.path.insert(0,f'{V}/feature29_importance_20261227'); import baseline_check as BC
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); RR=pd.read_pickle(f'{OUT}/B_race_v3mb.pkl').set_index('rid')
F['date']=F.rid.map(RR.date); F['layer']=F.rid.map(RR.layer); F['sub']=F.rid.map(RR['sub']); F['own']=F.rid.map(RR.moist_official)
F29=["est_moist","sled_weight","body_weight","age","sex_male","sex_gelding","field","race_no","gate","umaban","jockey_count","horse_starts","horse_prev_fin_mean","moist_x_body","moist_x_sled","body_x_sled","last5_fin_std","last5_fin_mean","same_jockey_n","same_jockey_fin_mean","same_moist_bucket_n","same_moist_bucket_fin_mean","sled_change_prev","sled_change_vs_last3mean","horse_win_streak","horse_win_rate_10","jockey_win_streak","jockey_win_rate_100","is_grade"]
EX7=["form_last1","form_slope","top3_streak","class_up","class_down","wet_x_class_up","sled_rel_band"]
X0=F[F29+EX7].values.astype(float); n=len(F)
y=np.array([1-(f-1)/max(m-1,1) if f==f else np.nan for f,m in zip(F.finish.values,F.field.values)])
is_y=F['sub'].isin(['pure_2','pure_3','mixed_3_4plus']).values; pred=(F.layer=='≤3歳').values
own=F.own.values.astype(float); lag=F.est_moist.values.astype(float)
# 既存の S2（v2 stage2 の発走前予測。2024年1月20日から。無い行は LAG）— 既存の moisture_sources.npz を (rid,馬番) で対応
IDX=pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv'); MS=np.load('/workspace/banma_rain_review_20261206/inputs/moisture_sources.npz')
s2m={(r,int(u)):v for r,u,v in zip(IDX.rid,IDX.u,MS['S2']) if v==v}
S2=np.array([s2m.get((r,int(u)),np.nan) for r,u in zip(F.rid,F.umaban)]); S2=np.where(np.isfinite(S2),S2,lag)
def standardize(Xa):
    mu=np.array([np.nanmean(c) if np.isfinite(c).any() else 0.0 for c in Xa.T]); Xf=np.where(np.isnan(Xa),mu,Xa)
    sd=np.sqrt(((Xf-mu)**2).mean(0))+1e-9; return mu,sd,(Xf-mu)/sd
def fit_ridge(Xa,ya,w,lam=1.0,std_mask=None):
    if len(ya)<10: return None
    if std_mask is None: mu,sd,Zs=standardize(Xa)
    else:
        mu,sd,_=standardize(Xa[std_mask]); Zs=(np.where(np.isnan(Xa),mu,Xa)-mu)/sd
    Z=np.hstack([np.ones((len(Zs),1)),Zs]); A=(Z*w[:,None]).T@Z
    A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam
    try: b=np.linalg.solve(A,(Z*w[:,None]).T@ya)
    except np.linalg.LinAlgError: b=np.linalg.lstsq(A,(Z*w[:,None]).T@ya,rcond=None)[0]
    return mu,sd,b
def apply(m,X):
    mu,sd,b=m; Z=(np.where(np.isnan(X),mu,X)-mu)/sd; return b[0]+Z@b[1:]
def run_y(o):
    """o: start（学習・標準化・日の数え始め。'2023+のみ2022-01-02'の切替も可）, lam, ridge, own2022lag, hgate, std_days, win_days, rain_min"""
    raw=np.full(n,np.nan); used=np.array(['']*n,dtype=object)
    start_for=o.get('start_rule')  # None / 'anchor2022'
    dates=F.date.values
    segs=[(None,'9999')] if start_for!='anchor2022' else [('2019-01-01','2022-12-31'),('2022-01-02','9999')]
    for seg_start,seg_end in segs:
        st=o.get('start') if seg_start is None else seg_start
        keep=(dates>=st) if st else np.ones(n,bool)
        # 予測対象: このセグメントの期間（anchor2022 は 2022年以前の予測を2019年起点、2023年以降を2022年起点で）
        predseg=pred&keep&((dates<='2022-12-31') if seg_end=='2022-12-31' else ((dates>='2023-01-01') if start_for=='anchor2022' else np.ones(n,bool)))
        days=sorted(set(dates[keep])); di={d:i for i,d in enumerate(days)}
        DN=np.array([di.get(d,-1) for d in dates])
        X=X0
        trown=own.copy()
        if o.get('own2022lag'): trown=np.where(dates<'2023-01-01',lag,trown)
        trown=np.where(np.isfinite(trown),trown,lag)   # 既存の OWNTR（公式が無い行は LAG）
        tr=is_y&np.isfinite(y)&keep
        def subs_has(mask):
            c=np.zeros(len(days),bool); c[np.unique(DN[mask])]=True; return np.cumsum(c)-c
        thr=o.get('rain',1.8); lamd=o.get('decay',0.92); rg=o.get('ridge',1.0); hv=o.get('heavy',3.0)
        days_before=subs_has(tr); rain_before=subs_has(tr&(trown>=thr)); heavy_before=subs_has(tr&(trown>=hv))
        hl=(trown>=hv); XiT=np.hstack([X,X*hl[:,None]])
        sw=lag; hg=S2 if o.get('hgate')=='S2' else lag
        for i in range(len(days)):
            cur=(DN==i)&predseg
            if days_before[i]<10 or not cur.any(): continue
            past=tr&(DN<i)&(DN>=0)
            if o.get('win_days'): past&=DN>=i-o['win_days']
            w=lamd**((i-1-DN).astype(float))
            smask=None
            if o.get('std_days'): smask=(DN[past]>=i-o['std_days'])
            mn=fit_ridge(X[past],y[past],w[past],rg,smask)
            if mn is None: continue
            raw[cur]=apply(mn,X[cur]); used[cur]='n'
            if rain_before[i]>=10:
                pr=past&(trown>=thr)
                if pr.sum()>=o.get('rain_min',10):
                    mr=fit_ridge(X[pr],y[pr],w[pr],rg,None if smask is None else (DN[pr]>=i-o['std_days'])); rc=cur&(sw>=thr)
                    if mr is not None and rc.any(): raw[rc]=apply(mr,X[rc]); used[rc]='r'
            if heavy_before[i]>=10:
                hc=cur&(hg>=hv)
                if hc.any() and (past&hl).any():
                    mh=fit_ridge(XiT[past],y[past],w[past],1.0,smask)
                    if mh is not None: raw[hc]=apply(mh,np.hstack([X[hc],X[hc]])); used[hc]='hi'
    return raw,used.astype(str)
VARIANTS={
 'V0 v4b のまま（基点）':{},
 'V1 学習開始を2022年1月2日に（既存のデータ開始と同じ）':{'start':'2022-01-02'},
 'V2 V1＋2022年の学習行の水分ラベルを LAG に（既存は2022年に公式水分が無い）':{'start':'2022-01-02','own2022lag':True},
 'V3 重馬場の切替を既存の S2（2024年1月20日から）に':{'hgate':'S2'},
 'V4 標準化を直近365日の行だけで':{'std_days':365},
 'V5 学習の窓を直近365日に':{'win_days':365},
 'V6 重み 0.90^n':{'decay':0.90},
 'V7 重み 0.94^n':{'decay':0.94},
 'V8 正則化 ridge 0.3':{'ridge':0.3},
 'V9 正則化 ridge 3':{'ridge':3.0},
 'V10 組合せ: S2切替＋学習開始を2022年1月2日に固定（2022年以前のレースは2019年起点=anchor2022）':{'hgate':'S2','start_rule':'anchor2022'},
 'V11 組合せ: V10＋2022年の水分ラベルを LAG に':{'hgate':'S2','start_rule':'anchor2022','own2022lag':True},
 'V12 組合せ: S2切替＋ridge 0.3':{'hgate':'S2','ridge':0.3},
}
only=sys.argv[1:] 
res={}
for name,o in VARIANTS.items():
    if only and not any(name.startswith(x) for x in only): continue
    p=f'{C}/'+name.split()[0]+'.npz'
    if os.path.exists(p): continue
    t=time.time(); raw,used=run_y(o); np.savez(p,raw=raw,used=used); print(name,'done',round(time.time()-t,1),'s',flush=True)
