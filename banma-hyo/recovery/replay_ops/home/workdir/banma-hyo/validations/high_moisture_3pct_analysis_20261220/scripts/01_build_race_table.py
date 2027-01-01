#!/usr/bin/env python3
"""Build race-level table: current production (SEL_PICK) BOX + variants, moisture sources. Read-only on all upstream files.
Current production = SEL_PICK: Y = p9 (N; LAG>=1.8 -> R; S2_eff>=3.0 -> H) + age3ClassUpHeavy (yhat>=2.7, +0.5);
O_normal = age4_elo h50 + age4ClassUpWet v3 (yhat>=2.5 w0.5, >=1.8 w0.25, minus sign); O_graded = graded5_card_combined (saved)."""
import sys, os, json, math
from collections import defaultdict
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-hyo/validations/y_nos2_pit_alt_20261220/scripts")
from lib import Data, plbox

MY = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220"
YH = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220"
EXT = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220/work"
BP = "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/band_prevday.json"

z = np.load(f"{YH}/work/y_walk_ext_20261221.npz", allow_pickle=True)
rid_y = z["rid"]; u_y = z["u"]; mem_y = z["mem"]; hs_y = z["hs"]; cu_y = z["class_up"]; fin_y = z["fin"]
LAG = z["LAG"]; S2 = z["S2_eff"]; OWN = z["OWN"]; N, R, H = z["N"], z["R"], z["H"]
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
SY, SDY, SO, SDO = D.SCALE_Y, D.SD_Y, D.SCALE_O, D.SD_O
kit = D.kit
sel = list(kit[kit.period == "sel"].sort_values(["date", "rid"]).rid)
con = list(kit[kit.period == "con"].sort_values(["date", "rid"]).rid)
recent = sorted(D.new_rids)
layers_new = json.load(open(f"{EXT}/layers_new.json"))
d19 = sorted(r for r in layers_new if r.startswith("20261219"))
d20 = sorted(r for r in layers_new if r.startswith("20261220"))
layer = dict(D.layer); layer.update(layers_new)
date = dict(D.date); date.update({r: f"{r[:4]}-{r[4:6]}-{r[6:8]}" for r in layers_new})
period = {r: "sel" for r in sel}; period.update({r: "con" for r in con}); period.update({r: "recent" for r in recent})
period.update({r: "recent" for r in d19 + d20})

bp = json.load(open(BP))["days"]
yhat = dict(D.yhat)
for d in ("2026-12-19", "2026-12-20", "2026-12-21"):
    if d in bp and bp[d].get("yhat") is not None:
        for r in layers_new:
            if date[r] == d: yhat[r] = float(bp[d]["yhat"])

# payouts & results
pay_map = defaultdict(dict, {k: dict(v) for k, v in D.pay_map.items()})
canon = json.load(open(f"{EXT}/canonical_races_ext.json"))
canon_m = {r["race_id"]: r for r in canon}
for r in canon:
    if r["date"] >= "2026-12-19":
        for t in r.get("trifecta_payouts") or []:
            cs = frozenset(int(x) for x in t["combo"]); pay_map[r["race_id"]][cs] = pay_map[r["race_id"]].get(cs, 0) + int(t["yen"])
# 12/20 results
day20 = {r["rid"]: r for r in json.load(open("/home/workdir/banma-hyo/validations/history_refresh_20261220_eod/day20_unified.json"))}
res20 = json.load(open("/home/workdir/banma-hyo/validations/results_20261220_live/score_20261220_final.json"))
snap = json.load(open("/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/prediction_snapshot.json"))
snap_rows = {r["race_id"]: r for r in snap["races"]}

OEXT = json.load(open(f"{YH}/work/o_scores_ext_20261221.json"))
graded_new = dict(D.graded_new)
kit_idx = D.kit_idx

def raw_y(mode):
    if mode in ("N", "R", "H"):
        return {"N": N, "R": R, "H": H}[mode].copy()
    raw = N.copy()
    rc = (LAG >= 1.8) & np.isfinite(R); raw[rc] = R[rc]
    if mode == "prod":
        hc = (S2 >= 3.0) & np.isfinite(H); raw[hc] = H[hc]
    return raw

def y_scores(rid, raw, cu_on=True):
    ix = by_rid[rid]
    S = np.maximum(raw[ix].astype(float), 0.001) - np.where(mem_y[ix] == 1, 0.0, 0.05 * np.minimum(hs_y[ix], 3.0))
    yh = yhat.get(rid, np.nan)
    if cu_on and np.isfinite(yh) and yh >= 2.7:
        S = S + 0.5 * SY * z_cu[ix] / SDY
    S = np.where(np.isnan(S), 0.0, S)
    return S

