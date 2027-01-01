import pandas as pd
import eval_harness as E
src = open("phase2_fixed_blends.py").read()
exec(src.split("bench =")[0])
bench = pd.read_csv(E.OUT / "benchmark_H_prev_all3_race_results.csv")
cuts = [("S1sel", "Split1_sel2025", "2025-01-01", "2025-12-31"), ("S1test", "Split1_test2026", "2026-01-01", "2026-12-21"),
        ("S2sel", "Split2_sel2026H1", "2026-01-01", "2026-06-30"), ("S2test", "Split2_test2026H2", "2026-07-01", "2026-12-21"),
        ("F24inner", "Split3_Fold2024_innerSel2023H2", "2023-07-01", "2023-12-31"),
        ("F24", "Split3_Fold2024", "2024-01-01", "2024-12-31"), ("F25", "Split3_Fold2025", "2025-01-01", "2025-12-31"), ("F26", "Split3_Fold2026", "2026-01-01", "2026-12-21")]
def fmt(j):
    return f"{int(j.hit.sum())}/{j.hit.mean()*100:.2f}/{j.pay.sum()/(len(j)*600)*100:.1f}/{int(j.zero.sum())}"
names = ["P2_base", "fix_base+rank", "P2_rank_feat", "P2_layer_feat"]
for cn, sp, s, e in cuts:
    for L in E.LAYERS:
        b = E.period_slice(bench, s, e); b = b[b.layer == L]
        print(cn, L, len(b), "H", fmt(b), " | ".join(n.replace("P2_", "") + " " + fmt(E.period_slice(J[(sp, n)], s, e).query("layer == @L")) for n in names))
for cn, s, e in [("OOS", "2024-01-01", "2026-12-21"), ("CHK", "2025-01-01", "2026-11-07")]:
    for L in E.LAYERS:
        b = E.period_slice(bench, s, e); b = b[b.layer == L]
        line = [cn, L, str(len(b)), "H " + fmt(b)]
        for n in names:
            j = pd.concat([J[(f"Split3_{f}", n)] for f in ["Fold2024", "Fold2025", "Fold2026"]])
            j = E.period_slice(j, s, e); j = j[j.layer == L]
            line.append(n.replace("P2_", "") + " " + fmt(j))
        print(" | ".join(line))
