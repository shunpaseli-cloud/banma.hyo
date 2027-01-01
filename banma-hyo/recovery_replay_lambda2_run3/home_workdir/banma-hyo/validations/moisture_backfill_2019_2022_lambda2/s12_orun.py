#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""O層（≥4歳平場・全頭4歳以上重賞の基礎）の版を作る。学習は s10_orun.py の orun（月次 PL・季節重み H50）をそのまま使う。
版の指定: 名前=基礎特徴(L か a20〜a25)、Elo の出どころ(なし/L=2019年起点の既定/s12_elo の設定名)、log_starts を2019年起点にするか、起点、予測期間、移動窓。
出力: s12_cache/<版>.npz（既存は作り直さない）"""
import os, sys, time, json, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); C=f'{OUT}/s12_cache'; os.makedirs(C,exist_ok=True)
src=open(f'{OUT}/s10_orun.py',encoding='utf-8').read().split('_fx={}')[0]
G={'__file__':f'{OUT}/s10_orun.py','__name__':'s12lib'}; exec(compile(src,'s10_defs','exec'),G)
F=G['F']; LIDX=F.set_index(['rid','umaban'])
ANC={'a20':'2020-01-02','a21':'2021-01-02','a22':'2022-01-02','a23':'2023-01-02','a24':'2024-01-02','a25':'2025-01-02'}
def build(tag,elo,ls):
    X=F.copy() if tag=='L' else pd.read_pickle(f'{OUT}/B_feat_v5mb_{tag}.pkl')
    idx=list(zip(X.rid,X.umaban))
    if elo and elo!='L':
        e=np.load(f'{OUT}/s12_elo/{elo}.npz'); E=pd.DataFrame({'elo_0':e['elo_0'],'elo_1':e['elo_1']},index=LIDX.index).reindex(idx).values
        X['elo_0']=E[:,0]; X['elo_1']=E[:,1]
    elif elo=='L' and tag!='L':
        E=LIDX[['elo_0','elo_1']].reindex(idx).values; X['elo_0']=E[:,0]; X['elo_1']=E[:,1]
    if ls and tag!='L': X['log_starts']=LIDX.log_starts.reindex(idx).values
    return X
def run(nm,tag,elo,ls,plo,phi,roll):
    p=f'{C}/{nm}.npz'
    if os.path.exists(p): return
    st='2019-01-01' if tag=='L' else ANC[tag]
    t=time.time(); so=G['orun'](build(tag,elo,ls),st,plo,phi,roll,None,True,True); np.savez(p,so=so); print(nm,'done',round(time.time()-t,1),int(np.isfinite(so).sum()),flush=True)
if __name__=='__main__':
    job=json.loads(sys.argv[1])
    for j in job: run(**j)
