#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""参考: 交互作用ではない馬単体履歴（h_top3_sh, h_fin_sh）と騎手単体（j_top3_sh）を同じ方法でスコア加算した場合、
および選定候補 rel_top3_sh λ=0.10 の的中差のレース単位ブートストラップ。読み取りのみ。"""
import sys, os, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'analyze_affinity.py'), encoding='utf-8').read()
# スコア加算部までを再利用（incremental AUC は除外）
cut = src.index('# ---- 追加AUC')
head = src[:src.index('# =====================================================================\n# A. 橇帯')]
mid = src[src.index('# =====================================================================\n# E. 特徴量'):cut]
ns = {}
exec(head, ns)
exec(mid, ns)
D = ns['D']; Dz = ns['Dz']; zr = ns['zr']; race_sd = ns['race_sd']; eval_scores = ns['eval_scores']; E0 = ns['E0']
LAMBDAS = ns['LAMBDAS']; PERIODS = ns['PERIODS']; agg = ns['agg']
rows = []
store = {}
for col in ['h_top3_sh', 'h_fin_sh', 'j_top3_sh', 'rel_top3_sh', 'abs_fin_sh', 'p_fin_sh']:
    z = zr(Dz, col)
    unit = dict(zip(zip(Dz.rid, Dz.umaban.astype(int)), z * race_sd[Dz.index]))
    res = {}
    for lam in LAMBDAS:
        E = E0 if lam == 0 else eval_scores({k: lam * v for k, v in unit.items()})
        res[lam] = E
        for pn in PERIODS:
            pm = E.date.map(PERIODS[pn]).values
            for L in ['3層合計', '≤3歳', '≥4歳平場', '重賞']:
                mm = pm if L == '3層合計' else pm & (E.layer == L).values
                a = agg(E, mm); b = agg(E0, mm)
                rows.append(dict(feature=col, lam=lam, period=pn, layer=L, **a, d_hits=a['hits'] - b['hits'], d_roi_pt=round(a['roi_pct'] - b['roi_pct'], 4), d_zero=a['zero'] - b['zero']))
    store[col] = res
    def key(l):
        a = agg(res[l], res[l].date.map(PERIODS['inner_val_2025']).values)
        return (a['hits'], a['roi_pct'], -abs(l), l == 0)
    best = max(LAMBDAS, key=key)
    print(col, 'chosen', best, {p: (agg(res[best], res[best].date.map(PERIODS[p]).values)['hits'], agg(res[best], res[best].date.map(PERIODS[p]).values)['roi_pct']) for p in ['inner_val_2025', 'train_2023_2025', 'test_2026', 'all_2023_2026']})
pd.DataFrame(rows).to_csv(os.path.join(HERE, 'reference_main_effect_addition_sweep.csv'), index=False, encoding='utf-8-sig')

# ブートストラップ: rel_top3_sh λ=0.10 vs baseline
rng = np.random.default_rng(20261228)
E1 = store['rel_top3_sh'][0.1]
out = []
for pn in ['inner_val_2025', 'train_2023_2025', 'test_2026', 'all_2023_2026']:
    for L in ['3層合計', '≤3歳', '≥4歳平場', '重賞']:
        pm = E0.date.map(PERIODS[pn]).values
        mm = pm if L == '3層合計' else pm & (E0.layer == L).values
        dh = (E1.hit.values - E0.hit.values)[mm]
        bs = np.array([dh[rng.integers(0, len(dh), len(dh))].sum() for _ in range(4000)])
        out.append(dict(period=pn, layer=L, races=int(mm.sum()), d_hits=int(dh.sum()), lo95=float(np.percentile(bs, 2.5)), hi95=float(np.percentile(bs, 97.5)),
                        p_two_sided=float(min(1, 2 * min((bs <= 0).mean(), (bs >= 0).mean())))))
B = pd.DataFrame(out)
B.to_csv(os.path.join(HERE, 'rel_top3_sh_bootstrap.csv'), index=False, encoding='utf-8-sig', float_format='%.4f')
print(B.round(4).to_string())
