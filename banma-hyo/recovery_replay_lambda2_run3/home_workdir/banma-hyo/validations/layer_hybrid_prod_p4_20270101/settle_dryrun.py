#!/usr/bin/env python3
"""試運転（12月28日〜30日）の答え合わせ。結果は data_ro/results_20261228_20261230.csv（レース後の確定情報、答え合わせ専用）。"""
import pandas as pd, numpy as np, json
OUT = '/home/workdir/banma-hyo/validations/layer_hybrid_prod_p4_20270101/'
res = pd.read_csv('/home/workdir/banma-v2-rebuild/data_ro/results_20261228_20261230.csv', encoding='utf-8-sig')
rows = []
for ymd in ['20261228', '20261229', '20261230']:
    b = pd.read_csv(OUT + f'shadow_out/{ymd}/boxes.csv', encoding='utf-8-sig')
    for r in b.itertuples():
        g = res[res.rid == r.rid]
        pays = {}
        for combo, yen in zip(g.trifecta_combo, g.trifecta_yen_per_100):
            if isinstance(combo, str):
                pays[frozenset(int(x) for x in combo.split('-'))] = float(yen)
        top3 = set(g.loc[g.finish <= 3, 'umaban'].astype(int))
        dh = bool((g.finish <= 3).sum() > 3)
        rec = dict(rid=r.rid, date=g.date.iloc[0], layer=r.layer, source=r.source)
        for name, box in [('prod', r.prod_box), ('p4', r.p4_box), ('hybrid', r.hybrid_box)]:
            bs = frozenset(int(x) for x in str(box).split('-'))
            rec[name + '_box'] = box
            rec[name + '_hit'] = int(bs in pays)
            rec[name + '_pay'] = float(pays.get(bs, 0.0))
            rec[name + '_zero'] = int(len(bs & top3) == 0 and not dh)
        rec['trifecta'] = ';'.join('-'.join(map(str, sorted(k))) + f':{int(v)}' for k, v in pays.items())
        rows.append(rec)
T = pd.DataFrame(rows)
T.to_csv(OUT + 'shadow_dryrun_settled_20261228_30.csv', index=False)
out = []
for scope, gg in [('全体', T)] + [(L, T[T.layer == L]) for L in ['≤3歳', '≥4歳平場', '重賞']]:
    for name in ['prod', 'p4', 'hybrid']:
        n = len(gg)
        out.append(dict(scope=scope, model={'prod': '本番アプリ', 'p4': '再建P4', 'hybrid': 'ハイブリッド'}[name], races=n,
                        hits=int(gg[name + '_hit'].sum()), roi=round(gg[name + '_pay'].sum() / (n * 600) * 100, 2) if n else None,
                        zero=int(gg[name + '_zero'].sum())))
S = pd.DataFrame(out)
S.to_csv(OUT + 'shadow_dryrun_summary_20261228_30.csv', index=False)
pd.set_option('display.width', 200)
print(S.to_string())
print(T[['rid', 'layer', 'source', 'prod_box', 'p4_box', 'hybrid_box', 'prod_hit', 'hybrid_hit', 'prod_pay', 'hybrid_pay', 'trifecta']].to_string())
# 再建の前向き評価ファイルとの照合
fv = pd.read_csv('/home/workdir/banma-v2-rebuild/experiments/outputs/forward_vs_prod_published_races_20261228_30.csv', encoding='utf-8-sig')
fv = fv[fv.model == 'P4'][['rid', 'box', 'hit']]
c = T.merge(fv, on='rid')
print('P4 box agree with rebuild forward file', (c.p4_box.map(lambda s: '-'.join(sorted(s.split('-'), key=int))) == c.box.map(lambda s: '-'.join(sorted(str(s).split('-'), key=int)))).sum(), '/', len(c), 'hit agree', (c.p4_hit == c.hit).sum())
