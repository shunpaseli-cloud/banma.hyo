#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階6(b) 診断の続き: 151R で本番のその場の特徴量の癖（騎手出走数=0、est_moist=発走前の切替水分）を私の特徴量に入れたら、保存BOXにどこまで近づくか。診断だけ。"""
import os, sys, json, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
src=open(f'{OUT}/s6_151.py',encoding='utf-8').read().split('# ---- 評価')[0]
G={'__file__':f'{OUT}/s6_151.py','__name__':'s6lib'}; exec(compile(src,'s6_151.py','exec'),G)
X36=G['X36'].copy(); tgt=G['tgt']; gate=G['gate']; ys=G['ys']; mo=G['mo']; rc=G['rc']; hc=G['hc']; rr=G['rr']; ap=G['ap']; P9=G['P9']; M=G['M']; RM=G['RM']
sys.path.insert(0,OUT); import s5_eval as SE
v3=np.load(f'{OUT}/s5_cache/V3.npz',allow_pickle=True); base=v3['raw']; used=v3['used']; T=G['T']; bm=G['bm']
C=G['F29'].index if 'F29' in G else None
COLS=G['G']['F29']+G['G']['EX7']
def run(X,nm):
    X29=X[:,:29]; r=np.full(len(X),np.nan)
    r[ys]=ap(P9['final']['finish'],X[ys]); r[rc]=ap(P9['rain_final']['finish'],X[rc]); r[hc]=ap(P9['heavy_int']['finish'],np.hstack([X[hc],X[hc]]))
    r[mo]=ap(M['final']['finish'],X29[mo]); r[rr]=ap(RM['final']['finish'],X29[rr])
    a,_,_,Xe=SE.evaluate(np.where(tgt,r,base),used,nm); Xe=Xe.set_index('rid'); s=Xe.loc[Xe.index.isin(T)]
    print(nm,'151R一致',int(s.same.sum()),'/',len(s),' y_signals',int(s[s.index.map(lambda q:bm.get(q)=='y_signals')].same.sum()),' model29',int(s[s.index.map(lambda q:bm.get(q)=='model29')].same.sum()),' ≤3歳全体',a['box_same_rate'],flush=True)
X=X36.copy(); k=COLS.index('jockey_count'); X[tgt,k]=0; run(X,'D2 騎手出走数=0')
em=COLS.index('est_moist'); X[tgt,em]=gate[tgt]; X[tgt,COLS.index('moist_x_body')]=gate[tgt]*X[tgt,COLS.index('body_weight')]; X[tgt,COLS.index('moist_x_sled')]=gate[tgt]*X[tgt,COLS.index('sled_weight')]
run(X,'D3 D2＋est_moist=発走前の切替水分')
