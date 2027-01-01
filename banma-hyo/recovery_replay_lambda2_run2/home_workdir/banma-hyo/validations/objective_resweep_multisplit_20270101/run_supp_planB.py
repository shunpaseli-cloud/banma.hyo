#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""補助: BOXだけ残る候補空間（moisture_planB_deep_dive_20261228/race_boxes_by_candidate.csv、約130候補）で
的中優先・複合0.5・Top-3内包含数・標準化複合を同じ分割で比較。PL/NDCG は馬スコアが無く計算不能。入力は読み取り専用。"""
import os, json, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
V = '/home/workdir/banma-hyo/validations'
def out(n):
    p = os.path.join(HERE, n); assert not os.path.exists(p), p; return p
STAKE = 600
RB = pd.read_csv(f'{V}/moisture_planB_deep_dive_20261228/race_boxes_by_candidate.csv')
BR = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
RB = RB.set_index('rid').reindex(BR.rid).reset_index()
assert (RB.date.values == BR.date.values).all()
names = [c[5:] for c in RB.columns if c.startswith('box__')]
top3 = [set(json.loads(s)) for s in BR.top3set.values]
def inc_of(col):
    return np.array([len(set(int(v) for v in str(b).split('-')) & t) for b, t in zip(RB[col].values, top3)])
M = {n: dict(hit=RB[f'hit__{n}'].values.astype(float), pay=RB[f'pay__{n}'].values.astype(float), zero=RB[f'zero__{n}'].values.astype(float), inc=inc_of(f'box__{n}')) for n in names}
b = M['baseline_H_prev_all3']
assert int(b['hit'].sum()) == 456 and int(b['zero'].sum()) == 691
half = BR.date.map(lambda d: f'{d[:4]}H{1 if d[5:7] <= "06" else 2}').values
HALVES = sorted(set(half))
def win(hs):
    m = np.isin(half, hs); n = m.sum()
    d = {k: np.array([M[c][k][m].sum() for c in names]) for k in ['hit', 'pay', 'zero', 'inc']}
    d['roi'] = d['pay'] / (n * STAKE) * 100; d['rate'] = d['hit'] / n * 100; d['zrate'] = d['zero'] / n * 100; d['n'] = n
    return d
def z(v): s = v.std(); return (v - v.mean()) / s if s > 0 else v * 0
OBJ = {'hits': lambda d: d['hit'] + 1e-4 * d['roi'], 'comp05': lambda d: d['hit'] + 0.5 * d['roi'], 'top3inc': lambda d: d['inc'].astype(float),
       'zmix': lambda d: z(d['rate']) + z(d['roi']) - z(d['zrate'])}
def pick(d, ob):
    s = OBJ[ob](d)
    return max(range(len(names)), key=lambda c: (round(float(s[c]), 9), d['hit'][c], round(d['roi'][c], 6), -d['zero'][c], -c))
rows = []; con = {}
for sch in ['expanding', 'rolling_1y', 'rolling_1.5y']:
    for i in range(2, len(HALVES)):
        if sch == 'rolling_1.5y' and i < 3: continue
        sel = HALVES[:i] if sch == 'expanding' else HALVES[i - (2 if sch == 'rolling_1y' else 3):i]
        ev = HALVES[i]; ds = win(sel); m = half == ev
        cur = pick(ds, 'hits')
        for ob in OBJ:
            c = pick(ds, ob); r = M[names[c]]; rc = M[names[cur]]
            rows.append(dict(scheme=sch, eval_half=ev, objective=ob, selected=names[c], eval_hits=int(r['hit'][m].sum()),
                             eval_roi=round(r['pay'][m].sum() / (m.sum() * STAKE) * 100, 2), eval_zero=int(r['zero'][m].sum()),
                             d_hits_vs_cur=int(r['hit'][m].sum() - rc['hit'][m].sum()), d_roi_vs_cur=round((r['pay'][m].sum() - rc['pay'][m].sum()) / (m.sum() * STAKE) * 100, 2),
                             roi_leaning_in_sel=bool(ds['hit'][c] < ds['hit'][cur] and ds['roi'][c] > ds['roi'][cur])))
            a = con.setdefault((sch, ob), dict(n=0, hit=0, pay=0.0, zero=0, bh=0, bp=0.0, bz=0, sel=[]))
            a['n'] += m.sum(); a['hit'] += r['hit'][m].sum(); a['pay'] += r['pay'][m].sum(); a['zero'] += r['zero'][m].sum()
            a['bh'] += b['hit'][m].sum(); a['bp'] += b['pay'][m].sum(); a['bz'] += b['zero'][m].sum(); a['sel'].append(names[c])
pd.DataFrame(rows).to_csv(out('supp_planB_selections_by_cut.csv'), index=False, encoding='utf-8-sig')
C = []
for (sch, ob), a in con.items():
    C.append(dict(scheme=sch, objective=ob, races=int(a['n']), hits=int(a['hit']), rate=round(a['hit'] / a['n'] * 100, 2), roi=round(a['pay'] / (a['n'] * STAKE) * 100, 2), zero=int(a['zero']),
                  base_hits=int(a['bh']), base_roi=round(a['bp'] / (a['n'] * STAKE) * 100, 2), base_zero=int(a['bz']), n_distinct=len(set(a['sel'])), seq=' → '.join(a['sel'])))
C = pd.DataFrame(C); C.to_csv(out('supp_planB_concat.csv'), index=False, encoding='utf-8-sig')
pd.set_option('display.width', 250); pd.set_option('display.max_colwidth', 160)
print(len(names), 'candidates'); print(C.to_string())
