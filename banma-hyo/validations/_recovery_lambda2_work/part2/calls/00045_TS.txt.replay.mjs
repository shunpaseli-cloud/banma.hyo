"use strict";
(async () => {
    const ev = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""固定ルールの一度きり評価（2024年1月1日〜2026年12月21日）。frozen_rule.json を読むだけ。
実行のたびに eval_run_<n>/ に結果を書く（既存は上書きしない）。2回目はバグ修正などの理由がある場合だけ（理由は report.md）。"""
import json, os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load, metr, band_mask, OUT
rule=json.load(open(f'{OUT}/frozen_rule.json'))
n=1
while os.path.exists(f'{OUT}/eval_run_{n}'): n+=1
if n>2: raise SystemExit('評価は最大2回まで')
D=f'{OUT}/eval_run_{n}'; os.makedirs(D)
B,sig,base,B4=load()
TEST=(B.date.values>='2024-01-01')&(B.date.values<='2026-12-31')
print('baseline',metr(base,TEST))
rows=[]; flags=[]
for ver,r in rule['versions'].items():
    s=sig[f"{ver}|{r['feature']}|slow"]
    fl=band_mask(B,r['boundary'])&(s>=r['threshold'])&TEST
    M=base.copy(); M[fl]=B4[fl]
    def sl():
        yield '通算','全体',TEST
        for y in ['2024','2025','2026']: yield '年',y,TEST&(B.date.str[:4].values==y)
        for L in ['≤3歳','≥4歳平場','重賞']: yield '層',L,TEST&(B.layer.values==L)
        for bd in ['乾<1.8','雨1.8-2.9','重≥3.0','不明']: yield '水分帯_発走前',bd,TEST&(B.band_pre.values==bd)
        yield '目印レースのみ','目印',fl
    for kind,name,m in sl():
        x=metr(M,m); b=metr(base,m)
        rows.append(dict(ver=ver,kind=kind,slice=name,added_races=int((fl&m).sum()),**x,
            base_hits=b['hits'],base_hit_rate=b['hit_rate'],base_roi=b['roi'],base_zero=b['zero'],base_roi_ex_top3=b['roi_ex_top3'],
            d_hits=x['hits']-b['hits'],d_roi=round(x['roi']-b['roi'],2) if x['roi'] is not None else None))
    idx=np.where(fl)[0]
    flags.append(pd.DataFrame(dict(ver=ver,rid=B.rid.values[idx],date=B.date.values[idx],layer=B.layer.values[idx],prerace_moist=B.prerace_moist.values[idx],
        box=B.box.values[idx],add_umaban=B.add4.values[idx],slow=s[idx],base_hit=B.hit.values[idx],base_pay=B.pay.values[idx],box4_hit=B4[idx,0],box4_pay=B4[idx,1])))
R=pd.DataFrame(rows); R.to_csv(f'{D}/results.csv',index=False,encoding='utf-8-sig')
pd.concat(flags).to_csv(f'{D}/added_races.csv',index=False,encoding='utf-8-sig')
pd.set_option('display.width',250)
print(R[['ver','kind','slice','added_races','hits','hit_rate','roi','roi_ex_top3','zero','base_hits','base_roi','base_roi_ex_top3','base_zero','d_hits','d_roi']].to_string(index=False))
`;
    await writeFile({ path: O + "/evaluate_frozen.py", contents: ev });
    const r6 = await shell({ command: `cd ${O} && sha256sum -c frozen_rule.sha256 && PYTHONDONTWRITEBYTECODE=1 python3 evaluate_frozen.py 2>&1 | tail -40` });
    console.log(r6.stdout);
})().catch(e => { console.error("CELLERR", e && e.message); });
