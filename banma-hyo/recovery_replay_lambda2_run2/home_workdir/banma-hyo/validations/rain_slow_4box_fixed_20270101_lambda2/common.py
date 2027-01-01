# -*- coding: utf-8 -*-
"""共通ローダ（読み取り専用）。前回 risk_flag_0hit_20270101_lambda2 の _signals.npz と基準出力を再利用。"""
import json, numpy as np, pandas as pd
V='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations'
OUT=f'{V}/rain_slow_4box_fixed_20270101_lambda2'
def load():
    B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
    assert (RD.rid.values==B.rid.values).all()
    B['band_pre']=RD.band_prerace.values; B['prerace_moist']=RD.prerace_moist.values; B['prerace_src']=RD.prerace_src.values
    B['pays']=RD.pays.map(lambda s:[(frozenset(int(x) for x in c),float(y)) for c,y in json.loads(s)])
    B['top3set']=RD.top3set.map(lambda s:frozenset(json.loads(s)))
    B['boxset']=B.box.map(lambda s:frozenset(int(x) for x in s.split('-')))
    S=np.load(f'{V}/risk_flag_0hit_20270101_lambda2/_signals.npz')
    sig={k:S[k] for k in S.files if '|' in k}
    B['add4']=S['add4']
    b4=[]
    for i in range(len(B)):
        a=int(B.add4.values[i]); box4=B.boxset.values[i]|{a}
        pay=sum(y for c,y in B.pays.values[i] if c<=box4)
        z=int(len(box4&B.top3set.values[i])==0)
        b4.append((int(pay>0),pay,2400.0,z))
    B4=np.array(b4,float)
    base=np.c_[B.hit.values,B.pay.values.astype(float),np.full(len(B),600.0),B.zero.values]
    return B,sig,base,B4
def metr(M,m):
    x=M[m]; st=x[:,2].sum(); pay=x[:,1].sum(); n=int(m.sum())
    o=np.argsort(-x[:,1])[:3]
    return dict(races=n,hits=int(x[:,0].sum()),hit_rate=round(x[:,0].sum()/n*100,2) if n else None,stake=int(st),payout=int(pay),
                roi=round(pay/st*100,2) if st else None,zero=int(x[:,3].sum()),
                roi_ex_top3=round((pay-x[o,1].sum())/(st-x[o,2].sum())*100,2) if st else None)
def band_mask(B,boundary):
    m=B.prerace_moist.values.astype(float)
    if boundary=='雨1.8-2.9': return (m>=1.8)&(m<3.0)
    if boundary=='雨+重≥1.8': return m>=1.8
    raise ValueError(boundary)
