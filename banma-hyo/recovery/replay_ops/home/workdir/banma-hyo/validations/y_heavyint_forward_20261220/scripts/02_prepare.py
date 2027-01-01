#!/usr/bin/env python3
"""Evaluate Y heavy-int OAT variants (#625 + top-10 + all 144 Y_H trials) on v3, SEL_PICK, and S2-off bases.
Periods: selection 2023-24, confirmation 2025-01-01..2026-11-07 (3,175R), recent 11/08-12/14 (192R), 11/21-12/14 (144R), new 12/19 (12R).
Read-only."""
import sys, os, json, math, itertools, pickle
from collections import defaultdict
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/workdir/banma-hyo/validations/y_nos2_pit_alt_20261220/scripts")
from lib import Data, y_box, o_box, plbox, STAKE, SEED

MY = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220"
EXT = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work"
PR = "/home/workdir/banma-hyo/validations/predictions_20261219_21"
BP = "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"

z = np.load(f"{MY}/work/y_walk_ext_20261221.npz", allow_pickle=True)
rid_y = z["rid"]; date_y = z["date"]; layer_y = z["layer"]; u_y = z["u"]
mem_y = z["mem"]; hs_y = z["hs"]; cu_y = z["class_up"]
LAG = z["LAG"]; S2_eff = z["S2_eff"]; OWN = z["OWN"]
N, R, H = z["N"], z["R"], z["H"]
CH = z["CH"].astype(float); feat_names = list(z["feat_names"])
by_rid = defaultdict(list)
for i, r in enumerate(rid_y): by_rid[r].append(i)
by_rid = {r: np.array(ix, int) for r, ix in by_rid.items()}

# within-race z_class_up
z_cu = np.zeros(len(rid_y))
for r, ix in by_rid.items():
    x = cu_y[ix]; ok = np.isfinite(x)
    if ok.sum() < 2: continue
    m = x[ok].mean(); sd = x[ok].std()
    if sd > 0: z_cu[ix] = np.where(ok, (x - m) / sd, 0.0)

D = Data()   # moisture signals (yhat), payouts <=12/14, periods, O scores <=12/14, SCALE/SD
SCALE_Y, SD_Y, SCALE_O, SD_O = D.SCALE_Y, D.SD_Y, D.SCALE_O, D.SD_O

# ---- race universe ----
kit = D.kit
sel_rids = list(kit[kit.period == "sel"].sort_values(["date", "rid"]).rid)
con_rids = list(kit[kit.period == "con"].sort_values(["date", "rid"]).rid)
recent_rids = list(D.new_rids)
layers_new = json.load(open(f"{EXT}/layers_new.json"))
new_rids = sorted(r for r in layers_new if r.startswith("20261219"))
fwd_rids = sorted(r for r in layers_new if r >= "20261220")
layer = dict(D.layer); layer.update(layers_new)
date = dict(D.date); date.update({r: f"{r[:4]}-{r[4:6]}-{r[6:8]}" for r in layers_new})
print("races: sel", len(sel_rids), "con", len(con_rids), "recent", len(recent_rids), "new1219", len(new_rids), "fwd", len(fwd_rids))

# yhat for 12/19-21 from saved band_prevday (12/19, 12/20) and computed for 12/21
bp = json.load(open(BP))["days"]
yhat = dict(D.yhat)
for d in ("2026-12-19", "2026-12-20"):
    for r in layers_new:
        if date[r] == d: yhat[r] = float(bp[d]["yhat"])
COEF = (0.7770628077596384, 0.48529863341640816, 0.3223385080660951)
try:
    W = json.load(open(f"{PR}/weather/prevrun1.json"))
except Exception as e:
    W = None
yhat_1221 = None
# 12/21: L = 12/20 last official moisture (unknown pre-race) -> use 12/20 yhat proxy; overlay threshold 2.7 only matters if >=2.7
for r in layers_new:
    if date[r] == "2026-12-21": yhat[r] = float(bp["2026-12-20"]["yhat"])

# payouts for 12/19
pay_map = defaultdict(dict, {k: dict(v) for k, v in D.pay_map.items()})
canon = json.load(open(f"{EXT}/canonical_races_ext.json"))
for r in canon:
    if r["date"] == "2026-12-19":
        for t in r["trifecta_payouts"]:
            cs = frozenset(int(x) for x in t["combo"])
            pay_map[r["race_id"]][cs] = pay_map[r["race_id"]].get(cs, 0) + int(t["yen"])

# ---- O scores for 12/19-21 ----
def build_o_ext():
    sys.path.insert(0, "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217")
    src = open("/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/fit_h50.py").read().split("E = json.load")[0]
    g = {}; exec(src, g)
    fit, P, FEATS, isW = g["fit"], g["P"], g["FEATS"], g["isW"]
    C = g["C"]
    for p in ["/workspace/banma_band_winner_profiles/shared", "/workspace/banma_fieldlevel/scripts", "/workspace/banma_card_horse_score_experiment"]:
        sys.path.insert(0, p)
    import pipeline as PP, fl_features as FF
    uni = json.load(open(f"{EXT}/races_unified_ext.json"))
    fr = PP.build_features(uni)
    _, rel = FF.build(uni)
    elo_cols = FF.colnames("R5_elo")
    for r in fr:
        for x in r["rows"]:
            v = rel[(r["rid"], int(x["no"]))]["R5_elo"]
            for k, val in zip(elo_cols, v): x["f"][k] = float(val)
    out = {}
    info = {}
    for mo in ("2026-11", "2026-12"):
        qh = fit(mo + "-01", isW(mo + "-01"), 0.5); qp = fit(mo + "-01", isW(mo + "-01"), None)
        info[mo] = dict(h50_last=qh["last"], h50_n=qh["n"])
        for r in fr:
            if r["date"][:7] != mo or r["rid"] < "20261108": continue
            X = np.array([[x["f"][k] for k in FEATS] for x in r["rows"]], float)
            nos = [int(x["no"]) for x in r["rows"]]
            out[r["rid"]] = dict(nos=nos,
                                 O_H50=(((X - qh["mu"]) / qh["sd"]) @ qh["beta"]).tolist(),
                                 PROD=(((X - qp["mu"]) / qp["sd"]) @ qp["beta"]).tolist())
    return out, info
OEXT, oinfo = build_o_ext()
# verify against stored replay O scores for 11/08..12/14
chk = {}
for v in ("PROD", "O_H50"):
    diffs = []
    for rid, s in D.O_scores[v].items():
        if rid < "20261108" or rid not in OEXT: continue
        e = OEXT[rid]
        for no, val in zip(e["nos"], e[v]):
            if str(no) in s: diffs.append(abs(val - s[str(no)]))
    chk[v] = dict(n=len(diffs), maxdiff=float(max(diffs)) if diffs else None)
print("O ext vs replay 11/08-12/14:", chk, oinfo)
json.dump(dict(check=chk, info=oinfo), open(f"{MY}/work/o_ext_check.json", "w"), indent=1)
pickle.dump(OEXT, open(f"{MY}/work/o_scores_ext.pkl", "wb"))
