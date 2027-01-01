#!/usr/bin/env python3
"""EV race-filter transplant onto SEL_PICK (A) and S2-off (B). Read-only inputs."""
import json, pickle, itertools, sys
from collections import defaultdict
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

W = "/home/workdir/banma-hyo/validations/ev_filter_selpick_20261220"
RB = "/home/workdir/banma-hyo/validations/roi_filter_selpick_20261220/outputs/races_bases.csv"
BP = "/home/workdir/banma-hyo/validations/o_normal_ev_box_20261220/outputs/base.pkl"
HRP = "/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/horse_rows_20261214.json"
STAKE = 600; SEED = 20261206; NB = 1000
PER = {"sel": ("2023-01-02", "2024-12-31"), "con": ("2025-01-01", "2026-11-07"),
       "rec": ("2026-11-08", "2026-12-14"), "rec2": ("2026-11-21", "2026-12-14")}
KEEP = [0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1]
_C = {n: np.array(list(itertools.combinations(range(n), 3))) for n in range(3, 17)}
_PERM = list(itertools.permutations(range(3)))
def pl_probs(u):
    p = np.exp(u - u.max()); p /= p.sum()
    C = _C[len(u)]; t = np.zeros(len(C))
    for a, b, c in _PERM:
        pa, pb, pc = p[C[:, a]], p[C[:, b]], p[C[:, c]]
        t += pa * pb / np.maximum(1 - pa, 1e-12) * pc / np.maximum(1 - pa - pb, 1e-12)
    return C, t, p

BASEPK = {r["rid"]: r for r in pickle.load(open(BP, "rb"))["races"]}
HR = json.load(open(HRP)); FE = HR["features"]; fi = {f: i for i, f in enumerate(FE)}
HROW = {(x["rid"], int(x["u"])): x["x"] for x in HR["rows"]}

def load():
    d = pd.read_csv(RB); d["date"] = d["date"].astype(str)
    return d.sort_values(["date", "race_no"]).reset_index(drop=True)

def scramble(d, seed=777):
    """Permute outcome bundles (hit, pay, payout sets) among races dated >= 2025-01-01 within layer."""
    rng = np.random.default_rng(seed); d = d.copy()
    src = list(d.rid)
    fut = (d.date >= "2025-01-01").to_numpy()
    for L in d.layer.unique():
        idx = np.where(fut & (d.layer == L).to_numpy())[0]
        perm = rng.permutation(idx)
        for k, j in zip(idx, perm): src[k] = d.rid[j]
    d["out_src"] = src
    # recompute hit/pay of each base box against the (possibly permuted) payout sets
    for t in "AB":
        hits, pays = [], []
        for box, s in zip(d["box_" + t], src):
            b = frozenset(int(x) for x in box.split("-"))
            p = int(BASEPK[s]["pays"].get(tuple(sorted(b)), 0))
            pays.append(p); hits.append(int(p > 0))
        d["hit_" + t] = hits; d["pay_" + t] = pays
    return d

def win_sets(rid_src):
    return BASEPK[rid_src]["pays"]

