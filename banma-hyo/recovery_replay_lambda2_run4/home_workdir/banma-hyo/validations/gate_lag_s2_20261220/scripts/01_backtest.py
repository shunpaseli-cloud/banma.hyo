#!/usr/bin/env python3
"""Backtest: band-gate input variants (LAG / S2 / yhat) for age3ClassUpHeavy, age4ClassUpWet v3, and <=3yo y_signals p9 gate.
Read-only on upstream. Point-in-time inputs only: LAG = previous race official moisture, S2 = v2 stage2 (1R-anchored) / stage1, yhat = prevday band."""
import json, numpy as np, pandas as pd
from collections import defaultdict
MY = "/home/workdir/banma-hyo/validations/gate_lag_s2_20261220"
SRC = "/home/workdir/banma-hyo/validations/high_moisture_3pct_analysis_20261220/work"
YH = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220/work"
DS = "/home/workdir/banma-hyo/data/banei_dataset_2023_20261214"

rt = pd.read_csv(f"{SRC}/race_table.csv")
hr = pd.read_csv(f"{SRC}/horse_ranks.csv")
z = np.load(f"{YH}/y_walk_ext_20261221.npz", allow_pickle=True)
s2 = pd.DataFrame({"rid": z["rid"], "S2_raw": z["S2_raw"]}).drop_duplicates("rid")
rt = rt.merge(s2, on="rid", how="left")
rt["no"] = rt.rid.str[-2:].astype(int)

pay = defaultdict(dict)
lp = pd.read_csv(f"{DS}/labels_trifecta_payouts_kitformat.csv")
for _, r in lp.iterrows():
    cs = frozenset(int(x) for x in str(r["combo_set"]).split("-")); pay[r["rid"]][cs] = pay[r["rid"]].get(cs, 0) + int(r["yen_per_100"])

# rank tables -> top3 box
def boxes_from_rank(col):
    sub = hr.dropna(subset=[col]).sort_values(["rid", col])
    out = {}
    for rid, g in sub.groupby("rid", sort=False):
        out[rid] = "-".join(str(int(x)) for x in sorted(g.no.head(3)))
    return out
RB = {c: boxes_from_rank(c) for c in ["prod_rank", "rank_prod_nocu", "rank_heavy", "rank_heavy_nocu", "rank_rain", "rank_rain_nocu",
                                      "rank_normal", "rank_normal_nocu", "rank_w0", "rank_w0.25", "rank_w0.5"]}

fin = lambda v: v is not None and np.isfinite(v)

def first(*vals):
    for v in vals:
        if fin(v): return float(v)
    return np.nan

def mx(*vals):
    xs = [float(v) for v in vals if fin(v)]
    return max(xs) if xs else np.nan

# ---- gate definitions: each returns the band value used by a logic
def g_prod_classup(r): return r.yhat
def g_A(r): return first(r.LAG, r.S2_raw, r.yhat)          # LAG -> S2 -> yhat
def g_B(r): return first(r.S2_raw, r.yhat)                 # S2 -> yhat
def g_B_eff(r): return first(r.S2_eff, r.yhat)             # S2_eff (falls back to LAG when S2 missing) -> yhat
def g_maxYS(r): return mx(r.yhat, r.S2_raw)
def g_maxYLS(r): return mx(r.yhat, r.LAG, r.S2_raw)
def hi_override(thr, use_lag=True, use_s2=True, prio=True):
    def f(r):
        c = []
        if use_lag and fin(r.LAG) and r.LAG >= thr: c.append(r.LAG)
        if use_s2 and fin(r.S2_raw) and r.S2_raw >= thr: c.append(r.S2_raw)
        if c: return float(c[0] if prio else max(c))
        return r.yhat
    return f

GATES = {
    "prod": g_prod_classup,
    "A_LAG>S2>yhat": g_A,
    "B_S2>yhat": g_B,
    "B_S2eff>yhat": g_B_eff,
    "C_max(yhat,S2)": g_maxYS,
    "C_max(yhat,LAG,S2)": g_maxYLS,
    "C_hi3.0_LAG>S2": hi_override(3.0),
    "C_hi2.7_LAG>S2": hi_override(2.7),
    "C_hi3.0_S2only": hi_override(3.0, use_lag=False),
    "C_hi2.7_S2only": hi_override(2.7, use_lag=False),
    "C_hi3.0_LAGonly": hi_override(3.0, use_s2=False),
    "C_hi2.7_LAGonly": hi_override(2.7, use_s2=False),
}

# ---- y_signals gate variants: return component 'normal'/'rain'/'heavy'
def y_prod(r):
    if fin(r.S2_eff) and r.S2_eff >= 3.0: return "heavy"
    if fin(r.LAG) and r.LAG >= 1.8: return "rain"
    return "normal"
def y_single(gf):
    def f(r):
        m = gf(r)
        if fin(m) and m >= 3.0: return "heavy"
        if fin(m) and m >= 1.8: return "rain"
        return "normal"
    return f
def y_heavy_if(cond):
    """keep production rain rule (LAG>=1.8); heavy if production heavy or cond."""
    def f(r):
        base = y_prod(r)
        if base == "heavy" or cond(r): return "heavy"
        return base
    return f
YGATES = {
    "prod": y_prod,
    "A_single_LAG>S2>yhat": y_single(g_A),
    "B_single_S2>yhat": y_single(g_B),
    "C_single_max(yhat,LAG,S2)": y_single(g_maxYLS),
    "C_heavy_add_LAG>=3.0": y_heavy_if(lambda r: fin(r.LAG) and r.LAG >= 3.0),
    "C_heavy_add_yhat>=3.0": y_heavy_if(lambda r: fin(r.yhat) and r.yhat >= 3.0),
    "C_heavy_LAG>=3.0_only(no S2)": lambda r: ("heavy" if fin(r.LAG) and r.LAG >= 3.0 else ("rain" if fin(r.LAG) and r.LAG >= 1.8 else "normal")),
}

