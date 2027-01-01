#!/usr/bin/env python3
import json, sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-hyo/validations/roi_filter_selpick_20261220/scripts")
import importlib.util
spec = importlib.util.spec_from_file_location("f2", "/home/workdir/banma-hyo/validations/roi_filter_selpick_20261220/scripts/02_filters.py")
f2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(f2)
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
W = f2.W
d = f2.df.sort_values(["date", "race_no"]).reset_index(drop=True)
bt = pd.read_csv(f"{W}/outputs/bets_all_candidates.csv")
assert (bt.rid == d.rid).all()
cand = json.load(open(f"{W}/outputs/candidates_all.json"))
leak = json.load(open(f"{W}/outputs/leak_check.json"))
base_chk = json.load(open(f"{W}/outputs/baseline_check.json"))
LAYJ = {"Y": "<=3歳", "O_normal": ">=4歳平場", "O_graded": "重賞"}
BANDJ = {"ge50": "購入率50%以上", "25to50": "購入率25〜50%", "10to25": "購入率10〜25%"}
summary = dict(baseline_check=base_chk, leak_check=leak, preregistration=json.load(open(f"{W}/scripts/preregistration.json")), bases={})
chart = {}
for base in ("A", "B"):
    R = cand[base]["results"]; Wn = cand[base]["winners"]
    bets = {nm: bt[f"{base}|{nm}"].to_numpy(bool) for nm in R}
    ones = np.ones(len(d), bool)
    show = [("BASE_all", "土台（全R購入）")]
    for nm in ("C_layer80", "C_cell80", "C_cell100", "C_cellm80"): show.append((nm, "12/1 C系統移植"))
    for bn in BANDS_ := ("ge50", "25to50", "10to25"):
        show.append((Wn[bn]["by_roi"], f"事前登録勝者・{BANDJ[bn]}（選定ROI最大）"))
        if Wn[bn]["by_composite"] != Wn[bn]["by_roi"]:
            show.append((Wn[bn]["by_composite"], f"事前登録副次・{BANDJ[bn]}（選定合成最大）"))
    # post-hoc: best confirm ROI per band defined on confirm purchase rate, bets>=30
    posthoc = {}
    for bn, (lo, hi) in f2.BANDS.items():
        el = [nm for nm, r in R.items() if lo <= r["con"]["purchase_rate"] < hi and r["con"]["bets"] >= 30]
        posthoc[bn] = sorted(el, key=lambda nm: (-R[nm]["con"]["roi"], nm))[0]
    el = [nm for nm, r in R.items() if r["con"]["bets"] >= 30]
    posthoc["any"] = sorted(el, key=lambda nm: (-R[nm]["con"]["roi"], nm))[0]
    for bn, nm in posthoc.items():
        show.append((nm, f"事後最良（post-hoc）・確認期間ROI最大・{BANDJ.get(bn, '全候補')}"))
    entries = []
    seen = set()
    for nm, role in show:
        e = dict(name=nm, role=role, family=R[nm]["family"])
        for p in f2.PER:
            s = dict(R[nm][p])
            s["layers"] = {L: f2.stats(d, base, bets[nm], p, L) for L in ("Y", "O_normal", "O_graded")}
            if nm != "BASE_all": s["bootstrap_vs_base"] = f2.boot(d, base, ones, bets[nm], p)
            e[p] = s
        entries.append(e)
    # all candidates table
    table = []
    for nm, r in R.items():
        table.append(dict(name=nm, family=r["family"], sel_rate=r["sel"]["purchase_rate"], sel_roi=r["sel"]["roi"], sel_hits=r["sel"]["hits"],
                          con_rate=r["con"]["purchase_rate"], con_bets=r["con"]["bets"], con_hits=r["con"]["hits"], con_roi=r["con"]["roi"],
                          con_roi_ex_top1=r["con"]["roi_ex_top1"], con_roi_ex_top3=r["con"]["roi_ex_top3"],
                          rec_bets=r["rec"]["bets"], rec_hits=r["rec"]["hits"], rec_roi=r["rec"]["roi"], rec_roi_ex_top1=r["rec"]["roi_ex_top1"],
                          rec2_bets=r["rec2"]["bets"], rec2_hits=r["rec2"]["hits"], rec2_roi=r["rec2"]["roi"]))
    pd.DataFrame(table).sort_values("sel_roi", ascending=False).to_csv(f"{W}/outputs/candidates_table_base{base}.csv", index=False)
    summary["bases"][base] = dict(winners_preregistered=Wn, posthoc_best_confirm=posthoc, entries=entries, n_candidates=len(R))
    chart[base] = table
json.dump(summary, open(f"{W}/outputs/summary.json", "w"), indent=1, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))

plt.rcParams["font.family"] = "Noto Serif CJK JP"
fig, axes = plt.subplots(2, 3, figsize=(17, 9.5))
cols = [("con_roi", "確認期間 2025-01-01〜2026-11-07 ROI"), ("rec_roi", "直近 2026-11-08〜12-14 ROI"), ("rec_roi_ex_top1", "直近 11/08〜12/14 トップ1的中除外ROI")]
for i, base in enumerate(("A", "B")):
    t = pd.DataFrame(chart[base]); ent = summary["bases"][base]
    pre = {v["by_roi"] for v in ent["winners_preregistered"].values() if v}
    post = set(ent["posthoc_best_confirm"].values())
    for j, (col, title) in enumerate(cols):
        ax = axes[i, j]
        ax.scatter(t.con_rate * 100, t[col], s=14, c="#8a8178", alpha=0.55, label="全候補")
        for nm in pre:
            r = t[t.name == nm].iloc[0]; ax.scatter(r.con_rate * 100, r[col], s=90, marker="*", c="#D85A2A", zorder=5)
            ax.annotate(nm, (r.con_rate * 100, r[col]), fontsize=7, xytext=(3, 4), textcoords="offset points")
        for nm in post:
            r = t[t.name == nm].iloc[0]; ax.scatter(r.con_rate * 100, r[col], s=60, marker="D", facecolors="none", edgecolors="#221E18", zorder=4)
        b = t[t.name == "BASE_all"].iloc[0]
        ax.scatter(100, b[col], s=70, marker="s", c="#1f4e79", zorder=5, label="土台（全R）")
        ax.axhline(100, color="gray", lw=0.8, ls="--")
        ax.set_title(f"土台{'A: SEL_PICK' if base=='A' else 'B: SEL_PICK S2なし'} / {title}", fontsize=10)
        ax.set_xlabel("確認期間の購入率 (%)"); ax.set_ylabel("ROI (%)")
        ax.set_facecolor("#F3EEE4")
fig.suptitle("見送り・絞り込み候補: 購入率 vs ROI（★=事前登録勝者、◇=事後最良、破線=100%）", fontsize=12)
fig.tight_layout()
fig.savefig(f"{W}/outputs/roi_filter_chart.png", dpi=130, facecolor="#F3EEE4")
print("ok")
