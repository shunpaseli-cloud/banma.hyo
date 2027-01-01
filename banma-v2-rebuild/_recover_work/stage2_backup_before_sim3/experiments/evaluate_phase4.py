"""Phase 4 正式評価
入力: phase4_scores.csv.gz (+任意 phase4_time_rule_scores.csv.gz)
出力: outputs/phase4_comparison_layers.csv, outputs/phase4_comparison_paired_diff.csv
"""
import sys
from pathlib import Path
import pandas as pd
import eval_harness as E

OUT = E.OUT
races = E.load_races()
bench = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")
g = pd.read_csv(OUT / "phase2_gate_bag_scores.csv.gz")
g = g[g.model == "P2_gate_bag_rankblend"]
parts = [g, pd.read_csv(OUT / "phase4_scores.csv.gz")]
if (OUT / "phase4_time_rule_scores.csv.gz").exists():
    parts.append(pd.read_csv(OUT / "phase4_time_rule_scores.csv.gz"))
allp = pd.concat(parts, ignore_index=True)
judged = {}
for (sp, m), x in allp.groupby(["split", "model"]):
    judged[(sp, m)] = E.judge(races, E.top3_from_scores(x, "score"))
models = sorted({m for _, m in judged})
CUTS = [
    ("Split1 テスト2026年", "Split1_test2026", "2026-01-01", "2026-12-21"),
    ("Split2 テスト2026年後半", "Split2_test2026H2", "2026-07-01", "2026-12-21"),
    ("Split3 Fold2024", "Split3_Fold2024", "2024-01-01", "2024-12-31"),
    ("Split3 Fold2025", "Split3_Fold2025", "2025-01-01", "2025-12-31"),
    ("Split3 Fold2026", "Split3_Fold2026", "2026-01-01", "2026-12-21"),
    ("Split3 OOS連結(2024〜2026年)", "OOS", "2024-01-01", "2026-12-21"),
    ("Split3 確認期間(2025年1月1日〜2026年11月7日)", "OOS", "2025-01-01", "2026-11-07"),
]

def get(sp, m):
    if sp == "OOS":
        ks = [(f"Split3_{f}", m) for f in ["Fold2024", "Fold2025", "Fold2026"]]
        if not all(k in judged for k in ks):
            return None
        return pd.concat([judged[k] for k in ks], ignore_index=True)
    return judged.get((sp, m))

lrows, drows = [], []
for cname, sp, s, e in CUTS:
    b = E.period_slice(bench, s, e)
    p2 = E.period_slice(get(sp, "P2_gate_bag_rankblend"), s, e)
    for m in ["H_prev_all3"] + models:
        j = b if m == "H_prev_all3" else get(sp, m)
        if j is None:
            continue
        if m != "H_prev_all3":
            j = E.period_slice(j, s, e)
            assert len(j) == len(b), (cname, m, len(j), len(b))
        for L in ["合計"] + E.LAYERS:
            jl = j if L == "合計" else j[j.layer == L]
            bl = b if L == "合計" else b[b.layer == L]
            pl = p2 if L == "合計" else p2[p2.layer == L]
            t = E.summarize(jl, by_layer=False).iloc[0].to_dict()
            t.update({"カット": cname, "モデル": m, "層": L})
            lrows.append(t)
            if m != "H_prev_all3":
                for refname, ref in [("vs本番", bl), ("vsP2", pl)]:
                    d = E.paired_diff_boot(jl, ref)
                    d.update({"カット": cname, "モデル": m, "層": L, "比較": refname,
                              "Δ的中数": int(jl.hit.sum() - ref.hit.sum()), "Δ0頭絡み": int(jl.zero.sum() - ref.zero.sum())})
                    drows.append(d)
pd.DataFrame(lrows).to_csv(OUT / "phase4_comparison_layers.csv", index=False)
pd.DataFrame(drows).to_csv(OUT / "phase4_comparison_paired_diff.csv", index=False)
print("models", models)
