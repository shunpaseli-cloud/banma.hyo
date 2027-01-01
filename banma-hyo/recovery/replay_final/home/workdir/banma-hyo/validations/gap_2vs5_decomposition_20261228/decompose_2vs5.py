#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""② (当日馬体重＋騎手履歴, 既存WF) vs ⑤ (前走馬体重統一＋騎手履歴で再学習) のギャップ要因分解。
入力は読み取り専用: retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz, _race_boxes_by_condition.csv,
feature29_importance_20261227/_wf_models.npz, baseline_check（replay）。
出力はこのディレクトリのみ。本番リポジトリ・保護モデルは変更しない。

スコア: raw = b0 + Σ_j b_j z_j,  z_j = (impute(x_j) - mu_j)/sd_j （高水分 hi モデルは [x, x] の72列で、特徴 j の寄与は前半＋後半）。
最終スコア = max(raw,0.001) − 連勝ペナルティ − 低信頼騎手ペナルティ（≤3歳は top3 方式で上位3頭がBOX）。
ハイブリッド H = ②モデル × 前走馬体重3特徴（騎手は履歴のまま）。
恒等分解（レース内コントラスト Δ = 平均(②BOXのみの馬) − 平均(⑤BOXのみの馬)）:
  ΔC②_j − ΔC⑤_j = [ΔC②_j − ΔCH_j]（入力変化効果） + [ΔCH_j − ΔC⑤_j]（重み再配分効果）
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

PROT_EXPECT = {'learned_model.json': 'e657cd397eccf5ca5b256d5ece69422b7fe0cffd8cb595663e4bf475ee403893',
               'learned_model_y_signals_p9.json': '5194e13b06009d7527f4bde7bffa3ec7765c66ada4b689f324290566e0851ca3',
               'learned_model_rain.json': '470165d1cbf0e1b46c691ca1c75221e31ec5918b523de7555401effc8844255b'}
def prot_hashes():
    out = {}
    for repo in [f'{V}/pipeline_deploy_20261228/repo', f'{V}/proposal1_prod_20261227/repo']:
        for f, h in PROT_EXPECT.items():
            p = f'{repo}/frontend/src/data/{f}'
            g = sha(p); out[p] = dict(sha256=g, unchanged=g == h)
    return out
PROT_BEFORE = prot_hashes()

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
RACE = {}
for rc in races:
    rc['modeled'] = bool(BX.loc[rc['rid'], 'modeled'])
    if rc['modeled']:
        rc['idx'] = np.array([KEY[(rc['rid'], int(u))] for u in rc['u']])
        assert (MOR[rc['idx']] >= 0).all()
        assert rc['method'] == 'top3' and not rc['mem'].any()
    RACE[rc['rid']] = rc
log('races loaded', len(races), 'modeled', sum(r['modeled'] for r in races))

XD = P2['design'][:, :36].astype(float)
XP = P5['design'][:, :36].astype(float)
mm = MOR >= 0
for j in range(36):
    if j in BW3: continue
    assert np.array_equal(np.nan_to_num(XD[mm, j], nan=-9e9), np.nan_to_num(XP[mm, j], nan=-9e9)), j
DAY_BW = XD[:, 2]; PREV_BW = XP[:, 2]

def design_variant(cols):
    X = XD.copy()
    for j in cols: X[:, j] = XP[:, j]
    return X

def score_rows(P, idx, X36):
    n = len(idx); raw = np.empty(n); C = np.zeros((n, 36))
    for h in range(n):
        m = MOR[idx[h]]; hi = P['kind'][m] == 'hi'
        x = X36[idx[h]]; w = 72 if hi else 36
        xx = np.concatenate([x, x]) if hi else x
        mu = P['mu'][m, :w]; sd = np.maximum(P['sd'][m, :w], 1e-9); b = P['b'][m]
        z = (np.where(np.isnan(xx), mu, xx) - mu) / sd
        c = b[1:w + 1] * z
        raw[h] = b[0] + c.sum()
        C[h] = c[:36] + c[36:] if hi else c
    assert np.allclose(raw, [raw[h] for h in range(n)])
    return raw, C

