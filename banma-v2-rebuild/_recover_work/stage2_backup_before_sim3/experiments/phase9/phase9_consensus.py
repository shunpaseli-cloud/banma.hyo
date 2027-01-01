import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
R = pd.read_pickle("phase9_race_table.pkl"); H = pd.read_pickle("phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
def ov(a, b): return len(set(a.split("-")) & set(b.split("-")))
a2["ov"] = [ov(x, y) for x, y in zip(a2.bbox, a2.pbox)]
def ret(x, pc): return round(x[pc].sum() / len(x) / 6 * 100, 2) if len(x) else np.nan
rows = []
for o, x in a2.groupby("ov"):
    rows.append({"BOX共通頭数": o, "R": len(x), "本番的中": int(x.bhit.sum()), "本番回収": ret(x, "bpay"), "本番的中中央値": x.loc[x.bhit == 1, "bpay"].median(),
                 "P4的中": int(x.phit.sum()), "P4回収": ret(x, "ppay"), "P4的中中央値": x.loc[x.phit == 1, "ppay"].median()})
print(pd.DataFrame(rows).to_string(index=False))
# 3着内馬の「市場的な人気」の代理は使えない。代わりに、的中レースの払戻と、的中BOX馬の平均出走数
h = H[H.rid.isin(a2.rid)].merge(a2[["rid", "bbox", "pbox"]], on="rid")
h["in_b"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.bbox)]
h["in_p"] = [str(u) in b.split("-") for u, b in zip(h.umaban, h.pbox)]
# 本番BOXの中で「P4が4位以下」とした馬の数
nb = h[h.in_b].groupby("rid").apply(lambda g: (g.p4rk > 3).sum()).rename("b_box_p4low")
np_ = h[h.in_p].groupby("rid").apply(lambda g: (g.bkrk > 3).sum()).rename("p_box_blow")
a2 = a2.merge(nb, on="rid").merge(np_, on="rid")
for c, hc, pc, nm in [("b_box_p4low", "bhit", "bpay", "本番BOXのうちP4が4位以下にした頭数"), ("p_box_blow", "phit", "ppay", "P4 BOXのうち本番が4位以下にした頭数")]:
    for k, x in a2.groupby(c):
        print(nm, k, "R", len(x), "的中", int(x[hc].sum()), "回収", ret(x, pc), "的中中央値", x.loc[x[hc] == 1, pc].median(), "3万円以上", int((x[pc] >= 30000).sum()))
# 的中レースの払戻と、外した側モデルでの3着内馬の最低順位
h["placed"] = h.finish.between(1, 3)
pl = h[h.placed]
w = pl.groupby("rid").agg(b_worst=("bkrk", "max"), p_worst=("p4rk", "max"), b_sum=("bkrk", "sum"), p_sum=("p4rk", "sum")).reset_index()
a2 = a2.merge(w, on="rid")
for nm, hc, pc, wc in [("本番", "bhit", "bpay", "p_worst"), ("P4", "phit", "ppay", "b_worst")]:
    x = a2[a2[hc] == 1]
    print(nm, "的中レース: 払戻と、相手モデルでの3着内馬の最下位順位との相関", round(np.corrcoef(np.log(x[pc]), x[wc])[0, 1], 3))
    print(x.groupby(wc)[pc].agg(["size", "median", "mean"]).round(0).to_string())
# 本番スコアが研究用に毎日再学習、という情報の傍証: 本番順位と着順の関係が年で変わるか
for y, x in h.groupby("year"):
    print(y, "3着内馬の上位3率 本番", round((x[x.placed].bkrk <= 3).mean(), 3), "P4", round((x[x.placed].p4rk <= 3).mean(), 3),
          "1着馬の平均順位 本番", round(x[x.finish == 1].bkrk.mean(), 2), "P4", round(x[x.finish == 1].p4rk.mean(), 2))
