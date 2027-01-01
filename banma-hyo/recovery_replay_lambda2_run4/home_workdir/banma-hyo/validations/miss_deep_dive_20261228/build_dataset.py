#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""外れ深掘り用データセット構築。入力は読み取り専用。発走前 point-in-time 情報のみ使用
（当日オッズ・人気・当日測定馬体重・レース後情報は特徴量に使わない）。"""
import json, hashlib
import numpy as np, pandas as pd

V = '/home/workdir/banma-hyo/validations'
OUT = f'{V}/miss_deep_dive_20261228'

S = pd.read_pickle(f'{V}/comeback_horse_factors_20261228/_starts_comeback_features.pkl')
BH = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
RL = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv', encoding='utf-8-sig')

# 5行だけ comeback キャッシュに無い出走を baseline から補完
H = BH.merge(S, on=['rid', 'umaban'], how='left', suffixes=('', '_s'), indicator=True)
print('starts', len(H), 'missing feature rows', int((H._merge == 'left_only').sum()))
H = H.drop(columns=['_merge'])
for c in ['score_s', 'finish_s', 'layer_ja', 'date_s']:
    if c in H.columns: H = H.drop(columns=[c])
H['race_no'] = H.rid.str.split('-R').str[1].astype(int)
H['year'] = H.date.str[:4].astype(int)

# レース内モデル順位（baseline スコア降順・同点は馬番昇順）と BOX
H = H.sort_values(['rid', 'score', 'umaban'], ascending=[True, False, True]).reset_index(drop=True)
H['rank'] = H.groupby('rid').cumcount() + 1
boxmap = RL.set_index('rid').box
H['in_box'] = [int(u) in [int(x) for x in str(boxmap[r]).split('-')] for r, u in zip(H.rid, H.umaban)]
# placed: 払戻対象3着内（同着含む）
placedmap = RL.set_index('rid').placed
H['placed'] = [int(u) in [int(x) for x in str(placedmap[r]).split('-')] for r, u in zip(H.rid, H.umaban)]
chk = H[H.in_box].groupby('rid').size()
assert (chk == 3).all(), chk[chk != 3]

# past_form（本番推奨ゲート用）: 当該 rid より前（同日先行レース含む）の完走のみ、finScore=1-(f-1)/max(n-1,1) の平均
H = H.sort_values(['horse', 'rid']).reset_index(drop=True)
pf = np.full(len(H), np.nan); pfn = np.zeros(len(H), int)
fin = H.finish.values; fld = H.field.values
for name, idx in H.groupby('horse', sort=False).indices.items():
    vals = []
    for i in idx:
        if vals:
            pf[i] = float(np.mean(vals)); pfn[i] = len(vals)
        f, n = fin[i], fld[i]
        if np.isfinite(f) and f >= 1 and np.isfinite(n) and n >= 1:
            vals.append(1 - (f - 1) / max(n - 1, 1))
H['past_form'] = pf; H['pf_n'] = pfn

# 検証: ≤3歳の設計行列 x[12] と一致するか
P = np.load(f'{V}/feature29_importance_20261227/_wf_models.npz', allow_pickle=True)
IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
IDX['x12'] = P['design'][:, 12]; IDX['x11'] = P['design'][:, 11]
Y = IDX[(IDX.layer == 'Y') & (IDX.date >= '2023-01-02')]
m = H.merge(Y[['rid', 'u', 'x12', 'x11']], left_on=['rid', 'umaban'], right_on=['rid', 'u'], how='inner')
rec = m.past_form.fillna(0.5)
print('pf check rows', len(m), 'max abs diff', float((rec - m.x12).abs().max()), 'corr', float(np.corrcoef(rec, m.x12)[0, 1]))
print(m[['rid', 'horse', 'past_form', 'x12', 'pf_n', 'x11']].sample(6, random_state=2).to_string())

H.to_pickle(f'{OUT}/_horses.pkl')
RL.to_pickle(f'{OUT}/_races.pkl')
print('saved', H.shape)