def s0_of(rc, raw):
    hs = XD[rc['idx'], 24]
    pen = np.where(rc['mem'], 0.0, 0.05 * np.minimum(np.nan_to_num(hs, nan=0.0), 3.0))
    return np.maximum(raw, 0.001) - pen

def final_score(rc, s0):
    if rc['layer'] == '≤3歳':
        return s0 - np.where(rc['lowj'], 0.05 * float(np.std(s0)), 0.0)
    return s0

CONDS = {
    '2': (P2, XD),
    '5': (P5, XP),
    'H_prev_all3': (P2, design_variant([2, 13, 15])),
    'H_prev_body_weight_only': (P2, design_variant([2])),
    'H_prev_moist_x_body_only': (P2, design_variant([13])),
    'H_prev_body_x_sled_only': (P2, design_variant([15])),
    'H_prev_bw_and_moist': (P2, design_variant([2, 13])),
    'H_prev_bw_and_sled': (P2, design_variant([2, 15])),
    'H_prev_moist_and_sled': (P2, design_variant([13, 15])),
    'R_5model_x_daybw': (P5, XD),
}
EV = {}; RAWS = {}; CONTRIB = {}; FINAL = {}
max_err = 0.0
for c, (P, X) in CONDS.items():
    sc = []; raws = {}; cs = {}
    for rc in races:
        if not rc['modeled']:
            s0 = rc['s0']
        else:
            raw, Cm = score_rows(P, rc['idx'], X)
            # additivity check
            assert np.max(np.abs(Cm.sum(1) + P['b'][MOR[rc['idx']], 0] - raw)) < 1e-9
            raws[rc['rid']] = raw; cs[rc['rid']] = Cm
            s0 = s0_of(rc, raw)
            if c == '2': max_err = max(max_err, float(np.max(np.abs(s0 - rc['s0']))))
        sc.append(final_score(rc, s0))
    RAWS[c] = raws; CONTRIB[c] = cs; FINAL[c] = {rc['rid']: s for rc, s in zip(races, sc)}
    E = BC.evaluate(races, sc)
    E['zero'] = (E.cat == '0頭絡み').astype(int)
    E['modeled'] = [r['modeled'] for r in races]
    EV[c] = E
    log('scored', c, 'hits', int(E.hit.sum()), 'zero', int(E.zero.sum()))
assert max_err < 1e-9
for c, col in [('2', '2_ideal_daybw_jkhist'), ('5', '5_retrain_prevbw_jkhist')]:
    saved = BX.loc[EV[c].rid]
    assert (saved[f'box_{col}'].values == EV[c].box.values).all(), c
    assert (saved[f'hit_{col}'].values == EV[c].hit.values).all(), c
assert (int(EV['2'].hit.sum()), int(EV['2'].zero.sum())) == (463, 678)
assert (int(EV['5'].hit.sum()), int(EV['5'].zero.sum())) == (445, 684)
log('② s0 recon max err', max_err, '; saved boxes reproduced')

PERIODS = {'train_2023_2025': lambda d: d <= '2025-12-31', 'test_2026': lambda d: d >= '2026-01-01', 'all_2023_2026': lambda d: d >= '2023-01-01'}
LAYERS = ['≤3歳', '≥4歳平場', '重賞', '3層合計']
BASE = EV['2'][['rid', 'date', 'layer', 'modeled']].copy()
BASE['period'] = np.where(BASE.date <= '2025-12-31', 'train_2023_2025', 'test_2026')
for c in CONDS:
    for k in ['box', 'hit', 'pay', 'zero', 'cat']:
        BASE[f'{k}_{c}'] = EV[c][k].values

def agg(c, m):
    n = int(m.sum()); h = int(BASE.loc[m, f'hit_{c}'].sum()); pay = float(BASE.loc[m, f'pay_{c}'].sum())
    return dict(races=n, hits=h, hit_rate_pct=h / n * 100 if n else np.nan, pay_sum=pay,
                roi_pct=pay / (n * STAKE) * 100 if n else np.nan, zero=int(BASE.loc[m, f'zero_{c}'].sum()))
