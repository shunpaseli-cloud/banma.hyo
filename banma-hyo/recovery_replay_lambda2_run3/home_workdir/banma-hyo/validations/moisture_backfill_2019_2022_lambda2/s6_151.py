#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""段階6(b): 既存の学習記録が無い ≤3歳 151R（2026年11月8日〜12月21日、保存予測）の出どころに合わせた再現の試み。読むだけ。
本番の保存予測では、11月8日〜12月3日は learned_model.json / learned_model_rain.json（全馬プール・29特徴・2026年11月1日までで凍結）、
12月4日からは learned_model_y_signals_p9.json（≤3歳系の Y 行・36特徴・2026年11月7日までで凍結）が使われ、切替の水分は保存予測の行にある発走前の水分（model.moist）。
 D: 診断（保護ファイルの係数を読むだけで私の特徴量に当てる。v4d には使わない）
 R: 再現手順（私のデータで、同じ締め日・同じ方式で凍結した係数を作って当てる）。水分の切替は保存予測の発走前の値（事後生成の posthoc は LAG）。
出力: s6_151_cache.npz, s6_151_eval.csv"""
import os, sys, json, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__)); V='/workspace/banma-hyo/recovery_replay_lambda2_run3/home_workdir/banma-hyo/validations'
SNAP=f'{V}/pred_20261228_draft/prod_snapshot/frontend/src/data'
src=open(f'{OUT}/s5_y_variants.py',encoding='utf-8').read().split('VARIANTS={')[0]
G={'__file__':f'{OUT}/s5_y_variants.py','__name__':'s5lib'}; exec(compile(src,'s5_y_variants.py','exec'),G)
F=G['F']; X36=G['X0']; y=G['y']; is_y=G['is_y']; own=G['own']; lag=G['lag']; fit=G['fit_ridge']; apply=G['apply']
dates=F.date.values.astype(str); n=len(F)
SRC=pd.read_csv(f'{OUT}/s6_151_sources.csv'); T=set(SRC.rid); bm=dict(zip(SRC.rid,SRC.bm)); kind=dict(zip(SRC.rid,SRC.kind))
# 発走前の切替水分（保存予測の行）
pm={}
for x in json.load(open(f'{SNAP}/prediction_snapshot.json'))['races']:
    if x['race_id'] in T:
        ms=[(p.get('model') or {}).get('moist') for p in x['predictions']]; ms=[m for m in ms if m is not None]
        pm[x['race_id']]=float(ms[0]) if ms else np.nan
tgt=F.rid.isin(T).values
gate=np.array([pm.get(r,np.nan) if kind.get(r)=='production_snapshot' else np.nan for r in F.rid])
gate=np.where(np.isfinite(gate),gate,lag)
print('対象行',tgt.sum(),'保存の水分あり',sum(np.isfinite(pm.get(r,np.nan)) for r in T),'gate=LAGとの一致率',round(float(np.mean(np.abs(gate[tgt]-lag[tgt])<1e-9)),3))
days=sorted(set(dates)); di={d:i for i,d in enumerate(days)}; DN=np.array([di[d] for d in dates])
ok=np.isfinite(y)
def cut_idx(d): return max(i for i,x in enumerate(days) if x<=d)
# ---- R: 再現（凍結）
raw=np.full(n,np.nan)
# p9 型（12月4日から）: Y 行・36特徴・2026年11月7日まで
c=cut_idx('2026-11-07'); past=is_y&ok&(DN<=c); w=0.92**((c-DN).astype(float)); trown=np.where(np.isfinite(own),own,lag)
mn=fit(X36[past],y[past],w[past]); pr=past&(trown>=1.8); mr=fit(X36[pr],y[pr],w[pr]); hl=(trown>=3.0)
mh=fit(np.hstack([X36,X36*hl[:,None]])[past],y[past],w[past],1.0)
ys=tgt&np.array([bm.get(r)=='y_signals' for r in F.rid])
raw[ys]=apply(mn,X36[ys]); rc=ys&(gate>=1.8); raw[rc]=apply(mr,X36[rc]); hc=ys&(gate>=3.0); raw[hc]=apply(mh,np.hstack([X36[hc],X36[hc]]))
# 29特徴プール型（11月8日〜12月3日）: 全馬・29特徴・2026年11月1日まで。通常=直近88開催日、雨=水分1.8以上の日の直近27日
X29=X36[:,:29]; c=cut_idx('2026-11-01'); w=0.92**((c-DN).astype(float))
pn=ok&(DN<=c)&(DN>c-88); m29=fit(X29[pn],y[pn],w[pn])
rd=sorted(set(DN[ok&(DN<=c)&(np.nan_to_num(own)>=1.8)]))[-27:]; prn=ok&np.isin(DN,rd)&(np.nan_to_num(own)>=1.8)
m29r=fit(X29[prn],y[prn],w[prn])
mo=tgt&~ys; raw[mo]=apply(m29,X29[mo]); rr=mo&(gate>=1.8); raw[rr]=apply(m29r,X29[rr])
print('学習行 p9型',past.sum(),'29型 通常',pn.sum(),'雨',prn.sum(),'(本番: 通常9847/88日, 雨3008/27日)')
# ---- D: 診断（保護ファイルの係数を読むだけ）
def lm(f): return json.load(open(f'{SNAP}/{f}'))
def ap(m,X):
    mu=np.array(m['mu'],float); sd=np.maximum(np.array(m['sd'],float),1e-9); b=np.array(m['b'],float)
    return b[0]+((np.where(np.isnan(X),mu,X)-mu)/sd)@b[1:]
P9=lm('learned_model_y_signals_p9.json'); M=lm('learned_model.json'); RM=lm('learned_model_rain.json')
rawD=np.full(n,np.nan)
rawD[ys]=ap(P9['final']['finish'],X36[ys]); rawD[rc]=ap(P9['rain_final']['finish'],X36[rc]); rawD[hc]=ap(P9['heavy_int']['finish'],np.hstack([X36[hc],X36[hc]]))
rawD[mo]=ap(M['final']['finish'],X29[mo]); rawD[rr]=ap(RM['final']['finish'],X29[rr])
np.savez(f'{OUT}/s6_151_cache.npz',rawR=raw,rawD=rawD,tgt=tgt)
# ---- 評価（v4c=V3 の raw の 151R 行だけ差し替え）
sys.path.insert(0,OUT); import s5_eval as SE
v3=np.load(f'{OUT}/s5_cache/V3.npz',allow_pickle=True); base=v3['raw']; used=v3['used']
out=[]
for nm,r in [('v4c(V3)',base),('R 再現: 凍結係数を自作',np.where(tgt,raw,base)),('D 診断: 保護ファイルの係数×私の特徴量',np.where(tgt,rawD,base))]:
    a,yr,kd,X=SE.evaluate(r,used,nm); X=X.set_index('rid')
    sub=X.loc[X.index.isin(T)]; a['r151_same']=int(sub.same.sum()); a['r151_rate']=round(sub.same.mean()*100,1)
    for b_ in ['None','model29','y_signals']:
        s=sub[sub.index.map(lambda q:bm.get(q)==b_)]; a[f'r151_{b_}']=f"{int(s.same.sum())}/{len(s)}"
    out.append(a); print(a,flush=True)
pd.DataFrame(out).to_csv(f'{OUT}/s6_151_eval.csv',index=False,encoding='utf-8-sig')
