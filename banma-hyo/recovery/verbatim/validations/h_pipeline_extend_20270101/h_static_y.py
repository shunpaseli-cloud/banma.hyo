#!/usr/bin/env python3
# ≤3歳 H_prev_all3 の静的版（再学習なし）。11月7日時点の日次モデル（通常/雨/高水分）の係数で凍結し、延長した特徴量に当てる。
# 検査A: kit 期間の Y 行で、延長パイプラインの36列設計行（前走馬体重置換込み）が凍結データ（_wf_models.npz design + _wf_prev_jkhist.npz の馬体重3列）と一致するか
# 検査B: kit 期間は各行の元モデルを延長版設計行に当て、保存済み H（_horse_level_h_prev_all3.csv）と馬ごとスコア・BOX一致を見る
# 本体: 11月8日以降の Y レースを、水分=朝（S1、無ければ前開催日最終）・凍結係数で採点
import os, sys, json, collections, unicodedata
import numpy as np, pandas as pd
from pathlib import Path
HERE = Path(__file__).resolve().parent
V = '/home/workdir/banma-hyo/validations'
P2 = np.load(f'{V}/feature29_importance_20261227/_wf_models.npz', allow_pickle=True)
PP = np.load(f'{V}/retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz', allow_pickle=True)
n0 = len(P2['raw'])
LOWJ = {'中山直樹', '松本秀克', '村上章'}
CAN = json.load(open(HERE/'canonical_races_ext.json'))
KEYM = {(r['race_id'], int(e['umaban'])): unicodedata.normalize('NFKC', e['name'])+'|'+str(e['birth_date']) for r in CAN for e in r['entries']}
JK = {(r['race_id'], int(e['umaban'])): e['jockey'] for r in CAN for e in r['entries']}
MS = np.load(HERE/'moisture_sources_ext.npz'); MORN = MS['MORN']
def design(suf):
    A = np.load(HERE/f'horse_arrays_ext{suf}.npz'); I = pd.read_csv(HERE/f'horse_index_ext{suf}.csv')
    X0 = np.hstack([A['X29'], A['Xex']]); rid = I.rid.values; date = I.date.values.astype(str)
    keys = np.array([KEYM[(r, int(u))] for r, u in zip(rid, I.u.values)])
    # 前走馬体重: 学習用の全行（ext 非朝版の当日馬体重＝公式計量値、過去開催日のみ）
    bw = np.load(HERE/'horse_arrays_ext.npz')['X29'][:, 2]
    prev = np.full(len(bw), np.nan); by = collections.defaultdict(list)
    for i in np.lexsort((rid, date)): by[keys[i]].append(i)
    for k, rows in by.items():
        for t, i in enumerate(rows):
            for s in range(t - 1, -1, -1):
                j = rows[s]
                if date[j] < date[i] and np.isfinite(bw[j]) and bw[j] > 0: prev[i] = bw[j]; break
    XH = X0.copy(); XH[:, 2] = prev; XH[:, 13] = XH[:, 0] * prev; XH[:, 15] = prev * XH[:, 1]
    return XH, I, A
def apply(m, x):
    hi = P2['kind'][m] == 'hi'; w = 72 if hi else 36
    xx = np.concatenate([x, x]) if hi else x
    mu = P2['mu'][m, :w]; sd = np.maximum(P2['sd'][m, :w], 1e-9); b = P2['b'][m]
    return b[0] + (b[1:w + 1] * ((np.where(np.isnan(xx), mu, xx) - mu) / sd)).sum()
def finalize(df):
    df = df.copy()
    df['pen'] = np.where(df.mem == 1, 0.0, 0.05 * np.minimum(np.nan_to_num(df.hs, nan=0.0), 3.0))
    df['s0'] = np.maximum(df.raw, 0.001) - df.pen
    df['lowj'] = df.jockey.isin(LOWJ) & (df.mem == 0)
    sd = df.groupby('rid').s0.transform(lambda s: float(np.std(s)))
    df['score'] = df.s0 - np.where(df.lowj, 0.05 * sd, 0.0)
    ib = []
    for r_, g in df.groupby('rid', sort=False):
        o = g.sort_values(['score', 'umaban'], ascending=[False, True])
        order = list(o.umaban[o.mem == 1]) + list(o.umaban[o.mem != 1])
        top = set(order[:3]); ib += [(r_, u, int(u in top)) for u in g.umaban]
    m = {(a, b): c for a, b, c in ib}
    df['in_box'] = [m[(a, b)] for a, b in zip(df.rid, df.umaban)]
    return df
