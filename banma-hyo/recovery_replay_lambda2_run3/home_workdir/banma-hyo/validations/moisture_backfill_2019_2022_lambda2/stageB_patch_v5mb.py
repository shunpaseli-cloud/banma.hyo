#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""【水分差し替え版・入力を B_feat_v4mb に】baseline_backfill_2019_2022_lambda2 の同名スクリプトの写し。入力Aは元フォルダを読むだけ。
作業2-5: B_feat_v4 のクラス判定を既存（banma_card_horse_score_experiment/build_dataset.py の parse_class）と同じにした B_feat_v5mb.pkl（v4 は残す）。
既存: 2歳・3歳を同じ系列 'Y'（A〜D を 1〜4、組番号/20 を足す）、4歳以上は 'G'（A1=1…C2=8＋組/20、オープン・選抜=0）。v3/v4 は 2歳/3歳を別系列にしていたため、年明けの3歳戦で前走（2歳戦）と比べられず NaN になっていた。また「C1-10」を -1 と読んでいた。
直す列: class_up, class_down, wet_x_class_up（≤3歳のEX7）、class_change, class_unknown_or_switch（≥4歳のF1）。前走は「出走した最後のレース」（中止も含む）、同日のレースは使わない。"""
import os,re,unicodedata,numpy as np,pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); SRC='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'
F=pd.read_pickle(f'{OUT}/B_feat_v4mb.pkl'); A=pd.read_pickle(f'{SRC}/A_horses.pkl'); R=pd.read_pickle(f'{SRC}/A_races.pkl').set_index('rid')
N=lambda s: unicodedata.normalize('NFKC', s or '')
LAD={'A1':1,'A2':2,'B1':3,'B2':4,'B3':5,'B4':6,'C1':7,'C2':8}
def parse_class(name):
    n=N(name).replace(' ','').replace('\u3000','')
    ms=list(re.finditer(r'([23])歳([A-D])(?:-(\d+))?', n)); m=ms[-1] if ms else None
    if m: return ('Y', 'ABCD'.index(m.group(2))+1 + (int(m.group(3))/20 if m.group(3) else 0.0))
    ms=list(re.finditer(r'([ABC][12]|B[34])(?:-(\d+))?', n)); m=ms[-1] if ms else None
    if m: return ('G', LAD[m.group(1)] + (int(m.group(2))/20 if m.group(2) else 0.0))
    if 'オープン' in n: return ('G', 0.0)
    if '選抜' in n: return (('Y',0.5) if '2歳選抜' in n else ('G',0.0))
    if n.endswith('2歳新馬'): return ('Y', 5.0)
    return (None, None)
PC={r:parse_class(n) for r,n in zip(R.index,R.name.fillna(''))}
A=A[A.starter].copy(); A['date']=A.rid.map(R.date)
last={}; res={}
for d,g in A.sort_values(['date','rid']).groupby('date',sort=True):
    for r,k,u in zip(g.rid,g.key,g.umaban):
        ct,cv=PC[r]; p=last.get(k)
        if p and ct and p[0]==ct and cv is not None and p[1] is not None:
            res[(r,int(u))]=(float(cv<p[1]),float(cv>p[1]),cv-p[1],0.0)
        else:
            res[(r,int(u))]=(np.nan,np.nan,0.0,1.0)
    for r,k in zip(g.rid,g.key): last[k]=PC[r]
V=np.array([res.get((r,int(u)),(np.nan,np.nan,0.0,1.0)) for r,u in zip(F.rid,F.umaban)],float)
F5=F.copy(); F5['class_up']=V[:,0]; F5['class_down']=V[:,1]; F5['class_change']=V[:,2]; F5['class_unknown_or_switch']=V[:,3]
F5['wet_x_class_up']=np.where(np.isnan(V[:,0]),np.nan,((F5.est_moist.values>=1.8)&(V[:,0]==1.0)).astype(float))
print('class_up NaN率',round(np.isnan(V[:,0]).mean(),3),'旧',round(F.class_up.isna().mean(),3))
F5.to_pickle(f'{OUT}/B_feat_v5mb.pkl')
