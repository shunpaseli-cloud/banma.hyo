import sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
W = pd.read_pickle("components.pkl")
SEL = {"Split1": "Split1_sel2025", "Split2": "Split2_sel2026H1", "Split3_Fold2024": "Split3_Fold2024_innerSel2023H2", "Split3_Fold2025": "Split3_Fold2024", "Split3_Fold2026": "Split3_Fold2025"}
SETS = {"v3": ["NP_P2_base_bag", "NP_P2_rank_feat_bag", "NP_P3_rank_bag"], "v4": ["NP_P2_base", "NP_P2_base_bag", "NP_P2_rank_feat_bag", "NP_P3_rank_bag"], "vP4": ["P4_layer_rule", "NP_P2_base_bag", "NP_P3_rank_bag"]}
def vote(g, cols):
    v = np.zeros(len(g))
    for c in cols:
        gg = g.sort_values([c, "umaban"], ascending=[False, True])
        v[g.index.get_indexer(gg.index[:3])] += 1
    return v
for rs_name, sel in SEL.items():
    g = W[(W.split == sel) & (W.rule_split == rs_name)].copy().reset_index(drop=True)
    j0 = E.judge(races, E.top3_from_scores(g, "P4_layer_rule"))
    line = [rs_name, f"P4:{int(j0.hit.sum())}/{j0.pay.sum()/(len(j0)*600)*100:.1f}"]
    for k, cols in SETS.items():
        g["votes"] = 0.0
        for rid, gg in g.groupby("rid"):
            g.loc[gg.index, "votes"] = vote(gg, cols)
        g["vs"] = g.votes + 0.5 * g.P4_layer_rule.groupby(g.rid).rank(pct=True)
        j = E.judge(races, E.top3_from_scores(g, "vs"))
        diff = (E.top3_from_scores(g, "vs").set_index("rid").box != E.top3_from_scores(g, "P4_layer_rule").set_index("rid").box).sum()
        line.append(f"{k}:{int(j.hit.sum())}/{j.pay.sum()/(len(j)*600)*100:.1f} diff{diff}")
    print(" ".join(line))