def mask(pn, L):
    pm = BASE.date.map(PERIODS[pn]).values
    return pm if L == '3層合計' else pm & (BASE.layer == L).values

# =============================================================== 1. layer / period gap
rows = []
for pn in PERIODS:
    for L in LAYERS:
        m = mask(pn, L)
        a2 = agg('2', m); a5 = agg('5', m)
        rows.append(dict(period=pn, layer=L, races=a2['races'], modeled_races=int((m & BASE.modeled.values).sum()),
            hits_2=a2['hits'], hits_5=a5['hits'], hit_rate_2_pct=a2['hit_rate_pct'], hit_rate_5_pct=a5['hit_rate_pct'],
            roi_2_pct=a2['roi_pct'], roi_5_pct=a5['roi_pct'], zero_2=a2['zero'], zero_5=a5['zero'],
            gap_hits_2minus5=a2['hits'] - a5['hits'], gap_hit_rate_pt_2minus5=a2['hit_rate_pct'] - a5['hit_rate_pct'],
            gap_roi_pt_2minus5=a2['roi_pct'] - a5['roi_pct'], gap_zero_2minus5=a2['zero'] - a5['zero'],
            box_changed_races=int(((BASE.box_2 != BASE.box_5) & m).sum()),
            box_changed_outside_modeled=int(((BASE.box_2 != BASE.box_5) & m & ~BASE.modeled.values).sum())))
GAP = pd.DataFrame(rows)
# check: all gap from ≤3歳
for pn in PERIODS:
    g = GAP[GAP.period == pn].set_index('layer')
    for col in ['gap_hits_2minus5', 'gap_zero_2minus5']:
        assert g.loc['3層合計', col] == g.loc['≤3歳', col] and g.loc['≥4歳平場', col] == 0 and g.loc['重賞', col] == 0
    assert (GAP[(GAP.period == pn) & (GAP.layer.isin(['≥4歳平場', '重賞']))].box_changed_races == 0).all()
GAP.round(4).to_csv(f'{HERE}/gap_summary_by_layer.csv', index=False, encoding='utf-8-sig')
log('gap summary written')

# =============================================================== hybrids
hrows = []
for pn in PERIODS:
    for L in ['≤3歳', '3層合計']:
        m = mask(pn, L)
        a2 = agg('2', m); a5 = agg('5', m)
        for c in CONDS:
            a = agg(c, m)
            hrows.append(dict(period=pn, layer=L, condition=c, **a,
                              d_hits_vs_2=a['hits'] - a2['hits'], d_roi_pt_vs_2=a['roi_pct'] - a2['roi_pct'], d_zero_vs_2=a['zero'] - a2['zero'],
                              box_changed_vs_2=int(((BASE.box_2 != BASE[f'box_{c}']) & m).sum())))
HY = pd.DataFrame(hrows)
HY.round(4).to_csv(f'{HERE}/hybrid_counterfactual_metrics.csv', index=False, encoding='utf-8-sig')

def hy(pn, L, c):
    r = HY[(HY.period == pn) & (HY.layer == L) & (HY.condition == c)].iloc[0]
    return r
