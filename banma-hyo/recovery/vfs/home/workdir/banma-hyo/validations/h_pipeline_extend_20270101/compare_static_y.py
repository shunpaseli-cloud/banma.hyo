#!/usr/bin/env python3
# 静的H（≤3歳）の11月8日〜12月30日を、当時の本番保存H・本番コード再現と比べ、的中・回収率を出す
import json, numpy as np, pandas as pd
from pathlib import Path
HERE = Path(__file__).resolve().parent; V = '/home/workdir/banma-hyo/validations'
S = pd.read_csv(HERE/'h_static_y_20261101_20261230.csv')
A = np.load(HERE/'horse_arrays_ext.npz'); I = pd.read_csv(HERE/'horse_index_ext.csv')
grade = pd.Series(A['X29'][:, 28], index=I.rid).groupby(level=0).first()
S['is_grade'] = S.rid.map(grade).fillna(0).astype(int)
S = S[S.date >= '2026-11-08']
C = {r['race_id']: r for r in json.load(open(HERE/'canonical_races_ext.json'))}
H = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_horse_level_h_prev_all3.csv')
rows = []
for rid, g in S.groupby('rid'):
    r = C[rid]; box = frozenset(int(u) for u in g.umaban[g.in_box == 1])
    pays = {frozenset(p['combo']): p['yen'] for p in r['trifecta_payouts']}
    h = H[H.rid == rid]; hb = frozenset(int(u) for u in h.umaban[h.in_box == 1]) if len(h) else None
    pb = None
    p = Path(f'{V}/prod_app_backtest_20270101/runs/asis/prod/{rid[:8]}/horses.csv')
    if p.exists():
        q = pd.read_csv(p); q = q[q.race_id.astype(str) == rid]
        if len(q): pb = frozenset(int(u) for u in q.umaban[q.in_box == 1])
    rows.append(dict(rid=rid, date=r['date'], month=r['date'][:7], is_grade=int(g.is_grade.iloc[0]), box='-'.join(map(str, sorted(box))),
                     hit=int(box in pays), pay=pays.get(box, 0), saved_box='-'.join(map(str, sorted(hb))) if hb else '', same_saved=(int(hb == box) if hb else np.nan),
                     overlap_saved=(len(hb & box) if hb else np.nan), saved_hit=(int(hb in pays) if hb else np.nan), saved_pay=(pays.get(hb, 0) if hb else np.nan),
                     same_prodcode=(int(pb == box) if pb else np.nan)))
R = pd.DataFrame(rows); R.to_csv(HERE/'static_y_race_level_20261108_20261230.csv', index=False)
Y = R[R.is_grade == 0]
def agg(x):
    n = len(x); m = x.same_saved.notna()
    return pd.Series(dict(races=n, hits=int(x.hit.sum()), roi=round(x.pay.sum() / (600 * n) * 100, 2), saved_races=int(m.sum()),
                          box_same_saved=f"{int(x.same_saved.sum())}/{int(m.sum())}", overlap_mean=round(x.overlap_saved.mean(), 2),
                          saved_hits=int(x.saved_hit.sum()), saved_roi=round(x.saved_pay[m].sum() / (600 * m.sum()) * 100, 2) if m.sum() else np.nan,
                          static_hits_same_races=int(x.hit[m].sum()), static_roi_same_races=round(x.pay[m].sum() / (600 * m.sum()) * 100, 2) if m.sum() else np.nan,
                          box_same_prodcode=f"{int(x.same_prodcode.sum())}/{int(x.same_prodcode.notna().sum())}"))
T = pd.concat([Y.groupby('month').apply(agg), agg(Y).to_frame('全体').T]); T.to_csv(HERE/'static_y_vs_saved_by_month.csv')
D_ = Y.groupby('date').apply(agg); D_.to_csv(HERE/'static_y_vs_saved_by_day.csv')
print(T.to_string()); print(D_[['races','hits','box_same_saved','box_same_prodcode']].to_string())
