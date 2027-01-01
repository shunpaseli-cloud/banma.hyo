import sys, glob, numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
W = pd.read_pickle("components.pkl")
L = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("loss_scores_job*.csv.gz"))], ignore_index=True)
for m in ["P12_qsm_bag", "P12_win_bag", "P12_pl_bag"]:
    t = L[L.model == m][["split", "rid", "umaban", "score"]].rename(columns={"score": m})
    W = W.merge(t, on=["split", "rid", "umaban"], how="left")
grp = ["split", "rule_split", "rid"]
W["rp_p4"] = W.groupby(grp).P4_layer_rule.rank(pct=True)
for m in ["P12_qsm_bag", "P12_win_bag", "P12_pl_bag"]:
    W["rp_" + m] = W.groupby(grp)[m].rank(pct=True)
SEL = {"Split1": "Split1_sel2025", "Split2": "Split2_sel2026H1", "Split3_Fold2024": "Split3_Fold2024_innerSel2023H2"}
def met(g, col):
    j = E.judge(races, E.top3_from_scores(g, col))
    return f"{int(j.hit.sum())}/{j.pay.sum()/(len(j)*600)*100:.1f}"
for sn, sel in SEL.items():
    g = W[(W.split == sel) & (W.rule_split == sn)].copy()
    if g.P12_pl_bag.isna().any(): print(sn, "incomplete"); continue
    for lay in ["all", "≤3歳"]:
        gg = g if lay == "all" else g[g.layer == lay]
        line = [sn, lay, "P4", met(gg, "P4_layer_rule")]
        for m in ["P12_qsm_bag", "P12_win_bag", "P12_pl_bag"]:
            line += [m, met(gg, m)]
            for w in [0.25, 0.5]:
                gg = gg.copy(); gg["bl"] = w * gg["rp_" + m] + (1 - w) * gg.rp_p4
                line += [f"w{w}", met(gg, "bl")]
        print(" ".join(line))
