#!/usr/bin/env python3
"""Detailed stats, bootstrap CI, layer tables, per-race diffs, leak check for Y_H variants. Read-only."""
import sys, os, json, time, hashlib
from collections import defaultdict
os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, "/workspace/banma_heavy_track/explore_loop_20261201/scripts")
import numpy as np, pandas as pd
import engine_base as B

MY = "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220"
STAKE = 600; SEED = 20261206
TOP10 = ["#625", "#628", "#651", "#656", "#657", "#658", "#678", "#679", "#688", "#689"]
PER = {"selection": ("2023-01-01", "2024-12-31"), "confirmation": ("2025-01-01", "2026-11-07"),
       "recent_1108_1214": ("2026-11-08", "2026-12-14"), "recent_1121_1214": ("2026-11-21", "2026-12-14"),
       "new_1219": ("2026-12-19", "2026-12-19")}
d = pd.read_csv(f"{MY}/outputs/per_race_all_candidates.csv", dtype={"box": str})
d["box"] = d.box.fillna("")

def stats(df):
    n = len(df); h = int(df.hit.sum()); p = int(df.pay.sum()); roi = p / (n * STAKE) * 100 if n else 0.0
    pays = sorted(df.pay[df.pay > 0].tolist(), reverse=True)
    return dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 4) if n else 0.0, pay=p, roi_pct=round(roi, 4),
                roi_excl_top1_pct=round((p - sum(pays[:1])) / (n * STAKE) * 100, 4) if n else 0.0,
                roi_excl_top3_pct=round((p - sum(pays[:3])) / (n * STAKE) * 100, 4) if n else 0.0,
                composite=round(h + 0.5 * roi, 4), top_payouts=pays[:3],
                layers={L: dict(races=int((df.layer == L).sum()), hits=int(df[df.layer == L].hit.sum()),
                                roi_pct=round(df[df.layer == L].pay.sum() / max((df.layer == L).sum(), 1) / STAKE * 100, 4)) for L in ("Y", "O_normal", "O_graded")})

def boot(a, b, seed=SEED, nb=1000):
    days = sorted(set(a.date)); di = {x: k for k, x in enumerate(days)}
    G = np.zeros((len(days), 5))
    for dt, h, p in zip(a.date, a.hit, a.pay): G[di[dt]] += (1, h, 0, p, 0)
    for dt, h, p in zip(b.date, b.hit, b.pay): G[di[dt]] += (0, 0, h, 0, p)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(G), (nb, len(G))); S = G[idx].sum(1)
    dh = S[:, 2] - S[:, 1]; droi = (S[:, 4] - S[:, 3]) / (S[:, 0] * STAKE) * 100
    return dict(days=len(days), diff_hits=int(b.hit.sum() - a.hit.sum()),
                diff_hits_ci95=[float(np.percentile(dh, 2.5)), float(np.percentile(dh, 97.5))],
                p_one_sided_improve=float((dh <= 0).mean()),
                diff_roi_pt=round(float((b.pay.sum() - a.pay.sum()) / (len(a) * STAKE) * 100), 4),
                diff_roi_ci95=[round(float(np.percentile(droi, 2.5)), 4), round(float(np.percentile(droi, 97.5)), 4)])

res = {}; diffs = []
for base in d.base.unique():
    s = d[d.base == base]
    B0 = s[s.cand == "BASE"].set_index("rid")
    res[base] = {}
    for c in ["BASE"] + TOP10 + sorted(set(s.cand) - set(TOP10) - {"BASE"}, key=lambda x: int(x[1:])):
        g = s[s.cand == c].set_index("rid")
        e = {}
        for nm, (a, b) in PER.items():
            gg = g[(g.date >= a) & (g.date <= b)]; bb = B0[(B0.date >= a) & (B0.date <= b)]
            st = stats(gg)
            ch = gg[(gg.box != bb.box)]
            st["box_changed_vs_base"] = int(len(ch))
            st["outcome_changed_vs_base"] = int(((ch.hit != bb.loc[ch.index, "hit"]) | (ch.pay != bb.loc[ch.index, "pay"])).sum())
            if c != "BASE" and nm in ("confirmation", "recent_1108_1214", "recent_1121_1214", "new_1219"):
                st["bootstrap_vs_base"] = boot(bb, gg)
            e[nm] = st
        res[base][c] = e
        if c in TOP10:
            ch = g[g.box != B0.box]
            for rid, r in ch.iterrows():
                diffs.append(dict(base=base, cand=c, rid=rid, date=r.date, layer=r.layer, box=r.box, base_box=B0.loc[rid, "box"],
                                  hit=int(r.hit), base_hit=int(B0.loc[rid, "hit"]), pay=int(r.pay), base_pay=int(B0.loc[rid, "pay"])))
pd.DataFrame(diffs).to_csv(f"{MY}/outputs/top10_box_changes_vs_base.csv", index=False)

# equivalence classes: candidates identical to #625 per race box over all periods, per base
equiv = {}
for base in d.base.unique():
    s = d[d.base == base]
    piv = s.pivot(index="rid", columns="cand", values="box")
    equiv[base] = {c: sorted([o for o in piv.columns if o != "BASE" and (piv[o] == piv[c]).all()], key=lambda x: int(x[1:])) for c in TOP10}
    equiv[base]["distinct_box_patterns_144"] = int(len({tuple(piv[c]) for c in piv.columns if c != "BASE"}))

# ---- 12/19 race detail ----
det = []
s19 = d[(d.date == "2026-12-19")]
for rid in sorted(s19.rid.unique()):
    row = dict(rid=rid)
    for base in ("v3", "SEL_PICK", "SEL_PICK_nos2"):
        q = s19[(s19.base == base)]
        row[base] = q[q.cand == "BASE"].box.iloc[0]
        row[base + "_hit"] = int(q[q.cand == "BASE"].hit.iloc[0]); row[base + "_pay"] = int(q[q.cand == "BASE"].pay.iloc[0])
        for c in TOP10: row[f"{base}|{c}"] = q[q.cand == c].box.iloc[0]
    row["layer"] = s19[s19.rid == rid].layer.iloc[0]
    det.append(row)
json.dump(det, open(f"{MY}/outputs/detail_20261219.json", "w"), indent=1, ensure_ascii=False)

json.dump(dict(results=res, equivalence=equiv), open(f"{MY}/work/detailed_results.json", "w"), indent=1, ensure_ascii=False)
for base in ("v3", "SEL_PICK", "SEL_PICK_nos2"):
    for c in ["BASE"] + TOP10:
        e = res[base][c]
        print(base, c, " | ".join(f"{nm}: {e[nm]['hits']} ({e[nm]['layers']['Y']['hits']}/{e[nm]['layers']['O_normal']['hits']}/{e[nm]['layers']['O_graded']['hits']}) roi {e[nm]['roi_pct']} t1 {e[nm]['roi_excl_top1_pct']} t3 {e[nm]['roi_excl_top3_pct']} comp {e[nm]['composite']} chg {e[nm]['box_changed_vs_base']}" for nm in PER))
        for nm in ("confirmation", "recent_1108_1214"):
            if "bootstrap_vs_base" in e[nm]: print("    boot", nm, e[nm]["bootstrap_vs_base"])
    print(base, "equiv #625:", equiv[base]["#625"], "distinct patterns", equiv[base]["distinct_box_patterns_144"])
print(pd.DataFrame(det).to_string())
