#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4c 用: C_horse_scores_v5mb の ≤3歳 行だけ、s5 V3（重馬場の切替=既存の前日予測ログ S2、2024年1月20日から。それ以前は LAG）の raw で作り直して C_horse_scores_v5c.pkl に保存（既存は上書きしない）"""
import os,numpy as np,pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); p=f'{OUT}/C_horse_scores_v5c.pkl'
if os.path.exists(p): raise SystemExit('C_horse_scores_v5c.pkl は既にある（上書きしない）')
F=pd.read_pickle(f'{OUT}/B_feat_v5mb.pkl'); C=pd.read_pickle(f'{OUT}/C_horse_scores_v5mb.pkl')
hs=np.minimum(F.horse_win_streak.fillna(0).values,3.0); mem=C.mem.values.astype(bool); lowj=C.lowj.values.astype(bool)
y=(C.layer.values=='≤3歳')
def rebuild(raw):
    s0=np.maximum(raw,0.001)-np.where(mem,0.0,0.05*hs); sc=s0.copy()
    for rid,ix in C[y].groupby('rid').indices.items():
        ii=np.where(y)[0][ix]; s=s0[ii]
        if np.isfinite(s).all(): sc[ii]=s-np.where(lowj[ii]&~mem[ii],0.05*float(np.std(s)),0.0)
    return s0,sc
b=np.load(f'{OUT}/C_y_raw_v5mb.npz',allow_pickle=True); s0,sc=rebuild(b['raw'])
k=y&np.isfinite(C.score.values)
print('再現チェック(v5mb raw→score) 最大差',np.nanmax(np.abs(sc[k]-C.score.values[k])),'行',k.sum())
v=np.load(f'{OUT}/s5_cache/V3.npz',allow_pickle=True); s0n,scn=rebuild(v['raw'])
N=C.copy(); N.loc[y,'raw_y']=v['raw'][y]; N.loc[y,'used_y']=v['used'][y]; N.loc[y,'s0']=s0n[y]; N.loc[y,'score']=scn[y]
d=C.date.astype(str).values; ch=y&(np.abs(np.nan_to_num(N.score.values)-np.nan_to_num(C.score.values))>1e-12)
print('変更行',ch.sum(),'最初の日付',d[ch].min() if ch.any() else None,'2023年以前の変更行',(ch&(d<'2024-01-01')).sum())
N.to_pickle(p); print('saved',p)
