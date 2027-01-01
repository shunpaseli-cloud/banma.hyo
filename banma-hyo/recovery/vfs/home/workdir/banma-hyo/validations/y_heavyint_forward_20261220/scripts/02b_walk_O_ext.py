#!/usr/bin/env python3
"""O (>=4yo flat) monthly walk-forward PL scores (PROD and O_H50) through 2026-12-21, exact method of v3_replay 03_walk_O.py. Read-only."""
import sys, os, json, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/workspace/banma_band_winner_profiles/shared")
sys.path.insert(0, "/workspace/banma_heavy_track/explore_loop_20261201/scripts")
sys.path.insert(0, "/workspace/banma_fieldlevel/scripts")
sys.path.insert(0, "/workspace/banma_card_horse_score_experiment")
import numpy as np
from scipy.optimize import minimize
import pipeline as P
import fl_features as F
import o_engine as OE
EXT = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work"
MY = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220"
FEATS_ELO = list(P.F1) + F.colnames("R5_elo")
def isW(d): return d[5:7] in ("12", "01", "02")
def walk(fr, variant, feats=FEATS_ELO):
    out = {}; info = dict(variant=variant, viol=0, ntrain={})
    for mo in P.months("2023-01", "2026-12"):
        start = mo + "-01"; s = isW(start)
        tr = [r for r in fr if r["date"] < start and r["rtype"] == "pure_O"]
        info["viol"] += sum(r["date"] >= start for r in tr)
        ev = [r for r in fr if r["date"][:7] == mo and r["rtype"] == "pure_O"]
        if not ev or len(tr) < 30: continue
        info["ntrain"][mo] = len(tr)
        mu, sd = P.standardize_stats(tr, feats, "O")
        def tx(r):
            rr = dict(r); rr["rows"] = [dict(x, f={k: (x["f"][k] - mu[i]) / sd[i] for i, k in enumerate(feats)}) for x in r["rows"] if x["band"] == "O"]; return rr
        wf = {"O_H50": 0.5}.get(variant)
        dd = {r["rid"]: r["date"] for r in tr}
        rwf = (lambda rid: 1.0) if wf is None else (lambda rid: 1.0 if isW(dd[rid]) == s else wf)
        X, M, O, W = OE.pack_w([tx(r) for r in tr], feats, lambda r, n: False, rwf)
        if np.all(W == 1.0): beta = P.fit(X, M, O)
        else: beta = minimize(OE.pl_negll_w, np.zeros(X.shape[2]), args=(X, M, O, P.LAMBDA, W), jac=True, method="L-BFGS-B", options=dict(maxiter=500)).x
        for r in ev:
            Z = (np.array([[x["f"][k] for k in feats] for x in r["rows"]]) - mu) / sd
            out[r["rid"]] = {str(int(x["no"])): float(u) for x, u in zip(r["rows"], Z @ beta)}
    return out, info
uni = json.load(open(f"{EXT}/races_unified_ext.json"))
fr = P.build_features(uni)
_, rel = F.build(uni)
elo_cols = F.colnames("R5_elo")
for r in fr:
    for x in r["rows"]:
        v = rel[(r["rid"], int(x["no"]))]["R5_elo"]
        for k, val in zip(elo_cols, v): x["f"][k] = float(val)
res = {}; infos = {}
for v in ("PROD", "O_H50"):
    res[v], infos[v] = walk(fr, v)
ref = json.load(open("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/o_scores_20261214.json"))
chk = {}
for v in ("PROD", "O_H50"):
    d = [abs(res[v][rid][u] - val) for rid, s in ref[v].items() if rid in res[v] for u, val in s.items() if u in res[v][rid]]
    miss = [rid for rid in ref[v] if rid not in res[v]]
    chk[v] = dict(n=len(d), maxdiff=float(max(d)), missing_rids=len(miss))
print(json.dumps(chk), {v: infos[v]["viol"] for v in infos})
print({v: sorted(k for k in res[v] if k >= "20261219") for v in res})
json.dump(res, open(f"{MY}/work/o_scores_ext_20261221.json", "w"))
json.dump(dict(check_vs_replay_le1214=chk, info=infos), open(f"{MY}/work/o_ext_check.json", "w"), indent=1)
