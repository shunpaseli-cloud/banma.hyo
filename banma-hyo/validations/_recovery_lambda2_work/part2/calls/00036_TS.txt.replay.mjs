"use strict";
(async () => {
    const mk = `#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import pandas as pd, numpy as np
O='/home/workdir/banma-hyo/validations/risk_flag_0hit_20270101_lambda2'
R=pd.read_csv(f'{O}/results_all_slices.csv')
A={'skip':'(a)見送り','box4':'(b)4頭BOX(4位追加)','box4_r5':'(b\\')4頭BOX(5位追加)','half':'(c)半額300円'}
T=R[R.kind=='通算'].copy()
# 回収率改善の一覧
imp=T[(T.d_roi>0)].copy()
imp['区分']=np.where(imp.d_hits<0,'回収率改善のみ（的中は基準未満）',np.where(imp.d_hits==0,'回収率改善（的中同数）','回収率・的中とも改善'))
imp.to_csv(f'{O}/roi_improvement_list.csv',index=False,encoding='utf-8-sig')
out=[]
def tbl(df,title):
    out.append(f'\\n**{title}**\\n\\n| 方式 | パーツ | 対応 | 特徴量版 | 目印R | 目印Rの0頭率(基準10.2%) | 購入R | 的中 | 的中率 | 回収率 | 上位3R除く回収率 | 0頭絡み | 差(的中/回収率pt) |\\n|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for _,r in df.iterrows():
        out.append(f"| {r.scheme} | {r.part} | {A[r.action]} | {r.ver} | {r.flagged} | {r.flagged_zero_rate}% | {r.bought} | {r.hits} | {r.hit_rate}% | {r.roi}% | {r.roi_ex_top3}% | {r.zero} | {int(r.d_hits):+d} / {r.d_roi:+.2f} |")
out.append('\\n### 回収率改善の一覧（前向き）\\n')
tbl(imp[imp['mode']=='前向き'].sort_values('d_roi',ascending=False),'前向きで回収率が基準（96.59%）を上回った案（「区分」は roi_improvement_list.csv）')
for _,r in imp[imp['mode']=='前向き'].iterrows(): pass
out.append('\\n### 事後選択（参考・楽観値）\\n')
tbl(T[T['mode']=='事後選択'].sort_values('d_roi',ascending=False).head(12),'事後選択の上位12案（2024〜2026年で閾値を選び同じ期間で評価）')
out.append('\\n### 前向き・全案の通算（補った版 hist）\\n')
tbl(T[(T['mode']=='前向き')&(T.ver=='hist')].sort_values(['scheme','part','action']),'前向き 全案（hist）')
out.append('\\n### 前向き・全案の通算（補わない版 orig）\\n')
tbl(T[(T['mode']=='前向き')&(T.ver=='orig')].sort_values(['scheme','part','action']),'前向き 全案（orig）')
# 層・水分帯: パーツ別（全パーツ選択除く）×対応、hist、両方式
for kind in ['層','水分帯_発走前','年']:
    x=R[(R['mode']=='前向き')&(R.kind==kind)&(R.ver=='hist')&(R.part!='全パーツから選択')]
    out.append(f'\\n**前向き・{kind}（hist）**：各セル「的中 / 回収率% / 上位3R除く回収率% / 0頭 / 購入R」\\n')
    sl=[s for s in x.slice.unique() if s!='不明']
    out.append('| 方式 | パーツ | 対応 | '+' | '.join(sl)+' |'); out.append('|'+'---|'*(len(sl)+3))
    b=x.drop_duplicates('slice').set_index('slice')
    out.append('| 基準 | − | − | '+' | '.join(f"{int(b.loc[s].base_hits)} / {b.loc[s].base_roi} / {b.loc[s].base_roi_ex_top3} / − / −" for s in sl)+' |')
    for (sc,pk,act),g in x.groupby(['scheme','part','action']):
        g=g.set_index('slice')
        out.append(f'| {sc} | {pk} | {A[act]} | '+' | '.join(f"{int(g.loc[s].hits)} / {g.loc[s].roi} / {g.loc[s].roi_ex_top3} / {int(g.loc[s].zero)} / {int(g.loc[s].bought)}" for s in sl)+' |')
D=pd.read_csv(f'{O}/signal_deciles_2024_2026.csv')
x=D[(D.ver=='hist')&(D.feat=='z_time_w3')]
out.append('\\n**目印値の十分位（2024〜2026年、hist・z_time_w3、10=最も危ない側）**：0頭絡み率% / 基準BOXの回収率%\\n\\n| 十分位 | slow | fast | gap |\\n|---|---|---|---|')
for k in range(1,11):
    g=x[x.decile==k].set_index('part')
    out.append(f'| {k} | '+' | '.join(f"{g.loc[p].zero_rate} / {g.loc[p].roi}" for p in ['slow','fast','gap'])+' |')
open(f'{O}/report_tables.md','w').write('\\n'.join(out)+'\\n')
print(imp[imp['mode']=='前向き'][['scheme','part','action','ver','hits','roi','roi_ex_top3','d_hits','d_roi','区分']].to_string(index=False))
`;
    await writeFile({ path: O + "/make_report_tables.py", contents: mk });
    const r6 = await shell({ command: `cd ${O} && python3 make_report_tables.py` });
    console.log(r6.stdout, r6.stderr.slice(-500));
})().catch(e => { console.error("CELLERR", e && e.message); });
