#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""補正持ち時計 部分採用試算（1月1日 ラムダ2）【2019〜2022年走歴で補った版】。12月28日の run_salvage.py / engine.py / _time_features.pkl を再利用。
出力は本フォルダのみ。入力は読み取り専用。
案:
  A   : モデル4〜7位で補正持ち時計が良い馬への加点のみ   w*max(0,zt-tau)*I(rank4..7)
  B   : モデル上位3頭で補正持ち時計が遅い馬への減点のみ  -w*max(0,tau-zt)*I(rank<=3)
  C   : A+B 両方
  A_cell/B_cell/C_cell : A/B/C の形（特徴量・閾値・重み）を固定し、層×水分帯（発走前水分）ごとに倍率 m∈MULT を選ぶ
  C_stable : C_cell のうち、選択期間の前半・後半の両方で悪化しないセルだけ残す
  P1  : 参考（連続上乗せ w*zt、全馬）
選択基準: 12月28日と同じ複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）。同点は小さい重み。
水分帯ゲート: 発走前水分（missed_horse_profile_20270101/race_dataset.csv の band_prerace）。公式当日水分帯は内訳表示のみ。
"""
import sys, json, pickle
sys.path.insert(0, '/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations/adjusted_time_salvage_20261228')
import numpy as np, pandas as pd
from engine import Data, agg, composite, LAYERS, STAKE
V='/workspace/banma-hyo/recovery_replay_lambda2_run4/home_workdir/banma-hyo/validations'
OUT=f'{V}/adjusted_time_salvage_20270101_lambda2'
SRC=f'{V}/adjusted_time_salvage_20261228'
D=Data(); meta=D.meta.copy(); N=len(meta)
# 2019〜2022年走歴で補った版の特徴量に差し替え（行順は同じ _baseline_horse_scores.csv 由来）
_T0=pd.read_pickle(f'{SRC}/_time_features.pkl'); _TH=pd.read_pickle(f'{OUT}/_time_features_hist2019.pkl')
assert (_T0.rid.values==_TH.rid.values).all() and (_T0.umaban.values==_TH.umaban.values).all()
D.Z={c:_TH[c].values.astype(float) for c in ['z_time_w3','z_time_best3','z_prev_margin']}
SFX='_hist2019'
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
assert (RD.rid.values==meta.rid.values).all()
meta['band_pre']=RD.band_prerace.values; meta['band_off']=meta.band.values
D.meta=meta
def half_of(d): return d[:4]+('前半' if d[5:7]<='06' else '後半')
meta['half']=meta.date.map(half_of)
B=D.evaluate(None); B0=pd.read_csv(f'{SRC}/baseline_race_outcomes.csv',encoding='utf-8-sig')
assert (B.box.values==B0.box.values).all() and B.hit.sum()==456 and B.zero.sum()==691
FEATS=['z_time_w3','z_time_best3','z_prev_margin']
def lift_of(r,zt,t): return np.maximum(0,zt-t)*((r['rank']>=4)&(r['rank']<=7))
def pen_of(r,zt,t): return np.maximum(0,t-zt)*(r['rank']<=3)
def delta(part,feat,p,mult=1.0):
    def fn(r,DD):
        zt=DD.Z[feat][r['idx']]
        if part=='P1': d=p['w']*zt
        elif part=='A': d=p['w']*lift_of(r,zt,p['tau'])
        elif part=='B': d=-p['w']*pen_of(r,zt,p['tau'])
        elif part=='C': d=p['wA']*lift_of(r,zt,p['taup'])-p['wB']*pen_of(r,zt,p['taum'])
        return mult*d
    return fn
GRIDS={'P1':[dict(w=w) for w in [-0.2,-0.1,0.05,0.1,0.2,0.3,0.4]],
 'A':[dict(w=w,tau=t) for w in [0.1,0.2,0.3,0.5,0.8,1.2] for t in [-0.5,0.0,0.5,1.0]],
 'B':[dict(w=w,tau=t) for w in [0.1,0.2,0.3,0.5,0.8,1.2] for t in [-1.0,-0.5,0.0,0.5]],
 'C':[dict(wA=a,taup=tp,wB=b,taum=tm) for a in [0.2,0.5,0.8] for tp in [0.0,0.5,1.0] for b in [0.2,0.5,0.8] for tm in [-1.0,-0.5,0.0]]}
MULT=[0.0,0.5,1.0,1.5,2.0]
def psize(p): return sum(abs(v) for k,v in p.items() if k.startswith('w'))
cache={}
def E_of(part,feat,p,mult=1.0):
    key=(part,feat,json.dumps(p,sort_keys=True),mult)
    if mult==0.0: return B
    if key not in cache: cache[key]=D.evaluate(delta(part,feat,p,mult))
    return cache[key]
def pm(a,b): return ((meta.date>=a)&(meta.date<=b)).values
# ---- 1. 全グリッド評価（事後診断用に全部保存）----
diag=[]
for part in ['P1','A','B','C']:
    for feat in FEATS:
        for p in GRIDS[part]:
            E=E_of(part,feat,p)
            c=agg(E,np.ones(N,bool)); 
            diag.append(dict(part=part,feature=feat,params=json.dumps(p),**c,d_hits=c['hits']-456,d_roi=round(c['roi']-89.21,2),d_zero=c['zero']-691,
                             composite=round(composite(E,B,np.ones(N,bool)),4),box_changed=int((E.box.values!=B.box.values).sum())))
    print('grid',part,len(cache),flush=True)
pd.DataFrame(diag).to_csv(f'{OUT}/grid_all_fullperiod_posthoc{SFX}.csv',index=False,encoding='utf-8-sig')
pickle.dump(cache,open(f'{OUT}/_eval_cache_grid{SFX}.pkl','wb'))
CELLS=[(L,bd) for L in LAYERS for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']]
def cellm(L,bd): return (meta.layer==L).values&(meta.band_pre==bd).values
def select_global(part,m):
    best=None
    for feat in FEATS:
        for p in GRIDS[part]:
            k=(round(composite(E_of(part,feat,p),B,m),9),-psize(p))
            if best is None or k>best[0]: best=(k,feat,p)
    return best[1],best[2],best[0][0]
def halves(m):
    ds=sorted(meta.date[m].unique()); mid=ds[len(ds)//2]
    return m&(meta.date<mid).values, m&(meta.date>=mid).values
def assemble(choice):
    """choice: 長さNの配列、各レースで使うフレーム（DataFrame）"""
    E=B.copy()
    for col in ['box','hit','pay','zero']:
        E[col]=[choice[i][col].values[i] for i in range(N)]
    return E
def policy_frames(sel_mask):
    """選択期間マスクで全案を選び、全レースに適用したフレームを返す"""
    out={}; log={}
    for part in ['P1','A','B','C']:
        f,p,sc=select_global(part,sel_mask); out[part]=E_of(part,f,p); log[part]=dict(feature=f,params=p,sel_composite=round(sc,4))
    h1,h2=halves(sel_mask)
    for part in ['A','B','C']:
        f=log[part]['feature']; p=log[part]['params']
        mult={}; stable={}
        for (L,bd) in CELLS:
            cm=cellm(L,bd)&sel_mask
            best=None
            if cm.sum()>=30:
                for mu in MULT:
                    k=(round(composite(E_of(part,f,p,mu),B,cm),9),-mu)
                    if best is None or k>best[0]: best=(k,mu)
                mu=best[1] if best[0][0]>0 else 0.0
            else: mu=0.0
            mult[f'{L}|{bd}']=mu
            ok=mu>0 and composite(E_of(part,f,p,mu),B,cellm(L,bd)&h1)>=0 and composite(E_of(part,f,p,mu),B,cellm(L,bd)&h2)>=0
            stable[f'{L}|{bd}']=mu if ok else 0.0
        for nm,mp in [(part+'_cell',mult)]+([('C_stable',stable)] if part=='C' else []):
            ch=[]
            for i in range(N):
                key=f"{meta.layer.values[i]}|{meta.band_pre.values[i]}"
                mu=mp.get(key,0.0); ch.append(E_of(part,f,p,mu))
            out[nm]=assemble(ch); log[nm]=dict(feature=f,params=p,mult=mp)
    return out,log
CANDS=['A','B','C','A_cell','B_cell','C_cell','C_stable','P1']
# ---- 2. 事後選択（全期間で選んで全期間で評価）----
allm=np.ones(N,bool)
post,postlog=policy_frames(allm)
# ---- 3. 半年刻み前向き ----
HALVES=[('2023後半','2023-07-01','2023-12-31'),('2024前半','2024-01-01','2024-06-30'),('2024後半','2024-07-01','2024-12-31'),
        ('2025前半','2025-01-01','2025-06-30'),('2025後半','2025-07-01','2025-12-31'),('2026前半','2026-01-01','2026-06-30'),('2026後半','2026-07-01','2026-12-31')]
fw={c:B.copy() for c in CANDS}; fwlog=[]
for hn,a,b in HALVES:
    sel=(meta.date<a).values; ev=pm(a,b)
    fr,lg=policy_frames(sel)
    for c in CANDS:
        for col in ['box','hit','pay','zero']:
            fw[c].loc[ev,col]=fr[c].loc[ev,col].values
        fwlog.append(dict(half=hn,candidate=c,selection=json.dumps(lg[c],ensure_ascii=False)))
    print('forward',hn,len(cache),flush=True)
pd.DataFrame(fwlog).to_csv(f'{OUT}/forward_selection_log{SFX}.csv',index=False,encoding='utf-8-sig')
json.dump(postlog,open(f'{OUT}/posthoc_selection{SFX}.json','w'),ensure_ascii=False,indent=1)
# ---- 4. 集計 ----
def slices():
    yield ('通算','全体',np.ones(N,bool))
    yield ('通算(2023前半除く)','全体',(meta.date>='2023-07-01').values)
    for L in LAYERS: yield ('層',L,(meta.layer==L).values)
    for bd in ['乾<1.8','雨1.8-2.9','重≥3.0','水分不明']: yield ('水分帯_公式',bd,(meta.band_off==bd).values)
    for bd in ['乾<1.8','雨1.8-2.9','重≥3.0','不明']: yield ('水分帯_発走前',bd,(meta.band_pre==bd).values)
    for L in LAYERS:
        for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: yield ('層×発走前水分帯',f'{L}|{bd}',((meta.layer==L)&(meta.band_pre==bd)).values)
    for h in sorted(meta.half.unique()): yield ('半期',h,(meta.half==h).values)
rows=[]
for mode,frames in [('事後選択',post),('前向き',fw)]:
    for c in ['基準']+CANDS:
        E=B if c=='基準' else frames[c]
        for kind,name,m in slices():
            x=agg(E,m); b=agg(B,m)
            gained=int(((E.hit.values==1)&(B.hit.values==0)&m).sum()); lost=int(((E.hit.values==0)&(B.hit.values==1)&m).sum())
            rows.append(dict(mode=mode,candidate=c,kind=kind,slice=name,**x,d_hits=x['hits']-b['hits'],d_roi=round(x['roi']-b['roi'],2) if x['races'] else None,
                             d_zero=x['zero']-b['zero'],hit_gained=gained,hit_lost=lost,box_changed=int(((E.box.values!=B.box.values)&m).sum())))
R=pd.DataFrame(rows); R.to_csv(f'{OUT}/results_all_slices{SFX}.csv',index=False,encoding='utf-8-sig')
for mode,frames in [('posthoc',post),('forward',fw)]:
    L=[]
    for c in CANDS:
        E=frames[c].copy(); E['candidate']=c; L.append(E)
    pd.concat(L).to_csv(f'{OUT}/race_level_{mode}{SFX}.csv',index=False,encoding='utf-8-sig')
pickle.dump(cache,open(f'{OUT}/_eval_cache_all{SFX}.pkl','wb'))
print(R[(R.kind=='通算')][['mode','candidate','hits','hit_rate','roi','zero','d_hits','d_roi','d_zero','hit_gained','hit_lost']].to_string())
print('done')
