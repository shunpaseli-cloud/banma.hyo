#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""② (当日馬体重＋騎手履歴, 既存WF) vs ⑤ (前走馬体重統一＋騎手履歴で再学習) のギャップ要因分解。
入力は読み取り専用（保存済み _wf_*.npz / _wf_models.npz / _race_boxes_by_condition.csv）。
出力はこのディレクトリのみ。本番リポジトリ・保護モデルは変更しない。
"""
import sys, os, json, hashlib, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
V = '/home/workdir/banma-hyo/validations'
SRC = f'{V}/retrain_prevweight_jockey_20261228'
IMP = f'{V}/feature29_importance_20261227'
sys.path.insert(0, IMP)
import baseline_check as BC

STAKE = 600
FEATS29 = ["est_moist", "sled_weight", "body_weight", "age", "sex_male", "sex_gelding", "field", "race_no", "gate", "umaban", "jockey_count", "horse_starts", "horse_prev_fin_mean", "moist_x_body", "moist_x_sled", "body_x_sled", "last5_fin_std", "last5_fin_mean", "same_jockey_n", "same_jockey_fin_mean", "same_moist_bucket_n", "same_moist_bucket_fin_mean", "sled_change_prev", "sled_change_vs_last3mean", "horse_win_streak", "horse_win_rate_10", "jockey_win_streak", "jockey_win_rate_100", "is_grade"]
EX7 = ["form_last1", "form_slope", "top3_streak", "class_up", "class_down", "wet_x_class_up", "sled_rel_band"]
NAMES = FEATS29 + EX7
BW3 = [2, 13, 15]
JK5 = [10, 18, 19, 26, 27]
T0 = time.time()
def log(*a): print(f'[{time.time()-T0:7.1f}s]', *a, flush=True)
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()

def load_pack(p):
    z = np.load(p, allow_pickle=True)
    return {k: z[k] for k in z.files}
P2 = load_pack(f'{IMP}/_wf_models.npz')
P5 = load_pack(f'{SRC}/_wf_prev_jkhist.npz')
assert np.array_equal(P2['model_of_row'], P5['model_of_row']) and np.array_equal(P2['kind'], P5['kind'])
MOR = P2['model_of_row']
IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
KEY = {(r, int(u)): i for r, u, i in zip(IDX.rid.values, IDX.u.values, IDX.i.values)}
BX = pd.read_csv(f'{SRC}/_race_boxes_by_condition.csv', encoding='utf-8-sig').set_index('rid')

races = BC.load_races()
for rc in races:
    rc['modeled'] = bool(BX.loc[rc['rid'], 'modeled'])
    if rc['modeled']:
        rc['idx'] = np.array([KEY[(rc['rid'], int(u))] for u in rc['u']])
        assert (MOR[rc['idx']] >= 0).all()
log('races loaded', len(races), 'modeled', sum(r['modeled'] for r in races))

# designs (36 cols): day = ② design, prev = ⑤ design. Differ only in cols 2,13,15.
XD = P2['design'][:, :36]
XP = P5['design'][:, :36]
mm = MOR >= 0
for j in range(36):
    if j in BW3: continue
    assert np.array_equal(np.nan_to_num(XD[mm, j], nan=-9e9), np.nan_to_num(XP[mm, j], nan=-9e9)), j

def design_variant(cols):
    """day design with the listed body-weight columns replaced by the previous-race-weight design."""
    X = XD.copy()
    for j in cols: X[:, j] = XP[:, j]
    return X

def score_rows(P, idx, X36):
    """raw score and per-feature contribution (36) for rows idx under model pack P with 36-feature design X36."""
    mor = MOR[idx]
    n = len(idx); raw = np.empty(n); C = np.zeros((n, 36)); Z = np.zeros((n, 36)); BE = np.zeros((n, 36))
    for h in range(n):
        m = mor[h]; hi = P['kind'][m] == 'hi'
        x = X36[idx[h]]
        w = 72 if hi else 36
        xx = np.concatenate([x, x]) if hi else x
        mu = P['mu'][m, :w]; sd = np.maximum(P['sd'][m, :w], 1e-9); b = P['b'][m]
        z = (np.where(np.isnan(xx), mu, xx) - mu) / sd
        c = b[1:w + 1] * z
        raw[h] = b[0] + c.sum()
        if hi:
            C[h] = c[:36] + c[36:]; Z[h] = z[:36] + z[36:]; BE[h] = b[1:37]  # note: hi beta differs per half; handled below
            BE[h] = np.nan  # placeholder, replaced below
        else:
            C[h] = c; Z[h] = z; BE[h] = b[1:37]
    return raw, C

def s0_of(rc, raw):
    hs = XD[rc['idx'], 24]
    pen = np.where(rc['mem'], 0.0, 0.05 * np.minimum(np.nan_to_num(hs, nan=0.0), 3.0))
    return np.maximum(raw, 0.001) - pen

def final_score(rc, s0):
    if rc['layer'] == '≤3歳':
        return s0 - np.where(rc['lowj'], 0.05 * float(np.std(s0)), 0.0)
    return s0

# condition: (pack, 36-col design)
CONDS = {
    '2': (P2, XD),
    '5': (P5, XP),
    'H_prev_all3': (P2, design_variant([2, 13, 15])),
    'H_prev_bw_only': (P2, design_variant([2])),
    'H_prev_moist_x_body_only': (P2, design_variant([13])),
    'H_prev_body_x_sled_only': (P2, design_variant([15])),
    'H_prev_bw_and_moist': (P2, design_variant([2, 13])),
    'H_prev_bw_and_sled': (P2, design_variant([2, 15])),
    'H_prev_moist_and_sled': (P2, design_variant([13, 15])),
    'R_5model_daybw': (P5, XD),   # reverse hybrid: retrained ⑤ model × 当日馬体重
}
EV = {}; SCORES = {}; RAWS = {}; CONTRIB = {}
max_err = 0.0
for c, (P, X) in CONDS.items():
    sc = []; raws = {}; cs = {}
    for rc in races:
        if not rc['modeled']:
            s0 = rc['s0']
        else:
            raw, C = score_rows(P, rc['idx'], X)
            raws[rc['rid']] = raw; cs[rc['rid']] = C
            s0 = s0_of(rc, raw)
            if c == '2': max_err = max(max_err, float(np.max(np.abs(s0 - rc['s0']))))
        sc.append(final_score(rc, s0))
    SCORES[c] = sc; RAWS[c] = raws; CONTRIB[c] = cs
    E = BC.evaluate(races, sc)
    E['zero'] = (E.cat == '0頭絡み').astype(int)
    E['modeled'] = [r['modeled'] for r in races]
    EV[c] = E
    log('scored', c, 'hits', int(E.hit.sum()), 'zero', int(E.zero.sum()))
log('② s0 reconstruction max err', max_err)
assert max_err < 1e-9

# verify against saved boxes
for c, col in [('2', '2_ideal_daybw_jkhist'), ('5', '5_retrain_prevbw_jkhist')]:
    saved = BX.loc[EV[c].rid]
    assert (saved[f'box_{col}'].values == EV[c].box.values).all(), c
    assert (saved[f'hit_{col}'].values == EV[c].hit.values).all(), c
assert (int(EV['2'].hit.sum()), int(EV['2'].zero.sum())) == (463, 678)
assert (int(EV['5'].hit.sum()), int(EV['5'].zero.sum())) == (445, 684)
log('saved boxes reproduced for ② and ⑤')

PERIODS = {'train_2023_2025': lambda d: d <= '2025-12-31', 'test_2026': lambda d: d >= '2026-01-01', 'all_2023_2026': lambda d: d >= '2023-01-01'}
LAYERS = ['≤3歳', '≥4歳平場', '重賞', '3層合計']
def agg(E, m):
    n = int(m.sum()); h = int(E.hit[m].sum())
    return dict(races=n, hits=h, hit_rate_pct=h / n * 100 if n else np.nan,
                pay_sum=float(E.pay[m].sum()), roi_pct=float(E.pay[m].sum()) / (n * STAKE) * 100 if n else np.nan,
                zero=int(E.zero[m].sum()))
def mask(E, pn, L):
    pm = E.date.map(PERIODS[pn]).values
    return pm if L == '3層合計' else pm & (E.layer == L).values

# ------------------------------------------------ 1. layer/period gap
rows = []
for pn in PERIODS:
    for L in LAYERS:
        m = mask(EV['2'], pn, L)
        a2 = agg(EV['2'], m); a5 = agg(EV['5'], m)
        mm_ = m & EV['2'].modeled.values
        rows.append(dict(period=pn, layer=L, races=a2['races'], modeled_races=int(mm_.sum()),
            hits_2=a2['hits'], hits_5=a5['hits'], hit_rate_2_pct=a2['hit_rate_pct'], hit_rate_5_pct=a5['hit_rate_pct'],
            roi_2_pct=a2['roi_pct'], roi_5_pct=a5['roi_pct'], zero_2=a2['zero'], zero_5=a5['zero'],
            gap_hits_2minus5=a2['hits'] - a5['hits'], gap_hit_rate_pt=a2['hit_rate_pct'] - a5['hit_rate_pct'],
            gap_roi_pt_2minus5=a2['roi_pct'] - a5['roi_pct'], gap_zero_2minus5=a2['zero'] - a5['zero'],
            box_changed_races=int(((EV['2'].box != EV['5'].box) & m).sum()),
            box_changed_outside_modeled=int(((EV['2'].box != EV['5'].box) & m & ~EV['2'].modeled.values).sum())))
GAP = pd.DataFrame(rows)
GAP.round(4).to_csv(f'{HERE}/gap_summary_by_layer.csv', index=False, encoding='utf-8-sig')
print(GAP.round(3).to_string())

# ------------------------------------------------ hybrids
hrows = []
for pn in PERIODS:
    for L in ['≤3歳', '3層合計']:
        m = mask(EV['2'], pn, L)
        for c in CONDS:
            a = agg(EV[c], m)
            hrows.append(dict(period=pn, layer=L, condition=c, **a))
HY = pd.DataFrame(hrows)
HY.round(4).to_csv(f'{HERE}/hybrid_counterfactual_metrics.csv', index=False, encoding='utf-8-sig')
print(HY[HY.layer == '3層合計'].round(3).to_string())

np.save(f'{HERE}/_placeholder.npy', np.zeros(1))
import pickle
pickle.dump(dict(EV=EV, RAWS=RAWS, CONTRIB=CONTRIB, races=None), open(f'{HERE}/_cache_eval.pkl', 'wb'))
log('stage1 done')
