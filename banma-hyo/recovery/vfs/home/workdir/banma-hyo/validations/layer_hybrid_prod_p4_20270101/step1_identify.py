#!/usr/bin/env python3
"""層別ハイブリッド（基準 H_prev_all3 ＋ 再建 P4_layer_rule）検証。入力は読み取り専用。出力はこのフォルダのみ。"""
import ast, json, sys
import numpy as np, pandas as pd
OUT = '/home/workdir/banma-hyo/validations/layer_hybrid_prod_p4_20270101/'
RB = '/home/workdir/banma-v2-rebuild/experiments/'
BENCH = '/home/workdir/banma-v2-rebuild/experiments/outputs/benchmark_H_prev_all3_race_results.csv'
RD = '/home/workdir/banma-hyo/validations/missed_horse_profile_20270101/race_dataset.csv'
STAKE = 600
LAYERS = ['≤3歳', '≥4歳平場', '重賞']

def top3(df, col='score'):
    d = df[['rid', 'umaban', col]].copy()
    d['_s'] = d[col].astype(float).fillna(-np.inf)
    d = d.sort_values(['rid', '_s', 'umaban'], ascending=[True, False, True])
    top = d.groupby('rid').head(3)
    return top.groupby('rid')['umaban'].apply(lambda s: '-'.join(map(str, sorted(int(x) for x in s)))).rename('box')

def judge_box(box, plist, t3, dh):
    b = set(int(x) for x in str(box).split('-'))
    assert len(b) == 3, box
    h, p = 0, 0.0
    for combo, yen in plist:
        if set(combo) == b:
            h = 1; p += float(yen)
    k = len(b & t3)
    z = int(k == 0 and not bool(dh))
    return h, p, z, k

R = pd.read_csv(RD)
R['pays_p'] = R['pays'].apply(ast.literal_eval)
R['t3'] = R['top3set'].apply(lambda s: set(ast.literal_eval(s)))
B = pd.read_csv(BENCH)
chk = R.merge(B, on='rid', suffixes=('', '_b'))
print('race_dataset vs benchmark rows', len(chk), 'box agree', (chk.box == chk.box_b).mean(), 'hit agree', (chk.hit == chk.hit_b).mean(), 'pay agree', np.isclose(chk.pay, chk.pay_b).mean(), 'layer agree', (chk.layer == chk.layer_b).mean())

# P4 scores
p4 = pd.read_csv(RB + 'outputs/phase4_scores.csv.gz')
p4 = p4[p4.model == 'P4_layer_rule']
p7 = pd.read_csv(RB + 'phase7/phase7_rule_scores.csv.gz')
p7 = p7[p7.model == 'P4_layer_rule']
print('p7 splits', p7.split.value_counts().to_dict())
oos_splits = ['Split3_Fold2024', 'Split3_Fold2025', 'Split3_Fold2026']
P = p4[p4.split.isin(oos_splits)].copy()
print('P4 OOS rows', len(P), 'races', P.rid.nunique(), P.date.min(), P.date.max())
# compare phase4 vs phase7 on OOS
m = P.merge(p7[p7.split.isin(oos_splits)], on=['rid', 'umaban', 'split'], suffixes=('', '_7'))
print('phase4 vs phase7 P4 OOS score maxdiff', float(np.nanmax(np.abs(m.score - m.score_7))) if len(m) else None, 'rows', len(m))
P['box_p4'] = P.rid.map(top3(P))
p4box = P.drop_duplicates('rid')[['rid', 'date', 'layer', 'split', 'box_p4']]

# 2023 H2 selection scores
S = p7[p7.split == 'Split3_Fold2024_innerSel2023H2'].copy()
S['box_p4'] = S.rid.map(top3(S))
s4box = S.drop_duplicates('rid')[['rid', 'date', 'layer', 'split', 'box_p4']]
print('2023H2 P4 races', len(s4box), s4box.date.min(), s4box.date.max(), s4box.layer.value_counts().to_dict())

def eval_boxes(df):
    out = []
    for box, pl, t3, dh in zip(df.box_eval, df.pays_p, df.t3, df.deadheat):
        out.append(judge_box(box, pl, t3, dh))
    df = df.copy()
    df['h'], df['p'], df['z'], df['k'] = zip(*out)
    return df

base_cols = ['rid', 'date', 'layer', 'year', 'half', 'band_prerace', 'box', 'hit', 'pay', 'zero', 'pays_p', 't3', 'deadheat', 'prerace_moist']
D = R[base_cols].copy()
# check stored baseline outcome equals re-judged
D['box_eval'] = D.box
J = eval_boxes(D)
print('baseline stored vs rejudged: hit', (J.h == J.hit).mean(), 'pay', np.isclose(J.p, J.pay).mean(), 'zero', (J.z == J.zero).mean())

allp4 = pd.concat([p4box, s4box])
D = D.merge(allp4[['rid', 'box_p4', 'split']], on='rid', how='left')
print('P4 box missing by year', D[D.box_p4.isna()].groupby('year').size().to_dict())
Dp = D[D.box_p4.notna()].copy()
Dp['box_eval'] = Dp.box_p4
JP = eval_boxes(Dp)
for c in ['h', 'p', 'z']:
    Dp['p4_' + c] = JP[c].values
Dp['base_h'], Dp['base_p'], Dp['base_z'] = Dp.hit, Dp.pay, Dp.zero
Dp.to_csv(OUT + 'race_level_base_p4.csv', index=False)

def met(g, h, p, z):
    n = len(g)
    if n == 0: return dict(races=0)
    P_ = g[p].values; top = np.sort(P_)[::-1][:3]
    return dict(races=n, hits=int(g[h].sum()), roi=round(P_.sum() / (n * STAKE) * 100, 2), zero=int(g[z].sum()),
                roi_ex_top3=round((P_.sum() - top.sum()) / ((n - 3) * STAKE) * 100, 2) if n > 3 else None)

F = Dp[(Dp.date >= '2024-01-01') & (Dp.date <= '2026-12-21')]
rows = []
for L in LAYERS + ['合計']:
    g = F if L == '合計' else F[F.layer == L]
    rows.append(dict(layer=L, model='基準', **met(g, 'base_h', 'base_p', 'base_z')))
    rows.append(dict(layer=L, model='P4', **met(g, 'p4_h', 'p4_p', 'p4_z')))
rep = pd.DataFrame(rows)
print(rep.to_string())
rep.to_csv(OUT + 'reproduction_oos_layers.csv', index=False)
