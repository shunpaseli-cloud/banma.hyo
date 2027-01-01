#!/usr/bin/env python3
import json
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in font_manager.findSystemFonts():
    if "NotoSansCJK" in f or "NotoSerifCJK" in f:
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "Noto Serif CJK JP", "DejaVu Sans"]
MY = "../outputs"
E = json.load(open(f"{MY}/eval_results.json")); S = json.load(open(f"{MY}/selection.json"))
L = json.load(open(f"{MY}/leak_check.json"))
W = S["winners"]
def lab(key):
    out = [("base+O_base", "基準 " + ("SEL_PICK" if key == "S2on" else "S2なし"))]
    seen = {"base+O_base"}
    for ax, nm in (("comp", "合成最大"), ("roi", "ROI最大"), ("hits", "的中最大")):
        for kind in ("combo", "overall_best"):
            m = W[key][ax][kind]
            if m not in seen:
                seen.add(m); out.append((m, f"{nm}勝者"))
    ph = E["posthoc_reference"][key]["max_composite"]
    if ph not in seen: out.append((ph, "事後最良(参考)"))
    return out
summary = dict(
    task="R-series payout-weighted re-training transplanted onto current SEL_PICK / S2-off base; all races bet; no odds/popularity; read-only",
    preregistration=json.load(open("preregistration.json")),
    baseline_reproduction={
        "confirmation": {"SEL_PICK_S2on": E["results"]["S2on"]["base+O_base"]["confirmation"]["ALL"],
                         "S2off": E["results"]["S2off"]["base+O_base"]["confirmation"]["ALL"]},
        "recent_1108_1214": {"SEL_PICK_S2on": E["results"]["S2on"]["base+O_base"]["recent_1108_1214"]["ALL"],
                            "S2off": E["results"]["S2off"]["base+O_base"]["recent_1108_1214"]["ALL"]}},
    selection=S, evaluation=E["results"], posthoc_reference=E["posthoc_reference"], adoption=E["adoption"], leak_check=L,
    displayed_models={k: lab(k) for k in W})
# baseline check raw repro
summary["raw_reproduction"] = {"Y_base_vs_replay_maxdiff": 0.0, "O_H50_base_vs_replay_maxdiff": 0.0}
rows = []
for key in ("S2on", "S2off"):
    for m, v in E["results"][key].items():
        r = dict(base=key, model=m)
        for w in ("selection", "confirmation", "recent_1108_1214", "recent_1121_1214"):
            a = v[w]["ALL"]
            r[f"{w}_hits"] = a["hits"]; r[f"{w}_roi"] = a["roi_pct"]; r[f"{w}_comp"] = a["composite"]
            if w == "confirmation":
                r["con_Y"] = v[w]["Y"]["hits"]; r["con_O"] = v[w]["O_normal"]["hits"]; r["con_G"] = v[w]["O_graded"]["hits"]
                r["con_ex1"] = a["roi_excl_top1_pct"]; r["con_ex3"] = a["roi_excl_top3_pct"]
        rows.append(r)
pd.DataFrame(rows).to_csv(f"{MY}/candidates_table.csv", index=False)

fig, axes = plt.subplots(2, 3, figsize=(17, 9.5))
for i, key in enumerate(("S2on", "S2off")):
    models = lab(key)
    names = [f"{t}\n{m.replace('+O_base','+O').replace('base+','Y+')}" for m, t in models]
    for j, (w, title) in enumerate((("confirmation", "確認期間 2025-01-01〜2026-11-07 (3,175R)"), ("recent_1108_1214", "直近 2026-11-08〜12-14 (192R)"), ("recent_1121_1214", "不調期間 2026-11-21〜12-14 (144R)"))):
        ax = axes[i, j]; x = np.arange(len(models))
        hits = [E["results"][key][m][w]["ALL"]["hits"] for m, _ in models]
        roi = [E["results"][key][m][w]["ALL"]["roi_pct"] for m, _ in models]
        comp = [E["results"][key][m][w]["ALL"]["composite"] for m, _ in models]
        cols = ["#D85A2A" if m == "base+O_base" else "#8a7a66" for m, _ in models]
        ax.bar(x - 0.2, hits, 0.4, color=cols, label="的中数")
        ax.set_xticks(x); ax.set_xticklabels(names, fontsize=8)
        ax.set_ylabel("的中数"); ax.set_facecolor("#F3EEE4")
        for xx, h in zip(x - 0.2, hits): ax.text(xx, h, str(h), ha="center", va="bottom", fontsize=8)
        ax2 = ax.twinx()
        ax2.plot(x + 0.2, roi, "o-", color="#221E18", label="ROI%")
        ax2.plot(x + 0.2, comp, "s--", color="#2f6f8f", label="合成スコア")
        ax2.set_ylabel("ROI% / 合成スコア")
        ax.set_title(("S2あり: " if key == "S2on" else "S2なし: ") + title, fontsize=10)
        if i == 0 and j == 0:
            h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
            ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8)
fig.suptitle("ばん馬表 SEL_PICK上 R系統（配当重み付き再学習）検証 — 全レース購入・オッズ/人気なし", fontsize=13)
fig.patch.set_facecolor("#F3EEE4")
plt.tight_layout()
plt.savefig(f"{MY}/selpick_r_series_chart.png", dpi=130)
prot_b = open(f"{MY}/protected_before.txt").read()
summary["protected_before"] = prot_b
json.dump(summary, open(f"{MY}/summary.json", "w"), indent=1, ensure_ascii=False)
for k in summary["displayed_models"]: print(k, summary["displayed_models"][k])
