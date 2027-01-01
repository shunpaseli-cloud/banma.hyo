"""Phase12 B: 層別選択（P4 枠内）、C: 構成要素スタッキング。出力 phase12_bc_scores.csv.gz, phase12_b_choices.json"""
import json, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
W = pd.read_pickle("components.pkl")
T = pd.read_pickle("/home/workdir/banma-v2-rebuild/experiments/phase6/feat_base_noext.pkl")[["rid", "umaban", "finish"]]
W = W.merge(T, on=["rid", "umaban"], how="left")
print("finish欠損", int(W.finish.isna().sum()))
W["y"] = (W.finish <= 3).astype(int)
SEL = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}
POOL = ["NP_blend", "P4_basebag+P3rank", "NP_P2_rank_feat_bag", "NP_P3_rank_bag", "NP_P2_base_bag"]
FEAT = ["NP_P2_base", "NP_P2_base_bag", "NP_P2_rank_feat_bag", "NP_P3_rank_bag", "NP_blend", "P4_basebag+P3rank", "P4_layer_rule"]

def met(g, col, layer=None):
    if layer is not None:
        g = g[g.layer == layer]
    j = E.judge(races, E.top3_from_scores(g, col))
    return int(j.hit.sum()), float(j.pay.sum() / (len(j) * 600) * 100)

out, blog = [], {}
for sname, (sel, tests) in SEL.items():
    gs = W[(W.split == sel) & (W.rule_split == sname)]
    choice = {}
    blog[sname] = {"sel_split": sel, "layers": {}}
    for L in E.LAYERS:
        ph, pr = met(gs, "P4_layer_rule", L)
        rec = {"P4": [ph, round(pr, 3)], "cands": {}}
        elig = []
        for i, c in enumerate(POOL):
            h, r = met(gs, c, L)
            ok = h > ph and r > pr
            rec["cands"][c] = [h, round(r, 3), bool(ok)]
            if ok:
                elig.append((r, -i, c))
        choice[L] = max(elig)[2] if elig else "P4_layer_rule"
        rec["chosen"] = choice[L]
        blog[sname]["layers"][L] = rec
    print(sname, choice)
    # stacking
    X = gs[FEAT].values
    sc = StandardScaler().fit(X)
    lr = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(X), gs.y.values)
    blog[sname]["stack_coef"] = dict(zip(FEAT, np.round(lr.coef_[0], 4).tolist()))
    for tl in tests + [sel]:
        g = W[(W.split == tl) & (W.rule_split == sname)].copy()
        b = g[["split", "rule_split", "rid", "date", "layer", "umaban"]].copy()
        o = b.copy(); o["model"] = "P4_layer_rule"; o["score"] = g.P4_layer_rule.values; out.append(o)
        o = b.copy(); o["model"] = "P12_B_layerchoice"; o["score"] = [g[choice[L]].values[i] for i, L in enumerate(g.layer)]; out.append(o)
        p = lr.predict_proba(sc.transform(g[FEAT].values))[:, 1]
        o = b.copy(); o["model"] = "P12_stack"; o["score"] = p; out.append(o)
        rp_s = pd.Series(p).groupby(g.rid.values).rank(pct=True).values
        rp_p = g.P4_layer_rule.groupby(g.rid.values).rank(pct=True).values
        o = b.copy(); o["model"] = "P12_stack_mix"; o["score"] = 0.5 * rp_s + 0.5 * rp_p; out.append(o)
        for c in POOL:
            o = b.copy(); o["model"] = c; o["score"] = g[c].values; out.append(o)
S = pd.concat(out, ignore_index=True)
S.to_csv("phase12_bc_scores.csv.gz", index=False, compression="gzip")
json.dump(blog, open("phase12_b_choices.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps({k: v["stack_coef"] for k, v in blog.items()}, ensure_ascii=False, indent=0))