def y_order(rid, S):
    ix = by_rid[rid]; u = u_y[ix]; mem = mem_y[ix]
    o = np.lexsort((u, -S))
    if np.any(mem == 1):
        o = np.array([q for q in o if mem[q] == 1] + [q for q in o if mem[q] != 1])
    return [int(u[q]) for q in o]

def o_base(rid, variant="O_H50"):
    ix = by_rid[rid]; u = u_y[ix]
    if rid in D.O_scores[variant]:
        return np.array([D.O_scores[variant][rid][str(int(uu))] for uu in u], float)
    e = OEXT[variant][rid]
    return np.array([e[str(int(uu))] for uu in u], float)

def o_scores(rid, w):
    ix = by_rid[rid]
    return o_base(rid) - w * SO * z_cu[ix] / SDO

def o_order(rid, sc):
    ix = by_rid[rid]; u = u_y[ix]
    b = list(plbox(sc)); rest = [q for q in np.argsort(-sc) if q not in b]
    return [int(u[q]) for q in b] + [int(u[q]) for q in rest]

def o_w_prod(rid):
    yh = yhat.get(rid, np.nan)
    return 0.5 if (np.isfinite(yh) and yh >= 2.5) else (0.25 if (np.isfinite(yh) and yh >= 1.8) else 0.0)

def top3_of(rid):
    """set of umaban finishing 1-3 (from walk fin array; 12/20 from day20_unified)."""
    if rid in day20 and rid >= "20261220":
        return frozenset(int(h["no"]) for h in day20[rid]["horses"] if h.get("starter") and h.get("finish") in (1, 2, 3))
    ix = by_rid.get(rid)
    if ix is None: return None
    f = fin_y[ix]
    return frozenset(int(u_y[i]) for i, ff in zip(ix, f) if np.isfinite(ff) and 1 <= ff <= 3)

def score(rid, box):
    if box is None:
        if rid in kit_idx.index:
            kr = kit_idx.loc[rid]; return int(kr["prod_hit"]), int(kr["prod_pay"])
        return None, None
    if rid >= "20261220":
        t3 = top3_of(rid)
        return (int(frozenset(box) == t3) if t3 and len(t3) == 3 else None), None
    pay = int(pay_map[rid].get(frozenset(box), 0)); return int(pay > 0), pay

