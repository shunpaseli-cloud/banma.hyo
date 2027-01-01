#!/usr/bin/env python3
"""Evaluate skip/filter (C-family transplant + layer/confidence/moisture filters) on bases A and B.
Selection uses ONLY 2023-01-02..2024-12-31."""
import json, itertools, sys
from collections import defaultdict
import numpy as np, pandas as pd

W = "/home/workdir/banma-hyo/validations/roi_filter_selpick_20261220"
STAKE = 600; SEED = 20261206; NB = 1000
PER = {"sel": ("2023-01-02", "2024-12-31"), "con": ("2025-01-01", "2026-11-07"),
       "rec": ("2026-11-08", "2026-12-14"), "rec2": ("2026-11-21", "2026-12-14")}
BANDS = {"ge50": (0.50, 1.01), "25to50": (0.25, 0.50), "10to25": (0.10, 0.25)}
df = pd.read_csv(f"{W}/outputs/races_bases.csv")
df["date"] = df["date"].astype(str)

def scramble(df, seed=777):
    """Permute (hit,pay) outcomes among races dated >= 2025-01-01 (within layer to keep layer structure)."""
    rng = np.random.default_rng(seed); d = df.copy()
    fut = d.date >= "2025-01-01"
    for L in d.layer.unique():
        idx = d.index[fut & (d.layer == L)].to_numpy()
        perm = rng.permutation(idx)
        for c in ("hit_A", "pay_A", "hit_B", "pay_B"):
            d.loc[idx, c] = df.loc[perm, c].to_numpy()
    return d

def fb(f): return "<=8" if f <= 8 else ("9" if f == 9 else "10")
def lagband(x):
    if not np.isfinite(x): return "unk"
    return "dry" if x < 1.3 else "normal" if x < 1.8 else "slwet" if x < 2.5 else "wet"

def walkforward_C(d, base, cellfn, thr, minn):
    hit = d[f"hit_{base}"].to_numpy(); pay = d[f"pay_{base}"].to_numpy()
    cells = [cellfn(r) for r in d.itertuples()]
    P = defaultdict(float); N = defaultdict(int); bet = np.ones(len(d), dtype=bool)
    dates = d.date.to_numpy(); i = 0; n = len(d)
    order = np.argsort(dates, kind="stable")
    assert (order == np.arange(n)).all(), "not sorted"
    while i < n:
        j = i
        while j < n and dates[j] == dates[i]: j += 1
        for k in range(i, j):
            c = cells[k]; bet[k] = (N[c] < minn) or (P[c] / (N[c] * STAKE) >= thr)
        for k in range(i, j):
            c = cells[k]; N[c] += 1; P[c] += pay[k]
        i = j
    return bet

