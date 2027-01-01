"use strict";
(async () => {
    const { writeFile } = globalThis.__stub;
    const common = `# -*- coding: utf-8 -*-
"""共通ローダ（読み取り専用）。前回 risk_flag_0hit_20270101_lambda2 の _signals.npz と基準出力を再利用。"""
import json, numpy as np, pandas as pd
V='/home/workdir/banma-hyo/validations'
OUT=f'{V}/rain_slow_4box_fixed_20270101_lambda2'
def load():
    B=pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv',encoding='utf-8-sig')
    RD=pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv',encoding='utf-8-sig')
    assert (RD.rid.values==B.rid.values).all()
    B['band_pre']=RD.band_prerace.values; B['prerace_moist']=RD.prerace_moist.values; B['prerace_src']=RD.prerace_src.values
    B['pays']=RD.pays.map(lambda s:[(frozenset(int(x) for x in c),float(y)) for c,y in json.loads(s)])
    B['top3set']=RD.top3set.map(lambda s:frozenset(json.loads(s)))
    B['boxset']=B.box.map(lambda s:frozenset(int(x) for x in s.split('-')))
    S=np.load(f'{V}/risk_flag_0hit_20270101_lambda2/_signals.npz')
    sig={k:S[k] for k in S.files if '|' in k}
    B['add4']=S['add4']
    b4=[]
    for i in range(len(B)):
        a=int(B.add4.values[i]); box4=B.boxset.values[i]|{a}
        pay=sum(y for c,y in B.pays.values[i] if c<=box4)
        z=int(len(box4&B.top3set.values[i])==0)
        b4.append((int(pay>0),pay,2400.0,z))
    B4=np.array(b4,float)
    base=np.c_[B.hit.values,B.pay.values.astype(float),np.full(len(B),600.0),B.zero.values]
    return B,sig,base,B4
def metr(M,m):
    x=M[m]; st=x[:,2].sum(); pay=x[:,1].sum(); n=int(m.sum())
    o=np.argsort(-x[:,1])[:3]
    return dict(races=n,hits=int(x[:,0].sum()),hit_rate=round(x[:,0].sum()/n*100,2) if n else None,stake=int(st),payout=int(pay),
                roi=round(pay/st*100,2) if st else None,zero=int(x[:,3].sum()),
                roi_ex_top3=round((pay-x[o,1].sum())/(st-x[o,2].sum())*100,2) if st else None)
def band_mask(B,boundary):
    m=B.prerace_moist.values.astype(float)
    if boundary=='雨1.8-2.9': return (m>=1.8)&(m<3.0)
    if boundary=='雨+重≥1.8': return m>=1.8
    raise ValueError(boundary)
`;
    const sel = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""閾値の固定（2023年12月31日までのデータだけ）。評価の前に frozen_rule.json を書く。既存なら書かない（上書き禁止）。
候補: 特徴量 {z_time_w3, z_time_best3} × 雨帯境界 {雨1.8-2.9（発走前水分1.8以上3.0未満）, 雨+重≥1.8} ×
      閾値 = 2023年の該当帯レースにおける slow の上位 {5,10,15,20,25,30,40,50}% 分位点（絶対値で固定）
基準: 2023年（1月2日〜12月31日）全レースにルールを当てたときの回収率（払戻合計/賭け金合計）最大。目印30R未満は除外。同点は目印数が多い方。"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, metr, band_mask, OUT
B,sig,base,B4=load()
m23=(B.date.values<='2023-12-31')
rule={'created_at_jst':None,'selection_period':'2023-01-02〜2023-12-31','criterion':'2023年全レースの回収率（払戻合計/賭け金合計）最大、目印30R以上、同点は目印数が多い方',
      'signal':'slow = −（本番BOX 3頭の補正持ち時計レース内zの平均）。大きいほどBOXが遅い','action':'目印が立ったら、BOX外でH_prev_all3スコア最上位の馬（4位）を加えた三連単4頭BOX（24点・2,400円）',
      'moisture':'発走前水分（前日予測。race_dataset.csv の prerace_moist と同じ定義）','versions':{}}
import datetime
rule['created_at_jst']=datetime.datetime.now().strftime('%Y-%m-%d %H:%M JST')
log=[]
for ver in ['hist','orig']:
    bm=metr(base,m23); best=None
    for feat in ['z_time_w3','z_time_best3']:
        s=sig[f'{ver}|{feat}|slow']
        for bd in ['雨1.8-2.9','雨+重≥1.8']:
            rm=band_mask(B,bd)
            for q in [0.05,0.10,0.15,0.20,0.25,0.30,0.40,0.50]:
                thr=float(np.quantile(s[m23&rm],1-q))
                fl=rm&(s>=thr)
                n=int((fl&m23).sum())
                M=base.copy(); M[fl]=B4[fl]; x=metr(M,m23)
                log.append(dict(ver=ver,feat=feat,boundary=bd,q=q,thr=thr,flagged_2023=n,**{k+'_2023':v for k,v in x.items()}))
                if n<30: continue
                key=(x['roi'],n)
                if best is None or key>best[0]: best=(key,dict(feature=feat,boundary=bd,quantile_top=q,threshold=thr,flagged_2023=n,metrics_2023=x,baseline_2023=bm))
    rule['versions'][ver]=best[1]
rule['versions']['hist']['features_source']='adjusted_time_salvage_20270101_lambda2/_time_features_hist2019.pkl（2019〜2022年走歴で補った版）'
rule['versions']['orig']['features_source']='adjusted_time_salvage_20261228/_time_features.pkl（補わない版）'
import pandas as pd
pd.DataFrame(log).to_csv(f'{OUT}/selection_grid_2023.csv',index=False,encoding='utf-8-sig')
p=f'{OUT}/frozen_rule.json'
if os.path.exists(p): raise SystemExit('frozen_rule.json は既にある。上書きしない')
json.dump(rule,open(p,'w'),ensure_ascii=False,indent=1)
print(json.dumps(rule,ensure_ascii=False,indent=1))
`;
    await writeFile({ path: O + "/common.py", contents: common });
    await writeFile({ path: O + "/select_rule_2023.py", contents: sel });
    const r5 = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 select_rule_2023.py 2>&1 | tail -60; sha256sum frozen_rule.json > frozen_rule.sha256` });
    console.log(r5.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
