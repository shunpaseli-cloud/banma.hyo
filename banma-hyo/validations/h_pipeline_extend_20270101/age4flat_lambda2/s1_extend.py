#!/usr/bin/env python3
"""全期間の特徴量を同じコードで作り直して凍結フレームと照合し、2026年10月・11月の月次モデル（O_H50）を同じ学習データで再現・保存。"""
import sys, json, pickle, time
import numpy as np
sys.path.insert(0, "/workspace/banma_exp_age4_retrain/scripts")
from common import *            # OE, P, F, FEATS_ELO, load_frame, Kit
from scipy.optimize import minimize
OUT = "/workspace/banma-hyo/validations/h_pipeline_extend_20270101/age4flat_lambda2"; sys.path.insert(0, OUT)
import age4flat_daily as AD
t0 = time.time()
ALL, moist, added, raw = AD.load_history(AD.DEFAULT_OFFICIAL)
print("races", len(ALL), "added from official", len(added), min(added), max(added), flush=True)
fe = P.build_features(ALL); base, rel = AD.FL.build(ALL); AD.attach_fl(fe, rel)
fr0 = load_frame(); fd0 = {r["rid"]: r for r in fr0}; fdn = {r["rid"]: r for r in fe}
nrow = 0; maxd = 0.0; nbad = 0; missing = 0; rowmis = 0
for rid, r0 in fd0.items():
    rn = fdn.get(rid)
    if rn is None: missing += 1; continue
    if [x["no"] for x in r0["rows"]] != [x["no"] for x in rn["rows"]] or r0["rtype"] != rn["rtype"]: rowmis += 1; continue
    for a, b in zip(r0["rows"], rn["rows"]):
        dd = max(abs(a["f"][k] - b["f"][k]) for k in FEATS_ELO); maxd = max(maxd, dd); nbad += dd > 1e-9; nrow += 1
ver = dict(old_races=len(fd0), missing_in_rebuild=missing, row_or_rtype_mismatch=rowmis, rows_compared=nrow, rows_feat_diff_gt_1e9=int(nbad), max_abs_feat_diff=maxd)
print("verify", ver, flush=True)
def isW(d): return d[5:7] in ("12", "01", "02")
def fit_month(fr, mo, feats=FEATS_ELO, wf=0.5):
    start = mo + '-01'; s = isW(start)
    tr = [r for r in fr if r['date'] < start and r['rtype'] == 'pure_O']
    mu, sd = P.standardize_stats(tr, feats, 'O')
    def tx(r):
        rr = dict(r); rr['rows'] = [dict(x, f={k: (x['f'][k] - mu[i]) / sd[i] for i, k in enumerate(feats)}) for x in r['rows'] if x['band'] == 'O']; return rr
    dd = {r['rid']: r['date'] for r in tr}
    X, M, O, Wt = OE.pack_w([tx(r) for r in tr], feats, lambda r, n: False, lambda rid: 1.0 if isW(dd[rid]) == s else wf)
    beta = minimize(OE.pl_negll_w, np.zeros(X.shape[2]), args=(X, M, O, P.LAMBDA, Wt), jac=True, method='L-BFGS-B', options=dict(maxiter=500)).x
    return mu, sd, beta, len(tr)
MOD = {mo: fit_month(fr0, mo) for mo in ("2026-10", "2026-11")}
json.dump({mo: dict(mu=list(map(float, m[0])), sd=list(map(float, m[1])), beta=list(map(float, m[2])), n_train=m[3], feats=FEATS_ELO) for mo, m in MOD.items()},
          open(f"{OUT}/frozen_model_oct_nov2026.json", "x"), indent=1)
pickle.dump(dict(fe_new=[r for r in fe if r['date'] >= '2026-10-01'], ver=ver, moist=moist), open(f"{OUT}/fe_from_oct.pkl", "xb"))
json.dump(ver, open(f"{OUT}/verify_features.json", "x"), indent=1)
print("done", round(time.time() - t0, 1))
