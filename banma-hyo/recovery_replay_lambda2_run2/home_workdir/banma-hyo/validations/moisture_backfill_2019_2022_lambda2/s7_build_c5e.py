#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4e 用: C_horse_scores_v5d.pkl（v4d）の ≤3歳以外の行の score_o / s0 / score を s7_cache/O_a22.npz（2023年以降は履歴2022年1月2日起点の O層 PL）に差し替えて
C_horse_scores_v5e.pkl に保存（既存は上書きしない）。≤3歳の行は v4d のまま。"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); p=f'{OUT}/C_horse_scores_v5e.pkl'
if os.path.exists(p): raise SystemExit('C_horse_scores_v5e.pkl は既にある')
C=pd.read_pickle(f'{OUT}/C_horse_scores_v5d.pkl'); so=np.load(f'{OUT}/s7_cache/O_a22.npz')['score']; old=np.load(f'{OUT}/C_o_score_v5mb.npz')['score']
assert np.allclose(np.nan_to_num(C.score_o.values,nan=-9),np.nan_to_num(old,nan=-9))
m=(C.layer.values!='≤3歳')
N=C.copy(); N['score_o']=so; N.loc[m,'s0']=so[m]; N.loc[m,'score']=so[m]
ch=m&(np.abs(np.nan_to_num(N.score.values,nan=-9)-np.nan_to_num(C.score.values,nan=-9))>1e-12)
d=C.date.astype(str).values
print('変更行',int(ch.sum()),'最初',d[ch].min(),'2023年より前の変更',int((ch&(d<'2023-01-01')).sum()))
N.to_pickle(p); print('saved',p)
