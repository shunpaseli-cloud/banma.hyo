# -*- coding: utf-8 -*-
"""影(a) ≥4歳平場 H2M＋専用特徴量の減点のみ（H2M+ALL_minus）を、静的Hの≥4歳スコア（ラムダ2: O_H50＋class_up）の上に載せる共通部品。
係数は frozen_2027.json（validations/age4flat_h2m_minus_shadow_20270101/freeze_2027.py、検証と同じ規則で2027年用に固定。2026年分の再現は最大差1e-15）。
- 専用特徴量14個は feats_a4.py（検証の build_features.py の移植。2026年3〜10月の≥4歳平場で各特徴量の一致を確認済み）
- 減点のみ: d_feat = min((z特徴量・w)/max(a,0.1), 0)
- H2M: 2019〜2021年走歴のリッジ補正を単位化し 0.5×min(·,0)
- BOX: Plackett-Luce の3頭（検証と同じく、レース内z化したスコア＋補正に対して計算。補正0ならラムダ2のBOXと同じになるかを別途記録）
"""
import json, itertools, unicodedata, pathlib
import numpy as np, pandas as pd
HERE = pathlib.Path(__file__).resolve().parent
import sys; sys.path.insert(0, str(HERE))
import feats_a4 as FA
FZ = json.load(open(HERE / 'frozen_2027.json'))
N = FA.N
_H19 = pd.read_csv(HERE / 'h19_by_horse.csv'); H19 = {N(h): (s, r, b) for h, s, r, b in zip(_H19.horse, _H19.h19_starts, _H19.h19_top3_rate, _H19.h19_best_time)}
_C = {n: list(itertools.combinations(range(n), 3)) for n in range(3, 19)}; _P = list(itertools.permutations(range(3)))
MEM = N('メムロボブサップ')
def plbox(u, must=None):
    u = np.asarray(u, float); p = np.exp(u - u.max()); p /= p.sum(); best = None
    for c in _C[len(u)]:
        if must is not None and must not in c: continue
        t = 0.0
        for a, b, cc in _P:
            i, j, k = c[a], c[b], c[cc]; t += p[i] * p[j] / max(1 - p[i], 1e-12) * p[k] / max(1 - p[i] - p[j], 1e-12)
        if best is None or t > best[0]: best = (t, c)
    return best[1]
def zsc(s):
    s = np.asarray(s, float); sd = s.std(); return (s - s.mean()) / sd if sd > 1e-12 else np.zeros_like(s)
def h2m_delta(names, scheme):
    M = FZ['h2m']['models'][scheme]; mu, sd, b = np.array(M['mu']), np.array(M['sd']), np.array(M['b'])
    v = np.array([H19.get(N(n), (0.0, np.nan, np.nan)) for n in names], float)
    cols = []
    for j in range(3):
        s = pd.Series(v[:, j]); m, st = s.mean(), s.std()
        z = ((s - m) / st) if (np.isfinite(st) and st > 1e-12) else s * 0.0
        z = z.to_numpy(float); cols.append(np.nan_to_num(z))
        if j > 0: cols.append(np.isnan(z).astype(float))
    X = np.column_stack(cols)                       # h19_starts, top3_rate, top3_rate_miss, best_time, best_time_miss
    d = X @ (b[2:] / sd[1:])                        # pred(全部) − pred(zb のみ)
    return FZ['h2m']['scale'] * np.minimum(d / M['norm_sd'], 0.0)
def feat_delta(F, scheme):
    P = FZ['pl'][scheme]; w = np.array([P['w'][f] for f in FA.FEATS]); a = max(P['a'], 0.1)
    return np.minimum(FA.zmat(F) @ w / a, 0.0)
def race_shadow(hist, date, race_name, entries, scores, moist):
    """entries: [dict(umaban,name,age,sled_weight)], scores: dict umaban->静的Hスコア。返り値 dict"""
    ents = [e for e in entries if int(e['umaban']) in scores]
    ents.sort(key=lambda e: int(e['umaban']))
    u = [int(e['umaban']) for e in ents]; names = [e['name'] for e in ents]
    F = hist.features(date, race_name, ents, moist)
    z = zsc([scores[x] for x in u]); mi = next((i for i, n in enumerate(names) if N(n) == MEM), None)
    out = dict(umaban=u, names=names, z=z, feats=F, base_box=sorted(u[i] for i in plbox(z, mi)))
    for sc, tag in [('expanding', 'exp'), ('rolling_1y', 'roll')]:
        dh = h2m_delta(names, sc); df = feat_delta(F, sc); d = dh + df
        out[f'd_h2m_{tag}'] = dh; out[f'd_feat_{tag}'] = df
        out[f'box_{tag}'] = sorted(u[i] for i in plbox(z + d, mi))
    return out
