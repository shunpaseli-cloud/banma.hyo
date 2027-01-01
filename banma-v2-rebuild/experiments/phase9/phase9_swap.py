import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
R = pd.read_pickle("phase9_race_table.pkl"); H = pd.read_pickle("phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
h = H[H.rid.isin(a2.rid)].merge(a2[["rid", "bbox", "pbox", "bhit", "phit", "bpay", "ppay", "year", "month"]], on="rid")
h["in_b"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.bbox)]
h["in_p"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.pbox)]
h["placed"] = h.finish.between(1, 3)
# 入替で入った馬
A = h[h.in_b & ~h.in_p].copy(); B = h[h.in_p & ~h.in_b].copy()
for nm, X, hc, pc in [("本番のみBOX", A, "bhit", "bpay"), ("P4のみBOX", B, "phit", "ppay")]:
    t = X[X.placed]
    print(nm, "頭数", len(X), "3着内", len(t), "率", round(X.placed.mean(), 3), "| そのレースが当該モデルの的中", int(X[hc].sum()),
          "| 3着内だった時のレース払戻 中央値", t[pc].median(), "平均", round(t[pc].mean(), 0), "3万円以上", int((t[pc] >= 30000).sum()))
    for y, g in X.groupby("year"):
        print("   ", y, "頭数", len(g), "3着内率", round(g.placed.mean(), 3))
# 入替馬の特徴別 3着内率: 本番のみBOX馬を opp_diff / sled_diff / j_top3_sh で二分
for nm, X in [("本番のみBOX", A), ("P4のみBOX", B)]:
    for c in ["opp_diff", "sled_diff", "j_top3_sh", "career_starts", "prev_finish", "at_time__rp"]:
        med = X[c].median()
        lo, hi = X[X[c] <= med], X[X[c] > med]
        print(nm, c, "中央値以下", len(lo), round(lo.placed.mean(), 3), "| 超", len(hi), round(hi.placed.mean(), 3))
# 本番のみBOX馬が3着内に来た回数を年・季節で
A["season"] = np.where(A.month <= 8, "5〜8月", "9〜12月")
print(A.groupby(["year", "season"]).placed.agg(["size", "mean"]).round(3))
B["season"] = np.where(B.month <= 8, "5〜8月", "9〜12月")
print(B.groupby(["year", "season"]).placed.agg(["size", "mean"]).round(3))
# レース単位: 本番だけが入替馬を当てた（本番のみ的中）レースの払戻合計と、P4だけ
bo = a2[(a2.bhit == 1) & (a2.phit == 0)]; po = a2[(a2.phit == 1) & (a2.bhit == 0)]
for nm, x, pc in [("本番のみ的中", bo, "bpay"), ("P4のみ的中", po, "ppay")]:
    p = np.sort(x[pc].values)[::-1]
    print(nm, len(x), "払戻合計", int(p.sum()), "中央値", np.median(p), "上位3", p[:3].tolist(), "季節", np.where(x.month <= 8, "5-8", "9-12").tolist().count("5-8"), "が5〜8月",
          "年", x.year.value_counts().sort_index().to_dict())
