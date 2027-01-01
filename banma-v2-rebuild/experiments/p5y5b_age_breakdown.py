"""第5ラウンド補完: ≤3歳 を 2歳のみ／3歳のみ／混合 に分けた内訳（全カット）。出力 phase5y5b_age_breakdown_all.csv"""
import warnings; warnings.filterwarnings("ignore")
import pandas as pd
import eval_harness as E
import features_phase3 as F3
OUT = E.OUT
races = E.load_races()
bench = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")
T = F3.load_phase3_table()[["rid", "age"]]
g = T.groupby("rid").age
A = pd.DataFrame({"age2race": g.max() <= 2, "age3race": g.min() >= 3}).reset_index()
allp = pd.read_csv(OUT / "phase5y5b_rule_scores.csv.gz")
judged = {(sp, m): E.judge(races, E.top3_from_scores(x, "score")) for (sp, m), x in allp.groupby(["split", "model"])}
CUTS = [
    ("Split1 テスト2026年", "Split1_test2026", "2026-01-01", "2026-12-21"),
    ("Split2 テスト2026年後半", "Split2_test2026H2", "2026-07-01", "2026-12-21"),
    ("Fold2024", "Split3_Fold2024", "2024-01-01", "2024-12-31"),
    ("Fold2025", "Split3_Fold2025", "2025-01-01", "2025-12-31"),
    ("Fold2026", "Split3_Fold2026", "2026-01-01", "2026-12-21"),
    ("OOS連結", "OOS", "2024-01-01", "2026-12-21"),
    ("確認期間", "OOS", "2025-01-01", "2026-11-07"),
]
def get(sp, m):
    if sp == "OOS":
        return pd.concat([judged[(f"Split3_{f}", m)] for f in ["Fold2024", "Fold2025", "Fold2026"]], ignore_index=True)
    return judged[(sp, m)]
rows = []
for cname, sp, s, e in CUTS:
    b = E.period_slice(bench, s, e)
    for m in ["H_prev_all3", "P4_layer_rule", "P5_young_rule5b", "ref_X1_fixed", "ref_X2_fixed"]:
        j = b if m == "H_prev_all3" else E.period_slice(get(sp, m), s, e)
        j = j[j.layer == "≤3歳"].merge(A, on="rid")
        for nm, x in [("2歳のみ", j[j.age2race]), ("3歳のみ", j[j.age3race]), ("2歳3歳混合", j[~j.age2race & ~j.age3race])]:
            if len(x) == 0:
                continue
            rows.append({"カット": cname, "モデル": m, "区分": nm, "R": len(x), "的中": int(x.hit.sum()), "的中率": round(x.hit.mean() * 100, 2),
                         "回収率": round(x.pay.sum() / (len(x) * 600) * 100, 2), "0頭絡み": int(x.zero.sum())})
d = pd.DataFrame(rows)
d.to_csv(OUT / "phase5y5b_age_breakdown_all.csv", index=False)
print(d.to_string(index=False))
