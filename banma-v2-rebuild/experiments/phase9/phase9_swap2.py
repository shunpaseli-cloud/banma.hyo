import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
R = pd.read_pickle("phase9_race_table.pkl"); H = pd.read_pickle("phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
h = H[H.rid.isin(a2.rid)].drop(columns=["year", "month"]).merge(a2[["rid", "bbox", "pbox", "bhit", "phit", "bpay", "ppay", "year", "month"]], on="rid")
h["in_b"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.bbox)]
h["in_p"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.pbox)]
h["placed"] = h.finish.between(1, 3)
for nm, X, hc, pc in [("本番のみBOX", h[h.in_b & ~h.in_p], "bhit", "bpay"), ("P4のみBOX", h[h.in_p & ~h.in_b], "phit", "ppay")]:
    t = X[X.placed & (X[hc] == 1)]
    print(nm, "3着内かつ当該モデル的中", len(t), "レース数", t.rid.nunique(), "払戻中央値", t[pc].median(), "平均", round(t[pc].mean()), "3万円以上レース", t[t[pc] >= 30000].rid.nunique())
    # 3着内に来たが的中しなかった（他の2頭が揃わなかった）
    print("   3着内だが不的中", int((X.placed & (X[hc] == 0)).sum()))
# 入替の頭数別
def ov(a, b): return len(set(a.split("-")) & set(b.split("-")))
a2["k"] = 3 - np.array([ov(x, y) for x, y in zip(a2.bbox, a2.pbox)])
# 本番のみ的中・P4のみ的中の入替頭数
for g, m in [("本番のみ", (a2.bhit == 1) & (a2.phit == 0)), ("P4のみ", (a2.phit == 1) & (a2.bhit == 0))]:
    print(g, a2[m].k.value_counts().sort_index().to_dict())
# 0頭絡み
print("0頭絡み 本番", int(a2.bzero.sum()), "P4", int(a2.pzero.sum()))
# 確認期間の季節
c = a2[(a2.date >= "2025-01-01") & (a2.date <= "2026-11-07")]
for nm, x in [("確認 5〜8月", c[c.month <= 8]), ("確認 9〜12月", c[c.month >= 9])]:
    f = lambda xx, pc, hc, k: np.sort(xx.loc[xx[hc] == 1, pc].values)[::-1][k:].sum() / len(xx) / 6 * 100
    print(nm, len(x), "本番", int(x.bhit.sum()), round(x.bpay.sum()/len(x)/6*100, 2), "上位3除く", round(f(x, "bpay", "bhit", 3), 2), "| P4", int(x.phit.sum()), round(x.ppay.sum()/len(x)/6*100, 2), "上位3除く", round(f(x, "ppay", "phit", 3), 2))
# 上位払戻を除く: 上位1,3,5
for nm, x in [("OOS", a2), ("確認", c)]:
    for mdl, pc, hc in [("本番", "bpay", "bhit"), ("P4", "ppay", "phit")]:
        p = np.sort(x.loc[x[hc] == 1, pc].values)[::-1]
        print(nm, mdl, [round(p[k:].sum()/len(x)/6*100, 2) for k in (0, 1, 3, 5)], "中央値", np.median(p), "平均", round(p.mean()))
