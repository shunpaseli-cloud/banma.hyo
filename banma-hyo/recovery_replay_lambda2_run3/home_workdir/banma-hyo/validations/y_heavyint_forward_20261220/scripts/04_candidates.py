#!/usr/bin/env python3
"""All 144 Y_H OAT trials x bases: per-race boxes/hits/pays for sel/con/recent/12-19; pre-registration on 2023-24. Read-only."""
import sys, json, hashlib
sys.path.insert(0, "/home/workdir/banma-hyo/validations/y_heavyint_forward_20261220/scripts")
from importlib import import_module
E = import_module("03_eval_lib")
import numpy as np, pandas as pd

MY = E.MY
trials = pd.read_csv("/home/workdir/banma-hyo/validations/v3_weight_sweep_20261213/outputs/all_trials_REFERENCE_con_included.csv")
yh = trials[trials.family == "F4_coef_OAT_Y_H"].copy()
yh["p"] = yh.params.apply(json.loads)
TOP10 = [625, 628, 651, 656, 657, 658, 678, 679, 688, 689]
assert sorted(yh[yh.con_total == 258]["order"].tolist()) == TOP10

def stats(df):
    n = len(df); h = int(df.hit.sum()); p = int(df.pay.sum()); roi = p / (n * 600) * 100 if n else 0.0
    pays = sorted(df.pay[df.pay > 0].tolist(), reverse=True)
    return dict(races=n, hits=h, hit_rate_pct=round(h / n * 100, 4) if n else 0.0, pay=p, roi_pct=round(roi, 4),
                roi_excl_top1_pct=round((p - sum(pays[:1])) / (n * 600) * 100, 4) if n else 0.0,
                roi_excl_top3_pct=round((p - sum(pays[:3])) / (n * 600) * 100, 4) if n else 0.0,
                composite=round(h + 0.5 * roi, 4),
                layers={L: int(df[df.layer == L].hit.sum()) for L in ("Y", "O_normal", "O_graded")},
                layer_races={L: int((df.layer == L).sum()) for L in ("Y", "O_normal", "O_graded")})

PER = {"selection": ("2023-01-01", "2024-12-31"), "confirmation": ("2025-01-01", "2026-11-07"),
       "recent_1108_1214": ("2026-11-08", "2026-12-14"), "recent_1121_1214": ("2026-11-21", "2026-12-14"),
       "new_1219": ("2026-12-19", "2026-12-19")}
def per(df, nm):
    a, b = PER[nm]; return df[(df.date >= a) & (df.date <= b)]

frames = {}
cand_rows = []
for base in E.BASES:
    parts = []
    b0 = pd.DataFrame(E.eval_base(base, rids=E.ALLR)); b0["cand"] = "BASE"; parts.append(b0)
    for _, t in yh.iterrows():
        k = int(t.p["k"]); m = float(t.p["m"])
        d = pd.DataFrame(E.eval_base(base, k=k, m=m, rids=E.ALLR)); d["cand"] = f"#{int(t.order)}"; parts.append(d)
    F = pd.concat(parts, ignore_index=True); F["base"] = base
    frames[base] = F
    bb = b0.set_index("rid")
    for c, g in F.groupby("cand"):
        g = g.set_index("rid")
        row = dict(base=base, cand=c)
        for nm in PER:
            s = stats(per(g.reset_index(), nm)); row[nm] = s
        for nm in PER:
            gg = per(g.reset_index(), nm).set_index("rid"); bbp = per(bb.reset_index(), nm)
            row[nm + "_box_changed_vs_base"] = int(sum(gg.loc[r, "box"] != b for r, b in zip(bbp.rid, bbp.box)))
        cand_rows.append(row)
    print(base, "done", flush=True)

ALLF = pd.concat(frames.values(), ignore_index=True)
ALLF.to_csv(f"{MY}/outputs/per_race_all_candidates.csv", index=False)

# reproduction of original sweep: v3 base, con_total and sel_total for each trial
rep = []
for _, t in yh.iterrows():
    r = [x for x in cand_rows if x["base"] == "v3" and x["cand"] == f"#{int(t.order)}"][0]
    rep.append(dict(order=int(t.order), sweep_con=int(t.con_total), mine_con=r["confirmation"]["hits"], sweep_sel=int(t.sel_total_hits), mine_sel=r["selection"]["hits"],
                    sweep_roi=round(float(t.con_roi_pct), 4), mine_roi=r["confirmation"]["roi_pct"], sweep_changed=int(t.races_result_changed)))
rep = pd.DataFrame(rep)
repro = dict(n=len(rep), con_mismatch=int((rep.sweep_con != rep.mine_con).sum()), sel_mismatch=int((rep.sweep_sel != rep.mine_sel).sum()),
             roi_maxdiff=float((rep.sweep_roi - rep.mine_roi).abs().max()))
print("REPRO", repro)
rep.to_csv(f"{MY}/outputs/repro_vs_sweep_YH144.csv", index=False)

# candidate table
tab = []
for r in cand_rows:
    row = dict(base=r["base"], cand=r["cand"])
    if r["cand"] != "BASE":
        t = yh[yh.order == int(r["cand"][1:])].iloc[0]
        row.update(feat=t.p["feat"], k=int(t.p["k"]), m=float(t.p["m"]), posthoc_top10=int(t.order) in TOP10)
    for nm in PER:
        s = r[nm]
        row.update({f"{nm}_hits": s["hits"], f"{nm}_Y": s["layers"]["Y"], f"{nm}_roi": s["roi_pct"], f"{nm}_comp": s["composite"],
                    f"{nm}_top1ex": s["roi_excl_top1_pct"], f"{nm}_top3ex": s["roi_excl_top3_pct"], f"{nm}_chg": r[nm + "_box_changed_vs_base"]})
    tab.append(row)
tab = pd.DataFrame(tab)
tab.to_csv(f"{MY}/outputs/candidates_table.csv", index=False)

# ---- pre-registration on selection window (2023-24) only ----
prereg = {}
for base in E.BASES:
    t = tab[(tab.base == base)]
    cands = t[t.cand != "BASE"]
    pool144 = cands
    pool10 = cands[cands.posthoc_top10]
    res = {}
    for pool_name, pool in (("all_144_YH", pool144), ("posthoc_top10", pool10)):
        res[pool_name] = {}
        for crit, col in (("composite_max", "selection_comp"), ("roi_max", "selection_roi"), ("hits_max", "selection_hits")):
            best = pool[col].max()
            winners = sorted(pool[pool[col] == best].cand.tolist(), key=lambda s: int(s[1:]))
            res[pool_name][crit] = dict(value=float(best), winners=winners, n_tied=len(winners),
                                        base_value=float(t[t.cand == "BASE"][col].iloc[0]))
        res[pool_name]["selection_distinct_outcomes"] = int(pool[["selection_hits", "selection_roi"]].drop_duplicates().shape[0])
        res[pool_name]["selection_box_changed_counts"] = {c: int(v) for c, v in zip(pool.cand, pool.selection_chg)}
    prereg[base] = res
json.dump(dict(reproduction_vs_sweep=repro, preregistration=prereg, top10=TOP10), open(f"{MY}/outputs/preregistration_selection.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(prereg, ensure_ascii=False, indent=1)[:6000])
