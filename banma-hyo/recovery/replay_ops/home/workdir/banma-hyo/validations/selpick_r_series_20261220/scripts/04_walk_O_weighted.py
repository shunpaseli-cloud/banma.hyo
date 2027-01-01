#!/usr/bin/env python3
"""Monthly walk-forward PL for >=4yo flat (O_H50 variant) with R-series race weights
(x off-season decay 0.5, identical to 03_walk_O.py). Race weights use only that training race's own payout (date < month start).
Usage: python3 04_walk_O_weighted.py [--scramble] name1,name2,..."""
import sys, os, json, time, pickle, copy
from multiprocessing import Pool
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
for p in ["/workspace/banma_band_winner_profiles/shared", "/workspace/banma_heavy_track/explore_loop_20261201/scripts", "/workspace/banma_fieldlevel/scripts", "/workspace/banma_card_horse_score_experiment"]:
    sys.path.insert(0, p)
import numpy as np, pandas as pd
from scipy.optimize import minimize
import pipeline as P, o_engine as OE

MY = "/home/workdir/banma-hyo/validations/selpick_r_series_20261220/outputs"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
SCR_FROM = "2025-01-01"

def isW(d): return d[5:7] in ("12", "01", "02")

def load(scramble=False):
    d = pickle.load(open(f"{MY}/o_features_20261214.pkl", "rb"))
    fr = d["fr"]; feats = d["feats"]
    pay = pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv").groupby("rid")["yen_per_100"].max().astype(float).to_dict()
    if scramble:
        rng = np.random.default_rng(20261206)
        fr = copy.deepcopy(fr)
        late = sorted([r for r in fr if r["date"] >= SCR_FROM], key=lambda r: r["rid"])
        for r in late:
            fins = [x["finish"] for x in r["rows"]]; sts = [x["status"] for x in r["rows"]]
            p = rng.permutation(len(fins))
            for x, k in zip(r["rows"], p): x["finish"] = fins[k]; x["status"] = sts[k]
        vals = np.array([pay.get(r["rid"], np.nan) for r in late]); vals = vals[rng.permutation(len(vals))]
        for r, v in zip(late, vals): pay[r["rid"]] = v
    return fr, feats, pay

def base_rank():
    O = json.load(open("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/o_scores_20261214.json"))["O_H50"]
    rk = {}
    for rid, sc in O.items():
        nos = sorted(sc, key=lambda n: (-sc[n], int(n)))
        rk[rid] = {int(n): i + 1 for i, n in enumerate(nos)}
    return rk

def race_weight_fn(name, fr, pay):
    def T(rid): return pay.get(rid, np.nan)
    def logpay(t): return max(0.25, np.log(t / 100) / np.log(100))
    if name == "O_base": return lambda r: 1.0
    if name.startswith("R_O_logpay_a"):
        a = float(name.split("_a")[-1])
        return lambda r: 1.0 if not np.isfinite(T(r["rid"])) else 1 + a * (logpay(T(r["rid"])) - 1)
    if name == "R_O_sqrtpay":
        return lambda r: 1.0 if not np.isfinite(T(r["rid"])) else float(np.clip(np.sqrt(T(r["rid"]) / 10000), 0.25, 4))
    if name == "R_O_linpay":
        return lambda r: 1.0 if not np.isfinite(T(r["rid"])) else float(np.clip(T(r["rid"]) / 10000, 0.1, 10))
    if name.startswith("R_O_upset2"):
        mult = float(name.split("_m")[-1]) if "_m" in name else 2.0
        rk = base_rank()
        ups = set()
        for r in fr:
            if r["rid"] not in rk: continue
            rows = [x for x in r["rows"] if x["band"] == "O"]
            if any(x["status"] == "finished" and x["finish"] is not None and x["finish"] <= 3 and rk[r["rid"]].get(int(x["no"]), 0) >= 4 for x in rows):
                ups.add(r["rid"])
        return lambda r: mult if r["rid"] in ups else 1.0
    raise ValueError(name)

def walk(fr, feats, wfun):
    out = {}; viol = 0
    for mo in P.months("2023-01", "2026-12"):
        start = mo + "-01"; s = isW(start)
        tr = [r for r in fr if r["date"] < start and r["rtype"] == "pure_O"]
        viol += sum(r["date"] >= start for r in tr)
        ev = [r for r in fr if r["date"][:7] == mo and r["rtype"] == "pure_O"]
        if not ev or len(tr) < 30: continue
        mu, sd = P.standardize_stats(tr, feats, "O")
        def tx(r):
            rr = dict(r)
            rr["rows"] = [dict(x, f={k: (x["f"][k] - mu[i]) / sd[i] for i, k in enumerate(feats)}) for x in r["rows"] if x["band"] == "O"]
            return rr
        dd = {r["rid"]: r["date"] for r in tr}; ww = {r["rid"]: wfun(r) for r in tr}
        rwf = lambda rid: (1.0 if isW(dd[rid]) == s else 0.5) * ww[rid]
        X, M, O, W = OE.pack_w([tx(r) for r in tr], feats, lambda r, n: False, rwf)
        beta = minimize(OE.pl_negll_w, np.zeros(X.shape[2]), args=(X, M, O, P.LAMBDA, W), jac=True, method="L-BFGS-B", options=dict(maxiter=500)).x
        for r in ev:
            Z = (np.array([[x["f"][k] for k in feats] for x in r["rows"]]) - mu) / sd
            out[r["rid"]] = {int(x["no"]): float(u) for x, u in zip(r["rows"], Z @ beta)}
    return out, viol

SCR = False
def job(name):
    t = time.time(); fr, feats, pay = load(SCR)
    out, viol = walk(fr, feats, race_weight_fn(name, fr, pay))
    json.dump(out, open(f"{MY}/oscores_{name}{'_scr' if SCR else ''}.json", "w"))
    return name, viol, len(out), round(time.time() - t, 1)

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--scramble": SCR = True; args = args[1:]
    names = args[0].split(",")
    with Pool(min(6, len(names))) as p:
        for res in p.imap_unordered(job, names): print(time.strftime("%H:%M:%S"), *res, flush=True)
