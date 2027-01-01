#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階6(a) 診断: ずれている列だけ既存値（horse_arrays.npz、2022年1月2日〜の行）に差し替えて ≤3歳 を学習し直し、一致率の戻りを見る。
既存値の写しは診断用だけ（v4d には使わない）。学習のしかたは s5_y_variants.py の run_y をそのまま使う（ファイルを読んで定義部分だけ実行）。
基点 B0 = 重馬場の切替 S2 ＋ 学習開始2022年1月2日（既存値がある期間にそろえるため）。出力: s6_cache/<名前>.npz"""
import os, sys, time, numpy as np
OUT=os.path.dirname(os.path.abspath(__file__))
src=open(f'{OUT}/s5_y_variants.py',encoding='utf-8').read().split('VARIANTS={')[0]
sys.argv=[sys.argv[0]]+[]; G={'__file__':f'{OUT}/s5_y_variants.py','__name__':'s5lib'}; exec(compile(src,'s5_y_variants.py','exec'),G)
C=f'{OUT}/s6_cache'; os.makedirs(C,exist_ok=True)
Z=np.load(f'{OUT}/s6_aligned.npz'); XE=Z['XE']; j=Z['j']; jj=j[j>=0]
COLS=G['F29']+G['EX7']; X0orig=G['X0'].copy()
def swapped(cols):
    X=X0orig.copy()
    for c in cols: k=COLS.index(c); X[jj,k]=XE[:,k]
    return X
BODY=['body_weight','moist_x_body','body_x_sled']
HIST=['horse_starts','horse_prev_fin_mean','last5_fin_std','last5_fin_mean','same_jockey_n','same_jockey_fin_mean','same_moist_bucket_n','same_moist_bucket_fin_mean','horse_win_rate_10','jockey_win_rate_100','form_slope','sled_change_vs_last3mean','sled_change_prev']
CLS=['class_up','class_down','wet_x_class_up']
RUNS=[('B0',[])]+[('c_'+c,[c]) for c in ['jockey_count','body_weight','moist_x_body','body_x_sled','horse_starts','horse_prev_fin_mean','same_jockey_n','same_jockey_fin_mean','same_moist_bucket_n','same_moist_bucket_fin_mean','last5_fin_std','last5_fin_mean','horse_win_rate_10','est_moist','is_grade','top3_streak']]+\
     [('g_body3',BODY),('g_hist13',HIST),('g_class3',CLS),('g_jc_body_hist',['jockey_count']+BODY+HIST),('g_all36',COLS)]
only=sys.argv[1:]
for name,cols in RUNS:
    p=f'{C}/{name}.npz'
    if os.path.exists(p): continue
    t=time.time(); G['X0']=swapped(cols)
    raw,used=G['run_y']({'hgate':'S2','start':'2022-01-02'}); np.savez(p,raw=raw,used=used); print(name,'done',round(time.time()-t,1),flush=True)
