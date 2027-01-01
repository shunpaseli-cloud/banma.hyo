#!/usr/bin/env python3
# H_prev_all3 の ≤3歳（Y層）前向き学習を 2026年12月30日まで延長して回す。
# 手順は capture_walkforward_models.py / retrain_and_rank.py の walkforward と同じ（逐語移植、入力だけ延長版）。
# H のスコア = 当日馬体重で学習した日次モデル（通常/雨/高水分）× 推論時は馬体重3列を前走値 → max(raw,0.001) − 0.05·min(連勝,3) − 低勝率騎手 0.05·SD。
# VARIANT=repro: 元と同じ水分（LAG=同日前レース公式、切替LAG、高水分ゲートS2）
# VARIANT=morn : 水分を朝（S1、無ければ前開催日最終）に統一（特徴量・バケット・雨切替・高水分ゲート。学習ラベルの雨判定は過去レースの公式）
import os, sys, json, collections, time
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np, pandas as pd
from pathlib import Path
sys.path.insert(0, '/workspace/banma_rain_review_20261206/scripts')
import engine_base as B
HERE = Path(__file__).resolve().parent
VAR = os.environ.get('VARIANT', 'repro'); SUF = '' if VAR == 'repro' else '_morn'
T0 = time.time()
def log(*a): print(f'[{time.time()-T0:7.1f}s]', *a, flush=True)
A = np.load(HERE/f'horse_arrays_ext{SUF}.npz'); IDX = pd.read_csv(HERE/f'horse_index_ext{SUF}.csv')
MS = np.load(HERE/'moisture_sources_ext.npz')
X29, Xex, y = A['X29'], A['Xex'], A['y']
rid = IDX.rid.values; date = IDX.date.values.astype(str); sub = IDX.subtype.values
days = sorted(set(date.tolist())); di = {d: i for i, d in enumerate(days)}; DN = np.array([di[d] for d in date])
is_y = np.isin(sub, ['pure_2', 'pure_3', 'mixed_3_4plus'])
row_layer = np.where(date >= '2023-01-02', IDX.layer.values, 'warm')
LAG = MS['LAG']; OWNTR = np.where(np.isfinite(MS['OWN']), MS['OWN'], LAG)
S2 = np.where(np.isfinite(MS['S2']), MS['S2'], LAG); MORN = MS['MORN']
X0 = np.hstack([X29, Xex])
if VAR == 'repro': msw, hgate = LAG, S2
else: msw, hgate = MORN, MORN
mtr = OWNTR; htr = OWNTR; thr = 1.8; lam = 0.92; heavy = 3.0
def walkforward(X):
    ok = np.isfinite(y); raw = np.full(len(y), np.nan); used = np.array([''] * len(y), dtype=object)
    tr = is_y & ok; pred_mask = row_layer == 'Y'
    def subs_has(mask):
        h = np.zeros(len(days), bool); h[np.unique(DN[mask])] = True; return np.cumsum(h) - h
    days_before = subs_has(tr); rain_before = subs_has(tr & (mtr >= thr)); heavy_before = subs_has(tr & (htr >= heavy))
    hl = (htr >= heavy); XiT = np.hstack([X, X * hl[:, None]])
    models = []; mor = np.full(len(y), -1)
    def reg(m, kind): models.append((m[1], m[2], m[3], kind)); return len(models) - 1
    for i in range(len(days)):
        cur = (DN == i) & pred_mask
        if days_before[i] < B.WARM or not np.any(cur): continue
        past = tr & (DN < i); w = lam ** (i - 1 - DN).astype(float)
        mn = B.fit_ridge(X[past], y[past], w[past])
        if mn is None: continue
        raw[cur] = B.apply(mn, X[cur]); used[cur] = 'n'; mor[cur] = reg(mn, 'n')
        if rain_before[i] >= B.WARM:
            pr = past & (mtr >= thr)
            if pr.sum() >= 10:
                mr = B.fit_ridge(X[pr], y[pr], w[pr]); rc = cur & (msw >= thr)
                if mr is not None and rc.any():
                    raw[rc] = B.apply(mr, X[rc]); used[rc] = 'r'; mor[rc] = reg(mr, 'r')
        if heavy_before[i] >= B.WARM:
            hc = cur & (hgate >= heavy)
            if not hc.any() or not (past & hl).any(): continue
            mh = B.fit_ridge(XiT[past], y[past], w[past], lam=1.0)
            if mh is not None:
                Xd = np.hstack([X[hc], X[hc]]); raw[hc] = B.apply(mh, Xd); used[hc] = 'hi'; mor[hc] = reg(mh, 'hi')
    return raw, used, mor, models
