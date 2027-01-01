#!/usr/bin/env python3
"""Evaluate Y heavy-int (Y_H) OAT coefficient variants on v3, SEL_PICK and S2-off bases. Read-only."""
import sys, os, json, math, itertools
from collections import defaultdict
import numpy as np
import pandas as pd

sys.path.insert(0, "/home/workdir/banma-hyo/validations/y_nos2_pit_alt_20261220/scripts")
from lib import Data, plbox, STAKE, SEED

MY = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220"
EXT = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work"
BP = "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"

z = np.load(f"{MY}/work/y_walk_ext_20261221.npz", allow_pickle=True)
rid_y = z["rid"]; date_y = z["date"]; u_y = z["u"]; mem_y = z["mem"]; hs_y = z["hs"]; cu_y = z["class_up"]
LAG = z["LAG"]; S2 = z["S2_eff"]; N, R, H = z["N"], z["R"], z["H"]
CH = z["CH"].astype(float); feat_names = list(z["feat_names"])
by_rid = defaultdict(list)
for i, r in enumerate(rid_y): by_rid[r].append(i)
by_rid = {r: np.array(ix, int) for r, ix in by_rid.items()}
z_cu = np.zeros(len(rid_y))
for r, ix in by_rid.items():
    x = cu_y[ix]; ok = np.isfinite(x)
    if ok.sum() < 2: continue
    m = x[ok].mean(); sd = x[ok].std()
    if sd > 0: z_cu[ix] = np.where(ok, (x - m) / sd, 0.0)

D = Data()
SCALE_Y, SD_Y, SCALE_O, SD_O = D.SCALE_Y, D.SD_Y, D.SCALE_O, D.SD_O
kit = D.kit
sel_rids = list(kit[kit.period == "sel"].sort_values(["date", "rid"]).rid)
con_rids = list(kit[kit.period == "con"].sort_values(["date", "rid"]).rid)
recent_rids = sorted(D.new_rids)
layers_new = json.load(open(f"{EXT}/layers_new.json"))
new_rids = sorted(r for r in layers_new if r.startswith("20261219"))
fwd_rids = sorted(r for r in layers_new if r >= "20261220")
layer = dict(D.layer); layer.update(layers_new)
date = dict(D.date); date.update({r: f"{r[:4]}-{r[4:6]}-{r[6:8]}" for r in layers_new})

bp = json.load(open(BP))["days"]
yhat = dict(D.yhat)
for d in ("2026-12-19", "2026-12-20"):
    for r in layers_new:
        if date[r] == d: yhat[r] = float(bp[d]["yhat"])
# 12/21: L = 12/20 last official moisture is unknown before 12/20 ends. Use L in {2.0..3.0} sensitivity later; default = 12/20 yhat proxy.
for r in layers_new:
    if date[r] == "2026-12-21": yhat[r] = float(bp["2026-12-20"]["yhat"])

pay_map = defaultdict(dict, {k: dict(v) for k, v in D.pay_map.items()})
for r in json.load(open(f"{EXT}/canonical_races_ext.json")):
    if r["date"] == "2026-12-19":
        for t in r["trifecta_payouts"]:
            cs = frozenset(int(x) for x in t["combo"])
            pay_map[r["race_id"]][cs] = pay_map[r["race_id"]].get(cs, 0) + int(t["yen"])

OEXT = json.load(open(f"{MY}/work/o_scores_ext_20261221.json"))
graded_new = dict(D.graded_new)
kit_idx = D.kit_idx

def raw_y(use_s2, k=None, m=1.0):
    raw = N.copy()
    rc = (LAG >= 1.8) & np.isfinite(R); raw[rc] = R[rc]
    if use_s2:
        hc = (S2 >= 3.0) & np.isfinite(H); raw[hc] = H[hc]
        if k is not None and m != 1.0:
            ix = np.where(hc)[0]
            raw[ix] = raw[ix] + (m - 1.0) * np.nan_to_num(CH[ix, k])
    return raw

