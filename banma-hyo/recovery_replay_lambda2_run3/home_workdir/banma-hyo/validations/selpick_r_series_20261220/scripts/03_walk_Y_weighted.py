#!/usr/bin/env python3
"""Daily walk-forward ridge (N/R/H) for Y with R-series training weights/targets.
Weights use only the training row's OWN race trifecta payout (race date < prediction day).
Usage: python3 03_walk_Y_weighted.py [--scramble] name1,name2,..."""
import sys, os, json, time
from collections import defaultdict
from multiprocessing import Pool
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/workspace/banma_heavy_track/explore_loop_20261201/scripts")
import numpy as np, pandas as pd
import engine_base as B

MY = "/home/workdir/banma-hyo/validations/selpick_r_series_20261220/outputs"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
Y_SUBS = ("pure_2", "pure_3", "mixed_3_4plus")
SCR_FROM = "2025-01-01"

def race_payouts():
    d = pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv")
    return d.groupby("rid")["yen_per_100"].max().astype(float).to_dict()

def load(scramble=False):
    F = dict(np.load(f"{MY}/y_features_20261214.npz", allow_pickle=True))
    pay = race_payouts()
    if scramble:
        rng = np.random.default_rng(20261206)
        idx = defaultdict(list)
        for i, r in enumerate(F["rid"]):
            idx[r].append(i)
        fin = F["fin"].copy(); y = F["y"].copy()
        late = sorted(r for r in idx if F["date"][idx[r][0]] >= SCR_FROM)
        for r in late:
            ix = np.array(idx[r]); p = rng.permutation(len(ix))
            fin[ix] = fin[ix][p]; y[ix] = y[ix][p]
        F["fin"], F["y"] = fin, y
        vals = np.array([pay.get(r, np.nan) for r in late]); vals = vals[rng.permutation(len(vals))]
        for r, v in zip(late, vals): pay[r] = v
    return F, pay

def base_rank(F):
    """Current-base (<=3yo PROD S2-on) walk-forward pre-race rank, ordered like y_box (members first, umaban tiebreak)."""
    Y = np.load("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/y_data_and_raw_20261214.npz", allow_pickle=True)
    assert (Y["rid"] == F["rid"]).all() and (Y["u"] == F["u"]).all()
    raw = Y["N"].copy()
    rc = (Y["LAG"] >= 1.8) & np.isfinite(Y["R"]); raw[rc] = Y["R"][rc]
    hc = (Y["S2_eff"] >= 3.0) & np.isfinite(Y["H"]); raw[hc] = Y["H"][hc]
    S = np.maximum(raw, 0.001) - np.where(F["mem"] == 1, 0.0, 0.05 * np.minimum(F["hs"], 3.0))
    S = np.where(np.isnan(S), 0.0, S)
    rank = np.zeros(len(S), int)
    idx = defaultdict(list)
    for i, r in enumerate(F["rid"]): idx[r].append(i)
    for r, ix in idx.items():
        ix = np.array(ix)
        if not np.isfinite(raw[ix]).any(): continue
        o = np.lexsort((F["u"][ix], -S[ix]))
        mem = F["mem"][ix]
        if np.any(mem == 1):
            o = np.array([k for k in o if mem[k] == 1] + [k for k in o if mem[k] != 1], int)
        for pos, k in enumerate(o): rank[ix[k]] = pos + 1
    return rank

def weights(name, F, pay):
    T = np.array([pay.get(r, np.nan) for r in F["rid"]], float); has = np.isfinite(T)
    def logpay():
        w = np.ones(len(T)); w[has] = np.maximum(0.25, np.log(T[has] / 100) / np.log(100)); return w
    rw = np.ones(len(T)); yt = None
    if name == "base": pass
    elif name.startswith("R_Y_logpay_a"):
        a = float(name.split("_a")[-1]); rw = 1 + a * (logpay() - 1)
    elif name == "R_Y_sqrtpay":
        rw[has] = np.clip(np.sqrt(T[has] / 10000), 0.25, 4)
    elif name == "R_Y_linpay":
        rw[has] = np.clip(T[has] / 10000, 0.1, 10)
    elif name.startswith("R_Y_upset2"):
        mult = float(name.split("_m")[-1]) if "_m" in name else 2.0
        rank = base_rank(F); top3 = np.nan_to_num(F["fin"], nan=99) <= 3
        rw[(rank >= 4) & top3] = mult
    elif name == "R_Y_paytarget":
        yt = (np.nan_to_num(F["fin"], nan=99) <= 3).astype(float); yt[has] *= logpay()[has]
    else: raise ValueError(name)
    return rw, yt

def walk(F, rw_rows, ytarget):
    X29, Xex = F["X29"], F["Xex"]; date = F["date"]; y_arr = F["y"] if ytarget is None else np.where(np.isfinite(F["y"]), ytarget, np.nan)
    days = sorted(set(date.tolist())); di = {d: i for i, d in enumerate(days)}
    DN = np.array([di[d] for d in date]); X = np.hstack([X29, Xex])
    thr, lam, heavy, rl = 1.8, 0.92, 3.0, 1.0
    ok = np.isfinite(y_arr); tr = np.isin(F["subtype"], list(Y_SUBS)) & ok; pred = F["layer"] == "Y"
    OWNTR = F["OWNTR"]; Xi = np.hstack([X, X * (OWNTR >= heavy)[:, None]])
    n = len(date); R = {k: np.full(n, np.nan) for k in "NRH"}; viol = 0
    with np.errstate(all="ignore"):
        for i in range(len(days)):
            cur = (DN == i) & pred
            if not np.any(cur): continue
            past = tr & (DN < i); viol = max(viol, int((DN[past] >= i).sum()))
            if len(np.unique(DN[past])) < B.WARM: continue
            w = lam ** (i - 1 - DN).astype(float) * rw_rows
            mn = B.fit_ridge(X[past], y_arr[past], w[past], lam=rl)
            if mn is None: continue
            R["N"][cur] = B.apply(mn, X[cur])
            pr = past & (OWNTR >= thr)
            if len(np.unique(DN[pr])) >= B.WARM:
                mr = B.fit_ridge(X[pr], y_arr[pr], w[pr], lam=rl)
                if mr is not None: R["R"][cur] = B.apply(mr, X[cur])
            if len(np.unique(DN[past & (OWNTR >= heavy)])) >= B.WARM:
                mh = B.fit_ridge(Xi[past], y_arr[past], w[past], lam=rl)
                if mh is not None: R["H"][cur] = B.apply(mh, np.hstack([X[cur], X[cur]]))
    return R, viol

SCR = False
def job(name):
    t = time.time(); F, pay = load(SCR); rw, yt = weights(name, F, pay)
    R, viol = walk(F, rw, yt)
    tag = "_scr" if SCR else ""
    np.savez_compressed(f"{MY}/yraw_{name}{tag}.npz", N=R["N"], R=R["R"], H=R["H"], rid=F["rid"], u=F["u"])
    return name, viol, round(time.time() - t, 1), dict(mean=float(rw.mean()), min=float(rw.min()), max=float(rw.max()))

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--scramble": SCR = True; args = args[1:]
    names = args[0].split(",")
    with Pool(min(8, len(names))) as p:
        for res in p.imap_unordered(job, names):
            print(time.strftime("%H:%M:%S"), *res, flush=True)
