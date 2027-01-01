#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""テーマ3-B 補完: 全層で、B類型（前走1〜5着なのにBOX外→3着内）の発走前特徴量を同一レースのBOX3頭平均と比較。
併せて ≤3歳 modeled の寄与分解で B(3着内) と B(馬券外) の差も出す。"""
import numpy as np, pandas as pd
from scipy import stats
OUT='/home/workdir/banma-hyo/validations/miss_deep_dive_20261228'
H=pd.read_pickle(f'{OUT}/_horses.pkl')
F={'prev_finish':'前走着順','career_mean_fin':'通算平均着順','p25_mean_fin':'2〜5走前平均着順','past_form':'past_form',
   'h_top3_sh':'馬の通算3着内率','career_starts':'過去出走数','age':'年齢','sled':'斤量','sled_diff':'斤量変化（前走比）',
   'j_top3_sh':'騎手3着内率','opp_diff':'相手強化度（今回−前走）','days_since':'前走間隔','prev_bw':'前走公式馬体重',
   'moist_absdiff':'馬場水分変化（前走比）','jockey_upgrade':'騎手強化度','career_win':'通算勝利数'}
H['debut']=H.has_prev!=1
box=H[H.in_box].groupby('rid')[list(F)].mean()
out=H[~H.in_box].copy()
out['type']=np.where(out.prev_bad==1,'A', np.where(out.debut | (out.career_starts<=3) | (out.days_since>=60),'C','B'))
for f in F: out['g_'+f]=out[f]-out.rid.map(box[f])
rows=[]
for lay in ['3層合計','≤3歳','≥4歳平場','重賞']:
  for grp, sel in [('B 3着内', (out.type=='B')&(out.placed==1)), ('B 馬券外', (out.type=='B')&(out.placed==0)), ('A 3着内', (out.type=='A')&(out.placed==1))]:
    for split, sm in [('train', out.year<=2025), ('test2026', out.year==2026)]:
        d=out[sel & sm & ((out.layer==lay) if lay!='3層合計' else True)]
        for f,lab in F.items():
            x=d['g_'+f].dropna()
            if len(x)<5: continue
            t,p=stats.ttest_1samp(x,0)
            rows.append(dict(layer=lay, group=grp, split=split, feature=f, label=lab, n=len(x), mean_horse=d[f].mean(), mean_gap_vs_box=x.mean(), share_worse_direction=np.nan, p=p))
S=pd.DataFrame(rows)
S.to_csv(f'{OUT}/t3b_feature_gap_vs_box.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width',250); pd.set_option('display.max_rows',200)
for lay in ['3層合計','≤3歳','≥4歳平場']:
    d=S[(S.layer==lay)&(S.group=='B 3着内')].pivot(index='label', columns='split', values=['mean_gap_vs_box','p'])
    print('=====',lay); print(d.round(4).to_string())
# B placed vs B unplaced: feature gaps
print('===== B3着内 vs B馬券外 (3層合計) 特徴量そのもの')
for split, sm in [('train', out.year<=2025), ('test2026', out.year==2026)]:
    a=out[(out.type=='B')&(out.placed==1)&sm]; b=out[(out.type=='B')&(out.placed==0)&sm]
    for f in F:
        xa=a[f].dropna(); xb=b[f].dropna()
        u,p=stats.mannwhitneyu(xa,xb)
        print(split, f, round(xa.mean(),3), round(xb.mean(),3), round(u/(len(xa)*len(xb)),3), f'{p:.3g}')