# 前走馬体重（retrain_and_rank.previous_body_weight と同じ規則。馬のキーは canonical の 名前NFKC|生年月日）
import unicodedata
CAN = json.load(open(HERE/'canonical_races_ext.json'))
KEYM = {(r['race_id'], int(e['umaban'])): unicodedata.normalize('NFKC', e['name'])+'|'+str(e['birth_date']) for r in CAN for e in r['entries']}
JK = {(r['race_id'], int(e['umaban'])): e['jockey'] for r in CAN for e in r['entries']}
keys = np.array([KEYM[(r, int(u))] for r, u in zip(rid, IDX.u.values)])
bw = X0[:, 2]; prev = np.full(len(bw), np.nan)
by = collections.defaultdict(list)
for i in np.lexsort((rid, date)): by[keys[i]].append(i)
for k, rows in by.items():
    for t, i in enumerate(rows):
        for s in range(t - 1, -1, -1):
            j = rows[s]
            if date[j] < date[i] and np.isfinite(bw[j]) and bw[j] > 0: prev[i] = bw[j]; break
XH = X0.copy(); XH[:, 2] = prev; XH[:, 13] = XH[:, 0] * prev; XH[:, 15] = prev * XH[:, 1]
log('data', VAR, 'rows', len(y), 'days', len(days))
raw_day, used, mor, models = walkforward(X0)
log('WF done models', len(models))
def apply_rows(X):
    out = np.full(len(y), np.nan)
    for i in np.where(mor >= 0)[0]:
        mu, sd, b, kind = models[mor[i]]
        x = np.concatenate([X[i], X[i]]) if kind == 'hi' else X[i]
        z = (np.where(np.isnan(x), mu, x) - mu) / np.maximum(sd, 1e-9); out[i] = b[0] + (b[1:] * z).sum()
    return out
rawH = apply_rows(XH)
LOWJ = {'中山直樹', '松本秀克', '村上章'}
mem = A['mem']; hs = X29[:, 24]
df = pd.DataFrame(dict(rid=rid, date=date, umaban=IDX.u.values, layer=IDX.layer.values, used=used.astype(str), raw_day=raw_day, raw_h=rawH, mem=mem,
                       jockey=[JK[(r, int(u))] for r, u in zip(rid, IDX.u.values)], prev_bw=prev))
df = df[mor >= 0].copy()
df['pen'] = np.where(df.mem == 1, 0.0, 0.05 * np.minimum(np.nan_to_num(hs[mor >= 0], nan=0.0), 3.0))
df['s0'] = np.maximum(df.raw_h, 0.001) - df.pen
df['lowj'] = df.jockey.isin(LOWJ) & (df.mem == 0)
sd_r = df.groupby('rid').s0.transform(lambda s: float(np.std(s)))
df['score'] = df.s0 - np.where(df.lowj, 0.05 * sd_r, 0.0)
def boxes(g):
    g = g.sort_values(['score', 'umaban'], ascending=[False, True])
    order = list(g.umaban)
    if (g.mem == 1).any(): order = list(g.umaban[g.mem == 1]) + [u for u in order if u not in set(g.umaban[g.mem == 1])]
    return pd.Series({u: int(u in order[:3]) for u in g.umaban})
df = df.sort_values(['rid', 'umaban'])
ib = {}
for r_, g in df.groupby('rid'):
    s = boxes(g)
    for u, v in s.items(): ib[(r_, u)] = v
df['in_box'] = [ib[(a, b)] for a, b in zip(df.rid, df.umaban)]
df.to_csv(HERE/f'h_ext_{VAR}_horse_scores.csv', index=False)
# 再現検査（repro のみ意味がある）: 元の _wf_models.npz の raw と比較
P2 = np.load('/home/workdir/banma-hyo/validations/feature29_importance_20261227/_wf_models.npz', allow_pickle=True)
n0 = len(P2['raw'])
eq = np.isclose(np.nan_to_num(raw_day[:n0], nan=-999), np.nan_to_num(P2['raw'], nan=-999), atol=1e-9, rtol=0)
log('raw_day vs _wf_models.raw (kit期間)', 'exact-equal', bool(np.array_equal(np.nan_to_num(raw_day[:n0], nan=-999), np.nan_to_num(P2['raw'], nan=-999))), 'close', float(eq.mean()))
log('saved', len(df), 'rows', df.rid.nunique(), 'races', df.date.min(), df.date.max())
