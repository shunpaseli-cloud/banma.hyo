import pandas as pd
S=pd.read_csv('summary_all_variants.csv'); S['period']=S.period.astype(str)
m=['H_prev_all3','v4e','E1_l0.1','E2_l0.1','E3up_l0.1']
def f(v, d=2):
    return '—' if pd.isna(v) else f'{float(v):.{d}f}'
def tab(df):
    print('| 期間 | 区分 | 対象 | モデル | R | 的中 | 的中率% | 回収率% | 上位3除き% | 0頭絡み |')
    print('|---|---|---|---|---:|---:|---:|---:|---:|---:|')
    for _,r in df.iterrows():
        print(f'| {r.period} | {r.dim} | {r.group} | {r.model} | {r.races} | {r.hits} | {f(r.hit_rate)} | {f(r.roi)} | {f(r.roi_ex_top3)} | {r.zero} |')
order=['2021-2023','2024-2026','2021','2022','2023','2024','2025','2026']
print('### 全体（期間・年別）')
parts=[]
for p in order:
    x=S[(S.dim=='全体')&(S.period==p)&S.model.isin(m)].copy(); x['o']=x.model.map({k:i for i,k in enumerate(m)}); parts.append(x.sort_values('o'))
tab(pd.concat(parts))
for per in ['2021-2023','2024-2026']:
    print(f'\n### {per} 層別・水分帯別')
    x=S[(S.period==per)&S.dim.isin(['層','水分帯'])&S.model.isin(m)].copy(); x['o']=x.model.map({k:i for i,k in enumerate(m)})
    tab(x.sort_values(['dim','group','o']))
print('\n### 年別 層別')
x=S[(S.dim=='層')&S.period.isin(order[2:])&S.model.isin(m)].copy(); x['o']=x.model.map({k:i for i,k in enumerate(m)})
tab(x.sort_values(['period','group','o']))
print('\n### 年別 水分帯別')
x=S[(S.dim=='水分帯')&S.period.isin(order[2:])&S.model.isin(m)].copy(); x['o']=x.model.map({k:i for i,k in enumerate(m)})
tab(x.sort_values(['period','group','o']))
