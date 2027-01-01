import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
OUT = "/home/workdir/banma-v2-rebuild/experiments/phase9/"
R = pd.read_pickle(OUT + "phase9_race_table.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
def stats(x, col_hit, col_pay):
    n = len(x); pays = np.sort(x.loc[x[col_hit] == 1, col_pay].values)[::-1]
    d = {"R": n, "的中": len(pays), "回収率": pays.sum() / n / 6 * 100 if n else np.nan,
         "中央値": np.median(pays) if len(pays) else np.nan, "平均": pays.mean() if len(pays) else np.nan, "最大": pays[0] if len(pays) else 0}
    for k in (1, 3, 5):
        d[f"上位{k}除く"] = pays[k:].sum() / n / 6 * 100 if n else np.nan
    d["上位3件シェア"] = pays[:3].sum() / pays.sum() * 100 if len(pays) else np.nan
    return d
rows = []
cuts = {"OOS連結": a2, "確認期間": a2[(a2.date >= "2025-01-01") & (a2.date <= "2026-11-07")]}
for y in ["2024", "2025", "2026"]:
    cuts[y + "年"] = a2[a2.year == y]
for m in range(1, 13):
    cuts[f"{m}月(全年合算)"] = a2[a2.month == m]
for nm, x in cuts.items():
    for mdl, hc, pc in [("本番", "bhit", "bpay"), ("P4", "phit", "ppay")]:
        rows.append({"区分": nm, "モデル": mdl, **stats(x, hc, pc)})
T = pd.DataFrame(rows).round(2)
T.to_csv(OUT + "phase9_payout_distribution.csv", index=False)
print(T.to_string(index=False))
# 払戻帯
bands = [0, 3000, 10000, 30000, 100000, 1e9]
for mdl, hc, pc in [("本番", "bhit", "bpay"), ("P4", "phit", "ppay")]:
    p = a2.loc[a2[hc] == 1, pc]
    c = pd.cut(p, bands, right=False)
    g = p.groupby(c, observed=False).agg(["size", "sum"])
    g["回収率寄与"] = (g["sum"] / len(a2) / 6 * 100).round(2)
    print(mdl); print(g)
# 上位払戻一覧
for mdl, hc, pc, bc in [("本番", "bhit", "bpay", "bbox"), ("P4", "phit", "ppay", "pbox")]:
    x = a2[a2[hc] == 1].sort_values(pc, ascending=False).head(8)
    print(mdl); print(x[["rid", "date", pc, "bbox", "pbox", "bhit", "phit"]].to_string(index=False))
