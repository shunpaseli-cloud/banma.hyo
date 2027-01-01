# -*- coding: utf-8 -*-
"""共通ローダ（読み取り専用）。血統特徴量は pedigree_20270101_lambda2/_pedigree_features_v2.pkl（b_ 由来、その日より前の結果だけで縮小推定）。"""
import json, numpy as np, pandas as pd
V='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations'; OUT=f'{V}/young_sire_4th_20270101_lambda2'
def load():
    B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig'); assert (RD.rid.values==B.rid.values).all()
    B['band_pre']=RD.band_prerace.values
    B['pays']=RD.pays.map(lambda s:[(frozenset(int(x) for x in c),float(y)) for c,y in json.loads(s)])
    B['top3set']=RD.top3set.map(lambda s:frozenset(json.loads(s)))
    B['boxset']=B.box.map(lambda s:frozenset(int(x) for x in s.split('-')))
    T=pd.read_pickle(f'{V}/pedigree_20270101_lambda2/_pedigree_features_v2.pkl')[['rid','umaban','score','horse','own_n','sire_n','sire_win','pre_sire']]
    T['umaban']=T.umaban.astype(int)
    box=dict(zip(B.rid,B.boxset))
    T['in_box']=[u in box[r] for r,u in zip(T.rid,T.umaban)]
    T=T.sort_values(['rid','score','umaban'],ascending=[True,False,True])
    T['out_rank']=np.where(T.in_box,0,T.groupby('rid').in_box.transform(lambda s:(~s).cumsum()))  # BOX外での順位（1=モデル4位）
    base=np.c_[B.hit.values,B.pay.values.astype(float),np.full(len(B),600.0),B.zero.values]
    return B,T,base
def pick(T,maxn,scope,thr,minn):
    """条件を満たす候補のうち父の勝率が最大の馬（同点はスコア上位）。rid->umaban"""
    c=T[(~T.in_box)&(T.own_n<=maxn)&(T.sire_win>=thr)&(T.sire_n>=minn)]
    if scope=='4-7': c=c[c.out_rank<=4]
    c=c.sort_values(['rid','sire_win','score'],ascending=[True,False,False]).drop_duplicates('rid')
    return dict(zip(c.rid,c.umaban.astype(int)))
def box_outcome(B,i,extra):
    b=B.boxset.values[i]|set(extra); k=len(b)
    pay=sum(y for c,y in B.pays.values[i] if c<=b); pts={3:6,4:24,5:60}[k]
    return int(pay>0),pay,pts*100.0,int(len(b&B.top3set.values[i])==0)
def apply(B,base,add):
    """add: rid -> list of extra umaban"""
    M=base.copy(); idx={r:i for i,r in enumerate(B.rid)}
    for r,ex in add.items():
        if ex: M[idx[r]]=box_outcome(B,idx[r],ex)
    return M
def metr(M,m):
    x=M[m]; st=x[:,2].sum(); pay=x[:,1].sum(); n=int(m.sum()); o=np.argsort(-x[:,1])[:3]
    return dict(races=n,hits=int(x[:,0].sum()),hit_rate=round(x[:,0].sum()/n*100,2) if n else None,stake=int(st),payout=int(pay),
        roi=round(pay/st*100,2) if st else None,zero=int(x[:,3].sum()),roi_ex_top3=round((pay-x[o,1].sum())/(st-x[o,2].sum())*100,2) if st>x[o,2].sum() else None)
