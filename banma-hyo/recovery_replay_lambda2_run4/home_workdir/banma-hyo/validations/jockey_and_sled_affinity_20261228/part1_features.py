#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-150 騎手×馬の相性、橇重量帯×馬の得意傾向の安定性と交互作用特徴評価（隔離検証）。
本番リポジトリ・保護モデル3ファイルは読み取りのみ。
入力: horse_moisture_band_20261228/_starts.pkl（6,979R・65,063出走、horse_key・層・着順）、
      jockey_weekly_2023_2026/horse_rides_dataset.csv（橇重量 sled・騎手 jockey）、
      feature29_weight_opt_20261228/engine.py（新本番 H_prev_all3 のスコア再現）。
Point-in-time: 特徴量は「当該レース日より前の開催日」の出走のみで集計。
"""
import sys, os, json, hashlib, collections, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd
from scipy import stats

T0 = time.time()
def log(*a): print(f'[{time.time()-T0:7.1f}s]', *a, flush=True)

HERE = os.path.dirname(os.path.abspath(__file__))
V = '/home/workdir/banma-hyo/validations'
sys.path.insert(0, f'{V}/feature29_weight_opt_20261228')
sys.path.insert(0, f'{V}/feature29_importance_20261227')
import engine as EN
import baseline_check as BC

SEED = 20261228
NBOOT = 2000
ALPHA = 5.0
K_POP = 20.0
LAYERS = ['≤3歳', '≥4歳平場', '重賞']

prot_before = EN.prot_hashes()
assert all(v['unchanged'] for v in prot_before.values())

# =====================================================================
# 0. データ
# =====================================================================
S = pd.read_pickle(f'{V}/horse_moisture_band_20261228/_starts.pkl')
R = pd.read_csv(f'{V}/jockey_weekly_2023_2026/horse_rides_dataset.csv', encoding='utf-8-sig')
BX = pd.read_csv(f'{V}/retrain_prevweight_jockey_20261228/_race_boxes_by_condition.csv', encoding='utf-8-sig')
lay = BX.set_index('rid').layer.to_dict()
D = S.merge(R[['race_id', 'umaban', 'sled', 'jockey', 'horse']].rename(columns={'horse': 'horse_r'}),
            left_on=['rid', 'umaban'], right_on=['race_id', 'umaban'], how='left', validate='1:1')
assert len(D) == 65063 and D.sled.notna().all() and D.jockey.notna().all()
assert (D.horse == D.horse_r).all()
D['layer_ja'] = D.rid.map(lay)
assert D.layer_ja.notna().all()
D['split'] = np.where(D.date <= '2025-12-31', 'train', 'test2026')
D['race_no'] = D.race_no.astype(int)
D = D.sort_values(['date', 'race_no', 'umaban']).reset_index(drop=True)
assert D.rid.nunique() == 6979

# 橇種別フィールドの確認
import glob
uni = json.load(open('/workspace/banma_card_horse_score_experiment/races_unified.json'))
hk = collections.Counter(k for r in uni for h in r['horses'] for k in h.keys())
rk = collections.Counter(k for r in uni for k in r.keys())
wt_words = collections.Counter()
nrace = 0
for r in uni:
    if r['date'] < '2023-01-01': continue
    nrace += 1
    s = ' '.join(str(r.get(k)) for k in ('name', 'craw', 'age_cond'))
    for w in ['別定', '定量', 'ハンデ', '規定']:
        if w in s: wt_words[w] += 1
DATA = f'{V}/pipeline_deploy_20261228/repo/frontend/src/data'
VR = json.load(open(os.path.join(DATA, 'verified_results.json')))['races']
unir = {r['rid'] for r in uni}
late = [k for k in VR if k not in unir and VR[k]['race_date'] <= '2026-12-21']
for k in late:
    nrace += 1
    s = str(VR[k].get('race_name'))
    for w in ['別定', '定量', 'ハンデ', '規定']:
        if w in s: wt_words[w] += 1
card_entry_keys = collections.Counter()
card_cond = collections.Counter()
for p in glob.glob(DATA + '/racecards/*.json'):
    for x in json.load(open(p))['races']:
        for e in x['entries']: card_entry_keys.update(e.keys())
        c = str(x.get('condition')) + ' ' + str(x.get('nar_condition'))
        for w in ['別定', '定量', 'ハンデ', '規定']:
            if w in c: card_cond[w] += 1
sled_type_check = dict(unified_horse_fields=sorted(hk), unified_race_fields=sorted(rk), racecard_entry_fields=sorted(card_entry_keys),
                       races_checked=nrace, weight_condition_words_in_race_names=dict(wt_words), racecard_condition_words=dict(card_cond))
log('sled type check', json.dumps(sled_type_check, ensure_ascii=False))

# 橇帯の定義
def abs_band(w):
    return 0 if w < 600 else 1 if w < 670 else 2 if w < 740 else 3
ABS_NAMES = ['A1_<600', 'A2_600-669', 'A3_670-739', 'A4_>=740']
D['abs_b'] = D.sled.map(abs_band)
D['race_mean_sled'] = D.groupby('rid').sled.transform('mean')
D['rel'] = D.sled - D.race_mean_sled
tr_rel = D.loc[D.split == 'train', 'rel']
Q = [float(tr_rel.quantile(q)) for q in (0.25, 0.5, 0.75)]
def rel_band(x):
    return 0 if x < Q[0] else 1 if x < Q[1] else 2 if x < Q[2] else 3
REL_NAMES = [f'R1_rel<{Q[0]:.1f}', f'R2_[{Q[0]:.1f},{Q[1]:.1f})', f'R3_[{Q[1]:.1f},{Q[2]:.1f})', f'R4_rel>={Q[2]:.1f}']
D['rel_b'] = D.rel.map(rel_band)
D['rel_side'] = np.where(D.rel < 0, 'light', 'heavy')   # レース平均より軽い / 重い
D['abs_side'] = np.where(D.sled < 670, 'light', 'heavy')  # 絶対重量 670kg 未満 / 以上

band_dist = []
for scheme, col, names in (('abs4', 'abs_b', ABS_NAMES), ('rel4', 'rel_b', REL_NAMES)):
    for b in range(4):
        for L in LAYERS + ['3層合計']:
            m = (D[col] == b) & ((D.layer_ja == L) if L != '3層合計' else True)
            for sp in ['train', 'test2026', 'all']:
                mm = m & ((D.split == sp) if sp != 'all' else True)
                band_dist.append(dict(scheme=scheme, band=names[b], layer=L, split=sp, starts=int(mm.sum()),
                                      races=int(D.loc[mm, 'rid'].nunique()), win_rate=float(D.loc[mm, 'win'].mean()) if mm.any() else np.nan,
                                      top3_rate=float(D.loc[mm, 'top3'].mean()) if mm.any() else np.nan,
                                      sled_min=float(D.loc[mm, 'sled'].min()) if mm.any() else np.nan, sled_max=float(D.loc[mm, 'sled'].max()) if mm.any() else np.nan))
pd.DataFrame(band_dist).to_csv(f'{HERE}/sled_band_distribution.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
log('bands', Q)

# =====================================================================
# 1. Point-in-time 特徴量
# =====================================================================
n = len(D)
dates = D.date.values; hk_ = D.horse_key.values; jk = D.jockey.values
win = D.win.values.astype(float); top3 = D.top3.values.astype(float); fs = D.fin_score.values.astype(float)
absb = D.abs_b.values; relb = D.rel_b.values

F = {}
def newf(*names):
    for k in names: F[k] = np.full(n, np.nan)

# 母集団の事前平均（当該日より前の全出走）
pop = {}
cum = dict(n=0, win=0.0, top3=0.0, fin=0.0)
for d, g in D.groupby('date', sort=True).indices.items():
    for i in g:
        pop[i] = (cum['win'] / cum['n'], cum['top3'] / cum['n'], cum['fin'] / cum['n']) if cum['n'] else (0.1, 0.3, 0.5)
    cum['n'] += len(g); cum['win'] += win[g].sum(); cum['top3'] += top3[g].sum(); cum['fin'] += fs[g].sum()
POPW = np.array([pop[i][0] for i in range(n)]); POPT = np.array([pop[i][1] for i in range(n)]); POPF = np.array([pop[i][2] for i in range(n)])

def shr(s, c, prior, a):
    return (s + a * prior) / (c + a)

# ---- 馬ごと: 全体履歴・橇帯履歴 ----
newf('h_n', 'h_win', 'h_top3', 'h_fin', 'h_win_sh', 'h_top3_sh', 'h_fin_sh', 'h_sled_mean_prior')
for pre in ['abs', 'rel']:
    newf(f'{pre}_n', f'{pre}_win', f'{pre}_top3', f'{pre}_fin', f'{pre}_top3_sh', f'{pre}_win_sh', f'{pre}_fin_sh',
         f'{pre}_dtop3', f'{pre}_dwin', f'{pre}_dfin', f'{pre}_other_top3_sh')
sled = D.sled.values
for h, idxs in D.groupby('horse_key').indices.items():
    idxs = sorted(idxs, key=lambda i: dates[i])
    hist = []  # (date, abs_b, rel_b, win, top3, fin, sled)
    for i in idxs:
        prior = [x for x in hist if x[0] < dates[i]]
        hn = len(prior)
        F['h_n'][i] = hn
        if hn:
            hw = np.mean([x[3] for x in prior]); ht = np.mean([x[4] for x in prior]); hf = np.mean([x[5] for x in prior])
            F['h_win'][i] = hw; F['h_top3'][i] = ht; F['h_fin'][i] = hf
            F['h_sled_mean_prior'][i] = np.mean([x[6] for x in prior])
        else:
            hw = ht = hf = np.nan
        # 馬の全体率（母集団へ縮小）を帯別縮小の事前値にする
        pw = shr(hw * hn if hn else 0, hn, POPW[i], K_POP)
        pt = shr(ht * hn if hn else 0, hn, POPT[i], K_POP)
        pf = shr(hf * hn if hn else 0, hn, POPF[i], K_POP)
        F['h_win_sh'][i] = pw; F['h_top3_sh'][i] = pt; F['h_fin_sh'][i] = pf
        for pre, bi, pos in (('abs', absb[i], 1), ('rel', relb[i], 2)):
            same = [x for x in prior if x[pos] == bi]
            oth = [x for x in prior if x[pos] != bi]
            c = len(same)
            F[f'{pre}_n'][i] = c
            sw = sum(x[3] for x in same); st = sum(x[4] for x in same); sf = sum(x[5] for x in same)
            if c:
                F[f'{pre}_win'][i] = sw / c; F[f'{pre}_top3'][i] = st / c; F[f'{pre}_fin'][i] = sf / c
            t_sh = shr(st, c, pt, ALPHA); w_sh = shr(sw, c, pw, ALPHA); f_sh = shr(sf, c, pf, ALPHA)
            F[f'{pre}_top3_sh'][i] = t_sh; F[f'{pre}_win_sh'][i] = w_sh; F[f'{pre}_fin_sh'][i] = f_sh
            F[f'{pre}_dtop3'][i] = t_sh - pt; F[f'{pre}_dwin'][i] = w_sh - pw; F[f'{pre}_dfin'][i] = f_sh - pf
            co = len(oth)
            F[f'{pre}_other_top3_sh'][i] = shr(sum(x[4] for x in oth), co, pt, ALPHA) - pt
        hist.append((dates[i], absb[i], relb[i], win[i], top3[i], fs[i], sled[i]))

# ---- 騎手ごと: 全体履歴 ----
newf('j_n', 'j_win_sh', 'j_top3_sh', 'j_fin_sh')
for j, idxs in D.groupby('jockey').indices.items():
    idxs = sorted(idxs, key=lambda i: dates[i])
    hist = []
    for i in idxs:
        prior = [x for x in hist if x[0] < dates[i]]
        c = len(prior); F['j_n'][i] = c
        F['j_win_sh'][i] = shr(sum(x[1] for x in prior), c, POPW[i], K_POP)
        F['j_top3_sh'][i] = shr(sum(x[2] for x in prior), c, POPT[i], K_POP)
        F['j_fin_sh'][i] = shr(sum(x[3] for x in prior), c, POPF[i], K_POP)
        hist.append((dates[i], win[i], top3[i], fs[i]))

# ---- 馬×騎手コンビ ----
newf('p_n', 'p_win', 'p_top3', 'p_fin', 'p_win_sh', 'p_top3_sh', 'p_fin_sh', 'p_dtop3_h', 'p_dwin_h', 'p_dfin_h', 'p_dtop3_j', 'p_dfin_j',
     'p_other_top3_sh', 'same_prev_jockey')
prev_j = {}
for h, idxs in D.groupby('horse_key').indices.items():
    idxs = sorted(idxs, key=lambda i: dates[i])
    for t, i in enumerate(idxs):
        prv = [q for q in idxs[:t] if dates[q] < dates[i]]
        F['same_prev_jockey'][i] = (1.0 if jk[prv[-1]] == jk[i] else 0.0) if prv else np.nan
for (h, j), idxs in D.groupby(['horse_key', 'jockey']).indices.items():
    idxs = sorted(idxs, key=lambda i: dates[i])
    hist = []
    for i in idxs:
        prior = [x for x in hist if x[0] < dates[i]]
        c = len(prior); F['p_n'][i] = c
        sw = sum(x[1] for x in prior); st = sum(x[2] for x in prior); sf = sum(x[3] for x in prior)
        if c:
            F['p_win'][i] = sw / c; F['p_top3'][i] = st / c; F['p_fin'][i] = sf / c
        ph_t = F['h_top3_sh'][i]; ph_w = F['h_win_sh'][i]; ph_f = F['h_fin_sh'][i]
        F['p_top3_sh'][i] = shr(st, c, ph_t, ALPHA); F['p_win_sh'][i] = shr(sw, c, ph_w, ALPHA); F['p_fin_sh'][i] = shr(sf, c, ph_f, ALPHA)
        F['p_dtop3_h'][i] = F['p_top3_sh'][i] - ph_t; F['p_dwin_h'][i] = F['p_win_sh'][i] - ph_w; F['p_dfin_h'][i] = F['p_fin_sh'][i] - ph_f
        F['p_dtop3_j'][i] = F['p_top3_sh'][i] - F['j_top3_sh'][i]; F['p_dfin_j'][i] = F['p_fin_sh'][i] - F['j_fin_sh'][i]
        # 同じ馬の他騎手での過去成績
        hn = F['h_n'][i]
        co = hn - c
        oth_t = (F['h_top3'][i] * hn - st) if hn else 0.0
        F['p_other_top3_sh'][i] = shr(oth_t, co, ph_t, ALPHA) - ph_t
        hist.append((dates[i], win[i], top3[i], fs[i]))
for k, v in F.items():
    D[k] = v
D['p_logn'] = np.log1p(D.p_n)
log('features built')
D.to_pickle(f'{HERE}/_starts_features.pkl')
