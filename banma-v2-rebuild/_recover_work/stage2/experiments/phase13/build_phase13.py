"""Phase13: 公開期待の代理指標 pub による妙味型候補。出力 phase13_boxes.csv.gz, phase13_choices.json"""
import json, sys, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E
races = E.load_races()
W = pd.read_pickle("/home/workdir/banma-v2-rebuild/experiments/phase12/components.pkl")
T = pd.read_pickle("/home/workdir/banma-v2-rebuild/experiments/phase6/feat_base_noext.pkl")
PC = ["prev_fs", "win_rate_10", "j_top3_sh", "career_top3", "h_top3_sh"]
W = W.merge(T[["rid", "umaban"] + PC], on=["rid", "umaban"], how="left", validate="m:1")
grp = ["split", "rule_split", "rid"]
parts = []
for c in PC:
    parts.append(W.groupby(grp)[c].rank(pct=True).fillna(0.5))
W["pub"] = np.mean(parts, axis=0)
W["rp_p4"] = W.groupby(grp).P4_layer_rule.rank(pct=True)
W["rp_pub"] = W.groupby(grp).pub.rank(pct=True)

def box_str(us):
    return "-".join(map(str, sorted(int(x) for x in us)))

def p4_order(g):
    return g.sort_values(["P4_layer_rule", "umaban"], ascending=[False, True])

def swap_boxes(D, delta, gamma, young_only):
    out = {}
    for key, g in D.groupby(grp, sort=False):
        o = p4_order(g)
        top = list(o.umaban.values[:3])
        if (not young_only or g.layer.iloc[0] == "≤3歳") and len(o) >= 4:
            third = o.iloc[2]
            if third.rp_pub >= delta:
                cand = o.iloc[3:6]
                cand = cand[cand.rp_pub <= third.rp_pub - gamma]
                if len(cand):
                    top = list(o.umaban.values[:2]) + [cand.umaban.values[0]]
        out[key] = box_str(top)
    s = pd.Series(out)
    s.index.names = grp
    return s.rename("box").reset_index()

def score_boxes(D, col):
    # 同じ split に rule_split 違いの同じ rid があるため、split|rule_split|rid を単位にする
    D = D.copy()
    D["_key"] = D.split + "|" + D.rule_split + "|" + D.rid
    d = D[["_key", "umaban", col]].rename(columns={"_key": "rid"})
    b = E.top3_from_scores(d, col)
    b[["split", "rule_split", "rid"]] = b.rid.str.split("|", expand=True)
    return b[grp + ["box"]]

# rid が split 内で一意か確認（rule_split 違いは同じ split を共有）
print("rid重複", int(W.groupby(["split", "rid"]).rule_split.nunique().gt(1).sum()))

base = W[grp + ["date", "layer"]].drop_duplicates(grp)
rows = []
def add(name, boxes):
    o = boxes.copy(); o["model"] = name; rows.append(o)

add("P4_layer_rule", score_boxes(W, "P4_layer_rule"))
LAM = [0.1, 0.2, 0.3, 0.5]
for lam in LAM:
    for tgt in ["A", "Y"]:
        D = W.copy()
        v = D.rp_p4 - lam * D.rp_pub
        D["v"] = v if tgt == "A" else np.where(D.layer == "≤3歳", v, D.P4_layer_rule)
        add(f"P13_V_{tgt}_l{int(round(lam*100)):03d}", score_boxes(D, "v"))
PAR = [(0.5, 0.2), (0.7, 0.2), (0.5, 0.4)]
for i, (d, gm) in enumerate(PAR, 1):
    for tgt in ["A", "Y"]:
        add(f"P13_S_{tgt}_{i}", swap_boxes(W, d, gm, tgt == "Y"))
B = pd.concat(rows, ignore_index=True)
# P4 box 照合: frozen スコアからの top3
f = pd.read_csv("/home/workdir/banma-v2-rebuild/experiments/frozen_candidate/phase4_scores.csv.gz")
f = f[f.model == "P4_layer_rule"]
ff = f.assign(rid=f.split + "|" + f.rid)
fb = E.top3_from_scores(ff, "score")
fb[["split", "rid"]] = fb.rid.str.split("|", expand=True)
p4b = B[B.model == "P4_layer_rule"].merge(fb[["split", "rid", "box"]], on=["split", "rid"], suffixes=("", "_f"))
print("P4 box 一致", float((p4b.box == p4b.box_f).mean()), len(p4b))

SEL = {
    "Split1": ("Split1_sel2025", ["Split1_test2026"]),
    "Split2": ("Split2_sel2026H1", ["Split2_test2026H2"]),
    "Split3_Fold2024": ("Split3_Fold2024_innerSel2023H2", ["Split3_Fold2024"]),
    "Split3_Fold2025": ("Split3_Fold2024", ["Split3_Fold2025"]),
    "Split3_Fold2026": ("Split3_Fold2025", ["Split3_Fold2026"]),
}
CANDS = [m for m in B.model.unique() if m != "P4_layer_rule"]
def met(model, split, rs):
    g = B[(B.model == model) & (B.split == split) & (B.rule_split == rs)]
    j = E.judge(races, g[["rid", "box"]])
    return int(j.hit.sum()), float(j.hit.mean() * 100), float(j.pay.sum() / (len(j) * 600) * 100), len(j)
def tie_key(c):
    p = c.split("_")
    kind = p[1]; tgt = p[2]
    num = int(p[3][1:]) if kind == "V" else int(p[3]) * 10
    return (num, 0 if tgt == "Y" else 1, 0 if kind == "V" else 1)
sel_log, chosen = {}, []
for sname, (sel, tests) in SEL.items():
    ph, phr, prr, pn = met("P4_layer_rule", sel, sname)
    rec = dict(sel_split=sel, sel_races=pn, P4=[ph, round(phr, 3), round(prr, 3)], cands={})
    elig = []
    for c in CANDS:
        h, hr, rr, n = met(c, sel, sname)
        ok = h > ph and rr > prr
        rec["cands"][c] = dict(sel=[h, round(hr, 3), round(rr, 3)], eligible=bool(ok))
        if ok:
            elig.append((rr, tuple(-x for x in tie_key(c)), c))
    pick = max(elig)[2] if elig else "P4_layer_rule"
    rec["chosen"] = pick
    sel_log[sname] = rec
    print(sname, "P4", rec["P4"], "chosen", pick)
    for tl in tests:
        src = B[(B.model == pick) & (B.split == tl) & (B.rule_split == sname)].copy()
        src["model"] = "P13_selected"; src["chosen_from"] = pick
        chosen.append(src)
B = pd.concat([B] + chosen, ignore_index=True)
B.to_csv("phase13_boxes.csv.gz", index=False, compression="gzip")
json.dump(sel_log, open("phase13_choices.json", "w"), ensure_ascii=False, indent=1)
for k, v in sel_log.items():
    print(k, {c: (x["sel"][0], x["sel"][2], x["eligible"]) for c, x in v["cands"].items()})