dec_rows = []
for pn in PERIODS:
    for L in ['3層合計', '≤3歳']:
        a2 = hy(pn, L, '2'); a5 = hy(pn, L, '5'); aH = hy(pn, L, 'H_prev_all3'); aR = hy(pn, L, 'R_5model_x_daybw')
        gh = a2.hits - a5.hits; gr = a2.roi_pct - a5.roi_pct
        ih = a2.hits - aH.hits; ir = a2.roi_pct - aH.roi_pct          # input change effect (② -> H)
        wh = aH.hits - a5.hits; wr = aH.roi_pct - a5.roi_pct          # reweighting effect (H -> ⑤)
        assert ih + wh == gh
        row = dict(period=pn, layer=L, races=int(a2.races),
                   hits_2=int(a2.hits), hits_H_input_only=int(aH.hits), hits_5=int(a5.hits), hits_R_5model_daybw=int(aR.hits),
                   gap_hits=int(gh), input_effect_hits=int(ih), reweight_effect_hits=int(wh),
                   input_share_hits_pct=(ih / gh * 100) if gh else np.nan, reweight_share_hits_pct=(wh / gh * 100) if gh else np.nan,
                   roi_2=a2.roi_pct, roi_H_input_only=aH.roi_pct, roi_5=a5.roi_pct, roi_R_5model_daybw=aR.roi_pct,
                   gap_roi_pt=gr, input_effect_roi_pt=ir, reweight_effect_roi_pt=wr,
                   input_share_roi_pct=(ir / gr * 100) if gr else np.nan, reweight_share_roi_pct=(wr / gr * 100) if gr else np.nan,
                   zero_2=int(a2.zero), zero_H=int(aH.zero), zero_5=int(a5.zero),
                   gap_zero=int(a2.zero - a5.zero), input_effect_zero=int(a2.zero - aH.zero), reweight_effect_zero=int(aH.zero - a5.zero))
        # individual / pair swaps (② model, listed columns day -> prev)
        for c in ['H_prev_body_weight_only', 'H_prev_moist_x_body_only', 'H_prev_body_x_sled_only', 'H_prev_bw_and_moist', 'H_prev_bw_and_sled', 'H_prev_moist_and_sled']:
            a = hy(pn, L, c)
            row[f'{c}_hits'] = int(a.hits); row[f'{c}_d_hits_vs_2'] = int(a.hits - a2.hits)
            row[f'{c}_roi'] = a.roi_pct; row[f'{c}_d_roi_pt_vs_2'] = a.roi_pct - a2.roi_pct
            row[f'{c}_zero'] = int(a.zero); row[f'{c}_d_zero_vs_2'] = int(a.zero - a2.zero)
        dec_rows.append(row)
DEC = pd.DataFrame(dec_rows)
DEC.round(4).to_csv(f'{HERE}/hybrid_decomposition.csv', index=False, encoding='utf-8-sig')
log('hybrids written')

# =============================================================== 2. hit-difference races
def bset(s): return set(int(x) for x in str(s).split('-'))
def pos_of(rc, u): return int(np.where(rc['u'] == u)[0][0])

