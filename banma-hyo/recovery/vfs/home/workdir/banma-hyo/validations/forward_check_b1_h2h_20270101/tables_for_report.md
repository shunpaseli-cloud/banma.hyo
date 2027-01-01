import pandas as pd
m=pd.read_csv('metrics_by_half_slice.csv',encoding='utf-8-sig')
order=['2024H1','2024H2','2025H1','2025H2','2026H1','2026H2']
jp={'2024H1':'2024年前半','2024H2':'2024年後半','2025H1':'2025年前半','2025H2':'2025年後半','2026H1':'2026年前半','2026H2':'2026年後半'}
ser=['基準','固定 A: B1全体','固定 B: 対戦歴 乾のみ','固定 A+B','固定 A+B+C','前向きAB R1','前向きAB+C R1','前向きAB R2','前向きAB R3']
for p in order:
    x=m[(m.period==p)&(m.slice_type=='全体')].set_index('series')
    print(f"\n**{jp[p]}（{int(x.loc['基準','races'])}R）**\n")
    print('| 系列 | 的中 | 的中率 | 回収率 | 0頭絡み | 的中差 | 回収率差 | 0頭差 |')
    print('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for s in ser:
        y=x.loc[s]
        d='― | ― | ―' if s=='基準' else f"{int(y.d_hits):+d} | {y.d_roi:+.2f}pt | {int(y.d_zero):+d}"
        print(f"| {s} | {int(y.hits)} | {y.hit_rate:.2f}% | {y.roi:.2f}% | {int(y.zero)} | {d} |")
for st in ['層','水分帯','層×水分帯']:
    x=m[(m.period.str.startswith('前向き期間'))&(m.slice_type==st)]
    print('\n###',st)
    print('| 区分 | 系列 | R | 的中（基準） | 回収率（基準） | 0頭絡み（基準） | 的中差 | 回収率差 | 0頭差 |')
    print('| --- | --- | ---: | --- | --- | --- | ---: | ---: | ---: |')
    for s in ser[1:7]:
        for _,y in x[x.series==s].iterrows():
            print(f"| {y.slice} | {s} | {int(y.races)} | {int(y.hits)}（{int(y.base_hits)}） | {y.roi:.2f}%（{y.base_roi:.2f}%） | {int(y.zero)}（{int(y.base_zero)}） | {int(y.d_hits):+d} | {y.d_roi:+.2f}pt | {int(y.d_zero):+d} |")
