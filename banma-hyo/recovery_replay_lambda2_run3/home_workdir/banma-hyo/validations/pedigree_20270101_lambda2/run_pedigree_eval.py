#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""血統特徴量の加点・減点試算（BOX入れ替えではなく本番スコアへの上乗せ）。engine.py（12月28日）を読むだけで再利用。
パーツ: full = w*z（範囲内の全馬）、lift = w*max(0,z)（範囲内のモデル4〜7位のみ、片側加点）
範囲: all（全レース全馬）/ le3（≤3歳レースのみ）/ lowexp（自分の走歴0〜2走の馬のみ、全層）
選択基準: 12月28日と同じ複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）。同点は小さい重み。
分割: 拡大型 E1(2023→2024) E2(2023-24→2025) E3(2023-25→2026)、移動窓1年 E1 R2(2024→2025) R3(2025→2026)。"""
import sys, json, pickle, numpy as np, pandas as pd
sys.path.insert(0,'/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations/adjusted_time_salvage_20261228')
from engine import Data, agg, composite, LAYERS
V='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations'; OUT=f'{V}/pedigree_20270101_lambda2'
D=Data(); meta=D.meta; N=len(meta)
RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig'); assert (RD.rid.values==meta.rid.values).all()
meta['band_pre']=RD.band_prerace.values
T=pd.read_pickle(f'{OUT}/_pedigree_features_v2.pkl')
T0=pd.read_pickle(f'{V}/adjusted_time_salvage_20261228/_time_features.pkl')
assert (T.rid.values==T0.rid.values).all() and (T.umaban.values==T0.umaban.values).all()
FEATS=['z_sire_t3','z_sire_win','z_damsire_t3','z_sib_t3','z_sire_band','z_combo']
D.Z={f:T[f].values.astype(float) for f in FEATS}
LOW=(T.own_n.values<=2)
B=D.evaluate(None); assert B.hit.sum()==456 and B.zero.sum()==691
def delta(feat,part,scope,w):
    def fn(r,DD):
        if scope=='le3' and r['rc']['layer']!='≤3歳': return None
        zt=DD.Z[feat][r['idx']]
        m=np.ones(len(zt),bool) if scope!='lowexp' else LOW[r['idx']]
        if part=='full': d=w*zt*m
        else: d=w*np.maximum(0,zt)*m*((r['rank']>=4)&(r['rank']<=7))
        return d if np.any(d!=0) else None
    return fn
GRID={'full':[-0.2,-0.1,0.05,0.1,0.2,0.3,0.5],'lift':[0.1,0.2,0.3,0.5,0.8]}
SCOPES=['all','le3','lowexp']
cache={}
for f in FEATS:
    for part,ws in GRID.items():
        for sc in SCOPES:
            for w in ws: cache[(f,part,sc,w)]=D.evaluate(delta(f,part,sc,w))
    print('feat',f,len(cache),flush=True)
pickle.dump(cache,open(f'{OUT}/_eval_cache.pkl','wb'))
def pm(a,b): return ((meta.date>=a)&(meta.date<=b)).values
def select(m,feats=FEATS,parts=('full','lift')):
    best=None
    for k,E in cache.items():
        if k[0] not in feats or k[1] not in parts: continue
        key=(round(composite(E,B,m),9),-abs(k[3]))
        if best is None or key>best[0]: best=(key,k)
    return best[1] if best[0][0]>0 else None, best[0][0]
SPLITS={'E1':('2023-01-01','2023-12-31','2024-01-01','2024-12-31'),'E2':('2023-01-01','2024-12-31','2025-01-01','2025-12-31'),
        'E3':('2023-01-01','2025-12-31','2026-01-01','2026-12-31'),'R2':('2024-01-01','2024-12-31','2025-01-01','2025-12-31'),'R3':('2025-01-01','2025-12-31','2026-01-01','2026-12-31')}
SCHEMES={'拡大型':['E1','E2','E3'],'移動窓1年':['E1','R2','R3']}
CANDS={'全特徴量から選択':dict(feats=FEATS,parts=('full','lift'))}
for f in FEATS: CANDS[f]=dict(feats=[f],parts=('full','lift'))
CANDS['片側加点lift（全特徴量）']=dict(feats=FEATS,parts=('lift',)); CANDS['全馬full（全特徴量）']=dict(feats=FEATS,parts=('full',))
TEST=pm('2024-01-01','2026-12-31')
log=[]; fw={}
for sc,sps in SCHEMES.items():
    for cn,cd in CANDS.items():
        E=B.copy()
        for sp in sps:
            a,b,c,d=SPLITS[sp]; k,s=select(pm(a,b),**cd); te=pm(c,d)
            log.append(dict(scheme=sc,candidate=cn,split=sp,chosen=json.dumps(k,ensure_ascii=False) if k else None,train_composite=round(s,4)))
            if k:
                for col in ['box','hit','pay','zero']: E.loc[te,col]=cache[k].loc[te,col].values
        fw[(sc,cn)]=E
pd.DataFrame(log).to_csv(f'{OUT}/forward_selection_log.csv',index=False,encoding='utf-8-sig')
post={}; plog=[]
for cn,cd in CANDS.items():
    k,s=select(TEST,**cd); post[cn]=cache[k] if k else B; plog.append(dict(candidate=cn,chosen=json.dumps(k,ensure_ascii=False) if k else None,composite=round(s,4)))
pd.DataFrame(plog).to_csv(f'{OUT}/posthoc_selection.csv',index=False,encoding='utf-8-sig')
# 走歴の浅い馬を含むレース
lowrace=pd.Series(LOW).groupby(T.rid.values).any(); meta['has_low']=meta.rid.map(lowrace).values
def m3(E,m):
    x=agg(E,m); p=E.pay.values[m]; n=int(m.sum()); top=np.sort(p)[::-1][:3]
    x['roi_ex_top3']=round((p.sum()-top.sum())/((n-3)*600)*100,2) if n>3 else None; return x
def slices():
    yield '通算','2024〜2026',TEST
    for y in ['2024','2025','2026']: yield '年',y,TEST&(meta.year.values==y)
    for L in LAYERS: yield '層',L,TEST&(meta.layer.values==L)
    for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: yield '水分帯_発走前',bd,TEST&(meta.band_pre.values==bd)
    yield '走歴0〜2走の馬を含むレース','あり',TEST&meta.has_low.values
    yield '走歴0〜2走の馬を含むレース','≤3歳かつあり',TEST&meta.has_low.values&(meta.layer.values=='≤3歳')
rows=[]
for mode,frames in [('前向き',fw),('事後選択',{('2024-2026で選択',k):v for k,v in post.items()})]:
    for (sc,cn),E in list(frames.items())+[((list(frames)[0][0],'基準'),B)]:
        for kind,s,m in slices():
            x=m3(E,m); b=m3(B,m)
            rows.append(dict(mode=mode,scheme=sc,candidate=cn,kind=kind,slice=s,**x,d_hits=x['hits']-b['hits'],d_roi=round(x['roi']-b['roi'],2),d_zero=x['zero']-b['zero'],
                             base_roi_ex_top3=b['roi_ex_top3'],box_changed=int(((E.box.values!=B.box.values)&m).sum())))
R=pd.DataFrame(rows).drop_duplicates(['mode','scheme','candidate','kind','slice']); R.to_csv(f'{OUT}/results_all_slices.csv',index=False,encoding='utf-8-sig')
# 全グリッドの事後成績（2024〜2026）
G=[dict(feature=k[0],part=k[1],scope=k[2],w=k[3],**m3(E,TEST),composite=round(composite(E,B,TEST),4)) for k,E in cache.items()]
pd.DataFrame(G).to_csv(f'{OUT}/grid_posthoc_2024_2026.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250)
print(R[R.kind=='通算'][['mode','scheme','candidate','hits','hit_rate','roi','roi_ex_top3','zero','d_hits','d_roi','d_zero']].to_string(index=False))
print('done')
