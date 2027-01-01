"""Phase14: K / G / L 候補の BOX を作る（選別は select_phase14.py で別途）。出力 phase14_boxes_all.csv.gz"""
import sys, glob, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
sys.path.insert(0, "/home/workdir/banma-v2-rebuild/experiments")
import eval_harness as E

W = pd.read_pickle("../phase12/components.pkl")
M = pd.read_csv("class_move.csv")[["rid", "umaban", "cls_move"]]
W = W.merge(M, on=["rid", "umaban"], how="left", validate="m:1")
L = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("layer_scores_job*.csv.gz"))], ignore_index=True)
print("L splits", sorted(L.split.unique()))
W = W.merge(L[["split", "rid", "umaban", "score"]].rename(columns={"score": "L_score"}), on=["split", "rid", "umaban"], how="left", validate="m:1")
print("L missing", int(W.L_score.isna().sum()))
grp = ["split", "rule_split", "rid"]
LAY = "≥4歳平場"
W["rp_p4"] = W.groupby(grp).P4_layer_rule.rank(pct=True)
W["rp_L"] = W.groupby(grp).L_score.rank(pct=True)
W["neg_move"] = -W.cls_move
W["rp_neg"] = W.groupby(grp).neg_move.rank(pct=True).fillna(0.5)
older = W.layer == LAY

def box_str(us):
    return "-".join(map(str, sorted(int(x) for x in us)))

def score_boxes(D, col):
    D = D.copy()
    D["_key"] = D.split + "|" + D.rule_split + "|" + D.rid
    d = D[["_key", "umaban", col]].rename(columns={"_key": "rid"})
    b = E.top3_from_scores(d, col)
    b[["split", "rule_split", "rid"]] = b.rid.str.split("|", expand=True)
    return b[grp + ["box"]]

def swap_boxes(D, eps):
    out = []
    nsw = 0
    for key, g in D.groupby(grp, sort=False):
        o = g.sort_values(["P4_layer_rule", "umaban"], ascending=[False, True])
        top = list(o.umaban.values[:3])
        if g.layer.iloc[0] == LAY and len(o) >= 4:
            r3, r4 = o.iloc[2], o.iloc[3]
            if (r3.rp_p4 - r4.rp_p4) <= eps + 1e-12 and r4.rp_neg > r3.rp_neg:
                top = list(o.umaban.values[:2]) + [int(r4.umaban)]
                nsw += 1
        out.append(list(key) + [box_str(top)])
    print("swap eps", eps, "swapped", nsw)
    return pd.DataFrame(out, columns=grp + ["box"])

rows = []
def add(name, boxes):
    o = boxes.copy(); o["model"] = name; rows.append(o)

add("P4_layer_rule", score_boxes(W, "P4_layer_rule"))
for lam in [0.1, 0.2, 0.3]:
    D = W.copy()
    D["v"] = np.where(older, D.rp_p4 + lam * D.rp_neg, D.P4_layer_rule)
    add(f"P14_K_l{int(round(lam*100)):03d}", score_boxes(D, "v"))
for eps in [0.05, 0.10]:
    add(f"P14_G_e{int(round(eps*100)):03d}", swap_boxes(W, eps))
for w in [0.25, 0.5, 1.0]:
    D = W.copy()
    D["v"] = np.where(older, w * D.rp_L + (1 - w) * D.rp_p4, D.P4_layer_rule)
    add(f"P14_L_w{int(round(w*100)):03d}", score_boxes(D, "v"))
B = pd.concat(rows, ignore_index=True)

f = pd.read_csv("../frozen_candidate/phase4_scores.csv.gz")
f = f[f.model == "P4_layer_rule"]
ff = f.assign(rid=f.split + "|" + f.rid)
fb = E.top3_from_scores(ff, "score")
fb[["split", "rid"]] = fb.rid.str.split("|", expand=True)
p4b = B[(B.model == "P4_layer_rule")].merge(fb[["split", "rid", "box"]], on=["split", "rid"], suffixes=("", "_f"))
print("P4 box 一致(frozen)", float((p4b.box == p4b.box_f).mean()), len(p4b))
B.to_csv("phase14_boxes_all.csv.gz", index=False, compression="gzip")
print(B.groupby("model").size())
