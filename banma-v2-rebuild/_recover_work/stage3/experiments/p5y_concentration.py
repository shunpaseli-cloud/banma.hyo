"""≤3歳 の回収率差が少数の高配当に依存しているかを確認（P4_layer_rule vs 本番）"""
import pandas as pd, numpy as np, eval_harness as E
import warnings; warnings.filterwarnings("ignore")
races = E.load_races()
bench = pd.read_csv("outputs/benchmark_H_prev_all3_race_results.csv")
p = pd.read_csv("outputs/phase5y_rule_scores.csv.gz"); p = p[p.model == "P4_layer_rule"]
J = {sp: E.judge(races, E.top3_from_scores(x, "score")) for sp, x in p.groupby("split")}
oos = pd.concat([J[f"Split3_Fold{y}"] for y in (2024, 2025, 2026)])
rows = []
for cname, s, e in [("OOS連結", "2024-01-01", "2026-12-21"), ("確認期間", "2025-01-01", "2026-11-07"), ("Split1テスト2026年", "2026-01-01", "2026-12-21")]:
    for L in ["≤3歳", "≥4歳平場", "合計"]:
        a = E.period_slice(oos, s, e); b = E.period_slice(bench, s, e)
        if L != "合計":
            a = a[a.layer == L]; b = b[b.layer == L]
        n = len(a)
        rec = {"カット": cname, "層": L, "R": n}
        for nm, d in [("P4", a), ("本番", b)]:
            pays = np.sort(d.pay.values[d.hit.values == 1])[::-1]
            rec[nm + "_的中"] = len(pays)
            rec[nm + "_回収"] = round(pays.sum() / (n * 600) * 100, 2)
            rec[nm + "_上位3件除く"] = round(pays[3:].sum() / (n * 600) * 100, 2)
            rec[nm + "_上位5件除く"] = round(pays[5:].sum() / (n * 600) * 100, 2)
            rec[nm + "_10万円上限"] = round(np.minimum(pays, 100000).sum() / (n * 600) * 100, 2)
            rec[nm + "_最大3件"] = ",".join(str(int(x)) for x in pays[:3])
            rec[nm + "_中央値"] = int(np.median(pays)) if len(pays) else 0
        rows.append(rec)
df = pd.DataFrame(rows)
df.to_csv("outputs/phase5y_concentration.csv", index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
print(df.to_string(index=False))
