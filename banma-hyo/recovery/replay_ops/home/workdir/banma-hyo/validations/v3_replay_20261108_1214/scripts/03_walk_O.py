#!/usr/bin/env python3
"""Step 3: Build card 17 features + R5_elo through 2026-12-14 and run monthly walk-forward PL for O_normal (PROD and O_H50)."""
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

OUT = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs"
FEATS_ELO = list(P.F1) + F.colnames("R5_elo")

def isW(d): return d[5:7] in ("12", "01", "02")

def walk(fr, variant, feats=FEATS_ELO):
    out = {}
    info = dict(variant=variant, fallback_months=[], viol=0, ntrain={})
    for mo in P.months("2023-01", "2026-12"):
        start = mo + "-01"
        s = isW(start)
        tr = [r for r in fr if r["date"] < start and r["rtype"] == "pure_O"]
        info["viol"] += sum(r["date"] >= start for r in tr)
        ev = [r for r in fr if r["date"][:7] == mo and r["rtype"] == "pure_O"]
        if not ev: continue
        if len(tr) < 30:
            info["fallback_months"].append(mo)
            continue
        info["ntrain"][mo] = len(tr)
        mu, sd = P.standardize_stats(tr, feats, "O")
        def tx(r):
            rr = dict(r)
            rr["rows"] = [dict(x, f={k: (x["f"][k] - mu[i]) / sd[i] for i, k in enumerate(feats)}) for x in r["rows"] if x["band"] == "O"]
            return rr
        wf = {"O_H50": 0.5}.get(variant)
        dd = {r["rid"]: r["date"] for r in tr}
        rwf = (lambda rid: 1.0) if wf is None else (lambda rid: 1.0 if isW(dd[rid]) == s else wf)
        X, M, O, W = OE.pack_w([tx(r) for r in tr], feats, lambda r, n: False, rwf)
        if np.all(W == 1.0):
            beta = P.fit(X, M, O)
        else:
            beta = minimize(OE.pl_negll_w, np.zeros(X.shape[2]), args=(X, M, O, P.LAMBDA, W), jac=True, method="L-BFGS-B", options=dict(maxiter=500)).x
        for r in ev:
            Z = (np.array([[x["f"][k] for k in feats] for x in r["rows"]]) - mu) / sd
            out[r["rid"]] = {int(x["no"]): float(u) for x, u in zip(r["rows"], Z @ beta)}
    return out, info

def main():
    t0 = time.time()
    uni = json.load(open(f"{OUT}/races_unified_20261214.json"))
    print(f"Loaded races_unified_20261214: {len(uni)} races", flush=True)

    # 1. Build 17 card features
    fr = P.build_features(uni)
    print(f"Built card features: {len(fr)} races ({time.time()-t0:.1f}s)", flush=True)

    # 2. Build fl_features (including R5_elo)
    _, rel = F.build(uni)
    elo_cols = F.colnames("R5_elo")
    all_cols = [c for cand in F.CANDS for c in F.colnames(cand)]
    elo_idx = [all_cols.index(c) for c in elo_cols]
    for r in fr:
        for x in r["rows"]:
            v = rel[(r["rid"], int(x["no"]))]["R5_elo"]
            for k, val in zip(elo_cols, v):
                x["f"][k] = float(val)
    print(f"Attached R5_elo ({time.time()-t0:.1f}s)", flush=True)

    # 3. Verify <= 2026-11-07 exact match against existing fl_card_real.json & seasonal o_base.npz
    G_old = json.load(open("/workspace/banma_fieldlevel/outputs/fl_card_real.json"))
    max_elo_diff = 0.0
    n_chk = 0
    for r in fr:
        if r["date"] > "2026-11-07": continue
        for x in r["rows"]:
            key = f"{r['rid']}|{x['no']}"
            if key in G_old:
                for k, idx in zip(elo_cols, elo_idx):
                    d = abs(x["f"][k] - G_old[key][idx])
                    if d > max_elo_diff: max_elo_diff = d
                n_chk += 1
    print(f"R5_elo check <=2026-11-07: n={n_chk}, max_abs_diff={max_elo_diff:.3e}", flush=True)

    # 4. Run PROD and O_H50 walk-forward PL
    res = {}
    infos = {}
    for v in ("PROD", "O_H50"):
        scores, info = walk(fr, v)
        res[v] = scores
        infos[v] = info
        print(f"{v}: scored {len(scores)} pure_O races, viol={info['viol']}, last_mo={max(info['ntrain'])} (n_tr={info['ntrain'][max(info['ntrain'])]}), elapsed={time.time()-t0:.1f}s", flush=True)

    # 5. Compare against /workspace/banma_seasonal_v3_20261214/outputs/o_base.npz on <= 2026-11-07
    from eval import Kit
    K = Kit()
    oz = np.load("/workspace/banma_seasonal_v3_20261214/outputs/o_base.npz")
    for v in ("PROD", "O_H50"):
        old_arr = oz[v]
        diffs = []
        for i, rid in enumerate(K.races.rid.values):
            if K.layer[i] != "O_normal": continue
            s_, e_ = K.start[i], K.end[i]
            if rid not in res[v]: continue
            sc_new = np.array([res[v][rid][int(u)] for u in K.u[s_:e_]])
            diffs.append(float(np.max(np.abs(sc_new - old_arr[s_:e_]))))
        infos[v]["max_diff_vs_seasonal_v3_le1107"] = max(diffs) if diffs else None
        infos[v]["n_races_checked_le1107"] = len(diffs)
        print(f"Compare {v} vs seasonal_v3 (<=11/07): n={len(diffs)}, max_abs_diff={max(diffs):.3e}", flush=True)

    json.dump(res, open(f"{OUT}/o_scores_20261214.json", "w"))
    json.dump(infos, open(f"{OUT}/o_walk_info_20261214.json", "w"), indent=1)
    print(f"Done in {time.time()-t0:.1f}s")

if __name__ == "__main__":
    main()