# ---------- 検査A・B（LAG版＝凍結kitと同じ水分） ----------
XH, I, A = design('')
ymask_old = np.where(P2['model_of_row'] >= 0)[0]
XD = P2['design'][:, :36].astype(float).copy()
for j in (2, 13, 15): XD[:, j] = PP['design'][:, j]
a_eq = np.isclose(np.nan_to_num(XH[ymask_old], nan=-9e9), np.nan_to_num(XD[ymask_old], nan=-9e9), rtol=0, atol=1e-9)
rowok = a_eq.all(1)
chkA = pd.DataFrame(dict(rid=I.rid.values[ymask_old], date=I.date.values[ymask_old], ok=rowok))
raw_chk = np.array([apply(P2['model_of_row'][i], XH[i]) for i in ymask_old])
dfB = pd.DataFrame(dict(rid=I.rid.values[ymask_old], date=I.date.values[ymask_old], umaban=I.u.values[ymask_old], raw=raw_chk, mem=A['mem'][ymask_old], hs=A['X29'][ymask_old, 24],
                        jockey=[JK[(r, int(u))] for r, u in zip(I.rid.values[ymask_old], I.u.values[ymask_old])]))
dfB = finalize(dfB)
H = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_horse_level_h_prev_all3.csv')
mB = dfB.merge(H[['rid', 'umaban', 'score', 'in_box']].rename(columns={'score': 'h_score', 'in_box': 'h_in_box'}), on=['rid', 'umaban'], how='inner')
mB['score_eq'] = np.isclose(mB.score, mB.h_score, rtol=0, atol=1e-9)
rb = mB.groupby(['date', 'rid']).apply(lambda g: pd.Series(dict(score_all=g.score_eq.all(), box_same=int(set(g.umaban[g.in_box == 1]) == set(g.umaban[g.h_in_box == 1])), maxdiff=float((g.score - g.h_score).abs().max())))).reset_index()
last_days = sorted(rb.date.unique())[-8:]
per_day = rb[rb.date.isin(last_days)].groupby('date').agg(races=('rid', 'size'), score_all=('score_all', 'sum'), box_same=('box_same', 'sum'), maxdiff=('maxdiff', 'max')).reset_index()
featA_day = chkA[chkA.date.isin(last_days)].groupby('date').ok.agg(['size', 'sum']).reset_index().rename(columns={'size': 'horses', 'sum': 'feature_rows_equal'})
per_day = per_day.merge(featA_day, on='date')
per_day.to_csv(HERE/'check_kit_last_days.csv', index=False)
summary = dict(feature_rows_equal=f'{int(rowok.sum())}/{len(rowok)}', horses_compared=len(mB), horse_score_equal=f'{int(mB.score_eq.sum())}/{len(mB)}',
               races=len(rb), box_same=f'{int(rb.box_same.sum())}/{len(rb)}', max_abs_diff=float(mB.eval('abs(score-h_score)').max()))
print('CHECK', json.dumps(summary, ensure_ascii=False)); print(per_day.to_string(index=False))
# ---------- 凍結モデル ----------
dates_old = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv').date.values
mor = P2['model_of_row']; last = {}
for i in np.where(mor >= 0)[0]:
    k = P2['kind'][mor[i]]
    if k not in last or dates_old[i] > last[k][0] or (dates_old[i] == last[k][0]): last[k] = (dates_old[i], int(mor[i]))
print('frozen models', last)
# ---------- 本体（朝の水分版） ----------
XHm, Im, Am = design('_morn')
sel = np.where((Im.layer.values == 'Y') & (Im.date.values >= '2026-11-01'))[0]
kind = np.where(MORN[sel] >= 3.0, 'hi', np.where(MORN[sel] >= 1.8, 'r', 'n'))
raw = np.array([apply(last[k][1], XHm[i]) for k, i in zip(kind, sel)])
out = pd.DataFrame(dict(rid=Im.rid.values[sel], date=Im.date.values[sel], umaban=Im.u.values[sel], model=kind, moist_morning=MORN[sel], raw=raw, mem=Am['mem'][sel],
                        hs=Am['X29'][sel, 24], jockey=[JK[(r, int(u))] for r, u in zip(Im.rid.values[sel], Im.u.values[sel])]))
out = finalize(out)
out.to_csv(HERE/'h_static_y_20261101_20261230.csv', index=False)
print('static Y rows', len(out), 'races', out.rid.nunique(), out.date.min(), out.date.max(), out.model.value_counts().to_dict())
json.dump(dict(summary=summary, frozen={k: dict(date=v[0], model_id=v[1]) for k, v in last.items()}), open(HERE/'check_summary_y.json', 'w'), ensure_ascii=False, indent=1)
