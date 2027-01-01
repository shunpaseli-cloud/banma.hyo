import sys, numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
W = pd.read_pickle("components.pkl")
TM = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024", "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
COMPS = ["NP_P2_base", "NP_P2_base_bag", "NP_P2_rank_feat_bag", "NP_P3_rank_bag", "NP_blend", "P4_basebag+P3rank"]
def tie_flag(g):
    s = g.sort_values(["P4_layer_rule", "umaban"], ascending=[False, True]).P4_layer_rule.values
    return s[2] == s[3]
for sp, rs in TM.items():
    g = W[(W.split == sp) & (W.rule_split == rs)]
    fl = g.groupby("rid").apply(tie_flag)
    tied = set(fl[fl].index)
    base = E.judge(races, E.top3_from_scores(g, "P4_layer_rule"))
    line = [sp, "races", len(base), "tied", len(tied), "P4 hits", int(base.hit.sum())]
    bt = base[base.rid.isin(tied)]
    line += ["tied hits", int(bt.hit.sum()), "tied rr", round(bt.pay.sum()/(len(bt)*600)*100, 1)]
    for c in COMPS:
        gg = g.copy()
        # 同点のときだけ構成要素 c の順位で決着
        gg["_k"] = gg.P4_layer_rule + 1e-3 * gg[c].rank(pct=True)
        j = E.judge(races, E.top3_from_scores(gg, "_k"))
        line += [c, int(j.hit.sum()), round(j.pay.sum()/(len(j)*600)*100, 2)]
    # 大きい馬番優先
    gg = g.copy(); gg["_k"] = gg.P4_layer_rule - 1e-6 * gg.umaban
    j = E.judge(races, E.top3_from_scores(gg, "_k"))
    line += ["umaban_desc", int(j.hit.sum()), round(j.pay.sum()/(len(j)*600)*100, 2)]
    print(line)
