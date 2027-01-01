import warnings; warnings.filterwarnings("ignore")
import pandas as pd, numpy as np
R = pd.read_pickle("phase9_race_table.pkl"); H = pd.read_pickle("phase9_oos_horses.pkl")
a2 = R[(R.layer == "≤3歳") & R.age2race].copy()
def ret(x, pc): return x[pc].sum() / len(x) / 6 * 100 if len(x) else np.nan
def trim(x, pc, hc, k):
    p = np.sort(x.loc[x[hc] == 1, pc].values)[::-1]; return p[k:].sum() / len(x) / 6 * 100
# 年月
rows = []
for (y, m), x in a2.groupby(["year", "month"]):
    rows.append({"年月": f"{y}年{int(m)}月", "R": len(x), "本番的中": int(x.bhit.sum()), "本番回収": round(ret(x, "bpay"), 1),
                 "P4的中": int(x.phit.sum()), "P4回収": round(ret(x, "ppay"), 1), "差pt": round(ret(x, "bpay") - ret(x, "ppay"), 1)})
YM = pd.DataFrame(rows); YM.to_csv("phase9_year_month.csv", index=False)
print(YM.to_string(index=False))
print("本番回収>P4 の年月", (YM.差pt > 0).sum(), "/", len(YM), " 本番的中>P4", (YM.本番的中 > YM.P4的中).sum(), " 同数", (YM.本番的中 == YM.P4的中).sum())
# 季節区分: 5-8月 / 9-12月
for nm, x in [("5〜8月", a2[a2.month <= 8]), ("9〜12月", a2[a2.month >= 9])]:
    print(nm, len(x), "本番", int(x.bhit.sum()), round(ret(x, "bpay"), 2), "上位3除く", round(trim(x, "bpay", "bhit", 3), 2),
          "| P4", int(x.phit.sum()), round(ret(x, "ppay"), 2), "上位3除く", round(trim(x, "ppay", "phit", 3), 2))
# 開催日ブロック bootstrap: 回収率差（本番−P4）
rng = np.random.default_rng(42)
def boot(x, B=2000):
    dates = x.date.unique(); idx = {d: g for d, g in x.groupby("date")}
    out = []
    for _ in range(B):
        s = rng.choice(dates, len(dates))
        bp = sum(idx[d].bpay.sum() for d in s); pp = sum(idx[d].ppay.sum() for d in s); n = sum(len(idx[d]) for d in s)
        out.append((bp - pp) / n / 6 * 100)
    return np.percentile(out, [2.5, 97.5])
for nm, x in [("OOS連結", a2), ("確認期間", a2[(a2.date >= "2025-01-01") & (a2.date <= "2026-11-07")])] + [(y + "年", a2[a2.year == y]) for y in ["2024", "2025", "2026"]]:
    lo, hi = boot(x)
    # 上位3件（両モデル合算でなく各モデルの上位3件）を除いた差
    print(nm, "回収率差 本番−P4", round(ret(x, "bpay") - ret(x, "ppay"), 2), f"[{lo:.2f}, {hi:.2f}]",
          "上位3除く差", round(trim(x, "bpay", "bhit", 3) - trim(x, "ppay", "phit", 3), 2),
          "的中差", int(x.bhit.sum() - x.phit.sum()))
# レース平均出走数の四分位
a2["q"] = pd.qcut(a2.mean_starts, 4, labels=["Q1最少", "Q2", "Q3", "Q4最多"])
for q, x in a2.groupby("q", observed=True):
    print(q, len(x), "平均出走数", round(x.mean_starts.mean(), 2), "本番", int(x.bhit.sum()), round(ret(x, "bpay"), 1), "上位3除く", round(trim(x, "bpay", "bhit", 3), 1),
          "| P4", int(x.phit.sum()), round(ret(x, "ppay"), 1), "上位3除く", round(trim(x, "ppay", "phit", 3), 1))
# 初出走馬がいるレース
a2["has_debut"] = a2.n_debut > 0
for q, x in a2.groupby("has_debut"):
    print("初出走馬あり" if q else "初出走馬なし", len(x), "本番", int(x.bhit.sum()), round(ret(x, "bpay"), 1), "| P4", int(x.phit.sum()), round(ret(x, "ppay"), 1))
