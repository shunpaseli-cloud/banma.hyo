#!/usr/bin/env python3
"""Selection-period (2023-24) evaluation and pre-registered winner choice. Also full per-race table for all periods."""
import sys, json, itertools
sys.path.insert(0, "/home/workdir/banma-hyo/validations/y_nos2_pit_alt_20261220/scripts")
from lib import *
import pandas as pd
MY = "/home/workdir/banma-hyo/validations/selpick_r_series_20261220/outputs"
PRE = json.load(open("preregistration.json"))
TAG = sys.argv[1] if len(sys.argv) > 1 else ""

D = Data()
Yref = np.load("/home/workdir/banma-hyo/validations/v3_replay_20261108_1214/outputs/y_data_and_raw_20261214.npz", allow_pickle=True)
def y_arrays(name):
    if name == "base": return D.N, D.R, D.H
    z = np.load(f"{MY}/yraw_{name}{TAG}.npz", allow_pickle=True)
    assert (z["rid"] == D.rid_y).all() and (z["u"] == D.u_y).all()
    return z["N"], z["R"], z["H"]
def y_raw(name, use_s2):
    N, Rr, H = y_arrays(name)
    raw = N.copy(); rc = (D.LAG >= 1.8) & np.isfinite(Rr); raw[rc] = Rr[rc]
    if use_s2:
        hc = (D.S2_eff >= 3.0) & np.isfinite(H); raw[hc] = H[hc]
    return raw
Ocache = {}
def set_O(name):
    if name not in Ocache:
        Ocache[name] = D.O_scores["O_H50"] if name == "O_base" else json.load(open(f"{MY}/oscores_{name}{TAG}.json"))
    D.O_scores["_cand"] = Ocache[name]

YC = ["base"] + PRE["Y_candidates"]; OC = ["O_base"] + PRE["O_candidates"]
allr = list(D.sel_rids) + list(D.con_rids) + list(D.new_rids)
recs = []
for s2 in (True, False):
    for yc in YC:
        raw = y_raw(yc, s2)
        for oc in OC:
            if yc != "base" and oc != "O_base": continue  # combos assembled later from sides
            set_O(oc)
            for row in evaluate(D, allr, raw, o_variant="_cand"):
                recs.append(dict(s2=s2, y=yc, o=oc, **row))
df = pd.DataFrame(recs)
# assemble combo grid: Y rows from (yc, O_base); O rows from (base, oc); graded from base
parts = []
for s2 in (True, False):
    for yc in YC:
        for oc in OC:
            if yc == "base" or oc == "O_base": continue
            a = df[(df.s2 == s2) & (df.y == yc) & (df.o == "O_base") & (df.layer != "O_normal")]
            b = df[(df.s2 == s2) & (df.y == "base") & (df.o == oc) & (df.layer == "O_normal")]
            c = pd.concat([a, b]).copy(); c["y"] = yc; c["o"] = oc; parts.append(c)
df = pd.concat([df] + parts, ignore_index=True)
df["model"] = df.y + "+" + df.o
df.to_csv(f"{MY}/per_race_all{TAG}.csv", index=False)

def stats(sub):
    n = len(sub); h = int(sub.hit.sum()); p = int(sub.pay.sum()); roi = p / (n * STAKE) * 100
    return dict(races=n, hits=h, roi=roi, comp=h + 0.5 * roi)
if TAG == "":
    sel = {}
    for s2 in (True, False):
        key = "S2on" if s2 else "S2off"; sel[key] = {}
        d = df[(df.s2 == s2) & (df.date <= "2024-12-31")]
        for m, g in d.groupby("model"):
            sel[key][m] = stats(g)
    def pick(tbl, axis):
        order = list(tbl)
        f = {"comp": lambda m: (tbl[m]["comp"], tbl[m]["hits"], tbl[m]["roi"]),
             "roi": lambda m: (tbl[m]["roi"], tbl[m]["hits"]),
             "hits": lambda m: (tbl[m]["hits"], tbl[m]["roi"])}[axis]
        best = max(order, key=lambda m: (tuple(round(x, 9) for x in f(m)), m in ("base+O_base",)))
        # prefer base on exact tie
        ties = [m for m in order if tuple(round(x, 9) for x in f(m)) == tuple(round(x, 9) for x in f(best))]
        return "base+O_base" if "base+O_base" in ties else best
    winners = {}
    for key in sel:
        tbl = sel[key]
        ys = {m: v for m, v in tbl.items() if m.endswith("+O_base")}
        os_ = {m: v for m, v in tbl.items() if m.startswith("base+")}
        winners[key] = {}
        for ax in ("comp", "roi", "hits"):
            by, bo = pick(ys, ax), pick(os_, ax)
            combo = by.split("+")[0] + "+" + bo.split("+")[1]
            winners[key][ax] = dict(best_Y_side=by, best_O_side=bo, combo=combo, overall_best=pick(tbl, ax))
    json.dump(dict(selection=sel, winners=winners), open(f"{MY}/selection.json", "w"), indent=1, ensure_ascii=False)
    for key in sel:
        print("==", key)
        for m, v in sorted(sel[key].items(), key=lambda kv: -kv[1]["comp"]):
            print(f"  {m:34s} hits={v['hits']:3d} roi={v['roi']:6.2f} comp={v['comp']:7.3f}")
        print(json.dumps(winners[key], ensure_ascii=False))
