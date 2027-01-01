#!/usr/bin/env python3
import json, hashlib
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in font_manager.findSystemFonts():
    if "NotoSansCJK" in f or "NotoSerifCJK" in f: font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Noto Sans CJK JP", "Noto Serif CJK JP", "DejaVu Sans"]
OUT="outputs"
E=json.load(open(f"{OUT}/eval_raw.json")); R=E["results"]; LK=json.load(open(f"{OUT}/leak_check.json"))
PRE=E["prereg_winner_by_select_O_roi"]
names=list(R)
def fam(c):
    if c=="SEL_PICK": return "基準"
    if c.startswith("PL"): return "PL×配当モデル"
    if c.startswith("WF"): return "12/1 B忠実移植"
    return "固定型"
COL={"基準":"#D85A2A","PL×配当モデル":"#3B6EA5","12/1 B忠実移植":"#4C8C4A","固定型":"#8A6BBE"}
fig,axes=plt.subplots(1,2,figsize=(15,6.5),facecolor="#F3EEE4")
for ax,p,title in zip(axes,["confirm","recent_1108_1214"],["確認期間 2025-01-01〜2026-11-07（≥4歳平場 1,377R）","直近 2026-11-08〜12-14（≥4歳平場 59R）"]):
    ax.set_facecolor("#F3EEE4")
    for c in names:
        o=R[c][p]["s2"]["O_normal"]
        size=40 if not o["avg_hit_pay"] else 30+o["avg_hit_pay"]/40
        ax.scatter(o["hits"],o["roi_pct"],s=size,color=COL[fam(c)],alpha=0.8,edgecolor="#221E18",linewidth=0.5,
                   marker="*" if c==PRE else ("s" if c=="SEL_PICK" else "o"),zorder=3)
        if c in ("SEL_PICK",PRE,"FIX_234","FIX_134","PL4_hgb_a70","PL4_hgb_a85","WF4_m10","PL4_ridge") or p!="confirm":
            ax.annotate(c+("（事前登録勝者）" if c==PRE else ""),(o["hits"],o["roi_pct"]),fontsize=8,xytext=(4,4),textcoords="offset points",color="#221E18")
    ax.axhline(100,color="#888",ls=":",lw=1)
    ax.set_xlabel("≥4歳平場 的中数"); ax.set_ylabel("≥4歳平場 回収率 (%)"); ax.set_title(title,color="#221E18")
    ax.grid(alpha=0.25)
from matplotlib.lines import Line2D
hs=[Line2D([0],[0],marker="o",color="w",markerfacecolor=v,markeredgecolor="#221E18",markersize=9,label=k) for k,v in COL.items()]
hs.append(Line2D([0],[0],marker="*",color="w",markerfacecolor="#555",markersize=13,label="事前登録勝者"))
axes[0].legend(handles=hs,loc="lower left",fontsize=9)
fig.suptitle("≥4歳平場: 的中数 vs 回収率（点の大きさ＝平均的中配当）  ばん馬表 EV 3頭BOX再検証 2026-12-20",color="#221E18")
fig.tight_layout(); fig.savefig(f"{OUT}/o_normal_ev_box_chart.png",dpi=130)
print("chart ok")