def build_candidates(d, base):
    """Return dict name -> (family, bet array). Thresholds computed from selection period only."""
    selm = (d.date <= "2024-12-31").to_numpy()
    lay = d.layer.to_numpy(); fld = d.field.to_numpy(); lag = d.lag.to_numpy(float); yh = d.yhat.to_numpy(float)
    C = {}
    def add(name, fam, bet): C[name] = (fam, np.asarray(bet, dtype=bool))
    add("BASE_all", "base", np.ones(len(d), bool))
    # C transplant
    wet = lag >= 1.8
    lb = np.array([lagband(x) for x in lag]); fbk = np.array([fb(f) for f in fld])
    tr = {"C_layer80": (lambda k: lay[k], 0.8, 150), "C_cell80": (lambda k: (lay[k], fbk[k]), 0.8, 100),
          "C_cell100": (lambda k: (lay[k], fbk[k]), 1.0, 100), "C_cellm80": (lambda k: (lay[k], fbk[k], bool(wet[k])), 0.8, 100)}
    for nm, (cf, t, m) in tr.items():
        add(nm, "C_transplant", walkforward_C(d, base, lambda r, cf=cf: cf(r.Index), t, m))
    grids = {"layer": lambda k: lay[k], "cell": lambda k: (lay[k], fbk[k]),
             "cellm": lambda k: (lay[k], fbk[k], bool(wet[k])), "laymoist": lambda k: (lay[k], lb[k])}
    for g, cf in grids.items():
        for t in (0.7, 0.8, 0.9, 1.0, 1.1):
            for m in (50, 100, 150):
                nm = f"C_{g}_t{int(t*100)}_m{m}"
                if nm in C: continue
                add(nm, "C_grid", walkforward_C(d, base, lambda r, cf=cf: cf(r.Index), t, m))
    # layer
    for nm, b in {"L_only_Y": lay == "Y", "L_only_O": lay == "O_normal", "L_only_G": lay == "O_graded",
                  "L_skip_G": lay != "O_graded", "L_skip_O": lay != "O_normal", "L_skip_Y": lay != "Y"}.items():
        add(nm, "layer", b)
    fcond = {"f_le8": fld <= 8, "f_9": fld == 9, "f_10": fld == 10, "f_le9": fld <= 9}
    for ln, lb_ in {"only_Y": lay == "Y", "only_O": lay == "O_normal", "skip_G": lay != "O_graded", "all": np.ones(len(d), bool)}.items():
        for fn, fc in fcond.items():
            add(f"LF_{ln}_{fn}", "layer_field", lb_ & fc)
    # moisture (LAG)
    mcond = {"dry": lag < 1.3, "normal": (lag >= 1.3) & (lag < 1.8), "slwet": (lag >= 1.8) & (lag < 2.5), "wet": lag >= 2.5,
             "ge1.8": lag >= 1.8, "lt1.8": lag < 1.8, "lt2.5": lag < 2.5, "ge1.3": lag >= 1.3, "normal_or_slwet": (lag >= 1.3) & (lag < 2.5)}
    ycond = {"lt1.8": yh < 1.8, "ge1.8": yh >= 1.8, "ge2.5": yh >= 2.5, "lt2.5": yh < 2.5, "1.8to2.5": (yh >= 1.8) & (yh < 2.5)}
    ycond = {k: np.where(np.isfinite(yh), v, True) for k, v in ycond.items()}
    for scope, sc in {"all": np.ones(len(d), bool), "Y": lay == "Y", "O": lay == "O_normal"}.items():
        for k, v in mcond.items():
            add(f"M_lag_{k}_in_{scope}" if scope != "all" else f"M_lag_{k}", "moisture_lag", np.where(sc, v, True) if scope != "all" else v)
        for k, v in ycond.items():
            add(f"M_yhat_{k}_in_{scope}" if scope != "all" else f"M_yhat_{k}", "moisture_yhat", np.where(sc, v, True) if scope != "all" else v)
    # confidence
    feats = {"pbox": True, "gap14": True, "gap34": True, "top3mass": True, "entropy": False}
    thr_store = {}
    for f, hib in feats.items():
        v = d[f"{f}_{base}"].to_numpy(float)
        for scope in ("all", "Y", "O"):
            for q in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
                bet = np.ones(len(d), bool)
                for L, Ls in (("Y", "Y"), ("O_normal", "O")):
                    if scope != "all" and scope != Ls: continue
                    mL = lay == L
                    ref = v[mL & selm]; ref = ref[np.isfinite(ref)]
                    thr = float(np.quantile(ref, q if hib else 1 - q))  # q = fraction filtered out (approx)
                    thr_store[f"{f}_{scope}_{q}_{L}"] = thr
                    ok = (v >= thr) if hib else (v <= thr)
                    bet[mL] = ok[mL]
                add(f"K_{f}_q{int(q*100)}_{scope}", "confidence", bet)
                if scope == "all":
                    add(f"K_{f}_q{int(q*100)}_onlyY", "confidence_layer", bet & (lay == "Y"))
                    add(f"K_{f}_q{int(q*100)}_skipO", "confidence_layer", bet & (lay != "O_normal"))
    return C, thr_store

def period_mask(d, p):
    lo, hi = PER[p]; return ((d.date >= lo) & (d.date <= hi)).to_numpy()

def stats(d, base, bet, p, layer=None):
    m = period_mask(d, p)
    if layer: m = m & (d.layer == layer).to_numpy()
    n_all = int(m.sum()); b = bet[m]; nb = int(b.sum())
    hit = d[f"hit_{base}"].to_numpy()[m]; pay = d[f"pay_{base}"].to_numpy()[m]
    h = int((hit * b).sum()); P = float((pay * b).sum())
    pays = sorted([x for x, bb in zip(pay, b) if bb and x > 0], reverse=True)
    roi = P / (nb * STAKE) * 100 if nb else 0.0
    return dict(races=n_all, bets=nb, purchase_rate=round(nb / n_all, 4) if n_all else 0, hits=h,
                hit_rate_per_bet=round(h / nb * 100, 3) if nb else 0, hit_rate_per_race=round(h / n_all * 100, 3) if n_all else 0,
                roi=round(roi, 3), composite=round(h + 0.5 * roi, 3), pay=P,
                roi_ex_top1=round((P - sum(pays[:1])) / (nb * STAKE) * 100, 3) if nb else 0,
                roi_ex_top3=round((P - sum(pays[:3])) / (nb * STAKE) * 100, 3) if nb else 0,
                max_pay=pays[0] if pays else 0)

