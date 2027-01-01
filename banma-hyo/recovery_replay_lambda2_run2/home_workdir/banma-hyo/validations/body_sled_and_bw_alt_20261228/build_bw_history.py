#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""各行について、同じ馬の「当該レース日より前（strict <）」の公式レース結果の当日計量馬体重履歴から
prev_bw / last3平均 / ewma5 / last3中央値 / 全走中央値 を構築する。読み取り専用入力。"""
import json, collections
import numpy as np, pandas as pd

IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
P2 = np.load('/home/workdir/banma-hyo/validations/feature29_importance_20261227/_wf_models.npz', allow_pickle=True)
PP = np.load('/home/workdir/banma-hyo/validations/retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz', allow_pickle=True)
XD = P2['design'][:, :36].astype(float)
XP = PP['design'][:, :36].astype(float)

def horse_keys():
    uni = json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'))
    key = {(r['rid'], int(h['no'])): h for r in uni for h in r['horses']}
    keys = np.array([key[(r, int(u))]['key'] for r, u in zip(IDX.rid, IDX.u)], dtype=object)
    age = np.array([key[(r, int(u))].get('age', np.nan) for r, u in zip(IDX.rid, IDX.u)], dtype=float)
    sex = np.array([key[(r, int(u))].get('sex', '') for r, u in zip(IDX.rid, IDX.u)], dtype=object)
    return keys, age, sex

def histories():
    keys, age, sex = horse_keys()
    bw = XD[:, 2]
    dates = IDX.date.values
    n = len(bw)
    H = [None] * n
    order = np.lexsort((IDX.rid.values, dates))
    by = collections.defaultdict(list)
    for i in order: by[keys[i]].append(i)
    for k, rows in by.items():
        for t, i in enumerate(rows):
            hist = []  # most recent first
            for s in range(t - 1, -1, -1):
                j = rows[s]
                if dates[j] < dates[i] and np.isfinite(bw[j]) and bw[j] > 0:
                    hist.append((dates[j], bw[j]))
            H[i] = hist
    return H, keys, age, sex

def summarize(H, decay=0.6):
    n = len(H)
    out = {k: np.full(n, np.nan) for k in ['prev_bw', 'bw_last3_mean', 'bw_ewma5', 'bw_last3_median', 'bw_all_median']}
    nhist = np.zeros(n, int)
    for i, h in enumerate(H):
        if not h: continue
        v = np.array([x[1] for x in h], float)
        nhist[i] = len(v)
        out['prev_bw'][i] = v[0]
        out['bw_last3_mean'][i] = v[:3].mean()
        out['bw_last3_median'][i] = np.median(v[:3])
        out['bw_all_median'][i] = np.median(v)
        w = decay ** np.arange(min(5, len(v)))
        out['bw_ewma5'][i] = float((w * v[:5]).sum() / w.sum())
    return out, nhist

if __name__ == '__main__':
    H, keys, age, sex = histories()
    S, nh = summarize(H)
    # leak check
    for i, h in enumerate(H):
        for d, _ in h:
            assert d < IDX.date.values[i]
    m = P2['model_of_row'] >= 0
    same = np.isclose(np.nan_to_num(S['prev_bw'], nan=-1), np.nan_to_num(XP[:, 2], nan=-1))
    print('prev match all rows', same.mean(), 'modeled', same[m].mean(), 'mismatch modeled', (~same[m]).sum())
    for k, v in S.items():
        print(k, 'missing modeled', int(np.isnan(v[m]).sum()), round(float(np.nanmean(v[m])), 2), round(float(np.nanstd(v[m])), 2))
    print('nhist dist modeled', np.bincount(np.minimum(nh[m], 6)))
    print('age match design', np.mean(age[m] == XD[m, 3]), 'sex vals', collections.Counter(sex[m]))
