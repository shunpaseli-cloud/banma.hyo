"use strict";
(async () => {
    const { shell, writeFile } = globalThis.__stub;
    const O = "/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2";
    const b = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""eval_run_1 の再集計（読むだけ）: 年別・水分帯別の差、開催日ブロックのブートストラップ（1,000回、seed 20270101）、上位払戻の依存。"""
import numpy as np, pandas as pd, os
OUT=os.path.dirname(os.path.abspath(__file__)); D=f'{OUT}/eval_run_1'
R=pd.read_csv(f'{D}/results.csv',encoding='utf-8-sig'); L=pd.read_csv(f'{D}/race_level.csv',encoding='utf-8-sig')
pd.set_option('display.width',250)
for rn in ['main_2020_2023|R3_H2減点','main_2020_2023|R2_中止の少なさ','main_2020_2023|R1_生産牧場・馬主','main_2020_2023|R0_前回と同じ70候補']:
    x=R[(R.rule==rn)&(R.scope.isin(['全体','≤3歳']))&(R.kind!='通算')]
    print(rn); print(x[['scope','kind','slice','races','hits','roi','roi_ex_top3','zero','d_hits','d_roi','d_zero']].to_string(index=False))
rng=np.random.default_rng(20270101); days=L.date.unique(); g={d:np.where(L.date.values==d)[0] for d in days}
out=[]
for rn in [c[:-4] for c in L.columns if c.endswith('|hit')]:
    dh=(L[rn+'|hit']-L.base_hit).values; dp=(L[rn+'|pay']-L.base_pay).values
    bh=[];bp=[]
    for _ in range(1000):
        idx=np.concatenate([g[d] for d in rng.choice(days,len(days))]); bh.append(dh[idx].sum()); bp.append(dp[idx].sum()/(len(idx)*600)*100)
    gain=L[rn+'|pay']-L.base_pay; top=np.sort(gain.values)[::-1]
    out.append(dict(rule=rn,d_hits=int(dh.sum()),d_roi=round(dp.sum()/(len(L)*600)*100,2),boot_hits_2.5=np.percentile(bh,2.5),boot_hits_97.5=np.percentile(bh,97.5),
        boot_roi_2.5=round(np.percentile(bp,2.5),2),boot_roi_97.5=round(np.percentile(bp,97.5),2),p_roi_gt0=round(np.mean(np.array(bp)>0),3),
        gained_races=int((gain>0).sum()),lost_races=int((gain<0).sum()),top3_gain_yen=int(top[:3].sum()),net_gain_yen=int(gain.sum())))
B=pd.DataFrame(out); B.to_csv(f'{D}/bootstrap_and_dependence.csv',index=False,encoding='utf-8-sig'); print(B.to_string(index=False))
`.replace(/boot_hits_2\.5=/g, "boot_hits_lo=").replace(/boot_hits_97\.5=/g, "boot_hits_hi=").replace(/boot_roi_2\.5=/g, "boot_roi_lo=").replace(/boot_roi_97\.5=/g, "boot_roi_hi=");
    await writeFile({ path: O + "/F_reaggregate.py", contents: b });
    const r = await shell({ command: `cd ${O} && PYTHONDONTWRITEBYTECODE=1 python3 F_reaggregate.py 2>&1 | tail -80`, block_until_ms: 600000 });
    console.log(r.stdout.slice(-10000), r.stderr.slice(-800));
})().catch(e => { console.error("CELLERR", e && e.message); });