def boot(d, base, bet_base, bet_alt, p, nb_=NB, seed=SEED):
    m = period_mask(d, p); dd = d.date.to_numpy()[m]
    days = sorted(set(dd)); di = {x: k for k, x in enumerate(days)}
    G = np.zeros((len(days), 8))
    hit = d[f"hit_{base}"].to_numpy()[m]; pay = d[f"pay_{base}"].to_numpy()[m]
    bb = bet_base[m]; ba = bet_alt[m]
    for i in range(len(dd)):
        G[di[dd[i]]] += (1, bb[i], ba[i], hit[i] * bb[i], hit[i] * ba[i], pay[i] * bb[i], pay[i] * ba[i], 0)
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(G), (nb_, len(G))); S = G[idx].sum(1)
    roi_b = S[:, 5] / np.maximum(S[:, 1], 1) / STAKE * 100; roi_a = S[:, 6] / np.maximum(S[:, 2], 1) / STAKE * 100
    dr = roi_a - roi_b
    dh_race = (S[:, 4] - S[:, 3]) / S[:, 0] * 100
    dh_bet = (S[:, 4] / np.maximum(S[:, 2], 1) - S[:, 3] / np.maximum(S[:, 1], 1)) * 100
    T = G.sum(0)
    ci = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
    return dict(days=len(days), d_roi_pt=round(float(T[6] / max(T[2], 1) / STAKE * 100 - T[5] / max(T[1], 1) / STAKE * 100), 3), roi_diff_ci95=ci(dr),
                d_hit_per_race_pt=round(float((T[4] - T[3]) / T[0] * 100), 3), hit_per_race_diff_ci95=ci(dh_race),
                d_hit_per_bet_pt=round(float((T[4] / max(T[2], 1) - T[3] / max(T[1], 1)) * 100), 3), hit_per_bet_diff_ci95=ci(dh_bet),
                p_roi_diff_le0=round(float((dr <= 0).mean()), 4))

def run(d, scramble_mode=False):
    out = {}; bets_all = {}
    for base in ("A", "B"):
        C, thr = build_candidates(d, base)
        bets_all[base] = {k: v[1] for k, v in C.items()}
        res = {}
        for nm, (fam, bet) in C.items():
            res[nm] = dict(family=fam, **{p: stats(d, base, bet, p) for p in PER})
        # selection
        winners = {}
        for bn, (lo, hi) in BANDS.items():
            elig = [nm for nm, r in res.items() if lo <= r["sel"]["purchase_rate"] < hi and r["sel"]["bets"] >= 30]
            if not elig: winners[bn] = None; continue
            by_roi = sorted(elig, key=lambda nm: (-res[nm]["sel"]["roi"], -res[nm]["sel"]["bets"], nm))
            by_comp = sorted(elig, key=lambda nm: (-res[nm]["sel"]["composite"], -res[nm]["sel"]["bets"], nm))
            winners[bn] = dict(by_roi=by_roi[0], by_composite=by_comp[0], n_eligible=len(elig), top5_by_roi=by_roi[:5])
        out[base] = dict(results=res, winners=winners, thresholds=thr)
    return out, bets_all

if __name__ == "__main__":
    d = df.sort_values(["date", "race_no"]).reset_index(drop=True)
    out, bets = run(d)
    # leak check: scramble future outcomes
    ds = scramble(d)
    out_s, bets_s = run(ds)
    past = (d.date < "2025-01-01").to_numpy()
    leak = {}
    for base in ("A", "B"):
        diff = {nm: int((bets[base][nm][past] != bets_s[base][nm][past]).sum()) for nm in bets[base]}
        selstats_same = all(out[base]["results"][nm]["sel"] == out_s[base]["results"][nm]["sel"] for nm in out[base]["results"])
        thr_same = out[base]["thresholds"] == out_s[base]["thresholds"]
        leak[base] = dict(n_candidates=len(diff), candidates_with_changed_past_bets=sum(v > 0 for v in diff.values()),
                          changed_past_bet_total=int(sum(diff.values())), selection_period_stats_identical=selstats_same,
                          confidence_thresholds_identical=thr_same, winners_identical=out[base]["winners"] == out_s[base]["winners"],
                          future_bets_changed=int(sum(int((bets[base][nm][~past] != bets_s[base][nm][~past]).sum()) for nm in bets[base])))
    leak["note"] = "future_bets_changed>0 shows the scramble actually perturbed walk-forward C decisions after 2025 (test is non-trivial)."
    json.dump(leak, open(f"{W}/outputs/leak_check.json", "w"), indent=1)
    print(json.dumps(leak, indent=1))
    # save bets
    bt = pd.DataFrame({"rid": d.rid, "date": d.date, "layer": d.layer})
    for base in ("A", "B"):
        for nm, b in bets[base].items(): bt[f"{base}|{nm}"] = b.astype(int)
    bt.to_csv(f"{W}/outputs/bets_all_candidates.csv", index=False)
    json.dump(out, open(f"{W}/outputs/candidates_all.json", "w"), indent=1, ensure_ascii=False)
    for base in ("A", "B"):
        print("=== base", base, "n_cand", len(out[base]["results"]))
        for bn, w in out[base]["winners"].items():
            print(bn, w)
