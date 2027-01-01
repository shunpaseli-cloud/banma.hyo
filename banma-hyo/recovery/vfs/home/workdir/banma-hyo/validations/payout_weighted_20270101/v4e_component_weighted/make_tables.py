import pandas as pd
OUT='/home/workdir/banma-hyo/validations/payout_weighted_20270101/v4e_component_weighted'
d=pd.read_csv(f'{OUT}/summary_all.csv')
M=list(dict.fromkeys(d.method))
def tab(g,keys):
    s=d[d.group==g]; L=['| 方式 | '+' | '.join(keys)+' |','|'+'---|'*(len(keys)+1)]
    for m in M:
        r=[]
        for k in keys:
            x=s[(s.method==m)&(s.key==k)]
            r.append('—' if x.empty else f"{int(x.hits.iloc[0])}的中・{x.roi.iloc[0]:.2f}%・平均{x.avg_hit_pay.iloc[0]:,.0f}円")
        if any(v!='—' for v in r): L.append(f'| {m} | '+' | '.join(r)+' |')
    return '\n'.join(L)
def tab2(key):
    s=d[(d.group=='period')&(d.key==key)]; L=['| 方式 | 的中 | 回収率 | 上位3除き | 0頭絡み | 平均的中配当 |','|---|---|---|---|---|---|']
    for x in s.itertuples(): L.append(f"| {x.method} | {x.hits} | {x.roi:.2f}% | {x.roi_ex3:.2f}% | {x.zero} | {x.avg_hit_pay:,.0f}円 |")
    return '\n'.join(L)
o=[]
for p in ['2021-2023','2024-2026','2021-2026']: o.append(f'### 期間 {p}\n\n'+tab2(p))
o.append('### 年別\n\n'+tab('year',[str(y) for y in range(2021,2027)]))
o.append('### 既存 H_prev_all3 との比較\n\n'+tab('exist_cmp',['2023','2024','2025','2026','2024-2026']))
for p in ['2021-2023','2024-2026']:
    o.append(f'### 層別 {p}\n\n'+tab('layer:'+p,['≤3歳','≥4歳平場','重賞']))
    o.append(f'### 水分帯別 {p}\n\n'+tab('band:'+p,['乾<1.8%','雨1.8〜2.9%','重≥3.0%']))
b=pd.read_csv(f'{OUT}/bootstrap_ci.csv')
o.append('### 開催日ブートストラップ（95%区間、2000回）\n\n| 方式 | 相手 | 期間 | 的中差 | 回収率差(pt) |\n|---|---|---|---|---|\n'+'\n'.join(f'| {r.method} | {r.vs} | {r.period} | {r.d_hits_ci} | {r.d_roi_ci} |' for r in b.itertuples()))
open(f'{OUT}/_tables.md','w').write('\n\n'.join(o))
t=open(f'{OUT}/_tables.md').read(); i=t.find('### 層別'); print(t[i:i+5000])
