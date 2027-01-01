#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""影(a) H2M＋専用特徴量の減点のみ（H2M+ALL_minus）の 2027年用係数を、検証と同じ規則で固定する。
- 専用特徴量: Plackett-Luce（L2=100）、拡大型＝2023年〜2026年末、移動窓＝2026年（データは2026年12月21日まで）。
- H2M: build_h2_minus_deltas.py と同じリッジ（lam=1.0）、拡大型＝2023前半〜2026後半、移動窓＝2026前半＋後半。scale=0.5、減点のみ。
- 再現確認: 2026年の係数が fitted_weights.csv と一致するか、2026後半の H2M delta が h2_deltas_by_window と一致するか。
入力は読み取りのみ。出力 frozen_2027.json（既存なら停止）。"""
import os, sys, json, hashlib
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__))
OUTJ=HERE+'/frozen_2027.json'
if os.path.exists(OUTJ): raise SystemExit('exists '+OUTJ)
sys.path.insert(0,'/home/workdir/banma-hyo/validations/age4flat_specific_features_20270101')
import lib_a4 as L
V=L.V
ALL=list(range(len(L.FEATS)))
def tidx(scheme, Y):
    if scheme=='expanding': return [k for k in range(L.NR) if L.A4[k] and L.dates[k]<f'{Y}-01-01']
    return [k for k in range(L.NR) if L.A4[k] and L.year[k]==str(Y-1)]
FW=pd.read_csv(L.OUT+'/eval_run_1/fitted_weights.csv',encoding='utf-8-sig')
FW=FW[FW.cols=='+'.join(L.FEATS)]
chk={}
for sc in ['expanding','rolling_1y']:
    th=L.pl_fit(L.pl_data(tidx(sc,2026),ALL),100)
    ref=FW[(FW.scheme==sc)&(FW.eval_year==2026)].iloc[0]
    refv=np.array([ref['a']]+[ref[f] for f in L.FEATS]); chk[f'pl_{sc}_2026_maxabs']=float(np.abs(th-refv).max())
PL={}
for sc in ['expanding','rolling_1y']:
    idx=tidx(sc,2027); th=L.pl_fit(L.pl_data(idx,ALL),100)
    PL[sc]=dict(a=float(th[0]),w={f:float(v) for f,v in zip(L.FEATS,th[1:])},train_races=len(idx),train_last=str(max(L.dates[k] for k in idx)))
# ---- H2M ----
races=L.races
R=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv').set_index('rid')
F=pd.read_pickle(V+'/history2019_ability_test_20270101/features_history_ability.pkl')
fk={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
rows=np.array([(k,j,fk[(rc['rid'],int(u))]) for k,rc in enumerate(races) for j,u in enumerate(rc['u'])])
FR=F.iloc[rows[:,2]].reset_index(drop=True); FR['k']=rows[:,0]; FR['j']=rows[:,1]
FR['layer_race']=[races[k]['layer'] for k in rows[:,0]]
FR['half']=[str(R.loc[races[k]['rid'],'half']) for k in rows[:,0]]
FR['zb']=[L.ZB[k][j] for k,j in zip(rows[:,0],rows[:,1])]
FR['placed']=(FR.finish<=3).astype(float); FR.loc[FR.finish.isna(),'placed']=0.0
def rz(col):
    s=FR[col].astype(float); g=s.groupby(FR.rid); mu=g.transform('mean'); sd=g.transform('std'); zz=(s-mu)/sd
    return zz.where(sd>1e-12,0.0)
cols=['h19_starts','h19_top3_rate','h19_best_time']
Z={c:rz(c).to_numpy(float) for c in cols}; M={c:np.isnan(Z[c]).astype(float) for c in cols}
X=[];names=[]
for c in cols:
    X.append(np.nan_to_num(Z[c])); names.append(c)
    if M[c].sum()>0: X.append(M[c]); names.append(c+'_miss')
X=np.column_stack(X)
def fit_ridge(X,y,lam):
    mu=X.mean(0); sd=X.std(0)+1e-9; Xs=(X-mu)/sd
    Xa=np.column_stack([np.ones(len(Xs)),Xs]); A=Xa.T@Xa; A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam
    b=np.linalg.solve(A, Xa.T@(y-y.mean())); return mu,sd,b
def pred(m,X):
    mu,sd,b=m; return b[0]+((X-mu)/sd)@b[1:]
LAYERS=['≤3歳','≥4歳平場','重賞']
la=FR.layer_race.to_numpy(); ha=FR.half.to_numpy(); pl=FR.placed.to_numpy(); zb=np.array(FR.zb,float)
def fitc(train, lam=1.0):
    d=np.zeros(len(FR)); models={}
    for Lr in LAYERS:
        tr=(la==Lr)&np.isin(ha,train)
        if Lr=='重賞' and tr.sum()<300: tr=np.isin(la,['≥4歳平場','重賞'])&np.isin(ha,train)
        Xl=np.column_stack([zb,X]); m=fit_ridge(Xl[tr],pl[tr],lam); tg=la==Lr
        d[tg]=pred(m,Xl[tg])-pred(m,np.column_stack([zb[tg],np.zeros((tg.sum(),X.shape[1]))])); models[Lr]=m
    trm=np.isin(ha,train); return d, models, float(np.std(d[trm])+1e-12)
HALVES=['2023前半','2023後半','2024前半','2024後半','2025前半','2025後半','2026前半','2026後半']
# 再現確認: 2026後半
H2=pd.read_csv(L.PREV+'/h2_deltas_by_window.csv.gz')
for sc,tr in [('expanding',HALVES[:7]),('rolling_1y',HALVES[5:7])]:
    d,_,sd=fitc(tr); ref=H2[(H2.scheme==sc)&(H2.test_half=='2026後半')&(H2.lam==1.0)]
    mp={(r,int(u)):v for r,u,v in zip(FR.rid,FR.umaban,d/sd)}
    chk[f'h2_{sc}_2026H2_maxabs']=float(max(abs(mp[(r,int(u))]-v) for r,u,v in zip(ref.rid,ref.umaban,ref.delta_unit)))
H2M={}
for sc,tr in [('expanding',HALVES),('rolling_1y',HALVES[6:8])]:
    d,models,sd=fitc(tr); mu,sdv,b=models['≥4歳平場']
    H2M[sc]=dict(train='+'.join(tr),mu=mu.tolist(),sd=sdv.tolist(),b=b.tolist(),norm_sd=sd)
# 馬ごとの h19（2019〜2021年の走歴、固定値）
hk=F.sort_values('date').groupby('horse')[cols].last()
hk.reset_index().to_csv(HERE+'/h19_by_horse.csv',index=False)
out=dict(created_jst=pd.Timestamp.now(tz='Asia/Tokyo').strftime('%Y-%m-%d %H:%M JST'),variant='H2M+ALL_minus',
    feats=L.FEATS,pl=PL,h2m=dict(scale=L.H2P['scale'],lam=L.H2P['lam'],x_names=['zb']+names,models=H2M),checks=chk,
    note='2027年の評価年に当たる係数。検証と同じ規則（拡大型＝前年末まで、移動窓＝前年1年）。データは2026年12月21日まで。')
json.dump(out,open(OUTJ,'x'),ensure_ascii=False,indent=1)
print(json.dumps(chk)); print({s:(PL[s]['a'],PL[s]['train_races']) for s in PL}); print(names)
