import sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
W = pd.read_pickle("components.pkl")
SEL = {"Split1": "Split1_sel2025", "Split2": "Split2_sel2026H1", "Split3_Fold2024": "Split3_Fold2024_innerSel2023H2", "Split3_Fold2025": "Split3_Fold2024", "Split3_Fold2026": "Split3_Fold2025"}
COMPS = ["P4_layer_rule", "NP_P2_base", "NP_P2_base_bag", "NP_P2_rank_feat_bag", "NP_P3_rank_bag", "NP_blend", "P4_basebag+P3rank"]
for rs_name, sel in SEL.items():
    g = W[(W.split == sel) & (W.rule_split == rs_name)]
    for L in ["all"] + E.LAYERS:
        gg = g if L == "all" else g[g.layer == L]
        line = [rs_name, L, gg.rid.nunique()]
        for c in COMPS:
            j = E.judge(races, E.top3_from_scores(gg, c))
            line.append(f"{c}:{int(j.hit.sum())}/{j.pay.sum()/(len(j)*600)*100:.1f}")
        print(" ".join(map(str, line)))
