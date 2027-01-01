#!/usr/bin/env python3
"""Capture, for every kit-period horse row, the walk-forward Y-layer model (B_cur = production y_signals_p9 replay)
that produced its raw score, plus the exact design row.
The loop below is a line-by-line copy of engine_rr.run_pool (B_cur path) from
/workspace/banma_rain_review_20261206/scripts/engine_rr.py, calling the same engine functions, with recording added.
Feature values come from the existing JS-dumped matrix (anauma/chaos_lambda/horse_rows.json -> age_models horse_arrays.npz).
Verifies bit-level reproduction of outputs/raw_scores/Y__B_cur.npz. Read-only inputs."""
import sys, os, json
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, '/workspace/banma_rain_review_20261206/scripts')
import numpy as np, pandas as pd
import engine_rr as E
B = E.B
OUT = '/workspace/banma-hyo/recovery/np_blend_20270101/regen/wf_models'
D = E.Data()
cfg = json.load(open(E.OUT / 'run_configs.json'))['B_cur']
X = D.feats(cfg.get("feats", ["29", "ex"]), cfg.get("msrc", "LAG"))
msw = D.ms(cfg.get("sw", "LAG")); mtr = D.ms(cfg.get("tr_rain", "OWNTR"))
thr = cfg.get("rain", 1.8); lam = cfg.get("lam", 0.92)
heavy = cfg.get("heavy"); hmode = cfg.get("hmode", "int"); hlab = cfg.get("heavy_lab", heavy)
hgate = D.ms(cfg.get("hgate", "S2")) if heavy else None
htr = D.ms("OWNTR")
y = D.y; ok = np.isfinite(y)
raw = np.full(len(y), np.nan); used = np.array([""] * len(y), dtype=object)
train_mask = D.is_y; pred_mask = D.row_layer == "Y"
tr = train_mask & ok
days_before = E._subs_has(D, tr)
rain_before = E._subs_has(D, tr & (mtr >= thr))
heavy_before = E._subs_has(D, tr & (htr >= hlab))
Xh = X
hl = (htr >= hlab)
ci = list(range(X.shape[1]))
XiT = np.hstack([Xh, Xh[:, ci] * hl[:, None]])
WARM = B.WARM
models = []   # list of (mu, sd, b, kind)
model_of_row = np.full(len(y), -1)
design = np.full((len(y), 72), np.nan)
def reg(m, kind):
    models.append((m[1], m[2], m[3], kind)); return len(models) - 1
for i in range(len(D.days)):
    cur = (D.DN == i) & pred_mask
    if days_before[i] < WARM or not np.any(cur): continue
    past = tr & (D.DN < i)
    age = (i - 1 - D.DN).astype(float)
    w = lam ** age
    mn = B.fit_ridge(X[past], y[past], w[past])
    if mn is None: continue
    raw[cur] = B.apply(mn, X[cur]); used[cur] = "n"
    mid = reg(mn, 'n'); model_of_row[cur] = mid; design[np.ix_(cur, range(36))] = X[cur]
    if thr is not None and rain_before[i] >= WARM:
        pr = past & (mtr >= thr)
        if pr.sum() >= 10:
            mr = B.fit_ridge(X[pr], y[pr], w[pr])
            rc = cur & (msw >= thr)
            if mr is not None and rc.any():
                raw[rc] = B.apply(mr, X[rc]); used[rc] = "r"
                mid = reg(mr, 'r'); model_of_row[rc] = mid; design[np.ix_(rc, range(36))] = X[rc]
    if heavy and heavy_before[i] >= WARM:
        hc = cur & (hgate >= heavy)
        if not hc.any(): continue
        ph = past.copy()
        if not (ph & hl).any(): continue
        mh = B.fit_ridge(XiT[ph], y[ph], w[ph], lam=1.0)
        if mh is not None:
            Xd = np.hstack([X[hc], X[hc][:, ci]])
            raw[hc] = B.apply(mh, Xd); used[hc] = "hi"
            mid = reg(mh, 'hi'); model_of_row[hc] = mid; design[hc] = Xd
ref = np.load('/workspace/banma_rain_review_20261206/outputs/raw_scores/Y__B_cur.npz')
print('raw equal:', np.array_equal(np.nan_to_num(raw, nan=-999), np.nan_to_num(ref['raw'], nan=-999)), 'used equal:', np.array_equal(used.astype(str), ref['used'].astype(str)))
print('models', len(models), pd.Series([m[3] for m in models]).value_counts().to_dict())
print('design widths', pd.Series(used[model_of_row >= 0]).value_counts().to_dict())
idx = pd.read_csv('/workspace/banma_age_models/outputs/horse_index.csv')
np.savez_compressed(os.path.join(OUT, '_wf_models.npz'), raw=raw, model_of_row=model_of_row, design=design,
    mu=np.array([np.pad(m[0], (0, 72 - len(m[0])), constant_values=np.nan) for m in models]),
    sd=np.array([np.pad(m[1], (0, 72 - len(m[1])), constant_values=np.nan) for m in models]),
    b=np.array([np.pad(m[2], (0, 73 - len(m[2])), constant_values=np.nan) for m in models]),
    kind=np.array([m[3] for m in models]))
idx.assign(used=used.astype(str), raw=raw, model_of_row=model_of_row).to_csv(os.path.join(OUT, '_wf_rows.csv'), index=False)
print('saved')
