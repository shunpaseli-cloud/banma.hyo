#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4e 特徴量リーク検査の比較: 各 D について cut_D（D より前のデータ＋D の出走表項目）と full（全期間）を、D 当日の馬ごとに比べる。
出力: v4e_feature_diff_by_date.csv, v4e_feature_diff_summary.csv（新規のみ）"""
import os, json
import numpy as np, pandas as pd
BASE = '/home/workdir/banma-hyo/validations/leak_check_20270101'
SRC = '/home/workdir/banma-hyo/validations/baseline_backfill_2019_2022_lambda2'
R = pd.read_pickle(f'{SRC}/A_races.pkl').set_index('rid'); R['date'] = R.date.astype(str)
dates = json.load(open(f'{BASE}/sample_dates.json'))['dates']
F = pd.read_pickle(f'{BASE}/work/v4e/full/B_feat_v5mb_a22.pkl')
F['date'] = F.rid.map(R.date)
NONFEAT = {'rid', 'umaban', 'key', 'name', 'finish', 'dnf', 'date'}
rows = []
done = []
for D in dates:
    p = f'{BASE}/work/v4e/cut_{D}/B_feat_v5mb_a22.pkl'
    if not os.path.exists(p): continue
    done.append(D)
    C = pd.read_pickle(p); C['date'] = C.rid.map(R.date)
    C = C[C.date == D]; Fd = F[F.date == D]
    M = C.merge(Fd, on=['rid', 'umaban'], suffixes=('_c', '_f'))
    assert len(M) == len(Fd), (D, len(M), len(Fd))
    rno = M.rid.str[-2:].astype(int)
    for c in F.columns:
        if c in NONFEAT: continue
        x = M[c + '_c']; y = M[c + '_f']
        if pd.api.types.is_numeric_dtype(y):
            d = ~np.isclose(x.astype(float), y.astype(float), equal_nan=True, rtol=0, atol=1e-12)
        else:
            d = x.astype(str) != y.astype(str)
        rows.append(dict(D=D, year=D[:4], feature=c, rows=len(M), diff=int(d.sum()), diff_R1=int((d & (rno == 1)).sum()), diff_R2plus=int((d & (rno >= 2)).sum())))
    # finish 列（結果そのもの。特徴量ではない）も記録
    d = ~np.isclose(M.finish_c.astype(float), M.finish_f.astype(float), equal_nan=True)
    rows.append(dict(D=D, year=D[:4], feature='(結果列) finish', rows=len(M), diff=int(d.sum()), diff_R1=int((d & (rno == 1)).sum()), diff_R2plus=int((d & (rno >= 2)).sum())))
T = pd.DataFrame(rows)
for p in ['v4e_feature_diff_by_date.csv', 'v4e_feature_diff_summary.csv']:
    if os.path.exists(f'{BASE}/{p}'): raise SystemExit(p + ' は既にある')
T.to_csv(f'{BASE}/v4e_feature_diff_by_date.csv', index=False, encoding='utf-8-sig')
S = T.groupby('feature').agg(dates=('D', 'nunique'), rows=('rows', 'sum'), diff=('diff', 'sum'), diff_R1=('diff_R1', 'sum'), diff_R2plus=('diff_R2plus', 'sum'), dates_with_diff=('diff', lambda s: int((s > 0).sum()))).reset_index()
S = S.sort_values('diff', ascending=False)
S.to_csv(f'{BASE}/v4e_feature_diff_summary.csv', index=False, encoding='utf-8-sig')
print('dates compared', len(done))
print(S[S['diff'] > 0].to_string(index=False))
