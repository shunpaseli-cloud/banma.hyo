import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
R = pd.read_pickle("phase9_race_table.pkl"); H = pd.read_pickle("phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
h = H[H.rid.isin(a2.rid)].merge(a2[["rid", "bbox", "pbox", "bhit", "phit", "bpay", "ppay", "month", "year", "mean_starts"]], on="rid")
h["in_b"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.bbox)]
h["in_p"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.pbox)]
h["placed"] = h.finish.between(1, 3)
cols = ["career_starts", "prev_finish", "sled", "prev_bw", "at_time", "at_time__rp", "ped_sire_a2_top3", "j_top3_sh", "opp_diff", "h_top3_sh", "sled_diff"]
def prof(x):
    d = {"頭数": len(x), "3着内率": round(x.placed.mean(), 3)}
    for c in cols: d[c] = round(x[c].astype(float).mean(), 3)
    d["出走≤2回率"] = round((x.career_starts <= 2).mean(), 3)
    d["前走6着以下率"] = round((x.prev_finish >= 6).mean(), 3)
    return d
rows = []
hi = a2[(a2.bhit == 1) & (a2.bpay >= 30000)]
print("本番3万円以上的中", len(hi), "うちP4も的中", int(hi.phit.sum()), "月", hi.month.value_counts().sort_index().to_dict())
for nm, x in [("本番BOX全体", h[h.in_b]), ("P4 BOX全体", h[h.in_p]),
              ("本番のみBOX", h[h.in_b & ~h.in_p]), ("P4のみBOX", h[h.in_p & ~h.in_b]),
              ("本番3万円以上的中レースの本番BOX", h[h.in_b & h.rid.isin(hi.rid)]),
              ("同レースのP4 BOX", h[h.in_p & h.rid.isin(hi.rid)])]:
    rows.append({"区分": nm, **prof(x)})
T = pd.DataFrame(rows); print(T.T.to_string()); T.to_csv("phase9_highpay_box_profile.csv", index=False)
# 3着内馬の本番順位・P4順位の分布（全2歳のみ）
pl = h[h.placed]
print("3着内馬の順位分布")
for c in ["bkrk", "p4rk"]:
    vc = pl[c].value_counts().sort_index(); print(c, {int(k): int(v) for k, v in vc.items()}, "上位3率", round((pl[c] <= 3).mean(), 3))
# 3着内馬を順位別に: 本番が4位以下に置いた3着内馬 vs P4が4位以下
for c, o in [("bkrk", "p4rk"), ("p4rk", "bkrk")]:
    x = pl[pl[c] >= 4]
    print(c, "4位以下の3着内馬", len(x), "うち他方が上位3", int((x[o] <= 3).sum()), {k: round(x[k].astype(float).mean(), 2) for k in ["career_starts", "prev_finish", "sled", "prev_bw", "at_time__rp", "opp_diff", "j_top3_sh"]})
# 父別: 本番のみBOX / P4のみBOX の父の出現
A = h[h.in_b & ~h.in_p]; B = h[h.in_p & ~h.in_b]
sa = A.sire.value_counts(normalize=True).head(8); sb = B.sire.value_counts(normalize=True).head(8)
print("本番のみBOXの父", {k: round(v, 3) for k, v in sa.items()})
print("P4のみBOXの父", {k: round(v, 3) for k, v in sb.items()})
# 父ごとの 3着内率 と 両モデルの上位3入り率
g = h.groupby("sire").agg(n=("rid", "size"), top3=("placed", "mean"), b_in=("in_b", "mean"), p_in=("in_p", "mean"), sire_a2=("ped_sire_a2_top3", "mean"))
g = g[g.n >= 150].sort_values("n", ascending=False).round(3)
print(g.to_string()); g.to_csv("phase9_sire_table.csv")
