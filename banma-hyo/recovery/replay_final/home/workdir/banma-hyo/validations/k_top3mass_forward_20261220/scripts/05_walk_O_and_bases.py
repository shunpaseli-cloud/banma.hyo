#!/usr/bin/env python3
"""05: check Y ext vs 12/14 npz, extend monthly O_H50 PL through 2026-12-21 (retrained, not posthoc),
build bases A (SEL_PICK, S2 on) / B (S2 off) for 12/19-12/21 with logic copied from
roi_filter_selpick_20261220/scripts/01_build_races.py. Read-only on all inputs."""
import sys, os, json, math, itertools, time
from collections import defaultdict
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
for p in ("/workspace/banma_band_winner_profiles/shared", "/workspace/banma_heavy_track/explore_loop_20261201/scripts",
          "/workspace/banma_fieldlevel/scripts", "/workspace/banma_card_horse_score_experiment"):
    sys.path.insert(0, p)
import numpy as np, pandas as pd
from scipy.optimize import minimize
import pipeline as P, fl_features as F, o_engine as OE

V = "/home/workdir/banma-hyo/validations"
MY = f"{V}/k_top3mass_forward_20261220"; W = f"{MY}/work"; OUT = f"{MY}/outputs"
REP = f"{V}/v3_replay_20261108_1214/outputs"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"
KIT = "/workspace/banma_band_winner_profiles/prevday_v2/kit"
COEF = (0.7770628077596384, 0.48529863341640816, 0.3223385080660951)
info = {}
t0 = time.time()

# ---------- 1. Y ext vs existing 12/14 npz ----------
Yo = np.load(f"{REP}/y_data_and_raw_20261214.npz", allow_pickle=True)
Ye = np.load(f"{W}/y_data_and_raw_ext.npz", allow_pickle=True)
n0 = len(Yo["rid"])
chk = {}
for k in Yo.files:
    a, b = Yo[k], Ye[k][:n0]
    if a.dtype.kind in "fc":
        m = np.isfinite(a) & np.isfinite(b)
        chk[k] = dict(maxdiff=float(np.max(np.abs(a[m] - b[m]))) if m.any() else 0.0, nan_mismatch=int((np.isnan(a) != np.isnan(b)).sum()))
    else:
        chk[k] = dict(mismatch=int((a != b).sum()))
info["y_ext_vs_1214_npz"] = dict(n_old=n0, n_ext=len(Ye["rid"]), per_array=chk)
print("Y ext check", json.dumps(chk))

# ---------- 2. O monthly walk-forward through 12/21 ----------
FEATS_ELO = list(P.F1) + F.colnames("R5_elo")
def isW(d): return d[5:7] in ("12", "01", "02")
def walk(fr, variant, feats=FEATS_ELO):
    out = {}; inf = dict(variant=variant, viol=0, ntrain={})
    for mo in P.months("2023-01", "2026-12"):
        start = mo + "-01"; s = isW(start)
        tr = [r for r in fr if r["date"] < start and r["rtype"] == "pure_O"]
        inf["viol"] += sum(r["date"] >= start for r in tr)
        ev = [r for r in fr if r["date"][:7] == mo and r["rtype"] == "pure_O"]
        if not ev or len(tr) < 30: continue
        inf["ntrain"][mo] = len(tr)
        mu, sd = P.standardize_stats(tr, feats, "O")
        def tx(r):
            rr = dict(r); rr["rows"] = [dict(x, f={k: (x["f"][k] - mu[i]) / sd[i] for i, k in enumerate(feats)}) for x in r["rows"] if x["band"] == "O"]; return rr
        wf = {"O_H50": 0.5}.get(variant)
        dd = {r["rid"]: r["date"] for r in tr}
        rwf = (lambda rid: 1.0) if wf is None else (lambda rid: 1.0 if isW(dd[rid]) == s else wf)
        X, M, O_, Wt = OE.pack_w([tx(r) for r in tr], feats, lambda r, n: False, rwf)
        if np.all(Wt == 1.0): beta = P.fit(X, M, O_)
        else: beta = minimize(OE.pl_negll_w, np.zeros(X.shape[2]), args=(X, M, O_, P.LAMBDA, Wt), jac=True, method="L-BFGS-B", options=dict(maxiter=500)).x
        for r in ev:
            Z = (np.array([[x["f"][k] for k in feats] for x in r["rows"]]) - mu) / sd
            out[r["rid"]] = {str(int(x["no"])): float(u) for x, u in zip(r["rows"], Z @ beta)}
    return out, inf
