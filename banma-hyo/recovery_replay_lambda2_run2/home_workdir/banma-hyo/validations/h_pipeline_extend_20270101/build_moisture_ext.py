#!/usr/bin/env python3
# 行ごとの水分ソース（LAG/OWN/S1/S2）を延長し、朝の水分表（S1、無ければ前開催日最終の公式）を作る。
import json, numpy as np, pandas as pd
from pathlib import Path
HERE = Path(__file__).resolve().parent
IDX = pd.read_csv(HERE/'horse_index_ext.csv'); A = np.load(HERE/'horse_arrays_ext.npz')
Z = np.load('/workspace/banma_rain_review_20261206/inputs/moisture_sources.npz'); n0 = len(Z['LAG'])
CAN = {r['race_id']: r for r in json.load(open(HERE/'canonical_races_ext.json'))}
L = json.load(open('/workspace/banma-moisture-state/moisture_prediction_log.json'))['races']
def st(rid, k):
    v = L.get(rid, {}).get('v2') or {}
    s = v.get(k) or {}
    return s.get('value') if isinstance(s, dict) else None
M = pd.read_csv('/home/workdir/banma-hyo/validations/moisture_backfill_2019_2022_lambda2/s2_race_moisture.csv', encoding='utf-8-sig').set_index('rid')
out = {}
out['LAG'] = A['m'].astype(float)
out['OWN'] = np.array([np.nan if CAN[r]['moisture'] is None else float(CAN[r]['moisture']) for r in IDX.rid])
S1 = np.full(len(IDX), np.nan); S2 = np.full(len(IDX), np.nan)
S1[:n0] = Z['S1']; S2[:n0] = Z['S2']
for i in range(n0, len(IDX)):
    rid = IDX.rid[i]; a = st(rid, 'stage1'); b = st(rid, 'stage2')
    S1[i] = np.nan if a is None else a; S2[i] = np.nan if b is None else b
out['S1'] = S1; out['S2'] = S2
chk = dict(LAG_equal=bool(np.allclose(out['LAG'][:n0], Z['LAG'], equal_nan=True)), OWN_equal_where_old=bool(np.allclose(out['OWN'][:n0][np.isfinite(Z['OWN'])], Z['OWN'][np.isfinite(Z['OWN'])])))
lagday = IDX.rid.map(M.lag.astype(float)).values
morning = np.where(np.isfinite(S1), S1, lagday)
morning = np.where(np.isfinite(morning), morning, out['LAG'])  # 2022年初など両方無い行だけ LAG（前レース公式）
out['LAGDAY'] = lagday; out['MORN'] = morning
np.savez_compressed(HERE/'moisture_sources_ext.npz', **out)
race_m = pd.DataFrame(dict(rid=IDX.rid, morn=morning, s1=S1, lagday=lagday)).groupby('rid').first()
json.dump({k: float(v) for k, v in race_m.morn.items()}, open(HERE/'morning_moisture_by_race.json', 'w'))
new = race_m[race_m.index >= '20261108']
print(chk, 'new races', len(new), 'S1 present', int(new.s1.notna().sum()), 'fallback lagday', int(new.s1.isna().sum()), 'morn nan', int(race_m.morn.isna().sum()))
print('rows using LAG fallback', int((~np.isfinite(S1) & ~np.isfinite(lagday)).sum()))
