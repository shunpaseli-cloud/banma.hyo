#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""H2（2019〜2021年走歴）補正の再計算。history2019_ability_test_20270101/run_models.py と同じ手順で、
固定 lam ごとの補正 delta（レース内z単位）を馬単位で保存する。2023年後半の選択用に 2023前半学習の補正も作る。
入力は読み取り専用。出力はこのフォルダのみ（既存なら停止）。"""
import sys, os, time
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
SRC=V+'/history2019_ability_test_20270101/'
OUT=V+'/age4plus_flat_fix_20270101/'
DST=OUT+'h2_deltas_by_window.csv.gz'
if os.path.exists(DST): raise SystemExit('exists '+DST)
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import baseline_check as BC
T0=time.time()
def log(*a): print(f'[{time.time()-T0:6.1f}s]', *a, flush=True)
races=BC.load_races()
BH=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
R=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv').set_index('rid')
F=pd.read_pickle(SRC+'features_history_ability.pkl')
fk={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
NR=len(races)
base_scores=[np.array([key[(rc['rid'],int(u))] for u in rc['u']], float) for rc in races]
def zrace(s):
    sd=s.std(); return (s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
ZB=[zrace(s) for s in base_scores]
rows=[]
for k,rc in enumerate(races):
    for j,u in enumerate(rc['u']): rows.append((k,j,fk[(rc['rid'],int(u))]))
rows=np.array(rows)
FR=F.iloc[rows[:,2]].reset_index(drop=True)
FR['k']=rows[:,0]; FR['j']=rows[:,1]
FR['layer_race']=[races[k]['layer'] for k in rows[:,0]]
FR['half']=[str(R.loc[races[k]['rid'],'half']) for k in rows[:,0]]
FR['zb']=[ZB[k][j] for k,j in zip(rows[:,0],rows[:,1])]
FR['placed']=(FR.finish<=3).astype(float); FR.loc[FR.finish.isna(),'placed']=0.0
def rz(col):
    s=FR[col].astype(float); g=s.groupby(FR.rid)
    mu=g.transform('mean'); sd=g.transform('std'); zz=(s-mu)/sd
    return zz.where(sd>1e-12, 0.0)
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
layer_arr=FR.layer_race.to_numpy(); half_arr=FR.half.to_numpy(); placed=FR.placed.to_numpy(); zb=np.array(FR.zb,float)
def fit_corrections(train_halves, lam):
    deltas=np.zeros(len(FR))
    for L in LAYERS:
        tr=(layer_arr==L)&np.isin(half_arr, train_halves)
        if L=='重賞' and tr.sum()<300: tr=np.isin(layer_arr,['≥4歳平場','重賞'])&np.isin(half_arr, train_halves)
        Xl=np.column_stack([zb, X]); m=fit_ridge(Xl[tr], placed[tr], lam); tgt=layer_arr==L
        full=pred(m, Xl[tgt]); only=pred(m, np.column_stack([zb[tgt], np.zeros((tgt.sum(), X.shape[1]))]))
        deltas[tgt]=full-only
    return deltas
HALVES=['2023前半','2023後半','2024前半','2024後半','2025前半','2025後半','2026前半','2026後半']
TEST=HALVES[2:]
W={}
for th in TEST:
    W[('expanding',th)]=HALVES[:HALVES.index(th)]
    W[('rolling_1y',th)]=HALVES[HALVES.index(th)-2:HALVES.index(th)]
W[('select2023','2023後半')]=['2023前半']
out=[]
for (scheme,th),train in W.items():
    for lam in [1.0,10.0,100.0]:
        d=fit_corrections(train, lam)
        trm=np.isin(half_arr, train); sd=np.std(d[trm])+1e-12
        tgt = half_arr==th
        idx=np.where(tgt)[0]
        out.append(pd.DataFrame(dict(scheme=scheme,test_half=th,train='+'.join(train),lam=lam,
            rid=FR.rid.values[idx],umaban=FR.umaban.values[idx].astype(int),layer=layer_arr[idx],delta_unit=(d/sd)[idx])))
    log(scheme,th,'done')
D=pd.concat(out,ignore_index=True)
D.to_csv(DST,index=False)
log('saved',DST,D.shape)