uni = json.load(open(f"{W}/races_unified_ext.json"))
fr = P.build_features(uni)
_, rel = F.build(uni)
elo_cols = F.colnames("R5_elo")
for r in fr:
    for x in r["rows"]:
        v = rel[(r["rid"], int(x["no"]))]["R5_elo"]
        for k, val in zip(elo_cols, v): x["f"][k] = float(val)
Ores = {}; Oinf = {}
for v in ("PROD", "O_H50"):
    Ores[v], Oinf[v] = walk(fr, v)
ref = json.load(open(f"{REP}/o_scores_20261214.json"))
ochk = {}
for v in ("PROD", "O_H50"):
    d = [abs(Ores[v][rid][u] - val) for rid, s in ref[v].items() if rid in Ores[v] for u, val in s.items() if u in Ores[v][rid]]
    ochk[v] = dict(n=len(d), maxdiff=float(max(d)), missing_rids=len([r for r in ref[v] if r not in Ores[v]]), viol=Oinf[v]["viol"],
                   ntrain_2026_12=Oinf[v]["ntrain"].get("2026-12"))
ochk["new_scored_O_H50"] = sorted(k for k in Ores["O_H50"] if k >= "20261219")
info["o_walk_ext"] = ochk
print("O check", json.dumps(ochk), round(time.time() - t0, 1))
json.dump(Ores, open(f"{W}/o_scores_ext_20261221.json", "w"))

# ---------- 3. bases for 12/19-12/21 (logic copied from 01_build_races.py) ----------
_C = {n: np.array(list(itertools.combinations(range(n), 3))) for n in range(3, 17)}
_PERM = list(itertools.permutations(range(3)))
def pl_probs(u):
    p = np.exp(u - u.max()); p /= p.sum()
    C = _C[len(u)]; t = np.zeros(len(C))
    for a, b, c in _PERM:
        pa, pb, pc = p[C[:, a]], p[C[:, b]], p[C[:, c]]
        t += pa * pb / np.maximum(1 - pa, 1e-12) * pc / np.maximum(1 - pa - pb, 1e-12)
    return C, t, p
def conf(pbox, s):
    gap14 = float(s[0] - s[3]) if len(s) > 3 else float(s[0])
    gap34 = float(s[2] - s[3]) if len(s) > 3 else float(s[2])
    ent = float(-(s * np.log(np.maximum(s, 1e-12))).sum() / np.log(len(s)))
    return dict(pbox=float(pbox), gap14=gap14, gap34=gap34, entropy=ent, top3mass=float(s[:3].sum()))

Y = Ye
rid_y = Y["rid"]; u_y = Y["u"]; mem_y = Y["mem"]; hs_y = Y["hs"]; cu_y = Y["class_up"]
LAG_y = Y["LAG"].copy(); S2_y = Y["S2_eff"].copy(); rawN, rawR, rawH = Y["N"], Y["R"], Y["H"]; date_y = Y["date"]
tmp = defaultdict(list)
for i, r in enumerate(rid_y): tmp[r].append(i)
by_rid = {r: np.array(v) for r, v in tmp.items()}
O = {"PROD": dict(json.load(open(f"{REP}/o_scores_20261214.json"))["PROD"]), "O_H50": dict(json.load(open(f"{REP}/o_scores_20261214.json"))["O_H50"])}
for v in O:
    for rid, s in Ores[v].items():
        if rid >= "20261219": O[v][rid] = s   # new days: retrained monthly walk-forward O
