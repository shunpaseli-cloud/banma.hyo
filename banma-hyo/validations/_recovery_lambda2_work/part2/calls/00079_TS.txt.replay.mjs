"use strict";
(async () => {
    const ev = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(1) frozen_rule.json の固定ルールを2024年1月1日〜2026年12月21日で一度だけ評価（eval_run_1/、再実行は禁止）
(2) 拡大型・移動窓の前向き評価（候補・基準は frozen_rule.json の forward_protocol どおり、キャッシュを再利用）"""
import os, sys, json, pickle, numpy as np, pandas as pd
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import load, composite, m3, OUT
rule=json.load(open(f'{OUT}/frozen_rule.json'))
Dd=f'{OUT}/eval_run_1'
if os.path.exists(Dd): raise SystemExit('eval_run_1 は既にある。やり直しはしない')
os.makedirs(Dd)
C=pickle.load(open(f'{OUT}/_eval_cache.pkl','rb')); B=C['base']; cache=C['cache']
D=load(); meta=D.meta
# キャッシュが現在のコードと一致するか（選んだ候補だけ再計算して確認）
ch=rule['chosen']
if ch:
    from common import delta
    Echk=D.evaluate(delta(ch['feature_set'],ch['w'])); assert (Echk.box.values==cache[(ch['feature_set'],ch['w'])].box.values).all()
TEST=(meta.date.values>='2024-01-01'); LE3=(meta.layer.values=='≤3歳')
def pm(a,b,le3=True): 
    m=(meta.date.values>=a)&(meta.date.values<=b); return m&LE3 if le3 else m
def sel(m):
    best=None
    for k,E in cache.items():
        key=(round(composite(E,B,m),9),-k[1])
        if best is None or key>best[0]: best=(key,k)
    return best[1] if best[0][0]>0 else None
frames={'基準':B,'固定ルール':cache[(ch['feature_set'],ch['w'])] if ch else B}
SPL={'拡大型':[('2023-01-01','2023-12-31','2024'),('2023-01-01','2024-12-31','2025'),('2023-01-01','2025-12-31','2026')],
     '移動窓1年':[('2023-01-01','2023-12-31','2024'),('2024-01-01','2024-12-31','2025'),('2025-01-01','2025-12-31','2026')]}
flog=[]
for sc,sp in SPL.items():
    E=B.copy()
    for a,b,y in sp:
        k=sel(pm(a,b)); te=(meta.year.values==y)
        flog.append(dict(scheme=sc,train=f'{a}〜{b}',test=y,chosen=json.dumps(k,ensure_ascii=False) if k else '加点なし'))
        if k:
            for col in ['box','hit','pay','zero']: E.loc[te,col]=cache[k].loc[te,col].values
    frames[sc]=E
pd.DataFrame(flog).to_csv(f'{Dd}/forward_selection_log.csv',index=False,encoding='utf-8-sig')
rows=[]
for nm,E in frames.items():
    for scope,sm in [('全体',TEST),('≤3歳',TEST&LE3),('≤3歳以外',TEST&~LE3)]:
        def sl():
            yield '通算','全体',sm
            for y in ['2024','2025','2026']: yield '年',y,sm&(meta.year.values==y)
            for bd in ['乾<1.8','雨1.8-2.9','重≥3.0']: yield '水分帯_発走前',bd,sm&(meta.band_pre.values==bd)
        for kind,s,m in sl():
            x=m3(E,m); b=m3(B,m)
            rows.append(dict(rule=nm,scope=scope,kind=kind,slice=s,**x,base_hits=b['hits'],base_roi=b['roi'],base_roi_ex_top3=b['roi_ex_top3'],base_zero=b['zero'],
                d_hits=x['hits']-b['hits'],d_roi=round(x['roi']-b['roi'],2),d_zero=x['zero']-b['zero'],box_changed=int(((E.box.values!=B.box.values)&m).sum())))
R=pd.DataFrame(rows); R.to_csv(f'{Dd}/results.csv',index=False,encoding='utf-8-sig')
# 全70候補の2024〜2026年の成績（事後・参考）
G=[dict(feature_set=k[0],w=k[1],**{f'le3_{a}':v for a,v in m3(E,TEST&LE3).items()},all_roi=m3(E,TEST)['roi'],all_hits=m3(E,TEST)['hits']) for k,E in cache.items()]
pd.DataFrame(G).to_csv(f'{Dd}/grid_posthoc_2024_2026.csv',index=False,encoding='utf-8-sig')
for nm,E in frames.items():
    pd.DataFrame(dict(rid=meta.rid,date=meta.date,layer=meta.layer,box=E.box,hit=E.hit,pay=E.pay,zero=E.zero)).to_csv(f'{Dd}/race_level_{ {"基準":"base","固定ルール":"frozen","拡大型":"expanding","移動窓1年":"rolling"}[nm]}.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250)
print(R[R.kind!='x'][['rule','scope','kind','slice','races','hits','hit_rate','roi','roi_ex_top3','zero','d_hits','d_roi','d_zero','box_changed']].to_string(index=False))
print(pd.DataFrame(flog).to_string(index=False))
`;
    await writeFile({ path: O + "/evaluate_once.py", contents: ev });
    const r5 = await shell({ command: `for i in $(seq 1 70); do grep -q 'forward_protocol\\|Traceback\\|既に' ${O}/select_freeze_2023.log && break; sleep 10; done; sleep 2; tail -40 ${O}/select_freeze_2023.log`, block_until_ms: 780000 });
    console.log(r5.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
