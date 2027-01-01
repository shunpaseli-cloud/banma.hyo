#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本番アプリ再現テスト（2026年5月4日〜12月21日）で、基準 H を朝の水分版に置き換えて比べる。
H(a): 前の開催日の最終レース公式水分。H(b): 朝の v2 S1、無いレースは (a)。
モデルは学習し直さず、予測時の est_moist と派生だけ置換。切替は元のまま。
F1 は本番順位と H(b) の順位から作り直す。乾 F1 は朝の水分 (b) < 1.8 のとき F1、それ以外は H(b)。
出力: prod_vs_hmorning/ の新規ファイルのみ。"""
import os, sys, json, glob
from collections import defaultdict
import numpy as np, pandas as pd

BASE = '/home/workdir/banma-hyo/validations/leak_check_20270101'
OUT = f'{BASE}/prod_vs_hmorning'
V = '/home/workdir/banma-hyo/validations'
SRC = f'{V}/baseline_backfill_2019_2022_lambda2'
MB = f'{V}/moisture_backfill_2019_2022_lambda2'
if os.path.exists(OUT):
    raise SystemExit('prod_vs_hmorning は既にある')
os.makedirs(OUT)

M = pd.read_csv(f'{MB}/s2_race_moisture.csv', encoding='utf-8-sig').set_index('rid')
IDX = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
ZZ = np.load('/workspace/banma_rain_review_20261206/inputs/moisture_sources.npz', allow_pickle=True)
IDX['S1'] = ZZ['S1']
S1 = IDX.groupby('rid').S1.first()
LAG = M.lag.astype(float)
S1R = pd.Series(M.index.map(S1), index=M.index).astype(float)
MORN = S1R.where(S1R.notna(), LAG)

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

def buckets(moist_by_rid, start='2022-01-02'):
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

print('buckets', flush=True)
B0 = buckets(M.prev_race.astype(float).to_dict())
BA = buckets(LAG.to_dict())
BB = buckets(MORN.to_dict())

sys.path.insert(0, f'{V}/continuous_moisture_feature_20261228')
import engine as EN
eng = EN.Engine()
E0 = eng.evaluate(np.ones(29))
print('baseline hits', int(E0.hit.sum()), flush=True)

P2 = np.load(f'{V}/feature29_importance_20261227/_wf_models.npz', allow_pickle=True)
PP = np.load(f'{V}/retrain_prevweight_jockey_20261228/_wf_prev_jkhist.npz', allow_pickle=True)
XH = P2['design'][:, :36].astype(float).copy()
for j in [2, 13, 15]:
    XH[:, j] = PP['design'][:, j]
KEY = {(r, int(u)): i for r, u, i in zip(IDX.rid.values, IDX.u.values, IDX.i.values)}
MOR = P2['model_of_row']

def replace(moist_series, Bnew):
    X = XH.copy()
    newm = pd.Series(IDX.rid.values).map(moist_series).values.astype(float)
    use = np.isfinite(X[:, 0]) & np.isfinite(newm)
    X[use, 13] = newm[use] * X[use, 2]
    X[use, 14] = newm[use] * X[use, 1]
    cu = X[:, 32]
    wet_new = np.where(np.isnan(cu), np.nan, ((newm >= 1.8) & (cu == 1.0)).astype(float))
    X[use, 34] = wet_new[use]
    keys = pd.DataFrame({'rid': IDX.rid.values, 'umaban': IDX.u.astype(int).values})
    def col(B, c):
        t = B.rename(columns={c: 'v'})
        return keys.merge(t[['rid', 'umaban', 'v']], on=['rid', 'umaban'], how='left').v.values.astype(float)
    bn0, bm0 = col(B0, 'bn'), col(B0, 'bm')
    bn1, bm1 = col(Bnew, 'bn'), col(Bnew, 'bm')
    okb = use & np.isfinite(bn0) & np.isfinite(bn1)
    X[okb, 20] = X[okb, 20] + (bn1[okb] - bn0[okb])
    okm = use & np.isfinite(bm0) & np.isfinite(bm1)
    X[okm, 21] = X[okm, 21] + (bm1[okm] - bm0[okm])
    only_new = use & ~np.isfinite(bm0) & np.isfinite(bm1) & ~np.isfinite(X[:, 21])
    X[only_new, 21] = bm1[only_new]
    only_old = use & np.isfinite(bm0) & ~np.isfinite(bm1)
    X[only_old, 21] = np.nan
    X[use, 0] = newm[use]
    return X

def score_all(Xnew):
    """race outcomes and horse scores for modeled races. unmodeled keep fixed box and no new scores."""
    race_rows = []
    horse_rows = []
    for k, v in eng.fixed.items():
        rc = eng.races[k]
        hit, pay, zero, box = v
        race_rows.append(dict(rid=rc['rid'], date=rc['date'], layer=rc['layer'], modeled=False, box=box, hit=hit, pay=pay, zero=zero))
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
        s0 = np.maximum(raw, 0.001) - r['pen']
        s = s0 - np.where(r['lowj'], 0.05 * float(np.std(s0)), 0.0)
        order = sorted(range(len(s)), key=lambda q: (-s[q], r['u'][q]))
        bset = frozenset(int(r['u'][q]) for q in order[:3])
        hp = [y for c, y in r['pays'] if c == bset]
        hit = 1 if hp else 0
        pay = float(sum(hp))
        kk = len(bset & r['top3set'])
        zero = int((not hp) and (not r['deadheat']) and kk == 0)
        rc = eng.races[r['k']]
        race_rows.append(dict(rid=r['rid'], date=r['date'], layer=rc['layer'], modeled=True,
                              box='-'.join(map(str, sorted(bset))), hit=hit, pay=pay, zero=zero))
        rank = {int(r['u'][q]): i + 1 for i, q in enumerate(order)}
        for q, u in enumerate(r['u']):
            horse_rows.append(dict(rid=r['rid'], umaban=int(u), score=float(s[q]), rank=rank[int(u)], in_box=int(int(u) in bset)))
    return pd.DataFrame(race_rows), pd.DataFrame(horse_rows)

print('score original', flush=True)
R0, Hsc0 = score_all(XH)
saved = pd.read_csv(f'{V}/adjusted_time_salvage_20261228/baseline_race_outcomes.csv')
chk = R0.merge(saved[['rid', 'box']], on='rid')
print('orig box match', float((chk.box == chk.box_y).mean()) if 'box_y' in chk else chk.columns.tolist(), len(chk), flush=True)

print('score a/b', flush=True)
RA, HA = score_all(replace(LAG, BA))
RB, HB = score_all(replace(MORN, BB))

# compare to saved morning race boxes
prev = pd.read_csv(f'{BASE}/morning_align_race_level.csv')
for name, df, var in [('a', RA, 'a'), ('b', RB, 'b'), ('cur', R0, '現行')]:
    p = prev[(prev.model == 'H_prev_all3') & (prev.variant == var)]
    m = df.merge(p[['rid', 'box']], on='rid', suffixes=('', '_p'))
    print(name, 'match saved morning', float((m.box == m.box_p).mean()), len(m), flush=True)

RA.to_csv(f'{OUT}/H_a_race.csv', index=False)
RB.to_csv(f'{OUT}/H_b_race.csv', index=False)
HA.to_csv(f'{OUT}/H_a_horse.csv', index=False)
HB.to_csv(f'{OUT}/H_b_horse.csv', index=False)
Hsc0.to_csv(f'{OUT}/H_cur_horse_modeled.csv', index=False)

# ---------- fusion ----------
BT = f'{V}/prod_app_backtest_20270101'
D = pd.read_csv(f'{BT}/out/race_level_asis.csv')
D = D[(D.date >= '2026-05-04') & (D.date <= '2026-12-21')].copy()
print('period races', len(D), flush=True)

def load_prod():
    RR, HH = [], []
    for d in sorted(glob.glob(f'{BT}/runs/asis/prod/*/races.csv')):
        RR.append(pd.read_csv(d)); HH.append(pd.read_csv(d.replace('races.csv', 'horses.csv')))
    return pd.concat(RR), pd.concat(HH)
PR, PH = load_prod()

def prank_table(Rr, Hh):
    out = {}
    hb = {rid: g for rid, g in Hh.groupby('race_id')}
    for r in Rr.itertuples():
        if not isinstance(r.box_rank_order, str) or r.box_rank_order.count('-') != 2:
            continue
        order = [int(x) for x in r.box_rank_order.split('-')]
        g = hb[r.race_id].copy(); g['score'] = pd.to_numeric(g.score, errors='coerce')
        rest = g[~g.umaban.isin(order)].sort_values(['score', 'umaban'], ascending=[False, True])
        rk = {u: i + 1 for i, u in enumerate(order)}
        for u in rest.umaban:
            rk[int(u)] = len(rk) + 1
        out[r.race_id] = dict(rank=rk, box=frozenset(order))
    return out
PROD = prank_table(PR, PH)

HL = pd.read_csv(f'{V}/one_hit_vs_zero_hit_20261228/_horse_level_h_prev_all3.csv')

def hrank_from_saved():
    out = {}
    for rid, g in HL.groupby('rid'):
        g = g.sort_values(['in_box', 'model_rank'], ascending=[False, True])
        out[rid] = dict(rank={int(u): i + 1 for i, u in enumerate(g.umaban)},
                        box=frozenset(int(u) for u in g[g.in_box == 1].umaban))
    return out
HR0 = hrank_from_saved()

def hrank_morning(horse, race, saved_rank):
    """modeled: score order. unmodeled: saved H rank."""
    out = {}
    boxes = race.set_index('rid').box
    modeled = set(race.loc[race.modeled, 'rid'])
    for rid, g in horse.groupby('rid'):
        g = g.sort_values(['rank', 'umaban'])
        box = frozenset(int(x) for x in str(boxes[rid]).split('-'))
        out[rid] = dict(rank={int(u): int(rk) for u, rk in zip(g.umaban, g['rank'])}, box=box)
    for rid in race.loc[~race.modeled, 'rid']:
        if rid in saved_rank:
            out[rid] = dict(rank=saved_rank[rid]['rank'], box=frozenset(int(x) for x in str(boxes[rid]).split('-')))
    return out

HRB = hrank_morning(HB, RB, HR0)
HRA = hrank_morning(HA, RA, HR0)

def fuse_f1(p, h):
    horses = sorted(set(p['rank']) | set(h['rank']))
    mp, mh = max(p['rank'].values()) + 1, max(h['rank'].values()) + 1
    rp = {u: p['rank'].get(u, mp) for u in horses}
    rh = {u: h['rank'].get(u, mh) for u in horses}
    key = lambda u: (rp[u] + rh[u], rh[u], u)
    common = [u for u in horses if u in p['box'] and u in h['box']]
    rest = sorted([u for u in horses if u not in common], key=key)
    return frozenset((sorted(common, key=key) + rest)[:3])

RD = pd.read_csv(f'{V}/missed_horse_profile_20270101/race_dataset.csv')
RD['pays_l'] = RD.pays.map(json.loads)
RD['t3'] = RD.top3set.map(lambda s: set(json.loads(s)))
INFO = RD.set_index('rid')

def judge(rid, box):
    r = INFO.loc[rid]
    box = frozenset(box)
    pay = sum(p for c, p in r.pays_l if frozenset(c) == box)
    hit = int(pay > 0)
    k = len(box & r.t3)
    return hit, float(pay), int((not hit) and (not bool(r.deadheat)) and k == 0)

def bset(s):
    return frozenset(int(x) for x in str(s).split('-') if str(x).strip().isdigit())

rows = []
f1_repro_mismatch = 0
for rec in D.itertuples():
    rid = rec.rid
    p = PROD.get(rid)
    row = dict(rid=rid, date=rec.date, layer=rec.layer, band_saved=rec.band,
               PROD_box=rec.PROD_box, PROD_hit=rec.PROD_hit, PROD_pay=rec.PROD_pay, PROD_zero=rec.PROD_zero,
               H_box=rec.H_box, H_hit=rec.H_hit, H_pay=rec.H_pay, H_zero=rec.H_zero,
               F1_saved_box=rec.F1_box, F1_saved_hit=rec.F1_hit, F1_saved_pay=rec.F1_pay, F1_saved_zero=rec.F1_zero)
    # morning boxes
    for tag, race in [('Ha', RA), ('Hb', RB)]:
        rr = race.set_index('rid').loc[rid]
        row[f'{tag}_box'] = rr.box; row[f'{tag}_hit'] = int(rr.hit); row[f'{tag}_pay'] = float(rr.pay); row[f'{tag}_zero'] = int(rr.zero)
        row[f'{tag}_modeled'] = bool(rr.modeled)
    if p is None or rid not in HRB:
        raise SystemExit('missing rank ' + rid)
    f1b = fuse_f1(p, HRB[rid])
    f1_orig = fuse_f1(p, HR0[rid])
    if '-'.join(map(str, sorted(f1_orig))) != rec.F1_box:
        f1_repro_mismatch += 1
    hh, pp, zz = judge(rid, f1b)
    row['F1b_box'] = '-'.join(map(str, sorted(f1b))); row['F1b_hit'] = hh; row['F1b_pay'] = pp; row['F1b_zero'] = zz
    morn = MORN.get(rid, np.nan)
    lag = LAG.get(rid, np.nan)
    s1 = S1R.get(rid, np.nan)
    row['moist_b'] = float(morn) if pd.notna(morn) else np.nan
    row['moist_a'] = float(lag) if pd.notna(lag) else np.nan
    row['S1'] = float(s1) if pd.notna(s1) else np.nan
    row['s1_missing'] = int(pd.isna(s1))
    dry = pd.notna(morn) and morn < 1.8
    row['dry_morning'] = int(dry)
    if dry:
        row['DRYF1_box'] = row['F1b_box']; row['DRYF1_hit'] = hh; row['DRYF1_pay'] = pp; row['DRYF1_zero'] = zz
    else:
        row['DRYF1_box'] = row['Hb_box']; row['DRYF1_hit'] = row['Hb_hit']; row['DRYF1_pay'] = row['Hb_pay']; row['DRYF1_zero'] = row['Hb_zero']
    rows.append(row)

RL = pd.DataFrame(rows)
print('F1 original repro mismatch', f1_repro_mismatch, 'of', len(RL), flush=True)
RL.to_csv(f'{OUT}/race_level.csv', index=False, encoding='utf-8-sig')

def band(x):
    if pd.isna(x):
        return '不明'
    return '乾<1.8' if x < 1.8 else ('雨1.8-2.9' if x < 3.0 else '重≥3.0')
RL['band_morning'] = RL.moist_b.map(band)

days = sorted(RL.date.unique())
half_cut = days[len(days) // 2]
# halves: meeting days ordered, first half
n_days = len(days)
first = set(days[: n_days // 2])
RL['half'] = np.where(RL.date.isin(first), '前半', '後半')
print('days', n_days, 'half cut first day of latter', days[n_days // 2], 'first half days', n_days // 2, flush=True)

METHODS = [
    ('本番アプリ', 'PROD'),
    ('H（元の値）', 'H'),
    ('H(a)', 'Ha'),
    ('H(b)', 'Hb'),
    ('F1 on H(b)', 'F1b'),
    ('乾だけF1 on H(b)', 'DRYF1'),
    ('F1（元のH）', 'F1_saved'),
]

def metrics(df, prefix):
    n = len(df)
    if n == 0:
        return dict(races=0, hits=0, roi=np.nan, zero=0, roi_ex_top3=np.nan)
    pay = df[f'{prefix}_pay']
    rest = df.sort_values(f'{prefix}_pay', ascending=False).iloc[3:]
    return dict(races=n, hits=int(df[f'{prefix}_hit'].sum()),
                roi=round(float(pay.sum() / (n * 600) * 100), 2),
                zero=int(df[f'{prefix}_zero'].sum()),
                roi_ex_top3=round(float(rest[f'{prefix}_pay'].sum() / (600 * len(rest)) * 100), 2) if len(rest) else np.nan)

out = []
slices = [('全体', RL)]
for L in ['≤3歳', '≥4歳平場', '重賞']:
    slices.append((L, RL[RL.layer == L]))
for h in ['前半', '後半']:
    slices.append((h, RL[RL.half == h]))
for b in ['乾<1.8', '雨1.8-2.9', '重≥3.0', '不明']:
    slices.append(('朝水分 ' + b, RL[RL.band_morning == b]))
for b in ['乾<1.8', '雨1.8-2.9', '重≥3.0', '不明']:
    slices.append(('保存帯 ' + str(b), RL[RL.band_saved == b]))

for sname, sdf in slices:
    for mname, pref in METHODS:
        rec = dict(slice=sname, method=mname, **metrics(sdf, pref))
        out.append(rec)
SU = pd.DataFrame(out)
SU.to_csv(f'{OUT}/summary.csv', index=False, encoding='utf-8-sig')
pd.set_option('display.width', 220)
pd.set_option('display.max_rows', 300)
print(SU.to_string(index=False))
print('S1 missing in period', int(RL.s1_missing.sum()), 'dry morning', int(RL.dry_morning.sum()))
print('unmodeled', int((~RL.Hb_modeled).sum()))
