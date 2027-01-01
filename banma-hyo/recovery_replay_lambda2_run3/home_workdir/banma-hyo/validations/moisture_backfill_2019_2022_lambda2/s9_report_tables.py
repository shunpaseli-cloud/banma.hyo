#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""report_v4f_diag.md の (c) の表を s9_results.csv / s9_race_level.csv から作る（s9_report_tables.md に書く）"""
import os, numpy as np, pandas as pd
OUT=os.path.dirname(os.path.abspath(__file__))
R=pd.read_csv(f'{OUT}/s9_results.csv'); X=pd.read_csv(f'{OUT}/s9_race_level.csv')
ab={'S（前年1月2日起点＝v4e型）':'S 前年起点(v4e型)','≤3歳だけ2019年から':'≤3歳だけ2019年〜','≥4歳平場だけ2019年から':'≥4歳平場だけ2019年〜','両方2019年から':'両方2019年〜'}
L=[]
def f(v,d=2): return '' if pd.isna(v) else (f'{v:.{d}f}' if isinstance(v,float) and d else str(int(v)) if not pd.isna(v) else '')
L.append('| テスト年 | 分割 | 版 | R | 的中 | 的中率 | 回収率 | 上位3除き | 0頭絡み |'); L.append('|---|---|---|---|---|---|---|---|---|')
for _,r in R[(R.slice=='全体')&(R.period!='2024-2026(参考)')].iterrows():
    L.append(f"| {r.period}年 | {r.scheme} | {ab[r.variant]} | {int(r.races)} | {int(r.hits)} | {r.hit_rate:.2f}% | {r.roi:.2f} | {r.roi_ex_top3:.2f} | {int(r.zero)} |")
T1='\n'.join(L)
X['yr']=X.tag.str.split('|').str[0]; X['sch']=X.tag.str.split('|').str[1]; X['var']=X.tag.str.split('|').str[2]
def agg(x):
    n=len(x); pp=np.sort(x.pay.values)[::-1]
    return n,int(x.hit.sum()),x.hit.mean()*100,x.pay.sum()/n/6,(x.pay.sum()-pp[:3].sum())/(n-3)/6 if n>3 else np.nan,int(x.zero.sum())
L=['| 分割 | 版 | 区分 | R | 的中 | 的中率 | 回収率 | 上位3除き | 0頭絡み |','|---|---|---|---|---|---|---|---|---|']
for sch,sj in [('exp','拡大型'),('roll','移動窓')]:
    for vn in ab:
        x=X[X.yr.isin(['2021','2022','2023'])&(X.sch==sch)&(X['var']==vn)]
        for sl,m in [('全体',None),('≤3歳',x.layer=='≤3歳'),('≥4歳平場',x.layer=='≥4歳平場'),('重賞',x.layer=='重賞'),('乾<1.8',x.band=='乾<1.8'),('雨1.8-2.9',x.band=='雨1.8-2.9'),('重≥3.0',x.band=='重≥3.0')]:
            n,h,hr,roi,ex,z0=agg(x if m is None else x[m])
            L.append(f"| {sj} | {ab[vn]} | {sl} | {n} | {h} | {hr:.2f}% | {roi:.2f} | {ex:.2f} | {z0} |")
T2='\n'.join(L)
# 年別 層・帯（拡大型・S と ≥4歳平場だけ）
L=['| テスト年 | 分割 | 区分 | S 的中/回収/除3/0頭 | ≥4歳平場だけ2019年〜 的中/回収/除3/0頭 | ≤3歳だけ2019年〜 的中/回収/除3/0頭 |','|---|---|---|---|---|---|']
for yr in ['2021','2022','2023']:
    for sch,sj in [('exp','拡大型'),('roll','移動窓')]:
        for sl in ['≤3歳','≥4歳平場','重賞','水分帯 乾<1.8','水分帯 雨1.8-2.9','水分帯 重≥3.0']:
            c=[]
            for vn in ['S（前年1月2日起点＝v4e型）','≥4歳平場だけ2019年から','≤3歳だけ2019年から']:
                r=R[(R.period==yr)&(R.scheme==sj)&(R.variant==vn)&(R.slice==sl)].iloc[0]
                c.append(f"{int(r.hits)} / {r.roi:.2f} / {f(r.roi_ex_top3)} / {int(r.zero)}")
            L.append(f"| {yr}年 | {sj} | {sl.replace('水分帯 ','')} | "+' | '.join(c)+' |')
T3='\n'.join(L)
L=['| 版 | 区分 | R | 的中 | 的中率 | 回収率 | 上位3除き | 0頭絡み |','|---|---|---|---|---|---|---|---|']
for _,r in R[R.period=='2024-2026(参考)'].iterrows():
    L.append(f"| {r.variant} | {r.slice.replace('水分帯 ','')} | {int(r.races)} | {int(r.hits)} | {r.hit_rate:.2f}% | {r.roi:.2f} | {f(r.roi_ex_top3)} | {int(r.zero)} |")
T4='\n'.join(L)
open(f'{OUT}/s9_report_tables.md','w',encoding='utf-8').write('## T1\n'+T1+'\n## T2\n'+T2+'\n## T3\n'+T3+'\n## T4\n'+T4+'\n')
print('ok')
