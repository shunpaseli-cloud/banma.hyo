#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Elo 混合版と履歴の長さ特徴量（≥4歳平場・重賞の O層）。学習のしかたは s10_orun.py（= s9_longhist2 の orun）と同じ（関数を読み込んで使う）。
 E: elo_0 / elo_1 の2列だけ2019年起点（B_feat_v5mb）の値に差し替え、ほかの列は各起点（前年起点 a20〜a25、または v4e の a22）のまま。
 H: 履歴の長さ3列を追加（発走前に分かる値だけ: その日より前の出走から計算）
   hl_logdays = log(1+初出走からの日数。観測できるのは2019年1月1日から)、hl_logn19 = log(1+2019年からのその日より前の出走数)、
   hl_trunc = 起点より前に出走がある（その版の短い履歴で切れている）なら1。2019年起点の版では「最初の観測出走が2019年4月1日より前」（データの始まりで切れている可能性）。
出力: s11_cache/<版>.npz（既存は作り直さない）"""
import os, sys, time, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); C=f'{OUT}/s11_cache'; os.makedirs(C,exist_ok=True)
src=open(f'{OUT}/s10_orun.py',encoding='utf-8').read().split('_fx={}')[0]
G={'__file__':f'{OUT}/s10_orun.py','__name__':'s11lib'}; exec(compile(src,'s10_defs','exec'),G)
F=G['F']; RR=G['RR']; FO0=list(G['FO'])
A=pd.read_pickle('/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/A_horses.pkl'); AR=pd.read_pickle('/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2/A_races.pkl').set_index('rid')
A['date']=A.rid.map(AR.date).astype(str); S=A[A.starter].sort_values('date')
hist={k:g.date.values for k,g in S.groupby('key')}
def hl_of(keys,dates,anchor):
    out=np.zeros((len(keys),3))
    for i,(k,d) in enumerate(zip(keys,dates)):
        h=hist.get(k)
        if h is None: continue
        j=np.searchsorted(h,d)
        if j==0: continue
        first=h[0]; out[i,0]=np.log1p((pd.Timestamp(d)-pd.Timestamp(first)).days); out[i,1]=np.log1p(j)
        out[i,2]=float(first<'2019-04-01') if anchor is None else float(first<anchor)
    return out
ELO=F.set_index(['rid','umaban'])[['elo_0','elo_1']]
_fx={}
def build(tag,anchor,E,H):
    key=(tag,E,H)
    if key in _fx: return _fx[key]
    X=F.copy() if tag=='L' else pd.read_pickle(f'{OUT}/B_feat_v5mb_{tag}.pkl')
    if E and tag!='L':
        e=ELO.reindex(list(zip(X.rid,X.umaban))).values; X['elo_0']=e[:,0]; X['elo_1']=e[:,1]
    if H:
        if 'key' not in X.columns: X['key']=F.set_index(['rid','umaban']).key.reindex(list(zip(X.rid,X.umaban))).values
        d=X.rid.map(RR.date).astype(str).values; hl=hl_of(X.key.values,d,anchor); X['hl_logdays']=hl[:,0]; X['hl_logn19']=hl[:,1]; X['hl_trunc']=hl[:,2]
    _fx[key]=X; return X
ANC={'a20':'2020-01-02','a21':'2021-01-02','a22':'2022-01-02','a23':'2023-01-02','a24':'2024-01-02','a25':'2025-01-02'}
V={}
for R_,roll in [('',None),('R',365)]:
    for yr in range(2021,2027):
        tag='a%02d'%(yr-2001)
        for E in [False,True]:
            for H in [False,True]:
                V[f'P{"E" if E else ""}{"H" if H else ""}{R_}_{yr}']=dict(tag=tag,anchor=ANC[tag],st=ANC[tag],plo=f'{yr}-01-01',phi=f'{yr}-12-31',E=E,H=H,roll=roll)
    for H in [False,True]:
        V[f'L19{"H" if H else ""}{R_}']=dict(tag='L',anchor=None,st='2019-01-01',plo='2021-01-01',phi='2026-12-31',E=False,H=H,roll=roll)
    for E in [False,True]:
        for H in [False,True]:
            V[f'A22{"E" if E else ""}{"H" if H else ""}{R_}']=dict(tag='a22',anchor=ANC['a22'],st=ANC['a22'],plo='2023-01-01',phi='2026-12-31',E=E,H=H,roll=roll)
which=sys.argv[1:]
import fnmatch
for nm,c in V.items():
    if which and not any(fnmatch.fnmatch(nm,w) for w in which): continue
    p=f'{C}/{nm}.npz'
    if os.path.exists(p): continue
    t=time.time(); X=build(c['tag'],c['anchor'],c['E'],c['H'])
    G['FO']=FO0+(['hl_logdays','hl_logn19','hl_trunc'] if c['H'] else [])
    so=G['orun'](X,c['st'],c['plo'],c['phi'],c['roll'],None,True,True)
    np.savez(p,so=so); print(nm,'done',round(time.time()-t,1),int(np.isfinite(so).sum()),flush=True)
