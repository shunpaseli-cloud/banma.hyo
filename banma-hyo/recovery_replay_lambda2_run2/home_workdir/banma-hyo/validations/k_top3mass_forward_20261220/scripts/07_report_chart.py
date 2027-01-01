#!/usr/bin/env python3
"""07: chart, summary.json, report.md, protected_after.txt for K_top3mass_q60_all forward validation."""
import json, hashlib, subprocess, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

MY = "/home/workdir/banma-hyo/validations/k_top3mass_forward_20261220"; W = f"{MY}/work"; OUT = f"{MY}/outputs"
R = json.load(open(f"{W}/forward_rolling_results.json"))
O5 = json.load(open(f"{W}/walk_O_and_bases_info.json"))
YW = json.load(open(f"{W}/y_walk_info_ext.json"))
fp = f"{OUT}/forward_picks_20261220_1221.json"
sha_fp = hashlib.sha256(open(fp, "rb").read()).hexdigest()
assert sha_fp == R["forward_picks_sha256"]

prot = ["/workspace/banma_exp_age3_heavy_prevday/repo/frontend/src/data/learned_model.json",
        "/workspace/banma_exp_age3_heavy_prevday/repo/frontend/src/data/learned_model_y_signals_p9.json",
        "/workspace/banma_exp_age3_heavy_prevday/repo/frontend/src/data/learned_model_rain.json",
        "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/learned_model.json",
        "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/learned_model_y_signals_p9.json",
        "/home/workdir/banma-hyo/validations/sel_pick_deploy_20261217/repo/frontend/src/data/learned_model_rain.json"]
after = subprocess.run(["sha256sum"] + prot, capture_output=True, text=True).stdout
open(f"{OUT}/protected_after.txt", "w").write(after)
before = open(f"{OUT}/protected_before.txt").read()
prot_same = after.strip() == before.strip()