# ---------------- features ----------------
def race_features(d, base):
    rows = []
    for r in d.itertuples():
        rid = r.rid; L = r.layer
        order = [int(x) for x in getattr(r, "order_" + base).split("-")]
        box = [int(x) for x in getattr(r, "box_" + base).split("-")]
        f = dict(rid=rid)
        n = int(r.n_horses)
        f["n_horses"] = n; f["race_no"] = int(r.race_no); f["month"] = int(r.date[5:7])
        f["lag"] = float(r.lag) if np.isfinite(r.lag) else np.nan
        f["yhat"] = float(r.yhat) if np.isfinite(r.yhat) else np.nan
        f["is_Y"] = float(L == "Y"); f["is_O"] = float(L == "O_normal"); f["is_G"] = float(L == "O_graded")
        x = BASEPK[rid]
        if L != "O_graded" and "score_sel" in x:
            if base == "A" or L == "O_normal":
                sc_by_u = dict(zip(x["order_sel"], x["score_sel"]))
            else:
                sc_by_u = dict(zip(x["order_prod"], x["score_prod"]))
            u_sorted = order  # already sorted by score desc
            s = np.array([sc_by_u[u] for u in u_sorted], float)
            C, t, p = pl_probs(s if L == "O_normal" else s)  # scale cancels for ranking features only partly; pbox stored anyway
            pr = {tuple(sorted(c)): tt for c, tt in zip(C, t)}
            ps = np.sort(p)[::-1]
            ranks = sorted(u_sorted.index(b) for b in box)
            f["pbox"] = pr[tuple(sorted(ranks))]
            f["gap14"] = float(ps[0] - ps[3]) if n > 3 else float(ps[0])
            f["gap34"] = float(ps[2] - ps[3]) if n > 3 else float(ps[2])
            f["entropy"] = float(-(ps * np.log(np.maximum(ps, 1e-12))).sum() / np.log(n))
            f["top3mass"] = float(ps[:3].sum())
            f["sgap12"] = float(s[0] - s[1]) if n > 1 else 0.0
            f["sgap13"] = float(s[0] - s[2]) if n > 2 else 0.0
            f["p4"] = float(ps[3]) if n > 3 else 0.0
            f["p5"] = float(ps[4]) if n > 4 else 0.0
            f["box_maxrank"] = ranks[2] + 1; f["box_sumrank"] = sum(k + 1 for k in ranks)
        else:
            for k in ("pbox", "gap14", "gap34", "entropy", "top3mass", "sgap12", "sgap13", "p4", "p5"): f[k] = np.nan
            f["box_maxrank"] = np.nan; f["box_sumrank"] = np.nan
        for feat in ("sled_weight", "body_weight", "age"):
            v = []
            for b in box:
                h = HROW.get((rid, b))
                v.append(np.nan if h is None or h[fi[feat]] is None else float(h[fi[feat]]))
            v = np.array(v)
            f[f"box_{feat}_mean"] = np.nanmean(v) if np.isfinite(v).any() else np.nan
            f[f"box_{feat}_std"] = np.nanstd(v) if np.isfinite(v).sum() > 1 else np.nan
        rows.append(f)
    F = pd.DataFrame(rows)
    return F

FEATCOLS = None
def design(F, train_mask):
    global FEATCOLS
    cols = [c for c in F.columns if c != "rid"]
    X = F[cols].astype(float).copy()
    for c in cols:
        med = np.nanmedian(X.loc[train_mask, c]) if train_mask.any() else np.nanmedian(X[c])
        if not np.isfinite(med): med = 0.0
        X[c] = X[c].fillna(med)
    return X.to_numpy()

def monthly_models(d, F, base):
    hit = d["hit_" + base].to_numpy(); pay = d["pay_" + base].to_numpy()
    months = sorted(set(d.date.str[:7]))
    out = {k: np.full(len(d), np.nan) for k in ("P_logit", "P_hgb", "E_ridge", "E_hgb")}
    info = {}
    for mo in months:
        tr = (d.date < mo + "-01").to_numpy(); ev = (d.date.str[:7] == mo).to_numpy()
        ntr = int(tr.sum()); info[mo] = ntr
        X = design(F, tr)
        # P
        if ntr >= 300 and hit[tr].sum() >= 5:
            mu = X[tr].mean(0); sd = X[tr].std(0); sd[sd == 0] = 1
            lg = LogisticRegression(C=1.0, max_iter=2000).fit((X[tr] - mu) / sd, hit[tr])
            out["P_logit"][ev] = lg.predict_proba((X[ev] - mu) / sd)[:, 1]
            hg = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, random_state=SEED).fit(X[tr], hit[tr])
            out["P_hgb"][ev] = hg.predict_proba(X[ev])[:, 1]
        else:
            pb = F["pbox"].to_numpy()
            fb = np.where(np.isfinite(pb), pb, hit[tr].mean() if ntr else 0.06)
            out["P_logit"][ev] = fb[ev]; out["P_hgb"][ev] = fb[ev]
        # E[pay | hit]
        th = tr & (hit == 1)
        if th.sum() >= 30:
            y = np.log(pay[th].astype(float))
            mu = X[tr].mean(0); sd = X[tr].std(0); sd[sd == 0] = 1
            rg = Ridge(alpha=10.0).fit((X[th] - mu) / sd, y)
            # smearing correction
            sm = float(np.mean(np.exp(y - rg.predict((X[th] - mu) / sd))))
            out["E_ridge"][ev] = np.exp(rg.predict((X[ev] - mu) / sd)) * sm
            hr = HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=200, random_state=SEED).fit(X[th], y)
            sm2 = float(np.mean(np.exp(y - hr.predict(X[th]))))
            out["E_hgb"][ev] = np.exp(hr.predict(X[ev])) * sm2
        else:
            m = float(np.median(pay[th])) if th.sum() else 5000.0
            out["E_ridge"][ev] = m; out["E_hgb"][ev] = m
    S = {}
    S["P_logit"] = out["P_logit"]; S["P_hgb"] = out["P_hgb"]
    S["E_ridge"] = out["E_ridge"]; S["E_hgb"] = out["E_hgb"]
    S["P_mix"] = 0.5 * (out["P_logit"] + out["P_hgb"]); S["E_mix"] = 0.5 * (out["E_ridge"] + out["E_hgb"])
    for m in ("logit", "hgb", "mix"):
        S["EV_" + m] = S["P_" + m] * S["E_" + m]
    return S, info

