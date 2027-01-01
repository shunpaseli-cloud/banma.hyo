# -*- coding: utf-8 -*-
"""共通: 12月28日 engine.py（読むだけ）で、≤3歳レースだけ本番スコアに w×z を足してBOXを作り直す。"""
import sys, json, itertools, numpy as np, pandas as pd
sys.path.insert(0,'/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations/adjusted_time_salvage_20261228')
from engine import Data, agg, composite
V='/workspace/banma-hyo/recovery_replay_lambda2_run2/home_workdir/banma-hyo/validations'; OUT=f'{V}/age3_prior_bonus_frozen_20270101_lambda2'
BASE=['dnf','breeder','owner','jockey']
SETS=[c for k in (1,2,3) for c in itertools.combinations(BASE,k)]   # 単独4 + 2個6 + 3個4 = 14
WGRID=[0.05,0.1,0.15,0.2,0.3]                                        # 加点の向きは固定（正のみ）
CANDS=[(s,w) for s in SETS for w in WGRID]                          # 70候補
def load():
    D=Data(); T=pd.read_pickle(f'{OUT}/_features.pkl')
    T0=pd.read_pickle(f'{V}/adjusted_time_salvage_20261228/_time_features.pkl')
    assert (T.rid.values==T0.rid.values).all() and (T.umaban.values==T0.umaban.values).all()
    Z={}
    for s in SETS:
        v=T[['z_'+b for b in s]].mean(axis=1); gr=v.groupby(T.rid); sd=gr.transform('std')
        Z['+'.join(s)]=np.where(sd>1e-12,(v-gr.transform('mean'))/sd.where(sd>1e-12,1),0.0)
    D.Z=Z
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig'); assert (RD.rid.values==D.meta.rid.values).all()
    D.meta['band_pre']=RD.band_prerace.values
    return D
def delta(key,w):
    def fn(r,DD):
        if r['rc']['layer']!='≤3歳': return None
        return w*DD.Z[key][r['idx']]
    return fn
def m3(E,m):
    x=agg(E,m); p=E.pay.values[m]; n=int(m.sum()); top=np.sort(p)[::-1][:3]
    x['roi_ex_top3']=round((p.sum()-top.sum())/((n-3)*600)*100,2) if n>3 else None; return x