ALL = sel + con + recent + d19 + d20
RAW = {m: raw_y(m) for m in ("prod", "nos2", "N", "R", "H")}
rows = []; horse_rows = []
for rid in ALL:
    L = layer[rid]; ix = by_rid.get(rid)
    row = dict(rid=rid, date=date[rid], period=period[rid], layer=L,
               official=float(OWN[ix[0]]) if ix is not None else np.nan,
               LAG=float(LAG[ix[0]]) if ix is not None else np.nan,
               S2_eff=float(S2[ix[0]]) if ix is not None else np.nan,
               yhat=float(yhat.get(rid, np.nan)))
    if rid in canon_m and canon_m[rid].get("moisture") is not None and not np.isfinite(row["official"]):
        row["official"] = float(canon_m[rid]["moisture"])
    t3 = top3_of(rid)
    row["top3"] = "-".join(map(str, sorted(t3))) if t3 else None
    orders = {}
    if L == "Y":
        variants = {
            "prod": (RAW["prod"], True),
            "prod_nocu": (RAW["prod"], False),
            "nos2_cu": (RAW["nos2"], True),
            "heavy": (RAW["H"], True), "heavy_nocu": (RAW["H"], False),
            "rain": (RAW["R"], True), "rain_nocu": (RAW["R"], False),
            "normal": (RAW["N"], True), "normal_nocu": (RAW["N"], False),
        }
        for vn, (raw, cu) in variants.items():
            S = y_scores(rid, raw, cu); orders[vn] = y_order(rid, S)
        # which component the production gate chose
        s2 = row["S2_eff"]; lg = row["LAG"]
        row["prod_component"] = "heavy" if (np.isfinite(s2) and s2 >= 3.0 and np.isfinite(H[ix[0]])) else ("rain" if (np.isfinite(lg) and lg >= 1.8) else "normal")
        row["prod_cu_applied"] = int(np.isfinite(row["yhat"]) and row["yhat"] >= 2.7)
    elif L == "O_normal":
        ws = {"prod": o_w_prod(rid), "w0": 0.0, "w0.25": 0.25, "w0.5": 0.5, "w0.75": 0.75, "w1.0": 1.0,
              "rev-0.25": -0.25, "rev-0.5": -0.5}
        for vn, w in ws.items():
            orders[vn] = o_order(rid, o_scores(rid, w))
        row["prod_o_w"] = ws["prod"]
    else:
        box = graded_new.get(rid)
        if box is None and rid in kit_idx.index and isinstance(kit_idx.loc[rid]["prod_box"], str):
            box = frozenset(int(x) for x in kit_idx.loc[rid]["prod_box"].split("-"))
        if box is None and rid in snap_rows:
            bh = (snap_rows[rid].get("selection_meta") or {}).get("box_horses")
            if bh: box = frozenset(int(x) for x in bh)
        orders["prod"] = sorted(box) if box else None
    for vn, od in orders.items():
        box = frozenset(od[:3]) if od else None
        hit, pay = score(rid, box)
        row[f"box_{vn}"] = "-".join(map(str, sorted(box))) if box else None
        row[f"hit_{vn}"] = hit; row[f"pay_{vn}"] = pay
    # saved production snapshot box (for recent/12-19/12-20 check)
    if rid in snap_rows:
        bh = (snap_rows[rid].get("selection_meta") or {}).get("box_horses")
        row["snap_box"] = "-".join(map(str, sorted(int(x) for x in bh))) if bh else None
    rows.append(row)
    # horse-level ordering for feature analysis (production ranking)
    if L in ("Y", "O_normal") and rid in orders:
        od = orders["prod"]
        for rk, no in enumerate(od, 1):
            horse_rows.append(dict(rid=rid, no=no, prod_rank=rk))
        # alternative rankings
        for vn in orders:
            if vn == "prod": continue
            for rk, no in enumerate(orders[vn], 1):
                horse_rows[-len(od) + od.index(no)][f"rank_{vn}"] = rk

df = pd.DataFrame(rows)
df.to_csv(f"{MY}/work/race_variants.csv", index=False)
pd.DataFrame(horse_rows).to_csv(f"{MY}/work/horse_ranks.csv", index=False)

# reproduction check vs selpick_r_series per_race_all (SEL_PICK S2 on, base+O_base)
ref = pd.read_csv("/home/workdir/banma-hyo/validations/selpick_r_series_20261220/outputs/per_race_all.csv")
rb = ref[(ref.s2 == True) & (ref.model == "base+O_base")].set_index("rid")
chk = dict(n_ref=len(rb), box_mismatch=0, hit_mismatch=0)
for rid in rb.index:
    if rid not in set(df.rid): continue
    q = df[df.rid == rid].iloc[0]
    rbox = rb.loc[rid, "box"] if isinstance(rb.loc[rid, "box"], str) else None
    if rbox is not None and q.box_prod != rbox: chk["box_mismatch"] += 1
    if pd.notna(rb.loc[rid, "hit"]) and q.hit_prod != int(rb.loc[rid, "hit"]): chk["hit_mismatch"] += 1
sums = {}
for p in ("sel", "con", "recent"):
    q = df[df.period == p]
    if p == "recent": q = q[q.date <= "2026-12-19"]
    sums[p] = dict(n=len(q), hits=int(q.hit_prod.sum()), layers={L: int(q[q.layer == L].hit_prod.sum()) for L in ("Y", "O_normal", "O_graded")},
                   roi=round(float(q.pay_prod.sum() / len(q) / 6), 3))
    q2 = q[q.date <= "2026-12-14"]
    if p == "recent":
        sums["recent_1108_1214"] = dict(n=len(q2), hits=int(q2.hit_prod.sum()))
# snapshot comparison for 11/08+
sn = df[df.snap_box.notna()] if "snap_box" in df else df.iloc[:0]
chk["snapshot_rows"] = len(sn); chk["snapshot_box_mismatch"] = int((sn.snap_box != sn.box_prod).sum())
chk["snapshot_mismatch_list"] = sn[sn.snap_box != sn.box_prod][["rid", "layer", "snap_box", "box_prod"]].values.tolist()
out = dict(check_vs_selpick_r_series=chk, sums=sums)
print(json.dumps(out, indent=1, ensure_ascii=False))
json.dump(out, open(f"{MY}/work/repro_check.json", "w"), indent=1, ensure_ascii=False)
