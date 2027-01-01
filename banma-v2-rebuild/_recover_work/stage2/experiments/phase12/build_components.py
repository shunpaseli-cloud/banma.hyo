"""Phase12: P4 構成要素スコアを選別期間込みで再構成し、P4_layer_rule を復元する。"""
import json, sys
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
OUT = E.OUT
np_ = pd.read_csv(OUT / "phase4_nop_scores.csv.gz")
np_["rp"] = np_.groupby(["split", "model", "rid"])["score"].rank(pct=True)
wide = np_.pivot_table(index=["split", "rid", "date", "layer", "umaban"], columns="model", values="rp").reset_index()
wide["NP_blend"] = (wide["NP_P2_base_bag"] + wide["NP_P2_rank_feat_bag"]) / 2
wide["P4_basebag+P3rank"] = (wide["NP_P2_base_bag"] + wide["NP_P3_rank_bag"]) / 2
choices = json.loads((OUT / "phase4_layer_rule_choices.json").read_text())
# rule_split ごとの層選択を割り当て
rows = []
for sname, rec in choices.items():
    splits = {rec["sel_split"]}
    if sname == "Split1": splits.add("Split1_test2026")
    if sname == "Split2": splits.add("Split2_test2026H2")
    if sname.startswith("Split3"): splits.add(sname)
    for sp in splits:
        g = wide[wide.split == sp].copy()
        g["rule_split"] = sname
        g["P4_layer_rule"] = [row_choice for row_choice in g.layer.map(lambda L: rec["layers"][L]["chosen"])]
        g["P4_layer_rule"] = [g[c].values[i] for i, c in enumerate(g["P4_layer_rule"])]
        rows.append(g)
W = pd.concat(rows, ignore_index=True)
# 照合
p7 = pd.read_csv("/home/workdir/banma-v2-rebuild/experiments/phase7/phase7_rule_scores.csv.gz")
p7 = p7[p7.model == "P4_layer_rule"]
c = p7.merge(W, on=["split", "rule_split", "rid", "umaban"])
print("phase7 rows", len(p7), "matched", len(c), "agree", float(np.isclose(c.score, c.P4_layer_rule).mean()))
f = pd.read_csv("/home/workdir/banma-v2-rebuild/experiments/frozen_candidate/phase4_scores.csv.gz")
f = f[f.model == "P4_layer_rule"]
TM = {"Split1_test2026": "Split1", "Split2_test2026H2": "Split2", "Split3_Fold2024": "Split3_Fold2024", "Split3_Fold2025": "Split3_Fold2025", "Split3_Fold2026": "Split3_Fold2026"}
c2 = f.merge(W[W.rule_split == W.split.map(TM)], on=["split", "rid", "umaban"])
print("frozen rows", len(f), "matched", len(c2), "agree", float(np.isclose(c2.score, c2.P4_layer_rule).mean()))
print(W.groupby(["split", "rule_split"]).size())
W.to_pickle("components.pkl")