z_cu = np.zeros(len(rid_y))
for r, ix in by_rid.items():
    x = cu_y[ix]; ok = np.isfinite(x)
    if ok.sum() < 2: continue
    m = x[ok].mean(); sd = x[ok].std()
    if sd > 0: z_cu[ix] = np.where(ok, (x - m) / sd, 0.0)

kit = pd.read_csv(f"{KIT}/races.csv")
yhat = dict(zip(kit["rid"], kit["pred_prevday_moisture"].astype(float)))
rp = pd.read_csv(f"{DS}/races_pre.csv")
mo = pd.read_csv(f"{DS}/race_moisture_official.csv")
dm = rp[["rid", "date", "race_no"]].merge(mo[["rid", "official_moisture_pct"]], on="rid", how="left")
last = dm.sort_values(["date", "race_no"]).groupby("date")["official_moisture_pct"].last()
days = list(last.index); prevL = {days[i]: float(last.iloc[i - 1]) for i in range(1, len(days))}
Wp = json.load(open("/workspace/banma_moisture_review/work/weather_daily.json"))["prevrun_d1"]
bp = json.load(open(f"{V}/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"))["days"]
for _, row in dm[dm["date"] >= "2026-11-08"].iterrows():
    d = row["date"]; L = prevL[d]
    if d in Wp: p0 = float(Wp[d]["precipitation_sum"])
    elif d in bp: p0 = float(bp[d]["P0_mm"])
    else: p0 = 0.0
    yhat[row["rid"]] = round(COEF[0] + COEF[1] * L + COEF[2] * math.log1p(p0), 4)
# new days: prevday band yhat (12/19, 12/20 recorded in band_prevday.json; 12/21 from band_21.json but its L used 12/14
# because 12/19 was missing from its inputs -> recompute with L = 12/19 last official 2.4 and its recorded P0)
bf = json.load(open(f"{V}/predictions_20261219_21/band/bands_final.json"))
b21 = json.load(open(f"{V}/predictions_20261219_21/band/band_21.json"))
yh_new = {"2026-12-19": round(float(bp["2026-12-19"]["yhat"]), 4), "2026-12-20": round(float(bp["2026-12-20"]["yhat"]), 4)}
L21 = 2.4; P021 = float(b21["P0_mm"])
yh_new["2026-12-21"] = round(COEF[0] + COEF[1] * L21 + COEF[2] * math.log1p(P021), 4)
info["yhat_new"] = dict(values=yh_new, band_21_recorded=b21["yhat"], band_21_recorded_L=b21["L"], note_21="band_21 used L=2.6 (12/14); recomputed with L=2.4 (12/19 R12 official). Both in [1.8,2.5) -> same O weight 0.25, Y class_up off")

pay = defaultdict(dict)
for _, row in pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv").iterrows():
    cs = frozenset(int(x) for x in str(row["combo_set"]).split("-"))
    pay[row["rid"]][cs] = pay[row["rid"]].get(cs, 0) + int(row["yen_per_100"])
canon = {r["race_id"]: r for r in json.load(open(f"{W}/canonical_races_ext.json")) if r["race_id"] >= "20261219"}
for rid, r in canon.items():
    for t in r["trifecta_payouts"]:
        cs = frozenset(int(x) for x in t["combo"])
        pay[rid][cs] = pay[rid].get(cs, 0) + int(t["yen"])
info["payouts_1219"] = {rid: {"-".join(map(str, sorted(k))): v for k, v in pay[rid].items()} for rid in sorted(canon) if rid < "20261220"}

