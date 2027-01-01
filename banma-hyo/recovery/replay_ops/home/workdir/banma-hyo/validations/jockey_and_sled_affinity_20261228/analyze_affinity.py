#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""T-150 本体: 記述集計・時系列再現性・特徴量評価。part1_features.py が作る _starts_features.pkl を使う。"""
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
SEED = 20261228; NBOOT = 2000; ALPHA = 5.0
LAYERS = ['≤3歳', '≥4歳平場', '重賞']
D = pd.read_pickle(f'{HERE}/_starts_features.pkl')
ABS_NAMES = ['A1_<600', 'A2_600-669', 'A3_670-739', 'A4_>=740']
Q = [-7.7777777777777715, 2.0, 7.777777777777828]
REL_NAMES = [f'R1_rel<{Q[0]:.1f}', f'R2_[{Q[0]:.1f},{Q[1]:.1f})', f'R3_[{Q[1]:.1f},{Q[2]:.1f})', f'R4_rel>={Q[2]:.1f}']
INFO = {}

def shr(s, c, prior, a=ALPHA): return (s + a * prior) / (c + a)

def boot_diff(df, col, a, b, cluster='horse_key', nboot=NBOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    groups = df[cluster].values
    uniq, inv = np.unique(groups, return_inverse=True)
    y = df[col].values.astype(float); a = np.asarray(a, bool); b = np.asarray(b, bool)
    obs = (y[a].mean() - y[b].mean()) if a.any() and b.any() else np.nan
    G = len(uniq)
    sa = np.bincount(inv, weights=y * a, minlength=G); na = np.bincount(inv, weights=a.astype(float), minlength=G)
    sb = np.bincount(inv, weights=y * b, minlength=G); nb = np.bincount(inv, weights=b.astype(float), minlength=G)
    diffs = []
    for _ in range(nboot):
        idx = rng.integers(0, G, G)
        A = na[idx].sum(); B = nb[idx].sum()
        if A > 0 and B > 0: diffs.append(sa[idx].sum() / A - sb[idx].sum() / B)
    diffs = np.array(diffs)
    if len(diffs) == 0: return obs, np.nan, np.nan, np.nan
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    p = 2 * min((diffs <= 0).mean(), (diffs >= 0).mean())
    return obs, lo, hi, min(p, 1.0)

def auc(y, s):
    y = np.asarray(y); s = np.asarray(s, dtype=float); ok = ~np.isnan(s)
    y, s = y[ok], s[ok]
    if len(y) == 0 or y.sum() == 0 or y.sum() == len(y): return np.nan
    r = stats.rankdata(s); n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)

def within_race_corr(df, f, y):
    d = df[[f, y, 'rid']].dropna()
    fc = d[f] - d.groupby('rid')[f].transform('mean'); yc = d[y] - d.groupby('rid')[y].transform('mean')
    if fc.std() == 0 or yc.std() == 0: return np.nan
    return float(np.corrcoef(fc, yc)[0, 1])

# =====================================================================
# A. 橇帯 × 馬 記述集計
# =====================================================================
def horse_band_stats(df, col, names, prefix):
    rows = []
    for h, g in df.groupby('horse_key'):
        rec = dict(horse_key=h, horse=g.horse.iloc[0], starts_total=len(g), wins_total=int(g.win.sum()), top3_total=int(g.top3.sum()),
                   win_rate_total=g.win.mean(), top3_rate_total=g.top3.mean(), fin_total=g.fin_score.mean(),
                   layers='/'.join(sorted(g.layer_ja.unique())), sled_min=g.sled.min(), sled_max=g.sled.max(),
                   starts_2026=int((g.split == 'test2026').sum()))
        for b, nm in enumerate(names):
            s = g[g[col] == b]
            rec[f'{prefix}starts_{nm}'] = len(s); rec[f'{prefix}wins_{nm}'] = int(s.win.sum()); rec[f'{prefix}top3_{nm}'] = int(s.top3.sum())
            rec[f'{prefix}win_rate_{nm}'] = s.win.mean() if len(s) else np.nan
            rec[f'{prefix}top3_rate_{nm}'] = s.top3.mean() if len(s) else np.nan
            rec[f'{prefix}fin_{nm}'] = s.fin_score.mean() if len(s) else np.nan
        rows.append(rec)
    return pd.DataFrame(rows)

HA = horse_band_stats(D, 'abs_b', ABS_NAMES, 'abs_')
HR = horse_band_stats(D, 'rel_b', REL_NAMES, 'rel_')
HS = HA.merge(HR.drop(columns=['horse', 'starts_total', 'wins_total', 'top3_total', 'win_rate_total', 'top3_rate_total', 'fin_total', 'layers', 'sled_min', 'sled_max', 'starts_2026']), on='horse_key')

def spread(row, prefix, names, metric, minn=3):
    vals = [(row[f'{prefix}{metric}_{nm}'], nm, row[f'{prefix}starts_{nm}']) for nm in names if row[f'{prefix}starts_{nm}'] >= minn]
    if len(vals) < 2: return pd.Series(dict(spread=np.nan, best=None, worst=None, nbands=len(vals)))
    vals.sort()
    return pd.Series(dict(spread=vals[-1][0] - vals[0][0], best=vals[-1][1], worst=vals[0][1], nbands=len(vals)))

for prefix, names in (('abs_', ABS_NAMES), ('rel_', REL_NAMES)):
    for metric in ('top3_rate', 'win_rate'):
        sp = HS.apply(lambda r: spread(r, prefix, names, metric), axis=1)
        HS[f'{prefix}{metric}_spread'] = sp.spread; HS[f'{prefix}{metric}_best'] = sp.best; HS[f'{prefix}{metric}_worst'] = sp.worst
        HS[f'{prefix}bands_ge3'] = sp.nbands
