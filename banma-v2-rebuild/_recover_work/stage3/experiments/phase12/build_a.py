"""Phase12 A: 目的関数を変えたモデルと P4_layer_rule の混合・差し替え。選別期間で候補選択。
出力: phase12_scores.csv.gz, phase12_a_choices.json"""
import json, sys, glob, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
W = pd.read_pickle("components.pkl")
L = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("loss_scores_job*.csv.gz"))], ignore_index=True)
print(L.groupby(["split", "model"]).size().unstack())
key = ["split", "rid", "umaban"]
for m in ["P12_qsm_bag", "P12_win_bag", "P12_pl_bag"]:
    t = L[L.model == m][key + ["score"]].rename(columns={"score": m})
    W = W.merge(t, on=key, how="left", validate="m:1")
    print(m, "欠損", int(W[m].isna().sum()))
grp = ["split", "rule_split", "rid"]
W["rp_p4"] = W.groupby(grp).P4_layer_rule.rank(pct=True)
for m in ["P12_qsm_bag", "P12_win_bag", "P12_pl_bag"]:
    W["rp_" + m] = W.groupby(grp)[m].rank(pct=True)
SEL = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}
SHORT = {"P12_qsm_bag": "qsm", "P12_win_bag": "win", "P12_pl_bag": "pl"}
WS = [0.25, 0.5, 1.0]
CANDS = []
for m in SHORT:
    for tgt in ["A", "Y"]:
        for w in WS:
            CANDS.append((f"P12_{SHORT[m]}_{tgt}_w{int(w*100):03d}", m, tgt, w))
base = W[["split", "rule_split", "rid", "date", "layer", "umaban"]].copy()
out = []
o = base.copy(); o["score"] = W.P4_layer_rule.values; o["model"] = "P4_layer_rule"; out.append(o)
for name, m, tgt, w in CANDS:
    bl = w * W["rp_" + m] + (1 - w) * W.rp_p4
    o = base.copy()
    o["score"] = bl.values if tgt == "A" else np.where(W.layer == "≤3歳", bl, W.P4_layer_rule)
    o["model"] = name
    out.append(o)
# 参考: 新モデル単独
for m in SHORT:
    o = base.copy(); o["score"] = W[m].values; o["model"] = m; out.append(o)
S = pd.concat(out, ignore_index=True)

def met(model, split, rs):
    g = S[(S.model == model) & (S.split == split) & (S.rule_split == rs)]
    j = E.judge(races, E.top3_from_scores(g, "score"))
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100), len(j)

sel_log, chosen = {}, []
for sname, (sel, tests) in SEL.items():
    ph, phr, prr, pn = met("P4_layer_rule", sel, sname)
    rec = dict(sel_split=sel, sel_races=pn, P4=[ph, round(phr, 3), round(prr, 3)], cands={})
    elig = []
    for i, (name, m, tgt, w) in enumerate(CANDS):
        h, hr, rr, n = met(name, sel, sname)
        ok = h > ph and rr > prr
        rec["cands"][name] = dict(sel=[h, round(hr, 3), round(rr, 3)], eligible=bool(ok))
        if ok:
            elig.append((rr, -w, 1 if tgt == "Y" else 0, -i, name))
    pick = max(elig)[4] if elig else "P4_layer_rule"
    rec["chosen"] = pick
    sel_log[sname] = rec
    print(sname, "chosen", pick, "P4", rec["P4"])
    for tl in tests:
        src = S[(S.model == pick) & (S.split == tl) & (S.rule_split == sname)].copy()
        src["model"] = "P12_A_selected"; src["chosen_from"] = pick
        chosen.append(src)
S = pd.concat([S] + chosen, ignore_index=True)
S.to_csv("phase12_scores.csv.gz", index=False, compression="gzip")
json.dump(sel_log, open("phase12_a_choices.json", "w"), ensure_ascii=False, indent=1)
