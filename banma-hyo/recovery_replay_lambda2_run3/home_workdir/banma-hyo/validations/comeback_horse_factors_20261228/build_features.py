#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""前走大敗（前走6着以下・中止）馬の出走テーブルに point-in-time 特徴量を付与する。読み取り専用入力。
履歴は「当該レース日より前の開催日」の出走のみ（同日の前レースは使わない）。
当日オッズ・人気・当日測定馬体重は使わない。"""
import json, glob, collections
import numpy as np, pandas as pd

V = '/home/workdir/banma-hyo/validations'
OUT = f'{V}/comeback_horse_factors_20261228'

S = pd.read_pickle(f'{V}/jockey_and_sled_affinity_20261228/_starts_features.pkl')
assert len(S) == 65063
D = S[['rid', 'date', 'race_no', 'horse_key', 'horse', 'umaban', 'age', 'finish', 'status', 'field', 'moisture', 'band',
       'top3', 'win', 'sled', 'jockey', 'layer_ja', 'h_n', 'h_top3', 'h_top3_sh', 'h_fin', 'j_n', 'j_top3_sh', 'same_prev_jockey']].copy()
D['race_no'] = D.race_no.astype(int)
D = D.sort_values(['date', 'race_no', 'umaban']).reset_index(drop=True)

# 前走公式馬体重（当該レースより前の直近出走の公式計量値）: 既存キャッシュ
OH = pd.read_csv(f'{V}/zero_hit_deep_dive_20261227/_horse_level.csv', low_memory=False)
D = D.merge(OH[['race_id', 'umaban', 'prev_bw', 'body_weight', 'horse']].rename(columns={'horse': 'horse_oh', 'body_weight': 'bw_today_ref'}),
            left_on=['rid', 'umaban'], right_on=['race_id', 'umaban'], how='left', validate='1:1').drop(columns=['race_id'])
assert (D.horse == D.horse_oh).all()
# 当該レースの公式計量馬体重（次走以降から見た「前走馬体重」としてのみ使用。当日予測には使わない）
bw_today = {}
clean = json.load(open('/workspace/banma_official_pdf_audit_2023_onward/clean_results_2023_onward.json'))
for x in clean['races']:
    if x['status'] != 'final': continue
    rid = f"{x['date'].replace('-', '')}-R{x['race_no']:02d}"
    for h in x['horses']:
        if not h.get('actual_starter'): continue
        if h.get('body_weight_kg') is not None: bw_today[(rid, int(h['horse_no']))] = float(h['body_weight_kg'])
for f in sorted(glob.glob('/workspace/banma_shadow/data/pdf_cache/*parsed*.json')):
    d = json.load(open(f))
    for rid, hs in d.get('races', {}).items():
        for h in hs:
            k = (rid, int(h['umaban']))
            if k not in bw_today and h.get('body_weight') not in (None, ''):
                try: bw_today[k] = float(h['body_weight'])
                except Exception: pass
D['bw_today'] = [bw_today.get((r, int(u)), np.nan) for r, u in zip(D.rid, D.umaban)]
D['bw_today'] = D.bw_today.fillna(D.bw_today_ref)

# 現行本番スコア・順位・絡み数
BH = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_horse_scores.csv')
HL = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_horse_level_h_prev_all3.csv')
BR = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_baseline_race.csv')
RL = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/race_level_h_prev_all3.csv', encoding='utf-8-sig')
D = D.merge(BH[['rid', 'umaban', 'score', 'mem']], on=['rid', 'umaban'], how='left', validate='1:1')
D = D.merge(HL[['rid', 'umaban', 'model_rank', 'in_box', 'placed', 'cat', 'prev_bad']].rename(columns={'prev_bad': 'prev_bad_ref'}),
            on=['rid', 'umaban'], how='left', validate='1:1')
D = D.merge(RL[['rid', 'archetype_code', 'archetype', 'trifecta_pay']], on='rid', how='left', validate='m:1')
assert D.score.notna().all()

D['fin_eff'] = np.where(D.finish.isna(), D.field + 1, D.finish)   # 中止・失格 = 頭数+1
D['is_top3'] = ((D.finish.notna()) & (D.finish <= 3)).astype(int)
D['is_win'] = ((D.finish.notna()) & (D.finish == 1)).astype(int)
# placed（払戻対象の3着内、同着含む）を結果ラベルに使う
D['placed'] = D.placed.astype(int)

# 相手平均実力: レース内の他馬の通算3着内率（縮小推定, point-in-time）の平均
g = D.groupby('rid').h_top3_sh
D['opp_strength'] = (g.transform('sum') - D.h_top3_sh) / (g.transform('size') - 1)
D['race_mean_sled'] = D.groupby('rid').sled.transform('mean')
D['rel_sled'] = D.sled - D.race_mean_sled

n = len(D)
cols = ['has_prev', 'prev_date', 'prev_rid', 'prev_finish', 'prev_fin_eff', 'prev_field', 'prev_dnf', 'prev_moisture', 'prev_band',
        'prev_sled', 'prev_rel_sled', 'prev_jockey', 'prev_j_top3_sh', 'prev_opp_strength', 'prev_layer', 'prev_bw_calc', 'bw_before_prev',
        'days_since', 'career_starts', 'career_top3', 'career_win', 'career_mean_fin',
        'p25_n', 'p25_top3', 'p25_win', 'p25_mean_fin', 'p25_best_fin', 'before_prev_n', 'before_prev_top3',
        'band_n_cur', 'band_top3_cur', 'band_n_prev', 'band_top3_prev', 'prev_margin_sec']
F = {c: np.full(n, np.nan) for c in cols}
F['prev_date'] = np.array([None] * n, dtype=object); F['prev_rid'] = np.array([None] * n, dtype=object)
F['prev_band'] = np.array([None] * n, dtype=object); F['prev_jockey'] = np.array([None] * n, dtype=object); F['prev_layer'] = np.array([None] * n, dtype=object)

dates = D.date.values; rid = D.rid.values
fin = D.finish.values; fineff = D.fin_eff.values; top3 = D.is_top3.values; win = D.is_win.values; field = D.field.values
moist = D.moisture.values; band = D.band.values; sled = D.sled.values; rel = D.rel_sled.values
jock = D.jockey.values; jt = D.j_top3_sh.values; opp = D.opp_strength.values; lay = D.layer_ja.values; bw = D.bw_today.values
dt_ = pd.to_datetime(D.date).values

for h, idxs in D.groupby('horse_key').indices.items():
    idxs = sorted(idxs, key=lambda i: (dates[i], rid[i]))
    for t, i in enumerate(idxs):
        prior = [q for q in idxs[:t] if dates[q] < dates[i]]
        F['career_starts'][i] = len(prior)
        if not prior:
            F['has_prev'][i] = 0
            continue
        F['has_prev'][i] = 1
        p = prior[-1]
        F['prev_date'][i] = dates[p]; F['prev_rid'][i] = rid[p]
        F['prev_finish'][i] = fin[p]; F['prev_fin_eff'][i] = fineff[p]; F['prev_field'][i] = field[p]
        F['prev_dnf'][i] = 1.0 if np.isnan(fin[p]) else 0.0
        F['prev_moisture'][i] = moist[p]; F['prev_band'][i] = band[p]
        F['prev_sled'][i] = sled[p]; F['prev_rel_sled'][i] = rel[p]
        F['prev_jockey'][i] = jock[p]; F['prev_j_top3_sh'][i] = jt[p]
        F['prev_opp_strength'][i] = opp[p]; F['prev_layer'][i] = lay[p]
        F['prev_bw_calc'][i] = bw[p]
        if len(prior) >= 2: F['bw_before_prev'][i] = bw[prior[-2]]
        F['days_since'][i] = (dt_[i] - dt_[p]) / np.timedelta64(1, 'D')
        F['career_top3'][i] = np.mean(top3[prior]); F['career_win'][i] = np.mean(win[prior]); F['career_mean_fin'][i] = np.mean(fineff[prior])
        bp = prior[:-1]
        F['before_prev_n'][i] = len(bp)
        if bp: F['before_prev_top3'][i] = np.mean(top3[bp])
        p25 = prior[-5:-1]   # 2〜5走前
        F['p25_n'][i] = len(p25)
        if p25:
            F['p25_top3'][i] = np.mean(top3[p25]); F['p25_win'][i] = np.max(win[p25]); F['p25_mean_fin'][i] = np.mean(fineff[p25])
            F['p25_best_fin'][i] = np.min(fineff[p25])
        sc = [q for q in prior if band[q] == band[i]]; sp = [q for q in prior if band[q] == band[p]]
        F['band_n_cur'][i] = len(sc); F['band_n_prev'][i] = len(sp)
        if sc: F['band_top3_cur'][i] = np.mean(top3[sc])
        if sp: F['band_top3_prev'][i] = np.mean(top3[sp])

for c in cols: D[c] = F[c]
D['prev_bad'] = np.where(D.has_prev == 1, ((D.prev_dnf == 1) | (D.prev_finish >= 6)).astype(float), np.nan)
D['period'] = np.where(D.date <= '2025-12-31', 'train', 'test2026')
D['year'] = D.date.str[:4].astype(int)

# derived features
D['moist_diff'] = D.moisture - D.prev_moisture
D['moist_absdiff'] = D.moist_diff.abs()
D['prev_extreme_dry'] = (D.prev_band == 'dry').astype(float)
D['prev_extreme_heavy'] = (D.prev_band == 'heavy').astype(float)
D['prev_extreme'] = D.prev_band.isin(['dry', 'heavy']).astype(float)
D['band_changed'] = (D.band != D.prev_band).astype(float)
D['band_fit_diff'] = D.band_top3_cur - D.band_top3_prev       # 今回帯の得意度 − 前走帯の得意度
D['sled_diff'] = D.sled - D.prev_sled
D['rel_sled_diff'] = D.rel_sled - D.prev_rel_sled
D['opp_diff'] = D.opp_strength - D.prev_opp_strength           # 負 = 相手弱化
D['jockey_change'] = np.where(D.has_prev == 1, (D.jockey != D.prev_jockey).astype(float), np.nan)
D['jockey_upgrade'] = D.j_top3_sh - D.prev_j_top3_sh
D['prev_bw_change'] = D.prev_bw_calc - D.bw_before_prev        # 前走時の馬体重 − 前々走時の馬体重
D['prev_finish_ratio'] = D.prev_fin_eff / D.prev_field
D['layer_change'] = np.where(D.has_prev == 1, (D.layer_ja != D.prev_layer).astype(float), np.nan)

print('starts', len(D), 'has_prev', int((D.has_prev == 1).sum()), 'prev_bad', int((D.prev_bad == 1).sum()))
pb = D[D.prev_bad == 1]
print('comeback', int(pb.placed.sum()), round(pb.placed.mean(), 4), 'is_top3', int(pb.is_top3.sum()))
print('prev_bad vs ref mismatch', int(((D.prev_bad == 1) != (D.prev_bad_ref == 1)).sum()))
print('prev_bw cache vs calc mismatch', int((D.prev_bw.notna() & D.prev_bw_calc.notna() & ((D.prev_bw - D.prev_bw_calc).abs() > 0.5)).sum()),
      'prev_bw missing among prev_bad', int(pb.prev_bw_calc.isna().sum()))
print('bands', D.band.value_counts().to_dict())
D.to_pickle(f'{OUT}/_starts_comeback_features.pkl')
