#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階6(a) 差し替え診断の評価: s6_cache/*.npz を s5_eval と同じ方法で既存BOXと比べる。出力 s6_swap_eval.csv"""
import os, sys, glob, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,OUT); import s5_eval as SE
T=set(pd.read_csv(f'{OUT}/s6_151_sources.csv').rid)
order=['B0','c_jockey_count','c_body_weight','c_moist_x_body','c_body_x_sled','c_horse_starts','c_horse_prev_fin_mean','c_same_jockey_n','c_same_jockey_fin_mean','c_same_moist_bucket_n','c_same_moist_bucket_fin_mean','c_last5_fin_std','c_last5_fin_mean','c_horse_win_rate_10','c_est_moist','c_is_grade','c_top3_streak','g_body3','g_hist13','g_class3','g_jc_body_hist','g_all36']
out=[]
for nm in order:
    p=f'{OUT}/s6_cache/{nm}.npz'
    if not os.path.exists(p): continue
    z=np.load(p,allow_pickle=True); a,yr,kd,X=SE.evaluate(z['raw'],z['used'],nm)
    m=~X.rid.isin(T); a['excl151_same']=int(X.same[m].sum()); a['excl151_rate']=round(X.same[m].mean()*100,1)
    for d in yr: a['y'+d['year']]=d['rate']
    for d in kd: a['k_'+d['existing_submodel'][:2]]=d['rate']
    out.append(a)
R=pd.DataFrame(out); R['delta_vs_B0']=R.box_same-R.box_same.iloc[0]
R.to_csv(f'{OUT}/s6_swap_eval.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250); print(R.drop(columns=['races']).to_string(index=False))