HS.to_csv(f'{HERE}/horse_sled_band_stats.csv', index=False, encoding='utf-8-sig', float_format='%.4f')

# 代表スペシャリスト（全期間、通算15走以上・2026年出走あり・最良帯と最悪帯が各5走以上）
spec_rows = []
for prefix, names, label in (('abs_', ABS_NAMES, 'abs4'), ('rel_', REL_NAMES, 'rel4')):
    E = HS[(HS.starts_total >= 15) & (HS.starts_2026 >= 1)].copy()
    ok = []
    for _, r in E.iterrows():
        b, w = r[f'{prefix}top3_rate_best'], r[f'{prefix}top3_rate_worst']
        ok.append(b is not None and w is not None and r[f'{prefix}starts_{b}'] >= 5 and r[f'{prefix}starts_{w}'] >= 5)
    E = E[np.array(ok, bool)]
    E = E.sort_values(f'{prefix}top3_rate_spread', ascending=False)
    INFO[f'{label}_specialist_eligible_horses'] = int(len(E))
    for rank, (_, r) in enumerate(E.head(12).iterrows(), 1):
        b, w = r[f'{prefix}top3_rate_best'], r[f'{prefix}top3_rate_worst']
        spec_rows.append(dict(scheme=label, rank=rank, horse=r.horse, layers=r.layers, starts_total=r.starts_total, win_rate_total=r.win_rate_total,
                              best_band=b, best_starts=r[f'{prefix}starts_{b}'], best_wins=r[f'{prefix}wins_{b}'], best_win_rate=r[f'{prefix}win_rate_{b}'], best_top3_rate=r[f'{prefix}top3_rate_{b}'],
                              worst_band=w, worst_starts=r[f'{prefix}starts_{w}'], worst_wins=r[f'{prefix}wins_{w}'], worst_win_rate=r[f'{prefix}win_rate_{w}'], worst_top3_rate=r[f'{prefix}top3_rate_{w}'],
                              top3_spread=r[f'{prefix}top3_rate_spread']))