# ---------------- direct transplants ----------------
def fb_(f): return "<=8" if f <= 8 else ("9" if f == 9 else "10")
def walkforward_C(d, pay, cellfn, thr, minn):
    cells = [cellfn(r) for r in d.itertuples()]
    P = defaultdict(float); N = defaultdict(int); bet = np.ones(len(d), dtype=bool)
    dates = d.date.to_numpy(); i = 0; n = len(d)
    while i < n:
        j = i
        while j < n and dates[j] == dates[i]: j += 1
        for k in range(i, j):
            c = cells[k]; bet[k] = (N[c] < minn) or (P[c] / (N[c] * STAKE) >= thr)
        for k in range(i, j):
            c = cells[k]; N[c] += 1; P[c] += pay[k]
        i = j
    return bet

def bev_top4_field(d, base):
    """12/1 B_ev_top4_field on the base ranking. Returns box list, hit, pay (payout vs permuted outcome source)."""
    combos = list(itertools.combinations(range(4), 3))
    S = defaultdict(lambda: defaultdict(float)); N = defaultdict(int)
    orders = [[int(x) for x in o.split("-")] for o in getattr(d, "order_" + base)]
    lays = d.layer.to_numpy(); fld = d.field.to_numpy(); dates = d.date.to_numpy(); src = d.out_src.tolist()
    boxes = [None] * len(d); i = 0; n = len(d)
    while i < n:
        j = i
        while j < n and dates[j] == dates[i]: j += 1
        for k in range(i, j):
            o = orders[k]; c = (lays[k], fb_(fld[k]))
            if lays[k] == "O_graded" or N[c] < 150 or len(o) < 4:
                boxes[k] = frozenset(int(x) for x in getattr(d, "box_" + base)[k].split("-")); continue
            ev = {cb: S[c][cb] / N[c] for cb in combos}
            best = max(combos, key=lambda cb: (ev[cb], -combos.index(cb)))
            if ev[best] <= ev[(0, 1, 2)]: best = (0, 1, 2)
            boxes[k] = frozenset(o[t] for t in best)
        for k in range(i, j):
            o = orders[k]; c = (lays[k], fb_(fld[k])); N[c] += 1
            if lays[k] == "O_graded": continue
            pos = {u: t for t, u in enumerate(o)}
            for combo, yen in win_sets(src[k]).items():
                rk = tuple(sorted(pos.get(u, 99) for u in combo))
                if len(rk) == 3 and max(rk) < 4: S[c][rk] += yen
        i = j
    pay = np.array([int(win_sets(s).get(tuple(sorted(b)), 0)) for b, s in zip(boxes, src)])
    return boxes, (pay > 0).astype(int), pay

