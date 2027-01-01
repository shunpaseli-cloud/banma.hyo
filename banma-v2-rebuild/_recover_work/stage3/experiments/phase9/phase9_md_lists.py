import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
R = pd.read_pickle("phase9_race_table.pkl"); H = pd.read_pickle("phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
a2["q"] = pd.qcut(a2.mean_starts, 4, labels=["Q1", "Q2", "Q3", "Q4"])
a2["grp"] = np.select([(a2.bhit == 1) & (a2.phit == 0), (a2.phit == 1) & (a2.bhit == 0), (a2.bhit == 1) & (a2.phit == 1)], ["本番のみ", "P4のみ", "両方"], "外れ")
h = H[H.rid.isin(a2.rid)].merge(a2[["rid", "grp", "bbox", "pbox"]], on="rid")
h["placed"] = h.finish.between(1, 3)
h["in_b"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.bbox)]
h["in_p"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.pbox)]
h["nm"] = h.horse_key.str.split("|").str[0]
fmt = lambda v, d=0: "-" if pd.isna(v) else f"{v:.{d}f}"
out = []
for g, pc in [("本番のみ", "bpay"), ("P4のみ", "ppay"), ("両方", "bpay")]:
    out.append(f"\n### {g}的中（{int((a2.grp == g).sum())}R）\n")
    out.append("| 日付 | R | 払戻 | 本番BOX | P4 BOX | 出走数区分 | 1着馬 | 2着馬 | 3着馬 |")
    out.append("|---|---|---:|---|---|---|---|---|---|")
    for _, rr in a2[a2.grp == g].sort_values(["date"]).iterrows():
        pl = h[(h.rid == rr.rid) & h.placed].sort_values("finish")
        cells = []
        for _, p in pl.iterrows():
            star = "★" if ((g == "本番のみ" and not p.in_p) or (g == "P4のみ" and not p.in_b)) else ""
            cells.append(f"{star}{int(p.umaban)}番{p.nm}：出走{fmt(p.career_starts)}回・前走{fmt(p.prev_finish)}着・重量{fmt(p.sled)}・前走馬体重{fmt(p.prev_bw)}・検査{fmt(p['at_time'],1)}秒・父{p.sire if isinstance(p.sire, str) else '-'}・本番{int(p.bkrk)}位・P4 {int(p.p4rk)}位")
        while len(cells) < 3: cells.append("-")
        d = rr.date
        out.append(f"| {d[:4]}年{int(d[5:7])}月{int(d[8:10])}日 | {rr.rid[-3:]} | {int(rr[pc]):,}円 | {rr.bbox} | {rr.pbox} | {rr.q} | " + " | ".join(cells[:3]) + " |")
open("phase9_lists_md.txt", "w").write("\n".join(out))
print(len(out))
# 群ごとの Q 分布
print(pd.crosstab(a2.grp, a2.q))