layers_new = json.load(open(f"{W}/layers_new.json"))
# Pre-race moisture for unrun races: the feature dump used default 1.6 for LAG (= previous race moisture) on
# 12/20 R02.. and 12/21 because those cards carry no moisture. Pre-race forecasts: 12/20 2.1%, 12/21 2.2% (production
# recommendations moisture.model_selection_pct). Build a forecast-filled variant alongside the as-is variant.
rec = json.load(open(f"{V}/sel_pick_deploy_20261217/repo/frontend/src/data/recommendations.json"))["races"]
fc = {}
for x in rec:
    if x["race_date"] >= "2026-12-20": fc.setdefault(x["race_date"], float(x["moisture"]["model_selection_pct"]))
info["forecast_moisture_pct"] = fc
LAG_fc = LAG_y.copy(); S2_fc = S2_y.copy()
for i, (r, d) in enumerate(zip(rid_y, date_y)):
    if d == "2026-12-20" and r != "20261220-R01": LAG_fc[i] = fc["2026-12-20"]
    if d == "2026-12-21": LAG_fc[i] = fc["2026-12-20"] if r == "20261221-R01" else fc["2026-12-21"]
S2_fc = np.where(np.isfinite(Y["S2_raw"]), Y["S2_raw"], LAG_fc)

def y_raw_vec(use_s2, LAGa, S2a):
    raw = rawN.copy()
    rc = (LAGa >= 1.8) & np.isfinite(rawR); raw[rc] = rawR[rc]
    if use_s2:
        hc = (S2a >= 3.0) & np.isfinite(rawH); raw[hc] = rawH[hc]
    return raw
raw_s2_old = y_raw_vec(True, Yo["LAG"], Yo["S2_eff"]); raw_nos2_old = y_raw_vec(False, Yo["LAG"], Yo["S2_eff"])
S0 = np.maximum(raw_s2_old, 0.001) - np.where(Yo["mem"] == 1, 0.0, 0.05 * np.minimum(Yo["hs"], 3.0))
rid_o = Yo["rid"]; tmpo = defaultdict(list)
for i, r in enumerate(rid_o): tmpo[r].append(i)
by_rid_o = {r: np.array(v) for r, v in tmpo.items()}
cu_o = Yo["class_up"]; z_cu_o = np.zeros(len(rid_o))
for r, ix in by_rid_o.items():
    x = cu_o[ix]; ok = np.isfinite(x)
    if ok.sum() < 2: continue
    m = x[ok].mean(); sd = x[ok].std()
    if sd > 0: z_cu_o[ix] = np.where(ok, (x - m) / sd, 0.0)
sel_y = list(kit[(kit.period == "sel") & (kit.layer == "Y")]["rid"])
SCALE_Y = float(np.median([np.std(S0[by_rid_o[r]]) for r in sel_y]))
SD_Y = float(np.std(z_cu_o[np.concatenate([by_rid_o[r] for r in sel_y])]))
Oold = json.load(open(f"{REP}/o_scores_20261214.json"))
sel_o = list(kit[(kit.period == "sel") & (kit.layer == "O_normal")]["rid"])
SCALE_O = float(np.median([np.std([Oold["PROD"][r][str(int(u))] for u in Yo["u"][by_rid_o[r]]]) for r in sel_o]))
SD_O = float(np.std(z_cu_o[np.concatenate([by_rid_o[r] for r in sel_o])]))
info["consts"] = dict(SCALE_Y=SCALE_Y, SD_Y=SD_Y, SCALE_O=SCALE_O, SD_O=SD_O)

def score_Y(rid, raw_vec, yh):
    ix = by_rid[rid]
    S = np.maximum(raw_vec[ix], 0.001) - np.where(mem_y[ix] == 1, 0.0, 0.05 * np.minimum(hs_y[ix], 3.0))
    if np.isfinite(yh) and yh >= 2.7: S = S + 0.5 * SCALE_Y * z_cu[ix] / SD_Y
    S = np.where(np.isnan(S), 0.0, S)
    u = u_y[ix]; mem = mem_y[ix]
    o = np.lexsort((u, -S))
    if np.any(mem == 1): o = np.array([k for k in o if mem[k] == 1] + [k for k in o if mem[k] != 1], dtype=int)
    box = frozenset(int(u[k]) for k in o[:3])
    C, t, p = pl_probs(S / max(SCALE_Y, 1e-9))
    top3 = tuple(sorted(o[:3]))
    ib = [i for i, c in enumerate(C) if tuple(sorted(c)) == top3][0]
    return box, conf(t[ib], np.sort(p)[::-1]), [int(u[k]) for k in o]