# ---------------- candidates ----------------
def build(d, base):
    F = race_features(d, base)
    S, info = monthly_models(d, F, base)
    selm = (d.date <= "2024-12-31").to_numpy(); lay = d.layer.to_numpy()
    C = {}; fam = {}
    def add(nm, fa, bet, pay=None, hit=None):
        C[nm] = dict(bet=np.asarray(bet, bool), pay=pay, hit=hit); fam[nm] = fa
    add("BASE_all", "base", np.ones(len(d), bool))
    scopes = {"all": None, "onlyY": "Y", "skipG": "skipG"}
    score_defs = {}
    for m in ("logit", "hgb", "mix"):
        score_defs["EV_" + m] = S["EV_" + m]; score_defs["P_" + m] = S["P_" + m]; score_defs["E_" + m] = S["E_" + m]
    for sn, v in score_defs.items():
        for kp in KEEP:
            k = int(round(kp * 100))
            thr = float(np.quantile(v[selm], 1 - kp))
            g = v >= thr
            for sc, sv in scopes.items():
                if sc == "all": bet = g
                elif sc == "onlyY": bet = np.where(lay == "Y", g, True)
                else: bet = np.where(lay != "O_graded", g, True)
                add(f"{sn}_gq{k}_{sc}", "quantile_global", bet)
            betL = np.ones(len(d), bool)
            for L in ("Y", "O_normal", "O_graded"):
                mL = lay == L
                thrL = float(np.quantile(v[selm & mL], 1 - kp))
                betL[mL] = v[mL] >= thrL
            for sc, sv in scopes.items():
                if sc == "all": bet = betL
                elif sc == "onlyY": bet = np.where(lay == "Y", betL, True)
                else: bet = np.where(lay != "O_graded", betL, True)
                add(f"{sn}_lq{k}_{sc}", "quantile_layer", bet)
    for m in ("logit", "hgb", "mix"):
        for t in (0.6, 0.8, 1.0, 1.2, 1.5):
            g = S["EV_" + m] >= STAKE * t
            add(f"EV_{m}_abs{t}_all", "absolute", g)
            add(f"EV_{m}_abs{t}_onlyY", "absolute", np.where(lay == "Y", g, True))
    # direct transplants
    lay_ = d.layer.to_numpy(); fld = d.field.to_numpy()
    cellf = lambda r: (lay_[r.Index], fb_(fld[r.Index]))
    add("DIRECT_C_cell100", "direct", walkforward_C(d, d["pay_" + base].to_numpy(), cellf, 1.0, 100))
    bx, hb, pb = bev_top4_field(d, base)
    C["DIRECT_ROISEL_plus_C"] = dict(bet=walkforward_C(d, pb, cellf, 1.0, 100), pay=pb, hit=hb); fam["DIRECT_ROISEL_plus_C"] = "direct"
    C["DIRECT_Bev_top4_field_allR"] = dict(bet=np.ones(len(d), bool), pay=pb, hit=hb); fam["DIRECT_Bev_top4_field_allR"] = "direct_ref"
    return C, fam, S, F, info, bx

def period_mask(d, p):
    lo, hi = PER[p]; return ((d.date >= lo) & (d.date <= hi)).to_numpy()

def stats(d, base, c, p, layer=None):
    m = period_mask(d, p)
    if layer: m = m & (d.layer == layer).to_numpy()
    n_all = int(m.sum()); b = c["bet"][m]; nb = int(b.sum())
    hit = (c["hit"] if c["hit"] is not None else d[f"hit_{base}"].to_numpy())[m]
    pay = (c["pay"] if c["pay"] is not None else d[f"pay_{base}"].to_numpy())[m]
    pays = sorted([x for x, bb in zip(pay, b) if bb and x > 0], reverse=True)
    h = len(pays); P = float(sum(pays))
    roi = P / (nb * STAKE) * 100 if nb else 0.0
    return dict(races=n_all, bets=nb, purchase_rate=round(nb / n_all, 4) if n_all else 0, hits=h,
                hit_rate_per_bet=round(h / nb * 100, 3) if nb else 0.0, roi=round(roi, 3), composite=round(h + 0.5 * roi, 3),
                roi_ex_top1=round((P - sum(pays[:1])) / (nb * STAKE) * 100, 3) if nb else 0.0,
                roi_ex_top3=round((P - sum(pays[:3])) / (nb * STAKE) * 100, 3) if nb else 0.0, max_pay=pays[0] if pays else 0)

