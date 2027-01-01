#!/usr/bin/env python3
import json, hashlib
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
W = "/home/workdir/banma-hyo/validations/ev_filter_selpick_20261220"
c = json.load(open(f"{W}/outputs/candidates_all.json")); leak = json.load(open(f"{W}/outputs/leak_check.json"))
pre_sha = hashlib.sha256(open(f"{W}/scripts/preregistration.json", "rb").read()).hexdigest()
KEYLAB = {"roi_ge20": "①ROI最大(購入率≥20%)", "roi_ge7": "①ROI最大(購入率≥7%)", "composite": "②合成最大"}
def names(b):
    w = c[b]["winners"]
    return [("基準 全R購入", "BASE_all"), (KEYLAB["roi_ge20"] + "（事前登録）", w["roi_ge20"]), (KEYLAB["roi_ge7"] + "（事前登録）", w["roi_ge7"]),
            (KEYLAB["composite"] + "（事前登録）", w["composite"]), ("③直接移植 C_cell100（旧237R/142.8%）", "DIRECT_C_cell100"),
            ("③直接移植 ROI_SEL_plus_C（旧742R/131.2%）", "DIRECT_ROISEL_plus_C"), ("参考 B_ev_top4_field 全R", "DIRECT_Bev_top4_field_allR"),
            ("事後最良 確認ROI最大(購入≥30R)", w["posthoc_con_roi_max_bets_ge30"]), ("事後最良 確認合成最大", w["posthoc_con_composite_max"])]
def f(x): return f"{x:.2f}%"
def table(b, period):
    R = c[b]["results"]
    L = ["| 区分 | 候補 | 購入R (購入率) | 的中 | 的中率/購入 | ROI | top1除外 | top3除外 | 合成 | ≤3歳 的中/購入・ROI | ≥4歳平場 的中/購入・ROI | 重賞 的中/購入・ROI | 対基準 的中差 [95%CI] | 対基準 ROI差 [95%CI] |",
         "|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|"]
    for lab, nm in names(b):
        r = R[nm]; p = r[period]
        ls = [f"{r['con_layers'][k]['hits']}/{r['con_layers'][k]['bets']}・{f(r['con_layers'][k]['roi'])}" for k in ("Y", "O_normal", "O_graded")] if period == "con" else ["", "", ""]
        bt = r.get(f"boot_{period}_vs_base")
        bs = (f"{bt['d_hits']:+d} [{bt['hits_diff_ci95'][0]:+.1f}, {bt['hits_diff_ci95'][1]:+.1f}]", f"{bt['d_roi_pt']:+.2f}pt [{bt['roi_diff_ci95'][0]:+.1f}, {bt['roi_diff_ci95'][1]:+.1f}]") if bt else ("—", "—")
        L.append(f"| {lab} | {nm} | {p['bets']}/{p['races']} ({p['purchase_rate']*100:.1f}%) | {p['hits']} | {f(p['hit_rate_per_bet'])} | {f(p['roi'])} | {f(p['roi_ex_top1'])} | {f(p['roi_ex_top3'])} | {p['composite']:.1f} | " + " | ".join(ls) + f" | {bs[0]} | {bs[1]} |")
    return "\n".join(L)
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
for ax, b in zip(axes, "AB"):
    R = c[b]["results"]; w = c[b]["winners"]
    model = [k for k, v in R.items() if v["family"] not in ("base", "direct", "direct_ref")]
    ax.scatter([R[k]["con"]["hits"] for k in model], [R[k]["con"]["roi"] for k in model], s=10, c="#B8AFA0", label="EV/P/Epay filters (624)")
    marks = [("BASE_all", "#221E18", "o", "base all-races"), (w["roi_ge20"], "#D85A2A", "*", "prereg ROI>=20%"), (w["roi_ge7"], "#D85A2A", "P", "prereg ROI>=7%"),
             (w["composite"], "#8B3A1A", "X", "prereg composite"), ("DIRECT_C_cell100", "#2A6FD8", "D", "direct C_cell100"),
             ("DIRECT_ROISEL_plus_C", "#2A6FD8", "s", "direct ROI_SEL+C"), (w["posthoc_con_roi_max_bets_ge30"], "#3A8F4A", "^", "post-hoc best ROI")]
    for nm, cc, mk, lb in marks:
        ax.scatter([R[nm]["con"]["hits"]], [R[nm]["con"]["roi"]], c=cc, marker=mk, s=120, label=f"{lb}: {nm}", zorder=5)
    ax.axhline(R["BASE_all"]["con"]["roi"], color="#221E18", lw=0.8, ls="--")
    ax.set_facecolor("#F3EEE4"); ax.set_xlabel("confirm hits (2025-01..2026-11-07)"); ax.set_ylabel("confirm ROI per bet (%)")
    ax.set_title(f"base {'A: SEL_PICK (S2 on)' if b=='A' else 'B: SEL_PICK S2 off'}  confirm 3,175R"); ax.legend(fontsize=7)
fig.suptitle("EV race-filter transplant onto SEL_PICK bases (read-only, 2026-12-20)")
fig.tight_layout(); fig.savefig(f"{W}/outputs/ev_filter_selpick_chart.png", dpi=120)
S = dict(title="EV filter transplant to SEL_PICK bases", preregistration_sha256=pre_sha, baseline=c["baseline"], leak_check_all_pass=leak["all_pass"], bases={})
for b in "AB":
    R = c[b]["results"]; w = c[b]["winners"]
    model = [k for k, v in R.items() if v["family"] not in ("base", "direct", "direct_ref")]
    S["bases"][b] = dict(winners=w, rows={nm: R[nm] for _, nm in names(b)}, n_model_filters=len(model),
                         model_filters_confirm_hits_ge_262=sum(R[k]["con"]["hits"] >= 262 for k in model),
                         model_filters_confirm_roi_above_base=sum(R[k]["con"]["roi"] > R["BASE_all"]["con"]["roi"] for k in model))
json.dump(S, open(f"{W}/outputs/summary.json", "w"), indent=1, ensure_ascii=False)
with open(f"{W}/outputs/tables.md", "w") as fh:
    for b in "AB":
        for per, pn in (("sel", "選定 2023–24"), ("con", "確認 2025-01-01〜2026-11-07"), ("rec", "直近 11/08〜12/14"), ("rec2", "直近 11/21〜12/14")):
            fh.write(f"\n### 土台{b} {pn}\n\n" + table(b, per) + "\n")
print(open(f"{W}/outputs/tables.md").read())
