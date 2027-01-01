"""固定ブレンド（事前固定の等重み）の全カット確認。重みは選別・テストとも調整しない。"""
import itertools
import pandas as pd
import eval_harness as E
OUT = E.OUT
preds = pd.read_csv(OUT / "phase2_horse_scores.csv.gz")
races = E.load_races()
preds["rp"] = preds.groupby(["split", "model", "rid"])["score"].rank(pct=True, ascending=True)
wide = preds.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
C = ["P2_base", "P2_feat", "P2_rank_feat", "P2_layer_base", "P2_layer_feat"]
blends = {
    "fix_base+layerfeat": ["P2_base", "P2_layer_feat"],
    "fix_all5": C,
    "fix_base+feat+layerfeat": ["P2_base", "P2_feat", "P2_layer_feat"],
    "fix_base+rank": ["P2_base", "P2_rank_feat"],
    "fix_layerfeat+rank": ["P2_layer_feat", "P2_rank_feat"],
}
J = {}
for name, mem in blends.items():
    w = wide.assign(bs=wide[mem].mean(axis=1))
    for sp, g in w.groupby("split"):
        J[(sp, name)] = E.judge(races, E.top3_from_scores(g, "bs"))
for (sp, mname), g in preds.groupby(["split", "model"]):
    J[(sp, mname)] = E.judge(races, E.top3_from_scores(g, "score"))
bench = pd.read_csv(OUT / "benchmark_H_prev_all3_race_results.csv")
def fmt(j):
    return f"{int(j.hit.sum())}/{j.hit.mean()*100:.2f}/{j.pay.sum()/(len(j)*600)*100:.1f}/{int(j.zero.sum())}"
cuts = [("S1sel", "Split1_sel2025", "2025-01-01", "2025-12-31"), ("S1test", "Split1_test2026", "2026-01-01", "2026-12-21"),
        ("S2sel", "Split2_sel2026H1", "2026-01-01", "2026-06-30"), ("S2test", "Split2_test2026H2", "2026-07-01", "2026-12-21"),
        ("F24inner", "Split3_Fold2024_innerSel2023H2", "2023-07-01", "2023-12-31"),
        ("F24", "Split3_Fold2024", "2024-01-01", "2024-12-31"), ("F25", "Split3_Fold2025", "2025-01-01", "2025-12-31"), ("F26", "Split3_Fold2026", "2026-01-01", "2026-12-21")]
names = ["P2_base", "P2_layer_feat"] + list(blends)
for cn, sp, s, e in cuts:
    b = E.period_slice(bench, s, e)
    print(cn, "H", fmt(b), " | ".join(n.replace("P2_", "") + " " + fmt(E.period_slice(J[(sp, n)], s, e)) for n in names))
for cn, s, e in [("OOS", "2024-01-01", "2026-12-21"), ("CHK", "2025-01-01", "2026-11-07")]:
    b = E.period_slice(bench, s, e)
    line = [cn, "H " + fmt(b)]
    for n in names:
        j = pd.concat([J[(f"Split3_{f}", n)] for f in ["Fold2024", "Fold2025", "Fold2026"]])
        line.append(n.replace("P2_", "") + " " + fmt(E.period_slice(j, s, e)))
    print(" | ".join(line))
