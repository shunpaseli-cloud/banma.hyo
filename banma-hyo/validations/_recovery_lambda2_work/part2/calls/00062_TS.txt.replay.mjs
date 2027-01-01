"use strict";
(async () => {
    const ev = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""血統特徴量の加点・減点試算（BOX入れ替えではなく本番スコアへの上乗せ）。engine.py（12月28日）を読むだけで再利用。
パーツ: full = w*z（範囲内の全馬）、lift = w*max(0,z)（範囲内のモデル4〜7位のみ、片側加点）
範囲: all（全レース全馬）/ le3（≤3歳レースのみ）/ lowexp（自分の走歴0〜2走の馬のみ、全層）
選択基準: 12月28日と同じ複合基準（的中率差pt + 回収率差pt/10 − 0頭絡み率差pt）。同点は小さい重み。
分割: 拡大型 E1(2023→2024) E2(2023-24→2025) E3(2023-25→2026)、移動窓1年 E1 R2(2024→2025) R3(2025→2026)。"""
import sys, json, pickle, numpy as np, pandas as pd
sys.path.insert(0,'/home/workdir/banma-hyo/validations/adjusted_time_salvage_20261228')
from engine import Data, agg, composite, LAYERS
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/pedigree_20270101_lambda2'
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
`;
    await writeFile({ path: O + "/run_pedigree_eval.py", contents: ev });
    const pp = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""予測力（回収率とは別）: 血統特徴量のレース内zと3着内の関係。全馬・モデル4〜7位の馬でAUC、三分位別3着内率。"""
import numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'; OUT=f'{V}/pedigree_20270101_lambda2'
T=pd.read_pickle(f'{OUT}/_pedigree_features_v2.pkl')
E=pd.read_pickle(f'{V}/zero_hit_structure_deep_dive_20261228/_horses_enriched2.pkl')[['rid','umaban','finish','layer']].rename(columns={'finish':'fin_e','layer':'lay_e'}); E['umaban']=E.umaban.astype(int)
T=T.merge(E,on=['rid','umaban'],how='left')
TH=pd.read_pickle(f'{V}/adjusted_time_salvage_20270101_lambda2/_time_features_hist2019.pkl')[['rid','umaban','z_time_w3']]
T=T.merge(TH,on=['rid','umaban'],how='left')
T['t3']=(pd.to_numeric(T.fin_e,errors='coerce')<=3).astype(int)
T['rank']=T.groupby('rid').score.rank(ascending=False,method='first')
T['low']=T.own_n<=2
def auc(y,s):
    y=np.asarray(y); s=np.asarray(s); r=pd.Series(s).rank().values; n1=y.sum(); n0=len(y)-n1
    return round(float((r[y==1].sum()-n1*(n1+1)/2)/(n1*n0)),4) if n1 and n0 else None
F=['z_sire_t3','z_sire_win','z_damsire_t3','z_sib_t3','z_sire_band','z_combo','z_time_w3','score']
rows=[]
for per,pm in [('2023〜2026',np.ones(len(T),bool)),('2024〜2026',(T.rid>='20240101').values)]:
    for grp,gm in [('全馬',np.ones(len(T),bool)),('モデル4〜7位',((T['rank']>=4)&(T['rank']<=7)).values)]:
        for seg,sm in [('全層',np.ones(len(T),bool)),('≤3歳',(T.lay_e=='≤3歳').values),('≥4歳平場',(T.lay_e=='≥4歳平場').values),('重賞',(T.lay_e=='重賞').values),('走歴0〜2走',T.low.values),('≤3歳×走歴0〜2走',(T.low&(T.lay_e=='≤3歳')).values)]:
            m=pm&gm&sm
            row=dict(period=per,group=grp,segment=seg,n=int(m.sum()),top3_rate=round(float(T.t3[m].mean()),4) if m.sum() else None)
            for f in F: row['auc_'+f]=auc(T.t3[m],T[f][m].fillna(0)) if m.sum()>50 else None
            # 三分位
            if m.sum()>150:
                for f in ['z_sire_t3','z_sib_t3','z_combo']:
                    q=pd.qcut(T[f][m].rank(method='first'),3,labels=['下','中','上'])
                    row.update({f'{f}_t3_{k}':round(float(T.t3[m][q==k].mean()),4) for k in ['下','中','上']})
            rows.append(row)
R=pd.DataFrame(rows); R.to_csv(f'{OUT}/predictive_power.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',300)
print(R[R.period=='2024〜2026'][['group','segment','n','top3_rate']+['auc_'+f for f in F]].to_string(index=False))
print(R[(R.period=='2024〜2026')&(R.group=='モデル4〜7位')][['segment']+[c for c in R.columns if '_t3_' in c]].to_string(index=False))
`;
    await writeFile({ path: O + "/predictive_power.py", contents: pp });
    const r6 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 nohup python3 run_pedigree_eval.py > run_pedigree_eval.log 2>&1 & cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 predictive_power.py 2>&1 | tail -30`, block_until_ms: 300000 });
    console.log(r6.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
