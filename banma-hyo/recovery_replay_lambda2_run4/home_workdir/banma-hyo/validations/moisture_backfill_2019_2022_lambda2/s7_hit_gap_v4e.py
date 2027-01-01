#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階7(1): 2024年1月1日〜2026年12月21日、v4e と既存 H_prev_all3 の的中差を層ごとに分解する。読むだけ。出力 s7_hit_gap_v4e.csv, s7_hit_gap_races_v4e.csv"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'
B=pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv').set_index('rid')
D=pd.read_csv(f'{OUT}/d4e/D3_race_level.csv',encoding='utf-8-sig').set_index('rid')
B=B[B.date>='2024-01-01']; D=D.loc[D.index.isin(B.index)]
print('races',len(B),len(D))
J=B[['layer','modeled','box','hit','pay','zero']].join(D[['layer','box','hit','pay','zero']],rsuffix='_d')
def grp(r):
    if r.layer=='≤3歳': return '≤3歳 151R（保存予測）' if not r.modeled else '≤3歳 151R以外'
    return r.layer
J['grp']=J.apply(grp,axis=1); J['diff_box']=J.box!=J.box_d
rows=[]
for g,s in list(J.groupby('grp'))+[('合計',J)]:
    n=len(s); rows.append(dict(grp=g,races=n,hits_base=int(s.hit.sum()),hits_v4d=int(s.hit_d.sum()),delta=int(s.hit_d.sum()-s.hit.sum()),
      gained=int(((s.hit_d==1)&(s.hit==0)).sum()),lost=int(((s.hit_d==0)&(s.hit==1)).sum()),
      roi_base=round(s.pay.sum()/n/6,2),roi_v4d=round(s.pay_d.sum()/n/6,2),roi_diff=round((s.pay_d.sum()-s.pay.sum())/n/6,2),
      pay_diff_yen=int(s.pay_d.sum()-s.pay.sum()),zero_base=int(s.zero.sum()),zero_v4d=int(s.zero_d.sum()),box_differ=int(s.diff_box.sum()),
      layer_label_mismatch=int((s.layer!=s.layer_d).sum())))
R=pd.DataFrame(rows); R.to_csv(f'{OUT}/s7_hit_gap_v4e.csv',index=False,encoding='utf-8-sig')
J[J.diff_box].to_csv(f'{OUT}/s7_hit_gap_races_v4e.csv',encoding='utf-8-sig')
pd.set_option('display.width',250); print(R.to_string(index=False))
print(pd.crosstab(J.layer,J.layer_d))
# 年別
J['year']=J.index.str[:4]
print(J.groupby(['grp','year']).apply(lambda s: pd.Series(dict(d=int(s.hit_d.sum()-s.hit.sum()),box_differ=int(s.diff_box.sum())))).unstack().to_string())
