#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""report_elo_mix_histlen.md の表を s11_results.csv から作る（s11_report_tables.md）。再計算なし。"""
import os, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
R=pd.read_csv(f'{OUT}/s11_results.csv',dtype={'period':str})
def cell(r): return f"{int(r.hits)} / {r.hit_rate:.2f}% / {r.roi:.2f} / {'' if pd.isna(r.roi_ex_top3) else f'{r.roi_ex_top3:.2f}'} / {int(r.zero)}"
def tab(sub,rowkey,colkey,rows,cols,title):
    s=[f'| {title} | '+' | '.join(cols)+' |','|---|'+'---|'*len(cols)]
    for rk in rows:
        c=[]
        for ck in cols:
            x=sub[(sub[rowkey]==rk)&(sub[colkey]==ck)]
            c.append(cell(x.iloc[0]) if len(x) and x.iloc[0].races>0 else '')
        s.append(f'| {rk} | '+' | '.join(c)+' |')
    return '\n'.join(s)
VS=['P 前年起点','P＋Elo2019','P＋履歴長','P＋Elo2019＋履歴長','L19 2019年起点','L19＋履歴長','v4e相当','v4e相当＋Elo2019','v4e相当＋履歴長','v4e相当＋Elo2019＋履歴長']
out=[]
for sch in ['拡大型','移動窓']:
    x=R[(R.scheme==sch)&(R.period=='2021-2023')]
    out.append(f'### {sch}: 2021〜2023年 層別（的中 / 的中率 / 回収率 / 上位3除き / 0頭絡み）\n'+tab(x,'version','slice',VS,['全体','≤3歳','≥4歳平場','重賞'],'版'))
    out.append(f'### {sch}: 2021〜2023年 水分帯別（全層）\n'+tab(x,'version','slice',VS,['水分帯 乾<1.8','水分帯 雨1.8-2.9','水分帯 重≥3.0'],'版'))
    x=R[(R.scheme==sch)&(R.slice=='全体')]
    out.append(f'### {sch}: 年別（全層）\n'+tab(x,'version','period',VS,['2021','2022','2023'],'版'))
    x=R[(R.scheme==sch)&(R.slice=='≥4歳平場')]
    out.append(f'### {sch}: 年別（≥4歳平場）\n'+tab(x,'version','period',VS,['2021','2022','2023'],'版'))
x=R[(R.period=='2024-2026(参考)')&(R.scheme=='拡大型')]
out.append('### 参考 2024〜2026年（拡大型、12月21日まで。選び直しには使わない）\n'+tab(x,'version','slice',VS,['全体','≤3歳','≥4歳平場','重賞','水分帯 乾<1.8','水分帯 雨1.8-2.9','水分帯 重≥3.0'],'版'))
out.append('### 参考 2024〜2026年（移動窓）\n'+tab(R[(R.period=='2024-2026(参考)')&(R.scheme=='移動窓')],'version','slice',VS,['全体','≥4歳平場','重賞'],'版'))
out.append('### 参考 2024〜2026年 ≥4歳平場を「2019〜2021年の履歴を持つ馬の割合」で層別（拡大型）\n'+tab(x,'version','slice',VS,['≥4歳平場 履歴馬<40%','≥4歳平場 履歴馬40〜70%','≥4歳平場 履歴馬≥70%'],'版'))
x=R[(R.period=='2021-2023')&(R.scheme=='拡大型')]
out.append('### 2021〜2023年 ≥4歳平場の同じ層別（拡大型。ほぼ全レースが ≥70%）\n'+tab(x,'version','slice',VS,['≥4歳平場 履歴馬<40%','≥4歳平場 履歴馬40〜70%','≥4歳平場 履歴馬≥70%'],'版'))
open(f'{OUT}/s11_report_tables.md','w',encoding='utf-8').write('\n\n'.join(out)+'\n'); print('ok')
