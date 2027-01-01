#!/usr/bin/env python3
"""H2 減点のみ 固定ルール評価の共通部品。入力は読み取り専用、出力はこのフォルダのみ。
定義は history2019_ability_test_20270101/run_models.py を踏襲。"""
import sys, hashlib
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
OUT=V+'/h2_penalty_frozen_20270101_grokbot/'
SRC=V+'/history2019_ability_test_20270101/'
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import baseline_check as BC
INPUTS={
 'replay': BC.REPLAY, 'rides': BC.RIDES,
 'baseline_scores': f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv',
 'race_dataset': f'{V}/missed_horse_profile_20270101/race_dataset.csv',
 'features': SRC+'features_history_ability.pkl',
 'baseline_check_py': f'{V}/feature29_importance_20261227/baseline_check.py',
}
H2=['h19_starts','h19_top3_rate','h19_best_time']
LAYERS=['≤3歳','≥4歳平場','重賞']
TRAIN_HALVES=['2023前半','2023後半']
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda: f.read(1<<20), b''): h.update(b)
    return h.hexdigest()

def load():
    races=BC.load_races()
    BH=pd.read_csv(INPUTS['baseline_scores'])
    key={(r,int(u)):s for r,u,s in zip(BH.rid,BH.umaban,BH.score)}
    R=pd.read_csv(INPUTS['race_dataset']).set_index('rid')
    F=pd.read_pickle(INPUTS['features'])
    fk={(r,int(u)):i for i,(r,u) in enumerate(zip(F.rid,F.umaban))}
    base=[np.array([key[(rc['rid'],int(u))] for u in rc['u']],float) for rc in races]
    def zr(s):
        sd=s.std(); return (s-s.mean())/sd if sd>1e-12 else np.zeros_like(s)
    ZB=[zr(s) for s in base]
    rows=np.array([(k,j,fk[(rc['rid'],int(u))]) for k,rc in enumerate(races) for j,u in enumerate(rc['u'])])
    FR=F.iloc[rows[:,2]].reset_index(drop=True)
    FR['k']=rows[:,0]; FR['j']=rows[:,1]
    FR['layer_race']=[races[k]['layer'] for k in rows[:,0]]
    FR['half']=[str(R.loc[races[k]['rid'],'half']) for k in rows[:,0]]
    FR['date']=[races[k]['date'] for k in rows[:,0]]
    FR['zb']=[ZB[k][j] for k,j in rows[:,:2]]
    FR['placed']=(FR.finish<=3).astype(float); FR.loc[FR.finish.isna(),'placed']=0.0
    return races,R,F,FR,base,ZB

def race_z(FR,col):
    s=FR[col].astype(float); g=s.groupby(FR.rid)
    mu=g.transform('mean'); sd=g.transform('std')
    return ((s-mu)/sd).where(sd>1e-12,0.0).to_numpy(float)

def design(FR):
    X=[];names=[]
    for c in H2:
        z=race_z(FR,c); m=np.isnan(z).astype(float)
        X.append(np.nan_to_num(z)); names.append(c)
        if m.sum()>0: X.append(m); names.append(c+'_miss')
    return np.column_stack(X),names

def fit_ridge(X,y,lam):
    mu=X.mean(0); sd=X.std(0)+1e-9; Xs=(X-mu)/sd
    Xa=np.column_stack([np.ones(len(Xs)),Xs]); A=Xa.T@Xa
    A[np.arange(1,A.shape[0]),np.arange(1,A.shape[0])]+=lam
    b=np.linalg.solve(A,Xa.T@(y-y.mean())); return mu,sd,b
def pred(m,X):
    mu,sd,b=m; return b[0]+((X-mu)/sd)@b[1:]

def fit_models(FR,X,lam,train_mask):
    layer=FR.layer_race.to_numpy(); zb=FR.zb.to_numpy(float); y=FR.placed.to_numpy()
    Xl=np.column_stack([zb,X]); models={}
    for L in LAYERS:
        tr=(layer==L)&train_mask; merged=False
        if L=='重賞' and tr.sum()<300:
            tr=np.isin(layer,['≥4歳平場','重賞'])&train_mask; merged=True
        models[L]=dict(model=fit_ridge(Xl[tr],y[tr],lam),n_train=int(tr.sum()),merged_with_4up=merged)
    return models

def raw_delta(FR,X,models):
    layer=FR.layer_race.to_numpy(); zb=FR.zb.to_numpy(float)
    Xl=np.column_stack([zb,X]); d=np.zeros(len(FR))
    for L in LAYERS:
        t=layer==L; m=models[L]['model']
        d[t]=pred(m,Xl[t])-pred(m,np.column_stack([zb[t],np.zeros((t.sum(),X.shape[1]))]))
    return d

def assemble(ZB,FR,delta):
    out=[z.copy() for z in ZB]
    for k,j,v in zip(FR.k.to_numpy(),FR.j.to_numpy(),delta): out[k][j]+=v
    return out

def evaluate(races,scores):
    n=len(races); hit=np.zeros(n,int); pay=np.zeros(n); zero=np.zeros(n,int); zero2=np.zeros(n,int); box=['']*n
    for k,rc in enumerate(races):
        bidx=BC.box_idx(rc,scores[k]); b,h,p,cat=BC.outcome(rc,bidx)
        hit[k]=h; pay[k]=p; zero[k]=int(cat=='0頭絡み')
        fin=rc['finish'][list(bidx)]
        zero2[k]=int(not np.any(fin<=3))   # 着順から数え直し（同着込み）
        box[k]='-'.join(map(str,sorted(b)))
    return hit,pay,zero,zero2,box
