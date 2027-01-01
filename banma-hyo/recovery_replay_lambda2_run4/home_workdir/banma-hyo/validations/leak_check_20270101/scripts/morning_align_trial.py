#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""朝の水分に揃えた試算（モデルは学習し直さない。予測時の特徴量だけ置き換える）。
対象: H_prev_all3 と v4e の ≤3歳 est_moist と派生（moist_x_body, moist_x_sled, same_moist_bucket_*, wet_x_class_up）。
(a) 前の開催日の最終レースの公式水分 lag
(b) 朝の v2 予測 S1。S1 が無いレースは (a) にフォールバック。
雨モデル切替と重馬場ゲートは元のまま（特徴量だけ置換）。
出力は leak_check_20270101 の新規ファイルのみ。"""
import os, sys, time
from collections import defaultdict
import numpy as np, pandas as pd

BASE = '/home/workdir/banma-hyo/validations/leak_check_20270101'
V = '/home/workdir/banma-hyo/validations'
MB = f'{V}/moisture_backfill_2019_2022_lambda2'
SRC = f'{V}/baseline_backfill_2019_2022_lambda2'
T0 = time.time()
def log(*a):
    print(f'[{time.time()-T0:7.1f}s]', *a, flush=True)

for p in ['morning_align_summary.csv', 'morning_align_race_level.csv']:
    if os.path.exists(f'{BASE}/{p}'):
        raise SystemExit(p + ' は既にある')

M = pd.read_csv(f'{MB}/s2_race_moisture.csv', encoding='utf-8-sig').set_index('rid')
IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
ZZ = np.load('/workspace/banma_rain_review_20261206/inputs/moisture_sources.npz', allow_pickle=True)
IDX['S1'] = ZZ['S1']
S1 = IDX.groupby('rid').S1.first()

def morning_maps():
    lag = M.lag.astype(float)
    s1 = pd.Series(M.index.map(S1), index=M.index).astype(float)
    b = s1.where(s1.notna(), lag)
    return lag, b, s1

LAG, MORN_B, S1R = morning_maps()

# ---------- bucket recompute ----------
R = pd.read_pickle(f'{SRC}/A_races.pkl'); R['date'] = R.date.astype(str)
H0 = pd.read_pickle(f'{SRC}/A_horses.pkl')
ST = pd.read_csv('/home/workdir/banma-hyo/data_dig_lambda2/outputs/d_status_history_v4.csv', usecols=['rid', 'umaban', 'post_status'])
H0 = H0.merge(ST, on=['rid', 'umaban'], how='left')
H0['status2'] = H0.post_status.fillna(H0.status)
H0['starter'] = H0.status2.isin(['finished', 'dnf', 'disqualified'])
H0['date'] = H0.rid.map(R.set_index('rid').date)

def mb(m):
    if not np.isfinite(m):
        m = 1.6
    return 0 if m < 1.5 else 1 if m < 3 else 2

def buckets(moist_by_rid, start):
    H = H0[H0.starter & (H0.date >= start)].copy()
    rows = []; hist = defaultdict(list)
    for d, gd in H.sort_values(['date', 'rid', 'umaban']).groupby('date', sort=True):
        todays = []
        for rid, g in gd.groupby('rid', sort=True):
            mo = moist_by_rid.get(rid, np.nan)
            mo_use = mo if np.isfinite(mo) else 1.6
            for h in g.itertuples():
                sm = [q['y'] for q in hist[h.key] if q['y'] is not None and q['mb'] == mb(mo_use)]
                rows.append((rid, int(h.umaban), len(sm), float(np.mean(sm)) if sm else np.nan))
            todays.append((rid, g, len(g), mo_use))
        for rid, g, n, mo in todays:
            for h in g.itertuples():
                fin_ok = h.status2 == 'finished' and h.finish == h.finish
                y = (1 - (h.finish - 1) / max(n - 1, 1)) if fin_ok else None
                hist[h.key].append(dict(y=y, mb=mb(mo)))
    return pd.DataFrame(rows, columns=['rid', 'umaban', 'bn', 'bm'])

prev_map = M.prev_race.astype(float).to_dict()
lag_map = LAG.to_dict()
b_map = MORN_B.to_dict()

log('bucket original a22')
B0 = buckets(prev_map, '2022-01-02')
log('bucket a')
BA = buckets(lag_map, '2022-01-02')
log('bucket b')
BB = buckets(b_map, '2022-01-02')

def attach(B):
    return B.set_index(['rid', 'umaban'])

B0i, BAi, BBi = attach(B0), attach(BA), attach(BB)

# ---------- H_prev_all3 ----------
sys.path.insert(0, f'{V}/continuous_moisture_feature_20261228')
import engine as EN
eng = EN.Engine()
E0 = eng.evaluate(np.ones(29))
base_out = pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv')
chk = E0.merge(base_out[['rid', 'box', 'hit']], on='rid', suffixes=('', '_b'))
assert (chk.box == chk.box_b).all()
log('H_prev baseline reproduced', int(E0.hit.sum()))

P2 = np.load(f'{V}/feature29_importance_20261227/_wf_models.npz', allow_pickle=True)
PP = np.load(f'{V}/retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz', allow_pickle=True)
XH = P2['design'][:, :36].astype(float).copy()
for j in [2, 13, 15]:
    XH[:, j] = PP['design'][:, j]
KEY = {(r, int(u)): i for r, u, i in zip(IDX.rid.values, IDX.u.values, IDX.i.values)}
MOR = P2['model_of_row']

def score_hprev(Xnew):
    """Xnew aligned to horse index. Return race outcomes like engine.evaluate, modeled races rescored."""
    n = len(eng.races)
    hit = np.zeros(n, int); pay = np.zeros(n); zero = np.zeros(n, int); box = [''] * n
    for k, v in eng.fixed.items():
        hit[k], pay[k], zero[k], box[k] = v
    for r in eng.R:
        idx = np.array([KEY[(r['rid'], int(u))] for u in r['u']])
        raw = np.empty(len(idx))
        for h in range(len(idx)):
            m = MOR[idx[h]]; hi = P2['kind'][m] == 'hi'
            x = Xnew[idx[h]]; w = 72 if hi else 36
            xx = np.concatenate([x, x]) if hi else x
            mu = P2['mu'][m, :w]; sd = np.maximum(P2['sd'][m, :w], 1e-9); b = P2['b'][m]
            z = (np.where(np.isnan(xx), mu, xx) - mu) / sd
            raw[h] = b[0] + (b[1:w + 1] * z).sum()
        hs = P2['design'][idx, 24]
        pen = np.where(r['mem'], 0.0, 0.05 * np.minimum(np.nan_to_num(hs, nan=0.0), 3.0))
        s0 = np.maximum(raw, 0.001) - pen
        s = s0 - np.where(r['lowj'], 0.05 * float(np.std(s0)), 0.0)
        order = sorted(range(len(s)), key=lambda q: (-s[q], r['u'][q]))
        bset = frozenset(int(r['u'][q]) for q in order[:3])
        hp = [y for c, y in r['pays'] if c == bset]
        k = r['k']
        hit[k] = 1 if hp else 0
        pay[k] = sum(hp)
        kk = len(bset & r['top3set'])
        zero[k] = int((not hp) and (not r['deadheat']) and kk == 0)
        box[k] = '-'.join(map(str, sorted(bset)))
    E = eng.meta.copy()
    E['hit'] = hit; E['pay'] = pay; E['zero'] = zero; E['box'] = box
    return E

# verify original design rescoring matches baseline
Echk = score_hprev(XH)
assert (Echk.box.values == E0.box.values).all(), 'rescore mismatch'
log('H_prev rescore matches')

def replace_hprev(moist_series, Bnew):
    X = XH.copy()
    rid = IDX.rid.values
    newm = pd.Series(rid).map(moist_series).values.astype(float)
    # only rows where original est is finite (Y rows). If new missing, keep original.
    use = np.isfinite(X[:, 0]) & np.isfinite(newm)
    # interactions use the body/sled already in design
    X[use, 13] = newm[use] * X[use, 2]
    X[use, 14] = newm[use] * X[use, 1]
    cu = X[:, 32]
    wet_new = np.where(np.isnan(cu), np.nan, ((newm >= 1.8) & (cu == 1.0)).astype(float))
    X[use, 34] = wet_new[use]
    X[use, 0] = newm[use]
    keys = list(zip(IDX.rid.values, IDX.u.astype(int).values))
    bn0 = np.array([B0i.bn.get(k, np.nan) for k in keys])
    bm0 = np.array([B0i.bm.get(k, np.nan) for k in keys])
    bn1 = np.array([Bnew.bn.get(k, np.nan) for k in keys])
    bm1 = np.array([Bnew.bm.get(k, np.nan) for k in keys])
    # delta on rows that have recomputed buckets
    okb = use & np.isfinite(bn0) & np.isfinite(bn1)
    X[okb, 20] = X[okb, 20] + (bn1[okb] - bn0[okb])
    okm = use & np.isfinite(bm0) & np.isfinite(bm1)
    X[okm, 21] = X[okm, 21] + (bm1[okm] - bm0[okm])
    # if original bucket mean nan and new finite or reverse: set to new when original recompute matches nan pattern
    only_new = use & ~np.isfinite(bm0) & np.isfinite(bm1) & ~np.isfinite(X[:, 21])
    X[only_new, 21] = bm1[only_new]
    only_old = use & np.isfinite(bm0) & ~np.isfinite(bm1)
    X[only_old, 21] = np.nan
    return X, int(use.sum())

Xa, na = replace_hprev(LAG, BAi)
Xb, nb = replace_hprev(MORN_B, BBi)
log('H_prev replaced rows', na, nb)
EA = score_hprev(Xa)
EB = score_hprev(Xb)
log('H_prev scored')

# ---------- v4e ----------
src = open(f'{MB}/s5_y_variants.py', encoding='utf-8').read().split('VARIANTS={')[0]
G = {'__file__': f'{MB}/s5_y_variants.py', '__name__': 's5lib'}
exec(compile(src, 's5_y_variants.py', 'exec'), G)
F = G['F']; COLS = G['F29'] + G['EX7']; y = G['y']; is_y = G['is_y']; pred = G['pred']
own = G['own']; lag = G['lag']; S2 = G['S2']; fit = G['fit_ridge']; apply = G['apply']
n = len(F); dates = F.date.values.astype(str)
inp = np.load(f'{MB}/s6_v4d_inputs.npz')
XA = inp['XA'].copy(); XBj = inp['XBj'].copy(); BWS = inp['BWS']
ib, imb, ibs, iem, isl = [COLS.index(c) for c in ['body_weight', 'moist_x_body', 'body_x_sled', 'est_moist', 'sled_weight']]
icu = COLS.index('class_up'); iwet = COLS.index('wet_x_class_up')
ibn = COLS.index('same_moist_bucket_n'); ibm = COLS.index('same_moist_bucket_fin_mean')

def sameday(X):
    X = X.copy(); X[:, ib] = BWS; X[:, imb] = X[:, iem] * BWS; X[:, ibs] = BWS * X[:, isl]; return X

def run_capture(segs):
    raw = np.full(n, np.nan); used = np.array([''] * n, dtype=object)
    models_day = {}  # (seg_id, day) -> dict kind->model
    assign = np.array([''] * n, dtype=object)
    seg_of = np.full(n, -1)
    day_of = np.full(n, -1)
    trown = np.where(np.isfinite(own), own, lag); hl = trown >= 3.0
    for sid, (st, plo, phi, Xt, Xp) in enumerate(segs):
        keep = dates >= st; predseg = pred & keep & (dates >= plo) & (dates <= phi)
        days = sorted(set(dates[keep])); di = {d: i for i, d in enumerate(days)}; DN = np.array([di.get(d, -1) for d in dates])
        tr = is_y & np.isfinite(y) & keep
        def sh(mask):
            c = np.zeros(len(days), bool); c[np.unique(DN[mask])] = True; return np.cumsum(c) - c
        db = sh(tr); rb = sh(tr & (trown >= 1.8)); hb = sh(tr & hl); XiT = np.hstack([Xt, Xt * hl[:, None]])
        for i in range(len(days)):
            cur = (DN == i) & predseg
            if db[i] < 10 or not cur.any():
                continue
            past = tr & (DN < i) & (DN >= 0); w = 0.92 ** ((i - 1 - DN).astype(float))
            mn = fit(Xt[past], y[past], w[past])
            if mn is None:
                continue
            raw[cur] = apply(mn, Xp[cur]); used[cur] = 'n'
            models_day[(sid, i)] = {'n': mn}
            assign[cur] = 'n'; seg_of[cur] = sid; day_of[cur] = i
            if rb[i] >= 10:
                pr = past & (trown >= 1.8)
                if pr.sum() >= 10:
                    mr = fit(Xt[pr], y[pr], w[pr]); rc = cur & (lag >= 1.8)
                    if mr is not None:
                        models_day[(sid, i)]['r'] = mr
                        if rc.any():
                            raw[rc] = apply(mr, Xp[rc]); used[rc] = 'r'; assign[rc] = 'r'
            if hb[i] >= 10:
                hc = cur & (S2 >= 3.0)
                if hc.any() and (past & hl).any():
                    mh = fit(XiT[past], y[past], w[past], 1.0)
                    if mh is not None:
                        models_day[(sid, i)]['hi'] = mh
                        raw[hc] = apply(mh, np.hstack([Xp[hc], Xp[hc]])); used[hc] = 'hi'; assign[hc] = 'hi'
    return raw, used, models_day, assign, seg_of, day_of

segs = [('2019-01-01', '0000', '2022-12-31', sameday(XBj), XBj), ('2022-01-02', '2023-01-01', '9999', sameday(XA), XA)]
log('v4e walkforward start')
raw, used, models_day, assign, seg_of, day_of = run_capture(segs)
W4 = np.load(f'{MB}/s6_cache/W4.npz', allow_pickle=True)
ok = np.isfinite(W4['raw']) | np.isfinite(raw)
diff = np.nanmax(np.abs(np.nan_to_num(raw, nan=-999) - np.nan_to_num(W4['raw'], nan=-999)))
log('v4e raw max diff vs W4', float(diff), 'used match', float(np.mean(used.astype(str) == W4['used'].astype(str))))

def replace_pred(X, moist_series, Bnew, Borig):
    X = X.copy()
    newm = F.rid.map(moist_series).values.astype(float)
    use = np.isfinite(X[:, iem]) & np.isfinite(newm)
    X[use, imb] = newm[use] * X[use, ib]
    X[use, COLS.index('moist_x_sled')] = newm[use] * X[use, isl]
    cu = X[:, icu]
    wet_new = np.where(np.isnan(cu), np.nan, ((newm >= 1.8) & (cu == 1.0)).astype(float))
    X[use, iwet] = wet_new[use]
    keys = list(zip(F.rid.values, F.umaban.astype(int).values))
    bn0 = np.array([Borig.bn.get(k, np.nan) for k in keys])
    bm0 = np.array([Borig.bm.get(k, np.nan) for k in keys])
    bn1 = np.array([Bnew.bn.get(k, np.nan) for k in keys])
    bm1 = np.array([Bnew.bm.get(k, np.nan) for k in keys])
    okb = use & np.isfinite(bn0) & np.isfinite(bn1)
    X[okb, ibn] = X[okb, ibn] + (bn1[okb] - bn0[okb])
    okm = use & np.isfinite(bm0) & np.isfinite(bm1)
    X[okm, ibm] = X[okm, ibm] + (bm1[okm] - bm0[okm])
    only_new = use & ~np.isfinite(bm0) & np.isfinite(bm1) & ~np.isfinite(X[:, ibm])
    X[only_new, ibm] = bm1[only_new]
    only_old = use & np.isfinite(bm0) & ~np.isfinite(bm1)
    X[only_old, ibm] = np.nan
    X[use, iem] = newm[use]
    return X

# buckets for v5mb history start 2019, used by pre-2023 prediction. 2024+ uses a22.
log('bucket v5mb original')
B0_19 = attach(buckets(prev_map, '2019-01-01'))
BA_19 = attach(buckets(lag_map, '2019-01-01'))
BB_19 = attach(buckets(b_map, '2019-01-01'))

def apply_saved(Xp_by_seg):
    out = np.full(n, np.nan)
    for i in range(n):
        knd = assign[i]
        if knd == '':
            continue
        sid = int(seg_of[i]); dd = int(day_of[i])
        md = models_day[(sid, dd)][knd]
        Xp = Xp_by_seg[sid]
        x = Xp[i:i+1]
        if knd == 'hi':
            out[i] = apply(md, np.hstack([x, x]))[0]
        else:
            out[i] = apply(md, x)[0]
    return out

# prediction matrices: seg0 XBj, seg1 XA
XA_a = replace_pred(XA, LAG, BAi, B0i)
XA_b = replace_pred(XA, MORN_B, BBi, B0i)
XBj_a = replace_pred(XBj, LAG, BA_19, B0_19)
XBj_b = replace_pred(XBj, MORN_B, BB_19, B0_19)
raw_a = apply_saved([XBj_a, XA_a])
raw_b = apply_saved([XBj_b, XA_b])
# original apply should match raw
raw_same = apply_saved([XBj, XA])
log('saved-model reapply max diff', float(np.nanmax(np.abs(np.nan_to_num(raw_same) - np.nan_to_num(raw)))))

C = pd.read_pickle(f'{MB}/C_horse_scores_v5e.pkl')
hs = np.minimum(F.horse_win_streak.fillna(0).values, 3.0)
mem = C.mem.values.astype(bool); lowj = C.lowj.values.astype(bool)
ylayer = (C.layer.values == '≤3歳')

def rebuild(rawv):
    s0 = np.maximum(rawv, 0.001) - np.where(mem, 0.0, 0.05 * hs)
    sc = s0.copy()
    for rid, ix in C[ylayer].groupby('rid').indices.items():
        ii = np.where(ylayer)[0][ix]
        s = s0[ii]
        if np.isfinite(s).all():
            sc[ii] = s - np.where(lowj[ii] & ~mem[ii], 0.05 * float(np.std(s)), 0.0)
    return sc

sc0 = rebuild(raw)
sc_a = rebuild(raw_a)
sc_b = rebuild(raw_b)
k = ylayer & np.isfinite(C.score.values)
log('v4e score rebuild max diff', float(np.nanmax(np.abs(sc0[k] - C.score.values[k]))))

# evaluate v4e boxes from horse scores
HS = pd.read_csv(f'{MB}/horse_scores_2019_2026_v4e.csv')
RL = pd.read_csv(f'{MB}/d4e/D3_race_level.csv')
P = pd.read_pickle(f'{SRC}/A_payouts.pkl')
pays = {r: [(frozenset(c), yv) for c, yv in zip(g.combo, g.yen)] for r, g in P.groupby('rid')}

# map C rows to scores
assert (C.rid.values == F.rid.values).all() and (C.umaban.values == F.umaban.values).all()

def v4e_eval(score_y):
    S = C[['rid', 'date', 'layer', 'umaban', 'mem', 'score']].copy()
    S['date'] = S.date.astype(str)
    sc = S.score.values.astype(float).copy()
    sc[ylayer] = score_y[ylayer]
    S['score'] = sc
    # non-Y keep stored score. For >=4 class_up and graded, stored final score is in horse_scores score, not necessarily C.score
    # Use horse_scores for non <=3, and for <=3 use recomputed.
    H = HS.rename(columns={'race_id': 'rid'}).copy()
    H['date'] = H.date.astype(str)
    merged = H.merge(S[['rid', 'umaban', 'score', 'mem']], on=['rid', 'umaban'], suffixes=('_h', '_c'))
    rows = []
    for rid, g in merged.groupby('rid', sort=False):
        if rid not in pays or len(g) < 3:
            continue
        layer = g.layer.iloc[0]
        if layer == '≤3歳':
            s = g.score_c.values.astype(float)
            if not np.isfinite(s).all():
                continue
            u = g.umaban.values
            memv = g.mem.values.astype(bool)
            order = sorted(range(len(u)), key=lambda q: (-s[q], u[q]))
            if memv.any():
                mi = int(np.where(memv)[0][0])
                order = [mi] + [q for q in order if q != mi]
            bset = frozenset(int(u[q]) for q in order[:3])
        else:
            # unchanged: use saved box
            continue
        hp = [yv for cc, yv in pays[rid] if cc == bset]
        t3 = frozenset().union(*[cc for cc, yv in pays[rid]])
        dh = len(pays[rid]) > 1
        rows.append(dict(rid=rid, date=g.date.iloc[0], layer=layer, box='-'.join(map(str, sorted(bset))),
                         hit=int(bool(hp)), pay=float(sum(hp)),
                         zero=int((not hp) and (not dh) and len(bset & t3) == 0)))
    Y = pd.DataFrame(rows)
    other = RL[RL.layer != '≤3歳'][['rid', 'date', 'layer', 'box', 'hit', 'pay', 'zero']].copy()
    other['date'] = other.date.astype(str)
    return pd.concat([Y, other], ignore_index=True)

V0 = v4e_eval(sc0)
VA = v4e_eval(sc_a)
VB = v4e_eval(sc_b)
# compare V0 to RL
cmp = V0.merge(RL[['rid', 'box', 'hit', 'pay', 'zero']], on='rid', suffixes=('', '_r'))
log('v4e box match', float((cmp.box == cmp.box_r).mean()), 'n', len(cmp), 'RL', len(RL))
if (cmp.box != cmp.box_r).any():
    bad = cmp[cmp.box != cmp.box_r]
    log('mismatch layers', bad.layer.value_counts().to_dict(), 'sample', bad[['rid', 'layer', 'box', 'box_r']].head(5).to_dict('records'))

def period(df):
    d = df.date.astype(str)
    return df[(d >= '2024-01-01') & (d <= '2026-12-21')].copy()

def summarize(model, variant, df, base=None):
    df = period(df)
    rows = []
    for L in ['全体', '≤3歳', '≥4歳平場', '重賞']:
        x = df if L == '全体' else df[df.layer == L]
        n_ = len(x)
        rec = dict(model=model, variant=variant, layer=L, races=n_, hits=int(x.hit.sum()),
                   roi=round(float(x.pay.sum() / (n_ * 600) * 100), 2) if n_ else None,
                   zero=int(x.zero.sum()))
        if base is not None:
            b = period(base)
            bb = b if L == '全体' else b[b.layer == L]
            rec['hits_base'] = int(bb.hit.sum())
            rec['roi_base'] = round(float(bb.pay.sum() / (len(bb) * 600) * 100), 2)
            rec['zero_base'] = int(bb.zero.sum())
            rec['d_hits'] = rec['hits'] - rec['hits_base']
            rec['d_roi'] = round(rec['roi'] - rec['roi_base'], 2)
            rec['d_zero'] = rec['zero'] - rec['zero_base']
            mm = x.merge(bb[['rid', 'box']], on='rid', suffixes=('', '_b'))
            rec['box_changed'] = int((mm.box != mm.box_b).sum())
        rows.append(rec)
    return rows

H0e = E0.rename(columns={})
rows = []
rows += summarize('H_prev_all3', '現行', E0)
rows += summarize('H_prev_all3', '(a) 前開催日最終公式', EA, E0)
rows += summarize('H_prev_all3', '(b) 朝のS1、無い日は(a)', EB, E0)
rows += summarize('v4e', '現行', V0)
rows += summarize('v4e', '(a) 前開催日最終公式', VA, V0)
rows += summarize('v4e', '(b) 朝のS1、無い日は(a)', VB, V0)
SU = pd.DataFrame(rows)
SU.to_csv(f'{BASE}/morning_align_summary.csv', index=False, encoding='utf-8-sig')
print(SU.to_string(index=False))

race = []
for model, variant, df in [
    ('H_prev_all3', '現行', E0), ('H_prev_all3', 'a', EA), ('H_prev_all3', 'b', EB),
    ('v4e', '現行', V0), ('v4e', 'a', VA), ('v4e', 'b', VB)]:
    x = period(df)[['rid', 'date', 'layer', 'box', 'hit', 'pay', 'zero']].copy()
    x['model'] = model; x['variant'] = variant
    race.append(x)
pd.concat(race).to_csv(f'{BASE}/morning_align_race_level.csv', index=False, encoding='utf-8-sig')

# coverage of S1 fallback in 2024-2026
ev_rids = period(base_out).rid
s1_missing = int(pd.Series(ev_rids).map(S1).isna().sum())
log('eval races', len(ev_rids), 'S1 missing', s1_missing)
log('done')
