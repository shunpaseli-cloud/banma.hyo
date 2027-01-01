import pandas as pd, json
OUT='/home/workdir/banma-hyo/validations/payout_weighted_20270101'
d=pd.concat([pd.read_csv(f'{OUT}/summary_all.csv'),pd.read_csv(f'{OUT}/summary_m6b.csv').query("method!='v4e相当' and method!='既存H_prev_all3'")])
d.to_csv(f'{OUT}/summary_combined.csv',index=False)
M=['v4e相当','W0_control','M1_W1_pooled','M2_W2_pooled','M3_W1_layered','M4_W3_blend_0.3','M5_W3_blend_0.7','M6_W4_listwise','M6b_W4_listwise_lbfgs']
def tab(g,keys,cols=('hits','roi','roi_ex3','zero','avg_hit_pay')):
    s=d[d.group==g]; lines=['| 方式 | '+' | '.join(keys)+' |','|'+'---|'*(len(keys)+1)]
    for m in M+(['既存H_prev_all3'] if g=='exist_cmp' else []):
        r=[]
        for k in keys:
            x=s[(s.method==m)&(s.key==k)]
            r.append('—' if x.empty else f"{int(x.hits.iloc[0])}的中・{x.roi.iloc[0]:.2f}%")
        lines.append(f'| {m} | '+' | '.join(r)+' |')
    return '\n'.join(lines)
def tab2(g,key):
    s=d[(d.group==g)&(d.key==key)]; lines=['| 方式 | R | 的中 | 回収率 | 上位3除き | 0頭絡み | 平均的中配当 |','|---|---|---|---|---|---|---|']
    for m in M:
        x=s[s.method==m]
        if x.empty: continue
        x=x.iloc[0]; lines.append(f"| {m} | {x.races} | {x.hits} | {x.roi:.2f}% | {x.roi_ex3:.2f}% | {x.zero} | {x.avg_hit_pay:,.0f}円 |")
    return '\n'.join(lines)
out=[]
out.append('### 期間合計（2021〜2023年＝選択、2024〜2026年＝確認）')
for p in ['2021-2023','2024-2026','2021-2026']: out.append(f'**{p}**\n\n'+tab2('period',p))
out.append('### 年別\n\n'+tab('year',[str(y) for y in range(2021,2027)]))
out.append('### 既存 H_prev_all3 との比較（既存がある2023年以降）\n\n'+tab('exist_cmp',['2023','2024','2025','2026','2024-2026']))
for p in ['2021-2023','2024-2026']:
    out.append(f'### 層別 {p}\n\n'+tab('layer:'+p,['≤3歳','≥4歳平場','重賞']))
    out.append(f'### 水分帯別 {p}\n\n'+tab('band:'+p,['乾<1.8%','雨1.8〜2.9%','重≥3.0%']))
b=pd.concat([pd.read_csv(f'{OUT}/bootstrap_ci.csv'),pd.read_csv(f'{OUT}/bootstrap_m6b.csv')])
out.append('### 開催日ブートストラップ（基準との差の95%区間、2000回）\n\n| 方式 | 相手 | 期間 | 的中差 | 回収率差(pt) |\n|---|---|---|---|---|\n'+'\n'.join(f'| {r.method} | {r.vs} | {r.period} | {r.d_hits_ci} | {r.d_roi_ci} |' for r in b.itertuples()))
open(f'{OUT}/_tables.md','w').write('\n\n'.join(out))
print(open(f'{OUT}/_tables.md').read()[ -9000:])
