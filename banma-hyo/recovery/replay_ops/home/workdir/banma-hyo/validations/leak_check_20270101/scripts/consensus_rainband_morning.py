#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合議BOXの雨帯判定に使った水分を特定し、朝の v2 予測（S1）で判定し直したときの雨帯成績を出す。
入力は読み取り専用。出力はこのフォルダの新規ファイルのみ。"""
import os
import numpy as np, pandas as pd

BASE = '/home/workdir/banma-hyo/validations/leak_check_20270101'
V = '/home/workdir/banma-hyo/validations'
outs = ['consensus_rainband_moisture_check.csv', 'consensus_rainband_reband.csv']
for p in outs:
    if os.path.exists(f'{BASE}/{p}'):
        raise SystemExit(p + ' は既にある')

C = pd.read_csv(f'{V}/consensus_box_20270101/race_level_consensus.csv')
C = C[(C.date >= '2024-01-01') & (C.date <= '2026-12-21')].copy()
RD = pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv').set_index('rid')
M = pd.read_csv(f'{V}/moisture_backfill_2019_2022_lambda2/s2_race_moisture.csv', encoding='utf-8-sig').set_index('rid')
IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
Z = np.load('/workspace/banma_rain_review_20261206/inputs/moisture_sources.npz', allow_pickle=True)
IDX['S1'] = Z['S1']
s1 = IDX.groupby('rid').S1.first()

C['prerace_moist'] = C.rid.map(RD.prerace_moist)
C['prerace_src'] = C.rid.map(RD.prerace_src)
C['pred_prevday'] = C.rid.map(RD.pred_prevday_moisture)
C['prev_meeting_L'] = C.rid.map(RD.prev_meeting_L)
C['prev_race'] = C.rid.map(M.prev_race)
C['lag'] = C.rid.map(M.lag)
C['official'] = C.rid.map(M.official)
C['S1'] = C.rid.map(s1)
C['band_prevday_used'] = C.rid.map(M.band_prevday_used)

def band(x):
    if pd.isna(x):
        return '不明'
    return '乾<1.8' if x < 1.8 else ('雨1.8-2.9' if x < 3.0 else '重≥3.0')

chk = []
for name, col in [
    ('band_prevday_used（前日予測の採用値）', 'band_prevday_used'),
    ('pred_prevday_moisture（前日予測）', 'pred_prevday'),
    ('prev_meeting_L（前の開催日の最終公式）', 'prev_meeting_L'),
    ('lag（前の開催日の最終公式）', 'lag'),
    ('prev_race（直前レースの公式。2R以降は同じ日の前レース）', 'prev_race'),
    ('official（そのレース自身の公式）', 'official'),
    ('S1（朝の v2 stage1）', 'S1'),
]:
    ok = C.prerace_moist.notna() & C[col].notna()
    chk.append(dict(candidate=name, compared=int(ok.sum()),
                    agree_rate=round(float(np.isclose(C.prerace_moist[ok], C[col][ok]).mean()), 4),
                    corr=round(float(C.prerace_moist[ok].corr(C[col][ok])), 4)))
pd.DataFrame(chk).to_csv(f'{BASE}/consensus_rainband_moisture_check.csv', index=False, encoding='utf-8-sig')
print(pd.DataFrame(chk).to_string(index=False))
print('prerace_src', C.prerace_src.value_counts().to_dict())
print('within-day prerace unique>1', int((C.groupby('date').prerace_moist.nunique() > 1).sum()), 'days', C.date.nunique())

def agg(df):
    n = len(df)
    if n == 0:
        return dict(races=0, R1_hits=0, R1_roi=None, base_hits=0, base_roi=None)
    return dict(races=n, R1_hits=int(df.R1_h.sum()), R1_roi=round(float(df.R1_p.sum() / (n * 600) * 100), 2),
                base_hits=int(df.base_h.sum()), base_roi=round(float(df.base_p.sum() / (n * 600) * 100), 2))

C['b_orig'] = C.band_prerace
C['b_s1'] = C.S1.map(band)
C['b_prev'] = C.prev_race.map(band)
C['b_lag'] = C.lag.map(band)
# (b) 朝の値: S1 があるレースは S1。無いレースは朝に使える前日予測 prerace_moist のまま、ではなく
# 朝の予測が無いので、朝に使える代替として前の開催日最終公式 lag を使う、とはせず、
# 欠損は「朝のS1なし」として別掲し、全期間の判定では S1 が無いレースを元の前日予測のまま残す案と、lag に替える案を両方出す。
C['morn_keep'] = C.S1.where(C.S1.notna(), C.prerace_moist)
C['morn_lag'] = C.S1.where(C.S1.notna(), C.lag)
C['b_keep'] = C.morn_keep.map(band)
C['b_mlag'] = C.morn_lag.map(band)

rows = []
def add(label, df, bandcol, bandname='雨1.8-2.9'):
    for L in ['全体', '≤3歳', '≥4歳平場', '重賞']:
        x = df if L == '全体' else df[df.layer == L]
        x = x[x[bandcol] == bandname]
        rows.append(dict(case=label, layer=L, **agg(x)))
    for y, g in df.groupby(df.date.str[:4]):
        x = g[g[bandcol] == bandname]
        rows.append(dict(case=label, layer=f'年{y}', **agg(x)))

add('元の判定（前日予測 band_prerace）', C, 'b_orig')
avail = C[C.S1.notna()]
add('元の判定・S1があるレースだけ', avail, 'b_orig')
add('朝のS1で判定・S1があるレースだけ', avail, 'b_s1')
add('朝のS1、無いレースは元の前日予測のまま', C, 'b_keep')
add('朝のS1、無いレースは前開催日最終公式', C, 'b_mlag')
add('直前レース公式 prev_race で判定', C, 'b_prev')
add('前開催日最終公式 lag で判定', C, 'b_lag')

miss = C[C.S1.isna()]
rows.append(dict(case='S1欠損レース', layer='全体', races=len(miss), R1_hits=int(miss.R1_h.sum()),
                 R1_roi=round(float(miss.R1_p.sum() / (len(miss) * 600) * 100), 2) if len(miss) else None,
                 base_hits=int(miss.base_h.sum()), base_roi=round(float(miss.base_p.sum() / (len(miss) * 600) * 100), 2) if len(miss) else None))
mr = miss[miss.band_prerace == '雨1.8-2.9']
rows.append(dict(case='S1欠損かつ元の雨帯', layer='全体', **agg(mr)))

T = pd.DataFrame(rows)
T.to_csv(f'{BASE}/consensus_rainband_reband.csv', index=False, encoding='utf-8-sig')
print(T.to_string(index=False))
print('S1 missing races', len(miss), 'dates', miss.date.nunique())
