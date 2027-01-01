#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""対戦歴（直接対決）履歴テーブルの構築。入力はすべて読み取り専用。
- 2023年1月2日〜2026年11月8日: 公式監査 clean_results_2023_onward.json（着順・タイム・斤量）
- 2026年11月9日〜2026年12月20日: 本番 repo results_from_pdf.json（公式PDF由来、着順・タイム・斤量）＋ verified_results.json
- 2026年12月21日: verified_results.json（着順のみ、タイムなし）＋ replay の斤量
評価対象レースの出走馬は replay_horse_scores.csv（6,979R）＋ baseline スコア。
"""
import json, re
import numpy as np, pandas as pd

V = '/home/workdir/banma-hyo/validations'
REPO = '/home/workdir/banma-hyo/results_20261228_21/repo/frontend/src/data'
CLEAN = '/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json'

def parse_time_csv(t):
    t = str(t).strip() if t is not None else ''
    if not t.isdigit():
        return np.nan
    t = t.zfill(4)
    m, s, d = int(t[:-3]), int(t[-3:-1]), int(t[-1])
    if s >= 60:
        return np.nan
    return m * 60 + s + d / 10

def parse_time_pdf(t):
    t = str(t).strip() if t is not None else ''
    m = re.fullmatch(r'(\d+)\.(\d+)\.(\d)', t)
    if not m:
        return np.nan
    return int(m.group(1)) * 60 + int(m.group(2)) + int(m.group(3)) / 10

def build():
    rows = []
    d = json.load(open(CLEAN))
    for r in d['races']:
        rid = [s for s in r.get('source_race_ids', []) if '-R' in s]
        if not rid:
            continue
        rid = rid[0]
        hs = r['horses']
        starters = [h for h in hs if h.get('actual_starter')]
        field = len(starters) if starters else len(hs)
        for h in hs:
            rows.append(dict(rid=rid, date=r['date'], umaban=h.get('horse_no'), horse=h['name'], finish=h.get('finish'),
                             status=h.get('status'), time=parse_time_csv(h.get('finish_time_raw')), sled=h.get('sled_weight_kg'),
                             field=field, src='clean_results'))
    H = pd.DataFrame(rows)
    last_clean = H.date.max()
    pdf = json.load(open(f'{REPO}/results_from_pdf.json'))['races']
    rows = []
    for rid, hs in pdf.items():
        date = f'{rid[:4]}-{rid[4:6]}-{rid[6:8]}'
        if date <= last_clean:
            continue
        field = len(hs)
        for h in hs:
            rows.append(dict(rid=rid, date=date, umaban=h.get('umaban'), horse=h['name'], finish=h.get('finish'),
                             status='finished' if isinstance(h.get('finish'), (int, float)) else 'other',
                             time=parse_time_pdf(h.get('time')), sled=h.get('sled_weight'), field=field, src='results_from_pdf'))
    P = pd.DataFrame(rows)
    vr = json.load(open(f'{REPO}/verified_results.json'))['races']
    have = set(H.rid) | set(P.rid)
    rep = pd.read_csv(f'{V}/jockey_penalty_prod_20261227/replay_horse_scores.csv', encoding='utf-8-sig')
    sled_map = {}
    rides = pd.read_csv(f'{V}/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
    for rid, u, s in zip(rides.race_id, rides.umaban, rides.sled):
        sled_map[(rid, int(u))] = s
    rows = []
    for rid, rr in vr.items():
        if rid in have or rr['race_date'] > '2026-12-21':
            continue
        fs = rr['finishes']
        for h in fs:
            rows.append(dict(rid=rid, date=rr['race_date'], umaban=h.get('umaban'), horse=h['name'], finish=h.get('finish'),
                             status=h.get('status'), time=h.get('time_sec', np.nan), sled=sled_map.get((rid, int(h['umaban'])), np.nan),
                             field=len(fs), src='verified_results'))
    Q = pd.DataFrame(rows)
    A = pd.concat([H, P, Q], ignore_index=True)
    A['finish'] = pd.to_numeric(A['finish'], errors='coerce')
    A['umaban'] = pd.to_numeric(A['umaban'], errors='coerce')
    return A, rep

if __name__ == '__main__':
    A, rep = build()
    print(A.groupby('src').agg(races=('rid', 'nunique'), rows=('rid', 'size'), dmin=('date', 'min'), dmax=('date', 'max'),
                               time_missing=('time', lambda s: int(s.isna().sum()))))
    print(A.status.value_counts())
    print(A.time.describe())
    A.to_pickle('history_starts.pkl')
    # coverage of evaluation races in history
    ev = set(rep.race_id)
    print('eval races missing in history', len(ev - set(A.rid)))
    # name consistency check
    m = rep.merge(A[['rid', 'umaban', 'horse', 'finish']], left_on=['race_id', 'umaban'], right_on=['rid', 'umaban'], how='left', suffixes=('', '_h'))
    print('name mismatch', int((m.horse != m.horse_h).sum()), 'no hist', int(m.horse_h.isna().sum()))
    print(m[m.horse != m.horse_h][['race_id', 'umaban', 'horse', 'horse_h', 'finish_x', 'finish_y']].head(10))
