import pandas as pd, numpy as np, eval_harness as E
import warnings; warnings.filterwarnings("ignore")
import features_phase3 as F3
A2 = F3.load_phase3_table()[["rid", "age"]].groupby("rid").age.max().le(2).rename("age2race").reset_index()
races = E.load_races()
bench = pd.read_csv("outputs/benchmark_H_prev_all3_race_results.csv").merge(A2, on="rid")
p = pd.read_csv("outputs/phase5y_rule_scores.csv.gz"); p = p[(p.model == "P4_layer_rule") & p.split.str.startswith("Split3_")]
j = E.judge(races, E.top3_from_scores(p, "score")).merge(A2, on="rid")
rows = []
for y in ["2023", "2024", "2025", "2026"]:
    for nm, d in [("本番", bench), ("P4", j)]:
        x = d[(d.date.str[:4] == y) & d.age2race & (d.layer == "≤3歳")]
        if len(x) == 0: continue
        pays = np.sort(x.pay.values[x.hit.values == 1])[::-1]
        rows.append({"年": y, "モデル": nm, "R": len(x), "的中": int(x.hit.sum()), "回収率": round(x.pay.sum() / len(x) / 6, 2),
                     "上位3件除く": round(pays[3:].sum() / len(x) / 6, 2), "最大払戻": int(pays[0]) if len(pays) else 0})
print(pd.DataFrame(rows).to_string(index=False))
pd.DataFrame(rows).to_csv("outputs/phase5y_age2_by_year.csv", index=False)