pd.DataFrame(spec_rows).to_csv(f'{HERE}/sled_top_specialists.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
log('descriptive sled done')

# =====================================================================
# B. 橇帯 時系列再現性 train -> 2026
# =====================================================================
TR = D[D.split == 'train']; TE = D[D.split == 'test2026'].copy()

def train_band_table(col, names):
    rows = []
    for h, g in TR.groupby('horse_key'):
        rec = dict(horse_key=h, n=len(g), top3=g.top3.mean(), win=g.win.mean(), fin=g.fin_score.mean())
        for b, nm in enumerate(names):
            s = g[g[col] == b]
            rec[f'n_{b}'] = len(s); rec[f'top3_{b}'] = s.top3.mean() if len(s) else np.nan
            rec[f'win_{b}'] = s.win.mean() if len(s) else np.nan; rec[f'fin_{b}'] = s.fin_score.mean() if len(s) else np.nan
        rows.append(rec)
    return pd.DataFrame(rows).set_index('horse_key')

repro = []
def contrast_row(analysis, definition, sample, layer, sub, a, b, cluster='horse_key', extra=None):
    rec = dict(analysis=analysis, definition=definition, sample=sample, layer=layer,
               horses=int(sub.horse_key.nunique()), starts_pref=int(np.sum(a)), starts_other=int(np.sum(b)))
    for col in ('win', 'top3'):
        rec[f'{col}_rate_pref'] = sub.loc[a, col].mean() if np.sum(a) else np.nan
        rec[f'{col}_rate_other'] = sub.loc[b, col].mean() if np.sum(b) else np.nan
        obs, lo, hi, p = boot_diff(sub, col, a, b, cluster=cluster) if len(sub) else (np.nan,) * 4
        rec[f'{col}_diff'] = obs; rec[f'{col}_diff_lo95'] = lo; rec[f'{col}_diff_hi95'] = hi; rec[f'{col}_boot_p'] = p
    rec['fin_pref'] = sub.loc[a, 'fin_score'].mean() if np.sum(a) else np.nan
    rec['fin_other'] = sub.loc[b, 'fin_score'].mean() if np.sum(b) else np.nan
    if extra: rec.update(extra)
    repro.append(rec)
    return rec

LAY = [('3層合計', None)] + [(L, L) for L in LAYERS]
for scheme, col, names, sidecol in (('abs4', 'abs_b', ABS_NAMES, 'abs_side'), ('rel4', 'rel_b', REL_NAMES, 'rel_side')):
    T = train_band_table(col, names)
    # --- 4帯: train で 3走以上ある帯が2つ以上ある馬。最良帯 vs 最悪帯（縮小3着内率 / 縮小勝率） ---
    for metric in ('top3', 'win'):
        best = {}; worst = {}; strg = {}
        for h, r in T.iterrows():
            vals = []
            for b in range(4):
                if r[f'n_{b}'] >= 3:
                    v = shr(r[f'{metric}_{b}'] * r[f'n_{b}'], r[f'n_{b}'], r[metric])
                    vals.append((v, b))
            if len(vals) < 2: continue
            vals.sort()
            if vals[-1][0] == vals[0][0]: continue
            worst[h] = vals[0][1]; best[h] = vals[-1][1]; strg[h] = vals[-1][0] - vals[0][0]
        te = TE.copy()
        te['best'] = te.horse_key.map(best); te['worst'] = te.horse_key.map(worst); te['strength'] = te.horse_key.map(strg)
        te = te[te.best.notna() & ((te[col] == te.best) | (te[col] == te.worst))]
        thr = pd.Series(strg).quantile(2 / 3)
        for sname, sub in (('all_defined', te), ('strong_top_tercile', te[te.strength >= thr])):
            for lname, lc in LAY:
                s2 = sub if lc is None else sub[sub.layer_ja == lc]
                a = (s2[col] == s2.best).values; b = (s2[col] == s2.worst).values
                contrast_row(f'{scheme}_best_vs_worst_band', f'train_{metric}_shrunk', sname, lname, s2, a, b,
                             extra=dict(defined_horses=len(best)))
    # --- 2分割（軽い側 vs 重い側）: train で両側5走以上 ---
    if scheme == 'abs4':
        side_of = lambda s: np.where(s < 670, 'light', 'heavy')
    else:
        side_of = lambda s: np.where(s < 0, 'light', 'heavy')
    TRs = TR.assign(side=side_of(TR.sled.values if scheme == 'abs4' else TR.rel.values))
    TEs = TE.assign(side=side_of(TE.sled.values if scheme == 'abs4' else TE.rel.values))
    piv = TRs.groupby(['horse_key', 'side']).agg(n=('win', 'size'), win=('win', 'mean'), top3=('top3', 'mean')).unstack('side')
    piv.columns = [f'{a}_{b}' for a, b in piv.columns]
    piv = piv.fillna({c: 0 for c in piv.columns if c.startswith('n_')})
    for c in ['n_light', 'n_heavy']:
        if c not in piv: piv[c] = 0
    elig = piv[(piv.n_light >= 5) & (piv.n_heavy >= 5)].copy()
    for metric in ('top3', 'win'):
        base = TRs.groupby('horse_key')[metric].mean()
        hl = shr(elig[f'{metric}_light'] * elig.n_light, elig.n_light, elig.index.map(base))
        hh = shr(elig[f'{metric}_heavy'] * elig.n_heavy, elig.n_heavy, elig.index.map(base))
        diff = pd.Series(hh - hl, index=elig.index)  # heavy - light
        pref = pd.Series(np.where(diff > 0, 'heavy', np.where(diff < 0, 'light', 'tie')), index=elig.index)
        te = TEs.copy()
        te['pref'] = te.horse_key.map(pref); te['strength'] = te.horse_key.map(diff.abs())
        te = te[te.pref.isin(['light', 'heavy'])]
        thr = diff.abs()[diff.abs() > 0].quantile(2 / 3)
        for sname, sub in (('all_defined', te), ('strong_top_tercile', te[te.strength >= thr])):
            for lname, lc in LAY:
                s2 = sub if lc is None else sub[sub.layer_ja == lc]
                a = (s2.side == s2.pref).values; b = (s2.side != s2.pref).values
                contrast_row(f'{scheme}_side_preferred_vs_other', f'train_{metric}_shrunk', sname, lname, s2, a, b,
                             extra=dict(defined_horses=int((pref != 'tie').sum())))
        # train-test 相関（両期間とも両側3走以上）
        for minn in (3, 5):
            rows = []
            for h in piv.index:
                g_tr = TRs[TRs.horse_key == h]; g_te = TEs[TEs.horse_key == h]
                a1 = g_tr[g_tr.side == 'heavy']; b1 = g_tr[g_tr.side == 'light']
                a2 = g_te[g_te.side == 'heavy']; b2 = g_te[g_te.side == 'light']
                if min(len(a1), len(b1), len(a2), len(b2)) < minn: continue
                rows.append(dict(horse_key=h, tr_top3=a1.top3.mean() - b1.top3.mean(), te_top3=a2.top3.mean() - b2.top3.mean(),
                                 tr_win=a1.win.mean() - b1.win.mean(), te_win=a2.win.mean() - b2.win.mean(),
                                 tr_fin=a1.fin_score.mean() - b1.fin_score.mean(), te_fin=a2.fin_score.mean() - b2.fin_score.mean()))
            C = pd.DataFrame(rows)
            for metric2 in ('top3', 'win', 'fin'):
                if len(C) >= 5:
                    rr, pp = stats.pearsonr(C[f'tr_{metric2}'], C[f'te_{metric2}'])
                    rs, ps = stats.spearmanr(C[f'tr_{metric2}'], C[f'te_{metric2}'])
                    sign = float((np.sign(C[f'tr_{metric2}']) == np.sign(C[f'te_{metric2}'])).mean())
                else:
                    rr = pp = rs = ps = sign = np.nan
                repro.append(dict(analysis=f'{scheme}_side_train_test_correlation', definition=f'heavy_minus_light_{metric2}', sample=f'both_sides_ge{minn}',
                                  layer='3層合計', horses=len(C), pearson_r=rr, pearson_p=pp, spearman_r=rs, spearman_p=ps, sign_agreement=sign))
    # 4帯の得意度: 馬ごとの帯別偏差（帯3着内率 − 馬全体）の train vs 2026 相関（馬×帯、両期間とも3走以上）
    rows = []
    for (h, b), g in D.groupby(['horse_key', col]):
        g1 = g[g.split == 'train']; g2 = g[g.split == 'test2026']
        if len(g1) < 3 or len(g2) < 3: continue
        rows.append(dict(horse_key=h, band=b, tr=g1.top3.mean() - TR[TR.horse_key == h].top3.mean(), te=g2.top3.mean() - TE[TE.horse_key == h].top3.mean(),
                         tr_fin=g1.fin_score.mean() - TR[TR.horse_key == h].fin_score.mean(), te_fin=g2.fin_score.mean() - TE[TE.horse_key == h].fin_score.mean()))
    C = pd.DataFrame(rows)
    for m1, m2 in (('tr', 'te'), ('tr_fin', 'te_fin')):
        rr, pp = stats.pearsonr(C[m1], C[m2])
        repro.append(dict(analysis=f'{scheme}_band_deviation_train_test_correlation', definition=m2, sample='horse_band_both_ge3', layer='3層合計',
                          horses=int(C.horse_key.nunique()), starts_pref=len(C), pearson_r=rr, pearson_p=pp))
log('sled reproducibility done')

# =====================================================================
# C. 騎手 × 馬 記述集計
# =====================================================================
combo = D.groupby(['horse_key', 'horse', 'jockey']).agg(starts=('win', 'size'), wins=('win', 'sum'), top3=('top3', 'sum'), fin=('fin_score', 'mean'),
                                                        first_date=('date', 'min'), last_date=('date', 'max'),
                                                        starts_train=('split', lambda s: int((s == 'train').sum())),
                                                        starts_2026=('split', lambda s: int((s == 'test2026').sum()))).reset_index()
combo['win_rate'] = combo.wins / combo.starts; combo['top3_rate'] = combo.top3 / combo.starts
hm = D.groupby('horse_key').agg(horse_starts=('win', 'size'), horse_win_rate=('win', 'mean'), horse_top3_rate=('top3', 'mean'), horse_fin=('fin_score', 'mean'))
jm = D.groupby('jockey').agg(jockey_starts=('win', 'size'), jockey_win_rate=('win', 'mean'), jockey_top3_rate=('top3', 'mean'))
combo = combo.join(hm, on='horse_key').join(jm, on='jockey')
combo['top3_diff_vs_horse'] = combo.top3_rate - combo.horse_top3_rate
combo['win_diff_vs_horse'] = combo.win_rate - combo.horse_win_rate
combo.to_csv(f'{HERE}/jockey_horse_combo_stats.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
dist = combo.starts.value_counts().sort_index()
INFO['combo_count'] = int(len(combo))
INFO['combo_starts_dist'] = {('1', '2', '3-4', '5-9', '10-19', '20+')[i]: int(v) for i, v in enumerate([
    (combo.starts == 1).sum(), (combo.starts == 2).sum(), combo.starts.between(3, 4).sum(), combo.starts.between(5, 9).sum(),
    combo.starts.between(10, 19).sum(), (combo.starts >= 20).sum()])}
INFO['combo_starts_share'] = {k: round(float((combo.starts == int(k)).sum() / len(combo)), 4) for k in ['1', '2']}
INFO['horses'] = int(D.horse_key.nunique()); INFO['jockeys'] = int(D.jockey.nunique())

# 乗替わり有無別
ride_rows = []
dd = D[D.same_prev_jockey.notna()]
for sp in ['train', 'test2026', 'all']:
    d0 = dd if sp == 'all' else dd[dd.split == sp]
    for L in ['3層合計'] + LAYERS:
        d1 = d0 if L == '3層合計' else d0[d0.layer_ja == L]
        for v, nm in ((1.0, '前走と同一騎手'), (0.0, '乗り替わり')):
            s = d1[d1.same_prev_jockey == v]
            ride_rows.append(dict(split=sp, layer=L, category=nm, starts=len(s), wins=int(s.win.sum()), win_rate=s.win.mean(), top3=int(s.top3.sum()), top3_rate=s.top3.mean(), fin=s.fin_score.mean()))
        # 過去のコンビ騎乗回数別
        for lo, hi, nm in ((0, 0, 'コンビ初騎乗(過去0回)'), (1, 2, 'コンビ過去1-2回'), (3, 9, 'コンビ過去3-9回'), (10, 999, 'コンビ過去10回以上')):
            s = d1[d1.p_n.between(lo, hi)]
            ride_rows.append(dict(split=sp, layer=L, category=nm, starts=len(s), wins=int(s.win.sum()), win_rate=s.win.mean(), top3=int(s.top3.sum()), top3_rate=s.top3.mean(), fin=s.fin_score.mean()))
pd.DataFrame(ride_rows).to_csv(f'{HERE}/jockey_change_and_combo_experience.csv', index=False, encoding='utf-8-sig', float_format='%.4f')

top_combo = combo[(combo.starts >= 10)].sort_values(['win_rate', 'top3_rate', 'starts'], ascending=False).head(15)
top_combo_t3 = combo[(combo.starts >= 10)].sort_values(['top3_rate', 'win_rate', 'starts'], ascending=False).head(15)
pd.concat([top_combo.assign(ranking='win_rate_top15_starts_ge10'), top_combo_t3.assign(ranking='top3_rate_top15_starts_ge10')]).to_csv(
    f'{HERE}/jockey_horse_top_combos.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
log('descriptive jockey done')

# =====================================================================
# D. 騎手 × 馬 時系列再現性
# =====================================================================
# train のコンビ: 当該騎手での成績 vs 同じ馬の他騎手での成績（train内）
ctr = TR.groupby(['horse_key', 'jockey']).agg(n=('win', 'size'), w=('win', 'sum'), t=('top3', 'sum'), f=('fin_score', 'sum')).reset_index()
htr = TR.groupby('horse_key').agg(hn=('win', 'size'), hw=('win', 'sum'), ht=('top3', 'sum'), hf=('fin_score', 'sum'))
ctr = ctr.join(htr, on='horse_key')
ctr['n_oth'] = ctr.hn - ctr.n
for m, s in (('win', 'w'), ('top3', 't'), ('fin', 'f')):
    base = ctr[f'h{s}'] / ctr.hn
    ctr[f'pair_{m}_sh'] = shr(ctr[s], ctr.n, base)
    ctr[f'oth_{m}_sh'] = shr(ctr[f'h{s}'] - ctr[s], ctr.n_oth, base)
    ctr[f'aff_{m}'] = ctr[f'pair_{m}_sh'] - ctr[f'oth_{m}_sh']
elig = ctr[(ctr.n >= 3) & (ctr.n_oth >= 3)].copy()
INFO['train_combos_eligible_pair_ge3_other_ge3'] = int(len(elig))

# 純粋な相性: 騎手の主効果を統制。train で 期待3着内 = 馬のtrain3着内率 + (騎手のtrain3着内率 − 全体) を引いた残差
g_top3 = TR.top3.mean(); g_win = TR.win.mean(); g_fin = TR.fin_score.mean()
jtr = TR.groupby('jockey').agg(jn=('win', 'size'), jw=('win', 'mean'), jt=('top3', 'mean'), jf=('fin_score', 'mean'))
TRj = TR.join(jtr, on='jockey')
TRj['res_top3'] = TRj.top3 - TRj.horse_key.map(htr.ht / htr.hn) - (TRj.jt - g_top3)
TRj['res_win'] = TRj.win - TRj.horse_key.map(htr.hw / htr.hn) - (TRj.jw - g_win)
TRj['res_fin'] = TRj.fin_score - TRj.horse_key.map(htr.hf / htr.hn) - (TRj.jf - g_fin)
cres = TRj.groupby(['horse_key', 'jockey'])[['res_top3', 'res_win', 'res_fin']].mean()
elig = elig.join(cres, on=['horse_key', 'jockey'])

# 2026 の同じコンビ成績
cte = TE.groupby(['horse_key', 'jockey']).agg(te_n=('win', 'size'), te_w=('win', 'sum'), te_t=('top3', 'sum'), te_f=('fin_score', 'sum')).reset_index()
hte = TE.groupby('horse_key').agg(te_hn=('win', 'size'), te_hw=('win', 'sum'), te_ht=('top3', 'sum'), te_hf=('fin_score', 'sum'))
cte = cte.join(hte, on='horse_key')
cte['te_n_oth'] = cte.te_hn - cte.te_n
for m, s in (('win', 'w'), ('top3', 't'), ('fin', 'f')):
    cte[f'te_pair_{m}'] = cte[f'te_{s}'] / cte.te_n
    cte[f'te_oth_{m}'] = np.where(cte.te_n_oth > 0, (cte[f'te_h{s}'] - cte[f'te_{s}']) / cte.te_n_oth.replace(0, np.nan), np.nan)
jte = TE.groupby('jockey').agg(jt=('top3', 'mean'), jw=('win', 'mean'), jf=('fin_score', 'mean'))
TEj = TE.join(jte, on='jockey', rsuffix='_j')
TEj['res_top3'] = TEj.top3 - TEj.horse_key.map(hte.te_ht / hte.te_hn) - (TEj.jt - TE.top3.mean())
TEj['res_win'] = TEj.win - TEj.horse_key.map(hte.te_hw / hte.te_hn) - (TEj.jw - TE.win.mean())
TEj['res_fin'] = TEj.fin_score - TEj.horse_key.map(hte.te_hf / hte.te_hn) - (TEj.jf - TE.fin_score.mean())
# 主効果を train で推定した場合の残差（2026年の馬・騎手の成績を使わない）
TEj['res_top3_trainmain'] = TEj.top3 - TEj.horse_key.map(htr.ht / htr.hn).fillna(g_top3) - (TEj.jockey.map(jtr.jt) - g_top3)
cres_te = TEj.groupby(['horse_key', 'jockey'])[['res_top3', 'res_win', 'res_fin', 'res_top3_trainmain']].mean()
cte = cte.join(cres_te, on=['horse_key', 'jockey'])

M = elig.merge(cte, on=['horse_key', 'jockey'], how='inner')
INFO['combos_eligible_and_in_2026'] = int(len(M))
jrep = []
for minte in (1, 3):
    MM = M[M.te_n >= minte]
    for m in ('top3', 'win', 'fin'):
        sub = MM[MM.te_n_oth >= 1]
        x = sub[f'aff_{m}']; y = sub[f'te_pair_{m}'] - sub[f'te_oth_{m}']
        rr, pp = stats.pearsonr(x, y) if len(sub) >= 5 else (np.nan, np.nan)
        rs, ps = stats.spearmanr(x, y) if len(sub) >= 5 else (np.nan, np.nan)
        sign = float((np.sign(x) == np.sign(y))[x != 0].mean()) if len(sub) else np.nan
        jrep.append(dict(kind='combo_affinity_train_vs_2026_pair_minus_other', metric=m, min_2026_pair_starts=minte, combos=len(sub), horses=sub.horse_key.nunique(),
                         pearson_r=rr, pearson_p=pp, spearman_r=rs, spearman_p=ps, sign_agreement=sign))
        # 純粋相性（残差）
        x2 = MM[f'res_{m}']; y2 = MM[f'res_{m}']
        y2 = MM['res_top3'] if m == 'top3' else MM[f'res_{m}']
        rr, pp = stats.pearsonr(MM[f'res_{m}'], y2) if len(MM) >= 5 else (np.nan, np.nan)
        rs, ps = stats.spearmanr(MM[f'res_{m}'], y2) if len(MM) >= 5 else (np.nan, np.nan)
        jrep.append(dict(kind='pure_affinity_residual_train_vs_2026(2026 main effects removed)', metric=m, min_2026_pair_starts=minte, combos=len(MM), horses=MM.horse_key.nunique(),
                         pearson_r=rr, pearson_p=pp, spearman_r=rs, spearman_p=ps,
                         sign_agreement=float((np.sign(MM[f'res_{m}']) == np.sign(y2)).mean())))
    rr, pp = stats.pearsonr(MM.res_top3, MM.res_top3_trainmain)
    jrep.append(dict(kind='pure_affinity_residual_train_vs_2026(train main effects removed)', metric='top3', min_2026_pair_starts=minte, combos=len(MM), horses=MM.horse_key.nunique(),
                     pearson_r=rr, pearson_p=pp))

# 2026 出走単位: train で相性が良いコンビ（aff_top3 > 0）の騎乗 vs 悪いコンビの騎乗
pref_map = {(h, j): a for h, j, a in zip(elig.horse_key, elig.jockey, elig.aff_top3)}
pref_map_w = {(h, j): a for h, j, a in zip(elig.horse_key, elig.jockey, elig.aff_win)}
res_map = {(h, j): a for h, j, a in zip(elig.horse_key, elig.jockey, elig.res_top3)}
te2 = TE.copy()
te2['aff_tr'] = [pref_map.get((h, j), np.nan) for h, j in zip(te2.horse_key, te2.jockey)]
te2['aff_tr_win'] = [pref_map_w.get((h, j), np.nan) for h, j in zip(te2.horse_key, te2.jockey)]
te2['res_tr'] = [res_map.get((h, j), np.nan) for h, j in zip(te2.horse_key, te2.jockey)]
for definition, col in (('train_top3_pair_minus_other_shrunk', 'aff_tr'), ('train_win_pair_minus_other_shrunk', 'aff_tr_win'), ('train_pure_residual_top3', 'res_tr')):
    sub0 = te2[te2[col].notna() & (te2[col] != 0)]
    pos = sub0[sub0[col] > 0][col]; thr_hi = pos.quantile(2 / 3) if len(pos) else np.inf
    neg = sub0[sub0[col] < 0][col]; thr_lo = neg.quantile(1 / 3) if len(neg) else -np.inf
    for sname in ('all_defined', 'strong_top_tercile_each_side'):
        if sname == 'all_defined':
            sub = sub0
        else:
            sub = sub0[(sub0[col] >= thr_hi) | (sub0[col] <= thr_lo)]
        for lname, lc in LAY:
            s2 = sub if lc is None else sub[sub.layer_ja == lc]
            a = (s2[col] > 0).values; b = (s2[col] < 0).values
            contrast_row('jockey_horse_good_combo_vs_bad_combo_2026', definition, sname, lname, s2, a, b, cluster='horse_key',
                         extra=dict(defined_horses=int(s2.groupby(['horse_key', 'jockey']).ngroups)))
pd.DataFrame(jrep).to_csv(f'{HERE}/jockey_horse_train_test_correlation.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
M.to_csv(f'{HERE}/_jockey_horse_combo_train_test.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
REP = pd.DataFrame(repro)
REP.to_csv(f'{HERE}/reproducibility_2026.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
log('reproducibility done')
json.dump(INFO, open(f'{HERE}/_info_desc.json', 'w'), ensure_ascii=False, indent=1, default=str)


# =====================================================================
# E. 特徴量としての予測力: 単体AUC と H_prev_all3 への追加
# =====================================================================
eng = EN.Engine()
baseE = eng.evaluate(np.ones(29))
base_chk = {p: EN.pick(baseE, p) for p in ['train_2023_2025', 'test_2026', 'all_2023_2026']}
log('baseline', base_chk)
assert base_chk['train_2023_2025']['hits'] == 318 and base_chk['test_2026']['hits'] == 138 and base_chk['all_2023_2026']['hits'] == 456

# 各出走の H_prev_all3 最終スコア
score = {}
modeled_rids = set()
for r in eng.R:
    s = eng.race_scores(r, np.ones(29)); modeled_rids.add(r['rid'])
    for q, u in enumerate(r['u']): score[(r['rid'], int(u))] = float(s[q])
for rc in eng.races:
    if rc['modeled']: continue
    s = rc['s0'] - np.where(rc['lowj'], 0.05 * float(np.std(rc['s0'])), 0.0) if rc['layer'] == '≤3歳' else rc['s0']
    for q, u in enumerate(rc['u']): score[(rc['rid'], int(u))] = float(s[q])
D['base_score'] = [score[(a, int(b))] for a, b in zip(D.rid, D.umaban)]
D['modeled'] = D.rid.isin(modeled_rids)

FEATS = {
    'sled_abs': [('abs_top3_sh', '同絶対橇帯の過去3着内率(縮小)'), ('abs_win_sh', '同絶対橇帯の過去勝率(縮小)'), ('abs_fin_sh', '同絶対橇帯の過去着順スコア(縮小)'),
                 ('abs_dtop3', '同絶対橇帯3着内率−馬全体(縮小差)'), ('abs_dwin', '同絶対橇帯勝率−馬全体(縮小差)'), ('abs_dfin', '同絶対橇帯着順スコア−馬全体(縮小差)')],
    'sled_rel': [('rel_top3_sh', '同相対橇帯の過去3着内率(縮小)'), ('rel_win_sh', '同相対橇帯の過去勝率(縮小)'), ('rel_fin_sh', '同相対橇帯の過去着順スコア(縮小)'),
                 ('rel_dtop3', '同相対橇帯3着内率−馬全体(縮小差)'), ('rel_dwin', '同相対橇帯勝率−馬全体(縮小差)'), ('rel_dfin', '同相対橇帯着順スコア−馬全体(縮小差)')],
    'jockey_horse': [('p_logn', 'コンビ過去騎乗回数 log1p'), ('p_top3_sh', 'コンビ過去3着内率(馬平均へ縮小)'), ('p_win_sh', 'コンビ過去勝率(馬平均へ縮小)'), ('p_fin_sh', 'コンビ過去着順スコア(馬平均へ縮小)'),
                     ('p_dtop3_h', 'コンビ3着内率−馬全体(縮小差)'), ('p_dwin_h', 'コンビ勝率−馬全体(縮小差)'), ('p_dfin_h', 'コンビ着順スコア−馬全体(縮小差)'),
                     ('p_dtop3_j', 'コンビ3着内率−騎手全体(縮小差)'), ('p_dfin_j', 'コンビ着順スコア−騎手全体(縮小差)'),
                     ('same_prev_jockey', '前走と同一騎手フラグ')],
}
REF = [('h_top3_sh', '馬の過去3着内率(縮小)'), ('h_fin_sh', '馬の過去着順スコア(縮小)'), ('j_top3_sh', '騎手の過去3着内率(縮小)'), ('base_score', 'H_prev_all3 スコア')]

def zr(df, col):
    x = df[col].astype(float)
    g = x.groupby(df.rid)
    mu = g.transform('mean'); sd = g.transform('std')
    z = (x - mu) / sd
    return z.fillna(0.0).values

auc_rows = []
for grp, lst in list(FEATS.items()) + [('reference', REF)]:
    for col, ja in lst:
        D['_z'] = zr(D, col)
        for sp in ['train', 'test2026']:
            for L in ['3層合計'] + LAYERS:
                m = (D.split == sp) & ((D.layer_ja == L) if L != '3層合計' else True)
                sub = D[m]
                for y in ('win', 'top3'):
                    auc_rows.append(dict(group=grp, feature=col, feature_ja=ja, split=sp, layer=L, target=y, n=int(len(sub)),
                                         coverage=float(sub[col].notna().mean()), auc=auc(sub[y].values, sub[col].values),
                                         within_race_corr=within_race_corr(sub, col, y),
                                         auc_within_race_z=auc(sub[y].values, sub['_z'].values),
                                         base_score_auc=auc(sub[y].values, sub['base_score'].values)))
AUC = pd.DataFrame(auc_rows)
AUC.to_csv(f'{HERE}/feature_univariate_auc.csv', index=False, encoding='utf-8-sig', float_format='%.4f')
log('auc done')

# ---- スコア加算 ----
# 加算量 = λ × レース内スコア標準偏差 × レース内z(特徴)
race_sd = D.groupby('rid').base_score.transform('std').values
LAMBDAS = [-1.0, -0.75, -0.5, -0.3, -0.2, -0.1, -0.05, 0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0]
races = eng.races
race_index = {rc['rid']: k for k, rc in enumerate(races)}
# 出走順（umaban昇順）に合わせた z
D['_ord'] = D.groupby('rid').cumcount()
Dz = D.sort_values(['rid', 'umaban'])
assert all(list(g.umaban) == list(races[race_index[rid]]['u']) for rid, g in list(Dz.groupby('rid'))[:50])

def eval_scores(adj):
    """adj: dict (rid, umaban)->加算値"""
    scores = []
    for rc in races:
        rid = rc['rid']
        if rc['modeled']:
            s = eng.race_scores(eng_R[rid], np.ones(29)).copy()
        else:
            s = (rc['s0'] - np.where(rc['lowj'], 0.05 * float(np.std(rc['s0'])), 0.0) if rc['layer'] == '≤3歳' else rc['s0']).copy()
        if adj is not None:
            s = s + np.array([adj.get((rid, int(u)), 0.0) for u in rc['u']])
        scores.append(s)
    E = BC.evaluate(races, scores)
    E['zero'] = (E.cat == '0頭絡み').astype(int)
    return E
eng_R = {r['rid']: r for r in eng.R}
E0 = eval_scores(None)
chk = {p: EN.pick(E0, p) for p in ['train_2023_2025', 'test_2026', 'all_2023_2026']}
log('eval_scores baseline', chk)
assert chk['all_2023_2026']['hits'] == 456 and chk['test_2026']['hits'] == 138

PERIODS = {'inner_train_2023_2024': lambda d: d <= '2024-12-31', 'inner_val_2025': lambda d: '2025-01-01' <= d <= '2025-12-31',
           'train_2023_2025': lambda d: d <= '2025-12-31', 'test_2026': lambda d: d >= '2026-01-01', 'all_2023_2026': lambda d: d >= '2023-01-01'}
def agg(E, m):
    n = int(m.sum()); h = int(E.hit[m].sum())
    return dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 4) if n else np.nan,
                roi_pct=round(float(E.pay[m].sum()) / (n * 600) * 100, 4) if n else np.nan, zero=int(E.zero[m].sum()))

sweep_rows = []; metric_rows = []; chosen = {}
def add_metric_rows(name, group, E, lam, selected):
    for pn, f in PERIODS.items():
        pm = E.date.map(f).values
        for L in ['3層合計'] + LAYERS:
            mm = pm if L == '3層合計' else pm & (E.layer == L).values
            a = agg(E, mm); b = agg(E0, mm)
            metric_rows.append(dict(candidate=name, group=group, selected=selected, lam=lam, period=pn, layer=L, **a,
                                    base_hits=b['hits'], base_hit_rate_pct=b['hit_rate_pct'], base_roi_pct=b['roi_pct'], base_zero=b['zero'],
                                    d_hits=a['hits'] - b['hits'], d_hit_rate_pt=round(a['hit_rate_pct'] - b['hit_rate_pct'], 4),
                                    d_roi_pt=round(a['roi_pct'] - b['roi_pct'], 4), d_zero=a['zero'] - b['zero'],
                                    box_changed=int((E.box[mm].values != E0.box[mm].values).sum())))

add_metric_rows('baseline_H_prev_all3', 'baseline', E0, 0.0, True)
for grp, lst in FEATS.items():
    for col, ja in lst:
        z = zr(Dz, col)
        adj_unit = dict(zip(zip(Dz.rid, Dz.umaban.astype(int)), z * race_sd[Dz.index]))
        results = {}
        for lam in LAMBDAS:
            E = E0 if lam == 0 else eval_scores({k: lam * v for k, v in adj_unit.items()})
            results[lam] = E
            for pn in ('inner_train_2023_2024', 'inner_val_2025', 'train_2023_2025', 'test_2026', 'all_2023_2026'):
                pm = E.date.map(PERIODS[pn]).values
                a = agg(E, pm)
                sweep_rows.append(dict(group=grp, feature=col, feature_ja=ja, lam=lam, period=pn, **a))
        # 2025 内部検証で選定: 的中数 → 回収率 → |λ| 小 → λ=0 優先
        def key(l):
            a = agg(results[l], results[l].date.map(PERIODS['inner_val_2025']).values)
            return (a['hits'], a['roi_pct'], -abs(l), l == 0)
        best = max(LAMBDAS, key=key)
        chosen[(grp, col)] = best
        add_metric_rows(f'{col}_lam{best:+.2f}', grp, results[best], best, True)
        log('sweep', col, 'chosen lam', best, {p: EN.pick(results[best], p)['hits'] for p in ['inner_val_2025', 'train_2023_2025', 'test_2026', 'all_2023_2026']})

# グループごとに 2025 内部検証で最良の特徴を選ぶ（特徴選択も2025まで）
SW = pd.DataFrame(sweep_rows)
sel_rows = []
for grp in FEATS:
    cands = []
    for col, ja in FEATS[grp]:
        lam = chosen[(grp, col)]
        row = SW[(SW.feature == col) & (SW.lam == lam) & (SW.period == 'inner_val_2025')].iloc[0]
        cands.append((row.hits, row.roi_pct, -abs(lam), col, lam))
    cands.sort(reverse=True)
    sel_rows.append(dict(group=grp, selected_feature=cands[0][3], lam=cands[0][4], val2025_hits=int(cands[0][0]), val2025_roi=cands[0][1]))
SEL = pd.DataFrame(sel_rows)
for r in SEL.itertuples():
    for m in metric_rows:
        if m['candidate'] == f'{r.selected_feature}_lam{r.lam:+.2f}':
            m['group_selected'] = True
SEL.to_csv(f'{HERE}/feature_group_selection_2025.csv', index=False, encoding='utf-8-sig')
SW.to_csv(f'{HERE}/score_addition_lambda_sweep.csv', index=False, encoding='utf-8-sig')
MT = pd.DataFrame(metric_rows)
if 'group_selected' not in MT: MT['group_selected'] = False
MT['group_selected'] = MT.group_selected.fillna(False) | (MT.group == 'baseline')
MT.to_csv(f'{HERE}/score_addition_metrics_by_layer.csv', index=False, encoding='utf-8-sig')
log('score addition done')

# ---- 追加AUC: 2023-2024 でロジスティック（基準スコア＋特徴）を学習し 2026 の AUC を比較 ----
def logit_fit(X, y, ridge=1e-4, iters=50):
    X = np.asarray(X, float); y = np.asarray(y, float); b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ b)); W = p * (1 - p)
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1])
        step = np.linalg.solve(H, X.T @ (y - p) - ridge * b); b += step
        if np.max(np.abs(step)) < 1e-9: break
    return b