def boot(d, base, cb, ca, p, seed=SEED):
    m = period_mask(d, p); dd = d.date.to_numpy()[m]
    days = sorted(set(dd)); di = {x: k for k, x in enumerate(days)}
    G = np.zeros((len(days), 6))
    def hp(c):
        return (c["hit"] if c["hit"] is not None else d[f"hit_{base}"].to_numpy()), (c["pay"] if c["pay"] is not None else d[f"pay_{base}"].to_numpy())
    hb, pb = hp(cb); ha, pa = hp(ca)
    for i, k in enumerate(np.where(m)[0]):
        G[di[dd[i]]] += (cb["bet"][k], ca["bet"][k], hb[k] * cb["bet"][k], ha[k] * ca["bet"][k], pb[k] * cb["bet"][k], pa[k] * ca["bet"][k])
    rng = np.random.default_rng(seed); idx = rng.integers(0, len(G), (NB, len(G))); Sm = G[idx].sum(1)
    dr = Sm[:, 5] / np.maximum(Sm[:, 1], 1) / STAKE * 100 - Sm[:, 4] / np.maximum(Sm[:, 0], 1) / STAKE * 100
    dh = Sm[:, 3] - Sm[:, 2]
    T = G.sum(0)
    ci = lambda v: [round(float(np.percentile(v, 2.5)), 2), round(float(np.percentile(v, 97.5)), 2)]
    return dict(d_hits=int(T[3] - T[2]), hits_diff_ci95=ci(dh),
                d_roi_pt=round(float(T[5] / max(T[1], 1) / STAKE * 100 - T[4] / max(T[0], 1) / STAKE * 100), 3), roi_diff_ci95=ci(dr))

def select(res):
    model = [nm for nm, r in res.items() if r["family"] not in ("base", "direct", "direct_ref")]
    w = {}
    for bn, pr, mh in (("roi_ge20", 0.20, 30), ("roi_ge7", 0.07, 10)):
        el = [nm for nm in model if res[nm]["sel"]["purchase_rate"] >= pr and res[nm]["sel"]["hits"] >= mh]
        w[bn] = sorted(el, key=lambda nm: (-res[nm]["sel"]["roi"], -res[nm]["sel"]["hits"], nm))[0] if el else None
        w[bn + "_top5"] = sorted(el, key=lambda nm: (-res[nm]["sel"]["roi"], -res[nm]["sel"]["hits"], nm))[:5]
    el = [nm for nm in model if res[nm]["sel"]["purchase_rate"] >= 0.07]
    w["composite"] = sorted(el, key=lambda nm: (-res[nm]["sel"]["composite"], -res[nm]["sel"]["hits"], nm))[0]
    w["composite_top5"] = sorted(el, key=lambda nm: (-res[nm]["sel"]["composite"], -res[nm]["sel"]["hits"], nm))[:5]
    conf = [nm for nm in model if res[nm]["con"]["bets"] >= 30]
    w["posthoc_con_roi_max_bets_ge30"] = sorted(conf, key=lambda nm: (-res[nm]["con"]["roi"], nm))[0]
    w["posthoc_con_composite_max"] = sorted(conf, key=lambda nm: (-res[nm]["con"]["composite"], nm))[0]
    return w

def run(d):
    out = {}; store = {}
    for base in ("A", "B"):
        C, fam, S, F, info, bx = build(d, base)
        res = {}
        for nm, c in C.items():
            res[nm] = dict(family=fam[nm], **{p: stats(d, base, c, p) for p in PER})
            res[nm]["con_layers"] = {L: stats(d, base, c, "con", L) for L in ("Y", "O_normal", "O_graded")}
            res[nm]["sel_layers"] = {L: stats(d, base, c, "sel", L) for L in ("Y", "O_normal", "O_graded")}
        w = select(res)
        show = set([v for k, v in w.items() if not k.endswith("top5")] + ["BASE_all", "DIRECT_C_cell100", "DIRECT_ROISEL_plus_C", "DIRECT_Bev_top4_field_allR"])
        for nm in show:
            res[nm]["boot_con_vs_base"] = boot(d, base, C["BASE_all"], C[nm], "con")
            res[nm]["boot_rec_vs_base"] = boot(d, base, C["BASE_all"], C[nm], "rec")
        out[base] = dict(results=res, winners=w, train_months=info)
        store[base] = dict(C=C, S=S, F=F, bx=bx)
    return out, store
