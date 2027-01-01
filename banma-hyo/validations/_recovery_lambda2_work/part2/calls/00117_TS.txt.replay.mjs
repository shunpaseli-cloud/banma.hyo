"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const c = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階C: スコアを作る（ウォークフォワード。各レースは、その日より前のデータだけで学習したモデルで採点）。
Y層（≤3歳を含むレース）: engine_rr.run_pool の B_cur と同じ設計 — 29特徴＋追加7信号、リッジ（目的変数=着順スコア 1-(着-1)/(頭数-1)）、
  開催日ごとに再学習、重み 0.92^(経過開催日数)、学習はY層の過去全レース（拡大型）、過去の開催日が10日(WARM)未満なら採点しない。
  雨モデル: 自レースの公式水分≥1.8 の過去行で別に学習し、当日の水分（発走前の代わり＝直前開催の最終公式水分）≥1.8 なら使う。
  重馬場モデル: 公式水分≥3.0 の交互作用付きリッジ（λ=1）、当日の水分（同上）≥3.0 なら使う（本番のゲートS2=当日1R補正は2019〜2022年に無いので代用）。
  最終: max(raw,0.001) − 0.05×min(連勝数,3)（メムロ除く） − 指定3騎手に 0.05×sd。
O層（全頭4歳以上の平場）: 月ごと再学習の Plackett-Luce（card F1＋R5_elo、λ=1、季節重み H50: 同じ季節1・違う季節0.5、学習は過去の全頭4歳以上レース、30R未満なら採点しない）。
重賞: 本番は graded5（重賞だけで学習）。ここでは O層の PL スコアで代用。
出力: C_y_raw.npz, C_o_score.npz（再開用に段階ごとに保存）, C_horse_scores.pkl"""
import os, sys, json, time
os.environ.setdefault("OMP_NUM_THREADS","2")
import numpy as np, pandas as pd
from scipy.optimize import minimize
OUT=os.path.dirname(os.path.abspath(__file__))
F=pd.read_pickle(f'{OUT}/B_feat.pkl'); RR=pd.read_pickle(f'{OUT}/B_race.pkl').set_index('rid')
F['date']=F.rid.map(RR.date); F['layer']=F.rid.map(RR.layer); F['sub']=F.rid.map(RR['sub']); F['own_moist']=F.rid.map(RR.moist_official)
F29=["est_moist","sled_weight","body_weight","age","sex_male","sex_gelding","field","race_no","gate","umaban","jockey_count","horse_starts","horse_prev_fin_mean","moist_x_body","moist_x_sled","body_x_sled","last5_fin_std","last5_fin_mean","same_jockey_n","same_jockey_fin_mean","same_moist_bucket_n","same_moist_bucket_fin_mean","sled_change_prev","sled_change_vs_last3mean","horse_win_streak","horse_win_rate_10","jockey_win_streak","jockey_win_rate_100","is_grade"]
EX7=["form_last1","form_slope","top3_streak","class_up","class_down","wet_x_class_up","sled_rel_band"]
def standardize(Xa):
    mu=np.array([np.nanmean(c) if np.isfinite(c).any() else 0.0 for c in Xa.T]); Xf=np.where(np.isnan(Xa),mu,Xa)
    sd=np.sqrt(((Xf-mu)**2).mean(0))+1e-9; return mu,sd,(Xf-mu)/sd
def fit_ridge(Xa,ya,w,lam=1.0):
    if len(ya)<10: return None
    mu,sd,Zs=standardize(Xa); Z=np.hstack([np.ones((len(Zs),1)),Zs]); A=(Z*w[:,None]).T@Z
    A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam
    try: b=np.linalg.solve(A,(Z*w[:,None]).T@ya)
    except np.linalg.LinAlgError: b=np.linalg.lstsq(A,(Z*w[:,None]).T@ya,rcond=None)[0]
    return mu,sd,b
def apply(m,X):
    mu,sd,b=m; Z=(np.where(np.isnan(X),mu,X)-mu)/sd; return b[0]+Z@b[1:]
# ---------- Y ----------
if not os.path.exists(f'{OUT}/C_y_raw.npz'):
    t=time.time()
    X=F[F29+EX7].values.astype(float); n=len(F)
    y=np.array([1-(f-1)/max(m-1,1) if f==f else np.nan for f,m in zip(F.finish.values,F.field.values)])
    days=sorted(F.date.unique()); di={d:i for i,d in enumerate(days)}; DN=F.date.map(di).values
    is_y=F['sub'].isin(['pure_2','pure_3','mixed_3_4plus','mixedY']).values; pred=(F.layer=='≤3歳').values
    tr=is_y&np.isfinite(y); own=F.own_moist.values; sw=F.est_moist.values
    def subs_has(mask):
        c=np.bincount(DN[mask],minlength=len(days))>0; return np.concatenate([[0],np.cumsum(c)[:-1]])
    days_before=subs_has(tr); rain_before=subs_has(tr&(own>=1.8)); heavy_before=subs_has(tr&(own>=3.0))
    hl=(own>=3.0); XiT=np.hstack([X,X*hl[:,None]])
    raw=np.full(n,np.nan); used=np.array(['']*n,dtype=object)
    for i in range(len(days)):
        cur=(DN==i)&pred
        if days_before[i]<10 or not cur.any(): continue
        past=tr&(DN<i); w=0.92**((i-1-DN).astype(float))
        mn=fit_ridge(X[past],y[past],w[past])
        if mn is None: continue
        raw[cur]=apply(mn,X[cur]); used[cur]='n'
        if rain_before[i]>=10:
            pr=past&(own>=1.8)
            if pr.sum()>=10:
                mr=fit_ridge(X[pr],y[pr],w[pr]); rc=cur&(sw>=1.8)
                if mr is not None and rc.any(): raw[rc]=apply(mr,X[rc]); used[rc]='r'
        if heavy_before[i]>=10:
            hc=cur&(sw>=3.0)
            if hc.any() and (past&hl).any():
                mh=fit_ridge(XiT[past],y[past],w[past],lam=1.0)
                if mh is not None: raw[hc]=apply(mh,np.hstack([X[hc],X[hc]])); used[hc]='hi'
    np.savez(f'{OUT}/C_y_raw.npz',raw=raw,used=used.astype(str))
    print('Y done',round(time.time()-t,1),'s', pd.Series(used).value_counts().to_dict(),flush=True)
# ---------- O (PL, 月次) ----------
FO=['w_rel','w_delta_prev','w_minus_best_top3','best_top3_missing','female','age_months','c_form_last1','form_avg3','win_rate5','top3_rate5','log_starts','log_days_since','no_history','last_dnf','class_change','class_unknown_or_switch','scratch_hist','elo_0','elo_1']
def pl_negll_w(beta,X,M,O,lam,rw):
    U=X@beta; U=np.where(M,U,-1e9); ll=0.0; G=np.zeros_like(beta); avail=M.copy(); R=np.arange(len(X))
    for k in range(3):
        Ua=np.where(avail,U,-1e9); mx=Ua.max(1,keepdims=True); E=np.exp(Ua-mx)*avail; S=E.sum(1,keepdims=True); Pp=E/S; ch=O[:,k]
        ll+=(rw*(U[R,ch]-(mx[:,0]+np.log(S[:,0])))).sum(); G+=(rw[:,None]*X[R,ch]).sum(0)-np.einsum('r,ri,rif->f',rw,Pp,X); avail[R,ch]=False
    return -ll+lam*beta@beta, -G+2*lam*beta
if not os.path.exists(f'{OUT}/C_o_score.npz'):
    t=time.time()
    Fo=F.copy(); Fo['band']=np.where(Fo.age<=3,'Y','O')
    races=[]
    for rid,g in Fo.groupby('rid',sort=True):
        d=g.date.iloc[0]; races.append(dict(rid=rid,date=d,sub=g['sub'].iloc[0],layer=g.layer.iloc[0],idx=g.index.values,Xf=g[FO].values.astype(float),fin=g.finish.values,band=g.band.values))
    isW=lambda d: d[5:7] in ('12','01','02')
    months=sorted({r['date'][:7] for r in races}); score=np.full(len(F),np.nan); info=[]
    for mo in months:
        start=mo+'-01'; s=isW(start)
        trr=[r for r in races if r['date']<start and r['sub']=='pure_O']
        ev=[r for r in races if r['date'][:7]==mo and r['layer'] in ('≥4歳平場','重賞')]
        if not ev: continue
        if len(trr)<30: info.append((mo,'fallback')); continue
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
        for r in ev: score[r['idx']]=((r['Xf']-mu)/sd)@beta
        info.append((mo,len(X)))
    np.savez(f'{OUT}/C_o_score.npz',score=score); json.dump(info,open(f'{OUT}/C_o_info.json','w'))
    print('O done',round(time.time()-t,1),'s',flush=True)
# ---------- 合成 ----------
yr=np.load(f'{OUT}/C_y_raw.npz',allow_pickle=True); os_=np.load(f'{OUT}/C_o_score.npz')
S=pd.DataFrame(dict(rid=F.rid,date=F.date,layer=F.layer,umaban=F.umaban,name=F.name,finish=F.finish,mem=F.mem,lowj=F.lowj,raw_y=yr['raw'],used_y=yr['used'],score_o=os_['score']))
score=np.full(len(F),np.nan)
m=(F.layer=='≤3歳').values
s0=np.maximum(S.raw_y.values,0.001)-np.where(F.mem.values,0.0,0.05*np.minimum(F.horse_win_streak.fillna(0).values,3.0))
S['s0']=np.where(m,s0,S.score_o.values)
sd=S.groupby('rid').s0.transform(lambda v: float(np.std(v)))
S['score']=np.where(m, S.s0-np.where(S.lowj&~S.mem,0.05*sd,0.0), S.s0)
S.loc[np.isnan(S.raw_y.values)&m,'score']=np.nan
S.to_pickle(f'{OUT}/C_horse_scores.pkl'); print('scored rows',int(np.isfinite(S.score).sum()),'/',len(S))
`;
    await writeFile({ path: O + "/stageC_scores.py", contents: c });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 nohup python3 stageC_scores.py > stageC.log 2>&1 & sleep 600; tail -5 ${O}/stageC.log`, block_until_ms: 700000 });
    console.log(r.stdout.slice(-3000));
})().catch(e => { console.error("CELLERR", e && e.message); });
