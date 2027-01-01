"use strict";
(async () => {
    const gen = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""results_all_slices*.csv から report 用の表（markdown）を作る。出力: report_tables.md"""
import pandas as pd
O='/home/workdir/banma-hyo/validations/adjusted_time_salvage_20270101_lambda2'
C=['基準','A','B','C','A_cell','B_cell','C_cell','C_stable','P1']
NM={'基準':'基準 H_prev_all3','A':'案A 4〜7位加点','B':'案B 上位3頭減点','C':'案C 両方','A_cell':'案A 層×水分帯','B_cell':'案B 層×水分帯','C_cell':'案C 層×水分帯','C_stable':'案C 層×水分帯(半分割安定)','P1':'参考P1 全馬連続加点'}
out=[]
def fmt(r): return f"{int(r.hits)} / {r.hit_rate:.2f}% / {r.roi:.2f}% / {int(r.zero)}"
for sfx,title in [('','補わない版（2023年以降の走歴のみ）'),('_hist2019','補った版（2019〜2022年走歴を前置）')]:
    R=pd.read_csv(f'{O}/results_all_slices{sfx}.csv')
    out.append(f'\\n### {title}\\n')
    for mode in ['事後選択','前向き']:
        x=R[(R['mode']==mode)&(R.kind=='通算')].set_index('candidate')
        y=R[(R['mode']==mode)&(R.kind=='通算(2023前半除く)')].set_index('candidate')
        out.append(f'\\n**{mode}**（通算6,979R／評価対象の2023年7月〜6,163R）\\n\\n| 案 | 通算 的中/的中率/回収率/0頭絡み | 差(的中・回収率pt・0頭) | 得/失的中 | 2023年7月〜 的中/的中率/回収率/0頭 |\\n|---|---|---|---|---|')
        for c in C:
            r=x.loc[c]; q=y.loc[c]
            out.append(f'| {NM[c]} | {fmt(r)} | {int(r.d_hits):+d} / {r.d_roi:+.2f} / {int(r.d_zero):+d} | +{int(r.hit_gained)} / −{int(r.hit_lost)} | {fmt(q)} |')
    for kind in ['層','水分帯_公式','水分帯_発走前','半期','層×発走前水分帯']:
        x=R[(R['mode']=='前向き')&(R.kind==kind)]
        out.append(f'\\n**前向き・{kind}**（的中 / 回収率% / 0頭絡み）\\n')
        cs=['基準','A','B','C','A_cell','B_cell','C_cell','C_stable']
        out.append('| 区分 | R数 | '+' | '.join(NM[c] for c in cs)+' |'); out.append('|'+'---|'*(len(cs)+2))
        for s in x.slice.unique():
            xs=x[x.slice==s].set_index('candidate')
            out.append(f'| {s} | {int(xs.loc["基準"].races)} | '+' | '.join(f"{int(xs.loc[c].hits)} / {xs.loc[c].roi:.1f} / {int(xs.loc[c].zero)}" for c in cs)+' |')
open(f'{O}/report_tables.md','w').write('\\n'.join(out)+'\\n')
print('ok')
`;
    await writeFile({ path: O + "/make_report_tables.py", contents: gen });
    const r10 = await shell({ command: `cd ${O} && python3 make_report_tables.py && python3 -c "
import pandas as pd
R=pd.read_csv('results_all_slices_hist2019.csv')
x=R[R.kind.isin(['通算','通算(2023前半除く)'])][['mode','kind','candidate','hits','hit_rate','roi','zero','d_hits','d_roi','d_zero']]
print(x[x.kind=='通算'].to_string()); print(x[(x.kind!='通算')&(x['mode']=='前向き')].to_string())
for kind in ['層','水分帯_発走前','半期']:
    y=R[(R['mode']=='前向き')&(R.kind==kind)&R.candidate.isin(['基準','A','C','B_cell','C_stable'])]
    print(y.pivot_table(index='slice',columns='candidate',values='d_hits' if False else 'hits',aggfunc='first').to_string())
"; python3 -c "
import pandas as pd
R=pd.read_csv('${O}/results_all_slices.csv')
for kind in ['水分帯_発走前','半期','層×発走前水分帯']:
    y=R[(R['mode']=='前向き')&(R.kind==kind)&R.candidate.isin(['基準','A','B','C','B_cell','C_stable'])]
    print(y.pivot_table(index='slice',columns='candidate',values=['hits','roi','zero'],aggfunc='first').round(0).astype(int).to_string())
"` });
    console.log(r10.stdout, r10.stderr.slice(-600));
})().catch(e => { console.error("CELLERR", e && e.message); });