def ybox(rid, raw):
    ix = by_rid[rid]
    S = np.maximum(raw[ix].astype(float), 0.001) - np.where(mem_y[ix] == 1, 0.0, 0.05 * np.minimum(hs_y[ix], 3.0))
    yh = yhat.get(rid, np.nan)
    if np.isfinite(yh) and yh >= 2.7:
        S = S + 0.5 * SCALE_Y * z_cu[ix] / SD_Y
    S = np.where(np.isnan(S), 0.0, S)
    u = u_y[ix]; mem = mem_y[ix]
    o = np.lexsort((u, -S))
    if np.any(mem == 1):
        o = np.array([q for q in o if mem[q] == 1] + [q for q in o if mem[q] != 1])
    return frozenset(int(u[q]) for q in o[:3])

def obox(rid, variant):
    ix = by_rid[rid]; u = u_y[ix]
    if rid in D.O_scores[variant]:
        base = np.array([D.O_scores[variant][rid][str(int(uu))] for uu in u], float)
    else:
        e = OEXT[variant][rid]
        base = np.array([e[str(int(uu))] for uu in u], float)
    yh = yhat.get(rid, np.nan)
    w = 0.5 if (np.isfinite(yh) and yh >= 2.5) else (0.25 if (np.isfinite(yh) and yh >= 1.8) else 0.0)
    sc = base - w * SCALE_O * z_cu[ix] / SD_O
    b = plbox(sc)
    return frozenset(int(u[q]) for q in b)

def score(rid, box):
    if box is None:
        kr = kit_idx.loc[rid]; return int(kr["prod_hit"]), int(kr["prod_pay"])
    pay = int(pay_map[rid].get(box, 0)); return int(pay > 0), pay

BASES = {  # name: (use_s2, O variant)
    "v3": (True, "PROD"),
    "SEL_PICK": (True, "O_H50"),
    "SEL_PICK_nos2": (False, "O_H50"),
    "v3_nos2": (False, "PROD"),
}

def eval_base(base, k=None, m=1.0, rids=None):
    use_s2, ov = BASES[base]
    raw = raw_y(use_s2, k, m)
    rows = []
    for rid in rids:
        L = layer[rid]
        if L == "Y": box = ybox(rid, raw)
        elif L == "O_normal": box = obox(rid, ov)
        else: box = graded_new.get(rid) if rid in graded_new else None
        hit, pay = score(rid, box) if rid < "20261220" else (None, None)
        rows.append(dict(rid=rid, date=date[rid], layer=L, box="-".join(map(str, sorted(box))) if box else None, hit=hit, pay=pay))
    return rows

ALLR = sel_rids + con_rids + recent_rids + new_rids
if __name__ == "__main__":
    # baseline reproduction
    ref = pd.read_csv("/home/workdir/banma-hyo/validations/selpick_r_series_20261220/outputs/per_race_all.csv")
    out = {}
    for base in BASES:
        rows = eval_base(base, rids=ALLR)
        df = pd.DataFrame(rows)
        s = {}
        for nm, a, b in (("sel", "2023", "2024-12-31"), ("con", "2025-01-01", "2026-11-07"), ("recent", "2026-11-08", "2026-12-14"), ("new1219", "2026-12-19", "2026-12-19")):
            q = df[(df.date >= a) & (df.date <= b)]
            s[nm] = dict(n=len(q), hits=int(q.hit.sum()), layers={L: int(q[q.layer == L].hit.sum()) for L in ("Y", "O_normal", "O_graded")}, roi=round(q.pay.sum() / len(q) / 6, 3))
        out[base] = s
        if base in ("SEL_PICK", "SEL_PICK_nos2"):
            rb = ref[(ref.s2 == (base == "SEL_PICK")) & (ref.model == "base+O_base")].set_index("rid")
            mm = df[df.rid.isin(rb.index)]
            mism_box = int(sum((rb.loc[r, "box"] if isinstance(rb.loc[r, "box"], str) else None) != bx for r, bx in zip(mm.rid, mm.box) if isinstance(rb.loc[r, "box"], str)))
            mism_hit = int(sum(rb.loc[r, "hit"] != h for r, h in zip(mm.rid, mm.hit)))
            out[base]["vs_selpick_r_series_box_mismatch"] = mism_box
            out[base]["vs_selpick_r_series_hit_mismatch"] = mism_hit
    print(json.dumps(out, indent=1, ensure_ascii=False))
    json.dump(out, open(f"{MY}/work/baseline_repro.json", "w"), indent=1, ensure_ascii=False)
