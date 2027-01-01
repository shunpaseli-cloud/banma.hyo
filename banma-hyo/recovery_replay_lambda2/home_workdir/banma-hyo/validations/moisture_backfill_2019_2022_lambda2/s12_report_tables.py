#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""report_elo_tune.md の表を s12_results.csv / s12_grid.csv から作る（s12_report_tables.md）。再計算なし。"""
import os, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
R=pd.read_csv(f'{OUT}/s12_results.csv',dtype={'period':str})
def cell(r): return f"{int(r.hits)} / {r.hit_rate:.2f}% / {r.roi:.2f} / {'' if pd.isna(r.roi_ex_top3) else f'{r.roi_ex_top3:.2f}'} / {int(r.zero)}"
def tab(sub,rowkey,colkey,rows,cols,title,lab=None):
    s=[f'| {title} | '+' | '.join(lab or cols)+' |','|---|'+'---|'*len(cols)]
    for rk in rows:
        c=[]
        for ck in cols:
            x=sub[(sub[rowkey]==rk)&(sub[colkey]==ck)]
            c.append(cell(x.iloc[0]) if len(x) and x.iloc[0].races>0 else '')
        s.append(f'| {rk} | '+' | '.join(c)+' |')
    return '\n'.join(s)
VS=list(dict.fromkeys(R.version))
out=[]
for pn in ['2020-2022（選択期間）','2023（判定）','2024-2026（参考）']:
    for sch in ['拡大型','移動窓']:
        x=R[(R.scheme==sch)&(R.period==pn)]
        out.append(f'### {pn}・{sch}: 層別（的中 / 的中率 / 回収率 / 上位3除き / 0頭絡み）\n'+tab(x,'version','slice',VS,['全体','≤3歳','≥4歳平場','重賞'],'版'))
        out.append(f'### {pn}・{sch}: 水分帯別（全層）\n'+tab(x,'version','slice',VS,['水分帯 乾<1.8','水分帯 雨1.8-2.9','水分帯 重≥3.0'],'版',['乾<1.8','雨1.8-2.9','重≥3.0']))
for sch in ['拡大型','移動窓']:
    for sl in ['全体','≥4歳平場']:
        x=R[(R.scheme==sch)&(R.slice==sl)]
        out.append(f'### 年別・{sch}・{sl}\n'+tab(x,'version','period',VS,['2020','2021','2022','2023（判定）','2024','2025','2026'],'版',['2020年','2021年','2022年','2023年（判定）','2024年','2025年','2026年']))
x=R[(R.period=='2024-2026（参考）')&(R.scheme=='拡大型')]
out.append('### 参考 2024〜2026年・拡大型: ≥4歳平場を2019〜2021年の履歴を持つ馬の割合で層別\n'+tab(x,'version','slice',VS,['≥4歳平場 履歴馬<40%','≥4歳平場 履歴馬40〜70%','≥4歳平場 履歴馬≥70%'],'版',['<40%','40〜70%','≥70%']))
Gd=pd.read_csv(f'{OUT}/s12_grid.csv'); Gd['mean_roi']=(Gd.exp_roi+Gd.roll_roi)/2; Gd=Gd.sort_values('mean_roi',ascending=False)
s=['| 設定 | 拡大型 的中 / 回収率 / 上位3除き / 0頭 | 移動窓 的中 / 回収率 / 上位3除き / 0頭 | 拡大型 ≥4歳平場 的中 / 回収率 |','|---|---|---|---|']
for _,r in Gd.iterrows(): s.append(f"| {r.cfg.replace('elo_','')} | {r.exp_hits} / {r.exp_roi:.2f} / {r.exp_ex3:.2f} / {r.exp_zero} | {r.roll_hits} / {r.roll_roi:.2f} / {r.roll_ex3:.2f} / {r.roll_zero} | {r.exp_age4_hits} / {r.exp_age4_roi:.2f} |")
out.insert(0,'### Elo 格子（2020〜2022年通算・全層、L19 の Elo 2列だけ差し替え。回収率平均の高い順）\n'+'\n'.join(s))
open(f'{OUT}/s12_report_tables.md','w',encoding='utf-8').write('\n\n'.join(out)+'\n'); print('ok')