inc_rows = []
D['z_base'] = zr(D, 'base_score')
fit_m = D.date <= '2024-12-31'
for grp, lst in FEATS.items():
    for col, ja in lst:
        D['_z'] = zr(D, col)
        for L in ['3層合計'] + LAYERS:
            lm = (D.layer_ja == L) if L != '3層合計' else np.ones(len(D), bool)
            for y in ('win', 'top3'):
                tr = D[fit_m & lm]; te = D[(D.split == 'test2026') & lm]
                Xb_tr = np.c_[np.ones(len(tr)), tr.z_base]; Xb_te = np.c_[np.ones(len(te)), te.z_base]
                Xf_tr = np.c_[Xb_tr, tr._z]; Xf_te = np.c_[Xb_te, te._z]
                pb = 1 / (1 + np.exp(-Xb_te @ logit_fit(Xb_tr, tr[y].values)))
                bf = logit_fit(Xf_tr, tr[y].values)
                pf = 1 / (1 + np.exp(-Xf_te @ bf))
                inc_rows.append(dict(group=grp, feature=col, feature_ja=ja, layer=L, target=y, n_fit=len(tr), n_test=len(te),
                                     auc_base=auc(te[y].values, pb), auc_base_plus_feature=auc(te[y].values, pf),
                                     d_auc=auc(te[y].values, pf) - auc(te[y].values, pb), coef_feature=bf[-1]))
pd.DataFrame(inc_rows).to_csv(f'{HERE}/feature_incremental_auc_2026.csv', index=False, encoding='utf-8-sig', float_format='%.5f')
log('incremental auc done')

prot_after = EN.prot_hashes()
with open(f'{HERE}/protected_after.txt', 'w') as f:
    for p, v in prot_after.items(): f.write(f"{v['sha256']}  {p}  unchanged={v['unchanged']}\n")
assert all(v['unchanged'] for v in prot_after.values())
json.dump(dict(baseline=base_chk, selection=SEL.to_dict('records'), chosen={f'{g}|{c}': l for (g, c), l in chosen.items()},
               protected_unchanged=True), open(f'{HERE}/_run_info.json', 'w'), ensure_ascii=False, indent=1)
log('all done')

