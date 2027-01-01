#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""対戦歴特徴量の point-in-time 計算。
過去レースの条件: past_race_date < current_race_date（同日レースは使わない）かつ past_race_id < current_race_id。
直接対決 = 過去の同一レースで両馬とも数値着順がある（finished）場合のみ。取消・除外・競走中止・失格は除外。
対象: 評価 6,979R（〜2026年12月21日）＋ 2026年12月28日の全12R（挙動確認用）。
"""
import json
import numpy as np, pandas as pd

V = '/home/workdir/banma-hyo/validations'
OUT = f'{V}/h2h_feature_trial_20261228'
HALF_LIFE = 180.0
K_SHRINK = 2.0
TIME_CLIP = 30.0
SLED_COEF = 0.01   # 斤量差 10kg あたり着順差（頭数正規化）0.1 を補正

A = pd.read_pickle(f'{OUT}/history_starts.pkl')
A = A[A.horse.notna()].copy()
A['ok'] = (A.status == 'finished') & A.finish.notna()
A.loc[A.time <= 0, 'time'] = np.nan

rep = pd.read_csv(f'{V}/jockey_penalty_prod_20261227/replay_horse_scores.csv', encoding='utf-8-sig')
rides = pd.read_csv(f'{V}/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
sled_r = {(r, int(u)): s for r, u, s in zip(rides.race_id, rides.umaban, rides.sled)}
T = rep[['race_id', 'date', 'layer', 'umaban', 'horse', 'finish']].rename(columns={'race_id': 'rid'}).copy()
T['sled_now'] = [sled_r.get((r, int(u)), np.nan) for r, u in zip(T.rid, T.umaban)]
T['target'] = 'eval'
inp = json.load(open(f'{V}/pred_20261228_draft/races_20261228_input.json'))
rows = []
for rc in inp:
    for e in rc['entries']:
        rows.append(dict(rid=rc['race_id'], date=rc['race_date'], layer=None, umaban=e['umaban'], horse=e['name'], finish=np.nan,
                         sled_now=e.get('sled_weight'), target='dec28'))
D28 = pd.DataFrame(rows)
T = pd.concat([T, D28], ignore_index=True)
sl_hist = {(r, int(u)): s for r, u, s in zip(A.rid, A.umaban, A.sled) if pd.notna(u)}
T['sled_now'] = [s if pd.notna(s) else sl_hist.get((r, int(u)), np.nan) for s, r, u in zip(T.sled_now, T.rid, T.umaban)]
print('sled_now missing', int(T.sled_now.isna().sum()))

A = A.sort_values(['date', 'rid', 'umaban'])
hist_by_date = {d: g for d, g in A.groupby('date', sort=True)}
hist_dates = sorted(hist_by_date)
pair = {}

def add_day(d):
    g = hist_by_date[d]
    for rid, gg in g.groupby('rid'):
        gg = gg[gg.ok]
        recs = list(zip(gg.horse, gg.finish, gg.time, gg.sled, gg.field))
        for i in range(len(recs)):
            for j in range(i + 1, len(recs)):
                a, b = recs[i], recs[j]
                if a[0] == b[0]:
                    continue
                key = (a[0], b[0]) if a[0] < b[0] else (b[0], a[0])
                if a[0] < b[0]:
                    rec = (d, rid, a[1], b[1], a[2], b[2], a[3], b[3], a[4])
                else:
                    rec = (d, rid, b[1], a[1], b[2], a[2], b[3], a[3], a[4])
                pair.setdefault(key, []).append(rec)

def d2o(s):
    return pd.Timestamp(s).toordinal()

out = []
ptr = 0
T = T.sort_values(['date', 'rid', 'umaban'])
for date, day in T.groupby('date', sort=True):
    while ptr < len(hist_dates) and hist_dates[ptr] < date:
        add_day(hist_dates[ptr]); ptr += 1
    cur_ord = d2o(date)
    for rid, g in day.groupby('rid', sort=True):
        horses = list(g.horse); n = len(horses)
        sled_now = dict(zip(g.horse, g.sled_now))
        acc = {h: dict(meet=0, opp=0, wins=0.0, rd=0.0, tn=0, td=0.0, rw=0.0, rwin=0.0, rrd=0.0,
                       m_meet=0, m_wins=0.0, m_rd=0.0, adj=0.0, adjn=0, maxpair=0) for h in horses}
        npairs_any = 0; npairs_multi = 0; total_meet = 0
        for i in range(n):
            for j in range(i + 1, n):
                h1, h2 = horses[i], horses[j]
                if h1 == h2:
                    continue
                key = (h1, h2) if h1 < h2 else (h2, h1)
                recs = [r for r in pair.get(key, []) if r[0] < date and r[1] < rid]
                if not recs:
                    continue
                npairs_any += 1; total_meet += len(recs)
                multi = len(recs) >= 2
                if multi:
                    npairs_multi += 1
                for h, o in ((h1, h2), (h2, h1)):
                    a = acc[h]; a['opp'] += 1; a['maxpair'] = max(a['maxpair'], len(recs))
                    for (pd_, prid, fa, fb, ta, tb, sa, sb, fld) in recs:
                        if h == key[0]:
                            mf, of, mt, ot, ms, os_ = fa, fb, ta, tb, sa, sb
                        else:
                            mf, of, mt, ot, ms, os_ = fb, fa, tb, ta, sb, sa
                        win = 1.0 if mf < of else (0.5 if mf == of else 0.0)
                        rd = (of - mf) / max(fld - 1, 1)
                        w = 0.5 ** ((cur_ord - d2o(pd_)) / HALF_LIFE)
                        a['meet'] += 1; a['wins'] += win; a['rd'] += rd
                        a['rw'] += w; a['rwin'] += w * win; a['rrd'] += w * rd
                        if pd.notna(mt) and pd.notna(ot):
                            a['tn'] += 1; a['td'] += float(np.clip(ot - mt, -TIME_CLIP, TIME_CLIP))
                        if multi:
                            a['m_meet'] += 1; a['m_wins'] += win; a['m_rd'] += rd
                        sn_h, sn_o = sled_now.get(h, np.nan), sled_now.get(o, np.nan)
                        if pd.notna(ms) and pd.notna(os_) and pd.notna(sn_h) and pd.notna(sn_o):
                            corr = SLED_COEF * ((ms - os_) - (sn_h - sn_o))
                            a['adj'] += rd + corr
                        else:
                            a['adj'] += rd
                        a['adjn'] += 1
        for h in horses:
            a = acc[h]
            row = dict(rid=rid, date=date, horse=h, h2h_meetings=a['meet'], h2h_opp_met=a['opp'], h2h_max_pair_meetings=a['maxpair'],
                       race_pairs_any=npairs_any, race_pairs_multi=npairs_multi, race_meetings_total=total_meet, field_target=n)
            if a['meet'] > 0:
                row['h2h_win_rate_raw'] = a['wins'] / a['meet']
                row['h2h_win_rate_shr'] = (a['wins'] + K_SHRINK * 0.5) / (a['meet'] + K_SHRINK)
                row['h2h_rank_diff'] = a['rd'] / a['meet']
                row['h2h_recent_win'] = a['rwin'] / a['rw']
                row['h2h_recent_rank'] = a['rrd'] / a['rw']
                row['h2h_sled_adj'] = a['adj'] / a['adjn']
            else:
                row['h2h_win_rate_raw'] = 0.5; row['h2h_win_rate_shr'] = 0.5; row['h2h_rank_diff'] = 0.0
                row['h2h_recent_win'] = 0.5; row['h2h_recent_rank'] = 0.0; row['h2h_sled_adj'] = 0.0
            row['h2h_time_diff'] = a['td'] / a['tn'] if a['tn'] > 0 else 0.0
            row['h2h_time_n'] = a['tn']
            if a['m_meet'] > 0:
                row['h2h_multi_win'] = (a['m_wins'] + K_SHRINK * 0.5) / (a['m_meet'] + K_SHRINK)
                row['h2h_multi_rank'] = a['m_rd'] / a['m_meet']
            else:
                row['h2h_multi_win'] = 0.5; row['h2h_multi_rank'] = 0.0
            row['h2h_multi_meetings'] = a['m_meet']
            out.append(row)
F = pd.DataFrame(out)
F = F.merge(T[['rid', 'umaban', 'horse', 'layer', 'target', 'sled_now']], on=['rid', 'horse'], how='left')
assert F.umaban.notna().all()
FEATS = ['h2h_win_rate_raw', 'h2h_win_rate_shr', 'h2h_rank_diff', 'h2h_time_diff', 'h2h_recent_win', 'h2h_recent_rank',
         'h2h_multi_win', 'h2h_multi_rank', 'h2h_sled_adj']
for f in FEATS:
    g = F.groupby('rid')[f]
    mu = g.transform('mean'); sd = g.transform('std').fillna(0.0)
    F[f + '_z'] = np.where(sd > 1e-12, (F[f] - mu) / sd.where(sd > 1e-12, 1.0), 0.0)
F.to_pickle(f'{OUT}/h2h_features.pkl')
F.to_csv(f'{OUT}/h2h_features.csv', index=False, encoding='utf-8-sig')
print(F.shape, F.rid.nunique())
print(F[F.rid == '20261228-R01'][['umaban', 'horse', 'h2h_meetings', 'h2h_opp_met', 'race_pairs_any', 'race_pairs_multi'] + FEATS].sort_values('umaban').to_string())
