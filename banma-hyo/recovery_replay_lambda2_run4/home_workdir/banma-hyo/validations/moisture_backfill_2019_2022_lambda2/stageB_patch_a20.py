#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 段階9(c) 用の写し: stageB_*_a22.py の「a22」を「a20」、起点 2022-01-02 を 2020-01-02 に置き換えただけ（既存ファイルは上書きしない）
"""a20 版の後処理: B_feat_v3mb_a20.pkl → B_feat_v5mb_a20.pkl（既存は上書きしない）。
stageB_patch_v4mb.py / stageB_patch_v5mb.py と同じ直しを、入力を2020年1月2日以降に絞って行う。ただし jockey_count は
段階6(a)で分かった既存の定義「2020年1月2日から前の開催日までの騎乗（出走した分だけ）の数。同じ日の前のレースは数えない」（既存と100%一致）に直す。"""
import os,re,json,unicodedata,numpy as np,pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); SRC='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'; V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'
p=f'{OUT}/B_feat_v5mb_a20.pkl'
if os.path.exists(p): raise SystemExit('B_feat_v5mb_a20.pkl は既にある')
F=pd.read_pickle(f'{OUT}/B_feat_v3mb_a20.pkl'); A0=pd.read_pickle(f'{SRC}/A_horses.pkl'); R=pd.read_pickle(f'{SRC}/A_races.pkl').set_index('rid')
A0['date']=A0.rid.map(R.date).astype(str)
def jockey_count_prior(A0,start):
    A=A0[(A0.date>=start)&A0.starter&(A0.jockey.fillna('').str.len()>0)]
    cnt=A.groupby(['jockey','date']).size().sort_index()
    cum=cnt.groupby(level=0).cumsum()-cnt  # 前の開催日までの数
    return cum
cum=jockey_count_prior(A0,'2020-01-02')
d=F.rid.map(R.date).astype(str).values; jk=F.rid.map(lambda r: None)
J=A0.set_index(['rid','umaban']).jockey
def jc_of(r,u,dd,cum):
    j=J.get((r,int(u)))
    if not isinstance(j,str) or not j: return np.nan
    if (j,dd) in cum.index: return float(cum[(j,dd)])
    s=cum.loc[j] if j in cum.index.get_level_values(0) else None
    if s is None: return 0.0
    prev=s[s.index<dd]; 
    return float(prev.iloc[-1]+cnt_at(j,prev.index[-1])) if len(prev) else 0.0
_cnt=A0[(A0.date>='2020-01-02')&A0.starter&(A0.jockey.fillna('').str.len()>0)].groupby(['jockey','date']).size()
def cnt_at(j,dd): return float(_cnt[(j,dd)])
F4=F.copy(); F4['jockey_count']=[jc_of(r,u,dd,cum) for r,u,dd in zip(F.rid,F.umaban,d)]
sx=A0.set_index(['rid','umaban']).sex
F4['sex_gelding']=[1.0 if sx.get((r,int(u)),'')=='セン' else 0.0 for r,u in zip(F.rid,F.umaban)]
G=json.load(open(f'{V}/jockey_penalty_prod_20261227/repo/frontend/src/data/grade_races.json'))
gd=set(str(x) for x in G['dates'])|set(R[R.kind=='重賞'].date.astype(str).str.replace('-','').tolist()); kw=G['name_keywords']
nm=F.rid.map(R.name).fillna('').values
F4['is_grade']=[1.0 if (str(dd).replace('-','') in gd or any(k in n for k in kw)) else 0.0 for dd,n in zip(d,nm)]
# class_up（stageB_patch_v5mb.py と同じ。履歴は2020年1月2日から）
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
A=A0[A0.starter&(A0.date>='2020-01-02')].copy(); last={}; res={}
for dd,g in A.sort_values(['date','rid']).groupby('date',sort=True):
    for r,k,u in zip(g.rid,g.key,g.umaban):
        ct,cv=PC[r]; pp=last.get(k)
        res[(r,int(u))]=(float(cv<pp[1]),float(cv>pp[1]),cv-pp[1],0.0) if (pp and ct and pp[0]==ct and cv is not None and pp[1] is not None) else (np.nan,np.nan,0.0,1.0)
    for r,k in zip(g.rid,g.key): last[k]=PC[r]
Vv=np.array([res.get((r,int(u)),(np.nan,np.nan,0.0,1.0)) for r,u in zip(F.rid,F.umaban)],float)
F4['class_up']=Vv[:,0]; F4['class_down']=Vv[:,1]; F4['class_change']=Vv[:,2]; F4['class_unknown_or_switch']=Vv[:,3]
F4['wet_x_class_up']=np.where(np.isnan(Vv[:,0]),np.nan,((F4.est_moist.values>=1.8)&(Vv[:,0]==1.0)).astype(float))
F4.to_pickle(p); print('saved',p,F4.shape)