DIRT, CREAM, RUST, INK = "#16130F", "#F3EEE4", "#D85A2A", "#221E18"
font_manager.fontManager.addfont("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
plt.rcParams["font.family"] = "Noto Sans CJK JP"
fig, axes = plt.subplots(2, 2, figsize=(16, 10), facecolor=CREAM)
for ax in axes.flat: ax.set_facecolor(CREAM); ax.tick_params(colors=INK); [s.set_color(INK) for s in ax.spines.values()]
# 1 monthly diff
ax = axes[0, 0]
for b, col, off in (("A", RUST, -0.2), ("B", INK, 0.2)):
    xs = R["stability"][b]["month"]; x = np.arange(len(xs))
    ax.bar(x + off, [v["roi_diff_pt"] for v in xs], width=0.4, color=col, label=f"土台{b} K − 全レース")
labs = [v["period"][2:] for v in R["stability"]["A"]["month"]]
ax.set_xticks(np.arange(len(labs))); ax.set_xticklabels(labs, rotation=60, fontsize=8)
ax.axhline(0, color=INK, lw=0.8); ax.set_title("月別 ROI差（K_top3mass_q60_all − 全レース購入, pt）", color=INK); ax.legend()
# 2 quarterly ROI
ax = axes[0, 1]
xs = R["stability"]["A"]["quarter"]; x = np.arange(len(xs))
ax.plot(x, [v["roi_all"] for v in xs], "o-", color=INK, label="土台A 全レース")
ax.plot(x, [v["roi"] for v in xs], "o-", color=RUST, label="土台A K 固定q60")
ax.plot(x, [v["exp_roi"] for v in xs], "s--", color="#8A6A3B", label="土台A K 拡張窓q60")
bs = R["stability"]["B"]["quarter"]
ax.plot(x, [v["roi"] for v in bs], "^-.", color="#3B6E8A", label="土台B K 固定q60")
ax.axhline(100, color="grey", lw=0.8, ls=":")
ax.set_xticks(x); ax.set_xticklabels([v["period"] for v in xs]); ax.set_ylabel("ROI %"); ax.set_title("四半期別 ROI", color=INK); ax.legend(fontsize=8)
# 3 cumulative diff post-selection
import pandas as pd
F = pd.read_csv(f"{OUT}/races_flags_forward.csv"); F = F[(F.date >= "2025-01-01") & (F.date <= "2026-12-19")]
ax = axes[1, 0]
for b, col in (("A", RUST), ("B", INK)):
    g = F.groupby("date").apply(lambda d: pd.Series(dict(n=len(d), pa=d[f"pay_{b}"].sum(), nb=d[f"K_fixed_{b}"].sum(), pk=(d[f"pay_{b}"] * d[f"K_fixed_{b}"]).sum())), include_groups=False).cumsum()
    ax.plot(pd.to_datetime(g.index), g.pk / (g.nb * 600) * 100 - g.pa / (g.n * 600) * 100, color=col, label=f"土台{b}")
ax.axhline(0, color="grey", lw=0.8); ax.set_title("2025-01以降の累積ROI差（K − 全レース, pt）", color=INK); ax.legend(); ax.tick_params(axis="x", rotation=30)
# 4 period summary bars
ax = axes[1, 1]
P = [("sel", "選定\n23-24"), ("con", "確認\n25/01-26/11/07"), ("rec", "直近\n11/08-12/14"), ("fwd_1219", "新規\n12/19"), ("post_sel_to_1219", "選定後\n〜12/19")]
x = np.arange(len(P)); w = 0.2
for k, (b, kind, col, lab) in enumerate([("A", "all", "#B8AD9C", "A 全レース"), ("A", "K", RUST, "A K"), ("B", "all", "#7A7268", "B 全レース"), ("B", "K", INK, "B K")]):
    vals = [R["periods_fixed_thr"][b][p][kind]["roi_all" if kind == "all" else "roi"] for p, _ in P]
    ax.bar(x + (k - 1.5) * w, vals, width=w, color=col, label=lab)
    for xi, v in zip(x + (k - 1.5) * w, vals): ax.text(xi, v + 1, f"{v:.0f}", ha="center", fontsize=7, color=INK)
ax.axhline(100, color="grey", lw=0.8, ls=":"); ax.set_xticks(x); ax.set_xticklabels([l for _, l in P]); ax.set_ylabel("ROI %")
ax.set_title("期間別 ROI（12/19は1日12Rのみ）", color=INK); ax.legend(fontsize=8, ncol=2)
fig.suptitle("K_top3mass_q60_all 前向き検証（ばん馬表）", color=INK, fontsize=15)
fig.tight_layout(); fig.savefig(f"{OUT}/k_top3mass_forward_chart.png", dpi=110, facecolor=CREAM)

summary = dict(task="K_top3mass_q60_all forward validation", reproduction=R["reproduction"], fixed_thresholds_2023_24=R["fixed_thresholds_2023_24"],
               upstream_checks=dict(y_walk_ext=YW, y_ext_vs_1214=O5["y_ext_vs_1214_npz"], o_walk_ext=O5["o_walk_ext"], consts=O5["consts"],
                                    yhat_new=O5["yhat_new"], forecast_moisture_pct=O5["forecast_moisture_pct"], payouts_1219=O5["payouts_1219"]),
               periods_fixed_thr=R["periods_fixed_thr"], detail_1219=R["detail_1219"], R10_deadheat=R["R10_deadheat"],
               rolling_compare=R["rolling_compare"], expanding_thresholds_by_month=R["expanding_thresholds_by_month"],
               stability=R["stability"], bootstrap=R["bootstrap"], leak_check=R["leak_check"],
               forward_summary=R["forward_summary"], forward_picks_sha256=sha_fp, variant_box_diff=R["variant_box_diff"],
               protected_identical=prot_same,
               caveats=["公式実測含水率は発走前公表時点の要確認", "土台Aは≤3歳でS2≥3.0使用（既存仕様）。12/19〜12/21はS2未記録でLAG代用（<3.0%）のため非発動",
                        "12/20 R02以降・12/21 の特徴量の直前レース水分は未確定のため既定値1.6%のまま（予報値への差替えはN/Rモデル選択のみ）",
                        "新規未見は12/19の1日12Rのみで統計的検出力はほぼない"])
json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=1, ensure_ascii=False)
print("protected_identical", prot_same); print(after)