M = BASE[BASE.modeled].copy()
recs = []
for _, r in M.iterrows():
    rc = RACE[r.rid]
    b2 = bset(r.box_2); b5 = bset(r.box_5)
    only2 = sorted(b2 - b5); only5 = sorted(b5 - b2)
    top3 = set(rc['top3set'])
    if r.hit_2 == 1 and r.hit_5 == 0: grp = 'only2_hit'
    elif r.hit_2 == 0 and r.hit_5 == 1: grp = 'only5_hit'
    elif r.hit_2 == 1 and r.hit_5 == 1: grp = 'both_hit'
    else: grp = 'both_miss'
    idx = rc['idx']
    day = DAY_BW[idx]; prev = PREV_BW[idx]
    def stats(us):
        if not us: return dict(n=0, diff_mean=np.nan, abs_mean=np.nan, prev_missing=0, day_missing=0, cmp=0)
        ps = [pos_of(rc, u) for u in us]
        d = day[ps]; p = prev[ps]
        ok = np.isfinite(d) & np.isfinite(p)
        return dict(n=len(us), diff_mean=float(np.mean((d - p)[ok])) if ok.any() else np.nan,
                    abs_mean=float(np.mean(np.abs(d - p)[ok])) if ok.any() else np.nan,
                    prev_missing=int((~np.isfinite(p)).sum()), day_missing=int((~np.isfinite(d)).sum()), cmp=int(ok.sum()))
    s_o2 = stats(only2); s_o5 = stats(only5)
    top3_u = [int(u) for u in rc['u'] if int(u) in top3]
    s_t3 = stats(top3_u); s_all = stats([int(u) for u in rc['u']])
    # score margins (final score): mean(②BOXのみ) - mean(⑤BOXのみ)
    def marg(c):
        if not only2: return np.nan
        s = FINAL[c][r.rid]
        return float(np.mean([s[pos_of(rc, u)] for u in only2]) - np.mean([s[pos_of(rc, u)] for u in only5]))
    def rmarg(c):
        if not only2: return np.nan
        s = RAWS[c][r.rid]
        return float(np.mean([s[pos_of(rc, u)] for u in only2]) - np.mean([s[pos_of(rc, u)] for u in only5]))
    rec = dict(rid=r.rid, date=r.date, period=r.period, layer=r.layer, group=grp, box_changed=bool(only2), swap_size=len(only2),
               box_2=r.box_2, box_5=r.box_5, hit_2=int(r.hit_2), hit_5=int(r.hit_5), pay_2=float(r.pay_2), pay_5=float(r.pay_5),
               zero_2=int(r.zero_2), zero_5=int(r.zero_5), cat_2=r.cat_2, cat_5=r.cat_5,
               top3='-'.join(map(str, sorted(top3))),
               horses_only_in_2='-'.join(map(str, only2)), horses_only_in_5='-'.join(map(str, only5)),
               only2_horses_in_top3=sum(u in top3 for u in only2), only5_horses_in_top3=sum(u in top3 for u in only5),
               field=len(rc['u']))
    for nm, s in [('swap_only2', s_o2), ('swap_only5', s_o5), ('top3', s_t3), ('all_horses', s_all)]:
        for k, v in s.items(): rec[f'{nm}_{k}'] = v
    # swapped horse body weights listed
    rec['swap_only2_day_bw'] = '-'.join('NA' if not np.isfinite(day[pos_of(rc, u)]) else f'{day[pos_of(rc, u)]:.0f}' for u in only2)
    rec['swap_only2_prev_bw'] = '-'.join('NA' if not np.isfinite(prev[pos_of(rc, u)]) else f'{prev[pos_of(rc, u)]:.0f}' for u in only2)
    rec['swap_only5_day_bw'] = '-'.join('NA' if not np.isfinite(day[pos_of(rc, u)]) else f'{day[pos_of(rc, u)]:.0f}' for u in only5)
    rec['swap_only5_prev_bw'] = '-'.join('NA' if not np.isfinite(prev[pos_of(rc, u)]) else f'{prev[pos_of(rc, u)]:.0f}' for u in only5)
    for c in ['2', 'H_prev_all3', '5']:
        rec[f'final_margin_{c}'] = marg(c); rec[f'raw_margin_{c}'] = rmarg(c)
        rec[f'hit_{c}'] = int(r[f'hit_{c}']); rec[f'box_{c}'] = r[f'box_{c}']
    recs.append(rec)
HD = pd.DataFrame(recs)
HD.to_csv(f'{HERE}/hit_diff_races.csv', index=False, encoding='utf-8-sig')