def score_O(rid, yh, variant="O_H50"):
    ix = by_rid[rid]; u = u_y[ix]
    base = np.array([O[variant][rid][str(int(uu))] for uu in u], dtype=float)
    w = 0.5 if (np.isfinite(yh) and yh >= 2.5) else (0.25 if (np.isfinite(yh) and yh >= 1.8) else 0.0)
    sc = base - w * SCALE_O * z_cu[ix] / SD_O
    C, t, p = pl_probs(sc); ib = int(np.argmax(t))
    box = frozenset(int(u[k]) for k in C[ib])
    return box, conf(t[ib], np.sort(p)[::-1]), [int(u[k]) for k in np.lexsort((u, -sc))]

recs = {x["race_id"]: x for x in rec}
def graded_box(rid):
    t = recs[rid]["tickets"]; return frozenset(int(h) for h in t[0])

def build(LAGa, S2a, tag):
    rawA = y_raw_vec(True, LAGa, S2a); rawB = y_raw_vec(False, LAGa, S2a)
    rows = []
    for rid in sorted(r for r in by_rid if r >= "20261219"):
        ix = by_rid[rid]; d = str(date_y[ix][0]); L = layers_new[rid]; yh = yh_new[d]
        c = canon[rid]
        row = dict(rid=rid, date=d, race_no=int(rid[-2:]), layer=L, field=len(ix), lag=float(LAGa[ix][0]), race_name=c["name"],
                   race_type="", yhat=yh, n_horses=len(ix), moisture_variant=tag)
        row["s2_trigger"] = int(np.any((S2a[ix] >= 3.0) & np.isfinite(rawH[ix]))) if L == "Y" else 0
        row["s2_raw_recorded"] = bool(np.isfinite(Y["S2_raw"][ix][0]))
        row["y_model_used"] = ("R" if (LAGa[ix][0] >= 1.8) else "N") if L == "Y" else ""
        done = rid < "20261220"
        for tg, rv in (("A", rawA), ("B", rawB)):
            if L == "Y": box, cf, od = score_Y(rid, rv, yh)
            elif L == "O_normal": box, cf, od = score_O(rid, yh)
            else:
                box = graded_box(rid); cf = dict(pbox=np.nan, gap14=np.nan, gap34=np.nan, entropy=np.nan, top3mass=np.nan); od = sorted(box)
            p_ = int(pay[rid].get(box, 0)) if done else np.nan
            row[f"box_{tg}"] = "-".join(str(x) for x in sorted(box)); row[f"hit_{tg}"] = (int(p_ > 0) if done else np.nan); row[f"pay_{tg}"] = p_
            row[f"order_{tg}"] = "-".join(map(str, od))
            for k_, v_ in cf.items(): row[f"{k_}_{tg}"] = v_
        rows.append(row)
    return pd.DataFrame(rows)
df_asis = build(LAG_y, S2_y, "asis_dump")
df_fc = build(LAG_fc, S2_fc, "forecast_filled")
df_asis.to_csv(f"{W}/bases_new_asis.csv", index=False)
df_fc.to_csv(f"{W}/bases_new_fc.csv", index=False)
cols = ["rid", "layer", "lag", "y_model_used", "s2_trigger", "box_A", "hit_A", "pay_A", "top3mass_A", "box_B", "hit_B", "pay_B", "top3mass_B"]
print(df_asis[cols].to_string()); print(df_fc[cols].to_string())
json.dump(info, open(f"{W}/walk_O_and_bases_info.json", "w"), indent=1, ensure_ascii=False)