def y_box(rid, comp, cu):
    col = {"heavy": "rank_heavy", "rain": "rank_rain", "normal": "rank_normal"}[comp] + ("" if cu else "_nocu")
    return RB[col][rid]

def o_w(m):
    if not fin(m): return 0.0
    return 0.5 if m >= 2.5 else (0.25 if m >= 1.8 else 0.0)

def score_box(rid, box, top3):
    if not isinstance(top3, str) or not isinstance(box, str): return None, None
    b = frozenset(int(x) for x in box.split("-")); t = frozenset(int(x) for x in top3.split("-"))
    p = int(pay[rid].get(b, 0))
    return int(b == t and len(t) == 3), p

rows = []
variants = []
# classup-only changes (a3, a4), y unchanged
for gname in GATES:
    for tgt in (["a3"], ["a4"], ["a3", "a4"]):
        variants.append(dict(name=f"{'+'.join(tgt)}:{gname}", a3=gname if "a3" in tgt else "prod", a4=gname if "a4" in tgt else "prod", y="prod"))
# y_signals changes alone
for yn in YGATES:
    if yn != "prod": variants.append(dict(name=f"y:{yn}", a3="prod", a4="prod", y=yn))
# simultaneous: classups A/B/C with y A/B
for gname in ["A_LAG>S2>yhat", "B_S2>yhat", "C_max(yhat,LAG,S2)", "C_hi3.0_LAG>S2", "C_hi2.7_LAG>S2"]:
    variants.append(dict(name=f"a3+a4:{gname} | y:prod", a3=gname, a4=gname, y="prod"))
    for yn in ["A_single_LAG>S2>yhat", "B_single_S2>yhat", "C_heavy_add_LAG>=3.0"]:
        variants.append(dict(name=f"a3+a4:{gname} | y:{yn}", a3=gname, a4=gname, y=yn))
# dedupe
seen = set(); V = []
for v in variants:
    k = (v["a3"], v["a4"], v["y"])
    if k in seen: continue
    seen.add(k); V.append(v)

out = []
detail = {}
for v in V:
    recs = []
    for r in rt.itertuples():
        if r.period not in ("sel", "con"): continue
        if r.layer == "Y":
            m3 = GATES[v["a3"]](r)
            cu = bool(fin(m3) and m3 >= 2.7)
            comp = YGATES[v["y"]](r)
            box = y_box(r.rid, comp, cu)
            gate_hi = (fin(m3) and m3 >= 3.0) or comp == "heavy"
        elif r.layer == "O_normal":
            m4 = GATES[v["a4"]](r)
            w = o_w(m4)
            box = RB[{0.0: "rank_w0", 0.25: "rank_w0.25", 0.5: "rank_w0.5"}[w]][r.rid]
            gate_hi = fin(m4) and m4 >= 3.0
        else:
            box = r.box_prod; gate_hi = False
        hit, p = score_box(r.rid, box, r.top3)
        recs.append(dict(rid=r.rid, period=r.period, layer=r.layer, official=r.official, box=box, hit=hit, pay=p, gate_hi=gate_hi, box_prod=r.box_prod))
    d = pd.DataFrame(recs); detail[v["name"]] = d
    row = dict(variant=v["name"], a3=v["a3"], a4=v["a4"], y=v["y"])
    for per in ("sel", "con"):
        q = d[d.period == per]
        row[f"{per}_total"] = int(q.hit.sum()); row[f"{per}_roi"] = round(q.pay.sum() / len(q) / 6, 2)
        for L in ("Y", "O_normal", "O_graded"):
            ql = q[q.layer == L]
            row[f"{per}_{L}"] = int(ql.hit.sum()); row[f"{per}_{L}_n"] = len(ql)
            row[f"{per}_{L}_roi"] = round(ql.pay.sum() / len(ql) / 6, 2) if len(ql) else None
        h = q[q.official >= 3.0]
        row[f"{per}_ge3_n"] = len(h); row[f"{per}_ge3_hits"] = int(h.hit.sum())
        for L in ("Y", "O_normal"):
            hl = h[h.layer == L]; row[f"{per}_ge3_{L}_hits"] = int(hl.hit.sum()); row[f"{per}_ge3_{L}_n"] = len(hl)
        row[f"{per}_ge3_captured"] = int(h.gate_hi.sum())
        row[f"{per}_box_changed"] = int((q.box != q.box_prod).sum())
    out.append(row)

res = pd.DataFrame(out)
# baseline check
b = res[res.variant == "a3:prod"].iloc[0]
print("baseline sel", b.sel_total, "con", b.con_total)
# check reproduction of box_prod
d0 = detail["a3:prod"]
print("baseline box mismatch vs box_prod:", int((d0.box != d0.box_prod).sum()))
res.to_csv(f"{MY}/outputs/backtest_variants.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200); pd.set_option("display.max_colwidth", 60)
print(res[["variant", "sel_total", "sel_Y", "sel_O_normal", "sel_O_graded", "con_total", "con_Y", "con_O_normal", "con_O_graded", "con_roi", "sel_ge3_hits", "con_ge3_hits", "con_box_changed"]].to_string())
import pickle
pickle.dump(detail, open(f"{MY}/work/detail.pkl", "wb"))
rt.to_csv(f"{MY}/work/race_table_with_s2raw.csv", index=False)