# summary of diff races
srows = []
for pn in list(PERIODS):
    d0 = HD if pn == 'all_2023_2026' else HD[HD.period == pn]
    for grp in ['only2_hit', 'only5_hit', 'both_hit', 'both_miss', 'box_changed_same_outcome', 'box_same', 'all_modeled']:
        if grp == 'box_changed_same_outcome': d = d0[d0.box_changed & d0.group.isin(['both_hit', 'both_miss'])]
        elif grp == 'box_same': d = d0[~d0.box_changed]
        elif grp == 'all_modeled': d = d0
        else: d = d0[d0.group == grp]
        row = dict(period=pn, group=grp, races=len(d),
                   pay_2=float(d.pay_2.sum()), pay_5=float(d.pay_5.sum()),
                   hits_2=int(d.hit_2.sum()), hits_5=int(d.hit_5.sum()), zero_2=int(d.zero_2.sum()), zero_5=int(d.zero_5.sum()),
                   swap1=int((d.swap_size == 1).sum()), swap2=int((d.swap_size == 2).sum()), swap3=int((d.swap_size == 3).sum()))
        for nm in ['swap_only2', 'swap_only5', 'top3', 'all_horses']:
            n = int(d[f'{nm}_n'].sum()); pm = int(d[f'{nm}_prev_missing'].sum()); cmp_ = int(d[f'{nm}_cmp'].sum())
            w = d[f'{nm}_cmp']
            row[f'{nm}_horses'] = n
            row[f'{nm}_prev_missing'] = pm
            row[f'{nm}_prev_missing_pct'] = pm / n * 100 if n else np.nan
            row[f'{nm}_day_missing'] = int(d[f'{nm}_day_missing'].sum())
            row[f'{nm}_bw_diff_mean_kg'] = float(np.average(d[f'{nm}_diff_mean'], weights=w)) if cmp_ else np.nan
            row[f'{nm}_bw_absdiff_mean_kg'] = float(np.average(d[f'{nm}_abs_mean'], weights=w)) if cmp_ else np.nan
            # races with at least one prev-missing horse in the set
            row[f'{nm}_races_with_prev_missing'] = int((d[f'{nm}_prev_missing'] > 0).sum())
        for c in ['2', 'H_prev_all3', '5']:
            row[f'final_margin_mean_{c}'] = float(d[f'final_margin_{c}'].mean()) if d.box_changed.any() else np.nan
        srows.append(row)
HS = pd.DataFrame(srows)
HS.round(4).to_csv(f'{HERE}/hit_diff_summary.csv', index=False, encoding='utf-8-sig')
log('hit diff written')

# =============================================================== 3. feature decomposition
def contrast(rid, only2, only5):
    rc = RACE[rid]
    a = [pos_of(rc, u) for u in only2]; b = [pos_of(rc, u) for u in only5]
    return a, b

frows = []   # per race x feature
for _, r in HD[HD.box_changed].iterrows():
    only2 = [int(x) for x in r.horses_only_in_2.split('-')]; only5 = [int(x) for x in r.horses_only_in_5.split('-')]
    a, b = contrast(r.rid, only2, only5)
    dC = {}
    for c in ['2', 'H_prev_all3', '5']:
        Cm = CONTRIB[c][r.rid]
        dC[c] = Cm[a].mean(0) - Cm[b].mean(0)
    for j in range(36):
        frows.append(dict(rid=r.rid, period=r.period, group=r.group, feature_idx=j, feature=NAMES[j],
                          dC_2=dC['2'][j], dC_H=dC['H_prev_all3'][j], dC_5=dC['5'][j],
                          gap=dC['2'][j] - dC['5'][j], input_effect=dC['2'][j] - dC['H_prev_all3'][j],
                          reweight_effect=dC['H_prev_all3'][j] - dC['5'][j]))
FR = pd.DataFrame(frows)
FR.to_csv(f'{HERE}/_feature_contrast_by_race.csv', index=False, encoding='utf-8-sig')

# identity check per race: sum_j gap = raw margin ② - raw margin ⑤
chk = FR.groupby('rid')[['gap', 'input_effect', 'reweight_effect', 'dC_2', 'dC_5', 'dC_H']].sum()
hm = HD.set_index('rid')
e1 = float(np.max(np.abs(chk.gap - (hm.loc[chk.index, 'raw_margin_2'] - hm.loc[chk.index, 'raw_margin_5']))))
e2 = float(np.max(np.abs(chk.input_effect - (hm.loc[chk.index, 'raw_margin_2'] - hm.loc[chk.index, 'raw_margin_H_prev_all3']))))
e3 = float(np.max(np.abs(chk.reweight_effect - (hm.loc[chk.index, 'raw_margin_H_prev_all3'] - hm.loc[chk.index, 'raw_margin_5']))))
e4 = float(np.max(np.abs(chk.gap - chk.input_effect - chk.reweight_effect)))
log('identity max errors', e1, e2, e3, e4)
assert max(e1, e2, e3, e4) < 1e-9

# non-BW input effect must be 0
nb = FR[~FR.feature_idx.isin(BW3)]
assert float(np.max(np.abs(nb.input_effect))) < 1e-12

SETS = {
    'only2_hit': lambda d: d.group == 'only2_hit',
    'only5_hit': lambda d: d.group == 'only5_hit',
    'hit_diff_all(only2+only5)': lambda d: d.group.isin(['only2_hit', 'only5_hit']),
    'box_changed_all': lambda d: d.group.notna(),
}
grow = []
for pn in PERIODS:
    fp = FR if pn == 'all_2023_2026' else FR[FR.period == pn]
    for sn, f in SETS.items():
        d = fp[f(fp)]
        nr = d.rid.nunique()
        if nr == 0: continue
        g = d.groupby(['feature_idx', 'feature'])[['dC_2', 'dC_H', 'dC_5', 'gap', 'input_effect', 'reweight_effect']].sum() / nr
        tot = g.gap.sum()
        for (j, nm), rr in g.iterrows():
            grow.append(dict(period=pn, race_set=sn, races=nr, feature_idx=j, feature=nm,
                             feature_group=('body_weight3' if j in BW3 else 'jockey5' if j in JK5 else 'extra7' if j >= 29 else 'other'),
                             mean_contrast_2=rr.dC_2, mean_contrast_H=rr.dC_H, mean_contrast_5=rr.dC_5,
                             gap_2minus5=rr.gap, input_effect=rr.input_effect, reweight_effect=rr.reweight_effect,
                             share_of_total_gap_pct=(rr.gap / tot * 100) if tot else np.nan))
        grow.append(dict(period=pn, race_set=sn, races=nr, feature_idx=-1, feature='__TOTAL_36__', feature_group='total',
                         mean_contrast_2=g.dC_2.sum(), mean_contrast_H=g.dC_H.sum(), mean_contrast_5=g.dC_5.sum(),
                         gap_2minus5=tot, input_effect=g.input_effect.sum(), reweight_effect=g.reweight_effect.sum(), share_of_total_gap_pct=100.0))
        for gname, cols in [('__SUBTOTAL_body_weight3__', BW3), ('__SUBTOTAL_jockey5__', JK5), ('__SUBTOTAL_extra7__', list(range(29, 36)))]:
            gg = g[g.index.get_level_values(0).isin(cols)]
            grow.append(dict(period=pn, race_set=sn, races=nr, feature_idx=-1, feature=gname, feature_group='subtotal',
                             mean_contrast_2=gg.dC_2.sum(), mean_contrast_H=gg.dC_H.sum(), mean_contrast_5=gg.dC_5.sum(),
                             gap_2minus5=gg.gap.sum(), input_effect=gg.input_effect.sum(), reweight_effect=gg.reweight_effect.sum(),
                             share_of_total_gap_pct=(gg.gap.sum() / tot * 100) if tot else np.nan))
FG = pd.DataFrame(grow)
FG['rank_by_gap_within_29'] = np.nan
for (pn, sn), d in FG.groupby(['period', 'race_set']):
    sel = d[(d.feature_idx >= 0) & (d.feature_idx < 29)].sort_values('gap_2minus5', ascending=False)
    FG.loc[sel.index, 'rank_by_gap_within_29'] = np.arange(1, len(sel) + 1)
FG.round(6).to_csv(f'{HERE}/feature29_gap_decomposition.csv', index=False, encoding='utf-8-sig')
log('feature decomposition written')

# =============================================================== protection
PROT_AFTER = prot_hashes()
assert PROT_AFTER == PROT_BEFORE
info = dict(s0_recon_max_err_2=max_err, identity_max_err=dict(gap=e1, input=e2, reweight=e3, additive=e4),
            protection_before=PROT_BEFORE, protection_after=PROT_AFTER,
            protection_all_unchanged=all(v['unchanged'] for v in PROT_AFTER.values()))
json.dump(info, open(f'{HERE}/_run_info.json', 'w'), ensure_ascii=False, indent=1, default=str)
print(json.dumps({k: v for k, v in info.items() if k.startswith(('s0', 'identity', 'protection_all'))}, indent=1))
for p, v in PROT_AFTER.items(): print('sha256', p, v)
log('done')
